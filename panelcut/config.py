"""PanelCut configuration: limits, paths and ETA tuning."""

from __future__ import annotations

import math
import os
import tempfile
from pathlib import Path

VERSION = "1.1.0"

# ---- Upload / compute limits (authoritative, enforced server-side) --------
MAX_UPLOAD_MB = 15
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024          # 15,728,640 bytes
MULTIPART_OVERHEAD_BYTES = 1 * 1024 * 1024              # boundary/headers/fields
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + MULTIPART_OVERHEAD_BYTES  # 16 MiB

MAX_PDF_COUNT = 1
MAX_PDF_PAGES = 40
MAX_IMAGES = 10
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
ALLOWED_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".webp")

MAX_IMAGE_PIXELS = 36_000_000
MAX_TOTAL_IMAGE_PIXELS = 120_000_000
MAX_TOTAL_PDF_PIXELS = 500_000_000
MAX_PAGE_PIXELS = 64_000_000
RENDER_WIDTH = 1600

# ---- Queue / concurrency ---------------------------------------------------
QUEUE_CAPACITY = 6                 # waiting jobs; plus 1 active job
MAX_ACTIVE_PER_CLIENT = 1
MAX_COMPLETED_JOBS = 12
JOB_IDLE_TTL_SECONDS = 45 * 60
JOB_MAX_TTL_SECONDS = 3 * 60 * 60
JANITOR_INTERVAL_SECONDS = 30

# ---- Media -----------------------------------------------------------------
PREVIEW_MAX_DIM = 2200
PREVIEW_QUALITY = 86
EXPORT_QUALITY = 95
PNG_COMPRESSION = 2

# ---- ETA model (seconds per megapixel of planned page pixels) --------------
# Calibrated on synthetic fixtures and adjusted conservatively for shared
# Community Cloud CPUs (see handoff.md).  The manager adapts to real timings.
SPEED_MIN_S_PER_MP = 0.03
SPEED_MAX_S_PER_MP = 6.0


def _parse_speed_prior(raw: str | None) -> float:
    """Parse the ETA prior, falling back to 0.42 on bad operator input."""
    try:
        value = float(raw) if raw not in (None, "") else 0.42
    except (TypeError, ValueError):
        return 0.42
    if not math.isfinite(value):
        return 0.42
    return min(SPEED_MAX_S_PER_MP, max(SPEED_MIN_S_PER_MP, value))


SPEED_PRIOR_S_PER_MP = _parse_speed_prior(
    os.environ.get("PANELCUT_SPEED_PRIOR")
    or os.environ.get("CUTLINE_SPEED_PRIOR")
    or "0.42"
)
FINALIZE_BASE_SECONDS = 0.7
FINALIZE_PER_PANEL_SECONDS = 0.03
EXPECTED_PANELS_PER_PAGE = 1.4      # prior for preview-count finalize estimates
MAX_EXPECTED_PANELS = 40
FINALIZE_QUEUE_SLACK_SECONDS = 0.8  # unknown panel count while a job is still queued
SPEED_BLEND_MIN_MP = 6.0            # own-job measurements start mattering here
SPEED_EMA_ALPHA = 0.30

# ---- Feedback (anonymous, forwarded to the maker's inbox) ------------------
# Default delivery: SilentForms (https://silentforms.com) emails each submission
# to the maker's inbox and answers in about a second.  The access key only
# routes submissions to that inbox - it is not a secret and is meant to sit in
# public HTML, so the UI posts to SilentForms directly.  Override with
# PANELCUT_FEEDBACK_WEBHOOK to use a Formspree/Zapier-style JSON webhook (the
# UI then sends through our API route), PANELCUT_SILENTFORMS_KEY to rotate the
# key, or set the webhook to "off" to disable the feedback prompt.  Nothing is
# stored on the server.
FEEDBACK_WEBHOOK_DEFAULT = "https://silentforms.com/api/submit"
FEEDBACK_SILENTFORMS_KEY_DEFAULT = "8d0dcbd1775f7042901fa9d39ec40af400fba04c30dd9727b64f3a4db7dd0cc7"
FEEDBACK_MAX_CHARS = 1200
FEEDBACK_RATE_LIMIT = 3                 # submissions ...
FEEDBACK_RATE_WINDOW_SECONDS = 600      # ... per job per 10 minutes
FEEDBACK_CATEGORIES = ("feature", "improve", "bug", "other")
FEEDBACK_DELIVERY_TIMEOUT_SECONDS = 30.0


def get_feedback_webhook() -> str:
    """Delivery URL for feedback, or "" when feedback is switched off."""
    raw = os.environ.get("PANELCUT_FEEDBACK_WEBHOOK")
    if raw is None:
        return FEEDBACK_WEBHOOK_DEFAULT
    val = raw.strip()
    if val.lower() in ("", "off", "none", "false", "0", "disabled"):
        return ""
    return val


def get_feedback_access_key() -> str:
    """SilentForms access key for the default feedback endpoint."""
    raw = os.environ.get("PANELCUT_SILENTFORMS_KEY")
    return raw.strip() if raw and raw.strip() else FEEDBACK_SILENTFORMS_KEY_DEFAULT


def feedback_enabled() -> bool:
    return bool(get_feedback_webhook())


def feedback_transport() -> str:
    """How the UI delivers feedback.

    ``"browser"`` (default SilentForms endpoint): the UI posts straight to
    SilentForms, which answers in about a second with a JSON confirmation.
    ``"server"`` (custom PANELCUT_FEEDBACK_WEBHOOK): the UI posts to our API
    route, which forwards the note and returns the outcome.
    """
    return "browser" if get_feedback_webhook() == FEEDBACK_WEBHOOK_DEFAULT else "server"


def dev_mode(hostname: str | None = None) -> bool:
    """True when developer-facing error details should be shown.

    ``PANELCUT_DEBUG=1`` forces dev mode on (e.g. to debug a deployed copy);
    ``PANELCUT_DEBUG=0`` forces it off.  When the variable is unset, local
    hosts (localhost / 127.0.0.1 / ::1 / *.local) count as development.
    """
    raw = os.environ.get("PANELCUT_DEBUG")
    if raw is not None and raw.strip() != "":
        return raw.strip().lower() in ("1", "true", "yes", "on", "dev")
    host = (hostname or "").strip().lower()
    if not host:
        return False
    if host.startswith("["):
        host = host[1:].split("]", 1)[0]
    elif host.count(":") == 1:
        host = host.split(":", 1)[0]
    return host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local")


# ---- Filesystem ------------------------------------------------------------
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
FONT_NAMES = {
    "anton-400.woff2",
    "dm-sans.woff2",
    "dm-sans-italic.woff2",
    "instrument-serif-italic.woff2",
    "jetbrains-mono.woff2",
}


def get_data_dir() -> Path:
    """Runtime data directory.  Always ephemeral OS temp storage by default."""
    override = os.environ.get("PANELCUT_DATA_DIR") or os.environ.get("CUTLINE_DATA_DIR")
    base = Path(override) if override else Path(tempfile.gettempdir()) / "panelcut_jobs"
    return base


def public_config() -> dict:
    """Limits + public settings exposed to the frontend."""
    from . import analytics

    return {
        "version": VERSION,
        "maxUploadMb": MAX_UPLOAD_MB,
        "maxUploadBytes": MAX_UPLOAD_BYTES,
        "maxPdfPages": MAX_PDF_PAGES,
        "maxImages": MAX_IMAGES,
        "queueCapacity": QUEUE_CAPACITY,
        "imageExtensions": list(IMAGE_EXTENSIONS),
        "allowedExtensions": list(ALLOWED_EXTENSIONS),
        "maxImagePixels": MAX_IMAGE_PIXELS,
        "maxTotalImagePixels": MAX_TOTAL_IMAGE_PIXELS,
        "ttlMinutes": JOB_IDLE_TTL_SECONDS // 60,
        "feedbackEnabled": feedback_enabled(),
        "feedbackMaxChars": FEEDBACK_MAX_CHARS,
        "feedbackTransport": feedback_transport(),
        # Default SilentForms endpoint + public routing key (used for the
        # browser-direct send); empty for custom webhooks, which go via /api.
        "feedbackEndpoint": (
            get_feedback_webhook() if feedback_transport() == "browser" else ""
        ),
        "feedbackKey": (
            get_feedback_access_key() if feedback_transport() == "browser" else ""
        ),
        "devMode": dev_mode(),
        "analytics": analytics.public_config(),
    }
