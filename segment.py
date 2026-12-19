"""Panel / scene segmentation (classical, OpenCV + numpy only).

Two layout modes:

``strip`` (webtoon / long vertical strips, aspect ratio h/w >= 2.2):
    1. Build a content mask (dark ink or saturated colour).
    2. Cut the strip at blank bands: rows with (almost) no content, or rows
       that are (almost) entirely white canvas.
    3. Inside each remaining interval, cut at *strong seams*: rows where the
       colour/content changes abruptly across most of the page width
       (panel borders, hard cuts between scenes).
    4. Trim each piece to its content bounding box (removes white side
       margins / gutter halves) with a small padding.
    5. Soft-split only genuinely over-tall pieces (h > max_ratio * W), and
       only at a low-detail row inside a neutral (low-chroma) band: never
       through coloured artwork such as faces, bodies, clothes, fire or
       effects.  If no such band exists near a split target, the scene is
       kept whole.

``page`` (classic manga/comic pages, aspect ratio < 2.2):
    Recursive XY-cut on white gutters (the classic whitespace layout
    analysis): alternate horizontal and vertical gutter splits until a piece
    has no clean gutters left.  Full-bleed splash pages simply stay as one
    piece.

All pixel constants are tuned for a reference width of 800 px and scaled by
``W / 800`` so results are resolution-independent.
"""

from __future__ import annotations

import cv2
import numpy as np

STRIP_ASPECT = 2.2
REF_WIDTH = 800.0


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def find_runs(mask: np.ndarray, min_len: int = 1) -> list[tuple[int, int]]:
    """Return [start, end) runs of True values with length >= min_len."""
    runs: list[tuple[int, int]] = []
    start = None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= min_len:
                runs.append((start, i))
            start = None
    if start is not None and len(mask) - start >= min_len:
        runs.append((start, len(mask)))
    return runs


def content_mask(img: np.ndarray, gray_thr: int = 200, chroma_thr: int = 45) -> np.ndarray:
    """Binary mask of visible ink: dark pixels or saturated colour."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ch = img.max(axis=2).astype(np.int16) - img.min(axis=2).astype(np.int16)
    return ((gray < gray_thr) | (ch > chroma_thr)).astype(np.uint8)


def white_mask(img: np.ndarray, thr: int = 238) -> np.ndarray:
    return (img.min(axis=2) >= thr).astype(np.uint8)


# ----------------------------------------------------------------------------
# strip mode
# ----------------------------------------------------------------------------
def _gap_intervals(row_ink: np.ndarray, row_white: np.ndarray,
                   gap_frac: float = 0.004, white_thr: float = 0.985,
                   min_gap_h: int = 10) -> list[tuple[int, int]]:
    """Complement of blank-row runs (content intervals, top to bottom)."""
    h = len(row_ink)
    gap = (row_ink < gap_frac) | (row_white > white_thr)
    gaps = find_runs(gap, min_gap_h)
    intervals: list[tuple[int, int]] = []
    prev = 0
    for a, b in gaps:
        if a > prev:
            intervals.append((prev, a))
        prev = b
    if prev < h:
        intervals.append((prev, h))
    return intervals


def seam_profile(img: np.ndarray, band: int = 3, d_thr: float = 45.0):
    """Per-row strength of a full-width horizontal discontinuity.

    Returns (step_mean, step_cov): the mean colour step between the band of
    rows above and below each row, and the fraction of columns where that
    step exceeds ``d_thr``.
    """
    f = img.astype(np.float32)
    h, w = f.shape[:2]
    cs = np.cumsum(f, axis=0)
    cs = np.concatenate([np.zeros((1, w, 3), np.float32), cs], axis=0)
    ys = np.arange(h)

    def mean_rows(a, b):
        a = np.clip(a, 0, h)
        b = np.clip(b, 0, h)
        cnt = np.maximum(1, b - a).astype(np.float32)[:, None, None]
        return (cs[b] - cs[a]) / cnt

    above = mean_rows(ys - 1 - band, ys - 1)
    below = mean_rows(ys + 2, ys + 2 + band)
    d = np.sqrt(((above - below) ** 2).sum(axis=2))
    return d.mean(axis=1), (d > d_thr).mean(axis=1)


def seam_cuts(y0: int, y1: int, sm: np.ndarray, sc: np.ndarray, s: float,
              min_gap: int | None = None, cov_thr: float = 0.72,
              mean_thr: float = 100.0, margin: int | None = None) -> list[int]:
    """Choose full-width seam cut rows inside [y0, y1)."""
    min_gap = int(90 * s) if min_gap is None else min_gap
    margin = int(40 * s) if margin is None else margin
    cand = (sc[y0:y1] >= cov_thr) & (sm[y0:y1] >= mean_thr)
    peaks: list[tuple[int, float]] = []
    for a, b in find_runs(cand, 1):
        pk = a + int(np.argmax(sm[y0 + a:y0 + b]))
        peaks.append((pk, float(sm[y0 + pk] * sc[y0 + pk])))
    peaks.sort(key=lambda p: -p[1])
    chosen: list[int] = []
    for pk, _ in peaks:
        if all(abs(pk - c) >= min_gap for c in chosen):
            chosen.append(pk)
    chosen = sorted(p for p in chosen if p >= margin and (y1 - y0) - p >= margin)
    return [y0 + p + 2 for p in chosen]


def trim_box(cm: np.ndarray, y0: int, y1: int, pad: int = 6) -> tuple[int, int, int, int] | None:
    """Tight bounding box of content inside rows [y0, y1)."""
    sub = cm[y0:y1]
    if sub.size == 0:
        return None
    nz_r = np.where(sub.mean(axis=1) > 0.0005)[0]
    if len(nz_r) == 0:
        return None
    ty0 = y0 + int(nz_r[0])
    ty1 = y0 + int(nz_r[-1]) + 1
    sub2 = sub[ty0 - y0:ty1 - y0]
    nz_c = np.where(sub2.mean(axis=0) > 0.002)[0]
    if len(nz_c) == 0:
        return (0, ty0, cm.shape[1], ty1)
    tx0, tx1 = int(nz_c[0]), int(nz_c[-1]) + 1
    H, W = cm.shape
    return (max(0, tx0 - pad), max(0, ty0 - pad), min(W, tx1 + pad), min(H, ty1 + pad))


def detail_rows(img: np.ndarray, s: float) -> np.ndarray:
    """Per-row fraction of 'detailed' (edge) pixels."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gb = cv2.GaussianBlur(gray, (0, 0), max(0.6, 1.2 * s))
    gx = cv2.Sobel(gb, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gb, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    return (mag > 55).mean(axis=1)


def safe_cut_rows(img: np.ndarray, s: float, band_px: float = 25.0,
                  chroma_max: float = 0.12) -> np.ndarray:
    """Boolean per-row mask: True where cutting the page is 'safe'.

    A row is safe when a band of ``+-band_px`` around it has little saturated
    colour (<= ``chroma_max`` fraction of pixels).  Skin, hair, clothes, fire
    and colourful effects are all saturated, so a band that is essentially
    black / white / neutral grey / soft gradient is the only place we allow
    a soft split.  Combined with the low-detail requirement this keeps cuts
    out of faces, bodies, bubbles, buildings and SFX artwork.
    """
    ch = img.max(axis=2).astype(np.int16) - img.min(axis=2).astype(np.int16)
    chroma_row = (ch > 45).mean(axis=1).astype(np.float32).reshape(-1, 1)
    R = max(2, int(round(band_px * s)))
    band = cv2.blur(chroma_row, (1, 2 * R + 1)).ravel()
    return band <= chroma_max


def soft_split_box(box: tuple[int, int, int, int], W: int, dr: np.ndarray, s: float,
                   max_ratio: float = 3.0, min_piece_ratio: float = 1.0,
                   detail_thresh: float = 0.10,
                   safe: np.ndarray | None = None) -> list[tuple[int, int, int, int]]:
    """Split an over-tall box only at featureless (safe) rows.

    Never cuts through line art, bubbles, saturated colour or other
    structure.  If no safe row exists near a split target, that cut is
    skipped and the resulting piece simply stays taller than ``max_ratio``.
    """
    x0, y0, x1, y1 = box
    max_h = int(max_ratio * W)
    h = y1 - y0
    if max_ratio <= 0 or h <= max_h:
        return [box]
    if safe is None:
        return [box]
    min_h = int(min_piece_ratio * W)
    k = int(np.ceil(h / max_h))
    target = h / k
    ker = max(5, int(round(W * 0.06)) | 1)
    dr_s = cv2.blur(dr.reshape(-1, 1).astype(np.float32), (1, ker)).ravel()
    cuts: list[int] = []
    cur = y0
    for j in range(1, k):
        ideal = y0 + int(round(j * target))
        lo = max(cur + min_h, ideal - int(0.32 * target), 0)
        hi = min(y1 - min_h, ideal + int(0.32 * target), len(dr_s) - 1)
        if hi <= lo:
            continue
        rows = np.arange(lo, hi + 1)
        ok = rows[safe[lo:hi + 1] & (dr_s[lo:hi + 1] <= detail_thresh)]
        if len(ok) == 0:
            continue
        c = int(min(ok, key=lambda r: (float(dr_s[r]), abs(int(r) - ideal))))
        cuts.append(c)
        cur = c
    pts = [y0] + cuts + [y1]
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        if b - a >= max(40, int(40 * s)):
            out.append((x0, a, x1, b))
    return out


def _x_overlap_frac(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    left = max(a[0], b[0])
    right = min(a[2], b[2])
    overlap = max(0, right - left)
    return overlap / max(1, max(a[2] - a[0], b[2] - b[0]))


def _merge_seam_slivers(boxes: list[tuple[int, int, int, int]],
                        sliver_h: int) -> list[tuple[int, int, int, int]]:
    """Re-join tiny pieces that a seam cut shaved off an adjacent panel.

    Only pieces from the same gap interval are passed in (i.e. directly
    adjacent via a seam cut), and only when the narrow piece is shorter than
    ``sliver_h`` and shares >= 80% of the wider box's horizontal extent.
    """
    boxes = list(boxes)
    changed = True
    while changed:
        changed = False
        for i, p in enumerate(boxes):
            if p[3] - p[1] >= sliver_h:
                continue
            cands = [j for j in (i - 1, i + 1) if 0 <= j < len(boxes)]
            cands.sort(key=lambda j: -(boxes[j][3] - boxes[j][1]))
            for j in cands:
                q = boxes[j]
                if _x_overlap_frac(p, q) >= 0.80:
                    merged = (min(p[0], q[0]), min(p[1], q[1]),
                              max(p[2], q[2]), max(p[3], q[3]))
                    lo, hi = sorted((i, j))
                    boxes = boxes[:lo] + [merged] + boxes[hi + 1:]
                    changed = True
                    break
            if changed:
                break
    return boxes


def segment_strip(img: np.ndarray, max_scene_ratio: float = 3.0,
                  do_soft_split: bool = True) -> list[tuple[int, int, int, int]]:
    """Return candidate crop boxes (x0, y0, x1, y1) in top-to-bottom order."""
    h, w = img.shape[:2]
    s = w / REF_WIDTH
    cm = content_mask(img)
    wm = white_mask(img)
    row_ink = cm.mean(axis=1)
    row_white = wm.mean(axis=1)
    intervals = _gap_intervals(row_ink, row_white, min_gap_h=max(6, int(round(10 * s))))

    sm, sc = seam_profile(img, band=max(2, int(round(3 * s))))
    pad = max(2, int(round(6 * s)))
    sliver_h = int(round(0.22 * w))
    boxes: list[tuple[int, int, int, int]] = []
    for a, b in intervals:
        cuts = seam_cuts(a, b, sm, sc, s)
        pts = [a] + cuts + [b]
        chain: list[tuple[int, int, int, int]] = []
        for y0, y1 in zip(pts[:-1], pts[1:]):
            tb = trim_box(cm, y0, y1, pad=pad)
            if tb is None:
                continue
            bw, bh = tb[2] - tb[0], tb[3] - tb[1]
            if bw < 28 * s or bh < 28 * s or bw * bh < 1500 * s * s:
                continue
            chain.append(tb)
        boxes.extend(_merge_seam_slivers(chain, sliver_h))

    if do_soft_split and max_scene_ratio and max_scene_ratio > 0:
        dr = detail_rows(img, s)
        safe = safe_cut_rows(img, s)
        split_boxes: list[tuple[int, int, int, int]] = []
        for tb in boxes:
            split_boxes.extend(soft_split_box(tb, w, dr, s, max_ratio=max_scene_ratio,
                                              safe=safe))
        boxes = split_boxes

    # final tight re-trim inside each box
    final: list[tuple[int, int, int, int]] = []
    for box in boxes:
        x0, y0, x1, y1 = box
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        sub = cm[y0:y1, x0:x1]
        if sub.size == 0:
            continue
        nzr = np.where(sub.mean(axis=1) > 0.0005)[0]
        if len(nzr) == 0:
            continue
        ny0 = y0 + int(nzr[0])
        ny1 = y0 + int(nzr[-1]) + 1
        nzc = np.where(sub[nzr[0]:nzr[-1] + 1].mean(axis=0) > 0.002)[0]
        if len(nzc) == 0:
            continue
        nx0 = x0 + int(nzc[0])
        nx1 = x0 + int(nzc[-1]) + 1
        nb = (max(0, nx0 - pad), max(0, ny0 - pad), min(w, nx1 + pad), min(h, ny1 + pad))
        if (nb[2] - nb[0]) < 28 * s or (nb[3] - nb[1]) < 28 * s:
            continue
        final.append(nb)
    return final


# ----------------------------------------------------------------------------
# page mode (classic manga / comic page with white gutters)
# ----------------------------------------------------------------------------
def _split_profile(profile: np.ndarray, thr: float = 0.004,
                   min_gap: int = 8) -> list[tuple[int, int]]:
    """Content intervals along one axis, ignoring blank margins at the ends."""
    runs = find_runs(profile < thr, min_gap)
    n = len(profile)
    parts: list[tuple[int, int]] = []
    prev = 0
    for a, b in runs:
        if a > prev:
            parts.append((prev, a))
        prev = b
    if prev < n:
        parts.append((prev, n))
    return parts


def xy_cut_boxes(cm: np.ndarray, s: float, depth: int = 0) -> list[tuple[int, int, int, int]]:
    """Recursive XY-cut of a content mask along blank gutters."""
    H, W = cm.shape
    min_dim = max(24, int(round(40 * s)))
    h_gap = max(6, int(round(10 * s)))
    v_gap = max(5, int(round(8 * s)))
    if H < min_dim or W < min_dim or depth > 10:
        return [(0, 0, W, H)]
    hparts = _split_profile(cm.mean(axis=1), 0.004, h_gap)
    if len(hparts) > 1:
        out = []
        for a, b in hparts:
            for x0, y0, x1, y1 in xy_cut_boxes(cm[a:b], s, depth + 1):
                out.append((x0, y0 + a, x1, y1 + a))
        return out
    vparts = _split_profile(cm.mean(axis=0), 0.004, v_gap)
    if len(vparts) > 1:
        out = []
        for a, b in vparts:
            for x0, y0, x1, y1 in xy_cut_boxes(cm[:, a:b], s, depth + 1):
                out.append((x0 + a, y0, x1 + a, y1))
        return out
    return [(0, 0, W, H)]


def segment_page(img: np.ndarray, rtl: bool = False) -> list[tuple[int, int, int, int]]:
    """Return panel boxes for a classic (non-strip) page in reading order."""
    h, w = img.shape[:2]
    s = w / REF_WIDTH
    cm = content_mask(img)
    pad = max(2, int(round(6 * s)))
    boxes: list[tuple[int, int, int, int]] = []
    for bx0, by0, bx1, by1 in xy_cut_boxes(cm, s):
        tb = trim_box(cm[by0:by1, bx0:bx1], 0, by1 - by0, pad=pad)
        if tb is None:
            continue
        x0, y0, x1, y1 = tb
        nb = (max(0, bx0 + x0), max(0, by0 + y0), min(w, bx0 + x1), min(h, by0 + y1))
        if (nb[2] - nb[0]) < 28 * s or (nb[3] - nb[1]) < 28 * s:
            continue
        boxes.append(nb)
    # reading order: row bands top->bottom, then left->right (or RTL)
    band = max(1, int(round(h * 0.02)))
    boxes.sort(key=lambda b: ((b[1] + b[3]) // 2 // band, -(b[0] + b[2]) if rtl else (b[0] + b[2])))
    return boxes
