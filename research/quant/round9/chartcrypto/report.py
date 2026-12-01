"""Make TABLES.md from fit_results.json and results.json. Usage: python -I report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = {"HS": "Head-and-shoulders (top)", "IHS": "Inverse head-and-shoulders", "BTOP": "Broadening top",
         "BBOT": "Broadening bottom", "TTOP": "Triangle top", "TBOT": "Triangle bottom", "RTOP": "Rectangle top",
         "RBOT": "Rectangle bottom", "DTOP": "Double top", "DBOT": "Double bottom"}


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def p3(x):
    return "-" if x is None else (f"{x:.4f}" if x < 0.001 else f"{x:.3f}")


def money(x):
    return "-" if x is None else f"${x:,.0f}"


def counts_table(fit, res, f):
    L = ["| Pattern | Fit: count | per coin-year | Scored: count | per coin-year |", "|---|---|---|---|---|"]
    for k, nm in NAMES.items():
        a = fit["pattern_stats"][f]["patterns"][k]
        b = res["pattern_stats"][f]["patterns"][k]
        L.append(f"| {nm} ({k}) | {a['count']:,} | {a['per_coin_year']:.2f} | {b['count']:,} | "
                 f"{b['per_coin_year']:.2f} |")
    return L


def ks_table(r, f):
    L = ["| Pattern | n | KS D | P (paper's asymptotic) | P (random member bars) | Q (deciles) | P (Q) | mean z | "
         "sd z |", "|---|---|---|---|---|---|---|---|---|"]
    for k in NAMES:
        v = r["pattern_stats"][f]["patterns"][k]
        if "ks_D" not in v:
            L.append(f"| {k} | {v['count']} | - | - | - | - | - | - | - |")
            continue
        L.append(f"| {k} | {v['n']:,} | {v['ks_D']:.3f} | {p3(v['p_ks'])} | {p3(v.get('p_ks_empirical'))} | "
                 f"{v['Q']:.1f} | {p3(v['p_q'])} | {v['mean_z']:+.3f} | {v['sd_z']:.2f} |")
    return L


def path_table(r, f):
    hz = "bars" if f == "4h" else "days"
    L = ["| Pattern | textbook says | after 1 day | 3 days | 5 days | 10 days | minus basket (10 d) | share of random "
         "sets lower (1/3/5/10 d) |", "|---|---|---|---|---|---|---|---|"]
    says = {"HS": "down", "IHS": "up", "DTOP": "down", "DBOT": "up"}
    for k in NAMES:
        v = r["pattern_stats"][f]["patterns"][k]["path"]
        if not v:
            continue
        cells = [pct(v[h]["mean"], 2) if h in v else "-" for h in ("1", "3", "5", "10")]
        mb = pct(v["10"]["mean_minus_basket"], 2) if "10" in v else "-"
        rs = "/".join(f"{v[h]['pct_of_random_sets_below']:.2f}" if h in v else "-" for h in ("1", "3", "5", "10"))
        L.append(f"| {k} | {says.get(k, 'breakout')} | {' | '.join(cells)} | {mb} | {rs} |")
    rd = r["pattern_stats"][f]["patterns"]["HS"]["path"]
    L.append(f"| *Random member {hz}* | | " + " | ".join(pct(rd[h]["random_days_mean"], 2) if h in rd else "-"
                                                      for h in ("1", "3", "5", "10")) + " | | |")
    return L


def tests_table(res, fit):
    L = ["| Test | H (days) | Trades | Hit rate | Avg net trade | $2,000 became | Random entries: median "
         "(5-95%) | Worst fall | P vs basket (centred / uncentred) | P vs BTC | P vs random | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for tid, t in res["tests"].items():
        s = t["scored"]
        p = s["p"]
        L.append(f"| {tid} {t['name']} | {t['frozen_H_days']} | {s['trades']:,} | {100 * s['hit_rate']:.0f}% | "
                 f"{pct(s['avg_net_trade'], 2)} | {money(s['end_value_2000'])} | "
                 f"{money(p['random']['median_end_2000'])} "
                 f"({money(p['random']['q05_end_2000'])}-{money(p['random']['q95_end_2000'])}) | "
                 f"{pct(s['max_dd'], 0)} | {p3(p['basket']['p_centred'])} / {p3(p['basket']['p_uncentred'])} | "
                 f"{p3(p['BTC']['p_centred'])} / {p3(p['BTC']['p_uncentred'])} | {p3(p['random']['p'])} | "
                 f"**{s['verdict']}** |")
    return L


def fit_tests_table(fit):
    L = ["| Test | Avg net trade at H = 1 / 3 / 5 / 10 days | Chosen H | Trades | $2,000 became | P vs basket | "
         "P vs BTC | P vs random |", "|---|---|---|---|---|---|---|---|"]
    for tid, t in fit["tests"].items():
        c = t["chosen"]
        hs = " / ".join(pct(t["by_H"][str(h)]["avg_net_trade"], 2) for h in (1, 3, 5, 10))
        L.append(f"| {tid} {t['name']} | {hs} | {t['chosen_H_days']} | {c['trades']:,} | {money(c['end_value_2000'])} |"
                 f" {p3(c['p']['basket']['p'])} | {p3(c['p']['BTC']['p'])} | {p3(c['p']['random']['p'])} |")
    return L


def sens_table(res):
    L = ["| Test | Frozen | Zero costs | Borrow 0% | Borrow 25% | Long side only | Other H (not chosen): end value |",
         "|---|---|---|---|---|---|---|"]
    for tid, t in res["tests"].items():
        s = t["sensitivities"]
        oth = ", ".join(f"H={h}: {money(v['end_value_2000'])}" for h, v in t["other_H_not_chosen"].items())
        L.append(f"| {tid} | {money(t['scored']['end_value_2000'])} | {money(s['zero_costs']['end_value_2000'])} | "
                 f"{money(s['borrow_0']['end_value_2000'])} | {money(s['borrow_25']['end_value_2000'])} | "
                 f"{money(s['long_only']['end_value_2000'])} ({s['long_only']['trades']} trades) | {oth} |")
    return L


def bench_table(res):
    b = res["benchmarks"]
    L = ["| Holding | $2,000 became | Growth a year | Worst fall |", "|---|---|---|---|"]
    for k, nm in (("BTC", "BTC"), ("ETH", "ETH"), ("SOL", "SOL"), ("SOL_staked", "SOL staked (+5% a year)"),
                  ("basket", "Equal-weight basket of the ~50 members")):
        v = b[k]
        L.append(f"| {nm} | {money(v['end_value_2000'])} | {pct(v['cagr'])} | {pct(v['max_dd'], 0)} |")
    tb = b.get("tbills") or {}
    rate = tb.get("avg_rate")
    rate_s = "-" if rate is None else f"{rate:.2f}% average rate"
    L.append(f"| T-bills (13-week, Treasury) | {money(tb.get('end_value_2000'))} | {rate_s} | 0% |")
    return L


def main():
    fit = json.load(open(os.path.join(HERE, "fit_results.json")))
    res = json.load(open(os.path.join(HERE, "results.json")))
    L = ["# Tables: chart patterns on crypto (made by report.py from fit_results.json and results.json)", "",
         f"Fit period {fit['period'][0]} to {fit['period'][1]}; "
         f"scored period {res['period'][0]} to {res['period'][1]}.",
         f"Code unchanged since frozen.json: {res.get('code_matches_frozen')}.", ""]
    for f, lab in (("1d", "daily candles"), ("4h", "4-hour candles")):
        L += [f"## How often each pattern appears ({lab})", ""] + counts_table(fit, res, f) + [""]
        for r, per in ((fit, "fit"), (res, "scored")):
            ps = r["pattern_stats"][f]
            L += [f"### The paper's test, {per} period ({lab}): one-bar return after the pattern vs all member bars",
                  "", f"Unconditional sample: {ps['n_uncond']:,} member bars; {ps['coin_years']:.0f} coin-years; "
                  f"{ps['extrema_per_window']:.2f} extrema per 38-bar window.", ""] + ks_table(r, f) + [""]
            L += [f"### Average path after the pattern, {per} period ({lab}; from the close it is seen)", ""]
            L += path_table(r, f) + [""]
    L += ["## The five frozen tests on the scored period (run once)", ""] + tests_table(res, fit) + [""]
    L += ["## The same tests on the fit period (H chosen here; no verdict)", ""] + fit_tests_table(fit) + [""]
    L += ["## Sensitivities on the scored period (no verdict)", ""] + sens_table(res) + [""]
    L += ["## Holding over the scored period", ""] + bench_table(res) + [""]
    L += ["## The paper's printed bandwidth rule on the real fit-period windows (diagnostic)", "",
          "```", json.dumps(fit.get("cv_diagnostic"), indent=1), "```", ""]
    L += ["## Bandwidth sensitivity (fit period): counts and KS P at h = 1.0 and 2.0 bars", "",
          "| Setting | " + " | ".join(NAMES) + " |", "|---|" + "---|" * len(NAMES)]
    for key, v in fit.get("bandwidth_sensitivity", {}).items():
        L.append(f"| {key} | " + " | ".join(f"{v[k]['count']} (P {p3(v[k]['p_ks'])})" for k in NAMES) + " |")
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(L) + "\n")
    print("TABLES.md written")


if __name__ == "__main__":
    main()
