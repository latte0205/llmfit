"""Strictly loopback HTTP server for llmfit's optional local web mode."""

from __future__ import annotations

import ipaddress
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import urlsplit

from .hardware import detect
from .ollama import Ollama, OllamaError
from .pulls import PullManager
from .web_data import dashboard_payload

_STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
           "/index.html": ("index.html", "text/html; charset=utf-8"),
           "/styles.css": ("styles.css", "text/css; charset=utf-8"),
           "/app.js": ("app.js", "text/javascript; charset=utf-8")}


def is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def make_handler(hardware_factory=detect, ollama_factory=Ollama,
                 pulls: PullManager | None = None):
    pull_manager = pulls or PullManager(Ollama().pull_stream)

    class Handler(BaseHTTPRequestHandler):
        server_version = "llmfit-web"

        def log_message(self, format, *args):
            return

        def _headers(self, status: int, content_type: str, length: int) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            if urlsplit(self.path).path.startswith("/api/"):
                self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _send(self, status: int, body: bytes, content_type="application/json; charset=utf-8"):
            self._headers(status, content_type, len(body))
            self.wfile.write(body)

        def _json(self, status: int, value: dict):
            self._send(status, json.dumps(value).encode("utf-8"))

        def _error(self, status: int, message: str):
            self._json(status, {"error": message})

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in _STATIC:
                name, content_type = _STATIC[path]
                try:
                    body = resources.files("llmfit").joinpath("web_static", name).read_bytes()
                except (FileNotFoundError, ModuleNotFoundError):
                    self._error(404, "Not found")
                    return
                self._send(200, body, content_type)
                return
            if path == "/api/capabilities":
                self._json(200, {"local": True, "ollama": ollama_factory().is_up()})
                return
            if path == "/api/dashboard":
                client = ollama_factory()
                try:
                    installed = client.installed() if client.is_up() else []
                    loaded = client.loaded() if client.is_up() else []
                    body = dashboard_payload(hardware_factory(), installed, loaded)
                    body["ollama"] = {"available": client.is_up()}
                    self._json(200, body)
                except Exception:
                    self._error(503, "Local dashboard is temporarily unavailable")
                return
            prefix = "/api/pulls/"
            if path.startswith(prefix) and path[len(prefix):] and "/" not in path[len(prefix):]:
                job = pull_manager.get(path[len(prefix):])
                self._json(200, job) if job else self._error(404, "Pull job not found")
                return
            self._error(404, "Not found")

        def do_POST(self):
            path = urlsplit(self.path).path
            if path != "/api/pulls":
                self._error(405 if path.startswith("/api/") else 404,
                            "Method not allowed" if path.startswith("/api/") else "Not found")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 4096:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
                job = pull_manager.start(body.get("model"))
            except (ValueError, TypeError, json.JSONDecodeError):
                self._error(400, "Invalid model pull request")
                return
            self._json(202, job)

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8765,
          open_browser: bool = True) -> None:
    if not is_loopback(host):
        raise ValueError("Local web mode may bind only to a loopback address")
    server = ThreadingHTTPServer((host, port), make_handler())
    url = f"http://{host}:{server.server_port}"
    if open_browser:
        threading.Timer(0.2, webbrowser.open, args=(url,)).start()
    print(f"llmfit local web UI: {url}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
