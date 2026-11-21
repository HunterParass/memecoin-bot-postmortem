"""x-hazard: how much is on the table (hindsight; an upper bound, never a rule). Selling every never-graduate, and
nothing else, at a fixed time after the buy; and what the 2 s fill costs in a one-block crash."""

import numpy as np

import xh_panel as xp
from xh_eval import FOLDS, Panel

P = Panel(xp.load_panel())
m = np.isin(P.week, FOLDS)
k = P.df["k"].to_numpy(int)
print(f"buys in the folds {m.sum()}, never-grads {P.ng[m].sum()}; today {P.base[m].mean():+.2f}")
for kk, lab in ((1, "5 s"), (6, "30 s"), (12, "1 min"), (24, "2 min"), (60, "5 min"), (120, "10 min")):
    a = (k == kk) & P.ng[P.coin_of_row]
    fa = P.first_alarm(a)
    g = np.where(fa >= 0, P.sell[np.maximum(fa, 0)] - P.base, 0.0)
    print(f"oracle: every never-grad sold {lab} after the buy: {g[m].mean():+.2f} a buy "
          f"({(fa[m] >= 0).sum()} sold, {g[m & (fa >= 0)].mean():+.1f} each)")
# a graduate sold at 5 s
a = (k == 1) & ~P.ng[P.coin_of_row]
fa = P.first_alarm(a)
g = np.where(fa >= 0, P.sell[np.maximum(fa, 0)] - P.base, 0.0)
print(f"a graduate sold 5 s after the buy costs {g[m & (fa >= 0)].mean():+.1f} each; "
      f"break-even share of never-grads among sales at 5 s: "
      f"{-g[m & (fa >= 0)].mean() / (-g[m & (fa >= 0)].mean() + 81.0):.2f} (an early never-grad sale is worth ~+81)")
# the best possible moment per never-grad (the highest sale price after the buy) vs selling 2 s after the biggest drop
d = P.df
sell = P.sell
best = d.assign(s=sell).groupby("mint")["s"].max()
ngm = set(P.mints[P.ng & m])
print(f"oracle at each never-grad's best moment: {(best[list(ngm)].mean()):+.1f} net each vs today's "
      f"{P.base[P.ng & m].mean():+.1f}")
