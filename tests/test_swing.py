"""Swing strategy: daily trend-following on established memecoins."""

from memebot.config import SwingStrategyConfig
from memebot.data.geckoterminal import GtPool
from memebot.strategy.swing import DAY, SwingPlanner

from .test_engine import make_engine

TODAY = 20_000  # a UTC day number


class DailySource:
    """Serves daily closes per mint; the pool address is the mint."""

    def __init__(self, closes: dict[str, list[float]], last_day: int = TODAY - 1):
        self.closes = closes
        self.last_day = last_day
        self.ohlcv_calls = 0

    async def token_pools(self, mint):
        return [GtPool(mint, "X / SOL", mint, "raydium", 0.0, 5_000_000.0, None)]

    async def ohlcv(self, pool, timeframe="minute", aggregate=1, before=None, limit=1000):
        self.ohlcv_calls += 1
        cs = self.closes[pool]
        first = self.last_day - len(cs) + 1
        rows = [[(first + i) * DAY, c, c, c, c, 1e6] for i, c in enumerate(cs)]
        rows.append([(self.last_day + 1) * DAY, 999.0, 999.0, 999.0, 999.0, 1.0])  # today's, still forming
        return rows


def cfg(**kw) -> SwingStrategyConfig:
    return SwingStrategyConfig(enabled=True, coins={"UP": "UP", "FLAT": "FLAT", "DOWN": "DOWN"}, **kw)


def crossing_up():   # below its 20-day average for weeks, then a jump above it on the last day
    return [10.0 - 0.1 * i for i in range(30)] + [12.0]


async def test_planner_buys_crossovers_only_while_the_market_rises_and_exits_below_the_average():
    rising = [1.0 * 1.02 ** i for i in range(31)]
    src = DailySource({"UP": crossing_up(), "FLAT": rising, "DOWN": [5.0] * 31})
    p = SwingPlanner(cfg(), src)
    assert await p.refresh(TODAY * DAY + 3600)
    assert p.last_day == TODAY - 1 and 999.0 not in p.coins["UP"].closes.values()   # today's candle ignored
    assert p.market_up(TODAY - 1)
    assert [m for m, _, _ in p.entries()] == ["UP"]          # FLAT was already above: no fresh cross
    assert p.exit_reason("UP") is None                       # just crossed above: hold
    assert p.exit_reason("DOWN") is not None                 # flat, not above its average: no reason to hold
    calls = src.ohlcv_calls
    assert await p.refresh(TODAY * DAY + 7200) and src.ohlcv_calls == calls   # once a day
    falling = SwingPlanner(cfg(), DailySource({"UP": crossing_up(), "FLAT": [3.0 * 0.95 ** i for i in range(31)],
                                               "DOWN": [5.0 * 0.95 ** i for i in range(31)]}))
    await falling.refresh(TODAY * DAY + 3600)
    assert not falling.market_up(TODAY - 1) and falling.entries() == []      # market filter blocks it
    off = SwingPlanner(cfg(market_filter=False), falling.source)
    await off.refresh(TODAY * DAY + 3600)
    assert [m for m, _, _ in off.entries()] == ["UP"]
    dropped = SwingPlanner(cfg(), DailySource({"UP": rising[:-1] + [0.5], "FLAT": rising, "DOWN": rising}))
    await dropped.refresh(TODAY * DAY + 3600)
    assert "below its 20-day average" in dropped.exit_reason("UP")


async def test_engine_opens_and_closes_swing_positions_through_the_normal_order_path():
    eng, market, clock = make_engine()
    clock.advance(TODAY * DAY + 3600 - clock.now())
    rising = [1.0 * 1.02 ** i for i in range(31)]
    src = DailySource({"UP": crossing_up(), "FLAT": rising, "DOWN": rising})
    eng.cfg.strategies.swing = cfg()
    eng.swing = SwingPlanner(eng.cfg.strategies.swing, src)
    assert await eng.swing_once() == 1
    [pos] = eng.portfolio.open_positions()
    assert pos.strategy == "swing" and pos.mint == "UP"
    assert await eng.swing_once() == 0                        # one attempt per signal per day
    # the next day the close falls back under the average: the position is sold
    src.closes["UP"] = crossing_up() + [5.0]
    src.last_day = TODAY
    clock.advance(DAY)
    assert await eng.swing_once() == 1
    assert not pos.is_open and "below its 20-day average" in pos.exit_reason
    # swing positions ignore the fast-trade exits (no 45-minute time stop, no take-profit ladder)
    exits = eng.cfg.exits_for("swing")
    assert exits.take_profits == [] and exits.time_stop_minutes > 1e6 and exits.stop_loss_pct == 30.0
