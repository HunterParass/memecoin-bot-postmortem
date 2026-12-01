"""Print every table (TABLES.md) from frozen.json, fit_results.json, results.json and bench.json.
Usage: python -I report.py > TABLES.md"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WNAME = {"W_a": "the paper's week (T-3..T+1)", "W_b": "last 5 days (T-4..T)", "W_c": "last 3 days (T-2..T)",
         "W_d": "first 3 days of next month", "W_e": "first 5 days of next month (T+1..T+5)",
         "W_a_quarter": "the paper's week, quarter-end months (quarter-to-date signal)"}


def load(name):
    return json.load(open(os.path.join(HERE, name)))


def p(x):
    return "-" if x is None else (f"{x:.4f}" if x < 0.01 else f"{x:.3f}")


def sh(x):
    v = x.get("sharpe")
    return "-" if v is None or v != v else f"{v:.2f}"


def dd(x):
    return x if x < -0.5 else 0.0


def rules_table(rules, specs, title):
    print(f"\n### {title}\n")
    print("| Rule | Events (a year) | Gain a window | Windows that gained | Rule: a year, $2,000 ends at | Benchmark: "
          "a year, ends at | Difference on $2,000 | P (bootstrap) | Random days: share at least as good | Random "
          "months: share | Every month instead: ends at | Sharpe (bench) | Worst drop (bench) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k, r in rules.items():
        s = specs[k]
        print(f"| {k} {s['name']} | {r['events']} ({r['events_per_year']:.1f}) | {r['mean_gain_per_event_pct']:+.2f}% "
              f"| {r['share_events_gaining'] * 100:.0f}% | {r['rule']['growth_pct_yr']:+.1f}%, "
              f"${r['rule']['end_2000']:,.0f} | {r['benchmark']['growth_pct_yr']:+.1f}%, "
              f"${r['benchmark']['end_2000']:,.0f} | {r['diff_end_2000']:+,.0f} | {p(r['p_boot'])} | "
              f"{p(r.get('p_rand_days'))} | {p(r.get('p_rand_months'))} | "
              f"${r['unconditional']['rule']['end_2000']:,.0f} | {r['rule']['sharpe']:.2f} ({sh(r['benchmark'])}) | "
              f"{r['rule']['worst_drop_pct']:.0f}% ({dd(r['benchmark']['worst_drop_pct']):.0f}%) |")


def window_tables(tables_by_period):
    for w in ("W_b", "W_e", "W_a", "W_a_quarter"):
        print(f"\n### {WNAME[w]}\n")
        print("| Period | Signal third | Months | SPY (proxy before 2016) % | T-bills % | SPY minus T-bills % | t | "
              "Share of windows up |")
        print("|---|---|---|---|---|---|---|---|")
        for per, tabs in tables_by_period:
            for name, v in tabs[w].items():
                print(f"| {per} | {name} | {v['n']} | {v['stock_pct']:+.2f} | {v['cash_pct']:.2f} | "
                      f"{v['excess_pct']:+.2f} | {v['t']:+.2f} | {v['share_up'] * 100:.0f}% |")


def main():
    fz, fit, res, bench = load("frozen.json"), load("fit_results.json"), load("results.json"), load("bench.json")
    specs = fz["specs"]
    print("# Tables: month-end rebalancing study\n")
    print(f"Frozen {fz['frozen_at_utc']} UTC (code hash {fz['code_sha256_16']}); scored once on "
          f"{res['period'][0]} - {res['period'][1]} ({res['months']} months). Bar: P (bootstrap) < 0.01 and random "
          "days < 0.01. Costs 1 bp a side, commission $0. 'Gain a window' = what being out (or in, for V5) earned "
          "over the window against the benchmark, before costs. Shares of random paths are uncentred (share at "
          "least as good as the rule).\n")
    print("## The frozen rules\n")
    for k, s in specs.items():
        thr = (f"D > {s['cut'] * 100:+.2f}%" if "cut" in s else f"D < {s['below'] * 100:+.2f}%")
        print(f"- {k} {s['name']}: {WNAME[s['window']]}, {thr}"
              f"{' (quarter to date, quarter-end months)' if s.get('quarter') else ''}, kind {s['kind']}.")

    print("\n## Results")
    rules_table(res["rules"], specs, f"Scored once: {res['period'][0]} - {res['period'][1]} (SPY, IEF, T-bills)")
    for k, r in res["rules"].items():
        r["pass_txt"] = "PASS" if r["pass"] else "fail"
    print("\nVerdicts: " + "; ".join(f"{k} {r['pass_txt']}" for k, r in res["rules"].items()) + ".")
    rules_table(fit["in_sample"], specs, f"Fit years, in sample: {fit['fit_period'][0]} - {fit['fit_period'][1]} "
                "(Ken French market, GSW 10-year note, French RF; V2 was picked here, so its P means nothing)")

    print("\n## Sensitivities on the scored years (no verdict)\n")
    print("| Rule | Main: difference, P | 5 bp a side | Cash at 0% | Signal one day earlier | Blocks 3 / 24: P | "
          "TLT instead of IEF |")
    print("|---|---|---|---|---|---|---|")
    for k, r in res["rules"].items():
        s = r["sensitivities"]

        def f(name):
            return f"{s[name]['diff_end_2000']:+,.0f}, {p(s[name]['p_boot'])}" if name in s else "-"
        print(f"| {k} | {r['diff_end_2000']:+,.0f}, {p(r['p_boot'])} | {f('stress_5bp')} | {f('cash_at_0')} | "
              f"{f('signal_one_day_earlier')} | {p(s['block_3']['p_boot'])} / {p(s['block_24']['p_boot'])} | "
              f"{f('tlt_instead_of_ief')} |")

    print("\n## Inside and after the paper's sample (context, no verdict; $2,000 from each start)\n")
    print("| Rule | Period | Events | Gain a window | Difference on $2,000 | P (bootstrap) |")
    print("|---|---|---|---|---|---|")
    for k, r in res["rules"].items():
        for name, v in r["subperiods"].items():
            g = v["mean_gain_per_event_pct"]
            print(f"| {k} | {name} | {v['events']} | {g:+.2f}% | {v['diff_end_2000']:+,.0f} | {p(v['p_boot'])} |")

    print("\n## SPY around month-end, by thirds of the month-to-date signal D\n")
    print("Thirds use the fit years' cutoffs for every period (the window's own decision day). Fit and context use "
          "the Ken French market for SPY and French RF for T-bills.")
    window_tables([("Fit 1997-2016", {w: t["fit"] for w, t in fit["tables"].items()}),
                   ("Scored 2016-2026", res["tables"]),
                   ("Context 1971-1997", {w: t["context"] for w, t in fit["tables"].items()})])

    print("\n## V2's grid on the fit years (mean monthly gain over holding, T-bills when out)\n")
    print("| Window | Percentile | D above | Events | Gain a month (bp) | Difference on $2,000 |")
    print("|---|---|---|---|---|---|")
    for g in fit["v2_grid"]:
        print(f"| {WNAME[g['window']]} | {g['pct']} | {g['cut'] * 100:+.2f}% | {g['events']} | "
              f"{g['mean_monthly_gain_bp']:+.1f} | {g['diff_end_2000']:+,.0f} |")

    print(f"\n## Benchmarks, {bench['period'][0]} - {bench['period'][1]} ($2,000)\n")
    print("| Option | A year | $2,000 ends at | Worst drop |")
    print("|---|---|---|---|")
    for k, name in (("hold_spy", "Hold SPY"), ("sixty_forty", "60/40 SPY/IEF, rebalanced monthly"),
                    ("hold_ief", "Hold IEF (bonds)"), ("tbills", "T-bills only"), ("btc", "BTC (context)")):
        b = bench[k]
        print(f"| {name} | {b['growth_pct_yr']:+.1f}% | ${b['end_2000']:,.0f} | {b['worst_drop_pct']:.0f}% |")
    print(f"| Staking SOL | {bench['sol_staking_note']} | | |")
    print(f"| The memecoin rule | {bench['memecoin_rule_note']} | | |")


if __name__ == "__main__":
    main()
