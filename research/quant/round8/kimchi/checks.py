"""Data checks before any premium (PLAN.md section 2): coverage, Upbit vs Bithumb, Yahoo vs ECB, U vs Coinbase USDT-USD.

Prices only: no premium and no return is computed here. Writes checks.json next to this file.
Usage: python -I checks.py ROOT
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402


def coverage_hourly(idx, start=None):
    idx = pd.DatetimeIndex(idx)
    a = max(idx.min(), start) if start is not None else idx.min()
    full = pd.date_range(a, idx.max(), freq="h", tz="UTC")
    missing = full.difference(idx)
    yearly = pd.Series(1, index=missing).groupby(missing.year).sum().to_dict() if len(missing) else {}
    return {"first": str(idx.min()), "last": str(idx.max()), "hours": int(len(idx)),
            "missing_hours": int(len(missing)), "missing_by_year": {int(k): int(v) for k, v in yearly.items()}}


def agree(a, b, name):
    both = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    d = (both["a"] / both["b"] - 1)
    ad = d.abs()
    worst = ad.sort_values(ascending=False).head(8)
    return {"pair": name, "days": int(len(d)), "median_abs_pct": round(float(ad.median() * 100), 4),
            "p99_abs_pct": round(float(ad.quantile(0.99) * 100), 3),
            "share_over_0.5pct": round(float((ad > 0.005).mean()), 4),
            "share_over_1pct": round(float((ad > 0.01).mean()), 4),
            "share_over_2pct": round(float((ad > 0.02).mean()), 4),
            "by_year_share_over_1pct": {int(y): round(float(v), 4) for y, v in (ad > 0.01).groupby(ad.index.year).mean().items()},
            "worst_days": {str(k.date()): round(float(d[k] * 100), 2) for k in worst.index}}


def main(root):
    out = {"coverage": {}, "agreement": {}}
    for mk in ["KRW-BTC", "KRW-ETH", "KRW-XRP", "KRW-SOL", "KRW-USDT"]:
        df = C.upbit_hourly(root, mk)
        out["coverage"]["upbit " + mk] = coverage_hourly(df.index)
        out["coverage"]["upbit " + mk]["zero_volume_hours"] = int((df["krw_volume"] <= 0).sum())
    bn = {}
    for sym in ["BTCUSDT", "ETHUSDT", "XRPUSDT", "SOLUSDT", "XRPBTC"]:
        bn[sym] = C.binance_hourly(root, sym)
        out["coverage"]["binance " + sym] = coverage_hourly(bn[sym].index)
        out["coverage"]["binance " + sym]["zero_volume_hours"] = int((bn[sym]["volume"] <= 0).sum())
    cb = C.coinbase(root, "BTC-USD", 3600)
    out["coverage"]["coinbase BTC-USD 1h"] = coverage_hourly(cb.index)

    # Upbit vs Bithumb at the same instant: Bithumb's close of the Korean day that starts at 15:00 UTC on date D
    # is the price at 15:00 UTC on D+1 = Upbit's close of the 14:00 UTC hour on D+1.
    for coin in C.COINS:
        bt = C.bithumb_daily(root, f"KRW-{coin}")
        up = C.upbit_hourly(root, f"KRW-{coin}")["close"]
        bt_end = pd.Series(bt.values, index=bt.index + pd.Timedelta(hours=23))
        bt_end = bt_end[(bt_end.index >= pd.Timestamp("2018-01-01", tz="UTC")) & (bt_end.index < pd.Timestamp("2026-11-30", tz="UTC"))]
        out["agreement"][f"upbit_vs_bithumb_{coin}"] = agree(up, bt_end, f"Upbit vs Bithumb {coin}, KRW close at 15:00 UTC")

    # Yahoo vs ECB USD/KRW, by date.
    y, e = C.yahoo_krw(root), C.ecb_usdkrw(root)
    y, e = y[y.index >= "2018-01-01"], e[e.index >= "2018-01-01"]
    out["agreement"]["yahoo_vs_ecb"] = agree(y, e, "USD/KRW Yahoo daily close vs ECB 14:15 CET cross")
    out["coverage"]["yahoo KRW=X"] = {"first": str(y.index.min().date()), "last": str(y.index.max().date()), "days": int(len(y)),
                                      "longest_gap_days": int(pd.Series(y.index).diff().dt.days.max())}
    out["coverage"]["ecb USD/KRW"] = {"first": str(e.index.min().date()), "last": str(e.index.max().date()), "days": int(len(e))}

    # Why rule (a) tripped (amendment 1): Yahoo's daily bar labelled d holds the previous evening's quote.
    ys = y.copy()
    ys.index = ys.index - pd.Timedelta(days=1)  # Yahoo's bar labelled d+1 = the evening of d
    out["agreement"]["yahoo_evening_vs_ecb"] = agree(ys, e, "USD/KRW Yahoo daily bar labelled d+1 (evening of d) vs ECB(d)")
    hp = os.path.join(root, "fx_hourly", "yahoo_KRW=X_1h.json")
    if os.path.exists(hp):
        with open(hp) as fh:
            r = json.load(fh)["chart"]["result"][0]
        h = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna()
        lab = {}
        for hour in [0, 13, 20, 22]:
            for off in [0, 1]:
                q = h[h.index.hour == hour]
                q = pd.Series(q.values, index=pd.DatetimeIndex(q.index.tz_localize(None).normalize()) + pd.Timedelta(days=off))
                both = pd.concat([y, q], axis=1, keys=["y", "q"], sort=True).dropna()
                lab[f"yahoo daily(d) vs yahoo hourly {hour:02d}:00 UTC of d-{off}"] = round(
                    float((both["y"] / both["q"] - 1).abs().median() * 100), 3)
        out["agreement"]["yahoo_daily_label_test_median_gap_pct"] = lab
        q13 = h[h.index.hour == 13]
        q13 = pd.Series(q13.values, index=pd.DatetimeIndex(q13.index.tz_localize(None).normalize()))
        out["agreement"]["ecb_vs_yahoo_hourly_13utc"] = agree(e, q13, "USD/KRW ECB(d) vs Yahoo hourly quote at 13:00 UTC of d")

    # U(d) vs Coinbase's own USDT-USD daily close.
    u = C.usdt_usd_daily(root, bn["BTCUSDT"])
    usdt = C.coinbase(root, "USDT-USD", 86400)
    usdt.index = usdt.index.floor("D")
    out["agreement"]["u_vs_coinbase_usdt"] = agree(u, usdt, "USDT-to-USD: median(Coinbase BTC-USD / Binance BTCUSDT) vs Coinbase USDT-USD close")
    out["coverage"]["U(d)"] = {"first": str(u.index.min().date()), "last": str(u.index.max().date()), "days": int(len(u))}
    ratio_hours = (cb / bn["BTCUSDT"]["close"]).dropna()
    out["coverage"]["U(d)"]["hours_per_day_median"] = float(ratio_hours.groupby(ratio_hours.index.floor("D")).count().median())

    # The data rules (PLAN.md section 2).
    ag = out["agreement"]
    out["data_rules"] = {
        "a_yahoo_ecb_over1pct_share": ag["yahoo_vs_ecb"]["share_over_1pct"],
        "a_stop": ag["yahoo_vs_ecb"]["share_over_1pct"] > 0.01,
        "a_after_amendment_1_like_for_like_over1pct_share": ag.get("ecb_vs_yahoo_hourly_13utc", {}).get("share_over_1pct"),
        "b_upbit_bithumb_over1pct_share": {c: ag[f"upbit_vs_bithumb_{c}"]["share_over_1pct"] for c in C.COINS},
        "b_stop": any(ag[f"upbit_vs_bithumb_{c}"]["share_over_1pct"] > 0.05 for c in C.COINS),
        "c_u_usdt_over0.5pct_share": ag["u_vs_coinbase_usdt"]["share_over_0.5pct"],
        "c_stop": ag["u_vs_coinbase_usdt"]["share_over_0.5pct"] > 0.02,
    }
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1, default=lambda o: o.item() if isinstance(o, np.generic) else str(o))
    print(json.dumps(out["data_rules"], indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
