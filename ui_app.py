"""Streamlit page that mounts the PanelCut custom component (full-viewport app)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st
from PIL import Image

from panelcut.config import ASSETS_DIR, public_config

with Image.open(ASSETS_DIR / "favicon.png") as _favicon_img:
    _FAVICON = _favicon_img.convert("RGBA").copy()

st.set_page_config(
    page_title="PanelCut — Manhwa panel extractor",
    page_icon=_FAVICON,
    layout="wide",
    initial_sidebar_state="collapsed",
)

# The custom component owns the whole viewport. Keep Streamlit chrome out of the
# design; this is the only global CSS the app injects (component styles live in
# an isolated shadow root inside panelcut/assets/app.css).
#
# Fonts must be declared here, in document scope: Chromium ignores @font-face
# rules that live inside a shadow root, but it does let shadow trees use font
# families registered by the host document. Files are self-hosted by
# /api/assets/fonts/* (see panelcut/routes.py) — no runtime CDN.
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
      html, body {
        height: 100%; margin: 0; background: #F3EDE1;
        overflow: hidden; overflow: clip; overscroll-behavior: none;
      }
      #root > div { height: 100%; }
      .stApp {
        background: #F3EDE1; height: 100dvh;
        overflow: hidden; overflow: clip; overscroll-behavior: none;
      }
      header[data-testid="stHeader"], [data-testid="stToolbar"],
      [data-testid="stDecoration"], [data-testid="stStatusWidget"],
      [data-testid="stAppEmbedMenu"], a[data-testid="stSkipToContent"],
      footer { display: none !important; }
      [data-testid="stMain"]:focus { outline: none !important; }
      [data-testid="stAppViewContainer"] { padding: 0 !important; height: 100dvh; }
      [data-testid="stMain"] { padding: 0 !important; height: 100dvh; }
      .stMainBlockContainer, .block-container {
        padding: 0 !important; margin: 0 !important; max-width: 100% !important;
        height: 100dvh;
      }
      [data-testid="stVerticalBlock"] { gap: 0 !important; }
      /* The component mount (key="panelcut_app") fills the viewport exactly.
         Never give it a fixed pixel height: on taller screens the wrapper would
         be shorter than the viewport (or become a second scroll container). */
      .st-key-panelcut_app {
        height: 100dvh !important;
        margin: 0 !important;
      }
      .st-key-panelcut_app > div,
      .st-key-panelcut_app .stBidiComponent,
      .st-key-panelcut_app [data-testid="stBidiComponentIsolated"] {
        height: 100% !important;
        min-height: 0 !important;
      }
      /* #cl-app is the ONLY scroll container in the page. Every Streamlit wrapper
         around it is locked with `clip` (unlike `hidden`, `clip` never creates a
         scroll container), so scrollIntoView / focus / anchors cannot shift the
         shell and expose the page background below or hide the sticky header. */
      #root, #root > div, [data-testid="stAppViewContainer"], [data-testid="stMain"],
      .stMainBlockContainer, .block-container, [data-testid="stVerticalBlock"],
      [data-testid="stElementContainer"], .st-key-panelcut_app, .st-key-panelcut_app > div,
      .st-key-panelcut_app .stBidiComponent, .st-key-panelcut_app [data-testid="stBidiComponentIsolated"] {
        overflow: hidden !important;
        overflow: clip !important;
        overscroll-behavior: none !important;
      }
    </style>
    """
)

_HTML = (ASSETS_DIR / "app.html").read_text(encoding="utf-8")
_CSS = (ASSETS_DIR / "app.css").read_text(encoding="utf-8")
_JS = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")

_PANELCUT = st.components.v2.component(
    "panelcut_app",
    html=_HTML,
    css=_CSS,
    js=_JS,
)

result = _PANELCUT(
    key="panelcut_app",
    data={"config": public_config()},
    width="stretch",
    height="stretch",
)
