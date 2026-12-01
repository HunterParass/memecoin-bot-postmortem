"""Metadata-only probe, run before PLAN.md: what exists and how far back. Prints counts, timestamps, field names and
names; never a funding rate, price or volume value. python -I probe.py"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import get, hl_post, raw_dir, s3_list

d = raw_dir("probe")


def ts(ms):
    return str(pd.Timestamp(int(ms), unit="ms"))


meta = json.loads(hl_post({"type": "meta"}))
(d / "hl_meta.json").write_text(json.dumps(meta))
uni = meta["universe"]
print("HL meta keys:", list(meta), "| asset fields:", sorted({k for a in uni for k in a}))
print("HL perps:", len(uni), "delisted:", sum(bool(a.get("isDelisted")) for a in uni))

for coin in ("BTC", "ETH", "SOL"):
    rows = json.loads(hl_post({"type": "fundingHistory", "coin": coin, "startTime": 0}))
    print(f"HL fundingHistory {coin}: {len(rows)} rows from startTime=0; fields {sorted(rows[0]) if rows else None};"
          f" first {ts(rows[0]['time']) if rows else None}; last {ts(rows[-1]['time']) if rows else None}")
    if rows:
        gaps = pd.Series([r["time"] for r in rows]).diff().dropna() / 3.6e6
        print(f"   spacing (hours) of those rows: {gaps.value_counts().head(3).to_dict()}")
    c = json.loads(hl_post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1d", "startTime": 0,
                                                                  "endTime": 1_800_000_000_000}}))
    print(f"HL candleSnapshot 1d {coin}: {len(c)} candles; fields {sorted(c[0]) if c else None};"
          f" first {ts(c[0]['t']) if c else None}; last {ts(c[-1]['t']) if c else None}")

# Binance archive: which USD-M symbols have funding files, and is November 2026 archived yet (names and keys only)
syms = s3_list("data/futures/um/monthly/fundingRate/")
print("Binance USD-M symbols with monthly funding files:", len(syms))
(d / "binance_funding_symbols.json").write_text(json.dumps(syms))
for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
    keys = [k for k in s3_list(f"data/futures/um/monthly/fundingRate/{sym}/", delimiter=False) if k.endswith(".zip")]
    span = (keys[0][-11:-4], keys[-1][-11:-4]) if keys else None
    print(sym, "funding months:", len(keys), span)
    for kind, pre in (("klines 1d daily Nov", f"data/futures/um/daily/klines/{sym}/1d/{sym}-1d-2026-11-3"),
                      ("premium 1m daily Nov",
                       f"data/futures/um/daily/premiumIndexKlines/{sym}/1m/{sym}-1m-2026-11-3"),
                      ("klines 1d monthly Nov", f"data/futures/um/monthly/klines/{sym}/1d/{sym}-1d-2026-11")):
        ks = [k for k in s3_list(pre, delimiter=False) if k.endswith(".zip")]
        print("  ", kind, [k.rsplit("/", 1)[1] for k in ks])
r = get("https://www.deribit.com/api/v2/public/get_instruments?currency=any&kind=future&expired=false")
ins = [i["instrument_name"] for i in json.loads(r)["result"] if i["instrument_name"].endswith("PERPETUAL")]
print("Deribit perpetuals:", ins)
