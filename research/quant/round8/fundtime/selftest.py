"""Small checks of the arithmetic on synthetic data (no downloaded data needed).

Usage: python -I selftest.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from engine import px, sides_pre, week_bootstrap, week_of
from prepare import CLAMP, I8, predicted_all


def brute_fhat(prem, st, t):
    k = np.searchsorted(st, t - 1, side="right") - 1
    if k < 0:
        return np.nan
    a = st[k]
    num = den = 0.0
    for j, g in enumerate(range(a, t), start=1):
        if np.isfinite(prem[g]):
            num += j * prem[g]
            den += j
    if den == 0:
        return np.nan
    P = num / den
    return P + min(max(I8 - P, -CLAMP), CLAMP)


def main():
    rng = np.random.default_rng(0)
    n = 3000
    prem = rng.normal(0.0002, 0.0008, n)
    prem[rng.random(n) < 0.05] = np.nan
    st = np.arange(100, n, 480)
    fh, _ = predicted_all(prem, st)
    for t in rng.integers(0, n, 300):
        b = brute_fhat(prem, st, t)
        assert (np.isnan(b) and np.isnan(fh[t])) or abs(b - fh[t]) < 1e-12, (t, b, fh[t])
    # price at t is the close of the bar opening at t - 1
    arr = np.arange(10, dtype=float)
    assert px(arr, np.array([1, 5, 10]))[1] == 4.0 and np.isnan(px(arr, np.array([0]))[0])
    # sides: short at >= hi, long at < 0 (lo = 0) or <= lo
    s = sides_pre(np.array([0.0005, 0.0001, -0.00005, -0.0002]), 0.0003, 0.0)
    assert list(s) == [-1, 0, 1, 1]
    s = sides_pre(np.array([0.0005, -0.00005, -0.0002]), 0.0003, -0.0001)
    assert list(s) == [-1, 0, 1]
    assert list(sides_pre(np.array([-0.01]), 0.0003, None)) == [0]
    # weeks are Monday-based: 2020-01-05 (Sun) and 2020-01-06 (Mon) differ
    sun = int((pd.Timestamp("2020-01-05 12:00") - pd.Timestamp("2020-01-01")) / pd.Timedelta(minutes=1))
    mon = int((pd.Timestamp("2020-01-06 00:00") - pd.Timestamp("2020-01-01")) / pd.Timedelta(minutes=1))
    assert week_of(sun) + 1 == week_of(mon)
    # bootstrap: a clearly positive mean gives a small P, a negative one a large P
    t = np.arange(0, 1440 * 7 * 200, 480)
    pos = pd.DataFrame({"t": t, "net": rng.normal(0.001, 0.003, len(t))})
    assert week_bootstrap(pos, B=2000)["p_centred"] < 0.01
    neg = pd.DataFrame({"t": t, "net": rng.normal(-0.001, 0.003, len(t))})
    assert week_bootstrap(neg, B=2000)["p_centred"] > 0.5
    print("selftest ok")


if __name__ == "__main__":
    main()
