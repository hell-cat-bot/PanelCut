# PanelCut

**Turn a manga, manhwa, or webtoon chapter into clean, ready-to-use panel images.**

Upload a chapter, let PanelCut find and trim every panel, review the cuts, and download a ZIP of full-quality JPEGs. What used to be an hour of screenshots and manual cropping takes a few minutes — and it's free, with no sign-up and no watermark.

## What is PanelCut?

PanelCut is a free, browser-based panel extractor for manga, manhwa, and webtoon chapters. Upload a PDF (up to 40 pages) or up to 10 page images, and it splits the chapter into individual panels in reading order — trimming each to its artwork, removing speech bubbles and text boxes, and stitching scenes that continue across a page break. Review the cuts, then download a ZIP of full-quality JPEGs plus `manifest.json`. You can try it for free here: [https://panelcut.streamlit.app/](https://panelcut.streamlit.app/)

It uses classical computer vision (OpenCV), not AI or OCR: nothing is redrawn, upscaled, or generated, so every panel keeps the source artwork's native resolution.

## What you get

- **Every panel, trimmed to the artwork.** White margins and gutters are cut away, not left in.
- **Speech bubbles and text boxes removed.** Panels are artwork, not dialogue. (You can turn this off.)
- **Split scenes put back together.** When a scene continues across a page break, the pieces are stitched into one image.
- **Full original quality.** Embedded artwork keeps its native pixels and vector pages are rendered sharp — never upscaled, never redrawn, and nothing is generated or AI-altered.
- **Reading order, top to bottom.** Files are numbered so they drop into an editor in the right sequence.
- **A `manifest.json`** listing each panel's page, position, and size, for anyone building a tool around the output.

It's built for recap channels, video essays, threads, wikis, reaction images, and editors who just need the panels without opening Photoshop. Vertical webtoon strips and classic page layouts are both handled automatically.

## Sample output

Straight from the ZIP, unedited:

<a href="samples/"><img src="samples/gallery.jpg" width="100%" alt="Six unedited PanelCut exports: a man in a double-breasted coat, a blonde character in a beanie with a speech bubble, a woman sitting at a cafe table, a close-up of a man with glasses, two characters in a courtyard, and a magic-wielding character with speech bubbles"></a>

Panels are trimmed to their artwork and kept at native resolution. Three of these panels include speech bubbles that overlap the artwork and stay attached — crop or delete them in review.

Browse all 12 samples in [`samples/`](samples/).

## How to use it

1. **Upload your chapter.** One PDF (up to 40 pages), or up to 10 JPG/PNG/WebP images in reading order. Drag rows to reorder images.
2. **Extract.** PanelCut cuts page by page and shows live progress and a time estimate. Keep the tab open while it works.
3. **Review.** Scroll the results and fix anything that needs a second look:
   - Click a panel to **crop or rotate** it. Drag the box, use the arrow keys, or type exact percentages.
   - **Delete** panels you don't want — they move to the Deleted tab, where you can restore them.
   - **Duplicate** a panel to use the same artwork twice; copies are edited independently and get their own filenames.
   - **Undo** a delete from the toast that appears right after.
4. **Download the ZIP.** You get your kept panels as q95 JPEGs plus `manifest.json`. Nothing is included that you deleted.

## Supported files and limits

| Item | Limit |
|---|---|
| **PDF** | 1 per job, up to 40 pages, up to 15 MB |
| **Images** | Up to 10 JPG / PNG / WebP, up to 36 MP each and 120 MP total |
| **Output** | JPEG at quality 95, original resolution, plus `manifest.json` |
| **Storage** | Files live in temporary storage and auto-delete after 45 minutes idle (3 hours maximum) |

One chapter per job. If a PDF is too large, split it into chapters and run them one at a time.

## Cutting options

Open **Cutting options** on the upload screen before you start:

| Option | Default | What it does |
|---|---|---|
| **Merge split scenes** | On | Rejoins a panel that was cut in half by a page or image break. |
| **Keep text & speech bubbles** | Off | Leaves bubbles and text-only crops in the output. Turn on if you want dialogue panels. |
| **Right-to-left page order** | Off | Reverses panel order on classic manga pages. Webtoon strips always read top to bottom. |

## What's in the ZIP

```
panelcut_chapter-12.zip
├── page_002_panel_001.jpg
├── page_002_panel_002.jpg
├── page_007_panel_003.jpg
└── manifest.json
```

Files are named by source page and position, so `page_007_panel_003.jpg` is the third panel on page 7. For image uploads, the "page" is the image's position in your list.

If you duplicate a panel, the source becomes `_1` and the copy `_2` (`page_007_panel_003_1.jpg`, `page_007_panel_003_2.jpg`), and so on.

A manifest entry looks like this:

```json
{
  "file": "page_007_panel_003.jpg",
  "page": 7,
  "panel": 3,
  "width": 800,
  "height": 1608,
  "reason": "artwork",
  "merged": true,
  "segments": [
    { "page": 7, "panel": 3 },
    { "page": 8, "panel": 1 }
  ]
}
```

`merged: true` means the panel was stitched together from more than one page; `segments` shows where each piece came from. `dropped` in the manifest records what was filtered out and why, which helps if you're automating the output.

## Good to know

PanelCut cuts on geometry, so a few things are deliberate:

- **Very tall continuous scenes stay whole.** If an action strip has no quiet band to cut through, it's kept as one tall image instead of slicing through the artwork — sometimes several thousand pixels tall.
- **Sound effects, credits, and "to be continued" banners** can look like artwork and may be kept. Delete them in review.
- **Occasional bubble or gradient block** may slip into the output or stay attached to a panel. Crop or delete it.
- **Unusual page layouts** that don't follow a clean grid may not split perfectly. Use the crop editor, or upload individual page images instead.
- **Merging is cautious.** If a dropped speech bubble crosses a page break, the two halves stay separate rather than risk joining unrelated panels.

## Troubleshooting

**"This session has expired."**
Files are deleted after 45 minutes without activity (3 hours at most). Upload the chapter again — nothing is lost on your side.

**"PanelCut is busy right now."**
One chapter is processed at a time, with six waiting in line. If the queue is full you'll see a busy screen with an estimate — retry in a moment and you won't have to re-pick your files.

**My PDF won't upload.**
It may be password-protected, over 40 pages, over 15 MB, or damaged. Remove the password, split the chapter, re-export, or try uploading page images instead.

**A panel got cut in the wrong place.**
Turn on **Merge split scenes** and run it again. For anything else, the crop editor can trim the panel, but it can't un-cut one — if it's badly split, re-run with different options.

**The output is missing a panel I wanted.**
Text-only crops are dropped by default. If it was mostly dialogue, run again with **Keep text & speech bubbles** on.

## Privacy

Your files stay private to your session. They're stored temporarily and deleted automatically, and nothing in your upload is published, indexed, or shared. There are no accounts.

PanelCut uses optional, anonymous product analytics (PostHog) to check that features are working and to see where the upload-to-export flow can be improved. Events contain only counts, sizes, timings, error codes, and selected options. Files, filenames, feedback text, job tokens, and emails are never sent. Session recording and replay are disabled. Browsers sending Do Not Track or Global Privacy Control are excluded, and analytics is off unless a PostHog key is configured. See [ANALYTICS.md](ANALYTICS.md) for what is tracked and how to turn it off.

After a download you may see an optional one-question popup asking what to improve. It's anonymous, nothing is stored, and you can close it.

## Bulk and custom workflows

Need to cut a whole folder of chapters, batch-process a series, or adapt PanelCut to a specific workflow? Email **ayandeep76@gmail.com** with what you're working on.

## Prefer the command line?

The same extractor is available as a CLI. Run it from the folder above this repository:

```bash
# One PDF
python -m manhwa_extractor --pdf chapter.pdf --out panels/chapter

# A folder of PDFs, one subfolder each
python -m manhwa_extractor --pdf-dir chapters --out-dir panels --recursive
```

| Option | Default | Meaning |
|---|---|---|
| `--mode auto\|strip\|page` | `auto` | `auto` uses strip mode for tall webtoon pages and page mode for classic layouts |
| `--width 1600` | `1600` | Render width for vector/text pages; embedded images keep their native resolution |
| `--keep-text` | off | Keep speech bubbles and text-only crops |
| `--keep-filler` | off | Keep blank or flat filler bands |
| `--max-scene-ratio 3.0` | `3.0` | Soft-split scenes taller than this multiple of the page width, only through quiet bands. `0` disables |
| `--no-merge-pages` | off | Don't rejoin scenes that continue across a page break |
| `--min-height-frac 0.09` | `0.09` | Drop boxes shorter than this fraction of the page width |
| `--min-width-frac 0.06` | `0.06` | Drop boxes narrower than this fraction of the page width |
| `--rtl` | off | Right-to-left panel order on classic manga pages |
| `--quality 95` | `95` | JPEG quality |
| `--debug` | off | Write annotated page previews to `<out>/debug/` |

The CLI writes the same `page_XXX_panel_YYY.jpg` files and `manifest.json`.

## Run the web app locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Then open <http://localhost:8501>.
