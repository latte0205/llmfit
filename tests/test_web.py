import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from llmfit.hardware import Hardware
from llmfit.web import is_loopback, make_handler


class FakeOllama:
    def is_up(self): return True
    def installed(self): return []
    def loaded(self): return []


class FakePulls:
    def start(self, model):
        return {"id": "job1", "model": model, "status": "queued"}
    def get(self, job_id):
        return {"id": job_id, "model": "qwen:7b", "status": "complete"} if job_id == "job1" else None


@pytest.fixture
def server():
    hw = Hardware("Test", "x", "CPU", 4, 16, 8, False, None)
    handler = make_handler(lambda: hw, lambda: FakeOllama(), FakePulls())
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def request(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req)


def test_only_loopback_hosts_are_accepted():
    assert all(is_loopback(value) for value in ("127.0.0.1", "localhost", "::1"))
    assert not any(is_loopback(value) for value in ("0.0.0.0", "192.168.1.2", "example.com"))


def test_capabilities_dashboard_and_security_headers(server):
    with request(server + "/api/capabilities") as response:
        assert json.load(response) == {"local": True, "ollama": True}
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Cache-Control"] == "no-store"
    with request(server + "/api/dashboard") as response:
        assert json.load(response)["hardware"]["chip"] == "CPU"


def test_pull_routes_and_unknown_paths(server):
    with request(server + "/api/pulls", "POST", {"model": "qwen:7b"}) as response:
        assert json.load(response)["id"] == "job1"
    with request(server + "/api/pulls/job1") as response:
        assert json.load(response)["status"] == "complete"
    for path in ("/api/missing", "/../pyproject.toml"):
        with pytest.raises(urllib.error.HTTPError) as exc:
            request(server + path)
        assert exc.value.code == 404


def test_wrong_method_is_rejected(server):
    with pytest.raises(urllib.error.HTTPError) as exc:
        request(server + "/api/dashboard", "POST", {})
    assert exc.value.code == 405
