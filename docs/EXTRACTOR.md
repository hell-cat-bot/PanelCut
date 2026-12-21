# Extraction pipeline

PanelCut and the command-line tool share one classical computer vision pipeline. It uses only
OpenCV, NumPy, Pillow (image validation/fallback decoding), and PyMuPDF (PDF reading). There
are no ML models, no OCR, no external executables, and no network calls during extraction.

The core files are:

| File | Role |
|---|---|
| `pipeline.py` | `Options`, `process_image`, `extract_sequence`, `extract_pdf`, `extract_pdf_folder`. |
| `pdf_source.py` | PDF page planning/loading: native embedded raster extraction or PyMuPDF render. |
| `segment.py` | `strip` and `page` segmentation (blank bands, seams, recursive XY-cut, soft splits). |
| `classify.py` | Feature extraction and keep/text/filler classification. |
| `cli.py` | Command-line wrapper (`python -m manhwa_extractor`). |

The web app calls `extract_sequence` from `panelcut/jobs.py` with an ordered page iterator. The
CLI calls `extract_pdf` / `extract_pdf_folder`, which use the same sequence loop and defaults.

## Data flow

```mermaid
flowchart TD
    IN["Input: PDF pages or ordered images"] --> SRC{"Source type"}
    SRC -->|PDF page| PLAN["pdf_source.plan_pdf_pages<br/>native raster <= 64 MP?"]
    PLAN -->|single full-page raster, within cap| NATIVE["extract_image(xref)<br/>decode original pixels"]
    PLAN -->|vector/text/multi-image/over cap| RENDER["page.get_pixmap()<br/>render width 1600, capped 64 MP"]
    SRC -->|image upload| IMG["Pillow/OpenCV decode<br/>validate <= 36 MP each"]
    NATIVE --> MODE["_resolve_mode<br/>strip if h/w >= 2.2 else page"]
    RENDER --> MODE
    IMG --> MODE
    MODE -->|strip| STRIP["segment_strip<br/>blank bands + seams + safe soft split"]
    MODE -->|page| PAGE["segment_page<br/>recursive XY-cut + reading order"]
    STRIP --> CLASSIFY["process_image<br/>extract_features + classify + size filters"]
    PAGE --> CLASSIFY
    CLASSIFY --> KEEP["Kept boxes"]
    CLASSIFY --> DROP["Dropped: text / filler / sliver"]
    KEEP --> MERGE{"strip mode, merge_pages,<br/>tail-to-head seam continuous?"}
    MERGE -->|yes| STITCH["Stitch full-res pixels over union x-range"]
    MERGE -->|no| EMIT["Emit panel<br/>page_XXX_panel_YYY"]
    STITCH --> EMIT
```

## Options

`Options` is defined in `pipeline.py`:

```python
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
```

The CLI exposes all of these except the internal debug hook. The web app fixes `mode="auto"`,
`width=1600`, `keep_filler=False`, and `quality=95`, and exposes only `merge_pages`,
`keep_text`, and `rtl` in the Cutting options drawer.

## 1. Loading pages (`pdf_source.py`)

Most webtoon PDFs embed each page as one tall raster image (for example `800 x 14400`).
Re-rasterizing at 200 DPI would upscale that image and waste memory without adding detail. The
loader therefore tries native extraction first.

`_single_full_page_image_info(page)` accepts an embedded image when:

- the page has exactly one image (`page.get_images(full=True)`),
- page rotation is 0 or 360,
- the image rectangles cover at least 92% of the page area,
- the image is at least 64 x 64 px.

`plan_pdf_pages(pdf_path, target_width=1600, max_page_pixels=64_000_000)` inspects pages
without decoding them and returns per-page rows with `page`, `source` (`native` or `rendered`),
`width`, `height`, and `pixels`. A native candidate is used only if its pixel count is within
`max_page_pixels`; otherwise the page is rendered.

`iter_pages(...)` yields `(page_number, bgr_image, {"source", "width", "height"})` one page at
a time:

- Native path: `doc.extract_image(xref)` then OpenCV `imdecode`; Pillow is a fallback decoder
  for formats OpenCV cannot handle.
- Render path: `planned_render_dims` computes `(width, height, zoom)` from page dimensions and
  target width, then scales zoom down if needed to stay under the page pixel cap. The page is
  rendered with `page.get_pixmap(matrix=Matrix(zoom, zoom), alpha=False)` and converted to BGR.

Peak memory stays bounded because only one page image is decoded at a time, plus at most one
small pending buffer while waiting to see whether the next page continues the same scene.

### 1.1 Decoding image uploads

For image jobs, `JobManager._load_image_bgr` opens each staged image with Pillow, applies EXIF
orientation (`ImageOps.exif_transpose`) so phone photos arrive upright, composites alpha or
palette transparency onto a white background, converts to RGB, and then to BGR for OpenCV. The
extractor sees the same BGR arrays either way; validation's stored pixel counts come from the
pre-transpose dimensions (orientation swaps are still within the pixel caps).

## 2. Choosing a layout mode

`_resolve_mode(mode, h, w)` returns `strip` or `page`:

- Explicit `mode="strip"` or `mode="page"` wins.
- `mode="auto"` picks `strip` when `h / max(1, w) >= STRIP_ASPECT` (`2.2`), otherwise `page`.

All pixel constants are tuned for an 800 px reference width and scaled by `s = width / 800`.
That makes the thresholds resolution-independent.

### 2.1 Content and white masks

`segment.content_mask` marks a pixel as ink when it is dark (`gray < 200`) or colorful
(`max(BGR) - min(BGR) > 45`). `white_mask` marks pixels whose minimum channel is at least 238.
The classifier uses the same thresholds.

### 2.2 Strip mode (`segment_strip`)

Strip mode assumes a tall vertical webtoon strip. Steps in `segment.py`:

1. **Blank bands.** Compute per-row ink fraction and white fraction. A row is a gap when
   `row_ink < 0.004` or `row_white > 0.985`. Runs of gaps at least `10 * s` rows split the
   strip into content intervals.
2. **Strong seams.** `seam_profile` compares the average colors in a band above and below each
   row. `seam_cuts` looks for rows where the color step covers at least 72% of columns with a
   mean step of at least 100, then picks peaks at least `90 * s` apart and at least `40 * s`
   from interval edges. Each cut is placed two rows below the peak.
3. **Trim and filter.** Each piece is trimmed to its content bounding box with `6 * s` px
   padding. Pieces narrower/shorter than `28 * s` or smaller than `1500 * s^2` area are
   discarded.
4. **Rejoin seam slivers.** `_merge_seam_slivers` merges pieces shorter than `0.22 * width`
   back into an adjacent piece when their horizontal overlap is at least 80%.
5. **Soft split over-tall pieces.** Only when `max_scene_ratio > 0` and a piece is taller than
   `max_scene_ratio * width`. `detail_rows` finds edge-detail rows; `safe_cut_rows` marks rows
   whose neighborhood has little saturated color (at most 12% pixels with chroma > 45) across a
   band. `soft_split_box` may cut a piece only at a row that is both low-detail (blurred detail
   <= 0.10) and safe, near a target split position. If no such row exists, the piece stays
   whole and can be taller than the ratio.
6. **Final re-trim.** Every box is clipped to the page and re-trimmed to the content bounding
   box with padding; boxes below `28 * s` in either dimension are dropped.

The design is deliberately conservative: dropping real artwork is worse than keeping an
occasional text/gradient block. Very tall continuous artwork with no neutral low-detail band
stays as one tall panel.

### 2.3 Page mode (`segment_page`)

For classic manga/comic pages with gutters:

- `xy_cut_boxes` recursively splits on blank gutters in the content mask. Horizontal gutters
  are tried first (threshold `0.004`, minimum gap `10 * s`), then vertical gutters (minimum gap
  `8 * s`), down to a minimum dimension of `40 * s` and depth 10.
- Each leaf is trimmed to its content bounding box with padding. Full-bleed splash pages with
  no clean gutters stay one piece.
- Boxes are sorted in reading order: top-to-bottom row bands (`2%` of page height per band),
  then left-to-right. `rtl=True` flips the horizontal order within bands for right-to-left
  manga. Vertical/left-to-right ordering for strips is always top-to-bottom.

### 2.4 Classification (`classify.py`)

`process_image` extracts features from each candidate crop using page width for scale, then
calls `classify(features)`. A candidate can be kept, marked `text`, or marked `filler`.

Feature groups:

- **Ink and color:** ink fraction, white fraction, colored fraction, dark filled coverage.
- **Detail:** Sobel edge magnitude above 55, overall detail fraction, and the fraction of
  32 px cells containing detail (`cell_detail`).
- **Connected components:** ink components are classified as glyph-like (small, filled),
  outline-like (thin/large), or artwork-like. `glyph_frac`, `outline_frac`, and `art_frac` are
  shares of total ink; `art_cov`, `darkcov`, and `bright_glyph_cov` are area shares.
- **Bubbles:** white blobs with holes filled mostly by glyph/outline ink and little artwork
  ink count toward `bubble_cov`. Bright glyph components surrounded by dark regions catch
  white-on-dark text bubbles.

Classification rules, in order (from `classify.py`):

| Condition | Kind | Reason |
|---|---|---|
| `detail < 0.035` and `colored < 0.05` | filler | `flat` |
| `detail < 0.06` and `cell_detail < 0.22` and `colored < 0.10` | filler | `flat-transition` |
| `art_frac < 0.15` and `glyph_frac + outline_frac > 0.75` | text | `ink-is-text` |
| `white > 0.60`, `glyph_frac > 0.30`, `ink_frac < 0.35` | text | `white-canvas-text` |
| `white > 0.45`, `outline_frac > 0.50`, `art_frac < 0.40` | text | `outline-fragment` |
| `bubble_cov > 0.50` and `colored < 0.06` | text | `bubble` |
| `bubble_cov > 0.30`, `text_ink > 0.10`, `colored < 0.06`, `cell_detail < 0.50`, `detail < 0.18` | text | `bubble+outline` |
| `bubble_cov > 0.12`, `text_ink > 0.30`, `colored < 0.06`, `cell_detail < 0.50`, `detail < 0.20` | text | `bubble-fragment` |
| `darkcov > 0.50`, `colored < 0.06`, `cell_detail < 0.55`, `bright_glyph_cov > 0.008`, `detail < 0.18` | text | `dark-bubble` |
| otherwise | keep | `artwork` |

`text_ink = glyph_frac + outline_frac`. A kept candidate becomes a `sliver` with reason
`too-small` when it is shorter than `min_height_frac * page_width` (0.09) or narrower than
`min_width_frac * page_width` (0.06). `keep_text` keeps text candidates; `keep_filler` keeps
filler candidates. On the web, `keep_filler` is always false.

### 2.5 Cross-page stitching (`extract_sequence`)

When `merge_pages=True` and the page is in `strip` mode, the pipeline tries to rejoin a scene
split by a PDF page break:

- A kept box at the very bottom of a strip page (`y1 >= height - 1` and `bot_touch` means the
  content mask is present in the last row) becomes the `pending` tail. It is not emitted yet.
- On the next page, the tail merges with the first kept box only if all of these hold:
  - the next page also uses strip mode,
  - the first box touches the top (`y0 <= 1` and `top_touch`),
  - both pages have the same width,
  - `_boundary_continuous` passes.

`_boundary_continuous` compares a band of about 24 scaled rows at the bottom of the previous
page with a matching band at the top of the next page. It measures the color step across the
cut line (`d0`) and the typical row-to-row variation inside each side (`typ`). The boundary is
continuous when `d0 <= max(10.0, 2.2 * typ)`. A hard scene cut, panel border, or unrelated
panel fails this test.

When merging, the stored segments/sources are extended. Emission crops each source segment to
the union x-range and stacks full-resolution pixels vertically, so side margins keep the real
background and no upscaling occurs. The output panel gets the first page/panel ID and a
manifest entry with `"merged": true` plus the segment list.

A pending tail is flushed when the next page does not merge it, when it is no longer the last
box, when the page ends, or at the end of the sequence. Only one pending scene is buffered.

## 3. Output modes

`extract_sequence` supports two output modes:

| Mode | Used by | Writes |
|---|---|---|
| `image_format="jpg"` | CLI | `page_XXX_panel_YYY.jpg` at `opts.quality` directly in `out_dir`, plus `manifest.json` and optional annotated `debug/page_XXX_boxes.jpg`. |
| `image_format="png"` | Web worker | Lossless `original/page_XXX_panel_YYY.png` masters; the worker builds previews and exports from them and builds the manifest at export time. |

Output names use 3-digit zero-padded page and per-page panel indexes, for example
`page_002_panel_001.jpg`. Each entry's `bbox` is `[x0, y0, x1, y1]` on the source page.
Per-page `reason` is `artwork` (or another reason if options keep other kinds). Dropped rows
include `page`, `bbox`, `width`, `height`, `kind` (`text`, `filler`, `sliver`), and `reason`
strings such as `bubble`, `white-canvas-text`, `flat`, `too-small`.

The CLI manifest has the same structure in `pipeline.extract_sequence`: `pdf`, `pages`,
`panels`, `dropped`. The web export manifest is built from the live panel state and adds
`quality`, `exported_at`, `options`, and edit/merge metadata.

Progress and cancellation used by the web worker:

- `progress_cb({"done", "total", "page", "pages", "phase", "event", "pages_done"})` where
  `done`/`total` are planned pixels in megapixels and events are `page_start` / `page_end`.
- `cancel_check()` is called between pages, before emitting the last pending panel, and before
  each panel preview. Returning true raises `ExtractionCancelled`, and the worker deletes the
  job directory.

## 4. Command-line usage

The repository root contains the core modules as top-level files, so you can run:

```bash
python -m manhwa_extractor --pdf Villain.pdf --out extractor_out/Villain
python -m manhwa_extractor --pdf-dir . --out-dir extractor_out --recursive
```

If the folder is installed or imported as a package (`manhwa_extractor`), the internal imports
use relative imports; at repo root they fall back to direct module imports.

Useful flags:

```bash
# Keep text bubbles/filler bands and stitch split scenes
python -m manhwa_extractor --pdf chapter.pdf --out out --keep-text --keep-filler

# Classic right-to-left page mode, disable cross-page merging, annotated overlays
python -m manhwa_extractor --pdf manga_vol1.pdf --out out --rtl --no-merge-pages --debug

# Render non-native PDF pages wider than 1600 px
python -m manhwa_extractor --pdf vector_chapter.pdf --out out --width 2200
```

Direct Python use:

```python
from pipeline import Options, extract_pdf, extract_pdf_folder, process_image

manifest = extract_pdf("chapter.pdf", "out/chapter", Options(merge_pages=True))
```

For the web path, call `extract_sequence`:

```python
from pipeline import Options, extract_sequence
from pdf_source import iter_pages

manifest = extract_sequence(
    iter_pages("chapter.pdf", target_width=1600, max_page_pixels=64_000_000),
    "job_dir",
    Options(quality=95),
    image_format="png",
    total_pages=30,
    write_manifest=False,
)
```

## 5. Tuning and known limits

- **Over-tall panels:** a strip scene taller than `max_scene_ratio * width` is split only at a
  neutral low-detail band. Scenes with continuous detailed art stay whole by design.
- **Page breaks:** merging is conservative. A scene split by a dropped bubble at the break, or
  with a visible hard cut, stays as separate panels.
- **Speech bubbles and stylized sound effects:** classification is statistical, not OCR. Some
  stylized SFX or decorative lettering can be kept as artwork, and dark/colored text boxes may
  survive if they contain enough artwork-like pixels.
- **Minimum-size filters:** tiny panels under 9% of page width/height (or 6% width) are dropped
  as slivers. Lower `min_height_frac` / `min_width_frac` if you need very small inset panels.
- **Native page cap:** embedded images larger than 64 MP are not extracted natively; the page
  is rendered at a capped pixel size instead, which trades resolution for memory safety.
- **Image upload limits:** JPEG/PNG/WebP only, 36 MP each, 120 MP total per job, 10 files max.
- **PDF upload limits:** 1 PDF, up to 40 pages, up to 500 MP planned pixels, 15 MiB upload.

Regression tests for these behaviors are in `tests/test_core.py` (strip output, merging,
classic page order, PNG masters with progress/cancel, pixel cap) and `tests/test_validation.py`
(upload limits).
