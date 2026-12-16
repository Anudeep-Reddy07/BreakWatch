import asyncio
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy.orm import Session

from app import database
from app.config import settings
from app.models import IncidentAdvisory, RawSignal, TrackedPackage
from app.services import analyzer, extraction


def test_spike_creates_one_advisory(client, monkeypatch):
    monkeypatch.setattr(analyzer, "encoder", lambda: None)
    comment = {"text": "Please update to edge-tts version 6.1.16.", "url": "https://github.com/rany2/edge-tts/issues/286#issuecomment-2465234328"}
    monkeypatch.setattr(analyzer, "maintainer_comments", AsyncMock(return_value=[comment]))
    with Session(database.engine) as db:
        package = TrackedPackage(name="edge-tts", repo_owner="rany2", repo_name="edge-tts")
        db.add(package)
        db.flush()
        for n in (286, 287, 290):
            db.add(RawSignal(package_id=package.id, source_type="issue", external_id=str(n),
                             title="HandshakeError 403", body="edge-tts==6.1.14",
                             url=f"https://github.com/rany2/edge-tts/issues/{n}"))
        db.commit()
        for _ in range(2):
            asyncio.run(analyzer.analyze(db, package))
        advisory = db.query(IncidentAdvisory).one()
        assert advisory.after_code == "edge-tts==6.1.16"
        assert comment["url"] in advisory.source_urls
        assert package.health_status == "breaking"


def test_steady_errors_are_not_a_spike():
    now = datetime.now(timezone.utc)
    issues = [RawSignal(source_type="issue", title="Timeout error", created_at=now - timedelta(hours=i))
              for i in range(0, 168, 8)]
    assert not list(analyzer.incidents(issues, now))


@pytest.mark.parametrize("title,expected", [("Breaking changes: removed v1", True), ("No breaking changes", False)])
def test_release_detection(title, expected):
    signal = RawSignal(source_type="release", title=title)
    assert bool(list(analyzer.incidents([signal], datetime.now(timezone.utc)))) == expected


def test_extraction_rejects_unknown_sources(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "test")
    source = dict(kind="release", title="v2", text="Breaking change: removed v1", url="https://example.org/v2")
    payload = dict(root_cause="API removed", before_code=None, after_code=None,
                   alternatives=[], source_urls=[source["url"]])

    async def post(self, url, **kwargs):
        assert kwargs["json"]["response_format"]["json_schema"]["strict"]
        message = {"content": json.dumps(payload)}
        return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [{"message": message}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert asyncio.run(extraction.extract("demo", [source])).root_cause == "API removed"
    payload["source_urls"] = ["https://unknown.invalid"]
    assert asyncio.run(extraction.extract("demo", [source])) == extraction.fallback("demo", [source])
