"""The certification counts only the coins today's rule buys with a free account (Oct 21, Ideas #336): the replay
also "buys" fast graduates inside the 15 s look and brief spikes the bot never sees at 85%, which no bot can trade.
Fifth outside review, Part A: by explicit decision classes, so a decision nobody listed never counts as buyable."""

import pytest

from memebot.config import Config
from memebot.strategy.boost import ShadowBook, bot_would_buy, decision_class
from memebot.strategy.certify import CERT_RESULT_VERSION, cohorts, eligible, policy_fingerprint

from .test_certify_history_oct16 import DAY, cfg_all_hours
from .test_report_audit_oct11 import shadow


@pytest.mark.parametrize("decision, cls", [
    ("bought", "bought"), ("bought, real money paused", "bought"), ("bought, switch off", "bought"),
    ("slots full", "account"), ("size too small", "account"), ("kill switch", "account"), ("order failed", "account"),
    ("switch off", "account"), ("not ready for real money", "account"), ("daily loss limit", "account"),
    ("never reached 85%", "look"), ("graduated during the 15s wait at 85%", "look"), ("graduated before 85%", "look"),
    ("graduated before the buy", "look"), ("back under 85% at the buy", "look"), ("past 97% at the buy", "look"),
    ("past 97% before the bot saw it", "look"),
    ("creator fee too high", "rule"), ("unsafe mint", "rule"), ("Mayhem coin (no BOOST)", "rule"),
    ("blacklisted", "rule"), ("no on-chain price at the buy", "rule"), ("skipped hour", "rule"),
    ("pump.fun's boost buyback is switched off", "rule"), ("small-buy climb: average buy 0.10 SOL", "rule"),
    ("waiting for 85%", "unknown"), ("", "unknown"), (None, "unknown"), ("not bought", "unknown"),
    ("something new", "unknown"),
])
def test_every_decision_the_engine_writes_has_its_class(decision, cls):
    assert decision_class(decision) == cls


def test_only_the_coins_the_bot_would_buy_count():
    book = ShadowBook(cfg_all_hours().strategies.boost)
    kinds = {"bought": 10.0, "slots full": 20.0, "size too small": 5.0, "bought, real money paused": 8.0,
             "never reached 85%": -70.0, "graduated during the 15s wait at 85%": 40.0, "graduated before 85%": 30.0,
             "back under 85% at the buy": -20.0, "past 97% at the buy": 15.0, "waiting for 85%": -50.0, "": -60.0,
             "creator fee too high": 90.0, "a decision nobody listed": 70.0}
    trades = [shadow(i, DAY + 3600 * (i + 1), r, decision=d) for i, (d, r) in enumerate(kinds.items())]
    kept = eligible(book, trades)
    assert sorted(t.decision for t in kept) == ["bought", "bought, real money paused", "size too small", "slots full"]
    [c] = cohorts(kept, book.result, DAY + 2 * 86400, DAY)
    assert c.n == 4 and abs(c.s - 0.43) < 1e-9          # whatever paper's own state did after the look still counts
    assert not bot_would_buy(shadow(99, DAY, 0.0, decision="waiting for 85%"))   # a watch a restart cut short


def test_the_change_starts_a_new_test(monkeypatch):
    import memebot.strategy.boost as boost
    import memebot.strategy.certify as cert

    # 7: the Oct 26 tail study's 28-day rule; 8: the thirteenth review's 14-day mean with it (both before the home
    # PC's update, which starts its new test anyway)
    assert CERT_RESULT_VERSION == 8 and boost.DECISION_CLASSES_VERSION == 3
    fp = policy_fingerprint(Config(), 1)
    monkeypatch.setattr(cert, "CERT_RESULT_VERSION", 7)
    assert policy_fingerprint(Config(), 1) != fp          # one new test number, with the pending update's
    monkeypatch.setattr(cert, "CERT_RESULT_VERSION", 8)
    monkeypatch.setattr(boost, "DECISION_CLASSES_VERSION", 4)
    assert policy_fingerprint(Config(), 1) != fp          # changing the lists does too
