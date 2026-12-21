# API reference

All HTTP endpoints live under `/api/` on the same origin as the Streamlit page. They are
registered on the app returned by `st.App` in `streamlit_app.py` and implemented in
`panelcut/routes.py`.

## Conventions

- **Base URL:** relative `/api/...`. Locally that is `http://localhost:8501/api/...`; on
  Streamlit Community Cloud it is `https://<your-app>.streamlit.app/api/...`.
- **Format:** JSON unless noted. Uploads use `multipart/form-data`; the export endpoint returns
  a ZIP archive; previews return JPEG; source masters return PNG; fonts return WOFF2.
- **Auth:** every job endpoint needs the job's capability token. Send it either as the
  `token` query parameter or the `X-Job-Token` header:
  `GET /api/jobs/<id>?token=<token>` or `GET /api/jobs/<id>` with `X-Job-Token: <token>`.
  The token is returned only in the `POST /api/jobs` response. Unknown job IDs and wrong tokens
  both return the same 404 `expired` message.
- **No cookies needed:** job state lives in server memory and temp files, not in sessions or a
  database.
- **Error envelope:** application errors are `{"error": {"code", "message", "detail"?}}`.
  Some errors add top-level fields such as `eta_seconds`. `detail` is only added for failed
  feedback delivery in developer mode.
- **Headers on `/api/*`:** `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`
  are added if missing. `Cache-Control: no-store` is the default, except previews, source
  masters, and fonts set their own cache headers.
- **Request cap:** `POST /api/jobs` requires `Content-Length` and is rejected at 16 MiB
  (`MAX_UPLOAD_BYTES + 1 MiB`). The advertised upload limit is 15 MiB.

## Endpoint summary

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/health` | no | Queue status and ETA numbers for monitoring. |
| `GET` | `/api/assets/fonts/{name}` | no | Self-hosted WOFF2 font (whitelisted names only). |
| `POST` | `/api/jobs` | no (creates token) | Validate, stage, and queue one upload. |
| `GET` | `/api/jobs/{job_id}` | token | Snapshot for polling and resume. |
| `POST` | `/api/jobs/{job_id}/cancel` | token | Cancel a queued or running job. |
| `PATCH` | `/api/jobs/{job_id}/panels/{panel_id}` | token | Crop, rotate, delete, or restore one panel. |
| `POST` | `/api/jobs/{job_id}/panels/{panel_id}/duplicate` | token | Insert an identical copy after a panel. |
| `POST` | `/api/jobs/{job_id}/panels/restore-all` | token | Clear every deleted flag on a job. |
| `GET` | `/api/jobs/{job_id}/panels/{panel_id}/preview` | token | JPEG preview of the current panel or full frame. |
| `GET` | `/api/jobs/{job_id}/panels/{panel_id}/source` | token | Lossless PNG master as a download. |
| `POST` | `/api/jobs/{job_id}/feedback` | token | Validate and forward one anonymous feedback note. |
| `GET` | `/api/jobs/{job_id}/export.zip` | token | Download cached/built ZIP of q95 JPEGs + manifest. |

Job states are `queued`, `processing`, `completed`, `failed`, and `cancelled`. Only completed
jobs can be edited, previewed, exported, or used for feedback.

---

## `GET /api/health`

No auth. Returns the worker and queue summary for operators and smoke tests. The frontend does
not poll health.

```json
{
  "status": "ok",
  "active": false,
  "queued": 0,
  "queue_capacity": 6,
  "active_eta_seconds": 0,
  "drain_eta_seconds": 0
}
```

- `active`: true while a job is in `processing`.
- `queued`: number of waiting jobs (`0..6`).
- `active_eta_seconds`: remaining time for the active job, or `0`.
- `drain_eta_seconds`: estimated time until the active job plus all queued jobs finish.

---

## `GET /api/assets/fonts/{name}`

No auth. `name` must be one of the five files in `FONT_NAMES` in `panelcut/config.py`:
`anton-400.woff2`, `dm-sans.woff2`, `dm-sans-italic.woff2`,
`instrument-serif-italic.woff2`, `jetbrains-mono.woff2`. Unknown names return 404:

```json
{"error": {"code": "not_found", "message": "Font not found."}}
```

Successful responses use `font/woff2` and
`Cache-Control: public, max-age=31536000, immutable`. The `@font-face` rules are declared by
`ui_app.py` in document scope; the shadow-root CSS only uses the family names.

---

## `POST /api/jobs`

No auth. Upload and queue a job. Requires `Content-Type: multipart/form-data`; otherwise 422
`bad_content_type`.

### Multipart fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `files` | file, repeated | yes | Either exactly one `.pdf` or 1 to 10 `.jpg`/`.jpeg`/`.png`/`.webp` files. Do not mix PDF with images. Image order is the reading order. |
| `merge_pages` | boolean-like | no | Default true. `1/true/yes/on` are true; `0/false/no/off/empty` are false. |
| `keep_text` | boolean-like | no | Default false. Keep speech bubbles and text-only boxes. |
| `rtl` | boolean-like | no | Default false. Right-to-left ordering on `page` mode pages. |
| `client_id` | string | no | Browser identifier used for the one-live-job-per-client rule. Falls back to the `X-Client-Id` header. If missing/blank, the manager assigns a fresh anonymous ID (`anon-<hex>`). |

Fixed server-side options: `mode=auto`, `width=1600`, `keep_filler=false`, `quality=95`.

### Validation limits

| Limit | Value |
|---|---|
| Total upload size | 15 MiB (`15,728,640` bytes) |
| Request body cap | 16 MiB (includes up to 1 MiB multipart overhead) |
| Multipart parts | at most 12 files, 24 fields (`request.form(max_files=12, max_fields=24)`) |
| PDFs | 1 per job |
| PDF pages | 40 |
| PDF planned pixels | 500 MP total; each page is planned at most 64 MP |
| Images | up to 10 per job |
| Image pixels | 36 MP each, 120 MP total |
| Image minimum | 8 x 8 px, and real JPEG/PNG/WebP per Pillow `verify()` |
| PDF minimum | `%PDF-` marker in the first 1024 bytes; opens in PyMuPDF; not encrypted; at least one page |

If validation fails, the staged temporary directory is removed and nothing is queued.

### Success: 201 Created

Returns the queued snapshot plus `token`. The token is not included in later snapshots.

```json
{
  "id": "a1b2c3d4e5f60718",
  "token": "0xQ3...32-byte-urlsafe-token...",
  "name": "chapter_07.pdf",
  "kind": "pdf",
  "state": "queued",
  "progress": 0.0,
  "progress_int": 0,
  "eta_seconds": 24,
  "wait_seconds": 0,
  "queue_position": 1,
  "queue_length": 1,
  "queue_capacity": 6,
  "elapsed_seconds": 0.0,
  "phase": "queued",
  "phase_label": "Waiting for the cutting table",
  "pages_done": 0,
  "pages_total": 30,
  "current_page": 0,
  "panels_total": 0,
  "cancel_requested": false,
  "created_at": 1797761742.123,
  "started_at": null,
  "completed_at": null,
  "download_name": "panelcut_chapter_07.zip",
  "rev": 0,
  "options": {
    "merge_pages": true,
    "rtl": false,
    "keep_text": false,
    "keep_filler": false,
    "mode": "auto"
  },
  "error": null,
  "stats": null
}
```

### Queue and admission errors

| Status | Code | When | Extra fields |
|---|---|---|---|
| 409 | `client_busy` | The same `client_id` already has a queued or processing job. The staged upload is deleted. | `job_id`, `eta_seconds` |
| 503 | `busy` | All 6 waiting slots are full. The staged upload is deleted. | `eta_seconds` (drain time plus this job's estimate), `retryable: true` |
| 411 | `length_required` | No `Content-Length` header on the request. | none |
| 400 | `bad_request` | `Content-Length` is not a non-negative integer. | none |
| 413 | `too_large` | `Content-Length` exceeds 16 MiB. | none |

The 409 message is: "You already have a chapter in progress. Wait for it to finish or cancel it
first." The 503 message names the 6 waiting spots and tells the user their files are still in
the browser.

### Validation errors (422)

| Code | Meaning |
|---|---|
| `bad_upload` | Malformed multipart body or part-limit failure. Caught from `MultiPartException` and Starlette `HTTPException` with 400/413/422 and returned as a friendly 422. |
| `bad_content_type` | Not `multipart/form-data`. |
| `no_files` | No file fields with filenames. |
| `unsupported_type` | Extension not in `.pdf`, `.jpg`, `.jpeg`, `.png`, `.webp`. |
| `mixed_files` | PDF and images in the same upload, or a PDF with another file. |
| `too_many_pdfs` | More than one PDF. |
| `too_many_images` | More than 10 images. Includes `max_images: 10`. |
| `too_large` | Streamed bytes exceed 15 MiB. Same code as the 413 body-cap case. |
| `empty_file` | A staged file has zero bytes. |
| `invalid_pdf` | Bad header, PyMuPDF open failure, or page-planning failure. |
| `pdf_encrypted` | Password-protected or encrypted PDF. |
| `pdf_empty` | Zero pages. |
| `pdf_too_many_pages` | More than 40 pages. Includes `pages` and `max_pages: 40`. |
| `pdf_too_large` | Planned pages total more than 500 MP. |
| `invalid_image` | Pillow cannot open/verify, or format is not JPEG/PNG/WEBP. |
| `image_too_small` | Width or height below 8 px. |
| `image_too_large` | Single image over 36 MP. |
| `images_too_large` | Sum of image pixels over 120 MP. |

`POST /api/jobs` also catches unexpected exceptions and returns 500 `internal_error` with the
message "Upload failed unexpectedly. Try again. If it keeps failing, refresh the page."

---

## `GET /api/jobs/{job_id}`

Auth: token. Returns the current snapshot. While the job is queued or processing, snapshots do
not include `panels` or `stats`. When `state` is `completed`, the response adds:

- `panels`: array of panel objects, in reading/export order.
- `stats`: counters for the summary rail and editor:
  `panels_total`, `pages`, `dropped_total`, `dropped_text`, `dropped_filler`, `dropped_sliver`,
  `merged_scenes`, plus dynamic `panels_kept`, `panels_deleted`, `panels_edited`,
  `total_bytes`, `total_pixels`, and `duration_seconds`.
- `panels_total` is set to the extracted panel count.

### Snapshot fields

| Field | Meaning |
|---|---|
| `id` | 16-character hex job ID. |
| `name` | Sanitized display name: PDF filename, single image name, or `N images`. |
| `kind` | `pdf` or `images`. |
| `state` | `queued`, `processing`, `completed`, `failed`, or `cancelled`. |
| `progress` | Float 0 to 100. Completed is exactly 100. |
| `progress_int` | Floor of progress, capped at 99 until completed. |
| `eta_seconds` | Rounded estimated seconds remaining. For queued jobs includes wait plus own work; finalizing uses the preview estimate. |
| `wait_seconds` | For queued jobs, estimated wait before work starts. |
| `queue_position` | 1-based position while queued, otherwise `null`. |
| `queue_length` | Current number of waiting jobs, including this job when queued. |
| `queue_capacity` | Waiting-slot capacity (6). |
| `elapsed_seconds` | Seconds since processing started (or total duration after completion). |
| `phase` | `queued`, `extracting`, `finalizing`, `done`, `cancelled`, or `failed`. |
| `phase_label` | Human-readable sentence such as "Extracting panels. Page 3 of 30". |
| `pages_done`, `pages_total`, `current_page` | Page progress. For image jobs, "pages" means images. |
| `panels_total` | Extracted panel count when completed, otherwise 0. |
| `cancel_requested` | True once a processing job has been asked to cancel. |
| `created_at`, `started_at`, `completed_at` | Unix timestamps or `null`. |
| `download_name` | ZIP filename that will be served by the export endpoint. |
| `rev` | Job edit revision. Incremented by edits, deletes, restores, and duplicates. |
| `options` | Effective options dictionary (`mode`, `merge_pages`, `rtl`, `keep_text`, `keep_filler`). |
| `error` | On failed jobs, `{code, message}`; otherwise `null`. |
| `stats` | Completed jobs only, otherwise `null`. |

Terminal failure `error.code` values are `unreadable_source`, `bad_image`, `out_of_memory`, or
`extraction_failed`. These are HTTP 200 snapshots with `state: "failed"`, not API errors.

### Panel object

```json
{
  "id": 3,
  "file": "page_002_panel_001.jpg",
  "master": "page_002_panel_001.png",
  "page": 2,
  "panel": 1,
  "bbox": [0, 0, 800, 1055],
  "width": 800,
  "height": 1055,
  "orig_width": 800,
  "orig_height": 1055,
  "merged": false,
  "segments": [],
  "reason": "artwork",
  "crop": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
  "rotation": 0,
  "deleted": false,
  "rev": 0,
  "edited": false,
  "copy": null
}
```

- `file`: logical export filename. Unique across the job, changes to `<base>_1.jpg` etc. when
  duplicated.
- `master`: PNG master stem the panel renders from. Duplicates share the same `master`.
- `bbox`: `[x0, y0, x1, y1]` on the source page in source pixels (the first segment for a
  merged panel).
- `width`, `height`: current output dimensions after crop and rotation. `orig_width` and
  `orig_height` are the master dimensions.
- `merged`, `segments`: true and a list of `{page, panel, bbox}` rows when stitched across a
  page/image break.
- `crop`: normalized `{x, y, w, h}` relative to the rotated frame.
- `rotation`: 0, 90, 180, or 270 clockwise.
- `deleted`: soft-delete flag. Deleted panels are excluded from ZIP export but remain in the
  job until TTL cleanup.
- `rev`: per-panel preview revision, incremented when crop or rotation changes.
- `edited`: true when rotation is nonzero or crop is not the full frame.
- `copy`: `null` if never duplicated (or the original before it is duplicated), otherwise the
  copy number (`1` for the renamed source, `2` for the first copy, and so on).

### Errors

| Status | Code | When |
|---|---|---|
| 401 | `unauthorized` | No `token` query parameter and no `X-Job-Token`. |
| 404 | `expired` | Unknown job ID or token mismatch. Message: "This session has expired or no longer exists. Upload your files again." |
| 500 | `internal_error` | Unexpected server error. |

---

## `POST /api/jobs/{job_id}/cancel`

Auth: token. No request body.

- Queued job: removed from the waiting queue, marked `cancelled` with `phase: "cancelled"`, and
  its job directory is deleted immediately.
- Processing job: sets `cancel_requested: true`. The worker checks the flag between pages and
  before each panel write/preview; the job then becomes `cancelled` and its directory is
  removed. The snapshot still shows `processing` until the worker exits.
- Completed, failed, or cancelled job: no-op; returns the current snapshot.

Returns 200 with the snapshot (no `panels` array). Errors: 401 `unauthorized`, 404 `expired`.

---

## `PATCH /api/jobs/{job_id}/panels/{panel_id}`

Auth: token. JSON body with one or more of `crop`, `rotation`, and `deleted`. A non-object
body or non-JSON body returns 422 `bad_request`.

| Field | Type | Rules |
|---|---|---|
| `crop` | object | `{x, y, w, h}` normalized to the rotated frame. Finite numbers, `w > 0`, `h > 0`, at least 0.01 in each direction, inside the frame (1% edge tolerance then clamped). Rounded to 6 decimals. |
| `rotation` | integer | Reduced modulo 360; must be 0, 90, 180, or 270. |
| `deleted` | boolean | `true` moves panel to trash; `false` restores it. Only real booleans are accepted. |

Behavior:

- If `rotation` changes and `crop` is omitted, the server transforms the existing crop into the
  new rotated frame, so the same visual region stays selected.
- If both `rotation` and `crop` are sent, `crop` is interpreted in the new rotated frame. The
  crop editor sends both after rotating.
- A geometry change increments `panel.rev` and `job.rev`, and regenerates the panel preview
  outside the manager lock. A delete/restore increments `job.rev` only.
- A PATCH with no actual change returns the current values without bumping revisions.

Success: 200.

```json
{
  "panel": {
    "id": 3,
    "file": "page_002_panel_001.jpg",
    "master": "page_002_panel_001.png",
    "width": 400,
    "height": 478,
    "crop": {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5},
    "rotation": 90,
    "deleted": false,
    "rev": 1,
    "edited": true
  },
  "rev": 4,
  "stats": {
    "panels_kept": 20,
    "panels_deleted": 1,
    "panels_edited": 1
  }
}
```

The example is trimmed; the real `panel` and `stats` include all fields described above.

Errors:

| Status | Code | When |
|---|---|---|
| 404 | `expired` | Bad token/unknown job. |
| 404 | `panel_not_found` | Panel ID is invalid or not in this job. |
| 409 | `not_ready` | Job is not completed. |
| 422 | `bad_crop` | Invalid crop values or rotation. |
| 422 | `bad_request` | Body is not JSON/object, or `deleted` is not a boolean. |

---

## `POST /api/jobs/{job_id}/panels/{panel_id}/duplicate`

Auth: token. No body. Inserts an identical panel directly after the source.

Naming: the first time a panel is duplicated, its PNG master stem becomes `<base>`. The source
logical file is renamed to `<base>_1.jpg` (`copy: 1`), the new copy becomes `<base>_2.jpg`
(`copy: 2`, `new_panel_id`), and later copies become `_3`, `_4`, and so on. The copy inherits
the source's crop, rotation, merged flag, segments, and dimensions, starts with
`deleted: false`, `rev: 0`, and shares the same `master` raster. Edits to either panel are
independent. `job.rev` increments.

Success: 200.

```json
{
  "panels": [ /* every panel in the job, including the new copy */ ],
  "new_panel_id": 7,
  "rev": 5,
  "stats": { "panels_kept": 22, "panels_deleted": 1, "panels_edited": 1 }
}
```

Errors: 404 `expired` or `panel_not_found`; 409 `not_ready`; 409 `panel_deleted` when trying
to duplicate a trashed panel ("Restore this panel before duplicating it.").

---

## `POST /api/jobs/{job_id}/panels/restore-all`

Auth: token. No body. Clears `deleted` on every panel. If anything changed, increments
`job.rev`; no preview rebuild is needed because geometry did not change.

Success: 200.

```json
{
  "panels": [ /* all panels */ ],
  "rev": 6,
  "stats": { "panels_kept": 23, "panels_deleted": 0, "panels_edited": 0 }
}
```

Errors: 404 `expired`; 409 `not_ready`; 401 `unauthorized`.

---

## `GET /api/jobs/{job_id}/panels/{panel_id}/preview`

Auth: token. Query parameters:

| Parameter | Values | Meaning |
|---|---|---|
| `token` | token | Required unless using `X-Job-Token`. |
| `r` | string | Cache-buster appended by the frontend (current `panel.rev`). The server always serves the current revision. |
| `variant` | `panel` (default) or `full` | `panel` applies the current crop and rotation, max dimension 2200 px, JPEG q86. `full` returns the uncropped rotated frame for the crop editor. Any other value returns 422 `bad_request`. |
| `rotation` | 0, 90, 180, 270 | Only used with `variant=full`; defaults to the panel's current rotation. Invalid values return 422 `bad_request`. |

Response: `image/jpeg`, `Cache-Control: private, max-age=3600, immutable`. Panel previews live
under `previews/p{panel_id:04d}_r{rev}.jpg`; full-frame previews live under
`previews/p{panel_id:04d}_full_rot{rotation}.jpg`. Full previews stay cached until the job is
deleted.

Errors: 401 `unauthorized`; 404 `expired` (including unfinished jobs), 404 `panel_not_found`;
404 `preview_missing` if a built file disappears; 422 `bad_request` for a bad variant or
rotation; 500 `internal_error`.

---

## `GET /api/jobs/{job_id}/panels/{panel_id}/source`

Auth: token. Downloads the panel's lossless PNG master as `image/png` with a `.png` filename
derived from the logical file, for example `page_002_panel_001.png`. For duplicated panels this
is the shared master; the `Content-Disposition` filename uses the panel's own logical name
stem. Cache header: `Cache-Control: private, max-age=300`.

Errors: 401 `unauthorized`; 404 `expired`; 404 `panel_not_found`; 404 `panel_missing` if the
PNG is missing from disk; 500 `internal_error`.

---

## `POST /api/jobs/{job_id}/feedback`

Auth: token. JSON body:

```json
{"category": "improve", "message": "The crop controls worked well, but I wish I could reorder panels."}
```

- `category` must be one of `feature`, `improve`, `bug`, `other`.
- `message` must be a string. CRLF and CR are normalized to LF, control characters other than
  newline and tab are removed, trailing spaces on each line are trimmed, and runs of more than
  three newlines collapse. The trimmed result must be 4 to 1200 characters.
- The job must be `completed`.
- Rate limit: 3 submissions per job per 600 seconds (in memory).

The server builds an anonymous payload for the webhook: category label, message, app name
"PanelCut", version, UTC `submitted_at`, and FormSubmit control fields (`_subject`,
`_template`, `_captcha`). It sends the browser's bare `Origin` and a `Referer` of
`<origin>/` when available. It never sends the job ID, token, filenames, client ID, or the
browser's full URL. Nothing is stored. The upstream timeout is 10 seconds.

Success: 200 `{"ok": true}`.

| Status | Code | Meaning |
|---|---|---|
| 401 | `unauthorized` | No token. |
| 404 | `expired` | Unknown job/wrong token. |
| 409 | `not_ready` | Job has not completed. |
| 422 | `bad_feedback` / `bad_request` | Invalid JSON, category, or message length. |
| 429 | `feedback_rate_limited` | More than 3 notes for this job within 600 seconds. |
| 502 | `feedback_failed` | The webhook rejected, timed out, or returned an unexpected response. Friendly message includes a mailto fallback. `error.detail` is included only when `dev_mode()` is true. |
| 503 | `feedback_unavailable` | Feedback is switched off (`PANELCUT_FEEDBACK_WEBHOOK=off` and similar) or no webhook is configured. |

The default webhook is FormSubmit's AJAX endpoint for `ayandeep76@gmail.com`. FormSubmit
requires one-time activation by email on the first real submission; until that link is clicked
it replies with a rejection and the endpoint returns 502.

---

## `GET /api/jobs/{job_id}/export.zip`

Auth: token. Builds or reuses the export ZIP for the job's current `rev`.

- Requires a completed job and at least one non-deleted panel.
- Cache path: `export/panelcut_{job_id}_r{rev}.zip`. When `job.rev` matches `zip_rev` and the
  file exists, it is served immediately.
- A cache miss renders every kept panel from its PNG master at full quality (JPEG q95, no
  resize), builds a `ZIP_STORED` archive containing those JPEGs and `manifest.json`, writes to
  a temp file, and atomically replaces the final path. Old ZIP revisions are deleted after a
  successful build.
- If the job changes while a ZIP is being built, the manager notices the revision mismatch and
  rebuilds (up to 3 attempts).
- Panel edits never modify the PNG masters; the ZIP encodes each kept panel once at q95.

Response: `application/zip`, `Content-Disposition` with the job's export name such as
`panelcut_chapter_07.zip` (or `panelcut_2_images.zip` for multi-image jobs),
`Cache-Control: no-store`.

Errors: 401 `unauthorized`; 404 `expired`; 409 `empty_export` ("No kept panels to export.
Restore or keep at least one panel."); 500 `internal_error`.

### `manifest.json` inside the ZIP

```json
{
  "pdf": "chapter_07.pdf",
  "pages": 30,
  "quality": 95,
  "exported_at": "2026-12-20T10:15:42+00:00",
  "options": {"merge_pages": true, "rtl": false, "keep_text": false, "keep_filler": false, "mode": "auto"},
  "panels": [
    {
      "file": "page_001_panel_001.jpg",
      "page": 1,
      "panel": 1,
      "bbox": [8, 14, 792, 960],
      "width": 784,
      "height": 946,
      "reason": "artwork",
      "edited": true,
      "crop": {"x": 0.05, "y": 0.05, "w": 0.5, "h": 0.5},
      "rotation": 90
    }
  ],
  "dropped": [
    {"page": 1, "bbox": [10, 2000, 790, 2280], "width": 780, "height": 260, "kind": "text", "reason": "bubble"}
  ]
}
```

Merged panels add `"merged": true` and `"segments": [...]`. Edited panels add `"edited": true`,
`"crop"`, and `"rotation"`. Deleted panels are omitted. `dropped` rows come from the extractor
and use `kind` values `text`, `filler`, or `sliver`.

---

## Error code catalog

| HTTP | Code | Source | Notes |
|---|---|---|---|
| 400 | `bad_request` | middleware / PATCH / routes | Invalid `Content-Length`, non-object JSON body, bad preview variant. |
| 401 | `unauthorized` | token helper | `Missing access token.` |
| 404 | `expired` | JobManager auth/state | Unknown job or wrong token; same message for both. Also used for unfinished preview/source/export requests. |
| 404 | `panel_not_found` | panel lookup | Bad panel ID. |
| 404 | `panel_missing` | source route | PNG master missing on disk. |
| 404 | `preview_missing` | preview route | Preview file disappeared. |
| 404 | `not_found` | fonts route | Font name not whitelisted or file absent. |
| 409 | `client_busy` | admission | Same client has a live job. |
| 409 | `not_ready` | editing / feedback | Job is not completed. |
| 409 | `panel_deleted` | duplicate | Source panel is in the trash. |
| 409 | `empty_export` | ZIP export | No kept panels. |
| 411 | `length_required` | middleware | Upload lacks `Content-Length`. |
| 413 | `too_large` | middleware | Request body over 16 MiB. |
| 422 | `bad_upload` | create_job | Malformed multipart / part limits. |
| 422 | `bad_content_type` | create_job | Not multipart form data. |
| 422 | `too_large` | validation | Streamed upload over 15 MiB. |
| 422 | `no_files`, `unsupported_type`, `mixed_files`, `too_many_pdfs`, `too_many_images` | validation | File-set rules. |
| 422 | `empty_file`, `invalid_pdf`, `pdf_encrypted`, `pdf_empty`, `pdf_too_many_pages`, `pdf_too_large` | validation | PDF rules. |
| 422 | `invalid_image`, `image_too_small`, `image_too_large`, `images_too_large` | validation | Image rules. |
| 422 | `bad_crop` | media validation | Bad crop numbers or rotation. |
| 422 | `bad_feedback` | feedback validation | Bad category, length, or JSON. |
| 429 | `feedback_rate_limited` | JobManager | More than 3 notes per job per 10 minutes. |
| 500 | `internal_error` | route catch-alls | Unexpected exceptions. Messages are generic and friendly. |
| 502 | `feedback_failed` | feedback route | Webhook rejection/timeout/unexpected response. `detail` only in dev mode. |
| 503 | `busy` | admission | Queue full. Adds `eta_seconds`, `retryable: true`. |
| 503 | `feedback_unavailable` | feedback route | Feedback disabled. |

Terminal job failures (inside a 200 snapshot's `error` field):

| Code | Meaning |
|---|---|
| `unreadable_source` | PDF/image decode failed while extracting. |
| `bad_image` | An image could not be decoded during a job. |
| `out_of_memory` | `MemoryError` while processing. |
| `extraction_failed` | Unexpected extraction error. |

## Client examples

### JavaScript fetch with token

```js
const token = new URLSearchParams(location.search).get('token');
const api = (path) => `/api/${path}`;

async function getJob(jobId) {
  const res = await fetch(api(`jobs/${encodeURIComponent(jobId)}?token=${encodeURIComponent(token)}`), {
    cache: 'no-store',
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error?.message || `HTTP ${res.status}`);
  return data;
}

async function patchPanel(jobId, panelId, patch) {
  const res = await fetch(api(`jobs/${jobId}/panels/${panelId}?token=${token}`), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error?.message || `HTTP ${res.status}`);
  return data;
}
```

### PowerShell curl flow

```powershell
# 1. Upload
$resp = curl.exe -s -X POST http://localhost:8501/api/jobs `
  -F "files=@chapter.pdf" -F "merge_pages=true" -F "keep_text=false" -F "rtl=false"
$job = $resp | ConvertFrom-Json

# 2. Poll
curl.exe -s "http://localhost:8501/api/jobs/$($job.id)?token=$($job.token)"

# 3. Download ZIP once state is completed
curl.exe -s -o "panelcut.zip" "http://localhost:8501/api/jobs/$($job.id)/export.zip?token=$($job.token)"
```

Keep tokens out of logs and shared screenshots. Anyone with the job URL and token can view the
panels until the job expires.
