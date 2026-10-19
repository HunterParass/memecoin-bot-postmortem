"""Outside review, Oct 19: the shadow book's hybrid score on 1-minute candles read the price at g+30 from the minute's
close (~30 s ahead; +2.2 points a graduate on 364 replayed coins). Those trades are now scored again on 1-second
prices, and the wallet-cluster snapshot records how long after the buy it was read."""

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import GRAD_PRICE_SOL, ShadowBook

from .test_report_audit_oct11 import shadow

NOW = 1_790_000_000.0


class Seconds:
    def __init__(self, prices):            # {second after g: price as a multiple of the graduation price}
        self.prices, self.calls = prices, []

    async def get(self, path, params=None):
        self.calls.append((path, params))
        g = NOW - 3600 + 120
        lo, hi = params["createdTs"] / 1000, params["beforeTs"] / 1000
        return [{"timestamp": int((g + s) * 1000), "close": str(x * GRAD_PRICE_SOL)}
                for s, x in sorted(self.prices.items()) if lo <= g + s < hi]


def book_with(prices):
    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, Store(":memory:"), costs=CostModel(cfg.execution), hybrid_at_s=30.0,
                      record_api=Seconds(prices))
    t = shadow(1, NOW - 3600, 40.0)        # the fixed 300 s sale made +40%
    t.graduated_at, t.entry_price = NOW - 3600 + 120, 0.88 * GRAD_PRICE_SOL
    t.policy_key, t.policy_src, t.policy_ret_pct = book.policy_key, "candles", 40.0   # the candle score said "held"
    book.trades.append(t)
    return book, t


async def test_a_candle_scored_trade_is_scored_again_on_one_second_prices():
    # the minute's close flattered it: at g+30 the coin was really at 1.02x, so the hybrid sells it at g+32
    book, t = book_with({25: 1.05, 30: 1.02, 32: 1.00, 40: 1.6})
    assert await book.hybrid_seconds_once(NOW) == 1
    c = book.costs
    want = (1.00 / 0.88 * (1 - c.buy_pct / 100) * (1 - c.sell_amm_pct / 100) - c.fixed_pct / 100 - 1) * 100
    assert t.policy_src == "seconds" and t.policy_ret_pct == pytest.approx(want, abs=1e-3)
    assert book.result(t) == pytest.approx(want, abs=1e-3)
    assert await book.hybrid_seconds_once(NOW) == 0                  # once
    # 1.1x+ at g+30: held, the fixed sale stands
    book, t = book_with({28: 1.2, 31: 1.3})
    assert await book.hybrid_seconds_once(NOW) == 1 and t.policy_ret_pct == pytest.approx(40.0)
    # no price in the 10 s before g+30: the candle score stays
    book, t = book_with({5: 1.0, 40: 1.5})
    assert await book.hybrid_seconds_once(NOW) == 0 and t.policy_src == "candles"
