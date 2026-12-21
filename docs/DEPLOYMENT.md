# Deploying PanelCut on Streamlit Community Cloud

This guide explains how Streamlit Community Cloud deploys an app, how this repository maps onto
that model, and the exact steps to deploy PanelCut tonight. It also covers dependencies,
secrets, Poppler/system packages, and post-deploy checks.

## 1. What Streamlit Community Cloud does

Streamlit Community Cloud hosts an app directly from a GitHub repository. When you create an
app or push to its tracked branch, Cloud roughly does this:

1. Clones the selected repository and branch into a Linux container.
2. Installs Python dependencies from the dependency file in the repository root. If
   `requirements.txt` is present, Cloud installs it and it takes precedence over other
   dependency formats. Keep one source of truth: `requirements.txt`.
3. Installs any apt packages listed one per line in a root `packages.txt`, if that file exists.
   This repository intentionally has no `packages.txt`.
4. Launches the configured **Main file path** with Streamlit's server on the container's
   assigned port, then routes the public `*.streamlit.app` URL to it.
5. Streams build and runtime logs to the "Manage app" panel. Every later push to the tracked
   branch triggers a new deploy.

Important platform defaults and behavior (from Streamlit's docs at the time of writing):

| Topic | Community Cloud behavior |
|---|---|
| Python version | Default is Python 3.12. You can choose another version in Advanced settings; Python 3.12 or 3.13 is recommended for PanelCut. |
| Hosting region | US by default. This adds latency for visitors far away but does not change behavior. |
| Compute | Shared container. Limits on the Free tier are about 2 CPU cores and 2.7 GB RAM maximum, with 50 GB ephemeral disk. CPU is burstable and shared. |
| Filesystem | Ephemeral. Files written at runtime are not guaranteed to survive a restart, redeploy, or hibernation. There is no persistent volume on Free. |
| Hibernation | Apps with no traffic for 12 hours sleep. The next visit wakes the app, which can take several seconds (cold start). |
| Process model | One app container per app. There is no separate background worker service or managed queue. |
| Secrets | Stored separately from GitHub in the app's settings. Top-level TOML keys are promoted to environment variables before the app starts. |
| Updates | Pushing to the tracked branch redeploys the app. Rapid pushes can hit Cloud's app-update limit (about 5 updates per minute), so batch commits. |

Streamlit also applies some platform-level config overrides on Community Cloud. Per its docs,
these include `client.showErrorDetails = false`, `runner.fastReruns = true`,
`server.runOnSave = true`, `server.enableXsrfProtection = false`, and
`browser.gatherUsageStats = true`. A committed `.streamlit/config.toml` still controls the
options that matter to PanelCut here (`server.maxUploadSize`, headless mode, toolbar mode, and
theme). PanelCut does not depend on any of the overridden flags for correctness or security;
its own API middleware and app logic enforce limits and headers.

## 2. How this repository maps to Cloud

The deployment entrypoint is **`streamlit_app.py`** at the repository root.

| Item | Path | Required on Cloud? | Notes |
|---|---|---|---|
| Main file | `streamlit_app.py` | Yes | `st.App(...)` wraps the Streamlit page and attaches `/api/*` routes, middleware, lifespan hooks, and exception handling. |
| Streamlit page | `ui_app.py` | Yes | Loaded by `st.App`. Sets page config, fonts, chrome-hiding CSS, and mounts the CCv2 component. |
| Web package | `panelcut/` | Yes | Routes, job manager, validation, media helpers, feedback forwarding, and all frontend assets under `panelcut/assets/`. |
| Extractor modules | `pipeline.py`, `pdf_source.py`, `segment.py`, `classify.py` | Yes | Imported directly from the repo root by the web worker and validation. |
| Dependencies | `requirements.txt` | Yes | Pins `streamlit==1.66.1` (needed for `st.App` and CCv2) plus extractor packages. |
| Streamlit config | `.streamlit/config.toml` | Yes, committed | Sets headless server, `maxUploadSize = 20`, no file watcher, no usage stats locally, minimal toolbar, error details off, and the paper/vermilion theme. |
| System packages | `packages.txt` | No | Do not add one for this app. See section 5. |
| Secrets | Streamlit app settings | Optional | See section 6. Never commit `.streamlit/secrets.toml`. |
| Optional CLI / tests / docs / handoff | `cli.py`, `tests/`, `docs/`, `handoff.md`, `design-system/` | No | Harmless to deploy; `tests/` and docs are not imported by the app. |

### Runtime shape on Cloud

Streamlit Cloud starts one process when the app wakes:

```text
Streamlit server (st.App ASGI app in streamlit_app.py)
├── Streamlit UI/websocket serving ui_app.py -> CCv2 component
├── /api/* Starlette routes (panelcut/routes.py)
├── JobManager singleton: 1 worker thread + 1 janitor thread
└── Ephemeral temp storage: /tmp/panelcut_jobs/{incoming,jobs}
```

- The lifespan hook in `streamlit_app.py` calls `get_manager()` on startup. The manager
  deletes leftover `incoming/` and `jobs/` directories from any prior process, starts the
  worker and janitor threads, and starts clean.
- The browser loads the page, then the CCv2 component talks to `/api/*` directly on the same
  origin. Streamlit's websocket is only used to deliver the page/component; uploads, polls,
  edits, previews, feedback, and ZIP downloads do not travel over it.
- Heavy work stays off the ASGI event loop: route handlers call blocking validation, manager
  methods, preview rendering, feedback delivery, and ZIP building through
  `starlette.concurrency.run_in_threadpool`. Extraction itself runs on the single worker
  thread. `cv2.setNumThreads(2)` keeps a job friendly to the shared CPU quota.
- Because there is one container and one worker, queue policy is simple: one active job plus
  six waiting jobs, FIFO, one active job per browser client. Files are stored only on the
  container's temp disk and are deleted after 45 minutes idle, 3 hours total, on cancellation,
  on eviction beyond the 12 newest completed jobs, or on restart.

### What happens during hibernation or restart

A sleeping app loses its in-memory jobs and temp files. When a visitor wakes it:

- the new process starts with an empty manager and cleans any orphaned directories;
- a browser trying to resume an old `?job=...&token=...` URL gets 404 `expired` and shows
  the "This session has expired or no longer exists" notice with a fresh upload path;
- an in-flight upload or job that was running when the container stopped is gone; the browser
  sees the same expiry/invalid-session path and asks the user to upload again.

This is expected, not a bug. There is no database or persistent disk on Free.

## 3. Deploy tonight: step by step

### 3.1 Preflight locally

From the repository root:

```powershell
python -m pytest tests/ -q
node --check panelcut/assets/app.js
git status --short
```

Expected: all pytest tests pass (27 at the time of the v1.1.0 audit), JS syntax check is
clean, and the working tree contains only intended changes. Browser E2E is optional before
deploy (see [MAINTENANCE.md](MAINTENANCE.md)).

Make sure the files Cloud needs are committed:

```powershell
git add requirements.txt streamlit_app.py ui_app.py panelcut pipeline.py pdf_source.py segment.py classify.py .streamlit/config.toml .gitignore README.md docs/
git commit -m "PanelCut v1.1.0: audit fixes and documentation"
git push origin master
```

Use your actual branch name if it is not `master`. Never commit `.streamlit/secrets.toml`; it
is listed in `.gitignore`.

### 3.2 Create the app in Streamlit Community Cloud

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app** (or **New app**) -> **Deploy a public app from GitHub** (private repos
   are supported once Cloud has GitHub access).
3. Pick the repository and branch (for example `master`).
4. Set **Main file path** to `streamlit_app.py`. It must be this file, not `ui_app.py`; the
   `/api/*` routes and job manager are attached by `streamlit_app.py`.
5. Optionally set the app URL subdomain.
6. Open **Advanced settings**:
   - Choose Python **3.12** (3.13 also works; avoid unpinned older versions).
   - Paste secrets if you need any (section 6). Plain defaults need no secrets.
7. Click **Deploy**. Watch the build logs in the dashboard. The first build installs pip
   packages only. There is no apt step because there is no `packages.txt`.

### 3.3 First-run activation and checks

1. Open the app URL and follow the smoke checklist in section 8.
2. Send one real feedback note through the popup. FormSubmit will email a one-time activation
   link to `ayandeep76@gmail.com`. Click that link once, then send another test note to verify
   delivery. Until activation, the popup shows a friendly failure message with a mailto
   fallback and the API returns 502 `feedback_failed`.
3. If you prefer not to expose feedback, set `PANELCUT_FEEDBACK_WEBHOOK = "off"` in Secrets and
   reboot. The feedback buttons disappear and the API returns 503 `feedback_unavailable`.

## 4. Streamlit Cloud vs. local development

| Aspect | Local | Streamlit Community Cloud |
|---|---|---|
| Command | `python -m streamlit run streamlit_app.py` | Cloud launches the same main file with its own server flags. |
| URL | `http://localhost:8501` | `https://<your-app>.streamlit.app` |
| Config | Reads `.streamlit/config.toml` | Uses committed config plus Cloud platform overrides. |
| Secrets | Environment variables in your shell, or optional `.streamlit/secrets.toml` | Top-level keys pasted into app Secrets become env vars. |
| Storage | OS temp directory, usually `%TEMP%\panelcut_jobs` on Windows | `/tmp/panelcut_jobs` on Linux (ephemeral). |
| Lifespan | Ends when you stop the terminal process | Ends on redeploy, crash, or hibernation; temp files vanish. |
| Dev mode | On automatically for `localhost`/`127.0.0.1`/`*.local` | Off by default on `*.streamlit.app` unless `PANELCUT_DEBUG` forces it on. |
| Browser testing | Playwright scripts can target `http://localhost:8501` | Use the smoke checklist; Playwright scripts default to localhost but `PANELCUT_URL` can point anywhere reachable. |

## 5. Dependencies, system packages, and Poppler

### What PanelCut actually uses

`requirements.txt` installs only Python packages:

```text
numpy>=1.26
opencv-python-headless>=4.10
pymupdf>=1.24
Pillow>=10.0
streamlit==1.66.1
python-multipart>=0.0.9
```

- **PDF handling:** `pymupdf` (the PyMuPDF package). It bundles the MuPDF engine inside its
  Python wheel. It is used for opening PDFs, page counts, encryption checks, native embedded
  image extraction (`doc.extract_image`), and rendering non-native pages (`page.get_pixmap`).
- **Image processing:** `opencv-python-headless` bundles the OpenCV libraries without GUI
  dependencies; `Pillow` validates image integrity and acts as a fallback decoder; `numpy` is
  the array layer.
- **Web layer:** `streamlit==1.66.1` provides `st.App` and Custom Components v2;
  `python-multipart` lets Starlette parse multipart uploads.

There is **no Poppler dependency**. The repository has no `pdf2image` import, no `pdftoppm`
call, no `pdfinfo` call, and no `packages.txt`. A repository-wide search for `poppler`,
`pdf2image`, and `pdftoppm` yields nothing outside this documentation. This is why the app
deploys with only a pip install step.

### Why other Streamlit PDF apps need `packages.txt`

Many Streamlit PDF examples use `pdf2image`, which is a thin Python wrapper around Poppler's
`pdftoppm`/`pdfinfo` command-line binaries. Those binaries are C/C++ system programs, not pip
wheels, so on Streamlit Community Cloud those apps add a root `packages.txt` file:

```text
# ONLY if an app uses pdf2image / Poppler. PanelCut does NOT need this.
poppler-utils
```

Cloud runs `apt-get` for each line in `packages.txt` on its Linux image. If you ever rewrite
`pdf_source.py` to use `pdf2image` (or shell out to `pdftoppm`), then and only then:
1. add `pdf2image` to `requirements.txt`,
2. add `packages.txt` with `poppler-utils`,
3. install Poppler locally too (for example `poppler` via Homebrew or a Windows Poppler build)
   and update the docs.

For the current PyMuPDF implementation, adding `packages.txt` would be useless overhead.
Do not add it tonight.

### Python wheels on Cloud

All six dependencies have Linux wheels for Python 3.12/3.13, so the Cloud build should not
need a compiler. Keep `streamlit==1.66.1` pinned: older Streamlit releases do not have the
`st.App` API or the CCv2 component interface this app relies on.

## 6. Configuration, environment variables, and secrets

All runtime settings are optional environment variables read in `panelcut/config.py` /
`panelcut/jobs.py`:

| Variable (legacy alias) | Default | Notes |
|---|---|---|
| `PANELCUT_FEEDBACK_WEBHOOK` | `https://formsubmit.co/ajax/ayandeep76@gmail.com` | JSON webhook for anonymous feedback. Set to `off`, `none`, `false`, `0`, `disabled`, or empty to disable and hide the UI. |
| `PANELCUT_SPEED_PRIOR` (`CUTLINE_SPEED_PRIOR`) | `0.42` seconds per megapixel | Starting ETA prior. Invalid/non-finite input falls back to 0.42; all values are clamped to `0.03..6.0`. The ETA adapts using own-job measurements and a manager-wide EMA. |
| `PANELCUT_DEBUG` | automatic | `1`/`true`/`yes`/`on`/`dev` forces developer mode on; `0`/`false`/anything else forces it off (when non-empty). When unset, local hosts count as development. Developer mode adds upstream feedback delivery details to errors and logs them in the browser console. Leave unset or `0` on Cloud. |
| `PANELCUT_DATA_DIR` (`CUTLINE_DATA_DIR`) | `<OS temp>/panelcut_jobs` | Root of ephemeral job storage. Leave unset on Cloud so it uses `/tmp/panelcut_jobs`. Never point it into the repository directory. |

### Adding secrets on Cloud

In the app dashboard: **Manage app -> Settings -> Secrets** (or Advanced settings during
creation), paste top-level TOML key/value pairs, and save. Example:

```toml
PANELCUT_FEEDBACK_WEBHOOK = "https://formsubmit.co/ajax/ayandeep76@gmail.com"
PANELCUT_SPEED_PRIOR = "0.42"
# Keep developer mode off on a public app:
# PANELCUT_DEBUG = "0"
# Leave storage at the temp default:
# PANELCUT_DATA_DIR = "/tmp/panelcut_jobs"
# Optional: unbuffered logs if Cloud logs seem delayed:
# PYTHONUNBUFFERED = "1"
```

Rules to remember:

- Keys must be **top-level**. Values in a TOML table/section become part of `st.secrets`, not
  environment variables, and `os.environ.get(...)` will not see them.
- Quote values as strings. Environment variables are strings; `_parse_speed_prior` and the
  other readers handle string parsing safely.
- Saving secrets does not magically update a running process. Reboot or redeploy the app after
  changing secrets. The manager reads the storage path at startup, and `config.py` parses the
  speed prior at import time.
- `PANELCUT_DEBUG=1` makes failed feedback responses include upstream diagnostics in
  `error.detail` and in the browser console. Use it only temporarily for debugging. It does
  not expose the feedback text in logs, but it is unnecessary on production.

### Feedback webhook contract

The default is FormSubmit's AJAX endpoint. The server POSTs JSON with `Content-Type:
application/json` and a 10 second timeout. Payload keys: `category` (label such as
"Feature idea"), `message`, `app` ("PanelCut"), `version`, `submitted_at` (UTC ISO-8601),
`_subject`, `_template`, and `_captcha`. It also sends the browser's bare `Origin` header and
`Referer: <origin>/` when available. The browser's full URL is never sent, so the job token is
never forwarded. If you point the webhook at another service:

- it must accept a JSON POST and return HTTP 2xx with a JSON body (FormSubmit-style);
- a JSON body with `success` set to `"false"`, `false`, `"0"`, or `"no"` is treated as a
  rejection;
- an HTML response or non-JSON confirmation is treated as a failure;
- no authentication headers are added; if your endpoint needs a secret, put it in the URL or
  swap in a small proxy, and keep that secret out of the repo.

## 7. Post-deploy smoke checklist

Run these against the public URL after the build finishes.

### 7.1 Health and routing

```powershell
$base = "https://<your-app>.streamlit.app"
Invoke-RestMethod "$base/api/health" | ConvertTo-Json
```

Expect JSON like:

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

If `/api/health` returns an HTML 404 instead of JSON, Cloud is not running `streamlit_app.py`
or the route registration failed; check the main file path and build logs.

### 7.2 Landing page and assets

- Page title shows "PanelCut | Manhwa panel extractor" and the PanelCut favicon appears.
- The page fills the viewport with the paper/ink/vermilion design and no Streamlit header,
  toolbar, footer, or hamburger menu shows.
- Fonts render as Anton (display), DM Sans (body), Instrument Serif (italic accent), and
  JetBrains Mono (labels). DevTools Network should show fonts coming from
  `/api/assets/fonts/*.woff2` on the app's own domain, not a CDN.
- No browser console errors on load.

### 7.3 Upload, review, edit, export

1. Upload 2 or 3 small JPG/PNG images.
2. Confirm the progress view shows upload progress, then queue/extract progress with a
   sensible ETA and step states, and reaches review.
3. In review: click a panel, crop it, apply. Reopen, rotate 90 degrees (this saves
   immediately), then close. Duplicate a panel and confirm it appears directly after the
   source with a `_2` suffix. Delete a panel, press Undo within 7 seconds, and confirm it
   returns. Switch to the Deleted tab, restore from there, and test Restore all after deleting
   multiple panels.
4. Click Download ZIP. Confirm the downloaded filename looks like `panelcut_<name>.zip`, the
   archive contains full-quality JPEGs and `manifest.json`, and the optional feedback popup
   appears about a second later.
5. Click Home mid-job on a later test and confirm `/api/health` returns to idle.

### 7.4 PDF and limits

- Upload one 20 to 40 page chapter PDF. Confirm native-looking panels, progress, ETA, and a
  ZIP with `panelcut_<pdfname>.zip`.
- Confirm oversized or invalid uploads show friendly inline errors (not a Streamlit error
  page). The app enforces 15 MiB per job; Streamlit's `maxUploadSize` is 20 so PanelCut's JSON
  response wins at the boundary.
- Optional API check for malformed multipart:

```powershell
curl.exe -s -X POST "$base/api/jobs" `
  -H "Content-Type: multipart/form-data; boundary=broken" `
  --data-binary "not-a-valid-multipart-body"
```

Expect HTTP 422 with `"code": "bad_upload"` in the JSON error envelope.

### 7.5 Queue, cancel, expiry, and feedback

- Open two browser contexts and confirm a second job from the same browser is rejected with
  409 `client_busy`, while another browser can queue behind the active job. A seventh waiting
  job returns 503 `busy` with an ETA.
- Cancel a queued job and a processing job; both should clean up and eventually show
  `/api/health` back to idle.
- Send a feedback note after activation and confirm it arrives at the configured inbox. Try
  `PANELCUT_FEEDBACK_WEBHOOK=off` behavior only if you plan to disable feedback, then
  restart.
- Optional renewal check: after a redeploy or hibernation, an old `?job=...` link shows the
  expired-session notice instead of a broken page.

## 8. Operating the deployed app

### Redeploying changes

- Push to the tracked branch. Cloud redeploys automatically. Watch the build and boot logs in
  **Manage app**.
- If you changed `.streamlit/config.toml`, secrets, or Python dependencies, save/commit and use
  the dashboard's **Reboot app** action if the change does not appear after redeploy. Config
  and environment values are read at process start.
- Keep commits batched. Cloud allows only a small number of app updates per minute (about 5).
- Roll back by reverting the commit and pushing, or redeploying an earlier commit from the
  dashboard. Temp jobs from the previous revision are cleared on restart.

### Logs

- Build logs and runtime logs live in **Manage app** in the Streamlit Cloud dashboard.
- The extractor prints page progress with `flush=True`; route and worker errors go through
  Python `logging`. Feedback delivery failures log only the category and diagnostics, never
  the note text.
- If runtime log lines appear delayed, set top-level secret `PYTHONUNBUFFERED = "1"` and
  reboot the app.

### Resource limits and behavior under load

- Expect roughly 2 shared CPU cores and 2.7 GB RAM maximum on Free. The design assumes one
  job at a time and a small queue, which keeps peak memory bounded.
- Local 30-page chapter measurements were about 32 s processing, 35 s wall time, and 618 MB
  peak RSS. Cloud CPUs can be slower and bursty; the 0.42 s/MP ETA prior adapts using own-job
  measurements (from 6 MP onward) and a manager-wide EMA. If the first jobs on Cloud are
  consistently slower, set `PANELCUT_SPEED_PRIOR` to a measured value in seconds per
  megapixel.
- Large PDFs or images can still hit the memory ceiling. The API returns a friendly terminal
  `out_of_memory` message, but the app process may be restarted by the platform; temp jobs are
  lost and the user uploads again. The existing 40 page / 500 MP PDF and 120 MP image caps are
  the main guardrails.
- There is no autoscaling or second instance. Queue waiting time is shown honestly with an
  ETA, and a full queue returns 503 with a retry button while files stay in the browser tab.

### Security notes for the deployment

- **No secrets are required for a default deploy.** If you add `.streamlit/secrets.toml` for
  local testing, it is ignored by Git.
- Do not set `PANELCUT_DEBUG=1` on a public app except while actively debugging. Developer
  mode adds upstream feedback delivery diagnostics to 502 responses and browser console logs.
- Job URLs contain a random token. Sharing a `?job=...&token=...` URL gives the recipient
  access to that job until expiry. There are no accounts, cookies for job state, or access
  logs of panel content.
- The app's `/api/*` middleware enforces the 16 MiB request body cap, `no-store` defaults,
  `nosniff`, and `no-referrer` headers. Streamlit's own `maxUploadSize = 20` sits above the
  app cap so oversized multipart requests receive JSON errors rather than a generic Streamlit
  page.
- Nothing is permanently stored. Completed jobs are retained in memory only as the 12 newest
  terminal jobs on that process, and on disk until idle/max TTL, eviction, cancellation, or
  restart.

## 9. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Build log fails during pip install | Dependency resolution issue or wrong repo layout. | Confirm `requirements.txt` is at repo root and includes `streamlit==1.66.1`; rebuild. There should be no compiler needed. |
| App loads only generic Streamlit page, `/api/health` is HTML 404 | Main file path is `ui_app.py` or another file, not `streamlit_app.py`. | Set Main file path to `streamlit_app.py` in app settings and redeploy. |
| `AttributeError: module 'streamlit' has no attribute 'App'` or CCv2 errors | Streamlit version not pinned/installed as 1.66.1. | Keep `streamlit==1.66.1` in `requirements.txt`; clear/rebuild. |
| `ModuleNotFoundError: panelcut` or `pipeline` | Main file or launch directory not the repo root, or repo was restructured. | Keep `streamlit_app.py`, `panelcut/`, and core `.py` files at repository root. |
| Fonts missing or fallback fonts show | Font files not committed, or `/api/assets/fonts/...` returns 404. | Commit `panelcut/assets/fonts/*.woff2`; check Network; verify the filename is in `FONT_NAMES` in `panelcut/config.py`. |
| Browser shows generic "Upload failed" or 413 page instead of PanelCut message | `server.maxUploadSize` too low or proxy rejected before the app. | Keep `.streamlit/config.toml` committed with `maxUploadSize = 20`; remember the app cap is 15 MiB. |
| 503 `busy` screens | Queue full (1 active + 6 waiting). | Wait for the shown ETA or ask users to retry; monitor `/api/health`. Nothing is wrong with the deployment. |
| 409 `client_busy` | Same browser already has a queued/processing job. | Wait, cancel the existing job, or use a different browser/profile. |
| 404 `expired` after a while or after sleep | Job deleted by idle TTL (45 min), max TTL (3 h), eviction beyond 12 completed jobs, or app restart/hibernation. | Upload again. Expected with ephemeral Cloud storage. |
| 502 `feedback_failed` | FormSubmit not activated yet, webhook endpoint rejected/timed out, returned HTML, or `success:false`. | Click the activation link sent to the inbox; verify the webhook is a JSON endpoint returning 2xx; temporarily set `PANELCUT_DEBUG=1` to see `error.detail` in the response/console, then turn it off. |
| Feedback buttons missing or 503 `feedback_unavailable` | `PANELCUT_FEEDBACK_WEBHOOK` is `off`/empty/disabled, or an old page loaded before the secret changed. | Set a webhook or remove the variable, save, reboot; refresh the page. |
| `PANELCUT_SPEED_PRIOR` has no effect | Bad value fell back to 0.42, value was out of range, or app was not restarted. | Use a value between `0.03` and `6.0` (seconds per megapixel), save secret, reboot. ETA also self-corrects via EMA. |
| ETA initially too high/low | Prior is calibrated for local hardware, Cloud CPU is shared. | Let a job finish; own-job blend starts after 6 MP and completed jobs feed the EMA. Set `PANELCUT_SPEED_PRIOR` to a measured value if needed. |
| "Oh no" / app restart during large job | Memory limit hit. | Use fewer pages/smaller images; the app already caps pages/pixels and single-worker memory. Retry with a smaller chapter. |
| Cold start takes several seconds | App was asleep after 12 h idle. | Expected on Community Cloud; first visitor wakes it. |
| Secrets changed but app still uses old values | Running process has not restarted, or secrets were put in a TOML section instead of top-level keys. | Use top-level keys, save, and reboot/redeploy. |
| Runtime logs seem delayed | Python stdout buffering in the container. | Add `PYTHONUNBUFFERED = "1"` as a top-level secret and reboot. |

## 10. Quick deploy checklist

- [ ] `python -m pytest tests/ -q` passes (27 tests) and `node --check panelcut/assets/app.js` is clean.
- [ ] Intended files committed; no `.streamlit/secrets.toml`, QA output, or temp files staged.
- [ ] Changes pushed to the GitHub branch Cloud tracks.
- [ ] Streamlit Cloud app created with Main file path `streamlit_app.py`, Python 3.12 (or 3.13).
- [ ] No `packages.txt` added; no Poppler needed.
- [ ] Optional secrets added as top-level TOML keys and saved.
- [ ] `/api/health` returns JSON with `status: "ok"` and `queue_capacity: 6`.
- [ ] Landing page fonts, favicon, and chrome-hiding look right on the public URL.
- [ ] Small upload -> progress -> review -> crop/rotate -> duplicate -> delete/undo -> ZIP works.
- [ ] 20 to 40 page PDF works end to end; ZIP has q95 JPEGs plus `manifest.json`.
- [ ] FormSubmit activation email clicked once; feedback test arrives in inbox.
- [ ] `PANELCUT_DEBUG` left off; `/api/health` is idle after tests.
