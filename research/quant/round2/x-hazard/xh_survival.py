"""x-hazard: the survival table (hindsight, descriptive). For the buys still on the curve at each age after the buy:
the share that never graduates, and what selling then is worth against holding (today's rule), by the price then.
This is what any curve rule works against. Output: out_survival.txt."""

import numpy as np

import xh_panel as xp
from xh_eval import FOLDS, Panel

P = Panel(xp.load_panel())
d = P.df
m = np.isin(P.week, FOLDS)[P.coin_of_row]
age = d["age"].to_numpy(float)
x = d["x"].to_numpy(float)
ng = P.ng[P.coin_of_row]
gain = P.sell - P.base[P.coin_of_row]
n_all = np.isin(P.week, FOLDS).sum()
print(f"{n_all} buys in the 8 folds. Each line: the buys still on the curve at that age (and in that price band), "
      "the share of them that never graduates, and selling all of them then against holding (points a buy over all "
      "buys; each)")
print(f"{'age':>6} {'band':>11} {'on curve':>8} {'never-grad':>10} {'sell all: a buy':>15} {'each':>7} "
      f"{'never-grads':>11} {'graduates':>9}")
for a in (5, 30, 60, 120, 300, 600, 1800):
    for lo, hi in ((0, 9), (1.0, 9), (0.9, 1.0), (0.7, 0.9), (0.4, 0.7), (0.0, 0.4)):
        r = m & (age == a) & (x >= lo) & (x < hi) & np.isfinite(gain)
        if r.sum() < 5:
            continue
        band = "all" if hi == 9 and lo == 0 else f"{lo:.1f}-{hi:.1f}x" if hi < 9 else f">={lo:.1f}x"
        print(f"{a:>5}s {band:>11} {r.sum():>8} {ng[r].mean():>10.0%} {gain[r].sum() / n_all:>+15.2f} "
              f"{gain[r].mean():>+7.1f} {gain[r & ng].mean():>+11.1f} {gain[r & ~ng].mean():>+9.1f}")
