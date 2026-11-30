"""Data checks before any strategy return is computed (PLAN.md section 2): coverage, gaps, and agreement between
sources. Prints only counts and disagreement rates; writes checks.json. Run: python -I checks.py"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c  # noqa: E402

out = {"cboe": {}, "yahoo": {}, "agreement": {}, "deribit": {}}

for sym in list(c.CBOE) + ["VIX", "SPX"]:
    s = c.load_cboe(sym)
    gaps = s.index.to_series().diff().dt.days
    out["cboe"][sym] = {"rows": len(s), "first": str(s.index[0].date()), "last": str(s.index[-1].date()),
                        "max_gap_days": int(gaps.max()), "gaps_over_5_days": int((gaps > 5).sum())}

for t in ["SPY", "QQQ", "IWM"] + list(c.ETFS) + ["^GSPC", "^VIX", "^IRX"]:
    df = c.load_yahoo(t)
    gaps = df.index.to_series().diff().dt.days
    row = {"rows": len(df), "first": str(df.index[0].date()), "last": str(df.index[-1].date()),
           "dropped_missing": df.attrs["dropped"], "dividends": int((df["div"] > 0).sum()),
           "gaps_over_5_days": int((gaps > 5).sum())}
    if t in ("SPY", "QQQ", "IWM") or t in c.ETFS:
        # close + dividends against Yahoo's own adjusted close: the gap in yearly growth (should be ~0)
        tr = (1 + c.tr_returns(df)).prod()
        adj = df["adj"].iloc[-1] / df["adj"].iloc[0]
        yrs = c.years_between(df.index[0], df.index[-1])
        row["tr_vs_adjclose_gap_per_year"] = float(tr ** (1 / yrs) - adj ** (1 / yrs))
    out["yahoo"][t] = row


def agree(a, b, name, tol=0.005):
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    rel = (j.iloc[:, 0] / j.iloc[:, 1] - 1).abs()
    res = {"common_days": len(j), "share_over_0.05pct": float((rel > 0.0005).mean()),
           "share_over_0.5pct": float((rel > tol).mean()), "max_rel_diff": float(rel.max())}
    res["passes_data_rule"] = res["share_over_0.5pct"] <= 0.01
    out["agreement"][name] = res


agree(c.load_cboe("SPX"), c.load_yahoo("^GSPC")["close"], "CBOE SPX vs Yahoo ^GSPC")
agree(c.load_cboe("VIX"), c.load_yahoo("^VIX")["close"], "CBOE VIX vs Yahoo ^VIX")

# T-bills: ^IRX (annual %, bank discount) monthly average / 12 vs French RF (% a month)
irx = c.load_yahoo("^IRX")["close"]
irx_m = (irx.groupby(irx.index.to_period("M")).mean() / 12.0)
irx_m.index = irx_m.index.to_timestamp() + pd.offsets.MonthEnd(0)
ff = c.load_french_rf()
j = pd.concat([irx_m, ff], axis=1, join="inner").dropna()
j = j[j.index >= "1986-01-01"]
out["agreement"]["IRX/12 vs French RF (monthly, 1986-)"] = {
    "months": len(j), "mean_abs_diff_pct_per_month": float((j.iloc[:, 0] - j.iloc[:, 1]).abs().mean()),
    "corr": float(j.corr().iloc[0, 1]), "french_last": str(ff.index[-1].date())}
tb = []
for f in sorted(glob.glob(os.path.join(c.RAW, "treasury", "*.csv"))):
    d = pd.read_csv(f)
    col = [x for x in d.columns if "13 WEEKS BANK DISCOUNT" in x.upper()][0]
    tb.append(pd.Series(d[col].astype(float).values, index=pd.to_datetime(d["Date"])))
tb = pd.concat(tb).sort_index()
j = pd.concat([irx, tb], axis=1, join="inner").dropna()
out["agreement"]["IRX vs Treasury 13-week bank discount (2025-26)"] = {
    "days": len(j), "mean_abs_diff_pct_points": float((j.iloc[:, 0] - j.iloc[:, 1]).abs().mean()),
    "max_abs_diff_pct_points": float((j.iloc[:, 0] - j.iloc[:, 1]).abs().max())}

# Deribit: delivery price on each sale day vs the index price stamped on option trades in the first 10 minutes
for cur in ("BTC", "ETH"):
    files = sorted(glob.glob(os.path.join(c.RAW, "deribit_trades", f"*_{cur}-*.json")))
    rel, sales, notrade = [], set(), 0
    for f in files:
        d = json.load(open(f))
        sales.add(d["sale"])
        t0 = pd.Timestamp(d["sale"] + " 08:00", tz="UTC").value // 10**6
        ip = [t["index_price"] for t in d["trades"] if t0 <= t["timestamp"] < t0 + 600_000]
        if not d["trades"]:
            notrade += 1
        if ip:
            rel.append(abs(np.median(ip) / d["s0"] - 1))
    rel = np.array(rel)
    deliv = c.load_delivery(cur)
    out["deribit"][cur] = {"sale_days": len(sales), "first_sale": min(sales) if sales else None,
                           "last_sale": max(sales) if sales else None, "instrument_files": len(files),
                           "files_without_trades": notrade, "delivery_records": len(deliv),
                           "delivery_vs_trade_index_n": int(len(rel)),
                           "delivery_vs_trade_index_share_over_0.5pct":
                               float((rel > 0.005).mean()) if len(rel) else None,
                           "delivery_vs_trade_index_max": float(rel.max()) if len(rel) else None}
    dv = c.load_dvol(cur)
    out["deribit"][cur]["dvol_days"] = len(dv)
    out["deribit"][cur]["dvol_first"] = str(dv.index[0].date())

ok = all(v.get("passes_data_rule", True) for v in out["agreement"].values())
out["all_agreement_within_data_rule"] = ok
with open(os.path.join(c.HERE, "checks.json"), "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out["agreement"], indent=1))
print(json.dumps(out["deribit"], indent=1))
print("data rule ok:", ok)
