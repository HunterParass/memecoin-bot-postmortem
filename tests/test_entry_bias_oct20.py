"""B.1 (fourth outside review, Oct 20; research/entry_bias_study.py): the shadow book replays the rule on 1-minute
candles, so it buys coins the bot's own look can't. The report's decision lines now say how many and what they did."""

from memebot.config import Config
from memebot.strategy.boost import ShadowBook

from .test_report_audit_oct11 import shadow

NOW = 1_790_000_000.0


def test_the_decision_lines_split_off_the_buys_the_bots_look_couldnt_make():
    book = ShadowBook(Config().strategies.boost)
    book.trades = [shadow(i, NOW - 3600 * (i + 1), 10.0) for i in range(5)]
    book.trades.append(shadow(5, NOW - 20000, 10.0, decision="slots full"))      # the look bought it: no slot
    book.trades += [shadow(10, NOW - 7200, -80.0, grad=False, decision="never reached 85%"),
                    shadow(11, NOW - 9000, 4.0, decision="graduated during the 15s wait at 85%")]
    lines = book.decision_lines(NOW)
    assert len(lines) == 2
    assert ("couldn't make (B.1): 2 of 8, avg -38.0% (50% never graduated); the 6 it could, avg +10.0% (0%)"
            in lines[1])
    assert lines[1].endswith("the book reads -2.0% a buy where the bot's own buys made +10.0%")


def test_no_split_when_the_bot_could_buy_them_all():
    book = ShadowBook(Config().strategies.boost)
    book.trades = [shadow(i, NOW - 3600 * (i + 1), 10.0) for i in range(3)]
    assert len(book.decision_lines(NOW)) == 1
