"""Outside review, Oct 19: the shadow book's hybrid score on 1-minute candles read the price at g+30 from the minute's
close (~30 s ahead; +2.2 points a graduate on 364 replayed coins). Those trades are now scored again on 1-second
prices. Second review, Oct 19: judged as the paper bot judges it (the first pool price from g+30, none by g+60 means
hold), a candle's close only once its second is over, and asked for in the API's own units."""

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import GRAD_PRICE_SOL, HYBRID_1S_VERSION, ShadowBook, hybrid_on_seconds

from .test_report_audit_oct11 import shadow

NOW = 1_790_000_000.0
G = NOW - 3600 + 120


class Seconds:
    """pump.fun's 1-second candles as the API answers (checked live, Oct 19): the newest `limit` candles whose second
    starts before beforeTs (in SECONDS; createdTs, in ms, doesn't filter), each stamped with its second's start in ms."""

    def __init__(self, prices, before_g=(-90, -30, -5)):   # {second after g: price / graduation price}
        self.prices = {**{s: 0.99 for s in before_g}, **prices}   # the curve's last trades before graduation
        self.calls = []

    async def get(self, path, params=None):
        self.calls.append((path, params))
        assert params["beforeTs"] < 1e10 and params["createdTs"] > 1e12   # seconds, and ms
        rows = [{"timestamp": int((G + s) * 1000), "close": str(x * GRAD_PRICE_SOL)}
                for s, x in sorted(self.prices.items()) if G + s < params["beforeTs"]]
        return rows[-params["limit"]:]


def book_with(prices, **kw):
    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, Store(":memory:"), costs=CostModel(cfg.execution), hybrid_at_s=30.0,
                      record_api=Seconds(prices, **kw))
    t = shadow(1, NOW - 3600, 40.0)        # the fixed 300 s sale made +40%
    t.graduated_at, t.entry_price = G, 0.88 * GRAD_PRICE_SOL
    t.policy_key, t.policy_src, t.policy_ret_pct = book.policy_key, "candles", 40.0   # the candle score said "held"
    book.trades.append(t)
    return book, t


def sold_at(book, x):
    c = book.costs
    return (x / 0.88 * (1 - c.buy_pct / 100) * (1 - c.sell_amm_pct / 100) - c.fixed_pct / 100 - 1) * 100


async def test_a_candle_scored_trade_is_scored_again_on_one_second_prices():
    # at g+30 the coin was really at 1.02x (its last trade, in second 28), so the hybrid sells it 2 s later at 1.00x
    book, t = book_with({25: 1.05, 28: 1.02, 31: 1.00, 40: 1.6})
    assert await book.hybrid_seconds_once(NOW) == 1
    assert t.policy_src == "seconds" and t.policy_ret_pct == pytest.approx(sold_at(book, 1.00), abs=1e-3)
    call = t.features["hybrid_1s"]
    assert {k: call[k] for k in ("v", "call", "at_s", "carried")} == {"v": HYBRID_1S_VERSION, "call": "sell",
                                                                       "at_s": 30.0, "carried": False}
    assert call["seen"] == pytest.approx(1.02 * GRAD_PRICE_SOL) and call["fill"] == pytest.approx(1.00 * GRAD_PRICE_SOL)
    assert book.result(t) == pytest.approx(sold_at(book, 1.00), abs=1e-3)
    assert await book.hybrid_seconds_once(NOW) == 0                  # once
    # 1.1x+ at g+30: held to the fixed sale, priced on the same 1-second prices (version 3, fourth review Oct 20; the
    # candle replay's +40% read its sale inside the minute, toward the close)
    book, t = book_with({28: 1.2, 31: 1.3})
    assert await book.hybrid_seconds_once(NOW) == 1 and t.policy_ret_pct == pytest.approx(sold_at(book, 1.3), abs=1e-3)
    assert t.features["hybrid_1s"]["sale"] == pytest.approx(1.3 * GRAD_PRICE_SOL)
    assert f"sold {book.exit_after_s:g}s after" in t.policy_reason


async def test_the_second_at_g_plus_30_is_not_known_at_g_plus_30():
    """Version 1 read the candle stamped g+30 at g+30; its close is only known at g+31."""
    book, t = book_with({20: 1.02, 30: 1.4})
    await book.hybrid_seconds_once(NOW)
    assert t.features["hybrid_1s"]["call"] == "sell"                 # judged on 1.02x, the price at g+30
    # its fill 2 s later is the g+30 trade's price: a trade landed between the decision and the fill
    assert t.policy_ret_pct == pytest.approx(sold_at(book, 1.4), abs=1e-3) and not t.features["hybrid_1s"]["carried"]


async def test_no_pool_trade_yet_at_g_plus_30_waits_for_the_first_like_paper_and_holds_past_g_plus_60():
    book, t = book_with({41: 1.03, 70: 1.5})                          # first pool trade in second 41: judged at g+42
    await book.hybrid_seconds_once(NOW)
    assert t.features["hybrid_1s"]["call"] == "sell" and t.features["hybrid_1s"]["at_s"] == 42.0
    assert t.features["hybrid_1s"]["carried"]                         # no trade between g+42 and the fill at g+44
    assert t.policy_ret_pct == pytest.approx(sold_at(book, 1.03), abs=1e-3)
    book, t = book_with({75: 1.03, 150: 1.2})                         # nothing by g+60: paper keeps it ("late")
    await book.hybrid_seconds_once(NOW)
    assert t.features["hybrid_1s"]["call"] == "late" and t.policy_ret_pct == pytest.approx(sold_at(book, 1.2), abs=1e-3)
    assert "no pool price by 60s" in t.policy_reason


async def test_the_request_asks_for_the_moments_in_the_apis_units_and_a_short_answer_is_no_reading():
    book, t = book_with({28: 1.02})
    await book.hybrid_seconds_once(NOW)
    path, params = book.record_api.calls[0]
    assert params["beforeTs"] == int(G + book.exit_after_s + 2 + 2) and params["interval"] == "1s"   # through the sale
    # an answer that doesn't reach back to graduation can't say what the price was: no reading, the candle score stays
    assert hybrid_on_seconds([(G + 10, 1.0)], G, 30.0, 1.1) is None
    book, t = book_with({28: 1.02}, before_g=())
    assert await book.hybrid_seconds_once(NOW) == 0 and t.policy_src == "candles"


async def test_version_one_scores_are_scored_again():
    book, t = book_with({28: 1.02, 31: 1.00})
    t.policy_src, t.policy_ret_pct = "seconds", -50.0                # scored by version 1, no version recorded
    assert await book.hybrid_seconds_once(NOW) == 0 and t.policy_key == ""   # back to policy_once's candle score


async def test_tries_count_per_version_and_a_stored_call_is_reused_when_the_trade_is_scored_again():
    """Third review, Oct 20: version 1's three failed tries (wrong units) mustn't keep a trade on its candle score;
    a re-score (a new scoring version) reuses the stored 1-second call instead of asking again."""
    book, t = book_with({28: 1.02, 31: 1.00})
    t.features["hybrid_1s_tries"] = 3                                # version 1 gave up
    assert await book.hybrid_seconds_once(NOW) == 1 and t.policy_src == "seconds"
    first = t.policy_ret_pct
    t.policy_key, t.policy_src, t.policy_ret_pct = "", "", None    # scored again under a new key
    book.trades = [t]
    t.exit_ts = t.graduated_at + 302
    book.policy_once(NOW)
    assert t.policy_src == "seconds" and t.policy_ret_pct == pytest.approx(first) and len(book.record_api.calls) == 1


def test_a_path_price_is_known_once_its_second_is_over():
    from memebot.strategy.boost import path_known_price
    path = {"t0": 1000.4, "path": [[29, 1.0], [30, 2.0]]}           # trades in seconds 1030 and 1031
    assert path_known_price(path, 1030.5) is None                    # 1030's trade isn't known until 1031
    assert path_known_price(path, 1031.0) == 1.0
    assert path_known_price(path, 1031.9) == 1.0 and path_known_price(path, 1032.0) == 2.0
    assert path_known_price(path, 1040.0) is None                    # the path stops long before: unknown


def test_an_old_version_two_record_doesnt_stop_the_scoring_and_is_read_again():
    """Fourth review, Oct 20: d8078fd stored version-2 calls without "seen" or "fill"; reusing a "hold" raised a KeyError
    that stopped policy_once (and the certification after it). Such a record can't be used: the trade goes back to its
    candle score and is read again."""
    book, t = book_with({28: 1.2, 31: 1.3})
    t.policy_src, t.policy_key = "candles", ""
    t.features["hybrid_1s"] = {"v": 2, "call": "hold", "at_s": 30.0, "carried": None}     # d8078fd's shape
    t.exit_ts = t.graduated_at + 302
    other = shadow(2, NOW - 3500, 10.0, grad=False)
    book.trades.append(other)
    book.policy_once(NOW)
    assert other.policy_key == book.policy_key and t.policy_src == "candles"          # nothing stopped
    assert book._seconds_result(t) is None


async def test_a_stored_call_counts_only_for_the_graduation_and_settings_it_was_made_under():
    book, t = book_with({28: 1.02, 31: 1.00})
    await book.hybrid_seconds_once(NOW)
    assert book._call_usable(t, t.features["hybrid_1s"])
    t.graduated_at += 5                                                # another graduation time: not this call
    assert not book._call_usable(t, t.features["hybrid_1s"])
    t.graduated_at -= 5
    book.hybrid_hold_x = 1.2                                           # another hybrid setting: not this call
    assert not book._call_usable(t, t.features["hybrid_1s"])
    # version 2's "sell" was already priced on seconds: it still counts when its call follows from what it saw
    book.hybrid_hold_x = 1.1
    old = {"v": 2, "call": "sell", "at_s": 30.0, "carried": False, "seen": 1.02 * GRAD_PRICE_SOL,
           "fill": 1.0 * GRAD_PRICE_SOL}
    assert book._call_usable(t, old) and not book._call_usable(t, dict(old, call="hold"))


def test_one_bad_trade_or_many_unscorable_ones_dont_stop_the_others():
    book, t = book_with({})
    good = [shadow(10 + i, NOW - 3000 + i, 5.0, grad=False) for i in range(3)]
    stuck = []
    for i in range(4):                                                 # graduated, no path or candles: not scorable
        s_ = shadow(20 + i, NOW - 5000 + i, 5.0)
        s_.exit_ts = s_.graduated_at + 300
        stuck.append(s_)
    book.trades = stuck + good
    book.policy_once(NOW, max_n=4)                                     # the stuck four came first
    assert not any(x.policy_key for x in good)
    book.policy_once(NOW, max_n=4)                                     # now they go to the back
    assert all(x.policy_key == book.policy_key for x in good)

    def boom(_):
        raise KeyError("seen")
    book2, _ = book_with({})
    book2.trades = [shadow(30, NOW - 3000, 5.0, grad=False), shadow(31, NOW - 2900, 6.0, grad=False)]
    real = book2._policy_result
    book2._policy_result = lambda x: boom(x) if x.mint == "M30" else real(x)
    book2.policy_once(NOW)
    assert book2.trades[1].policy_key == book2.policy_key and not book2.trades[0].policy_key
