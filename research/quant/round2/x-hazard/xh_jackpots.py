"""x-hazard: the jackpots a curve rule sells (the buys whose today's result is in the top 1%), and their curve paths
after the buy. Reading only."""

import sys

import numpy as np

import xh_panel as xp
from xh_eval import FOLDS, Panel

P = Panel(xp.load_panel())
m = np.isin(P.week, FOLDS)
cut = np.quantile(P.base[m], 0.99)
top = np.where(m & (P.base >= cut))[0]
print(f"top 1% of the folds' buys: today's result >= {cut:+.0f}% ({len(top)} buys)")
d = P.df
for i in top:
    rows = slice(P.start[i], P.end[i])
    x = d["x"].to_numpy()[rows]
    ages = d["age"].to_numpy()[rows]
    print(f"  {P.day[i]} {P.mints[i][:8]} today {P.base[i]:+.0f}%: on the curve {ages[-1]:.0f} s after the buy, "
          f"low {x.min():.2f}x at {ages[x.argmin()]:.0f} s, top10 sold {np.nanmax(d['top10_sold'].to_numpy()[rows]):.2f}")
for nm in sys.argv[1:]:
    z = np.load(xp.xh_data.CACHE / f"wf_{nm}.npz", allow_pickle=True)
    fa = z["fa"]
    sold = [i for i in top if fa[i] >= 0]
    print(f"{nm}: sells {len(sold)} of them: " + ", ".join(
        f"{P.mints[i][:6]} ({P.day[i]}, {P.sell[fa[i]] - P.base[i]:+.0f})" for i in sold))
