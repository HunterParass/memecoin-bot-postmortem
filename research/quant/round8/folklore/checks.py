"""Data checks on prices only, before any return is computed (PLAN.md section 3). Writes checks.json.

Usage: python -I checks.py
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

out = {}

# Binance hourly: coverage, missing hours, partial UTC days; against Coinbase daily closes
for sym, cb in [("BTC", "BTC-USD"), ("SOL", "SOL-USD")]:
    h = C.load_hourly(sym)
    full = pd.date_range(h.index[0], h.index[-1], freq="h")
    d = C.daily_from_hourly(h)
    partial = d[d["hours"] < 24]
    rows = []
    for p in sorted(glob.glob(os.path.join(C.RAW, "coinbase", f"{cb}-*.json"))):
        with open(p) as f:
            rows += json.load(f)
    c = pd.Series({pd.to_datetime(r[0], unit="s"): float(r[4]) for r in rows}).sort_index()
    common_days = d.index.intersection(c.index)
    rel = (d.loc[common_days, "close"] / c[common_days] - 1).abs()
    per = {}
    for name, (a, b) in C.PERIODS[sym].items():
        x = d[(d.index >= a) & (d.index <= b)]
        per[name] = {"days": int(len(x)), "partial_days": int((x["hours"] < 24).sum()),
                     "share_partial": float((x["hours"] < 24).mean())}
    out[f"binance_{sym}"] = {
        "first_hour": str(h.index[0]), "last_hour": str(h.index[-1]), "hours": int(len(h)),
        "missing_hours": int(len(full.difference(h.index))), "days": int(len(d)),
        "partial_days": int(len(partial)), "partial_day_list": [str(x.date()) for x in partial.index][:40],
        "nonpositive_prices": int((h[["open", "high", "low", "close"]] <= 0).sum().sum()),
        "periods": per,
        "vs_coinbase": {"common_days": int(len(common_days)), "share_over_0.5pct": float((rel > 0.005).mean()),
                        "max_abs_diff_pct": float(rel.max() * 100), "median_abs_diff_pct": float(rel.median() * 100)},
    }
    # Binance's own daily candles in the months with missing hours (downloaded only for those months)
    files = sorted(glob.glob(os.path.join(C.RAW, "binance1d", f"{sym}USDT-1d-*.zip")))
    if files:
        bd = pd.concat([C._read_kline_zip(f) for f in files])
        bd.index = bd.index.tz_localize(None)
        cd = bd.index.intersection(d.index)
        diff = (d.loc[cd, ["open", "high", "low", "close"]] / bd.loc[cd] - 1).abs().max(axis=1)
        out[f"binance_{sym}"]["vs_binance_daily_candles"] = {
            "days": int(len(cd)), "partial_days_compared": int(d.loc[cd, "hours"].lt(24).sum()),
            "days_differing_over_0.01pct": int((diff > 1e-4).sum()), "max_abs_diff_pct": float(diff.max() * 100)}

# SPY: Yahoo against stockanalysis; open quality per year (the 2% rule); dividends per year
spy = C.load_spy()
with open(os.path.join(C.RAW, "stockanalysis", "spy.json")) as f:
    sa = pd.DataFrame(json.load(f)["data"])
s = pd.Series(sa["c"].astype(float).values, index=pd.to_datetime(sa["t"])).sort_index()
common_days = spy.index.intersection(s.index)
rel = (spy.loc[common_days, "close"] / s[common_days] - 1).abs()
bad_open = spy["open"].isna() | (spy["open"] == spy["close"]) | (spy["open"] <= 0)
by_year = bad_open.groupby(spy.index.year).mean()
out["spy"] = {
    "first": str(spy.index[0].date()), "last": str(spy.index[-1].date()), "days": int(len(spy)),
    "dropped_rows_missing_close": int(spy.attrs.get("dropped", 0)),
    "vs_stockanalysis": {"common_days": int(len(common_days)), "first": str(common_days[0].date()),
                         "share_within_0.05pct": float((rel <= 0.0005).mean()),
                         "share_over_0.5pct": float((rel > 0.005).mean()), "max_abs_diff_pct": float(rel.max() * 100)},
    "bad_open_share_by_year": {int(k): round(float(v), 4) for k, v in by_year.items()},
    "years_failing_2pct_open_rule": [int(k) for k, v in by_year.items() if v > 0.02],
    "high_low_violations": int(((spy["high"] < spy[["open", "close"]].max(axis=1) - 1e-6) |
                                (spy["low"] > spy[["open", "close"]].min(axis=1) + 1e-6)).sum()),
    "dividends_per_year": {int(k): int(v) for k, v in (spy["div"] > 0).groupby(spy.index.year).sum().items()},
    "tbill_rate_pct": {"min": float(spy["rf"].min() * 25200), "max": float(spy["rf"].max() * 25200),
                       "days_zero_or_missing": int((spy["rf"] == 0).sum())},
}

# CME futures (Yahoo BTC=F): bars per weekday, weekend bars after May 2026, and timing against spot BTC
fut = C.load_yahoo("BTC=F", end=C.CRYPTO_END)
h = C.load_hourly("BTC")
wd = fut.groupby([fut.index.year, fut.index.day_of_week]).size()
out["btc_futures"] = {
    "first": str(fut.index[0].date()), "last": str(fut.index[-1].date()), "bars": int(len(fut)),
    "dropped_rows_missing_close": int(fut.attrs.get("dropped", 0)),
    "bars_by_year_weekday": {f"{y}-{w}": int(n) for (y, w), n in wd.items()},
    "weekend_bars_from_2026_05_23": int(((fut.index >= "2026-05-23") & (fut.index.day_of_week >= 5)).sum()),
}


def spot_at(t_utc, field):
    return float(h.at[t_utc, field]) if t_utc in h.index else np.nan


tim = {f"mon_open_vs_{k}": [] for k in ("sun17", "sun18", "mon09")}
tim.update({f"fri_close_vs_fri{k}": [] for k in (13, 14, 15, 16)})
for i in range(1, len(fut)):
    a, b = fut.index[i - 1], fut.index[i]
    if a.day_of_week != 4 or b.day_of_week != 0 or a > pd.Timestamp(C.CME_LAST_FRIDAY):
        continue
    sun = b - pd.Timedelta(days=1)
    mo = fut["open"].iloc[i]
    tim["mon_open_vs_sun17"].append(np.log(mo / spot_at(C.chi_to_utc(sun, 17), "open")))
    tim["mon_open_vs_sun18"].append(np.log(mo / spot_at(C.chi_to_utc(sun, 18), "open")))
    tim["mon_open_vs_mon09"].append(np.log(mo / spot_at(C.chi_to_utc(b, 9), "open")))
    for k in (13, 14, 15, 16):                    # the hourly candle ending at k:00 Chicago
        tim[f"fri_close_vs_fri{k}"].append(np.log(fut["close"].iloc[i - 1] /
                                                  spot_at(C.chi_to_utc(a, k) - pd.Timedelta(hours=1), "close")))
out["btc_futures"]["timing_vs_spot_log_ratio"] = {
    k: {"n": int(np.isfinite(v).sum()), "median_pct": float(np.nanmedian(v) * 100),
        "std_pct": float(np.nanstd(v) * 100)} for k, v in ((k, np.array(v)) for k, v in tim.items())}

with open(os.path.join(C.HERE, "checks.json"), "w") as f:
    json.dump(C.to_jsonable(out), f, indent=1)
print(json.dumps(C.to_jsonable(out), indent=1)[:6000])
