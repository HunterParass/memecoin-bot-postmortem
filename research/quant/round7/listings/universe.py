"""Which venue symbol each event would be priced on (symbol lists only: no price is read).

Upbit and Coinbase events: the coin's Binance spot USDT pair and USD-M perpetual, if Binance ever had them
(data.binance.vision's folder list; tried X, 1000X, 1000000X, 1MX). Binance events: Gate, else Bybit spot (decided
when the files are fetched: a missing month file means the coin wasn't there).

Usage: python -I universe.py --events events.csv --out universe.csv
"""
import argparse
import csv
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import UA, get  # noqa: E402

BV = "https://data.binance.vision/"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
GATE = "https://download.gatedata.org/spot/deals/{ym}/{pair}-{ym}.csv.gz"
BYBIT = "https://public.bybit.com/spot/{sym}/{sym}-{y}-{m:02d}.csv.gz"
PREFIXES = ["", "1000", "1000000", "1M"]


def head(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status == 200
        except Exception as e:
            if getattr(e, "code", None) in (403, 404):
                return False
            time.sleep(2 + 3 * i)
    return False


def s3_symbols(prefix):
    """Every symbol folder under a data.binance.vision prefix (S3 listing, 1000 a page)."""
    out, marker = set(), ""
    while True:
        url = f"{S3}?delimiter=/&prefix={prefix}" + (f"&marker={marker}" if marker else "")
        x = get(url).decode()
        out |= {p.split("/")[-2] for p in re.findall(r"<Prefix>([^<]+)</Prefix>", x) if p != prefix}
        m = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        if "<IsTruncated>true</IsTruncated>" not in x or not m:
            return out
        marker = m.group(1)
        time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--out", default="universe.csv")
    a = ap.parse_args()
    ev = list(csv.DictReader(open(a.events, encoding="utf-8")))
    spot = s3_symbols("data/spot/monthly/klines/") | s3_symbols("data/spot/daily/klines/")
    perp = s3_symbols("data/futures/um/monthly/klines/") | s3_symbols("data/futures/um/daily/klines/")
    print("binance spot symbols", len(spot), "perp symbols", len(perp), flush=True)
    rows = []
    for e in ev:
        r = dict(event_id=e["event_id"], venue="", symbol="", perp_symbol="")
        if e["exchange"] in ("upbit", "coinbase"):
            for p in PREFIXES:
                if p + e["coin"] + "USDT" in spot:
                    r["venue"], r["symbol"] = "binance_spot", p + e["coin"] + "USDT"
                    break
            for p in PREFIXES:
                if p + e["coin"] + "USDT" in perp:
                    r["perp_symbol"] = p + e["coin"] + "USDT"
                    break
        else:
            r["venue"], r["symbol"] = "gate_or_bybit", e["coin"]
        rows.append(r)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["event_id", "venue", "symbol", "perp_symbol"])
        w.writeheader()
        w.writerows(rows)
    print("wrote", a.out, len(rows))


if __name__ == "__main__":
    main()
