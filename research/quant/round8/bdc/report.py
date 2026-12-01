"""Write TABLES.md from results.json, annual.json, describe.json, context.json and checks.json (all here).

Usage: python -I report.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = {"1_widest5": "1. 5 widest discounts", "2_widest10": "2. 10 widest discounts",
         "3_z5": "3. 5 widest by z-score (own history)", "4_navstable5": "4. 5 widest with NAV stable or rising",
         "5_narrowing10": "5. Discount part alone (rule 2's picks)", "annual_widest10": "Annual look: 10 widest"}


def pct(x, d=1, sign=True):
    if x is None:
        return "n/a"
    return f"{x * 100:+.{d}f}%" if sign else f"{x * 100:.{d}f}%"


def pv(p):
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def load(n):
    p = os.path.join(HERE, n)
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    res, ann, de, ctx, ck = (load(n) for n in ("results.json", "annual.json", "describe.json", "context.json",
                                               "checks.json"))
    L = ["# BDC discounts: tables", ""]
    L.append(f"Quarterly test: decisions from {res['D0']} to the data end {res['data_end']}; own-NAV comparisons to "
             f"{res['nav_cutoff']}. Bar: each P below {res['alpha']}. All returns after costs unless marked.")
    L += ["", "## 1. The verdict, rule by rule", "",
          "| Rule | from | months | a year | vs basket (a year) | P | vs own NAV (a year) | P | random P | Pass? |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in res["rules"].items():
        L.append(f"| {NAMES[k]} | {r['first_decision']} | {r['months']} | {pct(r['rule']['a_year'])} | "
                 f"{pct(r['excess_vs_basket_a_year'], 2)} | {pv(r['p_basket'])} | "
                 f"{pct(r['excess_vs_own_nav_a_year'], 2)} | {pv(r['p_nav'])} | {pv(r['p_random'])} | "
                 f"{'yes' if r['pass'] else 'no'} |")
    L += ["", "Rule 5 is scored on its narrowing return (price minus NAV, after costs): its 'a year' column is the "
          "full net return; the next columns are the narrowing return against the basket's narrowing and against "
          "zero.", ""]
    L += ["## 2. Money and risk ($2,000 at each rule's start)", "",
          "| Portfolio | a year | $2,000 became | Sharpe | worst fall (month ends) | turnover a year | costs a year |"
          " BDCs held |", "|---|---|---|---|---|---|---|---|"]
    for k, r in res["rules"].items():
        for lab, s, extra in ((NAMES[k], r["rule"], True), ("... the same BDCs' NAV (to the NAV cut-off)",
                                                             r["own_nav"], False),
                              ("... equal-weight basket, same months", r["basket"], False),
                              ("... SPY, same months", r["spy"], False)):
            # a NAV series is smoothed (quarterly marks, interpolated): its Sharpe ratio means nothing
            sh = "n/a" if s.get("sharpe") is None or "NAV" in lab else f"{s['sharpe']:.2f}"
            L.append(f"| {lab} | {pct(s['a_year'])} | ${s['end_2000']:,.0f} | {sh} | {pct(s['worst_fall'], 0)} | "
                     + (f"{pct(r['turnover_a_year'], 0, False)} | {pct(r['cost_a_year'], 2, False)} | "
                        f"{r['avg_count']:.1f} |" if extra else " | | |"))
    L += ["", "## 3. Against SPY (information only)", "", "| Rule | vs SPY a year | P |", "|---|---|---|"]
    for k, r in res["rules"].items():
        L.append(f"| {NAMES[k]} | {pct(r['excess_vs_spy_a_year'], 2)} | {pv(r['p_spy'])} |")
    L += ["", "## 4. Year by year (calendar years; first and last partial)", ""]
    yrs = sorted({y for r in res["rules"].values() for y in r["rule"]["yearly"]})
    L.append("| Year | " + " | ".join(f"R{k[0]}" for k in res["rules"]) + " | EW basket | SPY |")
    L.append("|---" * (len(res["rules"]) + 3) + "|")
    b = res["rules"]["2_widest10"]
    for y in yrs:
        L.append(f"| {y} | " + " | ".join(pct(r["rule"]["yearly"].get(y), 0) for r in res["rules"].values())
                 + f" | {pct(b['basket']['yearly'].get(y), 0)} | {pct(b['spy']['yearly'].get(y), 0)} |")
    L += ["", "Rules 3 and 4 start later (when z-scores and NAV changes exist for 80% of eligible BDCs).", ""]
    L += ["## 5. Random portfolios (2,000 each; same pool, count and replacements)", "",
          "| Rule | rule (average month x 12) | random average | random top 5% | share of random as good |",
          "|---|---|---|---|---|"]
    for k, r in res["rules"].items():
        L.append(f"| {NAMES[k]} | {pct(r['rule_stat_a_year'], 2)} | {pct(r['random_mean_a_year'], 2)} | "
                 f"{pct(r['random_p95_a_year'], 2)} | {pv(r['p_random'])} |")
    if ann:
        L += ["", "## 6. The annual look (information only; fiscal-year-end NAVs; April to April)", "",
              f"From {ann['first_decision']} to {res['data_end']}, {ann['decisions']} decisions, {ann['months']} "
              "months.", "",
              "| Portfolio | a year | $2,000 became | worst fall |", "|---|---|---|---|"]
        for lab, s in (("10 widest", ann["rule"]), ("their NAV (to the cut-off)", ann["own_nav"]),
                       ("equal-weight basket", ann["basket"]), ("SPY", ann["spy"])):
            L.append(f"| {lab} | {pct(s['a_year'])} | ${s['end_2000']:,.0f} | {pct(s['worst_fall'], 0)} |")
        L += ["", f"vs basket {pct(ann['excess_vs_basket_a_year'], 2)} a year (P {pv(ann['p_basket'])}); vs own NAV "
              f"{pct(ann['excess_vs_own_nav_a_year'], 2)} (P {pv(ann['p_nav'])}); random P {pv(ann['p_random'])}; "
              f"vs SPY {pct(ann['excess_vs_spy_a_year'], 2)} (P {pv(ann['p_spy'])}).", "",
              "| Year | 10 widest | basket | SPY |", "|---|---|---|---|"]
        for y in sorted(ann["rule"]["yearly"]):
            L.append(f"| {y} | {pct(ann['rule']['yearly'][y], 0)} | {pct(ann['basket']['yearly'].get(y), 0)} | "
                     f"{pct(ann['spy']['yearly'].get(y), 0)} |")
        L += ["", "Median discount at each April decision (eligible BDCs): " + ", ".join(
            f"{d[:4]} {pct(v, 1)}" for d, v in ann["median_discount"].items()), "",
              "Coverage (BDCs with a discount / alive with a Sep - Jan fiscal year end): " + ", ".join(
                  f"{d[:4]} {a}/{b}" for d, (a, b) in ann["coverage"].items()), ""]
    if de:
        L += ["## 7. The average discount at each quarterly decision (eligible BDCs)", "",
              "| Decision | median | mean | BDCs | share -10% or wider | share at a premium |",
              "|---|---|---|---|---|---|"]
        for d, v in de["average_discount"].items():
            L.append(f"| {d} | {pct(v['median'])} | {pct(v['mean'])} | {v['count']} | "
                     f"{pct(v['share_below_minus_10pct'], 0, False)} | {pct(v['share_at_premium'], 0, False)} |")
        L += ["", "## 8. Did wide discounts narrow? (quarterly decisions in the test)", "",
              "| BDC-decisions | n (next) | narrower at the next decision | avg change (points) | n (4 later) | "
              "narrower 4 decisions later | avg change |", "|---|---|---|---|---|---|---|"]
        for g, v in de["narrowing"].items():
            a, b4 = v["next decision"], v["four decisions later"]
            L.append(f"| {g} | {a['n']} | {pct(a['share_narrower'], 0, False)} | {a['avg_change_points']:+.1f} | "
                     f"{b4['n']} | {pct(b4['share_narrower'], 0, False)} | {b4['avg_change_points']:+.1f} |")
        L += ["", "## 9. Value traps: did the next reported NAV fall more than 2%?", "",
              "| BDC-decisions | n | NAV fell > 2% | ... and the discount widened | next-quarter price return: NAV "
              "fell | ... the rest |", "|---|---|---|---|---|---|"]
        for g, v in de["value_traps"].items():
            L.append(f"| {g} | {v['n']} | {pct(v['share_nav_fell_over_2pct'], 0, False)} | "
                     f"{pct(v['share_nav_fell_and_discount_widened'], 0, False)} | "
                     f"{pct(v['next_quarter_price_return_nav_fell'])} | {pct(v['next_quarter_price_return_rest'])} |")
        L += ["", "## 10. The 2020 crash (prices only, every BDC with prices; dividends reinvested)", "",
              "| Window | BDCs | equal weight | median BDC | SPY |", "|---|---|---|---|---|"]
        for w, v in de["crash_2020"].items():
            L.append(f"| {w} | {v['bdcs']} | {pct(v['equal_weight'])} | {pct(v['median'])} | {pct(v['spy'])} |")
    if ctx:
        L += ["", "## 11. Context: holding BTC and SOL over the same window", "", "```",
              json.dumps(ctx, indent=1), "```"]
    if ck:
        small = {k: v for k, v in ck.items() if k not in ("yahoo_names", "price_source")}
        L += ["", "## 12. Data checks", "", "```", json.dumps(small, indent=1), "```"]
    L += ["", "## 13. Picks at each decision", ""]
    for k, r in res["rules"].items():
        L.append(f"**{NAMES[k]}**: " + "; ".join(f"{d}: {' '.join(v)}" for d, v in r["picks"].items()))
        L.append("")
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
