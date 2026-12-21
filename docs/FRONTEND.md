# Frontend guide

The PanelCut UI is one Streamlit Custom Component v2 (CCv2) containing a vanilla JavaScript
application in a shadow root. Streamlit provides the page shell, websocket, and static hosting;
the component draws the whole interactive experience and calls `/api/*` directly.

## Files and mount points

| File | Role |
|---|---|
| `streamlit_app.py` | Entrypoint `st.App(ui_app.py, routes=..., middleware=..., lifespan=...)`. |
| `ui_app.py` | Streamlit page: page config, favicon, document-scope `@font-face` and chrome-hiding CSS, then mounts the CCv2 component with `key="panelcut_app"`, `data={"config": public_config()}`, `width="stretch"`, `height="stretch"`. |
| `panelcut/assets/app.html` | Root skeleton: `#cl-app`, `#cl-view`, `#cl-overlay`, `#cl-toasts`, live region, hidden file input. |
| `panelcut/assets/app.css` | All UI styles, scoped to the shadow root. Paper, ink, and vermilion theme. |
| `panelcut/assets/app.js` | 3,200+ lines of frontend logic; no third-party dependencies. |
| `panelcut/assets/favicon.png` | Tab icon, loaded by `ui_app.py` with Pillow. |
| `panelcut/assets/fonts/*.woff2` | Self-hosted Anton, DM Sans (regular/italic), Instrument Serif Italic, JetBrains Mono. |

### Page shell

`ui_app.py` calls `st.set_page_config(page_title="PanelCut | Manhwa panel extractor",
page_icon=..., layout="wide", initial_sidebar_state="collapsed")`. It injects one `<style>`
block with `st.html` that:

- declares the five `@font-face` rules in document scope (Chromium ignores `@font-face`
  inside shadow roots, but shadow trees can use families registered by the document),
- hides Streamlit's header, toolbar, decoration, status widget, app menu, skip link, and footer,
- locks the Streamlit wrappers to `100dvh` with `overflow: clip` and zero padding so `#cl-app`
  is the only scroll container in the page. The wrapper class `.st-key-panelcut_app` comes
  from the component key.

The component assets are read once at script run time:

```python
_HTML = (ASSETS_DIR / "app.html").read_text(encoding="utf-8")
_CSS = (ASSETS_DIR / "app.css").read_text(encoding="utf-8")
_JS = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")

_PANELCUT = st.components.v2.component("panelcut_app", html=_HTML, css=_CSS, js=_JS)

result = _PANELCUT(
    key="panelcut_app",
    data={"config": public_config()},
    width="stretch",
    height="stretch",
)
```

### Lifecycle and Streamlit reruns

`app.js` exports `function (component)` receiving `{ data, parentElement }`. On mount it finds
`#cl-app` inside `parentElement`, wires event handlers, and checks the URL for `?job=...&token=...`.
If a job is present it calls `resumeJob`; otherwise it renders the landing page.

When Streamlit reruns and calls the default export again, the code detaches no state if the old
root is still connected: it just refreshes `state.cfg` from the new `data.config` and returns
the existing cleanup function. This keeps an upload, poll loop, or open crop editor intact
across Streamlit reruns. A real unmount runs `cleanup()` (timers, event listeners, object URLs,
overlay, handlers) and clears the cleanup reference.

## Public configuration

`ui_app.py` passes `public_config()` from `panelcut/config.py`:

| Key | Value / purpose |
|---|---|
| `version` | `"1.1.0"` |
| `maxUploadMb` | 15 |
| `maxUploadBytes` | 15,728,640 |
| `maxPdfPages` | 40 |
| `maxImages` | 10 |
| `queueCapacity` | 6 |
| `imageExtensions` | `[".jpg", ".jpeg", ".png", ".webp"]` |
| `allowedExtensions` | includes `.pdf` |
| `maxImagePixels` | 36,000,000 |
| `maxTotalImagePixels` | 120,000,000 |
| `ttlMinutes` | 45 |
| `feedbackEnabled` | boolean; false hides the feedback entry points |
| `feedbackMaxChars` | 1200 |
| `devMode` | server-side developer-mode flag for the current config/host |

`applyConfig()` in `app.js` merges these over local defaults, so the UI still works if a field
is omitted. The server always re-validates limits; the browser checks are for fast feedback.

## View state machine

`state.view` is stored on the root as `data-view` and controls which render function owns
`#cl-view`.

```mermaid
stateDiagram-v2
    [*] --> landing: no job in URL
    [*] --> resuming: ?job=...&token=...
    landing --> processing: upload starts / POST /api/jobs returns 201
    landing --> busy: POST /api/jobs returns 503
    landing --> landing: validation / upload error banner
    resuming --> processing: queued or processing snapshot
    resuming --> review: completed snapshot
    resuming --> terminal: failed or cancelled snapshot
    resuming --> landing: 404 expired / restore failure
    processing --> review: poll returns completed
    processing --> terminal: poll returns failed/cancelled, network loss
    processing --> landing: cancel upload mode / 404 expired
    busy --> processing: Try again
    busy --> landing: Choose different files
    terminal --> landing: Choose new files / Start a new upload
    terminal --> processing: retry-upload (same files)
    review --> landing: Home / New upload (cancels live job)
    review --> review: edit, duplicate, delete, restore, filter
```

| View | Main render function | What the user sees |
|---|---|---|
| `landing` | `renderLanding` | Hero section, upload studio, "Why PanelCut", limits, bulk/custom contact section, footer. |
| `resuming` | `renderResume` | Spinner card while fetching a job from a URL. |
| `processing` | `renderProcessing` | Dark cutting-table view with upload progress or server progress, ETA, phase label, four steps, cancel/home. |
| `busy` | `renderBusy` | Queue-full screen with estimated clear time, Try again, Choose different files, and file chips. |
| `terminal` | `renderTerminal` | Failure/cancel/network screen with reason, retry (if files are still held), and new upload. |
| `review` | `enterReview` / `renderFeed` | Review studio: sticky header, summary/filter rail, scrollable panel feed. |

### Landing and upload queue

- **File picking:** hidden `#cl-file-input` accepts `.pdf,.jpg,.jpeg,.png,.webp`; the dropzone is
  a button (`data-action="browse"`), and drag-and-drop onto `#cl-dropzone` also works.
- **Client-side validation (`addFiles`, `validateQueue`):** rejects unsupported extensions,
  mixing PDFs with images, more than one PDF, more than 10 images, empty files, files over the
  total byte limit, and images over 36 MP. It reads image dimensions lazily via `Image` and
  creates/revokes object URLs. Errors/notices render in inline alerts with focus trap.
- **Queue card:** PDF rows show file type and size with remove; image rows show order number,
  thumbnail, dimensions, remove, and move up/down buttons. Images can be reordered by dragging
  a row or with the arrow buttons. "Clear all" empties the queue.
- **Options drawer:** three checkboxes (`merge_pages`, `keep_text`, `rtl`) under Cutting
  options; the summary always shows the current state (`Merge on · LTR pages · Text dropped`).
- **Start:** `startUpload` validates, shows the processing view in upload mode, and sends a
  `FormData` POST to `/api/jobs` with `files`, `merge_pages`, `keep_text`, `rtl`, and
  `client_id` via `XMLHttpRequest` for upload progress. `client_id` is generated once and kept
  in `localStorage` (key `panelcut_client_id`).
- **Responses:** 201 starts job polling with the returned ID/token and writes
  `?job=<id>&token=<token>` to the URL using `history.replaceState`. 503 switches to the busy
  view with ETA; other errors return to landing with a banner and keep the files queued.
- **Bulk/custom:** mailto links to `ayandeep76@gmail.com` for more than one chapter or custom
  work, plus a copy-address button with a fallback for non-secure contexts.

### Processing view

- **Upload phase:** while `state.proc.mode === "upload"`, progress comes from
  `xhr.upload.onprogress`, capped at 99 until the server accepts the job. The phase text says
  files are being sent.
- **Job phase:** polls `GET /api/jobs/{id}?token=...`. The first poll is 200 ms after accept;
  steady polling is about 450 ms. Two consecutive failures trigger backoff (700 ms + up to
  2 s) and 14 consecutive failures show the "Connection lost" terminal card.
- **Smooth display:** `tickDisplay` runs every 100 ms and interpolates `state.display`
  progress/ETA/wait toward the latest snapshot (`tProgress`, `tEta`, `tWait`) using an
  ease-out over roughly 1.2 seconds. It never moves backward and clamps displayed progress to
  99 until the server reports completion.
- **Steps:** Upload, Queue, Extract, Review. Each step gets `done`, `active`, or `waiting`
  based on upload/job phase. ETA text distinguishes queue wait and extraction time; a queue
  position line appears while queued; an "elapsed" timer and pages-cut counter live in meta
  tiles.
- **Cancel:** in upload mode it aborts local timers and returns files to the landing queue. In
  job mode it calls `POST /cancel`; a queued job returns cancelled immediately, a processing
  job sets `cancel_requested` and the UI shows "Cancelling after the current page" until the
  worker stops.
- **Home:** leaves for a new upload and sends a best-effort POST `/cancel` if the job is queued
  or processing.

### Resume and expiry

- `readUrlJob` parses `?job` and `?token` from `location.search`; only both present count.
- `resumeJob` shows the resuming card, fetches the snapshot, and routes to review (completed),
  terminal (failed/cancelled), processing (queued/processing), or landing with a banner (404
  expired/other failure).
- `handleExpired` stops timers, drops the job, clears the URL query, shows the session-expired
  notice on the landing page, and focuses the alert. A 404 during polling, cancel, edit,
  duplicate, restore, download, or feedback goes through this path.
- Terminal failures and cancellations clear the URL job query so a refresh does not reopen a
  dead job.

## Review studio

The review view is a sticky top bar, a left rail, and a feed of cards. The root scrolls; outer
Streamlit elements never scroll.

### Header and rail

- **Header (`reviewHeaderHTML`):** brand/home, display filename, source count, "All changes
  saved" chip (switches to spinner text while `state.pending` is non-empty), Home button, and
  Download ZIP button.
- **Rail (`railHTML`):** summary card with kept count, filename, extracted count, pages/images
  read, dropped text, dropped filler, merged scenes, edited panels; filter tabs Kept/Deleted
  with counts; quick tips; expiry reminder ("Files auto-delete after 45 min idle"); Share
  feedback button unless `feedbackEnabled` is false.
- **Filtering:** `state.filter` is `kept` or `deleted`. `renderFeed` re-renders the list from
  `state.panels`; the empty state for Kept offers "Restore all panels" when everything is
  deleted, and the Deleted empty state links back to kept panels.

### Panel cards

Each `panelCardHTML` article has `data-panel-id` and shows:

- panel number (`01`, `02`, ...), title, source label ("From page N" or "Stitched across a
  break · starts p.N"), output dimensions, logical filename, and badges for Merged, Edited,
  Copy N, and In trash;
- a lazy-loaded JPEG preview `<img loading="lazy" decoding="async">` built from
  `previewUrl(panel)` = `/api/jobs/{id}/panels/{panelId}/preview?token=...&r={rev}`. Clicking
  the media or the Crop button opens the crop editor;
- actions: Crop, Duplicate, and delete (trash icon) for kept panels; Restore panel for deleted
  panels. Deleted cards are static and say they are removed from the ZIP.

### Edit actions

All edit actions share `state.pending` guards so double clicks do not send duplicate requests:

- **Delete (`deletePanel`):** sends `PATCH {deleted: true}`, animates the card out (unless
  reduced motion), updates stats and lists, and shows an Undo toast for 7 seconds. The toast
  action calls `restorePanel` with `silentUndo`. If the last kept panel is removed, the empty
  feed with Restore all appears and receives focus.
- **Restore (`restorePanel`):** `PATCH {deleted: false}`; re-renders the feed preserving scroll.
- **Restore all (`restoreAll`):** `POST /panels/restore-all`; switches to Kept and scrolls to
  the feed top.
- **Duplicate (`duplicatePanel`):** `POST /panels/{id}/duplicate`; replaces `state.panels` from
  the response (the server returns all panels), re-renders the feed preserving scroll, scrolls
  the new card into view, focuses its Duplicate button, and shows a toast with the new filename.
- **Download ZIP (`downloadZip`):** fetches `GET /export.zip?token=...` with streaming read of
  the response body to show "Fetching ZIP… X%" (falling back to `res.blob()`). It reads the
  filename from `Content-Disposition` (UTF-8 `filename*` then plain `filename`), triggers a
  hidden `<a download>` click, revokes the object URL after 15 seconds, shows a success toast,
  and schedules the optional feedback popup after 900 ms. If no kept panels remain, the button
  is disabled and labelled "Nothing to export".

## Crop and rotate editor

`state.crop` stores `{panelId, crop, rotation, opener, savedScroll, imgReady, saving, drag}`.
Opening it adds `cl-modal-open` to the root, makes `#cl-view` inert, and renders a modal over
`#cl-overlay`.

### Layout and controls

- The stage displays the **full uncropped** panel at the draft rotation from
  `fullPreviewUrl(panelId, rotation)` (`/preview?token=...&variant=full&rotation=...`). The
  source image is scaled to fit the stage by `fitCropCanvas` using `ResizeObserver` and window
  resize events.
- The crop rectangle is positioned in percentages over the image. It has eight resize handles
  (nw, n, ne, e, se, s, sw, w). Pointer events on the root implement drag-to-move inside the
  box and handle resizing with pointer capture. The minimum crop width/height in the editor is
  `CROP_MIN = 0.03` (3%).
- X, Y, Width, Height fields edit percentages of the full rotated frame (0 to 100, step 0.5).
  Values are clamped into the frame and rounded to 4 decimals in the UI.
- Arrow keys on the focused crop box move it by 1% (Shift = 5%). Enter in a field commits by
  blurring. Escape closes the modal. Tab is trapped inside the modal (`onWindowKeyDown`); the
  close button and backdrop click also close it (unless a save is in flight).
- The readout shows the resulting export size (`rw * crop.w` by `rh * crop.h` px, q95).
- Left 90° / Right 90° rotate the draft by 90 degrees clockwise/counterclockwise. **Rotation is
  saved immediately** via PATCH with both `rotation` and the transformed crop. The modal then
  reloads the full-frame preview for the new rotation and updates the card and metadata.
- Reset crop sets the draft box to the full frame (not saved until Apply). "Restore original"
  appears when the panel is edited or rotated; it PATCHes `{rotation: 0, crop: full}` and
  reloads the editor.
- Apply crop (`cropApply`): if the crop differs from the saved panel crop, PATCHes `{crop}`,
  replaces the card in the DOM, closes the modal, returns focus to the card Crop button, and
  shows a toast. If unchanged, it just closes. Cancel closes without applying draft crop changes.
- Closing restores the saved root scroll position and returns focus to the opener/card Crop
  button.

### Crop math

The browser uses the same rotation transform as `panelcut/media.py`:

```js
function transformCrop(crop, delta) {
  const d = ((delta % 360) + 360) % 360;
  const x = crop.x, y = crop.y, w = crop.w, h = crop.h;
  if (d === 0) return { x, y, w, h };
  if (d === 90) return { x: round4(1 - (y + h)), y: round4(x), w: round4(h), h: round4(w) };
  if (d === 180) return { x: round4(1 - (x + w)), y: round4(1 - (y + h)), w: round4(w), h: round4(h) };
  return { x: round4(y), y: round4(1 - (x + w)), w: round4(h), h: round4(w) };
}
```

The server re-validates every crop and rotation and is authoritative for pixel bounds and
output dimensions (`crop_bounds` and `output_dims` in `panelcut/media.py`).

## Feedback modal

Feedback is optional and only sends when the user clicks Send.

- **Entry points:** the rail's "Share feedback" button opens it manually; after a successful
  ZIP download, `scheduleFeedbackPrompt` opens it once after 900 ms if the view is still review,
  no crop editor is open, and no feedback modal is open. Disabled deployments hide the button
  and skip the timer (`feedbackEnabled === false`).
- **Form:** four category buttons (Feature idea, Improve workflow, Something broke, Other;
  default Feature idea), a textarea limited to `feedbackMaxChars` (1200), a live counter, a
  privacy note, "No thanks", and "Send feedback". Send is disabled while sending or when the
  trimmed text is under 4 characters.
- **Submit (`submitFeedback`):** `POST /api/jobs/{id}/feedback?token=...` with JSON
  `{category, message}`. On success the modal switches to a "Note sent." confirmation with a
  "Back to my panels" button. On error it shows a friendly message, an inline mailto fallback
  link prefilled with the draft, and, only when `isDevMode()`/server detail is available, a
  small diagnostic line. Browser console errors are logged for failures and detail is shown in
  local/dev mode.
- **Modal behavior:** same inert background, backdrop click to close, Escape to close, focus
  trap, scroll save/restore, and focus restoration as the crop modal. Sending cannot be closed
  until the request settles. The saved scroll position and opener are restored on close.

## Accessibility and responsive behavior

- Skip link `#cl-skip` focuses `#cl-main`; `#cl-live` is an `aria-live="polite"` region updated
  by `announce()` for page changes, progress milestones, deletes, duplicates, and confirmation.
- Progress uses a visual track plus a `role="progressbar"` with `aria-valuenow` updated during
  polling/interpolation. Phase labels and alerts are text, not color-only.
- All icon-only buttons have `aria-label`; category buttons use `aria-pressed`; filter tabs use
  `aria-pressed`; dialogs use `role="dialog" aria-modal="true"` with `aria-labelledby`.
- Modals set the underlying view inert and trap Tab/Shift+Tab within the modal. Escape closes.
  Focus is returned to the opener (or a sensible fallback such as the Crop/Card control).
- `prefers-reduced-motion` is honored for reveal/card animations, toast timing, scroll behavior,
  ticker interpolation, and the processing scanner decoration.
- Focused inputs and scroll targets use `preventScroll` plus explicit `#cl-app` scrolling.
  `scrollRootToEl` never uses `element.scrollIntoView()` because that also scrolls ancestor
  Streamlit wrappers and breaks the full-viewport lock.
- Layouts are fluid down to phone widths (single-column studio, collapsed rail, full-screen
  modal on narrow screens). The CSS also keeps long filenames and URLs from causing horizontal
  page overflow.

## Styling and assets

- `app.css` is fully scoped to the shadow root and uses custom properties for the paper/ink/
  vermilion palette (`#F3EDE1` background, `#12110F` ink, `#FF4D1A` accent) and font families.
- UI copy uses the `esc()` helper before inserting server text into HTML strings; dynamic text
  updates prefer `textContent`. Template literals build markup only from trusted templates and
  escaped values.
- Icons are inline SVG path strings in `ICONS` (24 x 24 viewBox, stroke-based) generated by
  `icon(name, size, extraClass)`. The brand mark is a small SVG with a cutting-line accent.
- The hero artwork is a set of inline SVG demo panels (`DEMO_PANELS`), not external images.
- No CDN, analytics, or third-party scripts are loaded.

## Frontend checks

- `node --check panelcut/assets/app.js` catches syntax errors.
- Unit/API tests in `tests/` cover the endpoints the UI calls, including malformed uploads,
  edits, duplicate naming, feedback validation/rate limit, and export caching. They do not
  drive the browser.
- Playwright scripts in `tests/e2e/` cover the real UI:
  - `e2e_flow.py`: upload -> progress -> review/crop -> duplicate -> undo -> ZIP -> feedback ->
    resume -> PDF -> expiry.
  - `e2e_states.py`: validation banners, landing alignment, real queue, 503 busy, cancel,
    responsive widths (phone/tablet/desktop), keyboard/a11y checks, reduced motion.
  - `perf_chapter.py`: 30-page chapter ETA/memory measurement.

All Playwright scripts start against a running `streamlit run streamlit_app.py` and read
`PANELCUT_QA_DIR` / `PANELCUT_URL` (legacy `CUTLINE_QA_DIR` / `CUTLINE_URL` still work). See
`tests/e2e/README.md` and [MAINTENANCE.md](MAINTENANCE.md).
