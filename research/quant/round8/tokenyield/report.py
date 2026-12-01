"""Step 7: TABLES.md from results_fit.json, results_scored.json, signals_*.csv and picks_*.csv.

  python -I report.py
"""
import csv
import json
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE  # noqa: E402
from engine import block_boot_mean_p  # noqa: E402

NAMES = {"T1": "T1 top 5 by 90-day yield / market value", "T2": "T2 top 10 by 90-day yield / market value",
         "T3": "T3 top 5 by 90-day yield / fully diluted value", "T4": "T4 5 lowest net supply growth",
         "T5": "T5 top 5 by combined score", "T1_y30": "T1 with a 30-day window", "T1_y365": "T1 with a 365-day "
         "window", "T3_top10": "T3 with top 10", "T4_top10": "T4 with 10", "T5_top10": "T5 with top 10"}


def pct(x, d=1):
    return f"{100 * x:+.{d}f}%"


def p(x):
    return "<0.0001" if x < 0.0001 else f"{x:.4f}"


def main_table(res):
    out = ["| Rule | $2,000 became | a year | Sharpe | worst fall | turnover a month | coins held | P vs BTC "
           "(return / Sharpe) | P vs basket (return / Sharpe) | random portfolios ending as well or better | "
           "P vs random | passes? |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in ("T1", "T2", "T3", "T4", "T5"):
        s = res["rules"][k]
        r = s["vs_random"]
        out.append(f"| {NAMES[k]} | ${s['dollars_2000']:,.0f} | {pct(s['yearly'])} | {s['sharpe']:.2f} | "
                   f"{pct(s['max_dd'], 0)} | {100 * s['turnover']:.0f}% | {s['held_mean']:.1f} | "
                   f"{p(s['vs_btc']['p_return'])} / {p(s['vs_btc']['p_sharpe'])} | "
                   f"{p(s['vs_basket']['p_return'])} / {p(s['vs_basket']['p_sharpe'])} | "
                   f"{100 * r['uncentred_share_at_least_as_good']:.1f}% | {p(r['p_centred'])} | "
                   f"{'YES' if s['passes'] else 'no'} |")
    for k, lab in (("basket", "Equal-weight basket of the pool"), ("BTC", "Holding BTC"), ("SOL", "Holding SOL")):
        s = res[k]
        turn = f"{100 * s['turnover']:.0f}%" if "turnover" in s else ""
        out.append(f"| {lab} | ${s['dollars_2000']:,.0f} | {pct(s['yearly'])} | {s['sharpe']:.2f} | "
                   f"{pct(s['max_dd'], 0)} | {turn} | | | | | | |")
    return out


def context_table(res):
    out = ["| Variant (context only) | $2,000 became | a year | Sharpe | worst fall | P vs basket (return) |",
           "|---|---|---|---|---|---|"]
    for k in ("T1_y30", "T1_y365", "T3_top10", "T4_top10", "T5_top10"):
        s = res["rules"][k]
        out.append(f"| {NAMES[k]} | ${s['dollars_2000']:,.0f} | {pct(s['yearly'])} | {s['sharpe']:.2f} | "
                   f"{pct(s['max_dd'], 0)} | {p(s['vs_basket']['p_return'])} |")
    out += ["", "| Rule | as tested | trading one day later | double costs | adding the trailing yield as cash "
            "(generous) |", "|---|---|---|---|---|"]
    for k in ("T1", "T2", "T3", "T4", "T5"):
        s = res["rules"][k]
        out.append(f"| {k} | ${2000 * s['end_value']:,.0f} | ${2000 * res['lag1_end'][k]:,.0f} | "
                   f"${2000 * s['double_costs_end']:,.0f} | ${2000 * s['generous_income_end']:,.0f} |")
    return out


def calendar(res):
    ys = sorted({y for s in [res["BTC"]] for y in s["calendar"]})
    out = ["| | " + " | ".join(str(y) for y in ys) + " |", "|---|" + "---|" * len(ys)]
    rows = [(k, res["rules"][k]) for k in ("T1", "T2", "T3", "T4", "T5")]
    rows += [("basket", res["basket"]), ("BTC", res["BTC"]), ("SOL", res["SOL"])]
    for k, s in rows:
        out.append(f"| {k} | " + " | ".join(pct(s["calendar"].get(str(y), s["calendar"].get(y, 0)))
                                           for y in ys) + " |")
    return out


def yield_table(period):
    rows = list(csv.DictReader(open(HERE / f"signals_{period}.csv")))
    picks = list(csv.DictReader(open(HERE / f"picks_{period}.csv")))
    held = defaultdict(lambda: defaultdict(int))
    for r in picks:
        for s in r["held"].split():
            held[s][r["test"]] += 1
    by = defaultdict(list)
    for r in rows:
        by[r["symbol"]].append(r)
    out = ["| Token | months in pool | months paying (90-day yield > 0) | median yield when paying | highest | "
           "median supply growth a year | months held T1 / T2 / T3 / T4 / T5 |", "|---|---|---|---|---|---|---|"]
    order = sorted(by, key=lambda s: -statistics.median([float(r["y90"]) for r in by[s]]))
    for s in order:
        y = [float(r["y90"]) for r in by[s]]
        pos = [v for v in y if v > 0]
        g = statistics.median(float(r["supply_growth"]) for r in by[s])
        h = held[s]
        out.append(f"| {s} | {len(y)} | {len(pos)} | {pct(statistics.median(pos)) if pos else '-'} | "
                   f"{pct(max(pos)) if pos else '-'} | {pct(g, 0)} | "
                   f"{h['T1']} / {h['T2']} / {h['T3']} / {h['T4']} / {h['T5']} |")
    return out


def spread_table(res):
    out = ["| Month starting | pool | zero-yield tokens | top 5 by yield | zero-yield tokens' average | spread | "
           "rank correlation |", "|---|---|---|---|---|---|---|"]
    for m in res["spread"]["months"]:
        out.append(f"| {m['month']} | {m['n_pool']} | {m['n_zero']} | {pct(m['top5'])} | {pct(m['zero_yield'])} | "
                   f"{pct(m['spread'])} | {m['ic']:+.2f} |")
    s = res["spread"]
    sp = [m["spread"] for m in res["spread"]["months"] if m["spread"] == m["spread"]]
    ic = [m["ic"] for m in res["spread"]["months"] if m["ic"] == m["ic"]]
    p_sp = block_boot_mean_p(sp, block=3)[0]
    p_ic = block_boot_mean_p(ic, block=3)[0]
    out.append(f"\nMean monthly spread {pct(s['mean_spread'])}, positive in {100 * s['share_positive']:.0f}% of "
               f"months (block-bootstrap P {p(p_sp)}); mean rank correlation {s['mean_ic']:+.3f}, positive in "
               f"{100 * s['share_ic_positive']:.0f}% of months (P {p(p_ic)}). Gross of costs; context only, not "
               f"part of the bar.")
    return out


def main():
    out = ["# Holder yield: tables (generated by report.py)", ""]
    for period in ("scored", "fit"):
        try:
            res = json.loads((HERE / f"results_{period}.json").read_text())
        except OSError:
            continue
        title = "Scored months (Dec 2024 - Nov 2026, run once)" if period == "scored" else \
            f"Fitting months ({res['first_month']} - {res['last_month']}; reported only, nothing tuned)"
        ps = res["pool_sizes"]
        out += [f"## {title}", "",
                f"{res['n_months']} monthly rebalances. Pool size min/median/max: {min(ps)}/"
                f"{statistics.median(ps):.0f}/{max(ps)}; tokens with a positive 90-day yield: "
                f"{min(res['positive_y90'])}/{statistics.median(res['positive_y90']):.0f}/{max(res['positive_y90'])}.",
                "", *main_table(res), "", "### Context variants and robustness", "", *context_table(res), "",
                "### Calendar years (price return after costs; partial years at the ends)", "", *calendar(res), "",
                "### Which tokens paid holders, and how much (90-day holders revenue x 365/90 over market value)", "",
                *yield_table(period), "", "### The factor's spread, month by month", "", *spread_table(res), ""]
    (HERE / "TABLES.md").write_text("\n".join(out) + "\n")
    print("wrote TABLES.md")


if __name__ == "__main__":
    main()
