"""How much of round8/cef's rule 3 (each month, the 10 widest discounts) came in December and January holding months
(PLAN.md section 8), and how far this study's year-end picks overlap rule 3's end-of-December picks.

Usage: python -I -B rule3.py <scratch-root>
Rebuilds rule 3 with round8/cef's own code on this study's panel, compares it with round8/cef's published numbers,
and writes rule3.json here. Uses the test year-ends' picks from results.json, so it runs after the one-time score.
"""
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from engine import core  # noqa: E402

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def by_month(p, d, k0, k1):
    """Sum and mean of the monthly gaps d (holding months k0..k1-1) by the calendar month held."""
    out = {}
    for m in range(1, 13):
        sel = [t for t, k in enumerate(range(k0, k1)) if int(p.dec_dates[k + 1][5:7]) == m]
        v = d[sel]
        out[MONTHS[m - 1]] = {"months": len(v), "sum": float(v.sum()), "mean": float(v.mean()) if len(v) else None,
                              "share_positive": float(np.mean(v > 0)) if len(v) else None}
    tot = float(d.sum())
    dj = out["Dec"]["sum"] + out["Jan"]["sum"]
    n_dj = out["Dec"]["months"] + out["Jan"]["months"]
    rest = [t for t, k in enumerate(range(k0, k1)) if int(p.dec_dates[k + 1][5:7]) not in (12, 1)]
    dj_idx = [t for t, k in enumerate(range(k0, k1)) if int(p.dec_dates[k + 1][5:7]) in (12, 1)]
    return {"by_month": out, "total_sum": tot, "dec_jan_sum": dj, "dec_jan_share": dj / tot if tot else None,
            "dec_jan_months": n_dj, "all_months": k1 - k0, "even_share": n_dj / (k1 - k0),
            "mean_dec_jan": float(d[dj_idx].mean()), "mean_other": float(d[rest].mean()),
            "a_year": float(d.mean() * 12)}


def main(root):
    dd = E.Data(root)
    p = dd.p
    K = len(p.dec)
    picks = [core.sel_abs(p, k) for k in range(K)]
    ew = [core.sel_ew(p, k) for k in range(K)]
    periods = {"test": (core.k_index(p, core.TEST_FIRST_DECISION), K - 1),
               "fit": (core.k_index(p, "2003-01-31"), core.k_index(p, "2016-11-30") + 1)}
    res = {}
    for tag, (k0, k1) in periods.items():
        o = core.simulate(p, picks, k0, k1)
        e = core.simulate(p, ew, k0, k1)
        d = o["net"] - e["net"]
        dn = o["net"] - o["nav"]
        res[tag] = {"first_decision": p.dec_dates[k0], "last_hold_end": p.dec_dates[k1],
                    "rule3_a_year": core.summary(o["net"], p.tbm[k0:k1])["a_year"],
                    "excess_vs_basket_a_year": float(d.mean() * 12), "p_basket": core.boot_p(d),
                    "vs_basket": by_month(p, d, k0, k1), "vs_own_nav": by_month(p, dn, k0, k1)}
        print(tag, {k: v for k, v in res[tag].items() if not isinstance(v, dict)},
              "Dec+Jan share vs basket", round(res[tag]["vs_basket"]["dec_jan_share"], 3),
              "even", round(res[tag]["vs_basket"]["even_share"], 3), flush=True)
    pub = json.load(open(os.path.join(E.CEF, "results.json")))["rules"]["3_all_abs"]
    res["published"] = {"rule3_a_year": pub["rule"]["a_year"], "excess_vs_basket_a_year":
                        pub["excess_vs_basket_a_year"], "p_basket": pub["p_basket"]}
    # overlap: this study's year-end picks against rule 3's picks at the end-of-December decision (held in January)
    rj = os.path.join(E.OUT, "results.json")
    if os.path.exists(rj):
        r = json.load(open(rj))
        ov = {}
        for name, v in r["rules"].items():
            c = []
            for w in v["years"]:
                kd = max(k for k in range(K) if p.dec_dates[k] <= f"{w['year']}-12-31")
                r3 = {p.tickers[i] for i in picks[kd]}
                c.append(len(r3 & {pk["ticker"] for pk in w["picks"]}))
            ov[name] = {"per_year": c, "mean": float(np.mean(c))}
        res["overlap_with_rule3_end_of_december"] = ov
    res["run_at"] = E.now()
    E.dump(res, "rule3.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
