# manhwa_extractor: classical panel / scene extractor

Replacement for the earlier `pdf_to_image/` + `panel_extractor/` prototypes,
tuned for recap workflows: **full panels as-is**, tightly trimmed, in
top-to-bottom reading order, with **text-only boxes / speech bubbles and
flat filler bands dropped**.  Pure classical computer vision (OpenCV + numpy),
no ML models, no OCR, no external binaries.

## Install

```bash
pip install -r requirements.txt
```

Requires Python 3.10+ and `pymupdf`, `opencv-python-headless`, `numpy`, `Pillow`,
plus `streamlit` and `python-multipart` for the web app.

## PanelCut web app

**Upload a manga, manhwa, or webtoon PDF. PanelCut automatically extracts every panel and
scene into organized, editor-ready image files, ready for recaps, videos, threads, or
whatever you're making. What used to take an hour of screenshots and manual cropping now
takes seconds.**

The repo ships PanelCut, a free-hostable Streamlit web app around the same classical
extractor (same algorithms, same defaults, no ML models). Users drop one PDF (≤ 40 pages)
or 1–10 ordered JPG/PNG/WebP slides, watch real progress with an ETA, scroll/crop/rotate/
duplicate/delete/undo panels in a review studio, and download a ZIP of full-quality q95
JPEGs + `manifest.json`. After every ZIP download an optional anonymous feedback popup
asks what to improve or build next; it is forwarded straight to the maker's inbox (no
account, no storage).

Need to cut more than one PDF at a time, batch a folder of chapters, or adapt PanelCut to
your workflow? Email **ayandeep76@gmail.com** (also linked from the landing page's
“Bulk & custom workflows” section).

Local run:

```bash
streamlit run streamlit_app.py
```

Then open <http://localhost:8501>. Optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `PANELCUT_DATA_DIR` (legacy alias `CUTLINE_DATA_DIR`) | OS temp dir + `panelcut_jobs/` | Ephemeral job storage (PNG masters, previews, cached ZIPs). |
| `PANELCUT_SPEED_PRIOR` (legacy alias `CUTLINE_SPEED_PRIOR`) | `0.42` | Seconds per megapixel prior for ETA; adapts to real jobs automatically. |
| `PANELCUT_FEEDBACK_WEBHOOK` | `https://formsubmit.co/ajax/ayandeep76@gmail.com` | Where the anonymous feedback popup POSTs its JSON (`category`, `message`, `app`, `version`, `submitted_at`, FormSubmit control fields, plus the request's `Origin`/bare-origin `Referer`; FormSubmit rejects requests without a web-server origin). Set `off`/`none`/empty to hide the popup, or point it at any JSON webhook (Formspree, Zapier, your own endpoint). **The first accepted submission makes FormSubmit email a one-time activation link to ayandeep76@gmail.com. Click it once.** Until activated, FormSubmit replies `{"success":"false","message":"This form needs Activation..."}` and the popup shows a friendly error + mailto fallback. Feedback is never stored or logged by the app; only the category and delivery diagnostics are logged if delivery fails. |
| `PANELCUT_DEBUG` | auto (on for `localhost`/`127.0.0.1`/`::1`/`*.local`) | `1`/`true` forces development mode, `0`/`false` forces it off. In development mode a failed feedback send returns the actual upstream reason (FormSubmit status/response) and the popup shows it under the friendly message + logs it to the browser console. Production only shows the friendly message + mailto fallback. |

### Duplicate panels

Every panel card in the review studio has a **Duplicate** action. It inserts an identical
copy directly after the source panel (same crop/rotation/stitch, rendered from the same
lossless PNG master) and gives the group unique export names: the first duplicate renames
the source to `<base>_1.jpg` and the copy to `<base>_2.jpg`, the next becomes `_3`, and so
on. Copies are edited independently; the source is untouched. `manifest.json` and the ZIP
list the same unique names in feed order.

Deploy on **Streamlit Community Cloud (Free)**:

1. Push this folder to a GitHub repository (public or private).
2. In <https://share.streamlit.io>, choose **Create app → Deploy from GitHub** and pick the repo.
3. Set **Main file path** to `streamlit_app.py`; pick Python 3.11+ (3.12/3.13 recommended).
4. No secrets or extra packages are required. `requirements.txt` pins everything
   (`.streamlit/config.toml` is committed and sets `maxUploadSize=20`, headless mode,
   no usage stats, and the paper/vermilion theme). `packages.txt` is not needed.
5. Deploy. Like any free app, it sleeps after 12 h without traffic and wakes on the next visit
   (cold start takes a few seconds). Jobs live in temp storage and auto-expire (45 min idle,
   3 h max), so after a restart visitors just see the session-expired notice and upload again.

Notes for operators:

- One daemon worker processes jobs FIFO: 1 active + 6 waiting; a 7th waiting client gets a
  `503 busy` screen with an ETA and can retry without re-picking files. One active job per browser.
- Hard limits: 15 MiB per job, 1 PDF / 40 pages / 500 MP planned pages, or 10 images /
  36 MP each / 120 MP total; request bodies capped at 16 MiB.
- The app has no accounts or database and makes no third-party calls at runtime except the
  feedback note a user explicitly submits (forwarded to the maker's inbox via the webhook
  above); fonts are self-hosted. Set `PANELCUT_FEEDBACK_WEBHOOK=off` to remove even that.
- Web layer lives in `panelcut/` (backend modules, assets in `panelcut/assets/`); the
  Streamlit shell is `streamlit_app.py` + `ui_app.py`.

Tests (unit + API, no browser needed):

```bash
python -m pytest tests/ -q
```

Browser QA scripts (Playwright, dev-only) live in `tests/e2e/`. See `tests/e2e/README.md`.

## Detailed documentation

Full guides for maintaining and deploying the app live in [`docs/`](docs/README.md):

- [Architecture and system design](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Extraction pipeline](docs/EXTRACTOR.md)
- [Frontend guide](docs/FRONTEND.md)
- [Deployment on Streamlit](docs/DEPLOYMENT.md)
- [Maintenance guide](docs/MAINTENANCE.md)

## CLI Usage

Single PDF:

```bash
python -m manhwa_extractor --pdf Villain.pdf --out extractor_out/Villain
```

Batch (one subfolder per PDF):

```bash
python -m manhwa_extractor --pdf-dir . --out-dir extractor_out --recursive
```

Useful options:

| Option | Default | Meaning |
|---|---|---|
| `--mode auto\|strip\|page` | `auto` | `auto`: tall pages (`h/w >= 2.2`) use strip mode, others page mode |
| `--width 1600` | `1600` | Render width for pages that are not a single embedded raster image (native images are extracted at original resolution) |
| `--keep-text` | off | Keep text-only boxes / bubbles too |
| `--keep-filler` | off | Keep flat/blank filler bands too |
| `--max-scene-ratio 3.0` | `3.0` | Soft-split strip scenes taller than `ratio * width`, only at a low-detail row inside a neutral (low-chroma) band; if none exists the tall scene is kept whole. `0` disables |
| `--no-merge-pages` | off (merging on) | Do **not** stitch a scene that continues from the bottom of one strip page onto the top of the next |
| `--min-height-frac 0.09` | `0.09` | Drop kept boxes shorter than this fraction of page width |
| `--min-width-frac 0.06` | `0.06` | Drop kept boxes narrower than this fraction of page width |
| `--rtl` | off | Right-to-left panel order on `page` mode pages (classic manga) |
| `--quality 95` | `95` | JPEG quality |
| `--debug` | off | Write annotated page overlays to `<out>/debug/` |

## Output

```
<out>/
  page_002_panel_001.jpg   # kept panels, 1-based page & per-page panel index
  page_002_panel_002.jpg
  ...
  manifest.json            # kept panels (bbox, size, reason) + dropped candidates (kind/reason)
  debug/                   # only with --debug: page overlays (green kept, red dropped)
```

`manifest.json` example entry:

```json
{
  "file": "page_007_panel_003.jpg",
  "page": 7,
  "panel": 3,
  "bbox": [75, 4447, 800, 5000],
  "width": 800,
  "height": 1608,
  "reason": "artwork",
  "merged": true,
  "segments": [
    {"page": 7, "panel": 3, "bbox": [75, 4447, 800, 5000]},
    {"page": 8, "panel": 1, "bbox": [0, 0, 800, 1055]}
  ]
}
```

When a scene continues across a page break, both parts are stitched into one
image named after the **first** page/panel (as above), and `segments` records
where each piece came from.  The absorbed continuation on the next page is
not written again, so that page's remaining files keep their original
per-page index (e.g. page 8 continues with `page_008_panel_002.jpg`; there is
no `page_008_panel_001.jpg`).  Re-running into the same `<out>` folder removes
stale `page_*_panel_*.jpg` files from the previous run first.

## How it works

### 1. Page loading (`pdf_source.py`)

* If a PDF page is **one embedded raster image covering the page** (common for
  webtoon PDFs: e.g. 800×14400 native strips), that image is extracted
  **natively** at full original quality. No 200-DPI upscaling, no giant
  temporary bitmaps.
* Otherwise (vector PDF, text PDF, multi-image pages) the page is rendered
  with PyMuPDF at `--width`.
* Pages are processed one at a time (only one page bitmap in memory).

### 2. Strip mode (`segment.py`) for webtoons

1. Content mask = dark ink (`gray < 200`) or saturated colour (`chroma > 45`).
2. Cut at blank bands: rows with almost no content or almost all white
   (removes white gutters and pale fades between panels).
3. Inside each band, cut at **full-width seams**: rows where the colour step
   between the rows above and below spans ≥ 72 % of the width and is strong
   (hard panel borders / colour cuts between full-bleed scenes).
4. Trim each piece to its content bounding box with a small padding (also
   removes white side margins for inset panels).
5. Merge tiny seam-shaved slivers back into their adjacent same-width panel.
6. If a piece is still taller than `max_scene_ratio × width`, soft-split it at
   the **least detailed row** near the target height, but only inside a
   **neutral band** (fewer than 12 % saturated pixels over ±25 rows).  Skin,
   hair, clothes, fire, bubbles and coloured effects all fail that test, so a
   cut never slices a face/body; if no such band exists near the target, the
   tall scene is kept whole (no fixed-height cuts).
7. **Cross-page continuation merge** (`pipeline.py`): pages of a webtoon PDF
   are often arbitrary slices of one long strip, so a head can straddle a page
   break.  When the bottom panel of page *N* reaches the bottom edge of the
   page (actual ink on the last row) and the first panel of page *N+1* reaches
   the top edge (ink on row 0), both pages have the same width, and the colour
   step across the boundary is no larger than the normal row-to-row variation
   of the artwork over their combined x-range, the two parts are stitched
   vertically into one panel.  A panel border, hard scene cut, blank margin,
   unrelated panel or page-mode page fails one of these checks, so unrelated
   pages are never merged.  Disable with `--no-merge-pages`.

### 3. Page mode (`segment.py`) for classic manga/comic pages

Recursive XY-cut along white gutters (classic whitespace layout analysis),
alternating horizontal and vertical splits; full-bleed splash pages stay as
one piece. Reading order top-to-bottom, left-to-right (or right-to-left with
`--rtl`).

### 4. Classification (`classify.py`): keep or drop

Each candidate crop gets purely statistical features (content ink, saturated
colour fraction, local edge/detail density and spread, connected-component
breakdown into glyph-like / outline-like / artwork ink, speech-bubble detection
from white blobs whose holes contain only glyph/outline ink, bright-glyph
detection inside dark regions).  A candidate is dropped when it is confidently:

* **text-only**: text/bubble ink dominates, or a white speech bubble /
  text box / starburst bubble forms most of the crop, or white-on-dark text
  bubbles on a solid dark background, or an outline-only bubble fragment;
* **filler**: near-featureless solid/gradient band (black bars, blank fades,
  transition strips);
* **sliver**: smaller than the minimum size fractions.

Rules are deliberately conservative: an occasional SFX-only or gradient block
may be kept, but real artwork panels are not dropped.

## Results on the two sample PDFs

Native pages are 800 px wide (Villain: 800×11,590–15,000 strips, chapter:
800×~4,600–5,000 strips); all were extracted natively.

| PDF | Pages | Kept panels | Merged across pages | Dropped candidates | Output |
|---|---|---|---|---|---|
| `Villain.pdf` | 11 | 82 | 1 (p5→p6) | 38 (30 text, 7 filler, 1 sliver) | `output/Villain/` |
| `chapter.pdf` | 33 | 72 | 4 (p3→4, p7→8, p19→20, p28→29) | 165 (161 text, 4 filler) | `output/chapter/` |

Median kept crop is 800×1272 (Villain) / 800×1252 (chapter).  Eight panels
are taller than 2400 px because no safe neutral band existed inside them (e.g.
`Villain` p5#6 merged action strip 800×4874, `chapter` p28#3 merged panel
800×3332); they are full continuous scenes rather than cut-through-artwork.
The old `Villain` p6 head split (008/009) is gone: the cut now falls between
the explosion scene and the close-up (`page_006_panel_007` / `_008`), and the
close-up is whole.

Comparison with the old tools:

* old `pdf_to_image`: 67 / 90 upscaled 2223-px-wide crops, multi-panel slabs up
  to 2223×16,783, ~27 % of `Villain` p2 uncovered, no text filtering;
* old `panel_extractor`: 141 / 146 full-width 1.5×-capped slices, ~49 % cut at
  the exact 3334 px cap, no horizontal trimming, no text filtering;
* new `manhwa_extractor`: native 800 px crops, tight bounds, readable order,
  text-only bubbles/boxes dropped, no fixed-height cuts, cross-page split
  scenes stitched back together, processed in about a minute per PDF with a
  fraction of the memory.

## Known limitations (classical ceiling)

* **Continuous full-bleed action strips with soft transitions** (e.g.
  `Villain` p5): beat boundaries are artistic, not geometric. The safe
  soft-split only cuts inside plain neutral bands, so a tall continuous scene
  without such a band stays whole (a panel can be 2500–4900 px tall) or groups
  two beats; cutting it finer would risk slicing artwork.
* **Page-break merge is kept conservative.** It only merges kept artwork panels
  that actually touch the page edge on both sides with matching x-extent and
  continuous pixels.  Scenes where a dropped bubble crosses the page break
  (e.g. `chapter` p13→p14, p15→p16) are not merged because the bubble part is
  dropped text; the artwork itself stays intact on the next page.
* The neutral-band guard uses colour saturation, which fits the colour
  webtoons here; a black-and-white strip with large flat grey/white subject
  interiors could in principle still be soft-split there.
* **SFX-only / stylised large Korean sound effects** on white or gradients may
  be kept (they look like artwork to a geometry classifier), and credit /
  title / "to be continued" graphic banners are kept as artwork, so delete
  them per chapter if unwanted.
* **Gradient-background bubble blocks** can occasionally stay attached to a
  panel or be kept as a separate crop (conservative choice).
* **Non-guillotine manga page layouts** (panels that don't form a clean
  horizontal/vertical gutter grid) are not fully decomposed by XY-cut; a
  learned detector is the next step if such pages become common.
* Panels taller than `max_scene_ratio × width` without any low-detail row are
  left intact on purpose.
