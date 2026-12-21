# PanelCut documentation

This folder is the complete technical guide for PanelCut (v1.1.0): the product, the classical
panel extractor behind it, the web backend, the frontend, tests, and deployment on Streamlit
Community Cloud.

If you are new to the codebase, read this page first, then follow the links in the order below.

## Start here

| Document | What it answers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the whole system fits together: processes, modules, request flows, job lifecycle, storage, ETA model, security, limits. |
| [EXTRACTOR.md](EXTRACTOR.md) | How PDF pages and images become trimmed panel JPEGs: page loading, strip segmentation, page XY-cut, classification, cross-page stitching, CLI usage. |
| [API.md](API.md) | Every `/api/*` endpoint with auth, request fields, response shapes, error codes, and examples. |
| [FRONTEND.md](FRONTEND.md) | The Streamlit shell and the shadow-DOM Custom Component v2 UI: views, state machine, crop math, feedback modal, accessibility, assets. |
| [DEPLOYMENT.md](DEPLOYMENT.md) | How Streamlit Community Cloud works, how to deploy this exact repo tonight, what `requirements.txt`, `packages.txt`, and Poppler mean here, secrets, smoke checks, troubleshooting. |
| [MAINTENANCE.md](MAINTENANCE.md) | Day-to-day maintenance runbooks: local dev, tests, changing limits, adding endpoints, tuning ETA, feedback provider, security checklist, release checklist. |

## What PanelCut is

PanelCut is a Streamlit Community Cloud web app that turns one chapter PDF (up to 40 pages) or
1 to 10 ordered images into individual, trimmed manga/manhwa/webtoon panels. Users upload files,
watch live progress and queue position, review extracted panels in a scrollable studio, crop,
rotate, duplicate, or trash anything, and download a ZIP of full-quality JPEGs (q95) plus a
`manifest.json`. Nothing is stored permanently and no account is needed.

The extractor is pure classical computer vision (OpenCV + NumPy). There are no ML models, no
OCR, no database, and no external binaries. PDFs are decoded with PyMuPDF, which bundles the
MuPDF engine inside its Python wheel.

## Repository map

```
manhwa_extractor/
├── streamlit_app.py          # Deployment entrypoint: st.App(ui_app.py, /api routes, middleware, lifespan)
├── ui_app.py                 # Streamlit page: page config, @font-face CSS, mounts the CCv2 component
├── requirements.txt          # Python dependencies (Streamlit pinned to 1.66.1)
├── .streamlit/config.toml    # Server, theme, and browser options
├── .gitignore
│
├── panelcut/                 # Web backend package
│   ├── __init__.py
│   ├── config.py             # Limits, TTLs, ETA constants, feedback config, paths, public_config()
│   ├── errors.py             # ApiError hierarchy and JSON envelope
│   ├── validation.py         # Authoritative upload validation and staging
│   ├── media.py              # Crop math, rotation, JPEG previews, PNG masters, ZIP export
│   ├── jobs.py               # JobManager: FIFO queue, single worker, ETA, edits, TTL janitor
│   ├── feedback.py           # Anonymous feedback forwarding to a JSON webhook
│   ├── routes.py             # Starlette /api routes, ApiGuardMiddleware, exception handler
│   └── assets/               # Frontend shipped inside the app
│       ├── app.html          # Root skeleton (#cl-app, file input, overlay, toasts, live region)
│       ├── app.css           # All UI styles (shadow-DOM scoped)
│       ├── app.js            # Vanilla ES module frontend (no runtime dependencies)
│       ├── favicon.png       # Tab icon
│       └── fonts/            # Self-hosted woff2 fonts
│
├── Extractor core (repo root, reusable as a package `manhwa_extractor` or imported directly)
│   ├── pipeline.py           # process_image(), extract_sequence(), extract_pdf(), extract_pdf_folder()
│   ├── pdf_source.py         # Native image extraction, planned renders, iter_pages(), plan_pdf_pages()
│   ├── segment.py            # Strip mode and page mode segmentation
│   ├── classify.py           # Features + keep/text/filler classifier
│   ├── cli.py                # argparse CLI
│   ├── __main__.py           # python -m manhwa_extractor entrypoint
│   └── __init__.py
│
├── tests/
│   ├── fixtures.py           # Deterministic synthetic image/PDF fixtures
│   ├── test_core.py          # Extractor regression tests
│   ├── test_validation.py    # Upload validation tests
│   ├── test_web_jobs.py      # JobManager tests
│   ├── test_api.py           # Starlette API tests via TestClient
│   └── e2e/                  # Manual Playwright QA scripts (dev-only, not in requirements.txt)
│
├── docs/                     # This documentation
├── handoff.md                # Historical build log and decision record
└── README.md                 # Quickstart and CLI reference
```

## Quick facts

| Item | Value |
|---|---|
| Product version | `1.1.0` (`panelcut/config.py: VERSION`) |
| Entrypoint | `streamlit_app.py` (`python -m streamlit run streamlit_app.py`) |
| Local URL | `http://localhost:8501` |
| Python | 3.10+ supported by code; Cloud default is 3.12 and 3.12/3.13 are recommended |
| Streamlit | `1.66.1` (pinned; `st.App` and Custom Components v2 are required) |
| Upload cap | 15 MiB per job (request body cap 16 MiB, Streamlit `maxUploadSize` 20) |
| Content | 1 PDF (up to 40 pages, 500 MP planned) OR 1 to 10 images (JPG/PNG/WebP, 36 MP each, 120 MP total) |
| Queue | 1 active job plus 6 waiting jobs, FIFO, one active job per browser client |
| Job lifetime | Deletes after 45 minutes idle or 3 hours after creation (when terminal) |
| Export | ZIP with JPEG q95 files and `manifest.json` |
| Storage | Ephemeral OS temp dir (`<tmp>/panelcut_jobs`), no database |
| External calls | Only the optional feedback webhook (FormSubmit by default) when a user submits feedback |
| System packages | None. No `packages.txt`, no Poppler, no system OpenCV libraries |

## Environment variables

All variables are optional. Legacy `CUTLINE_*` aliases are still read where noted.

| Variable | Default | Purpose |
|---|---|---|
| `PANELCUT_DATA_DIR` (legacy `CUTLINE_DATA_DIR`) | `<OS temp>/panelcut_jobs` | Root folder for `incoming/` staging and `jobs/` job data. |
| `PANELCUT_SPEED_PRIOR` (legacy `CUTLINE_SPEED_PRIOR`) | `0.42` | Starting ETA estimate in seconds per megapixel. Invalid values fall back to `0.42`; values are clamped to `0.03..6.0`. |
| `PANELCUT_FEEDBACK_WEBHOOK` | `https://formsubmit.co/ajax/ayandeep76@gmail.com` | JSON endpoint for feedback. Set to `off`, `none`, `false`, `0`, `disabled`, or empty to hide the feedback UI. |
| `PANELCUT_DEBUG` | auto | `1`/`true`/`yes`/`on`/`dev` forces developer mode on; `0`/`false` forces it off. When unset, local hosts (`localhost`, `127.0.0.1`, `::1`, `0.0.0.0`, `*.local`) count as development. Developer mode shows the real upstream failure reason in feedback errors and logs it to the browser console. |

On Streamlit Community Cloud, put root-level keys in the app's Secrets TOML and Streamlit exposes
them as environment variables before the app imports. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Running locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Run the test suite (no browser needed):

```bash
python -m pytest tests/ -q
```

Browser QA (Playwright, dev-only) is described in [tests/e2e/README.md](../tests/e2e/README.md)
and [MAINTENANCE.md](MAINTENANCE.md).

## Documentation conventions

- File paths are relative to the repository root unless stated otherwise.
- Code snippets are copied from the current code with light trimming for readability.
- Diagrams use Mermaid; GitHub, VS Code, and most Markdown viewers render them.
- The docs describe behavior of version 1.1.0 as shipped in this repository.
