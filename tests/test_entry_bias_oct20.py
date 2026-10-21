"""B.1 (fourth outside review, Oct 20; research/entry_bias_study.py): the shadow book replays the rule on 1-minute
candles, so it buys coins the bot's own look can't. The report's decision lines now say how many and what they did."""

from memebot.config import Config
from memebot.strategy.boost import GRAD_PRICE_SOL, ShadowBook

from .test_report_audit_oct11 import shadow

NOW = 1_790_000_000.0


def test_the_decision_lines_split_off_the_buys_the_bots_look_couldnt_make():
    book = ShadowBook(Config().strategies.boost)
    book.trades = [shadow(i, NOW - 3600 * (i + 1), 10.0) for i in range(5)]
    book.trades.append(shadow(5, NOW - 20000, 10.0, decision="slots full"))      # the look bought it: no slot
    book.trades += [shadow(10, NOW - 7200, -80.0, grad=False, decision="never reached 85%"),
                    shadow(11, NOW - 9000, 4.0, decision="graduated during the 15s wait at 85%")]
    lines = book.decision_lines(NOW)
    assert len(lines) == 3
    assert ("couldn't make (B.1): 2 of 8, avg -38.0% (50% never graduated); the 6 the bot would buy (bought, or "
            "refused only by paper's slots, size or switch), avg +10.0% (0%)" in lines[1])
    # fifth review, Part A: these are shadow results on the coins the bot would buy, not what the bot made
    assert lines[1].endswith("the book reads -2.0% a buy, the coins the bot would buy +10.0% (shadow prices, not "
                             "paper's fills)")


def test_coins_the_rule_refuses_after_the_look_or_undecided_are_left_out_and_said_so():
    book = ShadowBook(Config().strategies.boost)
    book.trades = [shadow(i, NOW - 3600 * (i + 1), 10.0) for i in range(3)]
    book.trades += [shadow(10, NOW - 7200, -80.0, grad=False, decision="never reached 85%"),
                    shadow(11, NOW - 7300, 90.0, decision="creator fee too high"),
                    shadow(12, NOW - 7400, 50.0, decision="waiting for 85%")]
    line = book.decision_lines(NOW)[1]
    assert "the 3 the bot would buy" in line and "; 2 refused by the rule or undecided, left out" in line


def test_no_split_when_the_bot_could_buy_them_all():
    book = ShadowBook(Config().strategies.boost)
    book.trades = [shadow(i, NOW - 3600 * (i + 1), 10.0) for i in range(3)]
    lines = book.decision_lines(NOW)
    assert len(lines) == 2 and "couldn't make" not in "".join(lines)


def test_every_trigger_both_ways_and_how_far_the_replays_entry_is_from_papers():
    """Fourth review, Oct 20: the parity line saw only paper positions with a closed twin; this counts every resolved
    trigger: both buy, only the replay, only the bot's look, neither."""
    book = ShadowBook(Config().strategies.boost)
    for i in range(4):                                             # both: paper decided 30 s after the trigger
        t = shadow(i, NOW - 3600 * (i + 1), 10.0)
        t.entry_ts, t.entry_price = t.ts + 70, 0.9 * GRAD_PRICE_SOL
        # the decision's own time (sixth review, finding 5: buy_delay_s from the rebuilt trigger was always 0)
        t.features.update(buy_delay_s=30.0, buy_decided_at=t.ts + 30, buy_fill_frac=0.88)
        book.trades.append(t)
    book.trades.append(shadow(10, NOW - 9000, 4.0, decision="graduated during the 15s wait at 85%"))  # replay only
    look = shadow(11, NOW - 9500, 0.0)                             # the bot's look bought it; the replay didn't
    look.no_entry, look.ret_pct = True, None
    gone = shadow(12, NOW - 9600, 0.0, decision="never reached 85%")   # neither
    gone.no_entry, gone.ret_pct = True, None
    book.trades += [look, gone]
    line = book.decision_lines(NOW)[-1]
    assert line.startswith("  every trigger both ways, last 7 days: both buy 4, only the replay 1, only the bot's "
                           "rule 1, neither 1")
    assert "a median +40 s from the bot's decision (4) and +2.3% from paper's fill price (4)" in line
