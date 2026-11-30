"""Make TABLES.md from train_results.json and results.json. Run: python -I report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "train_results.json")) as f:
    TR = json.load(f)
with open(os.path.join(HERE, "results.json")) as f:
    RS = json.load(f)

NAMES = {"T1": "SPY-2x: S&P above 200-day -> SSO, else T-bills", "T2": "SPY-3x: S&P above 200-day -> UPRO, else T-bills",
         "T3": "QQQ-2x: Nasdaq-100 above 200-day -> QLD, else T-bills",
         "T4": "QQQ-3x: Nasdaq-100 above 200-day -> TQQQ, else T-bills",
         "T5": "Same-risk fixed leverage: SPY + SSO mix, no timing"}
FUND_OF = {"T1": "SSO", "T2": "UPRO", "T3": "QLD", "T4": "TQQQ"}


def pct(x, d=1):
    return "-" if x is None else f"{x * 100:+.{d}f}%"


def pp(x, d=1):
    return "-" if x is None else f"{x * 100:.{d}f}%"


def usd(x):
    if x is None:
        return "-"
    if x >= 1e9:
        return f"${x / 1e9:,.1f} billion"
    if x >= 1e6:
        return f"${x / 1e6:,.1f} million"
    return f"${x:,.0f}"


def p(x):
    return "-" if x is None else (f"{x:.4f}" if x < 0.01 else f"{x:.3f}")


lines = ["# Leverage with a 200-day filter: all tables", "",
         "Made by report.py from results.json (scored, real funds) and train_results.json (fit years, simulated "
         "funds). Yearly = compound growth a year; Sharpe = monthly, above T-bills, a year; worst fall = deepest "
         "peak-to-trough drop of the daily value. P values: one-sided; the bar is 0.01 for each.", ""]

# ---- scored tests
per = RS["period"]
lines += [f"## 1. Scored: {per[0]} to {per[1]} (real funds, computed once)", "",
          "| Test | Strategy | $2,000 became | Yearly | Sharpe | Worst fall | 2020 fall | 2022 fall | Time in | "
          "Switches a year | Worst day while in | P_boot return | P_boot Sharpe | P_rand return | P_rand Sharpe | "
          "Verdict |", "|" + "---|" * 16]
sh = RS["shown"]
for b in ["SPY", "QQQ"]:
    d = sh["hold_" + b]
    lines.append(f"| - | Hold {b} | {usd(d['end_value'])} | {pct(d['cagr'])} | {d['sharpe']:.2f} | {pct(d['max_dd'], 0)} "
                 f"| {pct(d['window_dd'].get('2020'), 0)} | {pct(d['window_dd'].get('2022'), 0)} | 100% | 0 | "
                 f"{pct(d['worst_day'])} | - | - | - | - | benchmark |")
for t in ["T1", "T2", "T3", "T4", "T5"]:
    d = RS["tests"][t]
    lines.append(f"| {t} | {NAMES[t]} | {usd(d['end_value'])} | {pct(d['cagr'])} | {d['sharpe']:.2f} | "
                 f"{pct(d['max_dd'], 0)} | {pct(d['window_dd'].get('2020'), 0)} | {pct(d['window_dd'].get('2022'), 0)}"
                 f" | {pp(d.get('time_in', 1), 0)} | {d.get('switches_per_year', 0):.1f} | "
                 f"{pct(d.get('worst_day_in', d['worst_day']))} | {p(d['p_boot_return'])} | {p(d['p_boot_sharpe'])} | "
                 f"{p(d.get('p_rand_return'))} | {p(d.get('p_rand_sharpe'))} | {d['verdict']} |")
lines += ["", f"T5's leverage L = {RS['frozen']['L']} (fit years: T1's volatility / holding SPY's = "
          f"{RS['frozen']['L_ratio_raw']:.3f}).", ""]
lines += ["Random timing (10,000 shuffles of each rule's own in- and out-spells): median and 99th percentile.", "",
          "| Test | Rule yearly (monthly growth) | Random median | Random 99th pct | Rule Sharpe | Random median | "
          "Random 99th pct |", "|---|---|---|---|---|---|---|"]
for t in ["T1", "T2", "T3", "T4"]:
    d = RS["tests"][t]
    lines.append(f"| {t} | {pct(d['growth_monthly'])} | {pct(d['rand_median_return'])} | {pct(d['rand_p99_return'])} "
                 f"| {d['sharpe']:.2f} | {d['rand_median_sharpe']:.2f} | {d['rand_p99_sharpe']:.2f} |")

lines += ["", "## 2. Scored: the leveraged funds held with no filter (the warning case)", "",
          "| Fund | $2,000 became | Yearly | Sharpe | Volatility | Worst fall | 2020 fall | 2022 fall | Worst day |",
          "|---|---|---|---|---|---|---|---|---|"]
for f in ["SPY", "SSO", "UPRO", "QQQ", "QLD", "TQQQ", "BIL"]:
    d = sh["hold_" + f]
    lines.append(f"| {f} | {usd(d['end_value'])} | {pct(d['cagr'])} | {d['sharpe']:.2f} | {pp(d['vol'], 0)} | "
                 f"{pct(d['max_dd'], 0)} | {pct(d['window_dd'].get('2020'), 0)} | {pct(d['window_dd'].get('2022'), 0)} "
                 f"| {pct(d['worst_day'])} ({d['worst_day_date']}) |")
lines += ["", "BIL's Sharpe is negative because it is measured against the T-bill rate itself: it earned the rate less "
          "its fee, with almost no ups and downs."]

lines += ["", "## 3. Scored: each rule against a fixed mix with the same volatility (no timing)", "",
          "| Test | Rule yearly | Rule worst fall | Same-volatility mix | Mix $2,000 | Mix yearly | Mix Sharpe | "
          "Mix worst fall | P rule beats mix (return) | P (Sharpe) |", "|---|---|---|---|---|---|---|---|---|---|"]
for t in ["T1", "T2", "T3", "T4"]:
    d, m = RS["tests"][t], sh[t + "_same_vol_mix"]
    mix = " + ".join(f"{v * 100:.0f}% {k}" for k, v in m["mix"].items())
    lines.append(f"| {t} | {pct(d['cagr'])} | {pct(d['max_dd'], 0)} | {mix} | {usd(m['end_value'])} | {pct(m['cagr'])} "
                 f"| {m['sharpe']:.2f} | {pct(m['max_dd'], 0)} | {p(m['p_rule_beats_mix_return'])} | "
                 f"{p(m['p_rule_beats_mix_sharpe'])} |")
t15 = sh["T1_vs_T5"]
lines += ["", f"T1 against T5 (the fixed {RS['frozen']['L']}x mix): P(T1 ahead on return) = "
          f"{p(t15['p_T1_beats_T5_return'])}, on Sharpe = {p(t15['p_T1_beats_T5_sharpe'])}.", ""]

lines += ["## 4. Scored: sensitivities (shown, not tested)", "",
          "| Test | Version | $2,000 became | Yearly | Sharpe | Worst fall | Switches a year |", "|---|---|---|---|---|---|---|"]
for t in ["T1", "T2", "T3", "T4"]:
    d = RS["tests"][t]
    lines.append(f"| {t} | as tested (next close, 0.10% a side) | {usd(d['end_value'])} | {pct(d['cagr'])} | "
                 f"{d['sharpe']:.2f} | {pct(d['max_dd'], 0)} | {d['switches_per_year']:.1f} |")
    for k, lab in [("same_close", "same close (paper; not doable)"), ("day_late", "a day late"),
                   ("cost0", "no trading costs"), ("cost2x", "trading costs doubled"),
                   ("price_signal", "signal on the price index")]:
        s = sh[t + "_sensitivity"][k]
        lines.append(f"| {t} | {lab} | {usd(s['end_value'])} | {pct(s['cagr'])} | {s['sharpe']:.2f} | "
                     f"{pct(s['max_dd'], 0)} | {s['switches_per_year']:.1f} |")
for b in ["SPY", "QQQ"]:
    s = sh["filter_1x_" + b]
    lines.append(f"| 1x | filter on {b} itself (no leverage) | {usd(s['end_value'])} | {pct(s['cagr'])} | "
                 f"{s['sharpe']:.2f} | {pct(s['max_dd'], 0)} | {s['switches_per_year']:.1f} |")

lines += ["", "## 5. Scored: calendar years", "", "| Year | SPY | T1 SSO rule | T2 UPRO rule | QQQ | T3 QLD rule | "
          "T4 TQQQ rule | SSO held | UPRO held | QLD held | TQQQ held |", "|" + "---|" * 11]
cols = [sh["hold_SPY"], RS["tests"]["T1"], RS["tests"]["T2"], sh["hold_QQQ"], RS["tests"]["T3"], RS["tests"]["T4"],
        sh["hold_SSO"], sh["hold_UPRO"], sh["hold_QLD"], sh["hold_TQQQ"]]
for y in sorted(sh["hold_SPY"]["by_year"]):
    lines.append(f"| {y}{' (Sep-Dec)' if y == '2016' else ''} | " + " | ".join(pct(c["by_year"][y], 0) for c in cols) + " |")

lines += ["", "## 6. Scored: what each fund lost to volatility decay and costs (log growth, a year)", "",
          "Decay = k x the index's log growth minus a cost-free daily k x fund's; costs = the cost-free fund minus "
          "the real fund (fee, borrowing, tracking).", "",
          "| Fund | k | Index vol | Index log growth | k x index | Cost-free kx | Real fund | Decay | Formula (k^2-k)/2 x var |"
          " Costs | Real fund, simple yearly | k x index, simple yearly |", "|" + "---|" * 12]
for f, d in RS["decay"].items():
    lines.append(f"| {f} | {d['k']} | {pp(d['index_vol'], 0)} | {pct(d['index_log_growth'])} | {pct(d['k_times_index'])}"
                 f" | {pct(d['cost_free_kx_log_growth'])} | {pct(d['fund_log_growth'])} | {pct(-d['decay'])} | "
                 f"{pct(-d['decay_formula'])} | {pct(-d['costs'])} | {pct(d['fund_yearly'])} | "
                 f"{pct(d['k_times_index_yearly_simple'])} |")

lines += ["", "## 7. The simulation against the real funds", "",
          "| Fund | Spread fitted (a year) | In-sample days | In-sample tracking error | In-sample mean abs yearly gap | "
          "Out-of-sample gap a year (sim - real, log) | Out-of-sample tracking error | Out-of-sample worst yearly gap |",
          "|---|---|---|---|---|---|---|---|"]
for f in ["SSO", "UPRO", "QLD", "TQQQ"]:
    a, b = TR["tracking_in_sample"][f], RS["decay"][f]
    worst = max(b["sim_yearly_gap_pct"].values(), key=abs)
    lines.append(f"| {f} | {pct(a['spread_a_year'], 2)} | {a['days']} (from {a['first']}) | "
                 f"{pp(a['tracking_error_a_year'], 2)} | {a['mean_abs_yearly_gap_pct']:.2f}% | {pct(b['sim_gap_a_year'], 2)}"
                 f" | {pp(b['sim_tracking_error'], 2)} | {worst:+.2f}% |")

# ---- fit years
for ix, base, funds in [("SP", "SPY", ["SSO", "UPRO"]), ("NDX", "QQQ", ["QLD", "TQQQ"])]:
    o = TR[ix]
    lines += ["", f"## 8{'a' if ix == 'SP' else 'b'}. Fit years, simulated: {o['first']} to {o['last']} "
              f"({'S&P 500' if ix == 'SP' else 'Nasdaq-100'})", "",
              "| Strategy | $2,000 became | Yearly | Sharpe | Volatility | Worst fall | 1929-32 | 1987 | 2000-02 | 2008 | "
              "Time in | Switches a year | Worst day while in | P_boot return | P_boot Sharpe | P_rand return | "
              "P_rand Sharpe |", "|" + "---|" * 17]
    rows = [("Hold " + base + " (index - fee)", o["hold_" + base]), ("Filter 1x (" + base + " / T-bills)", o["filter_1x"])]
    for f in funds:
        rows += [(f"Hold {f} (no filter)", o["hold_" + f]), (f"Filter -> {f}", o["filter_" + f])]
    if ix == "SP":
        rows.append((f"T5: fixed {TR['frozen']['L']}x mix", o["T5_fixed_mix"]))
    for name, d in rows:
        w = d["window_dd"]
        lines.append(f"| {name} | {usd(d['end_value'])} | {pct(d['cagr'])} | {d['sharpe']:.2f} | {pp(d['vol'], 0)} | "
                     f"{pct(d['max_dd'], 0)} | {pct(w.get('1929-32'), 0)} | {pct(w.get('1987'), 0)} | "
                     f"{pct(w.get('2000-02'), 0)} | {pct(w.get('2008'), 0)} | {pp(d.get('time_in', 1), 0)} | "
                     f"{d.get('switches_per_year', 0):.1f} | {pct(d.get('worst_day_in', d['worst_day']))}"
                     f"{' (' + d['worst_day_in_date'] + ')' if 'worst_day_in_date' in d else ''} | "
                     f"{p(d.get('p_boot_return'))} | {p(d.get('p_boot_sharpe'))} | {p(d.get('p_rand_return'))} | "
                     f"{p(d.get('p_rand_sharpe'))} |")
    lines += ["", "| Filter | Version | $2,000 became | Yearly | Sharpe | Worst fall | Switches a year |",
              "|---|---|---|---|---|---|---|"]
    for f in funds:
        for k, lab in [("", "as tested"), ("_same_close", "same close"), ("_day_late", "a day late"),
                       ("_cost0", "no trading costs"), ("_cost2x", "costs doubled"),
                       ("_price_signal", "price-index signal")]:
            d = o["filter_" + f + k]
            lines.append(f"| -> {f} | {lab} | {usd(d['end_value'])} | {pct(d['cagr'])} | {d['sharpe']:.2f} | "
                         f"{pct(d['max_dd'], 0)} | {d['switches_per_year']:.1f} |")

r08 = TR["window_2008_real_funds"]
lines += ["", "## 9. 2008 on the real funds (Oct 2007 - Mar 2009, worst fall inside the window)", "",
          "| Fund | Filter rule, real fund + BIL | Fund held | SPY/QQQ held |", "|---|---|---|---|"]
for f, d in r08.items():
    lines.append(f"| {f} | {pct(d['rule_real_funds'], 0)} | {pct(d['hold_fund_real'], 0)} | {pct(d['hold_base_real'], 0)} |")

c = RS["crypto_hold"]
lines += ["", "## 10. For comparison: crypto held (Yahoo daily closes, to the same last day)", "",
          "| Asset | From | $2,000 became | Yearly | Worst fall |", "|---|---|---|---|---|"]
for t, d in c.items():
    lines.append(f"| {t} | {d['first']} | {usd(d['end_value'])} | {pct(d['cagr'])} | {pct(d['max_dd'], 0)} |")
if "spy_same_span_end_value" in c.get("SOL-USD", {}):
    lines.append(f"\nSPY over SOL's span: $2,000 became {usd(c['SOL-USD']['spy_same_span_end_value'])}.")

with open(os.path.join(HERE, "TABLES.md"), "w") as f:
    f.write("\n".join(lines) + "\n")
print("\n".join(lines))
