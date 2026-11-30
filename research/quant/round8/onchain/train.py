"""Fit period only (2011-01-01 to 2020-11-30): choose variant 3's X and freeze every choice (PLAN sections 2-6).
Every series is cut at 2020-11-30 before anything is computed. Writes train_results.json and frozen.json.
Usage: python -I train.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402

CUT = C.FIT_END
XS = [1.0, 1.1, 1.2]


def main():
    cm = C.load_cm("btc").loc[:CUT]
    sg = C.signals(cm, end=CUT)
    cal = sg.index
    rb = sg["price"].pct_change().fillna(0.0)
    rc = C.bill_returns(cal)
    mvrv_prev = sg["mvrv"].shift(C.LAG_TRADE)
    starts = pd.date_range("2011-01-01", "2016-11-01", freq="MS")
    rows = {x: [] for x in XS}
    never = {x: 0 for x in XS}
    for s in starts:
        e = s + pd.DateOffset(years=4) - pd.Timedelta(days=1)
        assert e <= CUT
        ix = (cal >= s) & (cal <= e)
        T = int(ix.sum())
        b = C.buy_mask(T)
        r1, r0, mp = rb[ix].values, rc[ix].values, mvrv_prev[ix].values
        Vp, _, _ = C.dca(r1, r0, b, C.dca_targets("plain", mp), C.DCA_AMOUNT)
        for x in XS:
            Vf, BVf, _ = C.dca(r1, r0, b, C.dca_targets("floor", mp, X=x), C.DCA_AMOUNT)
            rows[x].append(float(Vf[0, -1] / Vp[0, -1]))
            never[x] += int(BVf[0, -1] == 0)
    res = {"windows": len(starts), "first_start": str(starts[0].date()), "last_start": str(starts[-1].date()),
           "by_X": {}}
    for x in XS:
        a = np.array(rows[x])
        res["by_X"][str(x)] = {"median_ratio": round(float(np.median(a)), 4), "mean_ratio": round(float(a.mean()), 4),
                               "min": round(float(a.min()), 4), "max": round(float(a.max()), 4),
                               "share_windows_ratio_gt_1": round(float((a > 1).mean()), 4),
                               "windows_never_bought": never[x]}
    med = {x: res["by_X"][str(x)]["median_ratio"] for x in XS}
    best = max(med.values())
    chosen = min(x for x in XS if med[x] >= best - 0.01)
    res["chosen_X"] = chosen
    res["rule"] = "highest median ratio; within 0.01 of the best, the lower X"
    with open(os.path.join(C.HERE, "train_results.json"), "w") as f:
        json.dump(res, f, indent=1)

    frozen = {
        "costs_per_side": C.COST, "lag_trade_days": C.LAG_TRADE,
        "score_period_closes": [str(C.SCORE_START.date()), str(C.SCORE_END.date())],
        "dca_first_buy": "2020-12-01", "dca_every_days": 7, "dca_amount": C.DCA_AMOUNT, "lump": C.LUMP,
        "v1_mvrv_bands": {"buy_below": 1.0, "sell_above": 3.5, "shown_alongside_sell_above": 3.7},
        "v2_scaled_dca": {"multipliers": "3 if MVRV<1; 2 if <1.5; 1 if <2.5; 0.5 if <=3.5; else 0",
                          "cap": "the cash pot", "never_sells": True},
        "v3_floor_dca": {"X": chosen, "buy": "whole pot when last known MVRV < X", "never_sells": True},
        "v4_puell_bands": {"buy_below": 0.5, "sell_above": 4.0},
        "v5_halving": {"months_in": 18, "shown_alongside_months": [12, 24],
                       "halvings": [str(h.date()) for h in C.HALVINGS]},
        "state_machine_start": "2010-07-18 in T-bills (Puell: its first value 2011-07-17)",
        "k": 5, "alpha_each": 0.01, "bootstrap": {"resamples": 10000, "block_months": 3, "seed": 20261130},
        "random_timing": {"draws": 10000, "seed": 20261131},
    }
    with open(os.path.join(C.HERE, "frozen.json"), "w") as f:
        json.dump(frozen, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
