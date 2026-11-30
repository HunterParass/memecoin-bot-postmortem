"""Download the public, keyless inputs of the stablecoin-depeg study into a scratch folder (never the repo).

Each source gets its own folder under ROOT (new and empty on a first run; a rerun resumes, skipping finished files).
Gentle: about one request a second, a generic User-Agent, nothing about anyone sent.
Usage: python -I fetch.py ROOT SOURCE [SOURCE ...]
Sources: llama supply binance kraken bitstamp coinbase yahoo yields   (plus `windows`, run after the event list)
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

UA = "research-script/1.0"
PAUSE = 1.0
T0 = dt.datetime(2017, 12, 1, tzinfo=dt.timezone.utc)
END = dt.datetime(2026, 11, 30, 23, 0, tzinfo=dt.timezone.utc)

BINANCE = ["USDCUSDT", "PAXUSDT", "USDPUSDT", "TUSDUSDT", "BUSDUSDT", "DAIUSDT", "SUSDUSDT", "FDUSDUSDT", "USTUSDT",
           "USTBUSD", "USTCUSDT", "USTCBUSD", "USDEUSDT", "FRAXUSDT", "USD1USDT", "RLUSDUSDT", "XUSDUSDT", "USDTUSD",
           "USDCUSD", "USDSUSDT"]
COINBASE_DAILY = ["UST-USD", "USDT-USD", "DAI-USD", "BUSD-USD", "PAX-USD", "GUSD-USD", "PYUSD-USD", "USDS-USD",
                  "USD1-USD", "BTC-USD", "SOL-USD"]
BITSTAMP = ["usdtusd", "usdcusd", "pyusdusd"]


def get(url, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, */*"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 404):
                return None
            if e.code in (401, 403, 451):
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


def save(path, data):
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def ts(t):
    return int(t.timestamp())


def llama(root):
    d = folder(root, "llama")
    for name, url in [("stablecoins.json", "https://stablecoins.llama.fi/stablecoins"),
                      ("stablecoinprices.json", "https://stablecoins.llama.fi/stablecoinprices")]:
        p = os.path.join(d, name)
        if not os.path.exists(p):
            save(p, get(url))
            time.sleep(PAUSE)


def candidates(root):
    """USD-pegged coins on DefiLlama's list, minus bridged copies (PLAN section 1)."""
    lst = json.load(open(os.path.join(root, "llama", "stablecoins.json")))["peggedAssets"]
    return [x for x in lst if x["pegType"] == "peggedUSD" and not re.search(r"Peg|Bridged|Wrapped", x["name"])]


def supply(root):
    d = folder(root, "supply")
    for x in candidates(root):
        p = os.path.join(d, f"{x['id']}.json")
        if os.path.exists(p):
            continue
        b = get(f"https://stablecoins.llama.fi/stablecoincharts/all?stablecoin={x['id']}")
        save(p, b if b is not None else b"[]")
        time.sleep(PAUSE)


def binance(root):
    d = folder(root, "binance")
    for sym in BINANCE:
        lst = get("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?"
                  f"prefix=data/spot/monthly/klines/{sym}/1h/&delimiter=/")
        time.sleep(PAUSE)
        keys = re.findall(r"<Key>(data/spot/monthly/klines/[^<]+\.zip)</Key>", lst.decode())
        for k in keys:
            p = os.path.join(d, os.path.basename(k))
            if os.path.exists(p):
                continue
            b = get("https://data.binance.vision/" + k)
            if b:
                save(p, b)
            time.sleep(PAUSE)


def kraken(root):
    """USDT/USD 2018-2020: for each UTC day, Kraken's trades from 1 hour before 00:00 (24 hours if that hour had none),
    paged until a trade at or after 00:00 is seen. Saved per day as the trades of that window."""
    d = folder(root, "kraken")
    day = dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc)
    stop = dt.datetime(2021, 1, 2, tzinfo=dt.timezone.utc)
    while day < stop:
        p = os.path.join(d, f"USDTUSD-{day:%Y-%m-%d}.json")
        if not os.path.exists(p):
            out = []
            for back in (1, 24):
                since = int((ts(day) - back * 3600) * 1e9)
                out = []
                for _ in range(40):
                    b = get(f"https://api.kraken.com/0/public/Trades?pair=USDTZUSD&since={since}")
                    time.sleep(PAUSE)
                    r = json.loads(b)
                    if r.get("error"):
                        time.sleep(10)
                        continue
                    res = r["result"]
                    tr = res.get("USDTZUSD", [])
                    out += tr
                    if not tr or float(tr[-1][2]) >= ts(day):
                        break
                    since = int(res["last"])
                if out and float(out[0][2]) < ts(day):
                    break  # a trade before 00:00 exists in this window
            save(p, json.dumps(out).encode())
        day += dt.timedelta(days=1)


def bitstamp(root):
    d = folder(root, "bitstamp")
    for pair in BITSTAMP:
        for step, tag in ((3600, "1h"), (86400, "1d")):
            p = os.path.join(d, f"{pair}-{tag}.json")
            if os.path.exists(p):
                continue
            rows, start = {}, ts(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc))
            while start < ts(END):
                b = get(f"https://www.bitstamp.net/api/v2/ohlc/{pair}/?step={step}&limit=1000&start={start}")
                time.sleep(PAUSE)
                data = json.loads(b)["data"]["ohlc"] if b else []
                data = [x for x in data if int(x["timestamp"]) >= start]
                for x in data:
                    rows[int(x["timestamp"])] = x
                start = (max(int(x["timestamp"]) for x in data) + step) if data else start + 1000 * step
            save(p, json.dumps([rows[k] for k in sorted(rows)]).encode())


def coinbase_candles(prod, gran, a, b):
    """All candles [time, low, high, open, close, volume] of a product between datetimes a and b (300 a request)."""
    rows = {}
    t = a
    while t < b:
        u = min(b, t + dt.timedelta(seconds=gran * 300))
        r = get(f"https://api.exchange.coinbase.com/products/{prod}/candles?granularity={gran}"
                f"&start={t:%Y-%m-%dT%H:%M:%SZ}&end={u:%Y-%m-%dT%H:%M:%SZ}")
        time.sleep(PAUSE)
        for x in (json.loads(r) if r else []):
            if isinstance(x, list):
                rows[int(x[0])] = x
        t = u
    return [rows[k] for k in sorted(rows)]


def coinbase(root):
    d = folder(root, "coinbase")
    for prod in COINBASE_DAILY:
        p = os.path.join(d, f"{prod}-1d.json")
        if not os.path.exists(p):
            a = dt.datetime(2021, 12, 1, tzinfo=dt.timezone.utc) if prod in ("BTC-USD", "SOL-USD") else T0
            save(p, json.dumps(coinbase_candles(prod, 86400, a, END)).encode())


def yahoo(root):
    d = folder(root, "yahoo")
    p = os.path.join(d, "IRX.json")
    if not os.path.exists(p):
        for i in range(6):
            h = f"query{1 + i % 2}.finance.yahoo.com"
            b = get(f"https://{h}/v8/finance/chart/%5EIRX?period1=1483228800&period2={ts(END)}&interval=1d")
            if b:
                save(p, b)
                break
            time.sleep(30)


def yields(root):
    """Aave's USDC supply rate history (DefiLlama yields): the pool list, then the USDC pools of Aave v2/v3 on Ethereum."""
    d = folder(root, "yields")
    p = os.path.join(d, "pools.json")
    if not os.path.exists(p):
        save(p, get("https://yields.llama.fi/pools"))
        time.sleep(PAUSE)
    pools = json.load(open(p))["data"]
    for x in pools:
        if x["project"] in ("aave-v2", "aave-v3") and x["chain"] == "Ethereum" and x["symbol"] == "USDC":
            q = os.path.join(d, f"chart-{x['project']}-{x['pool']}.json")
            if not os.path.exists(q):
                save(q, get(f"https://yields.llama.fi/chart/{x['pool']}"))
                time.sleep(PAUSE)


def windows(root):
    """Hourly data around the frozen events, for cross-checks and depth (windows.json beside this script, written after the event list was frozen)."""
    here = os.path.dirname(os.path.abspath(__file__))
    d = folder(root, "windows")
    jobs = json.load(open(os.path.join(here, "windows.json")))
    for j in jobs:
        p = os.path.join(d, j["file"])
        if os.path.exists(p):
            continue
        a = dt.datetime.fromisoformat(j["start"]).replace(tzinfo=dt.timezone.utc)
        b = dt.datetime.fromisoformat(j["end"]).replace(tzinfo=dt.timezone.utc)
        if j["source"] == "coinbase":
            save(p, json.dumps(coinbase_candles(j["product"], 3600, a, b)).encode())
        elif j["source"] == "kraken":
            out, since, errors = [], int(ts(a) * 1e9), 0
            for _ in range(3000):
                r = json.loads(get(f"https://api.kraken.com/0/public/Trades?pair={j['product']}&since={since}"))
                time.sleep(PAUSE)
                if r.get("error"):
                    errors += 1
                    if errors >= 5 or any("Invalid" in e or "Unknown" in e for e in r["error"]):
                        break               # e.g. a delisted pair: give up, keep what came
                    time.sleep(10)
                    continue
                tr = [v for k, v in r["result"].items() if k != "last"][0]
                out += [x for x in tr if float(x[2]) < ts(b)]
                if not tr or float(tr[-1][2]) >= ts(b):
                    break
                since = int(r["result"]["last"])
            save(p, json.dumps(out).encode())
        elif j["source"] == "curve":
            save(p, get(j["url"]) or b"null")
            time.sleep(PAUSE)


SOURCES = {"llama": llama, "supply": supply, "binance": binance, "kraken": kraken, "bitstamp": bitstamp,
           "coinbase": coinbase, "yahoo": yahoo, "yields": yields, "windows": windows}

if __name__ == "__main__":
    root = sys.argv[1]
    for s in sys.argv[2:]:
        print(f"{dt.datetime.utcnow():%H:%M:%S} {s} ...", flush=True)
        SOURCES[s](root)
        print(f"{dt.datetime.utcnow():%H:%M:%S} {s} done", flush=True)
