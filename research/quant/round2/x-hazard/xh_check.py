"""x-hazard: a one-day check of the panel (shapes, the fills against today's exit). Not part of any result."""

import sys
import time

import numpy as np
import pandas as pd

import xh_data
import xh_panel as xp
from xh_data import exitsim, qlab

day = sys.argv[1] if len(sys.argv) > 1 else "2026-08-20"
t0 = time.time()
e = xh_data.elig()
coins = xh_data.sim_coins([day])
cost = qlab.costs()
rows = exitsim.run(qlab, coins, exitsim.P(), cost)
base = {r["mint"]: r["ret"] for r in rows}
print("coins", len(coins), "base", len(base), round(np.mean(list(base.values())), 2), "vs ret",
      round(e[e.day == day].ret.mean(), 2), f"{time.time() - t0:.0f}s")
df = xp.build_day(day, coins, e, base, cost)
print(len(df), f"{time.time() - t0:.0f}s")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 60)
print(df.describe().T[["count", "mean", "50%", "min", "max"]])
f = df.groupby("mint").first()
print(f[["ng", "x", "sell_ret", "base_ret", "top10_sold", "early_sold", "top10_share", "churn0", "nhold0"]].head(12))
