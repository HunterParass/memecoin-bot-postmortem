"""Write TABLES.md from results.json, train_results.json, describe.json and checks.json (all in this folder).

Usage: python -I report.py
"""
import json
import os

HERE = os.environ.get("CEF_OUT") or os.path.dirname(os.path.abspath(__file__))  # CEF_OUT: dry runs
NAMES = {"1_equity_z": "1. Equity CEFs, 10 widest by z-score", "2_bond_z": "2. Bond + muni CEFs, 10 widest by z-score",
         "3_all_abs": "3. All CEFs, 10 widest discounts", "4_activist": "4. Activist (13D) targets",
         "5_narrowing": "5. Discount part alone (widest z decile)"}


def pc(x, d=1):
    return "n/a" if x is None else f"{x * 100:+.{d}f}%"


def pp(x):
    return "n/a" if x is None else (f"{x:.4f}" if x >= 0.0001 else "<0.0001")


def main():
    R = json.load(open(os.path.join(HERE, "results.json")))
    F = json.load(open(os.path.join(HERE, "train_results.json")))
    D = json.load(open(os.path.join(HERE, "describe.json")))
    C = json.load(open(os.path.join(HERE, "checks.json")))
    out = ["# Closed-end fund discounts: tables", "",
           f"Test: holding months from {R['first_decision']} to {R['last_hold_end']} ({R['months']} months). "
           f"z-score window L = {R['L']} months, activist holding H = {R['H']} months (both from the fit period). "
           f"Bar: each P below {R['alpha']}. All returns after costs unless marked.", "",
           "## 1. The verdict, rule by rule (test months)", "",
           "| Rule | a year | vs basket (a year) | P | vs own NAV (a year) | P | random P | Pass? |",
           "|---|---|---|---|---|---|---|---|"]
    for k, r in R["rules"].items():
        out.append(f"| {NAMES[k]} | {pc(r['rule']['a_year'])} | {pc(r['excess_vs_basket_a_year'], 2)} | "
                   f"{pp(r['p_basket'])} | {pc(r['excess_vs_own_nav_a_year'], 2)} | {pp(r['p_nav'])} | "
                   f"{pp(r['p_random'])} | {'yes' if r['pass'] else 'no'} |")
    out += ["", "Rule 5 is scored on its narrowing return (price minus NAV, after costs): its \"a year\" column is the "
            "full net return, the next columns are the narrowing return against the basket's and against zero.", "",
            "## 2. Money and risk (test months, $2,000 at the start)", "",
            "| Portfolio | a year | $2,000 became | Sharpe | worst fall | turnover a year | costs a year | "
            "funds held |",
            "|---|---|---|---|---|---|---|---|"]
    for k, r in R["rules"].items():
        s = r["rule"]
        out.append(f"| {NAMES[k]} | {pc(s['a_year'])} | ${s['end_2000']:,.0f} | {s['sharpe']:.2f} | "
                   f"{pc(s['worst_fall'], 0)} | {r['turnover_a_year'] * 100:.0f}% | {r['cost_a_year'] * 100:.2f}% | "
                   f"{r['avg_count']:.1f} |")
        n = r["own_nav"]
        out.append(f"| ... the same funds' NAV | {pc(n['a_year'])} | ${n['end_2000']:,.0f} | {n['sharpe']:.2f} | "
                   f"{pc(n['worst_fall'], 0)} | | | |")
    for b, nm in (("ew_all", "Equal-weight basket, all CEFs"), ("ew_equity", "Equal-weight basket, equity CEFs"),
                  ("ew_bond", "Equal-weight basket, bond + muni CEFs"), ("SPY", "SPY"), ("AGG", "AGG (bonds)"),
                  ("MUB", "MUB (munis)"), ("tbills", "T-bills")):
        s = R["benchmarks"].get(b, {})
        if not s or s.get("missing"):
            out.append(f"| {nm} | missing | | | | | | |")
            continue
        extra = (f"{s['turnover_a_year'] * 100:.0f}% | {s['cost_a_year'] * 100:.2f}% | {s['avg_count']:.0f}"
                 if "turnover_a_year" in s else " | | ")
        out.append(f"| {nm} | {pc(s['a_year'])} | ${s['end_2000']:,.0f} | "
                   f"{'n/a' if s['sharpe'] is None else format(s['sharpe'], '.2f')} | {pc(s['worst_fall'], 0)} | "
                   f"{extra} |")
    out += ["", "## 3. Against SPY and bonds (information only, not the bar)", "",
            "| Rule | vs SPY a year | P | vs AGG | P | vs MUB | P |", "|---|---|---|---|---|---|---|"]
    for k, r in R["rules"].items():
        out.append(f"| {NAMES[k]} | {pc(r.get('excess_vs_SPY_a_year'), 2)} | {pp(r.get('p_SPY'))} | "
                   f"{pc(r.get('excess_vs_AGG_a_year'), 2)} | {pp(r.get('p_AGG'))} | "
                   f"{pc(r.get('excess_vs_MUB_a_year'), 2)} | {pp(r.get('p_MUB'))} |")
    out += ["", "## 4. Year by year (test months; 2026 = Jan - Nov 25)", ""]
    cols = list(R["rules"]) + ["ew_all", "ew_equity", "ew_bond", "SPY", "AGG", "MUB"]
    out.append("| Year | " + " | ".join(["R1", "R2", "R3", "R4", "R5", "EW all", "EW eq", "EW bond", "SPY", "AGG",
                                          "MUB"]) + " |")
    out.append("|---" * 12 + "|")
    years = sorted(R["benchmarks"]["tbills"]["yearly"])
    for y in years:
        row = []
        for c in cols:
            src = R["rules"][c]["rule"] if c in R["rules"] else R["benchmarks"].get(c, {})
            v = (src.get("yearly") or {}).get(y)
            row.append(pc(v, 0) if v is not None else "")
        out.append(f"| {y} | " + " | ".join(row) + " |")
    out += ["", "## 5. Random portfolios of the same funds (2,000 each; same count and replacements)", "",
            "| Rule | rule (average month x 12) | random average | random top 5% | share of random as good |",
            "|---|---|---|---|---|"]
    for k, r in R["rules"].items():
        out.append(f"| {NAMES[k]} | {pc(r['rule_stat_a_year'], 2)} | {pc(r['random_mean_a_year'], 2)} | "
                   f"{pc(r['random_p95_a_year'], 2)} | {pp(r['p_random'])} |")
    out += ["", "## 6. The fit period (holding months to Dec 2016)", "",
            f"Common start for the window comparison: {F['common_first_decision']}. Chosen: L = {F['chosen']['L']}, "
            f"H = {F['chosen']['H']}.", "",
            "| Window L | rule 1 vs equity basket | P | rule 2 vs bond basket | P | average |",
            "|---|---|---|---|---|---|"]
    for L, v in F["L"].items():
        out.append(f"| {L} months | {pc(v['rule1_equity']['mean_excess_vs_basket_a_year'], 2)} | "
                   f"{pp(v['rule1_equity']['p_vs_basket'])} | {pc(v['rule2_bond']['mean_excess_vs_basket_a_year'], 2)}"
                   f" | {pp(v['rule2_bond']['p_vs_basket'])} | {pc(v['score_avg_monthly_excess'] * 12, 2)} |")
    out += ["", "| Activist hold H | vs all-CEF basket a year | P | months with targets |", "|---|---|---|---|"]
    for H, v in F["H"].items():
        out.append(f"| {H} months | {pc(v['mean_excess_vs_basket_a_year'], 2)} | {pp(v['p_vs_basket'])} | "
                   f"{v['months_with_targets']} of {v['months']} |")
    r3, r5 = F["rule3_abs"], F["rule5_decile_with_chosen_L"]
    out += ["", f"Fit period, rule 3: {pc(r3['mean_excess_vs_basket_a_year'], 2)} a year vs the basket "
            f"(P {pp(r3['p_vs_basket'])}); rule 5: {pc(r5['mean_excess_vs_basket_a_year'], 2)} "
            f"(P {pp(r5['p_vs_basket'])}).", "",
            "## 7. The average discount, by year (all funds with a discount that month)", "",
            "| Year | mean | median | equity median | bond + muni median | funds at year end |",
            "|---|---|---|---|---|---|"]
    for y, v in sorted(D["yearly_discount"].items()):
        out.append(f"| {y} | {pc(v['mean'])} | {pc(v['median'])} | {pc(v['equity_median'])} | "
                   f"{pc(v['bond_median'])} | {v['funds_end']} |")
    out += ["", "## 8. Did wide discounts narrow? (change in the discount, in points; all years and test years)", "",
            "| Fund-months | years | n (6 m) | narrower after 6 m | avg change 6 m | narrower after 12 m | "
            "avg change 12 m |", "|---|---|---|---|---|---|---|"]
    for span, key in (("all", "narrowing_all_years"), ("test", "narrowing_test_years")):
        for nm, v in D[key].items():
            a, b = v["6m"], v["12m"]
            out.append(f"| {nm} | {span} | {a['n']} | {a['share_narrower'] * 100:.0f}% | "
                       f"{'n/a' if a['avg_change_pts'] is None else format(a['avg_change_pts'], '+.1f')} | "
                       f"{b['share_narrower'] * 100:.0f}% | "
                       f"{'n/a' if b['avg_change_pts'] is None else format(b['avg_change_pts'], '+.1f')} |")
    out += ["", "## 9. Crashes: total return and worst fall inside the window (after costs; the last column is the "
            "same funds' NAV)", ""]
    for c, v in D["crises"].items():
        out.append(f"**{c}** (median discount, all CEFs, month by month: " + ", ".join(
            f"{d[:7]} {x * 100:.0f}%" for d, x in v["discount_path_all_median"].items()) + ")")
        out.append("")
        out.append("| Portfolio | total | worst fall | own NAV total |")
        out.append("|---|---|---|---|")
        for nm, x in v.items():
            if nm.startswith("discount_path"):
                continue
            if nm == "SPY":
                if x:
                    out.append(f"| SPY | {pc(x['total'], 0)} | {pc(x['worst_fall'], 0)} | |")
                continue
            if x["price"]:
                out.append(f"| {nm} | {pc(x['price']['total'], 0)} | {pc(x['price']['worst_fall'], 0)} | "
                           f"{pc(x['own_nav']['total'], 0)} |")
        out.append("")
    if os.path.exists(os.path.join(HERE, "robust.json")):
        B = json.load(open(os.path.join(HERE, "robust.json")))
        Q = json.load(open(os.path.join(HERE, "inspect.json")))
        out += ["## 10. Checks run after the score (not part of the bar)", "",
                "| Variant | a year | $2,000 became | vs basket a year | P | vs own NAV a year | P | costs a year |",
                "|---|---|---|---|---|---|---|---|"]
        for k, v in B.items():
            if isinstance(v, dict):
                out.append(f"| {k.replace('_', ' ')} | {pc(v['a_year'])} | ${v['end_2000']:,.0f} | "
                           f"{pc(v['vs_basket_a_year'], 2)} | {pp(v['p_basket'])} | {pc(v['vs_nav_a_year'], 2)} | "
                           f"{pp(v['p_nav'])} | {v['cost_a_year'] * 100:.2f}% |")
        out += ["", "Rule 5's row is its narrowing return against the basket's and against zero. Energy and "
                "infrastructure funds left out: " + ", ".join(B["energy_funds_excluded"]) + ".", "",
                f"Rule 3 in the test: {Q['n_fund_months']} fund-months, {Q['distinct_funds']} different funds, "
                f"median discount when bought {pc(Q['median_discount_of_picks'])}; by type {Q['type_share']}. "
                f"The 5 funds that helped most gave {Q['share_from_top5_funds'] * 100:.0f}% of the gain over the "
                "basket: " + ", ".join(f"{f} ({c} months)" for f, _, c in Q["top_funds"][:5]) + ". Without them "
                f"(next widest instead): {pc(Q['without_top5_funds']['excess_a_year'], 2)} a year over the basket "
                f"(P {pp(Q['without_top5_funds']['p_basket'])}), "
                f"{pc(Q['without_top5_funds']['excess_vs_nav_a_year'], 2)}"
                f" over own NAV (P {pp(Q['without_top5_funds']['p_nav'])}).", "",
                "Gain over the basket by year (sum of monthly gaps): " + ", ".join(
                    f"{y} {pc(v, 1)}" for y, v in Q["excess_by_year"].items()) + ".", "",
                "Biggest single fund-months (price return; NAV return):", ""]
        for r in Q["top_fund_months"][:10]:
            out.append(f"- {r['hold_end'][:7]} {r['fund']} ({r['type']}), bought at {pc(r['disc'], 0)}: "
                       f"{pc(r['ret'], 0)}; NAV {pc(r['nav'], 0)}")
        out.append("")
    out += ["## 11. Data checks", "", "```", json.dumps({k: v for k, v in C.items()
                                                         if k not in ("lasting_jumps", "split_fixes", "splice_bad",
                                                                      "dist_over_25pct")}, indent=1), "```", "",
            f"Split fixes: {len(C.get('split_fixes', []))}; lasting clean-factor jumps left: "
            f"{len(C.get('lasting_jumps', {}))} funds; Yahoo/Nasdaq price scales that did not line up: "
            f"{len(C.get('splice_bad', {}))} funds (no history before Nov 28, 2016 for them).", ""]
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(out))
    print("TABLES.md written")


if __name__ == "__main__":
    main()
