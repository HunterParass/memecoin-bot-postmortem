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

from ..utils.gt_budget import MAX_WAIT_S, GtBusy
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
# land after the certification has written the trade's day (~7 h after it ends) with the trade as a total loss.
# Nov 22 (the owner's yes): also when GeckoTerminal does return candles but the book's replay says they can't close
# the trade (nothing after its entry, no pool minute for a coin it knows graduated: ShadowBook.cant_close), and the
# counts are kept in the journal (LOOKUPS_KEY), so a restart no longer starts a coin's 19 over
RESCUE_AFTER_LOOKUPS = 19
LOOKUPS_KEY = "shadow_lookups"
SAVE_EVERY_S = 300.0
FIRST_AFTER_S = 90.0     # the book's first lookup of a trade: 90 s after its trigger (resolve_once)


def lookup_ages(n: int) -> list[float]:
    """The schedule's first `n` lookups, in seconds after the first (LOOKUP_EVERY)."""
    out, t = [], 0.0
    while len(out) < n:
        out.append(t)
        t += next(s for limit, s in LOOKUP_EVERY if t < limit)
    return out


# Nov 23 (the owner's doctor: swap-api answers 410, GeckoTerminal refuses most requests, the rescue never fired): the
# chain answers for an open trade this long after its trigger (when the 19th GeckoTerminal lookup would have been,
# ~7 h) whatever the source, when its candles can't close it or its lookups keep failing: none has worked for
# FAIL_RESCUE_S (or none ever)
RESCUE_AFTER_S = FIRST_AFTER_S + lookup_ages(RESCUE_AFTER_LOOKUPS)[-1]
FAIL_RESCUE_S = 2 * 3600.0
# Nov 29 (the owner's doctor: 74 look buys unscored past 7 h, none of them in the rescue's queue): a lookup our own
# GeckoTerminal budget didn't send never counted as a failure, so a trade whose last lookup that worked was hours ago and
# whose lookups since were all refused by the budget never started the 2 h clock; and the 19-lookup rule never came, as
# a budget skip gives its lookup back. Now a budget skip starts the clock too (ShadowBook._lookup_failed), and the bot's
# look buys still open RESCUE_AFTER_S after their trigger are queued for the chain at once, whatever their lookups did
# (ShadowBook.resolve_once tells the fallback each pass: `overdue`): the certification counts them as lost until scored
OVERDUE_WHY = "the bot's look buy open past 7 h"
BUDGET_SKIP = "GeckoTerminal's budget (not sent)"
GONE_RETRY_S = 3600.0    # swap-api answered 410 Gone: asked again this often (to see it come back)
MIX_S = 60.0             # a lookup's graduation and its candles come from the same source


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
        # Nov 22: shared by the book's two fallbacks and kept in the journal with the counts (ShadowDataFallback):
        self.answered: set[str] = set()               # mints GeckoTerminal has returned at least one candle for
        self.stuck: dict[str, tuple] = {}    # mint -> (why, trigger, source, kind: "cant_close" or "failing")
        self.ok_at: dict[str, float] = {}    # Nov 23: mint -> its last lookup that worked (any source)
        self._saved_at = -1e18
        self._undo: dict[str, tuple] = {}
        self._pruned_at = -1e18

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
        # Nov 23: kept so a lookup GeckoTerminal's budget didn't let out (GtBusy: nothing sent) is given back
        self._undo[mint] = (self._lookups.get(mint), self._not_before.get(mint), mint in self._first, now)
        first = self._first.setdefault(mint, now)
        self._lookups[mint] = n
        self._not_before[mint] = now + self.spacing(now - first)
        self._grace[mint] = now + GRACE_S
        if len(self._first) > 2000 and now - self._pruned_at >= 60.0:   # Nov 23: once a minute, not every lookup
            self._pruned_at = now
            self._prune(now)

    def _give_back(self, mint: str) -> None:
        """The lookup admitted last (within its grace) sent nothing: the budget skipped it. Its count, its place in
        the schedule and its grace are given back, so a skip never spends one of the 40 or moves the next one an
        hour on."""
        undo = self._undo.pop(mint, None)
        # Nov 29: a lookup's three requests may each wait MAX_WAIT_S for GeckoTerminal's budget (was 20 s)
        if undo is None or self.clock() - undo[3] > GRACE_S + 60.0 + 3 * MAX_WAIT_S:
            return
        n, nb, had_first, _ = undo
        for d, v in ((self._lookups, n), (self._not_before, nb)):
            if v is None:
                d.pop(mint, None)
            else:
                d[mint] = v
        if not had_first:
            self._first.pop(mint, None)
        self._grace.pop(mint, None)

    def _prune(self, now: float) -> None:
        for m in [m for m, rec in self.stuck.items() if now - rec[1] > 30 * 86400.0]:
            del self.stuck[m]   # past the book's 30 days: its trade is gone
            self.ok_at.pop(m, None)
        # a trade still open and stuck keeps its counts (the rescue reads them), however old
        old = [m for m, t in self._first.items() if now - t > PRUNE_S and m not in self.stuck]
        for m in old:
            for d in (self._first, self._lookups, self._not_before, self._grace, self._candles, self._no_pool_at,
                      self._grad):
                d.pop(m, None)
            self.given_up.discard(m)
            self.answered.discard(m)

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
        try:
            g = await self._pool_record(mint, now)
        except GtBusy:
            self._give_back(mint)
            raise
        self._grace[mint] = self.clock() + GRACE_S   # the caller's next request for this coin (its candles) is free
        return g

    async def candles(self, mint: str, created_ms: int, before_s: float, currency: str = "SOL",
                      limit: int = 1000) -> list[tuple[float, float, float, float, float]]:
        now = self.clock()
        self._admit(mint, now)
        hit = self._candles.get(mint)
        if hit is not None and now - hit[0] <= GRACE_S and hit[1] >= before_s:
            return hit[2]
        try:
            g = await self._pool_record(mint, now)
            before = int(before_s) + 1   # GeckoTerminal answers the newest `limit` candles that start before this
            self.requests += 1
            curve = await self.gt.ohlcv(bonding_curve_address(mint), "minute", 1, before=before, limit=limit,
                                        currency="token")
            pool: list = []
            if g is not None:
                self.requests += 1
                pool = await self.gt.ohlcv(canonical_pool(mint), "minute", 1, before=before, limit=limit,
                                           currency="token")
        except GtBusy:
            self._give_back(mint)
            raise
        out = merge_candles(curve, pool, since_s=created_ms / 1000 - 60)
        now = self.clock()   # the answers took a while: the grace runs from here (a second window follows at once)
        self._candles[mint] = (now, before_s, out)
        self._grace[mint] = now + GRACE_S
        if out:
            self.answered.add(mint)
        return out

    # --- the counts in the journal (Nov 22) ---------------------------------------------------------------------

    def snapshot(self, mints) -> dict:
        """These coins' schedule as kept in the journal: mint -> [lookups, first, next due, given up, answered, why
        stuck, trigger, the stuck candles' source, its kind, the last lookup that worked]."""
        out = {}
        for m in mints:
            if m not in self._lookups and m not in self.stuck and m not in self.ok_at:
                continue
            why, trig, src, kind = self.stuck.get(m, (None, None, None, None))
            out[m] = [self._lookups.get(m, 0), self._first.get(m), self._not_before.get(m), int(m in self.given_up),
                      int(m in self.answered), why, trig, src, kind, self.ok_at.get(m)]
        return out

    def restore(self, saved: dict) -> int:
        """The journal's counts back (a restart). Returns how many coins."""
        n = 0
        for m, row in (saved or {}).items():
            try:
                lookups, first, nxt, gave_up, answered, why, trig, src = row[:8]
                kind, ok = (row[8], row[9]) if len(row) >= 10 else ("cant_close", None)   # Nov 22's rows: verdicts
                if lookups:
                    self._lookups[m] = max(int(lookups), self._lookups.get(m, 0))
                if first is not None:
                    self._first.setdefault(m, float(first))
                if nxt is not None:
                    self._not_before[m] = max(float(nxt), self._not_before.get(m, 0.0))
                if why:
                    self.stuck[m] = (str(why), float(trig or 0.0), str(src or ""), str(kind or "cant_close"))
                if ok is not None:
                    self.ok_at[m] = float(ok)
            except (TypeError, ValueError):
                continue
            if gave_up:
                self.given_up.add(m)
            if answered:
                self.answered.add(m)
            n += 1
        return n

    def seed(self, mint: str, trigger_ts: float, now: float) -> bool:
        """A trade the journal kept no counts for (open before Nov 22's update): its lookups as the schedule would
        have made them since its trigger, one short of the rescue (GeckoTerminal is asked once more first), the next
        one due now. Returns whether it was seeded."""
        if mint in self._lookups:
            return False
        first = trigger_ts + FIRST_AFTER_S
        n = sum(1 for a in lookup_ages(MAX_LOOKUPS) if first + a <= now)
        if n <= 0:
            return False
        self._first[mint] = first
        self._lookups[mint] = min(n, RESCUE_AFTER_LOOKUPS - 1)
        return True


class ShadowDataFallback:
    """pump.fun's swap-api first; GeckoTerminal (`secondary`, a GeckoShadowApi) once swap-api has failed for
    `after_s`, asked again every `retry_s`. `mode` "pumpfun": the primary only; "gecko": the secondary only. A coin
    GeckoTerminal has given up on goes to `tertiary` (data/chain_candles.ChainCandles: the coin's own on-chain trades;
    Nov 9, the owner's yes) when one is given; since Nov 22 also one whose candles the book says can't close its trade
    (`note`), after 19 GeckoTerminal lookups or, pump.fun answering, RESCUE_AFTER_S after its trigger. The bot's
    tertiary is data/shadow_rescue.ChainRescue: it answers from reads it makes in the background, never on the
    book's pass. The source of each coin's last answer is kept (`candle_src`,
    `grad_src`, `last_source`) so the book can stamp its trades. Everything else (trades, tapes, 1-second candles)
    goes to the primary unchanged."""

    name = "shadow-data"

    def __init__(self, primary, secondary, mode: str = "fallback", after_s: float = PRIMARY_AFTER_S,
                 retry_s: float = PRIMARY_RETRY_S, clock: Callable[[], float] = time.time, tertiary=None,
                 store=None) -> None:
        self.primary, self.secondary, self.mode, self.tertiary = primary, secondary, mode, tertiary
        self.store = store   # Nov 22: the lookup counts and the book's verdicts are kept here (one fallback saves)
        self.after_s, self.retry_s, self.clock = after_s, retry_s, clock
        self.chain_answers = 0
        self.down_since: float | None = None
        self.retry_at = 0.0
        self.on_fallback = False
        self.last_source = SOURCE_PUMPFUN
        self.candle_src: dict[str, str] = {}
        self.grad_src: dict[str, str] = {}
        self.fallback_answers = 0
        self.gone_seen, self.gone_until = False, 0.0   # Nov 23: swap-api answered 410 Gone (asked again hourly)
        self.overdue_looks: set[str] = set()   # Nov 29: the book's look buys open past RESCUE_AFTER_S (overdue)
        self._grad_primary_at: dict[str, float] = {}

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

    def _rescue(self, mint: str, now: float | None = None) -> bool:
        """Whether the chain answers for this coin: GeckoTerminal gave up on it; or (Nov 23) its trade is
        RESCUE_AFTER_S past its trigger and either the book's replay says its candles can't close it, or its lookups
        keep failing (no lookup has worked for FAIL_RESCUE_S, or none ever: GeckoTerminal refusing, swap-api gone);
        or (Nov 9, 22) GeckoTerminal has been asked about it RESCUE_AFTER_LOOKUPS times without a candle or with
        candles that can't close it; or (Nov 29) it is the bot's look buy, open RESCUE_AFTER_S after its trigger
        (`overdue`)."""
        if self.tertiary is None:
            return False
        sec = self.secondary
        if mint in getattr(sec, "given_up", ()) or mint in self.overdue_looks:
            return True
        now = self.clock() if now is None else now
        rec = getattr(sec, "stuck", {}).get(mint)
        if rec is not None and now - rec[1] >= RESCUE_AFTER_S:
            if rec[3] == "cant_close":
                return True
            ok = getattr(sec, "ok_at", {}).get(mint)
            if ok is None or now - ok >= FAIL_RESCUE_S:
                return True
        if getattr(sec, "_lookups", {}).get(mint, 0) < RESCUE_AFTER_LOOKUPS:
            return False
        if rec is not None and rec[3] == "cant_close":
            return True
        hit = getattr(sec, "_candles", {}).get(mint)
        return not (hit and hit[2]) and mint not in getattr(sec, "answered", ())

    def why_rescued(self, mint: str) -> str:
        """The rescue's reason for a coin, for its queue's counts."""
        sec = self.secondary
        if mint in getattr(sec, "given_up", ()):
            return "given up by GeckoTerminal"
        rec = getattr(sec, "stuck", {}).get(mint)
        if rec is None and mint in self.overdue_looks:
            return OVERDUE_WHY
        return "candles can't close it" if rec is None or rec[3] == "cant_close" else "lookups failing"

    def overdue(self, looks) -> int:
        """Nov 29: the bot's look buys still open RESCUE_AFTER_S after their trigger, as (mint, trigger, created_ms,
        before_s) (ShadowBook.resolve_once, each pass; the list replaces the last one): the chain answers for them
        whatever their lookups did, and its reader queues each now (look buys first, within its daily credits) without
        waiting for the book's next lookup of it; GeckoTerminal is still asked meanwhile, whichever answers first scores
        the trade. Returns how many the chain's reader holds."""
        looks = list(looks)
        self.overdue_looks = {m for m, *_ in looks}
        want = getattr(self.tertiary, "want", None)
        if self.tertiary is None or want is None:
            return 0   # no chain, or an inline reader (research): the next lookup asks it (_rescue)
        n = 0
        for mint, _trigger, created_ms, before_s in looks:
            want(mint, created_ms, before_s, why=self.why_rescued(mint))
            n += mint in (getattr(self.tertiary, "wants", None) or {})
        return n

    def chain_ready(self, mint: str) -> bool:
        """Nov 29: the chain has read this coin and its answer would be used now: the book looks it up first."""
        w = (getattr(self.tertiary, "wants", None) or {}).get(mint)
        return w is not None and getattr(w, "result", None) is not None and self._rescue(mint)

    def _chain_ready(self, name: str, mint: str, args: tuple) -> bool:
        """The bot's chain reader (ChainRescue) is asked for the coin (queued if it hasn't read it) and answers only
        once it has; meanwhile the other sources go on being asked: whichever answers first scores the trade. An
        inline reader (ChainCandles: the research, the Nov 9 tests) always answers."""
        want = getattr(self.tertiary, "want", None)
        if want is None:
            return True
        window = (args[0], args[1]) if name == "candles" and len(args) >= 2 else (None, None)
        return bool(want(mint, *window, why=self.why_rescued(mint)))

    def note(self, mint: str, why: str | None, trigger_ts: float, done: bool = False, looked: bool = False) -> None:
        """The book's replay after a lookup that worked (ShadowBook.resolve_once): closed (`done`), or open, with why
        its candles can't close it whatever the time (`why`; None: time will). Kept for the rescue; the chain's reader
        is told too (an answer of its own that didn't close the trade is read again at its next try)."""
        src = self.source(mint)
        sec = self.secondary
        if isinstance(getattr(sec, "ok_at", None), dict):
            sec.ok_at[mint] = self.clock()
        stuck = getattr(sec, "stuck", None)
        if isinstance(stuck, dict):
            if why and not done:
                stuck[mint] = (why, float(trigger_ts), src, "cant_close")
            else:
                stuck.pop(mint, None)
            if done:
                sec.ok_at.pop(mint, None)
        tell = getattr(self.tertiary, "note", None)
        if tell is not None:
            tell(mint, why, done, src, looked)

    def note_failure(self, mint: str, reason: str, trigger_ts: float) -> None:
        """Nov 23: a lookup of an open trade failed (a refusal, an error, a source that's gone; never a scheduled
        skip; Nov 29: also a lookup GeckoTerminal's budget didn't send, BUDGET_SKIP). Kept for the rescue: a trade whose
        lookups keep failing goes to the chain RESCUE_AFTER_S after its trigger. A verdict that its candles can't close
        it stands until a lookup that works says otherwise."""
        stuck = getattr(self.secondary, "stuck", None)
        if isinstance(stuck, dict):
            rec = stuck.get(mint)
            if rec is None or rec[3] != "cant_close":
                stuck[mint] = (reason, float(trigger_ts), "", "failing")

    def save_state(self, now: float, open_mints) -> bool:
        """The open trades' lookup counts and verdicts into the journal, every SAVE_EVERY_S (the book's pass calls
        it); the chain's reader keeps its own. Returns whether it wrote."""
        sec = self.secondary
        if self.store is None or not hasattr(sec, "snapshot") or now - getattr(sec, "_saved_at", -1e18) < SAVE_EVERY_S:
            return False
        sec._saved_at = now
        self.store.kv_set(LOOKUPS_KEY, {"v": 1, "at": round(now, 1), "coins": sec.snapshot(open_mints)})
        return True

    def restore_state(self, trades, now: float) -> tuple[int, int]:
        """At the start: the journal's counts back, and the open trades it kept none for seeded from their age
        (GeckoShadowApi.seed). Nov 23: an open trade already RESCUE_AFTER_S past its trigger with no verdict and no
        lookup on record that worked is one whose lookups kept failing (the Nov 23 doctor: swap-api gone, GeckoTerminal
        refusing): it goes to the chain at once, GeckoTerminal still asked meanwhile. Returns (restored, seeded)."""
        sec = self.secondary
        if not hasattr(sec, "restore"):
            return 0, 0
        saved = (self.store.kv_get(LOOKUPS_KEY) or {}) if self.store is not None else {}
        restored = sec.restore(saved.get("coins") or {})
        seeded = 0
        for t in trades:
            if t.done:
                continue
            seeded += sec.seed(t.mint, t.ts, now)
            if now - t.ts >= RESCUE_AFTER_S and t.mint not in sec.stuck and t.mint not in sec.ok_at:
                sec.stuck[t.mint] = ("open past 7 h before this version", float(t.ts), "", "failing")
        return restored, seeded

    async def _chain(self, name: str, mint: str, *args, **kw):
        # GeckoTerminal can't score this coin: its own on-chain trades do, on the chain's schedule (NotDue passes)
        out = await getattr(self.tertiary, name)(mint, *args, **kw)
        self._stamp(name, mint, self.tertiary.source)
        self.chain_answers += 1
        return out

    async def _secondary(self, name: str, mint: str, *args, **kw):
        inline = getattr(self.tertiary, "want", None) is None   # the Nov 9 inline reader (research, its tests)
        if inline and self._rescue(mint):
            return await self._chain(name, mint, *args, **kw)
        try:
            out = await getattr(self.secondary, name)(mint, *args, **kw)   # NotDue passes through to the caller
        except NotDue:
            if not (inline and self._rescue(mint)):
                raise
            return await self._chain(name, mint, *args, **kw)
        self._stamp(name, mint, self.secondary.source)
        self.fallback_answers += 1
        return out

    def _skip_primary(self, name: str, now: float) -> bool:
        """swap-api isn't asked: the secondary only ("gecko"), it answered 410 Gone within GONE_RETRY_S (Nov 23: every
        lookup spent a request and a failure on it), its pool record once it has answered 410 (a 404 there read as "not
        graduated" while its candles were gone), or the fallback holds until retry_s."""
        if self.mode == "gecko" or now < self.gone_until:
            return True
        if name == "graduated_at" and self.gone_seen:
            return True
        return self.on_fallback and now < self.retry_at

    async def _call(self, name: str, mint: str, *args, **kw):
        now = self.clock()
        # this lookup's graduation came from swap-api a moment ago: its candles mustn't come from another source
        grad_at = self._grad_primary_at.pop(mint, None) if name == "candles" else None
        mixed = grad_at is not None and now - grad_at <= MIX_S
        if self._rescue(mint, now) and self._chain_ready(name, mint, args):
            return await self._chain(name, mint, *args, **kw)
        if self._skip_primary(name, now):
            return await self._secondary(name, mint, *args, **kw)
        try:
            out = await getattr(self.primary, name)(mint, *args, **kw)
        except Exception as exc:
            if getattr(exc, "status", None) == 410:   # Gone: removed, not down (the Nov 23 doctor: 10,846 of them)
                if not self.gone_seen:
                    log.warning("shadow book: pump.fun's swap-api answers 410 Gone (%s): GeckoTerminal from now on, "
                                "swap-api asked again once an hour", exc)
                self.gone_seen, self.gone_until = True, now + GONE_RETRY_S
                if self.mode != "fallback" or mixed:
                    raise
                return await self._secondary(name, mint, *args, **kw)
            self.down_since = now if self.down_since is None else self.down_since
            if self.mode != "fallback" or now - self.down_since < self.after_s:
                raise
            if not self.on_fallback:
                log.warning("shadow book: pump.fun's swap-api has failed for %.0f s (%s): results from GeckoTerminal's "
                            "candles until it answers again", now - self.down_since, exc)
            self.on_fallback, self.retry_at = True, now + self.retry_s
            if mixed:
                raise
            return await self._secondary(name, mint, *args, **kw)
        if name == "candles":
            # Nov 23: only its candles say swap-api works again (its pool record answered 404 while they were gone)
            if self.on_fallback or self.gone_until:
                log.warning("shadow book: pump.fun's swap-api answers again: back to its candles")
            self.on_fallback, self.down_since, self.gone_until = False, None, 0.0
        else:
            if len(self._grad_primary_at) > 5000:
                self._grad_primary_at.clear()
            self._grad_primary_at[mint] = now
        self._stamp(name, mint, SOURCE_PUMPFUN)
        return out
