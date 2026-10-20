"""Outside review, finding 1 (Oct 15): the real-money gate, the scorecard, the size line and the break-even judged the
fixed 300 s sale while the bot sold with the 30 s hybrid. Each closed shadow trade now also gets a result under the
bot's exits (policy_once, from the journal's 1-second path, else its candles), and those numbers use it."""

import pytest

from memebot.cli import boost_book
from memebot.config import Config
from memebot.portfolio.growth import gate_returns
from memebot.portfolio.store import Store
from memebot.strategy.boost import (GRAD_PRICE_SOL, TICK_DELAY_S, ShadowBook, SideCosts, hybrid_on_candles,
                                    hybrid_on_path)

from .test_report_audit_oct11 import NOW, shadow

COSTS = SideCosts(buy_pct=1.25, sell_curve_pct=1.25, sell_amm_pct=1.25, fixed_pct=0.5)


def path_for(t0, g, at30, at302, start=30):
    """A 1-second path from t0 to g+320: flat at the graduation price, `at30` from g+`start`, `at302` from g+300."""
    rows = []
    for s in range(0, int(g - t0) + 321):
        x = t0 + s
        p = at302 if x >= g + 300 else at30 if x >= g + start else GRAD_PRICE_SOL
        rows.append([s, p])
    return {"t0": t0, "path": rows}


def test_hybrid_on_a_path_sells_a_sliding_coin_and_keeps_a_strong_one():
    t0, g = 1000.0, 1600.0
    # third review (Oct 20): a trade in second g+30 is known only at g+31, so the call at g+30 reads g+29's price
    res = hybrid_on_path(path_for(t0, g, 0.95 * GRAD_PRICE_SOL, 0.8 * GRAD_PRICE_SOL), g, -10.0, 30.0, 1.1, 300.0, 0.5)
    assert res[1].startswith("hybrid exit: 1.00x at 30s")
    # under 1.1x at 30 s (traded at 0.95x from g+29): sold then, at 0.95x; the fixed sale at 300 s would have got 0.8x
    res = hybrid_on_path(path_for(t0, g, 0.95 * GRAD_PRICE_SOL, 0.8 * GRAD_PRICE_SOL, start=29), g, -10.0, 30.0, 1.1,
                         300.0, 0.5)
    gross = 1 - 0.10 + 0.005
    assert res[0] == pytest.approx(-10.0 + (0.95 / 0.8 - 1) * gross * 100) and res[2] == "ticks"
    assert res[1].startswith("hybrid exit: 0.95x at 30s")
    # 1.2x at 30 s: held to the fixed sale, whatever it made
    res = hybrid_on_path(path_for(t0, g, 1.2 * GRAD_PRICE_SOL, 0.8 * GRAD_PRICE_SOL, start=29), g, -10.0, 30.0, 1.1,
                         300.0, 0.5)
    assert res[0] == -10.0 and res[1].startswith("held past 30s")
    # a path that doesn't reach g+30: no answer from it
    assert hybrid_on_path({"t0": t0, "path": [[0, 1.0], [10, 1.0]]}, g, -10.0, 30.0, 1.1, 300.0, 0.5) is None


def test_hybrid_on_candles_reads_the_price_inside_its_minute():
    g = 6000.0
    candles = [[g - 60, 0.9, 1, 0.8, 0.95], [g, GRAD_PRICE_SOL, 1, 0.5, 0.8 * GRAD_PRICE_SOL]]
    # at g+30, halfway through the minute: 0.9x, under 1.1x: sold there
    res = hybrid_on_candles(candles, g, 0.9 * GRAD_PRICE_SOL, 5.0, 30.0, 1.1, COSTS)
    expect = (0.9 / 0.9 * (1 - 0.0125) * (1 - 0.0125) - 0.005 - 1) * 100
    assert res[0] == pytest.approx(expect) and res[2] == "candles"
    assert hybrid_on_candles([], g, 1.0, 5.0, 30.0, 1.1, COSTS) is None


def test_the_gate_and_the_size_line_read_the_trade_under_the_bots_exits(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    book = boost_book(cfg, store)
    assert book.policy_key == "hybrid 30s 1.1x, sale 300s, scoring v2"   # the scoring version (third review)
    t = shadow(1, NOW - 3600, -20.0)                     # the fixed sale lost 20% on a coin sliding to 0.8x
    t.graduated_at, t.exit_ts = NOW - 3000, NOW - 2690
    t.tick_ret_pct = -20.0
    book.trades = [t]
    store.path_put(t.mint, t.ts, path_for(t.ts, t.graduated_at, 0.97 * GRAD_PRICE_SOL, 0.8 * GRAD_PRICE_SOL, start=29))
    assert book.result(t) == -20.0                       # not scored yet: the fixed sale
    assert book.policy_once(NOW) == 1
    assert t.policy_src == "ticks" and t.policy_reason.startswith("hybrid exit: 0.97x")
    assert book.result(t) == pytest.approx(t.policy_ret_pct) and t.policy_ret_pct > -10
    assert gate_returns(book, NOW) == pytest.approx([t.policy_ret_pct / 100])
    # never graduated: the hybrid never applies, the fixed result stands
    n = shadow(2, NOW - 3600, -80.0, grad=False)
    book.trades.append(n)
    book.policy_once(NOW)
    assert book.result(n) == -80.0 and n.policy_key == book.policy_key
    # the hybrid off: every number is the fixed sale again
    plain = ShadowBook(cfg.strategies.boost, store, exit_after_s=300.0)
    plain.trades = [t]
    assert plain.policy_key == "" and plain.result(t) == -20.0


def test_a_never_graduates_2h_sale_is_priced_on_the_curves_own_trades(tmp_path):
    """Finding 5: a trade held over an hour kept only its first 15 minutes of trades, so the gate scored its curve sale
    on candles while short trades got second-by-second prices. Now: the last trade before the sale is the curve's price."""
    import asyncio

    from memebot.strategy.boost import curve_exit

    t0 = NOW - 4 * 3600
    path = {"t0": t0, "path": [[s, 0.9 * GRAD_PRICE_SOL] for s in range(0, 900)]}
    sale = t0 + 7200 + TICK_DELAY_S
    rows = [[t0 + 5000, "W", False, 0.1, 1e5, 0.3 * GRAD_PRICE_SOL], [t0 + 6000, "W", False, 0.1, 1e5, 0.2 * GRAD_PRICE_SOL]]
    ret = curve_exit(path, rows, t0, sale, COSTS)       # nobody traded at the sale: the last trade, 0.2x, is the price
    assert ret == pytest.approx((0.2 / 0.9 * (1 - 0.0125) * (1 - 0.0125) - 0.005 - 1) * 100)
    assert curve_exit(None, rows, t0, sale, COSTS) is None and curve_exit(path, [], t0, sale, COSTS) is None

    class Api:
        calls = 0

        async def trades_between(self, mint, since, before, pages):
            Api.calls += 1
            return rows, True

    store = Store(str(tmp_path / "j.db"))
    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    book = boost_book(cfg, store, record_api=Api(), api=None)
    t = shadow(1, t0, -75.0, grad=False, exit_after=7260)
    t.tick_reason = "first 15 minutes only (for the entry rules)"
    book.trades = [t]
    store.path_put(t.mint, t.ts, path)
    assert asyncio.run(book.late_exits_once(NOW)) == 1 and Api.calls == 1
    mine = curve_exit(path, rows, t0, sale, book.costs)   # the book's own costs
    assert t.tick_ret_pct == pytest.approx(mine, abs=1e-3) and t.tick_reason.startswith("time stop, priced")
    assert book.result(t) == pytest.approx(mine, abs=1e-3)
    assert asyncio.run(book.late_exits_once(NOW)) == 0          # priced once
