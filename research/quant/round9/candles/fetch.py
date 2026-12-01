"""Download every public, keyless input into the raw folder ($R9CANDLES_RAW), one sub-folder per source. Resumable:
files already saved are skipped. Nothing is computed or printed from prices here.

Usage: R9CANDLES_RAW=<folder> python -I fetch.py <step> [...]
  cmc         CoinMarketCap year-end historical listings (9 requests)                -> cmc/
  universe    archive listings per candidate pair (file names only) + universe.json  -> listing/, ./universe.json
  binance     4-hour monthly archive files for the universe (+ Nov 2026 daily files)  -> binance4h/
  sample1d    Binance's own 1d candles for BTC and ETH, three months (a check)        -> binance1d/
  nasdaq      SPY and QQQ daily OHLC from Nasdaq's chart API                         -> nasdaq/
  yahoo       SPY and QQQ daily with dividends (cross-check and dividends)          -> yahoo/
  treasury    13-week bill rates 2002-2026 and the 3-month yield 1993-2001          -> treasury/
"""
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
CMC = ("https://api.coinmarketcap.com/data-api/v3/cryptocurrency/listings/historical?date={d}&limit=60&start=1"
       "&convertId=2781")
NASDAQ = "https://api.nasdaq.com/api/quote/{t}/chart?assetclass=etf&fromdate=1990-01-01&todate=2026-11-30"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=0&period2=1796083200&interval=1d&events=div"
TREAS = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
         "?type={kind}&field_tdr_date_value={y}&page&_format=csv")


def step_cmc():
    for y, d in C.SNAPSHOTS.items():
        out = C.raw("cmc", f"{d}.json")
        if os.path.exists(out):
            continue
        code, _ = C.curl(CMC.format(d=d), out, gap=2.0, accept="application/json")
        print("cmc", d, code, flush=True)


def s3_months(base):
    """Months with a 4h monthly archive file for <base>USDT (cached in listing/)."""
    out = C.raw("listing", f"{base}USDT.json")
    if os.path.exists(out):
        return json.load(open(out))
    keys, marker = [], ""
    while True:
        code, body = C.curl(f"{S3}?delimiter=/&prefix=data/spot/monthly/klines/{base}USDT/4h/&marker={marker}",
                            gap=0.5, accept="application/xml")
        if code != 200:
            raise RuntimeError(f"listing {base}: {code}")
        root = ET.fromstring(body)
        page = [c.find(f"{NS}Key").text for c in root.findall(f"{NS}Contents")]
        keys += page
        if root.find(f"{NS}IsTruncated").text != "true" or not page:
            break
        marker = page[-1]
    months = sorted(m.group(1) for k in keys if (m := re.search(r"-(\d{4}-\d{2})\.zip$", k)))
    json.dump(months, open(out, "w"))
    return months


def step_universe():
    """PLAN.md 1.1: per year, the first 20 eligible coins by CoinMarketCap rank, plus BTC, ETH and SOL."""
    uni = {"rule": "PLAN.md 1.1", "years": {}, "skipped": {}}
    for y, d in C.SNAPSHOTS.items():
        rows = json.load(open(C.raw("cmc", f"{d}.json")))["data"]
        rows = sorted(rows, key=lambda r: r["cmcRank"])
        chosen, skipped = [], []

        def take(sym, slug, rank):
            bases = C.CMC_TO_BINANCE.get(sym, [sym])
            why = C.exclusion(sym) or next((C.exclusion(b) for b in bases if C.exclusion(b)), None)
            if slug in C.CMC_NO_BINANCE_SLUGS:
                why = "symbol clash (not the Binance coin)"
            if why:
                skipped.append([rank, "x" if why == "name filter" else sym, why])
                return False
            live = []
            for b in bases:
                ms = s3_months(b)
                if ms and ms[0] <= f"{y}-06" and ms[-1] >= f"{y}-01":
                    live.append(b)
                elif ms and ms[0] <= f"{y}-12" and ms[-1] >= f"{y}-01":
                    live.append(b)  # a later rename of a coin that already qualifies through an earlier base
            first_ok = any(s3_months(b) and s3_months(b)[0] <= f"{y}-06" and s3_months(b)[-1] >= f"{y}-01"
                           for b in bases)
            if not first_ok:
                skipped.append([rank, sym, "no Binance USDT pair in the first half of the year"])
                return False
            chosen.append({"rank": rank, "cmc": sym, "slug": slug, "bases": live})
            return True

        for r in rows:
            if len(chosen) >= C.TOP_N:
                break
            if any(c["cmc"] == r["symbol"] for c in chosen):
                continue
            take(r["symbol"], r["slug"], r["cmcRank"])
        for f in C.FORCED:
            if not any(c["cmc"] == f for c in chosen):
                ms = s3_months(f)
                if ms and ms[0] <= f"{y}-12" and ms[-1] >= f"{y}-01":
                    chosen.append({"rank": None, "cmc": f, "slug": None, "bases": [f], "forced": True})
        uni["years"][str(y)] = chosen
        uni["skipped"][str(y)] = skipped
        print(y, len(chosen), " ".join(c["cmc"] for c in chosen), flush=True)
    json.dump(uni, open(os.path.join(C.HERE, "universe.json"), "w"), indent=1)


def needed_files():
    uni = json.load(open(os.path.join(C.HERE, "universe.json")))
    want = {}
    for y, coins in uni["years"].items():
        y = int(y)
        months = [f"{y - 1}-12"] + [f"{y}-{m:02d}" for m in range(1, 13)]
        for c in coins:
            for b in c["bases"]:
                have = set(s3_months(b))
                want.setdefault(b, set()).update(m for m in months if m in have)
    return want


def step_binance():
    want = needed_files()
    n = sum(len(v) for v in want.values())
    print("monthly files:", n, "pairs:", len(want), flush=True)
    i = 0
    for b in sorted(want):
        for m in sorted(want[b]):
            i += 1
            out = C.raw("binance4h", f"{b}USDT-4h-{m}.zip")
            if os.path.exists(out):
                continue
            code, _ = C.curl(f"{VISION}/data/spot/monthly/klines/{b}USDT/4h/{b}USDT-4h-{m}.zip", out, gap=0.35)
            if code != 200:
                print("missing", b, m, code, flush=True)
            if i % 200 == 0:
                print(i, n, time.strftime("%H:%M:%S"), flush=True)
        if "2026-10" in want[b]:  # live pair: November 2026 from the daily files
            for day in range(1, 31):
                f = f"{b}USDT-4h-2026-11-{day:02d}.zip"
                out = C.raw("binance4h", f)
                if os.path.exists(out):
                    continue
                code, _ = C.curl(f"{VISION}/data/spot/daily/klines/{b}USDT/4h/{f}", out, gap=0.35)
                if code != 200:
                    print("missing", f, code, flush=True)


def step_sample1d():
    for b in ("BTC", "ETH"):
        for m in ("2018-02", "2022-05", "2026-10"):
            out = C.raw("binance1d", f"{b}USDT-1d-{m}.zip")
            if not os.path.exists(out):
                C.curl(f"{VISION}/data/spot/monthly/klines/{b}USDT/1d/{b}USDT-1d-{m}.zip", out, gap=0.5)


def step_nasdaq():
    for t in ("SPY", "QQQ"):
        out = C.raw("nasdaq", f"{t}.json")
        if not os.path.exists(out):
            code, _ = C.curl(NASDAQ.format(t=t), out, gap=2.5, accept="application/json")
            print("nasdaq", t, code, flush=True)


def step_yahoo():
    for t in ("SPY", "QQQ"):
        out = C.raw("yahoo", f"{t}.json")
        if os.path.exists(out):
            continue
        code, body = C.curl(YAHOO.format(t=t), None, gap=5.0, tries=4, accept="application/json", wait429=300)
        if code == 200 and body[:20].find(b"chart") >= 0:
            open(out, "wb").write(body)
        print("yahoo", t, code, flush=True)


def step_treasury():
    for y in range(1993, 2027):
        kind = "daily_treasury_bill_rates" if y >= 2002 else "daily_treasury_yield_curve"
        out = C.raw("treasury", f"{kind}_{y}.csv")
        if not os.path.exists(out):
            code, _ = C.curl(TREAS.format(y=y, kind=kind), out, gap=1.5, accept="text/csv")
            if code != 200:
                print("treasury", y, code, flush=True)


STEPS = {"cmc": step_cmc, "universe": step_universe, "binance": step_binance, "sample1d": step_sample1d,
         "nasdaq": step_nasdaq, "yahoo": step_yahoo, "treasury": step_treasury}

if __name__ == "__main__":
    if len(sys.argv) < 2 or any(a not in STEPS for a in sys.argv[1:]):
        sys.exit(__doc__)
    for a in sys.argv[1:]:
        STEPS[a]()
