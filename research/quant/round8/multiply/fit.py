"""Fit period (Jan 1 - Nov 30 2024; PLAN.md section 5 and amendment 3): choose the switch rule's W and X, and freeze
them with the costs and settings in frozen.json. Also prints every variant's fit-period result (descriptive).
Reads nothing after Nov 30 2024.

  python -I research/quant/round8/multiply/fit.py --daily <scratch>/r8multiply/built/daily.csv
         --out research/quant/round8/multiply/fit_results.json --frozen research/quant/round8/multiply/frozen.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402

FIT_START, FIT_END = "2024-01-01", "2024-11-30"
GRID_W, GRID_X = (7, 28), (0.0, 0.01, 0.02, 0.04)
LEAD = 28


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frozen", required=True)
    a = ap.parse_args()
    costs = sim.Costs()
    s = sim.load(Path(a.daily), "JitoSOL", "main_SOL", "main_JitoSOL", FIT_START, FIT_END, lead=LEAD)
    assert str(s.dates[-1].date()) == FIT_END and str(s.dates[LEAD].date()) == FIT_START
    plain = sim.START_SOL * s.J[-1] / s.J[LEAD]
    out = {"period": [FIT_START, FIT_END], "plain_JitoSOL": plain, "grid": [], "always_on": {}}
    for W in GRID_W:
        for X in GRID_X:
            sched = sim.rule_schedule(s, LEAD, W, X)
            r = sim.run(s, 3.0, costs, lead=LEAD, schedule=sched)
            row = {"W": W, "X": X, "final": r.final, "gain_vs_plain": r.final - plain, "actions": r.actions,
                   "levered_share_of_decisions": float(np.mean(list(sched.values()))), "spells": len(sim.spells(sched)),
                   "liquidations": r.liquidations, "max_ltv": r.max_ltv}
            out["grid"].append(row)
            print(f"W {W:2d} X {X * 100:3.0f} pts: final {r.final:.4f} SOL, vs plain {r.final - plain:+.4f}, "
                  f"levered {row['levered_share_of_decisions']:.0%} of Mondays, {row['spells']} spells, "
                  f"{r.actions} actions, liquidations {len(r.liquidations)}")
    best = max(out["grid"], key=lambda g: (round(g["gain_vs_plain"], 10), g["X"], g["W"]))
    for L in (2.0, 3.0, 5.0):
        r = sim.run(s, L, costs, lead=LEAD)
        out["always_on"][f"JitoSOL_{L:g}x"] = {"final": r.final, "gain_vs_plain": r.final - plain,
                                               "max_ltv": r.max_ltv, "liquidations": r.liquidations}
        print(f"always-on JitoSOL {L:g}x: final {r.final:.4f}, vs plain {r.final - plain:+.4f}, max LTV "
              f"{r.max_ltv:.4f}, liquidations {len(r.liquidations)}")
    # jupSOL's value starts May 28 2024: its fit-period run starts Monday Jun 3 2024 (descriptive)
    sj = sim.load(Path(a.daily), "jupSOL", "main_SOL", "main_jupSOL", "2024-06-03", FIT_END)
    rj = sim.run(sj, 3.0, costs, start_lst_cost=True)
    pj = sim.START_SOL * sj.J[-1] / sj.J[0]
    out["always_on"]["jupSOL_3x_from_2024-06-03"] = {"final": rj.final, "plain_JitoSOL_same_days": pj,
                                                     "gain_vs_plain": rj.final - pj, "max_ltv": rj.max_ltv,
                                                     "liquidations": rj.liquidations}
    print(f"always-on jupSOL 3x (Jun 3 - Nov 30 2024): {rj.final:.4f} vs plain JitoSOL {pj:.4f}")
    out["chosen"] = {"W": best["W"], "X": best["X"]}
    Path(a.out).write_text(json.dumps(out, indent=1))
    frozen = {"variant3_W_days": best["W"], "variant3_X_per_year": best["X"], "leverage_v3": 3.0,
              "costs": asdict(costs), "liquidation_ltv": sim.LT, "liquidation_bonus": sim.LIQ_BONUS,
              "score_period": ["2024-12-01", "2026-11-30"], "market": "Kamino main market, SOL reserve d4A2pr...",
              "debt_index": "lenders-based (amendment 2)", "bootstrap": {"draws": 10000, "mean_block_weeks": 4,
                                                                         "seed": 12345},
              "random_timing_paths": 2000, "random_seed": 12345, "bar_p": 0.01, "bar_random_share": 0.05}
    Path(a.frozen).write_text(json.dumps(frozen, indent=1))
    print("chosen:", out["chosen"], f"(fit gain {best['gain_vs_plain']:+.4f} SOL)")


if __name__ == "__main__":
    main()
