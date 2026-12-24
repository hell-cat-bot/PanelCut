"""PostHog Logs export (OTLP) for the dedicated ``panelcut.posthog`` logger.

Only records sent to ``posthog_logger`` leave the process. The app's other
loggers and handlers are not touched.
"""

from __future__ import annotations

import logging
import os
import threading

from . import analytics  # noqa: F401  (importing it loads the repo-root .env)

logger = logging.getLogger("panelcut.analytics")

posthog_logger = logging.getLogger("panelcut.posthog")
posthog_logger.setLevel(logging.INFO)
posthog_logger.propagate = False
# Without a handler, Python would print warnings to stderr when export is off.
if not posthog_logger.handlers:
    posthog_logger.addHandler(logging.NullHandler())

_setup_lock = threading.Lock()


def setup_posthog_logs() -> None:
    """Attach the PostHog exporter once per process. Never raises or blocks on the network."""
    with _setup_lock:
        # The logger outlives module reloads, so the marker prevents a second exporter.
        if any(getattr(h, "_posthog_export", False) for h in posthog_logger.handlers):
            return
        token = (os.environ.get("POSTHOG_PROJECT_TOKEN") or "").strip()
        host = (os.environ.get("POSTHOG_HOST") or "").strip().rstrip("/")
        if not token or not host:
            if os.environ.get("ENV", os.environ.get("PYTHON_ENV", "development")).lower() != "production":
                missing = "POSTHOG_PROJECT_TOKEN" if not token else "POSTHOG_HOST"
                logger.warning(
                    "%s variable required by PostHog is missing or un-configured, "
                    "this causes events to be silently missed. This error stops appearing once "
                    "%s is configured", missing, missing,
                )
            return
        try:
            from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
            from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
            from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
            from opentelemetry.sdk.resources import Resource

            # The provider flushes itself at interpreter exit.
            provider = LoggerProvider(resource=Resource.create({"service.name": "panelcut"}))
            provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(
                endpoint=f"{host}/i/v1/logs",
                headers={"Authorization": f"Bearer {token}"},
            )))
            handler = LoggingHandler(level=logging.INFO, logger_provider=provider)
            handler._posthog_export = True
            posthog_logger.addHandler(handler)
        except Exception:
            logger.warning("PostHog log export could not be set up", exc_info=True)
