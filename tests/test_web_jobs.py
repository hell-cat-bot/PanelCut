"""Job manager tests: queueing, ETA fields, lossless edits, previews, export ZIP, TTL."""

from __future__ import annotations

import io
import sys
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pytest
from starlette.datastructures import UploadFile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixtures  # noqa: E402
from panelcut import config  # noqa: E402
from panelcut.errors import BusyError, ClientBusyError, EmptyExportError, JobNotFound  # noqa: E402
from panelcut.jobs import JobManager  # noqa: E402
from panelcut.validation import stage_upload  # noqa: E402


def upload(name: str, data: bytes) -> UploadFile:
    return UploadFile(file=io.BytesIO(data), filename=name, size=len(data))


def stage_pdf(mgr: JobManager, tmp_path: Path, name: str = "fixture.pdf", **fields) -> object:
    pdf = tmp_path / name
    if not pdf.exists():
        fixtures.make_strip_pdf(pdf)
    return stage_upload([upload(name, pdf.read_bytes())], fields, mgr.incoming_dir)


def stage_images(mgr: JobManager, tmp_path: Path, images: list[np.ndarray], **fields):
    files = []
    for i, img in enumerate(images, start=1):
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 94])
        assert ok
        files.append(upload(f"slice_{i:02d}.jpg", buf.tobytes()))
    return stage_upload(files, fields, mgr.incoming_dir)


def wait_terminal(mgr: JobManager, job, timeout: float = 45.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = mgr.get_snapshot(job.id, job.token, include_panels=True)
        if last["state"] in ("completed", "failed", "cancelled"):
            return last
        time.sleep(0.02)
    raise AssertionError(f"job did not finish: {last}")


@pytest.fixture()
def mgr(tmp_path: Path):
    manager = JobManager(tmp_path / "data", janitor_interval=0.2)
    yield manager
    manager.shutdown()


def test_pdf_job_edit_rotate_delete_restore_export(mgr: JobManager, tmp_path: Path):
    prior = mgr.speed_s_per_mp
    staged = stage_pdf(mgr, tmp_path)
    assert staged.kind == "pdf" and staged.page_count == 1
    job = mgr.submit_job(staged, "client-a")
    snap = wait_terminal(mgr, job)
    assert snap["state"] == "completed", snap
    assert snap["progress"] == 100.0 and snap["progress_int"] == 100
    assert snap["stats"]["panels_total"] == 3
    assert snap["stats"]["panels_kept"] == 3 and snap["stats"]["panels_deleted"] == 0
    assert snap["stats"]["pages"] == 1
    assert snap["download_name"] == "panelcut_fixture.zip"
    assert mgr.completed_jobs_seen == 1
    assert mgr.speed_s_per_mp != prior or prior == pytest.approx(mgr.speed_s_per_mp, rel=0.5)
    panels = snap["panels"]
    assert len(panels) == 3
    assert panels[0]["width"] == 800 and panels[0]["height"] == 962
    assert panels[0]["edited"] is False and panels[0]["deleted"] is False

    # lossless master + preview generated at finalize
    job_dir = mgr.jobs[job.id].dir
    p1 = panels[0]
    preview = mgr.preview_file(job.id, job.token, p1["id"])
    assert preview.exists() and preview.read_bytes()[:2] == b"\xff\xd8"
    img = cv2.imdecode(np.frombuffer(preview.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (962, 800)

    # crop + rotate 90 in the new frame
    res = mgr.patch_panel(job.id, job.token, p1["id"],
                          {"crop": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.8}, "rotation": 90})
    edited = res["panel"]
    assert edited["rev"] == 1 and edited["rotation"] == 90 and edited["edited"] is True
    assert (edited["width"], edited["height"]) == (770, 640)
    assert res["rev"] == 1
    pv2 = mgr.preview_file(job.id, job.token, p1["id"])
    assert pv2.name == f"p{edited['id']:04d}_r1.jpg"
    img2 = cv2.imdecode(np.frombuffer(pv2.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    assert img2.shape[:2] == (640, 770)
    # full-frame preview for the crop editor ignores crop; follows rotation (962x800)
    pv_full = mgr.preview_file(job.id, job.token, p1["id"], variant="full", rotation=90)
    img_full = cv2.imdecode(np.frombuffer(pv_full.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    assert img_full.shape[:2] == (800, 962)
    assert pv_full.name == f"p{p1['id']:04d}_full_rot90.jpg"

    # crop on panel 2 then rotation-only must transform crop coordinates
    res = mgr.patch_panel(job.id, job.token, panels[1]["id"],
                          {"crop": {"x": 0.1, "y": 0.2, "w": 0.5, "h": 0.3}})
    assert (res["panel"]["width"], res["panel"]["height"]) == (400, 334)
    res = mgr.patch_panel(job.id, job.token, panels[1]["id"], {"rotation": 90})
    p2 = res["panel"]
    assert p2["crop"] == {"x": 0.5, "y": 0.1, "w": 0.3, "h": 0.5}
    assert (p2["width"], p2["height"]) == (334, 400)

    # delete panel 2 (preview rev stays; job rev bumps) + export
    pv_before = mgr.preview_file(job.id, job.token, p2["id"])
    res = mgr.patch_panel(job.id, job.token, p2["id"], {"deleted": True})
    assert res["panel"]["deleted"] is True and res["panel"]["rev"] == 2  # crop + rotation
    assert res["stats"]["panels_kept"] == 2 and res["stats"]["panels_deleted"] == 1
    assert mgr.preview_file(job.id, job.token, p2["id"]) == pv_before

    zip_path, filename = mgr.ensure_zip(job.id, job.token)
    assert filename == "panelcut_fixture.zip" and zip_path.exists()
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        assert names == {"page_001_panel_001.jpg", "page_001_panel_003.jpg", "manifest.json"}
        jpg = zf.read("page_001_panel_001.jpg")
        arr = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
        assert arr.shape[:2] == (640, 770)
        import json
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["quality"] == 95
        assert len(manifest["panels"]) == 2
        assert manifest["panels"][0]["edited"] is True
        assert manifest["panels"][0]["crop"] == {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.8}
        assert manifest["panels"][0]["rotation"] == 90
        assert manifest["pdf"] == "fixture.pdf"

    # cached at this revision
    cached_zip, _ = mgr.ensure_zip(job.id, job.token)
    assert cached_zip == zip_path

    # restore-all brings panel 2 back; export rebuilds with 3 panels
    restored = mgr.restore_all(job.id, job.token)
    assert restored["stats"]["panels_kept"] == 3 and restored["stats"]["panels_deleted"] == 0
    zip2, _ = mgr.ensure_zip(job.id, job.token)
    with zipfile.ZipFile(zip2) as zf:
        assert set(zf.namelist()) == {
            "page_001_panel_001.jpg", "page_001_panel_002.jpg",
            "page_001_panel_003.jpg", "manifest.json",
        }
    assert zip2 != zip_path
    assert not zip_path.exists()  # old revision cleaned

    # deleting everything disables export
    for p in mgr.jobs[job.id].panels:
        mgr.patch_panel(job.id, job.token, p.id, {"deleted": True})
    with pytest.raises(EmptyExportError):
        mgr.ensure_zip(job.id, job.token)

    # auth failures never leak whether an id exists
    with pytest.raises(JobNotFound):
        mgr.get_snapshot(job.id, "wrong-token")
    with pytest.raises(JobNotFound):
        mgr.get_snapshot("missing", job.token)
    with pytest.raises(JobNotFound):
        mgr.get_snapshot(job.id, "tökén-with-unicode")


def test_ordered_images_merge_like_pages(mgr: JobManager, tmp_path: Path):
    pages = fixtures.make_merged_images()
    staged = stage_images(mgr, tmp_path, pages)
    assert staged.kind == "images" and staged.page_count == 2
    job = mgr.submit_job(staged, "client-images")
    snap = wait_terminal(mgr, job)
    assert snap["state"] == "completed", snap
    assert snap["kind"] == "images" and snap["name"] == "2 images"
    assert snap["stats"]["panels_total"] == 3
    assert snap["stats"]["merged_scenes"] == 1
    assert snap["download_name"] == "panelcut_2_images.zip"
    merged = [p for p in snap["panels"] if p["merged"]]
    assert len(merged) == 1 and len(merged[0]["segments"]) == 2
    # original rasters were created from the ordered image inputs
    originals = sorted((mgr.jobs[job.id].dir / "original").glob("*.png"))
    assert len(originals) == 3
    zip_path, _name = mgr.ensure_zip(job.id, job.token)
    with zipfile.ZipFile(zip_path) as zf:
        assert "page_001_panel_002.jpg" in zf.namelist()


def test_queue_capacity_client_limit_positions_and_cancel(tmp_path: Path):
    manager = JobManager(tmp_path / "q", queue_capacity=2, start_threads=False)
    try:
        pdf_path = fixtures.make_classic_pdf(tmp_path / "classic.pdf")
        raw = pdf_path.read_bytes()

        def submit(client: str, sink: str):
            staged = stage_upload([upload("classic.pdf", raw)], {}, manager.incoming_dir)
            return manager.submit_job(staged, client)

        a = submit("client-1", "a")
        b = submit("client-2", "b")
        snap_a = manager.get_snapshot(a.id, a.token, include_panels=False)
        snap_b = manager.get_snapshot(b.id, b.token, include_panels=False)
        assert snap_a["state"] == "queued" and snap_a["queue_position"] == 1
        assert snap_b["queue_position"] == 2
        # With no active worker in this unit test, A starts immediately (wait 0)
        # while B waits for A's full estimated duration.
        assert snap_a["wait_seconds"] == 0
        assert snap_b["wait_seconds"] > 0
        assert snap_b["eta_seconds"] > snap_b["wait_seconds"]
        assert snap_a["eta_seconds"] > 0
        assert snap_a["progress"] == 0.0

        # queue full -> retryable busy with ETA; staged files are cleaned
        staged_c = stage_upload([upload("classic.pdf", raw)], {}, manager.incoming_dir)
        c_dir = staged_c.dir
        with pytest.raises(BusyError) as excinfo:
            manager.submit_job(staged_c, "client-3")
        assert excinfo.value.status_code == 503
        assert excinfo.value.extra["retryable"] is True
        assert excinfo.value.extra["eta_seconds"] > 0
        assert not c_dir.exists()

        # same client already has a queued job -> client_busy
        staged_d = stage_upload([upload("classic.pdf", raw)], {}, manager.incoming_dir)
        d_dir = staged_d.dir
        with pytest.raises(ClientBusyError) as cexc:
            manager.submit_job(staged_d, "client-1")
        assert cexc.value.extra["job_id"] == a.id
        assert cexc.value.extra["eta_seconds"] > 0
        assert not d_dir.exists()

        # cancelling the queued job shifts B to the front
        cancelled = manager.cancel_job(a.id, a.token)
        assert cancelled["state"] == "cancelled"
        assert not manager.jobs[a.id].dir.exists()
        snap_b = manager.get_snapshot(b.id, b.token, include_panels=False)
        assert snap_b["queue_position"] == 1
        # client-1 can submit again now
        staged_e = stage_upload([upload("classic.pdf", raw)], {}, manager.incoming_dir)
        e = manager.submit_job(staged_e, "client-1")
        assert e.state == "queued"
    finally:
        manager.shutdown()


def test_janitor_expires_idle_jobs_and_deletes_files(mgr: JobManager, tmp_path: Path):
    staged = stage_pdf(mgr, tmp_path)
    job = mgr.submit_job(staged, "expiry-client")
    snap = wait_terminal(mgr, job)
    assert snap["state"] == "completed"
    job_dir = mgr.jobs[job.id].dir
    assert job_dir.exists()
    # not expired initially
    assert mgr.cleanup_expired() == 0
    mgr.jobs[job.id].last_access = time.time() - mgr.job_idle_ttl - 5
    assert mgr.cleanup_expired() == 1
    assert not job_dir.exists()
    with pytest.raises(JobNotFound):
        mgr.get_snapshot(job.id, job.token)
