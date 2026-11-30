"""Mechanics checks on synthetic data only (no market data): signal, lag, costs, the monthly mix, the simulated fund,
the random-timing shuffle and the bootstrap. Run: python -I selftest.py   (under a minute)."""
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


# signal: strictly above the mean of the last n values, that day included
lv = np.array([1, 2, 3, 4, 3, 2, 1, 2, 3, 4], float)
s = C.sma_signal(lv, 3)
check("SMA signal", np.isnan(s[:2]).all() and np.array_equal(s[2:], [1, 1, 0, 0, 0, 1, 1, 1]))
check("equal to the average counts as out", C.sma_signal(np.ones(5), 3)[2:].sum() == 0)

# lag: the signal of close t is traded at close t+1 and earns day t+2
t = np.array([0, 0, 1, 1, 1, 0, 0, 1], float)
h = C.held_from_signal(t, lag=1)
check("lag 1 shifts by two days", np.array_equal(h[2:], t[:-2]) and np.isnan(h[:2]).all())
check("lag 0 shifts by one day", np.array_equal(C.held_from_signal(t, lag=0)[1:], t[:-1]))
check("a day late shifts by three days", np.array_equal(C.held_from_signal(t, lag=2)[3:], t[:-3]))

# costs: each switch costs 2 x 0.10% on the day of the trade
held = np.array([0, 0, 1, 1, 0, 0], float)
r = C.switch_returns(held, np.zeros(6), np.zeros(6))
check("two switches cost 0.20% each, on the trade day", np.allclose(r, [0, -0.002, 0, -0.002, 0, 0]))
r = C.switch_returns(held, np.full(6, 0.01), np.full(6, 0.001))
check("in earns the fund, out the bill", np.isclose(r[2], 0.01) and np.isclose(r[0], 0.001)
      and np.isclose(r[1], 1.001 * 0.998 - 1))
H = np.vstack([held, 1 - held])
rm = C.switch_returns_matrix(H, np.full(6, 0.01), np.full(6, 0.001))
check("matrix version agrees", np.allclose(rm[0], C.switch_returns(held, np.full(6, .01), np.full(6, .001)))
      and np.allclose(rm[1], C.switch_returns(1 - held, np.full(6, .01), np.full(6, .001))))

# the monthly fixed mix: constant returns keep the weights; rebalancing costs side x money traded
dates = pd.bdate_range("2021-01-01", "2021-03-31")
n = len(dates)
m = C.mix_returns([0.7, 0.3], [np.full(n, 0.0), np.full(n, 0.0)], dates)
check("a mix of flat funds is flat (no trades needed)", np.allclose(m, 0))
a = np.zeros(n)
a[0] = 0.10                                  # the first fund jumps 10% on day 1
m = C.mix_returns([0.5, 0.5], [a, np.zeros(n)], dates)
w1 = 0.55 / 1.05
cost = C.SIDE * 2 * abs(w1 - 0.5)
jan_end = np.flatnonzero(dates.month == 1)[-1]
check("mix return and month-end rebalancing cost", np.isclose(m[0], 0.05) and np.isclose(m[jan_end], -cost))

# the simulated fund: k x index - (k-1) x (bill + spread) - fee
idx = pd.bdate_range("2020-01-06", periods=3)
ri = pd.Series([0.01, -0.02, 0.0], index=idx)
rb = pd.Series([0.0001, 0.0001, 0.0001], index=idx)
sim = C.sim_fund(ri, rb, 3, 0.01, fee=0.0095)
exp1 = 3 * -0.02 - 2 * (0.0001 + 0.01 / 365) - 0.0095 / 365
check("simulated 3x fund", np.isclose(sim.iloc[1], exp1))

# spells and the shuffle keep time in market, switches, spell lengths and the first state
rng = np.random.default_rng(0)
held = (np.sin(np.arange(2500) / 37) + 0.3 > 0).astype(float)
X = C.random_held(held, rng, 300)
f0, ins, outs = C.spells(held)
same = True
for x in X:
    f1, i1, o1 = C.spells(x)
    same &= (x.sum() == held.sum() and (np.diff(x) != 0).sum() == (np.diff(held) != 0).sum() and f1 == f0
             and np.array_equal(np.sort(i1), np.sort(ins)) and np.array_equal(np.sort(o1), np.sort(outs)))
check("shuffle keeps time in market, switches, spell lengths, first state", same)
lens = rng.integers(5, 120, 40)
held2 = np.repeat(np.arange(40) % 2, lens).astype(float)
X2 = C.random_held(held2, rng, 50)
check("shuffles differ", len({tuple(x) for x in X2}) > 45)

# monthly aggregation and the statistics
dates = pd.bdate_range("2020-01-01", "2020-12-31")
r = np.full(len(dates), 0.001)
mo = C.monthly(r, dates)
check("12 months", len(mo) == 12 and np.isclose(mo[0], 1.001 ** (dates.month == 1).sum() - 1))
check("yearly growth from months", np.isclose(C.stat_return(mo), 1.001 ** len(dates) - 1))
check("max drawdown counts a fall from the start", np.isclose(C.max_dd([-0.2, 0.1]), -0.2)
      and np.isclose(C.max_dd([0.1, -0.5, 0.2]), -0.5))

# bootstrap: under no difference, P < 0.05 about 5% of the time; with a real edge, small P
rng = np.random.default_rng(5)
hits_r = hits_s = 0
for i in range(80):
    a = rng.normal(0.008, 0.04, 123)
    b = rng.normal(0.008, 0.04, 123)
    pr, ps = C.boot_p(a, b, np.zeros(123), B=500, seed=i)
    hits_r += pr < 0.05
    hits_s += ps < 0.05
check(f"bootstrap size near 5% under the null (return {hits_r}/80, Sharpe {hits_s}/80)",
      hits_r <= 10 and hits_s <= 10)
b = rng.normal(0.008, 0.04, 123)
a = b + 0.01 + rng.normal(0, 0.005, 123)
pr, ps = C.boot_p(a, b, np.zeros(123), B=2000)
check(f"bootstrap finds a real edge (P {pr:.4f}, {ps:.4f})", pr < 0.01 and ps < 0.01)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
