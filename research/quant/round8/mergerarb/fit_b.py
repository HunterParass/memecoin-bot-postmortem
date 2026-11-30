"""Choose B's discount Y on 2018-2020 entries only (PLAN.md section 4) and freeze it.

Usage: python -I fit_b.py   -> train_b.json, frozen.json
Computes nothing for entries after 2020-12-31.
"""
import bisect
import datetime as dt
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import spac as B  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
GRID = [0.0, 0.005, 0.01, 0.02, 0.03]
FIT_START, FIT_STOP = dt.date(2018, 1, 1), dt.date(2020, 12, 31)


def calendar():
    spy = C.yahoo("yahoo_funds", "SPY")
    irx = C.yahoo("yahoo_funds", "^IRX")
    cal = [d for d in spy["dates"] if d <= C.END]
    return cal, C.tbill_daily(irx)


def portfolio_months(trs, cal, rf, start):
    end = max(t["end"] for t in trs)
    days, idx, cnt = B.pooled([t["vals"] for t in trs], cal, rf, start, end)
    cash = C.cash_index(days, rf)
    m_s = C.monthly(days, idx)
    m_c = dict(C.monthly(days, cash))
    ex = [(k, r - m_c[k]) for k, r in m_s]
    return ex, days, idx, cnt


def main():
    cal, rf = calendar()
    spacs, cash = B.build(cal, rf)
    res = {}
    for y in GRID:
        trs = B.trades(spacs, cal, cash, y, FIT_START, FIT_STOP)
        if not trs:
            res[y] = {"trades": 0}
            continue
        ex, days, idx, cnt = portfolio_months(trs, cal, rf, cal[bisect.bisect_left(cal, FIT_START) - 1])
        x = np.array([v for k, v in ex])
        t = x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")
        res[y] = {"trades": len(trs), "months": len(x), "first_month": ex[0][0], "last_month": ex[-1][0],
                  "mean_month_excess": float(x.mean()), "t": float(t),
                  "redeemed": sum(tr["kind"] == "redeem" for tr in trs),
                  "sold": sum(tr["kind"] == "sale" for tr in trs), "open": sum(tr["kind"] == "open" for tr in trs),
                  "mean_discount": float(np.mean([1 - tr["price"] / tr["tps_known"] for tr in trs])),
                  "share_days_with_position": float((cnt > 0).mean())}
        print(y, res[y])
    ok = {y: r for y, r in res.items() if r.get("trades", 0) >= 20 and math.isfinite(r.get("t", float("nan")))}
    if ok:
        best = max(ok, key=lambda y: ok[y]["t"])
        chosen = min(y for y in ok if ok[y]["t"] >= 0.9 * ok[best]["t"]) if ok[best]["t"] > 0 else best
    else:
        chosen = None
    usable = [s for s in spacs if s["usable"]]
    cover = {}
    for s in spacs:
        k = s["ipo"].year
        c = cover.setdefault(k, {"spacs": 0, "usable": 0, "merged": 0, "pending": 0, "other": 0})
        c["spacs"] += 1
        c["usable"] += s["usable"]
        st = s["status"].split("_no_ticker")[0]
        c["merged" if st == "merged" else "pending" if st == "pending" else "other"] += 1
    out = {"grid": {str(k): v for k, v in res.items()}, "chosen_Y": chosen, "coverage_by_ipo_year": cover,
           "usable_spacs": len(usable)}
    json.dump(out, open(os.path.join(HERE, "train_b.json"), "w"), indent=1, default=str)
    json.dump({"B1_Y": chosen, "chosen_at_utc": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
               "rule": "highest t of the pooled monthly excess over T-bills on 2018-2020 entries, >= 20 trades; "
                       "smallest Y within 10% of the best t"},
              open(os.path.join(HERE, "frozen.json"), "w"), indent=1)
    print("chosen Y:", chosen, "usable SPACs:", len(usable))


if __name__ == "__main__":
    main()
