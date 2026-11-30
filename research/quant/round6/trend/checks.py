"""Data checks on prices and rates only, before any return is computed (PLAN.md section 2). Writes checks.json.
Run: python -I checks.py"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

out = {}

# Yahoo: coverage, dropped rows, dividends (count and the largest one as a share of that day's close)
for t in ["SPY", "QQQ", "VEU", "AGG", "VBMFX"]:
    df = C.load_yahoo(t)
    d = df["div"][df["div"] > 0]
    out[f"yahoo_{t}"] = {
        "first": str(df.index[0].date()), "last": str(df.index[-1].date()), "rows": int(len(df)),
        "dropped_missing_close": int(df.attrs["dropped"]), "dividends": int(len(d)),
        "largest_dividend_share_of_close": float((d / df["close"].reindex(d.index)).max()) if len(d) else None,
        "days_close_moved_over_25pct": int((np.abs(np.log(df["close"]).diff()) > np.log(1.25)).sum()),
    }

# Yahoo against stockanalysis, closes on every common day
for t in ["SPY", "QQQ"]:
    y = C.load_yahoo(t)["close"]
    with open(os.path.join(C.RAW, "stockanalysis", f"{t.lower()}.json")) as f:
        sa = pd.DataFrame(json.load(f)["data"])
    s = pd.Series(sa["c"].astype(float).values, index=pd.to_datetime(sa["t"])).sort_index()
    common_days = y.index.intersection(s.index)
    rel = (y[common_days] / s[common_days] - 1).abs()
    out[f"crosscheck_{t}_yahoo_vs_stockanalysis"] = {
        "common_days": int(len(common_days)), "first": str(common_days[0].date()),
        "last": str(common_days[-1].date()), "share_within_0.05pct": float((rel <= 0.0005).mean()),
        "share_over_0.5pct": float((rel > 0.005).mean()), "max_abs_diff_pct": float(rel.max() * 100),
        "days_only_in_yahoo": int(len(y[y.index >= common_days[0]].index.difference(s.index))),
        "days_only_in_stockanalysis": int(len(s.index.difference(y.index))),
    }

# Binance: coverage and missing UTC days; against Coinbase on two windows
for sym, cb in [("BTCUSDT", "BTC-USD"), ("ETHUSDT", "ETH-USD"), ("SOLUSDT", "SOL-USD")]:
    b = C.load_binance(sym)
    full = pd.date_range(b.index[0], b.index[-1], freq="D")
    missing = full.difference(b.index)
    rows = []
    for p in sorted(glob.glob(os.path.join(C.RAW, "coinbase", f"{cb}-*.json"))):
        with open(p) as f:
            rows += json.load(f)
    c = pd.Series({pd.to_datetime(r[0], unit="s"): float(r[4]) for r in rows}).sort_index()
    c_open = pd.Series({pd.to_datetime(r[0], unit="s"): float(r[3]) for r in rows}).sort_index()
    cd = b.index.intersection(c.index)
    rel = (b[cd] / c[cd] - 1).abs()
    out[f"binance_{sym}"] = {
        "first": str(b.index[0].date()), "last": str(b.index[-1].date()), "rows": int(len(b)),
        "missing_days": [str(x.date()) for x in missing],
        "crosscheck_coinbase_days": int(len(cd)), "share_within_0.5pct": float((rel <= 0.005).mean()),
        "median_abs_diff_pct": float(rel.median() * 100), "max_abs_diff_pct": float(rel.max() * 100),
        "max_diff_day": str(rel.idxmax().date()),
        # which source is off that day: Coinbase's close against its own next open (a gap means a bad candle)
        "max_diff_day_binance_close": float(b[rel.idxmax()]), "max_diff_day_coinbase_close": float(c[rel.idxmax()]),
        "max_diff_day_coinbase_next_open": float(c_open.get(rel.idxmax() + pd.Timedelta(days=1), np.nan)),
    }

# Ken French files and the T-bill rate
us, dx = C.load_french_us(), C.load_french_devexus()
out["french_us"] = {"first": str(us.index[0].date()), "last": str(us.index[-1].date()), "rows": int(len(us)),
                    "missing_values": int(us.isna().sum().sum())}
out["french_devexus"] = {"first": str(dx.index[0].date()), "last": str(dx.index[-1].date()), "rows": int(len(dx)),
                         "missing_values": int(dx.isna().sum().sum())}
tb = C.load_tbill()
ov = us.index[(us.index >= tb.index[0])]
fr_ann = us["rf"][ov].mean() * 252 * 100
tb_ann = tb.reindex(ov, method="ffill").mean()
out["tbill"] = {"treasury_first": str(tb.index[0].date()), "treasury_last": str(tb.index[-1].date()),
                "overlap_days_with_french": int(len(ov)), "french_rf_mean_pct_a_year": float(fr_ann),
                "treasury_13wk_mean_pct": float(tb_ann)}

# the data rule: two sources disagreeing by more than 0.5% on more than 1% of common days stops the study
bad = [k for k, v in out.items() if k.startswith("crosscheck") and v["share_over_0.5pct"] > 0.01]
bad += [k for k, v in out.items() if k.startswith("binance") and v["share_within_0.5pct"] < 0.99]
out["data_rule_breaches"] = bad
with open(os.path.join(C.HERE, "checks.json"), "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
