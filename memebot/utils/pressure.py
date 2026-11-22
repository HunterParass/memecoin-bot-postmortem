"""Background readers yield to trading on a shared RPC key (Nov 22; the owner's doctor: peak 14 requests a second on
a Helius free key that allows 10, helius.dev/docs/billing/rate-limits, read Nov 22 2026: 10 a second for RPC on the
free plan, getProgramAccounts 5, no per-method cap listed for getTransactionsForAddress; over the limit is HTTP 429).

Every SolanaRpc on the bot's RPC node is a client of its own with its own rate, so the clients' rates add up past
the plan's limit and the node refuses whichever request comes in over it, the scanner's and the exits' included.
A client marked `background` (utils.http.HttpApi; the recorders that read history by block time, so a delayed answer
is the same answer: the shadow book's chain rescue, the decision paths, the chain tape, paper test SD300's tape, the
crowd watch, the buyback watch) passes `gate` before each request:
- after any HTTP 429 from a host (any client's, the scanner's included), background requests to it wait out a
  back-off that doubles with each 429 in the last minute (BACKOFF_S up to MAX_BACKOFF_S);
- on the billed RPC node they share one bucket of BG_RPS requests a second, whatever their own rates;
- and they wait for the next second while this second already holds YIELD_AT requests to it (utils.usage's count).
Foreground clients (prices, exits, the scanner and its feed, holders at a trigger, the insider watch, paper test
L99) never wait here: they only report their 429s. Counting and sleeping only: nothing here sends a request or
raises into a caller.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from typing import Callable

from .ratelimit import RateLimiter

log = logging.getLogger(__name__)

BACKOFF_S = 5.0          # a background pause after one 429...
MAX_BACKOFF_S = 120.0    # ...doubling with each 429 in the last HIT_WINDOW_S, up to this
HIT_WINDOW_S = 60.0
BG_RPS = 3.0             # background requests a second to the billed node, all of them together
YIELD_AT = 7             # a second that already holds this many requests to the billed node: background waits
MAX_WAIT_S = 600.0       # one request never waits longer than this here (then it goes, at the shared rate)


class RpcPressure:
    """Per host: the recent 429s and the background pause they set; the billed node's shared background bucket."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, bg_rps: float = BG_RPS) -> None:
        self.clock = clock
        self.bg_rps = bg_rps
        self._hits: dict[str, deque] = {}
        self._until: dict[str, float] = {}
        self._bucket: RateLimiter | None = None
        self.billed_host: str | None = None    # set with the meter (utils.usage.METER.configure)
        self.second_count: Callable[[], int] = lambda: 0
        self.hits = 0          # 429s seen, every host (diagnostics)
        self.waits = 0         # background requests that waited out a pause
        self.waited_s = 0.0

    def hit(self, host: str) -> None:
        """A 429 from `host`: background requests to it pause, longer with each one in the last minute."""
        try:
            now = self.clock()
            q = self._hits.setdefault(host, deque())
            q.append(now)
            while q and q[0] < now - HIT_WINDOW_S:
                q.popleft()
            pause = min(MAX_BACKOFF_S, BACKOFF_S * 2 ** (len(q) - 1))
            self._until[host] = max(self._until.get(host, 0.0), now + pause)
            self.hits += 1
        except Exception as exc:   # counting must never stand in a request's way
            log.debug("rpc pressure: %s", exc)

    def paused_s(self, host: str) -> float:
        """Seconds the background pause on `host` has left (0: none)."""
        return max(0.0, self._until.get(host, 0.0) - self.clock())

    def bucket(self) -> RateLimiter:
        if self._bucket is None:
            self._bucket = RateLimiter(self.bg_rps)
        return self._bucket

    async def gate(self, host: str) -> None:
        """A background request to `host` waits here: out a 429 pause, then (the billed node) for the shared bucket
        and a second with room in it."""
        start = self.clock()
        waited = False
        while True:
            left = self.paused_s(host)
            if left <= 0 or self.clock() - start >= MAX_WAIT_S:
                break
            waited = True
            await asyncio.sleep(min(left, 5.0))
        if host and host == self.billed_host:
            await self.bucket().acquire()
            for _ in range(5):   # a busy second: the rest of it is the foreground's
                try:
                    busy = self.second_count() >= YIELD_AT
                except Exception:
                    busy = False
                if not busy:
                    break
                waited = True
                await asyncio.sleep(1.0 - time.time() % 1.0 + 0.01)
        if waited:
            self.waits += 1
            self.waited_s += self.clock() - start


# Shared by every API client in the process, like utils.usage.METER and utils.net.NET.
PRESSURE = RpcPressure()
