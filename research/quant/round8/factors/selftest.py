"""Self-tests on synthetic data only (no download is read): the bootstrap, the mix weight, Newey-West OLS, the
regret measures and the metrics. Run: /home/user/ClaudeBot/.venv/bin/python -I selftest.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def test_block_indices():
    rng = np.random.default_rng(1)
    idx = C.block_indices(50, 6, 200, rng)
    assert idx.shape == (200, 50) and idx.min() >= 0 and idx.max() < 50
    d = np.diff(idx[:, :6], axis=1) % 50          # within the first block, consecutive (circular)
    assert np.all(d == 1)


def test_boot_identical_and_better():
    rng = np.random.default_rng(2)
    n = 240
    spy = rng.normal(0.008, 0.045, n)
    rf = np.full(n, 0.002)
    same = C.boot_test(spy, spy, rf, 1.0, 6, 2000, 3)
    assert abs(same["d_ret"]) < 1e-12 and abs(same["d_sharpe"]) < 1e-12 and same["p_ret"] > 0.9
    better = C.boot_test(spy + 0.01, spy, rf, 1.0, 6, 2000, 3)  # +1% every month: must pass easily
    assert better["d_ret"] > 0.1 and better["p_ret"] < 0.001 and better["p_sharpe"] < 0.001
    noise = C.boot_test(spy + rng.normal(0, 0.02, n), spy, rf, 1.0, 6, 2000, 3)  # pure noise: no pass
    assert noise["p_ret"] > 0.01 or noise["d_ret"] < 0


def test_mix_weight():
    rng = np.random.default_rng(4)
    spy = rng.normal(0.008, 0.045, 600)
    rf = np.full(600, 0.002)
    low = 0.6 * spy + 0.4 * rf
    w = C.mix_weight(low, spy)
    assert abs(w - 0.6) < 1e-9
    assert C.mix_weight(1.5 * spy, spy) == 1.0
    mix = w * spy + (1 - w) * rf
    assert abs(C.vol(mix) - C.vol(low)) < 1e-12


def test_metrics():
    r = np.full(12, (1.10) ** (1 / 12) - 1)
    assert abs(C.cagr(r) - 0.10) < 1e-12
    assert abs(C.end_value(r) - 2200.0) < 1e-9
    assert abs(C.max_drawdown([0.1, -0.5, 0.2]) - (-0.5)) < 1e-12
    assert abs(C.max_drawdown([-0.1, -0.1]) - (0.9 * 0.9 - 1)) < 1e-12
    x = np.array([0.02, -0.01, 0.03, 0.0])
    s = C.sharpe(x, np.zeros(4))
    assert abs(s - x.mean() / x.std(ddof=1) * np.sqrt(12)) < 1e-12


def test_ols_nw():
    rng = np.random.default_rng(5)
    n = 3000
    X = rng.normal(0, 1, (n, 2))
    y = 0.5 + 1.2 * X[:, 0] - 0.7 * X[:, 1] + rng.normal(0, 0.3, n)
    out = C.ols_nw(y, X, lags=0)
    assert np.allclose(out["coef"], [0.5, 1.2, -0.7], atol=0.03)
    # with lags = 0, the standard errors are White's (times n / (n - k)); iid errors: close to classic OLS
    classic = 0.3 / np.sqrt(n)
    assert abs(out["se"][0] - classic) / classic < 0.1
    # autocorrelated errors: Newey-West errors larger than lags = 0
    e = np.zeros(n)
    for i in range(1, n):
        e[i] = 0.8 * e[i - 1] + rng.normal(0, 0.3)
    y2 = 0.5 + e
    se0 = C.ols_nw(y2, np.zeros((n, 0)), lags=0)["se"][0]
    se6 = C.ols_nw(y2, np.zeros((n, 0)), lags=6)["se"][0]
    assert se6 > 1.5 * se0


def test_regret():
    months = pd.period_range("2020-01", periods=8, freq="M")
    bench = pd.Series(0.0, index=months)
    # fund relative path: up, then down 3 months, back above the old high in month 6, then down to the end
    fund = pd.Series([0.10, -0.05, -0.05, -0.02, 0.05, 0.10, -0.01, -0.01], index=months)
    out = C.regret(fund, bench)
    lb = out["longest_below_high"]
    assert lb["months"] == 4 and lb["from"] == "2020-01" and lb["to"] == "2020-06" and not lb["ongoing"]
    assert abs(lb["depth"] - (0.95 * 0.95 * 0.98 - 1)) < 1e-12
    # behind since launch: 1.1 * .95 * .95 = 0.993 (month 3) and * .98 = 0.973 (month 4), then above 1
    assert out["longest_behind_since_launch"] == {"months": 2, "from": "2020-03", "to": "2020-04"}
    assert out["share_5y_windows_behind"] is None
    tail = C.regret(pd.Series([-0.01] * 70, index=pd.period_range("2010-01", periods=70, freq="M")),
                    pd.Series([0.0] * 70, index=pd.period_range("2010-01", periods=70, freq="M")))
    assert tail["longest_below_high"]["ongoing"] and tail["longest_below_high"]["months"] == 70
    assert tail["share_5y_windows_behind"] == 1.0


def test_calendar_years():
    months = pd.period_range("2020-11", periods=4, freq="M")
    out = C.calendar_years(pd.Series([0.1, 0.1, 0.1, -0.1], index=months))
    assert out[2020]["months"] == 2 and abs(out[2020]["ret"] - 0.21) < 1e-12
    assert out[2021]["months"] == 2 and abs(out[2021]["ret"] - (1.1 * 0.9 - 1)) < 1e-12


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all self-tests passed")
