"""Descriptive extras added after scoring (no verdict, nothing re-scored): why per-launch losses and the monthly
short disagree (swings), results by launch year, and the 2021 thematic cohort in dollars.

Usage: R8THEME_RAW=<scratch> nice -n 10 python -I extra.py   -> extra.json
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json  # noqa: E402
from core import SCORE_END, calendar_series, get_panel, launches  # noqa: E402
from study import hold_table  # noqa: E402


def main():
    P = get_panel()
    recs = launches(P, 20200101, SCORE_END)
    spec = [r for r in recs if r["kind"] == "specialized"]
    them = [r for r in spec if r["why"] == "thematic"]
    broad = [r for r in recs if r["kind"] == "broad"]
    out = {}
    # (a) the same launches as T2's per-launch test, month by month: arithmetic vs compounded
    fin = [r for r in spec if r["day"] <= 20231129]
    _, x, _ = calendar_series(P, fin, 36, 202002, int(P.month[-1]))
    out["T2_launches_calendar_mean_gap_month"] = float(x.mean())
    a = []
    for r in fin:
        _, fr, sr = P.month_rets(r["j"])
        a.append(float(np.mean(sr[:36] - fr[:36])))
    out["T2_launches_launch_weighted_mean_gap_month"] = float(np.mean(a))
    # (a2) the scored calendar condition charged trading costs with the short seller's sign (a code slip found
    # after scoring); the holder's version (costs added to the gap) for T1-T3, to show no verdict moves
    from common import load_json
    from core import boot_series
    X = load_json(os.path.join(HERE, "frozen.json"))["X"]
    from core import group_members, runup
    members = group_members(P)
    hot = []
    for r in spec:
        ru, _ = runup(P, r, members)
        if ru is not None and ru >= X:
            hot.append(r)
    for name, sub, H in (("T1", spec, 12), ("T2", spec, 36), ("T3", hot, 12)):
        _, xx, _ = calendar_series(P, sub, H, 202002, int(P.month[-1]), cost=-0.0025)
        pp, _ = boot_series(xx)
        out[f"{name}_calendar_holder_costs"] = {"mean_month": float(xx.mean()), "p": pp}
    # (b) swings: annualised volatility of monthly returns over each fund's first 36 months, and SPY's same months
    def vols(sub):
        fv, sv = [], []
        for r in sub:
            _, fr, sr = P.month_rets(r["j"])
            fr, sr = fr[:36], sr[:36]
            if len(fr) >= 12:
                fv.append(np.std(fr, ddof=1) * np.sqrt(12))
                sv.append(np.std(sr, ddof=1) * np.sqrt(12))
        return {"n": len(fv), "fund_vol_median": float(np.median(fv)), "spy_vol_median": float(np.median(sv))}
    out["vol_specialized"], out["vol_thematic"], out["vol_broad"] = vols(spec), vols(them), vols(broad)
    # (c) by launch year
    by = {}
    for y in range(2020, 2026):
        row = {}
        for name, sub in (("thematic", them), ("sector", [r for r in spec if r["why"] == "sector"]),
                          ("broad", broad)):
            s = [r for r in sub if r["day"] // 10000 == y]
            for m in (12, 36):
                h = hold_table(P, s, m)
                if h:
                    row[f"{name}_{m}"] = {"n": len(h), "mean_gap": float(np.mean([t["gap"] for t in h])),
                                          "median_fund": float(np.median([t["fund"] for t in h])),
                                          "mean_spy": float(np.mean([t["spy"] for t in h]))}
        by[str(y)] = row
    out["by_year"] = by
    # (d) $2,000 split equally over every 2021 thematic launch, each held 3 years, against SPY over the same days
    h = hold_table(P, [r for r in them if r["day"] // 10000 == 2021], 36)
    out["cohort_2021_thematic_36m"] = {"n": len(h), "end": float(2000 * (1 + np.mean([t["fund"] for t in h]))),
                                       "spy_end": float(2000 * (1 + np.mean([t["spy"] for t in h]))),
                                       "worst": sorted([[t["sym"], round(t["fund"], 3)] for t in h],
                                                       key=lambda z: z[1])[:5]}
    dump_json(out, os.path.join(HERE, "extra.json"))
    for k, v in out.items():
        print(k, v)


if __name__ == "__main__":
    main()
