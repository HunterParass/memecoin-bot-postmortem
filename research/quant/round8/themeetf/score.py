"""Scored launches (2020 - Nov 2025), run once with X from frozen.json; plus famous examples and comparisons.

Usage: R8THEME_RAW=<scratch> nice -n 10 python -I score.py   -> results.json
"""
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, load_json, raw  # noqa: E402
from core import HOLDS, SCORE_END, START_LAUNCH, get_panel, launches  # noqa: E402
from fetch_prices import FAMOUS  # noqa: E402
from study import evaluate  # noqa: E402


def famous(P):
    out = {}
    for s in FAMOUS:
        if s not in P.j:
            out[s] = {"missing": True}
            continue
        j = P.j[s]
        a = P.first[j]
        r = {"first_day": int(P.cal[a]), "launch_in_data": bool(P.launch_ok(j)),
             "kind": (P.lst.get(s) or {}).get("kind", "not in list"), "group": (P.lst.get(s) or {}).get("group", "")}
        for m, h in HOLDS.items():
            e = a + h
            if e < P.n:
                f = P.value_at(j, e) / P.tr[j, a] - 1
                sp = P.spy[e] / P.spy[a] - 1
                r[f"y{m // 12}"] = {"fund": float(f), "spy": float(sp)}
        e = P.n - 1
        f = P.value_at(j, e) / P.tr[j, a] - 1
        sp = P.spy[e] / P.spy[a] - 1
        yrs = (e - a) / 252
        r["to_end"] = {"fund": float(f), "spy": float(sp), "years": float(yrs),
                       "fund_2000": float(2000 * (1 + f)), "spy_2000": float(2000 * (1 + sp))}
        seg = P.tr[j, a:P.last[j] + 1]
        pk = np.maximum.accumulate(seg)
        r["worst_fall"] = float((seg / pk - 1).min())
        r["peak_day"] = int(P.cal[a + int(np.argmax(seg))])
        out[s] = r
    return out


def comparisons(P, t4):
    """$2,000 over the scored window: SPY, T-bills, BTC, SOL, staked SOL; and T4's account."""
    i0 = P.me_idx[P.me_month == 201912][0]
    i1 = P.n - 1
    res = {"window": [int(P.cal[i0]), int(P.cal[i1])]}
    sp = P.spy[i0:i1 + 1] / P.spy[i0]
    res["SPY"] = {"end": float(2000 * sp[-1]), "worst_fall": float((sp / np.maximum.accumulate(sp) - 1).min())}
    b = P.bill_idx[i1] / P.bill_idx[i0]
    res["T-bills"] = {"end": float(2000 * b), "worst_fall": 0.0}
    for pair in ("BTC-USD", "SOL-USD"):
        rows = json.load(open(raw("coinbase", f"{pair}.json")))
        d = [dt.datetime.fromtimestamp(r[0], dt.timezone.utc).strftime("%Y%m%d") for r in rows]
        c = np.array([r[4] for r in rows], float)
        d = np.array([int(x) for x in d])
        k0 = int(np.searchsorted(d, P.cal[i0]))
        k1 = int(np.searchsorted(d, P.cal[i1], side="right")) - 1
        seg = c[k0:k1 + 1]
        yrs = (k1 - k0) / 365.25
        res[pair] = {"start": int(d[k0]), "end_day": int(d[k1]), "end": float(2000 * seg[-1] / seg[0]),
                     "worst_fall": float((seg / np.maximum.accumulate(seg) - 1).min()), "years": float(yrs)}
        if pair == "SOL-USD":
            res["SOL staked (+5% a year, approximate)"] = {"end": float(2000 * seg[-1] / seg[0] * 1.05 ** yrs)}
            j0 = int(np.searchsorted(P.cal, int(d[k0])))
            res["SPY over SOL's span"] = {"end": float(2000 * P.spy[i1] / P.spy[j0])}
    res["memecoin rule, 20 trades at -5%"] = {"end": float(2000 * 0.95 ** 20)}
    res["T4 short rule (3% borrow)"] = {"end": t4["end_2000"], "worst_fall": t4["worst_fall"],
                                        "months": t4["months"]}
    return res


def expense_ratios(P, spec_syms, broad_syms):
    p = raw("nasdaqsummary", "meta.jsonl")
    if not os.path.exists(p):
        return {}
    er = {}
    for x in open(p):
        m = json.loads(x)
        if m.get("er") is not None:
            er[m["symbol"]] = m["er"]
    out = {}
    for name, syms in (("specialized", spec_syms), ("broad", broad_syms)):
        v = [er[s] for s in syms if s in er]
        if v:
            out[name] = {"n": len(v), "mean": float(np.mean(v)), "median": float(np.median(v))}
    return out


def main():
    P = get_panel()
    X = load_json(os.path.join(HERE, "frozen.json"))["X"]
    res = evaluate(P, 20200101, SCORE_END, 202002, x_runup=X, scored=True)
    res["famous"] = famous(P)
    res["comparisons"] = comparisons(P, res["T4"])
    allrec = launches(P, START_LAUNCH, SCORE_END)
    res["expense_ratios_scored"] = expense_ratios(P, [r["sym"] for r in allrec if r["kind"] == "specialized"],
                                                  [r["sym"] for r in allrec if r["kind"] == "broad"])
    dump_json(res, os.path.join(HERE, "results.json"))
    for t in ("T1", "T2", "T3", "T4"):
        print(t, {k: v for k, v in res[t].items() if not isinstance(v, (list, dict))})


if __name__ == "__main__":
    main()
