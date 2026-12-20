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
from panelcut import config  # noqa: E402
from panelcut.errors import ApiError  # noqa: E402
from panelcut.jobs import JobManager  # noqa: E402
from panelcut.routes import (  # noqa: E402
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
    assert "panelcut_classic.zip" in res.headers["content-disposition"]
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


def _completed_classic_job(client, tmp_path: Path, client_id: str = "dup-client"):
    pdf = fixtures.make_classic_pdf(tmp_path / "classic.pdf").read_bytes()
    res = client.post(
        "/api/jobs",
        files=[("files", ("classic.pdf", pdf, "application/pdf"))],
        data={"client_id": client_id},
    )
    assert res.status_code == 201, res.text
    job_id, token = res.json()["id"], res.json()["token"]
    snap = None
    deadline = time.time() + 30
    while time.time() < deadline:
        snap = client.get(f"/api/jobs/{job_id}", params={"token": token}).json()
        if snap["state"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.03)
    assert snap and snap["state"] == "completed", snap
    return job_id, token, snap


def test_duplicate_panel_naming_edits_and_export(api, tmp_path: Path):
    client, _manager = api
    job_id, token, snap = _completed_classic_job(client, tmp_path, "dup-client")
    p1, p2, p3, p4 = snap["panels"]
    assert [p["file"] for p in snap["panels"]] == [
        "page_001_panel_001.jpg", "page_001_panel_002.jpg",
        "page_001_panel_003.jpg", "page_001_panel_004.jpg",
    ]

    # token required
    assert client.post(f"/api/jobs/{job_id}/panels/{p1['id']}/duplicate").status_code == 401

    # first duplicate renames the source to _1 and inserts copy _2 right after it
    res = client.post(f"/api/jobs/{job_id}/panels/{p1['id']}/duplicate", params={"token": token})
    assert res.status_code == 200, res.text
    body = res.json()
    new_id = body["new_panel_id"]
    panels = body["panels"]
    assert [p["id"] for p in panels] == [p1["id"], new_id, p2["id"], p3["id"], p4["id"]]
    src, copy2 = panels[0], panels[1]
    assert src["file"] == "page_001_panel_001_1.jpg" and src["copy"] == 1
    assert copy2["file"] == "page_001_panel_001_2.jpg" and copy2["copy"] == 2
    assert copy2["master"] == "page_001_panel_001.jpg" and src["master"] == "page_001_panel_001.jpg"
    assert copy2["orig_width"] == src["orig_width"] and copy2["orig_height"] == src["orig_height"]
    assert body["stats"]["panels_kept"] == 5 and body["stats"]["panels_total"] == 4

    # duplicating the copy adds _3 right after the copy
    res = client.post(f"/api/jobs/{job_id}/panels/{new_id}/duplicate", params={"token": token})
    assert res.status_code == 200
    body2 = res.json()
    ids2 = [p["id"] for p in body2["panels"]]
    new_id_3 = body2["new_panel_id"]
    assert ids2 == [p1["id"], new_id, new_id_3, p2["id"], p3["id"], p4["id"]]
    copy3 = next(p for p in body2["panels"] if p["id"] == new_id_3)
    assert copy3["file"] == "page_001_panel_001_3.jpg" and copy3["copy"] == 3

    # editing the copy leaves the source untouched and works from the shared master
    res = client.patch(
        f"/api/jobs/{job_id}/panels/{new_id}",
        params={"token": token},
        json={"crop": {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5}, "rotation": 90},
    )
    assert res.status_code == 200, res.text
    edited_copy = res.json()["panel"]
    assert edited_copy["file"] == "page_001_panel_001_2.jpg"
    assert edited_copy["width"] == 270 and edited_copy["height"] == 175
    snap_now = client.get(f"/api/jobs/{job_id}", params={"token": token}).json()
    src_now = next(p for p in snap_now["panels"] if p["id"] == p1["id"])
    assert src_now["edited"] is False and src_now["rotation"] == 0
    assert src_now["width"] == 350 and src_now["height"] == 540
    prev_copy = client.get(f"/api/jobs/{job_id}/panels/{new_id}/preview",
                           params={"token": token, "r": edited_copy["rev"]})
    prev_src = client.get(f"/api/jobs/{job_id}/panels/{p1['id']}/preview",
                          params={"token": token, "r": src_now["rev"]})
    assert prev_copy.status_code == 200 and prev_src.status_code == 200
    # crop editor's full preview of the copy renders from the shared PNG master
    full_copy = client.get(f"/api/jobs/{job_id}/panels/{new_id}/preview",
                           params={"token": token, "variant": "full", "rotation": 0})
    assert full_copy.status_code == 200 and full_copy.content[:2] == b"\xff\xd8"

    # source PNG download of a copy gets its own filename but the shared master bytes
    src_file = client.get(f"/api/jobs/{job_id}/panels/{new_id}/source", params={"token": token})
    src_file1 = client.get(f"/api/jobs/{job_id}/panels/{p1['id']}/source", params={"token": token})
    assert src_file.status_code == 200 and src_file.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert "page_001_panel_001_2.png" in src_file.headers["content-disposition"]
    assert src_file.content == src_file1.content

    # a deleted panel cannot be duplicated until restored
    res = client.patch(f"/api/jobs/{job_id}/panels/{new_id_3}", params={"token": token}, json={"deleted": True})
    assert res.status_code == 200
    res = client.post(f"/api/jobs/{job_id}/panels/{new_id_3}/duplicate", params={"token": token})
    assert res.status_code == 409 and res.json()["error"]["code"] == "panel_deleted"
    res = client.post(f"/api/jobs/{job_id}/panels/restore-all", params={"token": token})
    assert res.status_code == 200 and res.json()["stats"]["panels_kept"] == 6

    # export: unique names, valid JPEGs, manifest matches the ZIP
    res = client.get(f"/api/jobs/{job_id}/export.zip", params={"token": token})
    assert res.status_code == 200, res.text
    with zipfile.ZipFile(io.BytesIO(res.content)) as zf:
        names = zf.namelist()
        manifest = __import__("json").loads(zf.read("manifest.json"))
        files = [n for n in names if n != "manifest.json"]
        assert files == [
            "page_001_panel_001_1.jpg", "page_001_panel_001_2.jpg", "page_001_panel_001_3.jpg",
            "page_001_panel_002.jpg", "page_001_panel_003.jpg", "page_001_panel_004.jpg",
        ]
        assert [p["file"] for p in manifest["panels"]] == files
        jpg_src = zf.read("page_001_panel_001_1.jpg")
        jpg_copy = zf.read("page_001_panel_001_2.jpg")
        assert jpg_src[:2] == b"\xff\xd8" and jpg_copy[:2] == b"\xff\xd8"
        assert jpg_src != jpg_copy  # _2 carries the crop/rotation edit
        assert zf.read("page_001_panel_001_3.jpg") == jpg_src  # untouched copy matches the source
        edited_entry = next(p for p in manifest["panels"] if p["file"] == "page_001_panel_001_2.jpg")
        assert edited_entry["width"] == 270 and edited_entry["height"] == 175 and edited_entry["edited"] is True


def test_feedback_api_validation_forwarding_and_rate_limit(api, tmp_path: Path, monkeypatch):
    client, _manager = api
    job_id, token, _snap = _completed_classic_job(client, tmp_path, "fb-client")
    import panelcut.feedback as feedback_mod

    calls = []
    monkeypatch.setattr(feedback_mod, "deliver", lambda payload: calls.append(dict(payload)))

    # auth + validation
    assert client.post(f"/api/jobs/{job_id}/feedback", json={"message": "hello there"}).status_code == 401
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "feature", "message": "ok"})
    assert res.status_code == 422 and res.json()["error"]["code"] == "bad_feedback"
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "nonsense", "message": "A real message"})
    assert res.status_code == 422
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "feature", "message": "x" * 1300})
    assert res.status_code == 422 and "1200" in res.json()["error"]["message"]
    assert calls == []

    # valid submission is forwarded with only category + cleaned message (no job identity)
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "feature", "message": "  Batch uploads please!\r\n\r\n\r\n\r\nThanks  "})
    assert res.status_code == 200 and res.json() == {"ok": True}
    assert calls == [{"category": "feature", "message": "Batch uploads please!\n\n\nThanks"}]
    assert "job" not in str(calls[0]).lower() and token not in str(calls[0])

    # rate limit: 3 per job per window
    for _ in range(2):
        assert client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                           json={"category": "improve", "message": "Another note"}).status_code == 200
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "improve", "message": "One too many"})
    assert res.status_code == 429 and res.json()["error"]["code"] == "feedback_rate_limited"


def test_feedback_delivery_failure_and_disable(api, tmp_path: Path, monkeypatch):
    client, _manager = api
    job_id, token, _snap = _completed_classic_job(client, tmp_path, "fb-client-2")
    import panelcut.feedback as feedback_mod

    def boom(payload):
        raise feedback_mod.FeedbackDeliveryError("down")

    monkeypatch.setattr(feedback_mod, "deliver", boom)
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "bug", "message": "The crop button froze"})
    assert res.status_code == 502 and res.json()["error"]["code"] == "feedback_failed"
    assert "ayandeep76@gmail.com" in res.json()["error"]["message"]

    monkeypatch.setenv("PANELCUT_FEEDBACK_WEBHOOK", "off")
    res = client.post(f"/api/jobs/{job_id}/feedback", params={"token": token},
                      json={"category": "bug", "message": "The crop button froze"})
    assert res.status_code == 503 and res.json()["error"]["code"] == "feedback_unavailable"
    assert config.feedback_enabled() is False
    assert config.public_config()["feedbackEnabled"] is False
    monkeypatch.delenv("PANELCUT_FEEDBACK_WEBHOOK", raising=False)
    assert config.public_config()["feedbackEnabled"] is True


def test_feedback_deliver_builds_anonymous_payload(monkeypatch):
    import json as _json
    import panelcut.feedback as feedback_mod

    captured = {}

    class _Resp:
        status = 200

        def read(self, n=-1):
            return b'{"success":"true"}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=10):
        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        captured["body"] = _json.loads(req.data.decode("utf-8"))
        return _Resp()

    monkeypatch.delenv("PANELCUT_FEEDBACK_WEBHOOK", raising=False)
    monkeypatch.setattr(feedback_mod.urllib.request, "urlopen", fake_urlopen)
    feedback_mod.deliver({"category": "feature", "message": "Bulk upload would save me hours"})
    assert captured["url"] == config.FEEDBACK_WEBHOOK_DEFAULT
    body = captured["body"]
    assert body["category"] == "Feature idea" and body["message"] == "Bulk upload would save me hours"
    assert body["app"] == "PanelCut" and body["version"] == config.VERSION
    assert body["_subject"] == "PanelCut feedback - Feature idea"
    assert not any(k.lower() in ("job", "job_id", "token", "email", "client_id") for k in body)

    # webhook rejection ("success": "false") and non-http URLs surface as delivery errors
    class _Reject(_Resp):
        def read(self, n=-1):
            return b'{"success":"false","message":"Please activate this form"}'

    monkeypatch.setattr(feedback_mod.urllib.request, "urlopen", lambda req, timeout=10: _Reject())
    with pytest.raises(feedback_mod.FeedbackDeliveryError, match="activate"):
        feedback_mod.deliver({"category": "bug", "message": "Something broke here"})

    monkeypatch.setenv("PANELCUT_FEEDBACK_WEBHOOK", "ftp://example.invalid/hook")
    with pytest.raises(feedback_mod.FeedbackDeliveryError):
        feedback_mod.deliver({"category": "bug", "message": "Something broke here"})
