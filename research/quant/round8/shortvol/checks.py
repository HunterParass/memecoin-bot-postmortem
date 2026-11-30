"""Data checks before any strategy return (PLAN.md section 3): rows, dates, gaps, cross-source level agreement, the
calendar, and what CBOE's SHORTVOL index is. Fund returns are only touched on the fit years (to 2016) to identify
SHORTVOL; on later days only levels of the same quantity from two sources are compared. Writes checks.json.

Run: /home/user/ClaudeBot/.venv/bin/python -I checks.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def file_stats(s):
    s = s.dropna()
    gaps = np.diff(s.index.values).astype("timedelta64[D]").astype(int)
    return {"rows": int(len(s)), "first": str(s.index[0].date()), "last": str(s.index[-1].date()),
            "gaps_over_5_days": int((gaps > 5).sum()), "max_gap_days": int(gaps.max()) if len(gaps) else 0}


def agree(a, b, tol=0.005):
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    rel = (j.iloc[:, 0] / j.iloc[:, 1] - 1).abs()
    return {"common_days": int(len(j)), "share_over_0.5pct": float((rel > tol).mean()),
            "max_rel_diff": float(rel.max()), "worst_day": str(rel.idxmax().date()) if len(rel) else None}


def main():
    out = {"files": {}, "cross": {}, "notes": []}
    for sym in ["VIX", "VIX3M", "SPVXSP", "SHORTVOL"]:
        out["files"]["cboe_" + sym] = file_stats(C.load_cboe(sym))
    for t in ["SVXY", "VIXY", "UVXY", "VXX", "SVIX", "SPY", "^IRX", "^VIX", "^VIX3M", "BTC-USD", "SOL-USD"]:
        df = C.load_yahoo(t)
        st = file_stats(df["close"])
        st["dropped_rows"] = int(df.attrs["dropped"])
        st["missing_open"] = int(df["open"].isna().sum())
        st["dividend_days"] = int((df["div"] > 0).sum())
        st["splits"] = C.splits(t)
        # adjusted close / close should only move on dividend days (splits are in both)
        ratio = (df["adj"] / df["close"]).dropna()
        moves = ratio.pct_change().abs() > 1e-6
        off = moves & (df["div"].reindex(ratio.index) == 0)
        st["adj_ratio_moves_off_dividend_days"] = int(off.sum())
        st["adj_ratio_max_move_off_dividend_days"] = float(ratio.pct_change().abs()[off].max()) if off.any() else 0.0
        out["files"]["yahoo_" + t] = st

    out["cross"]["VIX_cboe_vs_yahoo"] = agree(C.load_cboe("VIX"), C.load_yahoo("^VIX")["close"])
    out["cross"]["VIX3M_cboe_vs_yahoo"] = agree(C.load_cboe("VIX3M"), C.load_yahoo("^VIX3M")["close"])
    y3 = C.load_yahoo("^VIX3M")["close"]
    out["cross"]["VIX3M_yahoo_rows_before_cboe"] = int((y3.index < C.load_cboe("VIX3M").index[0]).sum())

    # the calendar: SVXY's days against SPY's
    spy_days = C.calendar()
    for t in ["SVXY", "VIXY", "SVIX"]:
        fd = C.load_yahoo(t).index
        sd = spy_days[spy_days >= fd[0]]
        out["cross"][f"calendar_{t}_vs_SPY"] = {"fund_days_not_in_spy": int(len(fd.difference(sd))),
                                                "spy_days_not_in_fund": int(len(sd.difference(fd)))}

    # what SHORTVOL is: daily-return correlation with the long 1x fund VIXY and with SVXY, fit years only
    sv = C.load_cboe("SHORTVOL")
    svr = sv.pct_change()
    for t, a in [("VIXY", "2011-01-05"), ("SVXY", "2011-10-05")]:
        fr = C.fund_returns(t)
        j = pd.concat([svr, fr], axis=1, join="inner").dropna()
        j = j[(j.index >= a) & (j.index <= C.FIT_END)]
        wk = (1 + j).groupby(pd.Grouper(freq="W-FRI")).prod() - 1
        out["cross"][f"SHORTVOL_vs_{t}_fit_years"] = {"days": int(len(j)),
                                                      "daily_corr": float(j.corr().iloc[0, 1]),
                                                      "weekly_corr": float(wk.corr().iloc[0, 1])}
    # SHORTVOL against CBOE's short SPVXSP file: only the spread of the level ratio (same index or not)
    sp = C.load_cboe("SPVXSP")
    j = pd.concat([sv, sp], axis=1, join="inner").dropna()
    ratio = j.iloc[:, 0] / j.iloc[:, 1]
    out["cross"]["SHORTVOL_over_SPVXSP"] = {"common_days": int(len(j)),
                                            "ratio_rel_range": float(ratio.max() / ratio.min() - 1)}

    # VIX futures
    vx = C.load_vx()
    f1, f2 = C.front_second(vx, spy_days[spy_days >= vx.index[0]])
    both = (f1.notna() & f2.notna())
    out["files"]["vx"] = {"contracts": int(vx.shape[1]), "first_expiry": str(min(vx.columns).date()),
                          "last_expiry": str(max(vx.columns).date()), "first_trade_date": str(vx.index[0].date()),
                          "last_trade_date": str(vx.index[-1].date()), "settles": int(vx.notna().sum().sum()),
                          "spy_days_from_first_trade": int(len(both)), "days_with_f1_and_f2": int(both.sum()),
                          "first_day_with_both": str(both[both].index[0].date()) if both.any() else None,
                          "days_without_both_after_2013": int((~both[both.index >= "2013-01-01"]).sum())}
    path = os.path.join(C.HERE, "checks.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
