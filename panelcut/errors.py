"""Typed API errors shared by validation, jobs and routes."""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """An error that maps cleanly onto a JSON API response."""

    def __init__(self, message: str, code: str = "bad_request", status_code: int = 400,
                 extra: dict[str, Any] | None = None, detail: str | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.extra = extra or {}
        self.detail = detail

    def payload(self) -> dict[str, Any]:
        error: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.detail:
            error["detail"] = self.detail
        body: dict[str, Any] = {"error": error}
        body.update(self.extra)
        return body


class ValidationError(ApiError):
    def __init__(self, message: str, code: str = "invalid_upload",
                 extra: dict[str, Any] | None = None):
        super().__init__(message, code=code, status_code=422, extra=extra)


class JobNotFound(ApiError):
    def __init__(self, message: str = "This session has expired or no longer exists. Upload your files again."):
        super().__init__(message, code="expired", status_code=404)


class BusyError(ApiError):
    def __init__(self, message: str, eta_seconds: float):
        super().__init__(
            message,
            code="busy",
            status_code=503,
            extra={"eta_seconds": int(round(max(0.0, eta_seconds))), "retryable": True},
        )


class ClientBusyError(ApiError):
    def __init__(self, job_id: str, eta_seconds: float, message: str | None = None):
        super().__init__(
            message or "You already have a chapter in progress. Wait for it to finish or cancel it first.",
            code="client_busy",
            status_code=409,
            extra={"job_id": job_id, "eta_seconds": int(round(max(0.0, eta_seconds)))},
        )


class EmptyExportError(ApiError):
    def __init__(self):
        super().__init__(
            "No kept panels to export. Restore or keep at least one panel.",
            code="empty_export",
            status_code=409,
        )


class PanelNotFound(ApiError):
    def __init__(self):
        super().__init__("That panel no longer exists.", code="panel_not_found", status_code=404)
