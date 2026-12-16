import json

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IncidentAdvisory, RawSignal, TrackedPackage
from app.schemas import PackageCreate, PingRequest, PreviewRequest
from app.services.canary import check_canary
from app.services.github_client import RateLimited, preview_repo
from app.services.ingestion import register, save_signals

router = APIRouter(prefix="/api/packages", tags=["packages"])


@router.post("/preview")
async def preview(request: PreviewRequest):
    try:
        return await preview_repo(request.repo)
    except RateLimited:
        raise HTTPException(429, "GitHub rate limit reached. Try again later.")
    except httpx.TimeoutException:
        raise HTTPException(504, "GitHub timed out")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(404, "Repository not found")
        raise HTTPException(502, "GitHub request failed")
    except (httpx.RequestError, ValueError):
        raise HTTPException(502, "Invalid or unavailable GitHub response")


@router.post("/ping")
async def ping(request: PingRequest):
    try:
        return await check_canary(str(request.url))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except (httpx.TimeoutException, TimeoutError):
        raise HTTPException(504, "Endpoint timed out")
    except (httpx.RequestError, OSError):
        raise HTTPException(502, "Endpoint unreachable")


async def collect(request: PackageCreate):
    data = await preview(request)
    canary = None
    if request.canary_url:
        try:
            canary = await ping(PingRequest(url=request.canary_url))
        except HTTPException as exc:
            if exc.status_code == 422:
                raise
            canary = {"error": exc.detail}
    return data, canary


@router.post("", status_code=201)
async def create_package(request: PackageCreate, db: Session = Depends(get_db)):
    data, canary = await collect(request)
    try:
        return await run_in_threadpool(register, db, request, data, canary)
    except IntegrityError as exc:
        raise HTTPException(409, "Package or repository already tracked") from exc


@router.get("")
def list_packages(db: Session = Depends(get_db)):
    latest = (
        select(RawSignal.body)
        .where(RawSignal.package_id == TrackedPackage.id, RawSignal.source_type == "canary")
        .order_by(RawSignal.id.desc())
        .limit(1)
        .correlate(TrackedPackage)
        .scalar_subquery()
    )
    query = (
        select(TrackedPackage, func.count(RawSignal.id), latest)
        .outerjoin(RawSignal)
        .group_by(TrackedPackage.id)
        .order_by(TrackedPackage.name)
    )
    return [
        dict(jsonable_encoder(pkg), signal_count=count, latency_ms=json.loads(body or "{}").get("latency_ms"))
        for pkg, count, body in db.execute(query)
    ]


def get_package(db: Session, package_id: int):
    package = db.get(TrackedPackage, package_id)
    if package is None:
        raise HTTPException(404, "Package not found")
    return package


@router.get("/{package_id}")
def package_detail(package_id: int, db: Session = Depends(get_db)):
    package = get_package(db, package_id)
    signals = (
        select(RawSignal)
        .where(RawSignal.package_id == package_id)
        .order_by(RawSignal.created_at.desc(), RawSignal.id.desc())
        .limit(50)
    )
    advisories = (
        select(IncidentAdvisory)
        .where(IncidentAdvisory.package_id == package_id)
        .order_by(IncidentAdvisory.detected_at.desc())
    )
    return {
        **jsonable_encoder(package),
        "signals": db.scalars(signals).all(),
        "advisories": db.scalars(advisories).all(),
    }


@router.delete("/{package_id}", status_code=204)
def delete_package(package_id: int, db: Session = Depends(get_db)):
    db.delete(get_package(db, package_id))
    db.commit()


@router.post("/{package_id}/refresh")
async def refresh_package(package_id: int, db: Session = Depends(get_db)):
    package = await run_in_threadpool(get_package, db, package_id)
    request = PackageCreate(repo=f"{package.repo_owner}/{package.repo_name}", canary_url=package.canary_url)
    await run_in_threadpool(db.commit)
    data, canary = await collect(request)
    return await run_in_threadpool(save_signals, db, package, data, canary)
