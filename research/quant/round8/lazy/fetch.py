"""Download the raw data (public, keyless, about one request a second) into the scratch folder, one new folder per
source. Usage: python -I fetch.py <scratch-root> [source ...]; sources: yahoo binance cm (default: all).
Nothing here reads a value; it only saves files."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "research-script"}
YAHOO = ["SPY", "AGG", "BND", "TLT", "IEF", "GLD", "IAU", "DBC", "BIL", "VFINX", "VBMFX", "^IRX", "BTC-USD", "SOL-USD"]
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
BIN = "https://data.binance.vision/data/spot"
END = "2026-11-29"


def get(url, path=None, tries=6, check=None):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                body = r.read()
            time.sleep(1.0)
            if check and not check(body):
                raise ValueError("unexpected body")
            if path:
                with open(path, "wb") as f:
                    f.write(body)
            return body
        except urllib.error.HTTPError as e:
            if e.code == 404:
                time.sleep(1.0)
                return None
            print(f"retry {i + 1} ({e.code}): {url}", file=sys.stderr)
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
            print(f"retry {i + 1} ({e}): {url}", file=sys.stderr)
        time.sleep(15 * (i + 1))
    raise SystemExit(f"failed: {url}")


def newdir(root, name):
    d = os.path.join(root, name)
    if os.path.isdir(d) and os.listdir(d):
        raise SystemExit(f"{d} exists and is not empty; remove it first")
    os.makedirs(d, exist_ok=True)
    return d


def fetch_yahoo(root):
    d = newdir(root, "yahoo")
    now = int(time.time())
    for k, t in enumerate(YAHOO):
        host = f"query{1 + k % 2}.finance.yahoo.com"
        url = (f"https://{host}/v8/finance/chart/{urllib.parse.quote(t)}?period1=0&period2={now}"
               f"&interval=1d&events=div,split")
        get(url, os.path.join(d, t.replace("^", "") + ".json"), check=lambda b: b[:20].find(b"chart") >= 0)
        time.sleep(2.0)
    print(f"{d}: {len(os.listdir(d))} files")


def fetch_binance(root):
    d = newdir(root, "binance")
    for sym, start in (("BTCUSDT", (2017, 8)), ("SOLUSDT", (2020, 8))):
        for y in range(start[0], 2027):
            for m in range(1, 13):
                if (y, m) < start or (y, m) > (2026, 10):
                    continue
                name = f"{sym}-1d-{y}-{m:02d}.zip"
                if get(f"{BIN}/monthly/klines/{sym}/1d/{name}", os.path.join(d, name)) is None:
                    print(f"missing {name}", file=sys.stderr)
        for day in range(1, 30):
            name = f"{sym}-1d-2026-11-{day:02d}.zip"
            if get(f"{BIN}/daily/klines/{sym}/1d/{name}", os.path.join(d, name)) is None:
                print(f"missing {name}", file=sys.stderr)
    print(f"{d}: {len(os.listdir(d))} files")


def cm_pages(asset, start, out):
    url = f"{CM}?assets={asset}&metrics=PriceUSD&frequency=1d&start_time={start}&end_time={END}&page_size=10000"
    rows = []
    while url:
        d = json.loads(get(url))
        if "error" in d:
            raise SystemExit(f"coin metrics: {d['error']}")
        rows += d["data"]
        url = d.get("next_page_url")
    with open(out, "w") as f:
        json.dump(rows, f)
    print(f"{out}: {len(rows)} rows")


def fetch_cm(root):
    d = newdir(root, "coinmetrics")
    cm_pages("btc", "2014-01-01", os.path.join(d, "btc.json"))
    cm_pages("sol", "2020-01-01", os.path.join(d, "sol.json"))


if __name__ == "__main__":
    root = sys.argv[1]
    srcs = sys.argv[2:] or ["yahoo", "binance", "cm"]
    for s in srcs:
        {"yahoo": fetch_yahoo, "binance": fetch_binance, "cm": fetch_cm}[s](root)
    print("done")
