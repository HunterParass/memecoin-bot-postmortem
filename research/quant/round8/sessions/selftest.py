"""The engine on synthetic prices with planted effects (no real data). Exits non-zero on a failed check.

Usage: python -I selftest.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import lib
from common import N_BAR, T0, raw_dir

fails = []


def check(name, ok, info=""):
    print(("ok   " if ok else "FAIL ") + name, info)
    if not ok:
        fails.append(name)


def synth(path, drift_u, drift_else, mom=0.0, seed=1):
    """30-minute closes: a random walk (0.3% a half-hour) with a drift in 16-24 UTC and another elsewhere; with mom,
    the 23:30-24:00 half-hour moves mom in the direction of the 00:00-00:30 half-hour of the same UTC day."""
    rng = np.random.default_rng(seed)
    t = T0 + pd.to_timedelta(np.arange(N_BAR) * 30, unit="min")
    h = t.hour.to_numpy()
    r = rng.normal(0, 0.003, N_BAR) + np.where(h >= 16, drift_u, drift_else)
    if mom:
        first = (h == 0) & (t.minute.to_numpy() == 0)
        last = (h == 23) & (t.minute.to_numpy() == 30)
        r[last] += mom * np.sign(r[first])
    close = 100 * np.exp(np.cumsum(r))
    z = {k: close for k in ("open", "high", "low", "close")}
    z["qv"] = np.ones(N_BAR)
    np.savez(path, **z)


def main():
    d = raw_dir("selftest")
    # 1. time conversions (DST)
    o, c = lib.ny_hours(pd.Timestamp("2024-07-01"), pd.Timestamp("2024-07-02"))
    check("NY open in July = 13:30 UTC", (T0 + o[0] * lib.STEP) == pd.Timestamp("2024-07-01 13:30"))
    o, c = lib.ny_hours(pd.Timestamp("2024-01-02"), pd.Timestamp("2024-01-03"))
    check("NY open in January = 14:30 UTC, close 21:00", (T0 + o[0] * lib.STEP) == pd.Timestamp("2024-01-02 14:30")
          and (T0 + c[0] * lib.STEP) == pd.Timestamp("2024-01-02 21:00"))

    # 2. planted session effect: +0.03% a half-hour in 16-24 UTC, -0.01% elsewhere
    synth(d / "BTCUSDT_spot.npz", 0.0003, -0.0001)
    p, fp = lib.load_prices("BTC", "spot", cut=lib.FIT_END, arrays=d)
    check("cut hides everything after the fit end", np.isnan(p[lib.point(lib.FIT_END) + 1:]).all()
          and np.isfinite(p[lib.point(lib.FIT_END)]))
    lp = np.log(p)
    st, en = lib.period("fit", first_point=fp)
    res = {}
    for name, (hr, L) in lib.BLOCKS.items():
        ent, ext = lib.block_cycles(st, en, hr, L)
        dd = lib.daily_series(lp, ent, ext, 0.0012, st, en)
        tot = lib.cycle_returns(lp, ent, ext, 0.0012).sum()
        if name == "U":
            check("daily series adds up to the cycle returns", abs(dd.sum() - tot) < 1e-9, f"{dd.sum():.6f} {tot:.6f}")
            check("one cycle a day", len(ent) == (en - st).days, f"{len(ent)} cycles, {(en - st).days} days")
        res[name] = lib.stats(dd, len(ent))["ann_log"]
    best = max(res, key=lambda k: (res[k], -lib.BLOCKS[k][1]))
    check("the planted US block is chosen", best == "U", str({k: round(v, 3) for k, v in res.items()}))
    rule, null, pr = lib.random_block_null(lp, st, en, 16, 8, 0.0012, B=2000)
    check("random-hours null rejects the planted block", pr < 0.01, f"P_random {pr:.4f}")
    rule, null, pr = lib.random_block_null(lp, st, en, 0, 8, 0.0012, B=2000)
    check("random-hours null does not reward a bad block", pr > 0.5, f"P_random {pr:.4f}")
    rule_c, null_c, prc = lib.random_block_null(lp, st, en, 8, 16, 0.0012, B=2000, circular=True)
    rule_a, _, pra = lib.random_block_null(lp, st, en, 8, 16, 0.0012, B=2000)
    check("circular null: same rule value as the anchored one", abs(rule_c - rule_a) < 1e-9)
    check("circular null rejects the planted 16-hour block that holds the good hours", prc < 0.01,
          f"P circular {prc:.4f}, anchored {pra:.4f}")
    _, _, prc0 = lib.random_block_null(lp, st, en, 0, 16, 0.0012, B=2000, circular=True)
    check("circular null does not reward a 16-hour block that skips the good hours", prc0 > 0.5, f"{prc0:.4f}")
    r4a, _, _ = lib.random_ny_null(lp, st, en, 0.0012, B=200)
    r4c, _, p4c = lib.random_ny_null(lp, st, en, 0.0012, B=2000, circular=True)
    check("circular V4 null: same rule value", abs(r4a - r4c) < 1e-9, f"P circular {p4c:.4f}")
    ent, ext = lib.block_cycles(st, en, 16, 8)
    rd = lib.daily_series(lp, ent, ext, 0.0012, st, en)
    hd = lib.hold_daily(lp, st, en, 0.0012)
    t = lib.vs_hold_test(rd, hd, B=2000)
    check("planted block beats holding (bootstrap)", t["p_ret"] < 0.01 and t["p_sharpe"] < 0.01, str(t))
    check("round-trip cost is 2 ln(1 - c)", abs(lib.cycle_returns(np.zeros(3), np.array([0]), np.array([1]), 0.0012)[0]
                                                - 2 * np.log(1 - 0.0012)) < 1e-15)
    r4, null4, p4 = lib.random_ny_null(lp, st, en, 0.0012, B=2000)
    check("V4 null runs; avoiding US hours (partly in the good block) is not rewarded", p4 > 0.5, f"P_random {p4:.4f}")

    # 3. no effect at all: a block should not pass
    synth(d / "ETHUSDT_spot.npz", 0.0, 0.0, seed=2)
    p, fp = lib.load_prices("ETH", "spot", cut=lib.FIT_END, arrays=d)
    lp = np.log(p)
    st, en = lib.period("fit", first_point=fp)
    _, _, pr = lib.random_block_null(lp, st, en, 16, 8, 0.0012, B=2000)
    check("no effect: P_random is not small", pr > 0.01, f"P_random {pr:.4f}")

    # 4. planted momentum (the last half-hour moves 0.3% the first half-hour's way) on the perps
    for i, coin in enumerate(("BTC", "ETH", "SOL")):
        synth(d / f"{coin}USDT_perp.npz", 0.0, 0.0, mom=0.003, seed=10 + i)
    tr = {}
    for coin in ("BTC", "ETH", "SOL"):
        p, fp = lib.load_prices(coin, "perp", cut=lib.FIT_END, arrays=d)
        st, en = lib.period("fit", first_point=fp)
        tr[coin] = lib.momentum_trades(p, st, en, "utc", 0.0007)
    daily = lib.momentum_daily(tr, st, en)
    check("planted momentum: net mean per day > 0", daily.mean() > 0.001, f"{daily.mean() * 100:.3f}%")
    check("planted momentum: bootstrap P < 0.01", lib.mean_test(daily.to_numpy(), B=2000) < 0.01)
    _, pf = lib.sign_flip_null(tr, daily.sum(), st, en, 0.0007, B=2000)
    check("planted momentum: random-direction P < 0.01", pf < 0.01, f"{pf:.4f}")
    tru = {c: lib.momentum_trades(lib.load_prices(c, "perp", cut=lib.FIT_END, arrays=d)[0], st, en, "us", 0.0007)
           for c in ("BTC",)}
    check("US-anchor trades on weekdays only", (tru["BTC"]["day"].dt.day_of_week < 5).all()
          and len(tru["BTC"]) > 0.6 * (en - st).days)

    print("FAILED:" if fails else "all checks passed", fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
