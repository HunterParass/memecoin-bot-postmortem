"""Nov 15 (the owner's "A"; research/PAPER_TESTS_NOV15.md): paper test L99, the late-curve rule on the 5-s look.

- the rule (`judge`, `Held`) against the auditor's frozen research code on synthetic coins (offline parity), and on
  the old history when QLAB_DATA is set (the auditor's 601 discovery trades);
- the live driver on a fake feed and fake prices: fills, failed fills, sales, timings, gaps, restarts;
- the read: mechanism only before it is due, the verdict once, through the read-once registry;
- BOOST untouched: the fingerprint, and a driver that holds no executor.
"""

import importlib.util
import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from memebot import today
from memebot.config import Config
from memebot.data.curve_feed import CurveFeed, CurveState, Launch
from memebot.data.pool_price import CurvePrice, PoolPrice
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.portfolio.store import Store
from memebot.strategy import late_curve as lc
from memebot.strategy import paper_tests as pt
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
import l99_parity  # noqa: E402
import paper_test_read  # noqa: E402

G = pt.G
DAYTIME = 1_794_744_000.0     # 2026-11-15 12:00 UTC
NIGHT = DAYTIME - 10 * 3600   # 02:00 UTC


def aud_late():
    spec = importlib.util.spec_from_file_location("aud_late_for_tests", ROOT / "research/quant/auditor/aud_late.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeLab:
    """qlab's fills and costs, without its data."""

    G, LATENCY_S, POOL_AFTER_S = G, 2.0, 900.0

    @staticmethod
    def price_at(ts, px, t):
        i = int(np.searchsorted(ts, t, side="right")) - 1
        return None if i < 0 else float(px[i])

    def fill_curve(self, ts, px, decision_ts, g):
        t = decision_ts + self.LATENCY_S
        return None if g is not None and t >= g else self.price_at(ts, px, t)

    @staticmethod
    def net(entry_px, exit_px, venue="amm"):
        return pt.net(entry_px, exit_px, venue)

    @staticmethod
    def check_entry(coin, entry_ts):
        assert entry_ts >= coin["seen_ts"]


class Row:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def research_trade(eng, lab, ts, px, g, pool, seen, t60):
    """One coin through aud_late's own functions, as its day_trades chains them."""
    r = Row(mint="m", seen_ts=seen, t60=t60, g=float("nan") if g is None else g)
    e = eng.entry(lab, r, ts, px)
    if e is None:
        return None
    look, fill = e
    if int(((look + lab.LATENCY_S) % 86400) // 3600) in eng.SKIP_HOURS:
        return None
    if fill is None:
        return {"failed": True}
    cx = eng.curve_exit(lab, r, ts, px, look, fill)
    if cx is not None:
        return {"entry_ts": look + 2, "exit_ts": cx[1], "ret": lab.net(fill, cx[2], "curve"), "why": cx[0]}
    out = None if pool is None else eng.pool_exit(lab, g, fill, pool[0], pool[1])
    if out is None or out[2] is None:
        return {"unpriced": True}
    return {"entry_ts": look + 2, "exit_ts": out[1], "ret": lab.net(fill, out[2], "amm"), "why": out[0]}


def synthetic_coin(rng):
    """A curve that climbs to about 99%, lingers there, then graduates, crashes or stalls; and its pool. Whole-second
    trade times, as the chain's are."""
    night = rng.random() < 0.1
    seen = (NIGHT if night else DAYTIME) + float(rng.integers(0, 600)) * 5
    t60 = seen - float(rng.integers(1, 6))
    t, ts, xs = t60, [], []
    for x in np.linspace(0.6, rng.uniform(0.93, 0.985), int(rng.integers(3, 30))):       # the climb
        ts.append(t)
        xs.append(x)
        t += float(rng.integers(0, 4))
    gap = float(rng.choice([1, 3, 20, 200]))
    for _ in range(int(rng.integers(1, 25))):                                             # at the top
        t += float(rng.integers(0, int(gap) + 1))
        ts.append(t)
        xs.append(rng.uniform(0.97, 1.02))
    kind, g = rng.random(), None
    if kind < 0.55:
        g = t + float(rng.integers(0, 25))
    elif kind < 0.8:                                                                      # a crash
        for x in np.linspace(xs[-1], rng.uniform(0.5, 0.85), int(rng.integers(2, 12))):
            t += float(rng.integers(0, 30))
            ts.append(t)
            xs.append(x)
        if rng.random() < 0.3:
            g = t + float(rng.integers(0, 3))
    else:                                                                                 # a stall
        for _ in range(int(rng.integers(0, 6))):
            t += float(rng.integers(600, 4000))
            ts.append(t)
            xs.append(rng.uniform(0.82, 0.98))
    ts, px = np.array(ts), np.array(xs) * G
    pool = None
    if g is not None and rng.random() < 0.95:
        m = int(rng.integers(1, 200))
        first = g + (rng.uniform(0, 5) if rng.random() < 0.9 else rng.uniform(250, 400))
        pts = np.sort(first + rng.uniform(0, 600, m))
        ppx = G * np.clip(rng.uniform(0.8, 1.9) + np.cumsum(rng.normal(0, 0.06, m)), 0.2, 4.0)
        pool = (pts, ppx)
    return ts, px, g, pool, seen, t60


def test_the_costs_are_the_audited_ones_and_frozen():
    c = pt.costs()
    assert c["buy_pct"] == pytest.approx(1.3666666666666667) and c["sell_amm_pct"] == pytest.approx(1.3322851769131305)
    assert c["sell_curve_pct"] == pytest.approx(1.3666666666666667)
    assert c["fixed_pct"] == pytest.approx(0.3142857142857143)
    assert c["buy_pct"] + c["sell_amm_pct"] + c["fixed_pct"] == pytest.approx(3.013, abs=0.001)
    assert pt.net(1.0, 1.0, "amm") == pytest.approx(((1 - .013666666666666667) * (1 - .013322851769131305) - 1) * 100
                                                    - c["fixed_pct"])
    assert pt.STAKE_SOL == 0.07 and pt.FAILED_TX_PCT == 0.15


def test_the_rule_constants_are_the_auditors():
    eng = aud_late()
    assert (lc.X_LO, lc.X_HI, lc.WAIT_S, lc.DROP, lc.TP) == (eng.X_LO, eng.X_HI, eng.WAIT_S, eng.DROP, eng.TP)
    assert (lc.TP_BEFORE_S, lc.SALE_S, lc.MAX_AGE_S) == (eng.TP_BEFORE_S, eng.SALE_S, eng.MAX_AGE_S)
    assert list(lc.SKIP_HOURS) == list(eng.SKIP_HOURS) and pt.FAILED_TX_PCT == eng.FAILED_TX_PCT
    assert (l99_parity.POLL_S, l99_parity.LAG_S, pt.LATENCY_S) == (eng.POLL_S, eng.LAG_S, 2.0)


def test_judge():
    assert lc.judge(0.95 * G, False, DAYTIME) is None
    assert lc.judge(1.02 * G, False, DAYTIME) is None
    assert lc.judge(0.99 * G, False, DAYTIME) == "buy" and lc.judge(1.01 * G, False, DAYTIME) == "buy"
    assert lc.judge(1.0 * G, True, DAYTIME) == "gone"
    assert lc.judge(1.0 * G, False, NIGHT) == "night"
    midnight = DAYTIME + 12 * 3600
    assert lc.judge(1.0 * G, False, midnight - 1) == "night"      # the fill, 2 s later, lands after 00:00
    assert lc.judge(1.0 * G, False, midnight - 3) == "buy"
    assert lc.judge(1.0 * G, False, midnight + 6 * 3600 - 3) == "night"
    assert lc.judge(1.0 * G, False, midnight + 6 * 3600 - 2) == "buy"


def test_the_live_rule_reproduces_the_research_on_synthetic_coins():
    eng, lab = aud_late(), FakeLab()
    rng = np.random.default_rng(404)
    seen = {"trade": 0, "failed": 0, "none": 0, "unpriced": 0, "drop": 0, "stop": 0, "tp": 0, "sale302": 0}
    for _ in range(1500):
        ts, px, g, pool, t0, t60 = synthetic_coin(rng)
        ref = research_trade(eng, lab, ts, px, g, pool, t0, t60)
        rec = l99_parity.replay_coin(ts, px, g, pool, t0, lc.window_end(t60, t0))
        if ref is None:
            assert rec is None
            seen["none"] += 1
        elif ref.get("failed"):
            assert rec is not None and rec.get("failed")
            seen["failed"] += 1
        elif ref.get("unpriced"):
            assert rec["status"] == pt.UNPRICED
            seen["unpriced"] += 1
        else:
            assert rec["status"] == pt.CLOSED and rec["exit_reason"] == ref["why"]
            assert rec["fill_at"] == ref["entry_ts"] and rec["exit_at"] == pytest.approx(ref["exit_ts"], abs=1e-9)
            assert rec["ret"] == pytest.approx(ref["ret"], abs=1e-9)
            seen["trade"] += 1
            seen[ref["why"]] += 1
    assert min(seen.values()) >= 5, seen       # every branch of the rule was exercised


@pytest.mark.skipif(not os.environ.get("QLAB_DATA") or not Path(os.environ.get("QLAB_DATA", "")).exists(),
                    reason="the old history isn't here (set QLAB_DATA to ClaudeBot-data): ~4 min")
def test_the_live_rule_reproduces_the_auditors_601_discovery_trades():
    r = l99_parity.compare()
    r.pop("live_rows")
    assert r["ref"] == 601 and r["live"] == 601 and r["matched"] == 601, r
    assert r["max_ts_gap"] <= l99_parity.TOL_TS and r["max_ret_gap"] <= l99_parity.TOL_RET
    assert not r["missing"] and not r["extra"] and r["why_differs"] == 0


# ------------------------------------------------------------------------------------------- the live driver


class Clock:
    def __init__(self, t=DAYTIME):
        self.t = t

    def __call__(self):
        return self.t

    async def sleep(self, s):
        self.t += max(0.0, s)


class FakePrices:
    def __init__(self):
        self.curves, self.pools, self.calls = {}, {}, []

    async def curve_prices(self, mints):
        self.calls.append(("curve", tuple(mints)))
        return {m: self.curves[m] for m in mints if m in self.curves}

    async def prices(self, items):
        self.calls.append(("pool", tuple(m for m, _ in items)))
        return {m: PoolPrice(self.pools[m], 80.0, 1.0) for m, _ in items if m in self.pools}

    def forget(self, mint):
        pass


def cp(x, complete=False, fee=0):
    return CurvePrice(x * G, x * 80.0, complete, fee)      # the reserves move with the price, as a curve's do


MINT = "So11111111111111111111111111111111111111112"   # any valid address: canonical_pool derives from it


class Rig:
    def __init__(self, t=DAYTIME):
        self.clock = Clock(t)
        self.store = Store(":memory:")
        self.feed = CurveFeed("ws://none", clock=self.clock)
        self.feed.connected_at = self.feed.last_write_at = t - 1
        self.prices = FakePrices()
        self.jobs = []
        self.over_budget = False
        self.test = self.driver()

    def driver(self, **kw):
        kw.setdefault("started_at", self.clock() - 3600)    # long up: every 60% time is known
        return lc.LateCurve(pt.Book(self.store, "l99"), self.feed, self.prices, clock=self.clock,
                            sleep=self.clock.sleep, spawn=self.jobs.append, tight=lambda: self.over_budget, **kw)

    def write(self, mint, x, complete=False, fee=0, created=None, curve=None):
        curve = curve or "curve-" + mint
        now = self.clock()
        st = self.feed.curves.get(curve)
        if st is None:
            st = self.feed.curves[curve] = CurveState(curve, now, x)
            self.feed.launches[curve] = Launch(mint, created if created is not None else now - 600, mint[:4])
            self.feed.by_mint[mint] = curve
        st.frac, st.complete, st.fee_bps, st.updated_at, st.v_sol = x, complete, fee, now, x * 80.0
        st.slot += 1
        if complete:
            st.completed_at = now
        self.feed.last_write_at = now
        for fn in self.feed.listeners:
            fn(st)
        return st

    async def sight(self, mint=MINT, x=0.7, **kw):
        """The coin's first sight: a look finds it at 60%+; 5 s pass."""
        self.write(mint, x, **kw)
        await self.test.look_once()
        self.clock.t += 5
        self.feed.last_write_at = self.clock.t

    async def run_jobs(self):
        while self.jobs:
            await self.jobs.pop(0)

    def row(self, mint=MINT):
        return {r["mint"]: r for r in self.store.paper_test_rows("l99")}[mint]


async def bought(rig, x=0.995):
    await rig.sight()
    rig.write(MINT, x)
    rig.prices.curves[MINT] = cp(x + 0.002)
    assert await rig.test.look_once() == 1
    await rig.run_jobs()
    return rig.row()


async def test_a_look_at_99_buys_on_paper_and_fills_two_seconds_later_at_the_chains_price():
    rig = Rig()
    rig.write("low" + MINT[3:], 0.90)
    r = await bought(rig)
    assert r["status"] == pt.OPEN and r["fill_px"] == pytest.approx(0.997 * G)
    assert r["look_at"] == DAYTIME + 5 and r["fill_at"] == pytest.approx(DAYTIME + 7.0) and r["size_sol"] == 0.07
    assert r["seen_at"] == DAYTIME and r["t60"] == DAYTIME
    assert r["decided_at"] >= r["look_at"] and r["state_age_s"] == 0.0
    assert len(rig.store.paper_test_rows("l99")) == 1          # the coin at 90% wasn't judged
    assert await rig.test.look_once() == 0                     # judged once
    assert rig.store.kv_get("paper_test_l99")["start"] == DAYTIME


async def test_the_universe_is_the_research_rules():
    rig = Rig()
    rig.write(MINT, 1.0)                                    # first seen already at 99%
    rig.prices.curves[MINT] = cp(1.0)
    assert await rig.test.look_once() == 0 and not rig.jobs  # the first-sight look never buys
    rig.clock.t += 5
    rig.feed.last_write_at = rig.clock.t
    assert await rig.test.look_once() == 0 and not rig.jobs  # nor a later look, without a trade since first sight
    rig.write("low" + MINT[3:], 0.5)                        # never seen at 60%: not in the universe
    rig.write("low" + MINT[3:], 1.0)
    assert await rig.test.look_once() == 0                  # (this look is its first sight)
    rig.write(MINT, 1.005)                                  # a trade at 99% after first sight
    rig.clock.t += 5
    rig.feed.last_write_at = rig.clock.t
    assert await rig.test.look_once() == 1 and len(rig.jobs) == 1
    await rig.run_jobs()
    assert lc.window_end(100.0, 104.0) == 100.0 + 7200.0 and lc.SIGHT_X == 0.60

    rig = Rig()
    await rig.sight()
    rig.clock.t += lc.WAIT_S                                # 2 h after its trigger: no longer watched
    rig.write(MINT, 1.0)
    rig.clock.t += 5
    rig.feed.last_write_at = rig.clock.t
    assert await rig.test.look_once() == 0 and not rig.jobs and not rig.store.paper_test_rows("l99")
    rig.clock.t += 120
    rig.feed.last_write_at = rig.clock.t
    await rig.test.look_once()
    assert MINT not in rig.test.sights and MINT in rig.test.judged


async def test_a_curve_that_completed_before_the_fill_is_a_failed_buy_with_its_fee():
    rig = Rig()
    await rig.sight()
    rig.write(MINT, 1.0)
    rig.prices.curves[MINT] = cp(1.0, complete=True)
    await rig.test.look_once()
    await rig.run_jobs()
    r = rig.row()
    assert r["status"] == pt.FAILED and r["fee_pct"] == 0.15 and "fill_px" not in r and not rig.test.held


async def test_night_fee_age_and_a_completed_curve_are_never_bought():
    rig = Rig(NIGHT)
    await rig.sight()
    rig.write(MINT, 1.0)
    await rig.test.look_once()
    assert rig.row()["status"] == "skipped: night" and not rig.jobs
    rig = Rig()
    rig.write(MINT, 0.7)
    rig.write("old" + MINT[3:], 0.7, created=DAYTIME - 13 * 3600)
    await rig.sight("done" + MINT[4:])
    rig.write(MINT, 1.0, fee=150)
    rig.write("old" + MINT[3:], 1.0)
    rig.write("done" + MINT[4:], 1.0, complete=True)
    assert await rig.test.look_once() == 2 and not rig.jobs
    rows = {r["mint"]: r["status"] for r in rig.store.paper_test_rows("l99")}
    assert rows == {MINT: "skipped: creator fee", "old" + MINT[3:]: "skipped: older than 12 h"}


async def test_a_quiet_curve_is_read_on_chain_before_it_is_judged():
    rig = Rig()
    await rig.sight()
    rig.write(MINT, 1.0)
    rig.clock.t += 120                      # no write for two minutes: the scanner's own rows have dropped it
    rig.feed.last_write_at = rig.clock.t
    rig.prices.curves[MINT] = cp(0.93)      # ...and it fell meanwhile
    assert await rig.test.look_once() == 0 and ("curve", (MINT,)) in rig.prices.calls
    rig.prices.curves[MINT] = cp(0.992)
    rig.clock.t += 5
    rig.feed.last_write_at = rig.clock.t
    assert await rig.test.look_once() == 0 and len(rig.prices.calls) == 1     # read once a minute at most
    rig.clock.t += 60
    rig.feed.last_write_at = rig.clock.t
    assert await rig.test.look_once() == 1
    await rig.run_jobs()
    assert rig.row()["status"] == pt.OPEN and rig.row()["look_x"] == pytest.approx(0.992)


async def test_a_drop_of_20_percent_sells_on_the_curve():
    rig = Rig()
    r = await bought(rig)
    rig.clock.t += 5
    rig.write(MINT, 0.85)
    assert not rig.jobs
    rig.write(MINT, 0.79)
    rig.prices.curves[MINT] = cp(0.78)
    await rig.run_jobs()
    r = rig.row()
    assert r["status"] == pt.CLOSED and r["exit_reason"] == "drop" and r["venue"] == "curve"
    assert r["exit_px"] == pytest.approx(0.78 * G) and r["exit_at"] - r["exit_decided_at"] == pytest.approx(2.0)
    assert r["ret"] == pytest.approx(pt.net(0.997 * G, 0.78 * G, "curve")) and not rig.test.held


async def test_the_pool_take_profit_and_the_sale_at_302():
    rig = Rig()
    await bought(rig)
    rig.clock.t += 10
    rig.write(MINT, 1.0, complete=True)
    g = rig.clock.t
    assert rig.row()["g"] == g
    rig.clock.t += 2
    assert await rig.test.exits_once() == 1 and not rig.jobs       # no pool yet: nothing to act on
    rig.prices.pools[MINT] = 1.5 * G
    rig.clock.t += 2
    await rig.test.exits_once()
    assert not rig.jobs
    rig.prices.pools[MINT] = 1.75 * G
    rig.clock.t += 2
    await rig.test.exits_once()
    rig.prices.pools[MINT] = 1.6 * G                                # the price when the sale's path completes
    await rig.run_jobs()
    r = rig.row()
    assert r["status"] == pt.CLOSED and r["exit_reason"] == "tp" and r["venue"] == "amm"
    assert r["exit_px"] == pytest.approx(1.6 * G) and r["exit_at"] == pytest.approx(g + 8.0)
    assert r["ret"] == pytest.approx(pt.net(0.997 * G, 1.6 * G, "amm"))

    rig = Rig()
    await bought(rig)
    rig.clock.t += 10
    rig.write(MINT, 1.0, complete=True)
    g = rig.clock.t
    rig.prices.pools[MINT] = 1.2 * G
    rig.clock.t = g + 299
    await rig.test.exits_once()
    assert not rig.jobs
    rig.clock.t = g + 300.5
    await rig.test.exits_once()
    rig.prices.pools[MINT] = 1.9 * G                               # 1.7x after g+300 is no take-profit
    await rig.run_jobs()
    r = rig.row()
    assert r["exit_reason"] == "sale302" and r["exit_at"] == pytest.approx(g + 302.0) and r["status"] == pt.CLOSED


async def test_a_graduation_voids_a_curve_sale_and_a_coin_stuck_two_hours_is_sold_on_the_curve():
    rig = Rig()
    await bought(rig)
    rig.clock.t += 5
    rig.write(MINT, 0.7)
    rig.prices.curves[MINT] = cp(1.0, complete=True)               # completed in the sale's 2 s
    await rig.run_jobs()
    assert rig.row()["status"] == pt.OPEN and rig.test.held[MINT].phase == "pool"

    rig = Rig()
    r = await bought(rig)
    rig.clock.t = r["look_at"] + lc.WAIT_S + 1
    rig.feed.last_write_at = rig.clock.t
    rig.test._last_pass = rig.clock.t - 2
    rig.prices.curves[MINT] = cp(0.9)
    await rig.test.exits_once()
    await rig.run_jobs()
    r = rig.row()
    assert r["exit_reason"] == "stop" and r["venue"] == "curve" and r["exit_px"] == pytest.approx(0.9 * G)


async def test_no_pool_price_is_unpriced_and_a_stall_is_unwatched_neither_is_scored():
    rig = Rig()
    await bought(rig)
    rig.clock.t += 10
    rig.write(MINT, 1.0, complete=True)
    rig.clock.t += 301
    rig.test._last_pass = rig.clock.t - 2
    await rig.test.exits_once()
    await rig.run_jobs()
    assert rig.row()["status"] == pt.UNPRICED and "ret" not in rig.row()

    rig = Rig()
    await bought(rig)
    await rig.test.exits_once()
    rig.clock.t += 45                                               # the PC slept
    await rig.test.exits_once()
    assert rig.row()["status"] == pt.UNWATCHED and not rig.test.held


async def test_a_restart_keeps_the_judged_coins_and_drops_trades_it_didnt_watch():
    rig = Rig()
    await bought(rig)
    await rig.test.exits_once()
    rig.test.flush()
    again = rig.driver()
    rig.clock.t += 10
    again.restore(rig.clock.t)
    assert MINT in again.judged and again.held[MINT].fill_px == pytest.approx(0.997 * G)
    later = rig.driver()
    rig.clock.t += 600
    later.restore(rig.clock.t)
    assert not later.held and rig.row()["status"] == pt.UNWATCHED
    assert rig.store.kv_get("paper_test_l99")["start"] == DAYTIME    # the start is recorded once
    rig.clock.t += 3 * pt.DAY                                        # long after the memory of it is gone
    fresh = rig.driver()
    rig.feed.connected_at = rig.feed.last_write_at = rig.clock.t
    rig.write(MINT, 0.9)
    assert MINT not in fresh.judged and await fresh.look_once() == 0
    rig.clock.t += 5
    rig.write(MINT, 1.0)
    assert await fresh.look_once() == 0 and MINT in fresh.judged
    assert rig.row()["status"] == pt.UNWATCHED and not rig.jobs      # its row is never replaced


async def test_an_open_or_buying_row_of_any_age_is_closed_as_unwatched_at_a_restart():
    rig = Rig()
    book = pt.Book(rig.store, "l99")
    old = DAYTIME - 9 * pt.DAY
    book.put({"mint": "old-open", "ts": old, "look_at": old, "status": pt.OPEN, "fill_at": old + 2, "fill_px": G})
    book.put({"mint": "old-buying", "ts": old, "look_at": old, "status": pt.BUYING, "decided_at": old})
    await rig.test.look_once()
    rows = {r["mint"]: r for r in rig.store.paper_test_rows("l99")}
    assert rows["old-open"]["status"] == pt.UNWATCHED and rows["old-buying"]["status"] == pt.UNWATCHED
    assert not rig.test.held and "old-open" not in rig.test.judged      # too old to matter for "judged once"
    w = pt.window(list(rows.values()), old - 1, DAYTIME)
    assert w["open"] == 0                                               # nothing left to hold up the read


async def test_the_feeds_own_reread_is_not_a_trade():
    rig = Rig()
    rig.write(MINT, 1.0)
    await rig.test.look_once()                              # first sight, at 99%
    rig.clock.t += 5
    st = rig.feed.curves["curve-" + MINT]
    st.updated_at = rig.feed.last_write_at = rig.clock.t    # a reconnect's re-read: the same reserves, a new time
    assert await rig.test.look_once() == 0 and not rig.jobs
    rig.write(MINT, 1.004)                                  # a real trade: the reserves moved
    rig.prices.curves[MINT] = cp(1.004)
    assert await rig.test.look_once() == 1 and len(rig.jobs) == 1
    await rig.run_jobs()


async def test_a_curve_already_past_60_when_the_bot_started_is_skipped_as_t60_unknown():
    rig = Rig()
    rig.test = rig.driver(started_at=DAYTIME)               # just started
    rig.write(MINT, 0.8)                                    # first seen already past 60%
    rig.write("new" + MINT[3:], 0.4)                        # seen below 60% first: its 60% time will be known
    rig.write("new" + MINT[3:], 0.7)
    await rig.test.look_once()
    rig.clock.t += 5
    rig.write(MINT, 1.0)
    rig.write("new" + MINT[3:], 1.0)
    rig.prices.curves["new" + MINT[3:]] = cp(1.0)
    assert await rig.test.look_once() == 2 and len(rig.jobs) == 1
    await rig.run_jobs()
    rows = {r["mint"]: r for r in rig.store.paper_test_rows("l99")}
    assert rows[MINT]["status"] == "skipped: t60 unknown" and rows[MINT]["t60_known"] is False
    assert rows["new" + MINT[3:]]["status"] == pt.OPEN and rows["new" + MINT[3:]]["t60_known"] is True
    late = Rig()
    late.test = late.driver(started_at=DAYTIME - lc.START_GRACE_S - 1)
    late.write(MINT, 0.8)                                   # jumped to 80% in one slot, well after the start
    await late.test.look_once()
    assert late.test.sights[MINT][3] is True


async def test_over_the_rpc_budget_no_new_paper_buy_is_made_and_it_is_counted():
    rig = Rig()
    await rig.sight()
    rig.over_budget = True
    rig.write(MINT, 1.0)
    assert await rig.test.look_once() == 1 and not rig.jobs
    assert rig.row()["status"] == "skipped: rpc budget"
    rig.store.kv_set("usage_month", {"budget": 1_000_000, "projected": 1_200_000})
    assert lc.LateCurve(pt.Book(rig.store, "l99"), rig.feed, rig.prices).tight() is True
    rig.store.kv_set("usage_month", {"budget": 1_000_000, "projected": 900_000})
    assert lc.LateCurve(pt.Book(rig.store, "l99"), rig.feed, rig.prices).tight() is False
    rig.store.event("usage", "x", data={"billed": {"rpc:paper_tests getMultipleAccounts": 3210.0, "rpc getSlot": 9}},
                    ts=DAYTIME)
    (line,) = pt.doctor_lines(rig.store, Config(), DAYTIME + 60)
    assert "its RPC credits in the last 24 h: 3,210" in line[1]


async def test_a_sale_that_raises_is_logged_and_decided_again_and_the_rows_carry_their_slots():
    rig = Rig()
    r = await bought(rig)
    assert r["state_slot"] == 2 and "fill_slot" in r
    rig.clock.t += 10
    rig.write(MINT, 1.0, complete=True)
    assert rig.row()["g_src"] == "feed" and rig.row()["g_slot"] == 3
    g = rig.clock.t
    rig.prices.pools[MINT] = 1.8 * G
    rig.clock.t += 2
    await rig.test.exits_once()
    h = rig.test.held[MINT]

    async def boom(mint):
        raise RuntimeError("boom")
    rig.test._pool_px, real = boom, rig.test._pool_px
    await rig.run_jobs()
    assert h.selling is False and rig.row()["status"] == pt.OPEN
    assert rig.store.kv_get("paper_test_l99")["sale_errors"] == 1
    rig.test._pool_px = real
    rig.prices.last_slot = 777
    rig.clock.t += 2
    await rig.test.exits_once()
    await rig.run_jobs()
    r = rig.row()
    assert r["status"] == pt.CLOSED and r["exit_slot"] == 777 and r["exit_seen_slot"] == 777 and r["g"] == g
    assert (lc.LOOK_S, lc.PASS_S, lc.SIGHT_X) == (5.0, 2.0, 0.60)


def curve_data(x, complete=False, fee=0):
    """A bonding-curve account as the chain holds it, at x of the graduation price on the standard curve."""
    import base64
    import struct

    from memebot.constants import PUMP_CURVE_K

    v_sol = (PUMP_CURVE_K * x * G) ** 0.5
    raw = bytearray(123)
    struct.pack_into("<5Q", raw, 8, int(PUMP_CURVE_K / v_sol * 1e6), int(v_sol * 1e9), 1, 1, 10**15)
    raw[48] = int(complete)
    struct.pack_into("<Q", raw, 115, fee)
    return base64.b64encode(bytes(raw)).decode()


async def test_the_real_feed_drives_it_write_by_write():
    from memebot.data.pool_price import bonding_curve_address

    rig = Rig()
    curve = bonding_curve_address(MINT)
    rig.feed._add_launch(curve, Launch(MINT, DAYTIME - 600, "COIN"))

    def write(x, **kw):
        rig.feed.on_write(curve, curve_data(x, **kw), slot=1000 + int(rig.clock.t - DAYTIME), now=rig.clock.t)

    write(0.5)
    write(0.65)
    assert rig.test._t60[curve] == DAYTIME
    await rig.test.look_once()                               # first sight
    assert rig.test.sights[MINT][:2] == (DAYTIME, DAYTIME) and rig.test.sights[MINT][3] is True
    rig.clock.t += 5
    write(0.995)
    rig.prices.curves[MINT] = cp(0.996)
    assert await rig.test.look_once() == 1
    await rig.run_jobs()
    r = rig.row()
    assert r["status"] == pt.OPEN and r["state_slot"] == 1005 and r["look_x"] == pytest.approx(0.995, abs=1e-4)
    rig.clock.t += 3
    write(0.75)                                              # 20% under the fill: the listener decides the sale
    rig.prices.curves[MINT] = cp(0.74)
    assert len(rig.jobs) == 1
    await rig.run_jobs()
    r = rig.row()
    assert r["status"] == pt.CLOSED and r["venue"] == "curve" and r["exit_seen_slot"] == 1010

    rig2 = Rig()
    rig2.feed._add_launch(curve, Launch(MINT, DAYTIME - 600, "COIN"))
    rig2.feed.on_write(curve, curve_data(0.7), 5, rig2.clock.t)
    await rig2.test.look_once()
    rig2.clock.t += 5
    rig2.feed.on_write(curve, curve_data(1.0, fee=250), 6, rig2.clock.t)
    await rig2.test.look_once()
    assert rig2.row()["status"] == "skipped: creator fee" and rig2.row()["fee_bps"] == 250


async def test_quick_pools_looks_every_pass_keeps_the_slot_and_backs_off_after_a_429():
    from memebot.utils.http import ApiError

    class Rpc:
        def __init__(self):
            self.n, self.fail = 0, False

        async def call(self, method, params=None):
            self.n += 1
            if self.fail:
                raise ApiError("HTTP 429", status=429)
            return {"context": {"slot": 4242}, "value": [None]}

    t = [100.0]
    rpc = Rpc()
    pools = lc.quick_pools(rpc, clock=lambda: t[0])
    pools.misses["m"] = ("p", 9, 0.0)
    assert pools._due("m", "p", 0.0) is True                 # the bot's watcher would wait; this one looks again
    assert await pools.curve_prices([MINT]) == {} and pools.last_slot == 4242 and rpc.n == 1
    rpc.fail = True
    with pytest.raises(ApiError):
        await pools.curve_prices([MINT])
    rpc.fail = False
    with pytest.raises(RuntimeError, match="backing off"):
        await pools.curve_prices([MINT])
    assert rpc.n == 2                                        # nothing was asked during the backoff
    t[0] += lc.RATE_LIMIT_BACKOFF_S
    assert await pools.curve_prices([MINT]) == {} and rpc.n == 3


def test_the_driver_cannot_trade():
    src = (ROOT / "memebot/strategy/late_curve.py").read_text() + (ROOT / "memebot/strategy/paper_tests.py").read_text()
    for word in ("executor", "Keypair", "send_transaction", "sendTransaction", "sign(", "wallet_balance",
                 "portfolio", "try_enter"):
        assert word not in src.replace("no executor", "").replace("holds no executor", ""), word


# ------------------------------------------------------------------------------------------------ the read


def closed_row(i, t, ret, status=pt.CLOSED):
    r = {"mint": f"m{i}", "ts": t, "look_at": t, "decided_at": t + 0.01, "status": status, "fill_at": t + 2.0,
         "fill_px": G, "state_age_s": 0.4}
    if status == pt.CLOSED:
        r.update(ret=ret, exit_reason="sale302", exit_at=t + 320, exit_decided_at=t + 318, exit_px=G, venue="amm")
    return r


def test_the_window_reads_at_150_closed_or_at_60_days():
    start = DAYTIME
    rows = [closed_row(i, start + i * 600, 5.0) for i in range(149)]
    w = pt.window(rows, start, start + 5 * pt.DAY)
    assert not w["due"] and w["closed"] == 149
    rows.append(closed_row(200, start + 200 * 600, 5.0))
    rows.append(closed_row(150, start + 150 * 600, 0.0, pt.OPEN))    # bought before the 150th, still open
    assert not pt.window(rows, start, start + 5 * pt.DAY)["due"]
    rows[-1] = closed_row(150, start + 150 * 600, 7.0)
    rows.append(closed_row(201, start + 201 * 600, 99.0))            # the 152nd: after the read
    w = pt.window(rows, start, start + 5 * pt.DAY)
    assert w["due"] and len(w["read"]) == 150 and max(r["ret"] for r in w["read"]) == 7.0
    few = rows[:20]
    assert not pt.window(few, start, start + 59 * pt.DAY)["due"]
    w = pt.window(few, start, start + 60 * pt.DAY)
    assert w["due"] and pt.verdict(w)[0] == "INSUFFICIENT"


def test_the_verdict_is_the_registered_rule():
    start = DAYTIME
    rng = np.random.default_rng(1)
    good = [closed_row(i, start + i * 3000, float(x)) for i, x in enumerate(rng.normal(6, 10, 150))]
    v, lines = pt.verdict(pt.window(good, start, start + 9 * pt.DAY))
    assert v == "GO, reaches +3%" and any("P(mean <= 0) = 0.000" in x for x in lines)
    small = [closed_row(i, start + i * 3000, float(x)) for i, x in enumerate(rng.normal(1.5, 4, 150))]
    assert pt.verdict(pt.window(small, start, start + 9 * pt.DAY))[0] == "GO, under +3%"
    jackpot = [closed_row(i, start + i * 3000, -1.0) for i in range(149)] + [closed_row(149, start + 149 * 3000, 900.0)]
    v, _ = pt.verdict(pt.window(jackpot, start, start + 9 * pt.DAY))
    assert v == "NO GO"                                              # one coin made the mean: without it, a loss
    bad = [closed_row(i, start + i * 3000, float(x)) for i, x in enumerate(rng.normal(-2, 10, 150))]
    assert pt.verdict(pt.window(bad, start, start + 9 * pt.DAY))[0] == "NO GO"


def test_failed_buys_cost_their_fee_in_the_score_as_the_conservative_book():
    t = DAYTIME
    trades = [closed_row(0, t, 10.0), closed_row(1, t + 60, 0.0), closed_row(2, t + pt.DAY, 4.0)]
    failed = [{"ts": t + 5, "status": pt.FAILED}, {"ts": t + 6, "status": pt.FAILED},
              {"ts": t + 3 * pt.DAY, "status": pt.FAILED}]
    rows = pt.with_failed_fees(trades, failed)
    assert [round(r["ret"], 4) for r in rows] == [9.85, -0.15, 4.0, -0.15]
    assert len({r["day"] for r in rows}) == 3


def test_evaluate_is_qlabs():
    qdir = str(ROOT / "research" / "quant")
    sys.path.insert(0, qdir)
    try:
        import qlab
    finally:
        sys.path.remove(qdir)
    rng = np.random.default_rng(3)
    rows = [{"day": f"2026-11-{1 + i % 20:02d}", "ret": float(x)} for i, x in enumerate(rng.normal(2, 30, 300))]
    a, b = pt.evaluate(rows), qlab.evaluate(rows)
    for k in ("n", "days", "mean", "median", "mean_wo_top1pct", "lo90", "hi90", "p_mean_le_0", "weeks_up", "weeks"):
        assert a[k] == b[k], k


def test_before_the_read_only_mechanism_is_shown(tmp_path, capsys):
    db = tmp_path / "j.db"
    store = Store(db)
    book = pt.Book(store, "l99")
    book.start(DAYTIME)
    secret = 12.3456789
    for i in range(40):
        book.put(closed_row(i, DAYTIME + i * 600, secret))
    book.put({"mint": "f", "ts": DAYTIME + 5, "look_at": DAYTIME + 5, "status": pt.FAILED, "fee_pct": 0.15})
    book.put({"mint": "n", "ts": DAYTIME + 6, "look_at": DAYTIME + 6, "status": "skipped: night"})
    for i, why in enumerate(("tp", "drop", "stop", "tp")):     # how many took profit or were stopped is a win count
        book.put(dict(closed_row(100 + i, DAYTIME + 30_000 + i, secret), exit_reason=why))
    store.conn.close()
    cfgp = tmp_path / "config.yaml"
    cfgp.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    assert paper_test_read.main(["l99", "--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "bought 44" in out and "failed buys (the curve completed first) 1" in out and "skipped: night 1" in out
    assert "reads at 150 closed trades (44 so far)" in out and "VERDICT" not in out and "open 0, closed 44;" in out
    for leak in ("12.3", "12.4", "mean", "median ", "%", "win", "tp", "drop", "stop", "sale302", "reason"):
        assert leak not in out.replace("win count", ""), leak
    store = Store(db)
    (doctor,) = pt.doctor_lines(store, Config(), DAYTIME + 40_000)
    store.conn.close()
    for leak in ("12.3", "mean", "%", "tp", "drop", "stop", "sale302"):
        assert leak not in doctor[1], leak
    assert not (tmp_path / "l99_test_verdict.json").exists()


def test_the_read_is_taken_once(tmp_path, capsys, monkeypatch):
    db = tmp_path / "j.db"
    store = Store(db)
    book = pt.Book(store, "l99")
    book.start(DAYTIME)
    rng = np.random.default_rng(5)
    for i, x in enumerate(rng.normal(6, 10, 150)):
        book.put(dict(closed_row(i, DAYTIME + i * 3000, float(x)), exit_reason="tp" if i % 3 == 0 else "sale302"))
    book.put(closed_row(900, DAYTIME + 4000, 0.0, pt.UNPRICED))
    store.conn.close()
    cfgp = tmp_path / "config.yaml"
    cfgp.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    assert paper_test_read.main(["l99", "--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "VERDICT: GO, reaches +3%" in out and "its first 150 closed trades" in out
    assert "sales by reason: sale302 100, tp 50" in out          # the reasons come with the read, not before
    assert "reported only: with the 1 unpriced graduates counted at -100%" in out
    import registry
    kept = registry.first(tmp_path / "l99_test_verdict.json", "L99")
    assert kept["verdict"] == "GO, reaches +3%" and kept["trades"] == 150
    store = Store(db)
    for i in range(150, 300):                                       # everything after it lost: the verdict stands
        pt.Book(store, "l99").put(closed_row(i, DAYTIME + i * 3000, -50.0))
    store.conn.close()
    assert paper_test_read.main(["l99", "--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "THE L99 VERDICT (first read" in out and "GO, reaches +3%" in out and "NO GO" not in out
    assert "-50" not in out and "closed 300" in out


# -------------------------------------------------------------------------------- the bot around it, BOOST apart


def test_boosts_fingerprint_and_the_flag():
    from memebot.strategy import boost
    from memebot.strategy.certify import policy_fingerprint

    cfg = Config()
    assert policy_fingerprint(cfg, boost.FILL_MODEL) == "1eef0f8e"
    assert cfg.paper_tests.l99 is True
    cfg.paper_tests.l99 = False
    assert policy_fingerprint(cfg, boost.FILL_MODEL) == "1eef0f8e"


async def test_the_engine_runs_the_paper_tests_in_their_own_loops_and_boost_never_sees_them():
    cfg = Config()
    clock = SimClock(DAYTIME)
    store = Store(":memory:")
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 store, clock=clock)
    assert eng.paper_tests == [] and await eng.paper_tests_look_once() == 0
    rig = Rig()
    rig.test.book = pt.Book(store, "l99")
    eng.paper_tests.append(rig.test)
    cash = eng.portfolio.cash_sol
    await rig.sight()
    rig.write(MINT, 1.0)
    rig.prices.curves[MINT] = cp(1.0)
    assert await eng.paper_tests_look_once() == 1
    await rig.run_jobs()
    assert await eng.paper_tests_exits_once() == 1
    assert store.paper_test_rows("l99")[0]["status"] == pt.OPEN
    assert eng.portfolio.cash_sol == cash and not eng.portfolio.positions and not store.open_positions()
    assert store.query("SELECT COUNT(*) n FROM trades")[0]["n"] == 0

    class Broken:
        name = "x"

        async def look_once(self):
            raise RuntimeError("boom")

        async def exits_once(self):
            raise RuntimeError("boom")

        def flush(self):
            raise RuntimeError("boom")
    eng.paper_tests.insert(0, Broken())
    assert await eng.paper_tests_look_once() == 0 and await eng.paper_tests_exits_once() == 1
    eng.offline_since = clock.now()
    assert await eng.paper_tests_exits_once() == 0


def test_the_tests_calendar_and_the_commands_list_l99():
    from memebot.notify.telegram_bot import RESEARCH

    assert today.RECORDS["l99"] == (pt.VERDICT_FILES["l99"], pt.TESTS["l99"])
    assert today.COMMANDS["l99"] == "/research l99"
    assert RESEARCH["l99"] == [["research/paper_test_read.py", "l99", "--config", "{config}"]]
    store = Store(":memory:")
    assert today.paper_statuses(store, DAYTIME) == []                # not started: not listed
    book = pt.Book(store, "l99")
    book.start(DAYTIME)
    for i in range(30):
        book.put(closed_row(i, DAYTIME + i * 600, 1.0))
    (s,) = today.paper_statuses(store, DAYTIME + 3 * pt.DAY)
    assert (s.name, s.state, s.command) == ("l99", "NOT YET", "/research l99")
    assert s.note == "30 of 150 closed trades, day 4 of 60" and s.when.startswith("~")
    (s,) = today.paper_statuses(store, DAYTIME + 61 * pt.DAY)
    assert s.state == "READY" and s.eta == 0.0
    assert math.isfinite(pt.status("l99", [], DAYTIME, DAYTIME + 1)[3])


def test_the_cli_has_the_subcommand(tmp_path, capsys):
    from memebot.cli import main

    db = tmp_path / "j.db"
    Store(db).conn.close()
    cfgp = tmp_path / "config.yaml"
    cfgp.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    assert main(["--config", str(cfgp), "l99"]) == 0
    assert "L99: not started yet" in capsys.readouterr().out
