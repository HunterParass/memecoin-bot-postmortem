"""Score the five frozen variants once on Dec 1 2024 - Nov 30 2026 (PLAN.md sections 5-7; frozen.json).

  python -I research/quant/round8/multiply/score.py --daily <scratch>/r8multiply/built/daily.csv
         --frozen research/quant/round8/multiply/frozen.json --out research/quant/round8/multiply/score_results.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402

START, END, YEAR1_END = "2024-12-01", "2026-11-30", "2025-12-01"
LEAD = 28


def summarise(name: str, s: sim.Series, r: sim.Result, lead: int, fz: dict) -> dict:
    plain = sim.START_SOL * s.J / s.J[lead]
    y1 = int(np.where(s.dates == YEAR1_END)[0][0])
    x = sim.weekly_excess(s, r, lead)
    bs = sim.bootstrap_p(x, draws=fz["bootstrap"]["draws"], seed=fz["bootstrap"]["seed"])
    extra = r.final - plain[-1]
    extra_y1 = r.equity[y1] - plain[y1]
    return {"variant": name, "final_sol": r.final, "plain_jitosol": float(plain[-1]), "extra_sol": extra,
            "extra_year1_mark_to_market": float(extra_y1), "extra_year2": float(extra - extra_y1),
            **bs, "max_ltv": r.max_ltv, "max_ltv_day": str(s.dates[r.max_ltv_day].date()),
            "liquidations": r.liquidations, "actions": r.actions,
            "levered_share_of_days": r.levered_days / (len(s.V) - lead),
            "passes_a_more_sol": bool(extra > 0), "passes_b_p": bool(bs["p_one_sided"] < fz["bar_p"])}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", required=True)
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    fz = json.loads(Path(a.frozen).read_text())
    costs = sim.Costs(**fz["costs"])
    daily = Path(a.daily)
    sJ = sim.load(daily, "JitoSOL", "main_SOL", "main_JitoSOL", START, END, lead=LEAD)
    sU = sim.load(daily, "jupSOL", "main_SOL", "main_jupSOL", START, END, lead=LEAD)
    assert str(sJ.dates[LEAD].date()) == START and str(sJ.dates[-1].date()) == END
    out = {"period": [START, END], "variants": []}
    v = [("1 JitoSOL always-on 2x", sJ, sim.run(sJ, 2.0, costs, lead=LEAD)),
         ("2 JitoSOL always-on 3x", sJ, sim.run(sJ, 3.0, costs, lead=LEAD))]
    sched = sim.rule_schedule(sJ, LEAD, fz["variant3_W_days"], fz["variant3_X_per_year"])
    r3 = sim.run(sJ, fz["leverage_v3"], costs, lead=LEAD, schedule=sched)
    v.append(("3 JitoSOL switch rule 3x", sJ, r3))
    v.append(("4 jupSOL always-on 3x", sU, sim.run(sU, 3.0, costs, lead=LEAD, start_lst_cost=True)))
    v.append(("5 JitoSOL always-on 5x", sJ, sim.run(sJ, 5.0, costs, lead=LEAD)))
    for name, s, r in v:
        row = summarise(name, s, r, LEAD, fz)
        if name.startswith("3"):
            rnd = [sim.run(sJ, fz["leverage_v3"], costs, lead=LEAD, schedule=rs).final
                   for rs in sim.random_schedules(sched, fz["random_timing_paths"], fz["random_seed"])]
            rnd = np.array(rnd)
            row["decisions"] = len(sched)
            row["levered_decisions"] = int(sum(sched.values()))
            row["spells"] = sim.spells(sched)
            row["schedule"] = {str(sJ.dates[t].date()): bool(f) for t, f in sorted(sched.items())}
            row["random_timing"] = {"paths": len(rnd), "share_at_least_as_good": float(np.mean(rnd >= r.final)),
                                    "median": float(np.median(rnd)), "p5": float(np.percentile(rnd, 5)),
                                    "p95": float(np.percentile(rnd, 95))}
            row["passes_c_random"] = bool(row["random_timing"]["share_at_least_as_good"] <= fz["bar_random_share"])
        row["passes"] = bool(row["passes_a_more_sol"] and row["passes_b_p"] and row.get("passes_c_random", True))
        out["variants"].append(row)
        extra = (f"P {row['p_one_sided']:.4f}, uncentred <=0 {row['uncentred_share_at_or_below_zero']:.3f}, "
                 f"max LTV {row['max_ltv']:.4f} ({row['max_ltv_day']}), liq {len(row['liquidations'])}")
        print(f"{name:26s} {row['final_sol']:.4f} SOL vs plain {row['plain_jitosol']:.4f}: {row['extra_sol']:+.4f} "
              f"(y1 {row['extra_year1_mark_to_market']:+.4f}, y2 {row['extra_year2']:+.4f}); {extra}; "
              f"passes {row['passes']}")
        if "random_timing" in row:
            print("   rule: levered", row["levered_decisions"], "of", row["decisions"], "Mondays; spells",
                  row["spells"], "; random timing:", json.dumps(row["random_timing"]))
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
