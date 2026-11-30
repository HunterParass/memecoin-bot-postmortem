"""Download the public, keyless inputs of the kimchi-premium study into a scratch folder (never the repo).

Each source gets its own new, empty folder under ROOT. Gentle: about one request a second, generic User-Agent.
Usage: python -I fetch.py ROOT SOURCE [SOURCE ...]   Sources: upbit bithumb binance coinbase fx
A source whose folder already has files resumes (finished files are skipped).
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

UA = "research-script"
START = dt.datetime(2017, 10, 1, tzinfo=dt.timezone.utc)
END = dt.datetime(2026, 11, 30, 0, 0, tzinfo=dt.timezone.utc)  # exclusive: complete UTC days to Nov 29
PAUSE = 1.0


def get(url, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, */*"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                return None
            if e.code in (403, 451):
                raise
            time.sleep(5 + 15 * i)  # 429 or a server error: back off
        except Exception as e:  # network trouble: retry slowly
            last = e
            time.sleep(5 + 15 * i)
    raise last


def folder(root, name):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    return d


def months(a, b):
    y, m = a
    while (y, m) <= b:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


# Upbit: hourly candles, newest first, 200 a page; `to` is exclusive and in UTC with a trailing Z.
def upbit(root):
    d = folder(root, "upbit")
    for mk in ["KRW-BTC", "KRW-ETH", "KRW-XRP", "KRW-SOL", "KRW-USDT"]:
        out = os.path.join(d, f"{mk}.jsonl")
        done = os.path.join(d, f"{mk}.done")
        if os.path.exists(done):
            continue
        to = END
        if os.path.exists(out):  # resume from the oldest candle already saved
            with open(out) as f:
                rows = [json.loads(line) for line in f if line.strip()]
            if rows:
                to = min(dt.datetime.fromisoformat(r[-1]["candle_date_time_utc"] + "+00:00") for r in rows)
        n = 0
        while to > START:
            url = (f"https://api.upbit.com/v1/candles/minutes/60?market={mk}&count=200"
                   f"&to={to.strftime('%Y-%m-%dT%H:%M:%SZ')}")
            page = json.loads(get(url))
            time.sleep(PAUSE)
            if not page:
                break
            with open(out, "a") as f:
                f.write(json.dumps(page) + "\n")
            n += 1
            oldest = dt.datetime.fromisoformat(page[-1]["candle_date_time_utc"] + "+00:00")
            if oldest >= to:  # no progress: stop rather than loop
                break
            to = oldest
            if len(page) < 200:
                break
        open(done, "w").close()
        print(mk, "pages", n, "oldest", to, flush=True)


# Bithumb (the Korean cross-check): daily candles that start at 15:00 UTC; `to` is read as Korean time.
def bithumb(root):
    d = folder(root, "bithumb")
    for mk in ["KRW-BTC", "KRW-ETH", "KRW-XRP", "KRW-SOL"]:
        out = os.path.join(d, f"{mk}.json")
        if os.path.exists(out):
            continue
        rows, to = [], "2026-11-30 00:00:00"
        while True:
            page = json.loads(get(f"https://api.bithumb.com/v1/candles/days?market={mk}&count=200&to={to.replace(' ', '%20')}"))
            time.sleep(PAUSE)
            if not page:
                break
            rows += page
            oldest = page[-1]["candle_date_time_kst"].replace("T", " ")
            if oldest >= to or len(page) < 200 or oldest < "2018-01-01":
                break
            to = oldest
        with open(out, "w") as f:
            json.dump(rows, f)
        print(mk, "bithumb rows", len(rows), flush=True)


# Binance: 1h klines, monthly zips to Oct 2026 and daily zips for Nov 1-29, 2026.
def binance(root):
    d = folder(root, "binance")
    spans = {"BTCUSDT": (2017, 10), "ETHUSDT": (2017, 10), "XRPUSDT": (2018, 5), "SOLUSDT": (2021, 9),
             "XRPBTC": (2017, 10)}
    for sym, first in spans.items():
        last = (2018, 6) if sym == "XRPBTC" else (2026, 10)
        for y, m in months(first, last):
            f = os.path.join(d, f"{sym}-1h-{y}-{m:02d}.zip")
            if os.path.exists(f):
                continue
            data = get(f"https://data.binance.vision/data/spot/monthly/klines/{sym}/1h/{sym}-1h-{y}-{m:02d}.zip")
            time.sleep(PAUSE)
            if data is None:
                print("missing", sym, y, m, flush=True)
                continue
            with open(f, "wb") as fh:
                fh.write(data)
        if sym == "XRPBTC":
            continue
        for day in range(1, 30):
            f = os.path.join(d, f"{sym}-1h-2026-11-{day:02d}.zip")
            if os.path.exists(f):
                continue
            data = get(f"https://data.binance.vision/data/spot/daily/klines/{sym}/1h/{sym}-1h-2026-11-{day:02d}.zip")
            time.sleep(PAUSE)
            if data is None:
                print("missing", sym, "2026-11", day, flush=True)
                continue
            with open(f, "wb") as fh:
                fh.write(data)
        print(sym, "done", flush=True)


# Coinbase: BTC-USD hourly (300 candles a request) for the USDT-to-USD rate; USDT-USD daily as its check.
def coinbase(root):
    d = folder(root, "coinbase")
    for prod, gran, start in [("BTC-USD", 3600, START), ("USDT-USD", 86400, dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc))]:
        out = os.path.join(d, f"{prod}-{gran}.jsonl")
        done = out + ".done"
        if os.path.exists(done):
            continue
        a = start
        if os.path.exists(out):
            with open(out) as f:
                pages = [json.loads(line) for line in f if line.strip()]
            if pages:
                a = dt.datetime.fromtimestamp(max(p["end"] for p in pages), dt.timezone.utc)
        step = dt.timedelta(seconds=gran * 300)
        while a < END:
            b = min(a + step, END)
            url = (f"https://api.exchange.coinbase.com/products/{prod}/candles?granularity={gran}"
                   f"&start={a.strftime('%Y-%m-%dT%H:%M:%SZ')}&end={b.strftime('%Y-%m-%dT%H:%M:%SZ')}")
            rows = json.loads(get(url))
            time.sleep(PAUSE)
            with open(out, "a") as f:
                f.write(json.dumps({"start": a.timestamp(), "end": b.timestamp(), "rows": rows}) + "\n")
            a = b
        open(done, "w").close()
        print(prod, "done", flush=True)


def fx(root):
    d = folder(root, "fx")
    p1 = int(dt.datetime(2017, 9, 1, tzinfo=dt.timezone.utc).timestamp())
    p2 = int(time.time())
    jobs = [("yahoo_KRW=X.json", f"https://query2.finance.yahoo.com/v8/finance/chart/KRW=X?period1={p1}&period2={p2}&interval=1d"),
            ("ecb_KRW_EUR.csv", "https://data-api.ecb.europa.eu/service/data/EXR/D.KRW.EUR.SP00.A?format=csvdata&startPeriod=2017-09-01"),
            ("ecb_USD_EUR.csv", "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata&startPeriod=2017-09-01")]
    for name, url in jobs:
        f = os.path.join(d, name)
        if os.path.exists(f):
            continue
        data = get(url)
        time.sleep(3)
        with open(f, "wb") as fh:
            fh.write(data)
        print(name, len(data), "bytes", flush=True)


def fx_hourly(root):
    """Yahoo's hourly KRW=X for the last 730 days: only to check what moment Yahoo's daily bar holds (amendment 1)."""
    d = folder(root, "fx_hourly")
    f = os.path.join(d, "yahoo_KRW=X_1h.json")
    if not os.path.exists(f):
        with open(f, "wb") as fh:
            fh.write(get("https://query2.finance.yahoo.com/v8/finance/chart/KRW=X?range=730d&interval=1h"))


if __name__ == "__main__":
    root = sys.argv[1]
    for s in sys.argv[2:]:
        {"upbit": upbit, "bithumb": bithumb, "binance": binance, "coinbase": coinbase, "fx": fx,
         "fx_hourly": fx_hourly}[s](root)
    print("done", sys.argv[2:], flush=True)
