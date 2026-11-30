"""Self-test of the arithmetic on synthetic data (no downloaded file is read). Usage: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def close(a, b, tol=1e-9):
    assert abs(a - b) <= tol, (a, b)


def test_premium_formula():
    # K = B x U x F x 1.05 must give p = 5%.
    B, U, F = 50000.0, 0.998, 1300.0
    K = B * U * F * 1.05
    close(K / (B * U * F) - 1, 0.05)


def test_positions_lag_and_windows():
    days = pd.date_range("2020-01-01", periods=30, freq="D", tz="UTC")
    P = pd.Series(0.0, index=days)
    P.iloc[10] = 0.06  # one frothy day (Jan 11)
    P.iloc[20] = -0.02  # one discount day (Jan 21)
    rule_days = days[1:]
    pos = C.positions(P, rule_days, "level_out", 0.05)
    s = pd.Series(pos, index=rule_days)
    assert s[days[10]] == 1.0  # the frothy day itself is still in (the signal is not known yet)
    assert s[days[11]] == 0.0  # out on the next rule day
    assert s[days[12]] == 1.0  # back in once the premium is below the line
    pos = C.positions(P, rule_days, "level_disc", 0.0)
    s = pd.Series(pos, index=rule_days)
    assert s[days[20]] == 0.0
    assert all(s[days[21:28]] == 1.0) and s[days[28]] == 0.0  # in for exactly 7 rule days after the signal day
    assert s[days[1:20]].sum() == 0.0


def test_relative_signal():
    days = pd.date_range("2020-01-01", periods=200, freq="D", tz="UTC")
    P = pd.Series(0.03, index=days)
    P.iloc[150] = 0.08
    S = C.rel_signal(P)
    assert np.isnan(S.iloc[59]) and not np.isnan(S.iloc[60])
    close(S.iloc[150], 0.05)
    close(S.iloc[151], 0.0)


def test_costs():
    r = np.array([0.10, 0.10, 0.10])
    pos = np.array([1.0, 0.0, 1.0])
    got = C.strategy_returns(pos, r, cost=0.001, start_pos=0.0)
    close(got[0], 0.999 * 1.1 - 1)
    close(got[1], 0.999 - 1)
    close(got[2], 0.999 * 1.1 - 1)
    hold = C.strategy_returns(np.ones(3), r, cost=0.001, start_pos=0.0)
    close(np.prod(1 + hold), 0.999 * 1.1 ** 3)
    assert C.switches(pos) == 3


def test_weekly_and_stats():
    r = np.full(14, 0.01)
    w = C.weekly(r)
    assert len(w) == 2
    close(w[0], 1.01 ** 7 - 1)
    close(C.cagr(np.full(52, 0.01), 52), 1.01 ** 52 - 1)
    close(C.max_drawdown([0.1, -0.5, 0.2]), -0.5)


def test_shuffle_keeps_spells():
    rng = np.random.default_rng(0)
    pos = np.array([1, 1, 0, 0, 0, 1, 0, 1, 1, 1, 1, 0], float)
    for _ in range(200):
        p = C.shuffle_positions(pos, rng)
        assert len(p) == len(pos) and p.sum() == pos.sum() and p[0] == pos[0]
        assert C.switches(p, start_pos=p[0]) == C.switches(pos, start_pos=pos[0])
        assert sorted(n for v, n in C.spells(p) if v == 1) == sorted(n for v, n in C.spells(pos) if v == 1)


def test_bootstrap():
    rng = np.random.default_rng(5)
    b = rng.normal(0.003, 0.05, 208)
    same = C.boot_p(b, b, B=2000)
    assert same["p_cagr"] > 0.4 and same["p_sharpe"] > 0.4  # no difference: nowhere near significant
    better = C.boot_p(b + 0.01, b, B=2000)
    assert better["p_cagr"] < 0.01 and better["p_sharpe"] < 0.01
    worse = C.boot_p(b - 0.01, b, B=2000)
    assert worse["p_cagr"] > 0.9


def test_rule_day_prices():
    idx = pd.date_range("2021-01-01", periods=72, freq="h", tz="UTC")
    bn = pd.DataFrame({"open": np.arange(72.0), "close": np.arange(72.0) + 0.5, "volume": 1.0}, index=idx)
    px = C.rule_day_prices(bn)
    assert list(px.values) == [1.0, 25.0, 49.0]
    r = C.day_returns(px)
    close(r.iloc[0], 25.0 / 1.0 - 1)


def test_alt_picks():
    th = pd.date_range("2021-01-07", periods=3, freq="7D", tz="UTC")
    R = pd.DataFrame({"ETH": [0.1, 0.0, -0.1], "XRP": [0.0, 0.2, 0.0], "SOL": [np.nan, np.nan, 0.3]}, index=th)
    got = C.pick_returns(["ETH", "XRP", "XRP"], R, cost=0.001)
    close(got[0], 0.999 * 1.1 - 1)
    close(got[1], 0.999 ** 2 * 1.2 - 1)
    close(got[2], 0.0)
    E = pd.DataFrame({"ETH": [0.0, 0.0, 0.0], "XRP": [0.0, 0.0, 0.0], "SOL": [np.nan, np.nan, 0.0]}, index=th)
    ew = C.equal_weight_returns(E, R, cost=0.0)
    close(ew[0], 0.05)
    close(ew[2], (-0.1 + 0.0 + 0.3) / 3)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print("selftest ok:", n, "tests")
