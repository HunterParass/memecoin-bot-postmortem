"""Make TABLES.md from results.json, train_b.json and facts_a.json. Usage: python -I report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def pc(x, d=1):
    return "-" if x is None else f"{100 * x:.{d}f}%"


def usd(x):
    return "-" if x is None else f"${x:,.0f}"


def c_table(block, title):
    L = [f"### {title}", "",
         "| Variant | Fund | Months | CAGR | Over T-bills a year | $2,000 became | T-bills | SPY CAGR | SPY $2,000 | "
         "Same-risk SPY/T-bill mix | Vol | Sharpe | Beta to SPY | Worst month | Worst fall (daily) | P | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v, c in block.items():
        verdict = "beats T-bills" if c["passes"] else "no evidence"
        L.append(f"| {v} | {c['ticker']} | {c['months']} ({c['first_month']} - {c['last_month']}) | {pct(c['cagr'])} | "
                 f"{pct(c['excess_per_year'], 2)} | {usd(c['end_2000'])} | {usd(c['tbill_end_2000'])} | "
                 f"{pct(c['spy']['cagr'])} | {usd(c['spy']['end_2000'])} | {usd(c['mix']['end_2000'])} "
                 f"(w {c['mix_w']:.2f}) | {pc(c['vol'])} | {c['sharpe']:.2f} | {c['beta']:.2f} | "
                 f"{pct(c['worst_month'])} {c['worst_month_key']} ({usd(c['worst_month_dollars'])}) | "
                 f"{pct(c['worst_dd_daily'])} ({usd(c['worst_dd_dollars'])}) | {c['P_boot']:.4f} | {verdict} |")
    notes = [f"{c['ticker']}: SPY (and beta, the mix) from {c['spy']['from']} only; the fund over those same months: "
             f"{pct(c['spy']['fund_cagr_same_months'])} a year, $2,000 -> {usd(c['spy']['fund_end_2000_same_months'])}."
             for c in block.values() if c["spy"]["from"] != c["first_month"]]
    return L + [""] + notes + ([""] if notes else [])


def main():
    r = json.load(open(os.path.join(HERE, "results.json")))
    tb = json.load(open(os.path.join(HERE, "train_b.json")))
    fa = json.load(open(os.path.join(HERE, "facts_a.json")))
    L = ["# Merger and SPAC arbitrage: tables", "",
         f"Made by report.py from results.json, train_b.json and facts_a.json. Bar: mean monthly return over T-bills "
         f"above zero with P < {r['level']:.3f} (k = {r['k']}), circular block bootstrap over months (6-month blocks, "
         "10,000 resamples). $2,000 end values for funds are after a 0.1% cost in and out.", "",
         "## C: the merger-arbitrage funds", ""]
    L += c_table(r["C"], "Whole history (the scored test)")
    L += c_table({k: {**v, "passes": False} for k, v in r["C_2019"].items()},
                 "2019 - Nov 2026 (shown, no verdict; ARB from Jun 2020)")
    L += c_table({k: {**v, "passes": False} for k, v in r["extra"].items()}, "Other funds (shown, no verdict)")
    L += ["### Falls in the bad spells (worst drop inside each window, daily)", "",
          "| Fund | 2008 (Oct 2007 - Jun 2009) | 2020 (Feb - Mar) | 2022 |", "|---|---|---|---|"]
    for v, c in {**r["C"], **{k: v for k, v in r["extra"].items() if not k.endswith("_2019")}}.items():
        f = c["falls"]
        L.append(f"| {c['ticker']} | {pct(f['2008'])} | {pct(f['2020'])} | {pct(f['2022'])} |")
    L += ["", "### Year by year: the fund, T-bills and SPY", ""]
    for v in ("C1", "C4"):
        c = r["C"][v]
        L += [f"**{c['ticker']}**", "", "| Year | Fund | T-bills | SPY |", "|---|---|---|---|"]
        for y, x in c["years"].items():
            L.append(f"| {y} | {pct(x['fund'])} | {pct(x['tbill'])} | {pct(x['spy'])} |")
        L.append("")
    L += ["### Holding BTC and SOL over the same months (context)", "", "| Over the months of | BTC | SOL |",
          "|---|---|---|"]
    for v, ctx in r["context"].items():
        cells = []
        for a in ("BTC-USD", "SOL-USD"):
            x = ctx.get(a)
            cells.append("-" if not x else f"{pct(x['cagr'])} a year, $2,000 -> {usd(x['end_2000'])} "
                                           f"(from {x['first_month']})")
        L.append(f"| {r['C'][v]['ticker']} | {cells[0]} | {cells[1]} |")
    ex = json.load(open(os.path.join(HERE, "extra.json")))
    L += ["", "### Added after the scored run (descriptive): excess over T-bills by era, and a distribution repair", "",
          "| Fund | Era | Fund a year | T-bills a year | Over T-bills a year | P (no verdict) |",
          "|---|---|---|---|---|---|"]
    for t, eras in ex["eras"].items():
        for era, v in eras.items():
            L.append(f"| {t} | {era} | {pct(v['cagr'])} | {pct(v['tbill'])} | {pct(v['excess_per_year'], 2)} | "
                     f"{v['P_boot']:.4f} |")
    L += ["", "Yahoo misses some year-end distributions (a December one-day drop of more than 2% with no dividend "
          "recorded). Treating those days as distributions:", "",
          "| Fund | Days treated | Over T-bills a year | P |", "|---|---|---|---|"]
    for t, v in ex["distribution_repair"].items():
        days = ", ".join(v["days"][:4]) + ("..." if len(v["days"]) > 4 else "")
        L.append(f"| {t} | {len(v['days'])} ({days}) | {pct(v['excess_per_year'], 2)} | {v['P_boot']:.4f} |")
    L += ["", "Holding over the same windows ($2,000 became):", "",
          "| Window | SPY | BTC | SOL | SOL staked ~5% | MNA | MERFX | BIL (T-bill ETF) |",
          "|---|---|---|---|---|---|---|---|"]
    for w, h in ex["hold"].items():
        cell = [usd(h[t]["end_2000"]) if h.get(t) else "-"
                for t in ("SPY", "BTC-USD", "SOL-USD", "SOL staked ~5%", "MNA", "MERFX", "BIL")]
        L.append(f"| {w} | " + " | ".join(cell) + " |")
    # B
    L += ["", "## B: SPAC trust arbitrage", "", "### Coverage: the SPAC universe and the SPACs with prices", "",
          "| IPO year | SPACs | merged (8-K 5.06) | still pending | liquidated / other | usable (Yahoo prices) |",
          "|---|---|---|---|---|---|"]
    for y, c in sorted(tb["coverage_by_ipo_year"].items()):
        L.append(f"| {y} | {c['spacs']} | {c['merged']} | {c['pending']} | {c['other']} | {c['usable']} |")
    L += ["", "### Fit (entries 2018-2020): choosing Y", "",
          "| Y | Trades | Months | Mean monthly excess | t | Redeemed / sold / open | Mean discount at entry |",
          "|---|---|---|---|---|---|---|"]
    for y, g in tb["grid"].items():
        if not g.get("trades"):
            L.append(f"| {float(y):.1%} | 0 | | | | | |")
            continue
        L.append(f"| {float(y):.1%} | {g['trades']} | {g['months']} | {pct(g['mean_month_excess'], 3)} | {g['t']:.2f} "
                 f"| {g['redeemed']} / {g['sold']} / {g['open']} | {pc(g['mean_discount'], 2)} |")
    L.append(f"\nChosen: Y = {tb['chosen_Y']}.\n")
    b = r["B1"]
    L += ["### B1 scored (entries Jan 2021 - Nov 2026)", "",
          "| Trades | Months | CAGR (pooled) | Over T-bills a year | Mean monthly excess | Vol | Worst month | "
          "P_boot | P_rand (random entries) | Verdict |", "|---|---|---|---|---|---|---|---|---|---|",
          f"| {b['trades']} | {b['months']} | {pct(b['cagr'])} | {pct(b['excess_per_year'], 2)} | "
          f"{pct(b['excess_mean_month'], 3)} | {pc(b['vol'])} | {pct(b['worst_month'])} | {b['P_boot']:.4f} | "
          f"{b['P_rand']:.4f} | {'beats T-bills' if b['passes'] else 'no evidence'} |", "",
          f"Random entries: mean monthly excess {pct(b['null_mean'], 3)}, 95th percentile {pct(b['null_p95'], 3)} "
          f"({b['eligible_spacs_scored']} eligible SPACs). The vectorized pool reproduces B1's mean monthly excess: "
          f"{pct(b['mean_excess_check_vectorized'], 4)} vs {pct(b['excess_mean_month'], 4)}.", "",
          f"Pooled portfolio: $2,000 -> {usd(b['end_2000_pooled'])} (T-bills {usd(b['tbill_end_2000'])}, SPY "
          f"{usd(b['spy_end_2000'])}); days with at least one position {pc(b['share_days_with_position'])}; "
          f"positions open on an average day {b['mean_open']:.1f}.", "",
          f"$2,000 account (5 slots): {usd(b['account']['end_value'])}, trades taken {b['account']['taken']}, "
          f"signals skipped (slots full) {b['account']['skipped_full']}, worst fall {pct(b['account']['worst_dd'])} "
          f"({usd(b['account']['worst_dd_dollars'])}). With a $25 fee per redemption: "
          f"{usd(b['account_fee25']['end_value'])}.", ""]
    cap = r["B1_capacity"]
    L.append(f"Capacity: SPACs below their trust by Y on an average day: {cap['mean']:.1f} (median "
             f"{cap['median']:.0f}); by year: " + ", ".join(f"{y} {v:.1f}" for y, v in cap["by_year"].items()) + ".")
    L += ["", "### B1 sensitivities (no verdict)", "",
          "| Version | Trades | Over T-bills a year | Mean monthly excess | P_boot |", "|---|---|---|---|---|"]
    for k, s in r["B1_sens"].items():
        if not s.get("trades"):
            L.append(f"| {k} | 0 | | | |")
            continue
        L.append(f"| {k} | {s['trades']} | {pct(s['excess_per_year'], 2)} | {pct(s['excess_mean_month'], 3)} | "
                 f"{s['P_boot']:.4f} |")
    per = b["per_trade"]
    if per:
        import statistics as st
        L += ["", "### B1 trades by entry year", "",
              "| Year | Trades | Mean discount | Median days held | Mean return a trade | Mean over T-bills a trade | "
              "Losing trades |", "|---|---|---|---|---|---|---|"]
        years = sorted({p["t0"][:4] for p in per})
        for y in years + ["all"]:
            ps = [p for p in per if y == "all" or p["t0"][:4] == y]
            L.append(f"| {y} | {len(ps)} | {pc(st.mean(p['discount'] for p in ps), 2)} | "
                     f"{st.median(p['days'] for p in ps):.0f} | {pct(st.mean(p['R'] for p in ps), 2)} | "
                     f"{pct(st.mean(p['excess'] for p in ps), 2)} | {sum(p['R'] < 0 for p in ps)} |")
        L += ["", "Worst 8 trades:", "", "| SPAC (ticker now) | Entry | Exit | How | Price | Return |",
              "|---|---|---|---|---|---|"]
        for p in sorted(per, key=lambda p: p["R"])[:8]:
            L.append(f"| {p['name']} ({p['ticker']}) | {p['t0']} | {p['end']} | {p['kind']} | ${p['price']:.2f} | "
                     f"{pct(p['R'], 2)} |")
    # A
    L += ["", "## A: US cash takeovers in the filings (no prices; descriptive)", "",
          "| Deals | Count | Completed | Broken | Broken, then sold to another | Unresolved | No filing list | "
          "Broken share (of resolved) | Days to close p10 / median / p90 |", "|---|---|---|---|---|---|---|---|---|"]
    for k in ("fit", "scored", "all"):
        s = fa[k]
        q = s["days_to_close_p10_p50_p90"]
        L.append(f"| {s['label']} | {s['deals']} | {s['completed']} | {s['broken']} | {s['broken_then_sold']} | "
                 f"{s['unresolved']} | {s['no_data']} | {pc(s['share_broken_of_resolved'])} | "
                 f"{q[0]:.0f} / {q[1]:.0f} / {q[2]:.0f} |")
    L += ["", "| Year announced | Deals | Completed | Broken | Broken, then sold | Unresolved |",
          "|---|---|---|---|---|---|"]
    for y, s in fa["by_year"].items():
        L.append(f"| {y} | {s['deals']} | {s['completed']} | {s['broken']} | {s['broken_then_sold']} | "
                 f"{s['unresolved']} |")
    pm = fa["pending_per_weekday_2019_2025"]
    L.append(f"\nDeals pending on an average weekday, 2019-2025: {pm[0]:.0f} (min {pm[1]:.0f}, max {pm[2]:.0f}).")
    if "break_change_20d" in fa:
        a5, a20, dl = fa["break_change_5d"], fa["break_change_20d"], fa["break_dollars_on_400"]
        L += ["", f"Broken deals whose target still trades with history on Yahoo: {fa['broken_priced']} of "
              f"{fa['broken_with_ticker']} broken targets with a ticker.", "",
              "| Price change from 5 days before the break 8-K | Mean | Median | 1 in 10 worst | Worst |",
              "|---|---|---|---|---|",
              f"| to 5 trading days after | {pct(a5['mean'])} | {pct(a5['median'])} | - | {pct(a5['worst'])} |",
              f"| to 20 trading days after | {pct(a20['mean'])} | {pct(a20['median'])} | {pct(a20['p10'])} | "
              f"{pct(a20['worst'])} |",
              f"| in dollars on a $400 position (20 days) | {usd(dl['mean_20d'])} | | {usd(dl['p10_20d'])} | "
              f"{usd(dl['worst_20d'])} |", "", "Worst 10 breaks:", "",
              "| Target (ticker now) | Announced | Break 8-K | 5 days | 20 days |", "|---|---|---|---|---|"]
        for w in fa["worst_breaks"]:
            L.append(f"| {w['name']} ({w['ticker']}) | {w['announce']} | {w['break']} | {pct(w['chg5'])} | "
                     f"{pct(w['chg20'])} |")
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(L) + "\n")
    print("TABLES.md", len(L), "lines")


if __name__ == "__main__":
    main()
