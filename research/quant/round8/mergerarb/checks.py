"""Data checks before any result (PLAN.md section 2): rows, gaps, close+dividends vs Yahoo's adjusted close, ^IRX vs
BIL. Prints and saves only differences between two measures of the same thing, never a fund's return.
Usage: python -I checks.py   -> checks.json
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FUNDS = ["MNA", "MRGR", "ARB", "MERFX", "ARBFX", "GABCX", "SPY", "BIL", "BTC-USD", "SOL-USD"]


def main():
    out = {}
    irx = C.yahoo("yahoo_funds", "^IRX")
    rf = C.tbill_daily(irx)
    out["^IRX"] = {"rows": len(irx["dates"]), "first": str(irx["dates"][0]), "last": str(irx["dates"][-1])}
    for t in FUNDS:
        s = C.yahoo("yahoo_funds", t)
        dates = s["dates"]
        gaps = [(str(a), (b - a).days) for a, b in zip(dates[:-1], dates[1:]) if (b - a).days > 5]
        tr = C.total_return_index(s)
        adj = s["adj"]
        ok = np.isfinite(adj)
        # yearly growth of my total return vs Yahoo's adjusted close, difference only
        yrs = sorted({d.year for d in dates})
        diffs = {}
        for y in yrs:
            ii = [i for i, d in enumerate(dates) if d.year == y and ok[i]]
            if len(ii) < 2:
                continue
            a, b = ii[0], ii[-1]
            diffs[y] = round((tr[b] / tr[a]) - (adj[b] / adj[a]), 5)
        worst = max(diffs.items(), key=lambda kv: abs(kv[1])) if diffs else None
        out[t] = {"rows": len(dates), "first": str(dates[0]), "last": str(dates[-1]), "gaps_over_5_days": gaps[:10],
                  "n_gaps": len(gaps), "dividends": int((s["div"] > 0).sum()), "splits": len(s["splits"]),
                  "tr_minus_adj_worst_year": worst,
                  "years_off_by_more_than_0.2pct": [y for y, v in diffs.items() if abs(v) > 0.002]}
        print(t, out[t]["rows"], out[t]["first"], out[t]["last"], "gaps", len(gaps), "worst TR-adj year", worst,
              "years >0.2%:", out[t]["years_off_by_more_than_0.2pct"])
    # ^IRX cash vs BIL total return, by year (difference only)
    bil = C.yahoo("yahoo_funds", "BIL")
    cash = C.cash_index(bil["dates"], rf)
    tr = C.total_return_index(bil)
    diffs = {}
    for y in sorted({d.year for d in bil["dates"]}):
        ii = [i for i, d in enumerate(bil["dates"]) if d.year == y]
        a, b = ii[0], ii[-1]
        diffs[y] = round(cash[b] / cash[a] - tr[b] / tr[a], 4)
    out["irx_minus_bil_by_year"] = diffs
    print("IRX cash minus BIL by year:", diffs)
    json.dump(out, open(os.path.join(HERE, "checks.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
