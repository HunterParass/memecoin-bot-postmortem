"""Checks of the simulator and the bootstrap on synthetic data (no market data is read). Usage: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def synthetic(n_days=900, seed=1, assets=("SPY", "BTC")):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2014-12-31", periods=n_days)
    sig = np.array([0.01 if a != "BTC" else 0.04 for a in assets])
    r = rng.normal(0.0004, sig, size=(n_days, len(assets)))
    r[0] = 0
    return pd.DataFrame(np.cumprod(1 + r, axis=0), index=days, columns=list(assets))


def test_daily_equals_monthly():
    for assets, w in ((("SPY", "BTC"), [0.9, 0.1]), (("SPY", "TLT", "GLD", "TBILL"), [0.25] * 4)):
        L = synthetic(assets=assets)
        me = C.month_ends(L.index)
        L = L.loc[me[0]:me[-1]]
        c = C.costs_for(list(assets))
        Lm = L.loc[C.month_ends(L.index)]
        R = (Lm.values[1:] / Lm.values[:-1])[None, :, :]
        months = Lm.index[1:].month
        for sch in ("monthly", "quarterly", "annual", "band", "browne", "never"):
            d = C.simulate(L, w, sch, c)
            dm = d["values"].loc[Lm.index[1:]].values
            pv, pc = C.simulate_paths(R, w, sch, c, months, list(assets))
            assert np.allclose(dm, pv[0], rtol=1e-10), (assets, sch)
            assert np.isclose(d["costs"], pc[0], rtol=1e-9), (assets, sch, d["costs"], pc[0])
    print("daily and monthly simulators agree on every schedule")


def test_never_and_costs():
    L = synthetic()
    w, c = np.array([0.9, 0.1]), np.array([0.0002, 0.0015])
    d = C.simulate(L, w, "never", c)
    exp = (C.V0 * w * (1 - c) * (L.values / L.values[0])).sum(axis=1)
    assert np.allclose(d["values"].values, exp)
    assert d["n_rebal"] == 0 and np.isclose(d["costs"], C.V0 * (w * c).sum())
    # a rebalance lands exactly on target, and its cost is the cost rate times the trades
    h = np.array([[1500.0, 400.0]])
    hn, cst, tr = C._rebalance(h, w, c)
    assert np.allclose(hn / hn.sum(), w)
    assert np.isclose(cst[0], (c * np.abs(hn[0] - h[0])).sum())
    assert np.isclose(hn.sum() + cst[0], h.sum())
    # zero costs, flat prices: the value never moves
    flat = pd.DataFrame(1.0, index=L.index, columns=L.columns)
    assert np.allclose(C.simulate(flat, w, "monthly", np.zeros(2))["values"], C.V0)
    print("never-rebalanced path and costs are right")


def test_bands():
    days = pd.DatetimeIndex(pd.to_datetime(["2020-12-31", "2021-01-29", "2021-02-26", "2021-03-31"]))
    # BTC doubles in January (10% -> about 18%: outside 5-15%, rebalance), then nothing
    L = pd.DataFrame({"SPY": [1, 1, 1, 1.0], "BTC": [1, 2, 2, 2.0]}, index=days)
    d = C.simulate(L, [0.9, 0.1], "band", np.zeros(2))
    assert d["n_rebal"] == 1 and d["events"][0][0] == "2021-01-29"
    # BTC +40% (10% -> 13.5%: inside the band, no trade)
    L2 = pd.DataFrame({"SPY": [1, 1, 1, 1.0], "BTC": [1, 1.4, 1.4, 1.4]}, index=days)
    assert C.simulate(L2, [0.9, 0.1], "band", np.zeros(2))["n_rebal"] == 0
    # the 5% sleeve's band is 2.5-7.5%: BTC +60% (5% -> 7.8%) trades
    L3 = pd.DataFrame({"SPY": [1, 1, 1, 1.0], "BTC": [1, 1.6, 1.6, 1.6]}, index=days)
    assert C.simulate(L3, [0.95, 0.05], "band", np.zeros(2))["n_rebal"] == 1
    # Browne: gold from 25% to 36% trades, to 34% does not
    cols = ["SPY", "TLT", "GLD", "TBILL"]
    up = lambda g: pd.DataFrame([[1, 1, 1, 1], [1, 1, g, 1], [1, 1, g, 1], [1, 1, g, 1]], index=days,  # noqa: E731
                                columns=cols, dtype=float)
    assert C.simulate(up(1.70), [0.25] * 4, "browne", np.zeros(4))["n_rebal"] == 1  # 1.7/4.7 = 36%
    assert C.simulate(up(1.55), [0.25] * 4, "browne", np.zeros(4))["n_rebal"] == 0  # 1.55/4.55 = 34%
    # the final close never trades
    L4 = pd.DataFrame({"SPY": [1, 1, 1, 1.0], "BTC": [1, 1, 1, 3.0]}, index=days)
    assert C.simulate(L4, [0.9, 0.1], "monthly", np.full(2, 0.01))["n_rebal"] == 2
    print("bands trade when (and only when) a part leaves its band")


def test_metrics_and_bootstrap():
    idx = C.boot_index(60, B=500, block=6, seed=3)
    assert idx.shape == (500, 60) and idx.min() >= 0 and idx.max() < 60
    assert np.all((np.diff(idx[:, :6], axis=1) % 60) == 1)  # blocks are consecutive, wrapping around
    v = np.array([C.V0 * 1.01 ** (i + 1) for i in range(24)])
    assert np.isclose(C.cagr(v), 1.01 ** 12 - 1)
    r = C.month_returns(v)
    assert np.allclose(r, 0.01)
    dd, i, j = C.max_dd(np.array([2100, 1800, 1900, 2200, 1100.0]))
    assert np.isclose(dd, 1100 / 2200 - 1) and i == 4 and j == 3
    assert C.p_boot(1.0, np.full(99, 1.0)) == 0.01  # no resample at or beyond 2d: the floor 1/(B+1)
    assert C.p_boot(1.0, np.full(99, 2.5)) == 1.0
    print("metrics and bootstrap behave")


if __name__ == "__main__":
    test_daily_equals_monthly()
    test_never_and_costs()
    test_bands()
    test_metrics_and_bootstrap()
    print("selftest passed")
