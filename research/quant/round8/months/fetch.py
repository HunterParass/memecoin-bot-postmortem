"""Download the raw data (public, keyless, about one request a second) into the scratch folder, one new folder per
source. Usage: python -I fetch.py <scratch-root> [source ...]; sources: binance cm french yahoo nasdaq
stockanalysis treasury (default: all). Nothing here reads a price; it only saves files."""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "research-script/1.0", "Accept": "application/json, text/csv, */*"}
BIN = "https://data.binance.vision/data/spot"
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
TREAS = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
         "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
END = "2026-11-30"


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


def fetch_binance(root):
    d = newdir(root, "binance")
    for sym, start in (("BTCUSDT", (2017, 8)), ("ETHUSDT", (2017, 8)), ("SOLUSDT", (2020, 8))):
        for y in range(start[0], 2027):
            for m in range(1, 13):
                if (y, m) < start or (y, m) > (2026, 10):
                    continue
                name = f"{sym}-1d-{y}-{m:02d}.zip"
                if get(f"{BIN}/monthly/klines/{sym}/1d/{name}", os.path.join(d, name)) is None:
                    print(f"missing {name}", file=sys.stderr)
        for day in range(1, 31):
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
    cm_pages("btc", "2010-01-01", os.path.join(d, "btc.json"))
    cm_pages("eth", "2015-01-01", os.path.join(d, "eth.json"))
    cm_pages("sol", "2020-01-01", os.path.join(d, "sol.json"))


def fetch_french(root):
    d = newdir(root, "french")
    for name in ("F-F_Research_Data_Factors_CSV.zip", "F-F_Research_Data_Factors_daily_CSV.zip"):
        get(FRENCH + name, os.path.join(d, name), check=lambda b: b[:2] == b"PK")
    print(f"{d}: {len(os.listdir(d))} files")


def fetch_yahoo(root):
    d = newdir(root, "yahoo")
    now = int(time.time())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2={now}"
           f"&interval=1d&events=div,split")
    get(url, os.path.join(d, "SPY.json"), tries=4, check=lambda b: b.find(b'"chart"') >= 0)
    print(f"{d}: {len(os.listdir(d))} files")


def curl(url, path):
    # Nasdaq's API answers curl but refuses Python's urllib (403), with the same User-Agent.
    for i in range(5):
        r = subprocess.run(["curl", "-sS", "-f", "-m", "120", "-A", UA["User-Agent"], "-H", "Accept: application/json",
                            "-o", path, url])
        time.sleep(2.0)
        if r.returncode == 0:
            return
        print(f"retry {i + 1}: {url}", file=sys.stderr)
        time.sleep(15 * (i + 1))
    raise SystemExit(f"failed: {url}")


def fetch_nasdaq(root):
    d = newdir(root, "nasdaq")
    base = "https://api.nasdaq.com/api/quote/SPY/"
    curl(base + "historical?assetclass=etf&fromdate=1993-01-01&limit=10000&todate=2026-12-01",
         os.path.join(d, "spy_hist.json"))
    curl(base + "dividends?assetclass=etf", os.path.join(d, "spy_div.json"))
    print(f"{d}: {len(os.listdir(d))} files")


def fetch_stockanalysis(root):
    # Second source for SPY's total return (its adjusted close), about the last 5 years; Nasdaq lists no SPY dividends.
    d = newdir(root, "stockanalysis")
    curl("https://stockanalysis.com/api/symbol/e/spy/history?range=10Y&period=Daily", os.path.join(d, "spy_10y.json"))


def fetch_treasury(root):
    d = newdir(root, "treasury")
    for y in range(2016, 2027):
        get(TREAS.format(y=y), os.path.join(d, f"bills_{y}.csv"), check=lambda b: b[:4] == b"Date")
    print(f"{d}: {len(os.listdir(d))} files")


if __name__ == "__main__":
    root = sys.argv[1]
    srcs = sys.argv[2:] or ["binance", "cm", "french", "yahoo", "nasdaq", "stockanalysis", "treasury"]
    for s in srcs:
        {"binance": fetch_binance, "cm": fetch_cm, "french": fetch_french, "yahoo": fetch_yahoo,
         "nasdaq": fetch_nasdaq, "stockanalysis": fetch_stockanalysis,
         "treasury": fetch_treasury}[s](root)
    print("done")
