"""The scored period, once (PLAN sections 5-7): Oct 1, 2025 - Nov 29, 2026 with the frozen settings.
Writes results.json. python -I score.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE
from engine import BASE, MAKER, block_bootstrap, random_schedules, rule_schedule, run, sharpe, trailing_gap, weekly
from load import FIT_D0, LAST_DAY, SCORE_D0, daily_returns, make_coins, panel, rates, tbill_daily

K_TESTS = 5
LEVEL = 0.05 / K_TESTS
N_RAND = 10_000
SEED = 20261201


def schedules(coins, X, Y, D, d0, d1):
    tg, Gs = [], []
    for c in coins:
        G = trailing_gap(panel(c), D).loc[d0:d1].values
        tg.append(rule_schedule(G, X, Y)[None, :])
        Gs.append(G)
    return tg, Gs


def need_mark(events):
    return sorted({(e[1], e[2][:7]) for e in events if e[0] == "liquidation" and e[4] == "BN" and not e[5]})


def summary(r, days, prm, tb, lend):
    eq = r["equity"][0]
    ret = daily_returns(eq, prm["C"])[0]
    yrs = len(ret) / 365
    w, tbw, lw = weekly(ret), weekly(tb), weekly(lend)
    d_tb = np.log1p(w) - np.log1p(tbw)
    d_ln = np.log1p(w) - np.log1p(lw)
    p_tb, share_tb = block_bootstrap(d_tb)
    p_ln, share_ln = block_bootstrap(d_ln)
    path = np.concatenate([[prm["C"]], eq[1:]])
    dd = float((path / np.maximum.accumulate(path) - 1).min())
    ev = r.get("events", [])
    liq = [list(e[1:3]) + [e[4]] for e in ev if e[0] == "liquidation" and e[3] == 0]
    close = [e for e in ev if e[0] == "closest" and e[3] == 0]
    cagr = float(np.prod(1 + ret) ** (1 / yrs) - 1)
    tb_cagr = float(np.prod(1 + tb) ** (1 / yrs) - 1)
    ln_cagr = float(np.prod(1 + lend) ** (1 / yrs) - 1)
    wk_days = pd.date_range(days[1], periods=len(w), freq="7D")
    worst = int(np.argmin(w))
    return {
        "cagr_pct": round(cagr * 100, 2), "end_usd": round(float(eq[-1]) / prm["C"] * 2000, 0),
        "end_usd_own_capital": round(float(eq[-1]), 1),
        "tbill_cagr_pct": round(tb_cagr * 100, 2), "lend_cagr_pct": round(ln_cagr * 100, 2),
        "excess_vs_tbill_pts": round((cagr - tb_cagr) * 100, 2), "excess_vs_lend_pts": round((cagr - ln_cagr) * 100, 2),
        "p_vs_tbill": round(p_tb, 4), "share_resamples_not_beating_tbill": round(share_tb, 4),
        "p_vs_lend": round(p_ln, 4), "share_resamples_not_beating_lend": round(share_ln, 4),
        "sharpe_excess_tbill": round(sharpe(w - tbw), 2),
        "worst_week_pct": round(float(w[worst]) * 100, 2), "worst_week_start": str(wk_days[worst].date()),
        "losing_weeks": int((w < 0).sum()), "weeks_below_tbill": int((w < tbw).sum()), "weeks": int(len(w)),
        "max_drawdown_pct": round(dd * 100, 2),
        "opens": int(r["opens"][0]), "coin_days_on": int(r["days_on"][0]),
        "funding_usd": round(float(r["funding"][0]), 1), "trading_cost_usd": round(float(r["trading_cost"][0]), 1),
        "transfer_cost_usd": round(float(r["xfer_cost"][0]), 1), "transfers": int(r["n_xfer"][0]),
        "rebalances": int(r["rebal"][0]), "liquidations": int(r["liq"][0]), "liquidation_events": liq,
        "closest_call_pct": round(float(r["minbuf"][0]) * 100, 1) if np.isfinite(r["minbuf"][0]) else None,
        "closest_call": [close[-1][1], close[-1][2], close[-1][5]] if close else None,
        "weekly_returns_pct": [round(float(x) * 100, 4) for x in w],
    }


def one_run(coins_, X, Y, D, d0, d1, prm, track=True):
    coins = make_coins(coins_, d0, d1)
    tg, Gs = schedules(coins_, X, Y, D, d0, d1)
    tb = tbill_daily(coins[0].days)
    return coins, tg, Gs, run(coins, tg, prm, tbill=tb, track=track)


def main():
    fr = json.loads((HERE / "frozen.json").read_text())
    rt = rates()
    days_all = pd.date_range(SCORE_D0, LAST_DAY, freq="D")
    tb = (rt["tbill_pct"].reindex(days_all).ffill().values / 100 / 365)[1:]
    lend = (rt["lend_apy_pct"].reindex(days_all).ffill().values / 100 / 365)[1:]
    out = {"scored_period": [str(days_all[1].date()), str(LAST_DAY.date())], "k": K_TESTS, "level": LEVEL,
           "variants": {}, "sensitivities": {}, "quarters": {}, "context": {}}
    rng = np.random.default_rng(SEED)
    for v in ("V1", "V2", "V3", "V4", "V5"):
        f = fr[v]
        coins, tg, Gs, r = one_run(f["coins"], f["X"], f["Y"], f["D"], SCORE_D0, LAST_DAY, BASE)
        nm = need_mark(r["events"])
        if nm:
            for c, m in nm:
                print(f"  python -I fetch.py mark {c}USDT {m}")
            sys.exit(2)
        s = summary(r, coins[0].days, BASE, tb, lend)
        # random open/close timing with the same time in market (uncentred position)
        rand = [random_schedules(tg[i][0], Gs[i], N_RAND, rng) for i in range(len(coins))]
        rr = run(coins, rand, BASE, tbill=tbill_daily(coins[0].days))
        fin = rr["equity"][:, -1]
        s["random_timing"] = {"p_rand": round(float((1 + np.sum(fin >= r["equity"][0, -1])) / (N_RAND + 1)), 4),
                              "median_random_end_usd": round(float(np.median(fin)), 1),
                              "random_runs_liquidated_share": round(float((rr["liq"] > 0).mean()), 4)}
        s["passes"] = bool(s["cagr_pct"] > s["tbill_cagr_pct"] and s["p_vs_tbill"] < LEVEL and s["liquidations"] == 0)
        s["verdict"] = "PASS" if s["passes"] else "no evidence"
        s["settings"] = f
        out["variants"][v] = s
        print(v, {k: s[k] for k in ("cagr_pct", "tbill_cagr_pct", "p_vs_tbill", "liquidations", "verdict")},
              "p_rand", s["random_timing"]["p_rand"], flush=True)
        # sensitivities (shown, not tested)
        sens = {}
        for name, prm in (("maker", {**BASE, **MAKER}), ("costs_x2", {**BASE, "cost_mult": 2.0}),
                          ("lev_1x", {**BASE, "L": 1.0}), ("lev_3x", {**BASE, "L": 3.0}),
                          ("lev_5x", {**BASE, "L": 5.0}), ("idle_earns_tbill", {**BASE, "idle_tbill": True}),
                          ("capital_700", {**BASE, "C": 700.0}), ("capital_20000", {**BASE, "C": 20000.0})):
            _, _, _, rs = one_run(f["coins"], f["X"], f["Y"], f["D"], SCORE_D0, LAST_DAY, prm)
            ss = summary(rs, coins[0].days, prm, tb, lend)
            sens[name] = {k: ss[k] for k in ("cagr_pct", "end_usd_own_capital", "excess_vs_tbill_pts", "p_vs_tbill",
                                             "liquidations", "liquidation_events", "closest_call_pct",
                                             "closest_call", "trading_cost_usd", "transfer_cost_usd", "transfers")}
        out["sensitivities"][v] = sens
        # one continuous run from the first fit decision (quarterly table; fit quarters are in-sample for V1-V3)
        cc, _, _, rc = one_run(f["coins"], f["X"], f["Y"], f["D"], FIT_D0, LAST_DAY, BASE)
        ret = pd.Series(daily_returns(rc["equity"][0], BASE["C"])[0], index=cc[0].days[1:])
        tbc = pd.Series(tbill_daily(cc[0].days)[1:], index=cc[0].days[1:])
        q = pd.DataFrame({"rule": (1 + ret).groupby(ret.index.to_period("Q")).prod() - 1,
                          "tbill": (1 + tbc).groupby(tbc.index.to_period("Q")).prod() - 1})
        out["quarters"][v] = {str(k): {"rule_pct": round(a * 100, 2), "tbill_pct": round(b * 100, 2)}
                              for k, (a, b) in q.iterrows()}
        out["quarters"][v]["liquidations_whole_run"] = [list(e[1:3]) + [e[4]] for e in rc["events"]
                                                         if e[0] == "liquidation"]
    # context: holding BTC and SOL (Binance spot, no costs)
    for col, name in (("btc_spot", "hold_BTC"), ("sol_spot", "hold_SOL")):
        px = rt[col].reindex(days_all)
        growth = float(px.iloc[-1] / px.iloc[0])
        path = px / px.cummax() - 1
        out["context"][name] = {"cagr_pct": round((growth ** (365 / (len(days_all) - 1)) - 1) * 100, 1),
                                "end_usd": round(2000 * growth), "max_drawdown_pct": round(float(path.min()) * 100, 1)}
    out["context"]["tbill"] = {"cagr_pct": round((np.prod(1 + tb) ** (365 / len(tb)) - 1) * 100, 2),
                               "end_usd": round(2000 * float(np.prod(1 + tb)))}
    out["context"]["usdc_lending_aave_v3"] = {"cagr_pct": round((np.prod(1 + lend) ** (365 / len(lend)) - 1) * 100, 2),
                                              "end_usd": round(2000 * float(np.prod(1 + lend)))}
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
