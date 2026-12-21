# Maintenance guide

This guide covers day-to-day work on PanelCut: local setup, tests, configuration changes,
adding endpoints, tuning the ETA model, feedback operations, security checks, and the release
routine.

## 1. Local setup

Requirements: Python 3.10+ (3.12 or 3.13 recommended; 3.14 works locally) and Node.js only if
you want to run the `node --check` syntax check. E2E tests also need Playwright and Chromium.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open <http://localhost:8501>. On Windows, environment variables can be set for the session:

```powershell
$env:PANELCUT_DATA_DIR = "$env:TEMP\panelcut_dev_jobs"
$env:PANELCUT_FEEDBACK_WEBHOOK = "off"   # hide feedback during local UI work
$env:PANELCUT_DEBUG = "1"
python -m streamlit run streamlit_app.py
```

Rules of thumb:

- Do not point `PANELCUT_DATA_DIR` into the repository; runtime data belongs in temp storage.
- Use `PANELCUT_FEEDBACK_WEBHOOK=off` for UI work so test clicks never reach FormSubmit.
- Local pages run in developer mode automatically on `localhost`/`127.0.0.1`; `PANELCUT_DEBUG`
  can force it on/off.

## 2. Environment variables and config constants

All tunable constants are in `panelcut/config.py`. Environment variables:

| Variable (legacy alias) | Default | Read by | Purpose |
|---|---|---|---|
| `PANELCUT_DATA_DIR` (`CUTLINE_DATA_DIR`) | `<temp>/panelcut_jobs` | `get_data_dir()` when `JobManager` is created | Ephemeral storage root (`incoming/`, `jobs/`). |
| `PANELCUT_SPEED_PRIOR` (`CUTLINE_SPEED_PRIOR`) | `0.42` s/MP | `config.py` at import | ETA starting prior. Invalid/non-finite input falls back to 0.42; clamped to `0.03..6.0`. |
| `PANELCUT_FEEDBACK_WEBHOOK` | FormSubmit AJAX URL | `get_feedback_webhook()` per call / `public_config()` | JSON feedback endpoint. `off`, `none`, `false`, `0`, `disabled`, or empty disables it. |
| `PANELCUT_DEBUG` | automatic | `dev_mode()` per request | Force developer mode on/off. Unset = local hosts count as development. |
| `PYTHONUNBUFFERED` | unset | Python runtime | Optional `"1"` to reduce log buffering on Cloud. |

### Changing limits

Limits live in `panelcut/config.py` and should be changed in one place:

| Constant | Current | Notes |
|---|---|---|
| `MAX_UPLOAD_MB` / `MAX_UPLOAD_BYTES` | 15 MiB | Streamed upload budget. Update copy in `README.md` and docs if changed. |
| `MAX_REQUEST_BYTES` | 16 MiB | `MAX_UPLOAD_BYTES + 1 MiB` overhead; enforced by `ApiGuardMiddleware` using `Content-Length`. |
| Streamlit `server.maxUploadSize` | 20 MB | `.streamlit/config.toml`; keep it above `MAX_UPLOAD_MB` so the app's JSON error wins. |
| `MAX_PDF_COUNT`, `MAX_PDF_PAGES` | 1, 40 | PDF job limits. |
| `MAX_IMAGES` | 10 | Image batch limit. |
| `MAX_IMAGE_PIXELS` / `MAX_TOTAL_IMAGE_PIXELS` | 36 MP / 120 MP | Per-image and total image guards. |
| `MAX_TOTAL_PDF_PIXELS` / `MAX_PAGE_PIXELS` | 500 MP / 64 MP | PDF planning/render guards. |
| `RENDER_WIDTH` | 1600 | Render width for non-native PDF pages. |
| `QUEUE_CAPACITY` | 6 | Waiting jobs (plus 1 active). |
| `MAX_ACTIVE_PER_CLIENT` | 1 | One live job per browser client ID. |
| `MAX_COMPLETED_JOBS` | 12 | Newest terminal jobs retained in memory/disk after completion. |
| `JOB_IDLE_TTL_SECONDS` / `JOB_MAX_TTL_SECONDS` | 45 min / 3 h | Janitor expiry rules. |
| `JANITOR_INTERVAL_SECONDS` | 30 | Cleanup loop wake interval. |
| `PREVIEW_MAX_DIM` / `PREVIEW_QUALITY` | 2200 px / 86 | Card and crop-editor previews. |
| `EXPORT_QUALITY` | 95 | Final JPEG quality. |
| `FEEDBACK_MAX_CHARS` | 1200 | Matches `FEEDBACK_MAX` default in `app.js`; maxlength/counter updates via `public_config()`. |
| `FEEDBACK_RATE_LIMIT` / `FEEDBACK_RATE_WINDOW_SECONDS` | 3 per 600 s | Per job, in memory. |

When changing a limit, also check:

1. `public_config()` in `panelcut/config.py` exposes client-relevant limits (`maxUploadMb`,
   `maxUploadBytes`, `maxPdfPages`, `maxImages`, `queueCapacity`, pixel caps, TTL, feedback
   max chars, feedback enabled, dev mode). Update it if you add a new client-side guard.
2. `app.js` fallback defaults in `applyConfig()` and client validation (`addFiles`,
   `validateQueue`, `startUpload`). UI copy also reads config values where available
   (`landingHTML`, `railHTML`, feedback modal), but hardcoded text in docs must be updated.
3. `panelcut/routes.py` uses `config.MAX_IMAGES + 2` for `request.form(max_files=...)` and
   `config.MAX_REQUEST_BYTES` for the middleware. No extra edit needed if only constants change.
4. Tests in `tests/test_validation.py`, `tests/test_api.py`, and `tests/test_web_jobs.py`
   construct payloads around limits and may assume the current values.
5. `.streamlit/config.toml`, `README.md`, `docs/*.md`, and `handoff.md` references.
6. Cloud memory/disk impact: a single worker keeps memory bounded, but raising pages/pixels/queue
   increases peak resource use and request body exposure.

### Tuning ETA

ETA is calculated in `JobManager` (`panelcut/jobs.py`) from planned megapixels:

- `work_units` = sum of planned page pixels / 1,000,000 (minimum 1 unit per page).
- Active processing estimate = `remaining_units * speed + finalize_estimate`.
- `speed` starts at `SPEED_PRIOR_S_PER_MP` and, once a job has at least
  `SPEED_BLEND_MIN_MP = 6` MP done, blends in the own-job measured speed with weight
  `min(0.65, done_units / 80)`.
- Completed jobs feed a manager-wide EMA: first completed job sets the average; later jobs use
  `alpha = SPEED_EMA_ALPHA = 0.30`.
- Finalize estimate = `0.7 + 0.03 * expected_panels`, with `expected_panels` based on
  `page_count * 1.4` clamped to 1..40; queued-job estimates add 0.8 s slack.

If Cloud jobs are consistently slower than the default prior, measure a real chapter's
`extraction_seconds / work_units` from logs or timing and set `PANELCUT_SPEED_PRIOR` in Secrets
(seconds per megapixel). Do not set an unrealistically low prior; the ETA will correct itself
over the job, but queued-job estimates and the 503 busy ETA start from the prior. Invalid
operator input is safe by design: `_parse_speed_prior` falls back to 0.42 and clamps to
`0.03..6.0`.

### Parsing environment variables safely

Follow the existing pattern when adding an env-backed numeric setting:

```python
import math

def _parse_speed_prior(raw: str | None) -> float:
    """Parse the ETA prior, falling back to 0.42 on bad operator input."""
    try:
        value = float(raw) if raw not in (None, "") else 0.42
    except (TypeError, ValueError):
        return 0.42
    if not math.isfinite(value):
        return 0.42
    return min(SPEED_MAX_S_PER_MP, max(SPEED_MIN_S_PER_MP, value))
```

Do not let malformed environment values crash module import; Cloud starts fresh with secrets
pasted by hand, and a typo should not take the app down.

## 3. Tests and QA

### Unit and API tests

Install the test runner if the environment does not already have it (`pytest` is a local dev
dependency and is not in the runtime `requirements.txt`):

```powershell
python -m pip install pytest
python -m pytest tests/ -q
```

At the v1.1.0 audit: **27 passed** (one third-party anyio deprecation warning). Coverage by file:

| File | What it checks |
|---|---|
| `tests/test_core.py` | Extractor regression: strip output, cross-page stitching, classic LTR/RTL page order, PNG masters with progress/cancel, page pixel cap. |
| `tests/test_validation.py` | Options/form booleans, display name sanitizing, valid staging, file rules, fake PDF/encrypted PDF, page count, size and pixel limits. |
| `tests/test_web_jobs.py` | `JobManager`: PDF/image edits, rotate/crop/delete/restore/export, queue capacity and client limit, janitor TTL cleanup. |
| `tests/test_api.py` | Starlette TestClient over all routes: health, upload/poll/preview/edit/export flow, multipart validation errors, safe speed-prior env parsing, client busy/queue full, request size guard, duplicate naming/export, feedback validation/forwarding/rate limit/failure/disable, anonymous payload. |
| `tests/fixtures.py` | Synthetic PDF/image fixtures used by the suite. |

Run a single test while iterating:

```powershell
python -m pytest tests/test_api.py -q
python -m pytest tests/test_api.py::test_multipart_validation_errors_return_422 -q
```

### JS syntax check

```powershell
node --check panelcut/assets/app.js
```

There is no frontend bundler or package.json; `app.js` is a plain ES module read by
`ui_app.py`.

### Playwright browser QA (optional, dev-only)

Extra packages outside `requirements.txt`: `playwright`, `pytest`, and Chromium. Then:

```powershell
python -m pip install playwright pytest
python -m playwright install chromium
```

Terminal 1, with fixtures generated and a mock feedback server:

```powershell
python tests/e2e/make_fixtures.py
$env:PANELCUT_DATA_DIR = "$env:TEMP\panelcut_e2e_jobs"
$env:PANELCUT_FEEDBACK_WEBHOOK = "http://127.0.0.1:8765/feedback"
python -m streamlit run streamlit_app.py --server.port 8501 --server.headless true
```

Terminal 2:

```powershell
$env:PANELCUT_QA_DIR = "$env:TEMP\panelcut_e2e_qa"
$env:PANELCUT_URL = "http://localhost:8501"
python tests/e2e/e2e_flow.py      # upload, review, crop, duplicate, undo, ZIP, feedback, resume, PDF, expiry
python tests/e2e/e2e_states.py    # validation banners, queue + 503, cancel, responsive, a11y, reduced motion
python tests/e2e/perf_chapter.py  # 30-page ETA/memory measurement
```

`e2e_flow.py` starts `tests/e2e/mock_feedback_server.py` in-process on `127.0.0.1:8765` and
asserts the JSON payload and Origin/Referer headers. If the app under test does not have
`PANELCUT_FEEDBACK_WEBHOOK` pointed at that mock, the feedback checks are skipped with a
warning. `e2e_states.py` does not need the mock webhook. QA screenshots and artifacts go to
`PANELCUT_QA_DIR` (default `tests/e2e/_qa`, gitignored). Use the temp directory outside the
repo if you want to keep the working tree clean.

At the v1.1.0 audit, both `e2e_flow.py` and `e2e_states.py` passed against a local server.
Expected console noise: HTTP 422 errors for validation checks and the intentional 503 queue
test. `e2e_flow.py` also expects the simulated feedback rejection 502/console error.

### Quick API smoke test

```powershell
Invoke-RestMethod "http://localhost:8501/api/health" | ConvertTo-Json
```

Then exercise upload, poll, preview, PATCH, duplicate, and export manually or with the E2E
scripts.

## 4. Adding or changing API endpoints

Routes are plain Starlette handlers assembled in `build_routes(manager_getter)` in
`panelcut/routes.py`. Patterns to follow:

1. **Auth:** call `_require_token(request)` for job endpoints.
2. **Blocking work:** wrap manager/media calls in `await run_in_threadpool(...)`.
3. **Errors:** raise `ValidationError` (422 by default) or `ApiError(message, code=...,
   status_code=...)` from route code and catch `ApiError` to return `_error_response(exc)`.
   This yields the standard JSON envelope. Unexpected exceptions get a logged 500 with a
   friendly message.
4. **JSON responses:** use `_json(body, status_code=...)` so `Cache-Control: no-store` is set.
   File responses can pass explicit cache headers; `ApiGuardMiddleware` adds security headers
   if missing.
5. **Register:** add `Route("/api/...", handler, methods=[...])` to the returned list. Keep
   static/prefix order sensible around `/api/jobs/{job_id}` routes.
6. **Update docs:** add the endpoint to `docs/API.md` (and cross-link from
   `docs/ARCHITECTURE.md` if the flow changes).
7. **Test:** add a TestClient test in `tests/test_api.py` covering success, validation errors,
   auth failures, and any state change.

Example handler shape:

```python
async def restore_panel(request: Request) -> Response:
    mgr = manager_getter()
    try:
        token = _require_token(request)
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValidationError("Send a JSON object.", code="bad_request")
        result = await run_in_threadpool(
            mgr.some_job_operation, request.path_params["job_id"], token, payload)
        return _json(result)
    except ApiError as exc:
        return _error_response(exc)
    except Exception:
        logger.exception("restore_panel failed")
        return _json({"error": {"code": "internal_error", "message": "Could not save this change."}}, 500)
```

If a handler uses blocking file IO or rendering, keep it in the threadpool. If it changes a
completed job's geometry, bump the relevant panel/job revisions and regenerate the preview
outside the manager lock; see `JobManager.patch_panel` and `media.build_preview`.

### Working on the frontend

- Frontend code is in `panelcut/assets/app.js` (vanilla JS), `app.css` (shadow-root styles),
  and `app.html` (skeleton). There is no build step.
- Event delegation uses `data-action` attributes on elements and one root click handler
  (`onRootClick`). Add a branch there plus render markup. Keep server text escaped with `esc()`
  or set via `textContent`.
- `state.pending` guards prevent duplicate concurrent edit requests. Keep it updated on both
  success and failure paths.
- Preserve focus and scroll behavior: modals set `viewEl.inert`, trap Tab in
  `onWindowKeyDown`, restore scroll and focus on close, and use `scrollRootToEl` instead of
  `scrollIntoView`.
- After a JS edit run `node --check panelcut/assets/app.js` and, if possible, the Playwright
  scripts (`e2e_flow.py` and `e2e_states.py`). Remember the component receives new data only
  on Streamlit reruns; hot reload is disabled (`runOnSave = false`, `fileWatcherType = "none"`
  in `.streamlit/config.toml`), so restart the server or at least refresh the page after
  editing assets during local dev. If Streamlit caches the old component module, restart
  `streamlit run`.

### Working on the extractor

- Core modules are imported both as package (`manhwa_extractor.*`, relative imports) and from
  repo root (direct imports). Keep the `try: from .x import ... except ImportError: from x
  import ...` pattern in `pipeline.py` and `panelcut/validation.py` if you add imports.
- Quality defaults live in `Options` and are selected by `cli.py` and
  `panelcut/validation.py` (`options_from_form`). The web intentionally fixes mode `auto`,
  width 1600, `keep_filler=False`, quality 95.
- Keep the conservative principle: when in doubt, keep artwork rather than drop it. Update
  `tests/test_core.py` for segmentation/classification changes and `README.md` /
  `docs/EXTRACTOR.md` for behavior changes.
- Run at least `python -m pytest tests/test_core.py -q` after extractor edits, and generate a
  synthetic chapter with `tests/e2e/make_fixtures.py` or `tests/e2e/perf_chapter.py` when
  checking performance/memory.

## 5. Feedback operations

- **Default provider:** FormSubmit AJAX endpoint defined in `panelcut/config.py` as
  `FEEDBACK_WEBHOOK_DEFAULT`. It emails the configured inbox. The first submission triggers
  FormSubmit's activation email; click the link once. Until activated, submissions are
  rejected and users see the friendly error plus mailto fallback.
- **Disable:** set `PANELCUT_FEEDBACK_WEBHOOK` to `off`, `none`, `false`, `0`, `disabled`, or
  empty. The frontend hides entry points through `publicConfig.feedbackEnabled`; the API
  returns 503 `feedback_unavailable` if a stale page still sends.
- **Switch provider:** point `PANELCUT_FEEDBACK_WEBHOOK` at any HTTPS endpoint that accepts a
  JSON POST and returns a JSON success response. See the contract in
  [DEPLOYMENT.md](DEPLOYMENT.md#feedback-webhook-contract). The deliverer treats HTTP errors,
  timeouts (10 s), HTML responses, and JSON `success: "false"`/`false`/`"0"`/`"no"` as
  failures. It uses `urllib.request` with standard library only.
- **Testing without real mail:** set the webhook to `http://127.0.0.1:8765/feedback` and run
  `python tests/e2e/mock_feedback_server.py`, or let `tests/e2e/e2e_flow.py` start the mock
  in-process. The mock records request headers/payloads and can simulate rejection with
  messages starting with `[reject]`.
- **Privacy:** the payload never includes job ID, token, file names, client ID, or user
  identity. Logs include only category and delivery diagnostics, never the note text. Keep it
  that way when editing `feedback.py` or `jobs.prepare_feedback`.
- **Rate limiting:** 3 notes per job per 600 seconds, tracked in `JobManager._feedback_hits`
  and pruned when it grows beyond 64 entries. A restart clears the counters.

## 6. Storage and cleanup

Default paths on Cloud (Linux): `/tmp/panelcut_jobs`. On Windows local dev:
`%TEMP%\panelcut_jobs`. Override only with `PANELCUT_DATA_DIR`.

```text
<data_dir>/
├── incoming/upload_<rand>/input/        # staging during validation; deleted on failure or moved on admission
└── jobs/<job_id>/
    ├── input/                           # chapter.pdf or 001.jpg, 002.png ...
    ├── original/                        # page_XXX_panel_YYY.png masters (duplicates share one)
    ├── previews/                        # pNNNN_rRR.jpg and pNNNN_full_rotD.jpg
    └── export/                          # panelcut_<job_id>_r<rev>.zip cache
```

Cleanup guarantees:

- Validation failures delete their staging directory.
- Admission rejections (409 client busy, 503 queue full) delete the staged directory.
- Cancel deletes queued job directories immediately; processing jobs clean up when the worker
  observes cancellation.
- `_evict_completed_locked` keeps only the newest 12 terminal jobs when a job finishes and
  deletes older ones and their folders.
- `cleanup_expired` runs every 30 s and deletes terminal jobs idle longer than 45 min or
  created more than 3 h ago. In-flight jobs are never TTL-evicted.
- On manager construction, `_cleanup_orphans()` deletes everything left under `jobs/` and
  `incoming/` from a prior process. This is what clears Cloud restarts/hibernation.
- After a job finishes, `_release_memory()` runs `gc.collect()` and `malloc_trim(0)` on Linux.

To reset local dev storage manually, stop the server and delete the `PANELCUT_DATA_DIR`
directory. Never run cleanup against a path containing non-PanelCut files.

## 7. Security checklist before each deploy

- [ ] No secrets or tokens in diff: `.streamlit/secrets.toml` is ignored; check `git status`
      and `git diff --cached` before committing.
- [ ] `PANELCUT_DEBUG` is not set to a truthy value on public Cloud unless intentionally
      debugging and remembered to revert.
- [ ] No new unauthenticated access to job files; job endpoints call `_require_token`.
- [ ] Token comparisons still use `hmac.compare_digest` (`JobManager._auth_locked`).
- [ ] Any new upload path goes through `stage_upload`, never trusts client filenames as paths,
      and preserves the byte/pixel/page caps. New streamed fields must participate in the
      remaining-byte budget.
- [ ] New HTML/JS interpolation escapes untrusted text (`esc()` or `textContent`).
- [ ] Feedback payload/logging still exclude message contents and job identifiers.
- [ ] `/api/*` responses still inherit `no-store`, `nosniff`, and `no-referrer` unless a
      handler intentionally sets a static-image cache header.
- [ ] `requirements.txt` stays pinned/correct; dependencies are not added casually because
      Cloud builds from this file and every package increases attack surface/build time.
- [ ] No `packages.txt` unless a real native dependency is added (Poppler is not needed).
- [ ] `streamlit_app.py` remains the Cloud main file and `st.App` wiring is intact.

## 8. Release checklist

1. Run `python -m pytest tests/ -q` (expect 27 passed at v1.1.0).
2. Run `node --check panelcut/assets/app.js`.
3. If editing backend/frontend behavior, run the Playwright scripts locally
   (`e2e_flow.py`, `e2e_states.py`) against a fresh server and mock feedback webhook; stop the
   server afterward and confirm no listener remains on port 8501.
4. Scan user-facing text for em dashes if that style policy is active; keep docs consistent
   with code. Avoid em dashes in new copy.
5. Update `panelcut/config.py` `VERSION` for a release and note the change in `handoff.md`.
   Update `README.md` / docs if limits, endpoints, UI flows, or deployment steps changed.
6. Review `git status` and `git diff`; commit only intended files.
7. Push to the tracked GitHub branch and watch the Streamlit Cloud build.
8. Run the post-deploy smoke checklist in [DEPLOYMENT.md](DEPLOYMENT.md): `/api/health`, page
   assets/fonts, image upload, crop/rotate/duplicate/undo, ZIP + manifest, PDF, queue/cancel,
   feedback delivery and activation.
9. Verify idle state: `/api/health` should show `active: false`, `queued: 0`.

## 9. Common local problems

| Problem | Fix |
|---|---|
| `streamlit` command not found | Use `python -m streamlit run streamlit_app.py` from the activated virtualenv, or check `pip show streamlit`. |
| Port 8501 already in use | Stop the previous server (`Get-NetTCPConnection -LocalPort 8501 -State Listen`), or run with `--server.port 8502` and set `PANELCUT_URL` for Playwright. |
| Changes to `app.js`/`app.css` not visible | Refresh/restart the Streamlit server; file watcher and run-on-save are disabled in `.streamlit/config.toml`. Hard refresh may also be needed if static assets were cached. |
| Upload returns 413 from Streamlit instead of JSON | Check `.streamlit/config.toml` has `maxUploadSize = 20`; make sure the app's middleware is active and the request is multipart with a valid `Content-Length`. |
| Feedback always fails locally | Start the mock server or point `PANELCUT_FEEDBACK_WEBHOOK` at `http://127.0.0.1:8765/feedback`; set it to `off` if you just want the UI hidden. Local dev mode shows the upstream detail in the popup. |
| Playwright failures after previous run | Ensure the server is running on the URL in `PANELCUT_URL`, fixtures exist in `PANELCUT_QA_DIR` (run `make_fixtures.py`), and port 8765 is free for the mock feedback server. |
| Tests fail due to stale jobs/data | Tests create isolated `tmp_path` managers; if you ran manual checks against the repo's temp folder, clear `PANELCUT_DATA_DIR` after stopping the app. |
| Stale Python imports | Restart Streamlit; it caches imported modules in the running process. |
