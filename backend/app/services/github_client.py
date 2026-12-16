import asyncio

import httpx

from app.config import settings


class RateLimited(Exception):
    pass


async def _fetch(client: httpx.AsyncClient, path: str, **params) -> list[dict]:
    response = await client.get(path, params=params)
    if response.status_code == 429 or (
        response.status_code == 403
        and (
            response.headers.get("x-ratelimit-remaining") == "0"
            or "retry-after" in response.headers
            or "rate limit" in response.text.lower()
        )
    ):
        raise RateLimited
    response.raise_for_status()
    return response.json()


async def fetch_issues(client: httpx.AsyncClient, repo: str) -> list[dict]:
    items = await _fetch(client, f"{repo}/issues", state="all", sort="updated")
    return [item for item in items if "pull_request" not in item][:10]


async def fetch_releases(client: httpx.AsyncClient, repo: str) -> list[dict]:
    return await _fetch(client, f"{repo}/releases", per_page=10)


def _client() -> httpx.AsyncClient:
    headers = {"Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"

    return httpx.AsyncClient(
        base_url="https://api.github.com/repos/",
        headers=headers,
        timeout=settings.request_timeout_seconds,
        follow_redirects=True,
    )


async def preview_repo(repo: str) -> dict:
    async with _client() as client:
        issues, releases = await asyncio.gather(
            fetch_issues(client, repo), fetch_releases(client, repo)
        )
    return {"issues": issues, "releases": releases}


async def maintainer_comments(repo: str, number: int) -> list[dict]:
    async with _client() as client:
        response = await client.get(f"{repo}/issues/{number}/comments", params={"per_page": 100})
        response.raise_for_status()
        comments = response.json()
        if "last" in response.links:
            last = await client.get(response.links["last"]["url"])
            last.raise_for_status()
            comments.extend(last.json())
    return [
        {"url": item["html_url"], "text": item["body"][:2000]}
        for item in comments
        if item["author_association"] in {"OWNER", "MEMBER", "COLLABORATOR"}
    ][-5:]
