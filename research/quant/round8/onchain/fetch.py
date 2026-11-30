"""Download the raw data (public, keyless, about one request a second) into the scratch folder, one new folder per
source. Usage: python -I fetch.py <scratch-root> [source ...]; sources: cm binance yahoo treasury usdt (default: all).
Nothing here reads a value; it only saves files."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "research-script"}
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
BTC_METRICS = ["PriceUSD", "CapMrktCurUSD", "CapMVRVCur", "SplyCur", "IssTotUSD", "AssetEODCompletionTime"]


def get(url, path=None, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                body = r.read()
            time.sleep(1.0)
            if path:
                with open(path, "wb") as f:
                    f.write(body)
            return body
        except urllib.error.HTTPError as e:
            if e.code == 404:
                time.sleep(1.0)
                return None
            print(f"retry {i + 1} ({e.code}): {url}", file=sys.stderr)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"retry {i + 1} ({e}): {url}", file=sys.stderr)
        time.sleep(15 * (i + 1))
    raise SystemExit(f"failed: {url}")


def newdir(root, name):
    d = os.path.join(root, name)
    if os.path.isdir(d) and os.listdir(d):
        raise SystemExit(f"{d} exists and is not empty; remove it first")
    os.makedirs(d, exist_ok=True)
    return d


def cm_pages(asset, metrics, start, out):
    url = (f"{CM}?assets={asset}&metrics={','.join(metrics)}&frequency=1d&start_time={start}"
           f"&end_time=2026-11-29&page_size=10000")
    rows, n = [], 0
    while url:
        d = json.loads(get(url))
        if "error" in d:
            raise SystemExit(f"coin metrics: {d['error']}")
        rows += d["data"]
        url = d.get("next_page_url")
        n += 1
    with open(out, "w") as f:
        json.dump(rows, f)
    print(f"{out}: {len(rows)} rows, {n} pages")


def fetch_cm(root):
    d = newdir(root, "coinmetrics")
    cm_pages("btc", BTC_METRICS, "2009-01-03", os.path.join(d, "btc.json"))
    cm_pages("sol", ["PriceUSD"], "2020-01-01", os.path.join(d, "sol.json"))


def fetch_usdt(root):
    """USDT's own dollar price (added for data rule (a): explains Binance's USDT prices against Coin Metrics')."""
    d = newdir(root, "coinmetrics_usdt")
    cm_pages("usdt", ["PriceUSD"], "2017-01-01", os.path.join(d, "usdt.json"))


def fetch_binance(root):
    d = newdir(root, "binance")
    base = "https://data.binance.vision/data/spot"
    for y in range(2017, 2027):
        for m in range(1, 13):
            if (y, m) < (2017, 8) or (y, m) > (2026, 10):
                continue
            name = f"BTCUSDT-1d-{y}-{m:02d}.zip"
            get(f"{base}/monthly/klines/BTCUSDT/1d/{name}", os.path.join(d, name))
    for day in range(1, 30):
        name = f"BTCUSDT-1d-2026-11-{day:02d}.zip"
        if get(f"{base}/daily/klines/BTCUSDT/1d/{name}", os.path.join(d, name)) is None:
            print(f"missing {name}", file=sys.stderr)
    print(f"{d}: {len(os.listdir(d))} files")


def fetch_yahoo(root):
    d = newdir(root, "yahoo")
    p1, p2 = 1262304000, 1796083200  # 2010-01-01 to 2026-12-01
    for i in range(6):
        host = f"query{1 + i % 2}.finance.yahoo.com"
        try:
            get(f"https://{host}/v8/finance/chart/%5EIRX?period1={p1}&period2={p2}&interval=1d",
                os.path.join(d, "IRX.json"), tries=1)
            print(f"{d}/IRX.json")
            return
        except SystemExit:
            time.sleep(60)
    raise SystemExit("yahoo failed")


def fetch_treasury(root):
    d = newdir(root, "treasury")
    base = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv"
    for y in range(2010, 2027):
        get(f"{base}/{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv",
            os.path.join(d, f"bills_{y}.csv"))
    print(f"{d}: {len(os.listdir(d))} files")


if __name__ == "__main__":
    root = sys.argv[1]
    todo = sys.argv[2:] or ["cm", "binance", "yahoo", "treasury", "usdt"]
    for s in todo:
        {"cm": fetch_cm, "binance": fetch_binance, "yahoo": fetch_yahoo, "treasury": fetch_treasury,
         "usdt": fetch_usdt}[s](root)
