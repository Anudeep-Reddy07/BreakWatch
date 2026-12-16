import asyncio

import httpx
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.database import engine
from app.models import TrackedPackage
from app.services.canary import canary_result
from app.services.github_client import RateLimited, preview_repo
from app.services.ingestion import save_signals
from app.worker.celery_app import celery_app


async def fetch_signals(repo: str, url: str | None):
    data = await preview_repo(repo)
    return data, await canary_result(url) if url else None


@celery_app.task(
    autoretry_for=(httpx.HTTPError, RateLimited, OperationalError),
    retry_backoff=5,
    retry_jitter=False,
    max_retries=4,
)
def sync_package_signals(package_id: int):
    from app.services.analyzer import analyze

    with Session(engine) as db:
        package = db.get(TrackedPackage, package_id)
        if package is None:
            return
        repo = f"{package.repo_owner}/{package.repo_name}"
        url = package.canary_url

    data, canary = asyncio.run(fetch_signals(repo, url))
    with Session(engine) as db:
        package = db.get(TrackedPackage, package_id, with_for_update=True)
        if package is not None:
            save_signals(db, package, data, canary)
            asyncio.run(analyze(db, package))


@celery_app.task
def sync_all_packages():
    with Session(engine) as db:
        ids = db.scalars(select(TrackedPackage.id)).all()
    for package_id in ids:
        sync_package_signals.delay(package_id)
    return len(ids)
