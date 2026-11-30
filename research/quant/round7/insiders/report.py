"""results.json -> the Markdown tables in RESULTS.md (printed to stdout).

Usage: python -I report.py results.json
"""
import json
import sys

r = json.load(open(sys.argv[1]))
V = r["variants"]
NAMES = {"A": "A all purchases", "C": "C cluster (3+)", "E": "E CEO/CFO", "L": "L large ($100k+)",
         "O": "O opportunistic", "F1": "F1 small companies", "F2": "F2 after a drop", "F3": "F3 big stake (+20%)",
         "F4": "F4 first in a year"}
HS = ["1m", "3m", "6m", "12m"]


def pp(x, nd=2, sign=True):
    if x is None:
        return "-"
    return (f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}")


def pct(x, nd=1):
    return "-" if x is None else f"{100 * x:+.{nd}f}"


def pval(x):
    return "-" if x is None else f"{x:.4f}"


def mp(b):
    """a month over: mean in points, P"""
    if not b or b.get("mean") is None:
        return "-"
    return f"{100 * b['mean']:+.2f}, {pval(b.get('P'))}"


print("## Main table\n")
print("| Strategy | Hold | Fit: signals | Fit: a year over SPY | Fit: a month over SPY, P | "
      "Fit: over the null, P | Candidate? | Scored: signals | Scored: a year over SPY | Scored: a month over SPY, P | "
      "Scored: over the null, P |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for c in NAMES:
    for h in HS:
        f, s = V[c][h]["fit"], V[c][h]["holdout"]
        print(f"| {NAMES[c]} | {h} | {f['n_signals']} | {pct(f.get('port', {}).get('ann_excess'))} | "
              f"{mp(f.get('port'))} | {mp(f.get('vs_null'))} | {'yes' if f.get('passes_bar') else 'no'} | "
              f"{s['n_signals']} | {pct(s.get('port', {}).get('ann_excess'))} | {mp(s.get('port'))} | "
              f"{mp(s.get('vs_null'))} |")
print(f"\nCandidates: {r['candidates']}; scored-year verdict: {r['holdout_verdict']}; answer: {r['answer']}\n")

for period, title in (("full", "Full sample (filings 2004 - Nov 2026)"), ("holdout", "Scored years only (filings 2019 -"
                                                                                       " Nov 2026)")):
    print(f"## What a follower would have lived through: {title}\n")
    print("| Strategy | Hold | Months | Follower a year | SPY a year | Random similar stocks a year | "
          "Difference vs SPY | "
          "Months beat SPY | Worst stretch vs SPY | $2,000 became (SPY) | "
          "Small caps at 0.50% a side: a year over SPY |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in NAMES:
        for h in HS:
            x = V[c][h][period]
            p = x.get("port")
            if not p:
                continue
            w = p["worst"]
            print(f"| {NAMES[c]} | {h} | {p['months']} ({p['from']} to {p['to']}) | {pct(p['cagr_follower'])} | "
                  f"{pct(p['cagr_spy'])} | {pct(x.get('null_cagr'))} | {pct(p['ann_excess'])} | "
                  f"{100 * (p['share_months_beat'] or 0):.0f}% | "
                  f"-{100 * w['depth']:.0f}% ({w['peak']} to {w['trough']})"
                  f" | ${p['usd2000_follower']:,.0f} (${p['usd2000_spy']:,.0f}) | {pct(x['stress']['ann_excess'])} |")
    print()

print("## After publication (no bar): a month over SPY, P / over the null, P\n")
print("| Strategy | Hold | 2004-2011 | 2012-2018 | 2019-2026 |")
print("|---|---|---|---|---|")
for c in NAMES:
    for h in HS:
        cells = []
        for per in ("2004-2011", "2012-2018", "2019-2026"):
            x = V[c][h].get(per, {})
            cells.append(f"{mp(x.get('port'))} / {mp(x.get('vs_null'))} (n {x.get('n_signals', 0)})")
        print(f"| {NAMES[c]} | {h} | " + " | ".join(cells) + " |")
print()

print("## Per trade, full sample: net % over SPY a trade (90% interval), median, share above 0; over the null\n")
print("| Strategy | Hold | Trades done | Over SPY: mean (90%) | median | beat SPY | Random similar stocks over SPY | "
      "Over the null: mean (90%), P |")
print("|---|---|---|---|---|---|---|---|")
for c in NAMES:
    for h in HS:
        x = V[c][h]["full"]
        ev = x.get("events", {})
        en = x.get("events_vs_null", {})
        if not ev.get("n"):
            continue
        print(f"| {NAMES[c]} | {h} | {ev['n']} | {pct(ev['mean'])} ({pct(ev.get('lo'))} to {pct(ev.get('hi'))}) | "
              f"{pct(ev['median'])} | {100 * ev['share_pos']:.0f}% | {pct(x.get('events_null_mean'))} | "
              f"{pct(en.get('mean'))} ({pct(en.get('lo'))} to {pct(en.get('hi'))}), {pval(en.get('P'))} |")
print()

print("## Trade date vs filing (full sample): per trade, net % over SPY (90% interval)\n")
print("| Strategy | Hold | Trades | Insider-timed: per trade over SPY | Gone before the public could buy | "
      "Follower: per trade over SPY | Insider-timed portfolio: a month over SPY, P |")
print("|---|---|---|---|---|---|---|")
for c in NAMES:
    for h in HS:
        t = r["timing"][c][h]

        def ci(b):
            return f"{pct(b.get('mean'), 2)} ({pct(b.get('lo'), 2)} to {pct(b.get('hi'), 2)})" if b.get("n") else "-"
        print(f"| {NAMES[c]} | {h} | {t['n']} | {ci(t['insider_events'])} | {ci(t['gap_events'])} | "
              f"{ci(t['follower_events'])} | {mp(t['insider_port'])} |")
print()

print("## Practicality\n")
print("| Strategy | Signals (fit / scored) | Companies | New buys a month, fit / scored | Open positions on an average "
      "day (1m / 3m / 6m / 12m hold, full) | Each buy on $2,000 (12m hold) | Small-company share |")
print("|---|---|---|---|---|---|---|")
for c in NAMES:
    s = r["signals"][c]
    op = [V[c][h]["full"].get("port", {}).get("avg_open_positions") for h in HS]
    per = 2000 / op[3] if op[3] else None
    print(f"| {NAMES[c]} | {s['fit']} / {s['holdout']} | {s['companies']} | {s['per_month_fit']:.0f} / "
          f"{s['per_month_holdout']:.0f} | {' / '.join('-' if x is None else f'{x:.0f}' for x in op)} | "
          f"{'-' if per is None else f'${per:,.0f}'} | {100 * (s['small_share'] or 0):.0f}% |")
print()

print("## Year by year, all purchases (A): follower / SPY / null, % (calendar year of the full-sample portfolio)\n")
print("| Year | Signals | 1m hold | 3m | 12m | Per trade, 3m hold: mean (median) over SPY |")
print("|---|---|---|---|---|---|")
Y = r["yearly"]["A"]
for y in sorted(Y["1m"], key=int):
    cells = []
    for h in ("1m", "3m", "12m"):
        v = Y[h].get(y)
        cells.append("-" if not v else f"{100 * v['follower']:+.1f} / {100 * v['spy']:+.1f} / {100 * v['null']:+.1f}")
    v3 = Y["3m"].get(y, {})
    em, emed = v3.get("events_mean"), v3.get("events_median")
    tr = "-" if em is None else f"{100 * em:+.2f} ({100 * emed:+.2f})"
    print(f"| {y} | {Y['1m'][y]['signals']} | " + " | ".join(cells) + f" | {tr} |")
print()
print("## Data and delays\n")
print(json.dumps({k: r["data"][k] for k in r["data"] if k not in ("stitch_examples", "sectors")}, indent=1))
print(json.dumps(r["delay"], indent=1))
print(json.dumps(r["cmp_classes"], indent=1))
print(json.dumps(r["null_widening"], indent=1))
