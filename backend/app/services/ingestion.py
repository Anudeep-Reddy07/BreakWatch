import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import RawSignal, TrackedPackage
from app.schemas import PackageCreate, normalize_name


def register(db: Session, request: PackageCreate, preview: dict, canary: dict | None):
    owner, repo = request.repo.split("/")
    healthy = canary is None or 200 <= canary.get("status_code", 0) < 400
    package = TrackedPackage(
        name=normalize_name(request.name or repo),
        repo_owner=owner,
        repo_name=repo,
        canary_url=str(request.canary_url) if request.canary_url else None,
        health_status="healthy" if healthy else "degraded",
        last_checked_at=datetime.now(timezone.utc),
    )
    db.add(package)
    db.flush()

    signals = {}
    for kind in ("issue", "release"):
        for item in preview[kind + "s"]:
            key = f"{kind}:{item['id']}"
            signals[key] = RawSignal(
                package_id=package.id,
                source_type=kind,
                external_id=key,
                title=item.get("title") or item.get("name") or item["tag_name"],
                body=item.get("body"),
                url=item["html_url"],
                created_at=datetime.fromisoformat(item["created_at"].replace("Z", "+00:00")),
            )
    if canary:
        signals["canary"] = RawSignal(
            package_id=package.id,
            source_type="canary",
            external_id=f"canary:{uuid4()}",
            title=f"HTTP {canary['status_code']}" if "status_code" in canary else canary["error"],
            body=json.dumps(canary),
            url=package.canary_url,
        )
    db.add_all(signals.values())
    db.commit()
    db.refresh(package)
    return package
