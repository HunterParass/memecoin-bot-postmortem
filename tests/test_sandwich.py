"""Sandwich bots read from a coin's trades (Ideas #235)."""

import asyncio
import time

from memebot.execution.sandwich import Trade, find_sandwiches, parse_slot_index, sandwich_of
from memebot.models import Fill, Side
from memebot.portfolio.store import Store


def t(slot, idx, wallet, buy, sol, tokens, tx=""):
    return Trade(slot, idx, wallet, buy, sol, tokens, tx)


def test_slot_index_id_splits_into_slot_and_place():
    assert parse_slot_index("0004536118590007410000") == (453611859, 7410000)


def test_a_bot_buying_before_and_selling_after_a_victim_is_a_sandwich():
    trades = [t(10, 1, "BOT", True, 1.0, 1000), t(10, 2, "ME", True, 0.04, 38, "sig1"),
              t(10, 3, "BOT", False, 1.02, 1000), t(10, 4, "X", True, 0.5, 400)]
    (s,) = find_sandwiches(trades)
    assert s.bot == "BOT" and s.side_buy and [v.wallet for v in s.victims] == ["ME"]
    assert abs(s.profit_sol - 0.02) < 1e-9 and abs(s.loss_pct(s.victims[0]) - 50.0) < 1e-6
    found = sandwich_of(trades, "sig1")
    assert found and found[1].wallet == "ME"


def test_sale_sandwiches_and_things_that_are_not_sandwiches():
    sale = [t(5, 1, "BOT", False, 2.0, 5000), t(5, 2, "ME", False, 0.05, 120, "s"), t(5, 3, "BOT", True, 1.9, 5000)]
    (s,) = find_sandwiches(sale)
    assert not s.side_buy and abs(s.profit_sol - 0.1) < 1e-9
    assert not find_sandwiches([t(1, 1, "A", True, 1, 1000), t(1, 2, "B", True, 1, 900),
                                t(2, 1, "A", False, 1.1, 1000)])          # the sale came a slot later
    assert not find_sandwiches([t(1, 1, "A", True, 1, 1000), t(1, 2, "B", True, 1, 900),
                                t(1, 3, "A", False, 0.3, 300)])           # sold a different amount
    assert not find_sandwiches([t(1, 1, "A", True, 1, 1000), t(1, 2, "B", False, 1, 900),
                                t(1, 3, "A", False, 1.1, 1000)])          # the middle trade went the other way
    assert sandwich_of(sale, "nope") is None


class FakeApi:
    def __init__(self, trades):
        self.trades = trades

    async def trades_detail(self, mint, since_s, before_s, pages=10):
        return self.trades, True


def test_sandwich_check_reads_real_fills_only(tmp_path):
    from memebot.cli import sandwich_check_lines

    now = time.time()
    store = Store(str(tmp_path / "j.db"))
    lines = asyncio.run(sandwich_check_lines(store, now, api=FakeApi([])))
    assert "no real fills yet" in lines[1]
    store.trade(now - 60, "pos1", "COIN", "boost",
                Fill(True, Side.BUY, "MINT", sol_amount=0.04, token_amount=38, signature="sig1"), "entry")
    store.trade(now - 60, "pos2", "COIN", "boost",
                Fill(True, Side.BUY, "MINT", sol_amount=0.04, signature="paper", simulated=True), "entry")
    api = FakeApi([t(10, 1, "BOT", True, 1.0, 1000), t(10, 2, "ME", True, 0.04, 38, "sig1"),
                   t(10, 3, "BOT", False, 1.02, 1000)])
    text = "\n".join(asyncio.run(sandwich_check_lines(store, now, api=api)))
    assert "SANDWICHED" in text and "1 fills found in pump.fun's trades, 1 sandwiched" in text
