"""TABLES.md from checks.json, fit_results.json and results.json (no data access).

Usage: python -I report.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, load_json  # noqa: E402


def pc(x, d=1):
    return "" if x is None else f"{100 * x:+.{d}f}%"


def p(x):
    return "" if x is None else (f"{x:.4f}" if x < 0.01 else f"{x:.3f}")


def usd(x):
    return "" if x is None else f"${x:,.0f}"


def tests_table(res, label):
    L = [f"### The four tests, {label}", "",
         "| test | launches | fund (mean) | SPY same days | gap vs SPY (mean) | median gap | P per launch | "
         "broad launches' gap | null position | calendar-time gap a month | P calendar | passes |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    names = {"T1": "T1 all specialized, 12 months", "T2": "T2 all specialized, 36 months",
             "T3": "T3 hottest themes (run-up >= X), 12 months"}
    for t in ("T1", "T2", "T3"):
        r = res[t]
        if not r.get("n"):
            L.append(f"| {names[t]} | 0 | | | | | | | | | | |")
            continue
        L.append(f"| {names[t]} | {r['n']} | {pc(r['mean_fund'])} | {pc(r['mean_spy'])} | **{pc(r['mean_gap'])}** | "
                 f"{pc(r['median_gap'])} | {p(r['p_launch'])} | {pc(r['null_mean_gap'])} | {p(r['null_position'])} | "
                 f"{pc(r.get('cal_mean_month'), 2)} | {p(r.get('cal_p'))} | {'yes' if r.get('passes') else 'no'} |")
    r = res["T4"]
    L.append(f"| T4 short new specialized / long SPY, 3% borrow | {r['avg_positions']:.0f} open a month, {r['months']} "
             f"months | | | | | | broad null {pc(r['null_mean_month'], 2)} a month | {p(r['null_position'])} | "
             f"**{pc(r['mean_month'], 2)}** | {p(r['p'])} | {'yes' if r['passes'] else 'no'} |")
    L.append("")
    L.append("Gap = SPY's return minus the fund's (positive = the new fund lost). P = chance of a gap of zero or less "
             "(small P = clearly lost). Null position = share of random same-month broad launches that lost at least "
             "as much. Calendar-time = each month, the average gap of all funds in their first 12 (T1, T3) or 36 (T2, "
             "T4) months. The bar: every P and the null position below 0.0125.")
    L.append("")
    return L


def context_table(res, label):
    c = res["context"]
    L = [f"### Holding a new fund, {label} (per launch, after 0.25% a side trading costs; fees are inside prices)", "",
         "| group | hold | launches | fund mean | fund median | SPY same days | mean gap | beat SPY | lost money | "
         "lost half | $2,000 became (median) | (mean) | in SPY |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for g in ("specialized", "thematic", "sector", "broad"):
        for m in (12, 36, 60):
            r = c.get(f"{g}_{m}")
            if not r:
                continue
            L.append(f"| {g} | {m // 12} yr | {r['n']} | {pc(r['mean_fund'])} | {pc(r['median_fund'])} | "
                     f"{pc(r['mean_spy'])} | {pc(r['mean_gap'])} | {100 * r['share_beat_spy']:.0f}% | "
                     f"{100 * r['share_lost_money']:.0f}% | {100 * r['share_lost_half']:.0f}% | "
                     f"{usd(r['dollars_median'])} | {usd(r['dollars_mean'])} | {usd(r['dollars_spy'])} |")
    L.append("")
    L.append(f"Doubled trading costs (0.50% a side): specialized gap 12 months "
             f"{pc(c.get('specialized_12_cost_x2_gap'))}, 36 months {pc(c.get('specialized_36_cost_x2_gap'))}.")
    for b in ("0.005", "0.1"):
        t = c.get(f"T4_borrow_{b}")
        if t:
            L.append(f"T4 with {float(b) * 100:g}% borrow: {pc(t['mean_month'], 2)} a month, P {p(t['p'])}, "
                     f"$2,000 -> {usd(t['end_2000'])}.")
    L.append("")
    L.append(f"### Average path after launch, {label}: fund value / SPY value - 1 at month-ends after the launch month")
    L.append("")
    L.append("| months after | specialized mean | median | n | thematic mean | median | n | broad mean | median | n |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    ps, pt, pb = c["path_specialized"], c["path_thematic"], c["path_broad"]
    for k in ("1", "3", "6", "12", "24", "36", "48", "60"):
        row = [k]
        for pth in (ps, pt, pb):
            r = pth.get(k) or pth.get(int(k))
            row += [pc(r["mean"]), pc(r["median"]), str(r["n"])] if r else ["", "", ""]
        L.append("| " + " | ".join(row) + " |")
    L.append("")
    return L


def main():
    ck = load_json(os.path.join(HERE, "checks.json"))
    fit = load_json(os.path.join(HERE, "fit_results.json"))
    sc_path = os.path.join(HERE, "results.json")
    sc = load_json(sc_path) if os.path.exists(sc_path) else None
    L = ["# Tables: new specialized (sector and thematic) ETFs against SPY", "",
         "All numbers from fit_results.json (launches 2008-2019), results.json (scored launches Jan 2020 - Nov 2025) "
         "and checks.json. Written by report.py.", "", "## Launches a year (in the price data; survivors mostly)", "",
         "| year | thematic | sector | broad |", "|---|---|---|---|"]
    for y, v in ck["launches_by_year"].items():
        L.append(f"| {y} | {v.get('thematic', 0)} | {v.get('sector', 0)} | {v.get('broad', 0)} |")
    L += ["", f"Closed tickers found in older listings (US-equity by the rule): {ck['closed_candidates']} "
          f"({ck['closed_candidates_by_kind']}); with usable prices: {ck['closed_recovered']}.", ""]
    L += ["## Fit launches (2008-2019): seen before scoring", ""]
    L += [f"Theme run-up threshold X (67th percentile, frozen): {pc(fit['X_fitted'])} over SPY in the 12 months "
          f"before launch ({fit['runup_known']} known, {fit['runup_unknown']} unknown).", ""]
    L += tests_table(fit, "fit launches (context, no verdict)")
    L += context_table(fit, "fit launches")
    if sc:
        L += ["## Scored launches (Jan 2020 - Nov 2025): scored once", ""]
        L += tests_table(sc, "scored launches (the verdicts)")
        L += context_table(sc, "scored launches")
        L += ["## Famous examples (from each fund's first close in the data; no trading costs)", "",
              "| fund | first day | in sample | group | 1 yr | SPY | 3 yr | SPY | 5 yr | SPY | to Nov 30, 2026 | SPY | "
              "$2,000 became | in SPY | worst fall |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s, r in sc["famous"].items():
            if r.get("missing"):
                L.append(f"| {s} | not in the data | | | | | | | | | | | | | |")
                continue
            cells = [s, str(r["first_day"]), "yes" if r["launch_in_data"] and r["kind"] in ("specialized",)
                     else ("no (" + r["kind"] + ")" if r["kind"] != "specialized" else "no (pre-2008)"), r["group"]]
            for y in ("y1", "y3", "y5"):
                cells += [pc(r[y]["fund"], 0), pc(r[y]["spy"], 0)] if y in r else ["", ""]
            t = r["to_end"]
            cells += [pc(t["fund"], 0), pc(t["spy"], 0), usd(t["fund_2000"]), usd(t["spy_2000"]),
                      pc(r["worst_fall"], 0)]
            L.append("| " + " | ".join(cells) + " |")
        L += ["", "## $2,000 over Jan 2020 - Nov 2026", "", "| holding | $2,000 became | worst fall |", "|---|---|---|"]
        for k, v in sc["comparisons"].items():
            if k == "window":
                continue
            L.append(f"| {k} | {usd(v.get('end'))} | {pc(v.get('worst_fall'), 0) if 'worst_fall' in v else ''} |")
        er = sc.get("expense_ratios_scored") or {}
        if er:
            L += ["", "## Expense ratios today (sample, see PLAN amendment 2)", "", "| group | funds | mean | median |",
                  "|---|---|---|---|"]
            for g, v in er.items():
                L.append(f"| {g} | {v['n']} | {v['mean']:.2f}% | {v['median']:.2f}% |")
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(L) + "\n")
    print("TABLES.md written")


if __name__ == "__main__":
    main()
