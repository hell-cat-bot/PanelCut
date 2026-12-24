"""In-process job queue + worker for PanelCut on Streamlit Community Cloud Free.

One daemon worker processes one job at a time (protecting the 2-core / 2.7 GB
container); up to ``queue_capacity`` jobs wait in FIFO order.  Job state lives
in memory and on the container's ephemeral temp disk; a janitor removes
expired jobs and their files.
"""

from __future__ import annotations

import copy
import ctypes
import gc
import hmac
import logging
import math
import os
import re
import secrets
import shutil
import sys
import threading
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import analytics, config, media, posthog_logs
from .errors import (
    ApiError,
    BusyError,
    ClientBusyError,
    EmptyExportError,
    JobNotFound,
    PanelNotFound,
    ValidationError,
)
from .validation import StagedUpload
from .uploads import UploadStore

try:  # repo-root import
    from pipeline import ExtractionCancelled, Options, extract_sequence
    from pdf_source import iter_pages
except ImportError:  # package import
    from manhwa_extractor.pipeline import ExtractionCancelled, Options, extract_sequence
    from manhwa_extractor.pdf_source import iter_pages

logger = logging.getLogger("panelcut.jobs")

TERMINAL_STATES = ("completed", "failed", "cancelled")


class _JobFailure(Exception):
    """A user-presentable processing failure."""

    def __init__(self, message: str, code: str = "extraction_failed"):
        super().__init__(message)
        self.message = message
        self.code = code


def _now() -> float:
    return time.time()


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _safe_stem(name: str) -> str:
    stem = Path(name).stem if name else "chapter"
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-")
    return (stem[:60] or "chapter")


def _normalize_client_id(raw: Any) -> str:
    text = "".join(ch for ch in str(raw or "") if ch.isprintable())[:96]
    return text or f"anon-{uuid.uuid4().hex}"


def _load_image_bgr(path: Path) -> np.ndarray:
    """Decode an uploaded image with EXIF orientation + alpha compositing."""
    with Image.open(path) as im:
        im.load()
        try:
            im = ImageOps.exif_transpose(im)
        except Exception:
            pass
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            bg.alpha_composite(rgba)
            rgb = bg.convert("RGB")
        else:
            rgb = im.convert("RGB")
        arr = np.asarray(rgb)
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


@dataclass
class PanelState:
    id: int
    file: str
    page: int
    panel: int
    bbox: list[int]
    orig_width: int
    orig_height: int
    width: int
    height: int
    merged: bool = False
    segments: list[dict[str, Any]] = field(default_factory=list)
    reason: str = "artwork"
    crop: dict[str, float] = field(default_factory=lambda: dict(media.FULL_CROP))
    rotation: int = 0
    deleted: bool = False
    rev: int = 0
    # Logical name of the PNG master this panel renders from.  Normally equal to
    # ``file``; duplicates point at the same master while owning a unique export
    # name (``<base>_1.jpg``, ``<base>_2.jpg`` ...).
    master: str = ""
    copy_base: str | None = None
    copy_no: int | None = None

    def is_edited(self) -> bool:
        return self.rotation % 360 != 0 or not media.is_full_crop(self.crop)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "file": self.file,
            "master": self.master or self.file,
            "page": self.page,
            "panel": self.panel,
            "bbox": list(self.bbox),
            "width": self.width,
            "height": self.height,
            "orig_width": self.orig_width,
            "orig_height": self.orig_height,
            "merged": bool(self.merged),
            "segments": self.segments,
            "reason": self.reason,
            "crop": dict(self.crop),
            "rotation": self.rotation,
            "deleted": self.deleted,
            "rev": self.rev,
            "edited": self.is_edited(),
            "copy": self.copy_no,
        }


@dataclass
class Job:
    id: str
    token: str
    client_id: str
    name: str
    kind: str
    page_count: int
    total_pixels: int
    work_units: float
    options: Options
    options_dict: dict[str, Any]
    dir: Path
    input_rels: list[str]
    file_names: list[str]
    total_bytes: int
    export_filename: str
    created_at: float
    queued_at: float
    updated_at: float
    last_access: float
    plans: list[dict[str, Any]] = field(default_factory=list)
    internal: bool = False
    analytics_session_id: str | None = None
    state: str = "queued"
    phase: str = "queued"
    cancel_requested: bool = False
    error: str | None = None
    error_code: str | None = None
    started_at: float | None = None
    extract_started_at: float | None = None
    finalize_started_at: float | None = None
    completed_at: float | None = None
    done_units: float = 0.0
    pages_done: int = 0
    current_page: int = 0
    finalize_total: int = 0
    finalize_done: int = 0
    panels: list[PanelState] = field(default_factory=list)
    dropped: list[dict[str, Any]] = field(default_factory=list)
    stats_static: dict[str, Any] = field(default_factory=dict)
    extraction_seconds: float = 0.0
    total_duration: float = 0.0
    rev: int = 0
    zip_rev: int | None = None
    zip_path: Path | None = None
    dir_exists: bool = True
    export_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


class JobManager:
    """Single-worker FIFO job manager with ETA estimation and TTL cleanup."""

    def __init__(
        self,
        data_dir: str | Path | None = None,
        *,
        queue_capacity: int = config.QUEUE_CAPACITY,
        max_active_per_client: int = config.MAX_ACTIVE_PER_CLIENT,
        job_idle_ttl: float = config.JOB_IDLE_TTL_SECONDS,
        job_max_ttl: float = config.JOB_MAX_TTL_SECONDS,
        max_completed_jobs: int = config.MAX_COMPLETED_JOBS,
        janitor_interval: float = config.JANITOR_INTERVAL_SECONDS,
        speed_prior: float = config.SPEED_PRIOR_S_PER_MP,
        start_threads: bool = True,
    ):
        self.data_dir = Path(data_dir) if data_dir is not None else config.get_data_dir()
        self.jobs_dir = self.data_dir / "jobs"
        self.incoming_dir = self.data_dir / "incoming"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.uploads = UploadStore(self.data_dir / "uploads")
        self.queue_capacity = int(queue_capacity)
        self.max_active_per_client = int(max_active_per_client)
        self.job_idle_ttl = float(job_idle_ttl)
        self.job_max_ttl = float(job_max_ttl)
        self.max_completed_jobs = int(max_completed_jobs)
        self.janitor_interval = float(janitor_interval)

        self.lock = threading.RLock()
        self.cv = threading.Condition(self.lock)
        self.jobs: dict[str, Job] = {}
        self.queue: list[str] = []
        self.active_id: str | None = None

        self.speed_s_per_mp = _clamp(float(speed_prior), config.SPEED_MIN_S_PER_MP, config.SPEED_MAX_S_PER_MP)
        self.completed_jobs_seen = 0
        self._feedback_hits: dict[str, list[float]] = {}

        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._worker_loop, name="panelcut-worker", daemon=True)
        self._janitor = threading.Thread(target=self._janitor_loop, name="panelcut-janitor", daemon=True)

        self._cleanup_orphans()
        if start_threads:
            self.start()

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        if not self._worker.is_alive():
            self._worker.start()
        if not self._janitor.is_alive():
            self._janitor.start()

    def shutdown(self) -> None:
        self._stop.set()
        with self.cv:
            self.cv.notify_all()
        for thread in (self._worker, self._janitor):
            if thread.is_alive() and thread is not threading.current_thread():
                thread.join(timeout=3.0)

    def _cleanup_orphans(self) -> None:
        """Fresh process = no in-memory jobs; remove dirs left by a prior process."""
        for root in (self.jobs_dir, self.incoming_dir):
            try:
                for child in root.iterdir():
                    if child.is_dir():
                        shutil.rmtree(child, ignore_errors=True)
                    else:
                        try:
                            child.unlink()
                        except OSError:
                            pass
            except OSError:
                logger.warning("could not clean %s", root, exc_info=True)

    # ------------------------------------------------------------------ helpers (lock held)
    def _auth_locked(self, job_id: str, token: str | None) -> Job:
        job = self.jobs.get(str(job_id))
        if job is None or not token:
            raise JobNotFound()
        try:
            ok = hmac.compare_digest(str(token).encode("utf-8"), job.token.encode("utf-8"))
        except Exception:
            ok = False
        if not ok:
            raise JobNotFound()
        return job

    def _find_panel_locked(self, job: Job, panel_id: Any) -> PanelState:
        try:
            pid = int(panel_id)
        except (TypeError, ValueError):
            raise PanelNotFound()
        for panel in job.panels:
            if panel.id == pid:
                return panel
        raise PanelNotFound()

    def _dynamic_stats_locked(self, job: Job) -> dict[str, Any]:
        kept = sum(1 for p in job.panels if not p.deleted)
        deleted = sum(1 for p in job.panels if p.deleted)
        edited = sum(1 for p in job.panels if p.is_edited() and not p.deleted)
        stats = dict(job.stats_static)
        stats.update({
            "panels_kept": kept,
            "panels_deleted": deleted,
            "panels_edited": edited,
            "total_bytes": job.total_bytes,
            "total_pixels": job.total_pixels,
            "duration_seconds": round(job.total_duration, 2) if job.completed_at else 0,
        })
        return stats

    @staticmethod
    def _expected_panels_locked(page_count: int) -> float:
        """Rough panel-count prior used to price the preview-finalizing phase."""
        guess = int(round(max(1, page_count) * config.EXPECTED_PANELS_PER_PAGE))
        return float(max(1, min(config.MAX_EXPECTED_PANELS, guess)))

    def _finalize_estimate_locked(self, page_count: int, *, queued_slack: bool = False) -> float:
        est = (config.FINALIZE_BASE_SECONDS
               + config.FINALIZE_PER_PANEL_SECONDS * self._expected_panels_locked(page_count))
        if queued_slack:
            est += config.FINALIZE_QUEUE_SLACK_SECONDS
        return est

    def _full_job_estimate_locked(self, job: Job) -> float:
        extract = max(1.0, job.work_units * self.speed_s_per_mp)
        return extract + self._finalize_estimate_locked(job.page_count, queued_slack=True)

    def _speed_for_job_locked(self, job: Job | None, now: float) -> float:
        base = self.speed_s_per_mp
        if (job is not None and job.state == "processing" and job.phase == "extracting"
                and job.extract_started_at is not None
                and job.done_units >= config.SPEED_BLEND_MIN_MP):
            elapsed = max(0.05, now - job.extract_started_at)
            own = _clamp(elapsed / max(job.done_units, 0.1),
                         config.SPEED_MIN_S_PER_MP, config.SPEED_MAX_S_PER_MP)
            weight = min(0.65, job.done_units / 80.0)
            return base * (1.0 - weight) + own * weight
        return base

    def _remaining_active_locked(self, job: Job, now: float) -> float:
        if job.state != "processing":
            return 0.0
        if job.phase == "finalizing":
            frac = job.finalize_done / max(1, job.finalize_total)
            est_finalize = 0.25
            if job.finalize_total > 1 or job.panels:
                est_finalize = (config.FINALIZE_BASE_SECONDS
                                + config.FINALIZE_PER_PANEL_SECONDS * max(1, job.finalize_total) + 0.3)
            return max(0.25, est_finalize * (1.0 - min(1.0, frac)))
        speed = self._speed_for_job_locked(job, now)
        remaining_units = max(0.0, job.work_units - job.done_units)
        finalize_est = self._finalize_estimate_locked(job.page_count)
        return remaining_units * speed + finalize_est

    def _queue_wait_locked(self, job: Job, now: float) -> tuple[float, int | None]:
        try:
            idx = self.queue.index(job.id)
        except ValueError:
            return 0.0, None
        wait = 0.0
        if self.active_id is not None:
            active = self.jobs.get(self.active_id)
            if active is not None and active.state == "processing":
                wait += self._remaining_active_locked(active, now)
        for qid in self.queue[:idx]:
            qjob = self.jobs.get(qid)
            if qjob is not None and qjob.state == "queued":
                wait += self._full_job_estimate_locked(qjob)
        return wait, idx + 1

    def _busy_eta_locked(self, now: float) -> float:
        """Seconds until the queue fully drains (used for 'server busy' ETA)."""
        total = 0.0
        if self.active_id is not None:
            active = self.jobs.get(self.active_id)
            if active is not None and active.state == "processing":
                total += self._remaining_active_locked(active, now)
        for qid in self.queue:
            qjob = self.jobs.get(qid)
            if qjob is not None and qjob.state == "queued":
                total += self._full_job_estimate_locked(qjob)
        return total

    def _progress_locked(self, job: Job) -> float:
        if job.state == "completed":
            return 100.0
        if job.state == "queued":
            return 0.0
        if job.phase == "finalizing":
            frac = job.finalize_done / max(1, job.finalize_total)
            return min(99.4, 93.0 + 6.4 * frac)
        if job.work_units > 0:
            frac = _clamp(job.done_units / job.work_units, 0.0, 1.0)
        else:
            frac = 0.0
        return min(93.0, 2.0 + 91.0 * frac)

    def _phase_label_locked(self, job: Job) -> str:
        if job.state == "queued":
            return "Waiting for the cutting table"
        if job.state == "processing":
            if job.cancel_requested:
                return "Cancelling after the current page"
            if job.phase == "finalizing":
                return "Rendering previews"
            page = job.current_page or min(job.page_count, job.pages_done + 1)
            return f"Extracting panels. Page {page} of {job.page_count}"
        if job.state == "completed":
            return "Ready to review"
        if job.state == "cancelled":
            return "Cancelled"
        return "Extraction failed"

    def _snapshot_locked(self, job: Job, include_panels: bool = False, now: float | None = None) -> dict[str, Any]:
        now = now or _now()
        progress = self._progress_locked(job)
        eta = 0.0
        wait = 0.0
        queue_position: int | None = None
        if job.state == "queued":
            wait, queue_position = self._queue_wait_locked(job, now)
            eta = wait + self._full_job_estimate_locked(job)
        elif job.state == "processing":
            eta = self._remaining_active_locked(job, now)
        elapsed = 0.0
        if job.started_at is not None:
            end = job.completed_at if job.completed_at is not None else now
            elapsed = max(0.0, end - job.started_at)

        progress_int = 100 if job.state == "completed" else max(0, min(99, int(math.floor(progress))))
        snap: dict[str, Any] = {
            "id": job.id,
            "name": job.name,
            "kind": job.kind,
            "state": job.state,
            "progress": round(progress, 2),
            "progress_int": progress_int,
            "eta_seconds": int(round(max(0.0, eta))),
            "wait_seconds": int(round(max(0.0, wait))),
            "queue_position": queue_position,
            "queue_length": len(self.queue),
            "queue_capacity": self.queue_capacity,
            "elapsed_seconds": round(elapsed, 1),
            "phase": job.phase,
            "phase_label": self._phase_label_locked(job),
            "pages_done": job.pages_done,
            "pages_total": job.page_count,
            "current_page": job.current_page,
            "panels_total": len(job.panels) if job.state == "completed" else 0,
            "cancel_requested": bool(job.cancel_requested),
            "created_at": round(job.created_at, 3),
            "started_at": round(job.started_at, 3) if job.started_at else None,
            "completed_at": round(job.completed_at, 3) if job.completed_at else None,
            "download_name": job.export_filename,
            "rev": job.rev,
            "options": dict(job.options_dict),
            "error": ({"code": job.error_code or "extraction_failed", "message": job.error}
                      if job.error else None),
            "stats": self._dynamic_stats_locked(job) if job.state == "completed" else None,
        }
        if include_panels and job.state == "completed":
            snap["panels"] = [p.to_dict() for p in job.panels]
        return snap

    # ------------------------------------------------------------------ public API
    def submit_job(
        self,
        staged: StagedUpload,
        client_id: str | None = None,
        *,
        internal: bool = False,
        analytics_session_id: str | None = None,
    ) -> Job:
        """Admit a validated upload into the queue or raise BusyError/ClientBusyError."""
        client = _normalize_client_id(client_id)
        now = _now()
        job_id = uuid.uuid4().hex[:16]
        token = secrets.token_urlsafe(32)
        export_filename = f"panelcut_{_safe_stem(staged.name)}.zip"
        plan_units = [max(1.0, float(p["pixels"])) / 1_000_000.0 for p in staged.plans]
        work_units = float(sum(plan_units))
        with self.cv:
            # 1) one active job per browser client
            for existing in self.jobs.values():
                if existing.client_id == client and existing.state in ("queued", "processing"):
                    if existing.state == "queued":
                        wait, _pos = self._queue_wait_locked(existing, now)
                        eta = wait + self._full_job_estimate_locked(existing)
                    else:
                        eta = self._remaining_active_locked(existing, now)
                    shutil.rmtree(staged.dir, ignore_errors=True)
                    raise ClientBusyError(existing.id, eta)
            # 2) queue capacity
            if len(self.queue) >= self.queue_capacity:
                own_est = (max(1.0, work_units * self.speed_s_per_mp)
                           + self._finalize_estimate_locked(len(staged.plans), queued_slack=True))
                eta = self._busy_eta_locked(now) + own_est
                shutil.rmtree(staged.dir, ignore_errors=True)
                raise BusyError(
                    "PanelCut is handling a full queue right now. All "
                    f"{self.queue_capacity} waiting spots are taken. "
                    "Your files are still here; try again in a moment.",
                    eta,
                )
            dest = self.jobs_dir / job_id
            staged.dir.rename(dest)
            job = Job(
                id=job_id,
                token=token,
                client_id=client,
                name=staged.name,
                kind=staged.kind,
                page_count=staged.page_count,
                total_pixels=staged.total_pixels,
                work_units=work_units,
                options=staged.options,
                options_dict=dict(staged.options_dict),
                dir=dest,
                input_rels=[Path(sf.path).name for sf in staged.files],
                file_names=[sf.name for sf in staged.files],
                total_bytes=staged.total_bytes,
                export_filename=export_filename,
                internal=bool(internal),
                analytics_session_id=analytics_session_id,
                created_at=now,
                queued_at=now,
                updated_at=now,
                last_access=now,
                plans=list(staged.plans),
            )
            self.jobs[job_id] = job
            self.queue.append(job_id)
            queue_position = len(self.queue)
            self.cv.notify_all()
        analytics.capture(
            "job_created",
            job.client_id,
            {
                "file_kind": job.kind,
                "pages": job.page_count,
                "total_bytes": job.total_bytes,
                "total_megapixels": job.total_pixels / 1_000_000.0,
                "merge_pages": bool(job.options_dict.get("merge_pages", True)),
                "keep_text": bool(job.options_dict.get("keep_text", False)),
                "rtl": bool(job.options_dict.get("rtl", False)),
                "queue_position": queue_position,
            },
            session_id=job.analytics_session_id,
            internal=job.internal,
        )
        posthog_logs.job_log(
            logging.INFO, "panelcut job queued", job, queue_position=queue_position
        )
        return job

    def health(self) -> dict[str, Any]:
        with self.cv:
            now = _now()
            active = self.jobs.get(self.active_id) if self.active_id else None
            active_eta = 0.0
            if active is not None and active.state == "processing":
                active_eta = self._remaining_active_locked(active, now)
            return {
                "status": "ok",
                "active": bool(active is not None and active.state == "processing"),
                "queued": len(self.queue),
                "queue_capacity": self.queue_capacity,
                "active_eta_seconds": int(round(max(0.0, active_eta))),
                "drain_eta_seconds": int(round(max(0.0, self._busy_eta_locked(now)))),
            }

    def get_snapshot(self, job_id: str, token: str | None, *, include_panels: bool = True,
                     touch: bool = True) -> dict[str, Any]:
        with self.cv:
            job = self._auth_locked(job_id, token)
            now = _now()
            if touch:
                job.last_access = now
            return self._snapshot_locked(job, include_panels=include_panels, now=now)

    def cancel_job(self, job_id: str, token: str | None) -> dict[str, Any]:
        cleanup_dir: Path | None = None
        cancelled_job: Job | None = None
        cancelled_at = 0.0
        with self.cv:
            job = self._auth_locked(job_id, token)
            now = _now()
            job.last_access = now
            if job.state == "queued":
                if job.id in self.queue:
                    self.queue.remove(job.id)
                job.state = "cancelled"
                job.phase = "cancelled"
                job.completed_at = now
                job.updated_at = now
                job.dir_exists = False
                cleanup_dir = job.dir
                cancelled_job = job
                cancelled_at = now
                self.cv.notify_all()
            elif job.state == "processing":
                job.cancel_requested = True
                job.updated_at = now
            snap = self._snapshot_locked(job, include_panels=False, now=now)
        if cleanup_dir is not None:
            shutil.rmtree(cleanup_dir, ignore_errors=True)
        if cancelled_job is not None:
            analytics.capture(
                "job_cancelled",
                cancelled_job.client_id,
                {
                    "file_kind": cancelled_job.kind,
                    "pages": cancelled_job.page_count,
                    "stage": "queued",
                    "queue_wait_seconds": max(0.0, cancelled_at - cancelled_job.queued_at),
                    "processing_seconds": 0.0,
                },
                session_id=cancelled_job.analytics_session_id,
                internal=cancelled_job.internal,
            )
            posthog_logs.job_log(
                logging.INFO, "panelcut job cancelled", cancelled_job, stage="queued"
            )
        return snap

    def preview_file(self, job_id: str, token: str | None, panel_id: Any,
                     rev: int | None = None, variant: str = "panel",
                     rotation: Any = None) -> Path:
        """Return a preview JPEG path.

        ``variant="panel"`` (default): current crop + rotation, versioned by ``panel.rev``.
        ``variant="full"``: uncropped panel at ``rotation`` (defaults to current rotation),
        used by the crop editor so a crop is always applied to the full artwork frame.
        """
        if variant not in ("panel", "full"):
            raise ValidationError("Unknown preview variant.", code="bad_request")
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = _now()
            if job.state != "completed" or not job.dir_exists:
                raise JobNotFound("Panel previews are only available for a finished job.")
            panel = self._find_panel_locked(job, panel_id)
            job_dir = job.dir
            data = panel.to_dict()
            if variant == "full":
                rot = media.normalize_rotation(rotation if rotation not in (None, "") else panel.rotation)
                target = media.full_preview_path(job_dir, panel.id, rot)
                data["rotation"] = rot
                data["crop"] = dict(media.FULL_CROP)
                return target if target.exists() else media.build_full_preview(job_dir, data, rot)
            target = media.preview_path(job_dir, panel.id, panel.rev)
        # Build outside the lock if missing (idempotent, versioned path).
        if not target.exists():
            target = media.build_preview(job_dir, data)
        return target

    def patch_panel(self, job_id: str, token: str | None, panel_id: Any,
                    payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValidationError("Send a JSON object to update a panel.", code="bad_request")
        now = _now()
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = now
            if job.state != "completed":
                raise ApiError("This job isn’t ready for editing yet.", code="not_ready", status_code=409)
            panel = self._find_panel_locked(job, panel_id)
            old_rot = panel.rotation
            old_crop = dict(panel.crop)
            if "rotation" in payload:
                new_rot = media.normalize_rotation(payload["rotation"])
            else:
                new_rot = old_rot
            delta = (new_rot - old_rot) % 360
            if "crop" in payload:
                # Coordinates are interpreted in the frame of new_rot.
                new_crop = media.validate_crop(payload["crop"])
            elif delta:
                new_crop = media.transform_crop_for_rotation(old_crop, delta)
            else:
                new_crop = old_crop
            if "deleted" in payload:
                if not isinstance(payload["deleted"], bool):
                    raise ValidationError("deleted must be true or false.", code="bad_request")
                new_deleted = payload["deleted"]
            else:
                new_deleted = panel.deleted

            geo_changed = (new_rot != old_rot) or (new_crop != old_crop)
            del_changed = new_deleted != panel.deleted
            changed = geo_changed or del_changed
            data_to_preview: dict[str, Any] | None = None
            if changed:
                panel.rotation = new_rot
                panel.crop = dict(new_crop)
                panel.deleted = new_deleted
                panel.width, panel.height = media.output_dims(
                    panel.orig_width, panel.orig_height, new_rot, new_crop)
                if geo_changed:
                    panel.rev += 1
                    data_to_preview = panel.to_dict()
                job.rev += 1
                job.updated_at = now
            job_dir = job.dir
            pid = panel.id
            job_id_local = job.id

        if data_to_preview is not None:
            # Regenerate preview outside the manager lock so other requests stay responsive.
            try:
                media.build_preview(job_dir, data_to_preview)
            except Exception:
                logger.warning("preview regeneration failed for job %s panel %s", job_id_local, pid, exc_info=True)

        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = _now()
            panel = self._find_panel_locked(job, panel_id)
            return {
                "panel": panel.to_dict(),
                "rev": job.rev,
                "stats": self._dynamic_stats_locked(job),
            }

    def duplicate_panel(self, job_id: str, token: str | None, panel_id: Any) -> dict[str, Any]:
        """Insert an identical copy right after the source panel.

        The copy renders from the same lossless PNG master but gets its own
        export name and edit state.  The first time a panel is duplicated the
        group is numbered ``<base>_1`` (the source), ``<base>_2`` (first copy),
        ``<base>_3`` ... so every file in the ZIP stays unique.
        """
        now = _now()
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = now
            if job.state != "completed":
                raise ApiError("This job isn’t ready for editing yet.", code="not_ready", status_code=409)
            src = self._find_panel_locked(job, panel_id)
            if src.deleted:
                raise ApiError("Restore this panel before duplicating it.", code="panel_deleted", status_code=409)
            master = src.master or src.file
            base = Path(master).stem
            src.master = master
            if src.copy_base is None:
                src.copy_base = base
                src.copy_no = 1
                src.file = f"{base}_1.jpg"
            group = [p for p in job.panels if p.copy_base == base]
            new_no = max((p.copy_no or 0) for p in group) + 1
            used = {p.file for p in job.panels}
            while f"{base}_{new_no}.jpg" in used or new_no in {p.copy_no for p in group}:
                new_no += 1
            new_panel = PanelState(
                id=max((p.id for p in job.panels), default=0) + 1,
                file=f"{base}_{new_no}.jpg",
                master=master,
                page=src.page,
                panel=src.panel,
                bbox=list(src.bbox),
                orig_width=src.orig_width,
                orig_height=src.orig_height,
                width=src.width,
                height=src.height,
                merged=src.merged,
                segments=copy.deepcopy(src.segments),
                reason=src.reason,
                crop=dict(src.crop),
                rotation=src.rotation,
                deleted=False,
                rev=0,
                copy_base=base,
                copy_no=new_no,
            )
            job.panels.insert(job.panels.index(src) + 1, new_panel)
            job.rev += 1
            job.updated_at = now
            return {
                "panels": [p.to_dict() for p in job.panels],
                "new_panel_id": new_panel.id,
                "rev": job.rev,
                "stats": self._dynamic_stats_locked(job),
            }

    def prepare_feedback(self, job_id: str, token: str | None, payload: Any) -> dict[str, Any]:
        """Validate + rate-limit an anonymous feedback note tied to a finished job."""
        if not isinstance(payload, dict):
            raise ValidationError("Send a JSON object with your feedback.", code="bad_feedback")
        raw_cat = payload.get("category", "other")
        if not isinstance(raw_cat, str) or raw_cat not in config.FEEDBACK_CATEGORIES:
            raise ValidationError("Choose a feedback category.", code="bad_feedback")
        raw_msg = payload.get("message", "")
        if not isinstance(raw_msg, str):
            raise ValidationError("Feedback must be text.", code="bad_feedback")
        text = raw_msg.replace("\r\n", "\n").replace("\r", "\n")
        text = "".join(ch for ch in text if ch in ("\n", "\t") or ord(ch) >= 32)
        text = "\n".join(line.rstrip() for line in text.split("\n"))
        text = re.sub(r"\n{4,}", "\n\n\n", text).strip()
        if len(text) < 4:
            raise ValidationError("Write a little more so the feedback is useful (at least 4 characters).", code="bad_feedback")
        if len(text) > config.FEEDBACK_MAX_CHARS:
            raise ValidationError(
                f"Feedback is limited to {config.FEEDBACK_MAX_CHARS} characters. Trim it a little and try again.",
                code="bad_feedback",
            )
        now = _now()
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = now
            if job.state != "completed":
                raise ApiError("Feedback opens once your chapter has been cut.", code="not_ready", status_code=409)
            hits = [t for t in self._feedback_hits.get(job.id, []) if now - t < config.FEEDBACK_RATE_WINDOW_SECONDS]
            if len(hits) >= config.FEEDBACK_RATE_LIMIT:
                raise ApiError(
                    "You’ve sent a few notes already. Give it a few minutes before sending more.",
                    code="feedback_rate_limited",
                    status_code=429,
                )
            hits.append(now)
            self._feedback_hits[job.id] = hits
            if len(self._feedback_hits) > 64:
                for jid in list(self._feedback_hits):
                    live = [t for t in self._feedback_hits[jid] if now - t < config.FEEDBACK_RATE_WINDOW_SECONDS]
                    if live:
                        self._feedback_hits[jid] = live
                    else:
                        self._feedback_hits.pop(jid, None)
        return {"category": raw_cat, "message": text}

    def restore_all(self, job_id: str, token: str | None) -> dict[str, Any]:
        now = _now()
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = now
            if job.state != "completed":
                raise ApiError("This job isn’t ready for editing yet.", code="not_ready", status_code=409)
            changed = 0
            for panel in job.panels:
                if panel.deleted:
                    panel.deleted = False
                    changed += 1
            if changed:
                job.rev += 1
                job.updated_at = now
            return {
                "panels": [p.to_dict() for p in job.panels],
                "rev": job.rev,
                "stats": self._dynamic_stats_locked(job),
            }

    def get_panel_file(self, job_id: str, token: str | None, panel_id: Any) -> tuple[Path, str]:
        """Return (original PNG master path, download filename)."""
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = _now()
            if job.state != "completed" or not job.dir_exists:
                raise JobNotFound()
            panel = self._find_panel_locked(job, panel_id)
            path = media.original_path(job.dir, panel.master or panel.file)
            return path, panel.file

    def _zip_manifest_locked(self, job: Job, panels: list[dict[str, Any]]) -> dict[str, Any]:
        out_panels: list[dict[str, Any]] = []
        for p in panels:
            if p.get("deleted"):
                continue
            entry: dict[str, Any] = {
                "file": p["file"],
                "page": p["page"],
                "panel": p["panel"],
                "bbox": p["bbox"],
                "width": p["width"],
                "height": p["height"],
                "reason": p["reason"],
            }
            if p.get("merged"):
                entry["merged"] = True
                entry["segments"] = p.get("segments", [])
            if p.get("edited"):
                entry["edited"] = True
                entry["crop"] = p["crop"]
                entry["rotation"] = p["rotation"]
            out_panels.append(entry)
        return {
            "pdf": job.name,
            "pages": job.page_count,
            "quality": config.EXPORT_QUALITY,
            "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "options": dict(job.options_dict),
            "panels": out_panels,
            "dropped": job.dropped,
        }

    def ensure_zip(self, job_id: str, token: str | None) -> tuple[Path, str]:
        """Build (or reuse) a ZIP at the current revision, returning (path, filename)."""
        with self.cv:
            job = self._auth_locked(job_id, token)
            job.last_access = _now()
            if job.state != "completed" or not job.dir_exists:
                raise JobNotFound("This session has expired or no longer exists.")
            export_lock = job.export_lock
            job_dir = job.dir
            filename = job.export_filename

        with export_lock:
            for _attempt in range(3):
                with self.cv:
                    job = self._auth_locked(job_id, token)
                    job.last_access = _now()
                    if job.state != "completed" or not job.dir_exists:
                        raise JobNotFound("This session has expired or no longer exists.")
                    rev = job.rev
                    panels = [p.to_dict() for p in job.panels]
                    if not any(not p["deleted"] for p in panels):
                        raise EmptyExportError()
                    target = job.dir / "export" / f"panelcut_{job.id}_r{rev}.zip"
                    if job.zip_rev == rev and target.exists() and target.stat().st_size > 0:
                        return target, filename
                    manifest = self._zip_manifest_locked(job, panels)
                media.build_zip(target, job_dir, panels, manifest)
                with self.cv:
                    job = self._auth_locked(job_id, token)
                    if job.rev == rev:
                        job.zip_rev = rev
                        job.zip_path = target
                        job.updated_at = _now()
                        # remove old zip revisions
                        for old in (job.dir / "export").glob(f"panelcut_{job.id}_r*.zip"):
                            if old.name != target.name:
                                try:
                                    old.unlink()
                                except OSError:
                                    pass
                        return target, filename
                # Revision changed while building: rebuild for the latest state.
            return target, filename

    # ------------------------------------------------------------------ worker
    def _worker_loop(self) -> None:
        while not self._stop.is_set():
            with self.cv:
                while not self.queue and not self._stop.is_set():
                    self.cv.wait(timeout=0.5)
                if self._stop.is_set():
                    break
                job_id = self.queue.pop(0)
                job = self.jobs.get(job_id)
                if job is None or job.state != "queued":
                    continue
                self.active_id = job_id
                job.state = "processing"
                job.phase = "extracting"
                job.started_at = _now()
                job.extract_started_at = job.started_at
                job.updated_at = job.started_at
                job.current_page = 1
                self.cv.notify_all()
            try:
                self._process_job(job)
            except ExtractionCancelled:
                self._finish_cancelled(job)
            except _JobFailure as exc:
                self._finish_failed(job, exc.message, exc.code)
            except MemoryError:
                logger.error("out of memory while processing job %s", job.id)
                self._finish_failed(
                    job,
                    "The server ran out of memory on this chapter. Try fewer pages or smaller images.",
                    "out_of_memory",
                )
            except Exception as exc:
                logger.exception("job %s failed", job.id)
                analytics.capture_exception(
                    exc,
                    job.client_id,
                    session_id=job.analytics_session_id,
                    internal=job.internal,
                )
                self._finish_failed(
                    job,
                    "Extraction failed unexpectedly. Re-export the file and try again. If it keeps failing, the file may be malformed.",
                    "extraction_failed",
                )
            finally:
                with self.cv:
                    if self.active_id == job.id:
                        self.active_id = None
                    self.cv.notify_all()
                _release_memory()

    def _iter_job_images(self, job: Job) -> Iterator[tuple[int, np.ndarray, dict[str, Any]]]:
        for sf in job.plans:
            page = int(sf["page"])
            rel = job.input_rels[page - 1]
            path = job.dir / "input" / rel
            try:
                img = _load_image_bgr(path)
            except Exception as exc:
                name = job.file_names[page - 1] if page - 1 < len(job.file_names) else rel
                raise _JobFailure(
                    f"Couldn’t decode “{name}”. Re-export it as JPG, PNG, or WebP and try again.",
                    "bad_image",
                ) from exc
            h, w = img.shape[:2]
            info = {"source": "image", "width": w, "height": h, "name": rel}
            yield page, img, info

    def _process_job(self, job: Job) -> None:
        cv2.setNumThreads(2)
        if job.cancel_requested:
            raise ExtractionCancelled()
        page_units = [max(1.0, float(p["pixels"])) / 1_000_000.0 for p in job.plans]
        with self.cv:
            job.work_units = float(sum(page_units)) or 1.0
            job.phase = "extracting"
            job.extract_started_at = _now()
            job.finalize_started_at = None
            job.current_page = 1
        if job.kind == "pdf":
            path = job.dir / "input" / job.input_rels[0]
            pages: Iterator[tuple[int, np.ndarray, dict[str, Any]]] = iter_pages(
                str(path), target_width=config.RENDER_WIDTH,
                max_page_pixels=config.MAX_PAGE_PIXELS,
            )
        else:
            pages = self._iter_job_images(job)

        def on_progress(info: dict[str, Any]) -> None:
            if job.cancel_requested:
                return
            with self.cv:
                job.done_units = max(job.done_units, float(info["done"]))
                job.pages_done = int(info.get("pages_done", job.pages_done))
                if info.get("event") == "page_start":
                    job.current_page = int(info.get("page", job.current_page))
                job.updated_at = _now()

        try:
            manifest = extract_sequence(
                pages,
                str(job.dir),
                job.options,
                label=job.name,
                image_format="png",
                progress_cb=on_progress,
                cancel_check=lambda: job.cancel_requested,
                page_units=page_units,
                total_pages=job.page_count,
                write_manifest=False,
                quiet=True,
            )
        except ExtractionCancelled:
            raise
        except _JobFailure:
            raise
        except Exception as exc:
            # Convert known library decode errors into a friendly message.
            message = str(exc) or exc.__class__.__name__
            low = message.lower()
            if "cannot open" in low or "cannot find" in low or "format" in low or "pdf" in low:
                raise _JobFailure(
                    "Couldn’t read this file. It may be damaged or unsupported. Re-export it and try again.",
                    "unreadable_source",
                ) from exc
            raise

        extraction_seconds = max(0.05, _now() - (job.extract_started_at or job.started_at or _now()))
        panels: list[PanelState] = []
        for idx, entry in enumerate(manifest.get("panels", []), start=1):
            orig_w = int(entry["width"])
            orig_h = int(entry["height"])
            panels.append(PanelState(
                id=idx,
                file=entry["file"],
                page=int(entry["page"]),
                panel=int(entry["panel"]),
                bbox=list(entry.get("bbox", [])),
                orig_width=orig_w,
                orig_height=orig_h,
                width=orig_w,
                height=orig_h,
                merged=bool(entry.get("merged")),
                segments=entry.get("segments", []),
                reason=entry.get("reason", "artwork"),
            ))
        dropped = manifest.get("dropped", [])
        counts = Counter(str(d.get("kind", "")) for d in dropped)
        stats_static = {
            "panels_total": len(panels),
            "pages": job.page_count,
            "dropped_total": len(dropped),
            "dropped_text": int(counts.get("text", 0)),
            "dropped_filler": int(counts.get("filler", 0)),
            "dropped_sliver": int(counts.get("sliver", 0)),
            "merged_scenes": sum(1 for p in panels if p.merged),
        }
        with self.cv:
            job.extraction_seconds = extraction_seconds
            job.done_units = max(job.done_units, job.work_units)
            job.pages_done = job.page_count
            job.panels = panels
            job.dropped = dropped
            job.stats_static = stats_static
            job.phase = "finalizing"
            job.finalize_total = len(panels)
            job.finalize_done = 0
            job.finalize_started_at = _now()
            job.updated_at = job.finalize_started_at
            job.current_page = job.page_count

        for idx, panel in enumerate(panels, start=1):
            if job.cancel_requested:
                raise ExtractionCancelled()
            media.build_preview(job.dir, panel.to_dict())
            with self.cv:
                job.finalize_done = idx
                job.updated_at = _now()

        if job.cancel_requested:
            raise ExtractionCancelled()

        now = _now()
        with self.cv:
            job.state = "completed"
            job.phase = "done"
            job.completed_at = now
            job.updated_at = now
            job.last_access = now
            job.total_duration = max(0.0, now - (job.started_at or now))
            finalize_seconds = max(0.0, now - (job.finalize_started_at or now))
            # Adapt manager-wide throughput estimate from measured extraction time.
            if job.work_units > 0 and job.extraction_seconds > 0:
                sample = _clamp(job.extraction_seconds / job.work_units,
                                config.SPEED_MIN_S_PER_MP, config.SPEED_MAX_S_PER_MP)
                if self.completed_jobs_seen == 0:
                    self.speed_s_per_mp = sample
                else:
                    self.speed_s_per_mp = ((1.0 - config.SPEED_EMA_ALPHA) * self.speed_s_per_mp
                                           + config.SPEED_EMA_ALPHA * sample)
                self.completed_jobs_seen += 1
            self._evict_completed_locked(now)
            self.cv.notify_all()
            completed_props = {
                "file_kind": job.kind,
                "pages": job.page_count,
                "panels_total": len(panels),
                "merged_scenes": int(stats_static.get("merged_scenes", 0)),
                "dropped_total": int(stats_static.get("dropped_total", 0)),
                "dropped_text": int(stats_static.get("dropped_text", 0)),
                "dropped_filler": int(stats_static.get("dropped_filler", 0)),
                "extraction_seconds": max(0.0, job.extraction_seconds),
                "finalize_seconds": finalize_seconds,
                "processing_seconds": job.total_duration,
                "queue_wait_seconds": max(0.0, (job.started_at or now) - job.queued_at),
                "total_seconds": max(0.0, now - job.created_at),
            }
            completed_client = job.client_id
            completed_session = job.analytics_session_id
            completed_internal = job.internal
        posthog_logs.job_log(
            logging.INFO,
            "panelcut job completed",
            job,
            panels_total=completed_props["panels_total"],
            processing_seconds=round(completed_props["processing_seconds"], 3),
        )
        analytics.capture(
            "job_completed",
            completed_client,
            completed_props,
            session_id=completed_session,
            internal=completed_internal,
        )

    def _finish_failed(self, job: Job, message: str, code: str) -> None:
        now = _now()
        with self.cv:
            job.state = "failed"
            job.phase = "failed"
            job.error = message
            job.error_code = code
            job.completed_at = now
            job.updated_at = now
            job.last_access = now
            job.dir_exists = False
            job_dir = job.dir
            failed_props = {
                "file_kind": job.kind,
                "pages": job.page_count,
                "error_code": code,
                "queue_wait_seconds": max(0.0, (job.started_at or now) - job.queued_at),
                "processing_seconds": max(0.0, now - (job.started_at or job.created_at)),
            }
            failed_client = job.client_id
            failed_session = job.analytics_session_id
            failed_internal = job.internal
            self.cv.notify_all()
        shutil.rmtree(job_dir, ignore_errors=True)
        posthog_logs.job_log(
            logging.WARNING,
            "panelcut job failed",
            job,
            error_code=code,
            processing_seconds=round(failed_props["processing_seconds"], 3),
        )
        analytics.capture(
            "job_failed",
            failed_client,
            failed_props,
            session_id=failed_session,
            internal=failed_internal,
        )

    def _finish_cancelled(self, job: Job) -> None:
        now = _now()
        with self.cv:
            job.state = "cancelled"
            job.phase = "cancelled"
            job.completed_at = now
            job.updated_at = now
            job.last_access = now
            job.dir_exists = False
            job_dir = job.dir
            cancelled_props = {
                "file_kind": job.kind,
                "pages": job.page_count,
                "stage": "processing",
                "queue_wait_seconds": max(0.0, (job.started_at or now) - job.queued_at),
                "processing_seconds": max(0.0, now - (job.started_at or job.created_at)),
            }
            cancelled_client = job.client_id
            cancelled_session = job.analytics_session_id
            cancelled_internal = job.internal
            self.cv.notify_all()
        shutil.rmtree(job_dir, ignore_errors=True)
        posthog_logs.job_log(
            logging.INFO, "panelcut job cancelled", job, stage="processing"
        )
        analytics.capture(
            "job_cancelled",
            cancelled_client,
            cancelled_props,
            session_id=cancelled_session,
            internal=cancelled_internal,
        )

    def _evict_completed_locked(self, now: float) -> None:
        completed = [j for j in self.jobs.values() if j.state in TERMINAL_STATES and j.id != self.active_id]
        if len(completed) <= self.max_completed_jobs:
            return
        completed.sort(key=lambda j: (j.completed_at or 0.0, j.created_at))
        for victim in completed[: len(completed) - self.max_completed_jobs]:
            self.jobs.pop(victim.id, None)
            self._feedback_hits.pop(victim.id, None)
            if victim.dir_exists:
                shutil.rmtree(victim.dir, ignore_errors=True)
                victim.dir_exists = False

    # ------------------------------------------------------------------ janitor
    def _janitor_loop(self) -> None:
        while not self._stop.wait(self.janitor_interval):
            try:
                self.cleanup_expired()
            except Exception:
                logger.warning("janitor cleanup failed", exc_info=True)

    def cleanup_expired(self) -> int:
        now = _now()
        victims: list[Job] = []
        with self.cv:
            for job_id, job in list(self.jobs.items()):
                if job.state not in TERMINAL_STATES:
                    continue
                idle = now - job.last_access
                too_old = (now - job.created_at) > self.job_max_ttl
                if idle > self.job_idle_ttl or too_old:
                    victims.append(job)
                    self.jobs.pop(job_id, None)
                    self._feedback_hits.pop(job_id, None)
            if victims:
                self.cv.notify_all()
        for job in victims:
            if job.dir_exists:
                shutil.rmtree(job.dir, ignore_errors=True)
                job.dir_exists = False
        try:
            self.uploads.cleanup_expired()
        except Exception:
            logger.warning("upload session cleanup failed", exc_info=True)
        return len(victims)


def _release_memory() -> None:
    gc.collect()
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# process-wide singleton used by API routes and the Streamlit app
# ---------------------------------------------------------------------------
_manager: JobManager | None = None
_manager_lock = threading.Lock()


def get_manager() -> JobManager:
    global _manager
    with _manager_lock:
        if _manager is None:
            _manager = JobManager()
        return _manager


def reset_manager_for_tests() -> None:
    """Test helper: shut down and drop the singleton."""
    global _manager
    with _manager_lock:
        if _manager is not None:
            _manager.shutdown()
        _manager = None
