"""Which venues and symbols each event could be priced and shorted on (file lists and HEAD checks only; no price
is read).

  Binance spot      data.binance.vision folder list: COINUSDT, else COINBUSD, else COINBTC (x BTCUSDT), else COINETH
                    (x ETHUSDT); prefixes "", "1000" tried.
  Binance USD-M     data.binance.vision folder list: COINUSDT, 1000COINUSDT (perpetual).
  Bybit USDT perp   public.bybit.com/trading/ folder list: COINUSDT, 1000COINUSDT.
  Gate USDT perp    download.gatedata.org futures_usdt trade file for the event's month exists (HEAD).
  Gate spot         download.gatedata.org spot deals file for the event's month and the month 30 days later (HEAD).
Events of period "after" (on or after 2026-11-01) are skipped: nothing about them is fetched.

Usage: python -I universe.py --events events.csv --out universe.csv
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import UA, get  # noqa: E402

BV = "https://data.binance.vision/"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
GATE_SPOT = "https://download.gatedata.org/spot/deals/{ym}/{pair}-{ym}.csv.gz"
GATE_PERP = "https://download.gatedata.org/futures_usdt/trades/{ym}/{pair}-{ym}.csv.gz"
GATE_FUND = "https://download.gatedata.org/futures_usdt/funding_updates/{ym}/{pair}-{ym}.csv.gz"
BYBIT_LIST = "https://public.bybit.com/trading/"
BYBIT_PERP = "https://public.bybit.com/trading/{sym}/{sym}{day}.csv.gz"
PREFIXES = ["", "1000"]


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


def ym(d):
    return f"{d.year}{d.month:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--out", default="universe.csv")
    a = ap.parse_args()
    ev = [e for e in csv.DictReader(open(a.events, encoding="utf-8")) if e["period"] != "after"]
    spot = s3_symbols("data/spot/monthly/klines/") | s3_symbols("data/spot/daily/klines/")
    perp = s3_symbols("data/futures/um/monthly/klines/") | s3_symbols("data/futures/um/daily/klines/")
    bybit = set(re.findall(r'href="([A-Z0-9]+)/"', get(BYBIT_LIST).decode()))
    print("binance spot", len(spot), "perp", len(perp), "bybit perp", len(bybit), flush=True)
    rows, cache = [], {}
    for i, e in enumerate(ev):
        c = e["coin"]
        T = dt.datetime.fromtimestamp(int(e["t_ms"]) / 1000, dt.timezone.utc)
        r = dict(event_id=e["event_id"], spot_symbol="", spot_quote="", perp_symbol="", bybit_symbol="",
                 gate_perp="", gate_spot_m0="", gate_spot_m1="")
        for q in ("USDT", "BUSD", "BTC", "ETH"):
            hit = [p + c + q for p in PREFIXES if p + c + q in spot]
            if hit:
                r["spot_symbol"], r["spot_quote"] = hit[0], q
                break
        r["perp_symbol"] = next((p + c + "USDT" for p in PREFIXES if p + c + "USDT" in perp), "")
        r["bybit_symbol"] = next((p + c + "USDT" for p in PREFIXES if p + c + "USDT" in bybit), "")
        for key, url in (("gate_perp", GATE_PERP.format(ym=ym(T), pair=c + "_USDT")),
                         ("gate_spot_m0", GATE_SPOT.format(ym=ym(T), pair=c + "_USDT")),
                         ("gate_spot_m1", GATE_SPOT.format(ym=ym(T + dt.timedelta(days=30)), pair=c + "_USDT"))):
            if url not in cache:
                cache[url] = head(url)
                time.sleep(0.4)
            r[key] = int(cache[url])
        rows.append(r)
        if i % 25 == 0:
            print(i, len(ev), e["event_id"], r, flush=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("wrote", a.out, len(rows))


if __name__ == "__main__":
    main()
