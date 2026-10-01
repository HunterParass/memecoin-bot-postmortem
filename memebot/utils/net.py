"""Internet connectivity tracking, fed by the results of the bot's own API calls.

No extra requests are made: every HTTP call the bot already does reports
whether it reached a server. When nothing has gotten through for a while the
bot is considered offline, stops opening trades, and resumes by itself once
calls succeed again.
"""

from __future__ import annotations

import time
from typing import Callable


class NetHealth:
    def __init__(self, offline_after_s: float = 45.0, min_failures: int = 3,
                 clock: Callable[[], float] = time.time) -> None:
        self.offline_after_s = offline_after_s
        self.min_failures = min_failures
        self.clock = clock
        self.last_ok: float | None = None
        self.first_fail: float | None = None  # first failure since the last success
        self.consecutive_failures = 0
        self.last_error: str = ""
        # host -> (first TLS-handshake failure since its last answer, how many): a web filter blocks some
        # sites and lets others through, so one site answering doesn't mean the others work (a VPN that
        # dropped when the laptop slept)
        self.blocked: dict[str, tuple[float, int]] = {}

    def ok(self, host: str = "") -> None:
        self.last_ok = self.clock()
        self.first_fail = None
        self.consecutive_failures = 0
        self.blocked.pop(host, None)

    def fail(self, error: str = "", host: str = "") -> None:
        self.last_error = error or self.last_error
        now = self.clock()
        if self.first_fail is None:
            self.first_fail = now
        self.consecutive_failures += 1
        if host and "handshake" in error.lower():
            first, n = self.blocked.get(host, (now, 0))
            self.blocked[host] = (first, n + 1)

    def blocked_hosts(self) -> list[str]:
        """Sites a web filter blocked twice or more in a row (one failure can be a glitch)."""
        return sorted(h for h, (_, n) in self.blocked.items() if n >= 2)

    @property
    def filtered(self) -> bool:
        """The failures look like a web filter (TLS handshake cut off), not a dead connection."""
        return bool(self.blocked_hosts()) or (self.consecutive_failures > 0 and "handshake" in self.last_error.lower())

    def offline_since(self) -> float | None:
        since = None
        if self.consecutive_failures >= self.min_failures and self.first_fail is not None:
            since = self.first_fail
        for h in self.blocked_hosts():
            since = self.blocked[h][0] if since is None else min(since, self.blocked[h][0])
        return since

    def is_offline(self, now: float | None = None) -> bool:
        since = self.offline_since()
        if since is None:
            return False
        now = self.clock() if now is None else now
        return now - since >= self.offline_after_s


# Shared by every API client in the process (see utils.http).
NET = NetHealth()


async def probe(host: str, timeout_s: float = 10.0) -> str | None:
    """One request to a site's front page: None if it answered at all (any status), else the error."""
    import httpx

    try:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            await client.get(f"https://{host}/")
        return None
    except (httpx.TransportError, httpx.TimeoutException) as exc:
        return str(exc) or type(exc).__name__
