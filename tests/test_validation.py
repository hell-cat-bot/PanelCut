"""Server-side upload validation tests (authoritative limits)."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import cv2
import pymupdf
import pytest
from PIL import Image
from starlette.datastructures import UploadFile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixtures  # noqa: E402
from panelcut import config  # noqa: E402
from panelcut.errors import ValidationError  # noqa: E402
from panelcut.validation import options_from_form, sanitize_display_name, stage_upload  # noqa: E402


def upload(name: str, data: bytes) -> UploadFile:
    return UploadFile(file=io.BytesIO(data), filename=name, size=len(data))


def png_bytes(w: int = 48, h: int = 48, seed: int = 0) -> bytes:
    rng = __import__("numpy").random.default_rng(seed)
    arr = rng.integers(0, 255, (h, w, 3), dtype="uint8")
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def jpg_bytes(w: int = 48, h: int = 48, seed: int = 0) -> bytes:
    img = fixtures.make_artwork(w, h, seed=seed)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_options_and_display_names():
    opts, d = options_from_form({"merge_pages": "false", "rtl": "true", "keep_text": "true"})
    assert opts.merge_pages is False and opts.rtl is True and opts.keep_text is True
    assert opts.mode == "auto" and opts.quality == 95 and opts.keep_filler is False
    assert d["merge_pages"] is False and d["rtl"] is True
    opts2, _ = options_from_form({})
    assert opts2.merge_pages is True and opts2.rtl is False and opts2.keep_text is False
    assert sanitize_display_name("../../etc/passwd") == "passwd"
    assert sanitize_display_name("C:\\fakepath\\chapter 01.pdf") == "chapter 01.pdf"
    assert sanitize_display_name("") == "chapter"
    assert len(sanitize_display_name("x" * 300 + ".pdf")) <= 140


def test_valid_pdf_and_image_staging(tmp_path: Path):
    pdf = fixtures.make_strip_pdf(tmp_path / "strip.pdf")
    staged = stage_upload([upload("strip.pdf", pdf.read_bytes())],
                          {"merge_pages": "true"}, tmp_path / "incoming")
    assert staged.kind == "pdf" and staged.name == "strip.pdf"
    assert staged.page_count == 1 and staged.plans[0]["source"] == "native"
    assert staged.input_path and staged.input_path.exists()

    img = jpg_bytes(120, 240)
    staged_img = stage_upload([upload("p2.jpg", img), upload("p1.jpg", img)],
                              {}, tmp_path / "incoming")
    assert staged_img.kind == "images" and staged_img.page_count == 2
    assert staged_img.name == "2 images"
    assert [f.name for f in staged_img.files] == ["p2.jpg", "p1.jpg"]  # request order preserved
    assert [p["page"] for p in staged_img.plans] == [1, 2]


def test_no_files_and_unsupported_type(tmp_path: Path):
    with pytest.raises(ValidationError) as e:
        stage_upload([], {}, tmp_path / "incoming")
    assert e.value.code == "no_files"
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("chapter.cbz", b"abc")], {}, tmp_path / "incoming")
    assert e.value.code == "unsupported_type"
    # staging dirs cleaned up
    assert list((tmp_path / "incoming").glob("upload_*")) == []


def test_mixed_files_and_too_many_images(tmp_path: Path):
    pdf = fixtures.make_classic_pdf(tmp_path / "classic.pdf").read_bytes()
    img = jpg_bytes()
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("classic.pdf", pdf), upload("p1.jpg", img)], {}, tmp_path / "incoming")
    assert e.value.code == "mixed_files"
    with pytest.raises(ValidationError) as e:
        stage_upload([upload(f"p{i}.jpg", img) for i in range(11)], {}, tmp_path / "incoming")
    assert e.value.code == "too_many_images"


def test_fake_pdf_and_invalid_image(tmp_path: Path):
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("fake.pdf", b"not a pdf at all")], {}, tmp_path / "incoming")
    assert e.value.code == "invalid_pdf"
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("fake.jpg", b"not an image")], {}, tmp_path / "incoming")
    assert e.value.code == "invalid_image"


def test_encrypted_pdf_rejected(tmp_path: Path):
    doc = pymupdf.open()
    page = doc.new_page(width=200, height=300)
    page.insert_text((20, 40), "secret")
    enc = tmp_path / "locked.pdf"
    doc.save(str(enc), encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret")
    doc.close()
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("locked.pdf", enc.read_bytes())], {}, tmp_path / "incoming")
    assert e.value.code == "pdf_encrypted"


def test_page_count_limit(tmp_path: Path):
    pdf = fixtures.make_many_page_pdf(tmp_path / "many.pdf", pages=41)
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("many.pdf", pdf.read_bytes())], {}, tmp_path / "incoming")
    assert e.value.code == "pdf_too_many_pages"
    assert e.value.extra["max_pages"] == 40


def test_size_and_pixel_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # per-image pixel cap
    monkeypatch.setattr(config, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("big.png", png_bytes(48, 48))], {}, tmp_path / "incoming")
    assert e.value.code == "image_too_large"
    monkeypatch.undo()

    # total image pixel cap (two 48x48 images = 4608 px)
    monkeypatch.setattr(config, "MAX_TOTAL_IMAGE_PIXELS", 4000)
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("a.png", png_bytes(seed=1)), upload("b.png", png_bytes(seed=2))],
                     {}, tmp_path / "incoming")
    assert e.value.code == "images_too_large"
    monkeypatch.undo()

    # upload byte cap (tightened for test)
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 2000)
    data = jpg_bytes(120, 240)
    with pytest.raises(ValidationError) as e:
        stage_upload([upload("a.jpg", data + b"\x00" * 3000)], {}, tmp_path / "incoming")
    assert e.value.code == "too_large"
    # cleanup
    assert list((tmp_path / "incoming").glob("upload_*")) == []
