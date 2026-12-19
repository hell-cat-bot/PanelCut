"""Anonymous feedback forwarding for PanelCut.

Nothing is stored on the server.  A validated feedback payload is POSTed as
JSON to the configured webhook (default: FormSubmit's AJAX endpoint, which
emails it to the maker's inbox).  Only the category, message, app version and
timestamp are sent - no job ID, file names, client ID or user identifier.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from . import config

CATEGORY_LABELS = {
    "feature": "Feature idea",
    "improve": "Improve workflow",
    "bug": "Something broke",
    "other": "Other",
}


class FeedbackDeliveryError(Exception):
    """The feedback webhook could not be reached or rejected the message."""


def deliver(payload: dict[str, Any]) -> None:
    """Forward one validated feedback payload ({category, message})."""
    webhook = config.get_feedback_webhook()
    if not webhook:
        raise FeedbackDeliveryError("Feedback delivery is disabled.")
    try:
        from urllib.parse import urlparse

        scheme = urlparse(webhook).scheme.lower()
        if scheme not in ("http", "https"):
            raise FeedbackDeliveryError("Feedback webhook must be an http(s) URL.")
    except ValueError as exc:
        raise FeedbackDeliveryError("Feedback webhook is not a valid URL.") from exc

    category = str(payload.get("category", "other"))
    label = CATEGORY_LABELS.get(category, "Other")
    body = {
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
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        webhook,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"PanelCut/{config.VERSION} (feedback)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            status = int(getattr(resp, "status", 200))
            raw = resp.read(2048) or b""
    except urllib.error.HTTPError as exc:
        raise FeedbackDeliveryError(f"Feedback service returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise FeedbackDeliveryError(str(exc)) from exc
    if status < 200 or status >= 300:
        raise FeedbackDeliveryError(f"Feedback service returned HTTP {status}.")
    if raw:
        try:
            parsed = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            parsed = None
        if isinstance(parsed, dict) and str(parsed.get("success", "")).strip().lower() == "false":
            message = str(parsed.get("message") or "Feedback service rejected the message.")
            raise FeedbackDeliveryError(message)
