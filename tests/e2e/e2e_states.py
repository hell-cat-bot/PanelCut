"""PanelCut E2E states QA — validation errors, real queue, busy 503, cancel, responsive, a11y."""
import json
import sys
import time
import traceback
import urllib.error
import urllib.request
import uuid
import os
from pathlib import Path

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
  return { id: a.id || '', cls: String(a.className || '').slice(0, 60), action: a.dataset ? (a.dataset.action || '') : '', tag: a.tagName, testid: a.dataset ? (a.dataset.testid || '') : '', text: (a.innerText || '').slice(0, 30) };
};
window.__clOverflow = () => {
  const r = window.__clFind();
  return {
    view: r.dataset.view,
    rootSW: r.scrollWidth, rootCW: r.clientWidth,
    docSW: document.documentElement.scrollWidth, winW: window.innerWidth,
    bodySW: document.body.scrollWidth,
  };
};
window.__clAudit = () => {
  const r = window.__clFind();
  const visible = (el) => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const name = (el) => (el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || '').trim();
  const out = { unlabeledButtons: [], imgsNoAlt: [], inputsNoLabel: [], h1: [] };
  for (const b of r.querySelectorAll('button')) {
    if (visible(b) && !name(b)) out.unlabeledButtons.push(b.outerHTML.slice(0, 120));
  }
  for (const im of r.querySelectorAll('img')) {
    if (!im.hasAttribute('alt')) out.imgsNoAlt.push(im.outerHTML.slice(0, 120));
  }
  for (const inp of r.querySelectorAll('input')) {
    if (inp.type === 'file' || inp.type === 'checkbox') continue;
    const lab = inp.closest('label') || (inp.id && r.querySelector(`label[for="${inp.id}"]`));
    if (!lab && !inp.getAttribute('aria-label')) out.inputsNoLabel.push(inp.outerHTML.slice(0, 100));
  }
  out.h1 = Array.from(r.querySelectorAll('h1')).map(h => h.innerText.replace(/\\s+/g, ' ').slice(0, 60));
  return out;
};
"""


def health():
    with urllib.request.urlopen(URL + "/api/health", timeout=10) as r:
        return json.loads(r.read().decode())


def wait_drained(timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        h = health()
        if not h["active"] and h["queued"] == 0:
            return time.time() - t0
        time.sleep(0.4)
    raise TimeoutError(f"queue did not drain: {health()}")


def api_submit(paths, client_id, fields=None):
    boundary = "----panelcutqa" + uuid.uuid4().hex
    parts = []
    fields = dict(fields or {}, client_id=client_id)
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    for p in paths:
        p = Path(p)
        mime = "application/pdf" if p.suffix.lower() == ".pdf" else "image/jpeg"
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{p.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode()
            + p.read_bytes() + b"\r\n"
        )
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(URL + "/api/jobs", data=body, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Content-Length": str(len(body)),
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def shot(page, name):
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def new_page(ctx, logs, errors, url=URL):
    page = ctx.new_page()
    page.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_selector("#cl-app", timeout=45000)
    page.wait_for_timeout(900)
    return page


def step(msg):
    print(f"\n== {msg}", flush=True)


def main():
    logs, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ============================================================ 1. validation errors (server-side)
        step("1. server-side validation errors")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script(FIND_JS)
        page = new_page(ctx, logs, errors)
        fi = page.locator("#cl-file-input")
        banner = page.locator("[data-testid=landing-error]")

        def try_bad(filename, label):
            fi.set_input_files([str(QA / filename)])
            expect(page.locator(".cl-file-row")).to_have_count(1, timeout=5000)
            page.wait_for_timeout(150)
            page.locator("[data-testid=start-btn]").click()
            expect(banner).to_be_visible(timeout=10000)
            page.wait_for_timeout(500)
            txt = " ".join(banner.inner_text().split())
            act = page.evaluate("() => window.__clActive()")
            print(f"{label}: {txt}")
            return txt, act

        txt, act = try_bad("too_many_pages.pdf", "41-page PDF")
        print("focus after landing error:", act)
        shot(page, "error_too_many_pages_1440")
        assert "40" in txt and "41" in txt, txt
        banner.locator("button").click()
        expect(page.locator(".cl-studio-banner")).to_have_count(0)
        page.locator("[data-action=clear-files]").click()
        expect(page.locator(".cl-file-row")).to_have_count(0)

        txt, _ = try_bad("bad.pdf", "bad PDF")
        page.locator("[data-testid=landing-error] button").click()
        page.locator("[data-action=clear-files]").click()

        txt, _ = try_bad("fake.jpg", "fake JPG")
        page.locator("[data-testid=landing-error] button").click()
        page.locator("[data-action=clear-files]").click()
        expect(page.locator(".cl-file-row")).to_have_count(0)

        # bulk / custom contact band
        mail = page.locator("a.cl-bulk-email")
        expect(mail).to_be_visible(timeout=4000)
        href = mail.get_attribute("href") or ""
        print("bulk email:", mail.inner_text().strip(), "| href:", href[:80])
        assert mail.inner_text().strip() == "ayandeep76@gmail.com"
        assert "mailto:ayandeep76@gmail.com" in href and "subject=" in href
        page.evaluate("() => { const r = window.__clFind(); r.querySelector('#cl-bulk').scrollIntoView({block:'center'}); }")
        page.wait_for_timeout(400)
        shot(page, "bulk_band_1440")
        try:
            ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        except Exception as exc:
            print("clipboard permission grant skipped:", exc)
        page.locator("[data-testid=copy-email]").click()
        toast = page.locator(".cl-toast")
        expect(toast).to_be_visible(timeout=4000)
        tcopy = " ".join(toast.inner_text().split())
        print("copy email toast:", tcopy)
        assert "ayandeep76@gmail.com" in tcopy
        try:
            clip = page.evaluate("() => navigator.clipboard.readText()")
            print("clipboard now:", clip)
        except Exception as exc:
            print("clipboard read skipped:", exc)
        page.locator("[data-action=toast-close]").click()
        expect(toast).to_have_count(0)
        page.evaluate("() => { const r = window.__clFind(); r.scrollTop = 0; }")

        # keyboard: skip link
        page.evaluate("() => { window.__clFind().scrollTop = 0; }")
        page.locator("#cl-app").focus() if False else None
        page.keyboard.press("Tab")
        a1 = page.evaluate("() => window.__clActive()")
        print("first Tab focus:", a1)
        # focus may start wherever previous clicks left it; navigate fresh for skip-link check
        page2 = new_page(ctx, logs, errors)
        page2.keyboard.press("Tab")
        a2 = page2.evaluate("() => window.__clActive()")
        print("fresh page first Tab:", a2)
        page2.keyboard.press("Enter")
        a3 = page2.evaluate("() => window.__clActive()")
        print("after activating skip link:", a3)
        page2.close()

        audit = page.evaluate("() => window.__clAudit()")
        print("landing a11y audit:", json.dumps(audit)[:400])
        ctx.close()

        # ============================================================ 1b. landing alignment + in-page nav regression
        step("1b. landing alignment + in-page nav (no overlap, aligned bulk box, sticky header, outer scroll lock, tall viewport)")
        SHELL_JS = """() => {
          const r = window.__clFind();
          const app = r.getBoundingClientRect();
          const nav = r.querySelector('.cl-nav').getBoundingClientRect();
          const chain = [];
          let n = r;
          for (let i = 0; i < 30 && n; i++) {
            if (n.nodeType === 1) chain.push({ root: n === r, tid: n.getAttribute('data-testid') || '', cls: (n.getAttribute('class') || '').slice(0, 28), st: n.scrollTop, sl: n.scrollLeft, top: Math.round(n.getBoundingClientRect().top), h: Math.round(n.getBoundingClientRect().height) });
            let next = n.parentElement;
            if (!next) { const rn = n.getRootNode ? n.getRootNode() : null; next = rn && rn.host ? rn.host : null; }
            n = next;
          }
          return { appTop: Math.round(app.top), appH: Math.round(app.height), navTop: Math.round(nav.top), navH: Math.round(nav.height), docY: Math.round(window.scrollY), vh: window.innerHeight, rootST: Math.round(r.scrollTop), chain };
        }"""
        for (vw, vh) in ((1440, 900), (1920, 1080)):
            cS = browser.new_context(viewport={"width": vw, "height": vh})
            cS.add_init_script(FIND_JS)
            pS = new_page(cS, logs, errors)
            hero = pS.evaluate("""() => {
              const r = window.__clFind();
              const R = (s) => { const e = r.querySelector(s); const b = e.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, left: b.left, right: b.right, h: b.height }; };
              return { points: R('.cl-points'), cta: R('.cl-hero-cta'), btn: R('.cl-hero-cta .cl-btn-xl'), note: R('.cl-hero-note'), copy: R('.cl-hero-copy'), visual: R('.cl-hero-visual') };
            }""")
            gap_pts = hero["cta"]["top"] - hero["points"]["bottom"]
            gap_note = hero["note"]["top"] - hero["btn"]["bottom"]
            print(f"[{vw}x{vh}] hero gaps: points->cta {gap_pts:.1f}px, button->note {gap_note:.1f}px")
            assert gap_pts >= 24, hero
            assert gap_note >= 12, hero
            bulk = pS.evaluate("""() => {
              const r = window.__clFind();
              const R = (s) => { const e = r.querySelector(s); const b = e.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, h: b.height }; };
              const btns = Array.from(r.querySelectorAll('.cl-bulk-actions .cl-btn')).map(e => { const b = e.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom), h: Math.round(b.height) }; });
              const lim = r.querySelector('.cl-limits').getBoundingClientRect();
              const card = r.querySelector('.cl-bulk-card').getBoundingClientRect();
              const foot = r.querySelector('.cl-footer').getBoundingClientRect();
              return { kicker: R('.cl-bulk-copy .cl-kicker'), list: R('.cl-bulk-list'), contact: R('.cl-bulk-contact'), btns,
                       gapLimitsBulk: card.top - lim.bottom, gapBulkFooter: foot.top - card.bottom };
            }""")
            print(f"[{vw}x{vh}] bulk alignment: contact {bulk['contact']['top']:.1f}..{bulk['contact']['bottom']:.1f} vs copy {bulk['kicker']['top']:.1f}..{bulk['list']['bottom']:.1f}; buttons {bulk['btns']}")
            print(f"[{vw}x{vh}] bulk section gaps: limits->card {bulk['gapLimitsBulk']:.1f}px, card->footer {bulk['gapBulkFooter']:.1f}px")
            assert abs(bulk["contact"]["top"] - bulk["kicker"]["top"]) <= 2, bulk
            assert abs(bulk["contact"]["bottom"] - bulk["list"]["bottom"]) <= 2, bulk
            assert bulk["btns"][0]["top"] == bulk["btns"][1]["top"] and bulk["btns"][0]["h"] == bulk["btns"][1]["h"], bulk
            assert bulk["gapLimitsBulk"] >= 48, bulk   # regression: orange card was flush against the dark stats section
            assert bulk["gapBulkFooter"] >= 48, bulk
            init = pS.evaluate(SHELL_JS)
            assert init["appTop"] == 0 and init["appH"] == vh and init["navTop"] == 0, init
            for act in ("scroll-bulk", "scroll-what", "scroll-how", "scroll-top"):
                pS.locator(f".cl-nav [data-action={act}]").click()
                pS.wait_for_timeout(950)
                st = pS.evaluate(SHELL_JS)
                bad = [c for c in st["chain"] if not c["root"] and (c["st"] != 0 or c["sl"] != 0 or (c["top"] != 0 and c["h"] > 0))]
                assert st["appTop"] == 0 and st["appH"] == vh and st["navTop"] == 0 and st["docY"] == 0, (act, st)
                assert not bad, (act, bad)
                if act == "scroll-bulk":
                    foot = pS.evaluate("""() => { const r = window.__clFind(); const f = r.querySelector('.cl-footer').getBoundingClientRect(); const b = r.querySelector('.cl-bulk-card').getBoundingClientRect(); return { footerBottom: Math.round(f.bottom), bulkTop: Math.round(b.top), vh: innerHeight }; }""")
                    print(f"[{vw}x{vh}] after Bulk nav: rootST={st['rootST']} navTop={st['navTop']} bulkTop={foot['bulkTop']} footerBottom={foot['footerBottom']} (vh {vh})")
                    assert foot["footerBottom"] <= vh + 1 and foot["footerBottom"] >= vh - 40, foot
                    shot(pS, f"landing_bulk_nav_{vw}")
            cS.close()

        # ============================================================ 2. real queue (2 clients)
        step("2. real queue: client B queues behind heavy client A")
        cA = browser.new_context(viewport={"width": 1440, "height": 900})
        cA.add_init_script(FIND_JS)
        pA = new_page(cA, logs, errors)
        pA.locator("#cl-file-input").set_input_files([str(QA / "heavy_chapter.pdf")])
        expect(pA.locator(".cl-file-row-pdf")).to_have_count(1, timeout=5000)
        t_start = time.time()
        pA.locator("[data-testid=start-btn]").click()
        expect(pA.locator("[data-testid=progress-num]")).to_be_visible(timeout=5000)
        # wait until server confirmed extracting
        for _ in range(40):
            try:
                if "EXTRACTING" in pA.locator("[data-testid=phase-label]").inner_text().upper():
                    break
            except Exception:
                pass
            pA.wait_for_timeout(100)

        cB = browser.new_context(viewport={"width": 1440, "height": 900})
        cB.add_init_script(FIND_JS)
        pB = new_page(cB, logs, errors)
        pB.locator("#cl-file-input").set_input_files([str(QA / "slice_01.jpg"), str(QA / "slice_02.jpg")])
        expect(pB.locator(".cl-file-row")).to_have_count(2, timeout=5000)
        pB.wait_for_timeout(300)
        pB.locator("[data-testid=start-btn]").click()
        expect(pB.locator("#cl-phase-label")).to_contain_text("queue", timeout=6000)
        pB.wait_for_timeout(500)
        q_info = {
            "phase": pB.locator("#cl-phase-label").inner_text(),
            "eta_main": pB.locator("#cl-eta-main").inner_text(),
            "eta_sub": pB.locator("#cl-eta-sub").inner_text(),
            "queue_tile": pB.locator("#cl-proc-queue").inner_text(),
            "progress": pB.locator("[data-testid=progress-num]").inner_text(),
            "steps": [" ".join(pB.locator(f"#cl-step-{i}").inner_text().split()) for i in range(1, 5)],
            "title": pB.locator("#cl-proc-title").inner_text(),
            "health": health(),
        }
        print("queued view:", json.dumps(q_info, ensure_ascii=False))
        assert q_info["health"]["active"] and q_info["health"]["queued"] == 1, q_info["health"]
        assert "Starts in" in q_info["eta_main"]
        shot(pB, "queued_1440")
        # B waits for completion
        expect(pB.locator("[data-testid=download-btn]")).to_be_visible(timeout=90000)
        t_b = time.time() - t_start
        print(f"B reached review after {t_b:.1f}s; panels={pB.locator('.cl-card').count()}")
        pB.wait_for_timeout(300)
        shot(pB, "review_after_queue_1440")
        # A also completes
        expect(pA.locator("[data-testid=download-btn]")).to_be_visible(timeout=90000)
        print(f"A reached review after {time.time() - t_start:.1f}s; panels={pA.locator('.cl-card').count()}")
        # capture A review top at 1440 (heavy PDF = many panels)
        shot(pA, "review_heavy_pdf_1440")
        cA.close()
        cB.close()

        # ============================================================ 3. busy (503) with real full queue
        step("3. server busy (queue full) real 503 → busy view → back → retry")
        cA = browser.new_context(viewport={"width": 1440, "height": 900})
        cA.add_init_script(FIND_JS)
        pA = new_page(cA, logs, errors)
        pA.locator("#cl-file-input").set_input_files([str(QA / "heavy_chapter.pdf")])
        expect(pA.locator(".cl-file-row-pdf")).to_have_count(1, timeout=5000)
        pA.locator("[data-testid=start-btn]").click()
        for _ in range(60):
            h = health()
            if h["active"] and h["queued"] == 0:
                break
            time.sleep(0.1)
        else:
            raise TimeoutError("active job did not start")
        fillers = []
        for i in range(6):
            st, body = api_submit([QA / "slice_01.jpg", QA / "slice_02.jpg"], f"filler-{i}")
            assert st == 201, (st, body)
            fillers.append(body["id"])
        st7, body7 = api_submit([QA / "slice_01.jpg"], "filler-overflow")
        print("7th queued submit (API) ->", st7, body7.get("error", {}).get("code"), "eta:", body7.get("eta_seconds"))
        assert st7 == 503 and body7["error"]["code"] == "busy"
        print("health with full queue:", health())

        cB = browser.new_context(viewport={"width": 1440, "height": 900})
        cB.add_init_script(FIND_JS)
        pB = new_page(cB, logs, errors)
        pB.locator("#cl-file-input").set_input_files([str(QA / "chapter_07_strip.pdf")])
        expect(pB.locator(".cl-file-row-pdf")).to_have_count(1, timeout=5000)
        pB.locator("[data-testid=start-btn]").click()
        busy = pB.locator("[data-testid=busy-view]")
        expect(busy).to_be_visible(timeout=8000)
        pB.wait_for_timeout(300)
        print("busy view text:", " ".join(busy.inner_text().split())[:420])
        chips = pB.locator(".cl-kept-list .cl-chip").all_inner_texts()
        print("busy kept files:", chips)
        assert any("chapter_07_strip.pdf" in c for c in chips)
        shot(pB, "busy_1440")
        assert "job=" not in pB.url
        expect(pB.locator(".cl-nav [data-testid=home-btn]")).to_be_visible()
        pB.locator("[data-action=busy-back]").first.click()
        expect(pB.locator(".cl-queue-card")).to_be_visible(timeout=5000)
        print("after busy-back: queued files still present:", pB.locator(".cl-file-row").count(), pB.locator(".cl-file-row-pdf .cl-file-name").inner_text())
        shot(pB, "busy_back_upload_1440")
        pB.wait_for_timeout(200)
        # back at landing; clean up queue
        pB.locator("[data-action=clear-files]").click()
        expect(pB.locator("[data-testid=dropzone]")).to_be_visible(timeout=5000)
        drain = wait_drained(120)
        print(f"queue drained in {drain:.1f}s")
        cA.close()
        cB.close()

        # ============================================================ 4. cancel flow
        step("4. cancel during processing")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script(FIND_JS)
        page = new_page(ctx, logs, errors)
        page.locator("#cl-file-input").set_input_files([str(QA / "heavy_chapter.pdf")])
        expect(page.locator(".cl-file-row-pdf")).to_have_count(1, timeout=5000)
        page.locator("[data-testid=start-btn]").click()
        expect(page.locator("[data-testid=progress-num]")).to_be_visible(timeout=5000)
        expect(page.locator("[data-testid=phase-label]")).to_contain_text("Extracting", timeout=8000)
        page.wait_for_timeout(150)
        page.locator("[data-testid=cancel-btn]").click()
        p_cancel = " ".join(page.locator("#cl-phase-label").inner_text().split())
        print("phase right after cancel click:", p_cancel)
        term = page.locator("[data-testid=terminal-view]")
        expect(term).to_be_visible(timeout=30000)
        page.wait_for_timeout(300)
        print("terminal text:", " ".join(term.inner_text().split())[:360])
        shot(page, "terminal_cancelled_1440")
        assert "job=" not in page.url
        assert not health()["active"], health()
        # Home in the top nav of the terminal page resets to a clean landing page.
        expect(page.locator(".cl-nav [data-testid=home-btn]")).to_be_visible()
        page.locator(".cl-nav [data-action=go-home]").first.click()
        expect(page.locator("[data-testid=dropzone]")).to_be_visible(timeout=5000)
        assert page.locator(".cl-file-row").count() == 0

        # ============================================================ 4b. Home button mid-processing + in review
        step("4b. home button leaves a running job cleanly and returns from review")
        page.locator("#cl-file-input").set_input_files([str(QA / "heavy_chapter.pdf")])
        expect(page.locator(".cl-file-row-pdf")).to_have_count(1, timeout=5000)
        page.locator("[data-testid=start-btn]").click()
        expect(page.locator("[data-testid=phase-label]")).to_contain_text("Extracting", timeout=8000)
        page.wait_for_timeout(200)
        nav_home = page.locator(".cl-nav [data-testid=home-btn]")
        expect(nav_home).to_be_visible(timeout=3000)
        nav_home.click()
        expect(page.locator("[data-testid=dropzone]")).to_be_visible(timeout=5000)
        assert "job=" not in page.url and "token=" not in page.url, page.url
        after_home = None
        for _ in range(40):
            after_home = health()
            if not after_home["active"] and after_home["queued"] == 0:
                break
            time.sleep(0.2)
        print("health after Home mid-processing:", after_home)
        assert after_home and not after_home["active"] and after_home["queued"] == 0, after_home
        # run a quick image job to review, then use the review-bar Home button
        page.locator("#cl-file-input").set_input_files([str(QA / "slice_01.jpg"), str(QA / "slice_02.jpg")])
        expect(page.locator(".cl-file-row")).to_have_count(2, timeout=5000)
        page.locator("[data-testid=start-btn]").click()
        page.wait_for_selector("[data-testid=download-btn]", timeout=60000)
        review_home = page.locator(".cl-review-bar [data-testid=home-btn]")
        expect(review_home).to_be_visible(timeout=5000)
        page.wait_for_timeout(400)
        page.evaluate("() => { const r = window.__clFind(); r.scrollTop = 0; }")
        shot(page, "review_home_btn_1440")
        review_home.click()
        expect(page.locator("[data-testid=dropzone]")).to_be_visible(timeout=5000)
        assert "job=" not in page.url and "token=" not in page.url, page.url
        print("home from review: url clean, landing shown, job left for TTL")
        ctx.close()

        # ============================================================ 5. responsive views + overflow
        step("5. responsive screenshots + overflow checks")
        for (w, h, touch) in [(1024, 768, False), (768, 1024, False), (375, 812, True)]:
            kw = {"viewport": {"width": w, "height": h}, "has_touch": touch, "is_mobile": touch, "device_scale_factor": 1, "accept_downloads": True}
            ctx = browser.new_context(**kw)
            ctx.add_init_script(FIND_JS)
            page = new_page(ctx, logs, errors)
            page.wait_for_timeout(500)
            ov = page.evaluate("() => window.__clOverflow()")
            shot(page, f"landing_{w}")
            print(f"[{w}] landing overflow:", ov)
            assert ov["rootSW"] <= ov["rootCW"] + 1 and ov["docSW"] <= ov["winW"] + 1, ov
            bgap = page.evaluate("""() => { const r = window.__clFind(); const l = r.querySelector('.cl-limits').getBoundingClientRect(); const c = r.querySelector('.cl-bulk-card').getBoundingClientRect(); return Math.round(c.top - l.bottom); }""")
            print(f"[{w}] limits->bulk gap: {bgap}px")
            assert bgap >= 24, bgap
            page.evaluate("() => { const r = window.__clFind(); r.querySelector('#cl-upload').scrollIntoView({block:'start'}); }")
            page.wait_for_timeout(350)
            shot(page, f"upload_{w}")
            page.evaluate("() => { const r = window.__clFind(); r.querySelector('#cl-how').scrollIntoView({block:'start'}); }")
            page.wait_for_timeout(350)
            shot(page, f"landing_steps_{w}")
            page.evaluate("() => { const r = window.__clFind(); r.querySelector('#cl-what').scrollIntoView({block:'start'}); }")
            page.wait_for_timeout(350)
            shot(page, f"landing_limits_{w}")
            page.evaluate("() => { const r = window.__clFind(); r.querySelector('#cl-bulk').scrollIntoView({block:'start'}); }")
            page.wait_for_timeout(350)
            shot(page, f"landing_bulk_{w}")
            page.evaluate("() => { const r = window.__clFind(); r.scrollTop = 0; }")
            # upload two images -> processing shot -> review
            page.locator("#cl-file-input").set_input_files([str(QA / "slice_01.jpg"), str(QA / "slice_02.jpg")])
            expect(page.locator(".cl-file-row")).to_have_count(2, timeout=5000)
            page.wait_for_timeout(250)
            page.evaluate("() => { const r = window.__clFind(); r.querySelector('#cl-upload').scrollIntoView({block:'start'}); }")
            page.wait_for_timeout(300)
            shot(page, f"upload_filled_{w}")
            page.locator("[data-testid=start-btn]").click()
            expect(page.locator("[data-testid=progress-num]")).to_be_visible(timeout=5000)
            # capture processing quickly before it finishes
            page.wait_for_timeout(220)
            shot(page, f"processing_{w}")
            ovp = page.evaluate("() => window.__clOverflow()")
            print(f"[{w}] processing overflow:", ovp)
            assert ovp["rootSW"] <= ovp["rootCW"] + 1, ovp
            page.wait_for_selector("[data-testid=download-btn]", timeout=60000)
            page.wait_for_timeout(700)
            ovr = page.evaluate("() => window.__clOverflow()")
            shot(page, f"review_{w}")
            print(f"[{w}] review overflow:", ovr)
            assert ovr["rootSW"] <= ovr["rootCW"] + 1 and ovr["docSW"] <= ovr["winW"] + 1, ovr
            # scroll feed to second panel
            page.evaluate("() => { const r = window.__clFind(); const c = r.querySelectorAll('.cl-card')[1]; if (c) c.scrollIntoView({block:'start'}); }")
            page.wait_for_timeout(400)
            shot(page, f"review_scrolled_{w}")
            # open crop editor
            page.evaluate("() => { const r = window.__clFind(); r.scrollTop = 0; }")
            page.wait_for_timeout(200)
            page.locator("[data-testid=crop-btn-1]").first.click()
            expect(page.locator("[data-testid=crop-modal]")).to_be_visible(timeout=5000)
            page.wait_for_selector("#cl-crop-canvas.is-ready", timeout=10000)
            page.wait_for_timeout(400)
            shot(page, f"crop_{w}")
            info = page.evaluate("""() => {
              const r = window.__clFind();
              const m = r.querySelector('[data-testid=crop-modal]');
              const mr = m.getBoundingClientRect();
              const box = r.querySelector('#cl-crop-box');
              const stage = r.querySelector('#cl-crop-stage');
              const canvas = r.querySelector('#cl-crop-canvas');
              return {modal: {x: Math.round(mr.x), y: Math.round(mr.y), w: Math.round(mr.width), h: Math.round(mr.height)},
                      vw: window.innerWidth, vh: window.innerHeight,
                      modalSW: m.scrollWidth, modalCW: m.clientWidth,
                      hs: getComputedStyle(box).getPropertyValue('--hs').trim(),
                      coarse: matchMedia('(pointer: coarse)').matches,
                      stage: {w: Math.round(stage.clientWidth), h: Math.round(stage.clientHeight)},
                      canvas: {w: Math.round(canvas.getBoundingClientRect().width), h: Math.round(canvas.getBoundingClientRect().height)},
                      bodySW: r.scrollWidth, bodyCW: r.clientWidth};
            }""")
            print(f"[{w}] crop modal:", info)
            assert info["modal"]["x"] >= 0 and info["modal"]["w"] <= info["vw"] + 0.5 and info["modal"]["h"] <= info["vh"] + 0.5, info
            assert info["modalSW"] <= info["modalCW"] + 1, info
            assert info["canvas"]["w"] <= info["stage"]["w"] + 1 and info["canvas"]["h"] <= info["stage"]["h"] + 1, info
            if touch:
                print(f"[{w}] coarse pointer: {info['coarse']} handle hit size: {info['hs']}")
                assert info["coarse"] and info["hs"] == "44px", info
            # close modal
            page.locator("[data-testid=crop-close]").click()
            expect(page.locator("[data-testid=crop-modal]")).to_have_count(0, timeout=4000)
            # duplicate + feedback controls are present and sized for touch on every viewport
            dup_box = page.locator(".cl-card [data-action=duplicate]").first.bounding_box()
            print(f"[{w}] duplicate button box:", {k: round(v) for k, v in dup_box.items()})
            assert dup_box and dup_box["width"] >= 43.5 and dup_box["height"] >= 43.5, dup_box
            page.evaluate("() => { const r = window.__clFind(); r.scrollTop = 0; }")
            page.wait_for_timeout(200)
            fb_open = page.locator("[data-testid=feedback-open]")
            if fb_open.is_visible():
                fb_open.click()
            else:
                # phones hide the quick-tools rail card: the prompt still opens after a ZIP download
                with page.expect_download(timeout=30000):
                    page.locator("[data-testid=download-btn]").click()
                print(f"[{w}] feedback prompt triggered by ZIP download")
            expect(page.locator("[data-testid=feedback-modal]")).to_be_visible(timeout=6000)
            page.wait_for_timeout(300)
            fbi = page.evaluate("""() => { const r = window.__clFind(); const m = r.querySelector('[data-testid=feedback-modal]'); const b = m.getBoundingClientRect(); const cat = r.querySelector('.cl-feedback-cat').getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height), vw: innerWidth, vh: innerHeight, sw: m.scrollWidth, cw: m.clientWidth, rootSW: r.scrollWidth, rootCW: r.clientWidth, catH: Math.round(cat.height) }; }""")
            print(f"[{w}] feedback modal:", fbi)
            assert fbi["x"] >= 0 and fbi["w"] <= fbi["vw"] + 0.5 and fbi["h"] <= fbi["vh"] + 0.5, fbi
            assert fbi["sw"] <= fbi["cw"] + 1 and fbi["rootSW"] <= fbi["rootCW"] + 1, fbi
            if touch:
                assert fbi["catH"] >= 43.5, fbi
            shot(page, f"feedback_{w}")
            page.keyboard.press("Escape")
            expect(page.locator("[data-testid=feedback-modal]")).to_have_count(0, timeout=3000)
            # scroll rail summary at top
            page.evaluate("() => { const r = window.__clFind(); r.scrollTop = 0; }")
            page.wait_for_timeout(200)
            audit = page.evaluate("() => window.__clAudit()")
            if audit["unlabeledButtons"] or audit["imgsNoAlt"] or audit["inputsNoLabel"]:
                print(f"[{w}] a11y audit issues:", json.dumps(audit)[:500])
            ctx.close()

        # ============================================================ 6. reduced motion
        step("6. reduced motion")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        ctx.add_init_script(FIND_JS)
        page = new_page(ctx, logs, errors)
        rm = page.evaluate("""() => {
          const r = window.__clFind();
          const scan = r.querySelector('.cl-art-scan');
          const copy = r.querySelector('.cl-hero-copy');
          return {scanDisplay: getComputedStyle(scan).display, copyOpacity: getComputedStyle(copy.querySelector('.cl-reveal')).opacity, anim: getComputedStyle(scan).animationName};
        }""")
        print("reduced motion:", rm)
        assert rm["scanDisplay"] == "none" and rm["copyOpacity"] == "1", rm
        ctx.close()

        # ============================================================ 7. mobile busy + queued screenshots (rerun busy at 375 via route? skip real)
        print("\nCONSOLE WARN/ERR:", logs[-15:])
        print("PAGE ERRORS:", errors[-10:])
        assert not errors, errors
        print("final health:", health())
        browser.close()
        print("\nE2E STATES: ALL CHECKS PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
