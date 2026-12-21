# Manual browser QA (Playwright)

These scripts drive the real app in Chromium and are **not** part of `pytest`.
They need extra dev-only packages: `playwright` (with `playwright install chromium`),
`pytest`, `Pillow`, plus the app's `requirements.txt`.

```bash
# 1. Build synthetic fixtures (pages, PDFs, invalid files) into tests/e2e/_qa
python tests/e2e/make_fixtures.py

# 2. Run the app in another terminal, wired to the local mock feedback webhook
#    so tests never send real mail through FormSubmit (port 8765):
#    PowerShell:
$env:PANELCUT_FEEDBACK_WEBHOOK = "http://127.0.0.1:8765/feedback"
streamlit run streamlit_app.py

# 3. Drive it (each script prints observations and exits non-zero on failure)
python tests/e2e/e2e_flow.py      # upload → progress → review/crop → duplicate → undo → ZIP → feedback → resume → PDF → expiry
python tests/e2e/e2e_states.py    # validation banners, landing alignment, real queue, 503 busy, cancel, responsive, a11y, reduced motion
python tests/e2e/perf_chapter.py  # 30-page ETA/memory measurement
```

`e2e_flow.py` starts `mock_feedback_server.py` in-process on `127.0.0.1:8765` (or you can
run it standalone: `python tests/e2e/mock_feedback_server.py`). The mock accepts
`POST /feedback`, replies like FormSubmit (`{"success":"true"}`) and records the JSON
payloads + request headers so the test can assert exactly what would be emailed
(category, message, app/version/timestamp, `Origin`/bare-origin `Referer`, no job
id/token or other identifiers). A message starting with `[reject]` gets FormSubmit's
rejection shape (`HTTP 200 {"success":"false","message":"..."}`); `e2e_flow.py` uses it
to check the dev-mode error detail in the UI and the console log. If the test server was
not started with `PANELCUT_FEEDBACK_WEBHOOK=http://127.0.0.1:8765/feedback`,
`e2e_flow.py` prints a warning and skips the feedback submit checks (a probe request
tells it whether the mock was hit). Run the test server and browser on localhost so
development-mode error details are enabled. `e2e_states.py` needs no webhook: it only
opens/dismisses the feedback dialog.

Environment overrides: `PANELCUT_QA_DIR` (fixture + screenshot folder, default
`tests/e2e/_qa`), `PANELCUT_URL` (default `http://localhost:8501`). The older
`CUTLINE_QA_DIR` / `CUTLINE_URL` names still work as fallbacks.
Screenshots land in `<QA_DIR>/shots/`; the mock inbox log is `<QA_DIR>/feedback_inbox.jsonl`.
