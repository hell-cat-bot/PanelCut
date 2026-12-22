"""Anonymous feedback forwarding for PanelCut.

Nothing is stored on the server.  A validated feedback payload is POSTed as
JSON to the configured webhook (default: FormSubmit's AJAX endpoint, which
emails it to the maker's inbox).  Only the category, message, app name,
version and timestamp are sent - no job ID, file names, client ID or user
identifier.

FormSubmit's AJAX endpoint refuses requests that carry no web-server origin
(it replies ``{"success":"false","message":"Make sure you open this page
through a web server..."}`` and never sends the activation email).  Callers
therefore pass the browser's ``Origin`` header (or the app's own base URL) and
we send a sanitised ``Referer`` built from the bare origin - never the
browser's full URL, which could contain a job token.

FormSubmit can take a minute or more to answer after queueing the email, so the
route runs ``deliver`` in a background thread and returns 202 after a short
wait; API callers can poll the delivery status instead of holding one long
Cloud HTTP request open.  The default UI confirms immediately and lets the
server thread own delivery.
"""

from __future__ import annotations

import json
import re
import socket
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from . import config

CATEGORY_LABELS = {
    "feature": "Feature idea",
    "improve": "Improve workflow",
    "bug": "Something broke",
    "other": "Other",
}

MAX_RESPONSE_BYTES = 8192
SNIPPET_CHARS = 300


class FeedbackDeliveryError(Exception):
    """The feedback webhook could not be reached or rejected the message.

    ``message`` is a concise, human-readable reason that is safe to log and
    (only in development mode) show to the user.  ``status``, ``response_body``
    and ``content_type`` carry the raw upstream diagnostics.
    """

    def __init__(self, message: str, *, kind: str = "delivery", status: int | None = None,
                 response_body: str | None = None, content_type: str | None = None):
        super().__init__(message)
        self.message = message
        self.kind = kind
        self.status = int(status) if status is not None else None
        self.response_body = response_body
        self.content_type = content_type

    def detail(self) -> str:
        """One-line diagnostic for logs and the local-dev UI."""
        bits = [self.message]
        if self.response_body and self.response_body not in self.message:
            bits.append(f"Response: {self.response_body}")
        if self.content_type and "html" in self.content_type.lower() and "HTML" not in self.message:
            bits.append(f"Content-Type: {self.content_type}")
        return " | ".join(bits)[:600]


def normalise_origin(value: str | None) -> str | None:
    """Return a bare ``scheme://host[:port]`` origin, or None if unusable."""
    if value is None:
        return None
    raw = str(value).strip()
    if not raw or any(ch.isspace() or ord(ch) < 32 for ch in raw):
        return None
    try:
        parsed = urlparse(raw)
    except ValueError:
        return None
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc}"


def _snippet(raw: bytes, limit: int = SNIPPET_CHARS) -> str:
    text = raw.decode("utf-8", "replace").strip()
    text = re.sub(r"\s+", " ", text)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def _parse_json(raw: bytes) -> Any:
    if not raw or not raw.strip():
        return None
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return None


def _json_message(parsed: Any) -> str:
    """Best-effort extraction of an error message from a JSON response."""
    if isinstance(parsed, dict):
        for key in ("message", "error", "detail", "msg"):
            val = parsed.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, dict):
                nested = val.get("message") or val.get("detail")
                if isinstance(nested, str) and nested.strip():
                    return nested.strip()
    return ""


def build_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Build the anonymous JSON body sent to the webhook."""
    category = str(payload.get("category", "other"))
    label = CATEGORY_LABELS.get(category, "Other")
    return {
        "category": label,
        "message": str(payload.get("message", "")),
        "app": "PanelCut",
        "version": config.VERSION,
        "submitted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        # FormSubmit understands these optional control fields; other JSON
        # webhooks simply ignore them.
        "_subject": f"PanelCut feedback - {label}",
        "_template": "table",
        "_captcha": "false",
    }


def deliver(payload: dict[str, Any], *, origin: str | None = None) -> None:
    """Forward one validated feedback payload ({category, message}).

    Raises ``FeedbackDeliveryError`` with the upstream status/body/reason on
    any HTTP, network, configuration or rejection failure - never returns
    quietly when the service did not confirm the note.
    """
    webhook = config.get_feedback_webhook()
    if not webhook:
        raise FeedbackDeliveryError("Feedback delivery is disabled.", kind="config")
    try:
        scheme = urlparse(webhook).scheme.lower()
    except ValueError as exc:
        raise FeedbackDeliveryError("Feedback webhook is not a valid URL.", kind="config") from exc
    if scheme not in ("http", "https"):
        raise FeedbackDeliveryError(
            f"Feedback webhook must be an http(s) URL (got {scheme or 'none'}).", kind="config")

    body = build_payload(payload)
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"PanelCut/{config.VERSION} (feedback)",
    }
    safe_origin = normalise_origin(origin)
    if safe_origin:
        headers["Origin"] = safe_origin
        headers["Referer"] = safe_origin + "/"
    req = urllib.request.Request(webhook, data=data, method="POST", headers=headers)

    try:
        with urllib.request.urlopen(req, timeout=config.FEEDBACK_DELIVERY_TIMEOUT_SECONDS) as resp:
            status = int(getattr(resp, "status", 200))
            content_type = str(resp.headers.get("Content-Type") or "")
            raw = resp.read(MAX_RESPONSE_BYTES) or b""
    except urllib.error.HTTPError as exc:
        content_type = str(exc.headers.get("Content-Type") or "") if exc.headers else ""
        try:
            raw = exc.read(MAX_RESPONSE_BYTES) or b""
        except Exception:
            raw = b""
        parsed = _parse_json(raw)
        reason = _json_message(parsed) or _snippet(raw) or str(exc.reason or "").strip()
        message = f"Feedback service returned HTTP {exc.code}"
        if reason:
            message += f": {reason}"
        raise FeedbackDeliveryError(
            message, kind="http", status=exc.code,
            response_body=_snippet(raw), content_type=content_type,
        ) from exc
    except (TimeoutError, socket.timeout) as exc:
        raise FeedbackDeliveryError(
            f"Feedback request timed out after {int(config.FEEDBACK_DELIVERY_TIMEOUT_SECONDS)} seconds.",
            kind="network") from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise FeedbackDeliveryError(
            f"Could not reach the feedback service: {reason}", kind="network") from exc
    except (OSError, ValueError) as exc:
        raise FeedbackDeliveryError(
            f"Could not reach the feedback service: {type(exc).__name__}: {exc}", kind="network") from exc

    snippet = _snippet(raw)
    parsed = _parse_json(raw)
    if status < 200 or status >= 300:
        reason = _json_message(parsed) or snippet
        message = f"Feedback service returned HTTP {status}" + (f": {reason}" if reason else "")
        raise FeedbackDeliveryError(
            message, kind="http", status=status,
            response_body=snippet, content_type=content_type,
        )
    if isinstance(parsed, dict):
        success = parsed.get("success")
        if success is not None and str(success).strip().lower() in ("false", "0", "no"):
            reason = _json_message(parsed) or "The feedback service rejected the message."
            raise FeedbackDeliveryError(
                f"Feedback service rejected the note: {reason}", kind="rejected",
                status=status, response_body=snippet, content_type=content_type,
            )
        return
    if raw.strip() and ("html" in content_type.lower() or raw.lstrip().startswith(b"<")):
        raise FeedbackDeliveryError(
            f"Feedback service returned HTTP {status} with an HTML page instead of a JSON confirmation.",
            kind="unexpected_response", status=status,
            response_body=snippet, content_type=content_type,
        )
