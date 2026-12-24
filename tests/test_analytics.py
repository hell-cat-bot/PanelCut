"""Analytics tests: config safety, anonymous payload shape, job event wiring."""

from __future__ import annotations

import io
import json
import os
import queue
import sys
import time
from pathlib import Path

import pytest
from starlette.datastructures import UploadFile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixtures  # noqa: E402
from panelcut import analytics, config  # noqa: E402
from panelcut.jobs import JobManager  # noqa: E402
from panelcut.uploads import UploadStore  # noqa: E402
from panelcut.validation import stage_upload  # noqa: E402

ANALYTICS_ENV = (
    "PANELCUT_POSTHOG_KEY",
    "PANELCUT_POSTHOG_HOST",
    "PANELCUT_ANALYTICS_DISABLED",
    "PANELCUT_INTERNAL_CLIENT_IDS",
)


def _drain_queue() -> None:
    try:
        while True:
            analytics._queue.get_nowait()
    except queue.Empty:
        return


@pytest.fixture(autouse=True)
def _clean_analytics():
    for name in ANALYTICS_ENV:
        # The test's monkeypatch will restore these; just make sure nothing
        # leaks in from the developer's shell either.
        os.environ.pop(name, None)
    analytics.shutdown(timeout=3)
    _drain_queue()
    yield
    analytics.shutdown(timeout=3)
    _drain_queue()


def _fake_urlopen(captured: list[tuple[str, dict, float]]):
    class _Response:
        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def read(self, _n=-1):
            return b""

    def fake(request, timeout=0):
        captured.append((
            request.full_url,
            json.loads(request.data.decode("utf-8")),
            timeout,
        ))
        return _Response()

    return fake


def test_public_config_disabled_and_personal_key_rejected(monkeypatch):
    assert analytics.public_config() == {
        "enabled": False,
        "key": "",
        "host": analytics.DEFAULT_HOST,
    }
    assert config.public_config()["analytics"]["enabled"] is False

    monkeypatch.setenv("PANELCUT_POSTHOG_KEY", "phx_personal_secret")
    assert analytics.public_config()["enabled"] is False
    assert analytics.public_config()["key"] == ""
    assert "phx_personal_secret" not in json.dumps(config.public_config())

    monkeypatch.setenv("PANELCUT_POSTHOG_KEY", "phc_project_key")
    monkeypatch.setenv("PANELCUT_POSTHOG_HOST", "https://eu.i.posthog.com/")
    cfg = analytics.public_config()
    assert cfg == {
        "enabled": True,
        "key": "phc_project_key",
        "host": "https://eu.i.posthog.com",
    }

    # Bare hostnames get https://; junk hosts fall back to the default.
    monkeypatch.setenv("PANELCUT_POSTHOG_HOST", "eu.i.posthog.com")
    assert analytics.posthog_host() == "https://eu.i.posthog.com"
    monkeypatch.setenv("PANELCUT_POSTHOG_HOST", "not a host")
    assert analytics.posthog_host() == analytics.DEFAULT_HOST

    # Anything that is not a project key is rejected (never exposed publicly).
    for bad_key in ("sk_secret", "phx_abc", "phc_", "phc_bad key!", "random"):
        monkeypatch.setenv("PANELCUT_POSTHOG_KEY", bad_key)
        cfg = analytics.public_config()
        assert cfg["enabled"] is False and cfg["key"] == ""
        assert bad_key not in json.dumps(config.public_config())
    monkeypatch.setenv("PANELCUT_POSTHOG_KEY", "phc_project_key")

    monkeypatch.setenv("PANELCUT_ANALYTICS_DISABLED", "1")
    assert analytics.public_config()["enabled"] is False
    assert analytics.public_config()["key"] == ""


def test_capture_forwards_anonymous_batch_and_skips_internal(monkeypatch):
    monkeypatch.setenv("PANELCUT_POSTHOG_KEY", "phc_test")
    monkeypatch.setenv("PANELCUT_POSTHOG_HOST", "https://us.i.posthog.com")
    captured: list[tuple[str, dict, float]] = []
    monkeypatch.setattr(analytics.urllib.request, "urlopen", _fake_urlopen(captured))

    # Internal and ignored clients never queue anything.
    assert analytics.capture("job_created", "c1", {"file_kind": "pdf"}, internal=True) is False
    monkeypatch.setenv("PANELCUT_INTERNAL_CLIENT_IDS", "c-ignored, c-other")
    assert analytics.capture("job_created", "c-ignored", {"file_kind": "pdf"}) is False
    assert analytics.capture("job_created", "", {"file_kind": "pdf"}) is False

    assert analytics.capture(
        "job_created",
        "c-anon",
        {
            "file_kind": "pdf",
            "pages": 12,
            "total_megapixels": 24.123456,
            "filename": "My Secret Chapter.pdf",
            "message": "private feedback",
            "token": "secret-token",
            "ok": True,
        },
        session_id="0190-session",
    ) is True
    analytics.shutdown(timeout=3)

    assert captured, "worker did not post a batch"
    url, body, timeout = captured[0]
    assert url == "https://us.i.posthog.com/batch/"
    assert timeout == analytics.HTTP_TIMEOUT_SECONDS
    assert body["api_key"] == "phc_test"
    assert len(body["batch"]) == 1
    item = body["batch"][0]
    assert item["event"] == "job_created"
    props = item["properties"]
    assert props["distinct_id"] == "c-anon"
    assert props["$session_id"] == "0190-session"
    assert props["$process_person_profile"] is False
    assert props["$geoip_disable"] is True
    assert props["file_kind"] == "pdf" and props["pages"] == 12
    assert props["app_version"] == config.VERSION
    assert props["total_megapixels"] == pytest.approx(24.123)
    for forbidden in ("filename", "message", "token", "timestamp"):
        assert forbidden not in props
    assert "T" in item["timestamp"] and item["timestamp"].endswith("+00:00")


def test_upload_meta_parses_internal_and_analytics_session(tmp_path: Path):
    store = UploadStore(tmp_path / "uploads")
    files, options, client_id, internal, session_id = store._parse_meta({
        "files": [{"name": "chapter.pdf", "size": 10}],
        "options": {"keep_text": True},
        "client_id": "client-1",
        "internal": True,
        "analytics_session_id": "0190-abc\x00",
    })
    assert files == [{"name": "chapter.pdf", "size": 10}]
    assert options == {"merge_pages": True, "keep_text": True, "rtl": False}
    assert client_id == "client-1"
    assert internal is True
    assert session_id == "0190-abc"

    *_, internal2, session2 = store._parse_meta({
        "files": [{"name": "chapter.pdf", "size": 10}],
        "internal": "false",
    })
    assert internal2 is False and session2 is None


def _stage_pdf(mgr: JobManager, tmp_path: Path, name: str = "fixture.pdf"):
    pdf = tmp_path / name
    if not pdf.exists():
        fixtures.make_strip_pdf(pdf)
    data = pdf.read_bytes()
    upload = UploadFile(file=io.BytesIO(data), filename=name, size=len(data))
    return stage_upload([upload], {}, mgr.incoming_dir)


def _wait_terminal(manager: JobManager, job, timeout: float = 45.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = manager.get_snapshot(job.id, job.token, include_panels=True)
        if last["state"] in ("completed", "failed", "cancelled"):
            return last
        time.sleep(0.02)
    raise AssertionError(f"job did not finish: {last}")


def test_job_lifecycle_events_are_anonymous_and_internal_jobs_are_skipped(monkeypatch, tmp_path):
    monkeypatch.setenv("PANELCUT_POSTHOG_KEY", "phc_test")
    captured: list[tuple[str, dict, float]] = []
    monkeypatch.setattr(analytics.urllib.request, "urlopen", _fake_urlopen(captured))
    manager = JobManager(tmp_path / "data", janitor_interval=0.2)
    try:
        job = manager.submit_job(
            _stage_pdf(manager, tmp_path),
            "client-ext",
            analytics_session_id="0190-session",
        )
        snap = _wait_terminal(manager, job)
        assert snap["state"] == "completed"
        zip_path, _filename = manager.ensure_zip(job.id, job.token)
        assert zip_path.exists()
        analytics.shutdown(timeout=3)

        events = {}
        for _url, body, _timeout in captured:
            for item in body["batch"]:
                events.setdefault(item["event"], []).append(item["properties"])
        assert {"job_created", "job_completed"} <= set(events)
        for name in ("job_created", "job_completed"):
            props = events[name][0]
            assert props["distinct_id"] == "client-ext"
            assert props["$session_id"] == "0190-session"
            assert props["$process_person_profile"] is False
            assert "name" not in props and "filename" not in props
        assert events["job_created"][0]["file_kind"] == "pdf"
        assert events["job_created"][0]["pages"] == 1
        assert events["job_completed"][0]["panels_total"] >= 1
        # Exporting is intentionally not tracked server-side.
        assert "export_served" not in events

        before = len(captured)
        internal_job = manager.submit_job(
            _stage_pdf(manager, tmp_path, "internal.pdf"),
            "client-internal",
            internal=True,
            analytics_session_id="0190-internal",
        )
        assert _wait_terminal(manager, internal_job)["state"] == "completed"
        manager.ensure_zip(internal_job.id, internal_job.token)
        analytics.shutdown(timeout=3)
        assert len(captured) == before
    finally:
        manager.shutdown()
        analytics.shutdown(timeout=3)
