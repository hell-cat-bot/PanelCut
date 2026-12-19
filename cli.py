"""Command-line interface for manhwa_extractor.

Single PDF:
    python -m manhwa_extractor --pdf Villain.pdf --out output/Villain

Batch (one subfolder per PDF):
    python -m manhwa_extractor --pdf-dir . --out-dir output --recursive
"""

from __future__ import annotations

import argparse
import sys

from .pipeline import Options, extract_pdf, extract_pdf_folder


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="manhwa_extractor",
        description="Classical panel/scene extractor for manhwa/manga PDFs "
                    "(drops text-only boxes and filler, keeps full panels as-is).",
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--pdf", help="Path to a single input PDF file.")
    src.add_argument("--pdf-dir", dest="pdf_dir", help="Folder of PDFs (batch mode).")

    out = p.add_mutually_exclusive_group(required=True)
    out.add_argument("--out", help="Output folder (single PDF mode).")
    out.add_argument("--out-dir", dest="out_dir", help="Output root folder (batch mode).")

    p.add_argument("--mode", choices=["auto", "strip", "page"], default="auto",
                   help="Layout mode. auto: tall pages (h/w >= 2.2) -> strip, else page. Default: auto.")
    p.add_argument("--width", type=int, default=1600,
                   help="Render width for pages that are not a single native image (default: 1600). "
                        "Native embedded images are extracted at their original resolution.")
    p.add_argument("--keep-text", action="store_true",
                   help="Keep text-only boxes / speech bubbles instead of dropping them.")
    p.add_argument("--keep-filler", action="store_true",
                   help="Keep blank / flat-gradient filler bands instead of dropping them.")
    p.add_argument("--max-scene-ratio", type=float, default=3.0,
                   help="Soft-split a strip scene taller than ratio * page width, but only at a "
                        "featureless band (no line art / saturated colour nearby); otherwise the "
                        "scene is kept whole. Set 0 to disable (default: 3.0).")
    p.add_argument("--no-merge-pages", dest="merge_pages", action="store_false",
                   help="Do not merge a scene that continues from the bottom of one strip page "
                        "onto the top of the next (merge is on by default).")
    p.add_argument("--min-height-frac", type=float, default=0.09,
                   help="Drop kept boxes shorter than this fraction of page width (default: 0.09).")
    p.add_argument("--min-width-frac", type=float, default=0.06,
                   help="Drop kept boxes narrower than this fraction of page width (default: 0.06).")
    p.add_argument("--quality", type=int, default=95, help="JPEG quality (default: 95).")
    p.add_argument("--rtl", action="store_true",
                   help="Right-to-left panel ordering on 'page' mode pages (classic manga).")
    p.add_argument("--recursive", action="store_true", help="Batch mode: recurse into subfolders.")
    p.add_argument("--debug", action="store_true",
                   help="Write annotated page previews into <out>/debug/.")
    return p


def opts_from_args(args: argparse.Namespace) -> Options:
    return Options(
        mode=args.mode,
        width=args.width,
        rtl=args.rtl,
        keep_text=args.keep_text,
        keep_filler=args.keep_filler,
        max_scene_ratio=args.max_scene_ratio,
        min_height_frac=args.min_height_frac,
        min_width_frac=args.min_width_frac,
        merge_pages=args.merge_pages,
        quality=args.quality,
        debug=args.debug,
    )


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.pdf_dir and not args.out_dir:
        parser.error("--pdf-dir requires --out-dir")
    if args.pdf and not args.out:
        parser.error("--pdf requires --out")
    opts = opts_from_args(args)
    try:
        if args.pdf_dir:
            extract_pdf_folder(args.pdf_dir, args.out_dir, opts, recursive=args.recursive)
        else:
            extract_pdf(args.pdf, args.out, opts)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
