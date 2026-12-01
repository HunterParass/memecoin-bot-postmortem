"""Cross-check Nasdaq's data against Yahoo's for a few symbols: closes on common days, and total return with dividends.

Usage: python -I crosscheck.py SYM ...   (after fetch_misc.py yahoo SYM ...) -> crosscheck.json
Compares Nasdaq's split-adjusted close with Yahoo's split-adjusted close, and the dividend-inclusive growth of each
over the overlap (Nasdaq close + Nasdaq dividends against Yahoo's adjusted close).
"""
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, raw  # noqa: E402
from core import Panel  # noqa: E402


def main():
    P = Panel()
    P.load_dividends()
    out = {}
    for s in sys.argv[1:]:
        p = raw("yahoo", f"{s}.json")
        if not os.path.exists(p) or s not in P.col:
            out[s] = "missing"
            continue
        res = json.load(open(p))["chart"]["result"][0]
        ts = res["timestamp"]
        q = res["indicators"]["quote"][0]["close"]
        adj = res["indicators"]["adjclose"][0]["adjclose"]
        d = [int(datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y%m%d")) for t in ts]
        idx = np.searchsorted(P.cal, d)
        ok = [(i, c, a) for i, c, a, dd in zip(idx, q, adj, d)
              if i < P.T and P.cal[i] == dd and c is not None and a is not None]
        if len(ok) < 50:
            out[s] = "too few common days"
            continue
        ii = np.array([o[0] for o in ok])
        yc = np.array([o[1] for o in ok])
        ya = np.array([o[2] for o in ok])
        nc = P.close[ii, P.col[s]].astype(float)
        good = np.isfinite(nc)
        rel = np.abs(nc[good] / yc[good] - 1)
        tr = P.total_return(s)[ii]
        g_n = tr[good][-1] / tr[good][0]
        g_y = ya[good][-1] / ya[good][0]
        out[s] = {"days": int(good.sum()), "median_close_gap": float(np.median(rel)), "max_close_gap": float(rel.max()),
                  "days_gap_over_1pct": int((rel > 0.01).sum()), "growth_nasdaq_with_divs": float(g_n),
                  "growth_yahoo_adjclose": float(g_y), "first": int(P.cal[ii[good][0]]),
                  "last": int(P.cal[ii[good][-1]])}
    dump_json(out, os.path.join(HERE, "crosscheck.json"))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
