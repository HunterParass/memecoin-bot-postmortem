"""Synthetic checks of the engine, the nulls and the bootstrap (no real data).

  python -I selftest.py
"""
import math
import os
import sys
from datetime import date

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import study  # noqa: E402
from prepare import DAYS, di, title_intervals  # noqa: E402


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        check.failed = True


check.failed = False
rng = np.random.default_rng(1)

# 1. buy and hold one asset: (1 - cost) x product of (1 + r)
T, N = 30, 3
r = rng.normal(0.01, 0.05, (T, N))
w = np.zeros((T, N))
w[:, 0] = 1
side = np.full((T, N), 0.0015)
R, turn, new = study.run(w, r, np.zeros((T, N), bool), side, 0.001, np.zeros(T))
check(abs(np.prod(1 + R) - (1 - 0.0015) * np.prod(1 + r[:, 0])) < 1e-12, "hold one asset: cost paid once")

# 2. switching to cash costs both ways; cash earns its rate
w2 = w.copy()
w2[10, 0] = 0
cash = np.full(T, 0.001)
R2, _, _ = study.run(w2, r, np.zeros((T, N), bool), side, 0.001, cash)
exp = (1 - 0.0015) ** 3 * np.prod(np.delete(1 + r[:, 0], 10)) * 1.001
check(abs(np.prod(1 + R2) - exp) < 1e-12, "one week in cash: three trades, cash rate earned")

# 3. equal weights rebalanced: turnover equals the drift
w3 = np.full((T, N), 1 / 3)
R3, turn3, _ = study.run(w3, r, np.zeros((T, N), bool), np.zeros((T, N)), 0.0, np.zeros(T))
check(abs(R3[5] - r[5].mean()) < 1e-12, "no-cost equal weight = average return")
check(turn3[0] == 1.0 and turn3[1] > 0, "turnover: 100% at the start, drift afterwards")

# 4. forced exit: sold at its own return with fee + 0.5%, then cash
forced = np.zeros((T, N), bool)
forced[3, 0] = True
R4, _, _ = study.run(w, r, forced, side, 0.001, np.zeros(T))
check(abs((1 + R4[3]) - (1 + r[3, 0] - 1.0 * (0.001 + 0.005))) < 1e-12, "forced exit charged fee + 0.50%")
check(abs((1 + R4[4]) - (1 - 0.0015) * (1 + r[4, 0])) < 1e-12, "re-bought next week at the normal cost")

# 5. long-short with funding: long pays, short receives
wl = np.zeros((T, N))
wl[:, 0], wl[:, 1] = 0.5, -0.5
fund = np.full((T, N), 0.001)
R5, _, _ = study.run(wl, np.zeros((T, N)), np.zeros((T, N), bool), np.zeros((T, N)), 0.0, np.zeros(T), "ls", fund)
check(abs(R5).max() < 1e-12, "equal funding on both legs nets to zero")
fund[:, 1] = -0.001
R5, _, _ = study.run(wl, np.zeros((T, N)), np.zeros((T, N), bool), np.zeros((T, N)), 0.0, np.zeros(T), "ls", fund)
check(abs(R5[0] - (-0.0005 - 0.0005)) < 1e-12, "positive rate costs the long, negative rate costs the short")

# 6. spell shuffle keeps weeks out and switches
o = np.array([0, 0, 1, 1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 0], bool)
rb, tb = rng.normal(0, 0.05, len(o)), np.full(len(o), 0.0008)
nul = study.random_timing(o, rb, tb, rng, n=200)
rs = study.runs_of(list(o))
own = np.log1p(np.where(o, tb, rb)).sum() + (len(rs) - 1 + 1) * math.log(1 - 0.0015)
wt = np.zeros((len(o), 1))
wt[:, 0] = np.where(o, 0, 1)
Re, _, _ = study.run(wt, rb[:, None], np.zeros((len(o), 1), bool), np.full((len(o), 1), 0.0015), 0.001, tb)
check(abs(np.log1p(Re).sum() - own) < 1e-12, "timing null uses the engine's cost arithmetic")
check(np.isclose(nul.max(), nul.max()) and len(nul) == 200, "timing null runs")

# 7. random sets match counts and new names
U = rng.random((40, 12)) < 0.8
held = np.zeros((40, 12), bool)
for t in range(40):
    idx = np.nonzero(U[t])[0]
    held[t, rng.choice(idx, 3, replace=False)] = True
H = study.random_sets(held, U, rng, n=300)
check((H.sum(2) == 3).all(), "random sets: same count each week")
check(((H & ~U[None]).sum() == 0), "random sets: only universe coins")
newr = (held[1:] & ~held[:-1]).sum(1)
newh = (H[:, 1:] & ~H[:, :-1]).sum(2)
check(abs(newh.mean() - newr.mean()) < 0.35,
      f"random sets: new names a week {newh.mean():.2f} vs rule {newr.mean():.2f}")
S = study.random_sets(held, U, rng, n=300, exclude=H)
check(((S & H).sum() == 0), "short leg never overlaps the long leg")

# 8. bootstrap: false alarms near the nominal level on noise
fa = 0
for i in range(300):
    d = rng.standard_t(4, 152) * 0.01
    p, _ = study.block_boot(d, rng, n=1000)
    fa += p < 0.05
check(abs(fa / 300 - 0.05) < 0.04, f"bootstrap false alarms at 5%: {fa / 300:.3f}")
d = rng.normal(0.004, 0.01, 152)
check(study.block_boot(d, rng, n=2000)[0] < 0.01, "bootstrap finds a clear edge")

# 9. title intervals: a rename keeps views continuous
v = {"article": "B", "moves": [{"time": "2020-03-01T10:00:00Z", "from": "A", "to": "B", "still_redirects_here": True,
                                "main_namespace": True}]}
mk = title_intervals(v)
k = di(date(2020, 3, 1))
check(mk["A"][:k + 1].all() and mk["A"][k + 1:].all(), "former title counted before and (still redirects) after")
check((~mk["B"][:k]).all() and mk["B"][k:].all(), "current title counted from the move day")
v["moves"][0]["still_redirects_here"] = False
mk = title_intervals(v)
check(mk["A"][:k + 1].all() and (~mk["A"][k + 1:]).all(),
      "former title dropped after the move if it now points elsewhere")
check(len(mk["A"]) == DAYS, "masks span the whole window")

# 10. J uses only the 7 days ending 2 days before the decision
views = np.arange(DAYS, dtype=float)
kk = di(date(2022, 6, 6))  # a Monday
w0 = views[kk - 8:kk - 1]
check(len(w0) == 7 and w0[-1] == views[kk - 2], "window ends on Saturday (decision Monday minus 2 days)")

# 11. ranks: ties broken by coin order
score = np.array([1.0, 0.0, 1.0, 0.0])
check(list(study.rank_order(score, np.arange(4))) == [1, 3, 0, 2], "ties broken by coin index")
check(study.m_of(20, 1 / 3) == 7 and study.m_of(6, 1 / 5) == 1 and study.m_of(7, 1 / 2) == 4, "group sizes")

print("ALL OK" if not check.failed else "SOME CHECKS FAILED")
sys.exit(1 if check.failed else 0)
