"""Choose each test's grid point on the fit period only (events before Dec 1, 2023) and freeze it.

Usage: python -I fit.py   (writes fit_results.json and frozen.json)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE
from engine import GRID_V1, GRID_V2, Coin, summary, tstat, v1_trades, v2_trades

MIN_FIT_TRADES = 100


def pick(rows):
    ok = [r for r in rows if r["n"] >= MIN_FIT_TRADES and np.isfinite(r["t"])]
    return max(ok, key=lambda r: (r["t"], r["n"])) if ok else None


def run_v1(coins):
    rows = []
    for m, hi, lo in GRID_V1:
        tr = pd.concat([v1_trades(c, c.events("fit")["t"].to_numpy(), m, hi, lo) for c in coins])
        s = summary(tr, 1.0)
        rows.append({"m": m, "hi": hi, "lo": lo, "n": s.get("n", 0), "net_mean": s.get("net_mean"),
                     "gross_mean": s.get("gross_mean"), "t": tstat(tr["net"]) if len(tr) else np.nan,
                     "shorts": s.get("shorts"), "longs": s.get("longs")})
    return rows


def run_v2(coins):
    rows = []
    for h, hi in GRID_V2:
        tr = pd.concat([v2_trades(c, c.events("fit")["t"].to_numpy(), c.events("fit")["F8_known"].to_numpy(), h, hi)
                        for c in coins])
        s = summary(tr, 1.0)
        rows.append({"h": h, "hi": hi, "n": s.get("n", 0), "net_mean": s.get("net_mean"),
                     "gross_mean": s.get("gross_mean"), "t": tstat(tr["net"]) if len(tr) else np.nan})
    return rows


def main():
    coins = {c: Coin(c) for c in ("BTC", "ETH", "SOL")}
    res = {"T1": run_v1([coins["BTC"]]), "T2": run_v2([coins["BTC"]]),
           "T3": run_v1([coins["ETH"], coins["SOL"]]), "T4": run_v2([coins["ETH"], coins["SOL"]])}
    frozen = {k: pick(v) for k, v in res.items()}
    frozen["signal_source"] = {c: ("last settled rate" if o.use_last_settled else "predicted rate F^ (rebuilt)")
                               for c, o in coins.items()}
    clean = json.loads(json.dumps(res, default=float).replace("NaN", "null"))
    (HERE / "fit_results.json").write_text(json.dumps(clean, indent=0) + "\n")
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1) + "\n")
    for k in ("T1", "T2", "T3", "T4"):
        print(k, frozen[k])
    print(frozen["signal_source"])


if __name__ == "__main__":
    main()
