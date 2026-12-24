"""PanelCut ASGI entrypoint for Streamlit Community Cloud.

Deploy this file as the app entrypoint (``streamlit run streamlit_app.py``).
It wraps the real Streamlit page (``ui_app.py``) with Starlette ``/api/*``
routes, upload-size middleware and lifespan hooks for the single-worker job
manager.  All heavy work happens in that worker thread; ``ui_app.py`` only
mounts the PanelCut custom component.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import streamlit as st
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from panelcut.analytics import get_posthog
from panelcut.errors import ApiError
from panelcut.jobs import get_manager
from panelcut.posthog_logs import posthog_logger, setup_posthog_logs
from panelcut.routes import (
    api_exception_handler,
    build_middleware,
    build_routes,
)

APP_DIR = Path(__file__).resolve().parent
# Entrypoint file is monitored by Community Cloud for full redeploys/reboots;
# touching it intentionally forces the running process to reload panelcut.*.
# Feedback now ships via SilentForms (config.public_config() exposes its
# public endpoint + routing key to the component).


@asynccontextmanager
async def lifespan(_app):
    manager = get_manager()
    get_posthog()  # build the client at startup so exception autocapture is active
    setup_posthog_logs()
    posthog_logger.info("panelcut server started")
    try:
        yield {"manager": manager}
    finally:
        manager.shutdown()


def capture_script_error(exc: Exception) -> None:
    """Report uncaught page errors; returning None keeps Streamlit's error display."""
    client = get_posthog()
    if client:
        client.capture_exception(exc)


async def capture_server_error(_request: Request, exc: Exception) -> PlainTextResponse:
    """Report uncaught HTTP errors, keeping Starlette's default 500 response."""
    client = get_posthog()
    if client:
        client.capture_exception(exc)
    return PlainTextResponse("Internal Server Error", status_code=500)


app = st.App(
    APP_DIR / "ui_app.py",
    routes=build_routes(get_manager),
    middleware=build_middleware(),
    lifespan=lifespan,
    on_script_error=capture_script_error,
    exception_handlers={
        ApiError: api_exception_handler,
        Exception: capture_server_error,
    },
)
