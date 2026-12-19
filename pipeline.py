"""End-to-end extraction pipeline: PDF/images -> panel JPGs + manifest.json.

The public CLI entry point is :func:`extract_pdf` / :func:`extract_pdf_folder`.
The hosted worker uses :func:`extract_sequence`, which runs the exact same
segmentation/classification/merge logic over any ordered page iterator and
adds progress, cancellation and lossless-PNG-original output without changing
the defaults or the quality baseline.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator

import cv2
import numpy as np

try:  # package import (``python -m manhwa_extractor``)
    from .classify import classify, extract_features
    from .pdf_source import iter_pages
    from .segment import STRIP_ASPECT, content_mask, segment_page, segment_strip
except ImportError:  # repo-root import (Streamlit / web worker)
    from classify import classify, extract_features
    from pdf_source import iter_pages
    from segment import STRIP_ASPECT, content_mask, segment_page, segment_strip


@dataclass
class Options:
    mode: str = "auto"                 # auto | strip | page
    width: int = 1600                  # render width for non-native pages
    rtl: bool = False                  # right-to-left panel order on 'page' pages
    keep_text: bool = False            # keep text-only boxes / bubbles
    keep_filler: bool = False          # keep blank / gradient filler bands
    max_scene_ratio: float = 3.0       # soft-split scenes taller than ratio * width
    min_height_frac: float = 0.09      # drop boxes shorter than frac * page width
    min_width_frac: float = 0.06       # drop boxes narrower than frac * page width
    merge_pages: bool = True           # merge scenes split across consecutive strip pages
    quality: int = 95
    debug: bool = False


class ExtractionCancelled(Exception):
    """Raised by :func:`extract_sequence` when its ``cancel_check`` returns True."""


ProgressCallback = Callable[[dict[str, Any]], None]
PageTuple = tuple[int, np.ndarray, dict[str, Any]]


def _resolve_mode(mode: str, h: int, w: int) -> str:
    if mode in ("strip", "page"):
        return mode
    return "strip" if h / max(1, w) >= STRIP_ASPECT else "page"


def _boundary_continuous(rec: dict[str, Any], img: np.ndarray,
                         box: tuple[int, int, int, int]) -> bool:
    """Pixel-continuity test across a page break (bottom of pending vs top of ``img``).

    Both sides must look like the same drawing cut by PDF pagination: the
    colour step between the last row of the previous page and the first row
    of the next page is no larger than the normal row-to-row variation of
    the surrounding artwork.  A hard scene cut, panel border or unrelated
    panel fails this step.
    """
    src, sy0, sy1, sx0, sx1 = rec["sources"][-1]
    x0, y0, x1, y1 = box
    s = rec["page_width"] / 800.0
    K = max(4, int(round(24 * s)))
    u0 = min(sx0, x0)
    u1 = max(sx1, x1)
    tail = src[max(sy0, sy1 - K):sy1, u0:u1].astype(np.float32)
    head = img[y0:min(y1, y0 + K), u0:u1].astype(np.float32)
    if len(tail) == 0 or len(head) == 0:
        return False
    d0 = float(np.abs(tail[-1] - head[0]).mean())
    da = np.abs(np.diff(tail, axis=0)).mean(axis=(1, 2)) if len(tail) > 1 else np.zeros(1)
    db = np.abs(np.diff(head, axis=0)).mean(axis=(1, 2)) if len(head) > 1 else np.zeros(1)
    typ = max(float(np.median(da)), float(np.median(db)), 0.5)
    return d0 <= max(10.0, 2.2 * typ)


def process_image(img: np.ndarray, opts: Options) -> tuple[list[dict[str, Any]], list[dict[str, Any]], np.ndarray | None]:
    """Segment + classify one page image.

    Returns ``(kept, dropped, debug_vis)``.  Each entry is a dict with keys
    ``box`` (x0, y0, x1, y1), ``kind``, ``reason`` and feature values.
    """
    h, w = img.shape[:2]
    mode = _resolve_mode(opts.mode, h, w)
    if mode == "strip":
        boxes = segment_strip(img, max_scene_ratio=opts.max_scene_ratio)
    else:
        boxes = segment_page(img, rtl=opts.rtl)

    min_h = opts.min_height_frac * w
    min_w = opts.min_width_frac * w
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    vis = img.copy() if opts.debug else None

    for box in boxes:
        x0, y0, x1, y1 = box
        bw, bh = x1 - x0, y1 - y0
        crop = img[y0:y1, x0:x1]
        if crop.size == 0:
            continue
        feats = extract_features(crop, page_width=w)
        kind, reason = classify(feats)
        accepted = False
        if kind == "keep":
            if bh < min_h or bw < min_w:
                kind, reason = "sliver", "too-small"
            else:
                accepted = True
        elif kind == "text" and opts.keep_text:
            accepted = True
        elif kind == "filler" and opts.keep_filler:
            accepted = True
        entry = {
            "box": [int(x0), int(y0), int(x1), int(y1)],
            "width": int(bw),
            "height": int(bh),
            "kind": kind,
            "reason": reason,
            "features": {
                "art_frac": round(feats.art_frac, 3),
                "bubble_cov": round(feats.bubble_cov, 3),
                "glyph_frac": round(feats.glyph_frac, 3),
                "outline_frac": round(feats.outline_frac, 3),
                "detail": round(feats.detail, 3),
                "cell_detail": round(feats.cell_detail, 3),
                "white": round(feats.white, 3),
                "colored": round(feats.colored, 3),
                "darkcov": round(feats.darkcov, 3),
            },
        }
        if accepted:
            kept.append(entry)
            if vis is not None:
                cv2.rectangle(vis, (x0, y0), (x1, y1), (60, 200, 60), 3)
                cv2.putText(vis, f"K{len(kept)}", (x0 + 4, y0 + 26),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (60, 200, 60), 2, cv2.LINE_AA)
        else:
            dropped.append(entry)
            if vis is not None:
                cv2.rectangle(vis, (x0, y0), (x1, y1), (60, 60, 220), 2)
                cv2.putText(vis, kind, (x0 + 4, y0 + 24),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (60, 60, 220), 2, cv2.LINE_AA)
    return kept, dropped, vis


def _page_unit(page_units: list[float] | None, page_num: int, total_pages: int) -> float:
    idx = page_num - 1
    if page_units is not None and 0 <= idx < len(page_units):
        return float(page_units[idx])
    if total_pages > 0:
        return 1.0
    return 1.0


def extract_sequence(
    pages: Iterable[PageTuple],
    out_dir: str,
    opts: Options,
    *,
    label: str = "",
    manifest_name: str = "manifest.json",
    image_format: str = "jpg",
    progress_cb: ProgressCallback | None = None,
    cancel_check: Callable[[], bool] | None = None,
    page_units: list[float] | None = None,
    total_pages: int = 0,
    write_manifest: bool = True,
    quiet: bool = False,
) -> dict[str, Any]:
    """Extract panels from an ordered sequence of pages.

    Parameters
    ----------
    pages:
        Iterator yielding ``(page_number, bgr_image, info)`` in reading order.
        ``page_number`` must be contiguous starting at 1.  PDF jobs pass
        ``pdf_source.iter_pages(...)``; image jobs pass the ordered uploads.
    image_format:
        ``"jpg"`` (CLI default): write ``page_XXX_panel_YYY.jpg`` at
        ``opts.quality`` directly into ``out_dir``.  ``"png"`` (web jobs):
        write lossless ``original/page_XXX_panel_YYY.png`` raster masters; the
        manifest still lists the logical ``.jpg`` export names.
    progress_cb:
        Called with ``{"done", "total", "page", "pages", "phase"}`` where
        ``done``/``total`` are work units (web worker uses pixels).
    cancel_check:
        Polled between pages (and before flushing the last pending panel).
        Raises :class:`ExtractionCancelled` when it returns True.
    """
    if image_format not in ("jpg", "png"):
        raise ValueError(f"unsupported image_format: {image_format}")

    os.makedirs(out_dir, exist_ok=True)
    original_dir = os.path.join(out_dir, "original")
    if image_format == "png":
        os.makedirs(original_dir, exist_ok=True)

    # Remove panel files from a previous run so stale files don't linger.
    clean_dir = original_dir if image_format == "png" else out_dir
    clean_suffix = ".png" if image_format == "png" else ".jpg"
    for name in os.listdir(clean_dir):
        if name.startswith("page_") and "_panel_" in name and name.endswith(clean_suffix):
            try:
                os.remove(os.path.join(clean_dir, name))
            except OSError:
                pass

    debug_dir = os.path.join(out_dir, "debug")
    if opts.debug:
        os.makedirs(debug_dir, exist_ok=True)

    manifest: dict[str, Any] = {
        "pdf": label,
        "pages": 0,
        "panels": [],
        "dropped": [],
    }
    jpeg_params = [cv2.IMWRITE_JPEG_QUALITY, int(opts.quality)]
    png_params = [cv2.IMWRITE_PNG_COMPRESSION, 2]
    pending: dict[str, Any] | None = None

    total_units = float(sum(page_units)) if page_units else 0.0
    if total_units <= 0:
        total_units = float(max(1, total_pages))
    done_units = 0.0
    seen_pages = 0

    def notify(done: float, page_num: int, phase: str, event: str, pages_done: int) -> None:
        if progress_cb is not None:
            progress_cb({
                "done": float(done),
                "total": float(total_units),
                "page": int(page_num),
                "pages": int(total_pages or seen_pages or 0),
                "phase": phase,
                "event": event,
                "pages_done": int(pages_done),
            })

    def check_cancel() -> None:
        if cancel_check is not None and cancel_check():
            raise ExtractionCancelled("extraction cancelled")

    def emit(rec: dict[str, Any]) -> None:
        stem = f"page_{rec['first_page']:03d}_panel_{rec['first_panel']:03d}"
        sources = rec["sources"]
        if len(sources) == 1:
            out_img = rec["img"]
        else:
            # Stitch the original page pixels of every segment over the union
            # x-range so side margins keep the true background (not white fill).
            u0 = min(s[3] for s in sources)
            u1 = max(s[4] for s in sources)
            total_h = sum(s[2] - s[1] for s in sources)
            out_img = np.full((total_h, u1 - u0, 3), 255, np.uint8)
            yy = 0
            for s_img, sy0, sy1, _sx0, _sx1 in sources:
                hh = sy1 - sy0
                out_img[yy:yy + hh] = s_img[sy0:sy1, u0:u1]
                yy += hh
        if image_format == "png":
            ok = cv2.imwrite(os.path.join(original_dir, stem + ".png"), out_img, png_params)
        else:
            ok = cv2.imwrite(os.path.join(out_dir, stem + ".jpg"), out_img, jpeg_params)
        if not ok:
            raise OSError(f"failed to write panel {stem}")
        hh, ww = out_img.shape[:2]
        fname = f"{stem}.jpg"  # logical export name (also used for PNG-original jobs)
        entry_out: dict[str, Any] = {
            "file": fname,
            "page": rec["first_page"],
            "panel": rec["first_panel"],
            "bbox": rec["first_bbox"],
            "width": int(ww),
            "height": int(hh),
            "reason": rec["reason"],
        }
        if len(rec["segments"]) > 1:
            entry_out["merged"] = True
            entry_out["segments"] = rec["segments"]
        manifest["panels"].append(entry_out)

    for page_num, img, info in (pages or ()):
        check_cancel()
        seen_pages += 1
        unit = _page_unit(page_units, page_num, total_pages)
        notify(done_units + 0.12 * unit, page_num, "extracting", "page_start", seen_pages - 1)

        manifest["pages"] = page_num
        h, w = img.shape[:2]
        mode = _resolve_mode(opts.mode, h, w)
        kept, dropped, vis = process_image(img, opts)

        top_touch = bot_touch = False
        if mode == "strip":
            cm = content_mask(img)
            top_touch = float(cm[0].mean()) >= 0.004
            bot_touch = float(cm[-1].mean()) >= 0.004

        n_merged = 0
        for ki, entry in enumerate(kept):
            x0, y0, x1, y1 = entry["box"]
            crop = img[y0:y1, x0:x1]
            panel_idx = ki + 1
            seg = {"page": page_num, "panel": panel_idx,
                   "bbox": [int(x0), int(y0), int(x1), int(y1)]}

            if (ki == 0 and pending is not None and opts.merge_pages
                    and mode == "strip" and top_touch and y0 <= 1
                    and pending["page_width"] == w
                    and _boundary_continuous(pending, img, (x0, y0, x1, y1))):
                pending["segments"].append(seg)
                pending["sources"].append((img, y0, y1, x0, x1))
                pending["last_page"] = page_num
                n_merged += 1
                if vis is not None:
                    cv2.putText(vis, f"K{panel_idx}->p{pending['first_page']}K{pending['first_panel']}",
                                (max(2, x0 + 4), min(h - 6, max(26, y0 + 52))),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (60, 200, 60), 2, cv2.LINE_AA)
                is_tail = (ki == len(kept) - 1 and y1 >= h - 1 and bot_touch)
                if not is_tail:
                    emit(pending)
                    pending = None
                continue

            if pending is not None:
                emit(pending)
                pending = None

            rec = {
                "img": crop,
                "segments": [seg],
                "sources": [(img, int(y0), int(y1), int(x0), int(x1))],
                "reason": entry["reason"],
                "page_width": w,
                "first_page": page_num,
                "first_panel": panel_idx,
                "first_bbox": seg["bbox"],
                "last_page": page_num,
            }
            is_tail = (mode == "strip" and opts.merge_pages and bot_touch
                       and y1 >= h - 1 and ki == len(kept) - 1)
            if is_tail:
                pending = rec
            else:
                emit(rec)

        if pending is not None and pending["last_page"] != page_num:
            emit(pending)
            pending = None

        for entry in dropped:
            manifest["dropped"].append({
                "page": page_num,
                "bbox": entry["box"],
                "width": entry["width"],
                "height": entry["height"],
                "kind": entry["kind"],
                "reason": entry["reason"],
            })

        if vis is not None:
            cv2.imwrite(os.path.join(debug_dir, f"page_{page_num:03d}_boxes.jpg"), vis,
                        [cv2.IMWRITE_JPEG_QUALITY, 85])

        done_units += unit
        notify(done_units, page_num, "extracting", "page_end", seen_pages)
        if not quiet:
            shown_total = f"/{total_pages}" if total_pages else ""
            note = f", {n_merged} merged with previous page" if n_merged else ""
            print(f"Page {page_num:3d}{shown_total} "
                  f"[{mode:5s} {info['source']:8s} {w}x{h}]: "
                  f"{len(kept)} panels kept{note}, {len(dropped)} dropped",
                  flush=True)

    check_cancel()
    if pending is not None:
        emit(pending)
        pending = None

    if write_manifest:
        with open(os.path.join(out_dir, manifest_name), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
    return manifest


def extract_pdf(pdf_path: str, out_dir: str, opts: Options) -> dict[str, Any]:
    """Process one PDF, writing panel images and manifest.json into ``out_dir``."""
    manifest = extract_sequence(
        iter_pages(pdf_path, target_width=opts.width),
        out_dir,
        opts,
        label=os.path.basename(pdf_path),
    )
    print(f"Done. {len(manifest['panels'])} panel(s) written to: {out_dir}")
    return manifest


def extract_pdf_folder(pdf_dir: str, out_dir: str, opts: Options,
                       recursive: bool = False) -> dict[str, dict[str, Any]]:
    """Batch mode: one output subfolder per PDF inside ``out_dir``."""
    if not os.path.isdir(pdf_dir):
        raise NotADirectoryError(f"Input PDF folder not found: {pdf_dir}")
    pdfs: list[str] = []
    if recursive:
        for root, _dirs, files in os.walk(pdf_dir):
            for name in files:
                if name.lower().endswith(".pdf"):
                    pdfs.append(os.path.join(root, name))
    else:
        for name in os.listdir(pdf_dir):
            full = os.path.join(pdf_dir, name)
            if os.path.isfile(full) and name.lower().endswith(".pdf"):
                pdfs.append(full)
    pdfs.sort()
    if not pdfs:
        print(f"No PDF files found in: {pdf_dir}")
        return {}
    os.makedirs(out_dir, exist_ok=True)
    results: dict[str, dict[str, Any]] = {}
    used: set[str] = set()
    print(f"Found {len(pdfs)} PDF(s) in {pdf_dir}.\n")
    for pdf_path in pdfs:
        stem = os.path.splitext(os.path.basename(pdf_path))[0]
        sub, suffix = stem, 1
        while sub in used:
            suffix += 1
            sub = f"{stem}_{suffix}"
        used.add(sub)
        print(f"=> {os.path.basename(pdf_path)} -> {os.path.join(out_dir, sub)}")
        results[pdf_path] = extract_pdf(pdf_path, os.path.join(out_dir, sub), opts)
        print()
    total = sum(len(m["panels"]) for m in results.values())
    print(f"Done. {len(results)} PDF(s), {total} panel(s) written under: {out_dir}")
    return results
