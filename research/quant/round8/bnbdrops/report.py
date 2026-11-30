"""Write TABLES.md from results.json and yields.csv (after score.py --stage holdout).

Usage: python -I report.py --compact <scratch>/compact
"""
import argparse
import csv
import datetime as dt
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))


def pct(x, d=1):
    return "" if x is None or x == "" else f"{100 * float(x):+.{d}f}%"


def p_(x, d=1):
    return f"{100 * x:.{d}f}%"


def usd(x):
    return f"${x:,.0f}"


def daily_close(compact, sym):
    out = {}
    with open(os.path.join(compact, f"daily_{sym}USDT.csv")) as f:
        for r in csv.DictReader(f):
            out[dt.datetime.fromtimestamp(int(r["t"]), dt.timezone.utc).date()] = float(r["c"])
    return out


def year_return(px, y):
    ds = sorted(d for d in px if d.year == y)
    prev = [d for d in px if d.year == y - 1]
    p0 = px[max(prev)] if prev else px[ds[0]]
    return px[ds[-1]] / p0 - 1, ds[-1]


def main(compact):
    res = json.load(open(os.path.join(HERE, "results.json")))
    rows = list(csv.DictReader(open(os.path.join(HERE, "yields.csv"), encoding="utf-8")))
    bnb, btc = daily_close(compact, "BNB"), daily_close(compact, "BTC")
    L = ["# Tables (written by report.py from results.json and yields.csv)", ""]

    L += ["## 1. The airdrop yield per year (% of the BNB held; sales net of costs)", "",
          "| Year | Drops sold | Launchpool | HODLer | Megadrop | Total (sum) | Compounded | Eligible BNB (median, M) "
          "| BNB's own price change | BTC's |", "|---|---|---|---|---|---|---|---|---|---|"]
    by_drop_year = {}
    for r in rows:
        by_drop_year.setdefault(int(r["first_sale"][:4]), []).append(float(r["eligible_bnb"]))
    for y, b in res["yield_by_year"].items():
        yi = int(y)
        rb, last = year_return(bnb, yi)
        rt, _ = year_return(btc, yi)
        part = " (from Sep)" if yi == 2020 else (f" (to {last:%b %d})" if yi == 2026 else "")
        elig = by_drop_year.get(yi)
        elig_s = f"{statistics.median(elig) / 1e6:.1f}" if elig else "-"
        L.append(f"| {y}{part} | {b['drops']} | {pct(b['launchpool'])} | {pct(b['hodler'])} | {pct(b['megadrop'])} | "
                 f"**{pct(b['total'])}** | {pct(b['compound'])} | {elig_s} | {pct(rb, 0)} | {pct(rt, 0)} |")
    L.append("")

    L += ["## 2. The holds: $2,000 at the start", ""]
    names = {"bnb_drops": "BNB + airdrops (first hour)", "bnb": "BNB alone", "btc": "BTC",
             "sol_staked": "SOL staked (5%/yr)"}
    for w, blk in res["windows"].items():
        L += [f"**{w}** ({blk['start']} to {blk['end']}, {blk['btc']['months']} months)", "",
              "| Hold | Ends at | Yearly growth | Sharpe | Worst fall |", "|---|---|---|---|---|"]
        for k, nm in names.items():
            s = blk[k]
            L.append(f"| {nm} | {usd(s['end_usd'])} | {pct(s['cagr'])} | {s['sharpe']:.2f} | "
                     f"{pct(s['max_drawdown'], 0)} |")
        vb, vn = blk["vs_btc"], blk["vs_bnb"]
        L += ["", f"BNB + airdrops minus BTC: growth {pct(vb['gap_cagr'])} a year (P {vb['P_cagr']:.4f}; BTC as good "
              f"in {p_(vb['uncentred_cagr'])} of resampled histories), Sharpe {vb['gap_sharpe']:+.2f} "
              f"(P {vb['P_sharpe']:.4f}; {p_(vb['uncentred_sharpe'])}). Minus BNB alone: "
              f"{pct(vn['gap_mean_monthly'], 2)} a month (P {vn['P']:.4f}).", ""]

    L += ["## 3. The verdicts (holdout; bar P < " + f"{res['alpha']:.3f})", "",
          "| Variant | Gap in yearly growth | P | Gap in Sharpe | P | Uncentred (benchmark as good) | Passes? |",
          "|---|---|---|---|---|---|---|"]
    w = res["windows"]
    for name, blk in (("V1 BNB + airdrops vs BTC", w["holdout"]["vs_btc"]),
                      ("V3 sold at the day-1 close, vs BTC", res["v3"]["vs_btc"]),
                      ("V4 trailing-yield switch vs BTC", res["v4"]),
                      ("V5 HODLer era (Jul 2024 -) vs BTC", w["hodler_era"]["vs_btc"])):
        key = name.split()[0]
        L.append(f"| {name} | {pct(blk['gap_cagr'])} | {blk['P_cagr']:.4f} | {blk['gap_sharpe']:+.2f} | "
                 f"{blk['P_sharpe']:.4f} | {p_(blk['uncentred_cagr'])} / {p_(blk['uncentred_sharpe'])} | "
                 f"{'yes' if res['verdict'][key] else 'no'} |")
    v2 = w["holdout"]["vs_bnb"]
    L.append(f"| V2 BNB + airdrops vs BNB alone | {pct(v2['gap_mean_monthly'], 2)} a month | {v2['P']:.4f} | | | "
             f"{p_(v2['uncentred_share_benchmark_as_good'])} | {'yes' if res['verdict']['V2'] else 'no'} |")
    v4 = res["v4"]
    L += ["", f"V4: X = {v4['x_pct']}% (fit on Jan 2021 - Nov 2023); {v4['months_in_bnb']} of {len(v4['states'])} "
          f"holdout months in BNB; $2,000 -> {usd(v4['end_usd'])}; random timing P {v4['P_random_timing']:.4f} "
          f"(median random growth {pct(v4['random_timing_median_cagr'])}).", ""]
    L += ["V4 fit (discovery, Jan 2021 - Nov 2023):", "", "| X (% a year) | Sharpe | Yearly growth | Months in BNB |",
          "|---|---|---|---|"]
    for x, f in res["v4_fit"]["grid"].items():
        L.append(f"| {x} | {f['sharpe']:.2f} | {pct(f['cagr'])} | {f['months_in_bnb']} |")
    L.append("")

    rn = res["random_sale_null"]
    L += ["## 4. When to sell: first hour vs day-1 close vs a random minute of day 1 (holdout, summed yield)", "",
          f"First hour: {pct(rn['holdout_yield_first_hour'])}; day-1 close: {pct(rn['holdout_yield_day1_close'])}; "
          f"random minute: median {pct(rn['random_median'])} (10th-90th: {pct(rn['random_p10'])} to "
          f"{pct(rn['random_p90'])}). Share of {rn['draws']} random draws at least as good as the first hour: "
          f"{p_(rn['share_random_at_least_first_hour'])}; as the day-1 close: {p_(rn['share_random_at_least_day1'])}.",
          ""]

    L += ["## 5. Sensitivities (holdout, BNB + airdrops; reported, not tested)", "",
          "| Case | Yearly growth | $2,000 becomes |", "|---|---|---|"]
    h = w["holdout"]["bnb_drops"]
    L.append(f"| Main | {pct(h['cagr'])} | {usd(h['end_usd'])} |")
    for k, s in res["sensitivities"].items():
        extra = f" ({s['sales_under_5usd']} of {s['sales']} sales under $5)" if "sales" in s else ""
        L.append(f"| {k}{extra} | {pct(s['holdout_cagr'])} | {usd(s['end_usd'])} |")
    L.append("")

    srt = sorted(rows, key=lambda r: float(r["yield_pct_of_bnb"]), reverse=True)
    L += ["## 6. The biggest and smallest drops (% of BNB's price, net, first-hour rule)", "",
          "| Drop | Program | First sale | $ per BNB held | % of BNB | % if sold at day-1 close |",
          "|---|---|---|---|---|---|"]
    for r in srt[:10] + srt[-10:]:
        d1 = r["yield_pct_day1_close"]
        L.append(f"| {r['token']} ({r['round']}) | {r['program']} | {r['first_sale']} | "
                 f"${float(r['usd_per_bnb_net']):.2f} | {float(r['yield_pct_of_bnb']):.3f}% | "
                 f"{float(d1):.3f}% |" if d1 != "" else f"| {r['token']} | {r['program']} | {r['first_sale']} | "
                 f"${float(r['usd_per_bnb_net']):.2f} | {float(r['yield_pct_of_bnb']):.3f}% | |")
    L += ["", "## 7. By program (all years)", "", "| Program | Drops | Median % of BNB per drop | Sum |",
          "|---|---|---|---|"]
    for p in ("launchpool", "hodler", "megadrop"):
        ys = [float(r["yield_pct_of_bnb"]) for r in rows if r["program"] == p]
        L.append(f"| {p} | {len(ys)} | {statistics.median(ys):.3f}% | {sum(ys):.1f}% |")
    if res.get("missing_market"):
        L += ["", "Drops with no Binance spot market (counted as 0): " + ", ".join(res["missing_market"])]
    with open(os.path.join(HERE, "TABLES.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(x for x in L if x is not None) + "\n")
    print("wrote TABLES.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--compact", required=True)
    main(ap.parse_args().compact)
