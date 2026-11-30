"""Synthetic checks of the machinery (no market data): the lag, costs, the sleeve, the mix weight, the spell shuffle,
month compounding and the bootstrap. Run: /home/user/ClaudeBot/.venv/bin/python -I selftest.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def close(a, b, tol=1e-12):
    assert abs(a - b) < tol, (a, b)


def main():
    days = pd.bdate_range("2020-01-01", periods=10)
    # the lag: signal on at close of day 2 -> traded at close of day 3 -> held over day 4
    sig = pd.Series(0, index=days)
    sig.iloc[2] = 1
    held = C.held_from_signal(sig, days, lag=1)
    assert list(held) == [0, 0, 0, 0, 1, 0, 0, 0, 0, 0], held
    held0 = C.held_from_signal(sig, days, lag=0)
    assert list(held0) == [0, 0, 0, 1, 0, 0, 0, 0, 0, 0], held0
    # a missing signal keeps the previous one
    sig2 = pd.Series([1, np.nan, np.nan, 0, 0, 0, 0, 0, 0, 0], index=days)
    assert list(C.held_from_signal(sig2, days)) == [0, 0, 1, 1, 1, 0, 0, 0, 0, 0]

    # costs: entry on day 1, a switch out and back in
    c = 0.0015
    r = C.switch_returns([1, 1, 0, 0, 1], [0.1] * 5, [0.0] * 5, c)
    close(r[0], 1.1 * (1 - c) - 1)
    close(r[1], 0.1)
    close(r[2], -c)
    close(r[3], 0.0)
    close(r[4], 1.1 * (1 - c) - 1)
    # vectorized rows agree with single runs
    m = C.switch_returns(np.array([[1, 1, 0, 0, 1], [0, 0, 0, 0, 0]]), [0.1] * 5, [0.01] * 5, c)
    assert np.allclose(m[0], C.switch_returns([1, 1, 0, 0, 1], [0.1] * 5, [0.01] * 5, c))
    assert np.allclose(m[1], 0.01)
    hr = C.hold_returns([0.01, 0.02], 0.0006)
    close(hr[0], 1.01 * (1 - 0.0006) - 1)
    close(hr[1], 0.02)

    # the sleeve: w = 0 is SPY with its entry cost; costs 0 and the sleeve always in T-bills at 0% is 0.9 x SPY
    n = 60
    rng = np.random.default_rng(1)
    spy = rng.normal(0.0005, 0.01, n)
    fund = rng.normal(0.002, 0.04, n)
    rf = np.zeros(n)
    me = np.zeros(n, dtype=bool)
    me[[19, 39, 59]] = True
    s0 = C.sleeve_returns(np.ones(n), fund, rf, spy, me, w=0.0)
    assert np.allclose(np.prod(1 + s0), (1 - C.COST_SPY) * np.prod(1 + spy))
    s1 = C.sleeve_returns(np.zeros(n), fund, rf, spy, me, w=0.1, c_fund=0, c_spy=0)
    lvl = 0.1 + 0.9 * np.cumprod(1 + spy[:20])
    close(np.prod(1 + s1[:20]), lvl[-1], 1e-10)
    # rebalanced monthly: with no costs, month 2 grows by 0.1 + 0.9 x SPY's month 2
    close(np.prod(1 + s1[20:40]), 0.1 + 0.9 * np.prod(1 + spy[20:40]), 1e-10)
    # vectorized rows agree with single runs
    H = (rng.random((3, n)) > 0.5).astype(float)
    sv = C.sleeve_returns(H, fund, rf, spy, me)
    for k in range(3):
        assert np.allclose(sv[k], C.sleeve_returns(H[k], fund, rf, spy, me))

    # months
    d2 = pd.bdate_range("2021-01-28", periods=6)   # Jan 28, 29, Feb 1, 2, 3, 4
    starts, per = C.month_ids(d2)
    assert list(starts) == [0, 2] and str(per[1]) == "2021-02"
    mo = C.to_months([0.1, 0.1, 0.0, 0.0, -0.5, 0.0], starts)
    close(mo[0], 0.21, 1e-12)
    close(mo[1], -0.5, 1e-12)

    # mix weight: a strategy as volatile as SPY -> 1; half as volatile with constant cash -> about 0.5
    b = rng.normal(0.01, 0.04, 120)
    f = np.full(120, 0.002)
    assert C.mix_weight(b, b, f) == 1.0
    close(C.mix_weight(0.5 * b, b, f), 0.5, 1e-6)
    mm = C.mix_monthly(b, f, 1.0, c_spy=0.0)
    assert np.allclose(mm, b)

    # spell shuffle keeps time in, switches and the start
    st = np.array([1] * 5 + [0] * 3 + [1] * 2 + [0] * 7 + [1] * 4)
    sh = C.shuffled_states(st, 200, seed=3)
    assert (sh.sum(axis=1) == st.sum()).all()
    assert (np.abs(np.diff(sh, axis=1)).sum(axis=1) == np.abs(np.diff(st)).sum()).all()
    assert (sh[:, 0] == st[0]).all()
    assert len({tuple(x) for x in sh}) > 1

    # bootstrap: the same series -> P about 1 (no edge); a clearly better one -> small P
    x = rng.normal(0.01, 0.04, 120)
    t = C.boot_tests(x, x, x, f, nboot=2000)
    assert t["p_return"] > 0.4 and t["p_sharpe"] > 0.4, t
    t = C.boot_tests(x + 0.02, x, x, f, nboot=2000)
    assert t["p_return"] < 0.01 and t["p_sharpe"] < 0.01, t

    # summary on a toy series
    d3 = pd.bdate_range("2018-02-01", "2018-03-30")
    rr = np.full(len(d3), 0.001)
    rr[list(d3).index(pd.Timestamp("2018-02-05"))] = -0.5
    row = C.summary(rr, d3, np.zeros(len(d3)), d3[0] - pd.Timedelta(days=1), d3[-1])
    assert row["worst_day_date"] == "2018-02-05" and row["day_2018-02-05"] == -0.5
    assert row["worst_month_date"] == "2018-02"
    print("selftest: all passed")


if __name__ == "__main__":
    main()
