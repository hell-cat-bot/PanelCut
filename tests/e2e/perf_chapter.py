"""Measure a chapter-sized job end-to-end: creation, ETA accuracy, memory."""
import json, os, subprocess, sys, threading, time, urllib.request, urllib.error, uuid
from pathlib import Path

REPO_ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO_ROOT)
from tests import fixtures as fx

QA = Path((os.environ.get("PANELCUT_QA_DIR") or os.environ.get("CUTLINE_QA_DIR")) or (Path(__file__).resolve().parent / "_qa"))
QA.mkdir(parents=True, exist_ok=True)
URL = (os.environ.get("PANELCUT_URL") or os.environ.get("CUTLINE_URL") or "http://localhost:8501")
PDF = QA / "chapter_long.pdf"

if not PDF.exists():
    t0 = time.time()
    pages = [fx.make_artwork(800, 3000, seed=200 + i) for i in range(30)]
    fx.write_pdf_from_images(PDF, pages, quality=80)
    print(f"built {PDF.name}: {PDF.stat().st_size/1e6:.2f} MB in {time.time()-t0:.1f}s")
print("file:", PDF.name, f"{PDF.stat().st_size/1024/1024:.2f} MiB")


def health():
    with urllib.request.urlopen(URL + "/api/health", timeout=10) as r:
        return json.loads(r.read().decode())


def api_submit(paths, client_id):
    boundary = "----panelcutperf" + uuid.uuid4().hex
    parts = [f"--{boundary}\r\nContent-Disposition: form-data; name=\"client_id\"\r\n\r\n{client_id}\r\n".encode()]
    for p in paths:
        p = Path(p)
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{p.name}\"\r\nContent-Type: application/pdf\r\n\r\n".encode() + p.read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(URL + "/api/jobs", data=body, method="POST", headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "Content-Length": str(len(body))})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def snap(job_id, token):
    with urllib.request.urlopen(f"{URL}/api/jobs/{job_id}?token={token}", timeout=10) as r:
        return json.loads(r.read().decode())


# find server pid listening on 8501
pid_line = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-NetTCPConnection -LocalPort 8501 -State Listen).OwningProcess | Select-Object -First 1"], capture_output=True, text=True).stdout.strip()
pid = int(pid_line)
print("server pid:", pid)


def rss_mb():
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", f"$p = Get-Process -Id {pid}; [math]::Round($p.WorkingSet64/1MB,1)"], capture_output=True, text=True, timeout=10).stdout.strip()
        return float(out)
    except Exception:
        return None


base_rss = rss_mb()
print("baseline RSS MB:", base_rss)
peak = {"rss": base_rss or 0, "t": 0.0}
stop = threading.Event()


def sampler():
    while not stop.is_set():
        v = rss_mb()
        if v and v > peak["rss"]:
            peak["rss"] = v
        time.sleep(1.0)


th = threading.Thread(target=sampler, daemon=True)
th.start()

t0 = time.time()
st, body = api_submit([PDF], "perf-chapter")
print("submit:", st, "id:", body.get("id"), "initial eta:", body.get("eta_seconds"), "wait:", body.get("wait_seconds"))
assert st == 201, body
jid, tok = body["id"], body["token"]
samples = []
last_progress = -1
while True:
    s = snap(jid, tok)
    t = time.time() - t0
    if s["progress"] < last_progress - 1e-6:
        print("!! progress went backwards", last_progress, "->", s["progress"])
    last_progress = max(last_progress, s["progress"])
    samples.append({"t": round(t, 2), "state": s["state"], "phase": s["phase"], "progress": s["progress"], "eta": s["eta_seconds"], "pages_done": s["pages_done"], "pages_total": s["pages_total"]})
    if s["state"] in ("completed", "failed", "cancelled"):
        break
    time.sleep(0.35)
stop.set()
total = time.time() - t0
final = s
print("final state:", final["state"], "total actual:", round(final.get("elapsed_seconds") or total, 2), "s (wall", round(total, 2), "s)")
print("pages:", final["pages_done"], "/", final["pages_total"], "panels:", (final.get("stats") or {}).get("panels_total"))
print("stats:", {k: final["stats"][k] for k in ("panels_total", "pages", "dropped_text", "dropped_filler", "merged_scenes") if k in (final.get("stats") or {})})
print("peak RSS MB:", peak["rss"], "baseline:", base_rss)
# print compact timeline
print("timeline (t, phase, progress, eta, pages_done):")
last = None
for x in samples:
    key = (x["phase"], x["pages_done"])
    if key != last or x["state"] != "processing":
        print(f"  {x['t']:5.1f}s  {x['state']:10s} {x['phase']:10s} {x['progress']:5.1f}%  eta={x['eta']:3d}s  pages={x['pages_done']}/{x['pages_total']}")
        last = key
# ETA accuracy: for processing samples compute remaining actual time = start + elapsed_seconds(final) - now_actual
# use completion time as t_done
t_done = samples[-1]["t"]
errs = []
for x in samples:
    if x["state"] == "processing" and x["phase"] == "extracting" and x["t"] < t_done - 2.0:
        actual_left = t_done - x["t"]
        if actual_left > 1.0:
            errs.append((x["t"], x["eta"], round(actual_left, 1), round(x["eta"] - actual_left, 1)))
if errs:
    print("ETA check (t, eta, actual_remaining, diff):")
    step = max(1, len(errs) // 12)
    for e in errs[::step]:
        print("  ", e)
    diffs = [abs(e[3]) / max(1.0, e[2]) for e in errs if e[0] > 3.0]
    if diffs:
        print("mean rel abs error after 3s:", round(100 * sum(diffs) / len(diffs), 1), "%")
(QA / "perf_samples.json").write_text(json.dumps(samples, indent=1))
