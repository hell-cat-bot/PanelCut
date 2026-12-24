"""PostHog client for PanelCut: one instance per process, via ``get_posthog()``."""

from __future__ import annotations

import atexit
import logging
import os
import threading
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from posthog import Posthog

logger = logging.getLogger("panelcut.analytics")

# Local development; variables already set in the environment take precedence.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

_client: Posthog | None = None
_initialized = False
_client_lock = threading.Lock()


def get_posthog() -> Posthog | None:
    """Return the shared client, or None when PostHog is not configured."""
    global _client, _initialized
    with _client_lock:
        if not _initialized:
            _initialized = True
            token = (os.environ.get("POSTHOG_PROJECT_TOKEN") or "").strip()
            if token:
                _client = Posthog(
                    token,
                    host=(os.environ.get("POSTHOG_HOST") or "").strip() or None,
                    enable_exception_autocapture=True,
                )
                # Bounded, so an unreachable PostHog can't hold up process exit.
                atexit.register(_client.flush, timeout_seconds=3)
            elif os.environ.get("ENV", os.environ.get("PYTHON_ENV", "development")).lower() != "production":
                logger.warning(
                    "POSTHOG_PROJECT_TOKEN variable required by PostHog is missing or un-configured, "
                    "this causes events to be silently missed. This error stops appearing once "
                    "POSTHOG_PROJECT_TOKEN is configured"
                )
        return _client


def capture(event: str, client_id: str | None = None,
            properties: dict[str, Any] | None = None) -> None:
    """Capture an event for a browser client id, or personless without one. Never raises."""
    try:
        client = get_posthog()
        if client is None:
            return
        props = dict(properties or {})
        if client_id:
            # A browser id is not a person, so no person profile is created.
            props["$process_person_profile"] = False
            client.capture(event, distinct_id=client_id, properties=props)
        else:
            client.capture(event, properties=props)
    except Exception:
        logger.warning("PostHog capture failed for %s", event, exc_info=True)
