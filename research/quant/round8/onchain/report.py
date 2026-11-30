"""Make TABLES.md from results.json and extra.json (display only). Usage: python -I report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

NAMES = {
    "hold_btc": "Hold BTC", "dca_same_money": "DCA, same $2,000 over 313 weeks", "tbills_only": "T-bills only",
    "v1_mvrv_bands": "1. MVRV bands (in < 1, out > 3.5)", "v1_alt_sell_3.7": "1b. MVRV bands, out > 3.7 (no verdict)",
    "v4_puell_bands": "4. Puell bands (in < 0.5, out > 4)", "v5_halving": "5. Halving cycle, 18 months in",
    "v5_alt_12m": "5b. Halving, 12 months (no verdict)", "v5_alt_24m": "5c. Halving, 24 months (no verdict)",
    "v3_lump_wait_then_hold": "3b. Wait for MVRV < 1.1, then hold (no verdict)",
    "plain_dca": "Plain DCA, $100 a week", "v2_scaled_dca": "2. MVRV-scaled DCA",
    "v3_floor_dca": "3. Floor DCA (buy only when MVRV < 1.1)", "v3_alt_X_1.0": "3c. Floor DCA, MVRV < 1.0 (no verdict)",
    "v3_alt_X_1.2": "3d. Floor DCA, MVRV < 1.2 (no verdict)",
}


def pc(x, d=1):
    return "-" if x is None else f"{x * 100:+.{d}f}%"


def usd(x):
    return "-" if x is None else (f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}")


def num(x, d=2):
    return "-" if x is None or x != x else f"{x:.{d}f}"


def p(x):
    return "-" if x is None else (f"{x:.4f}" if x < 0.01 else f"{x:.2f}")


def main():
    with open(os.path.join(HERE, "results.json")) as f:
        R = json.load(f)
    with open(os.path.join(HERE, "extra.json")) as f:
        E = json.load(f)
    L, D, T = R["lump"], R["dca"], R["tests"]
    o = [f"# On-chain valuation signals: tables ({R['period'][0]} to {R['period'][1]}, {R['days']} days)", "",
         "Made by `report.py` from `results.json` (the single scored run) and `extra.json` (descriptive, added after).",
         "Costs: 0.15% of every dollar traded. Cash earns 13-week T-bills. P values are one-sided; the bar is "
         "P < 0.01 for every test of a rule (k = 5).", ""]

    o += ["## 1. Lump-sum rules on $2,000 (scored period)", "",
          "| Strategy | End value | Yearly | Sharpe | Worst fall | ... on $2,000 | Months mostly T-bills "
          "| Trades a year |", "|---|---|---|---|---|---|---|---|"]
    for k in ["hold_btc", "dca_same_money", "tbills_only", "v1_mvrv_bands", "v4_puell_bands", "v5_halving",
              "v1_alt_sell_3.7", "v5_alt_12m", "v5_alt_24m", "v3_lump_wait_then_hold"]:
        s = L[k]
        o.append(f"| {NAMES[k]} | {usd(s['end_value'])} | {pc(s['cagr'])} | {num(s['sharpe'])} | {pc(s['max_dd'], 0)} "
                 f"| {usd(s['max_dd_dollars_on_2000'])} | {s['months_mostly_tbills']} of {s['months']} "
                 f"| {num(s['trades_per_year'], 1)} |")
    o += ["", "### The tests (lump-sum rules)", "",
          "| Rule | Yearly vs hold (P) | Sharpe vs hold (P) | Yearly vs DCA (P) | Sharpe vs DCA (P) "
          "| Random timing: P yearly / P Sharpe | Passes? |", "|---|---|---|---|---|---|---|"]
    for k in ["v1_mvrv_bands", "v4_puell_bands", "v5_halving", "v1_alt_sell_3.7", "v5_alt_12m", "v5_alt_24m",
              "v3_lump_wait_then_hold"]:
        t = T[k]
        cells = [f"{pc(t[m]['diff'])} ({p(t[m]['p_boot'])})" if "cagr" in m else
                 f"{t[m]['diff']:+.2f} ({p(t[m]['p_boot'])})" for m in
                 ["cagr_vs_hold", "sharpe_vs_hold", "cagr_vs_dca", "sharpe_vs_dca"]]
        verdict = ("yes" if t["passes"] else "no") if "passes" in t else "no verdict"
        o.append(f"| {NAMES[k]} | " + " | ".join(cells) +
                 f" | {p(t['random']['p_cagr'])} / {p(t['random']['p_sharpe'])} | {verdict} |")

    o += ["", "### When the lump-sum rules switched (scored period)", "",
          "| Rule | Date | Into | Trade price (close before) | MVRV known | Puell known |", "|---|---|---|---|---|---|"]
    for k in ["v1_mvrv_bands", "v1_alt_sell_3.7", "v4_puell_bands", "v5_halving", "v5_alt_12m", "v5_alt_24m"]:
        for s in L[k]["switches"]:
            o.append(f"| {NAMES[k]} | {s['date']} | {s['to']} | {usd(s['close_before'])} | {num(s['mvrv_known'])} "
                     f"| {num(s['puell_known'])} |")

    o += ["", "## 2. DCA rules on $100 a week (313 weeks, $31,300 put in)", "",
          "| Strategy | End value | Money-weighted yearly | Sharpe (time-weighted) | Worst fall (time-weighted) "
          "| Worst paper loss on money put in | Cash left at the end | Weeks buying |",
          "|---|---|---|---|---|---|---|---|"]
    for k in ["plain_dca", "v2_scaled_dca", "v3_floor_dca", "v3_alt_X_1.0", "v3_alt_X_1.2"]:
        s = D[k]
        o.append(f"| {NAMES[k]} | {usd(s['end_value'])} | {pc(s['money_weighted_yearly'])} | {num(s['sharpe_twr'])} "
                 f"| {pc(s['twr_max_dd'], 0)} | {usd(s['worst_paper_loss_dollars'])} "
                 f"({pc(s['worst_paper_loss_pct_of_put_in'], 0)}) | {usd(s['cash_end'])} "
                 f"| {s.get('weeks_buying', s.get('buys'))} |")
    o += ["", f"Variant 2's weeks by multiplier: {D['v2_scaled_dca']['weeks_by_multiplier']}.", "",
          "| Rule | End value vs plain DCA, log ratio (P) | Sharpe vs plain DCA (P) "
          "| Random timing: P end value / P Sharpe | Passes? |", "|---|---|---|---|---|"]
    for k in ["v2_scaled_dca", "v3_floor_dca", "v3_alt_X_1.0", "v3_alt_X_1.2"]:
        t = T[k]
        verdict = ("yes" if t["passes"] else "no") if "passes" in t else "no verdict"
        o.append(f"| {NAMES[k]} | {t['logratio_vs_plain']['diff']:+.3f} ({p(t['logratio_vs_plain']['p_boot'])}) "
                 f"| {t['sharpe_vs_plain']['diff']:+.3f} ({p(t['sharpe_vs_plain']['p_boot'])}) "
                 f"| {p(t['random']['p_end_value'])} / {p(t['random']['p_sharpe'])} | {verdict} |")
    o += ["", "Caution on the DCA rules' bootstrap P for the end value: re-running a DCA with a cash pot on months in "
          "a shuffled order breaks the order its edge depends on (save while MVRV is high, spend when it is low "
          "later), so the resampled differences are not centred on the observed one (variant 2: observed +0.046, "
          f"90% of resamples between {T['v2_scaled_dca']['logratio_vs_plain']['ci90'][0]:+.3f} and "
          f"{T['v2_scaled_dca']['logratio_vs_plain']['ci90'][1]:+.3f}). That P is too small to trust; the "
          "random-timing P is the fairer test of the end value. No verdict depends on it (see RESULTS.md).", ""]

    o += ["## 3. Calendar years in the scored period (2020 = December only; descriptive)", "",
          "| Year | BTC price on Jan 1 | Hold BTC | 1. MVRV bands | 4. Puell bands | 5. Halving | T-bills |",
          "|---|---|---|---|---|---|---|"]
    for y, row in E["calendar_year_returns_scored"].items():
        o.append(f"| {y} | {usd(E['btc_price_year_starts'].get(y))} | {pc(row['hold_btc'], 0)} "
                 f"| {pc(row['v1_mvrv_bands'], 0)} | {pc(row['v4_puell_bands'], 0)} | {pc(row['v5_halving'], 0)} "
                 f"| {pc(row['tbills'], 1)} |")

    o += ["", "## 4. Each halving cycle separately (descriptive; C0-C2 and most of C3 are in the fit years)", "",
          "Lump-sum rules carry their position from the full history; each cycle starts with $2,000 in cash (a rule "
          "that is in BTC at the start pays one buy, like holding). Each cycle's DCA starts afresh.", "",
          "| Cycle | Hold BTC | DCA same money | 1. MVRV bands | 1b. MVRV out > 3.7 | 4. Puell | 5. Halving |",
          "|---|---|---|---|---|---|---|"]
    for c, v in R["cycles"].items():
        cells = [f"{usd(v[k]['end_value'])} ({pc(v[k]['cagr'], 0)}/yr, worst {pc(v[k]['max_dd'], 0)})"
                 for k in ["hold_btc", "dca_same_money", "v1_mvrv_bands", "v1_alt_sell_3.7", "v4_puell_bands",
                           "v5_halving"]]
        o.append(f"| {c} {v['period'][0]} to {v['period'][1]} | " + " | ".join(cells) + " |")
    o += ["", "| Cycle | $100 a week put in | Plain DCA | 2. MVRV-scaled DCA | 3. Floor DCA (MVRV < 1.1) |",
          "|---|---|---|---|---|"]
    for c, v in R["cycles"].items():
        o.append(f"| {c} | {usd(v['plain_dca']['put_in'])} | {usd(v['plain_dca']['end_value'])} "
                 f"| {usd(v['v2_scaled_dca']['end_value'])} | {usd(v['v3_floor_dca']['end_value'])} "
                 f"(cash left {usd(v['v3_floor_dca']['cash_end'])}) |")
    f = R["fit_period_in_sample"]
    o += ["", f"**Fit period, in-sample ({f['period'][0]} to {f['period'][1]}):** hold BTC "
          f"{pc(f['hold_btc']['cagr'], 0)}/yr (Sharpe {num(f['hold_btc']['sharpe'])}); MVRV bands "
          f"{pc(f['v1_mvrv_bands']['cagr'], 0)}/yr ({num(f['v1_mvrv_bands']['sharpe'])}); out > 3.7 "
          f"{pc(f['v1_alt_sell_3.7']['cagr'], 0)}/yr ({num(f['v1_alt_sell_3.7']['sharpe'])}); Puell "
          f"{pc(f['v4_puell_bands']['cagr'], 0)}/yr ({num(f['v4_puell_bands']['sharpe'])}); halving "
          f"{pc(f['v5_halving']['cagr'], 0)}/yr ({num(f['v5_halving']['sharpe'])}). $100 a week from Jan 2011: plain "
          f"{usd(f['plain_dca']['end_value'])}, scaled {usd(f['v2_scaled_dca']['end_value'])}, floor "
          f"{usd(f['v3_floor_dca']['end_value'])} (all dominated by 2011's buys at a few dollars).", ""]

    o += ["## 5. The signals at each cycle's top and bottom", "",
          "Top = the highest close from the halving to 24 months after (C0: before the first halving); bottom = the "
          "lowest close from that top to the next halving (C4: so far). Price / realized price = MVRV.", "",
          "| Cycle | Top: date, price | MVRV | Z-score | NUPL | Puell | Bottom: date, price | MVRV | Z-score | NUPL "
          "| Puell | Realized price at the bottom |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, v in R["signals_at_turns"].items():
        t, b = v["top"], v["bottom"]
        o.append(f"| {c} | {t['date']}, {usd(t['price'])} | {num(t['mvrv'])} | {num(t['z'])} | {num(t['nupl'])} "
                 f"| {num(t['puell'])} | {b['date']}, {usd(b['price'])} | {num(b['mvrv'])} | {num(b['z'])} "
                 f"| {num(b['nupl'])} | {num(b['puell'])} | {usd(b['realized_price'])} |")
    o += ["", "### Each cycle's highest and lowest values, and days at the quoted levels", "",
          "| Cycle | Highest MVRV (date) | Highest Z-score | Highest Puell | Lowest MVRV (date) | Lowest Puell "
          "| Days MVRV >= 3.5 / >= 3.7 | NUPL >= 0.75 | Z >= 7 | Puell >= 4 | MVRV < 1 / < 1.1 | Puell < 0.5 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, v in R["signals_at_turns"].items():
        x, n = v["extremes"], v["days_beyond_quoted_levels"]
        o.append(f"| {c} | {num(x['mvrv']['max'])} ({x['mvrv']['max_date']}) | {num(x['z']['max'])} "
                 f"| {num(x['puell']['max'])} | {num(x['mvrv']['min'])} ({x['mvrv']['min_date']}) "
                 f"| {num(x['puell']['min'])} | {n['mvrv_ge_3.5']} / {n['mvrv_ge_3.7']} | {n['nupl_ge_0.75']} "
                 f"| {n['z_ge_7']} | {n['puell_ge_4']} | {n['mvrv_lt_1']} / {n['mvrv_lt_1.1']} | {n['puell_lt_0.5']} |")
    lt = E["latest"]
    o += ["", f"C0's highest and lowest values and day counts start in 2011. Latest ({lt['date']}): price "
          f"{usd(lt['price'])}, realized price {usd(lt['rp'])}, MVRV {num(lt['mvrv'])}, Z-score {num(lt['z'])}, "
          f"NUPL {num(lt['nupl'])}, Puell {num(lt['puell'])}.", ""]

    s = R["sol"]
    o += ["## 6. Context", "",
          f"- Holding SOL over the same days: $2,000 became {usd(s['end_value'])} ({pc(s['cagr'], 0)} a year; worst "
          f"fall {pc(s['max_dd'], 0)}); with ~5% a year of staking, about {usd(s['staked_5pct_end_value_approx'])}. "
          f"SOL cost ${E['sol_price']['2020-11-30']:.2f} on Nov 30, 2020 and ${E['sol_price']['2026-11-29']:.2f} on "
          "Nov 29, 2026: a one-time start in its first year of trading.",
          "- BTC's yearly return over the scored period without its best days: "
          + ", ".join(f"without the best {n}: {pc(v, 1)}" for n, v in R["btc_best_days"].items())
          + f" (all days: {pc(L['hold_btc']['cagr'], 1)}).",
          f"- Floor DCA buy weeks (MVRV < X, scored period): X = 1.0: {E['floor_buy_weeks_X_1.0']['count']} "
          f"({E['floor_buy_weeks_X_1.0']['first']} to {E['floor_buy_weeks_X_1.0']['last']}); X = 1.1: "
          f"{E['floor_buy_weeks_X_1.1']['count']} ({E['floor_buy_weeks_X_1.1']['first']} to "
          f"{E['floor_buy_weeks_X_1.1']['last']}); X = 1.2: {E['floor_buy_weeks_X_1.2']['count']} (last "
          f"{E['floor_buy_weeks_X_1.2']['last']}; {E['floor_buy_weeks_X_1.2']['by_year']['2026']} of them in 2026).",
          f"- MVRV was at or above 3.5 on {E['mvrv_scored']['days_ge_3.5']} scored days, all between "
          f"{E['mvrv_scored']['first_ge_3.5']} and {E['mvrv_scored']['last_ge_3.5']}; BTC's 2021 price tops came later "
          f"({E['tops_2021']['april_top']} at {usd(E['tops_2021']['april_price'])}, MVRV "
          f"{num(E['tops_2021']['april_mvrv'])}; and {E['tops_2021']['nov_top']}).", ""]
    for k, v in E["years_of_data_needed"].items():
        o.insert(-1, f"- {NAMES[k]}: its gap to holding was {v['log_gap_a_year'] * 100:.1f} log points a year, with a "
                     f"yearly spread of {v['spread_a_year'] * 100:.0f} points; to clear a one-sided 1% test, a gap "
                     f"this size would need about {v['years_needed']:.0f} years of data (there are 6).")
    with open(os.path.join(HERE, "TABLES.md"), "w") as f:
        f.write("\n".join(o))
    print("wrote TABLES.md")


if __name__ == "__main__":
    main()
