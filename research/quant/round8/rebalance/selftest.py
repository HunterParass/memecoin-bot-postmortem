"""Mechanics and power checks on synthetic prices (no real data). Writes selftest.json.
Usage: nice -n 10 python -I selftest.py [n_null n_planted]"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402


def frame_from(days, s, b, c):
    return pd.DataFrame({"s": s, "b": b, "c": c}, index=days)


def mechanics():
    days = pd.bdate_range("2020-01-01", "2020-04-30")
    n = len(days)
    rng = np.random.default_rng(0)
    f = frame_from(days, rng.normal(0, 0.01, n), rng.normal(0, 0.003, n), np.full(n, 0.0001))
    ev = C.events(f, "W_a", cutoff=-np.inf)
    ends = C.month_ends(f)
    assert len(ev) == 4, len(ev)
    for e, iT in zip(ev, ends):
        assert e["dec"] == iT - 4 and e["rows"] == [r for r in range(iT - 3, iT + 2) if r < n]
    # D at the decision row equals the month-to-date difference computed by hand.
    e = ev[1]
    start = ends[0] + 1
    want = np.prod(1 + f["s"].to_numpy()[start:e["dec"] + 1]) - np.prod(1 + f["b"].to_numpy()[start:e["dec"] + 1])
    assert abs(e["D"] - want) < 1e-12
    # One event's path by hand: out for 5 days in cash, 1 bp out and 1 bp back.
    m = C.mask_of(n, [ev[1]])
    ls, lc, cx, ce = C.legs(f, "tbills")
    got = C.path_lr(m, ls, lc, cx, ce).sum()
    want = ls.sum() - ls[ev[1]["rows"]].sum() + lc[ev[1]["rows"]].sum() + 2 * np.log1p(-C.COST)
    assert abs(got - want) < 1e-12
    # Bonds: 2 bp each way; reverse: in cash except the window.
    ls, lb, cx, ce = C.legs(f, "bonds")
    assert cx == ce == 2 * C.COST
    lc0, ls0, _, _ = C.legs(f, "reverse")
    got = C.path_lr(m, lc0, ls0, C.COST, C.COST).sum()
    want = lc0.sum() - lc0[ev[1]["rows"]].sum() + ls0[ev[1]["rows"]].sum() + 2 * np.log1p(-C.COST)
    assert abs(got - want) < 1e-12
    # Random-days null: with one candidate month, every random path equals one of that month's 5-day blocks.
    ls, lc, cx, ce = C.legs(f, "tbills")
    rnd = C.random_days(f, 1, 5, [(2020, 2)], ls, lc, cx, ce, R=200, seed=1)
    possible = []
    for st in np.flatnonzero((f.index.year == 2020) & (f.index.month == 2)):
        mm = np.zeros(n, bool)
        mm[st:st + 5] = True
        possible.append(C.path_lr(mm, ls, lc, cx, ce).sum())
    assert all(np.min(np.abs(np.array(possible) - x)) < 1e-12 for x in rnd)
    assert len(set(np.round(rnd, 12))) > 3
    # Month signal restarts each month; quarter signal restarts each quarter.
    dq = C.signal(f, quarter=True)
    dm = C.signal(f)
    i_feb, i_apr = ends[0] + 1, ends[2] + 1
    assert abs(dm[i_feb] - (f["s"].iloc[i_feb] - f["b"].iloc[i_feb])) < 1e-12
    assert abs(dq[i_apr] - (f["s"].iloc[i_apr] - f["b"].iloc[i_apr])) < 1e-12
    assert abs(dq[i_feb] - dm[i_feb]) > 1e-9
    # Bootstrap: a series with a clear positive mean gets a small P, a zero-mean one does not.
    assert C.block_boot_p(np.r_[np.full(60, 0.01), np.full(60, 0.0)] + rng.normal(0, 0.001, 120), B=2000) < 0.01
    return "ok"


def world(rng, n_years=30.3):
    days = pd.bdate_range("1996-09-02", periods=int(252 * n_years))
    n = len(days)
    z = rng.standard_t(4, size=(n, 2)) / np.sqrt(2)
    s = 0.0004 + 0.011 * z[:, 0]
    b = 0.00012 + 0.004 * (-0.2 * z[:, 0] + np.sqrt(1 - 0.04) * z[:, 1])
    return frame_from(days, s, b, np.full(n, 0.0001))


def one_run(rng, delta, B, R):
    f = world(rng)
    fit = f[f.index < "2016-12-01"]
    cutoff = float(np.percentile(C.decision_values(C.cut(fit, ("1997-09-01", "2016-11-30")), "W_a"), 67))
    sc = f[f.index >= "2016-12-01"].copy()
    if delta:
        ev = C.events(sc, "W_a", cutoff=cutoff)
        m = C.mask_of(len(sc), ev)
        sc.loc[m, "s"] = sc.loc[m, "s"] - delta
    ev = C.events(sc, "W_a", cutoff=cutoff)
    ls, lc, cx, ce = C.legs(sc, "tbills")
    rule = C.path_lr(C.mask_of(len(sc), ev), ls, lc, cx, ce)
    d = (C.monthly(sc, rule) - C.monthly(sc, ls)).to_numpy()
    p_boot = C.block_boot_p(d, B=B, seed=int(rng.integers(1e9)))
    months = sorted({(d.year, d.month) for d in sc.index})
    rnd = C.random_days(sc, len(ev), 5, months, ls, lc, cx, ce, R=R, seed=int(rng.integers(1e9)))
    p_rand = (1 + (rnd >= rule.sum()).sum()) / (1 + R)
    return p_boot, p_rand, len(ev)


def main():
    n_null = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    n_pl = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    out = {"mechanics": mechanics()}
    rng = np.random.default_rng(20261201)
    for name, delta, k in (("null", 0.0, n_null), ("planted_0.5pct_a_window", 0.001, n_pl),
                           ("planted_1pct_a_window", 0.002, n_pl)):
        res = np.array([one_run(rng, delta, 2000, 2000) for _ in range(k)])
        out[name] = {"worlds": k, "events_mean": float(res[:, 2].mean()),
                     "share_p_boot_under_0.05": float((res[:, 0] < 0.05).mean()),
                     "share_p_rand_under_0.05": float((res[:, 1] < 0.05).mean()),
                     "share_pass_bar_0.01_both": float(((res[:, 0] < 0.01) & (res[:, 1] < 0.01)).mean())}
        print(name, out[name], flush=True)
    with open(os.path.join(C.HERE, "selftest.json"), "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
