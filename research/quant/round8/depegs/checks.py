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


if __name__ == "__main__":
    {"A": part_a}[sys.argv[1]]()
