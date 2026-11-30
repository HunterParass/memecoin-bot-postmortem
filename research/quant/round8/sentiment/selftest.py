"""Synthetic checks of the engines (PLAN section 8, step 3). No real data is read. Run: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402


def close(a, b, tol=1e-12):
    assert abs(a - b) < tol, (a, b)


def test_state_machine():
    s = C.state_machine(pd.Series([50, 20, 50, 80, 60, np.nan, 24, 75, 76]), 25, 75)
    assert list(s) == [0, 1, 1, 0, 0, 0, 1, 1, 0], list(s)


def test_position_lag():
    st = pd.Series([0, 1, 1, 0], dtype=np.int8)
    assert list(C.position_from_state(st)) == [0, 0, 1, 1]


def test_fng_known():
    v = pd.Series([1.0, 2.0, 3.0])
    assert list(C.fng_known(v, 0)) == [1.0, 2.0, 3.0]
    assert np.isnan(C.fng_known(v, 1).iloc[0])


def test_lump_costs():
    rb = np.array([0.10, 0.0, -0.10, 0.05])
    rc = np.array([0.001, 0.001, 0.001, 0.001])
    hold = C.lump_returns(np.ones(4), rb, rc)
    close(hold[0], (1 - C.COST) * 1.10 - 1)
    close(hold[1], 0.0)
    r = C.lump_returns(np.array([0, 1, 1, 0]), rb, rc)
    close(r[0], 0.001)
    close(r[1], (1 - C.COST) * 1.0 - 1)
    close(r[2], -0.10)
    close(r[3], (1 - C.COST) * 1.001 - 1)


def test_dca_pot():
    T = 15
    rb = np.zeros(T)
    rb[8] = 1.0  # coins double on day 8
    rc = np.zeros(T)
    buy = C.buy_mask(T)  # days 0, 7, 14
    V, BV, F = C.dca(rb, rc, buy, np.full(T, 150.0), 100.0)
    # day 0: pot 100, buys 100 -> coins 99.85; day 7: pot 100, buys 100 -> coins 199.7; day 8 doubles -> 399.4
    close(BV[0, 7], 100 * (1 - C.COST) * 2)
    close(BV[0, 8], 100 * (1 - C.COST) * 4)
    close(V[0, -1] - BV[0, -1], 0.0)
    assert F[0].sum() == 300
    V2, BV2, _ = C.dca(rb, rc, buy, np.full(T, 25.0), 100.0)
    close(V2[0, 7] - BV2[0, 7], 150.0)  # 75 left each week
    # selling 10% of coins on day 8
    sf = np.zeros(T)
    sf[8] = 0.1
    V3, BV3, _ = C.dca(rb, rc, buy, np.full(T, 100.0), 100.0, sell_frac=sf)
    close(BV3[0, 8], 0.9 * 100 * (1 - C.COST) * 4)
    close(V3[0, 8] - BV3[0, 8], 0.1 * 100 * (1 - C.COST) * 4 * (1 - C.COST))


def test_twr():
    V = np.array([[100.0, 110.0, 220.0]])
    F = np.array([[100.0, 0.0, 100.0]])
    w = C.twr(V, F)[0]
    assert np.isnan(w[0])
    close(w[1], 0.1)
    close(w[2], 120 / 110 - 1)


def test_hash_ribbons():
    n = 40
    idx = pd.date_range("2020-01-01", periods=n)
    hr30 = pd.Series(np.r_[np.full(5, 2.0), np.full(5, 1.0), np.full(n - 10, 2.0)], index=idx)
    hr60 = pd.Series(np.full(n, 1.5), index=idx)
    # price rising from day 25 on: SMA10 > SMA20 once the rise is long enough
    price = pd.Series(np.r_[np.full(25, 100.0), 100 + np.arange(1, n - 24) * 5.0], index=idx)
    st, ev = C.hash_ribbon_state(hr30, hr60, price, cm_lag=1)
    kinds = [k for _, k in ev]
    assert kinds == ["capitulation", "recovery", "buy"], ev
    cap_day = [d for d, k in ev if k == "capitulation"][0]
    assert cap_day == idx[6]  # HR30 < HR60 on day 5, known at the close of day 6
    rec_day = [d for d, k in ev if k == "recovery"][0]
    assert rec_day == idx[11]
    buy_day = [d for d, k in ev if k == "buy"][0]
    assert buy_day == idx[25] and st[buy_day] == 1 and st.iloc[:idx.get_loc(buy_day)].sum() == 0
    # a capitulation after the buy sells
    hr30b = hr30.copy()
    hr30b.iloc[36:] = 1.0
    st2, ev2 = C.hash_ribbon_state(hr30b, hr60, price, cm_lag=1)
    assert [k for _, k in ev2][-2:] == ["capitulation", "sell"] and st2.iloc[-1] == 0


def test_s2f():
    p = pd.Series([1.0, 2.0, 3.0])
    m = pd.Series([2.0, 2.0, 2.0])
    d = C.s2f_deviation(p, m, cm_lag=1)
    assert np.isnan(d.iloc[0]) and d.iloc[1] == 1.0


def test_random_binary():
    rng = np.random.default_rng(0)
    seq = np.array([0] * 5 + [1] * 10 + [0] * 3 + [1] * 7)
    R = C.random_binary(rng, seq, 500)
    for r in R:
        sp = C.spells(list(r))
        assert r[0] == 0 and r.sum() == seq.sum() and len(sp) == 4
    assert len({tuple(r) for r in R}) > 50
    L = C.random_levels(rng, np.array([1.0] * 3 + [0.5] * 4 + [1.5] * 2 + [1.0] * 5), 200)
    assert all(sorted(r) == sorted([1.0] * 8 + [0.5] * 4 + [1.5] * 2) for r in L)


def test_bootstrap():
    rng = np.random.default_rng(1)
    dates = pd.date_range("2021-12-01", "2026-11-29")
    bl = C.month_blocks(dates, rng, 50)
    assert all(abs(len(b) - len(dates)) < 100 for b in bl)
    # a large real edge gives a small P; no edge gives P near 0.5
    x = rng.normal(0.002, 0.01, size=len(dates))
    st = [x[b].mean() for b in C.month_blocks(dates, rng, 2000)]
    assert C.p_boot(x.mean(), st) < 0.01
    y = rng.normal(0.0, 0.01, size=len(dates))
    y = y - y.mean()
    st = [y[b].mean() for b in C.month_blocks(dates, rng, 2000)]
    assert 0.3 < C.p_boot(1e-12, st) < 0.7
    assert C.p_rand(1.0, [0.0] * 99) == 0.01


def test_metrics():
    r = np.full(365, (1.1) ** (1 / 365) - 1)
    close(float(C.cagr(r)), 0.1, 1e-9)
    close(C.max_dd([1, 2, 1, 3, 1.5]), -0.5)
    assert np.isnan(C.sharpe(np.zeros(10), np.zeros(10)))


if __name__ == "__main__":
    np.seterr(all="ignore")
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            n += 1
    print(f"selftest: {n} tests passed")
