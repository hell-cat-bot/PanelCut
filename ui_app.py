"""Streamlit page that mounts the Cutline custom component (full-viewport app)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from cutline.config import ASSETS_DIR, public_config

st.set_page_config(
    page_title="Cutline — Manhwa panel extractor",
    page_icon="✂",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# The custom component owns the whole viewport. Keep Streamlit chrome out of the
# design; this is the only global CSS the app injects (component styles live in
# an isolated shadow root inside cutline/assets/app.css).
#
# Fonts must be declared here, in document scope: Chromium ignores @font-face
# rules that live inside a shadow root, but it does let shadow trees use font
# families registered by the host document. Files are self-hosted by
# /api/assets/fonts/* (see cutline/routes.py) — no runtime CDN.
st.html(
    """
    <style>
      @font-face {
        font-family: "Anton"; font-style: normal; font-weight: 400; font-display: swap;
        src: url("/api/assets/fonts/anton-400.woff2") format("woff2");
      }
      @font-face {
        font-family: "DM Sans"; font-style: normal; font-weight: 100 1000; font-display: swap;
        src: url("/api/assets/fonts/dm-sans.woff2") format("woff2");
      }
      @font-face {
        font-family: "DM Sans"; font-style: italic; font-weight: 100 1000; font-display: swap;
        src: url("/api/assets/fonts/dm-sans-italic.woff2") format("woff2");
      }
      @font-face {
        font-family: "Instrument Serif"; font-style: italic; font-weight: 400; font-display: swap;
        src: url("/api/assets/fonts/instrument-serif-italic.woff2") format("woff2");
      }
      @font-face {
        font-family: "JetBrains Mono"; font-style: normal; font-weight: 400 800; font-display: swap;
        src: url("/api/assets/fonts/jetbrains-mono.woff2") format("woff2");
      }
      html { color-scheme: light; }
      html, body { height: 100%; margin: 0; background: #F3EDE1; overflow: hidden; }
      #root > div { height: 100%; }
      .stApp { background: #F3EDE1; height: 100dvh; overflow: hidden; }
      header[data-testid="stHeader"], [data-testid="stToolbar"],
      [data-testid="stDecoration"], [data-testid="stStatusWidget"],
      [data-testid="stAppEmbedMenu"], a[data-testid="stSkipToContent"],
      footer { display: none !important; }
      [data-testid="stMain"]:focus { outline: none !important; }
      [data-testid="stAppViewContainer"] { padding: 0 !important; height: 100dvh; overflow: hidden; }
      [data-testid="stMain"] { padding: 0 !important; height: 100dvh; overflow: hidden; }
      .stMainBlockContainer, .block-container {
        padding: 0 !important; margin: 0 !important; max-width: 100% !important;
        height: 100dvh; overflow: hidden;
      }
      [data-testid="stVerticalBlock"] { gap: 0 !important; }
      [data-testid="stElementContainer"]:has(> div > .stCustomComponentV2),
      [data-testid="stElementContainer"]:has(> .stCustomComponentV2) {
        height: 100dvh !important; margin: 0 !important;
      }
      .stCustomComponentV2 { height: 100dvh !important; width: 100% !important; }
      .stCustomComponentV2 > div { height: 100dvh !important; }
    </style>
    """
)

_HTML = (ASSETS_DIR / "app.html").read_text(encoding="utf-8")
_CSS = (ASSETS_DIR / "app.css").read_text(encoding="utf-8")
_JS = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")

_CUTLINE = st.components.v2.component(
    "cutline_app",
    html=_HTML,
    css=_CSS,
    js=_JS,
)

result = _CUTLINE(
    key="cutline_app",
    data={"config": public_config()},
    width="stretch",
    height=900,
)
