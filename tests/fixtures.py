"""Deterministic synthetic manhwa fixtures for tests and local QA (no real manga needed)."""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
import pymupdf

WHITE = (255, 255, 255)


def _palette(seed: int) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    palettes = [
        ((235, 120, 50), (60, 40, 110), (40, 190, 250)),      # BGR sunset / violet / gold
        ((70, 170, 240), (30, 35, 70), (240, 210, 80)),       # sky / ink / cyan-gold
        ((190, 70, 60), (25, 30, 55), (80, 220, 200)),        # crimson dusk
        ((90, 200, 130), (35, 60, 80), (230, 140, 200)),      # mint / teal / pink
        ((240, 170, 60), (110, 35, 35), (60, 220, 240)),      # amber / maroon
        ((160, 90, 230), (20, 40, 65), (90, 230, 170)),       # violet / navy / lime
    ]
    return palettes[seed % len(palettes)]


def make_artwork(w: int, h: int, seed: int = 0) -> np.ndarray:
    """Abstract manhwa-ish artwork: gradients, character shapes, speed lines, halftone."""
    rng = np.random.default_rng(seed)
    top, bottom, accent = _palette(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ty = (yy / max(1, h - 1))[:, :, None]
    tx = (xx / max(1, w - 1))[:, :, None]
    top_a = np.array(top, np.float32)
    bot_a = np.array(bottom, np.float32)
    acc_a = np.array(accent, np.float32)
    img = top_a * (1 - ty) + bot_a * ty
    img = img * (0.86 + 0.28 * tx)

    # sun / moon disc
    cy = h * (0.2 + 0.08 * (seed % 3))
    cx = w * (0.28 + 0.14 * (seed % 4))
    radius = min(w, h) * (0.16 + 0.04 * (seed % 3))
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    disc = np.clip((radius - dist) / max(3.0, radius * 0.06), 0.0, 1.0)[:, :, None]
    img = img * (1 - disc) + acc_a * disc

    # halftone dot field in a corner (gives strong local detail)
    step = max(10, w // 48)
    dot_r = max(2, step // 3)
    oy, ox = int(h * 0.06), int(w * 0.66)
    for gy in range(oy, min(h, oy + int(h * 0.3)), step):
        for gx in range(ox, min(w - 12, w - 12), step):
            cv2.circle(img, (gx, gy), dot_r, (25, 22, 30), -1, lineType=cv2.LINE_AA)

    art = np.clip(img, 0, 255).astype(np.uint8)

    # layered hills / rooftops
    for k in range(3):
        base_y = int(h * (0.58 + 0.1 * k))
        pts = [(0, h)]
        for i in range(9):
            px = int(w * i / 8)
            py = base_y + int(math.sin(i * 1.3 + seed + k) * h * 0.055) + int(rng.integers(-12, 12))
            pts.append((px, py))
        pts.append((w, h))
        poly = np.array(pts, np.int32).reshape(-1, 1, 2)
        color = tuple(int(c) for c in np.clip(np.array(bottom) * (0.7 + 0.25 * k) + 20 * k, 0, 255))
        cv2.fillPoly(art, [poly], color)
        cv2.polylines(art, [poly], True, (20, 18, 24), max(2, w // 300), cv2.LINE_AA)

    # stylised character silhouette (hair, skin, jacket)
    cx2 = int(w * (0.28 + 0.1 * ((seed + 1) % 3)))
    top_y = int(h * 0.34)
    head_r = int(min(w, h) * 0.11)
    cv2.ellipse(art, (cx2, top_y + head_r), (head_r, int(head_r * 1.18)), 0, 0, 360, (32, 28, 34), -1, cv2.LINE_AA)
    skin = (118, 168, 232) if seed % 2 == 0 else (140, 186, 238)
    cv2.ellipse(art, (cx2 + int(head_r * 0.08), top_y + int(head_r * 1.3)),
                (int(head_r * 0.78), int(head_r * 0.95)), 0, 0, 360, skin, -1, cv2.LINE_AA)
    # hair fringe
    cv2.ellipse(art, (cx2, top_y + int(head_r * 0.55)), (int(head_r * 1.02), int(head_r * 0.62)),
                0, 180, 360, (24, 22, 28), -1, cv2.LINE_AA)
    # eyes + brow
    eye_y = top_y + int(head_r * 1.35)
    for sgn in (-1, 1):
        cv2.ellipse(art, (cx2 + sgn * int(head_r * 0.34), eye_y),
                    (max(2, head_r // 8), max(3, head_r // 5)), 0, 0, 360, (18, 16, 20), -1, cv2.LINE_AA)
    # jacket/shoulders
    shoulder_y = top_y + int(head_r * 2.45)
    jacket = accent if seed % 2 == 0 else (190, 80, 60)
    poly = np.array([[cx2 - int(head_r * 2.1), min(h - 6, shoulder_y + int(head_r * 2.6))],
                     [cx2 - int(head_r * 1.3), shoulder_y],
                     [cx2 + int(head_r * 1.3), shoulder_y],
                     [cx2 + int(head_r * 2.1), min(h - 6, shoulder_y + int(head_r * 2.6))]], np.int32)
    cv2.fillPoly(art, [poly.reshape(-1, 1, 2)], jacket)
    cv2.polylines(art, [poly.reshape(-1, 1, 2)], True, (20, 18, 24), max(3, w // 180), cv2.LINE_AA)
    cv2.line(art, (cx2, shoulder_y + 8), (cx2, min(h - 8, shoulder_y + int(head_r * 2.5))),
             (25, 22, 28), max(2, w // 320), cv2.LINE_AA)

    # speed lines across the right side
    for i in range(46):
        y1 = int(rng.integers(0, h))
        x1 = int(rng.integers(int(w * 0.48), w))
        length = int(rng.integers(int(w * 0.08), int(w * 0.34)))
        col = (245, 240, 225) if i % 3 else (24, 22, 28)
        cv2.line(art, (x1, y1), (min(w - 4, x1 + length), y1 + int(rng.integers(-18, 18))),
                 col, int(rng.integers(1, 4)), cv2.LINE_AA)

    # random panel-inset rectangles / windows for extra structure
    for _ in range(5):
        bw = int(w * rng.uniform(0.08, 0.2))
        bh = int(min(h, w * 0.6) * rng.uniform(0.12, 0.3))
        x = int(rng.integers(10, max(11, w - bw - 10)))
        y = int(rng.integers(int(h * 0.45), max(int(h * 0.46) + 1, h - bh - 10)))
        fill = tuple(int(v) for v in rng.integers(40, 235, 3))
        cv2.rectangle(art, (x, y), (x + bw, y + bh), fill, -1)
        cv2.rectangle(art, (x, y), (x + bw, y + bh), (22, 20, 26), max(2, w // 320))

    # ink border
    bw = max(4, w // 110)
    cv2.rectangle(art, (0, 0), (w - 1, h - 1), (20, 18, 24), bw)
    return art


def make_text_block(w: int, h: int) -> np.ndarray:
    """White speech/text box filled with glyph-like ink, no artwork."""
    img = np.full((h, w, 3), 255, np.uint8)
    rng = np.random.default_rng(7)
    # side rails keep every row inked so the strip segmenter treats it as one block
    cv2.rectangle(img, (18, 8), (26, h - 9), (20, 20, 20), -1)
    cv2.rectangle(img, (w - 28, 8), (w - 20, h - 9), (20, 20, 20), -1)
    rows = max(2, h // 38)
    for r in range(rows):
        y = 16 + r * 34
        x = 48
        while x < w - 52:
            cw = int(rng.integers(10, 20))
            ch = int(rng.integers(16, 24))
            if rng.random() < 0.78:
                # glyph made of 2–3 thin strokes (separate small components)
                cv2.rectangle(img, (x, y), (x + cw, y + 3), (18, 18, 18), -1)
                cv2.rectangle(img, (x + cw // 2 - 1, y), (x + cw // 2 + 2, y + ch), (18, 18, 18), -1)
                cv2.rectangle(img, (x, y + ch - 3), (x + cw, y + ch), (18, 18, 18), -1)
                if rng.random() < 0.5:
                    cv2.rectangle(img, (x, y + ch // 2), (x + cw * 2 // 3, y + ch // 2 + 3), (18, 18, 18), -1)
            x += cw + int(rng.integers(5, 9))
    return img


def make_filler_band(w: int, h: int) -> np.ndarray:
    col = np.linspace(128, 196, h, dtype=np.float32)
    img = np.repeat(col[:, None], w, axis=1)
    img = np.repeat(img[:, :, None], 3, axis=2).astype(np.uint8)
    return img


def _gutter(w: int, h: int) -> np.ndarray:
    return np.full((h, w, 3), 255, np.uint8)


# ---------------------------------------------------------------------------
# strip fixture (PDF + images)
# ---------------------------------------------------------------------------
def _strip_parts() -> list[np.ndarray]:
    w = 800
    parts = [
        _gutter(w, 30),
        make_artwork(w, 950, seed=1),
        _gutter(w, 36),
        make_text_block(w, 280),
        _gutter(w, 36),
        make_artwork(w, 1100, seed=2),
        _gutter(w, 36),
        make_filler_band(w, 220),
        _gutter(w, 36),
        make_artwork(w, 1000, seed=3),
        _gutter(w, 30),
    ]
    return parts


def make_strip_image() -> np.ndarray:
    return np.vstack(_strip_parts())


def _merged_parts() -> tuple[list[np.ndarray], list[np.ndarray], np.ndarray]:
    """Two consecutive strip pages that share one continuous artwork across the break."""
    w = 800
    continuous = make_artwork(w, 1800, seed=11)
    top_slice = continuous[:950].copy()
    bottom_slice = continuous[950:].copy()
    page1 = np.vstack([
        _gutter(w, 30),
        make_artwork(w, 850, seed=12),
        _gutter(w, 36),
        top_slice,
    ])
    page2 = np.vstack([
        bottom_slice,
        _gutter(w, 36),
        make_artwork(w, 900, seed=13),
        _gutter(w, 30),
    ])
    return [page1, page2], [top_slice, bottom_slice], continuous


def make_merged_images() -> list[np.ndarray]:
    pages, _slices, _cont = _merged_parts()
    return pages


def make_two_panel_page() -> np.ndarray:
    """Classic page-mode layout: two panels side by side -> tests LTR/RTL order."""
    w, h = 800, 1200
    page = np.full((h, w, 3), 255, np.uint8)
    p1 = make_artwork(340, 1000, seed=4)
    p2 = make_artwork(340, 1000, seed=5)
    page[100:1100, 40:380] = p1
    page[100:1100, 420:760] = p2
    return page


def make_classic_page() -> np.ndarray:
    """2x2 classic manga page."""
    w, h = 800, 1200
    page = np.full((h, w, 3), 255, np.uint8)
    coords = [(30, 30), (420, 30), (30, 620), (420, 620)]
    for i, (x, y) in enumerate(coords):
        page[y:y + 540, x:x + 350] = make_artwork(350, 540, seed=20 + i)
    return page


def make_tall_artwork_image(w: int = 800, h: int = 1600, seed: int = 30) -> np.ndarray:
    return make_artwork(w, h, seed=seed)


# ---------------------------------------------------------------------------
# PDF / file writers
# ---------------------------------------------------------------------------
def write_image(path: Path, img: np.ndarray, quality: int = 92) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        cv2.imwrite(str(path), img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    else:
        cv2.imwrite(str(path), img)
    return path


def write_pdf_from_images(path: Path, images: list[np.ndarray], quality: int = 90) -> Path:
    """Create a PDF with one native full-page JPEG raster per page."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    try:
        for img in images:
            h, w = img.shape[:2]
            ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
            if not ok:
                raise RuntimeError("jpeg encode failed")
            page = doc.new_page(width=w, height=h)
            page.insert_image(page.rect, stream=buf.tobytes())
        doc.save(str(path), deflate=False, garbage=3)
    finally:
        doc.close()
    return path


def make_strip_pdf(path: Path) -> Path:
    return write_pdf_from_images(path, [make_strip_image()])


def make_merged_pdf(path: Path) -> Path:
    pages, _slices, _cont = _merged_parts()
    return write_pdf_from_images(path, pages)


def make_two_panel_pdf(path: Path) -> Path:
    return write_pdf_from_images(path, [make_two_panel_page()])


def make_classic_pdf(path: Path) -> Path:
    return write_pdf_from_images(path, [make_classic_page()])


def make_many_page_pdf(path: Path, pages: int = 41) -> Path:
    thumb = make_artwork(180, 260, seed=40)
    return write_pdf_from_images(path, [thumb] * pages, quality=80)
