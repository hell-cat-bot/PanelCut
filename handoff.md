# Cutline Studio — Handoff & Build Log

> Working name: **Cutline Studio** (repo/package stays `manhwa_extractor`; the web product is
> branded **Cutline**). This file is the source of truth for what the web deployment is, what
> has been done, what comes next, and why the major choices were made.

---

## 0. Status snapshot

| Field | Value |
|---|---|
| Date | 2026-12-19 |
| Phase | **M1–M5 complete locally; ready to deploy** |
| Current milestone | All milestones done in local QA — 22 pytest tests + 2 Playwright browser suites passing, perf/a11y/responsive measured |
| Next milestone | Push repo to GitHub → deploy on Streamlit Community Cloud Free → verify `st.App` `/api/*` routes + CCv2 on the real host |
| Target host | Streamlit Community Cloud **Free** |
| Entrypoint | `streamlit_app.py` (`st.App` ASGI wrapper around `ui_app.py`) |
| Local run command | `streamlit run streamlit_app.py` |
| Deploy files | `requirements.txt` (pinned Streamlit 1.66.1 + Pillow + python-multipart), `.streamlit/config.toml`, `.gitignore`; **no `packages.txt`, no secrets** |

---

## 1. Audit (what exists vs. what Community Cloud Free allows)

### 1.1 Existing extractor

- Pure classical CV: `pipeline.py`, `segment.py`, `classify.py`, `pdf_source.py`, `cli.py`.
- Quality baseline (must not regress): native embedded page rasters extracted at original
  resolution, portrait strips split on blank bands / full-width seams, neutral-band-only soft
  splits, cross-page continuation merging, conservative text/filler/sliver dropping, JPEG q95.
- Output is written directly to local disk by `extract_pdf()`; pages are processed one at a time
  (good memory profile) and native page images are decoded instead of upscaled (huge RAM win).
- No tests, no web layer, no queue/progress callbacks, and the local Python env had no OpenCV
  until this build (`opencv-python-headless 4.14` installed for development).
- No sample PDFs exist in the workspace; test fixtures must be generated/synthesised.

### 1.2 Streamlit Community Cloud Free — facts that shape the design

Source: official docs, *Manage your app → App resources and limits* (checked 2026-12-19):

- **CPU:** ~0.078 cores minimum, **2 cores maximum** (burst/throttled, shared).
- **Memory:** 690 MB minimum, **2.7 GB maximum**; exceeding it shows “Oh no”.
- **Storage:** no minimum, **50 GB maximum**; container filesystem is ephemeral.
- **Hibernation:** apps with no traffic for 12 h sleep; any visitor can wake.
- **Source:** deployed from a GitHub repo; dependencies from `requirements.txt` /
  `packages.txt`; Streamlit version should be pinned; files written at runtime are not
  guaranteed to persist across sessions or redeploys.
- **Upload cap:** Streamlit’s `server.maxUploadSize` applies (default 200 MB). We will set it to
  20 MB and enforce a stricter 15 MiB application cap server-side.
- **Process model:** one app container/process. No Redis/Celery/managed queue on Free. No
  separate worker dyno. An in-process background worker is the correct fit.

### 1.3 Feasibility verdict

**Feasible for free, with guardrails.** The extractor’s memory profile (one page bitmap at a
time) fits inside 2.7 GB; the risk is *concurrency*, not a single job. Therefore:

1. Exactly **one extraction worker** (single active job) to stay under 2 cores / 2.7 GB.
2. Bounded FIFO **queue** (6 waiting jobs) + one active job per browser client.
3. Hard **upload/page/pixel limits** and a server request-body cap.
4. No native Streamlit widgets for the interactive review flow (rerun model is too slow and
   would re-send image data over the websocket). Use one **Streamlit Custom Component v2**
   (shadow-DOM HTML/CSS/JS) for the whole UI, plus **`st.App` custom `/api/*` routes** for
   uploads, job status, panel images, edits and ZIP export.
5. Results are ephemeral: jobs auto-expire and are deleted; no permanent storage or accounts.

What Free does **not** give us (documented, accepted):

- No horizontal scaling / multi-replica queue. If the app restarts/sleeps, in-flight jobs are
  lost (client shows “session expired — upload again”).
- No password-protected share links / auth. Job IDs + 256-bit access tokens act as unguessable
  capability URLs and expire.
- Cold start after hibernation takes several seconds; first visitor wakes the app.

---

## 2. Product plan (the workflow we are building)

### 2.1 Landing / upload

- Editorial landing page with a single job: choose **one PDF** *or* **1–10 images** in reading
  order.
- Drag-and-drop or browse. Images in one batch are natural-sorted by filename, then shown as a
  numbered ordered list with drag reorder + accessible **up/down** buttons and remove.
- Mixing PDF + images or selecting >1 PDF is rejected inline with a clear fix.
- Progressive settings (collapsed “Extraction settings”):
  - **Merge split scenes** across page/image boundaries — default ON.
  - **Keep text-only boxes** — default OFF (matches current quality baseline).
  - **Right-to-left page order** — default OFF (only affects classic page-mode layouts).
- Primary CTA: **Extract panels**.

### 2.2 Limits (enforced client- and server-side)

| Limit | Value | Why |
|---|---|---|
| Max upload per job | **15 MiB** (15,728,640 bytes) | Keeps ingress, disk and processing within free tier; prevents multi-chapter dumps. |
| PDF count | 1 | One chapter per job. |
| PDF pages | **40** | A long chapter fits (sample chapter: 33 pages); multi-chapter files do not. |
| Image count | **10** | Matches requested ordered-image workflow. |
| Image formats | `.jpg .jpeg .png .webp` | OpenCV/Pillow decodable. |
| Per-image pixels | 36 MP | Stop decompression bombs. |
| Total image pixels | 120 MP | 10 × ~12 MP slices allowed; compute guard. |
| PDF total planned pixels | 500 MP | 40 pages × ~12.5 MP average; compute guard. |
| Per-page decode cap | 64 MP | Huge native rasters are rendered at a capped width instead of exhausting RAM (normal 800×15000 pages are untouched). |
| Request body cap | 16 MiB (API middleware) + `server.maxUploadSize=20` | Reject oversized multipart before parsing. |
| Queue | 1 active + **6 waiting** | Bounded memory/disk/latency. |
| Per-client active jobs | 1 | Stops one visitor filling the queue; client id kept in localStorage. |
| Job lifetime | 45 min idle / 3 h hard max; max 12 completed jobs retained | Bounded disk usage; auto-delete. |

If a PDF exceeds limits, the server returns a specific message (e.g. “54 pages — Cutline accepts
up to 40 pages and 15 MB”). If the queue is full, upload returns `503` with `code: "busy"` and an
ETA; the browser keeps the selected files in memory and offers **Try again** (no re-picking).

### 2.3 Upload → queue → progress screen

- Upload progress (XHR `upload.onprogress`) → then job status polled every ~500 ms.
- Server reports: state (`queued` / `processing` / `completed` / `failed` / `cancelled`),
  integer-ish percent, phase (`queued`, `extracting`, `finalizing`), pages done/total, queue
  position, ETA seconds, elapsed.
- Client smoothly interpolates the % between server updates (never goes backwards, caps at 99
  until completed). ETA rendered as “~1m 24s left”, switchable to a clock time in tooltips.
- **Queue:** `#2 in queue · starts in ~1m 50s`; ETA for queued jobs = active job remaining +
  jobs ahead × rolling average job time. If queue full → dedicated **Server busy** panel with
  ETA and Try again.
- **Cancel:** cancels a queued job immediately or flags a running job; worker checks the flag
  between pages and cleans up.

### 2.4 Review studio

- Fluid vertical scroll feed of extracted panels, in reading order, served as optimised,
  lazy-loaded JPEG previews from `/api/.../preview` (not base64 over Streamlit state).
- Sticky top bar: brand, file name, counts, **New upload**, **Download ZIP** (primary).
- Left summary rail (desktop): kept/deleted filters, stats (panels, pages, text/filler dropped,
  merged scenes), short tips, expiry note. Mobile: compact stats + filters above feed.
- Each panel card: index, source page / merged / edited badges, dimensions, **Crop**, **Delete**
  one-click (optimistic collapse) → **Undo** snackbar (6 s); full deleted bin filter with
  restore. Clicking the image opens the crop editor.
- **Crop editor modal:** drag-to-move crop rectangle, 8 resize handles (Pointer Events,
  mouse + touch), numeric X/Y/W/H % inputs, rotate left/right (crop transform preserved),
  reset crop, apply. Crop is non-destructive and stored normalized; server regenerates preview
  and exports from the lossless original. Focus moves into dialog, Tab trapped, Escape closes,
  focus restored to opener.
- **Download ZIP:** server builds/caches `cutline_<name>_panels.zip` per job revision containing
  full-quality JPEG q95 files (lossless PNG originals re-encoded only once) + updated
  `manifest.json`. Disabled when zero kept panels; byte progress shown while packing/downloading.
- Deep-link: job id + token written to `?job=…&token=…` via `history.replaceState`; refresh
  resumes the job (or shows “session expired” if gone). “New upload” clears params.

### 2.5 Quality guarantees vs. current CLI

- Same classical algorithms and parameters as defaults (`mode=auto`, strip/page rules, merge on,
  drop text/filler, q95).
- Refactor `pipeline.py` into a reusable page-sequence runner; CLI behavior and output file
  naming stay identical (regression test against `extract_pdf`).
- Web jobs store each extracted panel as lossless PNG (`original/page_XXX_panel_YYY.png`);
  previews are separate JPEGs. Export applies rotation/crop to PNG pixels and encodes JPEG q95
  exactly once — no generation loss from editing.
- Cross-image merging reuses the strip continuation logic: ordered images are treated as
  consecutive slices (pages) of one manhwa strip.

---

## 3. Architecture

```
Browser (Streamlit page = one CCv2 component, shadow DOM)
  ├─ Landing / upload / queue-progress / review / crop modal (vanilla ES module in Shadow DOM)
  ├─ XHR POST /api/jobs (multipart, ordered files, options) ──► upload progress + job token
  ├─ poll GET /api/jobs/{id}?token=… (status, %, ETA, queue, panels on completion)
  ├─ <img src="/api/jobs/{id}/panels/{pid}/preview?token=…&r=rev">  (lazy loaded)
  ├─ PATCH /api/jobs/{id}/panels/{pid} (crop/rotation/deleted) + restore-all + cancel
  └─ GET/POST /api/jobs/{id}/export.zip (packed on demand, cached per revision)

streamlit_app.py (entrypoint): app = st.App(ui_app.py, routes=[...], middleware=[...], lifespan)
  └─ /api/*  Starlette routes (cutline/routes.py)
       ├─ validation + staging (cutline/validation.py)
       ├─ media: previews, crop/rotate, JPEG q95, ZIP, manifest (cutline/media.py)
       └─ JobManager singleton (cutline/jobs.py)
             ├─ FIFO queue (max 6 waiting), 1 daemon worker thread, cv2 threads capped
             ├─ ETA estimator (pixel-work units + rolling throughput)
             ├─ TTL janitor + startup orphan cleanup
             └─ calls manhwa_extractor.pipeline.extract_sequence(...)

ui_app.py: minimal Streamlit script → st.set_page_config, full-viewport CSS, mounts CCv2
cutline/assets/{app.html, app.css, app.js, fonts/*} read once and registered with
st.components.v2.component("cutline_app", ...)
```

### 3.1 API surface

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | `{status, active, queued, queue_capacity, active_eta_seconds, drain_eta_seconds}` |
| GET | `/api/assets/fonts/{name}` | Self-hosted woff2 fonts (cached, whitelisted names). |
| POST | `/api/jobs` | Multipart upload (`files`, options fields, `client_id`). 201 job snapshot; 422 validation; 409 `client_busy`; 413 `too_large`; 411 `length_required`; 503 `busy` + `{eta_seconds, retryable:true}`. |
| GET | `/api/jobs/{id}` | Status/progress/ETA/queue/panels snapshot (capability token; 401 `unauthorized`, 404 `expired`). |
| POST | `/api/jobs/{id}/cancel` | Cancel queued or flag running job. |
| GET | `/api/jobs/{id}/panels/{pid}/preview` | Versioned JPEG preview (`r=rev`). |
| PATCH | `/api/jobs/{id}/panels/{pid}` | Update `{crop?, rotation?, deleted?}`; bumps panel/job revision; regenerates preview. |
| POST | `/api/jobs/{id}/panels/restore-all` | Restore all deleted panels (deleted bin empty state). |
| GET | `/api/jobs/{id}/export.zip` | Build/cache/stream ZIP at current revision (`download_name`). |

All job endpoints require `token` (query or `X-Job-Token`); comparison is constant-time.
Responses send `Cache-Control: no-store` (JSON/zip) or private cache for versioned images;
`Referrer-Policy: no-referrer`, `X-Content-Type-Options: nosniff`.

### 3.2 Job/ETA model

- Work unit = **megapixel** of planned page pixels (native dims or rendered estimate).
- Validation/inspection pre-computes per-page work and weights; progress phases: validation →
  extracting (2%→93%) → finalizing previews (93%→100%).
- Worker callbacks: page start (~15% of page weight), page done (100%), finalize previews.
- Speed estimate (`seconds per MP`) starts from a conservative prior, then blends with the
  manager-wide rolling EMA of completed jobs and the active job’s own measured rate once ≥ 8 MP
  is done. Queued ETA = active remaining + (jobs ahead + own full duration) using that speed.
- Client shows a smooth monotonic % and ETA; rounded to seconds; never displays a negative or
  absurd value; ETA label shows “estimating…” for the first moments of a job if needed.

### 3.3 Memory/disk safety

- One worker thread; `cv2.setNumThreads(min(4, max(1, cpu_count)))` but effectively 1 job;
  pipeline is page-at-a-time (existing design). `gc.collect()` + glibc `malloc_trim(0)` after
  each job on Linux.
- Uploads are validated and written to `CUTLINE_DATA_DIR` (default OS temp dir
  `cutline_jobs/`), never into the repo/static folder. Paths from uploads are never reused.
- Per-page pixel cap (64 MP); decompression-bomb guards; body size middleware.
- Completed panels kept as PNG + small previews + cached zip (one revision). Old preview/zip
  versions deleted on edits. Janitor cleans TTL/idle/count and orphan dirs on startup.
- No secrets required; no third-party calls at runtime.

### 3.4 Design direction (skills loaded)

- Skills used: `developing-with-streamlit` (bundled Streamlit 1.66 docs), `frontend-design`,
  `web-design-guidelines`, and **`ui-ux-pro-max`** downloaded from
  `nextlevelbuilder/ui-ux-pro-max-skill` on 2026-12-19 (installed under
  `.agents/skills/ui-ux-pro-max/` and globally).
- Design-system search persisted at `design-system/cutline-studio/MASTER.md` (“Cutline Studio”,
  photography/studio category, dials variance 7 / motion 5 / density 6). Its black/white palette
  and Space Grotesk pairing are replaced deliberately (Space Grotesk is an explicit
  frontend-design anti-pattern for this brief):
  - **Concept:** “Editorial print studio meets an industrial cutting table.” Warm paper, heavy
    ink rules, registration marks, halftone texture, one vermilion cutter accent.
  - **Palette tokens:** ink `#12110F`, paper `#F3EDE1`, paper-2 `#E8DFD0`, card `#FBF8F2`,
    muted `#655E53`, accent `#FF4D1A`, accent-ink `#16130F`, ok `#1B7A4B`, danger `#C92A1D`,
    focus ring ink-on-paper double ring. Dark ink surfaces only for processing stage/demo art.
  - **Typography:** display **Anton** (condensed poster grotesque); editorial accent **Instrument
    Serif Italic**; UI/body **DM Sans**; data/labels **JetBrains Mono**. Self-hosted woff2,
    `font-display: swap` (no runtime Google Fonts dependency).
  - **Motion:** one orchestrated hero entrance, subtle marquee/cutter progress animation,
    card collapse on delete, toast slide; transform/opacity only; honors
    `prefers-reduced-motion`.
  - **Icons:** hand-authored inline Lucide-style SVG, 1.75 stroke, never emoji.
  - **Accessibility:** contrast ≥ 4.5:1 for text, visible focus rings, 44 px targets, dialog
    focus trap/restore, `aria-live` progress/toasts, semantic buttons/labels, keyboard-operable
    reorder, no horizontal scroll at 375 px.
- Flow-specific UX guidance applied from ui-ux-pro-max searches: undo window over confirm for
  reversible delete; modal focus management; lazy-load below-fold images; cancellable
  transitions; persistent sticky header with `scroll-padding`.

---

## 4. Milestones / what was done / what’s next

### M0 — Audit + plan ✅ (done 2026-12-19)

- Read all extractor source files + README; verified local env (`streamlit 1.66.1`,
  `pymupdf 2.0`, no OpenCV → installed `opencv-python-headless 4.14.0.94`).
- Fetched Community Cloud limits, static-file serving, CCv2 + `st.App` docs and Streamlit
  bundled skill; downloaded/installed `ui-ux-pro-max`; generated design system; ran targeted UX
  searches (modal focus, undo, lazy load, progress/queue).
- Decided architecture, limits, quality strategy, and UX above.

### M1 — Core refactor + tests ✅ (done 2026-12-19)

- Dual-import shim so package works both as `manhwa_extractor` and from repo root.
- `pdf_source.py`: `plan_pdf_pages`, `max_page_pixels` adaptive render/native cap (0.98 margin
  so rendered bitmaps stay under the ceiling), original CLI behaviour unchanged at cap 0.
- `pipeline.py`: `extract_sequence` (progress events with `done/total/page/pages/event/pages_done`,
  cancel check, PNG masters under `original/`, logical `.jpg` names in manifest, `quiet` +
  optional manifest), `ExtractionCancelled`; `extract_pdf` delegates to it.
- `tests/fixtures.py`: deterministic synthetic strip / 2-page merge / classic 2×2 / two-panel
  LTR-RTL / filler+text fixtures written as native-image PDFs. No real manga needed.
- Tests: `test_core.py`, `test_validation.py`, `test_web_jobs.py`, `test_api.py`.

### M2 — Web backend ✅ (done 2026-12-19, 22 tests passing)

- `cutline/config.py` (limits/ETA constants), `errors.py` (API envelopes), `validation.py`
  (authoritative upload validation + staging; PDF encryption/page/pixel checks, image
  pixel/count checks, total 15 MiB stream budget), `media.py` (normalized crop validation,
  rotation transform, lossless PNG master → preview/JPEG q95, STORED ZIP + manifest),
  `jobs.py` (single-worker FIFO, queue 6, per-client limit, ETA/percent/snapshot model,
  patch/restore/export/cancel/auth/eviction/TTL janitor, startup orphan cleanup),
  `routes.py` (Starlette routes + `ApiGuardMiddleware` content-length cap, security headers,
  error handler).
- Verified test coverage: CLI strip/merge/classic/LTR-RTL regression, PNG masters + progress
  monotonic + cancellation, pixel cap; validation (mixed files, fake files, encrypted PDF,
  >40 pages, >10 images, pixel/size caps, display-name sanitising); ordered-image merge;
  queue capacity/client busy/queue-position/cancel; crop+rotate+delete+restore+export ZIP
  contents & dimensions; TTL eviction; API upload→poll→edit→preview→ZIP with error envelopes.
- Measured local speed: synthetic strip 3 MP ≈ 1.24 s (~0.41 s/MP) — matches `SPEED_PRIOR`
  of 0.42 s/MP; manager then adapts via own-job blend + EMA.

### M3 — ASGI + Streamlit shell ✅ (done 2026-12-19)

- `streamlit_app.py`: `st.App(ui_app.py, routes=build_routes(get_manager), middleware=build_middleware(), lifespan=…, exception_handlers={ApiError: api_exception_handler})`; lifespan starts the job manager and calls `shutdown()`.
- `ui_app.py`: `st.set_page_config` (page title, `✂` tab icon, wide, sidebar collapsed); document-scope `<style>` with the five self-hosted `@font-face` rules (Chromium ignores `@font-face` inside a shadow root), full-viewport override CSS hiding Streamlit chrome, `color-scheme: light`, and `st.components.v2.component("cutline_app", html, css, js)` mounted at `height=100dvh`. Assets are read once at script run.
- `.streamlit/config.toml`: headless, `maxUploadSize=20`, `fileWatcherType="none"`, `gatherUsageStats=false`, `toolbarMode="minimal"`, paper/vermilion theme.
- Verified live under `streamlit run streamlit_app.py`: `/api/health` 200, fonts 200 and `document.fonts` all "loaded", no console errors, viewport filled with no Streamlit chrome.

### M4 — Frontend (Cutline UI) ✅ (done 2026-12-19)

- `cutline/assets/app.html` (root skeleton, skip link, file input, overlay/toasts/live region), `app.css` (~85 KB, all `cl-*` classes, responsive 1120/980/860/720/480, coarse-pointer 44 px crop handles, reduced motion), `app.js` (~126 KB, vanilla ES module, inline SVG icon set, no runtime libraries).
- Views/states: landing (hero, animated demo art, studio dropzone + queue + settings + steps + limits + footer), processing/queued/busy/cancelled/failed/expired (plain cards), review studio (sticky bar, summary/filter rail, lazy vertical feed, badges, delete/undo toast, deleted bin, restore-all empty state, crop modal with drag/resize/nudge/rotate/numeric %, reset/restore original, focus trap/restore), resume via `?job&token` + `history.replaceState`, expiry notice.
- Self-hosted woff2 fonts in `cutline/assets/fonts/` (Anton 400, DM Sans variable + italic, Instrument Serif italic, JetBrains Mono variable) served by `/api/assets/fonts/{name}`.

### M5 — Integration, visual QA, docs, deploy ✅ (locally done 2026-12-19; Cloud deploy pending)

- Browser E2E (`tests/e2e/`, Playwright + Chromium) against the real Streamlit server; screenshots at 1440/1024/768/375 reviewed and iterated (mobile studio order dropzone → alert → queue/CTA → notes, 375 file-row fit, hero fonts, contrast, busy/queued/cancel pages).
- 30-page chapter performance + RSS + ETA accuracy measured (see §7.3).
- `requirements.txt` pinned for Cloud, README deployment section, `.gitignore`; web-interface guideline audit applied (focus-visible replacement, `overscroll-behavior: contain` on modal, `touch-action: manipulation`, `color-scheme: light`, input `name`s, `autocomplete=off`, `Intl` formatting, no `transition: all`, no `...`).
- E2E scripts + deterministic fixture generator preserved in `tests/e2e/` (dev-only; not in requirements).

---

## 5. Decisions log (append-only)

| # | Date | Decision | Why |
|---|---|---|---|
| D1 | 2026-12-19 | Custom CCv2 component + `st.App` `/api` routes instead of native widgets | Native reruns + state payloads cannot deliver smooth scroll/edit/delete or efficient image/ZIP transfer. |
| D2 | 2026-12-19 | Single worker, queue 6, per-client 1 active | 2 cores / 2.7 GB shared; queueing is fairer than concurrent OOM risk. |
| D3 | 2026-12-19 | 15 MiB total, 40 PDF pages, 10 images, pixel caps | Matches request (10–15 MB, ≤10 images) and blocks multi-chapter/compute abuse. |
| D4 | 2026-12-19 | PNG lossless originals + JPEG q95 single encode at export | Keeps current output quality; edits must not cause generational JPEG loss. |
| D5 | 2026-12-19 | Ephemeral temp-dir job storage + TTL + token URLs | No DB/Redis on Free; no permanent hosting of user manga; privacy + disk bound. |
| D6 | 2026-12-19 | Self-hosted fonts + no external JS libraries | No runtime third-party dependency, faster and more reliable on Cloud. |
| D7 | 2026-12-19 | Paper/ink/vermilion editorial design, Anton + DM Sans + Instrument Serif + JetBrains Mono | Distinctive, fits print/cutting studio; avoids generic AI purple/Space Grotesk look. |
| D8 | 2026-12-19 | Keep core files at repo root; web layer in `cutline/` with import shim | Avoid breaking existing `python -m manhwa_extractor` usage while letting Streamlit Cloud run from repo root. |
| D9 | 2026-12-19 | ETA in seconds/MP: prior `0.42`, own-job blend once ≥ 6 MP done (weight up to 0.65 by 52 MP), manager EMA α 0.30 on completion; finalize = `0.7 + 0.03 × expected_panels` (1.4/page, capped 40) + 0.8 s slack for queued jobs; `CUTLINE_SPEED_PRIOR` env can override | Local 30-page chapter measured 0.45 s/MP with 7.4 % mean ETA error; queue/busy ETAs use the same model. |
| D10 | 2026-12-19 | `@font-face` declared only in document scope (`ui_app.py` `st.html`), shadow CSS only names families | Chromium ignores `@font-face` inside shadow roots but shadow trees can use document-registered families. |
| D11 | 2026-12-19 | `media.crop_bounds(w, h, crop)` is the single source of truth for the pixel box; `_render_bgr` and `output_dims` both call it | Fixes an off-by-one rounding mismatch so panel/manifest dimensions always equal exported JPEG dimensions. |
| D12 | 2026-12-19 | PDF page-count / validity is checked server-side at submit; the 422 text appears as a landing banner and the files stay queued (dismiss/clear to fix); queue row says “pages checked when you start” | Accurate PDF page counts need parsing; avoids trusting client checks or losing the queued file. |
| D13 | 2026-12-19 | Manual E2E scripts and fixture generator live in `tests/e2e/` (Playwright dev-only, not in `requirements.txt`) | Keeps the browser QA reproducible without bloating Cloud dependencies. |

---

## 6. Open questions / risks

- [ ] **Cloud verification of `st.App` + CCv2** — verified locally on Streamlit 1.66.1 (`streamlit run streamlit_app.py` serves `/api/*` and the component fine), but not yet on the real Community Cloud host. Official 1.66 feature. If Cloud proxies/ignores custom routes, fallback is serving `/api/*` via an in-app mechanism or Streamlit-managed polling; check `/api/health` first after deploy.
- [x] **Local speed/memory** — 30 pages × 800×3000 (72 MP, 5.88 MiB PDF): 32.3 s processing (**0.45 s/MP**), wall 35.4 s incl. upload, initial ETA 33 s, mean ETA error after 3 s **7.4 %**, peak RSS **618 MB** (baseline 450 MB, Δ ≈ 168 MB) — comfortably inside 2.7 GB even with queue/artifacts.
- [ ] **Cloud CPU speed vs ETA prior** — local desktop measured 0.45 s/MP; the prior is 0.42. Shared Cloud CPUs may be ~1–2× slower on the first cold-start job until the own-job blend (≥ 6 MP done) and manager EMA adapt. After deploy, run the 30-page `perf_chapter.py` against the Cloud URL (set `CUTLINE_URL`) or watch a real job, and optionally set `CUTLINE_SPEED_PRIOR` / edit the constant.
- [x] **CCv2 fills viewport without Streamlit chrome** — verified locally at 1440/1024/768/375 (no overflow, skip-link focus goes to `stMain` then component).
- [x] **Hibernation/restart invalidates jobs gracefully** — expired/invalid `?job&token` shows the notice card (“That session expired or no longer exists…”) and strips the query string; a running job that disappears while polling hits the same handler.
- [x] **375 px touch crop handles / modal** — coarse-pointer emulation: handles 44×44 px, modal 363×800 inside 375×812, canvas fit 241×260, no horizontal overflow on landing/processing/review at 375/768/1024.
- [ ] **Real-device touch check** (optional) — emulation only so far; verify drag/resize feel on an actual phone.

---

## 7. QA evidence (2026-12-19, local Windows / Python 3.14)

### 7.1 Automated tests

- `python -m pytest tests/ -q` → **22 passed** (core CLI regression, PNG masters/progress/cancel/pixel cap, validation, ordered-image merge, queue/busy/cancel/ETA, crop/rotate/delete/restore/export ZIP + manifest dims, TTL eviction, API envelopes).
- `node --check cutline/assets/app.js` → clean.

### 7.2 Browser E2E (Playwright + Chromium, real server)

Both repo copies in `tests/e2e/` were re-run against a freshly generated fixture folder (`make_fixtures.py`) after the final CSS/JS/UI audit tweaks: **E2E FLOW: ALL CHECKS PASSED**, **E2E STATES: ALL CHECKS PASSED** (the only console messages are the expected 422/503 network responses the scripts deliberately trigger).

`tests/e2e/e2e_flow.py` — **ALL CHECKS PASSED** (1440×900):
- client validation: unsupported `.txt`, mixed PDF+image, two PDFs rejected inline; image natural-sort; move up/down buttons; settings toggle.
- upload XHR progress 0 % → interpolated → processing ETA (“~2s left”) → review in 1.7 s for 2 image slices → 3 panels (800×862, 800×1812 merged, 800×912), all lazy images loaded.
- delete → toast “Panel 02 moved to trash. Undo” → undo restores; deleted bin delete/restore → empty state.
- crop modal: initial focus `#cl-crop-box`, numeric X/Y/W/H, drag move (+30,+20), SE resize, arrow / Shift-arrow nudge, rotate right 90 with transformed crop, apply → preview `r=` bumped, edited badge, persisted on reopen, restore original resets, Escape closes, 22 Tabs trapped, focus restored to opener.
- ZIP `cutline_2_images.zip`: 3 JPEGs + `manifest.json`; manifest dims == JPEG dims (680×820 for cropped panel 3).
- reload/resume from `?job&token`: kept 3, edited badge, panel 3 crop 85×90 %; delete-all → export disabled (“Nothing to export”) → restore-all; new upload clears URL.
- PDF strip fixture (3 panels, 1 dropped text, 1 dropped filler); expired `?job=…&token=…` shows notice and cleans URL. Zero page errors / console warnings (apart from expected network logs).

`tests/e2e/e2e_states.py` — **exit 0**:
- server-side 422 banners for 41-page PDF (“This PDF has 41 pages. Cutline accepts one chapter up to 40 pages and 15 MB…”), corrupt PDF, fake JPG; banner focused; files stay queued; dismiss/clear.
- skip link: skip-to-content hidden, `stMain` focus target works, first component Tab lands on dropzone; a11y audit: 0 unlabeled buttons, 0 images without alt, 0 unlabeled inputs, single `h1`.
- real queue: client A heavy PDF active, client B queued → phase “IN QUEUE — POSITION 1 OF 1”, “Starts in ~3s”, “Finishes in ~5s · 1 waiting · 1 at the cutter”, steps show #1 in line; `/api/health` `{active: true, queued: 1, queue_capacity: 6}`.
- real 503: heavy active + 6 API filler jobs + 7th submit → `503 busy` with `eta_seconds`; browser submit shows busy view (“Queue at capacity / Server busy… All 6 waiting spots… about 21s — about 5:26 PM”), kept-file chip, back keeps queued file, clear-files, queue drained in 9 s.
- cancel during extraction (after phase “Extracting…”) → terminal “Job cancelled / Stopped cleanly. Nothing kept.” → new-upload works; page stays error-free.
- responsive overflow checks at 1024/768/375 for landing/processing/review: `rootSW == rootCW == docSW == winW`; crop modal bounds/canvas fit; coarse pointer 375 → `--hs: 44px`, handle hit 44 px; reduced motion → scan art hidden, reveal copy visible, animations collapsed. Page errors: none.

### 7.3 Performance / memory (local, 30-page chapter)

Fixture: `chapter_long.pdf`, 30 pages × 800×3000 (72 MP), 5.88 MiB. Submitted via API, sampled every 0.35 s:

| Metric | Value |
|---|---|
| Initial ETA at submit | 33 s |
| Actual processing time | 32.3 s (wall 35.4 s including 2.9 s upload/queue) |
| Speed | **0.449 s/MP** |
| ETA mean relative abs error after 3 s | **7.4 %** |
| Peak server RSS | 617.8 MB (baseline 449.7 MB, Δ ≈ 168 MB) |
| Output | 21 panels (synthetic pages are continuous, so 19 stitched scenes) |
| Progress monotonic | yes |

Small synthetic strip (3 MP) ≈ 1.24 s ≈ 0.41 s/MP. Queue drain in the busy test (6 × 2-image fillers + active) took 9 s.

### 7.4 Audit (web-interface guidelines + ui-ux-pro-max)

Applied during final pass: focus-visible ring everywhere with `:focus-within` replacement on crop number fields; `overscroll-behavior: contain` on modal backdrop/scroll root; `touch-action: manipulation` on controls; `color-scheme: light`; crop inputs labelled + `name` + `autocomplete="off"` + `spellcheck="false"` + `inputmode="decimal"`; descriptive `alt` on panel/crop images, `alt=""` on thumbnails; decorative SVGs `aria-hidden`; `role=alert/status` and `aria-live` for toasts, feed counts, saved chip, banners; `Intl.NumberFormat/Collator/DateTimeFormat`; `prefers-reduced-motion` in CSS and JS scroll/scrollIntoView; `transition` lists properties only; no `...` in visible copy (ellipsis character/typographic quotes used); lazy + async decode images with explicit width/height; `min-width: 0` truncation in flex rows; skip link + single `h1` per view; 44 px touch targets on coarse pointers.

Known acceptable trade-offs: `page_icon="✂"` is a browser-tab favicon (not an in-UI emoji); `#cl-app :focus { outline: none }` is always paired with a `:focus-visible` ring; `scrollIntoView({behavior:'smooth'})` is gated on `prefers-reduced-motion`.

---

## 8. Deploy checklist (Streamlit Community Cloud Free)

1. Push the repo root (the folder containing `streamlit_app.py`, `requirements.txt`, `.streamlit/config.toml`, `cutline/`, and the core `*.py` modules) to GitHub. `tests/`, `.agents/`, `design-system/` are harmless; `.gitignore` excludes caches/QA outputs.
2. On share.streamlit.io: **Create app → Deploy from GitHub** → repo/branch → Main file path `streamlit_app.py` → Python 3.11+ (3.12/3.13 fine) → Deploy. No secrets, no `packages.txt`.
3. Smoke-check on Cloud: open `/api/health` (expect JSON `status: ok`, `queue_capacity: 6`), load the landing page (fonts render as Anton/DM Sans/Instrument Serif/JetBrains Mono, no Streamlit chrome), upload a small image set → progress → review → crop → ZIP; then one 30–40 page PDF to observe ETA on Cloud CPU.
4. If Cloud CPU is slower than the 0.42 s/MP prior, set `CUTLINE_SPEED_PRIOR` in the app’s Secrets/env (or edit `cutline/config.py`) using the measured s/MP — ETA self-corrects via own-job blend + EMA regardless.
5. Note: free apps hibernate after 12 h idle; in-flight jobs die on restart and the UI shows the expired-session notice with upload-again recovery.

Local equivalent for step 3:

```powershell
$env:CUTLINE_DATA_DIR = "$env:TEMP\cutline_qa_jobs"   # optional
python -m streamlit run streamlit_app.py
python tests/e2e/make_fixtures.py
python tests/e2e/e2e_flow.py
python tests/e2e/e2e_states.py
```

---

## 9. File map (web layer)

| Path | Role |
|---|---|
| `streamlit_app.py` | Cloud entrypoint: `st.App` + `/api` routes, middleware, lifespan. |
| `ui_app.py` | Streamlit page: `@font-face`s, chrome-hiding CSS, CCv2 mount. |
| `.streamlit/config.toml` | Server/theme/browser config. |
| `cutline/config.py` | Limits, TTL, queue, ETA/finalize constants, font whitelist, `public_config()`. |
| `cutline/errors.py` | `ApiError` envelopes (422/401/404/409/411/413/503). |
| `cutline/validation.py` | Authoritative upload validation + staging + options. |
| `cutline/media.py` | `crop_bounds`, rotation, preview variants, PNG masters, q95 export, manifest, ZIP. |
| `cutline/jobs.py` | `JobManager`: FIFO queue/worker, ETA, patch/restore/export/cancel/auth/TTL, janitor. |
| `cutline/routes.py` | Starlette routes, `ApiGuardMiddleware`, security headers, error handler. |
| `cutline/assets/app.html|app.css|app.js|fonts/*` | The Cutline UI (self-contained, shadow DOM). |
| `tests/e2e/` | Manual Playwright QA scripts + fixture generator (dev-only). |
| `requirements.txt`, `README.md`, `.gitignore` | Deployment + docs. |
