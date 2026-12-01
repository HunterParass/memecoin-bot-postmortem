"""Build daily panels (one row per UTC day, May 12, 2023 - Nov 29, 2026) from the raw downloads; no return here.

Per coin (<scratch>/panel/<C>_daily.csv):
  hl_fund, hl_n        HL hourly funding summed over settlements in (00:00 t, 00:00 t+1], and their count
  hl_close/high/low    HL daily candle (UTC day), hl_trades (trade count)
  bn_fund, bn_cover_h  BN settlements summed the same way, and the hours they cover (24 = complete)
  bn_src               actual / rebuilt (November 2026 from the 1-minute premium index, PLAN section 1)
  bn_close/high/low    BN USD-M daily candle; bn_mark_high/low only where the liquidation rule downloaded them
Deribit (<scratch>/panel/DERIBIT_<C>_daily.csv): fund_day (sum of hourly interest_1h), n_hours.
Rates (<scratch>/panel/rates_daily.csv): tbill_pct (13-week coupon equivalent, last published before the day),
lend_apy_pct (Aave v3 Ethereum USDC apyBase, last value before the day), btc_spot, sol_spot (BN spot closes).
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, KCOLS, panel_dir, raw_dir, read_zip_csv, settle_day, to_time

FIRST_DAY, LAST_DAY = pd.Timestamp("2023-05-12"), pd.Timestamp("2026-11-29")
DAYS = pd.date_range(FIRST_DAY, LAST_DAY, freq="D")


def coins():
    u = json.loads((HERE / "universe.json").read_text())
    return list(dict.fromkeys(u["core"] + u["top10"]))


def hl_funding(coin):
    rows = []
    for p in sorted(raw_dir("hl_funding").glob(f"{coin}-*.json")):
        rows += json.loads(p.read_text())
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["time"], unit="ms").dt.round("min")
    df = df.drop_duplicates("t").sort_values("t")
    df["rate"] = df["fundingRate"].astype(float)
    return df[["t", "rate"]].reset_index(drop=True)


def hl_candles(coin):
    c = pd.DataFrame(json.loads((raw_dir("hl_candles") / f"{coin}-1d.json").read_text()))
    c["day"] = pd.to_datetime(c["t"], unit="ms").dt.normalize()
    c = c.drop_duplicates("day").set_index("day").sort_index()
    out = c[["c", "h", "l"]].astype(float).rename(columns={"c": "close", "h": "high", "l": "low"})
    out["trades"] = c["n"].astype(int)
    return out


def bn_klines(sym, folder):
    frames = []
    for p in sorted(raw_dir(folder).glob(f"{sym}-1d-*.zip")):
        df = read_zip_csv(p, KCOLS)
        df.columns = KCOLS[: len(df.columns)]
        frames.append(df[["open_time", "high", "low", "close"]])
    if not frames:
        return pd.DataFrame(columns=["high", "low", "close"], dtype=float)
    df = pd.concat(frames)
    df["day"] = to_time(df["open_time"]).dt.normalize()
    df = df.drop_duplicates("day").set_index("day").sort_index()
    return df[["high", "low", "close"]].astype(float)


def bn_funding_actual(sym):
    frames = [read_zip_csv(p) for p in sorted(raw_dir("bn_funding").glob(f"{sym}-fundingRate-*.zip"))]
    df = pd.concat(frames)
    df["t"] = pd.to_datetime(pd.to_numeric(df["calc_time"]), unit="ms").dt.round("min")
    df = df.drop_duplicates("t").sort_values("t")
    out = df[["t", "funding_interval_hours", "last_funding_rate"]].rename(
        columns={"funding_interval_hours": "hours", "last_funding_rate": "rate"}).reset_index(drop=True)
    out["rate"] = out["rate"].astype(float)
    return out


def premium_minutes(sym):
    frames = []
    for p in sorted(raw_dir("bn_premium1m").glob(f"{sym}-1m-*.zip")):
        df = read_zip_csv(p, KCOLS)
        df.columns = KCOLS[: len(df.columns)]
        frames.append(df[["open_time", "close"]])
    if not frames:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    df = pd.concat(frames)
    df["t"] = to_time(df["open_time"])
    return df.drop_duplicates("t").set_index("t").sort_index()["close"].astype(float)


def rebuild_funding(prem, start, end, hours=8):
    """Binance's formula: F = (P + clamp(0.01% - P, -0.05%, +0.05%)) x N/8, P = time-weighted (1..n) mean premium."""
    rows = []
    t = start
    vals, idx = prem.values, prem.index
    while t <= end:
        lo, hi = idx.searchsorted(t - pd.Timedelta(hours=hours)), idx.searchsorted(t)
        w = vals[lo:hi]
        if len(w) >= 0.9 * hours * 60:
            wt = np.arange(1, len(w) + 1)
            p = float((w * wt).sum() / wt.sum())
            rows.append((t, hours, (p + float(np.clip(0.0001 - p, -0.0005, 0.0005))) * hours / 8))
        t += pd.Timedelta(hours=hours)
    return pd.DataFrame(rows, columns=["t", "hours", "rate"])


def coverage_hours(t):
    """Hours each settlement covers: the gap since the previous settlement (capped at 8 h)."""
    h = pd.Series(pd.to_datetime(t)).diff().dt.total_seconds() / 3600
    return h.fillna(8).clip(upper=8).values


def coin_panel(coin):
    sym = coin + "USDT"
    panel = pd.DataFrame(index=DAYS)
    panel.index.name = "day"
    hf = hl_funding(coin)
    hf["day"] = settle_day(hf["t"])
    g = hf.groupby("day")["rate"]
    panel["hl_fund"], panel["hl_n"] = g.sum(), g.size()
    hc = hl_candles(coin)
    for k in ("close", "high", "low", "trades"):
        panel["hl_" + k] = hc[k]
    fa = bn_funding_actual(sym)
    fa = fa[fa["t"] <= LAST_DAY + pd.Timedelta(days=1)]
    hours = int(fa["hours"].dropna().iloc[-1]) if fa["hours"].notna().any() else 8
    rb = rebuild_funding(premium_minutes(sym), pd.Timestamp("2026-09-01") + pd.Timedelta(hours=hours),
                         LAST_DAY + pd.Timedelta(days=1), hours)
    rb.to_csv(panel_dir() / f"{sym}_funding_rebuilt.csv", index=False)
    fa.to_csv(panel_dir() / f"{sym}_funding_actual.csv", index=False)
    nov = rb[rb["t"] > fa["t"].max() + pd.Timedelta(minutes=1)]  # every settlement after the last archived one
    allf = pd.concat([fa.assign(src="actual"), nov.assign(src="rebuilt")]).sort_values("t")
    allf["cover"] = coverage_hours(allf["t"])
    allf["day"] = settle_day(allf["t"])
    g = allf.groupby("day")
    panel["bn_fund"], panel["bn_cover_h"] = g["rate"].sum(), g["cover"].sum()
    panel["bn_n"] = g["rate"].size()
    panel["bn_src"] = g["src"].agg(lambda s: "rebuilt" if (s == "rebuilt").any() else "actual")
    bk = bn_klines(sym, "bn_perp")
    for k in ("close", "high", "low"):
        panel["bn_" + k] = bk[k]
    mk = bn_klines(sym, "bn_mark")
    panel["bn_mark_high"] = mk["high"] if len(mk) else np.nan
    panel["bn_mark_low"] = mk["low"] if len(mk) else np.nan
    panel.to_csv(panel_dir() / f"{coin}_daily.csv")
    return panel


def deribit_panel(coin):
    recs = []
    for p in sorted(raw_dir("deribit").glob(f"{coin}-PERPETUAL-funding-*.json")):
        recs += json.loads(p.read_text())["result"]
    fr = pd.DataFrame(recs).drop_duplicates("timestamp").sort_values("timestamp")
    fr["t"] = pd.to_datetime(fr["timestamp"], unit="ms")
    fr["day"] = settle_day(fr["t"])
    g = fr.groupby("day")["interest_1h"]
    panel = pd.DataFrame(index=DAYS)
    panel.index.name = "day"
    panel["fund_day"], panel["n_hours"] = g.sum(), g.size()
    panel.to_csv(panel_dir() / f"DERIBIT_{coin}_daily.csv")


def rates_panel():
    frames = [pd.read_csv(p)[["Date", "13 WEEKS COUPON EQUIVALENT"]]
              for p in sorted(raw_dir("treasury").glob("bills-*.csv"))]
    tb = pd.concat(frames)
    tb["day"] = pd.to_datetime(tb["Date"], format="%m/%d/%Y")
    tb = tb.drop_duplicates("day").set_index("day").sort_index()["13 WEEKS COUPON EQUIVALENT"].astype(float)
    out = pd.DataFrame(index=DAYS)
    out.index.name = "day"
    out["tbill_pct"] = tb.reindex(tb.index.union(DAYS)).ffill().shift(1).reindex(DAYS)
    s = pd.DataFrame(json.loads((raw_dir("llama") / "aave_v3_usdc.json").read_text())["data"])
    s["day"] = pd.to_datetime(s["timestamp"]).dt.tz_localize(None).dt.normalize()
    s = s.drop_duplicates("day", keep="last").set_index("day")["apyBase"].astype(float)
    out["lend_apy_pct"] = s.reindex(s.index.union(DAYS)).ffill(limit=7).shift(1).reindex(DAYS)
    for sym, col in (("BTCUSDT", "btc_spot"), ("SOLUSDT", "sol_spot")):
        rows = []
        for p in sorted(raw_dir("bn_spot").glob(f"{sym}-*.json")):
            rows += json.loads(p.read_text())
        k = pd.DataFrame(rows, columns=KCOLS)
        k["day"] = to_time(k["open_time"]).dt.normalize()
        out[col] = k.drop_duplicates("day").set_index("day")["close"].astype(float)
    out.to_csv(panel_dir() / "rates_daily.csv")


def main():
    for c in coins():
        p = coin_panel(c)
        print(c, "rows", len(p), "first HL funding day", p["hl_fund"].first_valid_index(),
              "first BN funding day", p["bn_fund"].first_valid_index(), flush=True)
    for c in ("BTC", "ETH"):
        deribit_panel(c)
    rates_panel()
    print("panels written to", panel_dir())


if __name__ == "__main__":
    main()
