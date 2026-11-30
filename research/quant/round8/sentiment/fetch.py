"""Download the raw data (public, keyless, about one request a second) into the scratch folder, one new folder per
source. Usage: python -I fetch.py <scratch-root> [source ...]; sources: fng cm binance yahoo treasury (default: all).
Nothing here reads a value; it only saves files (and the download time, for the Fear & Greed update-time check)."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "research-script"}
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
BTC_METRICS = ["PriceUSD", "HashRate", "SplyCur", "IssTotNtv", "AssetEODCompletionTime"]
END = "2026-11-29"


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


def fetch_fng(root):
    d = newdir(root, "fng")
    t0 = time.time()
    get("https://api.alternative.me/fng/?limit=0&format=json", os.path.join(d, "fng.json"))
    with open(os.path.join(d, "download_time.json"), "w") as f:
        json.dump({"unix": t0}, f)
    print(f"{d}/fng.json")


def cm_pages(asset, metrics, start, out):
    url = (f"{CM}?assets={asset}&metrics={','.join(metrics)}&frequency=1d&start_time={start}"
           f"&end_time={END}&page_size=10000")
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


def fetch_binance(root):
    d = newdir(root, "binance")
    base = "https://data.binance.vision/data/spot"
    for sym, first in [("SOLUSDT", (2020, 8)), ("BTCUSDT", (2020, 11))]:
        for y in range(2020, 2027):
            for m in range(1, 13):
                if (y, m) < first or (y, m) > (2026, 10):
                    continue
                name = f"{sym}-1d-{y}-{m:02d}.zip"
                if get(f"{base}/monthly/klines/{sym}/1d/{name}", os.path.join(d, name)) is None:
                    print(f"missing {name}", file=sys.stderr)
        for day in range(1, 30):
            name = f"{sym}-1d-2026-11-{day:02d}.zip"
            if get(f"{base}/daily/klines/{sym}/1d/{name}", os.path.join(d, name)) is None:
                print(f"missing {name}", file=sys.stderr)
    print(f"{d}: {len(os.listdir(d))} files")


def fetch_yahoo(root):
    d = newdir(root, "yahoo")
    p1, p2 = 1262304000, 1796083200  # 2010-01-01 to 2026-12-01
    for i in range(4):
        try:
            get(f"https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX?period1={p1}&period2={p2}&interval=1d",
                os.path.join(d, "IRX.json"), tries=1)
            print(f"{d}/IRX.json")
            return
        except SystemExit:
            time.sleep(90)
    print("yahoo failed; the Treasury rate will be used (data rule (e))", file=sys.stderr)


def fetch_treasury(root):
    d = newdir(root, "treasury")
    base = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv"
    for y in range(2012, 2027):
        get(f"{base}/{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv",
            os.path.join(d, f"bills_{y}.csv"))
    print(f"{d}: {len(os.listdir(d))} files")


if __name__ == "__main__":
    root = sys.argv[1]
    todo = sys.argv[2:] or ["fng", "cm", "yahoo", "treasury", "binance"]
    for s in todo:
        {"fng": fetch_fng, "cm": fetch_cm, "binance": fetch_binance, "yahoo": fetch_yahoo,
         "treasury": fetch_treasury}[s](root)
