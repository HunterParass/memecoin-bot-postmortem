"""Mechanics checks on synthetic data only (no market data): lag, costs, signals, the random-timing shuffle and the
bootstrap. Run: python -I selftest.py   (about a minute)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ok = True


def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok &= bool(cond)


# lag: the target set at close t is traded at close t+1 and earns from day t+2
t = np.array([0, 0, 1, 1, 1, 0, 0, 1], float)
h = C.held_from_target(t, lag=1)
check("lag 1 shifts by two days", np.array_equal(h[2:], t[:-2]) and np.isnan(h[:2]).all())
check("lag 0 shifts by one day", np.array_equal(C.held_from_target(t, lag=0)[1:], t[:-1]))

# costs: a switch in and a switch out cost 2 x 2 bps each on a stock fund
held = np.array([0, 0, 1, 1, 0, 0], float)
r = C.net_returns(held, np.zeros(6), np.zeros(6), C.STOCK_SIDE)
check("two switches cost 4 bps each, on the trade day", np.allclose(r, [0, -0.0004, 0, -0.0004, 0, 0]))
rc = C.net_returns(held, np.zeros(6), np.zeros(6), C.CRYPTO_SIDE, cash_side=0.0)
check("crypto switch costs 0.15%", np.isclose(rc.sum(), -0.003))
rm = C.net_returns_multi(np.array([0, 0, 2, 2, 1]), [np.full(5, .01), np.full(5, .02), np.full(5, .03)], C.STOCK_SIDE)
check("GEM switch costs 4 bps", np.allclose(rm, [.01, .01 - .0004, .03, .03 - .0004, .02]))

# signals
lv = np.array([1, 2, 3, 4, 3, 2, 1, 2, 3, 4], float)
s = C.sig_sma(lv, 3)
check("SMA signal", np.isnan(s[:2]).all() and np.array_equal(s[2:], [1, 1, 0, 0, 0, 1, 1, 1]))
idx = pd.bdate_range("2020-01-01", "2020-12-31")
me = C.month_end_mask(idx)
check("12 month-ends in 2020", me.sum() == 12 and idx[me][0] == pd.Timestamp("2020-01-31"))
level = np.linspace(1, 2, len(idx))
f = C.sig_faber(idx, level, 3)
check("Faber: rising line is in after 3 month-ends", np.isnan(f[: np.flatnonzero(me)[2]]).all()
      and (f[np.flatnonzero(me)[2]:] == 1).all())

# max drawdown and Sharpe
check("max drawdown", np.isclose(C.max_dd([0.1, -0.5, 0.2]), -0.5))
check("max drawdown counts a fall from the start", np.isclose(C.max_dd([-0.2, 0.1]), -0.2))

# shuffle keeps time in market, switches and the first state
rng = np.random.default_rng(0)
held = (np.sin(np.arange(2000) / 37) + 0.3 > 0).astype(float)
same = True
for _ in range(200):
    x = C.random_held(held, "binary", rng)
    same &= x.sum() == held.sum() and (np.diff(x) != 0).sum() == (np.diff(held) != 0).sum() and x[0] == held[0]
check("binary shuffle keeps time in market, switches, first state", same)
blk = np.repeat(np.arange(20), 21)
w = np.repeat(rng.uniform(0.3, 1, 20), 21)
x = C.random_held(w, "blocks", rng, blk)
check("VOL shuffle permutes month weights", np.isclose(np.sort(x), np.sort(w)).all())

# bootstrap: under no difference, P < 0.05 about 5% of the time; with a real edge, small P
rng = np.random.default_rng(5)
hits = 0
for i in range(60):
    a = rng.normal(0.0004, 0.01, 1500)
    b = rng.normal(0.0004, 0.01, 1500)
    ps, pd_ = C.block_bootstrap(a, b, np.zeros(1500), 252, 63, B=400, seed=i)
    hits += ps < 0.05
check(f"bootstrap size near 5% under the null ({hits}/60)", hits <= 9)
hold = rng.normal(0.0004, 0.012, 2000)
hold[1000:1060] = -0.02                     # a crash
rule = hold.copy()
rule[1005:1065] = 0.0                       # the rule steps aside for most of it
ps, pdd = C.block_bootstrap(rule, hold, np.zeros(2000), 252, 63, B=2000)
check(f"bootstrap finds a smaller drawdown that is real (P {pdd:.4f})", pdd < 0.01)

# random timing: a rule that steps aside exactly in the crash beats most random timings
ins = np.ones(2000)
ins[1000:1060] = 0                          # the one long exit covers the crash...
for k in range(19):                         # ...and 19 short exits elsewhere give the shuffle room to move it
    ins[50 + 50 * k: 55 + 50 * k] = 0
cash = np.zeros(2000)
rule = C.net_returns(ins, hold, cash, C.STOCK_SIDE)
ps, pdd = C.random_timing(ins, "binary", lambda hr: C.net_returns(hr, hold, cash, C.STOCK_SIDE), cash, 252,
                          C.sharpe(rule, cash, 252), C.max_dd(rule), N=2000)
check(f"random timing rarely matches a perfectly timed exit (P dd {pdd:.4f})", pdd < 0.01)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
