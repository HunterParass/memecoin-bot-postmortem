"""Two post-graduation measurements on the bot's own coins (Ideas #286, #287), recorded and reported, never traded on:
whether pump.fun's buyback is still running at our sale, and how high each new pool opened (pool_open_x)."""

import argparse
import time
from datetime import datetime, timezone

import pytest

from memebot.config import Config
from memebot.data.pool_price import PoolPrice
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Position, PositionStatus, Stage
from memebot.portfolio.store import Store
from memebot.strategy.boost import GRAD_PRICE_SOL, POOL_OPEN_LATE_S, ShadowBook, position_data
from memebot.utils.clock import SimClock

from .test_boost import NOW, trig
from .test_engine import FakeMarket

SOL_USD = 117.0   # FakeMarket.sol_price


class Pools:
    """On-chain PumpSwap prices (SOL per token, the pool's virtual SOL included)."""

    def __init__(self, px):
        self.px = px

    async def prices(self, items):
        return {m: PoolPrice(self.px[m], 100.0, 1.0) for m, _ in items if m in self.px}

    async def curve_prices(self, mints):
        return {}

    def forget(self, mint):
        pass


def engine(path, clock):
    cfg = Config()
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(str(path)), clock=clock)
    eng.sol_price = SOL_USD
    return eng


def held(eng, mint="OPEN", since=4.0, strategy="boost", entry_x=0.9):
    """A position on its PumpSwap pool, bought at `entry_x` the graduation price; a BOOST one graduated `since` s
    ago."""
    now = eng.clock.now()
    entry = GRAD_PRICE_SOL * entry_x
    p = Position(mint=mint, symbol=mint, strategy=strategy, stage=Stage.MIGRATED, entry_price_usd=entry * SOL_USD,
                 entry_sol=0.05, tokens=0.05 / entry, opened_at=now - 300, pair_address=f"POOL-{mint}",
                 migrated_at=now - since if strategy == "boost" else None)
    eng.portfolio.positions[mint] = p
    return p


async def test_the_first_pool_price_after_graduation_is_kept_through_a_restart_and_the_sale(tmp_path):
    path = tmp_path / "j.db"
    clock = SimClock()
    eng = engine(path, clock)
    p = held(eng, since=4.0)
    other = held(eng, mint="MOM", strategy="momentum", entry_x=1.0)
    pools = Pools({"OPEN": GRAD_PRICE_SOL * 1.3, "MOM": GRAD_PRICE_SOL})
    eng.pool_prices = pools
    await eng.fast_exits_once()
    assert p.pool_open_x == pytest.approx(1.3) and p.pool_open_s == 4.0 and p.is_open
    assert other.pool_open_x is None                                  # BOOST positions only
    [row] = [r for r in eng.store.open_positions() if r["mint"] == "OPEN"]
    assert position_data(row)["pool_open_x"] == pytest.approx(1.3)    # saved at once, not at the next manage pass
    pools.px["OPEN"] = GRAD_PRICE_SOL * 0.8                            # the slide: a later read never replaces it
    clock.advance(6)
    await eng.fast_exits_once()
    assert p.pool_open_x == pytest.approx(1.3) and p.pool_open_s == 4.0
    eng.persist_state()
    eng.store.close()

    clock2 = SimClock(start=clock.now() + 5)                          # restarted 5 s later
    eng2 = engine(path, clock2)
    eng2.restore_state()
    p2 = eng2.portfolio.positions["OPEN"]
    assert p2.pool_open_x == pytest.approx(1.3) and p2.pool_open_s == 4.0
    eng2.pool_prices = Pools({"OPEN": GRAD_PRICE_SOL * 0.7})
    await eng2.fast_exits_once()                                      # the restart's first read isn't the opening
    assert p2.pool_open_x == pytest.approx(1.3) and p2.is_open
    clock2.advance(300)
    await eng2.fast_exits_once()                                      # the 300 s sale: trading is unchanged
    assert not p2.is_open and "sell into BOOST" in p2.exit_reason
    [row] = [r for r in eng2.store.closed_positions() if r["mint"] == "OPEN"]
    assert position_data(row)["pool_open_x"] == pytest.approx(1.3) and position_data(row)["pool_open_s"] == 4.0


async def test_a_pool_read_before_the_sale_clock_moves_back_counts_from_the_real_graduation(tmp_path):
    clock = SimClock()
    eng = engine(tmp_path / "j.db", clock)
    p = held(eng, since=0.0)                     # graduation noticed just now; the indexer already named the pool
    eng.pool_prices = Pools({p.mint: GRAD_PRICE_SOL * 1.2})
    await eng.fast_exits_once()
    assert p.pool_open_s == 0.0
    g = clock.now() - 12                         # pump.fun says the pool opened 12 s before we noticed

    class PumpSwap:
        async def pool(self, mint):
            return {"address": p.pair_address, "timestamp": datetime.fromtimestamp(g, tz=timezone.utc).isoformat()}

    eng.pumpswap = PumpSwap()
    await eng._find_pool(p)
    assert p.migrated_at == pytest.approx(g) and p.pool_open_s == pytest.approx(12.0)


def closed(store, mint, reason, ret_pct, closed_at=NOW - 600, migrated=True, strategy="boost", **fields):
    """A closed paper position as the journal keeps it (positions table, its record in `data`)."""
    p = Position(mint=mint, symbol=mint, strategy=strategy, stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.05,
                 tokens=1000.0, opened_at=closed_at - 1800, remaining_tokens=0.0,
                 realized_sol=0.05 * (1 + ret_pct / 100))
    p.closed_at, p.exit_reason, p.status = closed_at, reason, PositionStatus.CLOSED
    if migrated:
        p.migrated_at = closed_at - 300
    for k, v in fields.items():
        setattr(p, k, v)
    store.upsert_position(p)


def test_the_report_says_whether_the_buyback_was_still_running_at_our_sale():
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    sale = "sell into BOOST buyback (300s after graduation, +5%)"
    for mint, seen in (("A", {"IN_PROGRESS": 8.0}), ("D", {"IN_PROGRESS": 9.0, "COMPLETED": 210.0})):
        st = book.record(trig(mint, ts=NOW - 3600), traded=True)
        book.add_features(st, {"boost_mode_seen": seen})
    closed(store, "A", sale, 5.0, boost_mode="IN_PROGRESS")
    closed(store, "B", sale, -5.0, boost_mode="IN_PROGRESS")
    closed(store, "C", "BOOST sale without a fresh price (301s after graduation)", -9.0)       # never read
    closed(store, "D", "BOOST buyback finished (212s after graduation, -3%)", -3.0, boost_mode="COMPLETED")
    # no shadow twin: the sale followed pump.fun's COMPLETED within seconds, 252 s after graduation
    closed(store, "E", "BOOST buyback finished (252s after graduation, -2%)", -2.0, boost_mode="COMPLETED",
           migrated_at=NOW - 600 - 252)
    closed(store, "F", "BOOST buyback not coming for this coin (61s after graduation, -40%)", -40.0, boost_mode="NONE")
    closed(store, "G", "hybrid exit: 0.95x the graduation price 31s after graduation, under 1.1x (-8%)", -8.0,
           boost_mode="IN_PROGRESS")
    # left out: never graduated, unwatched, too old, another strategy
    closed(store, "H", "time stop (120m, -80%)", -80.0, migrated=False)
    closed(store, "I", sale, 5.0, boost_mode="IN_PROGRESS", asleep_s=600.0)
    closed(store, "J", sale, 5.0, boost_mode="COMPLETED", closed_at=NOW - 8 * 86400)
    closed(store, "K", sale, 5.0, boost_mode="COMPLETED", strategy="migration")
    line = book.buyback_line(store.closed_positions(), NOW)
    assert "buyback at our sale, 7 held coins that graduated (last 7 days)" in line
    assert "at the 300 s sale 2 still IN_PROGRESS, 0 COMPLETED, 1 not read" in line
    assert "sold before it because pump.fun said: COMPLETED 2, NONE 1" in line
    assert "COMPLETED first seen 231 s after graduation (median of 2, 210-252 s; read every 10 s" in line
    assert "1 sold by the hybrid at g+30" in line and "[Sept 26, 12 coins" in line
    assert book.buyback_line([], NOW) is None


def test_the_report_splits_held_coins_by_how_high_their_pool_opened():
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    sale, hyb = "sell into BOOST buyback (300s after graduation, +5%)", "hybrid exit: 0.98x the graduation price 31s"
    closed(store, "H1", sale, 40.0, pool_open_x=1.30, pool_open_s=3.0, hybrid_held=True)
    closed(store, "H2", hyb, -10.0, pool_open_x=1.08, pool_open_s=5.0, hybrid_sell=True)
    closed(store, "H3", sale, 10.0, pool_open_x=1.06, pool_open_s=4.0)          # before the hybrid: not counted
    closed(store, "L1", hyb, -20.0, pool_open_x=0.98, pool_open_s=2.0, hybrid_sell=True)
    closed(store, "L2", hyb, -30.0, pool_open_x=0.90, pool_open_s=6.0, hybrid_sell=True)
    closed(store, "L3", sale, 0.0, pool_open_x=1.00, pool_open_s=4.0, hybrid_held=True)
    closed(store, "LATE", sale, 50.0, pool_open_x=1.10, pool_open_s=POOL_OPEN_LATE_S + 25)   # a restart: the slide
    closed(store, "NOREAD", sale, 5.0)                                           # recorded before pool_open_x
    line = book.pool_open_line(store.closed_positions(), NOW)
    assert "6 held coins, read 4 s after graduation, opened at 1.03x (medians)" in line
    assert "; 1.05x+ 3: +13.3% a trade (typical +10.0%), the hybrid sold 1 of 2" in line
    assert "; under 1.05x 3: -16.7% a trade (typical -20.0%), the hybrid sold 2 of 3" in line
    assert f"1 first read later than {POOL_OPEN_LATE_S:.0f} s left out" in line and "Oct 8 release" in line
    assert book.pool_open_line([], NOW) is None


def test_memebot_report_prints_both_lines(tmp_path, capsys):
    from memebot.cli import cmd_report

    db = tmp_path / "j.db"
    store = Store(str(db))
    book = ShadowBook(Config().strategies.boost, store)
    now = time.time()
    st = book.record(trig("A", ts=now - 3600), traded=True)
    st.exit_ts, st.ret_pct, st.reason, st.graduated_at = now - 600, 5.0, "sold into BOOST", now - 900
    book.add_features(st, {"boost_mode_seen": {"IN_PROGRESS": 8.0}})
    closed(store, "A", "sell into BOOST buyback (300s after graduation, +5%)", 5.0, closed_at=now - 600,
           boost_mode="IN_PROGRESS", pool_open_x=1.12, pool_open_s=3.0)
    weekly = book.weekly_research(now)
    store.close()
    cmd_report(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None))
    out = capsys.readouterr().out
    for text in (out, weekly):
        assert "buyback at our sale, 1 held coins that graduated" in text and "1 still IN_PROGRESS" in text
        assert "pool opening (first pool price after graduation" in text and "1.05x+ 1: +5.0% a trade" in text


async def test_a_pool_price_is_judged_when_it_came_back_not_when_it_was_asked_for(tmp_path):
    """Third outside review (Oct 20): a read asked at g+59 s and answered at g+65 s is past the hybrid's g+60 deadline:
    the coin is kept ("late"), as paper does with no price in time, not judged on a stale clock."""
    clock = SimClock()
    eng = engine(tmp_path / "j.db", clock)
    p = held(eng, since=59.0)

    class SlowPools(Pools):
        async def prices(self, pairs):
            clock.advance(6)                                          # the answer takes 6 s
            return await super().prices(pairs)
    eng.pool_prices = SlowPools({"OPEN": GRAD_PRICE_SOL * 1.0})       # under 1.1x: on time it would be sold
    await eng.fast_exits_once()
    assert p.hybrid_call == "late" and p.is_open and p.hybrid_s == 65.0


def test_the_feed_gap_is_kept_unrounded():
    from memebot.strategy.boost import pace_features, slow_market
    from .test_report_audit_oct11 import shadow
    t = shadow(1, 1.79e9, 5.0)
    t.features.update(pace_features({"g": 10, "launches": 300, "gap_s": 120.04}))
    assert t.features["pace_gap_s"] == 120.04 and not slow_market(t, 40)   # 120.0 would have read as covered
