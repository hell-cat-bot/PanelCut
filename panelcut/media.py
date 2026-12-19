"""Media transformations for PanelCut jobs: previews, crops, lossless masters, ZIP export."""

from __future__ import annotations

import json
import math
import os
import zipfile
from pathlib import Path
from typing import Any, Mapping

import cv2
import numpy as np

from . import config
from .errors import ValidationError

FULL_CROP = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
ROTATIONS = (0, 90, 180, 270)


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def normalize_rotation(value: Any) -> int:
    try:
        rot = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Rotation must be 0, 90, 180, or 270.", code="bad_crop") from exc
    rot %= 360
    if rot not in ROTATIONS:
        raise ValidationError("Rotation must be 0, 90, 180, or 270.", code="bad_crop")
    return rot


def validate_crop(crop: Any) -> dict[str, float]:
    """Validate + clamp a normalized crop ``{x,y,w,h}`` to the image frame."""
    if not isinstance(crop, Mapping):
        raise ValidationError("Crop must be an object with x, y, w, h.", code="bad_crop")
    try:
        x = float(crop["x"])
        y = float(crop["y"])
        w = float(crop["w"])
        h = float(crop["h"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValidationError("Crop must include numeric x, y, w, and h.", code="bad_crop") from exc
    vals = (x, y, w, h)
    if any((not math.isfinite(v)) for v in vals):
        raise ValidationError("Crop values must be finite numbers.", code="bad_crop")
    if w <= 0 or h <= 0:
        raise ValidationError("Crop width and height must be positive.", code="bad_crop")
    if w < 0.01 or h < 0.01:
        raise ValidationError("Crop must keep at least 1% of the panel in each direction.", code="bad_crop")
    # Clamp with a tiny tolerance (UI rounding); reject wildly out-of-frame values.
    if x < -0.01 or y < -0.01 or x + w > 1.01 or y + h > 1.01 or x > 1 or y > 1:
        raise ValidationError("Crop must stay inside the panel bounds.", code="bad_crop")
    x = min(1.0, max(0.0, x))
    y = min(1.0, max(0.0, y))
    w = min(1.0 - x, max(0.0, w))
    h = min(1.0 - y, max(0.0, h))
    if w < 0.0099 or h < 0.0099:
        raise ValidationError("Crop is too small.", code="bad_crop")
    return {"x": round(x, 6), "y": round(y, 6), "w": round(w, 6), "h": round(h, 6)}


def is_full_crop(crop: Mapping[str, float]) -> bool:
    return (abs(crop["x"]) < 1e-4 and abs(crop["y"]) < 1e-4
            and abs(crop["w"] - 1.0) < 1e-4 and abs(crop["h"] - 1.0) < 1e-4)


def rotated_size(w: int, h: int, rotation: int) -> tuple[int, int]:
    return (h, w) if rotation % 180 == 90 else (w, h)


def crop_bounds(w: int, h: int, crop: Mapping[str, float]) -> tuple[int, int, int, int]:
    """Pixel box ``(x0, y0, x1, y1)`` for a normalized crop on a ``w × h`` frame.

    The single source of truth for both rendering and reported dimensions, so
    manifest/panel sizes always equal the exported JPEG pixel size.
    """
    x0 = max(0, min(w - 1, int(round(float(crop["x"]) * w))))
    y0 = max(0, min(h - 1, int(round(float(crop["y"]) * h))))
    x1 = max(x0 + 1, min(w, int(round((float(crop["x"]) + float(crop["w"])) * w))))
    y1 = max(y0 + 1, min(h, int(round((float(crop["y"]) + float(crop["h"])) * h))))
    return x0, y0, x1, y1


def output_dims(orig_w: int, orig_h: int, rotation: int, crop: Mapping[str, float]) -> tuple[int, int]:
    rw, rh = rotated_size(orig_w, orig_h, rotation)
    x0, y0, x1, y1 = crop_bounds(rw, rh, crop)
    return max(1, x1 - x0), max(1, y1 - y0)


def transform_crop_for_rotation(crop: Mapping[str, float], delta_clockwise: int) -> dict[str, float]:
    """Map a normalized crop when the image is rotated by ``delta_clockwise``.

    Used by the frontend's draft-rotation logic and covered by tests here.
    """
    d = delta_clockwise % 360
    x, y, w, h = float(crop["x"]), float(crop["y"]), float(crop["w"]), float(crop["h"])
    if d == 0:
        return {"x": x, "y": y, "w": w, "h": h}
    if d == 90:  # (x, y) -> (1 - y, x)
        return validate_crop({"x": 1.0 - (y + h), "y": x, "w": h, "h": w})
    if d == 180:
        return validate_crop({"x": 1.0 - (x + w), "y": 1.0 - (y + h), "w": w, "h": h})
    if d == 270:  # (x, y) -> (y, 1 - x)
        return validate_crop({"x": y, "y": 1.0 - (x + w), "w": h, "h": w})
    raise ValueError("delta must be a multiple of 90")


def apply_rotation(img: np.ndarray, rotation: int) -> np.ndarray:
    rot = rotation % 360
    if rot == 0:
        return img
    if rot == 90:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    if rot == 180:
        return cv2.rotate(img, cv2.ROTATE_180)
    if rot == 270:
        return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    raise ValueError(f"unsupported rotation: {rotation}")


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------
def original_path(job_dir: Path, logical_file: str) -> Path:
    stem = Path(logical_file).stem
    return Path(job_dir) / "original" / f"{stem}.png"


def _render_bgr(job_dir: Path, file: str, rotation: int, crop: Mapping[str, float]) -> np.ndarray:
    path = original_path(job_dir, file)
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"missing original panel raster: {path}")
    if rotation:
        img = apply_rotation(img, rotation)
    h, w = img.shape[:2]
    x0, y0, x1, y1 = crop_bounds(w, h, crop)
    if (x0, y0, x1, y1) != (0, 0, w, h):
        img = img[y0:y1, x0:x1]
    return img


def render_panel_jpeg(job_dir: Path, file: str, rotation: int, crop: Mapping[str, float], *,
                      max_dim: int | None, quality: int) -> bytes:
    img = _render_bgr(job_dir, file, rotation, crop)
    h, w = img.shape[:2]
    if max_dim and max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        nw = max(1, int(round(w * scale)))
        nh = max(1, int(round(h * scale)))
        img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    return buf.tobytes()


def preview_path(job_dir: Path, panel_id: int, rev: int) -> Path:
    return Path(job_dir) / "previews" / f"p{int(panel_id):04d}_r{int(rev)}.jpg"


def build_preview(job_dir: Path, panel: Any) -> Path:
    """Create (or reuse) the versioned preview JPEG for a panel."""
    pid = int(panel["id"])
    rev = int(panel.get("rev", 0))
    dest = preview_path(job_dir, pid, rev)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = render_panel_jpeg(
        job_dir, panel.get("master") or panel["file"], int(panel.get("rotation", 0)), panel["crop"],
        max_dim=config.PREVIEW_MAX_DIM, quality=config.PREVIEW_QUALITY,
    )
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, dest)
    # Remove stale revisions of the same panel to keep disk bounded.
    for old in dest.parent.glob(f"p{pid:04d}_r*.jpg"):
        if old.name != dest.name:
            try:
                old.unlink()
            except OSError:
                pass
    return dest


def full_preview_path(job_dir: Path, panel_id: int, rotation: int) -> Path:
    return Path(job_dir) / "previews" / f"p{int(panel_id):04d}_full_rot{int(rotation) % 360}.jpg"


def build_full_preview(job_dir: Path, panel: Any, rotation: int) -> Path:
    """Preview of the *whole* panel (no crop) at a given rotation, for the crop editor."""
    pid = int(panel["id"])
    rot = int(rotation) % 360
    dest = full_preview_path(job_dir, pid, rot)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = render_panel_jpeg(
        job_dir, panel.get("master") or panel["file"], rot, FULL_CROP,
        max_dim=config.PREVIEW_MAX_DIM, quality=config.PREVIEW_QUALITY,
    )
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, dest)
    return dest


def build_export_panel_bytes(job_dir: Path, panel: Any) -> bytes:
    """Full-quality JPEG q95 encoded exactly once from the lossless PNG master."""
    return render_panel_jpeg(
        job_dir, panel.get("master") or panel["file"], int(panel.get("rotation", 0)), panel["crop"],
        max_dim=None, quality=config.EXPORT_QUALITY,
    )


def build_zip(zip_path: Path, job_dir: Path, panels: list[dict[str, Any]],
              manifest: dict[str, Any]) -> Path:
    """Write a STORED (fast, no recompression) ZIP of kept panels + manifest.json."""
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = zip_path.with_name(f".{zip_path.name}.tmp")
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
            for panel in panels:
                if panel.get("deleted"):
                    continue
                data = build_export_panel_bytes(job_dir, panel)
                zf.writestr(panel["file"], data, compress_type=zipfile.ZIP_STORED)
            zf.writestr(
                "manifest.json",
                json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"),
                compress_type=zipfile.ZIP_STORED,
            )
        os.replace(tmp, zip_path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return zip_path
