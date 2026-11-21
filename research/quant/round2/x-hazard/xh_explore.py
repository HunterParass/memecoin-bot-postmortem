"""x-hazard: what the curve phase after the buy looks like (hindsight, for understanding only; no rule is chosen
here). Output: out_explore.txt."""

import numpy as np
import pandas as pd

import xh_panel as xp
from xh_eval import FOLDS, Panel, fixed, summary, fmt

df = xp.load_panel()
P = Panel(df)
df = P.df   # sorted by buy and step: every alarm array is aligned with P.df
m = np.isin(P.week, FOLDS)
print(f"panel rows {len(df):,}, buys {len(P.mints):,} ({m.sum()} in the 8 folds), never-grads {P.ng.sum()} "
      f"({P.ng[m].sum()} in folds)")
print(f"today (exitsim hybrid) all 48 days {P.base.mean():+.2f}, folds {P.base[m].mean():+.2f}; "
      f"graduates {P.base[~P.ng].mean():+.2f}, never-grads {P.base[P.ng].mean():+.2f}")

first = df.groupby("mint", sort=False)
g = df[df["ng"]]
# when the never-graduates break: the first row under 0.5x the entry
for lvl in (0.8, 0.5, 0.3):
    br = g[g["x"] < lvl].groupby("mint")["age"].min()
    q = np.percentile(br, [10, 25, 50, 75, 90])
    print(f"never-grads under {lvl}x: {len(br)}/{g['mint'].nunique()}, age at first: " +
          " ".join(f"{v:.0f}" for v in q))
# graduates dipping
gr = df[~df["ng"]]
for lvl in (0.9, 0.8, 0.5):
    n = gr[gr["x"] < lvl]["mint"].nunique()
    print(f"graduates under {lvl}x at a decision: {n}/{gr['mint'].nunique()}")
# the size of the biggest single 5-s fall (one block) in never-grads
d = g.sort_values(["mint", "k"]).copy()
d["px_prev"] = d.groupby("mint")["x"].shift(1).fillna(1.0)
d["step"] = d["x"] / d["px_prev"]
big = d.groupby("mint")["step"].min()
print("never-grads' biggest 5-s fall (x after / before): quantiles", np.round(np.percentile(big, [10, 25, 50, 75, 90]), 2))
# the age of the biggest fall vs the age of the first top-10 sale of 10%
age_big = d.loc[d.groupby("mint")["step"].idxmin(), ["mint", "age", "x", "px_prev"]].set_index("mint")
t10 = d[d["top10_sold"] >= 0.10].groupby("mint")["age"].min()
both = age_big.join(t10.rename("age_t10"), how="left")
lead = both["age"] - both["age_t10"]
print(f"top-10 sold 10% before the biggest fall: {(lead > 0).sum()}, after or never: {(~(lead > 0)).sum()}; "
      f"lead s quantiles {np.round(np.nanpercentile(lead[lead > 0], [25, 50, 75]), 0)}")
x_at = d[d["top10_sold"] >= 0.10].groupby("mint")["x"].first()
print("x when top-10 have sold 10% (never-grads):", np.round(np.percentile(x_at, [10, 25, 50, 75, 90]), 2))
gx = gr[gr["top10_sold"] >= 0.10].groupby("mint")["x"].first()
print(f"graduates where top-10 sold 10% on the curve after the buy: {len(gx)}/{gr['mint'].nunique()}, "
      f"x then {np.round(np.percentile(gx, [25, 50, 75]), 2)}")

# reference: round 1's dead-coin sale on this panel (70% under for 180 s)
x = df["x"].to_numpy()
under = x <= 0.30
run = np.zeros(len(df))
key = df["mint"].to_numpy()
cnt = 0
for i in range(len(df)):
    if i and key[i] != key[i - 1]:
        cnt = 0
    cnt = cnt + 1 if under[i] else 0
    run[i] = cnt
dead = run * 5 >= 180
s = summary(P, *fixed(P, dead)[:2], mask=m)
print(fmt("dead_coin (0.3x for 180 s, fixed)", s))
np.save(xp.xh_data.CACHE / "dead_alarm.npy", dead)
