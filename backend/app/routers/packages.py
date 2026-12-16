import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, HttpUrl

from app.services.canary import check_canary
from app.services.github_client import RateLimited, preview_repo

router = APIRouter(prefix="/api/packages", tags=["packages"])


class PreviewRequest(BaseModel):
    repo: str = Field(pattern=r"^[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+$", examples=["rany2/edge-tts"])


class PingRequest(BaseModel):
    url: HttpUrl = Field(examples=["https://example.com"])


@router.post("/preview")
async def preview(request: PreviewRequest):
    if request.repo.split("/")[1] in {".", ".."}:
        raise HTTPException(422, "Invalid repository name")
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
