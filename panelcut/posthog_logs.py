"""PostHog Logs export (OTLP over HTTP) for a few purpose-written lines.

Only records sent to the ``panelcut.posthog_logs`` logger leave the process;
the app's other loggers are not exported.  It uses the same settings as
analytics (``PANELCUT_POSTHOG_KEY``, ``PANELCUT_POSTHOG_HOST``,
``PANELCUT_ANALYTICS_DISABLED``) and follows the same privacy rules: no
filenames, tokens, feedback text or error messages, and internal sessions are
skipped.
"""

from __future__ import annotations

import logging
from typing import Any

from . import analytics, config

logger = logging.getLogger("panelcut.posthog_logs")

EXPORT_TIMEOUT_SECONDS = 3.0
_HANDLER_MARK = "_panelcut_posthog_provider"


def setup() -> None:
    """Attach the exporter once.  No-op when analytics is off.  Never raises."""
    if not analytics.analytics_enabled():
        return
    if any(hasattr(h, _HANDLER_MARK) for h in logger.handlers):
        return
    try:
        from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
        from opentelemetry.instrumentation.logging.handler import LoggingHandler
        from opentelemetry.sdk.logs import LoggerProvider
        from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
        from opentelemetry.sdk.resources import Resource

        provider = LoggerProvider(
            resource=Resource.create(
                {"service.name": "panelcut", "service.version": config.VERSION}
            )
        )
        # Batched on a background thread, so logging never waits on PostHog.
        provider.add_log_record_processor(
            BatchLogRecordProcessor(
                OTLPLogExporter(
                    endpoint=f"{analytics.posthog_host()}/i/v1/logs",
                    headers={"Authorization": f"Bearer {analytics.posthog_key()}"},
                    timeout=EXPORT_TIMEOUT_SECONDS,
                )
            )
        )
        handler = LoggingHandler(level=logging.INFO, logger_provider=provider)
        setattr(handler, _HANDLER_MARK, provider)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    except Exception as exc:  # noqa: BLE001 - log export must never break the app
        logging.getLogger("panelcut.analytics").warning(
            "PostHog log export setup failed (%s)", type(exc).__name__
        )


def job_log(level: int, message: str, job: Any, **attributes: Any) -> None:
    """Log one job lifecycle line, linked to the anonymous browser session."""
    if job.internal or job.client_id in analytics._ignored_client_ids():
        return
    extra = {
        "job_id": job.id,
        "file_kind": job.kind,
        "pages": job.page_count,
        "posthogDistinctId": job.client_id,
        **attributes,
    }
    if job.analytics_session_id:
        extra["sessionId"] = job.analytics_session_id
    logger.log(level, message, extra=extra)


def shutdown() -> None:
    """Flush pending records and detach the exporter."""
    for handler in list(logger.handlers):
        provider = getattr(handler, _HANDLER_MARK, None)
        if provider is None:
            continue
        logger.removeHandler(handler)
        try:
            provider.shutdown()
        except Exception as exc:  # noqa: BLE001 - log export must never break the app
            logging.getLogger("panelcut.analytics").debug(
                "PostHog log export shutdown failed (%s)", type(exc).__name__
            )
