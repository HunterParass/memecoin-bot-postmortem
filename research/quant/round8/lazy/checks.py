"""Data checks (PLAN.md section 2): rows, gaps, and how well sources agree. Writes checks.json; prints agreement
statistics only (no portfolio is computed here). Usage: python -I checks.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def yahoo_checks():
    out = {}
    for t in ["SPY", "AGG", "BND", "TLT", "IEF", "GLD", "IAU", "DBC", "BIL", "VFINX", "VBMFX", "^IRX", "BTC-USD",
              "SOL-USD"]:
        y = C.load_yahoo(t)
        y = y[y.index <= C.END]
        good = y[y["close"].notna()]
        o = {"rows": len(y), "null_close": int(y["close"].isna().sum()), "first": str(good.index[0].date()),
             "last": str(good.index[-1].date()), "dividends": int((y["div"] > 0).sum()),
             "splits": int(y["splits"].iloc[0])}
        gaps = good.index.to_series().diff().dt.days
        o["longest_gap_days"] = int(gaps.max()) if len(gaps) > 1 else 0
        if t not in ("^IRX", "BTC-USD", "SOL-USD") and good["adjclose"].notna().all():
            tr = ((good["close"] + good["div"]) / good["close"].shift(1)).fillna(1).cumprod()
            adj = good["adjclose"] / good["adjclose"].iloc[0]
            yr_tr = tr.groupby(tr.index.year).last() / tr.groupby(tr.index.year).last().shift(1)
            yr_adj = adj.groupby(adj.index.year).last() / adj.groupby(adj.index.year).last().shift(1)
            dif = (yr_tr - yr_adj).dropna().abs()
            o["tr_vs_adjclose_max_yearly_gap_pct"] = round(float(dif.max()) * 100, 4)
            o["tr_vs_adjclose_years_over_0.2pct"] = [int(k) for k in dif[dif > 0.002].index]
        out[t] = o
    return out


def price_agreement(a, b, name_a, name_b, month_end_days=None):
    """Daily and month-end agreement of two price series (ratio a/b on common days)."""
    common = a.index.intersection(b.index)
    r = (a[common] / b[common] - 1).abs()
    o = {"common_days": len(common), "from": str(common[0].date()), "to": str(common[-1].date()),
         "median_abs_gap_pct": round(float(r.median()) * 100, 3),
         "share_days_over_1pct": round(float((r > 0.01).mean()), 4),
         "max_abs_gap_pct": round(float(r.max()) * 100, 2), "max_gap_day": str(r.idxmax().date())}
    if month_end_days is not None:
        me = month_end_days.intersection(common)
        rm = r[me]
        o["month_ends"] = len(me)
        o["share_month_ends_over_1pct"] = round(float((rm > 0.01).mean()), 4)
        o["month_ends_over_1pct"] = [str(d.date()) for d in rm[rm > 0.01].index]
        # monthly returns' agreement
        ra, rb = a[me].pct_change().dropna(), b[me].pct_change().dropna()
        dm = (ra - rb).abs()
        o["monthly_return_mean_abs_gap_pts"] = round(float(dm.mean()) * 100, 3)
        o["monthly_return_max_abs_gap_pts"] = round(float(dm.max()) * 100, 2)
    o["pair"] = f"{name_a} / {name_b}"
    return o


def main():
    out = {"yahoo": yahoo_checks()}
    spy = C.load_yahoo("SPY")
    days = spy.index[(spy.index <= C.END) & spy["close"].notna()]
    me = C.month_ends(days)

    bn = C.load_binance("BTCUSDT")
    sn = C.load_binance("SOLUSDT")
    for sym, df in (("BTCUSDT", bn), ("SOLUSDT", sn)):
        idx = df.index[df.index <= C.END]
        full = pd.date_range(idx[0], idx[-1], freq="D")
        out[f"binance_{sym}"] = {"rows": len(idx), "first": str(idx[0].date()), "last": str(idx[-1].date()),
                                 "missing_days": [str(d.date()) for d in full.difference(idx)]}
    cmb, cms = C.load_cm("btc"), C.load_cm("sol")
    out["coinmetrics"] = {"btc_rows": len(cmb), "btc_first": str(cmb.index[0].date()),
                          "btc_last": str(cmb.index[-1].date()), "sol_rows": len(cms),
                          "sol_first": str(cms.index[0].date()), "sol_last": str(cms.index[-1].date())}
    # Is Coin Metrics' PriceUSD(d) the close of day d (Binance close) or its open?
    common = cmb.index.intersection(bn.index)
    out["coinmetrics"]["btc_median_abs_gap_to_binance_close_pct"] = round(
        float((cmb[common] / bn["close"][common] - 1).abs().median()) * 100, 3)
    out["coinmetrics"]["btc_median_abs_gap_to_binance_open_pct"] = round(
        float((cmb[common] / bn["open"][common] - 1).abs().median()) * 100, 3)

    us = lambda s: s[s.index.isin(days)]  # noqa: E731 - on US trading days, as used
    ybtc = C.load_yahoo("BTC-USD")["close"].dropna()
    ysol = C.load_yahoo("SOL-USD")["close"].dropna()
    out["btc_cm_vs_binance"] = price_agreement(us(cmb), us(bn["close"]), "CoinMetrics", "Binance", me)
    pre = us(cmb)[us(cmb).index < pd.Timestamp("2017-08-17")]
    out["btc_cm_vs_yahoo_pre_binance"] = price_agreement(pre, us(ybtc), "CoinMetrics", "Yahoo BTC-USD", me)
    out["btc_yahoo_vs_binance"] = price_agreement(us(ybtc), us(bn["close"]), "Yahoo BTC-USD", "Binance", me)
    out["sol_cm_vs_binance"] = price_agreement(us(cms), us(sn["close"]), "CoinMetrics", "Binance", me)
    out["sol_yahoo_vs_binance"] = price_agreement(us(ysol), us(sn["close"]), "Yahoo SOL-USD", "Binance", me)

    # T-bills: BIL's total return against the ^IRX accrual, per calendar year (fee about 0.14%)
    d = C.build_daily()
    out["btc_splice_day"] = d.attrs["btc_splice"]
    bil = d["BIL"].dropna()
    acc = (1 + d["RF"]).cumprod()
    yb = bil.groupby(bil.index.year).last().pct_change()
    ya = acc.groupby(acc.index.year).last().pct_change()
    gap = (yb - ya).dropna()
    gap = gap[gap.index >= 2008]
    out["bil_vs_irx_accrual"] = {"mean_yearly_gap_pct": round(float(gap.mean()) * 100, 3),
                                 "max_abs_yearly_gap_pct": round(float(gap.abs().max()) * 100, 3),
                                 "years": [int(gap.index[0]), int(gap.index[-1])]}
    out["missing_in_daily_frame"] = {c: int(d[c].isna().sum()) for c in d.columns}
    out["first_valid"] = {c: str(d[c].first_valid_index().date()) for c in d.columns}

    # The data rule (PLAN.md section 2)
    rule = []
    for k in ("btc_cm_vs_binance", "btc_cm_vs_yahoo_pre_binance", "sol_cm_vs_binance", "sol_yahoo_vs_binance",
              "btc_yahoo_vs_binance"):
        if out[k].get("share_month_ends_over_1pct", 0) > 0.05:
            rule.append(f"{k}: {out[k]['share_month_ends_over_1pct']:.1%} of month-ends differ by more than 1%")
    for t, o in out["yahoo"].items():
        yrs = o.get("tr_vs_adjclose_years_over_0.2pct")
        if yrs:
            rule.append(f"{t}: total return drifts from adjclose by more than 0.2% in {yrs}")
    out["data_rule_triggers"] = rule
    with open(os.path.join(C.HERE, "checks.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
