"""Starlette API route tests via TestClient (no Streamlit runtime needed)."""

from __future__ import annotations

import asyncio
import io
import sys
import time
import zipfile
from pathlib import Path

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixtures  # noqa: E402
from cutline import config  # noqa: E402
from cutline.errors import ApiError  # noqa: E402
from cutline.jobs import JobManager  # noqa: E402
from cutline.routes import (  # noqa: E402
    ApiGuardMiddleware,
    api_exception_handler,
    build_middleware,
    build_routes,
)


@pytest.fixture()
def api(tmp_path: Path):
    manager = JobManager(tmp_path / "data", janitor_interval=0.2)
    app = Starlette(
        routes=build_routes(lambda: manager),
        middleware=build_middleware(),
        exception_handlers={ApiError: api_exception_handler},
    )
    with TestClient(app) as client:
        yield client, manager
    manager.shutdown()


def test_health_and_404_envelope(api):
    client, _manager = api
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok" and body["queued"] == 0 and body["active"] is False
    assert res.headers["cache-control"] == "no-store"
    assert res.headers["referrer-policy"] == "no-referrer"
    res = client.get("/api/jobs/deadbeef?token=nope")
    assert res.status_code == 404
    err = res.json()["error"]
    assert err["code"] == "expired" and "Upload your files again" in err["message"]
    res = client.get("/api/assets/fonts/../../etc/passwd")
    assert res.status_code in (404, 400)


def test_upload_poll_preview_edit_export_flow(api, tmp_path: Path):
    client, manager = api
    pdf = fixtures.make_classic_pdf(tmp_path / "classic.pdf").read_bytes()
    res = client.post(
        "/api/jobs",
        files=[("files", ("classic.pdf", pdf, "application/pdf"))],
        data={"client_id": "api-client-1", "merge_pages": "true", "rtl": "false"},
    )
    assert res.status_code == 201, res.text
    created = res.json()
    job_id, token = created["id"], created["token"]
    assert created["state"] in ("queued", "processing", "completed")
    assert "panels" not in created
    assert created["pages_total"] == 1

    # poll until completed
    snap = None
    deadline = time.time() + 30
    while time.time() < deadline:
        res = client.get(f"/api/jobs/{job_id}", params={"token": token})
        assert res.status_code == 200
        assert res.headers["cache-control"] == "no-store"
        snap = res.json()
        if snap["state"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.03)
    assert snap and snap["state"] == "completed", snap
    assert snap["progress"] == 100.0
    assert len(snap["panels"]) == 4
    assert snap["stats"]["pages"] == 1

    # token required
    assert client.get(f"/api/jobs/{job_id}").status_code == 401
    assert client.get(f"/api/jobs/{job_id}", params={"token": "wrong"}).status_code == 404

    panel = snap["panels"][0]
    res = client.get(f"/api/jobs/{job_id}/panels/{panel['id']}/preview",
                     params={"token": token, "r": 0})
    assert res.status_code == 200 and res.headers["content-type"] == "image/jpeg"
    assert res.content[:2] == b"\xff\xd8"
    assert "immutable" in res.headers["cache-control"]

    res = client.patch(
        f"/api/jobs/{job_id}/panels/{panel['id']}",
        params={"token": token},
        json={"crop": {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5}, "rotation": 180},
    )
    assert res.status_code == 200, res.text
    edited = res.json()["panel"]
    assert edited["rotation"] == 180 and edited["edited"] is True
    assert edited["width"] == 175 and edited["height"] == 270
    res = client.get(f"/api/jobs/{job_id}/panels/{panel['id']}/preview",
                     params={"token": token, "r": edited["rev"]})
    assert res.status_code == 200

    # invalid crop rejected cleanly
    res = client.patch(f"/api/jobs/{job_id}/panels/{panel['id']}",
                       params={"token": token}, json={"crop": {"x": 0.9, "y": 0.9, "w": 0.5, "h": 0.5}})
    assert res.status_code == 422 and res.json()["error"]["code"] == "bad_crop"

    # delete one panel then export
    res = client.patch(f"/api/jobs/{job_id}/panels/{snap['panels'][1]['id']}",
                       params={"token": token}, json={"deleted": True})
    assert res.status_code == 200
    res = client.get(f"/api/jobs/{job_id}/export.zip", params={"token": token})
    assert res.status_code == 200
    assert res.headers["content-type"] in ("application/zip", "application/x-zip-compressed")
    assert "cutline_classic.zip" in res.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(res.content)) as zf:
        names = set(zf.namelist())
    assert names == {"page_001_panel_001.jpg", "page_001_panel_003.jpg",
                     "page_001_panel_004.jpg", "manifest.json"}

    # restore-all endpoint
    res = client.post(f"/api/jobs/{job_id}/panels/restore-all", params={"token": token})
    assert res.status_code == 200
    assert res.json()["stats"]["panels_kept"] == 4

    # wrong content type
    res = client.post("/api/jobs", content=b"not multipart",
                      headers={"content-type": "text/plain"})
    assert res.status_code == 422 and res.json()["error"]["code"] == "bad_content_type"


def test_multipart_validation_errors_return_422(api):
    client, _manager = api
    res = client.post("/api/jobs",
                      files=[("files", ("chapter.cbz", b"abc", "application/octet-stream"))],
                      data={"client_id": "x"})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "unsupported_type"
    res = client.post("/api/jobs", files={"client_id": (None, "x")})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "no_files"


def test_client_busy_and_queue_full_api(tmp_path: Path):
    manager = JobManager(tmp_path / "data", queue_capacity=1, start_threads=False)
    app = Starlette(
        routes=build_routes(lambda: manager),
        middleware=build_middleware(),
        exception_handlers={ApiError: api_exception_handler},
    )
    pdf = fixtures.make_classic_pdf(tmp_path / "classic.pdf").read_bytes()
    try:
        with TestClient(app) as client:
            res = client.post("/api/jobs", files=[("files", ("classic.pdf", pdf, "application/pdf"))],
                              data={"client_id": "same"})
            assert res.status_code == 201
            first = res.json()
            assert first["state"] == "queued" and first["queue_position"] == 1

            res = client.post("/api/jobs", files=[("files", ("classic.pdf", pdf, "application/pdf"))],
                              data={"client_id": "same"})
            assert res.status_code == 409
            err = res.json()
            assert err["error"]["code"] == "client_busy"
            assert err["job_id"] == first["id"] and err["eta_seconds"] >= 0

            res = client.post("/api/jobs", files=[("files", ("classic.pdf", pdf, "application/pdf"))],
                              data={"client_id": "other"})
            assert res.status_code == 503
            err = res.json()
            assert err["error"]["code"] == "busy" and err["retryable"] is True
            assert err["eta_seconds"] > 0

            # cancel queued job -> cancelled snapshot
            res = client.post(f"/api/jobs/{first['id']}/cancel", params={"token": first["token"]})
            assert res.status_code == 200 and res.json()["state"] == "cancelled"
    finally:
        manager.shutdown()


def test_api_guard_rejects_oversized_and_missing_length():
    calls = []

    async def dummy_app(scope, receive, send):
        calls.append(scope["path"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def run(headers):
        sent = []
        middleware = ApiGuardMiddleware(dummy_app, max_request_bytes=100)

        async def receive():
            return {"type": "http.request", "body": b"x", "more_body": False}

        async def send(message):
            sent.append(message)

        scope = {"type": "http", "path": "/api/jobs", "method": "POST", "headers": headers}
        await middleware(scope, receive, send)
        return sent

    big = asyncio.run(run([(b"content-length", b"101")]))
    assert big[0]["status"] == 413
    assert "15 MB" in big[1]["body"].decode("utf-8")
    assert calls == []

    missing = asyncio.run(run([]))
    assert missing[0]["status"] == 411

    ok = asyncio.run(run([(b"content-length", b"5")]))
    assert ok[0]["status"] == 200 and calls == ["/api/jobs"]
