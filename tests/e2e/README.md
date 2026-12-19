# Manual browser QA (Playwright)

These scripts drive the real app in Chromium and are **not** part of `pytest`.
They need extra dev-only packages: `playwright` (with `playwright install chromium`),
`pytest`, `Pillow`, plus the app's `requirements.txt`.

```bash
# 1. Build synthetic fixtures (pages, PDFs, invalid files) into tests/e2e/_qa
python tests/e2e/make_fixtures.py

# 2. Run the app in another terminal
streamlit run streamlit_app.py

# 3. Drive it (each script prints observations and exits non-zero on failure)
python tests/e2e/e2e_flow.py      # upload → progress → review/crop/undo/ZIP/resume/PDF/expiry
python tests/e2e/e2e_states.py    # validation banners, real queue, 503 busy, cancel, responsive, a11y, reduced motion
python tests/e2e/perf_chapter.py  # 30-page ETA/memory measurement
```

Environment overrides: `PANELCUT_QA_DIR` (fixture + screenshot folder, default
`tests/e2e/_qa`), `PANELCUT_URL` (default `http://localhost:8501`). The older
`CUTLINE_QA_DIR` / `CUTLINE_URL` names still work as fallbacks.
Screenshots land in `<QA_DIR>/shots/`.
