"""Anonymous product analytics for PanelCut (PostHog).

The browser captures product events directly with posthog-js, so the
Streamlit server does no work for them.  This module only exposes the public
project configuration to the frontend and forwards a handful of job-lifecycle
events from a tiny daemon queue, which keeps the API routes and extraction
worker completely off the network path.  Session recording/replay is disabled
and no recorder script or snapshot payload is ever loaded or sent.

Privacy rules:
  * No filenames, file bytes, feedback text, tokens or emails are captured.
  * The distinct id is the browser's random ``client_id``.  Person profiles are
    disabled on both the browser (``person_profiles: 'never'``) and the server
    (``$process_person_profile: false``).
  * Internal sessions (``?internal=1`` in the browser, passed as ``internal``
    in upload metadata) and deployments with ``PANELCUT_ANALYTICS_DISABLED=1``
    are skipped before anything is queued or sent.

Environment:
  PANELCUT_POSTHOG_KEY           PostHog project API key (phc_...).  Empty =
                                 analytics disabled.  A personal API key
                                 (phx_...) is rejected so it can never leak to
                                 the browser through public_config().
  PANELCUT_POSTHOG_HOST          Ingestion host.  Defaults to
                                 https://us.i.posthog.com; EU projects should
                                 use https://eu.i.posthog.com.
  PANELCUT_ANALYTICS_DISABLED    "1" kills both browser and server analytics.
  PANELCUT_INTERNAL_CLIENT_IDS   Optional comma-separated client ids to skip on
                                 the server (the browser internal flag is
                                 normally enough).
"""

from __future__ import annotations

import atexit
import json
import logging
import math
import os
import queue
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from posthog import Posthog

from . import config

logger = logging.getLogger("panelcut.analytics")

DEFAULT_HOST = "https://us.i.posthog.com"
MAX_QUEUE = 256
MAX_BATCH = 20
BATCH_WINDOW_SECONDS = 0.25
HTTP_TIMEOUT_SECONDS = 3.0
_MAX_STRING_CHARS = 256
_PROJECT_KEY_RE = re.compile(r"^phc_[A-Za-z0-9_-]{4,128}$")
_FORBIDDEN_PROPERTIES = {
    "token", "job_token", "message", "feedback", "name", "filename", "email",
    "download_name",
}


def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() not in ("0", "false", "no", "off", "disabled", "")


def posthog_key() -> str:
    """Return the public project API key, refusing personal API keys.

    Only the browser-safe project key (``phc_...``) is ever accepted; anything
    else is rejected so a pasted secret cannot leak to the page via
    ``public_config()``.
    """
    raw = (os.environ.get("PANELCUT_POSTHOG_KEY") or "").strip()
    if not raw:
        return ""
    if raw.lower().startswith("phx_"):
        logger.warning(
            "PANELCUT_POSTHOG_KEY looks like a personal PostHog API key (phx_...); "
            "use the project API key (phc_...) instead. Analytics is disabled."
        )
        return ""
    if not _PROJECT_KEY_RE.match(raw):
        logger.warning(
            "PANELCUT_POSTHOG_KEY is not a PostHog project API key (phc_...); "
            "analytics is disabled."
        )
        return ""
    return raw


def posthog_host() -> str:
    raw = (os.environ.get("PANELCUT_POSTHOG_HOST") or "").strip().rstrip("/")
    if not raw:
        return DEFAULT_HOST
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parts = urllib.parse.urlsplit(raw)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            return DEFAULT_HOST
        if any(ch.isspace() for ch in raw):
            return DEFAULT_HOST
    except ValueError:
        return DEFAULT_HOST
    path = parts.path.rstrip("/")
    return f"{parts.scheme}://{parts.netloc}{path}"


def analytics_enabled() -> bool:
    if _env_flag("PANELCUT_ANALYTICS_DISABLED", False):
        return False
    return bool(posthog_key())


def public_config() -> dict[str, Any]:
    """Non-secret settings safe to embed in the page / public_config()."""
    key = posthog_key()
    enabled = bool(key) and not _env_flag("PANELCUT_ANALYTICS_DISABLED", False)
    return {
        "enabled": enabled,
        "key": key if enabled else "",
        "host": posthog_host(),
    }


# ---- PostHog Python SDK client ---------------------------------------------
_client: Posthog | None = None
_client_ready = False
_client_lock = threading.Lock()


def _scrub_exception(event: dict[str, Any]) -> dict[str, Any]:
    """Keep exception types and stack frames; drop text that can identify users.

    Messages can quote uploaded filenames and paths, and the ASGI middleware
    tags the caller's IP address and request URL.
    """
    if event.get("event") != "$exception":
        return event
    properties = event.get("properties") or {}
    for key in ("$ip", "$current_url", "$request_path", "$user_agent", "$raw_user_agent"):
        properties.pop(key, None)
    for item in properties.get("$exception_list") or []:
        item["value"] = "[redacted]"
    return event


def _build_client() -> Posthog | None:
    if _env_flag("PANELCUT_ANALYTICS_DISABLED", False):
        return None
    key = posthog_key()
    if not key:
        env = os.environ.get("ENV", os.environ.get("PYTHON_ENV", "development"))
        if env.lower() != "production":
            logger.warning(
                "PANELCUT_POSTHOG_KEY variable required by PostHog is missing or "
                "un-configured, this causes events to be silently missed. This error "
                "stops appearing once PANELCUT_POSTHOG_KEY is configured"
            )
        return None
    try:
        return Posthog(
            key,
            host=posthog_host(),
            enable_exception_autocapture=True,
            before_send=_scrub_exception,
            timeout=HTTP_TIMEOUT_SECONDS,
            max_retries=1,
            super_properties={
                "$process_person_profile": False,
                "app_version": config.VERSION,
            },
        )
    except Exception as exc:  # noqa: BLE001 - analytics must never break the app
        logger.warning("PostHog client setup failed (%s)", type(exc).__name__)
        return None


def get_client() -> Posthog | None:
    """Return the process-wide SDK client, or None when analytics is off."""
    global _client, _client_ready
    with _client_lock:
        if not _client_ready:
            _client = _build_client()
            _client_ready = True
        return _client


def capture_exception(
    exc: BaseException,
    distinct_id: str | None,
    *,
    session_id: str | None = None,
    internal: bool = False,
) -> None:
    """Report an error the app caught itself.  Never raises."""
    client = get_client()
    if client is None or internal or distinct_id in _ignored_client_ids():
        return
    client.capture_exception(
        exc,
        distinct_id=distinct_id or None,
        properties={"$session_id": session_id} if session_id else None,
    )


def _shutdown_client() -> None:
    global _client, _client_ready
    with _client_lock:
        client, _client, _client_ready = _client, None, False
    if client is None:
        return
    try:
        # The SDK's shutdown has no timeout of its own, so bound the wait here.
        closer = threading.Thread(target=client.shutdown, daemon=True)
        closer.start()
        closer.join(timeout=HTTP_TIMEOUT_SECONDS)
    except Exception as exc:  # noqa: BLE001 - analytics must never break the app
        logger.debug("PostHog client shutdown failed (%s)", type(exc).__name__)


def _ignored_client_ids() -> set[str]:
    raw = os.environ.get("PANELCUT_INTERNAL_CLIENT_IDS") or ""
    return {part.strip() for part in raw.split(",") if part.strip()}


def _clean_properties(properties: Any) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    if not isinstance(properties, dict):
        return clean
    for key, value in properties.items():
        if not isinstance(key, str) or not key:
            continue
        if key.lower() in _FORBIDDEN_PROPERTIES:
            continue
        if value is None:
            continue
        if isinstance(value, bool):
            clean[key] = value
        elif isinstance(value, int):
            clean[key] = value
        elif isinstance(value, float):
            if math.isfinite(value):
                clean[key] = round(value, 3)
        elif isinstance(value, str):
            text = "".join(ch for ch in value if ch.isprintable()).strip()
            if text:
                clean[key] = text[:_MAX_STRING_CHARS]
    return clean


# ---- fire-and-forget capture queue -----------------------------------------
_queue: "queue.Queue[dict[str, Any]]" = queue.Queue(maxsize=MAX_QUEUE)
_worker: threading.Thread | None = None
_worker_stop = threading.Event()
_lock = threading.Lock()


def _ensure_worker() -> None:
    global _worker
    with _lock:
        if _worker is not None and _worker.is_alive():
            return
        _worker_stop.clear()
        _worker = threading.Thread(
            target=_worker_loop, name="panelcut-analytics", daemon=True
        )
        _worker.start()


def _worker_loop() -> None:
    while True:
        try:
            first = _queue.get(timeout=0.5)
        except queue.Empty:
            if _worker_stop.is_set():
                break
            continue
        batch = [first]
        deadline = time.monotonic() + BATCH_WINDOW_SECONDS
        while len(batch) < MAX_BATCH:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                batch.append(_queue.get(timeout=remaining))
            except queue.Empty:
                break
        if batch:
            _post_batch(batch)
        if _worker_stop.is_set() and _queue.empty():
            break


def _post_batch(batch: list[dict[str, Any]]) -> None:
    key = posthog_key()
    if not key or not batch:
        return
    body = json.dumps({"api_key": key, "batch": batch}, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        f"{posthog_host()}/batch/",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": f"PanelCut/{config.VERSION}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            response.read(1024)
    except Exception as exc:  # noqa: BLE001 - analytics must never break the app
        logger.debug("analytics batch failed (%s): %s", type(exc).__name__, exc)


def capture(
    event: str,
    distinct_id: str | None,
    properties: dict[str, Any] | None = None,
    *,
    session_id: str | None = None,
    internal: bool = False,
    timestamp: str | None = None,
) -> bool:
    """Queue one anonymous event for PostHog.  Never blocks or raises."""
    if internal or not analytics_enabled():
        return False
    if not isinstance(event, str) or not event.strip():
        return False
    distinct = str(distinct_id or "").strip()[:128]
    if not distinct or distinct in _ignored_client_ids():
        return False

    ts = timestamp or datetime.now(timezone.utc).isoformat()
    props = {
        "$lib": "panelcut-server",
        "$lib_version": config.VERSION,
        "$process_person_profile": False,
        "$geoip_disable": True,
        "app_version": config.VERSION,
    }
    props.update(_clean_properties(properties))
    if isinstance(session_id, str):
        sid = "".join(ch for ch in session_id if ch.isprintable()).strip()[:128]
        if sid:
            props["$session_id"] = sid
    props["distinct_id"] = distinct

    # PostHog batch items carry the timestamp at the top level (same shape
    # posthog-js sends in its capture-body batch payload).
    item = {"event": event.strip()[:64], "properties": props, "timestamp": ts}
    try:
        _queue.put_nowait(item)
    except queue.Full:
        logger.debug("analytics queue full; dropping %s", event)
        return False
    _ensure_worker()
    return True


def flush(timeout: float = 3.0) -> None:
    """Wait briefly for queued events to drain (used on shutdown/tests)."""
    deadline = time.monotonic() + max(0.0, timeout)
    while not _queue.empty() and time.monotonic() < deadline:
        time.sleep(0.02)


def shutdown(timeout: float = 2.5) -> None:
    """Stop the worker after giving queued events a chance to flush."""
    global _worker
    _shutdown_client()
    with _lock:
        worker = _worker
        if worker is None:
            return
        _worker_stop.set()
        _worker = None
    worker.join(timeout=timeout)


atexit.register(shutdown)
