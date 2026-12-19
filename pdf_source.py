"""Page image loading from PDFs.

Key idea: many webtoon PDFs (like the ones this tool was built for) embed each
page as a single full-page raster image (e.g. 800x14400).  Re-rasterising the
PDF at 200 DPI upscales that image ~2.8x (2223x40000) and wastes gigabytes of
RAM for zero extra detail.  So we first try to extract the embedded image
natively; only if a page is not a single full-page image (vector PDF, text
PDF, multiple images per page) do we render that page with PyMuPDF at
``target_width``.

For hosted/worker use, ``max_page_pixels`` adds a safety ceiling: native
rasters larger than the ceiling and very tall render jobs are rendered at a
reduced width so a single page can never exhaust the process memory limit.
When ``max_page_pixels`` is 0 (the CLI default) behaviour is unchanged.
"""

from __future__ import annotations

import math
from typing import Iterator

import cv2
import numpy as np
import pymupdf


def _decode_image_bytes(raw: bytes) -> np.ndarray | None:
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is not None:
        return img
    try:  # fallback for formats OpenCV cannot decode
        from PIL import Image
        import io
        pil = Image.open(io.BytesIO(raw)).convert("RGB")
        return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def _single_full_page_image_info(page: "pymupdf.Page"):
    """Return the ``get_images(full=True)`` tuple for a single full-page raster, or None."""
    images = page.get_images(full=True)
    if len(images) != 1:
        return None
    if page.rotation not in (0, 360):
        return None
    info = images[0]
    xref = info[0]
    try:
        rects = page.get_image_rects(xref)
    except Exception:
        return None
    if not rects:
        return None
    page_area = page.rect.get_area()
    if page_area <= 0:
        return None
    covered = 0.0
    for r in rects:
        inter = pymupdf.Rect(r) & page.rect
        if not inter.is_empty:
            covered += inter.get_area()
    if covered / page_area < 0.92:
        return None
    # skip tiny thumbnails / masks: native image should have a reasonable size
    if info[2] < 64 or info[3] < 64:
        return None
    return info


def _single_full_page_image(page: "pymupdf.Page"):
    """Return the xref of a single raster image covering the whole page, or None."""
    info = _single_full_page_image_info(page)
    return info[0] if info is not None else None


def planned_render_dims(page: "pymupdf.Page", target_width: int,
                        max_page_pixels: int = 0) -> tuple[int, int, float]:
    """Planned pixel dimensions ``(width, height, zoom)`` for rendering a page.

    Shared by the renderer and by the worker's up-front work estimation so the
    two never disagree.  ``max_page_pixels`` of 0 disables the ceiling.
    """
    pw = max(1e-6, float(page.rect.width))
    ph = max(1e-6, float(page.rect.height))
    zoom = target_width / pw
    out_w = max(1, int(round(pw * zoom)))
    out_h = max(1, int(round(ph * zoom)))
    if max_page_pixels and max_page_pixels > 0 and out_w * out_h > max_page_pixels:
        # 0.98 safety margin absorbs PyMuPDF's pixel rounding and page-box rounding
        # so the *rendered* bitmap is guaranteed to stay under the ceiling.
        zoom *= math.sqrt((max_page_pixels * 0.98) / float(out_w * out_h))
        out_w = max(1, int(math.floor(pw * zoom)))
        out_h = max(1, int(math.floor(ph * zoom)))
    return out_w, out_h, zoom


def _render_page(page: "pymupdf.Page", target_width: int,
                 max_page_pixels: int = 0) -> np.ndarray:
    _w, _h, zoom = planned_render_dims(page, target_width, max_page_pixels)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 3:
        return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    if pix.n == 4:
        return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
    return cv2.cvtColor(arr[:, :, 0], cv2.COLOR_GRAY2BGR)


def plan_pdf_pages(pdf_path: str, target_width: int = 1600,
                   max_page_pixels: int = 0) -> list[dict]:
    """Cheaply inspect a PDF and return one plan dict per page.

    Each dict has ``page`` (1-based), ``source`` (``native`` or ``rendered``),
    ``width``, ``height`` and ``pixels``.  No page is decoded or rendered.
    """
    plans: list[dict] = []
    doc = pymupdf.open(pdf_path)
    try:
        for index, page in enumerate(doc, start=1):
            use_native = False
            w = h = 0
            info = _single_full_page_image_info(page)
            if info is not None:
                iw, ih = int(info[2]), int(info[3])
                if not max_page_pixels or iw * ih <= max_page_pixels:
                    use_native = True
                    w, h = iw, ih
            if use_native:
                plans.append({
                    "page": index, "source": "native",
                    "width": w, "height": h, "pixels": w * h,
                })
            else:
                rw, rh, _zoom = planned_render_dims(page, target_width, max_page_pixels)
                plans.append({
                    "page": index, "source": "rendered",
                    "width": rw, "height": rh, "pixels": rw * rh,
                })
    finally:
        doc.close()
    return plans


def iter_pages(pdf_path: str, target_width: int = 1600,
               max_page_pixels: int = 0) -> Iterator[tuple[int, np.ndarray, dict]]:
    """Yield ``(page_number, bgr_image, info)`` one page at a time.

    ``info`` has keys ``source`` ("native" or "rendered"), ``width``, ``height``.
    Only one page image is held in memory at a time.
    """
    doc = pymupdf.open(pdf_path)
    try:
        for index, page in enumerate(doc, start=1):
            img = None
            source = "rendered"
            info = _single_full_page_image_info(page)
            if info is not None:
                xref, iw, ih = info[0], int(info[2]), int(info[3])
                if not max_page_pixels or iw * ih <= max_page_pixels:
                    try:
                        embedded = doc.extract_image(xref)
                        img = _decode_image_bytes(embedded["image"])
                        if img is not None:
                            source = "native"
                    except Exception:
                        img = None
            if img is None:
                img = _render_page(page, target_width, max_page_pixels)
            h, w = img.shape[:2]
            yield index, img, {"source": source, "width": w, "height": h}
    finally:
        doc.close()
