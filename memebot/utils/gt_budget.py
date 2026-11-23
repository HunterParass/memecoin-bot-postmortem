"""One GeckoTerminal budget for the whole process, the shadow book's trades first (Nov 23; the owner's doctor: the
shadow client got 5,552 HTTP 429s against 2,092 answers in a day, and the 24 h graduation follow-ups,
strategy/followup.py, shared its client and its rate with the trades the certification needs).

GeckoTerminal's free API: "30 calls per minute" (its FAQ, apiguide.geckoterminal.com); CoinGecko's keyless page
(docs.coingecko.com/docs/keyless-public-api, read Nov 23 2026) now says "~5 calls/min (dynamic, varies by server
load)" for its onchain endpoints and to back off exponentially on a 429. So the rate here adapts: it starts at
START_PER_MIN, halves at each 429 (not under MIN_PER_MIN) and grows by one a minute after OK_TO_GROW answers in a row
(never over MAX_PER_MIN, two thirds of the documented 30). After a 429 nothing budgeted is sent until the back-off ends
(its Retry-After when it sends one, else BACKOFF_S doubling to MAX_BACKOFF_S): callers skip (GtBusy) instead of
sleeping in the request, so a lookup pass never waits minutes on one coin.

Who goes first (GT_PRIORITY, a context variable the caller sets): the shadow book's open trades the bot's look bought,
its other open trades, the settled trades' variants; then, only from what's left, the follow-ups. A follow-up never
waits and never takes the last tokens; while GeckoTerminal is backing off it waits for the next pass like everything
else. Counts only leave this module.
"""

from __future__ import annotations

import asyncio
import contextvars
import logging
import time
from collections import Counter
from typing import Callable

log = logging.getLogger(__name__)

START_PER_MIN = 8.0
MIN_PER_MIN = 2.0
MAX_PER_MIN = 20.0
OK_TO_GROW = 30
BACKOFF_S = 30.0
MAX_BACKOFF_S = 600.0
BURST = 2.0              # tokens kept at most
LOW_KEEPS = 1.0          # a low-priority request leaves this many tokens for the shadow book
MAX_WAIT_S = 20.0        # a shadow-book request waits this long at most for a token, else skips this pass

LOOK, SHADOW, VARIANTS, NORMAL, FOLLOWUP_BOOK, FOLLOWUP = 0, 1, 2, 3, 4, 5
LOW = FOLLOWUP_BOOK      # this and below never wait and leave the last tokens
NAMES = {LOOK: "shadow (look buys)", SHADOW: "shadow", VARIANTS: "shadow variants", NORMAL: "other",
         FOLLOWUP_BOOK: "follow-ups (the book's coins)", FOLLOWUP: "follow-ups"}

GT_PRIORITY: contextvars.ContextVar[int] = contextvars.ContextVar("gt_priority", default=NORMAL)


class GtBusy(RuntimeError):
    """Nothing was sent: GeckoTerminal is backing off after a 429 (`kind` "backoff": its refusal) or the budget has
    no room for this priority now (`kind` "budget": our own pacing). Never a failure of the coin."""

    def __init__(self, message: str, kind: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.status = None


class GtBudget:
    def __init__(self, clock: Callable[[], float] = time.monotonic, per_min: float = START_PER_MIN) -> None:
        self.clock = clock
        self.per_min = per_min
        self.tokens = 1.0
        self._at = clock()
        self.backoff_until = 0.0
        self._streak = 0          # 429s since the last answer
        self._ok = 0              # answers since the last 429 or rate change
        self.sent: Counter = Counter()      # priority -> requests sent (since the meter's last read)
        self.skipped: Counter = Counter()   # (priority, kind) -> requests not sent
        self.refusals = 0

    def _refill(self) -> float:
        now = self.clock()
        self.tokens = min(BURST, self.tokens + (now - self._at) * self.per_min / 60.0)
        self._at = now
        return now

    def backing_off_s(self) -> float:
        return max(0.0, self.backoff_until - self.clock())

    async def take(self, prio: int) -> None:
        """A token for one request of priority `prio`, or GtBusy."""
        now = self._refill()
        if now < self.backoff_until:
            self.skipped[(prio, "backoff")] += 1
            raise GtBusy(f"GeckoTerminal refusing (429): backing off {self.backoff_until - now:.0f} s", "backoff")
        if prio >= LOW:
            if self.tokens < 1.0 + LOW_KEEPS:
                self.skipped[(prio, "budget")] += 1
                raise GtBusy("GeckoTerminal budget: the shadow book's trades first", "budget")
        else:
            waited = 0.0
            while self.tokens < 1.0:
                need = (1.0 - self.tokens) * 60.0 / self.per_min
                if waited + need > MAX_WAIT_S:
                    self.skipped[(prio, "budget")] += 1
                    raise GtBusy(f"GeckoTerminal budget: {self.per_min:.0f} a minute in use", "budget")
                await asyncio.sleep(need)
                waited += need
                now = self._refill()
                if now < self.backoff_until:
                    self.skipped[(prio, "backoff")] += 1
                    raise GtBusy(f"GeckoTerminal refusing (429): backing off {self.backoff_until - now:.0f} s",
                                 "backoff")
        self.tokens -= 1.0
        self.sent[prio] += 1

    def note(self, prio: int = NORMAL) -> None:
        """A request sent by a client outside the budget (it still counts against the shared limit)."""
        self._refill()
        self.tokens -= 1.0
        self.sent[prio] += 1

    def refused(self, retry_after: float | None = None) -> None:
        """A 429: halve the rate, back off (its Retry-After if longer)."""
        try:
            now = self._refill()
            self._streak += 1
            self._ok = 0
            self.refusals += 1
            self.per_min = max(MIN_PER_MIN, self.per_min / 2)
            wait = min(MAX_BACKOFF_S, BACKOFF_S * 2 ** (self._streak - 1))
            if retry_after:
                wait = max(wait, min(float(retry_after), MAX_BACKOFF_S * 2))
            self.backoff_until = max(self.backoff_until, now + wait)
            self.tokens = min(self.tokens, 0.0)
        except Exception as exc:   # pacing must never raise into a request
            log.debug("gt budget: %s", exc)

    def answered(self) -> None:
        """An answer (any status but 429): the 429 streak ends; enough of them in a row, one more a minute."""
        self._streak = 0
        self._ok += 1
        if self._ok >= OK_TO_GROW and self.per_min < MAX_PER_MIN:
            self.per_min = min(MAX_PER_MIN, self.per_min + 1.0)
            self._ok = 0

    def take_counts(self) -> dict:
        """The counts since the last call (the usage meter's hourly row), and the rate now."""
        out = {"sent": {NAMES.get(p, str(p)): n for p, n in sorted(self.sent.items())},
               "skipped": {f"{NAMES.get(p, str(p))}: {k}": n for (p, k), n in sorted(self.skipped.items())},
               "refusals": self.refusals, "per_min": round(self.per_min, 1)}
        self.sent, self.skipped, self.refusals = Counter(), Counter(), 0
        return out


# one for the process, like utils.usage.METER
GT_BUDGET = GtBudget()
