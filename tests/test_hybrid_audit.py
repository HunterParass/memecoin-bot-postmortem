"""Audit of the g+30 hybrid exit (Ideas #265, research/ROUND3.md 23) in the live loop, Oct 10.

The research judges each coin once, on its PumpSwap price at g+30 against 1.1x the nominal graduation price, and sells
it then (filled ~3 s later) or holds it to the 300 s sale. These tests drive the engine as it runs in paper mode
(`memebot set exit_overrides.boost.boost_hybrid_at_s=30`)."""

from memebot.data.pool_price import PoolPrice
from memebot.models import Fill, MarketSnapshot, Position, Side, Stage
from memebot.strategy.boost import GRAD_PRICE_SOL

from .test_engine import make_engine

SOL_USD = 117.0   # FakeMarket.sol_price


def hybrid_engine():
    eng, market, clock = make_engine()
    eng.cfg.exit_overrides.boost = {"boost_hybrid_at_s": 30.0}   # what `memebot set` writes
    ex = eng.cfg.exits_for("boost")
    assert ex.boost_hybrid_at_s == 30.0 and ex.boost_hybrid_hold_x == 1.1 and ex.sell_into_boost_pct == 100.0
    eng.sol_price = SOL_USD
    return eng, market, clock


def graduated(eng, clock, mint="HYB", since=31.0):
    """A BOOST position bought at 0.9x on the curve whose coin graduated `since` seconds ago."""
    now = clock.now()
    entry = GRAD_PRICE_SOL * 0.9
    p = Position(mint=mint, symbol=mint, strategy="boost", stage=Stage.MIGRATED, entry_price_usd=entry * SOL_USD,
                 entry_sol=0.05, tokens=0.05 / entry, opened_at=now - 300, migrated_at=now - since)
    eng.portfolio.positions[mint] = p
    return p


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


async def test_the_hybrid_does_not_judge_a_graduated_coin_on_a_lagging_bonding_curve_quote():
    """Until the new pool is known (pump.fun's pool lookup slow or rate-limited, DexScreener not yet indexing the
    PumpSwap pair) the position is priced by the indexer, which can still quote the finished bonding curve. The engine
    already knows that quote isn't the pool (engine.py: curve_quote, the pair address is not taken), but the hybrid
    reads its price as the pool's: the curve ends at the graduation price, so every such coin reads ~1.0x and is sold
    at g+30, whatever the pool is doing (here a coin at 1.5x in its pool, which the research holds to the 300 s sale)."""
    eng, market, clock = hybrid_engine()
    p = graduated(eng, clock, since=31.0)

    async def lagging_curve_quote(mints, enrich=True):
        px = GRAD_PRICE_SOL * 1.0            # the curve's last price: where every curve ends
        return {m: MarketSnapshot(mint=m, ts=clock.now(), price_sol=px, price_usd=px * SOL_USD, liquidity_usd=30_000,
                                  dex_id="pumpfun", pair_address="TheBondingCurve", sol_price_usd=SOL_USD,
                                  sources=["dexscreener"]) for m in mints}

    market.snapshots = lagging_curve_quote
    await eng.manage_positions_once()
    assert p.pair_address is None                       # the engine knows the quote isn't the pool...
    assert p.is_open, f"sold on the bonding curve's last price: {p.exit_reason}"   # ...the hybrid doesn't
    assert not p.hybrid_held                            # and no verdict either way: it waits for a pool price
    p.pair_address = "ThePumpSwapPool"                  # the pool turns up a few seconds later, the coin at 1.5x
    eng.pool_prices = Pools({p.mint: GRAD_PRICE_SOL * 1.5})
    clock.advance(4)
    await eng.fast_exits_once()
    assert p.is_open and p.hybrid_held                  # kept for the 300 s sale, as the research would


async def test_a_failed_hybrid_sale_is_retried_not_judged_again():
    """The research judges once at g+30. A hybrid sale that fails to land (paper: fail_rate 4%) is retried 10 s later,
    but the retry runs the hybrid's test again on the new price: a slider that ticks over 1.1x by then is marked
    hybrid_held and kept to the 300 s sale instead of sold."""
    eng, market, clock = hybrid_engine()
    p = graduated(eng, clock, since=31.0)
    p.pair_address = "ThePumpSwapPool"
    pools = Pools({p.mint: GRAD_PRICE_SOL * 0.98})
    eng.pool_prices = pools
    paper_sell = eng.executor.sell
    tries = []

    async def lands_second_time(req):
        tries.append(req.reason)
        if len(tries) == 1:
            return Fill(False, Side.SELL, req.mint, error="simulated: tx failed to land", simulated=True)
        return await paper_sell(req)

    eng.executor.sell = lands_second_time
    await eng.fast_exits_once()                          # g+31: 0.98x, under 1.1x: the hybrid sells...
    assert len(tries) == 1 and "hybrid exit" in tries[0] and p.is_open   # ...and the transaction fails
    pools.px[p.mint] = GRAD_PRICE_SOL * 1.12             # a buy lifts it over the line before the retry
    clock.advance(10)
    await eng.fast_exits_once()                          # g+41: the retry
    assert not p.is_open, f"judged again on the retry and kept (hybrid_held={p.hybrid_held}, {len(tries)} sell tries)"
    assert "hybrid exit" in (p.exit_reason or "")


def test_a_coin_first_seen_long_after_g30_is_left_to_the_normal_sale_and_a_sell_verdict_survives_a_restart(tmp_path):
    """A bot that was off (or had no pool price) across the moment the research measured doesn't judge the coin on
    whatever price comes first: it keeps the normal 300 s sale. And the "sell" verdict is saved, like hybrid_held."""
    from memebot.config import Config
    from memebot.engine import Engine
    from memebot.portfolio.exits import HYBRID_LATE_S, decide_exit
    from memebot.portfolio.store import Store
    from memebot.utils.clock import SimClock

    from .test_engine import FakeMarket
    from .test_reconcile import FakeLive

    eng, market, clock = hybrid_engine()
    ex = eng.cfg.exits_for("boost")
    late = graduated(eng, clock, mint="LATE", since=30.0 + HYBRID_LATE_S + 5)
    snap = MarketSnapshot(mint="LATE", ts=clock.now(), price_sol=GRAD_PRICE_SOL * 0.9, price_usd=1.0, dex_id="pumpswap")
    assert decide_exit(late, 1.0, ex, clock.now(), snap) is None and late.hybrid_held

    path = tmp_path / "j.db"
    store = Store(path)
    p = Position(mint="SOLD", symbol="sold", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0,
                 entry_sol=0.05, tokens=1000.0, opened_at=1.0, remaining_tokens=1000.0, migrated_at=2.0)
    p.hybrid_sell = True
    store.upsert_position(p)
    store.close()
    clock2 = SimClock()
    eng2 = Engine(Config(), FakeMarket(clock2), FakeLive(), Store(path), clock=clock2)
    eng2.restore_state()
    assert eng2.portfolio.positions["SOLD"].hybrid_sell is True
