"""The fit period only (UTC days up to 2022-11-30): choose the BTC rule (variant 2) and the alt-pick direction
(variant 4); write train_results.json and frozen.json. Every input is cut at 2022-12-01 00:00 UTC (Binance prices at
2022-12-01 01:00, the end of the last fit rule day) before anything is computed. Usage: python -I train.py ROOT
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIT_FIRST = pd.Timestamp("2018-01-01", tz="UTC")
CUT = C.FIT_END  # 2022-12-01 00:00 UTC
PX_CUT = CUT + pd.Timedelta(hours=1)  # the 01:00 open of Dec 1 ends the last fit rule day


def rule_stats(pos, r, start_pos=0.0):
    net = C.strategy_returns(pos, r, start_pos=start_pos)
    years = len(net) / 365.0
    sw = C.switches(pos, start_pos)
    return net, {"cagr": float(C.cagr(net, 365)), "sharpe": float(C.sharpe(net, 365)),
                 "max_dd": C.max_drawdown(net), "end_2000": float(2000 * np.prod(1 + net)),
                 "time_in": float(np.mean(pos)), "switches": sw, "switches_a_year": sw / years}


def main(root):
    cache = {}
    cache["BTC"] = C.binance_hourly(root, "BTCUSDT")
    cache["BTC"] = cache["BTC"][cache["BTC"].index <= PX_CUT]
    P = {}
    for coin in C.COINS:
        if coin != "BTC":
            bn = C.binance_hourly(root, f"{coin}USDT")
            cache[coin] = bn[bn.index <= PX_CUT]
        p = C.hourly_premium(root, coin, cache, upto=CUT)
        assert p.index.max() < CUT
        P[coin] = C.daily_premium(p)

    # Variant 2: the BTC rule candidates on fit rule days 2018-01-01 .. 2022-11-30.
    px = C.rule_day_prices(cache["BTC"])
    r = C.day_returns(px)
    r = r[(r.index >= FIT_FIRST) & (r.index < CUT)]
    days = r.index
    out = {"fit_rule_days": [str(days.min().date()), str(days.max().date()), int(len(days))], "v2": {}}
    _, hold = rule_stats(np.ones(len(days)), r.values)
    out["v2"]["hold_BTC"] = hold
    for kind, x in C.CANDIDATES:
        pos = C.positions(P["BTC"], days, kind, x)
        _, st = rule_stats(pos, r.values)
        st.update(kind=kind, x=x)
        out["v2"][f"{kind} {x}"] = st
    # The tie rule, applied once over all candidates: the best Sharpe, then fewer switches within 0.01 of it.
    cands = [v for k, v in out["v2"].items() if k != "hold_BTC"]
    top = max(v["sharpe"] for v in cands)
    near = [v for v in cands if v["sharpe"] >= top - 0.01]
    chosen = min(near, key=lambda v: (v["switches"], -v["sharpe"]))

    # Context on the fit period (no choice made from it): the chosen rule on SOL with SOL's own premium.
    pxs = C.rule_day_prices(cache["SOL"])
    rs = C.day_returns(pxs)
    sol_days = rs.index[(rs.index >= P["SOL"].index.min() + pd.Timedelta(days=1)) & (rs.index < CUT)]
    pos = C.positions(P["SOL"], sol_days, chosen["kind"], chosen["x"])
    _, st_sol = rule_stats(pos, rs.reindex(sol_days).values)
    _, st_sol_hold = rule_stats(np.ones(len(sol_days)), rs.reindex(sol_days).values)
    out["v3_fit_context"] = {"days": [str(sol_days.min().date()), str(sol_days.max().date()), int(len(sol_days))],
                             "rule_on_SOL": st_sol, "hold_SOL": st_sol_hold}

    # Variant 4: the weekly alt pick, direction chosen on fit weeks (Thursdays 2018-01-04 .. 2022-11-24).
    thursdays = pd.date_range("2018-01-04", "2022-11-24", freq="7D", tz="UTC")
    E = C.alt_week_table(P, thursdays)
    pxa = {c: C.rule_day_prices(C.binance_frame(root, c, cache)) for c in ["ETH", "XRP", "SOL"]}
    R = C.weekly_alt_returns(pxa, thursdays)
    E = E.where(R.notna())
    keep = E.notna().any(axis=1)  # a week with no tradable alt (exchange outage) is left out of both sides
    dropped = [str(t.date()) for t in thursdays[~keep.values]]
    E, R, thursdays = E[keep], R[keep], thursdays[keep.values]
    low = [E.loc[t].idxmin() for t in thursdays]
    high = [E.loc[t].idxmax() for t in thursdays]
    v4 = {}
    for name, ch in [("lowest", low), ("highest", high)]:
        w = C.pick_returns(ch, R)
        v4[name] = {"cagr": float(C.cagr(w, 52)), "sharpe": float(C.sharpe(w, 52)), "max_dd": C.max_drawdown(w),
                    "end_2000": float(2000 * np.prod(1 + w)),
                    "switch_weeks": int(sum(a != b for a, b in zip(ch[1:], ch[:-1])))}
    ew = C.equal_weight_returns(E, R)
    v4["equal_weight"] = {"cagr": float(C.cagr(ew, 52)), "sharpe": float(C.sharpe(ew, 52)),
                          "max_dd": C.max_drawdown(ew), "end_2000": float(2000 * np.prod(1 + ew))}
    v4["weeks"] = int(len(thursdays))
    v4["weeks_dropped_no_tradable_alt"] = dropped
    direction = "lowest" if v4["lowest"]["sharpe"] >= v4["highest"]["sharpe"] else "highest"
    out["v4"] = v4

    frozen = {"v2_btc_rule": {"kind": chosen["kind"], "x": chosen["x"], "fit_sharpe": chosen["sharpe"],
                              "fit_cagr": chosen["cagr"], "fit_hold_sharpe": hold["sharpe"],
                              "fit_hold_cagr": hold["cagr"]},
              "v3_sol_rule": {"kind": chosen["kind"], "x": chosen["x"], "signal": "SOL's own daily premium"},
              "v4_alt_pick": {"direction": direction, "fit_sharpe": v4[direction]["sharpe"],
                              "fit_equal_weight_sharpe": v4["equal_weight"]["sharpe"]},
              "note": "chosen on fit days 2018-01-01 .. 2022-11-30 only; scored once on 2022-12-01 .. 2026-11-25"}
    with open(os.path.join(HERE, "train_results.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(HERE, "frozen.json"), "w") as f:
        json.dump(frozen, f, indent=1)
    print(json.dumps(frozen, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
