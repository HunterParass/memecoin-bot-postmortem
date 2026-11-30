"""Checks of the machinery on synthetic data (no market data is read). Run: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c  # noqa: E402


def test_roll_dates():
    days = pd.bdate_range("2014-01-01", "2025-12-31")
    days = days[~days.isin(pd.to_datetime(["2014-04-18", "2025-04-18"]))]   # Good Fridays (exchange holidays)
    r = c.roll_dates(days)
    assert pd.Timestamp("2016-01-15") in r and pd.Timestamp("2016-02-19") in r
    assert pd.Timestamp("2014-04-17") in r and pd.Timestamp("2025-04-17") in r   # the day before the holiday
    assert pd.Timestamp("2026-11-20") in c.roll_dates(pd.bdate_range("2026-11-01", "2026-11-27"))
    assert len(r) == 12 * 12


def test_grid_and_costs():
    idx = pd.bdate_range("2020-01-01", periods=300)
    r = pd.Series(0.001, index=idx)
    g = c.grid_returns(r, idx[[0, 21, 42]])
    assert np.allclose(g.values, 1.001 ** 21 - 1)
    lvl = pd.Series(100.0, index=idx)
    nd = c.net_daily(lvl, 0.0252)
    assert nd.iloc[0] == 0.0 and np.allclose(nd.values[1:], -0.0001)
    g2 = c.grid_returns(nd, idx[[0, 10]])         # a grid starting on the base day itself
    assert np.allclose(g2.values, 0.9999 ** 10 - 1)


def test_mix_weight():
    rng = np.random.default_rng(1)
    b = rng.normal(0.008, 0.045, 400)
    f = np.full(400, 0.002)
    s = 0.6 * b + 0.4 * f + rng.normal(0, 0.0001, 400)
    w = c.mix_weight(s, b, f)
    assert abs(w - 0.6) < 0.01, w
    assert c.mix_weight(2 * b, b, f) == 1.0


def test_spell_shuffle():
    rng = np.random.default_rng(2)
    st = np.array([1, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1, 1])
    for _ in range(200):
        x = c.shuffle_spells(st, rng)
        assert x.sum() == st.sum() and len(x) == len(st)
        assert sorted(n for v, n in c.spells(x) if v == 1) == sorted(n for v, n in c.spells(st) if v == 1)
        assert [v for v, _ in c.spells(x)] == [v for v, _ in c.spells(st)]


def test_bootstrap_size_and_power():
    """Under no difference the one-sided P falls below 0.05 about 5% of the time; with a big edge, nearly always."""
    rng = np.random.default_rng(3)
    small, power = 0, 0
    n_sets = 120
    for i in range(n_sets):
        b = rng.normal(0.008, 0.045, 130)
        f = np.full(130, 0.001)
        s = b + rng.normal(0, 0.01, 130)           # same expected return and Sharpe (a bit more noise)
        p = c.boot_tests(s, b, f, 12, 1.0, seed=i, nboot=1000)["p_sharpe"]
        small += p < 0.05
        s2 = b + 0.004 + rng.normal(0, 0.005, 130)  # a clear edge
        power += c.boot_tests(s2, b, f, 12, 1.0, seed=i, nboot=1000)["p_sharpe"] < 0.05
    assert small / n_sets < 0.12, small / n_sets
    assert power / n_sets > 0.8, power / n_sets
    print(f"bootstrap: false positives {small / n_sets:.3f} at 0.05; power on a clear edge {power / n_sets:.2f}")


def test_random_timing():
    rng = np.random.default_rng(4)
    on = rng.normal(0.005, 0.03, 120)
    off = np.full(120, 0.001)
    st = (rng.random(120) < 0.7).astype(int)
    p = c.random_timing_p(st, on, off, off, 12, nrand=500)
    assert 0 < p <= 1
    perfect = (on > off).astype(int)                # hindsight timing must look very good
    assert c.random_timing_p(perfect, on, off, off, 12, nrand=500) < 0.01


def test_metrics():
    assert abs(c.max_dd([0.1, -0.5, 0.2]) + 0.5) < 1e-12
    assert abs(c.cagr([0.21] * 12, 2.0) - (1.21 ** 6 - 1)) < 1e-12
    sh = c.payoff_shape(np.array([0.01, 0.01, -0.04]))
    assert abs(sh["worst_erases_up_months"] - 4.0) < 1e-12


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
