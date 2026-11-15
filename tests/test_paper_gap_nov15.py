"""The paper wallet against the shadow book on the same scripted coin (Nov 15, research/PAPER_GAP_NOV15.md): the
bot's own loops (Engine, PaperExecutor, the exits) on one side, the shadow book's replay (replay_variant, the hybrid
scorers) on the other, from the same made-up prices. Fakes only, no network.

1. On the same coin paper is never harsher than the book: it pays ~2 points less in costs, whatever the coin does.
2. The bug found: a pool that showed up more than ~50 s after the curve completed was never looked up again, so every
   paper sale failed for lack of a price and the position was written off at zero 30 minutes later."""

import asyncio

import pytest

from memebot.config import Config, ShadowVariant
from memebot.constants import PUMP_CURVE_K, SOL_MINT, TOKEN_PROGRAM
from memebot.data.pool_price import CurvePrice, PoolPrice, PoolPriceWatcher, canonical_pool
from memebot.data.solana_rpc import derive_ata
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import GRAD_PRICE_SOL, BoostScanner, ShadowBook, SideCosts, hybrid_on_path, replay_variant
from memebot.utils.clock import SimClock

from .test_boost import NOW, FakeScanApi, coin
from .test_engine import FakeMarket
from .test_exit_speed import pumpswap_pool_account, token_acc
from .test_onchain_discovery_oct26 import new_mint

T0 = NOW - NOW % 60   # a minute boundary: the shadow's candles start here
G = T0 + 400.0        # the graduation
SIZE = 0.07           # the size the shadow book's costs are computed for


def climb(t):
    """70% of the graduation price at T0, 86% at T0+100, graduating at G."""
    s = t - T0
    return 0.70 + 0.16 * s / 100 if s <= 100 else min(0.995, 0.86 + 0.135 * (s - 100) / 300)


def dies(t):
    """87% at T0+100, then bleeding to 15% within 20 minutes: held to the 2 h curve time stop."""
    s = t - T0
    return 0.70 + 0.17 * s / 100 if s <= 100 else max(0.15, 0.87 - 0.72 * (s - 100) / 1200)


def slider(s):
    """The pool of a coin the hybrid sells: 0.97x the graduation price at g+30, sliding."""
    return 1.03 - 0.06 * s / 30 if s <= 30 else 0.97 - 0.09 * min(s - 30, 296) / 296


def runner(s):
    """The pool of a coin the hybrid keeps: 1.2x at g+30, 2.5x at the 300 s sale."""
    return 1.03 + 0.17 * s / 30 if s <= 30 else 1.2 + 1.3 * min(s - 30, 296) / 296


class World:
    """The chain as the bot reads it: the curve at frac(t) until `g`, then the pool at x(seconds since g), the
    buyback agent burning supply every 11.3 s."""

    def __init__(self, clock, frac, g, x):
        self.clock, self.frac, self.g, self.x = clock, frac, g, x

    def price_sol(self, t):
        return (self.x(t - self.g) if self.g is not None and t >= self.g else self.frac(t)) * GRAD_PRICE_SOL

    async def curve_prices(self, mints):
        t = self.clock.now()
        done = self.g is not None and t >= self.g
        p = (1.0 if done else self.frac(t)) * GRAD_PRICE_SOL
        return {m: CurvePrice(p, (PUMP_CURVE_K * p) ** 0.5, done) for m in mints}

    def burns(self, t):
        s = min(t, self.g + 326.0) - (self.g + 2.0)
        return int(max(0.0, s) // 11.3) + (1 if s >= 0 else 0)

    async def prices(self, items):
        t = self.clock.now()
        if self.g is None or t < self.g + 3.0:
            return {}
        n = self.burns(t)
        return {m: PoolPrice(self.price_sol(t), 100.0, 2e8 - n * 1000.0, 17.0, 10**15 - n * 10**9) for m, _ in items}

    async def mint_problems(self, mints):
        return {m: None for m in mints}

    def forget(self, mint):
        pass


def paper_engine(size_sol=SIZE):
    """The default rule and exits, paper's default slippage and latency; no failed-order lottery (its own test)."""
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.seed = 0.0, 1
    cfg.risk.starting_balance_sol = 10.0
    cfg.risk.min_position_sol = cfg.risk.max_position_sol = size_sol
    clock = SimClock(start=T0)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock), Store(":memory:"),
                 clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    ex = cfg.exits_for("boost")
    eng.shadow = ShadowBook(cfg.strategies.boost, costs=CostModel(cfg.execution), stop_pct=ex.stop_loss_pct,
                            exit_after_s=ex.boost_sell_after_s, curve_time_stop_s=ex.time_stop_minutes * 60,
                            hybrid_at_s=ex.boost_hybrid_at_s, hybrid_hold_x=ex.boost_hybrid_hold_x)
    eng.sol_price = 150.0

    async def no_snapshots(mints, enrich=True):   # the indexers know nothing the chain doesn't: on-chain prices only
        return {}
    eng.market.snapshots = no_snapshots
    return eng


async def run_bot(eng, mint, frac, g, until):
    """The scanner every 5 s and the fast exit loop every 2 s, as the running bot paces them."""
    clock = eng.clock
    eng.boost_api = FakeScanApi([])
    next_scan = next_fast = T0
    while clock.now() < T0 + until and not eng.portfolio.closed:
        now = clock.now()
        if now >= next_scan:
            next_scan += 5.0
            eng.boost_api.coins = [coin(mint, frac=frac(now), now=now)] if g is None or now < g else []
            await eng.boost_once()
        if clock.now() >= next_fast:
            next_fast += 2.0
            await eng.manage_positions_once()
            await eng.fast_exits_once()
            for _ in range(5):
                await asyncio.sleep(0)
        clock.advance(max(0.0, min(next_scan, next_fast) - clock.now()) or 0.5)
    for _ in range(20):
        await asyncio.sleep(0)
    return eng.portfolio.closed[0] if eng.portfolio.closed else None


def shadow_result(eng, st, world, until):
    """The shadow book's result for the same coin under the bot's exits: 1-minute candles for the entry and the
    fixed sale, the 1-second path for the hybrid (policy_once's best case)."""
    secs = [world.price_sol(T0 + s) for s in range(int(until))]
    candles = [(T0 + m, secs[m], max(secs[m:m + 60]), min(secs[m:m + 60]), secs[min(m + 59, len(secs) - 1)])
               for m in range(0, int(until), 60)]
    book = eng.shadow.costs
    r = replay_variant(st.ts, st.price_sol, st.frac, st.features, ShadowVariant(), candles, world.g, T0 + until + 9e4,
                       book, 100.0, 300.0, 7200.0, with_exit=True, default_entry_frac=0.85, entry_on_close=True)
    ret = r["ret"]
    if world.g is not None and r["exit_ts"] >= world.g + 30:
        ret = hybrid_on_path({"t0": T0, "path": [[s, p] for s, p in enumerate(secs)]}, world.g, ret, 30.0, 1.1, 300.0,
                             book.fixed_pct)[0]
    return ret, r


@pytest.mark.parametrize("name,frac,g,x,until,exit_reason", [
    ("slider", climb, G, slider, 800, "hybrid exit"),
    ("runner", climb, G, runner, 800, "sell into BOOST buyback, after the agent's buy"),
    ("never graduates", dies, None, None, 7500, "time stop"),
])
async def test_on_the_same_coin_paper_is_not_harsher_than_the_shadow_book(name, frac, g, x, until, exit_reason):
    eng = paper_engine()
    mint, _ = new_mint()
    world = eng.pool_prices = World(eng.clock, frac, g, x)
    pos = await run_bot(eng, mint, frac, g, until)
    assert pos is not None and pos.exit_reason.startswith(exit_reason), pos and pos.exit_reason
    st = eng.shadow.trades[0]
    assert st.decision.startswith("bought")
    shadow, r = shadow_result(eng, st, world, until)
    paper = (pos.realized_sol - pos.entry_sol) / pos.entry_sol * 100
    # the same coin, the same exits: both buy near 87% (the look at +15 s; the open after the first minute that
    # closed at 85%) and sell at the same moments. What is left is the cost model: the book charges ~6 points a round
    # trip at 0.07 SOL (2% + 1% slippage padding), paper ~4 (its 0.2-0.8% random slippage a side)
    assert 0.85 <= st.features["buy_fill_frac"] <= 0.90 and 0.85 <= r["entry_px"] / GRAD_PRICE_SOL <= 0.90
    ratio = (1 + paper / 100) / (1 + shadow / 100)
    assert 1.005 <= ratio <= 1.04, (name, paper, shadow)
    book = SideCosts.from_model(CostModel(eng.cfg.execution), SIZE, 150.0, eng.cfg.strategies.boost.priority_fee_sol)
    assert 5.5 <= book.round_trip_pct <= 6.5


class LatePoolRpc:
    """The node's parsed accounts for the coin's canonical pool: all null until `appears` (the migration landed
    late), then a PumpSwap pool at the world's price."""

    def __init__(self, world, mint, appears):
        self.world, self.mint, self.appears, self.calls = world, mint, appears, 0
        self.pool = canonical_pool(mint)

    async def get_multiple_accounts_parsed(self, addrs):
        self.calls += 1
        t = self.world.clock.now()
        if t < self.appears:
            return [None for _ in addrs]
        base = 2e8
        index = {self.pool: pumpswap_pool_account(17.0),
                 derive_ata(self.pool, self.mint, TOKEN_PROGRAM): token_acc(self.mint, self.pool, base),
                 derive_ata(self.pool, SOL_MINT, TOKEN_PROGRAM): token_acc(SOL_MINT, self.pool,
                                                                          self.world.price_sol(t) * base - 17.0),
                 self.mint: {"data": {"parsed": {"type": "mint",
                                                 "info": {"supply": str(10**15 - self.world.burns(t) * 10**9)}}}}}
        return [index.get(a) for a in addrs]


@pytest.mark.parametrize("late_s", [30.0, 90.0, 200.0])
async def test_a_pool_that_shows_up_late_is_still_priced_and_sold_not_written_off(late_s):
    """The curve completes at G; the pool's accounts read null for `late_s` more (the migration landed late, or the
    node lagged). The watcher gave up after 6 lookups (~50 s) for good: no pool price, the hybrid never judged the
    coin, every paper sale failed with "no pool price" and the position was written off at zero after 30 minutes
    (a +160% coin booked as -100%). Now it keeps looking every NULL_SLOW_RETRY_S and the normal sale happens."""
    eng = paper_engine()
    mint, _ = new_mint()
    world = World(eng.clock, climb, G, runner)
    rpc = LatePoolRpc(world, mint, G + late_s)
    watcher = PoolPriceWatcher(rpc, clock=eng.clock.now)
    watcher.curve_prices, watcher.mint_problems = world.curve_prices, world.mint_problems
    eng.pool_prices = watcher
    pos = await run_bot(eng, mint, climb, G, 400 + 2400)
    assert pos is not None
    assert not pos.exit_reason.startswith("unsellable") and pos.failed_sells == 0, pos.exit_reason
    assert pos.exit_reason.startswith("sell into BOOST buyback") and G + 294 <= pos.closed_at <= G + 310
    assert pos.realized_sol > 2 * pos.entry_sol                       # the runner's gain, not a total loss
    assert pos.hybrid_call == ("hold" if late_s <= 30 else "late")    # no pool price by g+60: kept, as before
    assert rpc.calls < 80                                             # and never a lookup every pass
