"""Tables for RESULTS.md from results.json and train_results.json. Writes TABLES.md.

Usage: python -I report.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text())
T = json.loads((HERE / "train_results.json").read_text())
NAMES = {"YC3M": "Yield curve 10y-3m", "YC2Y": "Yield curve 10y-2y", "SAHM": "Sahm rule", "GT": "Growth-trend",
         "ANY2": "Any two of three", "TREND": "Trend alone (10-month average)"}


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def setting(s):
    if not s:
        return "-"
    if "parts" in s:
        return "2 of: " + ", ".join(s["parts"])
    return ", ".join(f"{k}={v}" for k, v in s.items())


def p(x):
    return f"{x:.4f}" if x >= 0.0001 else "<0.0001"


lines = ["# Recession-signal timing: tables", "",
         f"Scored decision months {R['data']['score'][0]} - {R['data']['score'][1]} (from the close of Jan 3, 2000 to "
         f"the close of {R['data']['last_day']}). Market: Ken French's US market (daily Mkt-RF + RF) to "
         f"{R['data']['french_last_day']}, then SPY's total return. Cash: French RF, then the Treasury 13-week bill. "
         "Costs 0.05% a switch. Bar: P < 0.005 (5 rules x 2 routes).", ""]

h = R["hold"]
lines += ["## 1. The five frozen rules, scored once (2000 - Nov 2026)", "",
          "| Rule | Setting | Yearly growth | $2,000 became | Sharpe | Worst fall (daily) | Worst year | Months in T-bills | "
          "Switches a year | Years beating holding | Verdict |",
          "|---|---|---|---|---|---|---|---|---|---|---|",
          f"| Hold the market | - | {pct(h['cagr'])} | ${h['end_2000']:,.0f} | {h['sharpe']:.2f} | {pct(h['maxdd_daily'], 0)} "
          f"(-${-2000 * h['maxdd_daily']:,.0f}) | {h['worst_year'][0]} {pct(h['worst_year'][1], 0)} | 0 | 0 | - | - |"]
for n, e in R["rules"].items():
    s = e["scored"]
    lines.append(
        f"| {NAMES[n]} | {setting(e['setting'])} | {pct(s['cagr'])} | ${s['end_2000']:,.0f} | {s['sharpe']:.2f} | "
        f"{pct(s['maxdd_daily'], 0)} (-${-2000 * s['maxdd_daily']:,.0f}) | {s['worst_year'][0]} {pct(s['worst_year'][1], 0)} | "
        f"{s['months_out']} of {s['months']} ({100 * s['share_out']:.0f}%) | {s['switches_per_year']:.1f} | "
        f"{s['years_beating_hold'][0]} of {s['years_beating_hold'][1]} | {e.get('verdict', 'shown, not tested')} |")
lines += ["", "Worst fall in $ is on $2,000 invested at the peak before the fall.", "",
          "## 2. The tests (P values; the bar is P < 0.005 on both, and for route A the rule keeps >= 85% of the growth)",
          "",
          "| Rule | Sharpe gap | P_boot | Share of resamples not better | P_rand (random timing, same time out) | Random median Sharpe | "
          "Growth gap (log, a year) | P_boot | P_rand | Keeps share of growth | P_boot Sharpe, 6-month blocks |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
for n, e in R["rules"].items():
    if "p" not in e:
        continue
    a, b = e["p"]["sharpe"], e["p"]["mlog"]
    lines.append(f"| {NAMES[n]} | {a['diff']:+.3f} | {p(a['p_boot'])} | {a['share_boot_not_better']:.2f} | {p(a['p_rand'])} | "
                 f"{a['random_median']:.2f} | {pct(12 * b['diff'], 2)} | {p(b['p_boot'])} | {p(b['p_rand'])} | "
                 f"{100 * e['keeps_share_of_growth']:.0f}% | {p(e['p_block6']['sharpe']['p_boot'])} |")

lines += ["", "## 3. Same time out, no timing: a fixed mix (rebalanced monthly, no costs)", "",
          "| Rule | Its share in stocks | Rule: growth, Sharpe, worst month-end fall | Fixed mix: growth, Sharpe, worst month-end fall |",
          "|---|---|---|---|"]
for n, e in R["rules"].items():
    s, m = e["scored"], e["fixed_mix"]
    lines.append(f"| {NAMES[n]} | {100 * m['weight_in']:.0f}% | {pct(s['cagr'])}, {s['sharpe']:.2f}, {pct(s['maxdd'], 0)} | "
                 f"{pct(m['cagr'])}, {m['sharpe']:.2f}, {pct(m['maxdd'], 0)} |")

lines += ["", "## 4. Before and during the long inversion", "",
          "| Rule | 2000-2021: rule growth (Sharpe) | holding | 2022 - Nov 2026: rule growth (Sharpe) | holding | Months in T-bills 2022-2026 |",
          "|---|---|---|---|---|---|"]
for n, e in R["rules"].items():
    a, b = e["sub"]["2000-2021"], e["sub"]["2022-2026"]
    lines.append(f"| {NAMES[n]} | {pct(a['rule']['cagr'])} ({a['rule']['sharpe']:.2f}) | {pct(a['hold']['cagr'])} "
                 f"({a['hold']['sharpe']:.2f}) | {pct(b['rule']['cagr'])} ({b['rule']['sharpe']:.2f}) | "
                 f"{pct(b['hold']['cagr'])} ({b['hold']['sharpe']:.2f}) | {b['rule']['months_out']} of {b['rule']['months']} |")
lines += ["", "$2,000 put in on Jan 3, 2022 (end of Nov 2026):", ""]
for n, v in R["inversion_2022"].items():
    lines.append(f"- {NAMES[n]}: ${v['rule_2000_end']:,.0f} against ${v['hold_2000_end']:,.0f} holding; "
                 f"{v['months_out_2022_on']} months in T-bills ({', '.join(v['out_months'][:1])} - "
                 f"{', '.join(v['out_months'][-1:])})")

lines += ["", "## 5. Sensitivities (shown, not tested)", "",
          "| Rule | Same-close switch: rule (hold) growth | Revised unemployment data: growth, Sharpe (months that differ) | "
          "SPY instead of French: rule growth, Sharpe | SPY holding | Direction holds on SPY? |",
          "|---|---|---|---|---|---|"]
for n, e in R["rules"].items():
    sc, sp = e["sens"]["same_close"], e["sens"]["spy"]
    rv = e["sens"].get("revised_data")
    rvs = f"{pct(rv['rule']['cagr'])}, {rv['rule']['sharpe']:.2f} ({rv['months_differ_from_realtime']})" if rv else "-"
    conf = ("Sharpe up: " + ("yes" if sp.get("confirmed_route_a_point") else "no") + "; more money: " +
            ("yes" if sp.get("confirmed_route_b_point") else "no")) if "confirmed_route_a_point" in sp else "-"
    lines.append(f"| {NAMES[n]} | {pct(sc['rule']['cagr'])} ({pct(sc['hold']['cagr'])}) | {rvs} | "
                 f"{pct(sp['rule']['cagr'])}, {sp['rule']['sharpe']:.2f} | {pct(sp['hold']['cagr'])}, {sp['hold']['sharpe']:.2f} | {conf} |")

lines += ["", "## 6. Fit period (1949/1953/1976 - 1999): every setting tried", "",
          "| Rule | From | Setting | Growth | Sharpe | Worst month-end fall | Time in T-bills | Switches | Holding: growth, Sharpe |",
          "|---|---|---|---|---|---|---|---|---|"]
for fam, v in T["families"].items():
    if "grid" in v:
        for r in v["grid"]:
            mark = " **(frozen)**" if r["setting"] == v["frozen"] else ""
            lines.append(f"| {fam} | {v['first']} | {setting(r['setting'])}{mark} | {pct(r['cagr'])} | {r['sharpe']:.3f} | "
                         f"{pct(r['maxdd'], 0)} | {100 * r['share_out']:.0f}% | {r['switches']} | "
                         f"{pct(v['hold']['cagr'])}, {v['hold']['sharpe']:.3f} |")
    else:
        lines.append(f"| {fam} | {v['first']} | {setting(v.get('setting'))} (shown) | {pct(v['cagr'])} | {v['sharpe']:.3f} | "
                     f"{pct(v['maxdd'], 0)} | {100 * v['share_out']:.0f}% | {v['switches']} | "
                     f"{pct(v['hold']['cagr'])}, {v['hold']['sharpe']:.3f} |")

tr = R["track_record"]
sigs = list(tr)


def cell(hit, trough=False):
    if hit is None:
        return "n/a"
    if hit["first_on"] is None:
        c = "missed"
    elif hit["first_switch_on"] is None:
        c = "on since earlier"
    else:
        c = str(hit["switch_lead_months"]) + (" (on since earlier)" if hit["already_on_at_window_start"] else "")
    return c + (", out at trough" if trough and hit.get("on_at_trough_month") else "")


lines += ["", "## 7. Track record at each recession since 1950", "",
          "Months from the month the signal switched on (as known at the time) to the NBER peak: positive = warning "
          "before the peak, negative = after it. Window: 24 months before the peak to the trough. \"on since "
          "earlier\" = still on from an older episode when the window opened. n/a = no data yet.", "",
          "| Recession (peak - trough) | " + " | ".join(sigs) + " |", "|---|" + "---|" * len(sigs)]
peaks = [(x[0], x[1]) for x in R["nber"] if x[0] >= "1950"]
for pk, trg in peaks:
    cells = [cell(next((x for x in tr[s]["recessions"] if x["peak"] == pk), None)) for s in sigs]
    lines.append(f"| {pk} - {trg} | " + " | ".join(cells) + " |")
lines += ["", "## 8. Bear markets since 1950 (falls of 20%+ in the total-return index)", "",
          "Months from the switch-on to the market's peak (window: 12 months before the peak to the trough); "
          "\"out at trough\" = the signal was on in the trough's month.", "",
          "| Bear market (peak - trough, fall) | " + " | ".join(sigs) + " |", "|---|" + "---|" * len(sigs)]
for b in R["bears"]:
    cells = [cell(next((x for x in tr[s]["bears"] if x["peak"] == b["peak"]), None), trough=True) for s in sigs]
    lines.append(f"| {b['peak']} - {b['trough']} ({pct(b['depth'], 0)}) | " + " | ".join(cells) + " |")
lines += ["", "**The frozen rules' fall over each bear market (market's peak close to its trough close):**", "",
          "| Bear market | Market | " + " | ".join(NAMES[n] for n in ["YC3M", "YC2Y", "SAHM", "GT", "ANY2"]) + " |",
          "|---|---|" + "---|" * 5]
for f in R["bear_falls"]:
    lines.append(f"| {f['peak']} - {f['trough']} | {pct(f['market'], 0)} | " +
                 " | ".join(pct(f[n], 0) if f[n] is not None else "n/a" for n in ["YC3M", "YC2Y", "SAHM", "GT", "ANY2"]) + " |")
lines += ["", "## 9. False alarms since 1950", "",
          "On-episodes (gaps of up to 3 months merged) that started neither within 24 months before a recession or "
          "during one, nor within 12 months before a bear market or during one. \"Late\" = switched on within 12 "
          "months after a recession had already ended.", ""]
for s in sigs:
    fa, late = tr[s]["false_alarms"], tr[s]["of_which_late"]
    lines.append(f"- **{s}**: {len(fa)} of {len(tr[s]['episodes'])} episodes ({len(late)} of them late): "
                 + (", ".join(f"{a} to {b}" + (" (late)" if [a, b] in late else "") for a, b in fa) if fa else "none"))

lines += ["", "## 10. Calendar years (decision months Jan-Dec; 2026 to Nov)", "",
          "| Year | Hold | " + " | ".join(NAMES[n] for n in R["rules"]) + " |", "|---|---|" + "---|" * len(R["rules"])]
for y in sorted(R["hold"]["yearly"], key=int):
    lines.append(f"| {y} | {pct(R['hold']['yearly'][y], 0)} | " +
                 " | ".join(pct(R["rules"][n]["scored"]["yearly"][y], 0) for n in R["rules"]) + " |")

# Added after the verdict (descriptive): $2,000 chained through the calendar years before / after publication.
lines += ["", "## 11. Before and after the signals became famous ($2,000, chained calendar years; added after the "
          "verdict, descriptive)", "",
          "Growth-trend was published in 2016 and the Sahm rule in 2019; the 10y-3m curve's record was published in "
          "1991-1998 (before the scored years).", "",
          "| Years | Hold | " + " | ".join(NAMES[n] for n in R["rules"]) + " |", "|---|---|" + "---|" * len(R["rules"])]
for a, b in ((2000, 2015), (2016, 2026), (2019, 2026)):
    ys = [str(y) for y in range(a, b + 1)]

    def grow(yearly):
        v = 2000.0
        for y in ys:
            v *= 1 + yearly[y]
        return v
    lines.append(f"| {a}-{b} | ${grow(R['hold']['yearly']):,.0f} | " +
                 " | ".join(f"${grow(R['rules'][n]['scored']['yearly']):,.0f}" for n in R["rules"]) + " |")
(HERE / "TABLES.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
