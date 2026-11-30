"""Descriptive numbers added after the single scored run (no test, no verdict; PLAN.md amendment of Nov 30, 21:00):
holding SPY/BTC/SOL over the scored windows, the funds' excess over T-bills by era, and B1 without the trades
entered in the last days before the estimated deadline.
Usage: python -I extra.py   -> extra.json
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import fit_b  # noqa: E402
import score as S  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = {"2019-01..2026-11": ("2019-01", "2026-11"), "2021-01..2026-11": ("2021-01", "2026-11"),
           "2009-12..2026-11": ("2009-12", "2026-11")}
ERAS = [("1989-02", "1999-12"), ("2000-01", "2009-12"), ("2010-01", "2018-12"), ("2019-01", "2026-11")]


def grow(t, a, b):
    d, i = S.series(t)
    m = C.monthly(d, i, a, b)
    if not m or m[0][0] > a:
        return None
    g = float(np.prod([1 + v for k, v in m]))
    return {"cagr": g ** (12 / len(m)) - 1, "end_2000": 2000 * g, "months": len(m)}


def main():
    cal, rf = fit_b.calendar()
    out = {"hold": {}, "eras": {}}
    for w, (a, b) in WINDOWS.items():
        out["hold"][w] = {t: grow(t, a, b) for t in ("SPY", "BTC-USD", "SOL-USD", "MNA", "MERFX", "BIL")}
        sol = out["hold"][w]["SOL-USD"]
        if sol:  # staking adds ~5% a year in SOL
            n = sol["months"]
            out["hold"][w]["SOL staked ~5%"] = {"end_2000": sol["end_2000"] * 1.05 ** (n / 12)}
    for t in ("MERFX", "GABCX", "ARBFX", "MNA", "MRGR"):
        d, i = S.series(t)
        cash = C.cash_index(d, rf)
        m = dict(C.monthly(d, i))
        mc = dict(C.monthly(d, cash))
        for a, b in ERAS:
            ks = [k for k in m if a <= k <= b]
            if len(ks) < 24:
                continue
            r = np.array([m[k] for k in ks])
            f = np.array([mc[k] for k in ks])
            ex = r - f
            out["eras"].setdefault(t, {})[f"{ks[0]}..{ks[-1]}"] = {
                "cagr": float(np.prod(1 + r) ** (12 / len(r)) - 1),
                "tbill": float(np.prod(1 + f) ** (12 / len(f)) - 1),
                "excess_per_year": float(np.prod(1 + r) ** (12 / len(r)) - np.prod(1 + f) ** (12 / len(f))),
                "P_boot": C.block_boot_p(ex)}
    # Yahoo misses some year-end fund distributions (a December drop with no dividend recorded): treat each
    # December day that fell more than 2% with less than half of the drop recorded as a dividend as a distribution
    out["distribution_repair"] = {}
    for t in ("MNA", "MRGR", "ARB", "MERFX", "ARBFX", "GABCX"):
        s = C.yahoo("yahoo_funds", t)
        c, dv, d = s["close"], s["div"].copy(), s["dates"]
        fixed = []
        for k in range(1, len(c)):
            drop = c[k - 1] - c[k] - dv[k]
            if d[k].month == 12 and (c[k] + dv[k]) / c[k - 1] - 1 < -0.02 and dv[k] < 0.5 * (c[k - 1] - c[k]):
                dv[k] += drop
                fixed.append(str(d[k]))
        idx = C.total_return_index({"close": c, "div": dv})
        cash = C.cash_index(d, rf)
        m = C.monthly(d, idx)
        mc = dict(C.monthly(d, cash))
        r_ = np.array([v for k, v in m])
        f = np.array([mc[k] for k, v in m])
        out["distribution_repair"][t] = {"days": fixed, "excess_per_year": float(
            np.prod(1 + r_) ** (12 / len(r_)) - np.prod(1 + f) ** (12 / len(f))), "P_boot": C.block_boot_p(r_ - f)}
    r = json.load(open(os.path.join(HERE, "results.json")))
    per = r["B1"]["per_trade"]
    short = [p for p in per if p["days"] <= 7 and p["kind"] == "sale"]
    out["B1_short_sales"] = {"n": len(short), "mean_R": float(np.mean([p["R"] for p in short])) if short else None,
                             "names": [p["name"] for p in short]}
    sales = [p for p in per if p["kind"] == "sale"]
    out["B1_sales"] = {"n": len(sales), "mean_R": float(np.mean([p["R"] for p in sales])) if sales else None}
    red = [p for p in per if p["kind"] == "redeem"]
    out["B1_redeemed"] = {"n": len(red), "mean_R": float(np.mean([p["R"] for p in red])),
                          "mean_excess": float(np.mean([p["excess"] for p in red])),
                          "median_days": float(np.median([p["days"] for p in red])),
                          "mean_ann": float(np.mean([p["ann"] for p in red])),
                          "median_ann": float(np.median([p["ann"] for p in red]))}
    json.dump(out, open(os.path.join(HERE, "extra.json"), "w"), indent=1, default=float)
    print(json.dumps(out, indent=1, default=lambda x: round(float(x), 4))[:4000])


if __name__ == "__main__":
    main()
