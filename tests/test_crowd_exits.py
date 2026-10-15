"""Crowd-aware entries and exits: BOOST timing, take-profit walls, slippage caps, quiet hours, fade mode."""

import pytest

from memebot.config import Config, ExitConfig
from memebot.constants import PUMP_GRADUATION_MCAP_SOL
from memebot.data.pumpportal import PumpMigration
from memebot.models import Fill, Position, Side, Stage
from memebot.portfolio.exits import crowd_walls_usd, decide_exit, wall_adjusted_gain
from memebot.strategy.base import EvalContext
from memebot.strategy.strategies import CopyTradeStrategy

from .conftest import make_candidate, make_snapshot
from .test_engine import make_engine

NOW = 1_790_000_000.0


def pos(**kw):
    base = dict(mint="M", symbol="M", strategy="migration", stage=Stage.MIGRATED, entry_price_usd=1.0,
                entry_sol=0.1, tokens=100.0, opened_at=NOW - 60, remaining_tokens=100.0, high_price_usd=1.0)
    base.update(kw)
    return Position(**base)


def test_graduation_market_cap_matches_the_curve():
    assert PUMP_GRADUATION_MCAP_SOL == pytest.approx(410.9, abs=0.5)
    walls = crowd_walls_usd(125.0)
    assert 100_000 in walls and 1_000_000 in walls
    assert any(abs(w - 2 * 410.9 * 125) < 100 for w in walls)


def test_wall_adjusted_gain():
    walls = [100_000.0, 500_000.0]
    assert wall_adjusted_gain(100, 52_000, walls, 8, 3) == pytest.approx((97_000 / 52_000 - 1) * 100)
    assert wall_adjusted_gain(100, 45_000, walls, 8, 3) == 100          # target 90k: below the wall, fine
    assert wall_adjusted_gain(100, 60_000, walls, 8, 3) == 100          # target 120k: far above
    assert wall_adjusted_gain(10, 91_000, walls, 8, 3) == pytest.approx(7.0)  # never below 70% of the gain
    assert wall_adjusted_gain(100, None, walls, 8, 3) == 100


def test_take_profit_fires_before_the_wall():
    cfg = ExitConfig(front_run_walls=True)
    p = pos(entry_mcap_usd=52_000)
    assert decide_exit(p, 1.9, cfg, NOW, walls=[100_000.0]).tp_level == 0      # +90% sells under $100k
    assert decide_exit(pos(entry_mcap_usd=52_000), 1.9, ExitConfig(), NOW) is None      # without: waits for 2x


def test_sell_into_boost_window():
    cfg = ExitConfig(sell_into_boost_pct=50)
    assert decide_exit(pos(migrated_at=NOW - 10), 1.0, cfg, NOW) is None             # too early
    d = decide_exit(pos(migrated_at=NOW - 60), 1.0, cfg, NOW)
    assert d.boost and d.sell_fraction == 0.5
    assert decide_exit(pos(migrated_at=NOW - 290), 1.0, cfg, NOW) is None            # buyer about to stop
    assert decide_exit(pos(migrated_at=NOW - 60, boost_sold=True), 1.0, cfg, NOW) is None
    assert decide_exit(pos(migrated_at=NOW - 60), 1.0, ExitConfig(), NOW) is None    # off by default
    late = ExitConfig(sell_into_boost_pct=100, boost_sell_after_s=240)
    assert decide_exit(pos(migrated_at=NOW - 60), 1.0, late, NOW) is None             # waits for minute 4
    assert decide_exit(pos(migrated_at=NOW - 250), 1.0, late, NOW).sell_fraction == 1.0


async def test_held_curve_position_graduates_and_sells_into_boost():
    eng, market, clock = make_engine()
    eng.cfg.exits.sell_into_boost_pct = 40
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    p.stage = Stage.CURVE
    await eng.on_pump_event(PumpMigration(mint=p.mint, signature="sig", pool="pump-amm", ts=clock.now()))
    assert p.stage == Stage.MIGRATED and p.migrated_at == clock.now()
    clock.advance(60)
    await eng.manage_positions_once()
    assert p.boost_sold and p.remaining_tokens == pytest.approx(p.tokens * 0.6, rel=0.01)


async def test_retried_normal_sells_keep_slippage_tight():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    seen = []

    async def failing(req):
        seen.append(req.slippage_bps)
        return Fill(False, Side.SELL, req.mint, error="slippage exceeded")

    eng.executor.sell = failing
    for n in range(7):
        p.failed_sells = n
        await eng._sell(p, 1.0, "stop loss", False, clock.now(), 1.0)
    assert max(seen[:3]) <= eng.cfg.execution.max_normal_slippage_bps
    assert max(seen[3:6]) <= eng.cfg.execution.emergency_slippage_bps
    # a normal sale never goes past the emergency limit, however many tries fail (it reached 9,900 = a 99% loss
    # signed for after 6: live-path audit Oct 15, finding 4); an urgent one stops at max_slippage_bps
    assert seen[6] == eng.cfg.execution.emergency_slippage_bps
    eng._slip_fails[p.mint] = 12
    await eng._sell(p, 1.0, "emergency: crash", True, clock.now(), 1.0)
    assert seen[-1] == eng.cfg.execution.max_slippage_bps == 5000


def test_quiet_hours_raise_the_edge_bar():
    eng, _, _ = make_engine()
    seven_utc = 1_790_000_000 - (1_790_000_000 % 86_400) + 7 * 3600
    noon_utc = seven_utc + 5 * 3600
    assert eng._edge_multiple(seven_utc) == eng.cfg.risk.min_edge_multiple        # off by default
    eng.cfg.risk.quiet_hours_edge_multiple = 4.0
    assert eng._edge_multiple(seven_utc) == 4.0 and eng._edge_multiple(noon_utc) == eng.cfg.risk.min_edge_multiple
    eng.cfg.risk.quiet_hours_utc = [22, 4]                                          # wraps midnight
    assert eng._edge_multiple(seven_utc - 5 * 3600) == 4.0


async def test_fade_mode_blocks_entries_after_tracked_buys():
    eng, market, clock = make_engine()
    ct = eng.cfg.strategies.copytrade
    ct.enabled, ct.mode = True, "fade"
    eng.copy_buys["GOOD"] = {"KOLwallet": clock.now()}
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions() and eng.stats.skipped.get("fade") == 1
    clock.advance(ct.fade_minutes * 60)
    await eng.evaluate_once()
    assert eng.portfolio.open_positions()
    strat = CopyTradeStrategy(ct)
    ctx = EvalContext(cand=make_candidate("X"), snap=make_snapshot("X"), safety=None,
                      score=type("S", (), {"total": 99})(), now=NOW, copy_buyers={"a": NOW, "b": NOW})
    assert strat.evaluate(ctx) is None


def test_migration_entries_wait_for_boost_to_end():
    assert Config().strategies.migration.min_minutes_after_migration >= 6
