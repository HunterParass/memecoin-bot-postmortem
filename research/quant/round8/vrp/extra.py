"""Descriptive numbers added AFTER the scored run (no test, no verdict; PLAN.md Amendments, Nov 30 18:35):
what a fund buyer keeps of the index, distribution yields, a hypothetical tax illustration, and the crypto premium
against what the sold options paid back. Writes extra.json. Run: python -I extra.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c  # noqa: E402

out = {}
days = c.trading_days()
me = c.month_ends(days)
R = json.load(open(os.path.join(c.HERE, "results.json")))

# XYLD has tracked BXM only since Dec 15, 2017 (before, a different covered-call index): compare from 2018
grid = me[me >= "2017-12-29"]
x = c.grid_returns(c.tr_returns(c.load_yahoo("XYLD")), grid)
b = c.grid_returns(c.net_daily(c.load_cboe("BXM"), 0.0), grid)
s = c.grid_returns(c.bench_daily("SPY"), grid)
yy = c.years_between(grid[0], grid[-1])
out["xyld_vs_bxm_2018_on"] = {"from": str(grid[0].date()), "xyld_cagr": c.cagr(x, yy), "bxm_gross_cagr": c.cagr(b, yy),
                              "spy_cagr": c.cagr(s, yy), "gap_per_year": c.cagr(x, yy) - c.cagr(b, yy)}

# distribution yields of the plain funds (full calendar years 2016-2025)
for t in ("SPY", "QQQ", "IWM"):
    df = c.load_yahoo(t)
    out[f"{t}_distribution_yield_2016_2025"] = float(np.mean(
        [df[df.index.year == y]["div"].sum() / df[df.index.year == y]["close"].mean() for y in range(2016, 2026)]))

# a hypothetical illustration: every distribution taxed at 25% the year it is paid, price gains untaxed until sold
TAX = 0.25
for etf, bt in (("JEPI", "SPY"), ("XYLD", "SPY"), ("QYLD", "QQQ")):
    res = {}
    e = c.load_yahoo(etf)
    for name, df in ((etf, e), (bt, c.load_yahoo(bt))):
        df = df[df.index >= e.index[0]]
        r = (df["close"] + (1 - TAX) * df["div"]) / df["close"].shift(1) - 1
        r.iloc[0] = 0.0
        g = me[me >= df.index[0]]
        gr = c.grid_returns(r, g)
        res[name] = {"cagr_after_25pct_tax_on_distributions": c.cagr(gr, c.years_between(g[0], g[-1])),
                     "end_value_2000": 2000 * float(np.prod(1 + gr))}
    out[f"tax_illustration_{etf}"] = res

# crypto: the premium collected against what the sold options paid back (coin terms, per month written)
for k, v in R["crypto"].items():
    d = pd.DataFrame(v["cycles_detail"])
    d = d[d["written"]]
    if k.endswith("CSP_ATM"):
        prem = d["premium_net_coin"] * d["s0"] / d["strike"]
        pay = np.maximum(d["strike"] - d["s1"], 0) / d["strike"]
    else:
        prem = d["premium_net_coin"]
        pay = np.maximum(d["s1"] - d["strike"], 0) / d["s1"]
    out[f"{k}_premium_vs_payout"] = {"months": len(d), "mean_premium_net": float(prem.mean()),
                                     "mean_payout": float(pay.mean()), "mean_kept": float((prem - pay).mean()),
                                     "share_months_kept_all": float((pay == 0).mean()),
                                     "worst_month_payout": float(pay.max())}

# the PUT index: its return above T-bills, before and after the DIY costs (2016 - Nov 2026)
p = R["cboe"]["PUT"]
out["put_excess_over_tbills"] = {"gross": p["sensitivity"]["cost_x0"]["cagr"] - p["tbills_cagr"],
                                 "after_diy_costs": p["strategy"]["cagr"] - p["tbills_cagr"]}

with open(os.path.join(c.HERE, "extra.json"), "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
