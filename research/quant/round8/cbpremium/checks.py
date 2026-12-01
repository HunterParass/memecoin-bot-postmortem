"""Data checks before any premium or return (PLAN.md section 3): prices and conversion rates only.

Writes checks.json: rows and missing hours per series and period, Coinbase's first candles, the two USDT-to-dollar
routes compared, and the November 2026 funding rebuild check (which decides whether the rebuild is used).
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (  # noqa: E402
    DATA_END,
    HERE,
    ROOT,
    SPLIT,
    WARM_START,
    binance_funding,
    binance_klines,
    coinbase,
    premium_index_1m,
    rebuild_funding,
)


def coverage(idx, start, end):
    """Rows and missing hours of an hourly series on [max(start, first row), end)."""
    idx = idx[(idx >= start) & (idx < end)]
    if len(idx) == 0:
        return {"rows": 0}
    a = max(start, idx.min().floor("h"))
    grid = pd.date_range(a, end - pd.Timedelta(hours=1), freq="h", tz="UTC")
    miss = grid.difference(idx)
    return {"first": str(idx.min()), "rows": int(len(idx)), "expected": int(len(grid)),
            "missing": int(len(miss)), "missing_share": float(len(miss) / len(grid))}


def periods(idx):
    return {"warmup_and_fit": coverage(idx, WARM_START, SPLIT), "scored_and_after": coverage(idx, SPLIT, DATA_END)}


def main():
    out = {"series": {}}
    for prod in ["BTC-USD", "ETH-USD", "SOL-USD", "USDT-USD"]:
        out["series"][f"coinbase {prod}"] = periods(coinbase(prod).index)
    for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT", "USDCUSDT"]:
        out["series"][f"binance spot {sym}"] = periods(binance_klines("binance_spot", sym).index)
    for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
        out["series"][f"binance perp {sym}"] = periods(binance_klines("binance_perp", sym).index)
    with open(os.path.join(ROOT, "coinbase_hourly", "first_candles.json")) as f:
        out["coinbase_first_daily_candle"] = json.load(f)

    # The two USDT-to-dollar routes: Coinbase USDT-USD close vs 1 / Binance USDCUSDT close, same hour.
    cb = coinbase("USDT-USD")["close"]
    uc = 1.0 / binance_klines("binance_spot", "USDCUSDT")["close"]
    both = pd.concat([cb, uc], axis=1, keys=["cb", "usdc"]).dropna()
    diff = (both["cb"] / both["usdc"] - 1).abs()
    by_year = {str(y): {"hours": int(len(g)), "median_abs_diff": float(g.median()),
                        "share_over_0.2pct": float((g > 0.002).mean())}
               for y, g in diff.groupby(diff.index.year)}
    share = float((diff > 0.002).mean())
    out["usdt_routes"] = {"common_hours": int(len(both)), "median_abs_diff": float(diff.median()),
                          "share_over_0.2pct": share, "by_year": by_year,
                          "rule_a_tripped": bool(share > 0.02),
                          "usdc_hours_before_cb_usdt": int((uc.index < cb.index.min()).sum())}
    hours = pd.date_range(WARM_START, DATA_END - pd.Timedelta(hours=1), freq="h", tz="UTC")
    src = pd.Series(np.where(cb.reindex(hours).notna(), "cb", np.where(uc.reindex(hours).notna(), "usdc", "none")),
                    index=hours)
    out["usdt_route_used"] = {
        name: src[(src.index >= a) & (src.index < b)].value_counts(normalize=True).round(5).to_dict()
        for name, (a, b) in {"warmup_and_fit": (WARM_START, SPLIT), "scored_and_after": (SPLIT, DATA_END)}.items()}

    # November 2026 funding: rebuild Sep 1 - Oct 31 from the 1-minute premium index and compare (PLAN section 2).
    nf = {}
    ok_all = True
    for c in ["BTC", "ETH", "SOL"]:
        sym = f"{c}USDT"
        real = binance_funding(sym)
        prem = premium_index_1m(sym)
        a, b = pd.Timestamp("2026-09-01", tz="UTC"), pd.Timestamp("2026-10-31 16:00", tz="UTC")
        rr = real[(real.index > a) & (real.index <= b)]
        steps = rr.index.to_series().diff().dropna().dt.total_seconds() / 3600
        hours_n = int(steps.mode().iloc[0])
        rb = rebuild_funding(prem, a + pd.Timedelta(hours=hours_n), b, hours_n)
        j = pd.concat([rr, rb], axis=1, keys=["real", "rebuilt"]).dropna()
        day = (j.index - pd.Timedelta(minutes=1)).floor("D")
        ds = j.groupby(day).sum()
        corr = float(np.corrcoef(ds["real"], ds["rebuilt"])[0, 1])
        mae = float((j["real"] - j["rebuilt"]).abs().median())
        passes = bool(corr >= 0.95 and mae <= 0.000005)
        ok_all &= passes
        per_day = real.groupby((real.index - pd.Timedelta(minutes=1)).floor("D")).size()
        nf[c] = {"interval_hours": hours_n, "settlements_compared": int(len(j)), "daily_sum_corr": corr,
                 "median_abs_error": mae, "passes": passes, "last_real_settlement": str(real.index[-1]),
                 "first_real_settlement": str(real.index[0]),
                 "settlements_per_day": per_day.value_counts().sort_index().astype(int).to_dict()}
    nf["decision"] = "rebuilt" if ok_all else "end_perp_scoring_2026-10-30"
    out["november_funding"] = nf
    out["note"] = "Prices and conversion rates only: no premium or return was computed here."
    with open(os.path.join(HERE, "checks.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print(json.dumps(out, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
