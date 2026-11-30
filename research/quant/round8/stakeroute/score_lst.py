"""Score the LST variants (1, 2, 3, 5) once on Dec 1 2024 - Nov 30 2026 with the choices in frozen.json, and the
descriptive tables (each LST's yield by year, the data cross-checks). PLAN.md sections 5-8.

  python -I research/quant/round8/stakeroute/score_lst.py --built <scratch>/r8stakeroute/built \
      --raw <scratch>/r8stakeroute/hist [--dry-run-on-fit]

--dry-run-on-fit runs the same code on the fit period only (to test it) and writes nothing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import BIG4  # noqa: E402
from sim import SPLIT, block_bootstrap_p, load_lst, random_paths, rotate, split3, weekly_excess  # noqa: E402

HERE = Path(__file__).resolve().parent
END = dt.date(2026, 11, 30)
YEARS = {"Jan-Nov 2024": (dt.date(2024, 1, 1), dt.date(2024, 12, 1)),
         "Dec 2024-Nov 2025": (dt.date(2024, 12, 1), dt.date(2025, 12, 1)),
         "Dec 2025-Nov 2026": (dt.date(2025, 12, 1), dt.date(2026, 11, 30))}
K = 5


def per_year(days, wealth, bench, i0):
    out = {}
    for name, (a, b) in YEARS.items():
        if a < days[i0] or b > days[i0 + len(wealth) - 1]:
            continue
        ia, ib = days.index(a) - i0, days.index(b) - i0
        out[name] = {"strategy_pct": round((wealth[ib] / wealth[ia] - 1) * 100, 3),
                     "JitoSOL_pct": round((bench[ib] / bench[ia] - 1) * 100, 3),
                     "extra_sol_on_10": round(10 * (wealth[ib] / wealth[ia] - bench[ib] / bench[ia]), 4)}
    return out


def llama_check(raw: Path, days, vals) -> dict:
    """DefiLlama's reported APY, averaged over the days it covers, against the value-based yield over the same days."""
    out = {}
    for n, v in vals.items():
        f = raw / "llama" / f"{n}.json"
        if not f.exists():
            continue
        pts = {}
        for p in json.loads(f.read_text()).get("data", []):
            d = dt.date.fromisoformat(p["timestamp"][:10])
            if p.get("apy") is not None:
                pts[d] = float(p["apy"])
        span = [d for d in days if d in pts and np.isfinite(v[days.index(d)])]
        if len(span) < 60:
            continue
        a, b = span[0], span[-1]
        ia, ib = days.index(a), days.index(b)
        yrs = (b - a).days / 365
        val_yield = (v[ib] / v[ia]) ** (1 / yrs) - 1
        mean_apy = float(np.mean([pts[d] for d in span])) / 100
        out[n] = {"from": str(a), "to": str(b), "days": len(span), "value_based_pct_a_year": round(val_yield * 100, 3),
                  "defillama_mean_apy_pct": round(mean_apy * 100, 3),
                  "gap_pct_points": round((mean_apy - val_yield) * 100, 3)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--built", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--dry-run-on-fit", action="store_true")
    a = ap.parse_args()
    fz = json.loads((HERE / "frozen.json").read_text())
    cost = fz["cost"]
    days, vals = load_lst(Path(a.built) / "lst_daily.csv")
    universe = list(BIG4)
    if a.dry_run_on_fit:
        i0, i1 = days.index(dt.date(2024, 6, 3)), days.index(SPLIT)
        n_paths, draws = 100, 500
    else:
        i0, i1 = days.index(SPLIT), days.index(END)
        n_paths, draws = 2000, 10_000
    bench = rotate(days, vals, universe, i0, i1, 30, 0.0, cost, sched=[])[0]
    res = {"period": f"{days[i0]} 00:00 to {days[i1]} 00:00 UTC", "hold_JitoSOL_end_sol": round(float(bench[-1]), 5),
           "variants": {}}
    specs = {"1 rotate by 30-day yield": (30, 0.0), "2 rotate by 90-day yield": (90, 0.0),
             "3 rotate when the gap beats the cost by X": (fz["variant3"]["W"], fz["variant3"]["X"])}
    for seed_add, (name, (w, x)) in enumerate(specs.items()):
        wealth, sw = rotate(days, vals, universe, i0, i1, w, x, cost)
        r = weekly_excess(wealth, bench)
        p = block_bootstrap_p(r, draws=draws)
        finals = random_paths(days, vals, universe, i0, i1, w, cost, len(sw), n_paths, 12345 + seed_add)
        share = float((finals >= wealth[-1] - 1e-12).mean())
        hi_cost = {h: {t: c + 15e-4 for t, c in row.items()} for h, row in cost.items()}
        w_hi, sw_hi = rotate(days, vals, universe, i0, i1, w, x, hi_cost)
        extra = float(wealth[-1] - bench[-1])
        res["variants"][name] = {
            "W": w, "X": x, "end_sol": round(float(wealth[-1]), 5), "extra_sol_vs_JitoSOL": round(extra, 5),
            "switches": len(sw), "path": sw, "weeks": len(r), "bootstrap_p": round(p, 4),
            "random_paths": n_paths, "random_share_at_least_as_good": round(share, 4),
            "random_median_end_sol": round(float(np.median(finals)), 5),
            "random_p5_p95_end_sol": [round(float(np.percentile(finals, 5)), 5),
                                      round(float(np.percentile(finals, 95)), 5)],
            "passes": bool(extra > 0 and p < 0.05 / K and share <= 0.05),
            "per_year": per_year(days, wealth, bench, i0),
            "cost_plus_15bps": {"extra_sol_vs_JitoSOL": round(float(w_hi[-1] - bench[-1]), 5),
                                "switches": len(sw_hi)}}
    picks = fz["variant5"]["picks"]
    w5 = split3(vals, picks, i0, i1, cost)
    r5 = weekly_excess(w5, bench)
    p5 = block_bootstrap_p(r5, draws=draws)
    combos = {}
    have = [n for n in universe if np.isfinite(vals[n][i0])]
    for c in itertools.combinations(have, 3):
        combos["+".join(c)] = round(float(split3(vals, list(c), i0, i1, cost)[-1]), 5)
    res["variants"]["5 equal split across the top 3, no switching"] = {
        "picks": picks, "end_sol": round(float(w5[-1]), 5), "extra_sol_vs_JitoSOL": round(float(w5[-1] - bench[-1]), 5),
        "bootstrap_p": round(p5, 4), "all_3_of_big4_splits_end_sol": combos,
        "passes": False, "why_cannot_pass": "a baseline: too few possible splits for the random-pick bar (PLAN.md)",
        "per_year": per_year(days, w5, bench, i0)}
    if a.dry_run_on_fit:
        print(json.dumps(res, indent=1)[:3000])
        return
    # descriptive: every LST held, by year (the fit year included), and the cross-checks
    hold = {}
    for n, v in vals.items():
        row = {}
        for yname, (ya, yb) in YEARS.items():
            ia, ib = days.index(ya), days.index(yb)
            if np.isfinite(v[ia]) and np.isfinite(v[ib]):
                g = v[ib] / v[ia] - 1
                ann = (1 + g) ** (365 / (ib - ia)) - 1
                row[yname] = {"pct": round(g * 100, 3), "pct_a_year": round(ann * 100, 3),
                              "sol_on_10": round(10 * g, 4)}
        if np.isfinite(v[i0]) and np.isfinite(v[i1]):
            g = v[i1] / v[i0] - 1
            row["score period, 2 years"] = {"pct": round(g * 100, 3), "sol_on_10": round(10 * g, 4),
                                            "pct_a_year": round(((1 + g) ** (365 / (i1 - i0)) - 1) * 100, 3)}
        hold[n] = row
    res["hold_each_lst"] = hold
    res["check_defillama"] = llama_check(Path(a.raw), days, vals)
    now = json.loads((Path(a.raw) / "now" / "values_now.json").read_text())
    res["check_onchain_now"] = {n: {"series_nov30_00utc": round(float(vals[n][i1]), 9), "onchain_now": round(x, 9),
                                    "gap_bps": round((x / vals[n][i1] - 1) * 1e4, 2)}
                                for n, x in now["value"].items() if n in vals and np.isfinite(vals[n][i1])}
    (HERE / "score_lst.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: {kk: v[kk] for kk in ("end_sol", "extra_sol_vs_JitoSOL", "bootstrap_p", "passes")
                          if kk in v} | ({"switches": v["switches"], "random_share": v["random_share_at_least_as_good"]}
                                         if "switches" in v else {})
                      for k, v in res["variants"].items()}, indent=1))
    print("hold JitoSOL end", res["hold_JitoSOL_end_sol"])


if __name__ == "__main__":
    main()
