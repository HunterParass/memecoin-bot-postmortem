"""Engine checks on synthetic data (no market data): python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E


def one(S, F, H, f, tb=None, cs=(0.0,), cp=(0.0,), **kw):
    S, F, H, f = (np.atleast_2d(np.asarray(x, dtype=float)) for x in (S, F, H, f))
    T = S.shape[1]
    tb = np.zeros(T) if tb is None else np.asarray(tb)
    a = E.fixed_assign([0], T)
    return E.simulate(S, F, H, f, tb, a, np.array(cs), np.array(cp), **kw)


def main():
    T = 11
    flat = np.full(T, 100.0)
    # 1. funding sign: +0.01%/day paid to the short on 2/3 of the capital; no costs
    r = one(flat, flat, flat, np.full(T, 1e-4))
    assert abs(r["equity"][0, -1] - (1 + 10 * 1e-4 * 2 / 3)) < 1e-9, r["equity"][0, -1]
    r = one(flat, flat, flat, np.full(T, -1e-4))
    assert r["equity"][0, -1] < 1, "negative funding must cost the short"
    # 2. costs: BTC entry and exit = 2/3 x (0.15% + 0.10%) each way
    cs, cp = E.cost_rates(["BTC"])
    r = one(flat, flat, flat, np.zeros(T), cs=cs, cp=cp)
    ent = 2 / 3 * (cs[0] + cp[0])
    assert abs(r["equity"][0, 0] - (1 - ent)) < 1e-12
    assert abs(r["equity"][0, -1] - (1 - ent - (1 - ent) * 2 / 3 / (1) * (cs[0] + cp[0]))) < 1e-4
    # 3. liquidation: a +50% intraday high from a 2x start wipes the margin; +40% does not
    S = np.array([100, 100, 100, 100.0])
    for hi, expect in ((150.0, 1), (140.0, 0)):
        r = one(S, S, [100, hi, 100, 100], np.zeros(4))
        assert len(r["log"]["liq"]) == expect, (hi, r["log"]["liq"])
    r = one(S, S, [100, 150, 100, 100], np.zeros(4))
    # after a liquidation at 150 that closed back at 100, the spot leg (2/3) is all that is left
    assert abs(r["equity"][0, 1] - 2 / 3) < 1e-9, r["equity"][0, 1]
    # 4. rebalance band: +13% at the close takes leverage above 3 and triggers a reset; +11% does not
    for up, n in ((113.0, 1), (111.0, 0)):
        P = np.array([100, up, up])
        r = one(P, P, P, np.zeros(3))
        assert r["log"]["rebal"] == n, (up, r["log"]["rebal"])
    # 5. delta neutral: a random walk with no funding and no costs leaves the capital unchanged
    rng = np.random.default_rng(1)
    P = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, 400)))
    r = one(P, P, P, np.zeros(400))
    assert abs(r["equity"][0, -1] - 1) < 1e-9 and not r["log"]["liq"]
    # 6. T-bills on an off slot accrue; switching costs are charged once each way
    T = 6
    S = np.full((1, T), 100.0)
    a = np.array([[[-1, -1, 0, 0, -1, -1]]])
    tb = np.full(T, 1e-4)
    r = E.simulate(S, S, S, np.zeros((1, T)), tb, a, np.array([0.001]), np.array([0.001]))
    assert r["log"]["switch"] == 2
    # 7. variant 3 slots: the top coin by trailing funding is held, swapped when another overtakes it
    days = pd.date_range("2024-01-01", periods=30, freq="D")  # Jan 1, 2024 is a Monday
    fund = np.zeros((3, 30))
    fund[0, :14], fund[1, 14:] = 1e-3, 2e-3
    ok = np.ones((3, 30), dtype=bool)
    pts = E.decision_points(days, days[7])
    a = E.topn_assign(fund, ok, pts, 30 - pts[0], pts[0], N=1, D=7, last_valid=np.array([29, 29, 29]))
    held = a[0, 0]
    assert held[1] == 0 and held[-1] == 1, held
    # a coin whose data end is dropped from the day after its last day
    a = E.topn_assign(fund, ok, pts, 30 - pts[0], pts[0], N=1, D=7, last_valid=np.array([29, 25, 29]))
    assert a[0, 0, 25 - pts[0]] == 1 and a[0, 0, 26 - pts[0]] == -1
    # 8. spell shuffle keeps the number of on days and of spells
    s = np.array([1, 1, 0, 0, 0, 1, 0, 1, 1, 1])
    sh = E.shuffle_spells(s, np.random.default_rng(0), 50)
    assert (sh.sum(axis=1) == s.sum()).all() and (sh[:, 0] == 1).all()
    assert (np.abs(np.diff(sh, axis=1)).sum(axis=1) == np.abs(np.diff(s)).sum()).all()
    # 9. bootstrap: a clearly positive mean gives a small P; a zero-mean series does not
    rng = np.random.default_rng(2)
    assert E.block_boot_p(rng.normal(0.01, 0.01, 200), n=2000) < 0.01
    assert E.block_boot_p(rng.normal(0.0, 0.01, 200) - 0.0, n=2000) > 0.01
    # 10. vectorised paths give the same result as single runs
    a2 = np.concatenate([E.fixed_assign([0], 400), E.fixed_assign([0], 400)])
    Pp = np.atleast_2d(P)
    r2 = E.simulate(Pp, Pp, Pp * 1.01, np.full((1, 400), 1e-4), np.zeros(400), a2, np.array([0.002]),
                    np.array([0.001]), track=False)
    r1 = one(P, P, P * 1.01, np.full(400, 1e-4), cs=(0.002,), cp=(0.001,))
    assert np.allclose(r2["equity"][0], r1["equity"][0]) and np.allclose(r2["equity"][1], r1["equity"][0])
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
