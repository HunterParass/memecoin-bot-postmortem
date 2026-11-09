"""The "below the plan" warning (memebot/strategy/below_plan.py, registered Nov 7): the frozen numbers are sane, the
score follows the ledger's written days from its start, offered buys index the bar, and it is shown only at the
costs its bar was set in. Report only: it never touches the certification."""

from dataclasses import asdict
from datetime import UTC, datetime

import pytest

from memebot.config import Config
from memebot.risk.costs import CostModel
from memebot.strategy import below_plan as bp
from memebot.strategy import certify
from memebot.strategy.boost import ShadowBook


def default_book():
    return ShadowBook(Config().strategies.boost, None, costs=CostModel(Config().execution))


class Store:
    def __init__(self, kv):
        self.kv = kv

    def kv_get(self, key):
        return self.kv.get(key)


def store_with(days, start="2026-11-05"):
    t0 = datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=UTC).timestamp()
    test = {"j": 3, "start": t0, "policy": "5875f66c"}
    led = {"j": 3, "start": t0, "policy": "5875f66c", "days": [asdict(c) for c in days]}
    return Store({certify.KV_KEY: test, certify.LEDGER_KEY: led})


def cohort(day, n, s, capped=0):
    return certify.Cohort(day=day, n=n, s=s, capped=capped, unresolved=0)


def test_the_frozen_numbers_are_sane():
    assert len(bp.G_TABLE) == 121 and bp.G_TABLE[0] == 0.0
    assert all(1 + lam * (min(bp.G_TABLE) - bp.DAY_CAP) > 0 for lam in bp.LAMS)   # a +20 day can't zero a bet
    assert bp.CHECK_LINE
    assert bp.costs_match(default_book())                     # the defaults the bar was set in


def test_other_costs_hide_it():
    book = default_book()
    book.costs = type(book.costs)(**{**asdict(book.costs), "buy_pct": book.costs.buy_pct + 1})
    out = bp.lines(book, store_with([cohort("2026-11-08", 30, -5.0)]), 0.0)
    assert out == ["  below the plan (report only): not shown, its bar was set at the book's default costs"]


def test_days_before_its_start_dont_count_and_offered_buys_index_the_bar(monkeypatch):
    monkeypatch.setattr(bp, "G_TABLE", tuple([0.0] + [1.0] * 120))
    days = [cohort("2026-11-07", 30, -30.0)] + [cohort(f"2026-11-{d:02d}", 10, -2.0, capped=5) for d in range(8, 18)]
    out = bp.lines(default_book(), store_with(days), 0.0)
    assert "after 10 days from 2026-11-08" in out[0]          # Nov 7's loss isn't read
    score, first = bp.path(days[1:], 1.0)
    want = sum((1 + lam * (1.0 + 2.0)) ** 10 for lam in bp.LAMS) / len(bp.LAMS)
    assert score == pytest.approx(want)
    assert first is None and len(out) == 1


def test_a_run_of_bad_days_warns_and_keeps_its_first_day(monkeypatch):
    monkeypatch.setattr(bp, "G_TABLE", tuple([0.0] + [0.5] * 120))
    days = [cohort(f"2026-11-{d:02d}", 40, -6.0) for d in range(8, 31)]
    score, first = bp.path(days, 1.0)
    assert score >= bp.FIRE and first is not None and first > "2026-11-08"
    out = bp.lines(default_book(), store_with(days, start="2026-11-08"), 0.0)
    assert out[1].startswith(f"  BELOW THE PLAN since {first}")


def test_good_days_never_warn():
    days = [cohort(f"2026-11-{d:02d}", 40, 3.0) for d in range(8, 30)]
    assert bp.path(days, 1.0)[1] is None


def test_no_test_or_no_days():
    assert bp.lines(default_book(), Store({}), 0.0) == []
    out = bp.lines(default_book(), store_with([]), 0.0)
    assert "starts with the ledger's first day from 2026-11-08" in out[0]


def test_w1_an_unscored_buy_counts_zero_and_leaves_the_offered_count(monkeypatch):
    """REVIEW15 W1 (Nov 9): the warning gives back the ledger's -reserve for each unscored buy and drops it from N."""
    monkeypatch.setattr(bp, "G_TABLE", tuple(float(i) / 100 for i in range(121)))
    res = 1.0046
    with_unscored = certify.Cohort(day="2026-11-08", n=30, s=2.0 - 3 * res, capped=2, unresolved=3)
    scored_only = certify.Cohort(day="2026-11-08", n=27, s=2.0, capped=2, unresolved=0)
    assert bp.path([with_unscored], res)[0] == pytest.approx(bp.path([scored_only], res)[0])
    out = bp.lines(default_book(), store_with([with_unscored], start="2026-11-08"), 0.0)
    assert "3 unscored buys counted 0 here" in out[0]


def test_w2_the_score_carries_across_tests_under_the_same_settings(monkeypatch):
    """REVIEW15 W2 (Nov 9): a test retired by its 90 days alone doesn't restart the warning; a settings change does."""
    monkeypatch.setattr(bp, "G_TABLE", tuple([0.0] + [0.5] * 120))
    old = [cohort(f"2026-11-{d:02d}", 40, -6.0) for d in range(8, 20)]
    new = [cohort(f"2026-11-{d:02d}", 40, -6.0) for d in range(20, 31)]
    t_old = datetime(2026, 11, 8, tzinfo=UTC).timestamp()
    t_new = datetime(2026, 11, 20, tzinfo=UTC).timestamp()

    def store(policy_old):
        return Store({certify.KV_KEY: {"j": 4, "start": t_new, "policy": "5875f66c"},
                      certify.LEDGER_KEY: {"j": 4, "start": t_new, "policy": "5875f66c",
                                           "days": [asdict(c) for c in new]},
                      f"{certify.LEDGER_KEY}_3": {"j": 3, "start": t_old, "policy": policy_old,
                                                  "days": [asdict(c) for c in old]}})

    same = bp.lines(default_book(), store("5875f66c"), 0.0)
    assert "after 23 days from 2026-11-08" in same[0]
    assert bp.path(old + new, 1.0)[0] == pytest.approx(float(same[0].split(": ")[1].split()[0]), rel=1e-2)
    changed = bp.lines(default_book(), store("1eef0000"), 0.0)
    assert "after 11 days from 2026-11-20" in changed[0]
