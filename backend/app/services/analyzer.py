import logging
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import httpx
import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_distances
from sqlalchemy import select
from sqlalchemy.orm import Session, undefer

from app.models import IncidentAdvisory, RawSignal, TrackedPackage
from app.services.cache import invalidate_summary
from app.services.extraction import extract
from app.services.github_client import maintainer_comments

logger = logging.getLogger(__name__)
ERROR = re.compile(r"\b(?:[45]\d{2}|\w*error|\w*exception|failed|failure|broken|crash|timeout)\b", re.I)
BREAKING = re.compile(
    r"(?i)(?<!no )(?<!non-)(?<!no new )\b(?:breaking[ -]changes?|backwards? incompatible)\b"
    r"(?![\s:*_-]*(?:none|n/a)\b)"
)


@lru_cache(maxsize=1)
def encoder():
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
    except (ImportError, OSError, RuntimeError):
        logger.warning("MiniLM unavailable, using temporary lexical features")
        return None


def text(signal: RawSignal) -> str:
    return f"{signal.title}\n{signal.body or ''}"


def embed(signals: list[RawSignal]):
    missing = [s for s in signals if s.embedding is None]
    if missing and (model := encoder()) is not None:
        vectors = model.encode([text(s)[:4000] for s in missing], normalize_embeddings=True)
        for signal, vector in zip(missing, vectors, strict=True):
            signal.embedding = vector.tolist()


def incidents(signals: list[RawSignal], now: datetime):
    issues = []
    for signal in signals:
        if signal.source_type == "release":
            if BREAKING.search(text(signal)):
                yield [signal]
        elif ERROR.search(text(signal)):
            issues.append(signal)
    if len(issues) < 3:
        return

    signatures = []
    for issue in issues:
        codes = ERROR.findall(text(issue)[:2000])
        specific = {c.lower() for c in codes if c.isdigit() or c.lower().endswith(("error", "exception"))}
        specific -= {"error", "exception"}
        signatures.append(" ".join(sorted(specific)) or text(issue)[:2000])
    lexical = CountVectorizer(token_pattern=r"(?u)\b\w+\b").fit_transform(signatures)
    distances = cosine_distances(lexical)
    if all(s.embedding is not None for s in issues):
        semantic = cosine_distances([s.embedding for s in issues])
        distances = np.minimum(semantic, distances)

    labels = DBSCAN(eps=0.30, min_samples=3, metric="precomputed").fit_predict(distances)
    for label in sorted(set(labels) - {-1}):
        cluster = [s for s, group in zip(issues, labels) if group == label]
        cutoff = now - timedelta(days=1)
        recent = [s for s in cluster if s.created_at.replace(tzinfo=timezone.utc) >= cutoff]
        baseline = (len(cluster) - len(recent)) / 6
        if len(recent) >= max(3, 2 * baseline):
            yield recent[:3]


async def evidence(repo: str, group: list[RawSignal]) -> list[dict]:
    sources = [
        {"kind": s.source_type, "title": s.title, "text": text(s)[:4000], "url": s.url}
        for s in group
    ]
    for signal in group:
        if signal.source_type != "issue":
            continue
        try:
            comments = await maintainer_comments(repo, int(signal.url.rsplit("/", 1)[1]))
            sources.extend({"kind": "maintainer", **c} for c in comments)
        except (httpx.HTTPError, ValueError):
            logger.warning("Could not load comments for %s", signal.url)
    return sources


async def analyze(db: Session, package: TrackedPackage):
    now = datetime.now(timezone.utc)
    query = (
        select(RawSignal)
        .options(undefer(RawSignal.embedding))
        .where(
            RawSignal.package_id == package.id,
            RawSignal.source_type.in_(("issue", "release")),
            RawSignal.created_at >= now - timedelta(days=7),
        )
        .order_by(RawSignal.created_at.desc())
    )
    signals = db.scalars(query).all()
    repo = f"{package.repo_owner}/{package.repo_name}"
    embed(signals)
    previous = select(IncidentAdvisory.source_urls).where(IncidentAdvisory.package_id == package.id)
    with db.no_autoflush:
        known = {url for saved in db.scalars(previous) for url in saved}
    pending = []
    for group in incidents(signals, now):
        urls = [s.url for s in group]
        if known.intersection(urls):
            continue
        sources = await evidence(repo, group)
        fix = await extract(package.name, sources)
        fix.source_urls = list(dict.fromkeys(urls + fix.source_urls))
        pending.append(IncidentAdvisory(
            package_id=package.id,
            severity="breaking",
            title=group[0].title,
            **fix.model_dump(),
        ))
    if pending:
        db.refresh(package, with_for_update=True)
        known = {url for saved in db.scalars(previous) for url in saved}
        for advisory in pending:
            if not known.intersection(advisory.source_urls):
                db.add(advisory)
                package.health_status = "breaking"
    db.commit()
    if pending:
        invalidate_summary()
