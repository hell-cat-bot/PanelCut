"""Chunked upload sessions.

Streamlit Community Cloud's front proxy rejects request bodies larger than
1 MiB before they reach the app, so the browser cannot POST a whole chapter
(or even a modest image set) in one request.  The browser now slices each
file into small chunks, and this module reassembles them server-side:

1. ``POST /api/uploads`` carries the upload metadata (file names/sizes,
   cutting options, client id) plus the first chunk.  It returns an upload
   id + token.  If the first chunk already completes every file (tiny
   single-file upload) the session is finished immediately.
2. ``POST /api/uploads/{id}`` carries the remaining chunks in order.  When
   the declared byte count of the last file is reached, the assembled files
   go through the normal ``stage_upload`` validation and ``submit_job``.
3. ``DELETE /api/uploads/{id}`` discards an aborted upload.

Sessions live in memory (single process) and their chunk files under
``<data_dir>/uploads/<upload_id>/``.  Anything older than 30 minutes is
swept by the job manager's janitor, and leftovers are removed on startup.
"""

from __future__ import annotations

import hmac
import json
import secrets
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

from . import config
from .errors import ApiError, ValidationError

# Per-request chunk payload cap.  The Cloud gateway allows ~1 MiB per request
# (multipart overhead included); the browser uses 512 KiB chunks and this is
# a server-side safety ceiling for misbehaving clients.
MAX_CHUNK_BYTES = 1024 * 1024
UPLOAD_SESSION_TTL_SECONDS = 30 * 60
_MAX_META_NAME_CHARS = 200
_MAX_CLIENT_ID_CHARS = 128


def _now() -> float:
    return time.time()


@dataclass
class _FileState:
    name: str
    size: int
    path: Path
    written: int = 0
    chunks: int = 0


@dataclass
class _PathUpload:
    """Minimal UploadFile duck type for ``validation.stage_upload``."""

    filename: str
    file: BinaryIO


@dataclass
class UploadSession:
    id: str
    token: str
    files: list[_FileState]
    options: dict[str, bool]
    client_id: str | None
    internal: bool
    analytics_session_id: str | None
    dir: Path
    created_at: float
    updated_at: float
    next_file: int = 0
    next_chunk: int = 0
    complete: bool = False

    @property
    def total_bytes(self) -> int:
        return sum(f.size for f in self.files)

    @property
    def received_bytes(self) -> int:
        return sum(f.written for f in self.files)

    def public(self) -> dict[str, Any]:
        return {
            "upload_id": self.id,
            "token": self.token,
            "received": self.received_bytes,
            "total": self.total_bytes,
            "complete": self.complete,
        }

    def open_files(self) -> tuple[list[_PathUpload], list[BinaryIO]]:
        wrappers: list[_PathUpload] = []
        handles: list[BinaryIO] = []
        for state in self.files:
            handle = open(state.path, "rb")
            handles.append(handle)
            wrappers.append(_PathUpload(filename=state.name, file=handle))
        return wrappers, handles


class UploadStore:
    """In-memory chunked-upload sessions backed by files on disk."""

    def __init__(
        self,
        root: str | Path,
        *,
        ttl_seconds: float = UPLOAD_SESSION_TTL_SECONDS,
        max_total_bytes: int = config.MAX_UPLOAD_BYTES,
        max_chunk_bytes: int = MAX_CHUNK_BYTES,
        max_files: int = config.MAX_IMAGES,
    ):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = float(ttl_seconds)
        self.max_total_bytes = int(max_total_bytes)
        self.max_chunk_bytes = int(max_chunk_bytes)
        self.max_files = int(max_files)
        self._lock = threading.Lock()
        self._sessions: dict[str, UploadSession] = {}
        self._cleanup_orphans()

    # ------------------------------------------------------------------ startup / cleanup
    def _cleanup_orphans(self) -> None:
        """Remove chunk directories left behind by a previous process."""
        try:
            children = list(self.root.iterdir())
        except OSError:
            return
        for child in children:
            try:
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink()
            except OSError:
                pass

    def _expire_locked(self, now: float) -> list[Path]:
        stale: list[Path] = []
        for upload_id, session in list(self._sessions.items()):
            if now - session.updated_at > self.ttl_seconds:
                self._sessions.pop(upload_id, None)
                stale.append(session.dir)
        return stale

    @staticmethod
    def _remove_dirs(dirs: list[Path]) -> None:
        for path in dirs:
            shutil.rmtree(path, ignore_errors=True)

    def cleanup_expired(self) -> int:
        now = _now()
        with self._lock:
            stale = self._expire_locked(now)
        self._remove_dirs(stale)
        return len(stale)

    def close_all(self) -> None:
        with self._lock:
            dirs = [s.dir for s in self._sessions.values()]
            self._sessions.clear()
        self._remove_dirs(dirs)

    # ------------------------------------------------------------------ metadata
    def _parse_meta(self, meta: Any) -> tuple[
        list[dict[str, Any]], dict[str, bool], str | None, bool, str | None
    ]:
        if not isinstance(meta, dict):
            raise ValidationError("Upload metadata is missing or invalid.", code="bad_upload")
        raw_files = meta.get("files")
        if not isinstance(raw_files, list) or not raw_files:
            raise ValidationError("Choose a PDF or at least one image to extract.", code="no_files")
        if len(raw_files) > self.max_files + 1:
            raise ValidationError(
                f"Up to {config.MAX_IMAGES} images per job. Remove the extras and try again.",
                code="too_many_images",
                extra={"max_images": config.MAX_IMAGES},
            )
        files: list[dict[str, Any]] = []
        total = 0
        for index, item in enumerate(raw_files):
            if not isinstance(item, dict):
                raise ValidationError("Upload metadata is invalid.", code="bad_upload")
            name = item.get("name")
            size = item.get("size")
            if not isinstance(name, str) or not name.strip():
                name = f"file_{index + 1}"
            if isinstance(size, bool) or not isinstance(size, int) or size < 0:
                raise ValidationError("Upload metadata is invalid.", code="bad_upload")
            if size == 0:
                raise ValidationError(f"“{name[:_MAX_META_NAME_CHARS]}” is empty.", code="empty_file")
            total += size
            if total > self.max_total_bytes:
                raise ValidationError(
                    f"That upload is over the {config.MAX_UPLOAD_MB} MB limit. "
                    "Trim the PDF or remove a few images, then try again.",
                    code="too_large",
                )
            files.append({"name": name[:_MAX_META_NAME_CHARS], "size": size})

        raw_options = meta.get("options")
        if not isinstance(raw_options, dict):
            raw_options = {}
        options = {
            "merge_pages": bool(raw_options.get("merge_pages", True)),
            "keep_text": bool(raw_options.get("keep_text", False)),
            "rtl": bool(raw_options.get("rtl", False)),
        }
        client_id = meta.get("client_id")
        if not isinstance(client_id, str) or len(client_id) > _MAX_CLIENT_ID_CHARS:
            client_id = None
        raw_internal = meta.get("internal")
        if isinstance(raw_internal, bool):
            internal = raw_internal
        elif isinstance(raw_internal, str):
            internal = raw_internal.strip().lower() in ("1", "true", "yes", "on")
        else:
            internal = False
        raw_session = meta.get("analytics_session_id")
        if isinstance(raw_session, str):
            analytics_session_id = "".join(
                ch for ch in raw_session if ch.isprintable()).strip()[:_MAX_CLIENT_ID_CHARS] or None
        else:
            analytics_session_id = None
        return files, options, client_id, internal, analytics_session_id

    # ------------------------------------------------------------------ chunk mechanics
    def _append_chunk(self, session: UploadSession, file_index: int, chunk_index: int,
                      data: bytes, now: float) -> None:
        if not data:
            raise ValidationError("An upload chunk was empty. Start the upload again.", code="bad_upload")
        if len(data) > self.max_chunk_bytes:
            raise ValidationError("An upload chunk was too large. Refresh the page and try again.",
                                  code="chunk_too_large")
        if file_index != session.next_file or chunk_index != session.next_chunk:
            raise ApiError(
                "Upload chunks arrived out of order. Start the upload again.",
                code="upload_out_of_order", status_code=409,
            )
        state = session.files[file_index]
        if state.written + len(data) > state.size:
            raise ValidationError(
                "The upload was larger than its declared size. Start the upload again.",
                code="upload_size_mismatch",
            )
        with open(state.path, "ab") as out:
            out.write(data)
        state.written += len(data)
        state.chunks += 1
        session.updated_at = now
        if state.written == state.size:
            session.next_file += 1
            session.next_chunk = 0
            if session.next_file >= len(session.files):
                session.complete = True
        else:
            session.next_chunk += 1

    @staticmethod
    def _check_token(session: UploadSession | None, token: str | None) -> UploadSession:
        if session is None:
            raise ApiError(
                "This upload expired before it finished. Start the upload again.",
                code="upload_expired", status_code=404,
            )
        if not token:
            raise ApiError("Missing upload token.", code="unauthorized", status_code=401)
        try:
            ok = hmac.compare_digest(session.token.encode("utf-8"), str(token).encode("utf-8"))
        except Exception:
            ok = False
        if not ok:
            raise ApiError("This upload token is not valid. Start the upload again.",
                           code="upload_unauthorized", status_code=401)
        return session

    # ------------------------------------------------------------------ public API
    def create(self, meta: Any, data: bytes) -> tuple[dict[str, Any], UploadSession | None]:
        """Start a chunked upload with its first chunk.

        Returns ``(public_dict, None)`` while more chunks are expected, or
        ``(public_dict, session)`` when the first chunk already completed every
        file (the caller must then finalize/discard the returned session).
        """
        files_meta, options, client_id, internal, analytics_session_id = self._parse_meta(meta)
        now = _now()
        upload_id = secrets.token_hex(12)
        token = secrets.token_urlsafe(24)
        session_dir = self.root / upload_id
        session_dir.mkdir(parents=True, exist_ok=False)
        try:
            file_states = [
                _FileState(name=fm["name"], size=fm["size"],
                           path=session_dir / f"part_{i:03d}.bin")
                for i, fm in enumerate(files_meta)
            ]
            session = UploadSession(
                id=upload_id,
                token=token,
                files=file_states,
                options=options,
                client_id=client_id,
                internal=internal,
                analytics_session_id=analytics_session_id,
                dir=session_dir,
                created_at=now,
                updated_at=now,
            )
            self._append_chunk(session, 0, 0, data, now)
        except Exception:
            shutil.rmtree(session_dir, ignore_errors=True)
            raise

        with self._lock:
            stale = self._expire_locked(now)
            if not session.complete:
                self._sessions[upload_id] = session
                public = session.public()
            else:
                public = session.public()
        self._remove_dirs(stale)
        if session.complete:
            return public, session
        return public, None

    def append(self, upload_id: str, token: str | None, file_index: int, chunk_index: int,
               data: bytes) -> tuple[dict[str, Any], UploadSession | None]:
        """Append one chunk.  Returns ``(public_dict, session_if_complete)``."""
        now = _now()
        ready: UploadSession | None = None
        stale: list[Path] = []
        with self._lock:
            stale = self._expire_locked(now)
            session = self._check_token(self._sessions.get(upload_id), token)
            try:
                self._append_chunk(session, file_index, chunk_index, data, now)
            except Exception:
                # The stream is desynchronised; drop it so the client restarts cleanly.
                self._sessions.pop(upload_id, None)
                shutil.rmtree(session.dir, ignore_errors=True)
                raise
            if session.complete:
                self._sessions.pop(upload_id, None)
                ready = session
            public = session.public()
        self._remove_dirs(stale)
        return public, ready

    def discard(self, upload_id: str, token: str | None) -> None:
        """Best-effort removal of an aborted upload (idempotent)."""
        victim: UploadSession | None = None
        with self._lock:
            session = self._sessions.get(upload_id)
            if session is not None:
                try:
                    same = bool(token) and hmac.compare_digest(
                        session.token.encode("utf-8"), str(token).encode("utf-8"))
                except Exception:
                    same = False
                if same:
                    victim = self._sessions.pop(upload_id, None)
        if victim is not None:
            shutil.rmtree(victim.dir, ignore_errors=True)


def parse_meta_json(raw: Any) -> Any:
    """Decode the ``meta`` multipart field (returns None on malformed JSON)."""
    if not isinstance(raw, str):
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None
