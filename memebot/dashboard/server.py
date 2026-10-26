"""`memebot dashboard`: a read-only page that shows our bot trading (Ideas #305; design: docs/DASHBOARD_DESIGN.md).

Its own process, apart from the bot: it opens the journal read-only and serves one page plus two JSON reads. It
answers GET only, holds no wallet or API key, and has nothing that trades. It listens on this computer (127.0.0.1)
unless told otherwise (`--lan`, for a phone on the same Wi-Fi or a Tailscale address); then every request needs the
random key of the link it prints (the Oct 26 security review, finding 10)."""

from __future__ import annotations

import hmac
import ipaddress
import json
import logging
import math
import re
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from . import data

log = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"
SUMMARY_TTL_S = 25.0
INSIGHTS_TTL_S = 60.0
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")   # a position id (uuid hex): anything else is refused before the query
COOKIE, COOKIE_MAX_AGE_S = "memebot_key", 30 * 86400   # a phone's home-screen icon opens "/" with no key in it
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

    def __init__(self, cfg, db_path: str | Path, demo: bool = False, clock: Callable[[], float] = time.time,
                 token: str | None = None) -> None:
        self.cfg, self.demo, self.clock = cfg, demo, clock
        self.token = token   # set when it listens beyond this computer: every request needs it (same_key)
        self.store = data.open_journal(db_path)
        self._lock = threading.Lock()
        self._summary: tuple[float, dict] | None = None
        self._insights: tuple[float, dict] | None = None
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

    def insights(self) -> dict:
        now = self.clock()
        if self._insights is not None and now - self._insights[0] < INSIGHTS_TTL_S:
            return self._insights[1]
        with self._lock:
            out = data.insights(self.store, self.cfg, now)
        self._insights = (now, out)
        return out

    def trades(self, limit: int) -> list:
        with self._lock:
            return data.trades(self.store, limit)

    def trade(self, pos_id: str) -> dict | None:
        with self._lock:
            return data.trade(self.store, self.cfg, pos_id, self.clock())

    def config(self) -> dict:
        from ..utils.version import code_version

        with self._lock:
            eq = data.latest_equity(self.store)
        return {"settings": data.bot_settings(self.cfg, eq), "version": code_version(), "journal": str(self.store.path),
                "demo": self.demo}

    def close(self) -> None:
        self.store.close()


def host_allowed(host_header: str | None) -> bool:
    """An IP address, localhost, a one-word computer name, a .local name or a Tailscale name (*.ts.net): a web page
    on an attacker's domain re-pointed at 127.0.0.1 (DNS rebinding) arrives with its own name in the Host header and
    is refused. None of the allowed names can be registered by someone else on the public internet."""
    host = (host_header or "").strip().lower()
    host = host[1:host.index("]")] if host.startswith("[") and "]" in host else host.rsplit(":", 1)[0]
    host = host.rstrip(".")
    if host == "localhost" or (host and "." not in host) or host.endswith((".ts.net", ".local")):
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def needs_key(host: str) -> bool:
    """Whether a dashboard listening on `host` can be reached from another device, so needs its key (the Oct 26
    security review, finding 10: with --lan anyone on the Wi-Fi saw the positions, equity and settings)."""
    if host.strip().lower() == "localhost":
        return False
    try:
        return not ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return True


def new_key() -> str:
    return secrets.token_urlsafe(16)   # 128 bits


def same_key(given: str | None, token: str) -> bool:
    """Compared in constant time: the answer's timing says nothing about how much of a guess was right."""
    return bool(given) and hmac.compare_digest(given.encode(), token.encode())


def cookie_key(header: str | None) -> str:
    """The key the link left in the browser's cookie ("" when none)."""
    try:
        jar = SimpleCookie(header or "")
    except CookieError:
        return ""
    return jar[COOKIE].value if COOKIE in jar else ""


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
            from urllib.parse import parse_qs, urlsplit

            if not host_allowed(self.headers.get("Host")):
                return self._send(421, b"open the dashboard by its address", "text/plain; charset=utf-8")
            parts = urlsplit(self.path)
            path, query = parts.path, parse_qs(parts.query)
            if dash.token:
                if same_key((query.get("key") or [""])[0], dash.token):
                    return self._let_in(path)
                if not same_key(cookie_key(self.headers.get("Cookie")), dash.token):
                    return self._send(401, b"open the dashboard with the link it printed when it started (it holds "
                                           b"its key)", "text/plain; charset=utf-8")
            if path in dash.files:
                body, ctype = dash.files[path]
                return self._send(200, body, ctype)
            if path == "/api/trade":
                pos_id = (query.get("id") or [""])[0]
                if not ID_RE.match(pos_id):
                    return self._send(400, b'{"error":"bad id"}', "application/json")
            if path in ("/api/live", "/api/summary", "/api/insights", "/api/trades", "/api/trade", "/api/config"):
                try:
                    if path == "/api/live":
                        payload = dash.live()
                    elif path == "/api/summary":
                        payload = dash.summary()
                    elif path == "/api/insights":
                        payload = dash.insights()
                    elif path == "/api/config":
                        payload = dash.config()
                    elif path == "/api/trades":
                        try:
                            limit = int((query.get("limit") or ["300"])[0])
                        except ValueError:
                            limit = 300
                        payload = {"trades": dash.trades(limit)}
                    else:
                        payload = dash.trade(pos_id)
                        if payload is None:
                            return self._send(404, b'{"error":"no such trade"}', "application/json")
                    body = json.dumps(_clean(payload), allow_nan=False, separators=(",", ":")).encode()
                except Exception as exc:   # the page shows its last data and says it can't reach us
                    log.exception("dashboard read failed")
                    body = json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode()
                    return self._send(500, body, "application/json")
                return self._send(200, body, "application/json")
            self._send(404, b"not found", "text/plain; charset=utf-8")

        def _let_in(self, path: str) -> None:
            """The key in the link once, then a cookie: back to the same page without it, so the address bar, the
            history and a bookmark don't keep the key. Lax, so a link opened from another app works."""
            self.send_response(303)
            self.send_header("Location", path if path in dash.files else "/")   # never elsewhere (//other.site)
            self.send_header("Set-Cookie", f"{COOKIE}={dash.token}; Path=/; Max-Age={COOKIE_MAX_AGE_S}; HttpOnly; "
                                           "SameSite=Lax")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            self.end_headers()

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
