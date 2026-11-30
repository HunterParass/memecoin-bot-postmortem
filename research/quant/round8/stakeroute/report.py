"""Print the results tables (markdown) from score_lst.json, score_native.json, check_native.json, frozen.json and the
built native data, for RESULTS.md.

  python -I research/quant/round8/stakeroute/report.py > research/quant/round8/stakeroute/tables.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
Y = ("Jan-Nov 2024", "Dec 2024-Nov 2025", "Dec 2025-Nov 2026")


def fmt(x, nd=2, sign=False):
    return "-" if x is None else (f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}")


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    sl =json.loads((HERE / "score_lst.json").read_text())
    sn = json.loads((HERE / "score_native.json").read_text())
    fz = json.loads((HERE / "frozen.json").read_text())
    names = json.loads((HERE / "validator_names.json").read_text()) if (HERE / "validator_names.json").exists() else {}

    print("### LSTs: yield in SOL per SOL, after the pool's fee (% a year; extra SOL on 10 SOL in brackets)\n")
    print("| LST | Jan-Nov 2024 | Dec 2024 - Nov 2025 | Dec 2025 - Nov 2026 | 2 years, a year | 10 SOL became |")
    print("|---|---|---|---|---|---|")
    rows = sorted(sl["hold_each_lst"].items(), key=lambda kv: -(kv[1].get("Dec 2025-Nov 2026", {}).get("pct_a_year")
                                                               or 0))
    for n, r in rows:
        cells = []
        for y in Y:
            d = r.get(y)
            cells.append("-" if not d else f"{d['pct_a_year']:.2f}% (+{d['sol_on_10']:.2f})")
        two = r.get("score period, 2 years")
        cells.append("-" if not two else f"{two['pct_a_year']:.2f}%")
        cells.append("-" if not two else f"{10 + two['sol_on_10']:.2f} SOL")
        print(f"| {n} | " + " | ".join(cells) + " |")

    print("\n### Native staking with one of the 50 largest validators (staker's yield, % for the year)\n")
    print("| Year | best | median (public) | worst (public) | median (all 50) | stake-weighted 50 | JitoSOL |")
    print("|---|---|---|---|---|---|---|")
    for y, d in sn["per_year"].items():
        print(f"| {y} | {d['best_pct']:.2f} | {d['public_median_pct']:.2f} | {d['public_worst_pct']:.2f} | "
              f"{d['median_pct']:.2f} | {d['stake_weighted_pct']:.2f} | {d['JitoSOL_pct']:.2f} |")
    held = sn["hold_each_validator_end_sol"]
    hp = sn["hold_public_end_sol"]
    print(f"\nPublic = commission below 100% on Dec 1 2024 ({hp['n']} of 50; the other 21 are private and pay "
          f"outsiders nothing). Held for the 2 years from Dec 1 2024 (one activation epoch lost), 10 SOL became: "
          f"best {hp['best']:.3f}, median {hp['median']:.3f}, worst {hp['worst']:.3f} SOL; holding JitoSOL "
          f"{sn['hold_JitoSOL_end_sol']:.3f}. Public validators that beat JitoSOL: {hp['beat_JitoSOL']} of {hp['n']}.")
    pub = set(sn["public_at_e0"])
    top = sorted(((v, x) for v, x in held.items() if v in pub), key=lambda kv: -kv[1])
    print("\nPublic validators, best 5 and worst 5 (2 years, 10 SOL became):\n")
    for v, x in top[:5] + [("...", None)] + top[-5:]:
        print(f"- {names.get(v, v[:8]) if v != '...' else '...'}{'' if x is None else f': {x:.3f} SOL'}")

    print("\n### The five frozen tests (score period Dec 1 2024 - Nov 30 2026, 10 SOL)\n")
    print("| Variant | switches | 10 SOL became | vs holding JitoSOL | P (bootstrap) | random paths as good | "
          "passes? |")
    print("|---|---|---|---|---|---|---|")
    for k, v in sl["variants"].items():
        print(f"| {k} | {v.get('switches', 0)} | {v['end_sol']:.3f} | {v['extra_sol_vs_JitoSOL']:+.3f} SOL | "
              f"{v['bootstrap_p']:.4f} | {fmt(v.get('random_share_at_least_as_good'), 3)} | "
              f"{'yes' if v['passes'] else 'no'} |")
    v = sn["variant4"]
    print(f"| 4 native, top-yield validator of the 50 | {v['switches']} | {v['end_sol']:.3f} | "
          f"{v['extra_sol_vs_JitoSOL']:+.3f} SOL | {v['bootstrap_p']:.4f} | {v['random_share_at_least_as_good']:.3f} | "
          f"{'yes' if v['passes'] else 'no'} |")
    print(f"\nHolding JitoSOL: 10 SOL became {sl['hold_JitoSOL_end_sol']:.3f} SOL. Costs used: "
          f"{json.dumps({h: {t: round(c * 1e4) for t, c in r.items()} for h, r in fz['cost'].items()})} (bps).")


if __name__ == "__main__":
    main()
