"""The "below the plan" warning (memebot/strategy/below_plan.py, registered Nov 7): the frozen numbers are sane, the
score follows the ledger's written days from its start, offered buys index the bar, and it is shown only at the
costs its bar was set in. Report only: it never touches the certification."""

from dataclasses import asdict
from datetime import datetime, timezone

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
    t0 = datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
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
    score, first = bp.path(days[1:])
    want = sum((1 + lam * (1.0 + 2.0)) ** 10 for lam in bp.LAMS) / len(bp.LAMS)
    assert score == pytest.approx(want)
    assert first is None and len(out) == 1


def test_a_run_of_bad_days_warns_and_keeps_its_first_day(monkeypatch):
    monkeypatch.setattr(bp, "G_TABLE", tuple([0.0] + [0.5] * 120))
    days = [cohort(f"2026-11-{d:02d}", 40, -6.0) for d in range(8, 31)]
    score, first = bp.path(days)
    assert score >= bp.FIRE and first is not None and first > "2026-11-08"
    out = bp.lines(default_book(), store_with(days, start="2026-11-08"), 0.0)
    assert out[1].startswith(f"  BELOW THE PLAN since {first}")


def test_good_days_never_warn():
    days = [cohort(f"2026-11-{d:02d}", 40, 3.0) for d in range(8, 30)]
    assert bp.path(days)[1] is None


def test_no_test_or_no_days():
    assert bp.lines(default_book(), Store({}), 0.0) == []
    out = bp.lines(default_book(), store_with([]), 0.0)
    assert "starts with the ledger's first day from 2026-11-08" in out[0]
