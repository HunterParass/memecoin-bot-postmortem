"""Download prices, dividends and splits for the BDC universe, plus benchmarks and T-bill rates, gently.

Usage: python -I fetch_prices.py <scratch-root> nasdaq|yahoo|tbill
  nasdaq: <root>/nasdaq_price/<ticker>.json  Nasdaq's public API, daily close and volume (its last 10 years; split-
                                             adjusted), every ticker in universe.csv (columns ticker, old_tickers)
  yahoo:  <root>/yahoo/<ticker>.json         Yahoo chart API (one request per symbol, ~2 s apart): daily close,
                                             volume, dividends and splits for the same tickers, plus SPY, BTC-USD and
                                             SOL-USD (benchmarks and context)
  tbill:  <root>/treasury/<year>.csv         US Treasury daily bill rates, 2018 - 2026
Files already saved are skipped (resume). Raw downloads only; nothing is computed.
"""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
END = "2026-11-30"
YAHOO_END = 1796083200  # 2026-11-30 00:00 UTC
EXTRA = ["SPY", "BTC-USD", "SOL-USD"]
TB = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
      "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")


def tickers():
    out = []
    for r in csv.DictReader(open(os.path.join(HERE, "universe.csv"))):
        for t in [r["ticker"]] + [x for x in r.get("old_tickers", "").split() if x]:
            if t and t not in out:
                out.append(t)
    return out


def nasdaq(root):
    d = os.path.join(root, "nasdaq_price")
    os.makedirs(d, exist_ok=True)
    for i, t in enumerate(tickers()):
        out = os.path.join(d, t + ".json")
        if os.path.exists(out):
            continue
        try:
            body = net.curl(f"https://api.nasdaq.com/api/quote/{t}/historical?assetclass=stocks"
                            f"&fromdate=2000-01-01&todate={END}&limit=9999", pause=1.2, timeout=170)
            json.loads(body)
        except Exception as e:
            print("failed:", t, e, file=sys.stderr, flush=True)
            continue
        with open(out, "wb") as f:
            f.write(body)
        if i % 10 == 0:
            print("nasdaq", i, flush=True)


def yahoo(root):
    d = os.path.join(root, "yahoo")
    os.makedirs(d, exist_ok=True)
    fails = 0
    for i, t in enumerate(tickers() + EXTRA):
        out = os.path.join(d, t + ".json")
        if os.path.exists(out):
            continue
        for k in range(3):
            url = (f"https://query{1 + k % 2}.finance.yahoo.com/v8/finance/chart/{t}?period1=0&period2={YAHOO_END}"
                   "&interval=1d&events=div,split")
            try:
                body = net.get(url, tries=1, pause=2.0, ok404=True)
            except RuntimeError:
                time.sleep(30 * (k + 1))
                continue
            if body is None:  # Yahoo's answer for an unknown or delisted symbol
                body = json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}).encode()
            with open(out, "wb") as f:
                f.write(body)
            fails = 0
            break
        else:
            print("gave up:", t, file=sys.stderr, flush=True)
            fails += 1
            if fails >= 4:  # rate-limited: stop rather than hammer a shared service
                sys.exit("stopping: 4 symbols in a row failed")
        if i % 10 == 0:
            print("yahoo", i, time.strftime("%H:%M:%S"), flush=True)


def tbill(root):
    d = os.path.join(root, "treasury")
    os.makedirs(d, exist_ok=True)
    for y in range(2018, 2027):
        p = os.path.join(d, f"{y}.csv")
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(net.get(TB.format(y=y), pause=1.2))
        print(y, os.path.getsize(p), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("nasdaq", "yahoo", "tbill"):
        sys.exit(__doc__)
    {"nasdaq": nasdaq, "yahoo": yahoo, "tbill": tbill}[sys.argv[2]](sys.argv[1])
