"""PanelCut E2E browser QA — images flow, crop editor, undo, ZIP, resume, PDF smoke."""
import io
import json
import re
import sys
import time
import traceback
import urllib.request
import zipfile
import os
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright, expect

QA = Path((os.environ.get("PANELCUT_QA_DIR") or os.environ.get("CUTLINE_QA_DIR")) or (Path(__file__).resolve().parent / "_qa"))
QA.mkdir(parents=True, exist_ok=True)
SHOTS = QA / "shots"
SHOTS.mkdir(exist_ok=True)
URL = (os.environ.get("PANELCUT_URL") or os.environ.get("CUTLINE_URL") or "http://localhost:8501")

FIND_JS = """
window.__clFind = () => {
  const walk = (node) => {
    if (!node) return null;
    if (node.id === 'cl-app') return node;
    const kids = node.querySelectorAll ? node.querySelectorAll('*') : [];
    for (const el of kids) {
      if (el.id === 'cl-app') return el;
      if (el.shadowRoot) { const r = walk(el.shadowRoot); if (r) return r; }
    }
    return null;
  };
  return walk(document);
};
window.__clActive = () => {
  const r = window.__clFind();
  if (!r) return null;
  const sr = r.getRootNode();
  const a = (sr && sr.activeElement) || document.activeElement;
  if (!a) return null;
  return { id: a.id || '', cls: String(a.className || ''), action: a.dataset ? (a.dataset.action || '') : '', tag: a.tagName, testid: a.dataset ? (a.dataset.testid || '') : '' };
};
"""


def shot(page, name):
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def snapshot(job_id, token):
    req = urllib.request.Request(f"{URL}/api/jobs/{job_id}?token={token}", headers={"Cache-Control": "no-store"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    logs, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, accept_downloads=True)
        ctx.add_init_script(FIND_JS)
        page = ctx.new_page()
        page.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def step(msg):
            print(f"\n== {msg}", flush=True)

        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#cl-app", timeout=45000)
        page.wait_for_timeout(1300)

        # ------------------------------------------------------------ A. invalid files
        step("A. file validation")
        fi = page.locator("#cl-file-input")
        fi.set_input_files([str(QA / "notes.txt")])
        err = page.locator("[data-testid=file-error]")
        expect(err).to_be_visible(timeout=4000)
        print("unsupported:", err.inner_text().strip())
        page.locator("[data-testid=file-error] button").click()
        expect(err).to_have_count(0)

        fi.set_input_files([str(QA / "chapter_07_strip.pdf"), str(QA / "slice_01.jpg")])
        expect(err).to_be_visible(timeout=4000)
        print("mixed:", err.inner_text().strip())
        page.locator("[data-testid=file-error] button").click()
        expect(page.locator(".cl-file-row")).to_have_count(0)

        fi.set_input_files([str(QA / "chapter_07_strip.pdf"), str(QA / "chapter_08_merged.pdf")])
        expect(err).to_be_visible(timeout=4000)
        print("two pdfs:", err.inner_text().strip())
        page.locator("[data-testid=file-error] button").click()

        # ------------------------------------------------------------ B. image queue
        step("B. image queue ordering")
        fi.set_input_files([str(QA / "slice_02.jpg"), str(QA / "slice_01.jpg")])
        expect(page.locator(".cl-file-row")).to_have_count(2, timeout=4000)
        names = page.locator(".cl-file-row .cl-file-name").all_inner_texts()
        print("queue after natural sort:", names)
        assert names == ["slice_01.jpg", "slice_02.jpg"], names
        page.wait_for_timeout(300)
        metas = page.locator(".cl-file-row .cl-file-meta").all_inner_texts()
        print("metas:", metas)
        page.screenshot(path=str(SHOTS / "upload_filled_1440.png"))
        # move first down
        page.locator('button[aria-label="Move slice_01.jpg down"]').click()
        names = page.locator(".cl-file-row .cl-file-name").all_inner_texts()
        print("after move down:", names)
        assert names == ["slice_02.jpg", "slice_01.jpg"], names
        page.locator('button[aria-label="Move slice_01.jpg up"]').click()
        names = page.locator(".cl-file-row .cl-file-name").all_inner_texts()
        assert names == ["slice_01.jpg", "slice_02.jpg"], names
        print("reorder OK")
        # settings toggle
        page.locator(".cl-settings-toggle").click()
        expect(page.locator("#cl-advanced")).to_be_visible()
        page.screenshot(path=str(SHOTS / "upload_settings_1440.png"))
        page.locator('input[data-option="keep_text"]').locator("xpath=..").click() if False else page.locator('label:has(input[data-option="keep_text"])').click()
        summary = page.locator(".cl-settings-summary").inner_text()
        print("summary after keep_text:", " ".join(summary.split()))
        assert "TEXT KEPT" in summary.upper()
        page.locator('label:has(input[data-option="keep_text"])').click()
        assert "TEXT DROPPED" in page.locator(".cl-settings-summary").inner_text().upper()
        page.locator(".cl-settings-toggle").click()
        expect(page.locator("#cl-advanced")).to_be_hidden()

        # ------------------------------------------------------------ C. start → progress
        step("C. start extraction and watch progress")
        t0 = time.time()
        page.locator("[data-testid=start-btn]").click()
        expect(page.locator("[data-testid=progress-num]")).to_be_visible(timeout=5000)
        seen = []
        shot_mid = False
        deadline = time.time() + 60
        while time.time() < deadline:
            if page.locator("#cl-feed").count() > 0:
                break
            try:
                num = page.locator("[data-testid=progress-num]").inner_text(timeout=300)
                phase = page.locator("[data-testid=phase-label]").inner_text(timeout=300)
                eta = page.locator("#cl-eta-main").inner_text(timeout=300)
                if not seen or seen[-1][0] != num or seen[-1][1] != phase:
                    seen.append((num, phase, eta))
                if not shot_mid and num.isdigit() and int(num) >= 8:
                    shot(page, "processing_1440")
                    shot_mid = True
            except Exception:
                pass
            page.wait_for_timeout(70)
        t_done = time.time() - t0
        print("progress samples:", seen[:14], "...", seen[-4:])
        print(f"completed in {t_done:.2f}s; mid screenshot={shot_mid}")
        page.wait_for_selector("[data-testid=download-btn]", timeout=15000)
        page.wait_for_timeout(500)

        # ------------------------------------------------------------ D. review
        step("D. review feed")
        m = re.search(r"job=([^&]+)&token=([^&]+)", page.url)
        assert m, page.url
        job_id, token = m.group(1), m.group(2)
        snap = snapshot(job_id, token)
        print("state:", snap["state"], "stats:", {k: snap["stats"][k] for k in ("panels_total", "panels_kept", "merged_scenes", "dropped_text", "dropped_filler", "pages")})
        cards = page.locator(".cl-card")
        expect(cards).to_have_count(snap["stats"]["panels_total"], timeout=5000)
        print("panel metas:", [" | ".join(" ".join(x.split()) for x in (page.locator(".cl-card-meta").nth(i).inner_text().split("\n"))) for i in range(cards.count())])
        print("panel dims (DOM):", [img.get_attribute("width") + "x" + img.get_attribute("height") for img in page.locator(".cl-card-media img").all()])
        print("api panels:", [(p["id"], p["width"], p["height"], p["orig_width"], p["orig_height"], p["merged"], p["page"]) for p in snap["panels"]])
        shot(page, "review_1440_top")
        # wait for images to load (lazy)
        total_h = page.evaluate("() => window.__clFind().scrollHeight")
        for y in range(0, total_h, 600):
            page.evaluate("(y) => { window.__clFind().scrollTop = y; }", y)
            page.wait_for_timeout(180)
        loaded = page.evaluate("() => Array.from(window.__clFind().querySelectorAll('.cl-card-media img')).map(i => [i.complete, i.naturalWidth, i.naturalHeight])")
        print("images loaded:", loaded)
        assert all(c[0] and c[1] > 0 for c in loaded), loaded
        assert any(p["merged"] for p in snap["panels"]), "expected a merged panel"
        page.evaluate("() => { window.__clFind().scrollTop = 0; }")
        page.wait_for_timeout(300)

        # ------------------------------------------------------------ E. delete / undo / deleted bin
        step("E. delete, undo, deleted bin, restore")
        page.locator("[data-testid=delete-btn-2]").click()
        toast = page.locator(".cl-toast")
        expect(toast).to_be_visible(timeout=5000)
        print("toast:", " ".join(toast.inner_text().split()))
        expect(page.locator('.cl-card[data-panel-id="2"]')).to_have_count(0, timeout=4000)
        expect(page.locator("#cl-kept-big")).to_have_text(str(int(snap["stats"]["panels_total"]) - 1), timeout=4000)
        shot(page, "review_delete_toast_1440")
        page.locator(".cl-toast-action").click()
        expect(page.locator('.cl-card[data-panel-id="2"]')).to_have_count(1, timeout=5000)
        expect(page.locator("#cl-kept-big")).to_have_text(str(snap["stats"]["panels_total"]), timeout=4000)
        print("undo restored panel 2; toast:", " ".join(page.locator(".cl-toast").inner_text().split()))

        page.locator("[data-testid=delete-btn-2]").click()
        expect(page.locator('.cl-card[data-panel-id="2"]')).to_have_count(0, timeout=5000)
        page.locator('.cl-filter-tab[data-filter="deleted"]').click()
        expect(page.locator(".cl-card.is-deleted")).to_have_count(1, timeout=4000)
        expect(page.locator(".cl-feed-title")).to_have_text("Deleted panels.")
        print("deleted bin count:", page.locator("#cl-count-deleted").inner_text())
        shot(page, "review_deleted_1440")
        page.locator("[data-testid=restore-btn-2]").click()
        expect(page.locator(".cl-feed-empty")).to_be_visible(timeout=5000)
        print("deleted empty state:", " ".join(page.locator(".cl-feed-empty h2").inner_text().split()))
        page.locator('.cl-feed-empty [data-filter="kept"]').click()
        expect(page.locator(".cl-card")).to_have_count(snap["stats"]["panels_total"], timeout=4000)
        expect(page.locator("#cl-active-dummy")).to_have_count(0) if False else None
        print("restored via bin; kept:", page.locator("#cl-kept-big").inner_text())

        # ------------------------------------------------------------ G. crop editor
        step("G. crop modal: numeric, drag, resize, nudge, rotate, apply, restore")
        p1 = next(x for x in snap["panels"] if x["id"] == 1)
        page.locator("[data-testid=crop-btn-1]").click()
        modal = page.locator("[data-testid=crop-modal]")
        expect(modal).to_be_visible(timeout=5000)
        page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
        page.wait_for_timeout(350)
        act = page.evaluate("() => window.__clActive()")
        print("focus after open:", act)
        assert act and act.get("id") == "cl-crop-box", act
        canvas_box = page.locator("#cl-crop-canvas").bounding_box()
        print("canvas box:", {k: round(v) for k, v in canvas_box.items()}, "orig:", p1["orig_width"], p1["orig_height"])
        shot(page, "crop_modal_1440")

        def fields():
            return {f: page.locator(f"[data-testid=crop-{f}]").input_value() for f in ("x", "y", "w", "h")}

        print("initial fields:", fields())
        for f, v in (("w", "80"), ("h", "70"), ("x", "10"), ("y", "10")):
            inp = page.locator(f"[data-testid=crop-{f}]")
            inp.fill(v)
            inp.press("Enter")
        page.wait_for_timeout(150)
        f_now = fields()
        print("after numeric:", f_now, "out:", page.locator("#cl-crop-out-dims").inner_text())
        assert abs(float(f_now["w"]) - 80) < 0.01 and abs(float(f_now["x"]) - 10) < 0.01, f_now
        exp_w = round(p1["orig_width"] * 0.80)
        exp_h = round(p1["orig_height"] * 0.70)
        out_txt = page.locator("#cl-crop-out-dims").inner_text()
        assert f"{exp_w:,}" in out_txt and f"{exp_h:,}" in out_txt, (exp_w, exp_h, out_txt)

        # drag move (+30,+20) from box center
        bx = page.locator("#cl-crop-box").bounding_box()
        cx, cy = bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + 30, cy + 20, steps=6)
        page.mouse.up()
        page.wait_for_timeout(120)
        f_drag = fields()
        print("after drag:", f_drag)
        assert float(f_drag["x"]) > float(f_now["x"]) and float(f_drag["y"]) > float(f_now["y"]), (f_now, f_drag)

        # resize se handle (-24,-16)
        hb = page.locator(".cl-handle-se").bounding_box()
        hx, hy = hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2
        page.mouse.move(hx, hy)
        page.mouse.down()
        page.mouse.move(hx - 24, hy - 16, steps=6)
        page.mouse.up()
        page.wait_for_timeout(120)
        f_rs = fields()
        print("after resize se:", f_rs)
        assert float(f_rs["w"]) < float(f_drag["w"]) and float(f_rs["h"]) < float(f_drag["h"])

        # keyboard nudge
        page.locator("#cl-crop-box").focus()
        page.keyboard.press("ArrowLeft")
        page.keyboard.press("ArrowLeft")
        page.keyboard.press("Shift+ArrowUp")
        page.wait_for_timeout(100)
        f_nudge = fields()
        print("after nudge:", f_nudge)
        assert abs(float(f_nudge["x"]) - (float(f_rs["x"]) - 2)) < 0.02, (f_rs, f_nudge)
        assert abs(float(f_nudge["y"]) - (float(f_rs["y"]) - 5)) < 0.02, (f_rs, f_nudge)

        # rotate right 90: crop transform and new full preview
        pre_rot = {k: float(v) for k, v in f_nudge.items()}
        with page.expect_response(lambda r: "variant=full" in r.url and "rotation=90" in r.url, timeout=10000) as resp_info:
            page.locator("[data-testid=crop-rotate-right]").click()
        print("rotate preview status:", resp_info.value.status)
        page.wait_for_timeout(500)
        page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
        f_rot = fields()
        print("after rotate right:", f_rot)
        # 90deg transform: x' = 1-(y+h), y' = x, w' = h, h' = w
        assert abs(float(f_rot["w"]) - pre_rot["h"]) < 0.02 and abs(float(f_rot["h"]) - pre_rot["w"]) < 0.02, (pre_rot, f_rot)
        assert abs(float(f_rot["x"]) - (100 - pre_rot["y"] - pre_rot["h"])) < 0.03, (pre_rot, f_rot)
        assert abs(float(f_rot["y"]) - pre_rot["x"]) < 0.03, (pre_rot, f_rot)
        shot(page, "crop_modal_rotated_1440")
        expect(page.locator('.cl-card[data-panel-id="1"] .cl-badge-edited')).to_have_count(1, timeout=4000)

        # apply
        page.locator("[data-testid=crop-apply]").click()
        expect(modal).to_have_count(0, timeout=6000)
        page.wait_for_timeout(450)
        snap2 = snapshot(job_id, token)
        p1b = next(x for x in snap2["panels"] if x["id"] == 1)
        print("panel 1 after apply:", {k: p1b[k] for k in ("rotation", "crop", "width", "height", "edited", "rev")})
        assert p1b["rotation"] == 90 and p1b["edited"]
        expect(page.locator('.cl-card[data-panel-id="1"] .cl-badge-edited')).to_have_count(1)
        act = page.evaluate("() => window.__clActive()")
        print("focus after apply:", act)
        assert act and act.get("action") == "crop", act
        # card preview reloaded with rev
        rv = page.locator('.cl-card[data-panel-id="1"] .cl-card-media img').get_attribute("src")
        print("panel1 preview src:", rv.split("?")[-1])
        assert f"r={p1b['rev']}" in rv, rv
        shot(page, "review_after_crop_1440")

        # reopen, verify persisted state, restore original
        page.locator("[data-testid=crop-btn-1]").click()
        expect(modal).to_be_visible(timeout=4000)
        page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
        page.wait_for_timeout(250)
        print("reopened fields:", fields())
        expect(page.locator("[data-testid=crop-restore]")).to_be_visible()
        page.locator("[data-testid=crop-restore]").click()
        # rotation=0 full preview may be served from the browser cache (immutable, private)
        for _ in range(60):
            page.wait_for_timeout(150)
            if fields() == {"x": "0", "y": "0", "w": "100", "h": "100"}:
                break
        page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
        page.wait_for_timeout(250)
        print("after restore original fields:", fields(), "out:", page.locator("#cl-crop-out-dims").inner_text())
        assert fields() == {"x": "0", "y": "0", "w": "100", "h": "100"}, fields()
        page.keyboard.press("Escape")
        expect(modal).to_have_count(0, timeout=4000)
        act = page.evaluate("() => window.__clActive()")
        print("focus after Escape:", act)
        assert act and act.get("action") == "crop", act
        expect(page.locator('.cl-card[data-panel-id="1"] .cl-badge-edited')).to_have_count(0, timeout=4000)
        snap3 = snapshot(job_id, token)
        p1c = next(x for x in snap3["panels"] if x["id"] == 1)
        print("panel 1 after restore:", {k: p1c[k] for k in ("rotation", "crop", "width", "height", "edited", "rev")})
        assert p1c["rotation"] == 0 and not p1c["edited"]

        # focus trap check: open crop, Tab through and confirm focus stays in modal
        page.locator("[data-testid=crop-btn-3]").click()
        expect(modal).to_be_visible(timeout=4000)
        page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
        page.wait_for_timeout(200)
        for i in range(22):
            page.keyboard.press("Tab")
            inside = page.evaluate("() => { const a = window.__clActive(); const r = window.__clFind(); const m = r.querySelector('[data-testid=crop-modal]'); const sr = r.getRootNode(); return !!(m && sr.activeElement && m.contains(sr.activeElement)); }")
            if not inside:
                print("FOCUS ESCAPED at tab", i, page.evaluate("() => window.__clActive()"))
                break
        else:
            print("focus trap: 22 tabs stayed inside modal")
        # apply a crop on panel 3 for persistence/export checks
        for f, v in (("w", "85"), ("h", "90"), ("x", "5"), ("y", "5")):
            inp = page.locator(f"[data-testid=crop-{f}]")
            inp.fill(v)
            inp.press("Enter")
        page.locator("[data-testid=crop-apply]").click()
        expect(modal).to_have_count(0, timeout=6000)
        page.wait_for_timeout(400)
        snap4 = snapshot(job_id, token)
        p3 = next(x for x in snap4["panels"] if x["id"] == 3)
        print("panel 3 after crop:", {k: p3[k] for k in ("crop", "width", "height", "edited", "rev")})
        expect(page.locator('.cl-card[data-panel-id="3"] .cl-badge-edited')).to_have_count(1)
        shot(page, "review_edited_1440")

        # ------------------------------------------------------------ H. ZIP download
        step("H. ZIP download and contents")
        with page.expect_download(timeout=30000) as dl_info:
            page.locator("[data-testid=download-btn]").click()
        dl = dl_info.value
        zpath = QA / "downloaded.zip"
        dl.save_as(str(zpath))
        print("download suggested filename:", dl.suggested_filename, "size:", zpath.stat().st_size)
        assert dl.suggested_filename.startswith("panelcut_") and dl.suggested_filename.endswith(".zip"), dl.suggested_filename
        expect(page.locator(".cl-toast")).to_contain_text("ZIP ready", timeout=5000)
        with zipfile.ZipFile(zpath) as zf:
            names = zf.namelist()
            print("zip entries:", names)
            manifest = json.loads(zf.read("manifest.json"))
            print("manifest keys:", list(manifest.keys()))
            print("manifest panels:", [(p.get("file") or p.get("filename") or p.get("name"), p.get("width"), p.get("height"), p.get("edited")) for p in manifest.get("panels", [])])
            jpgs = [n for n in names if n.lower().endswith(".jpg")]
            assert len(jpgs) == snap["stats"]["panels_total"], (jpgs, snap["stats"]["panels_total"])
            assert "manifest.json" in names
            for j in jpgs:
                im = Image.open(io.BytesIO(zf.read(j)))
                q = im.quantization
                print("  ", j, im.format, im.size, im.mode, "quant tables:", len(q) if q else None)
        # panel 3 exported dims
        exp3w, exp3h = p3["width"], p3["height"]  # manifest dims must equal exported JPEG dims
        assert "width" in manifest["panels"][2] and (manifest["panels"][2]["width"], manifest["panels"][2]["height"]) == (exp3w, exp3h), manifest["panels"][2]
        with zipfile.ZipFile(zpath) as zf:
            jpgs = [n for n in zf.namelist() if n.endswith(".jpg")]
            dims = {j: Image.open(io.BytesIO(zf.read(j))).size for j in jpgs}
        print("zip jpeg dims:", dims, "expected panel3:", (exp3w, exp3h))
        assert any(d == (exp3w, exp3h) for d in dims.values()), (dims, (exp3w, exp3h))

        # ------------------------------------------------------------ I. resume after reload
        step("I. resume via URL after reload")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#cl-feed", timeout=45000)
        page.wait_for_timeout(900)
        kept_txt = page.locator("#cl-kept-big").inner_text()
        print("resumed view kept:", kept_txt, "edited badges:", page.locator(".cl-badge-edited").count())
        assert kept_txt == str(snap["stats"]["panels_total"])
        assert page.locator(".cl-badge-edited").count() == 1
        acting = page.url
        assert f"job={job_id}" in acting and f"token={token}" in acting
        shot(page, "review_resumed_1440")
        # verify panel 3's saved crop persisted in a reopened modal
        page.locator("[data-testid=crop-btn-3]").click()
        page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
        page.wait_for_timeout(250)
        print("resumed panel 3 fields:", fields())
        assert abs(float(fields()["w"]) - 85) < 0.02 and abs(float(fields()["h"]) - 90) < 0.02
        page.keyboard.press("Escape")
        expect(modal).to_have_count(0, timeout=4000)

        # ------------------------------------------------------------ J. delete all → disabled export → restore-all
        step("J. delete all, export disabled, empty state restore-all")
        total = snap["stats"]["panels_total"]
        for pid in range(1, total + 1):
            btn = page.locator(f"[data-testid=delete-btn-{pid}]")
            expect(btn).to_be_visible(timeout=4000)
            btn.click()
            expect(page.locator(f'.cl-card[data-panel-id="{pid}"]')).to_have_count(0, timeout=5000)
        empty = page.locator("#cl-feed-empty")
        expect(empty).to_be_visible(timeout=5000)
        print("empty kept:", " ".join(empty.locator("h2").inner_text().split()))
        dlb = page.locator("[data-testid=download-btn]")
        expect(dlb).to_be_disabled(timeout=3000)
        print("download label when zero kept:", page.locator("#cl-download-label").inner_text(), "| title:", dlb.get_attribute("title"))
        assert page.locator("#cl-download-label").inner_text() == "Nothing to export"
        shot(page, "review_all_deleted_1440")
        page.locator("[data-testid=empty-restore-all]").click()
        expect(page.locator(".cl-card")).to_have_count(total, timeout=6000)
        expect(dlb).to_be_enabled(timeout=3000)
        print("after restore-all kept:", page.locator("#cl-kept-big").inner_text(), "label:", page.locator("#cl-download-label").inner_text())

        # ------------------------------------------------------------ K. home button clears URL
        step("K. home button from review")
        page.locator(".cl-review-bar [data-testid=home-btn]").click()
        expect(page.locator("[data-testid=dropzone]")).to_be_visible(timeout=5000)
        print("url after home:", page.url)
        assert "job=" not in page.url and "token=" not in page.url

        # ------------------------------------------------------------ L. PDF flow
        step("L. PDF flow (strip fixture)")
        page.locator("#cl-file-input").set_input_files([str(QA / "chapter_07_strip.pdf")])
        expect(page.locator(".cl-file-row-pdf")).to_have_count(1, timeout=4000)
        page.wait_for_timeout(250)
        shot(page, "upload_pdf_1440.png") if False else shot(page, "upload_pdf_1440")
        page.locator("[data-testid=start-btn]").click()
        page.wait_for_selector("[data-testid=download-btn]", timeout=90000)
        page.wait_for_timeout(600)
        pdf_cards = page.locator(".cl-card").count()
        m = re.search(r"job=([^&]+)&token=([^&]+)", page.url)
        psnap = snapshot(m.group(1), m.group(2))
        print("PDF job panels:", pdf_cards, "stats:", {k: psnap["stats"][k] for k in ("panels_total", "pages", "dropped_text", "dropped_filler", "merged_scenes")})
        assert pdf_cards == psnap["stats"]["panels_total"] and pdf_cards >= 1
        print("PDF panel metas:", [" ".join(page.locator(".cl-card-meta").nth(i).inner_text().split()) for i in range(pdf_cards)])
        # wait images lazy load
        for y in range(0, 4000, 500):
            page.evaluate("(y) => { window.__clFind().scrollTop = y; }", y)
            page.wait_for_timeout(150)
        page.evaluate("() => { window.__clFind().scrollTop = 0; }")
        page.wait_for_timeout(250)
        shot(page, "review_pdf_1440")

        # ------------------------------------------------------------ M. expired resume
        step("M. expired session resume")
        p2 = ctx.new_page()
        p2.goto(f"{URL}/?job=deadbeefdeadbeef&token=not-a-real-token", wait_until="domcontentloaded", timeout=60000)
        p2.wait_for_selector("#cl-app", timeout=45000)
        p2.wait_for_selector(".cl-studio-banner", timeout=15000)
        print("expired notice:", " ".join(p2.locator(".cl-studio-banner").inner_text().split()))
        print("expired url:", p2.url)
        assert "job=" not in p2.url
        p2.screenshot(path=str(SHOTS / "expired_notice_1440.png"))
        p2.close()

        print("\nCONSOLE WARN/ERR:", logs[-12:])
        print("PAGE ERRORS:", errors[-8:])
        assert not errors, errors
        browser.close()
        print("\nE2E FLOW: ALL CHECKS PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
