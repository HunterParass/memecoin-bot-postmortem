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

    def ok(self) -> None:
        self.last_ok = self.clock()
        self.first_fail = None
        self.consecutive_failures = 0

    def fail(self, error: str = "") -> None:
        self.last_error = error or self.last_error
        now = self.clock()
        if self.first_fail is None:
            self.first_fail = now
        self.consecutive_failures += 1

    @property
    def filtered(self) -> bool:
        """The failures look like a web filter (TLS handshake cut off), not a dead connection."""
        return "handshake" in self.last_error.lower()

    def offline_since(self) -> float | None:
        if self.consecutive_failures < self.min_failures or self.first_fail is None:
            return None
        return self.first_fail

    def is_offline(self, now: float | None = None) -> bool:
        since = self.offline_since()
        if since is None:
            return False
        now = self.clock() if now is None else now
        return now - since >= self.offline_after_s


# Shared by every API client in the process (see utils.http).
NET = NetHealth()
