"""The report's size line (Ideas #294, #298): the growth-best share of the bankroll a trade, on the gate's trades."""

import argparse
import math
import random
import time

import pytest

from memebot.config import Config
from memebot.portfolio.capacity import position_fraction
from memebot.portfolio.growth import (GRID_MAX, MIN_TRADES, best_fraction, fit, gate_returns, grid, log_growth,
                                      report_lines, size_lines)
from memebot.strategy.boost import ShadowBook

from .test_boost import NOW, boost_engine, trig

KELLY_1_5 = [1.0] * 203 + [-1.0] * 197     # an even-money bet won 50.75% of the time: Kelly 2p - 1 = 1.5%


def brute_force(returns, fracs=None):
    fracs = fracs or grid()
    g = [log_growth(returns, f) for f in fracs]
    return fracs[g.index(max(g))]


# --- the maths -----------------------------------------------------------------------------------------------------

def test_log_growth_is_the_mean_log_of_one_plus_share_times_return():
    assert log_growth([0.5, -0.5], 0.1) == pytest.approx((math.log(1.05) + math.log(0.95)) / 2)
    assert log_growth([0.3, -0.2], 0.0) == 0.0
    assert log_growth([], 0.1) == 0.0


def test_the_best_share_is_the_kelly_share_on_even_money_bets():
    assert best_fraction([1.0] * 55 + [-1.0] * 45) == pytest.approx(0.10)   # 2p - 1
    assert best_fraction(KELLY_1_5) == pytest.approx(0.015)


def test_the_best_share_on_memecoin_shaped_trades():
    # +25% four times in five, -90% the fifth: Kelly solves 0.8 x 0.25 / (1 + 0.25 f) = 0.2 x 0.9 / (1 - 0.9 f),
    # f = 0.02 / 0.225 = 8.9%: on the 0.25% grid, the closer of 8.75% and 9% in growth
    rets = [0.25] * 80 + [-0.9] * 20
    assert best_fraction(rets) == brute_force(rets)
    assert best_fraction(rets) in (0.0875, 0.09)


def test_the_halving_search_finds_the_same_share_as_trying_every_one():
    rng = random.Random(3)
    for _ in range(20):
        n = rng.randint(50, 300)
        win = rng.uniform(0.6, 0.95)
        rets = [rng.choice([0.1, 0.3, 0.8, 3.0, 12.0]) * rng.random() if rng.random() < win else -rng.uniform(0.3, 1.0)
                for _ in range(n)]
        assert best_fraction(rets) == brute_force(rets)


def test_the_bootstrap_range_is_seeded_brackets_the_best_share_and_narrows_with_more_trades():
    rets = [0.25] * 80 + [-0.9] * 20
    a, b = fit(rets, 0.05, 0.05), fit(list(reversed(rets)), 0.05, 0.05)
    assert (a.low, a.high) == (fit(rets, 0.05, 0.05).low, fit(rets, 0.05, 0.05).high)   # same seed, same range
    assert a.low <= a.best <= a.high and a.low < a.high
    assert b.best == a.best
    big = fit(rets * 10, 0.05, 0.05)
    assert big.best == a.best and big.high - big.low < a.high - a.low


def test_growth_at_the_best_share_beats_the_bots_share_and_the_bankroll_needed():
    s = fit(KELLY_1_5, 0.05, 0.05)
    assert s.best == pytest.approx(0.015) and s.n == 400
    assert s.growth_best == pytest.approx(log_growth(KELLY_1_5, 0.015)) and s.growth_best > 0
    assert s.growth_current == pytest.approx(log_growth(KELLY_1_5, 0.05)) and s.growth_current < 0
    assert s.bankroll_sol == pytest.approx(2 * 0.05 / 0.015)                 # ~6.7 SOL (Ideas #298)


# --- what the line says --------------------------------------------------------------------------------------------

def test_the_line_on_an_ordinary_set_of_trades():
    lines = size_lines(KELLY_1_5, 0.05, 0.05, label=" in the last 14 days")
    assert len(lines) == 2
    assert lines[0].startswith("Size: our 400 shadow trades in the last 14 days grow the bankroll most at ~1.5% a "
                               "trade (80% range ")
    assert "(80% range 0-8%); the bot trades 5%, inside that range." in lines[0]   # 400 coin flips: wide
    up, down = math.exp(100 * log_growth(KELLY_1_5, 0.015)) - 1, math.exp(100 * log_growth(KELLY_1_5, 0.05)) - 1
    assert lines[1].startswith(f"  per 100 trades the bankroll goes {up:+.1%} at ~1.5% and {down:+.1%} at the "
                               f"bot's 5%.")
    assert up > 0 > down
    assert "real money needs ~6.7 SOL to start (2 x the 0.05 SOL minimum / 1.5%" in lines[1]


def test_too_few_trades():
    [line] = size_lines([0.1, -0.05] * 24 + [0.1], 0.05, 0.05, label=" in the last 14 days")
    assert line.startswith(f"Size: not enough trades yet: 49 of {MIN_TRADES} shadow trades in the last 14 days")
    assert "the bot trades 5%" in line
    assert "0 of 50" in size_lines([], 0.05, 0.05)[0]


def test_every_trade_won_puts_the_best_share_at_the_top_and_says_so():
    s = fit([0.05, 0.2, 0.4] * 20, 0.05, 0.05)
    assert s.best == GRID_MAX and s.at_top and s.all_won
    [line] = size_lines([0.05, 0.2, 0.4] * 20, 0.05, 0.05)
    assert "every one of our 60 shadow trades won" in line and "says nothing about the right size" in line
    assert "real money needs" not in line


def test_every_trade_lost_means_no_size_grows_the_bankroll():
    s = fit([-0.05, -0.3, -0.9] * 20, 0.05, 0.05)
    assert s.best == 0.0 and s.all_lost and s.bankroll_sol is None
    lines = size_lines([-0.05, -0.3, -0.9] * 20, 0.05, 0.05)
    assert lines[0].startswith("Size: no size grows the bankroll on our 60 shadow trades (every one lost)")
    assert lines[1].startswith("  per 100 trades the bankroll goes -") and lines[1].endswith(" at the bot's 5%")
    assert "real money needs" not in " ".join(lines)


def test_a_losing_average_means_no_size_grows_the_bankroll():
    rets = [0.2] * 40 + [-0.9] * 10          # averages -2%
    assert best_fraction(rets) == 0.0
    lines = size_lines(rets, 0.05, 0.05)
    assert "no size grows the bankroll" in lines[0] and "they average -2.0% a trade after costs" in lines[0]


def test_a_few_huge_winners_put_the_best_share_at_the_top_of_the_grid():
    rets = [3.0] * 30 + [-0.5] * 30
    s = fit(rets, 0.05, 0.05)
    assert s.at_top and not s.all_won
    lines = size_lines(rets, 0.05, 0.05)
    assert "20% or more a trade, the top of the range searched (80% range 20%+)" in lines[0]
    assert "too few losses" in lines[0] and "goes more than x10 at 20% and " in lines[1]
    assert "real money needs" not in " ".join(lines)


def test_a_large_window_stays_fast():
    rng = random.Random(1)
    rets = [rng.choice([0.4, -0.9, 0.1, 0.05, 2.0, -0.3]) for _ in range(3000)]
    t0 = time.perf_counter()
    size_lines(rets, 0.05, 0.05)
    assert time.perf_counter() - t0 < 3.0      # the daily email builds it on the bot's own thread


# --- the same trades as the gate -----------------------------------------------------------------------------------

def gate_book(n_window=40, live_min_trades=None):
    cfg = Config().strategies.boost
    cfg.skip_hours_utc = []   # trades at every hour; the night skip (#285) has its own tests
    if live_min_trades is not None:
        cfg.live_min_shadow_trades = live_min_trades
    book = ShadowBook(cfg)
    old = book.record(trig("OLD", ts=NOW - 20 * 86400), traded=False)      # starts the 14 days; outside the window
    old.exit_ts, old.ret_pct = NOW - 19 * 86400, 500.0
    for i in range(n_window):   # spread over the 14 days: the gate needs its own trades to cover them
        st = book.record(trig(f"M{i}", ts=NOW - 13.5 * 86400 + i * 3600), traded=False)
        st.exit_ts, st.ret_pct = st.ts + 1800, (8.0 if i % 3 else -20.0)
        if i % 4 == 0:
            st.tick_ret_pct = st.ret_pct - 5.0        # the second-by-second replay, where there is one
    book.record(trig("OPEN", ts=NOW - 600), traded=False)                  # still open: not counted
    return book


def test_the_size_line_reads_the_same_trades_as_the_real_money_gate():
    book = gate_book(40)
    rets = gate_returns(book, NOW)
    ok, why = book.readiness(NOW)
    assert not ok and why.startswith(f"{len(rets)} of 200 shadow trades in the last 14 days")
    expect = [((8.0 if i % 3 else -20.0) - (5.0 if i % 4 == 0 else 0.0)) / 100 for i in range(40)]
    assert rets == pytest.approx(expect)
    # with enough of them the gate prints their average: the same mean
    book = gate_book(60, live_min_trades=60)
    rets = gate_returns(book, NOW)
    ok, why = book.readiness(NOW)
    assert f"60 shadow trades over the last 14 days averaged {sum(rets) / len(rets) * 100:+.1f}%" in why or \
        f"averaged {sum(rets) / len(rets) * 100:+.1f}% over the last 14 days" in why


def test_report_lines_use_the_bots_own_share_and_minimum():
    cfg = Config()
    book = gate_book(60)
    lines = report_lines(book, cfg, NOW)
    assert position_fraction(cfg) == pytest.approx(0.05)
    assert lines[0].startswith("Size: no size grows the bankroll on our 60 shadow trades in the last 14 days")
    assert "the bot trades 5%" in lines[0] and lines[1] == "  per 100 trades the bankroll goes -12.3% at the bot's 5%"


def test_report_lines_never_break_the_report():
    class Broken:
        cfg = Config().strategies.boost

        @property
        def trades(self):
            raise RuntimeError("journal gone")

        def gate_trades(self, now):
            return self.trades
    assert report_lines(Broken(), Config(), NOW) == ["Size: not available (journal gone)"]


# --- in `memebot report` and the daily email -----------------------------------------------------------------------

def test_memebot_report_shows_the_size_line_under_the_real_money_gate(tmp_path, capsys):
    from memebot.cli import cmd_report
    from memebot.portfolio.store import Store

    db = tmp_path / "j.db"
    store = Store(str(db))
    book = ShadowBook(Config().strategies.boost, store)
    now = time.time()
    for i, r in enumerate(KELLY_1_5):
        st = book.record(trig(f"M{i}", ts=now - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = now - 600, r * 100, "sold into BOOST"
        book.set_decision(st, "bought")
    store.close()
    cfg = tmp_path / "config.yaml"                     # trades an hour ago: no night skip (fails 01-07 UTC otherwise)
    cfg.write_text("strategies:\n  boost:\n    skip_hours_utc: []\n")
    cmd_report(argparse.Namespace(config=str(cfg), db=str(db), since=None))
    out = " ".join(capsys.readouterr().out.split())     # rich wraps long lines at the terminal's width
    gate = out.index("Ready for real money: NO")
    size = out.index("Size: our 400 shadow trades in the last 14 days grow the bankroll most at ~1.5% a trade")
    assert size > gate
    assert "real money needs ~6.7 SOL to start" in out


def test_the_daily_email_shows_the_size_line_under_the_real_money_gate():
    eng = boost_engine([r * 100 for r in KELLY_1_5])
    text = eng.daily_report(time.strftime("%Y-%m-%d", time.gmtime(NOW)))
    gate = text.index("Ready for real money: not yet")
    size = text.index("Size: our 400 shadow trades in the last 14 days grow the bankroll most at ~1.5% a trade")
    assert size > gate and "real money needs ~6.7 SOL to start" in text
