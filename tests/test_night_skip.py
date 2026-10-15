"""The night skip (Ideas #285, Oct 14): no BOOST buys, paper or real, in strategies.boost.skip_hours_utc (00-06 UTC
by default). The shadow book still follows every coin then, the numbers that judge the rule as it trades leave the
skipped hours out, and the scorecard's night line says whether the skip is paying."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from memebot.config import BoostStrategyConfig, Config
from memebot.engine import _decision
from memebot.strategy.boost import ShadowBook, hour_skipped, hours_label
from memebot.utils.clock import SimClock

from .test_report_audit_oct11 import paper_engine, shadow

DAY = datetime(2026, 10, 14, tzinfo=timezone.utc).timestamp()


def test_no_boost_buy_in_the_skipped_hours_and_the_shadow_book_still_records_why():
    eng = paper_engine(SimClock(start=DAY + 3 * 3600))
    ok, why = eng._boost_can_buy(DAY + 3 * 3600)               # 03:00 UTC
    assert not ok and why.startswith("skipped hour: 03:00 UTC") and _decision(why) == "skipped hour"
    ok, why = eng._boost_can_buy(DAY + 13 * 3600)              # 13:00 UTC
    assert ok, why
    ok, _ = eng._boost_can_buy(DAY + 6 * 3600)                 # 06:00 is the first hour bought again
    assert ok
    eng.cfg.strategies.boost.skip_hours_utc = []               # off: buys at any hour
    assert eng._boost_can_buy(DAY + 3 * 3600)[0]


def test_the_rule_as_it_trades_leaves_the_night_out_and_the_night_line_follows_it():
    now = DAY + 2 * 86400
    book = ShadowBook(Config().strategies.boost)
    for k in range(40):                                        # one trade an hour over 40 hours
        ts = now - 41 * 3600 + k * 3600
        night = datetime.fromtimestamp(ts, tz=timezone.utc).hour < 6
        book.trades.append(shadow(k, ts, -30.0 if night else 10.0, grad=not night))
    bought = [t for t in book.trades if not hour_skipped(t, book.cfg.skip_hours_utc)]
    assert {round(t.ret_pct) for t in book.gate_trades(now)} == {10}
    kept, _ = book.scorecard_sets(now)
    assert len(kept) == len(bought) and all(t.ret_pct == 10.0 for t in kept)
    lines = book.scorecard(now)
    night = [x for x in lines if "skipped hours (00-06 UTC" in x]
    assert night and "graduated 0%, averaged -30%" in night[0] and "the coins bought 100% and +10%" in night[0]
    assert any("so far; the line reads them from 15 on" in x for x in lines)  # under 15 night coins: no reading
    # with the skip off the night counts again
    book.cfg.skip_hours_utc = []
    assert len(book.gate_trades(now)) == 40 and not any("skipped hours" in x for x in book.scorecard(now))


def test_the_night_line_reads_from_fifteen_coins_and_never_decides():
    now = DAY + 3 * 86400
    book = ShadowBook(Config().strategies.boost)
    for k in range(70):
        ts = now - 71 * 3600 + k * 3600
        night = datetime.fromtimestamp(ts, tz=timezone.utc).hour < 6
        book.trades.append(shadow(k, ts, 40.0 if night else 10.0))
    lines = book.scorecard(now)
    assert any("they did at least as well as the coins bought" in x and "night_test.py decides" in x for x in lines)
    assert not any("skip_hours_utc=[]" in x for x in lines)   # a diagnostic: the pre-registered test decides (Oct 16)


def test_hours_are_checked_and_shown_plainly():
    assert BoostStrategyConfig().skip_hours_utc == [0, 1, 2, 3, 4, 5]
    assert BoostStrategyConfig(skip_hours_utc=[5, 4, 4, 22]).skip_hours_utc == [4, 5, 22]
    with pytest.raises(ValidationError):
        BoostStrategyConfig(skip_hours_utc=[24])
    assert hours_label([0, 1, 2, 3, 4, 5]) == "00-06" and hours_label([4, 5, 22]) == "04, 05, 22"
