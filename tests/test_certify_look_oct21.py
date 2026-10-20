"""The certification counts only the coins the bot's own look could buy (Oct 21, Ideas #336): the replay also "buys"
fast graduates inside the 15 s look and brief spikes the bot never sees at 85%, which no bot can trade."""

from memebot.config import Config
from memebot.strategy.boost import ShadowBook, look_could_buy
from memebot.strategy.certify import CERT_RESULT_VERSION, cohorts, eligible, policy_fingerprint

from .test_certify_history_oct16 import DAY, cfg_all_hours
from .test_report_audit_oct11 import shadow


def test_only_the_coins_the_look_could_buy_count():
    book = ShadowBook(cfg_all_hours().strategies.boost)
    kinds = {"bought": 10.0, "slots full": 20.0, "size too small": 5.0, "bought, real money paused": 8.0,
             "never reached 85%": -70.0, "graduated during the 15s wait at 85%": 40.0, "graduated before 85%": 30.0,
             "back under 85% at the buy": -20.0, "past 97% at the buy": 15.0, "waiting for 85%": -50.0, "": -60.0}
    trades = [shadow(i, DAY + 3600 * (i + 1), r, decision=d) for i, (d, r) in enumerate(kinds.items())]
    kept = eligible(book, trades)
    assert sorted(t.decision for t in kept) == ["bought", "bought, real money paused", "size too small", "slots full"]
    [c] = cohorts(kept, book.result, DAY + 2 * 86400, DAY)
    assert c.n == 4 and abs(c.s - 0.43) < 1e-9          # whatever came after the look still counts
    assert not look_could_buy(shadow(99, DAY, 0.0, decision="waiting for 85%"))   # a watch a restart cut short


def test_the_change_starts_a_new_test(monkeypatch):
    import memebot.strategy.certify as cert

    assert CERT_RESULT_VERSION == 3
    fp = policy_fingerprint(Config(), 1)
    monkeypatch.setattr(cert, "CERT_RESULT_VERSION", 2)
    assert policy_fingerprint(Config(), 1) != fp          # one new test number, with the pending update's
