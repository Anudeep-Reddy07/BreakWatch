import re

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TrackedPackage
from app.schemas import ManifestRequest, normalize_name

router = APIRouter(prefix="/api/manifests", tags=["manifests"])


@router.post("/scan")
def scan(request: ManifestRequest, db: Session = Depends(get_db)):
    names = {}
    for line in request.content.splitlines():
        match = re.match(r"([\w][\w.-]*)(?=\s*(?:$|[\[<>=!~;@#(]))", line.strip(), re.ASCII)
        if match:
            names[normalize_name(match[1])] = "untracked"

    query = select(TrackedPackage.name, TrackedPackage.health_status)
    for name, status in db.execute(query.where(TrackedPackage.name.in_(names.keys()))):
        names[name] = status
    return [{"name": name, "health_status": status} for name, status in names.items()]
