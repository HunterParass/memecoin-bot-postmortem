"""The shadow book's results without pump.fun's web APIs (Oct 26, round 4; research/SHADOW_DATA_FALLBACK_OCT26.md).

ShadowBook.resolve_once needs two lookups a trade: when the coin graduated (swap-api's pool record) and its 1-minute
candles (swap-api's /candles). Every pump.fun web host answers cloud servers with Cloudflare's browser check, and the
home PC may be refused too; then shadow trades never close, and the scorecard, the certification and the readiness
gate stall. GeckoTerminal (free, no key, ~30 requests a minute) indexes both the bonding curve and the PumpSwap pool
of every pump.fun coin, with 1-minute candles in SOL, and its pool record says when the pool was created (the
graduation). GeckoShadowApi gives the book the same two lookups from it; ShadowDataFallback tries swap-api first and
uses GeckoTerminal only while swap-api fails. Cross-validated on the Sept 25-Oct 16 shadow trades (the research note).

The request budget: a trade's result can't change until its coin graduates or its hold runs out, so the fallback
answers a coin's lookups on a schedule (every 10 minutes in its first hour, then every 20, then hourly) and raises
NotDue in between; resolve_once skips the trade until then. Two or three requests a lookup, about 10 a trade: ~900 a
day at 70 triggers, against GeckoTerminal's ~43,000.

Not from here: 1-second prices (the hybrid's g+30 call, the entry rules' paths) and trade tapes. GeckoTerminal has no
seconds, and rebuilding them on-chain costs thousands of getTransaction calls a coin (the note's measurement), so a
trade scored here keeps its candle-scored hybrid, which the certification counts at the lower of the hybrid and the
fixed sale (certify.final_result). The 24 h graduation follow-up (strategy/followup.py) reads its candles through the
same fallback: five requests a graduation, for every graduation the stream reports.
"""

from __future__ import annotations

import logging
import time
from typing import Callable

from ..utils.http import ApiError
from .pool_price import bonding_curve_address, canonical_pool

log = logging.getLogger(__name__)

SOURCE_PUMPFUN, SOURCE_GECKO = "pumpfun", "gecko"
# how long after a coin's first lookup the next ones are spaced: (age under, spacing)
LOOKUP_EVERY = ((3600.0, 600.0), (4 * 3600.0, 1200.0), (float("inf"), 3600.0))
GRACE_S = 20.0           # a lookup's second request (the candles after the pool record) in the same pass is free
MAX_LOOKUPS = 40         # a coin GeckoTerminal never answers for is given up after this many (the trade stays open)
PRIMARY_AFTER_S = 120.0  # swap-api must have failed this long before the fallback answers (one timeout isn't a block)
PRIMARY_RETRY_S = 300.0  # ...and is asked again this often while the fallback answers
PRUNE_S = 2 * 86400.0
# Nov 9 (the merge of the chain rescue): the chain also answers for a coin GeckoTerminal has been asked about this many
# times (~7 h: 6 lookups the first hour, 10 to 4 h, then hourly) without returning one candle. That is past any
# trade's 6 h hold, so a trade still asking is one GeckoTerminal couldn't score; waiting for given_up (~29 h) would
# land after the certification has written the trade's day (~7 h after it ends) with the trade as a total loss
RESCUE_AFTER_LOOKUPS = 19


class NotDue(ApiError):
    """This coin's next GeckoTerminal lookup isn't due yet (resolve_once skips the trade this pass)."""


Candle = tuple[float, float, float, float, float]


def merge_candles(curve: list, pool: list, since_s: float | None = None) -> list[Candle]:
    """One (t, open, high, low, close) series out of the bonding curve's and the PumpSwap pool's minute candles (rows
    [t, open, high, low, close, ...] in any order), as swap-api's candles join the two venues. In the graduation minute
    the curve traded first: its open stands, the pool's close ends the minute, the high and low cover both. Candles
    before `since_s` are left out."""
    by_t: dict[float, list[float]] = {}
    for rows in (curve, pool):
        for r in rows:
            try:
                t, o, h, lo, c = (float(x) for x in r[:5])
            except (TypeError, ValueError, IndexError):
                continue
            if since_s is not None and t < since_s:
                continue
            x = by_t.get(t)
            if x is None:
                by_t[t] = [t, o, h, lo, c]
            else:
                x[2], x[3], x[4] = max(x[2], h), min(x[3], lo), c
    return [tuple(by_t[t]) for t in sorted(by_t)]   # type: ignore[misc]


class GeckoShadowApi:
    """ShadowBook's two lookups from GeckoTerminal: `graduated_at` (the canonical PumpSwap pool's creation time; None
    while the pool doesn't exist) and `candles` (the curve's and the pool's 1-minute candles, SOL a token, merged).
    `gt` is a data.geckoterminal.GeckoTerminal client with its own rate limit."""

    name = "gecko-shadow"
    source = SOURCE_GECKO

    def __init__(self, gt, clock: Callable[[], float] = time.time, scheduled: bool = True) -> None:
        self.gt, self.clock, self.scheduled = gt, clock, scheduled   # not scheduled: a one-off reader (research)
        self._grad: dict[str, float] = {}            # mint -> the pool's creation time, once found
        self._no_pool_at: dict[str, float] = {}      # mint -> when the pool was last found missing
        self._first: dict[str, float] = {}           # mint -> its first lookup (the schedule's clock)
        self._lookups: dict[str, int] = {}
        self._not_before: dict[str, float] = {}
        self._grace: dict[str, float] = {}
        self._candles: dict[str, tuple[float, float, list]] = {}   # mint -> (fetched at, before_s, candles)
        self.requests = 0
        self.given_up: set[str] = set()

    @staticmethod
    def spacing(age_s: float) -> float:
        return next(s for limit, s in LOOKUP_EVERY if age_s < limit)

    def due_in(self, mint: str, now: float) -> float:
        """Seconds until this coin's next lookup is allowed (0: now)."""
        if now < self._grace.get(mint, 0.0):
            return 0.0
        return max(0.0, self._not_before.get(mint, now) - now)

    def _admit(self, mint: str, now: float) -> None:
        if not self.scheduled or now < self._grace.get(mint, 0.0):
            return
        if mint in self.given_up:
            raise NotDue(f"{self.name}: {mint[:8]} given up after {MAX_LOOKUPS} lookups")
        wait = self._not_before.get(mint, now) - now
        if wait > 0:
            raise NotDue(f"{self.name}: {mint[:8]} due in {wait:.0f}s")
        n = self._lookups.get(mint, 0) + 1
        if n > MAX_LOOKUPS:
            self.given_up.add(mint)
            log.warning("shadow book: GeckoTerminal never answered for %s in %d lookups: given up", mint, MAX_LOOKUPS)
            raise NotDue(f"{self.name}: {mint[:8]} given up")
        first = self._first.setdefault(mint, now)
        self._lookups[mint] = n
        self._not_before[mint] = now + self.spacing(now - first)
        self._grace[mint] = now + GRACE_S
        if len(self._first) > 2000:
            self._prune(now)

    def _prune(self, now: float) -> None:
        old = [m for m, t in self._first.items() if now - t > PRUNE_S]
        for m in old:
            for d in (self._first, self._lookups, self._not_before, self._grace, self._candles, self._no_pool_at,
                      self._grad):
                d.pop(m, None)
            self.given_up.discard(m)

    async def _pool_record(self, mint: str, now: float) -> float | None:
        if mint in self._grad:
            return self._grad[mint]
        if now - self._no_pool_at.get(mint, -1e18) <= GRACE_S:
            return None
        self.requests += 1
        pool = await self.gt.pool(canonical_pool(mint))   # None: no such pool yet (the coin hasn't graduated)
        g = pool.created_at if pool is not None else None
        if g is None:
            self._no_pool_at[mint] = now
            return None
        self._grad[mint] = g
        return g

    async def graduated_at(self, mint: str) -> float | None:
        now = self.clock()
        self._admit(mint, now)
        g = await self._pool_record(mint, now)
        self._grace[mint] = self.clock() + GRACE_S   # the caller's next request for this coin (its candles) is free
        return g

    async def candles(self, mint: str, created_ms: int, before_s: float, currency: str = "SOL",
                      limit: int = 1000) -> list[tuple[float, float, float, float, float]]:
        now = self.clock()
        self._admit(mint, now)
        hit = self._candles.get(mint)
        if hit is not None and now - hit[0] <= GRACE_S and hit[1] >= before_s:
            return hit[2]
        g = await self._pool_record(mint, now)
        before = int(before_s) + 1   # GeckoTerminal answers the newest `limit` candles that start before this
        self.requests += 1
        curve = await self.gt.ohlcv(bonding_curve_address(mint), "minute", 1, before=before, limit=limit,
                                    currency="token")
        pool: list = []
        if g is not None:
            self.requests += 1
            pool = await self.gt.ohlcv(canonical_pool(mint), "minute", 1, before=before, limit=limit, currency="token")
        out = merge_candles(curve, pool, since_s=created_ms / 1000 - 60)
        now = self.clock()   # the answers took a while: the grace runs from here (a second window follows at once)
        self._candles[mint] = (now, before_s, out)
        self._grace[mint] = now + GRACE_S
        return out


class ShadowDataFallback:
    """pump.fun's swap-api first; GeckoTerminal (`secondary`, a GeckoShadowApi) once swap-api has failed for
    `after_s`, asked again every `retry_s`. `mode` "pumpfun": the primary only; "gecko": the secondary only. A coin
    GeckoTerminal has given up on goes to `tertiary` (data/chain_candles.ChainCandles: the coin's own on-chain trades;
    Nov 9, the owner's yes) when one is given. The source of each coin's last answer is kept (`candle_src`,
    `grad_src`, `last_source`) so the book can stamp its trades. Everything else (trades, tapes, 1-second candles)
    goes to the primary unchanged."""

    name = "shadow-data"

    def __init__(self, primary, secondary, mode: str = "fallback", after_s: float = PRIMARY_AFTER_S,
                 retry_s: float = PRIMARY_RETRY_S, clock: Callable[[], float] = time.time, tertiary=None) -> None:
        self.primary, self.secondary, self.mode, self.tertiary = primary, secondary, mode, tertiary
        self.after_s, self.retry_s, self.clock = after_s, retry_s, clock
        self.chain_answers = 0
        self.down_since: float | None = None
        self.retry_at = 0.0
        self.on_fallback = False
        self.last_source = SOURCE_PUMPFUN
        self.candle_src: dict[str, str] = {}
        self.grad_src: dict[str, str] = {}
        self.fallback_answers = 0

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self.primary, name)

    def source(self, mint: str) -> str:
        return self.candle_src.get(mint) or self.grad_src.get(mint) or SOURCE_PUMPFUN

    async def graduated_at(self, mint: str) -> float | None:
        return await self._call("graduated_at", mint)

    async def candles(self, mint: str, created_ms: int, before_s: float, **kw):
        return await self._call("candles", mint, created_ms, before_s, **kw)

    def _stamp(self, name: str, mint: str, src: str) -> None:
        self.last_source = src
        (self.grad_src if name == "graduated_at" else self.candle_src)[mint] = src

    def _rescue(self, mint: str) -> bool:
        """Whether the chain answers for this coin: GeckoTerminal gave up on it, or has been asked about it
        RESCUE_AFTER_LOOKUPS times without returning a single candle."""
        if self.tertiary is None:
            return False
        sec = self.secondary
        if mint in getattr(sec, "given_up", ()):
            return True
        hit = getattr(sec, "_candles", {}).get(mint)
        return getattr(sec, "_lookups", {}).get(mint, 0) >= RESCUE_AFTER_LOOKUPS and not (hit and hit[2])

    async def _chain(self, name: str, mint: str, *args, **kw):
        # GeckoTerminal can't score this coin: its own on-chain trades do, on the chain's schedule (NotDue passes)
        out = await getattr(self.tertiary, name)(mint, *args, **kw)
        self._stamp(name, mint, self.tertiary.source)
        self.chain_answers += 1
        return out

    async def _secondary(self, name: str, mint: str, *args, **kw):
        if self._rescue(mint):
            return await self._chain(name, mint, *args, **kw)
        try:
            out = await getattr(self.secondary, name)(mint, *args, **kw)   # NotDue passes through to the caller
        except NotDue:
            if not self._rescue(mint):
                raise
            return await self._chain(name, mint, *args, **kw)
        self._stamp(name, mint, self.secondary.source)
        self.fallback_answers += 1
        return out

    async def _call(self, name: str, mint: str, *args, **kw):
        now = self.clock()
        if self.mode == "gecko" or (self.on_fallback and now < self.retry_at):
            return await self._secondary(name, mint, *args, **kw)
        try:
            out = await getattr(self.primary, name)(mint, *args, **kw)
        except Exception as exc:
            self.down_since = now if self.down_since is None else self.down_since
            if self.mode != "fallback" or now - self.down_since < self.after_s:
                raise
            if not self.on_fallback:
                log.warning("shadow book: pump.fun's swap-api has failed for %.0f s (%s): results from GeckoTerminal's "
                            "candles until it answers again", now - self.down_since, exc)
            self.on_fallback, self.retry_at = True, now + self.retry_s
            return await self._secondary(name, mint, *args, **kw)
        if self.on_fallback:
            log.warning("shadow book: pump.fun's swap-api answers again: back to its candles")
        self.on_fallback, self.down_since = False, None
        self._stamp(name, mint, SOURCE_PUMPFUN)
        return out
