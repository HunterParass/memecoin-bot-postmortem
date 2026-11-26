"""The shadow book's last-resort scorer, the chain, read in the background (Nov 22, the owner's yes: "we desperately
need to fix this before even thinking of going live"; an amendment of the Nov 9 rescue, research/EXPOSURE_LOG.md).

Until Nov 22 the chain's lookup (data/chain_candles.ChainCandles) ran inside ShadowBook.resolve_once: one coin's read
is ~60-270 calls at 2 a second (minutes; with 30 s timeouts and a retry, far longer on a slow or refusing node), and
the pass waited for it, so no other open trade was looked up meanwhile (the doctor's "over an hour old and
unresolved" alarm, Nov 22). Here the fallback (data/gecko_shadow.ShadowDataFallback) only asks: `graduated_at` and
`candles` answer a coin the chain has read, else raise NotDue ("queued") and the pass goes on. `run` reads the queue
one coin at a time: the open shadow trades the bot's look bought first (the certification counts those as lost until
scored), those of a day its ledger hasn't written yet before the rest (Nov 26: a written day never changes), then the
oldest; never a coin the book holds no open trade for (the 24 h graduation follow-ups).

The schedule is the Nov 9 one: a coin is read at most CHAIN_TRIES times, CHAIN_RETRY_S apart, and read again only if
the book's replay on the chain's candles still couldn't close it. The scoring is the book's own, unchanged: the same
candles, the same replay. Credits: every call is 1 credit on Helius (helius.dev/docs/billing/credits, read Nov 22
2026); research/CHAIN_CANDLES_NOV08.md measured 61 a graduate and 84 a never-graduate (median), 268 at most. Paced
like the decision paths (data/chain_paths.py): a day's allowance of DAY_CREDITS at most, less when the month's course
would pass PROJECTED_MAX of the budget, no hour over HOUR_SHARE_X of its share, nothing while the meter is `tight` or
the node has just answered 429 (utils/pressure.py). A refused read (429, timeout, server error) pauses HOLD_S and
spends no try. The tries, the pacing and the day's counts are kept in the journal (kv "shadow_rescue"), so a restart
neither resets a coin's tries nor reads it again at once. Counts only leave this module: never a price or a result.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from ..utils.http import ApiError
from ..utils.pressure import PRESSURE
from ..utils.usage import KV_KEY as USAGE_KEY
from ..utils.usage import METER, budget_tight, cycle_bounds, host_of, project
from .chain_candles import CHAIN_RETRY_S, CHAIN_TRIES, SOURCE_CHAIN
from .gecko_shadow import NotDue

log = logging.getLogger(__name__)

KV_KEY = "shadow_rescue"
DAY_CREDITS = 8_000         # a UTC day's most: ~90 coins at ~90 credits (a backlog of ~255 in ~3 days, looks first)
PROJECTED_MAX = 0.9         # the month's course, with this at its allowance every day left, stays under this share
PACE_AHEAD_S = 3 * 3600.0   # the day's allowance comes as the day goes, this much of it ahead
HOUR_SHARE_X = 3.0          # ...and no hour takes more than this many hours' worth
HOLD_S = 300.0              # a refused read pauses the reads this long (no try spent)
IDLE_S = 20.0               # nothing to read (or paused): look again this often
SAVE_EVERY_S = 300.0
KEEP_S = 30 * 86400.0       # a coin's record is dropped this long after it was first asked (the book's KEEP_S)
UNWRITTEN_EVERY_S = 60.0    # Nov 26: how often the certification's first unwritten day is read from the journal


@dataclass
class Want:
    """One coin the fallback sent to the chain."""
    mint: str
    asked_at: float
    created_ms: int | None = None
    before_s: float | None = None
    tries: int = 0
    next_at: float = 0.0
    gave_up: bool = False
    credits: float = 0.0
    retry: bool = False                 # the book's replay on the last read still couldn't close it
    result: tuple | None = field(default=None, repr=False)   # (g, candles, read_at)
    why: str = "candles can't close it"   # Nov 23: why it was sent (ShadowDataFallback.why_rescued)


def refused(exc: BaseException) -> bool:
    """The node's problem, not the coin's: rate-limited, a server error, timed out or unreachable after the client's
    retries, or no answer at all. Anything else (a JSON-RPC error, an answer that doesn't decode) is the coin's."""
    status = getattr(exc, "status", None)
    if status is not None:
        return status == 429 or status >= 500
    if isinstance(exc, ApiError):
        text = str(exc)
        return "failed after retries" in text or "empty response" in text
    return isinstance(exc, (OSError, asyncio.TimeoutError))


def _hour(now: float) -> str:
    return str(int(now // 3600 * 3600))


class ChainRescue:
    """ChainCandles' two lookups, answered from reads made in `run`. `book` (a ShadowBook, set by the caller) names
    the open trades and their priority; `store` keeps the state."""

    name = "chain-rescue"
    source = SOURCE_CHAIN

    def __init__(self, chain, store=None, day_credits: float = DAY_CREDITS,
                 clock: Callable[[], float] = time.time) -> None:
        self.chain, self.store, self.day_credits, self.clock = chain, store, float(day_credits), clock
        self.book = None
        self.wants: dict[str, Want] = {}
        self._hold_until, self._hold_why = 0.0, None
        self._saved_at = -1e18
        self._unwritten: tuple[float, float | None] = (-1e18, None)   # (read at, the ledger's first unwritten day)
        self.state: dict[str, Any] = {}
        self._loaded = False

    # --- the fallback's side -------------------------------------------------------------------------------------

    def _open_trade(self, mint: str):
        book = self.book
        if book is None:
            return None
        return next((t for t in book.trades if t.mint == mint and not t.done), None)

    def _want(self, mint: str, created_ms: int | None = None, before_s: float | None = None) -> Want:
        self._load()
        w = self.wants.get(mint)
        if w is None:
            if self.book is not None and self._open_trade(mint) is None:
                raise NotDue(f"{self.name}: {mint[:8]} is no open shadow trade")
            w = self.wants[mint] = Want(mint, self.clock())
        if created_ms is not None:
            w.created_ms, w.before_s = int(created_ms), float(before_s) if before_s is not None else w.before_s
        return w

    def _answer(self, w: Want) -> tuple:
        if w.result is not None:
            return w.result
        if w.gave_up:
            raise NotDue(f"{self.name}: {w.mint[:8]} given up after {CHAIN_TRIES} reads")
        raise NotDue(f"{self.name}: {w.mint[:8]} queued for the chain")

    def want(self, mint: str, created_ms: int | None = None, before_s: float | None = None,
             why: str | None = None) -> bool:
        """Nov 23: the fallback queues a coin (if the book holds an open trade of it) and learns whether the chain has
        answered it yet; until then it goes on asking the other sources (GeckoTerminal), whichever answers first."""
        try:
            w = self._want(mint, created_ms, before_s)
        except NotDue:
            return False
        if why:
            w.why = why
        return w.result is not None

    async def graduated_at(self, mint: str) -> float | None:
        return self._answer(self._want(mint))[0]

    async def candles(self, mint: str, created_ms: int, before_s: float, **_: Any) -> list:
        return self._answer(self._want(mint, created_ms, before_s))[1]

    def note(self, mint: str, why: str | None, done: bool, src: str | None, looked: bool = False) -> None:
        """The book's replay of an open trade: closed (`done`; counted as scored when the chain's answer did it),
        or still open and its candles can't close it (`why`): the chain's answer didn't either, so it is read again
        at its next try."""
        w = self.wants.get(mint)
        if w is None:
            return
        now = self.clock()
        if done:
            scored = src == SOURCE_CHAIN and w.result is not None
            if scored:
                self._count(now, scored=1, scored_looks=int(bool(looked)))
            del self.wants[mint]
            self._save(now, force=scored)
        elif why and w.result is not None and not w.retry:
            w.retry = True
            if w.tries >= CHAIN_TRIES:
                w.gave_up = True

    # --- pacing ----------------------------------------------------------------------------------------------------

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        st = None
        try:
            st = self.store.kv_get(KV_KEY) if self.store is not None else None
        except Exception as exc:
            log.debug("shadow rescue state: %s", exc)
        st = st if isinstance(st, dict) else {}
        self.state = {k: st.get(k) for k in ("day", "credits", "coins_read", "hours", "allowance") if k in st}
        self.state.setdefault("hours", {})
        for mint, row in (st.get("coins") or {}).items():
            try:
                tries, next_at, gave_up, credits, asked_at = row
            except (TypeError, ValueError):
                continue
            if mint not in self.wants:
                self.wants[mint] = Want(mint, float(asked_at), tries=int(tries), next_at=float(next_at),
                                        gave_up=bool(gave_up), credits=float(credits),
                                        retry=int(tries) > 0)   # read before the restart: its answer wasn't kept

    def _day(self, now: float) -> dict:
        self._load()
        day = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        st = self.state
        if st.get("day") != day:
            st["day"], st["credits"], st["coins_read"] = day, 0.0, 0
        st.setdefault("credits", 0.0)
        st["hours"] = {k: v for k, v in (st.get("hours") or {}).items() if float(k) > now - 86400}
        return st

    def _count(self, now: float, **add: float) -> None:
        st = self._day(now)
        h = st["hours"].setdefault(_hour(now), {})
        for k, v in add.items():
            h[k] = round(h.get(k, 0) + v, 1)
        if add.get("credits"):
            st["credits"] = round(st["credits"] + add["credits"], 1)

    def allowance(self, now: float) -> float:
        """A day's credits now: DAY_CREDITS, or what keeps the month's course under PROJECTED_MAX of the budget with
        this spending it every day left (its own last 24 h taken out of the projection first)."""
        day = self.day_credits
        if self.store is None:
            return day
        try:
            start, end = cycle_bounds(now, METER.cycle_day)
            m = self.store.kv_get(USAGE_KEY) or {}
            budget = float(m.get("budget") or METER.budget or 0.0)
            if not budget:
                return day
            proj = float(m.get("projected") or 0.0) if m.get("start") == start else \
                project(self.store, {"start": start, "credits": 0.0, "metered_s": 0.0}, now, METER.cycle_day)[1]
        except Exception as exc:
            log.debug("shadow rescue allowance: %s", exc)
            return day
        days = max(1 / 24, (end - now) / 86400)
        mine = sum(float(v.get("credits", 0)) for v in self._day(now)["hours"].values())
        return min(day, max(0.0, (PROJECTED_MAX * budget - (proj - mine * days)) / days))

    def paused(self, now: float) -> str | None:
        """Why the reads wait (None: they may go)."""
        st = self._day(now)
        host = host_of(getattr(getattr(self.chain, "rpc", None), "base_url", "") or "")
        if budget_tight():
            return "the month's RPC budget is tight"
        if host and PRESSURE.paused_s(host) > 0:
            return f"the RPC node answered 429: background reads pause {PRESSURE.paused_s(host):.0f} s"
        if now < self._hold_until:
            return self._hold_why
        day = self.allowance(now)
        st["allowance"] = round(day)
        by_now = day * min(1.0, (now % 86400 + PACE_AHEAD_S) / 86400)
        if day <= 0:
            return f"the month's RPC projection leaves nothing under {PROJECTED_MAX:.0%} of its budget"
        if st["credits"] >= by_now:
            return (f"today's {day:,.0f} credits are spent" if by_now >= day else
                    f"today's share so far is spent ({by_now:,.0f} of {day:,.0f} credits by now)")
        if float(st["hours"].get(_hour(now), {}).get("credits", 0)) >= HOUR_SHARE_X * day / 24:
            return f"this hour's share is spent ({HOUR_SHARE_X * day / 24:,.0f} credits)"
        return None

    # --- the reads -------------------------------------------------------------------------------------------------

    def _open_trades(self) -> dict | None:
        return {t.mint: t for t in self.book.trades if not t.done} if self.book is not None else None

    def prune(self, now: float) -> None:
        """A coin the book holds no open trade for any more (scored, by the chain or anything else) needs no read."""
        open_ = self._open_trades()
        for m, w in list(self.wants.items()):
            if (open_ is not None and m not in open_) or now - w.asked_at > KEEP_S:
                del self.wants[m]

    def unwritten_from(self, now: float) -> float | None:
        """Where the certification's ledger stops: the start of the first day of the running test it hasn't written
        (None without one). Read from the journal at most every UNWRITTEN_EVERY_S."""
        at, first = self._unwritten
        if now - at < UNWRITTEN_EVERY_S:
            return first
        first = None
        try:
            from ..strategy import certify

            test = self.store.kv_get(certify.KV_KEY) if self.store is not None else None
            if isinstance(test, dict) and isinstance(test.get("start"), (int, float)):
                days = certify.ledger(self.store, test)
                first = certify.day_start(days[-1].day) + 86400 if days else float(test["start"])
        except Exception as exc:
            log.debug("shadow rescue: the certification's ledger: %s", exc)
        self._unwritten = (now, first)
        return first

    def queue(self, now: float) -> list[tuple[Want, Any]]:
        """The coins due a read, in order: the bot's look buys first, then the oldest trigger. Nov 26
        (research/NOV30_READINESS.md): among the look buys, those of a day the certification's ledger hasn't written
        yet come first: a written day is never rewritten, so a look buy scored after its day was written counts
        nothing there, and after the Nov 21-26 outage the oldest-first order kept the next day's look buys waiting
        behind a backlog of written days' until that day too was written with them as total losses."""
        from ..strategy.boost import bot_would_buy

        open_ = self._open_trades()
        first = self.unwritten_from(now)
        out = []
        for m, w in self.wants.items():
            t = open_.get(m) if open_ is not None else None
            if open_ is not None and t is None:
                continue
            if w.gave_up or w.tries >= CHAIN_TRIES or now < w.next_at or (w.result is not None and not w.retry):
                continue
            looked = bool(t is not None and bot_would_buy(t, strict=True))
            day_open = looked and first is not None and (t.entry_ts or t.ts) >= first   # certify.cohorts' day
            out.append(((0 if day_open else 1 if looked else 2, t.ts if t is not None else w.asked_at), w, t))
        out.sort(key=lambda x: x[0])
        return [(w, t) for _, w, t in out]

    def window(self, w: Want, t, now: float) -> tuple[int, float] | None:
        if w.created_ms is not None and w.before_s is not None:
            return w.created_ms, w.before_s
        if t is not None and self.book is not None:
            return self.book.candle_window(t, now)
        return None

    async def once(self, now: float | None = None) -> bool:
        """Read one coin if one is due and the pacing allows. Returns whether a read was made."""
        now = self.clock() if now is None else now
        self._load()
        self.prune(now)
        if self.paused(now) is not None:
            self._save(now)
            return False
        q = self.queue(now)
        if not q:
            self._save(now)
            return False
        w, t = q[0]
        win = self.window(w, t, now)
        if win is None:
            return False
        created_ms, before_s = win
        before = getattr(self.chain, "requests", 0)
        try:
            g = await self.chain.graduated_at(w.mint)
            cs = await self.chain.candles(w.mint, created_ms, before_s)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            spent = float(getattr(self.chain, "requests", 0) - before)
            w.credits += spent
            self._count(now, credits=spent, failed=1)
            if refused(exc):
                self._hold_until, self._hold_why = now + HOLD_S, f"a read was refused ({type(exc).__name__})"
            else:   # the coin's own problem: a try is spent, as the Nov 9 schedule spent it
                w.tries += 1
                w.next_at = now + CHAIN_RETRY_S
                w.gave_up = w.tries >= CHAIN_TRIES
            log.debug("shadow rescue %s: %s", w.mint[:8], exc)
            self._done_reading()
            self._save(now, force=True)
            return True
        spent = float(getattr(self.chain, "requests", 0) - before)
        w.result, w.retry = (g, cs, now), False
        w.tries += 1
        w.next_at, w.credits = now + CHAIN_RETRY_S, w.credits + spent
        st = self._day(now)
        st["coins_read"] = st.get("coins_read", 0) + 1
        self._count(now, credits=spent, asked=1)
        self._done_reading()
        self._save(now, force=True)
        return True

    def _done_reading(self) -> None:
        """A coin's transactions are no use to the next coin's read: the chain's cache is let go (up to 5,000 full
        transactions otherwise sit in memory)."""
        cache = getattr(self.chain, "_txs", None)
        if isinstance(cache, dict):
            cache.clear()

    async def run(self) -> None:
        """The engine's runner: one coin at a time, never on the resolver's pass."""
        while True:
            try:
                did = await self.once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:   # a rescue must never take anything else down
                log.debug("shadow rescue: %s", exc)
                did = False
            await asyncio.sleep(0.5 if did else IDLE_S)

    def _save(self, now: float, force: bool = False) -> None:
        if self.store is None or (not force and now - self._saved_at < SAVE_EVERY_S):
            return
        self._saved_at = now
        try:
            st = self._day(now)
            q = self.queue(now)
            looks = 0
            if self.book is not None:
                from ..strategy.boost import bot_would_buy

                looks = sum(1 for _, t in q if t is not None and bot_would_buy(t, strict=True))
            why: dict[str, int] = {}
            for w, _ in q:
                why[w.why] = why.get(w.why, 0) + 1
            self.store.kv_set(KV_KEY, {
                "v": 1, "at": round(now, 1), "day": st["day"], "credits": st["credits"],
                "coins_read": st.get("coins_read", 0), "hours": st["hours"], "allowance": st.get("allowance"),
                "paused": self.paused(now), "waiting": len(q), "waiting_looks": looks, "waiting_why": why,
                "coins": {m: [w.tries, round(w.next_at, 1), int(w.gave_up), round(w.credits, 1), round(w.asked_at, 1)]
                          for m, w in self.wants.items()}})
        except Exception as exc:
            log.debug("shadow rescue state not saved: %s", exc)


def doctor_line(store, now: float) -> tuple[bool | None, str] | None:
    """`memebot doctor`: the rescue's counts over the last 24 h (counts and credits only)."""
    try:
        st = store.kv_get(KV_KEY)
    except Exception:
        return None
    if not isinstance(st, dict):
        return None
    hours = {k: v for k, v in (st.get("hours") or {}).items() if float(k) > now - 86400}

    def tot(k: str) -> float:
        return sum(float(v.get(k, 0)) for v in hours.values() if isinstance(v, dict))

    gave_up = sum(1 for row in (st.get("coins") or {}).values() if isinstance(row, list) and len(row) > 2 and row[2])
    asked, credits = tot("asked"), tot("credits")
    line = (f"shadow rescue from the chain, last 24 h: {asked:.0f} coins read, {tot('scored'):.0f} trades scored "
            f"({tot('scored_looks'):.0f} the bot's look bought), {tot('failed'):.0f} reads failed or refused, "
            f"{credits:,.0f} credits" + (f" (~{credits / asked:,.0f} a coin)" if asked else "")
            + f"; waiting {st.get('waiting', 0)} ({st.get('waiting_looks', 0)} look buys"
            + "".join(f"; {n} {k}" for k, n in sorted((st.get("waiting_why") or {}).items())) + ")"
            + (f", {gave_up} given up after {CHAIN_TRIES} reads" if gave_up else ""))
    if st.get("day"):
        line += (f"; today ({st['day']}) {float(st.get('credits') or 0):,.0f} of {st.get('allowance') or DAY_CREDITS:,}"
                 f" credits")
    if st.get("paused"):
        line += f" (waiting: {st['paused']})"
    age = now - float(st.get("at") or now)
    if age > 3 * 3600:
        line += f"; last written {age / 3600:.0f} h ago"
    return None, line
