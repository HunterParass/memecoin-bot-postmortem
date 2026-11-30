"""Checks of score.py's mechanics on synthetic data (no downloads). Usage: python -I selftest.py"""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import score as S  # noqa: E402

UTC = dt.timezone.utc


def t(s):
    return S.tsd(s)


def test_accruals_and_sell():
    # a 3-day Launchpool, listing 30 h after the start; 2 overlapping pools for the first day only
    r = {"program": "launchpool", "token": "AAA", "key": "AAA", "announce_utc": "2024-01-01 00:00",
         "accrual_start_utc": "2024-01-02 00:00", "accrual_end_utc": "2024-01-05 00:00",
         "reward_to_bnb": "300", "eligible_bnb": "100", "split_weight": "1"}
    r2 = dict(r, token="BBB", key="BBB", accrual_end_utc="2024-01-03 00:00")
    w = S.split_weights([r, r2])
    assert w["AAA"] == [0.5, 1.0, 1.0] and w["BBB"] == [0.5]
    t1 = t("2024-01-03 06:00")
    pre, post = S.accruals(r, t1, w)
    total = pre + sum(post.values())
    assert abs(total - 3 * (0.5 + 1 + 1) / 3) < 1e-9, total  # reward/eligible x mean weight
    assert abs(pre - (0.5 + 0.25)) < 1e-9, pre  # day 1 at half weight + 6 h of day 2
    # prices: $2 at every minute of the first day, daily closes $3
    mins = S.Minutes({t1 + 60 * i: (2.0, 1.0) for i in range(2 * 1440)})
    d1 = {dt.date(2024, 1, 3): 3.0, dt.date(2024, 1, 4): 3.0}
    ev = S.sell((pre, post), (t1, mins, d1), "first_hour")
    first = [e for e in ev if e[0] == t1 + 3600][0]
    assert abs(first[3] - 0.75 * 2 * (1 - S.COST["first_hour"])) < 1e-9
    later = [e for e in ev if e[0] != t1 + 3600]
    assert len(later) == 2 and all(abs(e[2] / 3.0 - post[e[1]]) < 1e-9 for e in later)
    # the day-1 rule sells day 3's amount (closing before T1 + 24 h) with the batch
    ev1 = S.sell((pre, post), (t1, mins, d1), "day1")
    assert len(ev1) == 2 and ev1[0][0] == t1 + 86400


def test_hodler_rules():
    r = {"program": "hodler", "announce_utc": "2025-01-10 08:00", "per_bnb_tokens": "2", "key": "H"}
    assert S.accruals(r, t("2025-01-11 12:00"), {}) == (2.0, {})
    pre, post = S.accruals(r, t("2024-12-01 00:00"), {})  # already trading: the next day's close
    assert pre == 0 and post == {dt.date(2025, 1, 11): 2.0}


def test_price_at():
    m = S.Minutes({0: (1.0, 1.0), 60: (2.0, 0.0), 120: (3.0, 1.0)})
    assert m.price_at(60) == 1.0  # bar [0, 60) closed at 1
    assert m.price_at(180) == 3.0
    assert m.price_at(150) == 1.0  # bar at 60 had no trades: the last trade before


def test_bootstrap_and_stats():
    rng = np.random.default_rng(0)
    a = rng.normal(0.01, 0.05, 36)
    same = S.bootstrap(a, a)
    assert same["gap_cagr"] == 0 and same["P_cagr"] > 0.5
    better = S.bootstrap(a + 0.05, a)
    assert better["P_cagr"] < 0.001 and better["uncentred_cagr"] == 0.0
    assert abs(S.cagr(np.full(12, 0.01)) - (1.01 ** 12 - 1)) < 1e-12
    m = S.bootstrap(a + 0.001, a, kind="mean")
    assert m["P"] < 0.001


def test_month_ends_and_switch():
    vals = {dt.date(2024, 1, 31): 100.0, dt.date(2024, 2, 15): 110.0, dt.date(2024, 2, 29): 120.0,
            dt.date(2024, 3, 31): 90.0}
    r, ends, _ = S.month_ends(vals)
    assert ends == [dt.date(2024, 2, 29), dt.date(2024, 3, 31)] and np.allclose(r, [0.2, -0.25])
    p = S.switch_path(np.array([0.1, 0.1]), np.array([0.0, 0.0]), [1, 0], prev_state=1)
    assert abs(p[0] - 0.1) < 1e-12 and abs(p[1] - ((1 - S.COST["buy"]) ** 2 - 1)) < 1e-12


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
