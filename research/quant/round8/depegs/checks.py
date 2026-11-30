"""Data checks before scoring (PLAN section 2). Part A: coverage and source agreement (aggregates only, no event
outcome). Part B (after the event list is frozen and the hourly windows are downloaded): the two big events in two
or more sources. Writes checks.json beside this script.
Usage: python -I checks.py A    |    python -I checks.py B
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

OUT = os.path.join(C.HERE, "checks.json")


def load():
    return json.load(open(OUT)) if os.path.exists(OUT) else {}


def part_a():
    res = load()
    coins, prim, src, sec = C.build_panel()
    sp = C.supply_panel(coins)
    notable = sp >= C.NOTABLE
    # coverage of the coins that are ever notable
    cov = []
    for cid in coins.index:
        nd = int(notable[cid].sum())
        if nd == 0:
            continue
        p = prim[cid].dropna()
        s = C.supply(cid)
        cov.append({"id": cid, "symbol": coins.symbol[cid], "name": coins.name[cid], "mech": coins.mech[cid],
                    "notable_days": nd, "notable_first": str(notable.index[notable[cid]].min().date()),
                    "price_first": str(p.index.min().date()) if len(p) else None,
                    "price_last": str(p.index.max().date()) if len(p) else None,
                    "price_days": int(len(p)),
                    "notable_days_without_price": int((notable[cid] & prim[cid].isna()).sum()),
                    "src_llama": int((src[cid] == "llama").sum()), "src_exchange": int(src[cid].isin(
                        ["binance", "kraken"]).sum()),
                    "supply_first": str(s.index.min().date()) if len(s) else None,
                    "second_source_days": int(sec[cid].notna().sum())})
    res["coverage"] = cov
    res["coverage_summary"] = {
        "candidates": int(len(coins)), "ever_notable": len(cov),
        "ever_notable_without_any_price": [c["symbol"] for c in cov if c["price_days"] == 0],
        "notable_coin_days_2018_2020_with_price": int((notable & prim.notna()).loc[:"2020-12-31"].values.sum()),
        "notable_coin_days_2018_2020": int(notable.loc[:"2020-12-31"].values.sum())}
    # Binance pairs whose identity needs checking (renamed tokens): first month and the median price level
    ident = {}
    for sym in ["FRAXUSDT", "XUSDUSDT", "USDSUSDT", "USDTUSD", "USDCUSD", "USTCUSDT", "USTUSDT"]:
        h = C.binance_hourly(sym)
        ident[sym] = {"first": str(h.index.min()) if len(h) else None, "last": str(h.index.max()) if len(h) else None,
                      "median_close": float(h.close.median()) if len(h) else None}
    res["binance_pairs"] = ident
    # USDT/USD sources agree?
    k = C.kraken_usdt_midnight()
    b = C.bitstamp("usdtusd", "1h")["open"]
    b = b[b.index.hour == 0]
    b.index = b.index.normalize()
    cb = C.coinbase_daily("USDT-USD")["open"]
    agree = {}
    for name, (x, y) in {"kraken_vs_bitstamp": (k, b), "bitstamp_vs_coinbase": (b, cb), "kraken_vs_coinbase": (k, cb)
                         }.items():
        j = pd.concat([x, y], axis=1).dropna()
        g = (j.iloc[:, 0] / j.iloc[:, 1] - 1).abs()
        agree[name] = {"days": int(len(j)), "median_abs_gap": float(g.median()) if len(j) else None,
                       "share_over_1pct": float((g > 0.01).mean()) if len(j) else None}
    agree["kraken_days"] = int(len(k))
    agree["kraken_first_last"] = [str(k.index.min().date()), str(k.index.max().date())] if len(k) else None
    agree["bitstamp_usdtusd_first"] = str(b.index.min().date()) if len(b) else None
    res["usdt_usd_sources"] = agree
    # DefiLlama against the second-source median on all days both exist (aggregates only)
    rows = []
    for cid in coins.index:
        m = (src[cid] == "llama") & sec[cid].notna() & notable[cid]
        if m.sum() < 30:
            continue
        g = (prim[cid][m] / sec[cid][m] - 1).abs()
        rows.append({"id": cid, "symbol": coins.symbol[cid], "days": int(m.sum()), "median_abs_gap": float(g.median()),
                     "share_over_1pct": float((g > 0.01).mean()), "share_over_3pct": float((g > 0.03).mean())})
    res["llama_vs_second_source"] = rows
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps({k: res[k] for k in ["coverage_summary", "binance_pairs", "usdt_usd_sources"]}, indent=1))
    print(pd.DataFrame(rows).to_string())
    print(pd.DataFrame(cov)[["id", "symbol", "mech", "notable_first", "notable_days", "price_first", "price_last",
                             "notable_days_without_price", "src_exchange", "second_source_days"]].to_string())


def win(name):
    p = os.path.join(C.ROOT, "windows", name)
    return json.load(open(p)) if os.path.exists(p) else None


def hourly_from_trades(tr):
    """Kraken trades [price, volume, time, ...] -> hourly low / close / dollar volume."""
    if not tr:
        return pd.DataFrame(columns=["low", "close", "usd"])
    df = pd.DataFrame({"p": [float(x[0]) for x in tr], "v": [float(x[1]) for x in tr]},
                      index=pd.to_datetime([float(x[2]) for x in tr], unit="s"))
    g = df.groupby(df.index.floor("h"))
    return pd.DataFrame({"low": g.p.min(), "close": g.p.last(), "usd": (df.p * df.v).groupby(df.index.floor("h")).sum()})


def hourly_coinbase(rows):
    if not rows:
        return pd.DataFrame(columns=["low", "close"])
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"])
    df.index = pd.to_datetime(df.pop("t"), unit="s")
    df = df.astype(float).sort_index()
    return df[df.volume > 0]


def hourly_curve(js):
    """Curve's OHLC answer -> hourly low / close (the price of the main token in the reference token)."""
    rows = js.get("data", js) if isinstance(js, dict) else js
    if not rows:
        return pd.DataFrame(columns=["low", "close"])
    df = pd.DataFrame(rows)
    t = "time" if "time" in df.columns else "timestamp"
    df.index = pd.to_datetime(df.pop(t), unit="s")
    df = df[["high", "close"]].astype(float).sort_index()
    # the API quotes the reference token in the main token (USDT per... inverted: 1.21 at USDC's worst hour), so the
    # main token's low in the reference token is 1 / high
    return pd.DataFrame({"low": 1 / df.high, "close": 1 / df.close}, index=df.index)


def low_back(h, a, b, label):
    """Lowest hourly low in [a, b] and the first hour after it with a close at or above $0.995."""
    h = h.loc[a:b]
    if not len(h):
        return {"source": label, "low": None, "when": "no data"}
    when = h.low.idxmin()
    after = h.loc[when:]
    back = after.index[after.close >= C.EXIT]
    return {"source": label, "low": float(h.low.min()), "when": str(when),
            "back": str(back[0]) if len(back) else "not in the window"}


def part_b():
    res = load()
    usd = C.usdt_usd_hourly()
    cb_usdt22 = hourly_coinbase(win("big-cb-USDT-USD-2022.json"))
    cb_usdt23 = hourly_coinbase(win("big-cb-USDT-USD-2023.json"))
    usdt = pd.concat([usd, cb_usdt22.close.shift(1), cb_usdt23.close.shift(1)], axis=1).bfill(axis=1).iloc[:, 0]
    usdt = usdt[~usdt.index.duplicated()].sort_index()

    def in_usd(h):
        f = usdt.reindex(h.index).ffill().fillna(1.0)
        return h[["low", "close"]].mul(f, axis=0)

    lp = C.llama_prices()
    big = {}
    # USDC, March 2023
    a, b = "2023-03-08", "2023-03-16"
    rows = [low_back(in_usd(C.binance_hourly("USDCUSDT")), a, b, "Binance USDC/USDT x USDT's dollar price"),
            low_back(C.bitstamp("usdcusd", "1h"), a, b, "Bitstamp USDC/USD"),
            low_back(hourly_from_trades(win("big-kr-USDCUSD-2023.json")), a, b, "Kraken USDC/USD (trades)")]
    cu = win("big-curve-USDC-USDT-2023.json")
    if cu:
        rows.append(low_back(in_usd(hourly_curve(cu)), a, b, "Curve 3pool USDC in USDT x USDT's dollar price"))
    d = lp["usd-coin"].loc[a:b]
    rows.append({"source": "DefiLlama daily (00:00 UTC)", "low": float(d.min()), "when": str(d.idxmin().date()),
                 "back": str(d.loc[d.idxmin():][d.loc[d.idxmin():] >= C.EXIT].index.min())})
    big["USDC, Mar 8-16, 2023"] = rows
    # DAI, March 2023
    rows = [low_back(hourly_coinbase(win("big-cb-DAI-USD-2023.json")), a, b, "Coinbase DAI-USD")]
    cu = win("big-curve-DAI-USDT-2023.json")
    if cu:
        rows.append(low_back(in_usd(hourly_curve(cu)), a, b, "Curve 3pool DAI in USDT x USDT's dollar price"))
    d = lp["dai"].loc[a:b]
    rows.append({"source": "DefiLlama daily (00:00 UTC)", "low": float(d.min()), "when": str(d.idxmin().date()),
                 "back": str(d.loc[d.idxmin():][d.loc[d.idxmin():] >= C.EXIT].index.min())})
    big["DAI, Mar 8-16, 2023"] = rows
    # UST, May 2022
    a, b = "2022-05-05", "2022-05-21"
    ust = pd.concat([C.binance_hourly("USTUSDT"), C.binance_hourly("USTCUSDT")]).sort_index()
    rows = [low_back(in_usd(ust), a, b, "Binance UST/USDT x USDT's dollar price"),
            low_back(hourly_coinbase(win("big-cb-UST-USD.json")), a, b, "Coinbase UST-USD"),
            low_back(hourly_from_trades(win("big-kr-USTUSD-2022.json")), "2022-05-07", "2022-05-08",
                     "Kraken UST/USD (trades, May 7 only)")]
    cu = win("big-curve-UST-3CRV-2022.json")
    if cu:
        rows.append(low_back(hourly_curve(cu), a, b, "Curve UST-wormhole pool, UST in 3CRV (3CRV is about $1.02)"))
    d = lp["terrausd"].loc[a:b]
    rows.append({"source": "DefiLlama daily (00:00 UTC)", "low": float(d.min()), "when": str(d.idxmin().date()),
                 "back": "never" if not (d.loc[d.idxmin():] >= C.EXIT).any() else "yes"})
    big["UST, May 5-21, 2022"] = rows
    # USDT, May 2022 (UST's week)
    rows = [low_back(cb_usdt22, a, b, "Coinbase USDT-USD"), low_back(C.bitstamp("usdtusd", "1h"), a, b,
                                                                     "Bitstamp USDT/USD")]
    cu = win("big-curve-USDT-USDC-2022.json")
    if cu:
        rows.append(low_back(hourly_curve(cu), a, b, "Curve 3pool USDT in USDC"))
    d = lp["tether"].loc[a:b]
    rows.append({"source": "DefiLlama daily (00:00 UTC)", "low": float(d.min()), "when": str(d.idxmin().date())})
    big["USDT, May 5-21, 2022"] = rows
    # the daily 00:00 prices of the two big events, side by side
    daily = {}
    coins, prim, src, sec = C.build_panel()
    for label, cid, a, b in [("USDC", "2", "2023-03-09", "2023-03-15"), ("UST", "3", "2022-05-06", "2022-05-16")]:
        daily[label] = [{"day": str(d.date()), "primary": None if pd.isna(prim.at[d, cid]) else float(prim.at[d, cid]),
                         "second_median": None if pd.isna(sec.at[d, cid]) else float(sec.at[d, cid])}
                        for d in pd.date_range(a, b)]
    res["big_events"] = big
    res["big_events_daily"] = daily
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps({"big_events": big, "big_events_daily": daily}, indent=1))


if __name__ == "__main__":
    {"A": part_a, "B": part_b}[sys.argv[1]]()
