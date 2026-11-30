"""Build daily panels (one row per UTC day) from the raw downloads; no return is computed here.

Per Binance coin (<scratch>/panel/<C>_daily.csv): spot_close, perp_close, perp_high, mark_high (only where the
liquidation rule downloaded mark-price candles), fund_day (sum of the settlements in (00:00 t, 00:00 t+1]),
n_settle, fund_src (actual / rebuilt). November 2026 funding is rebuilt from the 1-minute premium index (PLAN
section 2); the rebuild is also made for Sep-Oct 2026 so checks.py can compare it with the real settlements.
Deribit (<scratch>/panel/DERIBIT_<C>_daily.csv): index_close (USD spot index at 00:00 t+1), perp_close, perp_high,
fund_day (sum of hourly interest_1h in (00:00 t, 00:00 t+1]), n_hours; perp close and high from 1-hour candles
(Deribit's daily candles run 08:00-08:00 UTC).
Rates (<scratch>/panel/rates_daily.csv): tbill_pct (13-week coupon equivalent, last published), lend_apy_pct
(USDC lending apyBase: Aave v3 Ethereum, Compound v2 before Aave's first day), lend_src, susde_apy_pct.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import KCOLS, LAST_DAY, FIRST_DAY, panel_dir, raw_dir, read_zip_csv, settle_day, to_time, universe

DAYS = pd.date_range(FIRST_DAY, LAST_DAY, freq="D")


def spot_klines(sym):
    rows = []
    for p in sorted(raw_dir("binance_spot").glob(f"{sym}-*.json")):
        rows += json.loads(p.read_text())
    df = pd.DataFrame(rows, columns=KCOLS)
    arch = sorted(raw_dir("binance_spot_archive").glob(f"{sym}-1d-*.zip"))  # delisted symbols only
    if arch:
        frames = [read_zip_csv(p, KCOLS) for p in arch]
        for x in frames:
            x.columns = KCOLS[: len(x.columns)]
        df = pd.concat([df] + frames, ignore_index=True)
    df["day"] = to_time(df["open_time"]).dt.normalize()
    df = df.drop_duplicates("day").set_index("day").sort_index()
    return df[["close"]].astype(float)


def perp_klines(sym, folder="binance_perp"):
    frames = []
    for p in sorted(raw_dir(folder).glob(f"{sym}-1d-*.zip")):
        df = read_zip_csv(p, KCOLS)
        df.columns = KCOLS[: len(df.columns)]
        frames.append(df[["open_time", "high", "close"]])
    if not frames:
        return pd.DataFrame(columns=["high", "close"], dtype=float)
    df = pd.concat(frames)
    df["day"] = to_time(df["open_time"]).dt.normalize()
    df = df.drop_duplicates("day").set_index("day").sort_index()
    return df[["high", "close"]].astype(float)


def funding_actual(sym):
    frames = [read_zip_csv(p) for p in sorted(raw_dir("binance_funding").glob(f"{sym}-fundingRate-*.zip"))]
    df = pd.concat(frames)
    df["t"] = pd.to_datetime(pd.to_numeric(df["calc_time"]), unit="ms").dt.round("min")
    df = df.drop_duplicates("t").sort_values("t")
    return df[["t", "funding_interval_hours", "last_funding_rate"]].rename(
        columns={"funding_interval_hours": "hours", "last_funding_rate": "rate"}).reset_index(drop=True)


def premium_minutes(sym):
    frames = []
    for p in sorted(raw_dir("binance_premium1m").glob(f"{sym}-1m-*.zip")):
        df = read_zip_csv(p, KCOLS)
        df.columns = KCOLS[: len(df.columns)]
        frames.append(df[["open_time", "close"]])
    if not frames:  # a symbol that no longer trades has no 2026 premium files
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


def binance_panel(sym):
    pdir = panel_dir()
    panel = pd.DataFrame(index=DAYS)
    panel.index.name = "day"
    panel["spot_close"] = spot_klines(sym)["close"]
    pk = perp_klines(sym)
    panel["perp_close"], panel["perp_high"] = pk["close"], pk["high"]
    mk = perp_klines(sym, "binance_mark")
    panel["mark_high"] = mk["high"] if len(mk) else np.nan
    fa = funding_actual(sym)
    fa = fa[fa["t"] <= LAST_DAY + pd.Timedelta(days=1)]
    prem = premium_minutes(sym)
    hours = int(fa["hours"].dropna().iloc[-1]) if fa["hours"].notna().any() else 8
    rb = rebuild_funding(prem, pd.Timestamp("2026-09-01") + pd.Timedelta(hours=hours),
                         LAST_DAY + pd.Timedelta(days=1), hours)
    rb.to_csv(pdir / f"{sym}_funding_rebuilt.csv", index=False)
    fa.to_csv(pdir / f"{sym}_funding_actual.csv", index=False)
    nov = rb[rb["t"] > fa["t"].max() + pd.Timedelta(minutes=1)]  # every settlement after the last real one
    allf = pd.concat([fa.assign(src="actual"), nov.assign(src="rebuilt")])
    allf["day"] = settle_day(allf["t"])
    g = allf.groupby("day")
    panel["fund_day"] = g["rate"].sum()
    panel["n_settle"] = g["rate"].size()
    panel["fund_src"] = g["src"].agg(lambda s: "rebuilt" if (s == "rebuilt").any() else "actual")
    panel.to_csv(pdir / f"{sym}_daily.csv")
    return panel


def deribit_panel(coin):
    d = raw_dir("deribit")
    inst = f"{coin}-PERPETUAL"
    recs = []
    for p in sorted(d.glob(f"{inst}-funding-*.json")):
        recs += json.loads(p.read_text())["result"]
    fr = pd.DataFrame(recs).drop_duplicates("timestamp").sort_values("timestamp")
    fr["t"] = pd.to_datetime(fr["timestamp"], unit="ms")
    fr["day"] = settle_day(fr["t"])
    panel = pd.DataFrame(index=DAYS)
    panel.index.name = "day"
    g = fr.groupby("day")
    panel["fund_day"] = g["interest_1h"].sum()
    panel["n_hours"] = g["interest_1h"].size()
    mid = fr[fr["t"].dt.hour.eq(0) & fr["t"].dt.minute.eq(0)].copy()
    mid["day"] = mid["t"].dt.normalize() - pd.Timedelta(days=1)  # the index at 00:00 t+1 closes day t
    panel["index_close"] = mid.set_index("day")["index_price"].astype(float)
    ticks = []
    for p in sorted(d.glob(f"{inst}-1h-*.json")):
        r = json.loads(p.read_text())["result"]
        ticks.append(pd.DataFrame({"t": r["ticks"], "high": r["high"], "close": r["close"]}))
    k = pd.concat(ticks).drop_duplicates("t")
    k["t"] = pd.to_datetime(k["t"], unit="ms")  # the candle's start hour
    k["day"] = k["t"].dt.normalize()
    k = k.sort_values("t")
    g = k.groupby("day")
    panel["perp_close"] = g["close"].last().astype(float)  # the 23:00 candle closes at 00:00 t+1
    panel["perp_high"] = g["high"].max().astype(float)
    panel["n_candles"] = g.size()
    panel["last_candle_hour"] = g["t"].last().dt.hour
    panel.to_csv(panel_dir() / f"DERIBIT_{coin}_daily.csv")
    return panel


def rates_panel():
    frames = []
    for p in sorted(raw_dir("treasury").glob("bills-*.csv")):
        df = pd.read_csv(p)
        frames.append(df[["Date", "13 WEEKS COUPON EQUIVALENT"]])
    tb = pd.concat(frames)
    tb["day"] = pd.to_datetime(tb["Date"], format="%m/%d/%Y")
    tb = tb.drop_duplicates("day").set_index("day").sort_index()["13 WEEKS COUPON EQUIVALENT"].astype(float)
    out = pd.DataFrame(index=DAYS)
    out.index.name = "day"
    # the rate in force on day t is the last one published before t
    out["tbill_pct"] = tb.reindex(tb.index.union(DAYS)).ffill().shift(1).reindex(DAYS)

    def llama(name, field):
        d = json.loads((raw_dir("llama") / f"{name}.json").read_text())["data"]
        s = pd.DataFrame(d)
        s["day"] = pd.to_datetime(s["timestamp"]).dt.tz_localize(None).dt.normalize()
        s = s.drop_duplicates("day", keep="last").set_index("day")[field].astype(float)
        return s.reindex(s.index.union(DAYS)).ffill(limit=7).shift(1).reindex(DAYS)

    aave, comp = llama("aave_v3_usdc", "apyBase"), llama("compound_v2_usdc", "apyBase")
    first_aave = aave.first_valid_index()
    out["lend_apy_pct"] = np.where(out.index > first_aave, aave, comp)
    out["lend_src"] = np.where(out.index > first_aave, "aave_v3", "compound_v2")
    out.loc[out["lend_apy_pct"].isna(), "lend_src"] = ""
    out["susde_apy_pct"] = llama("susde", "apy")
    out.to_csv(panel_dir() / "rates_daily.csv")
    return out


def main():
    for c in universe():
        p = binance_panel(c["binance"])
        print(c["binance"], "rows", len(p), "first perp", p["perp_close"].first_valid_index(), flush=True)
    for coin in ("BTC", "ETH"):
        deribit_panel(coin)
    rates_panel()
    print("panels written to", panel_dir())


if __name__ == "__main__":
    main()
