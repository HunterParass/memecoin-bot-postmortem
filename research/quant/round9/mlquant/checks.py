"""Data checks before any return is computed (PLAN.md section 2): mechanics only, no returns.
Writes checks.json here and listing/dropped.json (member-months with more than 5% of 4-hour candles missing).

Usage: R9ML_SCRATCH=... python -I checks.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, masked, raw_dir
from features import load_arrays


def main():
    a, uni = load_arrays()
    syms = list(a["syms"])
    pos = {s: i for i, s in enumerate(syms)}
    idx = pd.to_datetime(a["grid"], unit="ms", utc=True)
    months = idx.strftime("%Y-%m")
    symsjson = json.loads((raw_dir("listing") / "symbols.json").read_text())
    out = {"members_ever": len(syms), "member_months": sum(len(v) for v in uni.values())}
    dropped, miss_rows, per_sym = {}, [], {}
    for m, ss in uni.items():
        rows = months == m
        for s in ss:
            i = pos[s]
            c = a["close"][i, rows]
            miss = float(np.mean(np.isnan(c)))
            miss_rows.append(miss)
            if miss > 0.05:
                # a coin delisted inside the month is not "missing": count only up to its last candle
                last = np.nonzero(~np.isnan(c))[0]
                miss_live = float(np.mean(np.isnan(c[: last[-1] + 1]))) if len(last) else 1.0
                if miss_live > 0.05:
                    dropped.setdefault(m, []).append(s)
            d = per_sym.setdefault(s, {"member_months": 0, "bars": 0, "missing_bars": 0, "zero_volume_bars": 0,
                                       "funding_per_day": [], "metrics_present": 0})
            d["member_months"] += 1
            d["bars"] += int(rows.sum())
            d["missing_bars"] += int(np.isnan(c).sum())
            d["zero_volume_bars"] += int(np.sum(a["qv"][i, rows] == 0))
            nday = rows.sum() / 6
            d["funding_per_day"].append(float(np.nansum(a["fund_n"][i, rows]) / nday))
            d["metrics_present"] += int(np.sum(~np.isnan(a["oi"][i, rows])))
    for s, d in per_sym.items():
        d["funding_per_day"] = float(np.median(d["funding_per_day"]))
        d["metrics_share"] = d.pop("metrics_present") / d["bars"]
    out["member_month_missing_bar_share"] = {"median": float(np.median(miss_rows)),
                                             "max": float(np.max(miss_rows)),
                                             "over_5pct": int(np.sum(np.array(miss_rows) > 0.05))}
    out["dropped_member_months"] = {m: [masked(s) for s in v] for m, v in dropped.items()}
    out["per_symbol"] = {masked(s): d for s, d in sorted(per_sym.items())}
    out["listed_2026_members"] = sorted({masked(s) for v in uni.values() for s in v
                                         if symsjson[s]["kl_months"][0] >= "2026-01"})
    fpd = [d["funding_per_day"] for d in per_sym.values()]
    out["funding_settlements_per_day_median_by_symbol"] = {str(k): int(v) for k, v in
                                                           zip(*np.unique(np.round(fpd, 1), return_counts=True))}
    # metrics coverage by year (share of member bars with an open-interest value / a taker ratio)
    cov = {}
    for y in range(2020, 2027):
        tot = has = has_t = 0
        for m, ss in uni.items():
            if m.startswith(str(y)):
                rows = months == m
                for s in ss:
                    tot += rows.sum()
                    has += int(np.sum(~np.isnan(a["oi"][pos[s], rows])))
                    has_t += int(np.sum(~np.isnan(a["toppos"][pos[s], rows])))
        cov[str(y)] = {"open_interest": round(has / tot, 4), "top_trader_ratio": round(has_t / tot, 4)} if tot \
            else None
    out["metrics_coverage_by_year"] = cov
    # universe pre-filter recall
    uc = pd.read_csv(HERE / "universe.csv")
    pr = uc["prefilter_rank"].dropna()
    out["prefilter_recall"] = {
        "member_rows": int(len(uc)), "with_prefilter_rank": int(len(pr)), "rank_1_50": int((pr <= 50).sum()),
        "rank_51_100": int(((pr > 50) & (pr <= 100)).sum()), "rank_101_120": int(((pr > 100) & (pr <= 120)).sum()),
        "rank_121_150": int((pr > 120).sum()),
        "months_with_a_member_ranked_121_150": int(uc[uc["prefilter_rank"] > 120]["month"].nunique())}
    out["members_per_month"] = {"min": min(len(v) for v in uni.values()), "max": max(len(v) for v in uni.values())}
    (raw_dir("listing") / "dropped.json").write_text(json.dumps(dropped))
    (HERE / "checks.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "per_symbol"}, indent=1)[:4000])


if __name__ == "__main__":
    main()
