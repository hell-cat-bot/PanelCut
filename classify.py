"""Candidate scoring: keep artwork panels, drop text-only boxes and filler.

The classifier is purely classical/statistical (no OCR, no ML):
  * dark ink + coloured pixels form the content mask
  * connected components of that mask are split into glyph-like, outline-like
    and artwork-like ink
  * speech bubbles / text boxes are recognised as white blobs whose *holes*
    are made only of glyph/outline ink (no artwork)
  * white-on-dark text bubbles are recognised from bright glyph components
    surrounded by large solid dark regions
  * filler = nearly featureless solid/gradient bands (black bars, blank fades)

All pixel-size constants are expressed relative to a reference page width of
800 px and scaled by ``W / 800``.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

import cv2
import numpy as np

REF_WIDTH = 800.0


@dataclass
class Features:
    width: int
    height: int
    white: float
    colored: float
    detail: float
    cell_detail: float
    ink_frac: float
    glyph_frac: float
    outline_frac: float
    art_frac: float
    art_cov: float
    darkcov: float
    bright_glyph_cov: float
    bubble_cov: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _content_masks(crop: np.ndarray, s: float):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    mn = crop.min(axis=2).astype(np.int16)
    mx = crop.max(axis=2).astype(np.int16)
    chroma = mx - mn
    ink = ((gray < 200) | (chroma > 45)).astype(np.uint8)
    white = (mn >= 238).astype(np.uint8)
    return gray, chroma, ink, white


def extract_features(crop: np.ndarray, page_width: int | None = None) -> Features:
    """Compute classification features for a candidate crop (BGR).

    ``page_width`` is the width of the full page the crop came from.  Pixel
    size limits (glyph sizes, etc.) are scaled by ``page_width / 800`` so
    narrow inset panels are classified with the same absolute thresholds as
    full-width ones.
    """
    H, W = crop.shape[:2]
    ref_w = page_width if page_width else W
    s = max(ref_w, 1) / REF_WIDTH
    area = max(1, H * W)
    gray, chroma, ink, white = _content_masks(crop, s)
    colored = chroma > 45

    # --- local detail (edge) map, computed on a slightly blurred gray image ---
    sigma = max(0.6, 1.2 * s)
    gb = cv2.GaussianBlur(gray, (0, 0), sigma)
    gx = cv2.Sobel(gb, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gb, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    detail_mask = (mag > 55).astype(np.uint8)
    detail = float(detail_mask.mean())

    # fraction of 32 px cells that contain detail -> "is artwork spread out?"
    cell = max(8, int(round(32 * s)))
    ch, cw = H // cell, W // cell
    if ch >= 1 and cw >= 1:
        cells = detail_mask[:ch * cell, :cw * cell].reshape(ch, cell, cw, cell).mean(axis=(1, 3))
        cell_detail = float((cells > 0.02).mean())
    else:
        cell_detail = float(detail > 0.02)

    # --- connected components of the ink mask ---
    n, lab, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    total_ink = int(ink.sum())
    glyph_mask = np.zeros((H, W), np.uint8)
    outline_mask = np.zeros((H, W), np.uint8)
    art = 0
    dark_filled = 0
    min_a = max(4, int(round(8 * s * s)))
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a < min_a:
            continue
        fill = a / max(1, w * h)
        if h <= 80 * s and w <= 600 * s and a <= 5000 * s * s and fill > 0.08:
            glyph_mask[lab == i] = 1
        elif fill < 0.12 and (w > 100 * s or h > 100 * s):
            outline_mask[lab == i] = 1
        else:
            art += a
            if fill > 0.45 and a > 0.02 * area and gray[y:y + h, x:x + w].mean() < 90:
                dark_filled += a
    glyph = int(glyph_mask.sum())
    outline = int(outline_mask.sum())

    # --- bright glyph components surrounded by dark (white text on dark) ---
    bright = (gray > 210).astype(np.uint8)
    nb, _, sb, _ = cv2.connectedComponentsWithStats(bright, 8)
    bright_glyph = 0
    ring = max(2, int(round(6 * s)))
    for i in range(1, nb):
        x, y, w, h, a = sb[i]
        if a < min_a or h > 80 * s or a > 5000 * s * s:
            continue
        yy0, yy1 = max(0, y - ring), min(H, y + h + ring)
        xx0, xx1 = max(0, x - ring), min(W, x + w + ring)
        if (gray[yy0:yy1, xx0:xx1] < 90).mean() > 0.45:
            bright_glyph += a

    # --- speech bubble / text box detection (white blob with text-only holes) ---
    text_ink = (glyph_mask | outline_mask) > 0
    art_ink = (ink > 0) & ~text_ink
    contours, hier = cv2.findContours(white, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    hier = hier[0] if hier is not None else []
    bubble_area = 0.0
    min_hole = max(2.0, 4.0 * s * s)
    for idx, cnt in enumerate(contours):
        if hier[idx][3] != -1:  # hole contour, not a blob
            continue
        a = cv2.contourArea(cnt)
        if a < 0.01 * area:
            continue
        _, _, w, h = cv2.boundingRect(cnt)
        fill = a / max(1, w * h)
        if fill < 0.30:
            continue
        child = hier[idx][2]
        hole_mask = np.zeros((H, W), np.uint8)
        while child != -1:
            if cv2.contourArea(contours[child]) >= min_hole:
                cv2.drawContours(hole_mask, contours, child, 1, -1)
            child = hier[child][0]
        hole_area = int(hole_mask.sum())
        if hole_area <= 0.01 * a or hole_area >= 0.65 * a:
            continue
        hb = hole_mask.astype(bool)
        tk = int((hb & text_ink).sum())
        ak = int((hb & art_ink).sum())
        if tk / hole_area >= 0.30 and ak / max(1, hole_area) <= 0.20:
            bubble_area += a

    return Features(
        width=W,
        height=H,
        white=float(white.mean()),
        colored=float(colored.mean()),
        detail=detail,
        cell_detail=cell_detail,
        ink_frac=total_ink / area,
        glyph_frac=glyph / max(1, total_ink),
        outline_frac=outline / max(1, total_ink),
        art_frac=art / max(1, total_ink),
        art_cov=art / area,
        darkcov=dark_filled / area,
        bright_glyph_cov=bright_glyph / area,
        bubble_cov=bubble_area / area,
    )


def classify(f: Features) -> tuple[str, str]:
    """Return ``(kind, reason)`` where kind is ``keep``, ``text`` or ``filler``.

    Conservative on purpose: wrongly dropping an art panel is worse than
    keeping an occasional text/gradient block.
    """
    if f.detail < 0.035 and f.colored < 0.05:
        return "filler", "flat"
    if f.detail < 0.06 and f.cell_detail < 0.22 and f.colored < 0.10:
        return "filler", "flat-transition"

    text_ink = f.glyph_frac + f.outline_frac
    if f.art_frac < 0.15 and text_ink > 0.75:
        return "text", "ink-is-text"
    if f.white > 0.60 and f.glyph_frac > 0.30 and f.ink_frac < 0.35:
        return "text", "white-canvas-text"
    if f.white > 0.45 and f.outline_frac > 0.50 and f.art_frac < 0.40:
        return "text", "outline-fragment"
    if f.bubble_cov > 0.50 and f.colored < 0.06:
        return "text", "bubble"
    if (f.bubble_cov > 0.30 and text_ink > 0.10 and f.colored < 0.06
            and f.cell_detail < 0.50 and f.detail < 0.18):
        return "text", "bubble+outline"
    if (f.bubble_cov > 0.12 and text_ink > 0.30 and f.colored < 0.06
            and f.cell_detail < 0.50 and f.detail < 0.20):
        return "text", "bubble-fragment"
    if (f.darkcov > 0.50 and f.colored < 0.06 and f.cell_detail < 0.55
            and f.bright_glyph_cov > 0.008 and f.detail < 0.18):
        return "text", "dark-bubble"
    return "keep", "artwork"
