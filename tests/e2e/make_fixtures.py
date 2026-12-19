"""Build the synthetic fixtures used by the manual browser QA scripts.

Usage (from the repo root):
    python tests/e2e/make_fixtures.py            # writes to tests/e2e/_qa
    python tests/e2e/make_fixtures.py <out_dir>  # or PANELCUT_QA_DIR

Nothing here touches real manga; every file is generated deterministically
from tests/fixtures.py.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests import fixtures as fx  # noqa: E402


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)

    # 2 merged image slices (cross-image stitching) + single image.
    slices = fx.make_merged_images()
    fx.write_image(out / "slice_01.jpg", slices[0], quality=92)
    fx.write_image(out / "slice_02.jpg", slices[1], quality=92)
    fx.write_image(out / "single_panel.png", fx.make_artwork(600, 900, seed=41))

    # PDFs.
    fx.make_strip_pdf(out / "chapter_07_strip.pdf")
    fx.make_merged_pdf(out / "chapter_08_merged.pdf")
    fx.make_classic_pdf(out / "chapter_09_classic.pdf")
    fx.make_many_page_pdf(out / "too_many_pages.pdf", pages=41)

    # 10-page chapter (~1.5 MB) for queue / busy / cancel states.
    heavy = [fx.make_tall_artwork_image(800, 1600, seed=100 + i) for i in range(10)]
    fx.write_pdf_from_images(out / "heavy_chapter.pdf", heavy, quality=80)

    # Invalid / rejected inputs.
    (out / "bad.pdf").write_bytes(b"%PDF-1.4\nthis is not a real pdf\n")
    (out / "fake.jpg").write_bytes(b"not a real image")
    (out / "notes.txt").write_text("hello panelcut", encoding="utf-8")

    # Optional 30-page chapter for ETA / memory measurements.
    long_pdf = out / "chapter_long.pdf"
    if not long_pdf.exists():
        pages = [fx.make_artwork(800, 3000, seed=200 + i) for i in range(30)]
        fx.write_pdf_from_images(long_pdf, pages, quality=80)

    print(f"fixtures ready in {out}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path((os.environ.get("PANELCUT_QA_DIR") or os.environ.get("CUTLINE_QA_DIR")) or (Path(__file__).resolve().parent / "_qa"))
    build(target)
