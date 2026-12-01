"""Side-by-side benchmarks for RESULTS.md (no test): $2,000 held in SPY, BTC, ETH, SOL, staked SOL (+5% a year) and
T-bills alone over each scored period, after the one entry cost. Writes bench.json. Run: python -I bench.py"""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder off the path
import common as c  # noqa: E402

PERIODS = {"crypto years (Dec 2021 - Nov 2026)": ("2021-12-01", "2026-11-30"),
           "Halloween years (Nov 2002 - Oct 2026)": ("2002-11-01", "2026-10-31"),
           "SPY era (Feb 1993 - Nov 2026)": ("1993-02-01", "2026-11-30")}


def end_value(a, cost):
    lm, _, x = c.simulate(a, np.ones(len(a["lr"]), bool), cost)
    return {"end": float(2000 * math.exp(lm.sum())), "cagr": float(c.cagr(lm)), "max_dd": c.max_drawdown(x),
            "years": len(lm) / 12}


def main():
    fm, tq = c.load_french_monthly(), c.load_treasury()
    rf = c.rf_monthly(fm, tq, pd.period_range("1926-07", "2026-11", freq="M"))
    y = c.load_yahoo_spy()
    spy = ((y["close"] + y["div"]) / y["close"].shift(1) - 1).dropna()
    out = {}
    for name, (s0, s1) in PERIODS.items():
        a = c.daily_asset(tr=spy, rf_m=rf, start=s0, end=s1)
        row = {"SPY": end_value(a, c.COST["spy"])}
        tb = c.simulate(a, np.zeros(len(a["lr"]), bool), 0.0)[0]
        row["T-bills"] = {"end": float(2000 * math.exp(tb.sum())), "cagr": float(c.cagr(tb))}
        if s0 == "2021-12-01":
            for k, sym in (("BTC", "BTCUSDT"), ("ETH", "ETHUSDT"), ("SOL", "SOLUSDT")):
                row[k] = end_value(c.daily_asset(close=c.load_binance(sym), rf_m=rf, start=s0, end=s1),
                                   c.COST["crypto"])
            st = row["SOL"]
            row["SOL staked (+5% a year)"] = {"end": st["end"] * 1.05 ** st["years"],
                                              "cagr": (1 + st["cagr"]) * 1.05 - 1}
        out[name] = row
    c.dump(out, "bench.json")
    for name, row in out.items():
        print(name, {k: round(v["end"]) for k, v in row.items()})


if __name__ == "__main__":
    main()
