"""Write TABLES.md from the result files here (fit_results.json, results.json, paths_all.json, rule3.json,
panel_checks.json) and round8/cefevents' census.csv.

Usage: python -I -B report.py
"""
import csv
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def pc(x, d=1, sign=True):
    if x is None:
        return "n/a"
    return f"{100 * x:+.{d}f}%" if sign else f"{100 * x:.{d}f}%"


def pv(x):
    return "<0.0001" if x < 1e-4 else f"{x:.4f}"


def load(name):
    p = os.path.join(E.OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def verdict_table(res, L):
    L.append("| Rule | net per year-end | basket | own NAV | vs basket | P (bootstrap) | P (sign-flip) | vs own NAV | "
             "P (bootstrap) | P (sign-flip) | random share | years ahead of basket | pass? |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, v in res["rules"].items():
        s = v["summary"]
        L.append(f"| {E.VARIANTS[name]['label']} | {pc(s['mean_net'], 2)} | {pc(s['mean_basket'], 2)} | "
                 f"{pc(s['mean_own_nav'], 2)} | {pc(s['excess_basket'], 2)} | {pv(s['p_basket'])} | "
                 f"{pv(s['signflip_basket'])} | {pc(s['excess_nav'], 2)} | {pv(s['p_nav'])} | "
                 f"{pv(s['signflip_nav'])} | {pv(s.get('random_share', 1))} | {s['years_beat_basket']} of "
                 f"{s['years']} | {'yes' if s['pass'] else 'no'} |")


def by_year(res, L):
    names = list(res["rules"])
    L.append("| Year-end (entry - exit) | " + " | ".join(E.VARIANTS[n]["label"].split(",")[0] for n in names) +
             " | all-CEF basket | SPY | T-bills |")
    L.append("|---" * (len(names) + 4) + "|")
    v1 = res["rules"][names[0]]["years"]
    for k, w in enumerate(v1):
        cells = []
        for n in names:
            ys = [x for x in res["rules"][n]["years"] if x["year"] == w["year"]]
            cells.append(f"{pc(ys[0]['net'] - ys[0]['basket'])} ({pc(ys[0]['net'])})" if ys else "n/a")
        L.append(f"| {w['entry']} - {w['exit']} | " + " | ".join(cells) +
                 f" | {pc(w['basket_all'])} | {pc(w['spy'])} | {pc(w['tbill'])} |")
    L.append("")
    L.append("Each rule's cell: net return minus its basket (V3: equity basket; V4: muni basket), then the net return "
             "in brackets. The basket, SPY and T-bill columns use V1's dates (V5 enters on the last day of December).")
    L.append("")
    L.append("| Year-end | " + " | ".join(E.VARIANTS[n]["label"].split(",")[0] + " vs own NAV" for n in names) + " |")
    L.append("|---" * (len(names) + 1) + "|")
    for w in v1:
        cells = []
        for n in names:
            ys = [x for x in res["rules"][n]["years"] if x["year"] == w["year"]]
            cells.append(pc(ys[0]["net"] - ys[0]["own_nav"]) if ys else "n/a")
        L.append(f"| {w['year']}/{str(w['year'] + 1)[2:]} | " + " | ".join(cells) + " |")


def placebo(res, L, tag):
    for name, rows in res["placebo"].items():
        L.append(f"**{E.VARIANTS[name]['label']}, {tag}** (entry nearest the 20th of the month, exit the last day of "
                 "the next month; the December row is the rule itself)")
        L.append("")
        L.append("| Entry month | windows | vs basket | vs own NAV | share ahead of basket | basket's median widening "
                 "(15th of prior month to entry) | basket's median discount change (entry to exit) | basket price "
                 "minus NAV return |")
        L.append("|---|---|---|---|---|---|---|---|")
        for m in sorted(rows, key=int):
            r = rows[m]
            L.append(f"| {MON[int(m) - 1]} | {r['windows']} | {pc(r['excess_basket'], 2)} | {pc(r['excess_nav'], 2)} "
                     f"| {pc(r['share_beat_basket'], 0, False)} | {pc(r['basket_widening_median'], 2)} | "
                     f"{pc(r['basket_change_to_exit_median'], 2)} | {pc(r['basket_minus_nav'], 2)} |")
        dec = rows.get("12") or rows.get(12)
        others = [r["excess_basket"] for m, r in rows.items() if int(m) != 12]
        if dec and others:
            rank = 1 + sum(o > dec["excess_basket"] for o in others)
            L.append("")
            L.append(f"December ranks {rank} of 12 by gain over the basket (other months' average "
                     f"{pc(sum(others) / len(others), 2)}).")
        L.append("")


def paths(pa, L):
    cps = pa["checkpoints"]
    L.append("Median discount of the funds eligible at the Dec ~20 entry, all CEFs (points; widening = Nov 15 to the "
             "day before entry; narrowing = the day before entry to the last day of January):")
    L.append("")
    L.append("| Year-end | funds | " + " | ".join(cps) + " | widening (median fund) | narrowing (median fund) | "
             "share narrower |")
    L.append("|---" * (len(cps) + 5) + "|")
    for y, row in pa["years"].items():
        a = row["all"]
        L.append(f"| {y}/{str(int(y) + 1)[2:]} | {a['n']} | " + " | ".join(pc(v) for v in a["median"]) +
                 f" | {pc(a['widening_median'], 2)} | {pc(a['narrowing_median'], 2)} | "
                 f"{pc(a['share_narrower_by_exit'], 0, False)} |")
    L.append("")
    for tag in ("average_fit", "average_test"):
        if tag not in pa:
            continue
        L.append(f"**{'In-sample (Jan 2003 - Jan 2016)' if tag == 'average_fit' else 'Test (Jan 2017 - Jan 2026)'} "
                 "averages by type**")
        L.append("")
        L.append("| Type | " + " | ".join(cps) + " | widening | narrowing | years widened | years narrowed |")
        L.append("|---" * (len(cps) + 5) + "|")
        for tn, a in pa[tag].items():
            L.append(f"| {tn} | " + " | ".join(pc(v) for v in a["median_path"]) +
                     f" | {pc(a['widening_median'], 2)} | {pc(a['narrowing_median'], 2)} | {a['years_widened']} of "
                     f"{a['n_years']} | {a['years_narrowed']} of {a['n_years']} |")
        L.append("")


def rule3(r3, L):
    pub = r3["published"]
    t = r3["test"]
    L.append(f"Rebuilt on this panel: test {pc(t['rule3_a_year'])} a year, {pc(t['excess_vs_basket_a_year'], 2)} a "
             f"year over the basket (P {pv(t['p_basket'])}); published: {pc(pub['rule3_a_year'])}, "
             f"{pc(pub['excess_vs_basket_a_year'], 2)} (P {pv(pub['p_basket'])}).")
    L.append("")
    L.append("| Holding month | test: months | test: gain over basket (sum) | test: average month | test: gain over "
             "own NAV (sum) | fit: months | fit: gain over basket (sum) | fit: average month | fit: gain over own NAV "
             "(sum) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for m in MON:
        a, b = t["vs_basket"]["by_month"][m], r3["fit"]["vs_basket"]["by_month"][m]
        an, bn = t["vs_own_nav"]["by_month"][m], r3["fit"]["vs_own_nav"]["by_month"][m]
        L.append(f"| {m} | {a['months']} | {pc(a['sum'])} | {pc(a['mean'], 2)} | {pc(an['sum'])} | {b['months']} | "
                 f"{pc(b['sum'])} | {pc(b['mean'], 2)} | {pc(bn['sum'])} |")
    L.append("")
    for tag in ("test", "fit"):
        v = r3[tag]["vs_basket"]
        n = r3[tag]["vs_own_nav"]
        L.append(f"- {tag}: December + January gave {pc(v['dec_jan_share'], 0, False)} of rule 3's gain over the "
                 f"basket ({pc(v['dec_jan_sum'])} of {pc(v['total_sum'])}, summed monthly gaps) against "
                 f"{pc(v['even_share'], 0, False)} if spread evenly; average Dec/Jan month {pc(v['mean_dec_jan'], 2)} "
                 f"against {pc(v['mean_other'], 2)} in other months. Over own NAV: {pc(n['dec_jan_share'], 0, False)} "
                 f"of the gain.")
    if "overlap_with_rule3_end_of_december" in r3:
        L.append("")
        L.append("Overlap of each rule's test picks with rule 3's end-of-December picks (funds in common, of 10): " +
                 "; ".join(f"{E.VARIANTS[k]['label']}: {v['mean']:.1f} on average" for k, v in
                           r3["overlap_with_rule3_end_of_december"].items()))


def picks(res, L):
    for name in ("V1_widening_all", "V2_widest_all"):
        L.append(f"**{E.VARIANTS[name]['label']}**")
        L.append("")
        for w in res["rules"][name]["years"]:
            ps = ", ".join(f"{p['ticker']} {pc(p['disc_entry'], 0)}"
                           + (f" ({pc(p['widening'], 0)})" if name.startswith("V1") else "") for p in w["picks"])
            L.append(f"- {w['entry']}: {ps}")
        L.append("")


def dollars(res, L):
    L.append("| Rule | per $2,000 trade (average) | basket, same weeks | SPY, same weeks | 10 trades summed | "
             "account: trade weeks + T-bills otherwise | account: basket weeks + T-bills | account: SPY weeks + "
             "T-bills | SPY held all along |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for name, v in res["rules"].items():
        ys, sp = v["years"], v["span"]
        g = gb = gs = 1.0
        tb_in = 1.0
        for w in ys:
            g *= 1 + w["net"]
            gb *= 1 + w["basket"]
            gs *= 1 + w["spy"]
            tb_in *= 1 + w["tbill"]
        tb_out = sp["tbill_growth"] / tb_in
        s = v["summary"]
        L.append(f"| {E.VARIANTS[name]['label']} | ${2000 * s['mean_net']:+,.0f} | ${2000 * s['mean_basket']:+,.0f} "
                 f"| ${2000 * s['mean_spy']:+,.0f} | ${2000 * s['mean_net'] * len(ys):+,.0f} | "
                 f"${2000 * g * tb_out:,.0f} | ${2000 * gb * tb_out:,.0f} | ${2000 * gs * tb_out:,.0f} | "
                 f"${2000 * sp['spy_growth']:,.0f} |")
    L.append("")
    L.append("Accounts run from the first entry to the last exit (dates in results.json, `span`); outside the trade "
             "weeks the money earns T-bills.")


def census(res, L):
    p = os.path.join(E.CEF, "..", "cefevents", "census.csv")
    rows = [r for r in csv.DictReader(open(p)) if r["kind"] == "cef" and r["listed"] == "True" and
            r["in2016"] == "True"]
    v1 = res["rules"]["V1_widening_all"]["years"]
    L.append("| Year-end | eligible CEFs here | census: listed CEFs alive then (existed in 2016) | of those in this "
             "study's list |")
    L.append("|---|---|---|---|")
    for w in v1:
        d = w["entry"]
        alive = [r for r in rows if r["status"] == "alive" or (r["death"] and r["death"] > d)]
        L.append(f"| {w['year']}/{str(w['year'] + 1)[2:]} | {w['eligible_all']} | {len(alive)} | "
                 f"{sum(r['survivor'] == 'True' for r in alive)} |")
    L.append("")
    L.append("The census (round8/cefevents) starts from funds that filed reports in 2016, so funds launched later are "
             "not in its count, and funds that died before 2017 are in neither list.")


def main():
    fit, res, r3 = load("fit_results.json"), load("results.json"), load("rule3.json")
    pa = load("paths_all.json") or load("paths_fit.json")
    L = ["# Closed-end funds at the turn of the year: tables", ""]
    L.append("Rules buy at the close of the entry day (Dec ~20, or the last trading day of December for V5) and sell "
             "at the close of the last trading day of January, after costs. Basket = equal weight of the eligible "
             "funds (V3: equity, V4: muni), no costs. Bar: every P below 0.01 (5 rules).")
    L.append("")
    if res:
        L += ["## 1. The verdict (test year-ends: Dec 2016 - Jan 2017 to Dec 2025 - Jan 2026, scored once)", ""]
        verdict_table(res, L)
        L += ["", f"Scored at {res['run_at']}.", "", "## 2. Year by year (test)", ""]
        by_year(res, L)
        L += ["", "## 3. Dollars on $2,000 (test)", ""]
        dollars(res, L)
        L.append("")
    if fit:
        L += ["## 4. In-sample year-ends (Jan 2003 - Jan 2016; nothing was chosen here)", ""]
        verdict_table(fit, L)
        L += ["", f"Run at {fit['run_at']}.", ""]
        by_year(fit, L)
        L.append("")
    L += ["## 5. Placebo: the same rules in every month", ""]
    if res:
        placebo(res, L, "test (entries Dec 2016 - Oct 2026)")
    if fit:
        placebo(fit, L, "in-sample (entries Dec 2002 - Nov 2016)")
    if pa:
        L += ["## 6. The discount from November to February, by year", ""]
        paths(pa, L)
    if r3:
        L += ["## 7. Round8/cef's rule 3 by calendar month", ""]
        rule3(r3, L)
        L.append("")
    if res:
        L += ["## 8. The picks (test)", ""]
        picks(res, L)
        L += ["## 9. Survivorship: funds here against the census", ""]
        census(res, L)
        L.append("")
    ca = load("checks_after.json")
    if ca:
        L += ["## 10. Checks run after the score (not part of the bar)", ""]
        L.append("**NAV data fault.** On a normal day 0.3% of funds show a NAV equal to their market price. On these "
                 "days far more did (Nasdaq's NAV symbols carried the price, so the discount reads 0):")
        L.append("")
        for r in ca["fault_runs"]:
            L.append(f"- {r['from']} to {r['to']}: {r['days']} trading day(s), up to "
                     f"{pc(r['max_share'], 0, False)} of funds")
        L.append("")
        L.append("Rule dates inside the fault: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in
                                                            ca["rule_dates_in_fault"].items()) +
                 ". No test date is touched. round8/cef used the same Nasdaq data, so its 2013-14 months (fit period) "
                 "had the same fault.")
        L.append("")
        L.append("In-sample results without year-end 2013/14 (13 year-ends):")
        L.append("")
        L.append("| Rule | vs basket | P | vs own NAV | P | random share |")
        L.append("|---|---|---|---|---|---|")
        for name, s in ca["fit_without_2013"].items():
            L.append(f"| {E.VARIANTS[name]['label']} | {pc(s['excess_basket'], 2)} | {pv(s['p_basket'])} | "
                     f"{pc(s['excess_nav'], 2)} | {pv(s['p_nav'])} | {pv(s['random_share'])} |")
        L.append("")
        a = ca["fit_paths_without_2013"]["all"]
        L.append(f"In-sample discount path without 2013/14, all CEFs: widening Nov 15 to Dec ~19 "
                 f"{pc(a['widening_median'], 2)} (wider in {a['years_widened']} of {a['n_years']} years), narrowing to "
                 f"the end of January {pc(a['narrowing_median'], 2)} (narrower in {a['years_narrowed']} of "
                 f"{a['n_years']}).")
        L.append("")
        b = ca["basket_vs_spy_test_weeks"]
        L.append(f"**The all-CEF basket against SPY over the same test weeks** (Dec ~20 to Jan 31, no costs): "
                 f"{pc(b['mean'], 2)} per year-end, ahead in {b['years_ahead']} of 10 (P {pv(b['p_boot'])}); the "
                 f"basket's price beat its own NAV by {pc(b['basket_minus_own_nav_mean'], 2)} on average. Not one of "
                 "the five rules; information only.")
        L.append("")
        j = ca["rule3_test_january"]
        L.append(f"**Rule 3 in the test Januaries:** {pc(j['mean'], 2)} a month over the basket on average, positive "
                 f"in {j['positive']} of 10 (P {pv(j['p_boot'])}); without its best January (Jan 2022, "
                 f"{pc(ca['rule3_test_dec_jan_gaps']['2022-01'])}) {pc(j['mean_without_best'], 2)}.")
        L.append("")
    ck = load("panel_checks.json")
    if ck:
        L += ["## 11. Data checks (round8/cef's prepare.py on this study's downloads)", ""]
        L.append(f"Funds {ck['funds']}; days {ck['days']}; price splice {ck['splice']}; distribution source "
                 f"{ck.get('distribution_source')}; funds with a price before 2014 "
                 f"{ck['funds_with_price_before_2014']}; NAV dating (median correlation of NAV changes with SPY at "
                 f"lags -1, 0, +1) {ck['nav_lag_corr_median (NAV change at t+L vs SPY at t)']}.")
        L.append("")
    open(os.path.join(E.OUT, "TABLES.md"), "w").write("\n".join(L) + "\n")
    print("TABLES.md written,", len(L), "lines")


if __name__ == "__main__":
    main()
