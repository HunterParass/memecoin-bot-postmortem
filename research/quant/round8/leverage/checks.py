"""Data checks before any rule is computed (PLAN.md section 2). Writes checks.json. Prints differences between
sources only, never a level of return. Run: python -I checks.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

out = {}
TICKERS = ["^GSPC", "^SP500TR", "^NDX", "^XNDX", "^IRX", "SPY", "QQQ", "SSO", "UPRO", "QLD", "TQQQ", "BIL",
           "BTC-USD", "SOL-USD"]
cal = C.calendar()
out["calendar"] = {"first": str(cal[0].date()), "last": str(cal[-1].date()), "days": int(len(cal)),
                   "weekend_days": int((cal.dayofweek >= 5).sum())}
ys = {}
for t in TICKERS:
    if not os.path.exists(os.path.join(C.RAW, "yahoo", f"{t.lstrip('^')}.json")):
        out[f"yahoo_{t}"] = "not served"
        continue
    df = C.load_yahoo(t)
    ys[t] = df
    rec = {"first": str(df.index[0].date()), "last": str(df.index[-1].date()), "rows": int(len(df)),
           **{k: int(v) for k, v in df.attrs.items()}, "dividends": int((df["div"] > 0).sum())}
    if not t.endswith("-USD"):
        inside = cal[(cal >= df.index[0]) & (cal <= df.index[-1])]
        rec["calendar_days_missing"] = int(len(inside.difference(df.index)))
        rec["extra_days_not_in_calendar"] = int(len(df.index.difference(cal)))
        r = df["close"].pct_change().dropna()
        rec["days_abs_change_over_25pct"] = [str(d.date()) for d in r.index[r.abs() > 0.25]]
        rec["nonpositive_closes"] = int((df["close"] <= 0).sum())
    out[f"yahoo_{t}"] = rec

# the adjusted close against close + dividends (daily changes)
for t in ["SPY", "QQQ", "SSO", "UPRO", "QLD", "TQQQ", "BIL"]:
    df = ys[t]
    a = df["adj"].pct_change().iloc[1:]
    b = C.fund_tr(df)
    d = (a - b).abs().dropna()
    out[f"adj_vs_close_div_{t}"] = {"days": int(len(d)), "share_over_0.1pct": float((d > 0.001).mean()),
                                    "max_abs_diff_pct": float(d.max() * 100),
                                    "max_day": str(d.idxmax().date())}

# Yahoo against stockanalysis: daily close-to-close changes on consecutive common days
for t in ["SPY", "QQQ", "SSO", "UPRO", "QLD", "TQQQ", "BIL"]:
    p = os.path.join(C.RAW, "stockanalysis", f"{t.lower()}.json")
    if not os.path.exists(p):
        out[f"crosscheck_{t}"] = "no second-source file"
        continue
    with open(p) as f:
        sa = pd.DataFrame(json.load(f)["data"])
    s = pd.Series(sa["c"].astype(float).values, index=pd.to_datetime(sa["t"])).sort_index()
    s = s[s.index <= C.END]
    y = ys[t]["close"]
    common = y.index.intersection(s.index)
    dy = y[common].pct_change().iloc[1:]
    dsa = s[common].pct_change().iloc[1:]
    diff = (dy - dsa).abs()
    lvl = (y[common] / s[common] - 1).abs()
    out[f"crosscheck_{t}"] = {"common_days": int(len(common)), "first": str(common[0].date()),
                              "last": str(common[-1].date()),
                              "change_share_over_0.5pct": float((diff > 0.005).mean()),
                              "change_max_abs_diff_pct": float(diff.max() * 100),
                              "change_max_day": str(diff.idxmax().date()),
                              "level_share_within_0.05pct": float((lvl <= 0.0005).mean()),
                              "days_only_in_yahoo": int(len(y[y.index >= common[0]].index.difference(s.index))),
                              "days_only_in_stockanalysis": int(len(s.index.difference(y.index)))}

# the built S&P 500 total return (^GSPC + Shiller dividends) against ^SP500TR: yearly differences only
r, r_built, r_tr = C.sp_tr(cal)
both = r_built.dropna().index.intersection(r_tr.dropna().index)
yb = (1 + r_built[both]).groupby(both.year).prod() - 1
yt = (1 + r_tr[both]).groupby(both.year).prod() - 1
full = pd.Series(both.year).value_counts()
keep = [y for y in yb.index if full[y] > 240]
dd = (yb[keep] - yt[keep])
out["built_sp_tr_vs_SP500TR"] = {"years": f"{keep[0]}-{keep[-1]}", "n_years": len(keep),
                                 "mean_diff_pct_a_year": float(dd.mean() * 100),
                                 "mean_abs_diff_pct": float(dd.abs().mean() * 100),
                                 "max_abs_diff_pct": float(dd.abs().max() * 100),
                                 "daily_corr": float(np.corrcoef(r_built[both], r_tr[both])[0, 1])}
div, sp = C.load_shiller()
dy_ = (div / sp).dropna()
out["shiller"] = {"first": str(div.index[0]), "last": str(div.index[-1]),
                  "dividend_yield_range_1927_1988_pct": [float(dy_["1927":"1988"].min() * 100),
                                                         float(dy_["1927":"1988"].max() * 100)]}
gm = ys["^GSPC"]["close"].groupby(ys["^GSPC"].index.to_period("M")).mean()
cm = gm.index.intersection(sp.index)
cm = cm[(cm >= pd.Period("1928-01", "M")) & (cm <= pd.Period("1987-12", "M"))]
out["shiller_price_vs_gspc_monthly_mean"] = {"months": int(len(cm)),
                                             "median_abs_diff_pct": float((gm[cm] / sp[cm] - 1).abs().median() * 100),
                                             "max_abs_diff_pct": float((gm[cm] / sp[cm] - 1).abs().max() * 100)}

# SPY (net of its fee) against ^SP500TR: yearly differences, full years
spy = C.fund_tr(ys["SPY"]).reindex(cal).dropna()
b2 = spy.index.intersection(r_tr.dropna().index)
d2 = ((1 + spy[b2]).groupby(b2.year).prod() - (1 + r_tr[b2]).groupby(b2.year).prod())
d2 = d2.iloc[1:]
out["SPY_vs_SP500TR"] = {"years": f"{d2.index[0]}-{d2.index[-1]}", "mean_diff_pct_a_year": float(d2.mean() * 100),
                         "max_abs_diff_pct": float(d2.abs().max() * 100)}

# Nasdaq-100 total return source
rn, src = C.ndx_tr(cal)
out["ndx_tr_source"] = src
if "^XNDX" in ys:
    q = C.fund_tr(ys["QQQ"]).reindex(cal).dropna()
    x = ys["^XNDX"]["close"].reindex(cal).pct_change().dropna()
    b3 = q.index.intersection(x.index)
    d3 = ((1 + q[b3]).groupby(b3.year).prod() - (1 + x[b3]).groupby(b3.year).prod()).iloc[1:]
    out["QQQ_vs_XNDX"] = {"years": f"{d3.index[0]}-{d3.index[-1]}", "mean_diff_pct_a_year": float(d3.mean() * 100),
                          "max_abs_diff_pct": float(d3.abs().max() * 100)}

# T-bills: ^IRX (bond-equivalent, accrued) against French RF, yearly sums; BIL against the bill
rb = C.bill_returns(cal)
rf = C.load_french_rf()
lvl = (1 + rf).cumprod().reindex(cal, method="ffill")
rff = lvl.pct_change().iloc[1:]
irx0 = C.load_yahoo("^IRX").index[0]
b4 = rb.index[(rb.index > irx0 + pd.Timedelta(days=7)) & (rb.index <= rf.index[-1])]
yi = (1 + rb[b4]).groupby(b4.year).prod() - 1
yf = (1 + rff[b4]).groupby(b4.year).prod() - 1
d4 = yi - yf
out["IRX_vs_FrenchRF"] = {"years": f"{d4.index[0]}-{d4.index[-1]}", "french_last": str(rf.index[-1].date()),
                          "mean_diff_pct_a_year": float(d4.mean() * 100),
                          "max_abs_diff_pct": float(d4.abs().max() * 100),
                          "bill_days_missing_before_end": int(rb.isna().sum())}
bil = C.fund_tr(ys["BIL"]).reindex(cal).dropna()
b5 = bil.index.intersection(rb.dropna().index)
d5 = ((1 + bil[b5]).groupby(b5.year).prod() - (1 + rb[b5]).groupby(b5.year).prod()).iloc[1:]
out["BIL_vs_bill"] = {"years": f"{d5.index[0]}-{d5.index[-1]}", "mean_diff_pct_a_year": float(d5.mean() * 100),
                      "max_abs_diff_pct": float(d5.abs().max() * 100)}

with open(os.path.join(C.HERE, "checks.json"), "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
