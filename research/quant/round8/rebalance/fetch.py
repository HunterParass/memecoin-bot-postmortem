"""Download the raw inputs (public, keyless, at least 2 s between requests) into the scratch folder, one new empty
folder per source. Usage: python -I fetch.py <scratch-root> [source ...]; sources: nasdaq french gsw treasury cm
stockanalysis yahoo (default: all). Nothing here reads a price; it only saves files. Nasdaq lists no SPY dividends
and stockanalysis.com's public API gives only the last 5 years, so SPY's dividends come from one Yahoo request
(amendment 1); stockanalysis checks them where both exist."""
import os
import subprocess
import sys
import time

UA = "research-script/1.0"
NASDAQ = "https://api.nasdaq.com/api/quote/{t}/"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"
GSW = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
TREAS = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
         "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
CM = ("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=PriceUSD&frequency=1d"
      "&start_time=2016-11-01&end_time=2026-11-30&page_size=10000")
FUNDS = ("SPY", "IEF", "TLT")
SA = "https://stockanalysis.com/api/symbol/e/spy/dividend"
YAHOO = ("https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=1477958400&period2=1796083200"
         "&interval=1mo&events=div")


def curl(url, path, accept="application/json, text/csv, */*", tries=5):
    # curl, not urllib: Nasdaq refuses Python's client (403) with the same User-Agent.
    for i in range(tries):
        r = subprocess.run(["curl", "-sS", "-f", "-L", "-m", "300", "-A", UA, "-H", f"Accept: {accept}",
                            "-o", path, url])
        time.sleep(2.5)
        if r.returncode == 0 and os.path.getsize(path) > 0:
            return
        print(f"retry {i + 1} (curl exit {r.returncode}): {url}", file=sys.stderr)
        time.sleep(20 * (i + 1))
    raise SystemExit(f"failed: {url}")


def newdir(root, name):
    d = os.path.join(root, name)
    if os.path.isdir(d) and os.listdir(d):
        raise SystemExit(f"{d} exists and is not empty; remove it first")
    os.makedirs(d, exist_ok=True)
    return d


def fetch_nasdaq(root):
    d = newdir(root, "nasdaq")
    for t in FUNDS:
        base = NASDAQ.format(t=t)
        curl(base + "historical?assetclass=etf&fromdate=2000-01-01&limit=9999&todate=2026-12-01",
             os.path.join(d, f"{t}_hist.json"))
        curl(base + "dividends?assetclass=etf", os.path.join(d, f"{t}_div.json"))
    print(f"{d}: {sorted(os.listdir(d))}")


def fetch_french(root):
    d = newdir(root, "french")
    curl(FRENCH, os.path.join(d, "ff_daily.zip"), accept="*/*")
    print(f"{d}: {sorted(os.listdir(d))}")


def fetch_gsw(root):
    d = newdir(root, "gsw")
    curl(GSW, os.path.join(d, "feds200628.csv"), accept="text/csv, */*")
    print(f"{d}: {sorted(os.listdir(d))}")


def fetch_treasury(root):
    d = newdir(root, "treasury")
    for y in range(2016, 2027):
        curl(TREAS.format(y=y), os.path.join(d, f"bills_{y}.csv"), accept="text/csv, */*")
    print(f"{d}: {sorted(os.listdir(d))}")


def fetch_stockanalysis(root):
    d = newdir(root, "stockanalysis")
    curl(SA, os.path.join(d, "SPY_div.json"))
    print(f"{d}: {sorted(os.listdir(d))}")


def fetch_yahoo(root):
    # One request; Yahoo is shared with other agents and rate-limited: after a 429, wait 5 minutes.
    d = newdir(root, "yahoo")
    path = os.path.join(d, "SPY_div.json")
    for i in range(3):
        r = subprocess.run(["curl", "-sS", "-m", "60", "-A", UA, "-o", path, "-w", "%{http_code}", YAHOO],
                           capture_output=True, text=True)
        if r.stdout.strip() == "200":
            break
        print(f"yahoo answered {r.stdout.strip()}; waiting 5 minutes", file=sys.stderr)
        time.sleep(300)
    else:
        raise SystemExit("yahoo failed")
    print(f"{d}: {sorted(os.listdir(d))}")


def fetch_cm(root):
    d = newdir(root, "coinmetrics")
    curl(CM, os.path.join(d, "btc.json"))
    print(f"{d}: {sorted(os.listdir(d))}")


if __name__ == "__main__":
    root = sys.argv[1]
    for s in sys.argv[2:] or ["nasdaq", "french", "gsw", "treasury", "cm", "stockanalysis", "yahoo"]:
        {"nasdaq": fetch_nasdaq, "french": fetch_french, "gsw": fetch_gsw, "treasury": fetch_treasury,
         "cm": fetch_cm, "stockanalysis": fetch_stockanalysis, "yahoo": fetch_yahoo}[s](root)
    print("done")
