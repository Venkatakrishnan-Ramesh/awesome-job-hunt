import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hunt import config, server


@pytest.fixture()
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(config, "OUT_RESUMES", tmp_path / "tailored")
    (tmp_path / "tailored").mkdir()
    (tmp_path / "secret.pdf").write_bytes(b"%PDF secret")
    config.STATE.write_text(json.dumps({"jobs": {"a1": {"id": "a1", "title": "DevOps Engineer", "status": "new"}}}))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(url, data=None, headers=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=headers or {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_post_needs_the_session_token(base):
    assert call(base + "/api/status", {"id": "a1", "status": "applied"})[0] == 403


def test_post_rejects_other_origins(base):
    h = {"X-Hunt-Token": server.TOKEN, "Origin": "https://evil.example"}
    assert call(base + "/api/status", {"id": "a1", "status": "applied"}, h)[0] == 403


def test_status_update_with_token(base):
    code, body = call(base + "/api/status", {"id": "a1", "status": "applied"}, {"X-Hunt-Token": server.TOKEN})
    assert code == 200 and json.loads(body)["status"] == "applied"
    assert call(base + "/api/status", {"id": "a1", "status": "hacked"}, {"X-Hunt-Token": server.TOKEN})[0] == 400


def test_resume_route_blocks_path_traversal(base):
    assert call(base + "/resume/..%2Fsecret.pdf")[0] == 404
    assert call(base + "/resume/../secret.pdf")[0] == 404


def test_page_embeds_token(base):
    code, body = call(base + "/")
    assert code == 200 and server.TOKEN.encode() in body
