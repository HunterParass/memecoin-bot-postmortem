"""Score the 5 frozen tests once (PLAN sections 1-7) and every context period (no verdict); writes results.json.
--context-only runs only data from before the scored periods (used to debug the code before freezing) and writes
context_check.json instead. Run: nice -n 10 python -I score.py [--context-only]"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder off the path
import common as c  # noqa: E402

ALPHA = 0.05 / 5
B = 10000
CRYPTO = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT"}
ALL = set(range(1, 13))
FIT = json.load(open(os.path.join(c.HERE, "fit_results.json")))
TESTS = {
    "T1": {"name": "Crypto sell in May (in Nov-Apr)", "in": {11, 12, 1, 2, 3, 4}, "market": "crypto", "ystart": 11},
    "T2": {"name": "Crypto Uptober + Q4 (in Oct-Dec)", "in": {10, 11, 12}, "market": "crypto", "ystart": 10},
    "T3": {"name": "Crypto avoid September (out Sep)", "in": ALL - {9}, "market": "crypto", "ystart": 10},
    "T4": {"name": "SPY Halloween (in Nov-Apr)", "in": {11, 12, 1, 2, 3, 4}, "market": "spy", "ystart": 11},
    "T5": {"name": "SPY year-end window (last 5 Dec days + January)", "in": "yearend", "market": "spy",
           "ystart": 12},
}
EXTRA = {  # reported without a verdict
    "F1c": {"name": "Crypto best 6 months fitted on BTC 2010-2021", "in": set(FIT["crypto"]["best6"]),
            "market": "crypto", "ystart": 1},
    "F1s": {"name": "SPY best 6 months fitted on the US market 1926-2002", "in": set(FIT["stocks"]["best6"]),
            "market": "spy", "ystart": 1},
    "V_oct": {"name": "Crypto October only", "in": {10}, "market": "crypto", "ystart": 10},
    "V_santa": {"name": "SPY Santa Claus rally only (7 days)", "in": "santa", "market": "spy", "ystart": 12},
    "V_jan": {"name": "SPY January only", "in": {1}, "market": "spy", "ystart": 1},
}
SCORED = {"crypto": ("2021-12-01", "2026-11-30"), "T4": ("2002-11-01", "2026-10-31"),
          "F1s": ("2002-11-01", "2026-10-31"), "T5": ("1993-02-01", "2026-11-30"),
          "V_santa": ("1993-02-01", "2026-11-30"), "V_jan": ("1993-02-01", "2026-11-30")}


def load_all(context_only):
    fm = c.load_french_monthly()
    tq = c.load_treasury()
    months = pd.period_range("1926-07", "2026-11", freq="M")
    rf = c.rf_monthly(fm, tq, months)
    cut = pd.Timestamp("2021-11-30") if context_only else pd.Timestamp("2026-11-30")
    data = {"rf": rf, "fm": fm}
    for k, sym in CRYPTO.items():
        s = c.load_binance(sym)
        data[k] = s[s.index <= cut]
    for k in ("btc", "eth"):
        s = c.load_cm(k)
        data["cm_" + k] = s[s.index <= pd.Timestamp("2021-11-30")]
        data["cmall_" + k] = s[s.index <= cut]
    y = c.load_yahoo_spy()
    tr = ((y["close"] + y["div"]) / y["close"].shift(1) - 1).dropna()
    data["spy"] = tr[tr.index <= (pd.Timestamp("2002-10-31") if context_only else pd.Timestamp("2026-11-30"))]
    fd = c.load_french_daily()
    data["kfd"] = fd["mkt"]
    return data


def mask_for(a, rule):
    if rule["in"] == "yearend":
        return c.yearend_mask(a)
    if rule["in"] == "santa":
        return c.santa_mask(a)
    return c.month_mask(a, rule["in"])


def labels_for(a, ystart):
    mo = np.asarray(a["months"].month)
    yr = np.asarray(a["months"].year)
    return np.where(mo >= ystart, yr, yr - 1)


def evaluate(daily, rule, cost, full=True, seed=0):
    """Everything for one rule on one asset and period. daily: a daily asset; month rules are tested on the month
    grid (the same monthly returns), the day windows on the daily grid."""
    dm = mask_for(daily, rule)
    res = {"rule": c.summary(daily, dm, cost), "hold": c.summary(daily, np.ones(len(dm), bool), cost),
           "first_day": str(daily["dates"][0].date()), "last_day": str(daily["dates"][-1].date())}
    grid = daily if isinstance(rule["in"], str) else c.monthly_view(daily)
    gm = mask_for(grid, rule)
    lm, _, _ = c.simulate(grid, gm, cost)
    hm, _, _ = c.simulate(grid, np.ones(len(gm), bool), cost)
    lrf_m = np.add.reduceat(grid["lrf"], grid["starts"])
    res["boot"] = c.bootstrap_p(lm, hm, lrf_m, count=B, block=12, seed=11 + seed)
    res["rand"] = c.random_null(grid, gm, cost, count=B, seed=22 + seed)
    ps = [res["boot"]["p_ret"], res["boot"]["p_sharpe"], res["rand"]["p_rand"]]
    res["p_max"] = max(ps)
    res["passes_bar"] = bool(all(p < ALPHA for p in ps))
    if not isinstance(rule["in"], str):
        res["placements"] = placements(grid, rule["in"], cost)
    if not full:
        return res
    sens = {}
    sens["zero_cost"] = {"rule_cagr": c.summary(daily, dm, 0.0)["cagr"],
                         "hold_cagr": c.summary(daily, np.ones(len(dm), bool), 0.0)["cagr"],
                         "boot": c.bootstrap_p(*sim_pair(grid, gm, 0.0), lrf_m, count=B, block=12, seed=33 + seed),
                         "p_rand": c.random_null(grid, gm, 0.0, count=B, seed=44 + seed)["p_rand"]}
    for blk in (1, 3):
        sens[f"block_{blk}"] = c.bootstrap_p(lm, hm, lrf_m, count=B, block=blk, seed=55 + seed + blk)
    sens["year_blocks"] = c.bootstrap_p(lm, hm, lrf_m, count=B, seed=66 + seed,
                                        labels=labels_for(grid, rule["ystart"]))
    res["sens"] = sens
    return res


def sim_pair(grid, gm, cost):
    lm, _, _ = c.simulate(grid, gm, cost)
    hm, _, _ = c.simulate(grid, np.ones(len(gm), bool), cost)
    return lm, hm


def placements(grid, in_months, cost):
    """The rule's months shifted by 0..11: net total return of each; the rule's rank (1 = best)."""
    tot = []
    for s in range(12):
        shifted = {((m - 1 + s) % 12) + 1 for m in in_months}
        lm, _, _ = c.simulate(grid, c.month_mask(grid, shifted), cost)
        tot.append(float(np.expm1(lm.sum())))
    rank = 1 + sum(t > tot[0] for t in tot[1:])
    return {"totals_by_shift": tot, "rank_of_rule": int(rank)}


def crypto_asset(close, rf, start, end):
    return c.daily_asset(close=close, rf_m=rf, start=start, end=end)


def cash_zero(close, rf, start, end, rule, cost, seed):
    """Sensitivity: idle crypto money earns 0 (Sharpe still measured above T-bills)."""
    z = crypto_asset(close, rf, start, end)
    z["lcash"] = np.zeros_like(z["lrf"])
    g = c.monthly_view(z)
    g["lcash"] = np.zeros_like(g["lrf"])
    gm = c.month_mask(g, rule["in"])
    lm, hm = sim_pair(g, gm, cost)
    return {"rule": c.summary(z, mask_for(z, rule), cost),
            "boot": c.bootstrap_p(lm, hm, np.add.reduceat(g["lrf"], g["starts"]), count=B, seed=seed),
            "p_rand": c.random_null(g, gm, cost, count=B, seed=seed)["p_rand"]}


def window_stats(a, mask):
    """Per window (stretch) of a day-window rule: its return; share up; mean; against an average stretch of the
    same length (mean daily log return x length)."""
    rr = c.runs(mask)
    w = np.array([np.expm1(a["lr"][s:s + ln].sum()) for s, ln in rr])
    lens = np.array([ln for _, ln in rr])
    base = float(np.expm1(a["lr"].mean() * lens.mean()))
    t = stats.ttest_1samp(np.log1p(w) - a["lr"].mean() * lens, 0.0)
    return {"windows": int(len(w)), "share_up": float((w > 0).mean()), "mean": float(w.mean()),
            "median": float(np.median(w)), "avg_days": float(lens.mean()), "average_same_length": base,
            "t_vs_average": float(t.statistic), "p_two_sided_vs_average": float(t.pvalue),
            "first": str(a["dates"][rr[0][0]].date()), "last": str(a["dates"][rr[-1][0] + rr[-1][1] - 1].date())}


def calendar_block(r, split):
    """Calendar-month tables for all years, before `split` and from `split` on; a Kruskal-Wallis test that all 12
    months share one distribution; and how well the early months' averages line up with the later ones."""
    early, late = r[r.index < pd.Period(split)], r[r.index >= pd.Period(split)]
    out = {"all": c.calendar_table(r), "early": c.calendar_table(early), "late": c.calendar_table(late),
           "split": split, "span": [str(r.index[0]), str(r.index[-1])]}
    for k, x in (("all", r), ("early", early), ("late", late)):
        groups = [x[x.index.month == m].to_numpy() for m in range(1, 13)]
        if all(len(g) >= 2 for g in groups):
            out[f"kruskal_p_{k}"] = float(stats.kruskal(*groups).pvalue)
    e = [out["early"][m]["mean"] for m in range(1, 13)]
    la = [out["late"][m]["mean"] for m in range(1, 13)]
    if None not in e and None not in la:
        out["corr_early_late"] = float(np.corrcoef(e, la)[0, 1])
        out["spearman_early_late"] = float(stats.spearmanr(e, la).statistic)
    return out


def main(context_only):
    d = load_all(context_only)
    rf = d["rf"]
    res = {"alpha": ALPHA, "B": B, "tests": {}, "extra": {}, "context": {}, "calendar": {}, "sens_cash0": {},
           "windows": {}}
    cost_c, cost_s = c.COST["crypto"], c.COST["spy"]

    # --- context periods (no verdict)
    ctx = {"BTC": ("2017-09-01", "2021-11-30"), "ETH": ("2017-09-01", "2021-11-30"),
           "SOL": ("2020-09-01", "2021-11-30")}
    for key, rule in list(TESTS.items()) + list(EXTRA.items()):
        out = {}
        if rule["market"] == "crypto":
            for k, (s0, s1) in ctx.items():
                out[f"{k} Binance {s0[:7]}..{s1[:7]}"] = evaluate(crypto_asset(d[k], rf, s0, s1), rule, cost_c,
                                                                  full=False)
            out["BTC Coin Metrics 2010-08..2021-11"] = evaluate(
                crypto_asset(d["cm_btc"], rf, "2010-08-01", "2021-11-30"), rule, cost_c, full=False)
            out["ETH Coin Metrics 2015-09..2021-11"] = evaluate(
                crypto_asset(d["cm_eth"], rf, "2015-09-01", "2021-11-30"), rule, cost_c, full=False)
        else:
            if key in ("T4", "F1s", "V_jan"):
                fmm = d["fm"]
                pre = fmm[fmm.index <= pd.Period("2002-10")]
                out["US market (Ken French) 1926-07..2002-10, monthly"] = evaluate(
                    c.from_monthly(pre["mkt"], rf.reindex(pre.index)), rule, cost_s, full=False)
                out["SPY 1993-02..2002-10"] = evaluate(
                    c.daily_asset(tr=d["spy"], rf_m=rf, start="1993-02-01", end="2002-10-31"), rule, cost_s,
                    full=False)
                if not context_only:
                    post = fmm[fmm.index >= pd.Period("2002-11")]
                    out[f"US market (Ken French) 2002-11..{fmm.index[-1]}, monthly"] = evaluate(
                        c.from_monthly(post["mkt"], rf.reindex(post.index)), rule, cost_s, full=False)
            if key in ("T5", "V_santa", "V_jan"):
                kf = c.daily_asset(tr=d["kfd"], rf_m=rf, start="1926-07-01", end="1971-12-31")
                out["US market (Ken French) daily 1926-07..1971-12"] = evaluate(kf, rule, cost_s, full=False)
                if not context_only:
                    kf2 = c.daily_asset(tr=d["kfd"], rf_m=rf, start="1977-01-01", end="1993-01-31")
                    out["US market (Ken French) daily 1977-01..1993-01"] = evaluate(kf2, rule, cost_s, full=False)
        res["context"][key] = out
        print("context", key, flush=True)

    if context_only:
        c.dump(res, "context_check.json")
        return

    # --- the scored periods
    s0, s1 = SCORED["crypto"]
    for key, rule in list(TESTS.items()) + list(EXTRA.items()):
        out = {}
        if rule["market"] == "crypto":
            for i, k in enumerate(CRYPTO):
                out[k] = evaluate(crypto_asset(d[k], rf, s0, s1), rule, cost_c, seed=100 * i)
                res["sens_cash0"].setdefault(key, {})[k] = cash_zero(d[k], rf, s0, s1, rule, cost_c, 77 + i)
            out["verdict_passes"] = bool(all(out[k]["passes_bar"] for k in CRYPTO))
            out["p_max"] = max(out[k]["p_max"] for k in CRYPTO)
        else:
            a0, a1 = SCORED.get(key, SCORED["T5"])
            out["SPY"] = evaluate(c.daily_asset(tr=d["spy"], rf_m=rf, start=a0, end=a1), rule, cost_s, seed=7)
            out["verdict_passes"] = out["SPY"]["passes_bar"]
            out["p_max"] = out["SPY"]["p_max"]
        (res["tests"] if key in TESTS else res["extra"])[key] = out
        print("scored", key, out["p_max"], flush=True)

    # --- day windows: is the Santa rally / January real?
    spy_all = c.daily_asset(tr=d["spy"], rf_m=rf, start="1993-02-01", end="2026-11-30")
    kf_pre = c.daily_asset(tr=d["kfd"], rf_m=rf, start="1926-07-01", end="1971-12-31")
    kf_post = c.daily_asset(tr=d["kfd"], rf_m=rf, start="1977-01-01", end="2026-09-30")
    for name, a in (("SPY 1993-2026", spy_all), ("US market 1926-1971", kf_pre), ("US market 1977-2026", kf_post)):
        res["windows"][name] = {"santa_7_days": window_stats(a, c.santa_mask(a)),
                                "yearend_window": window_stats(a, c.yearend_mask(a)),
                                "january": window_stats(a, c.month_mask(a, {1}))}

    # --- calendar-month averages
    spy_m = (1 + d["spy"]).groupby(d["spy"].index.to_period("M")).prod() - 1
    spy_m = spy_m[spy_m.index >= pd.Period("1993-02")]
    series = {
        "BTC (Coin Metrics, 2010-08 on)": (c.month_end_returns(d["cmall_btc"]), "2021-12"),
        "ETH (Coin Metrics, 2015-09 on)": (c.month_end_returns(d["cmall_eth"]), "2021-12"),
        "BTC (Binance, 2017-09 on)": (c.month_end_returns(d["BTC"]), "2021-12"),
        "ETH (Binance, 2017-09 on)": (c.month_end_returns(d["ETH"]), "2021-12"),
        "SOL (Binance, 2020-09 on)": (c.month_end_returns(d["SOL"]), "2021-12"),
        "SPY (1993-02 on)": (spy_m, "2002-11"),
        "US market (Ken French, 1926-07 on)": (d["fm"]["mkt"], "2002-11"),
    }
    for name, (r, split) in series.items():
        r = r[r.index <= pd.Period("2026-11")]
        res["calendar"][name] = calendar_block(r, split)
    res["code_hash"] = c.code_hash(["common.py", "score.py"])
    c.dump(res, "results.json")
    print("done", res["code_hash"])


if __name__ == "__main__":
    main("--context-only" in sys.argv)
