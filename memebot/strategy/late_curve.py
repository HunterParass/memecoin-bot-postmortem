"""Test L99: the late-curve rule on the bot's 5-s look, paper only (registered Nov 15, the owner's "A";
research/PAPER_TESTS_NOV15.md; frozen from research/quant/auditor/aud_late.py, every number a constant below).

THE RULE
- Universe (the research rule's, the one the exam scored): a coin the look has first seen at 60%+ of the graduation
  price on a curve not complete (its "first sight"; the feed shows standard, SOL-quoted curves only), creator fee
  at most 1%, at most 12 h old at first sight, watched until 2 h after its first trade at 60%, judged once. None of
  BOOST's other trigger checks (97%, under its high).
- Buy: at the first look, after the first-sight look, whose latest curve state is at 0.99-1.01x the graduation
  price, came after first sight (the research needed a trade at 99% the first-sight look hadn't seen) and is on a
  curve not complete. 0.07 SOL on paper, filled at the curve's price LATENCY_S later (read on-chain); a curve that
  completed first is a failed buy, recorded with its network fee. No fill 00:00-05:59 UTC.
- Sell, whichever comes first: on the curve, 20% under the fill (and, as in the research, a coin not graduated 2 h
  after its look is sold on the curve); in the pool, the first price at or above 1.7x the fill before g+300 s;
  otherwise at g+302 s. Each sale fills at the price LATENCY_S after its decision.

TWO LAYERS
- `judge` and `Held` are the rule: no clock, no I/O. The engine drives them from the live feed and the pool reads;
  research/l99_parity.py drives the same two from the old history's curve and pool trades and gets the auditor's
  601 discovery trades back.
- `LateCurve` is the live driver: the look (the engine's 5-s loop), the feed's writes for held coins, the 2-s pool
  reads, the fills. It writes one journal row a judged coin (paper_tests.Book). It holds no executor and no wallet:
  nothing here can send a transaction, and nothing in BOOST reads it.

Its own small paths (research/quant/speed/FEASIBILITY.md, A1-A4): the look reads the feed's states themselves, so a
curve quiet for 60 s is still judged (a state older than that, or from before a reconnect, is read on-chain first,
one request a look); held coins are followed write by write, with an on-chain read a minute as a backstop; the pool
is read every pass from the graduation to g+300 s, whatever BOOST's quiet reads do.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable

from .paper_tests import (
    FAILED,
    FAILED_TX_PCT,
    GAP_S,
    KEEP_JUDGED_S,
    LATENCY_S,
    OPEN,
    STAKE_SOL,
    UNWATCHED,
    Book,
    G,
    close,
    hour_of,
)

log = logging.getLogger(__name__)

TEST = "l99"
X_LO, X_HI = 0.99, 1.01
SIGHT_X = 0.60                # first sight: the first look that finds the coin at this share of the graduation price
WAIT_S = 7200.0               # watched this long after its trigger; and a buy not graduated this long after its look
                              # is sold on the curve
DROP = 0.80
TP = 1.70
TP_BEFORE_S, SALE_S = 300.0, 302.0
POOL_AFTER_S = 900.0
SKIP_HOURS = range(0, 6)
MAX_AGE_S = 12 * 3600.0
MAX_FEE_BPS = 100
STATE_FRESH_S = 60.0          # a feed state older than this (or from before a reconnect) is read on-chain first
BACKSTOP_S = 60.0             # a held curve the feed shows quiet is read on-chain this often
POOL_TRIES_S = 60.0           # a sale that finds no pool price keeps trying this long, then the trade is unpriced
VERSION = 1


def window_end(t60: float, seen: float) -> float:
    """The last moment a look may buy the coin: 2 h after its first trade at 60% (or its first sight, if sooner)."""
    return min(t60, seen) + WAIT_S


def judge(px: float, complete: bool, look: float, latency: float = LATENCY_S) -> str | None:
    """A look's verdict on a coin not judged yet, from its latest curve state: None (not at 99%: keep watching),
    'gone' (the look sees a completed curve), 'night' (its fill would land 00:00-05:59 UTC) or 'buy'."""
    if complete:
        return "gone"
    if not (X_LO * G <= px <= X_HI * G):
        return None
    if hour_of(look + latency) in SKIP_HOURS:
        return "night"
    return "buy"


class Held:
    """One paper position's exits. Its driver tells it what it sees (`curve`, `pool`, `clock`, `graduated`); it
    answers with a sale to make, (reason, decision time), or None; the driver reads the price LATENCY_S later and
    hands it back (`curve_fill`, `pool_fill`). `sale` numbers the sale under way: a graduation voids a curve sale."""

    def __init__(self, rec: dict, latency: float = LATENCY_S) -> None:
        self.rec, self.latency = rec, latency
        self.look, self.fill_at, self.fill_px = rec["look_at"], rec["fill_at"], rec["fill_px"]
        self.g: float | None = rec.get("g")
        self.phase = "pool" if self.g is not None else "curve"
        self.sale = 0
        self.selling = False

    @property
    def open(self) -> bool:
        return self.rec["status"] == OPEN

    def _sell(self, why: str, at: float) -> tuple[str, float, int]:
        self.selling = True
        self.sale += 1
        return why, at, self.sale

    def curve(self, px: float, t: float):
        """A curve state after the fill (not a completion: that is `graduated`)."""
        if self.open and self.phase == "curve" and not self.selling and self.fill_at < t < self.look + WAIT_S \
                and px <= DROP * self.fill_px:
            return self._sell("drop", t)
        return None

    def clock(self, t: float):
        if not self.open or self.selling:
            return None
        if self.phase == "curve" and t >= self.look + WAIT_S:
            return self._sell("stop", self.look + WAIT_S)
        if self.phase == "pool" and t >= self.g + SALE_S - self.latency:
            return self._sell("sale302", self.g + SALE_S - self.latency)
        return None

    def pool(self, px: float, t: float):
        """A pool price at t (a swap's in the replay, a read's live)."""
        if self.open and self.phase == "pool" and not self.selling and self.g <= t < self.g + TP_BEFORE_S \
                and px >= TP * self.fill_px:
            return self._sell("tp", t)
        return None

    def graduated(self, g: float) -> None:
        """The curve completed: the pool's exits from here; a curve sale on its way has failed."""
        if self.open and self.phase == "curve":
            self.phase, self.g, self.selling = "pool", g, False
            self.sale += 1
            self.rec["g"] = g

    def curve_fill(self, sale: tuple, px: float | None, complete: bool, t: float) -> bool:
        """The curve's state LATENCY_S after a curve sale's decision. True when the trade closed."""
        why, decided, n = sale
        if not self.open or n != self.sale or self.phase != "curve":
            return False
        if complete:
            self.graduated(t)
            return False
        close(self.rec, why, t, px, "curve", decided)
        return True

    def pool_fill(self, sale: tuple, px: float | None, t: float) -> bool:
        why, decided, n = sale
        if not self.open or n != self.sale:
            return False
        close(self.rec, why, t, px, "amm", decided)
        return True

    def tp_fill_at(self, decided: float) -> float:
        return min(decided + self.latency, self.g + POOL_AFTER_S)


# ---------------------------------------------------------------------------------------------- the live driver


class LateCurve:
    def __init__(self, book: Book, feed, prices, clock: Callable[[], float] = time.time,
                 latency_s: float = LATENCY_S, sleep: Callable[[float], Any] = asyncio.sleep,
                 spawn: Callable[[Any], Any] | None = None) -> None:
        self.book, self.feed, self.prices, self.clock = book, feed, prices, clock
        self.latency, self.sleep = latency_s, sleep
        self.spawn = spawn or (lambda coro: asyncio.ensure_future(coro))
        self.judged: dict[str, float] = {}
        self.sights: dict[str, tuple[float, float]] = {}   # mint -> (first sight, its first trade at 60%)
        self.held: dict[str, Held] = {}
        self._last_pass: float | None = None
        self._backstop_at = 0.0
        self._quiet_read: dict[str, float] = {}   # mint -> when its quiet curve was last read on-chain
        self._restored = False
        if feed is not None:
            feed.listeners.append(self.on_write)

    # --- state ---------------------------------------------------------------------------------------------------

    def restore(self, now: float) -> None:
        """The journal's rows after a restart: coins judged in the last day stay judged; a paper trade left open
        while the bot was down wasn't watched (left out of the read, counted)."""
        self._restored = True
        self.book.start(now)
        for rec in self.book.rows(now - KEEP_JUDGED_S - WAIT_S):
            self.judged[rec["mint"]] = rec["ts"]
            if rec.get("status") != OPEN:
                continue
            if now - float(rec.get("watched_at") or rec["ts"]) > GAP_S:
                self._unwatched(rec, now)
            else:
                self.held[rec["mint"]] = Held(rec, self.latency)

    def _unwatched(self, rec: dict, now: float) -> None:
        rec.update(status=UNWATCHED, exit_reason="the bot wasn't watching (off, asleep or stalled)", exit_at=now)
        self.book.put(rec)
        self.held.pop(rec["mint"], None)

    def _gap_check(self, now: float) -> None:
        if self._last_pass is not None and now - self._last_pass > GAP_S:
            for h in list(self.held.values()):
                self._unwatched(h.rec, now)
        self._last_pass = now

    def _trusted(self, st, now: float) -> bool:
        feed = self.feed
        return (feed.connected_at is not None and st.updated_at >= feed.connected_at
                and st.curve not in feed._stale and now - st.updated_at <= STATE_FRESH_S)

    # --- the look ------------------------------------------------------------------------------------------------

    async def look_once(self) -> int:
        """One 5-s look over the feed's curves. Returns how many coins it judged."""
        now = self.clock()
        if not self._restored:
            self.restore(now)
        feed = self.feed
        if feed is None or not feed.live(now):
            self.book.note("looks_without_feed")
            return 0
        lo, hi = X_LO * G, X_HI * G
        cands = []
        for st in list(feed.curves.values()):
            if st.complete or st.frac < SIGHT_X or st.curve in feed._stale:
                continue
            launch = feed.launches.get(st.curve)
            if launch is None or launch.mint in self.judged:
                continue
            sight = self.sights.get(launch.mint)
            if sight is None:         # first sight: this look never buys it (the research rule)
                self.sights[launch.mint] = (now, min(st.entry_at if st.entry_at is not None else now, now))
                continue
            if now > window_end(sight[1], sight[0]) + 1e-9 or st.updated_at <= sight[0] \
                    or not (lo <= st.frac * G <= hi):
                continue
            cands.append((st, launch))
        self._prune(now)
        if not cands:
            return 0
        # the small path for a quiet curve: one request a look for all of them, each at most every BACKSTOP_S (a
        # curve the chain shows away from 99% stays in the feed as it was until its next trade), and the look judges
        # what the chain says
        quiet = {la.mint for st, la in cands if not self._trusted(st, now)}
        due = [m for m in quiet if now - self._quiet_read.get(m, -1e18) >= BACKSTOP_S][:100]
        fresh: dict = {}
        if due:
            try:
                fresh = await self.prices.curve_prices(due)
                self._quiet_read.update((m, now) for m in due)
            except Exception as exc:
                log.debug("L99: quiet curves on-chain: %s", exc)
                self.book.note("quiet_reads_failed")
        n = 0
        for st, launch in cands:
            mint = launch.mint
            px, complete, fee, age_s = st.frac * G, st.complete, st.fee_bps, round(now - st.updated_at, 2)
            if mint in quiet:
                cp = fresh.get(mint)
                if cp is None:
                    continue          # unread: judged at a later look
                px, complete, fee, age_s = cp.price_sol, cp.complete, cp.creator_fee_bps, 0.0
            verdict = judge(px, complete, now, self.latency)
            if verdict is None:
                continue
            if self.book.has(mint):       # judged before the memory's day: its row stands
                self.judged[mint] = now
                continue
            self.judged[mint] = now
            n += 1
            if verdict == "gone":
                continue
            seen_at, t60 = self.sights[mint]
            rec = {"v": VERSION, "mint": mint, "symbol": launch.symbol, "ts": now, "look_at": now,
                   "seen_at": seen_at, "t60": t60,
                   "state_age_s": age_s, "state_slot": st.slot, "look_x": round(px / G, 5), "mayhem": bool(st.mayhem),
                   "fee_bps": fee, "created_at": launch.created_at, "size_sol": STAKE_SOL}
            if fee > MAX_FEE_BPS:
                rec["status"] = "skipped: creator fee"
            elif launch.created_at is not None and seen_at - launch.created_at > MAX_AGE_S:
                rec["status"] = "skipped: older than 12 h"
            elif verdict == "night":
                rec["status"] = "skipped: night"
            else:
                rec.update(status="buying", decided_at=self.clock())
                self.spawn(self._buy(rec))
            self.book.put(rec)
            log.info("L99: %s at the look: %s", launch.symbol or mint[:6], rec["status"])
        return n

    def _prune(self, now: float) -> None:
        for m in [m for m, t in self.judged.items() if now - t > KEEP_JUDGED_S + WAIT_S and m not in self.held]:
            del self.judged[m]
        for m in [m for m, t in self._quiet_read.items() if now - t > KEEP_JUDGED_S]:
            del self._quiet_read[m]
        for m in [m for m, (seen, t60) in self.sights.items() if now > window_end(t60, seen) + 60.0]:
            del self.sights[m]
            self.judged.setdefault(m, now)        # its window is over: never bought

    async def _curve_now(self, mint: str):
        """The curve read on-chain now; None if two tries fail."""
        for _ in range(2):
            try:
                return (await self.prices.curve_prices([mint])).get(mint)
            except Exception as exc:
                log.debug("L99: curve of %s: %s", mint, exc)
        return None

    async def _buy(self, rec: dict) -> None:
        await self.sleep(max(0.0, rec["decided_at"] + self.latency - self.clock()))
        cp = await self._curve_now(rec["mint"])
        t = self.clock()
        rec["fill_read_at"] = t
        if cp is None:
            rec["status"] = "no fill: the curve couldn't be read"
            self.book.note("fill_reads_failed")
        elif cp.complete or not cp.price_sol:
            rec.update(status=FAILED, fee_pct=FAILED_TX_PCT)      # live: BondingCurveComplete, the fee is paid
        else:
            rec.update(status=OPEN, fill_at=t, fill_px=cp.price_sol, watched_at=t)
            self.held[rec["mint"]] = Held(rec, self.latency)
        self.book.put(rec)
        log.info("L99: %s: %s", rec.get("symbol") or rec["mint"][:6],
                 "paper buy filled" if rec["status"] == OPEN else rec["status"])

    # --- the exits -----------------------------------------------------------------------------------------------

    def on_write(self, st) -> None:
        """The feed's listener: every write to a held coin's curve."""
        if not self.held:
            return
        launch = self.feed.launches.get(st.curve)
        h = self.held.get(launch.mint) if launch is not None else None
        if h is None or h.phase != "curve":
            return
        if st.complete:
            h.graduated(st.completed_at or self.clock())
            self.book.put(h.rec)
            return
        sale = h.curve(st.frac * G, st.updated_at)
        if sale is not None:
            self.spawn(self._curve_sale(h, sale))

    async def _curve_sale(self, h: Held, sale: tuple) -> None:
        await self.sleep(max(0.0, sale[1] + self.latency - self.clock()))
        cp = await self._curve_now(h.rec["mint"])
        t = self.clock()
        if cp is None:
            h.selling = False          # unread: the next write or pass decides again
            self.book.note("sale_reads_failed")
            return
        if h.curve_fill(sale, cp.price_sol, cp.complete, t):
            self._closed(h)
        else:
            self.book.put(h.rec)

    async def _pool_pxs(self, mints: list[str]) -> dict[str, float]:
        """The pools' prices now, one request for all of them (a pool not there yet, or unread, is left out)."""
        from ..data.pool_price import canonical_pool

        try:
            got = await self.prices.prices([(m, canonical_pool(m)) for m in mints])
        except Exception as exc:
            log.debug("L99: pools: %s", exc)
            return {}
        return {m: pp.price_sol for m, pp in got.items() if pp is not None and pp.price_sol}

    async def _pool_px(self, mint: str) -> float | None:
        return (await self._pool_pxs([mint])).get(mint)

    async def _pool_sale(self, h: Held, sale: tuple) -> None:
        why, decided, _ = sale
        fill_at = h.tp_fill_at(decided) if why == "tp" else decided + self.latency
        await self.sleep(max(0.0, fill_at - self.clock()))
        px = await self._pool_px(h.rec["mint"])
        while px is None and self.clock() < fill_at + POOL_TRIES_S and h.open:
            await self.sleep(2.0)
            px = await self._pool_px(h.rec["mint"])
        if h.pool_fill(sale, px, self.clock()):
            self._closed(h)

    def _closed(self, h: Held) -> None:
        self.book.put(h.rec)
        self.held.pop(h.rec["mint"], None)
        forget = getattr(self.prices, "forget", None)
        if forget is not None:
            forget(h.rec["mint"])
        log.info("L99: %s: paper sale (%s)", h.rec.get("symbol") or h.rec["mint"][:6], h.rec.get("exit_reason"))

    async def exits_once(self) -> int:
        """The fast pass: the clocks (the 2 h curve stop, the g+302 sale), the pool reads from the graduation to
        g+300 s, and the backstop read of held curves the feed shows quiet. Returns the paper trades open."""
        now = self.clock()
        if not self._restored:
            self.restore(now)
        self._gap_check(now)
        if not self.held:
            return 0
        for h in list(self.held.values()):
            h.rec["watched_at"] = now
            sale = h.clock(now)
            if sale is not None:
                self.spawn(self._curve_sale(h, sale) if h.phase == "curve" else self._pool_sale(h, sale))
        await self._backstop(now)
        pools = [h for h in self.held.values() if h.phase == "pool" and not h.selling
                 and h.g <= now < h.g + TP_BEFORE_S]
        if pools:
            got = await self._pool_pxs([h.rec["mint"] for h in pools])
            t = self.clock()
            for h in pools:
                px = got.get(h.rec["mint"])
                if px is None:
                    continue
                h.rec["pool_reads"] = h.rec.get("pool_reads", 0) + 1
                h.rec.setdefault("pool_first_at", t)
                sale = h.pool(px, t)
                if sale is not None:
                    self.spawn(self._pool_sale(h, sale))
        return len(self.held)

    async def _backstop(self, now: float) -> None:
        if now - self._backstop_at < BACKSTOP_S:
            return
        feed = self.feed
        quiet = []
        for h in self.held.values():
            if h.phase != "curve" or h.selling:
                continue
            st = feed.curves.get(feed.by_mint.get(h.rec["mint"], "")) if feed is not None else None
            if st is None or not self._trusted(st, now):
                quiet.append(h)
        if not quiet:
            return
        self._backstop_at = now
        try:
            got = await self.prices.curve_prices([h.rec["mint"] for h in quiet])
        except Exception as exc:
            log.debug("L99: held curves on-chain: %s", exc)
            self.book.note("backstop_reads_failed")
            return
        t = self.clock()
        for h in quiet:
            cp = got.get(h.rec["mint"])
            if cp is None:
                continue
            if cp.complete:
                h.graduated(t)
                self.book.put(h.rec)
                continue
            sale = h.curve(cp.price_sol, t)
            if sale is not None:
                self.spawn(self._curve_sale(h, sale))

    def flush(self) -> None:
        """At a stop: the open rows with their last watched time, so a quick restart picks them up."""
        for h in self.held.values():
            self.book.put(h.rec)


def quick_pools(rpc):
    """A PoolPriceWatcher of the tests' own that looks for a new pool at every pass: the first seconds after a
    graduation are when the pool's price spikes, and the bot's watcher waits 10 s between its first lookups."""
    from ..data.pool_price import PoolPriceWatcher

    class QuickPools(PoolPriceWatcher):
        def _due(self, mint: str, pool: str, now: float) -> bool:
            v = self.vaults.get(mint)
            return not ((v is not None and v.pool == pool) or self.unsupported.get(mint) == pool)

    return QuickPools(rpc)
