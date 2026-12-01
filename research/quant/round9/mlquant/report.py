"""TABLES.md from dev_results.json, scored_core.json, results.json, checks.json and universe.csv, plus the
comparison numbers (T-bills, SPY) written to comparison.json.

Usage: R9ML_SCRATCH=... python -I report.py
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, raw_dir

NAMES = {"T1": "T1 BTC long/flat, daily, LightGBM", "T2": "T2 cross-section long/short, daily, LightGBM",
         "T3": "T3 cross-section long/short, 4-hourly, LightGBM", "T4": "T4 cross-section long/short, daily, ridge",
         "T5": "T5 BTC long/flat, daily, logistic", "TS4": "BTC long/flat, 4-hourly, LightGBM (extra, no test)"}


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def num(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


def money(x):
    return "-" if x is None else f"${x:,.0f}"


def comparison(t0="2024-08-01", t1="2026-12-01"):
    out = {}
    bills = pd.concat([pd.read_csv(raw_dir("treasury") / f"bills_{y}.csv") for y in (2024, 2025, 2026)])
    bills["Date"] = pd.to_datetime(bills["Date"])
    col = [c for c in bills.columns if "13" in c and "COUPON" in c.upper()] or \
          [c for c in bills.columns if "13" in c]
    b = bills.set_index("Date").sort_index()[col[0]].astype(float)
    b = b[(b.index >= t0) & (b.index < t1)]
    days = (pd.Timestamp(t1) - pd.Timestamp(t0)).days
    # simple accrual: the average 13-week rate over the period
    out["tbill_13w_column"] = col[0]
    out["tbill_avg_rate"] = float(b.mean() / 100)
    out["tbill_total"] = float((1 + b.mean() / 100) ** (days / 365) - 1)
    sa = json.loads((raw_dir("spy") / "SPY_sa.json").read_text())["data"]
    s = pd.Series({pd.Timestamp(r["t"]): float(r["a"]) for r in sa}).sort_index()
    s0 = s[s.index < t0].iloc[-1]  # the last close before the period
    s1 = s[s.index < t1].iloc[-1]
    yrs = days / 365
    eq = s[(s.index >= s[s.index < t0].index[-1]) & (s.index < t1)]
    out["spy_total"] = float(s1 / s0 - 1)
    out["spy_cagr"] = float((s1 / s0) ** (1 / yrs) - 1)
    out["spy_max_drawdown"] = float((eq / eq.cummax() - 1).min())
    out["days"] = days
    return out


def main():
    smoke = os.environ.get("R9ML_SMOKE") == "1"  # format check on the smoke run's output, all in scratch
    src = raw_dir("smoke") if smoke else HERE
    dev = json.loads((src / "dev_results.json").read_text())
    core = json.loads((HERE / "scored_core.json").read_text()) if (HERE / "scored_core.json").exists() else None
    res = json.loads((HERE / "results.json").read_text()) if (HERE / "results.json").exists() else None
    chk = json.loads((HERE / "checks.json").read_text()) if (HERE / "checks.json").exists() else {}
    comp = comparison()
    (src / "comparison.json").write_text(json.dumps(comp, indent=1))
    L = ["# Tables: walk-forward machine-learning study (round 9, mlquant)", "",
         "All returns are after the stated costs and funding unless marked gross. Development = out-of-sample "
         "walk-forward months 2021-01 to 2024-07 (reported, nothing chosen from them); scored = 2024-08-01 to "
         "2026-11-30, run once. The bar uses doubled costs.", ""]
    periods = [("Development (2021-01 to 2024-07)", dev)] + ([("Scored (2024-08 to 2026-11)", core)] if core else [])

    L += ["## 1. Out-of-sample forecast quality by year", ""]
    for title, R in periods:
        L += [f"### {title}", "",
              "Time-series models (up/down of the next period, pooled over the members; BTC alone):",
              "", "| Model | Year | Rows | AUC | Accuracy | Share up | Share forecast up | BTC AUC | BTC accuracy |",
              "|---|---|---|---|---|---|---|---|---|"]
        for n in ("T1", "T5", "TS4"):
            if n not in R:
                continue
            for y, q in R[n]["quality"].items():
                L.append(f"| {n} | {y} | {q['rows']} | {num(q['auc'], 3)} | {num(q['accuracy'], 3)} | "
                         f"{num(q['share_up'], 3)} | {num(q['share_forecast_up'], 3)} | {num(q['btc_auc'], 3)} | "
                         f"{num(q['btc_accuracy'], 3)} |")
        L += ["", "Cross-sectional models (Spearman correlation of forecast and next return across the members, "
              "per decision time):", "", "| Model | Year | Decisions | Mean IC | t-stat | Share of IC > 0 |",
              "|---|---|---|---|---|---|"]
        for n in ("T2", "T3", "T4"):
            for y, q in R[n]["quality"].items():
                L.append(f"| {n} | {y} | {q['decisions']} | {num(q['mean_ic'], 4)} | {num(q['t_stat'], 2)} | "
                         f"{num(q['share_ic_pos'], 3)} |")
        L.append("")

    L += ["## 2. Feature importances (LightGBM gain, normalised; averaged over the monthly refits)", ""]
    for title, R in periods:
        L += [f"### {title}", ""]
        for n in ("T1", "T2", "T3"):
            imp = R[n]["importance"]
            if not imp:
                continue
            L += [f"**{NAMES[n]}**: {imp['refits']} refits; median Spearman correlation of consecutive refits' "
                  f"importances {num(imp['consecutive_spearman_median'])}; first vs last refit "
                  f"{num(imp['first_last_spearman'])}.", "", "| Feature | Average share of gain | Share of refits in "
                  "the top 10 |", "|---|---|---|"]
            L += [f"| {f} | {100 * g:.1f}% | {100 * s:.0f}% |" for f, g, s in imp["top15"]]
            L += ["", "| Family | Share of gain |", "|---|---|"]
            L += [f"| {k} | {100 * v:.1f}% |" for k, v in sorted(imp["by_family"].items(), key=lambda kv: -kv[1])]
            L.append("")

    L += ["## 3. Trading rules", "", "CAGR = yearly growth; Sharpe on daily returns (365 days); turnover = traded "
          "notional as a multiple of the account per year; costs and funding per year as a share of the account.", ""]
    hdr = ("| Test | Rule | Costs | CAGR | $2,000 becomes | Sharpe | Worst drop | Time in market | Turnover/yr | "
           "Costs/yr | Funding/yr | vs holding BTC: P | uncentred |")
    for title, R in periods:
        L += [f"### {title}", "", hdr, "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for n in ("T1", "T2", "T3", "T4", "T5", "TS4"):
            if n not in R:
                continue
            for lab, key in (("model", "rule"), ("momentum", "momentum")):
                for c in ("gross", "base", "double"):
                    s = R[n][key][c]
                    L.append(f"| {n} | {lab} | {c} | {pct(s['cagr'])} | {money(s['end_value'])} | "
                             f"{num(s['sharpe'])} | {pct(s['max_drawdown'], 0)} | {pct(s['time_in_market'], 0)} | "
                             f"{num(s['turnover_per_year'], 0)} | {pct(s['costs_per_year'])} | "
                             f"{pct(s['funding_per_year'])} | {num(s['vs_hold_P'], 4)} | "
                             f"{num(s['vs_hold_uncentred'], 3)} |")
        hold = R.get("holding", {})
        L += ["", "Holding (spot, no costs) over the same days: " + "; ".join(
            f"{k[:-4]} {pct(v['cagr'])} a year, $2,000 becomes {money(v['end_value'])}, worst drop "
            f"{pct(v['max_drawdown'], 0)}" for k, v in hold.items()), ""]
        L += ["By calendar year (doubled costs; the model's rule, then momentum):", "",
              "| Test | Rule | " + " | ".join(sorted(R["T1"]["rule"]["double"]["by_year"])) + " |",
              "|---|---|" + "---|" * len(R["T1"]["rule"]["double"]["by_year"])]
        for n in ("T1", "T2", "T3", "T4", "T5"):
            for lab, key in (("model", "rule"), ("momentum", "momentum")):
                by = R[n][key]["double"]["by_year"]
                L.append(f"| {n} | {lab} | " + " | ".join(pct(by.get(y)) for y in
                                                           sorted(R["T1"]["rule"]["double"]["by_year"])) + " |")
        L += ["", "Model minus momentum at doubled costs (block bootstrap, descriptive):", "",
              "| Test | Mean daily log difference | P | uncentred |", "|---|---|---|---|"]
        for n in ("T1", "T2", "T3", "T4", "T5"):
            v = R[n]["vs_momentum_double"]
            L.append(f"| {n} | {v['mean_daily']:+.5f} | {num(v['P'], 4)} | {num(v['uncentred'], 3)} |")
        L += ["", "Descriptive extras (no verdict):", "", "| From | Extra | Costs | CAGR | $2,000 becomes | Sharpe | "
              "Worst drop | Turnover/yr |", "|---|---|---|---|---|---|---|---|"]
        for n in ("T1", "T2", "T3", "T4", "T5"):
            for e, v in R[n]["extras"].items():
                for c in ("gross", "base", "double"):
                    s = v[c]
                    L.append(f"| {n} | {e} | {c} | {pct(s['cagr'])} | {money(s['end_value'])} | {num(s['sharpe'])} | "
                             f"{pct(s['max_drawdown'], 0)} | {num(s['turnover_per_year'], 0)} |")
        L += ["", "Penalties chosen inside the training windows (linear models):", ""]
        for n in ("T4", "T5"):
            vals = R[n]["penalties"]
            L.append(f"- {n}: " + ", ".join(f"{k} {v}" for k, v in vals.items()))
        L.append("")

    if res:
        L += ["## 4. The bar (scored period, doubled costs, k = 5, level 0.01)", "",
              "| Test | Mean daily net log return | vs holding BTC: P | uncentred | Random same-turnover: P | "
              "share of random paths at least as good | Shuffled-target: P (runs) | Momentum's mean | Beats momentum | "
              "Verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
        for n, v in res["tests"].items():
            L.append(f"| {NAMES[n]} | {v['mean_daily_log_double']:+.5f} | {num(v['P_hold'], 4)} | "
                     f"{num(v['uncentred_hold'], 3)} | {num(v['P_rand'], 4)} | "
                     f"{num(v['random_share_at_least_as_good'], 3)} | {num(v['P_shuf'], 3)} ({v['shuffled_runs']}) | "
                     f"{v['momentum_mean_daily_log_double']:+.5f} | {'yes' if v['beats_momentum'] else 'no'} | "
                     f"**{v['verdict']}** |")
        L.append("")

    L += ["## 5. Comparison over the scored period", "",
          f"- US 13-week T-bills: average {pct(comp['tbill_avg_rate'], 2)} a year; total {pct(comp['tbill_total'])}.",
          f"- SPY (dividends reinvested, adjusted closes): {pct(comp['spy_cagr'])} a year, total "
          f"{pct(comp['spy_total'])}, worst drop {pct(comp['spy_max_drawdown'], 0)}.", ""]

    L += ["## 6. Data checks (before any return)", "", "```", json.dumps({k: v for k, v in chk.items()
                                                                           if k != "per_symbol"}, indent=1), "```", ""]
    uc = pd.read_csv(HERE / "universe.csv")
    L += ["## 7. Universe", "", f"{uc['month'].nunique()} member months, {uc['symbol'].nunique()} different symbols "
          "(delisted ones included). How often each symbol was a member (months):", ""]
    cnt = uc.groupby("symbol").size().sort_values(ascending=False)
    L += [", ".join(f"{s[:-4] if s.endswith('USDT') else s} {c}" for s, c in cnt.items()), ""]
    (src / "TABLES.md").write_text("\n".join(L))
    print("wrote TABLES.md", len(L), "lines")


if __name__ == "__main__":
    main()
