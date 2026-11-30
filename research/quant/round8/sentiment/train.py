"""Fit period only (PLAN sections 2-3): choose v5's "far above the model" level X on 2012-2020 and freeze every
choice. Every series is cut at 2020-11-30 before anything is computed. Writes train_results.json and frozen.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402

GRID = [1.5, 2.0, 3.0, 4.0]


def main():
    fit_end = C.HR_FIT[1]
    with open(os.path.join(C.HERE, "checks.json")) as f:
        chk = json.load(f)
    cm_lag = C.CM_LAG + (1 if chk["coinmetrics_btc"]["data_rule_b_trips"] else 0)
    fng_lag = C.FNG_LAG + (1 if chk["fng"]["data_rule_c_trips"] else 0)
    use_bills = "treasury" if chk["data_rule_e_trips"] else "irx"

    bf = C.btc_frame(end=fit_end)
    assert bf.index[-1] == fit_end
    cal = bf.index
    rb = bf["price"].pct_change().fillna(0.0).values
    rc = C.bill_returns(cal, use=use_bills).values
    dev = C.s2f_deviation(bf["price"], bf["model_price"], cm_lag=cm_lag)
    pos = {x: C.position_from_state(C.state_machine(dev, 1.0, x)).values.astype(float) for x in GRID}

    starts = pd.date_range("2012-01-01", "2016-11-01", freq="MS")
    res = {str(x): [] for x in GRID}
    for s in starts:
        e = s + pd.DateOffset(years=4) - pd.Timedelta(days=1)
        w = (cal >= s) & (cal <= e)
        hold = np.sum(np.log1p(C.lump_returns(np.ones(w.sum()), rb[w], rc[w])))
        for x in GRID:
            rule = np.sum(np.log1p(C.lump_returns(pos[x][w], rb[w], rc[w])))
            res[str(x)].append(rule - hold)
    summ = {x: {"median_log_ratio_vs_hold": round(float(np.median(v)), 4),
                "share_windows_beating_hold": round(float(np.mean(np.array(v) > 0)), 4),
                "min": round(float(np.min(v)), 4), "max": round(float(np.max(v)), 4)} for x, v in res.items()}
    best = max(float(np.median(v)) for v in res.values())
    chosen = max(x for x in GRID if float(np.median(res[str(x)])) >= best - 0.01)
    # in-sample switches of each X on the fit period (dates only)
    sw = {}
    for x in GRID:
        p = pos[x]
        ch = np.flatnonzero(np.diff(np.concatenate([[0], p])) != 0)
        sw[str(x)] = {"switches_2012_on": int(sum(cal[i] >= pd.Timestamp("2012-01-01") for i in ch)),
                      "days_in_btc_share_2012_on": round(float(p[cal >= pd.Timestamp("2012-01-01")].mean()), 4)}
    out = {"windows": len(starts), "first_window": str(starts[0].date()), "last_window": str(starts[-1].date()),
           "grid": summ, "chosen_X": chosen, "in_sample_switching": sw, "data_cut_at": str(fit_end.date())}
    with open(os.path.join(C.HERE, "train_results.json"), "w") as f:
        json.dump(out, f, indent=1)

    frozen = {
        "costs_each_side": C.COST,
        "fng_lag_days": fng_lag, "cm_lag_days": cm_lag, "tbills": use_bills,
        "v1_v3_fng_bands": {"buy_below": C.FG_LO, "sell_above": C.FG_HI, "start_state": 0,
                            "history_from": "2018-02-01"},
        "v2_tiered_dca": {"weekly": C.DCA_AMOUNT, "multipliers": C.TIER, "cap": "cash in the pot", "sells": False,
                          "shown_alt": "sell 5% of coins each Extreme Greed buy day"},
        "v4_hash_ribbons": {"hr_sma": [30, 60], "price_sma": [10, 20], "exit": "next capitulation start",
                            "shown_alt": "hold 365 days after each buy"},
        "v5_s2f": {"A": C.S2F_A, "B": C.S2F_B, "lost_coins": C.LOST, "flow_days": 365, "buy_below": 1.0,
                   "X": chosen},
        "score_periods": {"fng": [str(C.FG_SCORE[0].date()), str(C.FG_SCORE[1].date())],
                          "hr_s2f": [str(C.HR_SCORE[0].date()), str(C.HR_SCORE[1].date())]},
        "bootstrap": {"block_months": 3, "resamples": 10000, "seed": 20261130},
        "random_timing": {"draws": 10000, "seed": 20261131},
        "alpha_each": 0.01, "k": 5,
    }
    with open(os.path.join(C.HERE, "frozen.json"), "w") as f:
        json.dump(frozen, f, indent=1)
    print(json.dumps(out, indent=1))
    print("frozen:", json.dumps(frozen))


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
