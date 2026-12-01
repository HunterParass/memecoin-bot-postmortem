"""Print the result tables (markdown) from results.json / results_fit.json, for RESULTS.md.

Usage: python -I report.py results.json
"""
import json
import sys


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def main():
    r = json.load(open(sys.argv[1], encoding="utf-8"))
    periods = ["fit"] if r["stage"] == "fit" else ["fit", "holdout"]
    print("### The five rules\n")
    print("| Rule | Period | Trades | Mean net | Median | Wins | Worst | P (boot) | Random days (same coins) | "
          "P_null | Lift | Funding | Costs | Liquidated | Forced closes | $ per announcement ($2,000) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v, d in r["variants"].items():
        for per in periods:
            s = d[per]
            if not s.get("n"):
                print(f"| {v} | {per} | 0 | | | | | | | | | | | | | |")
                continue
            print(f"| {v} | {per} | {s['n']} | {pct(s['mean'])} | {pct(s['median'])} | {100 * s['win']:.0f}% | "
                  f"{pct(s['worst'], 0)} | {s.get('p_boot', 1):.3f} | {pct(s.get('null_mean'))} | "
                  f"{s.get('p_null', float('nan')):.3f} | {pct(s.get('lift_mean'))} | {pct(s.get('fund_mean'), 2)} | "
                  f"{pct(s.get('cost_mean'), 2)} | {s.get('liquidated', '-')} | {s.get('forced', '-')} | "
                  f"{s.get('usd_per_announcement', 0):+.0f} |")
    print("\n### Depth check: only trades whose venue traded at least $200,000 a day in the week before\n")
    print("| Rule | Period | Trades | Mean net | Median | Wins | P (boot) |")
    print("|---|---|---|---|---|---|---|")
    for v, d in r["variants"].items():
        for per in periods:
            s = d[per].get("deep", {})
            if s.get("n"):
                print(f"| {v} | {per} | {s['n']} | {pct(s['mean'])} | {pct(s['median'])} | {100 * s['win']:.0f}% | "
                      f"{s.get('p_boot', 1):.3f} |")
            else:
                print(f"| {v} | {per} | 0 | | | | |")
    print("\n### Stress (slippage doubled again) and gross\n")
    for v, d in r["variants"].items():
        for per in periods:
            s = d[per]
            if s.get("n") and "stress_mean" in s:
                print(f"- {v} {per}: gross {pct(s.get('gross_mean'))}, net {pct(s['mean'])}, "
                      f"stress {pct(s['stress_mean'])}, worst rise against a short {pct(s.get('mae_worst'), 0)}")
    if r["stage"] == "all":
        print("\n### Verdicts\n")
        for v, d in r["variants"].items():
            print(f"- {v} ({d['desc']}): **{d['verdict']}** ({'; '.join(d['why']) or 'every condition met'})")
    print("\n### By year (mean net, trades)\n")
    for v, d in r["variants"].items():
        cells = []
        for per in periods:
            for y, s in d[per].get("by_year", {}).items():
                cells.append(f"{y}: {pct(s['mean'])} ({s['n']})")
        print(f"- {v}: " + ", ".join(cells))
    print("\n### Worst trades (net, coin, date, worst rise against a short)\n")
    for v, d in r["variants"].items():
        for per in periods:
            if d[per].get("worst5"):
                print(f"- {v} {per}: " + "; ".join(f"{pct(n, 0)} {c} {t} ({pct(m, 0)})" for n, c, t, m in
                                                  d[per]["worst5"]))
    print("\n### Counts\n")
    for k, c in sorted(r["counts"].items()):
        print(f"- {k}: " + ", ".join(f"{a}={b}" for a, b in sorted(c.items())))
    print("\n### Paths (mean / median from p0, spot), with the random-day null mean\n")
    labs = ["-7d", "-1d", "-1h", "+1m", "+5m", "+15m", "+60m", "next_close", "delist-1h", "+7d", "+14d", "+30d"]
    for grp in ("period", "year"):
        print(f"\nBy {grp}:\n")
        print("| Type, " + grp + " | n | " + " | ".join(labs) + " |")
        print("|---|---|" + "---|" * len(labs))
        for k, d in r["paths"][grp].items():
            n = d.get("+60m", d.get("+7d", {"n": 0}))["n"]
            cells = []
            for lab in labs:
                if lab in d:
                    nl = d.get("null" + lab)
                    cells.append(f"{pct(d[lab]['mean'])} / {pct(d[lab]['median'])}" +
                                 (f" (null {pct(nl['mean'])})" if nl else ""))
                else:
                    cells.append("")
            print(f"| {k} | {n} | " + " | ".join(cells) + " |")
    print("\n### The race (share of the move to the last hour before delisting already done)\n")
    for per, s in r.get("race", {}).items():
        print(f"- {per}: n={s['n']}, move to the delisting {pct(s['move_to_delist'])}; " +
              ", ".join(f"{k} {100 * s[k]:.0f}%" for k in ("+1m", "+5m", "+15m", "+60m", "next_close")))
    print("\n### Reported-only grid (shorts; mean net, trades, liquidations)\n")
    print("| Event, delay, exit | " + " | ".join(periods) + " |")
    print("|---|" + "---|" * len(periods))
    for k, d in sorted(r["grid"].items()):
        cells = []
        for per in periods:
            s = d.get(per, {})
            cells.append(f"{pct(s.get('mean'))} (n {s.get('n', 0)}, gross {pct(s.get('gross_mean'))}, "
                         f"liq {s.get('liq', 0)})" if s.get("n") else "-")
        print(f"| {k} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
