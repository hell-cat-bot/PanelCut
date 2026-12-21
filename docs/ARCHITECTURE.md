# Architecture and system design

This document explains how PanelCut works end to end: the processes involved, how a request moves
through the system, how jobs are queued and processed, how data is stored, and why the design looks
the way it does.

## 1. Design goals and constraints

PanelCut runs for free on Streamlit Community Cloud. That environment is a single Linux container
with roughly 2 CPU cores burstable, 2.7 GB RAM maximum, 50 GB ephemeral disk, and no managed queue
or database. Apps hibernate after 12 hours without traffic and lose all runtime files on restart.

The design follows directly from those constraints:

1. **Single process, single extraction worker.** One daemon thread processes one job at a time, so
   memory never multiplies across concurrent extractions. Up to six more jobs wait in a FIFO queue.
2. **Page-at-a-time streaming.** The extractor holds one page bitmap in memory at a time (plus at
   most a small pending buffer for cross-page stitching). Native PDF page images are decoded at
   their original resolution instead of being re-rendered and upscaled.
3. **No native Streamlit widgets for the interactive workflow.** Streamlit's rerun model is slow
   for live progress, scrolling image feeds, crop editing, and downloads. The UI is one Streamlit
   Custom Component v2 (CCv2) written in vanilla JS inside a shadow root, talking to custom
   `/api/*` Starlette routes mounted beside Streamlit with `st.App`.
4. **Lossless masters, single JPEG encode.** Extracted panels are written as PNG masters. Previews
   and final exports are rendered from those masters. Edits (crop, rotate, duplicate, delete) never
   re-encode the master, so exporting after edits encodes JPEG quality 95 exactly once.
5. **Ephemeral, capability-based storage.** Job data lives in the OS temp directory. A job ID plus
   a random 256-bit token in the URL acts as an unguessable capability. Files are deleted by TTL and
   on startup after a restart. There is no database and no account system.
6. **Zero external runtime dependencies beyond optional feedback.** Fonts, CSS, JS, favicon, and
   images are self-hosted. The only outbound call is the feedback webhook when a user explicitly
   submits a note.

## 2. High-level system diagram

```mermaid
flowchart LR
    subgraph Browser["Browser"]
        ST["Streamlit page shell"]
        CC["CCv2 component #cl-app (shadow DOM)<br/>landing, progress, review, crop, feedback"]
        IMG["Lazy <img> preview requests"]
        ST --> CC
        CC --> IMG
    end

    subgraph Server["Streamlit server process (single container)"]
        APP["st.App ASGI app<br/>streamlit_app.py"]
        MW["ApiGuardMiddleware<br/>body cap + security headers"]
        API["/api/* Starlette routes<br/>panelcut/routes.py"]
        UIA["ui_app.py<br/>Streamlit script run"]
        VAL["validation.py<br/>stage_upload + limits"]
        JM["JobManager (singleton)<br/>queue + ETA + snapshots + janitor"]
        WK["Worker thread<br/>extract_sequence + previews"]
        MED["media.py<br/>PNG master, preview, crop, ZIP"]
        FB["feedback.py<br/>JSON webhook forwarder"]
        FILES["Temp disk<br/><tmp>/panelcut_jobs"]
        APP --> MW --> API
        APP --> UIA
        API --> VAL
        API --> JM
        API --> MED
        API --> FB
        JM --> WK
        WK --> MED
        WK --> FILES
        JM --> FILES
        MED --> FILES
    end

    WS["Streamlit websocket<br/>renders ui_app.py"]
    FORM["Feedback webhook<br/>(FormSubmit by default)"]

    ST <-->|"websocket"| WS
    CC -->|"XHR POST upload, fetch poll, PATCH, GET ZIP"| MW
    IMG -->|"GET preview JPEG"| MW
    FB -->|"HTTPS POST (only on user submit)"| FORM
```

### 2.1 Processes and threads

| Unit | Where | Role |
|---|---|---|
| Streamlit server / ASGI app | Main process, event loop | Serves Streamlit UI assets, websocket, static files, and the custom `/api/*` routes declared in `streamlit_app.py`. |
| Streamlit script run (`ui_app.py`) | Per browser session, in-process | Reads the component assets once and mounts the CCv2 component with public config data. Runs on every reconnect/rerun. |
| API handler work | AnyIO worker thread pool via `run_in_threadpool` | Blocking validation, job manager calls, preview rendering, and ZIP building are kept off the event loop. |
| `panelcut-worker` thread | Dataclass-managed daemon thread inside `JobManager` | Pops one job at a time from the FIFO queue, runs `extract_sequence`, builds previews, updates progress and ETA. |
| `panelcut-janitor` thread | Daemon thread inside `JobManager` | Wakes every 30 seconds (`JANITOR_INTERVAL_SECONDS`) and deletes jobs older than the idle TTL or max TTL. |
| OpenCV worker pool | Inside worker thread | `cv2.setNumThreads(2)` per job to stay friendly to the shared CPU quota. |

`JobManager` is a process-wide singleton created lazily by `get_manager()` in `panelcut/jobs.py`.
`streamlit_app.py` creates it in the ASGI lifespan startup and calls `shutdown()` on exit.

### 2.2 Entrypoint wiring

`streamlit_app.py` is the only deployment entrypoint:

```python
@asynccontextmanager
async def lifespan(_app):
    manager = get_manager()
    try:
        yield {"manager": manager}
    finally:
        manager.shutdown()


app = st.App(
    APP_DIR / "ui_app.py",
    routes=build_routes(get_manager),
    middleware=build_middleware(),
    lifespan=lifespan,
    exception_handlers={ApiError: api_exception_handler},
)
```

What this gives you:

- Streamlit's own server, websocket, and component hosting for `ui_app.py`.
- Custom routes from `build_routes()` registered on the same ASGI app under `/api/...`.
- Middleware applied to all requests; `ApiGuardMiddleware` only activates for `/api/*` paths.
- Lifespan hooks that start the manager's threads on boot and stop them on shutdown.
- Central handling of `ApiError` as JSON envelopes (route handlers also catch it locally so that
  partial responses stay consistent in tests).

## 3. Request flows

### 3.1 Upload to review (happy path)

```mermaid
sequenceDiagram
    autonumber
    participant U as User / CCv2
    participant R as Starlette /api routes
    participant V as validation.stage_upload
    participant M as JobManager
    participant W as Worker thread
    participant D as Temp disk

    U->>R: POST /api/jobs (multipart files + options + client_id)
    R->>R: ApiGuardMiddleware checks Content-Length <= 16 MiB
    R->>V: parse form (max 12 files, 24 fields)
    V->>V: validate names, counts, sizes, PDF pages, pixel budgets
    V->>D: write staged files to incoming/upload_xxx/input/
    V-->>R: StagedUpload (kind, plans, page_units, options)
    R->>M: submit_job(staged, client_id)
    M->>M: check per-client active limit and queue capacity
    M->>D: rename staging dir to jobs/<job_id>/
    M-->>R: Job(id, token)
    R-->>U: 201 snapshot + token (no panels yet)
    U->>U: history.replaceState(?job=...&token=...)
    loop every ~450-500 ms while queued/processing
        U->>R: GET /api/jobs/{id}?token=...
        R->>M: get_snapshot(include_panels=True)
        M-->>U: state, progress, phase, ETA, queue position
    end
    M->>W: worker pops job, state=processing
    W->>D: extract_sequence -> original/page_XXX_panel_YYY.png
    W->>W: build previews p{id}_r{rev}.jpg
    W->>M: state=completed, panels list, stats
    U->>R: GET /api/jobs/{id}?token=...
    R-->>U: completed snapshot incl. panels[]
    U->>R: GET /api/jobs/{id}/panels/{pid}/preview?token=...&r=rev
    R-->>U: JPEG preview (lazy loaded per card)
```

Important details:

- `stage_upload` is the single authority for upload rules. The browser repeats most checks for
  fast feedback, but the server always re-checks.
- A job uses its own folder under `jobs/`. Uploaded filenames are sanitized for display only and
  never used as disk paths; stored inputs are named `chapter.pdf` or `001.jpg`, `002.png`, ...
- `client_id` comes from the browser's `localStorage` (or the `X-Client-Id` header) and limits each
  browser to one queued/processing job at a time.

### 3.2 Editing a panel

```mermaid
sequenceDiagram
    autonumber
    participant U as CCv2
    participant R as routes.patch_panel
    participant M as JobManager
    participant D as Temp disk

    U->>R: PATCH /api/jobs/{id}/panels/{pid} {crop, rotation, deleted}
    R->>M: patch_panel(...)
    M->>M: validate rotation (0/90/180/270), crop (x,y,w,h), deleted bool
    alt rotation changed and crop omitted
        M->>M: transform existing crop into new rotated frame
    end
    M->>M: update width/height via media.output_dims()
    alt geometry changed
        M->>M: panel.rev += 1, job.rev += 1
        M->>D: build new preview p{pid}_r{rev}.jpg outside lock
        M->>D: remove older preview revisions for this panel
    end
    M-->>U: {panel, rev, stats}
    U->>U: replace card DOM and swap preview URL to new r=
```

Edits affect only metadata (`crop`, `rotation`, `deleted`) and cached previews. The PNG master is
never modified. Deletion is a soft flag (`deleted=true`); restoring is another PATCH with
`deleted=false`. `restore-all` clears every deleted flag.

### 3.3 Export ZIP

```mermaid
sequenceDiagram
    autonumber
    participant U as CCv2
    participant R as routes.export_zip
    participant M as JobManager
    participant MED as media.build_zip
    participant D as Temp disk

    U->>R: GET /api/jobs/{id}/export.zip?token=...
    R->>M: ensure_zip(job_id, token)
    M->>M: require completed job with at least one kept panel
    M->>M: snapshot job.rev and panel list under lock
    alt cached ZIP for this rev exists
        M-->>R: export/panelcut_{job}_r{rev}.zip
    else build needed
        M->>MED: build_zip(job_dir, kept panels, manifest)
        MED->>D: render each kept panel from PNG master (rotate + crop + JPEG q95)
        MED->>D: write manifest.json, STORED zip, atomic os.replace
        M->>M: if job.rev unchanged, cache zip_rev and delete old zips
    end
    R-->>U: application/zip attachment panelcut_<name>.zip
    U->>U: download blob, then open feedback prompt after ~900 ms
```

ZIP files are cached per `job.rev`, so repeated downloads without edits are instant. Any edit
bumps `job.rev`, forcing a rebuild on the next download.

### 3.4 Feedback submission

```mermaid
sequenceDiagram
    autonumber
    participant U as CCv2 feedback modal
    participant R as routes.submit_feedback
    participant M as JobManager
    participant F as feedback.deliver
    participant H as Webhook (FormSubmit)

    U->>R: POST /api/jobs/{id}/feedback?token=... {category, message}
    R->>R: check feedback enabled (else 503)
    R->>M: prepare_feedback(job_id, token, payload)
    M->>M: auth, require completed job, validate category/text/length, 3-per-600s rate limit
    M-->>R: cleaned {category, message}
    R->>R: normalize Origin header (fallback: request.base_url)
    R->>F: deliver(note, origin=...)
    F->>H: POST JSON {category label, message, app, version, submitted_at, _subject, _template, _captcha}<br/>Headers include Origin + Referer <origin>/
    H-->>F: JSON success or error / HTML
    alt delivered
        F-->>R: ok
        R-->>U: {"ok": true}
    else failed
        F-->>R: FeedbackDeliveryError(message, kind, status, body, content_type)
        R->>R: log category + diagnostics (never the message text)
        R-->>U: 502 feedback_failed (detail only in dev mode)
    end
```

FormSubmit's AJAX endpoint rejects requests that do not carry a web origin, so the route forwards
the browser's bare `Origin` and a sanitized `Referer: <origin>/`. The browser's full URL (which may
contain `?job=...&token=...`) is never sent. The app stores nothing.

## 4. Module responsibilities

| Module | Responsibility | Key functions/classes |
|---|---|---|
| `streamlit_app.py` | ASGI entrypoint, route/middleware/lifespan wiring. | `lifespan`, `app` |
| `ui_app.py` | Streamlit page config, document-scope `@font-face`, CSS that removes Streamlit chrome, mounts CCv2 component with `public_config()`. | `_PANELCUT` component call |
| `panelcut/config.py` | All limits, TTLs, ETA constants, feedback settings, font whitelist, data dir resolution, `public_config()`, `dev_mode()`. | `_parse_speed_prior`, `get_data_dir`, `public_config` |
| `panelcut/errors.py` | Typed API errors and JSON envelope. | `ApiError`, `ValidationError`, `JobNotFound`, `BusyError`, `ClientBusyError`, `EmptyExportError`, `PanelNotFound` |
| `panelcut/validation.py` | Parse multipart options, stream uploads under a byte budget, verify PDF/image content, count PDF pages and planned pixels, stage files. | `stage_upload`, `plan_pdf_pages`, `options_from_form`, `sanitize_display_name` |
| `panelcut/media.py` | Crop/rotation geometry, render previews/exports from PNG masters, build ZIP + manifest. | `validate_crop`, `crop_bounds`, `output_dims`, `transform_crop_for_rotation`, `build_preview`, `build_full_preview`, `build_zip` |
| `panelcut/jobs.py` | Process-wide `JobManager`: job records, FIFO queue, worker loop, ETA estimates, edits, duplicates, restore, ZIP cache, feedback validation/rate limit, TTL janitor, orphan cleanup. | `JobManager`, `Job`, `PanelState`, `get_manager` |
| `panelcut/feedback.py` | Build anonymous payload and forward it; parse and classify delivery failures. | `deliver`, `build_payload`, `normalise_origin`, `FeedbackDeliveryError` |
| `panelcut/routes.py` | Starlette endpoints, auth token extraction, request body cap middleware, security headers, exception handler. | `build_routes`, `ApiGuardMiddleware`, `api_exception_handler` |
| `pipeline.py` | Page-sequence extraction loop, classification orchestration, cross-page stitching, progress/cancel callbacks, manifest building. | `Options`, `process_image`, `extract_sequence`, `extract_pdf` |
| `pdf_source.py` | Plan and load PDF pages: native embedded image extraction or PyMuPDF render with pixel cap. | `plan_pdf_pages`, `iter_pages`, `planned_render_dims` |
| `segment.py` | Strip segmentation and recursive XY-cut page segmentation. | `segment_strip`, `segment_page`, `content_mask`, `seam_profile`, `soft_split_box` |
| `classify.py` | Feature extraction and conservative keep/text/filler classification. | `extract_features`, `classify`, `Features` |
| `cli.py` | Command line interface for local/batch PDF extraction. | `main`, `build_parser` |
| `panelcut/assets/app.js` | Entire frontend: API client, views, progress interpolation, review feed, crop editor, feedback modal, accessibility. | default export `function(component)` |

## 5. Job model

### 5.1 Lifecycle

```mermaid
stateDiagram-v2
    [*] --> queued: POST /api/jobs accepted
    queued --> processing: worker pops job
    queued --> cancelled: POST /cancel (removed from queue)
    processing --> completed: extraction + previews done
    processing --> cancelled: cancel flag seen at page boundary or emit
    processing --> failed: unreadable PDF/image, memory error, unexpected error
    completed --> [*]: idle TTL / max TTL / eviction
    failed --> [*]: idle TTL / max TTL / eviction
    cancelled --> [*]: idle TTL / max TTL / eviction
```

Phases reported in snapshots:

| State | `phase` | `phase_label` example |
|---|---|---|
| queued | `queued` | `Waiting for the cutting table` |
| processing (extract) | `extracting` | `Extracting panels. Page 3 of 33` |
| processing (previews) | `finalizing` | `Rendering previews` |
| completed | `done` | `Ready to review` |
| cancelled | `cancelled` | `Cancelled` |
| failed | `failed` | `Extraction failed` |

### 5.2 `Job` record

Defined in `panelcut/jobs.py`:

| Field | Meaning |
|---|---|
| `id` | 16-hex-char random ID (`uuid4().hex[:16]`). |
| `token` | 32-byte URL-safe random capability token. Compared with `hmac.compare_digest`. |
| `client_id` | Browser-generated ID used for the one-active-job-per-client rule. |
| `name` | Sanitized display name of the uploaded file or `N images`. |
| `kind` | `pdf` or `images`. |
| `page_count`, `total_pixels`, `work_units` | Planned extraction size. `work_units` is planned megapixels. |
| `options`, `options_dict` | `Options` dataclass plus JSON-friendly copy stored in manifests. |
| `dir` | `jobs/<job_id>/` folder on temp disk. |
| `input_rels`, `file_names` | Stored input filenames and original display names. |
| `export_filename` | e.g. `panelcut_chapter_07_strip.zip` or `panelcut_2_images.zip`. |
| `plans` | Per-page plan rows: page, source (`native`/`rendered`/`image`), width, height, pixels. |
| `state`, `phase`, `cancel_requested` | Lifecycle and cancellation flags. |
| `error`, `error_code` | Terminal failure details shown to the user. |
| `started_at`, `extract_started_at`, `finalize_started_at`, `completed_at` | Timing for ETA and elapsed time. |
| `done_units`, `pages_done`, `current_page` | Progress counters in work units (megapixels). |
| `finalize_total`, `finalize_done` | Preview generation progress. |
| `panels`, `dropped`, `stats_static` | Result data from extraction. |
| `rev`, `zip_rev`, `zip_path` | Edit revision and cached ZIP revision/path. |
| `dir_exists` | Flag guarded under lock so cleanup never double-deletes or serves missing files. |
| `export_lock` | Per-job lock serializing ZIP builds. |

### 5.3 `PanelState` and the API panel dictionary

```python
@dataclass
class PanelState:
    id: int
    file: str                  # logical export filename, e.g. page_001_panel_001.jpg
    page: int
    panel: int
    bbox: list[int]            # [x0, y0, x1, y1] on the source page
    orig_width: int
    orig_height: int
    width: int                 # current output dims after crop/rotation
    height: int
    merged: bool = False
    segments: list[dict] = ... # page/panel/bbox for each stitched piece
    reason: str = "artwork"
    crop: dict[str, float] = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
    rotation: int = 0
    deleted: bool = False
    rev: int = 0               # panel preview revision
    master: str = ""           # PNG stem name (shared by duplicates)
    copy_base: str | None = None
    copy_no: int | None = None
```

`to_dict()` (serialized in snapshots) exposes:
`id, file, master, page, panel, bbox, width, height, orig_width, orig_height, merged, segments,
reason, crop, rotation, deleted, rev, edited, copy`.

`edited` is true when `rotation % 360 != 0` or crop differs from full frame. `copy` is the copy
number (`1` for the original once duplicated, `2`, `3`, ... for copies; `null` if never duplicated).

### 5.4 Duplicate naming and shared masters

When a panel is duplicated with `POST /api/jobs/{id}/panels/{pid}/duplicate`:

1. The source's PNG master stem (`<base>`) is recorded as `master`.
2. The first duplicate renames the source logical file to `<base>_1.jpg` (`copy_no=1`) and names
   the new copy `<base>_2.jpg` (`copy_no=2`). Later copies become `_3`, `_4`, ...
3. The copy inherits crop, rotation, merged flag, segments, and dimensions, is inserted directly
   after the source in `job.panels`, gets `id = max(existing ids) + 1`, and starts
   `deleted=false, rev=0`.
4. Both panels render previews and export from the same PNG master (`master`). Edits on the copy
   never touch the source because crop/rotation are per-panel state.
5. Duplicating a deleted panel returns `409 panel_deleted`. Duplicate names stay unique across the
   whole job because naming checks current `file` values in the job.

## 6. Queue, admission, and concurrency rules

| Rule | Enforced in | Behavior |
|---|---|---|
| One active job per client | `JobManager.submit_job` | If the same `client_id` has a queued/processing job, returns HTTP 409 `client_busy` with `job_id` and `eta_seconds`. The staged upload is deleted. |
| Waiting queue capacity 6 | `JobManager.submit_job` | If `len(queue) >= 6`, returns HTTP 503 `busy` with `eta_seconds` (estimated queue drain plus the new job's own estimate) and `retryable: true`. The staged upload is deleted. |
| Single worker, FIFO | `_worker_loop` | Jobs are popped from `self.queue` in submission order and processed to completion before the next starts. |
| API request body cap | `routes.ApiGuardMiddleware` | `POST /api/jobs` requires `Content-Length` (411 if missing, 400 if invalid) and rejects bodies over 16 MiB (413). Streamlit's `maxUploadSize=20` sits above this so the app's JSON error envelope is returned rather than Streamlit's generic page. |
| Multipart part limits | `routes.create_job` | `request.form(max_files=12, max_fields=24)`; malformed multipart or too many files returns 422 `bad_upload`. |
| Feedback rate limit | `JobManager.prepare_feedback` | Three submissions per job per 600 seconds, in memory, returns 429 `feedback_rated_limited` after that. |
| Completed jobs cap | `_evict_completed_locked` | Keeps at most 12 terminal jobs in memory; older ones are removed and their folders deleted when a job completes. |

Cancellation:

- Queued job: removed from `queue`, marked `cancelled`, folder deleted immediately.
- Processing job: `cancel_requested = true`. The pipeline's `cancel_check` runs between pages and
  before emitting the pending panel; the worker then marks the job `cancelled` and deletes its
  folder. The UI shows `Cancelling after the current page`.
- Completed/failed jobs: cancel is a no-op and returns the current snapshot.

## 7. Progress and ETA model

All timings are in seconds. Constants live in `panelcut/config.py`.

### 7.1 Work units

- Work is measured in **planned megapixels** of page pixels (`pixels / 1_000_000`, minimum 1 unit
  per page).
- PDF pages: `plan_pdf_pages` computes native image dimensions when a page is a single embedded
  raster (unless it exceeds `MAX_PAGE_PIXELS = 64 MP`), otherwise `planned_render_dims` computes the
  render size at `RENDER_WIDTH = 1600` capped by `MAX_PAGE_PIXELS`.
- Image jobs: each image's `width * height` pixels.
- The manager stores `work_units = sum(page units)` on submission and updates the progress callback
  with `done_units`.

### 7.2 Progress percentage

```text
queued:       0%
extracting:   2% + 91% * (done_units / work_units)     clamped to 93%
finalizing:   93% + 6.4% * (finalize_done / finalize_total)   clamped to 99.4%
completed:    100%
```

The browser interpolates between server snapshots every 100 ms using its own ticker
(`tickDisplay`), never moves backwards, and caps the displayed value at 99 until the job is
actually completed.

### 7.3 Speed estimate

- Base speed starts at `SPEED_PRIOR_S_PER_MP` (default `0.42` seconds per megapixel; env override
  parsed safely by `_parse_speed_prior`, clamped to `0.03..6.0`).
- While a job is extracting with at least `SPEED_BLEND_MIN_MP = 6` MP done, its own measured speed
  (`elapsed / done_units`) is blended in with weight `min(0.65, done_units / 80)`.
- When a job completes, `extraction_seconds / work_units` is folded into the manager-wide speed:
  the first completed job sets it directly; later jobs use an EMA with `SPEED_EMA_ALPHA = 0.30`.
- Remaining time for a processing job is `remaining_units * speed + finalize_estimate`; while
  finalizing it uses the preview phase estimate scaled by remaining panels.
- `finalize_estimate = 0.7 + 0.03 * expected_panels`, where `expected_panels` is
  `round(pages * 1.4)` clamped to `1..40`; queued-job estimates add an `0.8 s` slack because exact
  panel counts are not known yet.
- Queue ETA for a queued job = remaining time of the active job + full estimates of every job ahead
  in the queue. Busy ETA (HTTP 503) = drain time of the whole queue + the rejected job's own
  estimate.

The measured local baseline on a 30-page synthetic chapter (72 MP) was 32.3 s processing
(about 0.45 s/MP), 35.4 s wall time including upload, 7.4% mean ETA error after the first three
seconds, and about 618 MB peak RSS (baseline about 450 MB). Shared Cloud CPUs may start slower than
the 0.42 prior; the own-job blend and manager EMA adapt within the first job.

## 8. Storage layout

Everything lives under `PANELCUT_DATA_DIR` (default `tempfile.gettempdir() / "panelcut_jobs"`).
The repo directory is never written to at runtime.

```text
<data_dir>/
├── incoming/
│   └── upload_<random>/                 # temporary staging while validating an upload
│       └── input/
│           ├── chapter.pdf              # or 001.jpg, 002.png, ... for image jobs
└── jobs/
    └── <job_id>/
        ├── input/                       # staged upload moved here on acceptance
        │   └── chapter.pdf | 001.jpg ...
        ├── original/                    # lossless PNG masters from extractor
        │   ├── page_001_panel_001.png
        │   └── page_002_panel_001.png
        ├── previews/                    # JPEG previews rendered at max dim 2200, quality 86
        │   ├── p0001_r0.jpg             # current crop + rotation at panel rev 0
        │   ├── p0001_r1.jpg             # new rev after edit; old revs removed
        │   └── p0001_full_rot90.jpg     # uncropped frame for the crop editor
        └── export/
            └── panelcut_<job_id>_r<rev>.zip   # cached export for current job.rev
```

Naming rules:

- Panel logical filenames: `page_<first_page:03d>_panel_<first_panel:03d>.jpg`. When duplicated,
  `_1`, `_2`, `_3` suffixes are appended before `.jpg`.
- PNG master filenames are the same stems with `.png`, and duplicates share one master.
- Export ZIP filename: `panelcut_<safe_stem>.zip`, where `safe_stem` is the upload's display name
  reduced to `[A-Za-z0-9._-]`, max 60 chars, or `chapter`; image batches with more than one file
  become `panelcut_2_images.zip`, `panelcut_3_images.zip`, etc.

Startup and cleanup:

- `_cleanup_orphans()` runs when `JobManager` is constructed. Because a fresh process has no
  in-memory jobs, it deletes everything left in `incoming/` and `jobs/` from a previous run. This is
  what cleans up after a Cloud restart or hibernation.
- The janitor calls `cleanup_expired()` every 30 s. Terminal jobs are removed when
  `now - last_access > 45 min` or `now - created_at > 3 h`. In-flight jobs are never TTL-evicted.
- On completion, `_evict_completed_locked()` keeps only the newest 12 terminal jobs.
- `_release_memory()` runs `gc.collect()` and, on Linux, calls `malloc_trim(0)` after each job.

## 9. Media and export details

### 9.1 Crop and rotation math (`panelcut/media.py`)

- A crop is normalized `{"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}` relative to the **rotated**
  frame.
- `validate_crop()` requires finite numbers, positive `w`/`h`, accepts a 1% tolerance around the
  edges, clamps into bounds, rejects crops smaller than ~1%, rounds to 6 decimals.
- `crop_bounds(w, h, crop)` is the single source of truth for the pixel box `(x0, y0, x1, y1)`.
  Both rendering (`_render_bgr`) and reported dimensions (`output_dims`) call it, so manifest
  dimensions and exported JPEG dimensions always match exactly.
- `transform_crop_for_rotation(crop, delta)` maps a crop through a clockwise rotation:
  - 90 degrees: `(x, y) -> (1 - (y + h), x, h, w)`
  - 180 degrees: `(1 - (x + w), 1 - (y + h), w, h)`
  - 270 degrees: `(y, 1 - (x + w), h, w)`
- When a PATCH changes rotation without sending a crop, the server transforms the existing crop so
  the same visual region stays selected. If both rotation and crop are sent, the crop is interpreted
  in the new rotated frame (the crop editor sends both after a rotation button).
- `apply_rotation()` uses OpenCV 90-degree multiples only. `normalize_rotation()` accepts integers
  that reduce modulo 360 to 0, 90, 180, or 270.

### 9.2 Rendering pipeline

- **Masters**: pipeline writes `original/<stem>.png` (OpenCV `imwrite`, PNG compression level 2).
- **Card preview**: `render_panel_jpeg(master, rotation, crop, max_dim=2200, quality=86)`. Preview
  path is `previews/p{panel_id:04d}_r{panel.rev}.jpg`.
- **Crop editor full preview**: uncropped frame at a given rotation, cached as
  `previews/p{panel_id:04d}_full_rot{rotation}.jpg`, max dim 2200, quality 86.
- **Export**: `render_panel_jpeg(master, rotation, crop, max_dim=None, quality=95)` encoded once,
  written into the ZIP with `ZIP_STORED` (JPEGs do not benefit from deflate, so packing is fast).
- Preview writes use a temporary file and `os.replace` for atomicity. When a new panel revision
  preview is built, older `p{id}_r*.jpg` files are removed. Full previews are not matched by that
  pattern and stay cached by rotation.

### 9.3 `manifest.json` (inside the ZIP)

```json
{
  "pdf": "chapter_07_strip.pdf",
  "pages": 1,
  "quality": 95,
  "exported_at": "2026-12-20T10:15:42+00:00",
  "options": {
    "merge_pages": true,
    "rtl": false,
    "keep_text": false,
    "keep_filler": false,
    "mode": "auto"
  },
  "panels": [
    {
      "file": "page_001_panel_001.jpg",
      "page": 1,
      "panel": 1,
      "bbox": [8, 14, 792, 960],
      "width": 784,
      "height": 946,
      "reason": "artwork"
    },
    {
      "file": "page_001_panel_002_2.jpg",
      "page": 1,
      "panel": 2,
      "bbox": [8, 980, 792, 1900],
      "width": 400,
      "height": 480,
      "reason": "artwork",
      "edited": true,
      "crop": {"x": 0.05, "y": 0.05, "w": 0.5, "h": 0.5},
      "rotation": 90
    }
  ],
  "dropped": [
    {
      "page": 1,
      "bbox": [10, 2000, 790, 2280],
      "width": 780,
      "height": 280,
      "kind": "text",
      "reason": "bubble"
    }
  ]
}
```

Notes:

- Only kept (non-deleted) panels appear in `panels` and as JPEG entries.
- `merged: true` and `segments: [{page, panel, bbox}, ...]` are added for panels stitched across a
  page/image boundary.
- `edited: true`, `crop`, and `rotation` are added when the panel has a non-default crop or
  rotation. Deleted panels are not listed.
- `dropped` lists candidates removed by classification or the minimum-size filter, with `kind` one
  of `text`, `filler`, `sliver` and a `reason` string.

## 10. Error model

All API errors use one JSON envelope produced by `ApiError.payload()`:

```json
{
  "error": {
    "code": "machine_readable_code",
    "message": "Human readable sentence shown in the UI.",
    "detail": "Only present for developer-mode feedback delivery failures."
  }
}
```

Some errors add top-level fields:

- `busy`: `eta_seconds`, `retryable: true`
- `client_busy`: `job_id`, `eta_seconds`
- `pdf_too_many_pages`: `pages`, `max_pages`
- `too_many_images`: `max_images`

Middleware guarantees `Cache-Control: no-store` (unless a handler set a more specific cache header
for images/fonts), `X-Content-Type-Options: nosniff`, and `Referrer-Policy: no-referrer` on
`/api/*` responses.

Standard HTTP statuses:

| Status | Typical codes |
|---|---|
| 201 | Job created (not an error). |
| 400 | `bad_request` (raw middleware invalid Content-Length), or Starlette path rejection before routing. |
| 401 | `unauthorized` (missing token). |
| 404 | `expired` (unknown job or wrong token), `panel_not_found`, `panel_missing`, `preview_missing`. |
| 409 | `client_busy`, `not_ready`, `panel_deleted`, `empty_export`. |
| 411 | `length_required` (upload without Content-Length). |
| 413 | `too_large` (request body over 16 MiB). |
| 422 | Validation errors: `bad_content_type`, `bad_upload`, `no_files`, `unsupported_type`, `mixed_files`, `too_many_pdfs`, `too_many_images`, `too_large` (streamed content), `empty_file`, `invalid_pdf`, `pdf_encrypted`, `pdf_empty`, `pdf_too_many_pages`, `pdf_too_large`, `invalid_image`, `image_too_small`, `image_too_large`, `images_too_large`, `bad_crop`, `bad_feedback`, `bad_request` (bad JSON body). |
| 429 | `feedback_rate_limited`. |
| 502 | `feedback_failed`. |
| 503 | `busy` (queue full), `feedback_unavailable` (feedback disabled). |
| 500 | `internal_error` (unexpected exception). |

Terminal job failures are returned inside a 200 snapshot in `error: {code, message}` with one of
`unreadable_source`, `bad_image`, `out_of_memory`, or `extraction_failed`.

Token authentication behavior worth knowing:

- Missing token: `401 unauthorized` with message `Missing access token.`
- Unknown job ID or wrong token: `404 expired` with message `This session has expired or no longer
  exists. Upload your files again.` The message is intentionally the same for both cases so job IDs
  cannot be probed.
- Token comparison uses `hmac.compare_digest`.

## 11. Upload validation and limits

`panelcut/validation.py` enforces everything authoritatively. Limits come from `panelcut/config.py`:

| Limit | Value | Where enforced |
|---|---|---|
| Total upload size | 15 MiB (`15,728,640` bytes) | Streamed writer `_write_upload` counts bytes and raises 422 `too_large`; client also pre-checks. |
| Request body size | 16 MiB | `ApiGuardMiddleware` uses Content-Length on `POST /api/jobs`. |
| Streamlit upload cap | 20 MB | `.streamlit/config.toml` `server.maxUploadSize = 20`. |
| PDF count | 1 per job | `stage_upload`. |
| PDF pages | 40 | `_validate_pdf` after opening with PyMuPDF. |
| PDF planned pixels | 500 MP total | Sum of `plan_pdf_pages` pixel estimates. |
| Per-page pixels | 64 MP | `plan_pdf_pages` / `iter_pages`; native images over the cap are rendered smaller; non-native pages are rendered at reduced zoom under the cap. |
| Image count | 10 | `stage_upload`. |
| Image formats | JPG, JPEG, PNG, WebP | Extension check plus Pillow `im.format` check. |
| Per-image pixels | 36 MP (`36,000,000`) | `_validate_image`; browser also checks after image load. |
| Total image pixels | 120 MP | Accumulated in `stage_upload`. |
| Minimum image size | 8 x 8 px | `_validate_image`. |

Other validation details:

- PDFs must contain `%PDF-` in the first 1024 bytes and open with PyMuPDF; encrypted or
  password-protected PDFs return 422 `pdf_encrypted`.
- Image integrity is verified with Pillow `im.verify()`.
- Option fields (`merge_pages`, `keep_text`, `rtl`) accept `1/true/yes/on` and `0/false/no/off/empty`
  with safe defaults. `keep_filler` is always false on the web and `mode` is always `auto`, quality
  is always 95, render width 1600.
- `sanitize_display_name()` strips paths (both `/` and `\`), URL-decodes, removes control
  characters, trims dots/spaces, and caps length at 140 chars. It is used only for display and
  manifests.
- Staging directories are created with `tempfile.mkdtemp(prefix="upload_", dir=incoming_root)` and
  deleted on any validation error.

## 12. Security and privacy model

- **Capability URLs**: the job ID plus a 32-byte URL-safe token authorize every job endpoint. The
  token can be sent as `?token=` or `X-Job-Token`. The browser stores `?job&token` in the address
  bar via `history.replaceState` so refresh can resume a job, and clears it when the job expires or
  the user returns Home.
- **No stored user content**: files exist only on the container's temp disk and are removed by TTL,
  eviction, failure cleanup, cancellation, or startup orphan cleanup. No database, no cookies for
  job state, no access logs of panel content in the app.
- **Display encoding**: filenames and server messages are escaped with `esc()` before insertion
  into HTML; the frontend uses `textContent` for dynamic labels and templates for structure.
  User-supplied strings never become disk paths.
- **Request limits**: upload body cap, multipart part counts, streamed upload budget, Pillow
  decompression-bomb-adjacent pixel limits, page pixel cap, PDF page cap, total pixel cap.
- **Path safety**: the only user-controlled filename seen by routes is the sanitized display name.
  Stored input names are generated (`chapter.pdf`, `001.ext`). Panel filenames come from the
  extractor (`page_XXX_panel_YYY`) plus server-generated duplicate suffixes. Font serving is a
  whitelist of five filenames.
- **Feedback privacy**: the payload contains only the category label, the message, `app`,
  `version`, a UTC timestamp, and FormSubmit control fields. It never includes job ID, token, file
  names, client ID, or email. Logs record category and delivery diagnostics, never the note text.
  The browser never sends feedback automatically: the user must press Send.
- **Error detail**: `error.detail` from feedback delivery failures is returned only when
  `config.dev_mode(request host)` is true. In production (non-local host and `PANELCUT_DEBUG`
  unset), only the friendly message and mailto fallback are returned.
- **Headers**: `/api/*` responses get `Cache-Control: no-store` for JSON and archives (previews and
  fonts set their own cache headers), `Referrer-Policy: no-referrer`, and
  `X-Content-Type-Options: nosniff`.
- **Known trade-offs**: the security model relies on unguessable tokens rather than accounts. A
  user who shares a `?job&token` URL shares access to that job until it expires. `dev_mode` uses
  the request host, which is normally the deployed host but is derived from the request's Host
  header; this only affects whether extra diagnostic text is included in feedback error responses.

## 13. Streamlit integration specifics

- `st.App` (Streamlit 1.66+) wraps the Streamlit app with custom Starlette routes, middleware,
  lifespan, and exception handlers in the same process. `streamlit_app.py` defines `app = st.App(...)`.
- `ui_app.py` is the actual Streamlit script: it sets page config, injects a document-scope style
  block, and mounts `st.components.v2.component("panelcut_app", html, css, js)` with
  `data={"config": public_config()}`. The CSS removes Streamlit's header, toolbar, footer, and
  padding so `#cl-app` fills the viewport as the only scroll container.
- Font `@font-face` rules live in document scope (`ui_app.py` via `st.html`), while the shadow-root
  CSS only references the family names. Chromium ignores `@font-face` declarations inside shadow
  roots but lets shadow trees use document-registered families.
- `app.js` is mounted once per page and keeps its in-memory session across Streamlit reruns. When
  Streamlit re-invokes the component's default export with updated data, the JS checks whether the
  existing root is still connected and only refreshes config instead of resetting the view.
- `.streamlit/config.toml` sets `headless=true`, `maxUploadSize=20`, `fileWatcherType="none"`,
  `runOnSave=false`, `gatherUsageStats=false`, minimal toolbar, no error details, and the paper /
  vermilion theme.

## 14. Measured performance and known limits

Local Windows measurements from the build log (Python 3.14 development machine):

| Case | Result |
|---|---|
| Synthetic strip (3 MP) | about 1.24 s, roughly 0.41 s/MP |
| 30-page chapter (72 MP, 5.88 MiB PDF) | 32.3 s processing, 35.4 s wall, 0.449 s/MP, initial ETA 33 s, mean ETA error 7.4% after 3 s, peak RSS 618 MB, 21 panels |

Known architectural limits (documented in the README as classical algorithm limits):

- Tall continuous strip scenes without a low-detail neutral band stay whole, so single panels can be
  several thousand pixels tall.
- Page-break merging is conservative; a scene split by a dropped bubble across a page break stays
  unmerged.
- OCR/ML layout understanding is intentionally out of scope; the classifier can occasionally keep
  stylized SFX, credits, or title banners as artwork.
- On Cloud Free there is one container and no persistent disk. A restart or hibernation invalidates
  in-flight and completed jobs; users see the session-expired notice and upload again.
- The ETA prior (0.42 s/MP) is calibrated on local hardware and adapts automatically through the
  own-job blend and manager EMA.
