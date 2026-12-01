"""Tuning on the fit period only (PLAN section 5): every series is cut at Sep 30, 2025 before anything is computed.
Writes fit_results.json and frozen.json. python -I fit.py"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE
from engine import BASE, rule_schedule, run, sharpe, trailing_gap, weekly
from load import FIT_D0, FIT_END, FIXED, GRID, grid_point, make_coins, panel, tbill_daily, universe

SETS = {"BTC": ["BTC"], "BTC+ETH+SOL": ["BTC", "ETH", "SOL"]}


def schedules(names, grid, d0, d1, cut):
    out = []
    for c in names:
        p = panel(c, cut)
        rows = []
        for g in grid:
            X, Y, D = grid_point(g)
            G = trailing_gap(p, D).loc[d0:d1].values
            rows.append(rule_schedule(G, X, Y))
        out.append(np.array(rows, np.int8))
    return out


def slot_weighted_returns(r, coins, C):
    """Daily returns of the slots that exist (coin listed on both venues), days 1..T-1."""
    se = r["slot_equity"]  # (n, B, T)
    n = se.shape[0]
    alive = np.array([c.alive for c in coins])  # (n, T)
    prev = np.concatenate([np.full(se.shape[:2] + (1,), C / n), se[:, :, 1:-1]], axis=2)
    w = alive[:, None, 1:]
    num = ((se[:, :, 1:] - prev) * w).sum(0)
    den = (prev * w).sum(0)
    return np.where(den > 0, num / np.where(den > 0, den, 1), 0.0)  # (B, T-1)


def evaluate(names, grid, d0, d1, cut, prm=BASE):
    coins = make_coins(names, d0, d1, cut)
    tgt = schedules(names, grid, d0, d1, cut)
    r = run(coins, tgt, prm, track=True, slot_track=True)
    need = sorted({(e[1], e[2][:7]) for e in r["events"] if e[0] == "liquidation" and e[4] == "BN" and not e[5]})
    if need:
        print("BN-leg liquidations flagged on last price; fetch their mark-price candles first:")
        for c, m in need:
            print(f"  python -I fetch.py mark {c}USDT {m}")
        sys.exit(2)
    days = coins[0].days
    ret = slot_weighted_returns(r, coins, prm["C"])
    tb = tbill_daily(days, cut)[1:]
    tbw = weekly(tb)
    res = []
    for b, g in enumerate(grid):
        w = weekly(ret[b])
        growth = np.prod(1 + ret[b])
        yrs = len(ret[b]) / 365
        liq_ev = [e for e in r["events"] if e[0] == "liquidation" and e[3] == b]
        close = [e for e in r["events"] if e[0] == "closest" and e[3] == b]
        res.append({
            "X": grid_point(g)[0], "Y": grid_point(g)[1], "D": grid_point(g)[2],
            "sharpe_excess_tbill": round(sharpe(w - tbw), 3),
            "cagr_pct": round((growth ** (1 / yrs) - 1) * 100, 2),
            "tbill_cagr_pct": round((np.prod(1 + tb) ** (1 / yrs) - 1) * 100, 2),
            "opens": int(r["opens"][b]), "coin_days_on": int(r["days_on"][b]),
            "liquidations": int(r["liq"][b]), "liquidation_events": [e[1:3] + (e[4],) for e in liq_ev],
            "closest_call_pct": round(float(r["minbuf"][b]) * 100, 1) if np.isfinite(r["minbuf"][b]) else None,
            "closest_call": list(close[-1][1:3]) + [close[-1][5]] if close else None,
            "funding_usd": round(float(r["funding"][b]), 1),
            "trading_cost_usd": round(float(r["trading_cost"][b]), 1),
            "transfer_cost_usd": round(float(r["xfer_cost"][b]), 1), "transfers": int(r["n_xfer"][b]),
            "rebalances": int(r["rebal"][b]),
        })
    return res


def pick(res):
    best = max(res, key=lambda x: (x["sharpe_excess_tbill"] if np.isfinite(x["sharpe_excess_tbill"]) else -1e9))
    fixed = next(x for x in res if (x["X"], x["Y"], x["D"]) == FIXED)
    chosen = fixed if fixed["sharpe_excess_tbill"] >= best["sharpe_excess_tbill"] - 0.05 else best
    return chosen, best


def main():
    sets = {**SETS, "top10": universe()["top10"]}
    out, frozen = {"fit_period": [str(FIT_D0.date()), str(FIT_END.date())], "sets": {}}, {}
    for name, coins in sets.items():
        res = evaluate(coins, GRID, FIT_D0, FIT_END, FIT_END)
        chosen, best = pick(res)
        out["sets"][name] = {"coins": coins, "grid": res,
                             "chosen": {k: chosen[k] for k in ("X", "Y", "D", "sharpe_excess_tbill")},
                             "best": {k: best[k] for k in ("X", "Y", "D", "sharpe_excess_tbill")}}
        print(name, "chosen", out["sets"][name]["chosen"], "best", out["sets"][name]["best"], flush=True)
    sel = {k: out["sets"][k]["chosen"] for k in sets}
    frozen = {
        "V1": {"coins": sets["BTC"], **{k: sel["BTC"][k] for k in "XYD"}, "tuned": True},
        "V2": {"coins": sets["BTC+ETH+SOL"], **{k: sel["BTC+ETH+SOL"][k] for k in "XYD"}, "tuned": True},
        "V3": {"coins": sets["top10"], **{k: sel["top10"][k] for k in "XYD"}, "tuned": True},
        "V4": {"coins": sets["BTC+ETH+SOL"], "X": FIXED[0], "Y": FIXED[1], "D": FIXED[2], "tuned": False},
        "V5": {"coins": sets["top10"], "X": FIXED[0], "Y": FIXED[1], "D": FIXED[2], "tuned": False},
        "leverage": BASE["L"], "costs": "taker", "capital_usd": BASE["C"],
    }
    (HERE / "fit_results.json").write_text(json.dumps(out, indent=1) + "\n")
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1) + "\n")


if __name__ == "__main__":
    main()
