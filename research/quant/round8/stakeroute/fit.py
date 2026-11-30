"""Freeze the choices before the score period is read (PLAN.md sections 4-5): the switching cost of each big-4 pair,
variant 3's window and margin (fit period Jan 1 - Dec 1 2024 only), variant 5's three picks (trailing 90-day yield on
Dec 1 2024). Reads only values up to Dec 1 2024 00:00 UTC; writes frozen.json and fit_results.json.

  python -I research/quant/round8/stakeroute/fit.py --built <scratch>/r8stakeroute/built --raw <scratch>/.../hist
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import BIG4  # noqa: E402
from sim import SPLIT, load_lst, rotate, trailing  # noqa: E402

HERE = Path(__file__).resolve().parent
FIT0 = dt.date(2024, 1, 1)
GRID_W, GRID_X = (30, 90), (0.0005, 0.0010, 0.0020, 0.0040)


def costs(raw: Path) -> dict:
    live = json.loads((HERE / "live_costs.json").read_text())["cost_bps_median"]
    fees = json.loads((raw / "now" / "values_now.json").read_text())["fees"]
    out, why = {}, {}
    for a in BIG4:
        out[a], why[a] = {}, {}
        unstake = fees[a].get("stake_withdrawal_fee", fees[a].get("delayed_unstake_fee"))
        for b in BIG4:
            if a == b:
                continue
            swap = live[f"{a}->{b}@10"] / 1e4
            slow = unstake + 3e-4 + fees[b]["sol_deposit_fee"]
            out[a][b] = round(max(10e-4, min(swap, slow)), 6)
            why[a][b] = {"swap_live_bps": round(swap * 1e4, 2), "slow_route_bps": round(slow * 1e4, 2),
                         "used_bps": round(out[a][b] * 1e4, 2)}
    return out, why


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--built", required=True)
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    days, vals = load_lst(Path(a.built) / "lst_daily.csv")
    i0, i1 = days.index(FIT0), days.index(SPLIT)
    # only the fit period exists for this script: everything after Dec 1 2024 00:00 is blanked before use
    vals = {n: np.where(np.arange(len(days)) <= i1, v, np.nan) for n, v in vals.items()}
    universe = list(BIG4)
    cost, why = costs(Path(a.raw))
    hold = rotate(days, vals, universe, i0, i1, 30, 0.0, cost, sched=[])[0]
    fit = {"period": f"{FIT0} 00:00 to {SPLIT} 00:00 UTC", "hold_JitoSOL_end_sol": round(float(hold[-1]), 5),
           "grid": []}
    for w in GRID_W:
        for x in (0.0,) + GRID_X:
            wealth, sw = rotate(days, vals, universe, i0, i1, w, x, cost)
            fit["grid"].append({"W": w, "X": x, "end_sol": round(float(wealth[-1]), 5),
                                "extra_sol_vs_JitoSOL": round(float(wealth[-1] - hold[-1]), 5),
                                "switches": len(sw), "path": sw})
    cand = [g for g in fit["grid"] if g["X"] > 0]
    best = max(cand, key=lambda g: (g["extra_sol_vs_JitoSOL"], g["X"], g["W"]))
    y90 = {n: trailing(vals[n], i1, 90) for n in universe}
    elig = [n for n in universe if np.isfinite(y90[n])]
    picks = sorted(elig, key=lambda n: (-y90[n], universe.index(n)))[:3]
    f = HERE / "frozen.json"
    fz = json.loads(f.read_text()) if f.exists() else {}
    fz.update({
        "frozen_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "cost": cost, "cost_detail": why,
        "variant3": {"W": best["W"], "X": best["X"], "fit_extra_sol": best["extra_sol_vs_JitoSOL"],
                     "rule": "largest fit-period gain over JitoSOL among X > 0; ties to larger X, then longer W"},
        "variant5": {"picks": picks, "eligible_with_90_days": elig,
                     "rule": "top 3 of the big 4 by trailing 90-day yield on Dec 1 2024 00:00 UTC"},
        "score_period": "Dec 1 2024 00:00 UTC to Nov 30 2026 00:00 UTC (the last daily value)",
    })
    f.write_text(json.dumps(fz, indent=1))
    (HERE / "fit_results.json").write_text(json.dumps(fit, indent=1))
    print(f"fit: holding JitoSOL 10 -> {hold[-1]:.4f} SOL")
    for g in fit["grid"]:
        print(f"  W {g['W']:3d} X {g['X'] * 1e4:4.0f} bps: extra {g['extra_sol_vs_JitoSOL']:+.4f} SOL, "
              f"{g['switches']} switches")
    print(f"variant 3 frozen: W {best['W']}, X {best['X'] * 1e4:.0f} bps; variant 5 picks {picks} (eligible {elig})")
    print("costs (bps):", {k: {kk: round(vv * 1e4, 1) for kk, vv in v.items()} for k, v in cost.items()})


if __name__ == "__main__":
    main()
