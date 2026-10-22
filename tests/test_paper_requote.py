"""Outside review, finding 4 (Oct 15): paper slept for its latency, then filled at the price from before the sleep, so
a coin falling while the order was on its way cost paper nothing. The engine now reads the coin's price again (the
curve or the pool on-chain) and paper fills against that."""

from types import SimpleNamespace

import pytest

from memebot.config import Config
from memebot.data.pool_price import CurvePrice
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import OrderRequest, Position, Side, Stage
from memebot.portfolio.store import Store
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket


def paper():
    cfg = Config()
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    return PaperExecutor(cfg.paper, cfg.execution, clock=SimClock(), sleep_for_latency=False)


def req(side, stage=Stage.MIGRATED, price=1.0):
    return OrderRequest(mint="M", side=side, stage=stage, sol_amount=0.05 if side == Side.BUY else None,
                        token_amount=1000.0 if side == Side.SELL else None, slippage_bps=5000,
                        reference_price_usd=price, liquidity_usd=1e9, sol_price_usd=150.0)


async def test_paper_fills_at_the_price_read_after_its_latency():
    ex = paper()
    base = await ex.sell(req(Side.SELL))

    reads = iter((1.0, 0.8, 1.0, 0.8))

    async def fell(r):                            # read as the order is built, then after its latency:
        return next(reads)                        # the coin fell 20% while the order was on its way
    ex.requote = fell
    moved = await ex.sell(req(Side.SELL))
    assert moved.price_usd == pytest.approx(base.price_usd * 0.8) and moved.sol_amount < base.sol_amount
    bought = await ex.buy(req(Side.BUY))
    assert bought.price_usd == pytest.approx(0.8, rel=0.02)

    async def broken(r):
        raise RuntimeError("rpc down")
    ex.requote = broken                         # live can't trade without the chain either: no fill at an old price
    for side in (Side.SELL, Side.BUY):          # (live-path audit Oct 15, finding 10)
        f = await getattr(ex, side.value)(req(side))
        assert not f.success and "price unavailable" in f.error
    ex.requote = None                           # no reader at all: the decision's price
    assert (await ex.sell(req(Side.SELL))).price_usd == pytest.approx(base.price_usd)


class Reader:
    def __init__(self, curve=None, pool=None):
        self.curve, self.pool = curve, pool

    async def curve_prices(self, mints):
        return {m: self.curve for m in mints} if self.curve else {}

    async def prices(self, items):
        return {m: SimpleNamespace(price_sol=self.pool) for m, _ in items} if self.pool else {}


async def test_the_engine_reads_the_curve_or_the_pool_again():
    clock = SimClock()
    eng = Engine(Config(), FakeMarket(clock), paper(), Store(":memory:"), clock=clock)
    assert eng.executor.requote == eng._paper_requote
    eng.sol_price = 150.0
    assert await eng._paper_requote(req(Side.BUY, Stage.CURVE)) is None          # no on-chain reader: the decision's
    eng.pool_prices = Reader(curve=CurvePrice(2e-8, 80.0, False))
    assert await eng._paper_requote(req(Side.BUY, Stage.CURVE)) == pytest.approx(2e-8 * 150)
    eng.pool_prices = Reader(curve=CurvePrice(2e-8, 115.0, True))                # graduated meanwhile:
    with pytest.raises(LookupError, match="completed before the fill"):           # a buy can't fill (7th review)
        await eng._paper_requote(req(Side.BUY, Stage.CURVE))
    with pytest.raises(LookupError, match="completed before the fill"):           # nor a sale (8th review): it is
        await eng._paper_requote(req(Side.SELL, Stage.CURVE))                     # tried again, then on the pool
    eng.pool_prices = Reader(pool=3e-8)
    assert await eng._paper_requote(req(Side.SELL)) is None                       # no position, no pool to read
    eng.portfolio.positions["M"] = Position(mint="M", symbol="m", strategy="boost", stage=Stage.MIGRATED,
                                            entry_price_usd=1.0, entry_sol=0.05, tokens=1.0, opened_at=0.0,
                                            remaining_tokens=1.0, pair_address="POOL")
    assert await eng._paper_requote(req(Side.SELL)) == pytest.approx(3e-8 * 150)
