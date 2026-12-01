"""Write TABLES.md from results.json, checks.json, fit_results.json and selftest.json.

Usage: python -I report.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, load_json  # noqa: E402


def pc(x, d=1):
    try:
        return f"{100 * x:+.{d}f}%"
    except (TypeError, ValueError):
        return "n/a"


def pp(x):
    try:
        return f"{x:.3f}" if x >= 0.001 else "<0.001"
    except TypeError:
        return "n/a"


def usd(x):
    try:
        return f"${x:,.0f}"
    except (TypeError, ValueError):
        return "n/a"


def row_stats(name, s):
    if not s or not s.get("n"):
        return f"| {name} | 0 | | | | | | | |"
    return (f"| {name} | {s['n']} | {pc(s['mean_net'])} | {pc(s['median_net'])} | {pc(s['mean_spy'])} | "
            f"{pc(s['ex_spy'])} | {pp(s['p_spy'])} | {pc(s['ex_null'])} | {pp(s['p_null'])} |")


HEAD = ("| | trades | mean net | median net | SPY same days | excess over SPY | P | excess over null | P |\n"
        "|---|---|---|---|---|---|---|---|---|")


def main():
    R = load_json(os.path.join(HERE, "results.json"))
    F = R["fitting"]
    C = load_json(os.path.join(HERE, "checks.json"))
    ST = load_json(os.path.join(HERE, "selftest.json"))
    L = ["# IPO study: tables", "",
         "All returns are per trade, after costs, with dividends; 'null' = the 10 seasoned stocks "
         "of the same sector and "
         "nearest size bought and sold on the same days. P = share of block-bootstrap resamples with a mean at or "
         "below 0 (a small P means the excess is unlikely to be luck).", ""]

    L += ["## 1. The IPO list against Ritter's", "",
          "| year | Ritter deals (non-SPAC names) | of which ADRs | found in Nasdaq's calendar and "
          "kept | found, excluded "
          "| not in the calendar | Ritter net count (IPOALL) | kept here |", "|---|---|---|---|---|---|---|---|"]
    for y, c in C["by_year"].items():
        exc = sum(v for k, v in c.items() if k.startswith("in_calendar_excluded"))
        L.append(f"| {y} | {c.get('ritter', 0)} | {c.get('ritter_adr', 0)} | {c.get('in_calendar_kept', 0)} | {exc} | "
                 f"{c.get('not_in_calendar', 0)} | {c.get('ritter_net_count_IPOALL', '')} | {c.get('my_kept', 0)} |")
    L += ["", "## 2. Coverage: kept IPOs with prices, and what happened to the rest (EDGAR)", "",
          "| year | kept | with prices | bankrupt | acquired | other delisting | still filing | unknown / no EDGAR |",
          "|---|---|---|---|---|---|---|---|"]
    for y, c in R["coverage"]["by_year"].items():
        unk = c.get("no_prices:unknown", 0) + c.get("no_prices:no-edgar", 0)
        L.append(f"| {y} | {c.get('kept', 0)} | {c.get('with_prices', 0)} | {c.get('no_prices:bankrupt', 0)} | "
                 f"{c.get('no_prices:acquired', 0)} | {c.get('no_prices:delisted-other', 0)} | "
                 f"{c.get('no_prices:still-filing', 0)} | {unk} |")
    L += ["", "Exclusions by year: " + "; ".join(
        f"{y}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items()))
        for y, c in R["coverage"]["excluded_by_year"].items()),
        ""]

    P = R["pop"]
    L += ["## 3. The first-day pop (offer price to first close; IPOs with prices)", "",
          "| IPO year | IPOs | mean pop | median pop | share that rose | share +50% or more "
          "|", "|---|---|---|---|---|---|"]
    for y, s in P["by_year"].items():
        L.append(f"| {y} | {s['n']} | {pc(s['mean'])} | {pc(s['median'])} | {100 * s['share_up']:.0f}% | "
                 f"{100 * s['share_over_50']:.0f}% |")
    L += ["", f"Day-1 close far from the offer (a later split suspected): {P['flags']}.", ""]

    L += ["## 4. All IPOs bought at the first close, by "
          "hold", "", "**Scored IPOs (priced 2018 - Nov 2025; 36 months: to "
          "Nov 2023)**", "", HEAD]
    for h, s in R["holds"].items():
        L.append(row_stats(h, s))
    L += ["", "**Fitting IPOs (priced 2010-2017)**", "", HEAD]
    for h, s in F["holds"].items():
        L.append(row_stats(h, s))
    L += ["", "## 5. The five variants (scored IPOs)", "", HEAD]
    for k, s in R["variants"].items():
        if k != "V5_ipo_etf":
            L.append(row_stats(k, s))
    L += ["", "Calendar-time version (amendment 2): each month, the average of all open positions; mean monthly "
          "excess.", "", "| | months | mean monthly return | excess over SPY a month | P | excess over null a month "
          "| P | passes |",
          "|---|---|---|---|---|---|---|---|"]
    for k, s in R["variants"].items():
        if k == "V5_ipo_etf":
            continue
        c = s["calendar_time"]
        L.append(f"| {k} | {c['months']} | {pc(c['mean_monthly_port'], 2)} | {pc(c['mean_monthly_ex_spy'], 2)} | "
                 f"{pp(c['p_spy'])} | {pc(c['mean_monthly_ex_null'], 2)} | {pp(c['p_null'])} | {s['passes']} |")
    v5 = R["variants"]["V5_ipo_etf"]
    L += ["", f"V5, the IPO ETF against SPY, {v5['start']} - {v5['end']} ({v5['months']} months): mean monthly "
          f"difference {pc(v5['mean_monthly_diff'], 2)}, P {pp(v5['p'])}, passes {v5['passes']}.", ""]
    L += ["**The same variants on the fitting IPOs (2010-2017)**", "", HEAD]
    for k, s in F["variants"].items():
        L.append(row_stats(k, s))
    L += ["", "Choosing X for 'hot' IPOs (fitting IPOs, 12 months):", "",
          "| pop at least | trades | excess over SPY | excess over null | min of the two |", "|---|---|---|---|---|"]
    for k, s in F["hot_grid"].items():
        L.append(f"| {pc(float(k), 0)} | {s['n']} | {pc(s.get('ex_spy'))} | {pc(s.get('ex_null'))} | "
                 f"{pc(s.get('crit'))} |")
    L += ["", f"Chosen and frozen: X = {pc(R['frozen']['hot_X'], 0)} (frozen {R['frozen']['frozen_at_utc']} UTC).", "",
          "Cost stress (every stock cost doubled), scored IPOs: " + "; ".join(
              f"{k}: net {pc(v['mean_net'])}, over SPY {pc(v['ex_spy'])}, over null {pc(v['ex_null'])}"
              for k, v in R["stress_x2"].items()), ""]

    L += ["## 6. By IPO year (12-month hold, scored IPOs)", "", HEAD]
    for g, s in R["by_group_12m"].items():
        L.append(row_stats(g, s))
    L += ["", "36-month hold by group:", "", HEAD]
    for g, s in R["by_group_36m"].items():
        L.append(row_stats(g, s))
    B = R["below_offer"]
    L += ["", "## 7. Below the offer price", "",
          "| after | IPOs with prices | share below offer | if failed ones below, acquired above | "
          "if every missing one "
          "below |", "|---|---|---|---|---|"]
    for k, s in B.items():
        L.append(f"| {k} | {s['n_with_prices']} | {100 * s['share_below']:.0f}% | "
                 f"{100 * s['share_below_if_failed_below_acquired_above']:.0f}% | "
                 f"{100 * s['share_below_if_all_missing_below']:.0f}% |")
    LK = R["lockup"]
    so = LK["stay_out_m10_p2"]
    days = LK["days"]
    L += ["", "## 8. Around the lock-up expiry (scored IPOs)", "",
          f"{LK['n']} IPOs; lock-up date source: {LK['lock_how']}.", "",
          "| day (0 = expiry) | " + " | ".join(str(d) for d in (-20, -10, -5, -1, 0, 1, 2, 5, 10, 20)) + " |",
          "|---|" + "---|" * 10]
    for lab, key in (("mean vs SPY, from day -20", "path_vs_spy_mean"), ("median vs SPY", "path_vs_spy_median"),
                     ("mean vs null", "path_vs_null_mean")):
        L.append(f"| {lab} | " + " | ".join(pc(LK[key][days.index(d)]) for d in (-20, -10, -5, -1, 0, 1, 2, 5, 10, 20))
                 + " |")
    rd = LK["v4_random_days"]
    L += ["", "Staying out from day -10 to day +2 (before costs): the window's mean return vs SPY "
          f"{pc(so['mean_vs_spy'])} "
          f"(share of resamples at or above 0: {pp(so['p_below0_vs_spy'])}), vs null {pc(so['mean_vs_null'])} "
          f"({pp(so['p_below0_vs_null'])}).", "",
          f"V4 against random days for the same stocks: real mean excess over SPY {pc(rd['real_mean_ex_spy'])}, random "
          f"days {pc(rd['random_mean_ex_spy'])}; share of 1,000 random sets at least as good: "
          f"{rd['share_random_at_least_real']:.2f}.", ""]

    PV = R["portfolio_V1"]
    L += ["## 9. Money", "",
          f"Per IPO, 12 months (scored): $2,000 became {usd(R['per_ipo_2000']['ipo'])} on average (median "
          f"{usd(R['per_ipo_2000']['median_ipo'])}); SPY over the same days {usd(R['per_ipo_2000']['spy'])}; the "
          f"matched seasoned stocks {usd(R['per_ipo_2000']['null'])}.", "",
          "Two ways to run a $2,000 account from Jan 2018 to Nov 2026, idle cash in T-bills: **buy and hold** (each "
          "new IPO gets an equal slice of the account at its first close and is left alone for 12 months; realistic) "
          "and the plan's **daily equal weights** (every open position reset to equal weight each day; this sells "
          "every one-day spike of a tiny IPO at the close, a gain no buy-and-hold buyer gets, so it "
          "flatters IPOs).", "",
          "| from Jan 2018 to Nov 2026 | buy and hold: $2,000 became | a year | worst fall | daily equal weights: "
          "$2,000 became | a year | worst fall |", "|---|---|---|---|---|---|---|"]
    for lab, b, p in (("All IPOs (V1)", "bh_V1", "portfolio_V1"), ("Biggest IPOs (V2)", "bh_V2", "portfolio_V2"),
                      ("Hot IPOs (V3)", "bh_V3", "portfolio_V3")):
        L.append(f"| {lab} | {usd(R[b]['end_per_2000'])} | {pc(R[b]['cagr'])} | {pc(R[b]['max_drawdown'], 0)} | "
                 f"{usd(R[p]['end_per_2000'])} | {pc(R[p]['cagr'])} | {pc(R[p]['max_drawdown'], 0)} |")
    L += ["", "| from Jan 2018 to Nov 2026 | $2,000 became | a year | worst fall |", "|---|---|---|---|",
          f"| SPY | {usd(PV['spy']['end_per_2000'])} | {pc(PV['spy']['cagr'])} | {pc(PV['spy']['max_drawdown'], 0)} |"]
    for k in ("BTC-USD", "SOL-USD"):
        c = R["compare"][k]
        L.append(f"| {k[:3]} (from {c['start']}) | {usd(c['end_per_2000'])} | {pc(c['cagr'])} | "
                 f"{pc(c['max_drawdown'], 0)} |")
    L.append(f"| SOL staked (~5% a year) | {usd(R['compare']['SOL staked (~5% a year on top)']['end_per_2000'])} | | |")
    bhy = {str(k): v for k, v in R["bh_V1"]["by_year"].items()}
    L += ["", f"Positions open at once (V1): mean {PV['positions_mean']:.0f}, most {PV['positions_max']}.", "",
          "By calendar year, V1 buy and hold vs SPY: " + "; ".join(
              f"{y}: {pc(bhy.get(str(y)), 0)} vs {pc(v[1], 0)}" for y, v in PV["by_year"].items()), ""]
    RT = load_json(os.path.join(HERE, "ritter_table19.json"))
    g12 = R["by_group_12m"]
    L += ["## 9b. Survivorship: this sample against Ritter's (CRSP, delisted stocks kept)", "",
          "Ritter's averages are from the first close, before costs, for his IPOs (no ADRs, no small best-efforts "
          "deals); his 1-year return stops at a delisting. This study's are after costs, for IPOs "
          "that still trade.", "",
          "| IPO year | Ritter IPOs | Ritter 1-year | this study 12 months (survivors) | Ritter 3-year | Ritter 3-year "
          "vs market | Ritter 3-year vs similar firms |", "|---|---|---|---|---|---|---|"]
    for y in ("2018", "2019", "2020", "2021", "2022", "2023", "2024"):
        rt = RT.get(y, {})
        mine = g12.get(y, {})
        L.append(f"| {y} | {rt.get('ipos', '')} | {pc(rt.get('one_year'))} | {pc(mine.get('mean_net'))} | "
                 f"{pc(rt.get('three_year'))} | {pc(rt.get('three_year_market_adj'))} | "
                 f"{pc(rt.get('three_year_style_adj'))} |")
    dpart = R["ipo_dividend_part_12m"]
    sfp = R["sensitivity_full_pool_V1"]
    L += ["", f"Dividends in IPO returns: for the {dpart['nasdaq_listed_ipos']} Nasdaq-listed scored IPOs the dividend "
          f"part of the 12-month return averaged {pc(dpart['mean'], 2)}; the {dpart['nyse_or_other_ipos']} others are "
          "price only (Nasdaq has no dividend history for them).", "",
          f"Null from the full pool (NYSE stocks too, price only): V1 excess over the null {pc(sfp['ex_null'])} "
          f"(P {pp(sfp['p_null'])}), against {pc(R['variants']['V1_all_12m']['ex_null'])} with the Nasdaq pool.", ""]
    L += ["## 10. The IPO ETF (Renaissance, ticker IPO) against SPY", "",
          "| | from | $2,000 became | SPY | a year | SPY a year | worst fall | SPY worst fall "
          "|", "|---|---|---|---|---|---|---|---|",
          f"| IPO ETF | {v5['start']} | {usd(v5['end_per_2000'])} | {usd(v5['spy_end_per_2000'])} | {pc(v5['cagr'])} | "
          f"{pc(v5['spy_cagr'])} | {pc(v5['max_drawdown'], 0)} | {pc(v5['spy_max_drawdown'], 0)} |"]
    for k in ("context_QQQ", "context_IWM"):
        c = v5[k]
        L.append(f"| {k[8:]} (context) | {c['start']} | {usd(c['end_per_2000'])} | {usd(c['spy_end_per_2000'])} | "
                 f"{pc(c['cagr'])} | {pc(c['spy_cagr'])} | {pc(c['max_drawdown'], 0)} | "
                 f"{pc(c['spy_max_drawdown'], 0)} |")
    L += ["", f"From Jan 2018: IPO ETF {usd(v5['from_2018_end_per_2000'])} vs SPY "
          f"{usd(v5['from_2018_spy_end_per_2000'])} (mean monthly difference "
          f"{pc(v5['from_2018_mean_monthly_diff'], 2)},"
          f" P {pp(v5['from_2018_p'])}).", "",
          "By year (IPO ETF vs SPY): "
          "" + "; ".join(f"{y}: {pc(v[0], 0)} vs {pc(v[1], 0)}" for y, v in v5["by_year"].items()),
          ""]
    L += ["## 11. Self-test", "", "```", str(ST), "```", "",
          f"Dividends: {R['div_stats']}.", ""]
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(L) + "\n")
    print("TABLES.md written")


if __name__ == "__main__":
    main()
