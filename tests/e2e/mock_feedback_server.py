"""Local mock of the PanelCut feedback webhook for browser QA (dev-only).

The real app forwards feedback to FormSubmit, which emails the maker.  Browser
tests must never send real mail, so start the test Streamlit server with:

    PANELCUT_FEEDBACK_WEBHOOK=http://127.0.0.1:8765/feedback

Then either start this mock standalone::

    python tests/e2e/mock_feedback_server.py [port]

or let ``e2e_flow.py`` start it in-process via ``start_mock_feedback_server()``.
The mock accepts ``POST /feedback``, replies like FormSubmit
(``{"success": "true"}``) and records every JSON payload it receives. A message
that starts with ``[reject]`` gets FormSubmit's rejection shape instead
(HTTP 200 with ``{"success": "false", "message": "..."}``) so tests can check
how the app surfaces upstream failures.
"""
from __future__ import annotations

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class MockFeedbackStore:
    def __init__(self) -> None:
        self.received: list[dict] = []
        self.lock = threading.Lock()


REJECT_PREFIX = "[reject]"


def make_handler(store: MockFeedbackStore, log_path: Path | None = None):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 (http.server API)
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length > 0 else b""
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception:
                payload = {"_raw": raw.decode("utf-8", "replace")}
            if self.path.rstrip("/") != "/feedback":
                body = b'{"success":"false","message":"unknown path"}'
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            message = str(payload.get("message", "")) if isinstance(payload, dict) else ""
            rejected = message.lstrip().lower().startswith(REJECT_PREFIX)
            with store.lock:
                store.received.append({
                    "path": self.path, "payload": payload,
                    "headers": dict(self.headers), "rejected": rejected,
                })
                if log_path:
                    try:
                        with open(log_path, "a", encoding="utf-8") as fh:
                            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
                    except OSError:
                        pass
            if rejected:
                # Mirrors FormSubmit's 200 + {"success":"false"} rejection shape.
                body = json.dumps({
                    "success": "false",
                    "message": "Simulated FormSubmit rejection: this form needs activation.",
                }).encode("utf-8")
            else:
                body = json.dumps({"success": "true", "message": "Feedback received"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # keep test output quiet
            pass

    return Handler


def start_mock_feedback_server(port: int = 8765, log_path: Path | None = None):
    store = MockFeedbackStore()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store, log_path))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True, name="panelcut-mock-feedback")
    thread.start()
    return httpd, store


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    default_log = Path(__file__).resolve().parent / "_qa" / "feedback_inbox.jsonl"
    log = Path(os.environ.get("PANELCUT_MOCK_FEEDBACK_LOG") or default_log)
    log.parent.mkdir(parents=True, exist_ok=True)
    httpd, store = start_mock_feedback_server(port, log)
    print(f"Mock feedback webhook: http://127.0.0.1:{port}/feedback -> {log}", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.shutdown()
