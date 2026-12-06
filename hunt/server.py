"""Local dashboard: http://127.0.0.1:8765. Bound to localhost; POSTs need the per-session token and a same-origin request."""
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import config, run

PAGE = Path(__file__).with_name("dashboard.html")
TOKEN = secrets.token_urlsafe(24)
RUN = {"running": False, "log": [], "error": None}
LOCK = threading.Lock()


def _log(msg):
    RUN["log"].append(msg)
    RUN["log"] = RUN["log"][-200:]


def _start_run():
    with LOCK:
        if RUN["running"]:
            return False
        RUN.update(running=True, log=[], error=None)

    def work():
        try:
            run.run(_log)
        except Exception as e:
            RUN["error"] = str(e)
            _log(f"Run failed: {e}")
        finally:
            RUN["running"] = False
    threading.Thread(target=work, daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self):
        origin = self.headers.get("Origin")
        host = f"http://{self.headers.get('Host')}"
        return self.headers.get("X-Hunt-Token") == TOKEN and (origin is None or origin == host)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, PAGE.read_text().replace("__TOKEN__", TOKEN), "text/html; charset=utf-8")
        if self.path == "/api/state":
            state = json.loads(config.STATE.read_text()) if config.STATE.exists() else {"jobs": {}}
            return self._send(200, {**state, "run": RUN})
        if self.path.startswith("/resume/") and self.path.endswith(".pdf"):
            jid = self.path[len("/resume/"):-4]
            pdf = (config.OUT_RESUMES / f"{jid}.pdf").resolve()
            if pdf.parent != config.OUT_RESUMES.resolve() or not pdf.exists():  # no path traversal
                return self._send(404, {"error": "resume not found"})
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'inline; filename="Resume_{jid[:40]}.pdf"')
            self.end_headers()
            return self.wfile.write(pdf.read_bytes())
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._allowed():
            return self._send(403, {"error": "forbidden"})
        length = min(int(self.headers.get("Content-Length") or 0), 10_000)
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/run":
            return self._send(200, {"started": _start_run()})
        if self.path == "/api/status":
            try:
                return self._send(200, run.set_status(str(body.get("id")), str(body.get("status"))))
            except (KeyError, ValueError) as e:
                return self._send(400, {"error": str(e)})
        self._send(404, {"error": "not found"})


def serve(port=8765, open_browser=True):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"Job hunt dashboard: {url}  (Ctrl+C to stop)")
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
