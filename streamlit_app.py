"""PanelCut ASGI entrypoint for Streamlit Community Cloud.

Deploy this file as the app entrypoint (``streamlit run streamlit_app.py``).
It wraps the real Streamlit page (``ui_app.py``) with Starlette ``/api/*``
routes, upload-size middleware and lifespan hooks for the single-worker job
manager.  All heavy work happens in that worker thread; ``ui_app.py`` only
mounts the PanelCut custom component.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from panelcut import analytics, posthog_logs
from panelcut.errors import ApiError
from panelcut.jobs import get_manager
from panelcut.routes import (
    api_exception_handler,
    build_middleware,
    build_routes,
)

APP_DIR = Path(__file__).resolve().parent
# Local settings; variables already set in the environment take precedence.
load_dotenv(APP_DIR / ".env")
# Entrypoint file is monitored by Community Cloud for full redeploys/reboots;
# touching it intentionally forces the running process to reload panelcut.*.
# Feedback now ships via SilentForms (config.public_config() exposes its
# public endpoint + routing key to the component).


@asynccontextmanager
async def lifespan(_app):
    manager = get_manager()
    analytics.get_client()  # start the PostHog SDK client once, at boot
    posthog_logs.setup()
    posthog_logs.logger.info("panelcut server started")
    try:
        yield {"manager": manager}
    finally:
        manager.shutdown()
        posthog_logs.shutdown()
        analytics.shutdown()


app = st.App(
    APP_DIR / "ui_app.py",
    routes=build_routes(get_manager),
    middleware=build_middleware(),
    lifespan=lifespan,
    exception_handlers={ApiError: api_exception_handler},
)
