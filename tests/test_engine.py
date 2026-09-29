"""End-to-end engine tests with a scripted fake market."""

import pytest

from memebot.analysis.safety import SafetyInputs, evaluate_safety
from memebot.backtest.runner import run_simulation
from memebot.config import Config
from memebot.data.jupiter import parse_token
from memebot.data.solana_rpc import parse_mint_account
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Stage
from memebot.portfolio.store import Store
from memebot.utils.clock import SimClock

from .conftest import load_fixture, make_candidate, make_snapshot


class FakeMarket:
    def __init__(self, clock, safe=True):
        self.clock = clock
        self.safe = safe
        self.price = 0.0001
        self.liquidity = 80_000.0

    async def snapshots(self, mints, enrich=True):
        return {m: make_snapshot(m, now=self.clock.now(), price_usd=self.price, liquidity_usd=self.liquidity,
                                 pair_created_at=self.clock.now() - 5 * 3600) for m in mints}

    async def sol_price(self):
        return 117.0

    async def sol_change_24h(self):
        return 0.0

    async def pretrade_check(self, cand, snap, size_sol=None):
        self.last_pretrade_size = size_sol
        return True, ""

    async def safety(self, cand, snap, flow):
        mi = parse_mint_account(cand.mint, load_fixture("mint_clean.json"))
        if not self.safe:
            mi.freeze_authority = "Evil"
        inp = SafetyInputs(mint=cand.mint, stage=cand.stage, mint_info=mi,
                           jup=parse_token(load_fixture("jupiter_token.json")[0]), sell_route_ok=True)
        return evaluate_safety(inp, Config().safety)


def make_engine(safe=True):
    cfg = Config()
    cfg.strategies.momentum.enabled = True  # off by default; these tests trade established tokens through it
    cfg.strategies.migration.enabled = True  # likewise
    cfg.strategies.boost.enabled = False
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    clock = SimClock()
    market = FakeMarket(clock, safe)
    ex = PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False)
    return Engine(cfg, market, ex, Store(":memory:"), clock=clock), market, clock


async def test_engine_buys_after_confirmation_then_takes_profit_and_trails_out():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD", Stage.ESTABLISHED))
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()  # first signal only confirms
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    assert p.strategy == "momentum"
    cash_after_buy = eng.portfolio.cash_sol
    assert cash_after_buy < 5.0

    market.price *= 2.2  # doubled: first take-profit sells half
    clock.advance(10)
    await eng.manage_positions_once()
    assert 0 in p.tp_levels_hit
    assert p.remaining_tokens == pytest.approx(p.tokens * 0.5, rel=0.01)

    market.price *= 0.7  # falls through the trailing stop
    clock.advance(10)
    await eng.manage_positions_once()
    assert not eng.portfolio.open_positions()
    closed = eng.portfolio.closed[0]
    assert closed.realized_sol > closed.entry_sol  # profitable overall
    assert eng.store.query("SELECT COUNT(*) n FROM trades WHERE success=1")[0]["n"] == 3


async def test_engine_rejects_unsafe_token_and_stops_watching():
    eng, market, clock = make_engine(safe=False)
    await eng.add_candidate(make_candidate("BAD", Stage.ESTABLISHED))
    await eng.evaluate_once()
    assert "BAD" not in eng.watchlist  # freeze authority is permanent: dropped
    assert eng.stats.safety_rejects == 1
    row = eng.store.query("SELECT decision FROM evaluations WHERE mint='BAD'")[0]
    assert "freeze authority" in row["decision"]


async def test_engine_stop_loss_blacklists_after_emergency():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("RUG", Stage.ESTABLISHED))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert eng.portfolio.open_positions()
    market.liquidity = 10_000  # liquidity pulled
    market.price *= 0.9
    clock.advance(10)
    await eng.manage_positions_once()
    assert not eng.portfolio.open_positions()
    assert "RUG" in eng.risk.state.blacklist


async def test_engine_kill_switch_blocks_new_trades():
    eng, market, clock = make_engine()
    eng.risk.ignore_pauses = False                 # as with real money (or risk.paper_ignores_pauses: false)
    eng.risk.state.kill_switch = True
    eng.risk.state.kill_reason = "test"
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()


async def test_paper_trades_through_the_kill_switch_and_says_real_money_would_stop():
    eng, market, clock = make_engine()
    assert eng.risk.ignore_pauses                  # paper, risk.paper_ignores_pauses on by default
    eng.risk.state.peak_equity = eng.portfolio.cash_sol * 2          # a 50% drawdown
    msgs = eng.risk.update_equity(eng.portfolio.cash_sol, clock.now())
    assert eng.risk.state.kill_switch and "paper keeps trading" in msgs[0]
    assert eng.risk.pause(clock.now()).startswith("kill switch")
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert "GOOD" in eng.portfolio.positions


async def test_engine_state_persists_and_restores():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    eng.persist_state()
    eng2 = Engine(eng.cfg, market, eng.executor, eng.store, clock=clock)
    eng2.restore_state()
    assert "GOOD" in eng2.portfolio.positions
    assert eng2.portfolio.cash_sol == pytest.approx(eng.portfolio.cash_sol)


async def test_simulation_runs_and_is_deterministic():
    a = await run_simulation(Config(), hours=3, seed=3)
    b = await run_simulation(Config(), hours=3, seed=3)
    assert a.end_equity == pytest.approx(b.end_equity)
    assert a.stats.candidates > 10
    assert a.stats.evaluations > 0
    # the risk layer must keep the loss above the kill-switch floor (plus gap slippage)
    assert a.end_equity > a.start_equity * 0.6


async def test_losing_strategy_is_auto_paused_and_persisted():
    eng, market, clock = make_engine()
    eng.cfg.risk.strategy_review_trades = 5
    for i in range(5):
        await eng._review_strategy("momentum", -0.05, clock.now())
    assert "momentum" in eng.paused_strategies
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()  # paused strategy can't open trades
    eng.persist_state()
    assert "momentum" in eng.store.kv_get("paused_strategies")


async def test_winning_strategy_not_paused():
    eng, market, clock = make_engine()
    eng.cfg.risk.strategy_review_trades = 5
    for pnl in (0.3, -0.05, 0.2, -0.05, -0.05):
        await eng._review_strategy("migration", pnl, clock.now())
    assert "migration" not in eng.paused_strategies
