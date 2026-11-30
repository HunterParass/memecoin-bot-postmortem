"""The fit ("before") period only (PLAN.md section 3): every series is cut at the end of the last option cycle
that starts in 2015 (Jan 15, 2016) before anything is computed. Chooses the VIX rule's X on PUT (2007-2015 cycles;
PUTY 1990-2015 shown as context) and writes train_results.json and frozen.json. Run: python -I train.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c  # noqa: E402

days_all = c.trading_days()
rolls_all = c.roll_dates(days_all)
CUT = rolls_all[rolls_all > c.FIT_END][0]          # 2016-01-15: the end of the last cycle starting in 2015
days = days_all[days_all <= CUT]
rolls = rolls_all[rolls_all <= CUT]
rf_d = c.rf_daily(days)
out = {"cut": str(CUT.date()), "indexes": {}, "vix_rule": {}}

# ---- every CBOE index in its fit period, against its benchmark fund (from the later of the two starts)
for sym, (bt, cost, what) in c.CBOE.items():
    s_d = c.cboe_daily(sym, hi=CUT)
    b_d = c.bench_daily(bt, hi=CUT)
    tab = c.table(s_d, b_d, rf_d, rolls)
    a, b = tab.index[0], c.roll_dates(days)[-1]
    yrs = c.years_between(a, b)
    ppy = len(tab) / yrs
    row = {"what": what, "benchmark": bt, "cost_per_year": cost,
           "strategy": c.summary(tab["strat"], tab["rf"], c.window(s_d, a, b), a, b, ppy),
           "benchmark_row": c.summary(tab["bench"], tab["rf"], c.window(b_d, a, b), a, b, ppy)}
    out["indexes"][sym] = row
    print(f"{sym:5s} {a.date()}..{b.date()} n={len(tab)} CAGR {row['strategy']['cagr']:+.3f} vs "
          f"{row['benchmark_row']['cagr']:+.3f}  Sharpe {row['strategy']['sharpe']:.2f} vs "
          f"{row['benchmark_row']['sharpe']:.2f}  maxDD {row['strategy']['max_dd']:.2f} vs "
          f"{row['benchmark_row']['max_dd']:.2f}")

# ---- the VIX rule: X chosen on PUT 2007-2015; PUTY 1990-2015 as context
vix = c.load_cboe("VIX")
vix = vix[vix.index <= CUT]
spx = c.load_cboe("SPX")
spx = spx[spx.index <= CUT]


def fit(sym, start):
    s_d = c.cboe_daily(sym, hi=CUT)
    r = rolls[(rolls >= max(pd.Timestamp(start), s_d.index[0]))]
    res = {}
    for x in c.X_GRID:
        cyc = c.vix_rule_cycles(s_d, rf_d, r, vix, spx, x)
        yrs = c.years_between(cyc.index[0], r[-1])
        ppy = len(cyc) / yrs
        res[x] = {"cycles": len(cyc), "time_in": float(cyc["state"].mean()),
                  "switches_per_year": float(np.abs(np.diff(cyc["state"])).sum() / yrs),
                  "sharpe": c.sharpe(cyc["rule"], cyc["rf"], ppy), "cagr": c.cagr(cyc["rule"], yrs),
                  "max_dd_cycles": c.max_dd(cyc["rule"])}
        if x == c.X_GRID[0]:
            res["plain"] = {"cycles": len(cyc), "sharpe": c.sharpe(cyc["put"], cyc["rf"], ppy),
                            "cagr": c.cagr(cyc["put"], yrs), "max_dd_cycles": c.max_dd(cyc["put"])}
    return {"from": str(r[0].date()), "to": str(r[-1].date()), "by_x": res}


out["vix_rule"]["PUT_2007_2015"] = fit("PUT", "2007-01-01")
out["vix_rule"]["PUTY_1990_2015_context"] = fit("PUTY", "1990-02-01")
for k, v in out["vix_rule"].items():
    print(k, v["from"], v["to"])
    for x, r in v["by_x"].items():
        print("  X", x, {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in r.items()})

# ---- the choice: best Sharpe on PUT; X = 0 kept if within 0.02 of the best
put = out["vix_rule"]["PUT_2007_2015"]["by_x"]
best = max(c.X_GRID, key=lambda x: put[x]["sharpe"])
chosen = 0 if put[0]["sharpe"] >= put[best]["sharpe"] - 0.02 else best
puty = out["vix_rule"]["PUTY_1990_2015_context"]["by_x"]
fitp = out["vix_rule"]["PUT_2007_2015"]
frozen = {"vix_rule_X": chosen, "best_on_PUT": best,
          "best_on_PUTY_context": max(c.X_GRID, key=lambda x: puty[x]["sharpe"]),
          "rule": "at each SPX monthly expiration, sell the 1-month ATM put (PUT, DIY costs) if the VIX close of the "
                  "day before minus the S&P 500's realized volatility over the 21 trading days ending that day is at "
                  "least X vol points; else hold T-bills for the cycle",
          "fit_period": f"PUT cycles {fitp['from']} to {fitp['to']}",
          "frozen_picks": ["PUT (DIY) vs SPY", "BXM (DIY) vs SPY", "VIX rule on PUT vs SPY and vs PUT", "JEPI vs SPY",
                           "BTC 10% OTM monthly covered call vs BTC"],
          "level": c.LEVEL}
out["frozen"] = frozen
print("frozen:", frozen["vix_rule_X"], "(best on PUT:", best, "; on PUTY:", frozen["best_on_PUTY_context"], ")")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, float):
        return None if np.isnan(o) else o
    return o


with open(os.path.join(c.HERE, "train_results.json"), "w") as f:
    json.dump(clean(out), f, indent=1)
with open(os.path.join(c.HERE, "frozen.json"), "w") as f:
    json.dump(clean(frozen), f, indent=1)
