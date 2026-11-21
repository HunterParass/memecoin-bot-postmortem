"""Drive the real Engine through the synthetic market in fast virtual time."""

from __future__ import annotations

from dataclasses import dataclass

from ..config import Config
from ..engine import Engine, EngineStats
from ..execution.paper import PaperExecutor
from ..portfolio.store import Store
from ..utils.clock import SimClock
from .report import PerfReport, build_report, trades_from_positions
from .sim import SimMarket


@dataclass
class SimResult:
    report: PerfReport
    stats: EngineStats
    start_equity: float
    end_equity: float
    equity_curve: list[tuple[float, float]]
    engine: Engine


async def run_simulation(
    cfg: Config,
    hours: float = 24.0,
    seed: int = 7,
    step_s: float = 10.0,
    db_path: str = ":memory:",
    migrations_per_hour: float = 12.0,
    trending_per_hour: float = 6.0,
    ml=None,
) -> SimResult:
    clock = SimClock()
    cfg = cfg.model_copy(deep=True)
    cfg.paper.seed = seed
    # the report-only recorders keep the live bot's data, and their loop doesn't run here (strategy/recorders.py)
    cfg.recorders.part1 = False
    st = cfg.strategies
    if not any(s.enabled for s in (st.migration, st.momentum, st.curve, st.copytrade)):
        # The synthetic market has graduations and established tokens but no bonding curves, so the
        # BOOST strategy has nothing to trade here: exercise the migration strategy instead.
        st.migration.enabled = True
    market = SimMarket(cfg, clock, seed=seed, migrations_per_hour=migrations_per_hour,
                       trending_per_hour=trending_per_hour)
    executor = PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False)
    store = Store(db_path)
    engine = Engine(cfg, market, executor, store, clock=clock, ml=ml)
    start_equity = engine.portfolio.equity_sol(market.sol)
    curve: list[tuple[float, float]] = []
    end = clock.now() + hours * 3600
    next_eval = next_pos = next_slow = clock.now()
    eval_every = max(step_s, cfg.discovery.reevaluate_every_s / 2)
    while clock.now() < end:
        market.step(step_s)
        clock.advance(step_s)
        for cand in market.drain_candidates():
            await engine.add_candidate(cand)
        now = clock.now()
        if now >= next_eval:
            await engine.evaluate_once()
            next_eval = now + eval_every
        if now >= next_pos:
            await engine.manage_positions_once()
            next_pos = now + step_s
        if now >= next_slow:
            await engine.update_outcomes_once()
            await engine.update_regime_once()
            eq = await engine.record_equity_once()
            curve.append((now, eq))
            next_slow = now + 300
    end_equity = engine.portfolio.equity_sol(market.sol)
    curve.append((clock.now(), end_equity))
    report = build_report(trades_from_positions(engine.portfolio.closed), [e for _, e in curve])
    return SimResult(report, engine.stats, start_equity, end_equity, curve, engine)
