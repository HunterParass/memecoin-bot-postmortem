"""Make TABLES.md from results.json and train_results.json. Run: /home/user/ClaudeBot/.venv/bin/python -I report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def pc(x, d=1):
    return "-" if x is None else f"{x * 100:+.{d}f}%"


def usd(x):
    return "-" if x is None else f"${x:,.0f}"


def row(r, key=None):
    t = f"| {r['name']} | {usd(r['end_2000'])} | {pc(r['cagr'])} | {r['vol'] * 100:.0f}% | {r['sharpe']:.2f} | " \
        f"{pc(r['max_dd'], 0)} | {pc(r['worst_day'], 0)} ({r['worst_day_date']}) | " \
        f"{pc(r['worst_month'], 0)} ({r['worst_month_date']}) |"
    t += f" {r['time_in'] * 100:.0f}% | {r['switches_per_year']:.1f} |" if "time_in" in r else " - | - |"
    return t


HEAD = ("| Strategy | $2,000 became | Yearly | Volatility | Sharpe | Worst fall | Worst day | Worst month | "
        "Time in fund | Switches a year |\n|---|---|---|---|---|---|---|---|---|---|")


def main():
    r = json.load(open(os.path.join(HERE, "results.json")))
    tr = json.load(open(os.path.join(HERE, "train_results.json")))
    L = []
    w = r["window"]
    L.append("# Short-VIX study: all tables\n")
    L.append(f"Scored years: base close {w['base']} to {w['end']} ({w['days']} trading days, {w['months']} months). "
             f"Costs: 0.15% a side for the VIX funds, 0.06% for SPY. Bar: P < {r['level']:.4f} (k = 4). Frozen: "
             f"c = {r['frozen']['c_H3']:.2f}; sleeve rule {r['frozen']['sleeve_rule']}.\n")

    L.append("## 1. The four tests (2017 - Nov 2026)\n")
    L.append(HEAD)
    for k in ["SPY", "H1", "H2", "H3", "H4"]:
        L.append(row(r["rows"][k]))
    L.append("\n| Test | Beat on return? (vs) | P return | Sharpe vs SPY | P Sharpe | P random timing "
             "(random median / 95th Sharpe) | Verdict |\n|---|---|---|---|---|---|---|")
    for k, t in r["tests"].items():
        vs = "SPY" if t["w_mix"] >= 0.999 else f"{t['w_mix'] * 100:.0f}% SPY mix ({pc(t['mix_cagr'])})"
        rand = (f"{t['p_rand']:.3f} ({t['rand_sharpe_median']:.2f} / {t['rand_sharpe_p95']:.2f})"
                if "p_rand" in t else "-")
        L.append(f"| {r['rows'][k]['name']} | {pc(t['d_return'])} a year ({vs}) | {t['p_return']:.3f} | "
                 f"{t['d_sharpe']:+.2f} | {t['p_sharpe']:.3f} | {rand} | **{t['verdict']}** |")

    L.append("\n## 2. The blowup days and months\n")
    L.append("| Strategy | Feb 5, 2018 | Feb 6, 2018 | Feb 1-9, 2018 | Feb 2018 | Feb 20 - Mar 31, 2020 | Mar 2020 | "
             "Aug 5, 2024 | Aug 1-9, 2024 | Apr 1-10, 2025 |\n|---|---|---|---|---|---|---|---|---|---|")
    for k in ["SPY", "H1", "H2", "H3", "H4"]:
        x = r["rows"][k]
        L.append(f"| {x['name']} | {pc(x['day_2018-02-05'], 0)} | {pc(x['day_2018-02-06'], 0)} | "
                 f"{pc(x['win_feb2018'], 0)} | {pc(x['month_2018-02'], 0)} | {pc(x['win_mar2020'], 0)} | "
                 f"{pc(x['month_2020-03'], 0)} | {pc(x['day_2024-08-05'], 0)} | {pc(x['win_aug2024'], 0)} | "
                 f"{pc(x['win_apr2025'], 0)} |")
    pr = r["premium"]["ratio_on"]
    L.append("\nVIX / VIX3M at the close (the signal; the trade follows at the next close): "
             + "; ".join(f"{d} {v:.3f}" for d, v in pr.items()) + ".\n")

    L.append("## 3. Every blowup episode (SVXY closes 10% or more down; days < 10 trading days apart grouped)\n")
    L.append("| Episode | Blowup days | SVXY worst day | SVXY over the episode | H2 | H3 | H4 (10% sleeve) | "
             "F1 < F2 |\n|---|---|---|---|---|---|---|---|")
    for e in r["blowups"]:
        span = e["first"] if e["first"] == e["last"] else f"{e['first']} to {e['last']}"
        cells = [f"{e['rules'][k]['status']} ({pc(e['rules'][k]['return'], 0)})" for k in ["H2", "H3", "H4", "F1<F2"]]
        L.append(f"| {span} | {e['blowup_days']} | {pc(e['worst_day'], 0)} | {pc(e['fund_return'], 0)} | "
                 + " | ".join(cells) + " |")
    L.append("\nCounts (dodged / partly caught / caught): " + "; ".join(
        f"{k} {v['dodged']} / {v['partly caught']} / {v['caught']}" for k, v in r["blowup_counts"].items()) + ".\n")

    g = r["gap_risk"]
    L.append("## 4. Gap risk (SVXY's open against the previous close)\n")
    L.append("| Date | Gap at the open | Close to close | H2 in? | H3 in? |\n|---|---|---|---|---|")
    for x in g["worst_gaps"]:
        L.append(f"| {x['date']} | {pc(x['gap'], 0)} | {pc(x['close_to_close'], 0)} | {'yes' if x['H2_in'] else 'no'} "
                 f"| {'yes' if x['H3_in'] else 'no'} |")
    L.append(f"\nDays with a gap worse than -5%: {g['share_days_gap_below_-5pct'] * 100:.1f}% of days.")
    for k in ["H2", "H3"]:
        x = g[k]
        L.append(f"- **{k}:** in on {x['blowup_days_in']} of {x['blowup_days_total']} blowup days; on "
                 f"{x['blowup_days_in_signal_already_out']} of them the signal had already turned at the close before "
                 f"(the one-day lag), on {x['blowup_days_in_no_warning']} there was no warning at all. Worst gap while "
                 f"in: {pc(x['worst_gap_while_in'], 0)}. Worst days while in: "
                 + ", ".join(f"{d['date']} {pc(d['svxy'], 0)}" for d in x["worst_days_while_in"]) + ".")

    L.append("\n## 5. Calendar years\n")
    keys = [("rows", k) for k in ["SPY", "H1", "H2", "H3", "H4"]] + [("reported", k) for k in ["F1<F2", "sim_always",
                                                                                                "sim_H2"]]
    years = sorted(r["rows"]["SPY"]["years"])
    L.append("| Strategy | " + " | ".join(str(y) for y in years) + " |\n|---|" + "---|" * len(years))
    for sec, k in keys:
        x = r[sec][k]
        L.append(f"| {x['name']} | " + " | ".join(pc(x["years"].get(str(y), x["years"].get(y)), 0) for y in years)
                 + " |")

    L.append("\n## 6. Reported only (no verdict)\n")
    L.append(HEAD)
    for k, x in r["reported"].items():
        L.append(row(x))
    rp = r["reported"]
    L.append("\n**The simulated -1x rows are far too kind.** SHORTVOL is valued on a 3:45-4:00 pm average, so "
             "it misses the VIX futures spike after 4:00 pm on Feb 5, 2018 (simulated Feb 5 and 6: -30% and -1%; "
             "the real -1x SVXY: -32% and -83%; XIV lost about 96% and was closed). It also ran about 12 points a "
             "year above the real SVXY in 2011-2016 and above the real -1x SVIX in Apr 2022 - Nov 2026 "
             f"({pc(rp['sim_since_apr2022']['cagr'])} against {pc(rp['SVIX_always']['cagr'])} a year). The "
             "same-close rows need the signal minutes before the 4:00 pm close (the VIX closes at 4:15 pm): an "
             "upper bound, seen after the single run.")

    p = r["premium"]
    L.append("\n## 7. The premium, described\n")
    L.append(f"- VIX below VIX3M (contango): {p['share_days_vix_below_vix3m_fit_2011_2016'] * 100:.0f}% of days in "
             f"Oct 2011 - 2016, {p['share_days_vix_below_vix3m_scored'] * 100:.0f}% in 2017 - Nov 2026; "
             f"VIX/VIX3M below {r['frozen']['c_H3']:.2f}: {p['share_days_ratio_below_c3_scored'] * 100:.0f}%.")
    L.append(f"- Front future below the second: {p['share_days_f1_below_f2_scored'] * 100:.0f}% of scored days. "
             f"The second future above the front by {p['mean_f2_over_f1_scored'] * 100:.1f}% on average "
             f"(median {p['median_f2_over_f1_scored'] * 100:.1f}%; 2013-2016: "
             f"{p['mean_f2_over_f1_2013_2016'] * 100:.1f}%): about the roll a short earns in a month when nothing "
             "happens.\n")

    L.append("## 8. Comparison (Yahoo closes)\n")
    c = r["comparison"]
    L.append("| Holding | From | $2,000 became | Yearly | Worst fall |\n|---|---|---|---|---|")
    L.append(f"| BTC | {c['BTC-USD']['base']} | {usd(c['BTC-USD']['end_2000'])} | {pc(c['BTC-USD']['cagr'])} | "
             f"{pc(c['BTC-USD']['max_dd'], 0)} |")
    L.append(f"| SPY | {c['BTC-USD']['base']} | {usd(r['rows']['SPY']['end_2000'])} | {pc(r['rows']['SPY']['cagr'])} | "
             f"{pc(r['rows']['SPY']['max_dd'], 0)} |")
    L.append(f"| SOL | {c['SOL-USD']['base']} | {usd(c['SOL-USD']['end_2000'])} | {pc(c['SOL-USD']['cagr'])} | "
             f"{pc(c['SOL-USD']['max_dd'], 0)} |")
    L.append(f"| SOL staked (~5% a year added) | {c['SOL-USD']['base']} | {usd(c['SOL_staked_5pct']['end_2000'])} | "
             f"{pc(c['SOL_staked_5pct']['cagr'])} | - |")
    for k in ["SPY", "H1", "H2", "H3", "H4"]:
        x = c[f"{k}_since_may2020"]
        L.append(f"| {r['rows'][k]['name']} | {c['SOL-USD']['base']} | {usd(x['end_2000'])} | {pc(x['cagr'])} | "
                 f"{pc(x['max_dd'], 0)} |")

    L.append("\n## 9. The fit years (choices made here, then frozen)\n")
    v = tr["validation"]
    L.append(f"Simulation check, Oct 5, 2011 - Dec 30, 2016: weekly correlation {v['weekly_corr']:.3f}, yearly "
             f"growth {pc(v['cagr_sim'])} simulated vs {pc(v['cagr_real'])} real: **failed** the 3-point rule, so "
             f"the fit used the real SVXY only (base close {tr['fit_base_used']}). By year (sim / real): "
             + "; ".join(f"{y} {pc(b['sim'], 0)} / {pc(b['real'], 0)}" for y, b in v["by_year"].items()) + ".\n")
    L.append(HEAD)
    for k, x in tr["fit"].items():
        x = dict(x)
        x["name"] = k
        L.append(row(x))
    L.append("\nFit blowup counts (dodged / partly / caught): " + "; ".join(
        f"{k} {b['dodged']} / {b['partly caught']} / {b['caught']}" for k, b in tr["blowup_counts"].items()) + ".")
    s = r["sanity"]
    L.append(f"\nData sanity on the scored days: SVXY days beyond +-30%: {s['svxy_days_over_30pct']}; SVXY on its "
             f"split days: {s['svxy_on_split_days']}; SHORTVOL days missing: {s['shortvol_days_missing']}.")
    with open(os.path.join(HERE, "TABLES.md"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
