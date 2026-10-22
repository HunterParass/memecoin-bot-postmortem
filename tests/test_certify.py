"""The outside review's go/no-go (Oct 15): a betting score on whole days that a lucky look can't fool."""

import random
from datetime import datetime, timezone

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook
from memebot.strategy.certify import (DEFAULT_RESERVE, KV_KEY, Cohort, alpha, cohorts, day_bootstrap, ensure_test,
                                      lines, policy_fingerprint, score)

from .test_report_audit_oct11 import shadow

DAY = datetime(2026, 10, 20, tzinfo=timezone.utc).timestamp()


def days_of(values):
    return [Cohort(f"d{i}", 100, s, 0, 0) for i, s in enumerate(values)]


def test_the_score_grows_only_on_real_profit_and_a_zero_edge_almost_never_reaches_go():
    assert score(days_of([0.0] * 50)) == pytest.approx(1.0)
    assert score(days_of([3.0] * 40)) > 40 > score(days_of([-3.0] * 40))   # the bet sizes are averaged
    # 400 runs of 100 days at a true edge of 0 (100 trades a day: +20% or -80%, mean 0): Ville says at most 2.5% of
    # runs ever reach 40 (test 1's bar), however often it's read
    rng = random.Random(3)
    hits = 0
    for _ in range(400):
        days = []
        for _ in range(100):
            days.append(Cohort("d", 100, sum(0.2 if rng.random() < 0.8 else -0.8 for _ in range(100)), 0, 0))
            if score(days) >= 1 / alpha(1):
                hits += 1
                break
    assert hits / 400 <= 0.04
    # a real +10% a trade gets there in a couple of months in most runs
    ok = 0
    for _ in range(50):
        days = [Cohort("d", 100, sum(0.3 if rng.random() < 0.8 else -0.8 for _ in range(100)), 0, 0) for _ in range(60)]
        ok += score(days) >= 40
    assert ok >= 40


def test_a_day_stops_buying_before_its_loss_budget_and_unsettled_buys_count_as_losses():
    book = ShadowBook(Config().strategies.boost)
    trades = []
    for k in range(12):                            # 12 buys an hour apart, each closing 30 min later at -90%
        t = shadow(k, DAY + k * 3600, -90.0, grad=False, exit_after=1800)
        trades.append(t)
    open_one = shadow(99, DAY + 20 * 3600, 0.0)
    open_one.ret_pct, open_one.exit_ts, open_one.decision = None, None, "bought"
    trades.append(open_one)
    now = DAY + 86400 + 7 * 3600
    [c] = cohorts(trades, book.result, now, DAY)
    assert c.s >= -8.0 - 1e-9 and c.capped > 0 and c.n + c.capped == 13 and c.unresolved == 0
    # not settled yet (6 h after the day): no cohort
    assert cohorts(trades, book.result, DAY + 86400 + 3600, DAY) == []
    # a buy that never settled counts as a total loss
    [c2] = cohorts([open_one], book.result, now, DAY)
    assert c2.unresolved == 1 and c2.s == pytest.approx(-DEFAULT_RESERVE)


def test_a_test_starts_at_the_next_midnight_and_a_settings_change_starts_the_next_one(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    cfg = Config()
    fp = policy_fingerprint(cfg, 5)
    t = ensure_test(store, fp, DAY + 3600)
    assert t == {"j": 1, "start": DAY + 86400, "policy": fp}
    assert ensure_test(store, fp, DAY + 7200) == t                       # unchanged settings: the same test
    cfg.strategies.boost.skip_hours_utc = []
    t1b = ensure_test(store, policy_fingerprint(cfg, 5), DAY + 7200)     # before its first day: it saw nothing,
    assert t1b["j"] == 1 and t1b["policy"] != fp                         # so the new settings take its number
    cfg.strategies.boost.skip_hours_utc = [3]
    t2 = ensure_test(store, policy_fingerprint(cfg, 5), DAY + 86400 + 3600)   # once it has started: a new one
    assert t2["j"] == 2 and alpha(2) == pytest.approx(0.05 / 6)        # the next share of the 5%
    assert ensure_test(store, t2["policy"], DAY + 100 * 86400)["j"] == 3  # retired after 90 days


def test_day_bootstrap_and_the_report_lines(tmp_path):
    groups = [[(True, 0.2)] * 85 + [(False, -0.8)] * 15 for _ in range(10)]
    bs = day_bootstrap(groups, n=500)
    assert bs["p"][0] == pytest.approx(0.85) and bs["mu"][0] == pytest.approx(0.05)
    assert bs["p_star"][0] == pytest.approx(0.8)
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(Config().strategies.boost, store)
    now = DAY + 20 * 86400
    for d in range(16):
        for k in range(8):
            book.trades.append(shadow(d * 10 + k, DAY + d * 86400 + 8 * 3600 + k * 600, 20.0 if k else -80.0,
                                      grad=bool(k)))
    assert "starts at the bot's next restart" in lines(book, store, now)[0]
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "abc12345"})
    out = lines(book, store, now)
    assert out[0].startswith("  real-money certification") and "GO needs 40" in out[0] and "of 1000 buys" in out[0]
    assert any(x.startswith("  day-resampled") and "graduated 88%" in x for x in out)
