"""Print the tables of RESULTS.md from the result files (fit_results.json, score_results.json, live_results.json,
events_detail.json), so every number there can be traced.

  python -I research/quant/round8/lst/report.py
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("JitoSOL", "mSOL", "jupSOL", "bSOL", "dSOL", "hSOL", "vSOL", "bnSOL", "JSOL", "pSOL", "bbSOL", "dfdvSOL")


def describe_table(r: dict, label: str) -> None:
    print(f"\n### How often, how deep, how long ({label}, hourly readings that pass the filter)\n")
    print("| LST | hours | cost line (bps) | share of hours above it, 2 readings in a row | at 1%+ | at 2%+ | median "
          "(bps) | 95th pct | max | longest run above (h) | unfiltered share above |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for n in NAMES:
        d = r["describe"].get(n)
        u = r["describe_unfiltered"].get(n)
        if not d:
            continue
        print(f"| {n} | {d['hours']:,} | {d['cost_line_bps']:.0f} | {d['share_above_line_2_readings']:.1%} | "
              f"{d['share_ge_1pct']:.2%} | {d['share_ge_2pct']:.2%} | {d['median_bps']:+.1f} | {d['p95_bps']:+.0f} | "
              f"{d['max_bps']:+.0f} | {d['longest_run_h']} | {u['share_above_line_2_readings']:.1%} |")


def main() -> None:
    fit = json.loads((HERE / "fit_results.json").read_text())
    sc = json.loads((HERE / "score_results.json").read_text())
    describe_table(fit, "fit period, Jan 2024 - Nov 2025")
    describe_table(sc, "score year, Dec 2025 - Nov 2026")
    print("\n### Fit grid (Jan 2024 - Nov 2025)\n")
    print("| variant | threshold | trades | weeks with trades | total, % of the money |")
    print("|---|---|---|---|---|")
    for v, rows in fit["grid"].items():
        for row in rows:
            print(f"| {v} | {row['thr'] * 100:.2f}% | {row['trades']} | {row['weeks_with_trades']} | "
                  f"{row['total_jitosol_units'] * 100:+.2f}% |")
    print("\n### Score year (Dec 1 2025 - Nov 29 2026), frozen thresholds\n")
    print("| variant | threshold | trades | weeks | mean a trade (bps) | losing trades | extra over JitoSOL | "
          "extra SOL on 10 SOL | P | random-time runs as good | at 25 bps a leg (after the verdict) | passes |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v, s in sc["variants"].items():
        mt = f"{s['mean_trade_bps']:+.1f}" if s["mean_trade_bps"] is not None else "-"
        rn = s["random_null_share_ge_actual"]
        print(f"| {v} | {s['thr'] * 100:.2f}% | {s['trades']} | {s['weeks_with_trades']} | {mt} | "
              f"{s['losing_trades']} | {s['total_jitosol_units'] * 100:+.2f}% | {s['extra_sol_on_10']:+.3f} | "
              f"{s['P']:.3f} | {rn:.1%} | {sc['after_verdict_25bps_a_leg'][v] * 100:+.2f}% | "
              f"{'yes' if s['passes'] else 'no'} |")
    print("\npassive vs JitoSOL (bps):", {k: round(x, 1) for k, x in sc["passive_vs_jitosol_bps"].items()},
          "plain SOL vs JitoSOL:", round(sc["plain_sol_vs_jitosol_bps"], 1), "JitoSOL growth:",
          round(sc["jitosol_growth_bps"], 1), "prices:", sc["prices_usdt"])
    print("\n### Depeg candidates (daily median >= 2%)\n")
    print("| period | LST | days | peak daily median (bps) | peak hour | hours at 2%+ | next day's median | "
          "buyer vs SOL | buyer vs JitoSOL |")
    print("|---|---|---|---|---|---|---|---|---|")
    for lab, r in (("fit, filtered", fit["events"]), ("fit, unfiltered", fit["events_unfiltered"]),
                   ("score, filtered", sc["events"]), ("score, unfiltered", sc["events_unfiltered"])):
        for e in r:
            print(f"| {lab} | {e['lst']} | {e['first_day']} - {e['last_day']} | {e['peak_daily_median_bps']:+.0f} | "
                  f"{e['peak_hourly_bps']:+.0f} | {e['hours_ge_2pct']} | {e['next_day_median_bps']} | "
                  f"{e['buyer_vs_sol_bps']} | {e['buyer_vs_jitosol_bps']} |")
    lr = HERE / "live_results.json"
    if lr.exists():
        live = json.loads(lr.read_text())
        print(f"\n### Live sample: {live['sweeps']} sweeps, {live['from_utc']} to {live['to_utc']} UTC (bps, median "
              "[best sweep])\n")
        print("| LST | unstake fee | discount buying 10 SOL | at 20 SOL | buy + delayed unstake, from SOL | from "
              "JitoSOL | buy + instant unstake | buy + sell back (best route) | sweeps with a gain (delayed / instant) "
              "| DefiLlama's error |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for n, row in live["per_lst"].items():
            def f(k, best="max"):
                z = row.get(k)
                return f"{z['median']:+.1f} [{z[best]:+.1f}]" if z else "-"

            def pos(k):
                z = row.get(k)
                return f"{z['share_positive']:.0%}" if z else "-"
            fee = f"{row['fee_bps']:.0f}" if row["fee_bps"] is not None else "-"
            le = row.get("llama_err")
            le_s = f"{le['median']:+.0f} [{le['min']:+.0f}, {le['max']:+.0f}]" if le else "-"
            print(f"| {n} | {fee} | {f('disc10')} | {f('disc20')} | {f('delayed_gain_sol')} | "
                  f"{f('delayed_gain_jito')} | {f('rt_instant')} | {f('rt_best')} | "
                  f"{pos('delayed_gain_sol')} / {pos('rt_instant')} | {le_s} |")
        if "history_value_vs_live_value" in live:
            print("\nhistory value vs live value (bps):",
                  {k: round(x["gap_bps"], 1) for k, x in live["history_value_vs_live_value"].items()})


if __name__ == "__main__":
    main()
