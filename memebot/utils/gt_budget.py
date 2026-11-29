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

Nov 29 (the owner's doctor: look-buy lookups refused for budget 278 times in a day while 453 variant lookups and 361
follow-ups were sent): the order was only "the shadow book before the follow-ups". The book's classes waited side by
side, each for at most 20 s, so at 3 a minute (a token every 20 s) a look buy that came just after another class's
request was refused, and a variant or an "other" request that came a moment later was sent. Now the order is strict:
a token goes to the best class waiting (first come within a class); a class waiting, or refused for budget in the last
WINDOW_S, holds every class below it (they are refused without being sent, so their requests can't take its tokens);
and a request at the head of the queue waits up to MAX_WAIT_S, longer than one token takes at the slowest rate, so it
is refused only when its own class asks for more than the whole rate. The rate, the burst and the 429 back-off are as
they were.
"""

from __future__ import annotations

import asyncio
import bisect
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
# a request that waits (the shadow book's, the variants', "other") waits this long at most for a token, else skips this
# pass. Nov 29: 20 s was exactly one token at 3 a minute (and less than one at MIN_PER_MIN), so the head of the queue was
# refused on a rounding; now one and a half tokens at MIN_PER_MIN (a request that can't get one in time is refused at
# once, as before, so the pass never waits for nothing)
MAX_WAIT_S = 1.5 * 60.0 / MIN_PER_MIN
WINDOW_S = 60.0          # Nov 29: a class refused for budget holds every class below it this long
POLL_S = 0.5             # a request queued behind a better one looks again this often
EPS = 1e-6               # a token refilled to within this of whole is whole (a sleep can end a hair early)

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
        # Nov 29: the requests waiting for a token, best first ((priority, arrival)); each class's last budget refusal
        self._queue: list[tuple[int, int]] = []
        self._seq = 0
        self._refused_at: dict[int, float] = {}
        self.sleep = asyncio.sleep   # a test's fake clock replaces it

    def _refill(self) -> float:
        now = self.clock()
        self.tokens = min(BURST, self.tokens + (now - self._at) * self.per_min / 60.0)
        self._at = now
        return now

    def backing_off_s(self) -> float:
        return max(0.0, self.backoff_until - self.clock())

    def held_by(self, prio: int, now: float | None = None) -> int | None:
        """Nov 29: the better class holding `prio` back now (one of its requests waiting for a token, or one refused for
        budget in the last WINDOW_S), or None."""
        now = self.clock() if now is None else now
        held = [p for p, _ in self._queue if p < prio]
        held += [p for p, at in self._refused_at.items() if p < prio and now - at < WINDOW_S]
        return min(held) if held else None

    def _refuse(self, prio: int, now: float, message: str) -> None:
        self.skipped[(prio, "budget")] += 1
        self._refused_at[prio] = now   # its unmet demand holds the classes below it (held_by)
        raise GtBusy(message, "budget")

    def _backoff(self, prio: int, now: float) -> None:
        self.skipped[(prio, "backoff")] += 1
        raise GtBusy(f"GeckoTerminal refusing (429): backing off {self.backoff_until - now:.0f} s", "backoff")

    def _spend(self, prio: int) -> None:
        self.tokens -= 1.0
        self.sent[prio] += 1

    async def take(self, prio: int) -> None:
        """A token for one request of priority `prio`, or GtBusy."""
        now = self._refill()
        if now < self.backoff_until:
            self._backoff(prio, now)
        above = self.held_by(prio, now)
        if above is not None:
            self._refuse(prio, now, f"GeckoTerminal budget: {NAMES.get(above, above)} first")
        if prio >= LOW:
            if self.tokens < 1.0 + LOW_KEEPS - EPS:
                self._refuse(prio, now, "GeckoTerminal budget: the shadow book's trades first")
            self._spend(prio)
            return
        if self.tokens >= 1.0 - EPS and not any(p <= prio for p, _ in self._queue):
            self._spend(prio)
            return
        self._seq += 1
        me = (prio, self._seq)
        bisect.insort(self._queue, me)
        deadline = now + MAX_WAIT_S
        try:
            while True:
                head = self._queue[0] == me
                if head and self.tokens >= 1.0 - EPS:
                    self._spend(prio)
                    return
                need = (1.0 - self.tokens) * 60.0 / self.per_min
                if now >= deadline or (head and now + need > deadline + EPS):
                    # its token can't come in time: refused now, not after a wait for nothing
                    self._refuse(prio, now, f"GeckoTerminal budget: {self.per_min:.0f} a minute in use")
                await self.sleep(min(need if head else POLL_S, max(0.0, deadline - now)))
                now = self._refill()
                if now < self.backoff_until:
                    self._backoff(prio, now)
        finally:
            self._queue.remove(me)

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
