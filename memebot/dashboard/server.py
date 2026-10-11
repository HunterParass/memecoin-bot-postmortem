"""`memebot dashboard`: a read-only page that shows our bot trading (Ideas #305; design: docs/DASHBOARD_DESIGN.md).

Its own process, apart from the bot: it opens the journal read-only and serves one page plus two JSON reads. It
answers GET only, holds no keys and has nothing that trades. It listens on this computer (127.0.0.1) unless told
otherwise (`--lan`, for a phone on the same Wi-Fi or a Tailscale address)."""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from . import data

log = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"
SUMMARY_TTL_S = 25.0
MANIFEST = {"name": "memebot", "short_name": "memebot", "start_url": "/", "display": "standalone",
            "background_color": "#1a1a19", "theme_color": "#0d0d0d"}
FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/index.html": ("index.html", "text/html; charset=utf-8"),
         "/app.css": ("app.css", "text/css; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
         "/icon.svg": ("icon.svg", "image/svg+xml")}
SECURITY_HEADERS = {
    # only our own files: a coin name that smuggled in markup still couldn't run a script
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; "
                               "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                               "form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def _clean(obj: Any) -> Any:
    """JSON-safe: NaN and infinities become null (JSON has no such numbers, and the page would fail to parse)."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj


class Dashboard:
    """The journal and the two reads, shared by the server's threads (one read at a time on one connection)."""

    def __init__(self, cfg, db_path: str | Path, demo: bool = False, clock: Callable[[], float] = time.time) -> None:
        self.cfg, self.demo, self.clock = cfg, demo, clock
        self.store = data.open_journal(db_path)
        self._lock = threading.Lock()
        self._summary: tuple[float, dict] | None = None
        self.files = {path: ((STATIC / name).read_bytes(), ctype) for path, (name, ctype) in FILES.items()}
        self.files["/manifest.json"] = (json.dumps(MANIFEST).encode(), "application/manifest+json")

    def live(self) -> dict:
        with self._lock:
            return data.live(self.store, self.cfg, self.clock(), self.demo)

    def summary(self) -> dict:
        now = self.clock()
        if self._summary is not None and now - self._summary[0] < SUMMARY_TTL_S:
            return self._summary[1]
        with self._lock:
            out = data.summary(self.store, self.cfg, now)
        self._summary = (now, out)
        return out

    def close(self) -> None:
        self.store.close()


def make_handler(dash: Dashboard) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "memebot-dashboard"
        sys_version = ""

        def _send(self, code: int, body: bytes, ctype: str, cache: bool = False) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=60" if cache else "no-store")
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self) -> None:   # noqa: N802 (the stdlib's name)
            path = self.path.split("?", 1)[0]
            if path in dash.files:
                body, ctype = dash.files[path]
                return self._send(200, body, ctype)
            if path in ("/api/live", "/api/summary"):
                try:
                    payload = dash.live() if path == "/api/live" else dash.summary()
                    body = json.dumps(_clean(payload), allow_nan=False, separators=(",", ":")).encode()
                except Exception as exc:   # the page shows its last data and says it can't reach us
                    log.exception("dashboard read failed")
                    body = json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode()
                    return self._send(500, body, "application/json")
                return self._send(200, body, "application/json")
            self._send(404, b"not found", "text/plain; charset=utf-8")

        def do_HEAD(self) -> None:   # noqa: N802
            self.do_GET()

        def _refuse(self) -> None:
            self.send_response(405)
            self.send_header("Allow", "GET, HEAD")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _refuse   # read-only: nothing to change

        def log_message(self, fmt: str, *args: Any) -> None:
            log.debug("dashboard %s - %s", self.address_string(), fmt % args)

    return Handler


def serve(dash: Dashboard, host: str = "127.0.0.1", port: int = 8787) -> ThreadingHTTPServer:
    """A server bound and ready; the caller runs serve_forever() (or uses it in a thread, as the tests do)."""
    server = ThreadingHTTPServer((host, port), make_handler(dash))
    server.daemon_threads = True
    return server
