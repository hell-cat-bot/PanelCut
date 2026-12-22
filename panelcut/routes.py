"""Starlette API routes mounted beside Streamlit via ``st.App``."""

from __future__ import annotations

import json
import logging
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable

from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from . import config, feedback
from .errors import ApiError, ValidationError
from .jobs import Job, JobManager, get_manager
from .uploads import UploadSession, parse_meta_json
from .validation import stage_upload

logger = logging.getLogger("panelcut.routes")


def _json(body: Any, status_code: int = 200, headers: dict[str, str] | None = None) -> JSONResponse:
    hdrs = {"Cache-Control": "no-store"}
    if headers:
        hdrs.update(headers)
    return JSONResponse(body, status_code=status_code, headers=hdrs)


def _token(request: Request) -> str | None:
    return request.query_params.get("token") or request.headers.get("x-job-token")


def _require_token(request: Request) -> str:
    token = _token(request)
    if not token:
        raise ApiError("Missing access token.", code="unauthorized", status_code=401)
    return token


def _error_response(exc: ApiError) -> JSONResponse:
    return _json(exc.payload(), status_code=exc.status_code)


def _created_snapshot(mgr: JobManager, job: Job) -> dict[str, Any]:
    """Initial job snapshot returned to the browser with its access token."""
    snap = mgr.get_snapshot(job.id, job.token, include_panels=False)
    snap["token"] = job.token
    return snap


def _finalize_upload_session(mgr: JobManager, session: UploadSession) -> dict[str, Any]:
    """Validate an assembled chunked upload and submit it as a job."""
    handles: list[Any] = []
    try:
        wrappers, handles = session.open_files()
        staged = stage_upload(wrappers, dict(session.options), mgr.incoming_dir)
    finally:
        for handle in handles:
            try:
                handle.close()
            except Exception:
                pass
        shutil.rmtree(session.dir, ignore_errors=True)
    job = mgr.submit_job(staged, session.client_id)
    return _created_snapshot(mgr, job)


def _bad_upload_response(exc: Exception) -> JSONResponse:
    logger.info("upload rejected a malformed multipart body: %s", exc)
    return _error_response(ValidationError(
        "That upload couldn’t be read. Pick your files again and retry.",
        code="bad_upload",
    ))


def _internal_upload_error(what: str) -> JSONResponse:
    return _json({"error": {
        "code": "internal_error",
        "message": (
            f"{what} failed unexpectedly. Try again. If it keeps failing, refresh the page."
        ),
    }}, 500)


FEEDBACK_FAILED_MESSAGE = (
    "Couldn’t send that just now. Email ayandeep76@gmail.com directly and it won’t get lost."
)


def _feedback_failure_error(exc: feedback.FeedbackDeliveryError, host: str) -> dict[str, Any]:
    error: dict[str, Any] = {"code": "feedback_failed", "message": FEEDBACK_FAILED_MESSAGE}
    detail = exc.detail() if config.dev_mode(host) else None
    if detail:
        error["detail"] = detail
    return error


_FEEDBACK_DELIVERY_RETRY_DELAYS = (2.0,)


def _feedback_error_is_retryable(exc: feedback.FeedbackDeliveryError) -> bool:
    if exc.kind in ("network", "unexpected_response"):
        return True
    if exc.kind == "http":
        return exc.status is None or exc.status >= 500 or exc.status == 429
    return False


def _deliver_feedback_in_background(mgr: JobManager, delivery_id: str, note: dict[str, Any],
                                    origin: str, host: str) -> None:
    """Forward one note outside the HTTP request (FormSubmit can take ~90 s).

    Transient upstream/network failures get one quiet retry.  Delivery belongs
    to this server thread, so the visitor's page may close right after Send.
    """
    attempts = len(_FEEDBACK_DELIVERY_RETRY_DELAYS) + 1
    error: dict[str, Any] | None = None
    try:
        for attempt in range(1, attempts + 1):
            error = None
            try:
                feedback.deliver(note, origin=origin)
                break
            except feedback.FeedbackDeliveryError as exc:
                # Never log the message contents - only category + diagnostics.
                logger.warning(
                    "feedback delivery attempt %d/%d failed (category=%s, kind=%s, status=%s, origin=%s): %s",
                    attempt, attempts, note.get("category", "other"), exc.kind, exc.status,
                    origin or "-", exc.message,
                )
                error = _feedback_failure_error(exc, host)
                if attempt >= attempts or not _feedback_error_is_retryable(exc):
                    break
            except Exception:
                logger.exception(
                    "feedback delivery crashed (category=%s, delivery=%s, attempt=%d/%d)",
                    note.get("category", "other"), delivery_id, attempt, attempts,
                )
                error = {"code": "feedback_failed", "message": FEEDBACK_FAILED_MESSAGE}
                if config.dev_mode(host):
                    error["detail"] = "Unexpected feedback delivery error."
                if attempt >= attempts:
                    break
            time.sleep(_FEEDBACK_DELIVERY_RETRY_DELAYS[min(attempt - 1, len(_FEEDBACK_DELIVERY_RETRY_DELAYS) - 1)])
    finally:
        mgr.finish_feedback_delivery(delivery_id, error)


def build_routes(manager_getter: Callable[[], JobManager] = get_manager) -> list[Route]:
    """Create the ``/api`` routes.  Called once when constructing ``st.App``."""

    async def health(request: Request) -> Response:
        mgr = manager_getter()
        return _json(mgr.health())

    async def font_asset(request: Request) -> Response:
        name = request.path_params.get("name", "")
        if name not in config.FONT_NAMES:
            return _json({"error": {"code": "not_found", "message": "Font not found."}}, 404)
        path = config.FONTS_DIR / name
        if not path.is_file():
            return _json({"error": {"code": "not_found", "message": "Font not found."}}, 404)
        return FileResponse(
            path,
            media_type="font/woff2",
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    async def create_job(request: Request) -> Response:
        mgr = manager_getter()
        ctype = (request.headers.get("content-type") or "").lower()
        if "multipart/form-data" not in ctype:
            return _error_response(ValidationError(
                "Upload files as multipart/form-data.", code="bad_content_type"))
        try:
            async with request.form(max_files=config.MAX_IMAGES + 2, max_fields=24) as form:
                files = form.getlist("files")
                client_id = form.get("client_id") or request.headers.get("x-client-id")
                staged = await run_in_threadpool(stage_upload, files, form, mgr.incoming_dir)
                job = await run_in_threadpool(mgr.submit_job, staged, client_id)
            return _json(_created_snapshot(mgr, job), status_code=201)
        except (MultiPartException, HTTPException) as exc:
            if isinstance(exc, HTTPException) and exc.status_code not in (400, 413, 422):
                raise
            return _bad_upload_response(exc)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("create_job failed")
            return _internal_upload_error("Upload")

    async def _form_chunk(form: Any) -> bytes:
        item = form.get("chunk")
        if item is None or not hasattr(item, "read"):
            raise ValidationError(
                "Upload chunk is missing. Start the upload again.", code="bad_upload")
        data = await item.read()
        if not isinstance(data, (bytes, bytearray)):
            raise ValidationError(
                "Upload chunk is invalid. Start the upload again.", code="bad_upload")
        return bytes(data)

    async def create_upload(request: Request) -> Response:
        """First chunk of a chunked upload: creates the upload session."""
        mgr = manager_getter()
        ctype = (request.headers.get("content-type") or "").lower()
        if "multipart/form-data" not in ctype:
            return _error_response(ValidationError(
                "Upload files as multipart/form-data.", code="bad_content_type"))
        try:
            async with request.form(max_files=1, max_fields=4) as form:
                meta = parse_meta_json(form.get("meta"))
                data = await _form_chunk(form)
            result, ready = await run_in_threadpool(mgr.uploads.create, meta, data)
            if ready is None:
                return _json(result, status_code=201)
            # Tiny single-chunk upload: everything already arrived.
            snap = await run_in_threadpool(_finalize_upload_session, mgr, ready)
            return _json(snap, status_code=201)
        except (MultiPartException, HTTPException) as exc:
            if isinstance(exc, HTTPException) and exc.status_code not in (400, 413, 422):
                raise
            return _bad_upload_response(exc)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("create_upload failed")
            return _internal_upload_error("Upload")

    async def append_upload(request: Request) -> Response:
        """Next chunk of an upload; finalizes into a job when complete."""
        mgr = manager_getter()
        ctype = (request.headers.get("content-type") or "").lower()
        if "multipart/form-data" not in ctype:
            return _error_response(ValidationError(
                "Upload files as multipart/form-data.", code="bad_content_type"))
        try:
            token = _require_token(request)
            async with request.form(max_files=1, max_fields=8) as form:
                try:
                    file_index = int(form.get("file_index"))
                    chunk_index = int(form.get("chunk_index"))
                except (TypeError, ValueError):
                    raise ValidationError(
                        "Upload chunk metadata is invalid. Start the upload again.",
                        code="bad_upload",
                    )
                data = await _form_chunk(form)
            result, ready = await run_in_threadpool(
                mgr.uploads.append, request.path_params["upload_id"], token,
                file_index, chunk_index, data)
            if ready is None:
                return _json(result, status_code=200)
            snap = await run_in_threadpool(_finalize_upload_session, mgr, ready)
            return _json(snap, status_code=201)
        except (MultiPartException, HTTPException) as exc:
            if isinstance(exc, HTTPException) and exc.status_code not in (400, 413, 422):
                raise
            return _bad_upload_response(exc)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("append_upload failed")
            return _internal_upload_error("Upload")

    async def cancel_upload(request: Request) -> Response:
        mgr = manager_getter()
        try:
            await run_in_threadpool(
                mgr.uploads.discard, request.path_params["upload_id"], _token(request))
            return _json({"ok": True})
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("cancel_upload failed")
            return _json({"ok": False}, status_code=200)

    async def get_job(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            snap = await run_in_threadpool(
                mgr.get_snapshot, request.path_params["job_id"], token, include_panels=True)
            return _json(snap)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("get_job failed")
            return _json({"error": {"code": "internal_error", "message": "Could not load job status."}}, 500)

    async def cancel_job(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            snap = await run_in_threadpool(mgr.cancel_job, request.path_params["job_id"], token)
            return _json(snap)
        except ApiError as exc:
            return _error_response(exc)

    async def panel_preview(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            path = await run_in_threadpool(
                mgr.preview_file, request.path_params["job_id"], token,
                request.path_params["panel_id"], request.query_params.get("r"),
                request.query_params.get("variant", "panel"),
                request.query_params.get("rotation"))
            return FileResponse(
                path,
                media_type="image/jpeg",
                headers={"Cache-Control": "private, max-age=3600, immutable"},
            )
        except ApiError as exc:
            return _error_response(exc)
        except FileNotFoundError:
            return _json({"error": {"code": "preview_missing", "message": "Preview is not available."}}, 404)
        except Exception:
            logger.exception("panel_preview failed")
            return _json({"error": {"code": "internal_error", "message": "Could not load preview."}}, 500)

    async def panel_source(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            path, filename = await run_in_threadpool(
                mgr.get_panel_file, request.path_params["job_id"], token,
                request.path_params["panel_id"])
            return FileResponse(
                path,
                media_type="image/png",
                filename=Path(filename).with_suffix(".png").name,
                headers={"Cache-Control": "private, max-age=300"},
            )
        except ApiError as exc:
            return _error_response(exc)
        except FileNotFoundError:
            return _json({"error": {"code": "panel_missing", "message": "Panel source is not available."}}, 404)

    async def patch_panel(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            try:
                payload = await request.json()
            except Exception as exc:
                raise ValidationError("Send valid JSON to update a panel.", code="bad_request") from exc
            result = await run_in_threadpool(
                mgr.patch_panel, request.path_params["job_id"], token,
                request.path_params["panel_id"], payload)
            return _json(result)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("patch_panel failed")
            return _json({"error": {"code": "internal_error", "message": "Could not save this edit."}}, 500)

    async def restore_all(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            result = await run_in_threadpool(
                mgr.restore_all, request.path_params["job_id"], token)
            return _json(result)
        except ApiError as exc:
            return _error_response(exc)

    async def duplicate_panel(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            result = await run_in_threadpool(
                mgr.duplicate_panel, request.path_params["job_id"], token,
                request.path_params["panel_id"])
            return _json(result)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("duplicate_panel failed")
            return _json({"error": {"code": "internal_error", "message": "Could not duplicate that panel."}}, 500)

    async def submit_feedback(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            if not config.feedback_enabled():
                raise ApiError(
                    "Feedback is switched off on this deployment. Email ayandeep76@gmail.com instead.",
                    code="feedback_unavailable", status_code=503)
            try:
                payload = await request.json()
            except Exception as exc:
                raise ValidationError("Send valid JSON with your feedback.", code="bad_feedback") from exc
            job_id = request.path_params["job_id"]
            note = await run_in_threadpool(mgr.prepare_feedback, job_id, token, payload)
            delivery_id = await run_in_threadpool(mgr.start_feedback_delivery, job_id, token)
            origin = (
                feedback.normalise_origin(request.headers.get("origin"))
                or feedback.normalise_origin(str(request.base_url))
                or ""
            )
            host = request.url.hostname or request.headers.get("host") or ""
            threading.Thread(
                target=_deliver_feedback_in_background,
                args=(mgr, delivery_id, note, origin, host),
                name=f"panelcut-feedback-{delivery_id}",
                daemon=True,
            ).start()
            result = await run_in_threadpool(
                mgr.wait_feedback_delivery, delivery_id, config.FEEDBACK_FAST_WAIT_SECONDS)
            status = result.get("status")
            if status == "sent":
                return _json({"ok": True})
            if status == "failed":
                return _json({"error": result.get("error") or {
                    "code": "feedback_failed", "message": FEEDBACK_FAILED_MESSAGE,
                }}, 502)
            if status != "sending":
                raise ApiError(
                    "That feedback request expired. Send it again.",
                    code="feedback_not_found", status_code=404)
            # Slow upstream (FormSubmit): the browser polls the delivery status.
            return _json({"ok": True, "id": delivery_id, "status": "sending"}, 202)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("submit_feedback failed")
            return _json({"error": {"code": "internal_error", "message": "Could not send feedback right now."}}, 500)

    async def feedback_delivery(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            result = await run_in_threadpool(
                mgr.feedback_delivery_status,
                request.path_params["job_id"], token, request.path_params["delivery_id"],
            )
            return _json(result)
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("feedback_delivery failed")
            return _json({"error": {
                "code": "internal_error", "message": "Could not check feedback delivery.",
            }}, 500)

    async def export_zip(request: Request) -> Response:
        mgr = manager_getter()
        try:
            token = _require_token(request)
            path, filename = await run_in_threadpool(
                mgr.ensure_zip, request.path_params["job_id"], token)
            return FileResponse(
                path,
                media_type="application/zip",
                filename=filename,
                headers={"Cache-Control": "no-store"},
            )
        except ApiError as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("export_zip failed")
            return _json({"error": {"code": "internal_error", "message": "Could not build the ZIP."}}, 500)

    return [
        Route("/api/health", health, methods=["GET"]),
        Route("/api/assets/fonts/{name}", font_asset, methods=["GET"]),
        Route("/api/uploads", create_upload, methods=["POST"]),
        Route("/api/uploads/{upload_id}", append_upload, methods=["POST"]),
        Route("/api/uploads/{upload_id}", cancel_upload, methods=["DELETE"]),
        Route("/api/jobs", create_job, methods=["POST"]),
        Route("/api/jobs/{job_id}/panels/restore-all", restore_all, methods=["POST"]),
        Route("/api/jobs/{job_id}/panels/{panel_id}/preview", panel_preview, methods=["GET"]),
        Route("/api/jobs/{job_id}/panels/{panel_id}/source", panel_source, methods=["GET"]),
        Route("/api/jobs/{job_id}/panels/{panel_id}/duplicate", duplicate_panel, methods=["POST"]),
        Route("/api/jobs/{job_id}/panels/{panel_id}", patch_panel, methods=["PATCH"]),
        Route("/api/jobs/{job_id}/feedback", submit_feedback, methods=["POST"]),
        Route("/api/jobs/{job_id}/feedback/{delivery_id}", feedback_delivery, methods=["GET"]),
        Route("/api/jobs/{job_id}/export.zip", export_zip, methods=["GET"]),
        Route("/api/jobs/{job_id}/cancel", cancel_job, methods=["POST"]),
        Route("/api/jobs/{job_id}", get_job, methods=["GET"]),
    ]


class ApiGuardMiddleware:
    """ASGI middleware: enforce upload body cap, security + cache headers on /api/*."""

    def __init__(self, app: Any, max_request_bytes: int = config.MAX_REQUEST_BYTES):
        self.app = app
        self.max_request_bytes = int(max_request_bytes)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or not str(scope.get("path", "")).startswith("/api/"):
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        method = str(scope.get("method", "GET")).upper()
        is_upload_chunk = path.startswith("/api/uploads")
        if (path == "/api/jobs" and method == "POST") or (is_upload_chunk and method in ("POST", "DELETE")):
            headers = {k.lower(): v for k, v in (scope.get("headers") or [])}
            raw_len = headers.get(b"content-length")
            length: int | None
            if raw_len is None:
                if not is_upload_chunk:
                    await _send_json(send, 411, {
                        "error": {
                            "code": "length_required",
                            "message": "Upload must include a Content-Length header.",
                        }
                    })
                    return
                length = None
            else:
                try:
                    length = int(raw_len)
                except (TypeError, ValueError):
                    length = -1
                if length < 0:
                    await _send_json(send, 400, {
                        "error": {"code": "bad_request", "message": "Invalid Content-Length header."}
                    })
                    return
                if length > self.max_request_bytes:
                    await _send_json(send, 413, {
                        "error": {
                            "code": "too_large",
                            "message": (
                                f"That upload is over the {config.MAX_UPLOAD_MB} MB limit. "
                                "Trim the PDF or remove a few images, then try again."
                            ),
                        }
                    })
                    return

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers = list(message.get("headers") or [])
                lower_names = {k.lower() for k, _ in headers}
                if b"x-content-type-options" not in lower_names:
                    headers.append((b"x-content-type-options", b"nosniff"))
                if b"referrer-policy" not in lower_names:
                    headers.append((b"referrer-policy", b"no-referrer"))
                if b"cache-control" not in lower_names:
                    headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


async def _send_json(send: Any, status: int, body: dict[str, Any]) -> None:
    raw = json.dumps(body).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(raw)).encode("ascii")),
            (b"cache-control", b"no-store"),
            (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"no-referrer"),
        ],
    })
    await send({"type": "http.response.body", "body": raw})


async def api_exception_handler(request: Request, exc: Exception) -> Response:
    if isinstance(exc, ApiError):
        return _error_response(exc)
    logger.exception("unhandled API exception")
    return _json({"error": {"code": "internal_error", "message": "Unexpected server error."}}, 500)


def build_middleware() -> list[Any]:
    from starlette.middleware import Middleware

    return [Middleware(ApiGuardMiddleware, max_request_bytes=config.MAX_REQUEST_BYTES)]
