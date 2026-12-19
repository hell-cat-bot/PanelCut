"""Upload validation + staging for PanelCut jobs (server-side, authoritative)."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote

import pymupdf
from PIL import Image

from . import config
from .errors import ValidationError

try:  # repo-root import
    from pipeline import Options
    from pdf_source import plan_pdf_pages
except ImportError:  # package import
    from manhwa_extractor.pipeline import Options
    from manhwa_extractor.pdf_source import plan_pdf_pages


@dataclass
class StagedFile:
    path: Path
    name: str
    size: int
    width: int
    height: int
    pixels: int
    page: int
    data_format: str


@dataclass
class StagedUpload:
    dir: Path
    kind: str                     # "pdf" | "images"
    name: str                     # safe display name
    files: list[StagedFile]
    plans: list[dict[str, Any]]
    total_pixels: int
    page_count: int
    total_bytes: int
    options: Options
    options_dict: dict[str, Any]
    input_path: Path | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def sanitize_display_name(raw: str | None, fallback: str = "chapter") -> str:
    """Make an uploaded filename safe for display/manifest (never used as a disk path)."""
    if not raw:
        return fallback
    name = unquote(str(raw)).replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch >= " " and ch != "\x7f").strip()
    name = name.strip(". ")
    if not name:
        return fallback
    if len(name) > 140:
        stem, dot, ext = name.rpartition(".")
        if dot and len(ext) <= 8:
            name = stem[: 140 - len(ext) - 1] + "." + ext
        else:
            name = name[:140]
    return name


def _first_filename(file: Any, index: int) -> str:
    return sanitize_display_name(getattr(file, "filename", None), fallback=f"file_{index + 1}")


def _form_bool(form: Any, key: str, default: bool) -> bool:
    try:
        value = form.get(key, default)
    except Exception:
        return default
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off", ""):
        return False
    return default


def options_from_form(form: Any) -> tuple[Options, dict[str, Any]]:
    """Build extractor Options from multipart fields.  Quality defaults are fixed."""
    opts_dict = {
        "merge_pages": _form_bool(form, "merge_pages", True),
        "rtl": _form_bool(form, "rtl", False),
        "keep_text": _form_bool(form, "keep_text", False),
        "keep_filler": False,
    }
    opts = Options(
        mode="auto",
        width=config.RENDER_WIDTH,
        rtl=opts_dict["rtl"],
        keep_text=opts_dict["keep_text"],
        keep_filler=False,
        merge_pages=opts_dict["merge_pages"],
        quality=config.EXPORT_QUALITY,
    )
    opts_dict["mode"] = "auto"
    return opts, opts_dict


def _write_upload(file: Any, dest: Path, remaining_bytes: int) -> tuple[int, bytes]:
    """Stream an UploadFile to disk under a hard byte budget.

    Returns ``(bytes_written, first_1024_bytes)``.
    """
    source = getattr(file, "file", file)
    try:
        source.seek(0)
    except Exception:
        pass
    written = 0
    head = bytearray()
    with open(dest, "wb") as out:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            written += len(chunk)
            if written > remaining_bytes:
                raise ValidationError(
                    f"That upload is over the {config.MAX_UPLOAD_MB} MB limit. "
                    "Trim the PDF or remove a few images, then try again.",
                    code="too_large",
                )
            if len(head) < 1024:
                head.extend(chunk[: 1024 - len(head)])
            out.write(chunk)
    return written, bytes(head)


def _cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _looks_like_pdf(head: bytes) -> bool:
    return b"%PDF-" in head[:1024]


def _validate_pdf(file: Any, display_name: str, dest: Path, remaining: int) -> StagedFile:
    size, head = _write_upload(file, dest, remaining)
    if size == 0:
        raise ValidationError(f"“{display_name}” is empty.", code="empty_file")
    if not _looks_like_pdf(head):
        raise ValidationError(
            f"“{display_name}” doesn’t look like a valid PDF. Re-export it and try again.",
            code="invalid_pdf",
        )
    doc = None
    try:
        doc = pymupdf.open(str(dest))
        if doc.needs_pass or doc.is_encrypted:
            raise ValidationError(
                "This PDF is password-protected. Remove the password, then upload it again.",
                code="pdf_encrypted",
            )
        page_count = int(doc.page_count)
        if page_count <= 0:
            raise ValidationError("This PDF has no pages.", code="pdf_empty")
        if page_count > config.MAX_PDF_PAGES:
            raise ValidationError(
                f"This PDF has {page_count} pages. PanelCut cuts one chapter per job — up to "
                f"{config.MAX_PDF_PAGES} pages and {config.MAX_UPLOAD_MB} MB. "
                "Split it into chapters and upload them one at a time.",
                code="pdf_too_many_pages",
                extra={"pages": page_count, "max_pages": config.MAX_PDF_PAGES},
            )
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            f"Couldn’t read “{display_name}”. The PDF may be damaged — re-export it and try again.",
            code="invalid_pdf",
        ) from exc
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass

    try:
        page_plans = plan_pdf_pages(str(dest), target_width=config.RENDER_WIDTH,
                                    max_page_pixels=config.MAX_PAGE_PIXELS)
    except Exception as exc:
        raise ValidationError(
            f"Couldn’t inspect the pages of “{display_name}”. The PDF may be damaged.",
            code="invalid_pdf",
        ) from exc

    plans: list[dict[str, Any]] = []
    total_pixels = 0
    for plan in page_plans:
        pixels = int(plan["pixels"])
        if pixels <= 0:
            raise ValidationError(
                f"Page {plan['page']} of “{display_name}” has no renderable area.",
                code="invalid_pdf",
            )
        total_pixels += pixels
        plans.append({
            "page": int(plan["page"]),
            "source": plan["source"],
            "width": int(plan["width"]),
            "height": int(plan["height"]),
            "pixels": pixels,
        })
    if total_pixels > config.MAX_TOTAL_PDF_PIXELS:
        mp = total_pixels / 1_000_000
        limit = config.MAX_TOTAL_PDF_PIXELS // 1_000_000
        raise ValidationError(
            f"This PDF is too heavy to process: {mp:.0f} megapixels across {len(plans)} pages "
            f"(limit {limit} MP). Split the chapter and try again.",
            code="pdf_too_large",
        )
    first = plans[0]
    return StagedFile(
        path=dest,
        name=display_name,
        size=size,
        width=int(first["width"]),
        height=int(first["height"]),
        pixels=total_pixels,
        page=1,
        data_format="PDF",
    )


def _validate_image(file: Any, display_name: str, dest: Path, page: int,
                    remaining: int) -> tuple[StagedFile, int]:
    size, _head = _write_upload(file, dest, remaining)
    if size == 0:
        raise ValidationError(f"“{display_name}” is empty.", code="empty_file")
    try:
        with Image.open(dest) as im:
            data_format = (im.format or "").upper()
            w, h = im.size
            im.verify()
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            f"Couldn’t read “{display_name}”. Use a valid JPG, PNG, or WebP image.",
            code="invalid_image",
        ) from exc
    if data_format not in ("JPEG", "PNG", "WEBP"):
        raise ValidationError(
            f"“{display_name}” is {data_format or 'an unsupported format'}. "
            "Use JPG, PNG, or WebP.",
            code="invalid_image",
        )
    if w < 8 or h < 8:
        raise ValidationError(f"“{display_name}” is too small to process.", code="image_too_small")
    pixels = w * h
    if pixels > config.MAX_IMAGE_PIXELS:
        raise ValidationError(
            f"“{display_name}” is {pixels / 1_000_000:.1f} megapixels — the limit is "
            f"{config.MAX_IMAGE_PIXELS // 1_000_000} MP per image.",
            code="image_too_large",
        )
    return StagedFile(
        path=dest,
        name=display_name,
        size=size,
        width=w,
        height=h,
        pixels=pixels,
        page=page,
        data_format=data_format,
    ), pixels


def _iter_upload_files(files: Iterable[Any]) -> list[Any]:
    out = []
    for f in files:
        if f is None:
            continue
        filename = getattr(f, "filename", None)
        if not filename:
            continue
        out.append(f)
    return out


def stage_upload(files: Iterable[Any], form: Any, incoming_root: Path) -> StagedUpload:
    """Validate an upload and write it into a fresh staging directory.

    Always enforces: one PDF *or* 1–10 images, 15 MiB total, page/pixel caps,
    real file content.  On failure the staging directory is removed.
    """
    incoming_root.mkdir(parents=True, exist_ok=True)
    staged_dir = Path(tempfile.mkdtemp(prefix="upload_", dir=str(incoming_root)))
    input_dir = staged_dir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)

    try:
        file_objs = _iter_upload_files(files)
        if not file_objs:
            raise ValidationError("Choose a PDF or at least one image to extract.", code="no_files")

        names = [_first_filename(f, i) for i, f in enumerate(file_objs)]
        exts = [Path(n).suffix.lower() for n in names]
        for name, ext in zip(names, exts):
            if ext not in config.ALLOWED_EXTENSIONS:
                raise ValidationError(
                    f"“{name}” isn’t a supported file. Upload one PDF or up to "
                    f"{config.MAX_IMAGES} JPG, PNG, or WebP images.",
                    code="unsupported_type",
                )
        pdf_indices = [i for i, e in enumerate(exts) if e == ".pdf"]
        image_indices = [i for i, e in enumerate(exts) if e != ".pdf"]

        if pdf_indices and (len(file_objs) > 1):
            raise ValidationError(
                "Upload either one PDF or up to 10 images — not both. Remove the other files and try again.",
                code="mixed_files",
            )
        if len(pdf_indices) > config.MAX_PDF_COUNT:
            raise ValidationError("Upload one PDF per job.", code="too_many_pdfs")
        if image_indices and len(image_indices) > config.MAX_IMAGES:
            raise ValidationError(
                f"Up to {config.MAX_IMAGES} images per job — you selected {len(image_indices)}. "
                "Remove the extras and try again.",
                code="too_many_images",
                extra={"max_images": config.MAX_IMAGES},
            )

        opts, opts_dict = options_from_form(form)
        remaining = config.MAX_UPLOAD_BYTES
        used = 0
        staged_files: list[StagedFile] = []
        plans: list[dict[str, Any]] = []

        if pdf_indices:
            display = names[pdf_indices[0]]
            dest = input_dir / "chapter.pdf"
            sf = _validate_pdf(file_objs[pdf_indices[0]], display, dest, remaining)
            used += sf.size
            staged_files.append(sf)
            # plan_pdf_pages is deterministic; reuse its plan rows.
            page_plans = plan_pdf_pages(str(dest), target_width=config.RENDER_WIDTH,
                                        max_page_pixels=config.MAX_PAGE_PIXELS)
            plans = [{
                "page": int(p["page"]),
                "source": p["source"],
                "width": int(p["width"]),
                "height": int(p["height"]),
                "pixels": int(p["pixels"]),
            } for p in page_plans]
            total_pixels = sum(p["pixels"] for p in plans)
            return StagedUpload(
                dir=staged_dir,
                kind="pdf",
                name=display,
                files=staged_files,
                plans=plans,
                total_pixels=total_pixels,
                page_count=len(plans),
                total_bytes=used,
                options=opts,
                options_dict=opts_dict,
                input_path=dest,
                extra={"page_sources": {str(p["page"]): p["source"] for p in plans}},
            )

        # Ordered images: request order is the reading order.
        total_pixels = 0
        for order, idx in enumerate(image_indices, start=1):
            display = names[idx]
            ext = exts[idx]
            dest = input_dir / f"{order:03d}{ext}"
            sf, pixels = _validate_image(file_objs[idx], display, dest, order, remaining)
            remaining -= sf.size
            used += sf.size
            total_pixels += pixels
            if total_pixels > config.MAX_TOTAL_IMAGE_PIXELS:
                mp = total_pixels / 1_000_000
                limit = config.MAX_TOTAL_IMAGE_PIXELS // 1_000_000
                raise ValidationError(
                    f"These {len(image_indices)} images total {mp:.0f} megapixels — the limit is "
                    f"{limit} MP per job. Remove an image or export at a smaller size.",
                    code="images_too_large",
                )
            staged_files.append(sf)
            plans.append({
                "page": order,
                "source": "image",
                "width": sf.width,
                "height": sf.height,
                "pixels": pixels,
            })
        display_name = names[image_indices[0]] if len(staged_files) == 1 else f"{len(staged_files)} images"
        return StagedUpload(
            dir=staged_dir,
            kind="images",
            name=display_name,
            files=staged_files,
            plans=plans,
            total_pixels=total_pixels,
            page_count=len(staged_files),
            total_bytes=used,
            options=opts,
            options_dict=opts_dict,
            input_path=None,
        )
    except Exception:
        _cleanup_dir(staged_dir)
        raise
