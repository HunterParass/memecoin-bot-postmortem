"""Checks of the engine on synthetic data (no market data is read). Run: python -I selftest.py"""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder off the path
import common as c  # noqa: E402


def synthetic_daily(start, end, r=0.001, rf_month=0.003, business=False):
    idx = pd.bdate_range(start, end) if business else pd.date_range(start, end, freq="D")
    tr = pd.Series(r, index=idx)
    months = pd.period_range(idx[0], idx[-1], freq="M")
    return c.daily_asset(tr=tr, rf_m=pd.Series(rf_month, index=months), start=idx[0], end=idx[-1])


def test_month_mask_and_costs():
    a = c.monthly_view(synthetic_daily("2021-12-01", "2023-11-30"))
    assert len(a["lr"]) == 24
    mask = c.month_mask(a, {11, 12, 1, 2, 3, 4})
    assert [bool(x) for x in mask[:7]] == [True, True, True, True, True, False, False]  # Dec..Jun
    lm, sw, _ = c.simulate(a, mask, 0.0015)
    # by hand: start in cash, so Dec 2021 is a purchase; then out May 1, in Nov 1, out May 1, in Nov 1 (5)
    v, prev, n_sw = 1.0, False, 0
    for i in range(24):
        if mask[i] != prev:
            v *= 1 - 0.0015
            n_sw += 1
        v *= math.exp(a["lr"][i] if mask[i] else a["lrf"][i])
        prev = mask[i]
    assert sw == n_sw == 5, (sw, n_sw)
    assert abs(math.exp(lm.sum()) - v) < 1e-12
    hold, hsw, _ = c.simulate(a, np.ones(24, bool), 0.0015)
    assert hsw == 1
    # cash spread over the days: each month's cash adds up to log(1 + 0.003)
    assert np.allclose(a["lrf"], math.log1p(0.003))


def test_daily_monthly_agree():
    d = synthetic_daily("2022-01-01", "2022-12-31", r=0.0)
    rng = np.random.default_rng(0)
    d["lr"] = rng.normal(0, 0.02, len(d["lr"]))
    m = c.monthly_view(d)
    for in_months in ({1, 2, 3}, {9}, {10, 11, 12}):
        ld, swd, _ = c.simulate(d, c.month_mask(d, in_months), 0.0015)
        lm, swm, _ = c.simulate(m, c.month_mask(m, in_months), 0.0015)
        assert np.allclose(ld, lm) and swd == swm


def test_yearend_and_santa_windows():
    d = synthetic_daily("1999-11-01", "2002-02-28", business=True)
    ye, sa = c.yearend_mask(d), c.santa_mask(d)
    dates = d["dates"]
    for y in (1999, 2000, 2001):
        dec = np.flatnonzero((dates.year == y) & (dates.month == 12))
        assert ye[dec[-5:]].all() and not ye[dec[:-5]].any()
        assert sa[dec[-5:]].all() and not sa[dec[:-5]].any()
    for y in (2000, 2001, 2002):
        jan = np.flatnonzero((dates.year == y) & (dates.month == 1))
        assert ye[jan].all()
        assert sa[jan[:2]].all() and not sa[jan[2:]].any()
    assert not ye[(dates.month >= 2) & (dates.month <= 11)].any()
    # three Santa windows of 7 days, and the year-end window: 3 stretches (Dec 1999, 2000, 2001 + following Jan)
    assert sa.sum() == 21 and len(c.runs(ye)) == 3


def test_random_masks():
    rng = np.random.default_rng(1)
    lengths = [5, 6, 6, 6, 6, 1]
    ms = c.random_masks(60, lengths, 2000, rng)
    assert (ms.sum(1) == 30).all()
    for m in ms[:300]:
        rr = c.runs(m)
        assert sorted(ln for _, ln in rr) == sorted(lengths)
    # one stretch: every start position equally likely
    one = c.random_masks(12, [3], 24000, rng)
    starts = np.array([c.runs(m)[0][0] for m in one])
    counts = np.bincount(starts, minlength=10)
    assert len(counts) == 10 and counts.min() > 2000 and counts.max() < 2800, counts


def test_block_indices_keep_calendar():
    idx = c.block_indices(60, 12, 500, np.random.default_rng(2))
    assert idx.shape == (500, 60)
    for row in idx:
        assert (np.bincount(row % 12, minlength=12) == 5).all()


def test_bootstrap():
    rng = np.random.default_rng(3)
    h = rng.normal(0.01, 0.05, 120)
    f = np.full(120, 0.002)
    same = c.bootstrap_p(h, h, f, count=2000)
    assert same["p_ret"] == 1.0 and same["p_sharpe"] == 1.0
    better = c.bootstrap_p(h + 0.01, h, f, count=2000)
    assert better["p_ret"] < 0.001 and better["d_cagr"] > 0
    worse = c.bootstrap_p(h - 0.01, h, f, count=2000)
    assert worse["p_ret"] > 0.99
    labels = np.repeat(np.arange(10), 12)
    g = c.bootstrap_p(h + 0.01, h, f, count=500, labels=labels)
    assert g["p_ret"] < 0.01


def test_random_null_rank():
    # an asset that rises only in November-April: the rule in Nov-Apr should beat almost every random placement
    d = synthetic_daily("2011-12-01", "2026-11-30", r=0.0)
    m = c.monthly_view(d)
    cal = np.asarray(m["months"].month)
    m["lr"] = np.where(np.isin(cal, [11, 12, 1, 2, 3, 4]), 0.05, -0.05)
    res = c.random_null(m, c.month_mask(m, {11, 12, 1, 2, 3, 4}), 0.0015, count=2000)
    assert res["p_rand"] < 0.002, res
    res = c.random_null(m, c.month_mask(m, {5, 6, 7, 8, 9, 10}), 0.0015, count=2000)
    assert res["p_rand"] > 0.99, res


def test_month_end_returns_and_drawdown():
    idx = pd.date_range("2022-01-01", "2022-03-31")
    close = pd.Series(np.arange(1, len(idx) + 1, dtype=float), index=idx).drop(pd.Timestamp("2022-02-28"))
    r = c.month_end_returns(close)
    assert list(r.index.astype(str)) == ["2022-02", "2022-03"]
    assert abs(r.iloc[0] - (58 / 31 - 1)) < 1e-12  # Feb uses its latest close (Feb 27 = 58)
    x = np.log([1.0, 1.5, 0.5, 2.0])
    assert abs(c.max_drawdown(x) - (0.75 / 1.5 - 1)) < 1e-12


if __name__ == "__main__":
    n = 0
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            n += 1
            print("ok", name)
    print(f"{n} checks passed")
