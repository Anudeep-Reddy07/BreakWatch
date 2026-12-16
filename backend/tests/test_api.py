from unittest.mock import AsyncMock, Mock

from app.routers import packages
from app.services.github_client import RateLimited


def test_tracking_lifecycle(client, monkeypatch):
    issue = dict(id=1, title="Timeout", html_url="https://github.com/a/b/issues/1",
                 created_at="2025-01-01T00:00:00Z")
    preview = {"issues": [issue, issue], "releases": []}
    monkeypatch.setattr(packages, "preview_repo", AsyncMock(return_value=preview))
    monkeypatch.setattr(packages, "canary_result", AsyncMock(return_value={"status_code": 503, "latency_ms": 80}))
    body = {"repo": "rany2/edge-tts", "canary_url": "https://example.org"}
    response = client.post("/api/packages", json=body)
    assert response.status_code == 201
    path = f"/api/packages/{response.json()['id']}"
    assert client.post("/api/packages", json=body).status_code == 409
    row, = client.get("/api/packages").json()
    assert (row["health_status"], row["signal_count"], row["latency_ms"]) == ("degraded", 2, 80)
    assert len(client.get(path).json()["signals"]) == 2

    manifest = {"content": "# packages\nEdge_TTS==6.1.14\nedge-tts\nhttpx[http2]>=0.28"}
    assert client.post("/api/manifests/scan", json=manifest).json() == [
        {"name": "edge-tts", "health_status": "degraded"},
        {"name": "httpx", "health_status": "untracked"},
    ]
    dispatch = Mock(return_value=Mock(id="task-id"))
    monkeypatch.setattr(packages.sync_package_signals, "apply_async", dispatch)
    assert client.post(path + "/sync").status_code == 202
    dispatch.assert_called_once_with(args=(row["id"],), retry=False)
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get("/api/packages").json() == []


def test_preview_errors(client, monkeypatch):
    monkeypatch.setattr(packages, "preview_repo", AsyncMock(side_effect=RateLimited))
    assert client.post("/api/packages/preview", json={"repo": "a/b"}).status_code == 429
    assert client.post("/api/packages/preview", json={"repo": "a/.."}).status_code == 422
    assert client.post("/api/packages/ping", json={"url": "http://127.0.0.1"}).status_code == 422
