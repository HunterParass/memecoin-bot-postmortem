"""The funding gap described (PLAN section 6), run after scoring: size, sign, persistence, how often it beats costs,
and Deribit against both venues for BTC and ETH. Writes describe.json. python -I describe.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, panel_dir
from engine import TAKER, slippage, trailing_gap
from load import FIRST_DAY, LAST_DAY, panel, rebuild_failed, universe


def hurdle(coin):
    """A taker round trip (both legs, open and close) spread over 30 days, in % a year."""
    rt = 2 * (TAKER["fee_hl"] + TAKER["fee_bn"] + 2 * slippage(coin))
    return rt * 365 / 30 * 100


def coin_stats(c):
    p = panel(c).loc[FIRST_DAY:LAST_DAY]
    if c in rebuild_failed():  # its rebuilt November BN funding failed the check: left out
        p = p[p["bn_src"] != "rebuilt"]
    ok = (p["hl_n"].fillna(0) >= 22) & (p["bn_cover_h"].fillna(0) >= 23.5)
    p = p[ok]
    g = (p["hl_fund"] - p["bn_fund"]) * 365 * 100  # % a year
    out = {"days": int(len(p)), "first_day": str(p.index.min().date()), "hurdle_pct_a_year": round(hurdle(c), 2)}
    yr = lambda s: s.groupby(s.index.to_period("Q")).mean()  # noqa: E731
    q = pd.DataFrame({"hl": yr(p["hl_fund"] * 365 * 100), "bn": yr(p["bn_fund"] * 365 * 100), "gap": yr(g),
                      "share_hl_higher": (g > 0).groupby(g.index.to_period("Q")).mean(),
                      "abs_gap": yr(g.abs())})
    out["quarters"] = {str(k): {kk: round(float(vv), 2) for kk, vv in row.items()} for k, row in q.iterrows()}
    for name, lo, hi in (("all", FIRST_DAY, LAST_DAY), ("fit", FIRST_DAY, pd.Timestamp("2025-09-30")),
                         ("scored", pd.Timestamp("2025-10-01"), LAST_DAY)):
        gg, pp = g.loc[lo:hi], p.loc[lo:hi]
        if not len(gg):
            continue
        hl_base = (np.isclose(pp["hl_fund"], 24 * 0.0000125, atol=2e-7)).mean()
        bn_base = (np.isclose(pp["bn_fund"], 0.0003, atol=2e-7)).mean()
        out[name] = {"mean_gap_pct_a_year": round(float(gg.mean()), 2),
                     "median_gap": round(float(gg.median()), 2),
                     "mean_abs_gap": round(float(gg.abs().mean()), 2),
                     "share_days_hl_higher": round(float((gg > 0).mean()), 3),
                     "share_days_equal": round(float((gg.abs() < 0.05).mean()), 3),
                     "hl_mean_pct_a_year": round(float(pp["hl_fund"].mean() * 365 * 100), 2),
                     "bn_mean_pct_a_year": round(float(pp["bn_fund"].mean() * 365 * 100), 2),
                     "share_days_hl_at_baseline": round(float(hl_base), 3),
                     "share_days_bn_at_baseline": round(float(bn_base), 3)}
    # persistence: weekly gaps, and what followed a trailing 7-day gap above 10% a year
    full = panel(c).loc[FIRST_DAY:LAST_DAY]
    if c in rebuild_failed():
        full = full[full["bn_src"] != "rebuilt"]
    gd = ((full["hl_fund"] - full["bn_fund"]) * 365 * 100).where(
        (full["hl_n"].fillna(0) >= 22) & (full["bn_cover_h"].fillna(0) >= 23.5))
    wk = gd.resample("7D").mean().dropna()
    out["weekly_autocorr"] = round(float(wk.autocorr(1)), 3) if len(wk) > 3 else None
    out["weekly_same_sign_next"] = round(float((np.sign(wk) == np.sign(wk.shift(-1))).iloc[:-1].mean()), 3)
    G7 = trailing_gap(full, 7)
    nxt7 = gd[::-1].rolling(7, min_periods=7).mean()[::-1].shift(-1)
    nxt30 = gd[::-1].rolling(30, min_periods=30).mean()[::-1].shift(-1)
    for name, lo, hi in (("fit", FIRST_DAY, pd.Timestamp("2025-09-30")),
                         ("scored", pd.Timestamp("2025-10-01"), LAST_DAY)):
        sel = (G7.abs() > 10) & (G7.index >= lo) & (G7.index <= hi)
        sgn = np.sign(G7[sel])
        n7, n30 = (nxt7[sel] * sgn).dropna(), (nxt30[sel] * sgn).dropna()
        out[f"after_trailing7_over10_{name}"] = {
            "days": int(sel.sum()),
            "share_of_days": round(float(sel.sum() / max(1, ((G7.index >= lo) & (G7.index <= hi)
                                                              & G7.notna()).sum())), 3),
            "trailing_mean_abs": round(float(G7[sel].abs().mean()), 2) if sel.any() else None,
            "next7_mean_same_direction": round(float(n7.mean()), 2) if len(n7) else None,
            "next30_mean_same_direction": round(float(n30.mean()), 2) if len(n30) else None,
            "next30_share_above_hurdle": round(float((n30 > hurdle(c)).mean()), 3) if len(n30) else None}
        tw = G7[(G7.index >= lo) & (G7.index <= hi)].dropna()
        out[f"share_days_trailing7_above_hurdle_{name}"] = round(float((tw.abs() > hurdle(c)).mean()), 3)
    return out


def deribit():
    res = {}
    for c in ("BTC", "ETH"):
        d = pd.read_csv(panel_dir() / f"DERIBIT_{c}_daily.csv", index_col="day", parse_dates=["day"])
        p = panel(c).loc[FIRST_DAY:LAST_DAY]
        j = pd.DataFrame({"deribit": d["fund_day"], "hl": p["hl_fund"], "bn": p["bn_fund"]}).dropna() * 365 * 100
        j = j[d["n_hours"].reindex(j.index) >= 22]
        y = j.groupby(j.index.year).mean().round(2)
        res[c] = {"by_year": {str(k): v.to_dict() for k, v in y.iterrows()},
                  "all": j.mean().round(2).to_dict(),
                  "corr_daily": j.corr().round(3).to_dict()}
    return res


def main():
    u = universe()
    coins = list(dict.fromkeys(u["core"] + u["top10"]))
    out = {"coins": {c: coin_stats(c) for c in coins}, "deribit": deribit()}
    (HERE / "describe.json").write_text(json.dumps(out, indent=1) + "\n")
    for c in coins:
        s = out["coins"][c]
        print(c, s["all"], s["after_trailing7_over10_scored"], flush=True)


if __name__ == "__main__":
    main()
