"""The scored period, run once with the frozen picks (PLAN sections 5-7): writes results.json. python -I score.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E
import runs
from common import HERE, LAST_DAY, SCORE_START
from load import binance, deribit, fill_for_engine, rates

K = 5
ALPHA = 0.05 / K
CAL_START = pd.Timestamp("2020-02-01")
VARIANTS = ("V1", "V2", "V3", "V4", "V5")
LABEL = {"V1": "BTC only, always on", "V2": "BTC + ETH, always on", "V3": "top N by trailing funding, weekly",
         "V4": "BTC + ETH, on when trailing funding > threshold, else T-bills",
         "V5": "BTC + ETH, always on, Deribit (second venue)"}


def clean(s):
    return {k: v for k, v in s.items() if not k.startswith("_")}


def params_of(frozen, v):
    p = frozen[v]["params"]
    return tuple(p) if p is not None else None


def random_timing(params, A, R, start, end, rule_total, n=E.NBOOT, chunk=2000):
    states, pts, coins = runs.v4_states(params, A, start, end)
    i0, i1 = runs.window(A, start, end)
    T = i1 - i0 + 1
    rng = np.random.default_rng(E.SEED)
    sh = [E.shuffle_spells(states[k], rng, n) for k in range(states.shape[0])]
    S, F, H, f = fill_for_engine(A)
    sl = slice(i0, i1 + 1)
    cs, cp = E.cost_rates(A["names"])
    totals = []
    for lo in range(0, n, chunk):
        st = np.stack([s[lo: lo + chunk] for s in sh], axis=1)  # (P, K, n_decisions)
        a = E.weekly_states_to_assign(st, pts, T, coins)
        r = E.simulate(S[:, sl], F[:, sl], H[:, sl], f[:, sl], R["tb"][sl], a, cs, cp, track=False)
        totals.append(np.log(r["equity"][:, -1]))
    totals = np.concatenate(totals)
    return {"p_rand": float((1 + np.sum(totals >= rule_total)) / (n + 1)),
            "random_median_cagr": float(np.exp(np.median(totals) * 365 / (T - 1)) - 1),
            "on_share_weeks": [float(s.mean()) for s in states]}


def funding_table(A, AD):
    out = {}
    for src, X in (("binance", A), ("deribit", AD)):
        for c, name in enumerate(X["names"]):
            s = pd.Series(np.where(X["ok"][c], X["f"][c], np.nan), index=X["days"]).dropna()
            s = s[s.index >= pd.Timestamp("2020-01-01")]
            g = s.groupby(s.index.year)
            out[f"{src}:{name}"] = {str(y): {"annualised_pct": float(v.mean() * 365 * 100),
                                             "share_days_negative": float((v < 0).mean()), "days": int(len(v))}
                                    for y, v in g}
    b = pd.Series(A["f"][A["names"].index("BTC")], index=A["days"])
    d = pd.Series(AD["f"][0], index=AD["days"])
    j = pd.concat([b, d], axis=1).dropna()
    j = j[j.index >= pd.Timestamp("2020-01-01")]
    out["corr_daily_binance_deribit_BTC"] = float(j.iloc[:, 0].corr(j.iloc[:, 1]))
    return out


def holding(A, R, start, end):
    out = {}
    i0, i1 = runs.window(A, start, end)
    n = i1 - i0
    for c in ("BTC", "ETH", "SOL"):
        k = A["names"].index(c)
        g = A["S"][k, i1] / A["S"][k, i0]
        path = A["S"][k, i0: i1 + 1]
        out[c] = {"cagr": float(g ** (365 / n) - 1), "end_dollars": 2000 * float(g),
                  "max_drawdown": float((path / np.maximum.accumulate(path) - 1).min())}
    sl = slice(i0 + 1, i1 + 1)
    out["tbill"] = {"cagr": E.cagr(R["tb"][sl], n), "end_dollars": 2000 * float(np.prod(1 + R["tb"][sl]))}
    out["usdc_lending"] = {"cagr": E.cagr(R["lend"][sl], n), "end_dollars": 2000 * float(np.prod(1 + R["lend"][sl]))}
    df = R["df"]
    su = df["susde_apy_pct"].dropna()
    out["susde_apy_by_year"] = {str(y): float(v.mean()) for y, v in su.groupby(su.index.year)}
    out["lend_apy_by_year"] = {str(y): float(v.mean()) for y, v in df["lend_apy_pct"].dropna().groupby(
        df["lend_apy_pct"].dropna().index.year)}
    out["tbill_pct_by_year"] = {str(y): float(v.mean()) for y, v in df["tbill_pct"].dropna().groupby(
        df["tbill_pct"].dropna().index.year)}
    return out


def main():
    frozen = json.loads((HERE / "frozen.json").read_text())
    A, AD, R = binance(LAST_DAY), deribit(LAST_DAY), rates(LAST_DAY)
    src = {v: (AD if v == "V5" else A) for v in VARIANTS}
    main_runs = {v: runs.run(v, params_of(frozen, v), src[v], R, SCORE_START, LAST_DAY) for v in VARIANTS}
    need = runs.need_mark([main_runs[v] for v in VARIANTS if v != "V5"], A)
    if need:
        print("NEED MARK-PRICE FILES (PLAN section 4):", need)
        sys.exit(2)
    res = {"scored": {}, "grid_scored": {"V3": {}, "V4": {}}, "calendar": {}, "sensitivity": {}}
    for v in VARIANTS:
        s = runs.summarise(main_runs[v])
        s["p_tbill"] = E.block_boot_p(s["_ex_tbill"])
        s["p_lend"] = E.block_boot_p(s["_ex_lend"]) if "_ex_lend" in s else None
        s["passes"] = bool(s["cagr"] > s["tbill_cagr"] and s["p_tbill"] < ALPHA and not s["liquidations"])
        s["beats_lending"] = bool(s.get("lend_cagr") is not None and s["cagr"] > s["lend_cagr"]
                                  and s["p_lend"] is not None and s["p_lend"] < ALPHA)
        s["params"] = frozen[v]["params"]
        s["label"] = LABEL[v]
        if v == "V4":
            s["random_timing"] = random_timing(params_of(frozen, v), A, R, SCORE_START, LAST_DAY,
                                               float(np.log(main_runs[v]["equity"][0, -1])))
        res["scored"][v] = clean(s)
        print(v, {k: res["scored"][v][k] for k in ("cagr", "tbill_cagr", "p_tbill", "p_lend", "passes")}, flush=True)
    for v, grid in (("V3", runs.GRID3), ("V4", runs.GRID4)):
        for p in grid:
            s = runs.summarise(runs.run(v, p, A, R, SCORE_START, LAST_DAY))
            s["p_tbill"] = E.block_boot_p(s["_ex_tbill"])
            res["grid_scored"][v][str(p)] = clean(s)
    for v in VARIANTS:
        r = runs.run(v, params_of(frozen, v), src[v], R, CAL_START, LAST_DAY)
        y = runs.yearly(r)
        res["calendar"][v] = {str(k): {c: (None if pd.isna(x) else float(x)) for c, x in row.items()}
                              for k, row in y.iterrows()}
        res["calendar"][v]["_liquidations"] = runs.summarise(r)["liquidations"]
        res["calendar"][v]["_closest_call"] = runs.summarise(r)["closest_call"]
    A_last = binance(LAST_DAY, use_mark=False)
    sens = {"lev1.5": {"lev": 1.5}, "lev3": {"lev": 3.0}, "lev5": {"lev": 5.0}, "margin_tbills": {"margin_tb": True},
            "costs_x2": {"cost_mult": 2.0}, "mmr_0.5pct": {"mmr": 0.005}}
    for v in VARIANTS:
        res["sensitivity"][v] = {}
        for name, kw in sens.items():
            s = runs.summarise(runs.run(v, params_of(frozen, v), src[v], R, SCORE_START, LAST_DAY, **kw))
            res["sensitivity"][v][name] = {"cagr": s["cagr"], "liquidations": s["liquidations"],
                                           "closest_call": s["closest_call"], "max_drawdown": s["max_drawdown"]}
        if v != "V5":
            s = runs.summarise(runs.run(v, params_of(frozen, v), A_last, R, SCORE_START, LAST_DAY))
            res["sensitivity"][v]["last_price_highs"] = {"cagr": s["cagr"], "liquidations": s["liquidations"],
                                                         "closest_call": s["closest_call"]}
    res["funding"] = funding_table(A, AD)
    res["context"] = holding(A, R, SCORE_START, LAST_DAY)
    res["alpha"] = ALPHA
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("results.json written")


if __name__ == "__main__":
    main()
