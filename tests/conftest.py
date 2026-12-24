"""Test-wide guards.

Keep local test runs from sending analytics to a real PostHog project if the
developer happens to have PANELCUT_POSTHOG_KEY exported in their shell. Tests
that exercise analytics set these variables explicitly with monkeypatch.
"""

from __future__ import annotations

import pytest

ANALYTICS_ENV = (
    "PANELCUT_POSTHOG_KEY",
    "PANELCUT_POSTHOG_HOST",
    "PANELCUT_POSTHOG_REPLAY",
    "PANELCUT_POSTHOG_REPLAY_SAMPLE",
    "PANELCUT_ANALYTICS_DISABLED",
    "PANELCUT_INTERNAL_CLIENT_IDS",
)


@pytest.fixture(autouse=True)
def _isolate_analytics_env(monkeypatch):
    for name in ANALYTICS_ENV:
        monkeypatch.delenv(name, raising=False)
