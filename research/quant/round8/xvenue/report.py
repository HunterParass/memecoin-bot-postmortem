"""Write TABLES.md from the result files (PLAN.md section 10).

    python -I report.py --fit results_fit.json --test results_test.json --live <snap>/capacity.json
        [--sens results_test_hs2.json results_test_hs1c.json] [--minute minute_check.json] --out TABLES.md
"""
import argparse
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SENS = {"results_test_quality.json": "quality rules, Polymarket midpoints without trade confirmation",
        "results_test_registered.json": "as first registered (no quality rules, no trade confirmation)",
        "results_test_hs2.json": "trade-confirmed, Polymarket half-spread doubled",
        "results_test_hs1c.json": "trade-confirmed, Polymarket half-spread plus 1 cent"}
NAMES = {"V1": "V1 base (gap >= 1 cent, beats T-bills by 5 points on paper)", "V2": "V2 wide gap (>= 3 cents)",
         "V3": "V3 short (<= 30 days to the scheduled end)", "V4": "V4 clean rules (no flag)",
         "V5": "V5 lasted an hour (also there the hour before)"}


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:.{d}f}%"


def variant_table(res, title):
    out = [f"### {title}", "", "| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked "
           "dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for v, s in res["variants"].items():
        if not s:
            out.append(f"| {NAMES[v]} | 0 | | | | | | | | | |")
            continue
        out.append(f"| {NAMES[v]} | {s['trades']} | {s['weeks']} | {pct(s['mean_net_return'], 2)} | "
                   f"{s['median_days']:.1f} | {pct(s['R'])} | {pct(s['T'])} | {pct(s['E'])} ({pct(s['E_lo90'])} to "
                   f"{pct(s['E_hi90'])}) | {s['P']:.4f} | {pct(s['E_capped'])} | {s['mismatched']} "
                   f"(${s['mismatch_cost']:+.2f} a $1 pair, summed) |")
    return out


def gap_table(res):
    out = ["| Group | Pair-hours | Net gap > 0 | >= 1 cent | >= 1 cent, trade-confirmed | >= 3 cents | >= 5 cents | "
           "Pairs | Pairs with any gap > 0 | >= 1 cent | >= 1 cent confirmed | >= 3 cents |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(res["hours"], key=lambda x: (x != "all", x)):
        h = res["hours"][k]
        g = res["gap_hours"][k]
        p = res["pairs_with_gap"][k]
        out.append(f"| {k} | {h} | {pct(g['>0'] / h)} | {pct(g['>=1c'] / h)} | "
                   f"{pct(g.get('>=1c confirmed', 0) / h, 2)} | {pct(g['>=3c'] / h)} | "
                   f"{pct(g['>=5c'] / h)} | {p['n']} | {pct(p['>0'] / p['n'])} | {pct(p['>=1c'] / p['n'])} | "
                   f"{pct(p.get('>=1c confirmed', 0) / p['n'])} | {pct(p['>=3c'] / p['n'])} |")
    return out


def diff_table(res):
    out = ["| Group | Pairs resolved | Resolved apart | Share |", "|---|---|---|---|"]
    for k, (n, d) in sorted(res["resolves_differently"].items()):
        out.append(f"| {k} | {n} | {d} | {pct(d / n) if n else '-'} |")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", required=True)
    ap.add_argument("--test")
    ap.add_argument("--live")
    ap.add_argument("--sens", nargs="*")
    ap.add_argument("--minute")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pairs = list(csv.DictReader(open(os.path.join(HERE, "pairs.csv"))))
    L = ["# Cross-venue arbitrage: tables", "", "Made by `report.py` from the result files. Percentages of pair-hours "
         "and pairs; returns per $1-payout pair.", ""]
    from collections import Counter
    c = Counter((p["category"], p["flags"] or "none") for p in pairs)
    L += ["## Matched pairs in the price sample", "", "| Category | Flag | Pairs |", "|---|---|---|"]
    L += [f"| {k[0]} | {k[1]} | {v} |" for k, v in sorted(c.items())]
    L += [""]
    for name, path in (("fit", a.fit), ("test", a.test)):
        if not path:
            continue
        r = json.load(open(path))
        L += [f"## {name.capitalize()} period ({r['pairs_in_period']} pairs)", "",
              "### How often a net gap appears", ""]
        L += gap_table(r) + [""]
        if r.get("gap_size_cents"):
            g = r["gap_size_cents"]
            e = r["episodes"]
            L += [f"Positive net gaps: {g['n']} pair-hours; median {g['median']:.2f} cents, 90th percentile "
                  f"{g['p90']:.2f} cents. Episodes (runs of hours with a gap of 1 cent or more, same direction): "
                  f"{e['n']}; median {e['hours_median']} hours; {pct(e['share_1h'])} seen at one hour only; "
                  f"{pct(e['share_ge6h'])} lasted 6 hours or more; median biggest gap in an episode "
                  f"{e['max_gap_median_cents']:.2f} cents.", ""]
        L += ["### Resolved differently (all pairs of the period with both results)", ""] + diff_table(r) + [""]
        L += variant_table(r, "The five variants") + [""]
        if r.get("variants_by_category"):
            L += ["### V1 by category", "", "| Category | Trades | Mean net a pair | R | T | E | P |",
                  "|---|---|---|---|---|---|---|"]
            for cat, s in r["variants_by_category"]["V1"].items():
                if s:
                    L.append(f"| {cat} | {s['trades']} | {pct(s['mean_net_return'], 2)} | {pct(s['R'])} | "
                             f"{pct(s['T'])} | {pct(s['E'])} | {s['P']:.3f} |")
            L += [""]
        n1 = r["null1"]
        gc = n1["gap_counts"]
        L += ["### Null 1: the same Polymarket markets against other pairs' Kalshi markets", "",
              f"Pair-hours {gc['hours']}: net gap > 0 in {pct(gc['>0'] / max(gc['hours'], 1))}, >= 1 cent in "
              f"{pct(gc['>=1c'] / max(gc['hours'], 1))}, >= 3 cents in {pct(gc['>=3c'] / max(gc['hours'], 1))}.", ""]
        L += variant_table(n1, "Null 1 run through the same variants") + [""]
        L += ["### A $700 and a $2,000 account", "", "| Variant | Start | End | Profit | Pairs taken |",
              "|---|---|---|---|---|"]
        for v, d in r["account"].items():
            for s, x in d.items():
                L.append(f"| {v} | ${x['start']} | ${x['end']:.2f} | ${x['profit']:+.2f} | {x['trades_taken']} |")
        L += [""]
    for path in a.sens or []:
        r = json.load(open(path))
        L += variant_table(r, f"Test period, shown beside the verdict: {SENS.get(os.path.basename(path), path)}") + [""]
    if a.minute and os.path.exists(a.minute):
        m = json.load(open(a.minute))
        L += ["## Minute check", "", f"Episodes checked {m['episodes_checked']}, with 1-minute data on both venues "
              f"{m['with_minute_data']}; the gap was also there at the same minute in {m['gap_also_at_minute']}; "
              f"median minutes it lasted from the hour: {m['lasted_minutes_median']}.", ""]
    if a.live:
        lv = json.load(open(a.live))
        f = lv["first"]
        L += ["## Live snapshot (real books on both venues, Nov 30, 2026 ~20:25 UTC)", "",
              f"Pairs read {f['pairs_read']}, both books present {f['pairs_with_both_books']}. Net gap after fees at "
              f"the best asks: > 0 in {pct(f['share_gap_gt0'])}, >= 1 cent in {pct(f['share_gap_ge1c'])}, >= 3 cents "
              f"in {pct(f['share_gap_ge3c'])}; median {f['gap_median_cents']:.2f} cents. Pairs with a gap: "
              f"{f['gap_pairs']}; their capacity (walking both books while the next pair still costs under $1): median "
              f"{f['cap_pairs_median']:.0f} pairs costing ${f['cap_cost_median']:.0f} "
              f"for ${f['cap_profit_median']:.2f}; "
              f"all of them together ${f['cap_profit_sum']:.2f}. Median top-of-book depth (smaller side), all pairs: "
              f"{f['depth_top_median_all']:.0f}. Real half-spreads: Polymarket {f['p_half_spread_median']:.4f}, Kalshi "
              f"{f['k_half_spread_median']:.4f}.", ""]
        if "reread" in lv:
            L += [f"Re-read about an hour later: {lv['reread']['pairs']} gap pairs, {lv['reread']['still_gap']} "
                  "still showed a net gap.", ""]
    open(a.out, "w").write("\n".join(L) + "\n")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
