"""Core extraction regression tests: CLI output, PNG-original mode, caps, cancel."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixtures  # noqa: E402
from pipeline import ExtractionCancelled, Options, extract_pdf, extract_sequence  # noqa: E402
from pdf_source import iter_pages, plan_pdf_pages  # noqa: E402


def test_extract_pdf_strip_output_unchanged(tmp_path: Path):
    pdf = fixtures.make_strip_pdf(tmp_path / "strip.pdf")
    out = tmp_path / "out"
    manifest = extract_pdf(str(pdf), str(out), Options())

    assert manifest["pages"] == 1
    assert len(manifest["panels"]) == 3
    files = sorted(p["file"] for p in manifest["panels"])
    assert files == ["page_001_panel_001.jpg", "page_001_panel_002.jpg", "page_001_panel_003.jpg"]
    for f in files:
        img = cv2.imread(str(out / f))
        assert img is not None and img.shape[1] == 800
    assert isinstance(json.loads((out / "manifest.json").read_text(encoding="utf-8")), dict)
    assert len(manifest["dropped"]) == 2
    kinds = {d["kind"] for d in manifest["dropped"]}
    assert "text" in kinds
    # panel 1 and 2 are 950/1100 px art + 6px trim padding each side
    dims = [(p["width"], p["height"]) for p in manifest["panels"]]
    assert dims == [(800, 962), (800, 1112), (800, 1012)]


def test_merged_pdf_stitches_across_page_break(tmp_path: Path):
    pdf = fixtures.make_merged_pdf(tmp_path / "merged.pdf")
    out = tmp_path / "out"
    manifest = extract_pdf(str(pdf), str(out), Options())
    assert len(manifest["panels"]) == 3
    merged = [p for p in manifest["panels"] if p.get("merged")]
    assert len(merged) == 1
    assert len(merged[0]["segments"]) == 2
    assert merged[0]["width"] == 800 and merged[0]["height"] == 1812
    assert merged[0]["file"] == "page_001_panel_002.jpg"
    assert manifest["panels"][2]["file"] == "page_002_panel_002.jpg"


def test_classic_page_ltr_rtl_order(tmp_path: Path):
    pdf = fixtures.make_two_panel_pdf(tmp_path / "two.pdf")
    ltr = extract_pdf(str(pdf), str(tmp_path / "ltr"), Options(rtl=False))
    rtl = extract_pdf(str(pdf), str(tmp_path / "rtl"), Options(rtl=True))
    assert len(ltr["panels"]) == len(rtl["panels"]) == 2
    x_ltr_first = ltr["panels"][0]["bbox"][0]
    x_rtl_first = rtl["panels"][0]["bbox"][0]
    assert x_ltr_first < x_rtl_first

    classic = extract_pdf(str(fixtures.make_classic_pdf(tmp_path / "classic.pdf")),
                          str(tmp_path / "classic"), Options())
    assert len(classic["panels"]) == 4
    assert all(p["width"] == 350 and p["height"] == 540 for p in classic["panels"])


def test_extract_sequence_png_masters_progress_and_cancel(tmp_path: Path):
    pdf = fixtures.make_merged_pdf(tmp_path / "merged.pdf")
    out = tmp_path / "pngout"
    events: list[dict] = []
    manifest = extract_sequence(
        iter_pages(str(pdf), target_width=1600),
        str(out),
        Options(),
        label="merged.pdf",
        image_format="png",
        total_pages=2,
        page_units=[1.5, 1.5],
        progress_cb=events.append,
        write_manifest=False,
        quiet=True,
    )
    assert len(manifest["panels"]) == 3
    assert not list(out.glob("page_*_panel_*.jpg"))
    originals = sorted((out / "original").glob("page_*_panel_*.png"))
    assert len(originals) == 3
    img = cv2.imread(str(originals[1]))
    assert img.shape[:2] == (1812, 800)
    assert manifest["panels"][1]["file"].endswith(".jpg")  # logical export name
    # progress is monotonic and reports completed pages + terminal event
    dones = [e["done"] for e in events]
    assert dones == sorted(dones)
    assert events[0]["event"] == "page_start" and events[0]["pages_done"] == 0
    assert events[-1]["event"] == "page_end" and events[-1]["pages_done"] == 2
    assert events[-1]["done"] == pytest.approx(3.0)

    # cancellation between pages
    calls = {"n": 0}

    def cancel_after_first_page() -> bool:
        calls["n"] += 1
        return calls["n"] >= 3  # initial check, page 1 check, page 2 check

    with pytest.raises(ExtractionCancelled):
        extract_sequence(
            iter_pages(str(pdf), target_width=1600),
            str(tmp_path / "cancelled"),
            Options(),
            image_format="png",
            total_pages=2,
            page_units=[1.5, 1.5],
            cancel_check=cancel_after_first_page,
            write_manifest=False,
            quiet=True,
        )


def test_page_pixel_cap_keeps_normal_pages_native(tmp_path: Path):
    pdf = fixtures.make_strip_pdf(tmp_path / "strip.pdf")
    native = plan_pdf_pages(str(pdf), 1600, max_page_pixels=64_000_000)
    assert native[0]["source"] == "native"
    assert (native[0]["width"], native[0]["height"]) == (800, 3754)

    capped = plan_pdf_pages(str(pdf), 1600, max_page_pixels=1_000_000)
    assert capped[0]["source"] == "rendered"
    assert capped[0]["pixels"] <= 1_000_000
    page_iter = iter_pages(str(pdf), target_width=1600, max_page_pixels=1_000_000)
    _num, img, info = next(page_iter)
    assert info["source"] == "rendered"
    assert img.shape[0] * img.shape[1] <= 1_000_000
