"""Downloads (public, keyless, User-Agent "research-script"). Each source in its own folder under the scratch root.

  python -I fetch.py spot [N]      daily spot klines of every kept pair (public klines API, 1,000 candles a request)
  python -I fetch.py crosscheck    one month of data.binance.vision monthly zips for 20 random kept pairs
  python -I fetch.py perps         USD-M daily klines + funding (monthly zips) for the scored period's perp list
  python -I fetch.py tbills        US Treasury daily bill rates (one CSV a year, 2019-2026)
  python -I fetch.py spy           SPY daily closes and dividends (one Yahoo chart request)

Resumable: files already on disk are skipped. Pairs the plan excludes are never requested.
"""
import json
import random
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import API, VISION, VISION_GAP, get, newdir, scratch  # noqa: E402

START_MS = int(datetime(2018, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
END_MS = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() * 1000)  # candles opening before this
SYM_RE = re.compile(r"[A-Z0-9一-鿿]{1,30}USDT")


def kept_pairs():
    rows = json.loads((scratch() / "listing" / "pairs.json").read_text())
    return [r for r in rows if not r["excluded"]]


def cmd_spot(limit=None):
    out = newdir("api_klines_1d")
    zips = newdir("vision_monthly_1d")
    rows = kept_pairs()
    if limit:
        rows = rows[:int(limit)]
    for i, r in enumerate(rows):
        s = r["symbol"]
        if not SYM_RE.fullmatch(s):
            print("skip odd symbol", i)
            continue
        if r["in_api"]:
            p = out / f"{s}.json"
            if p.exists():
                continue
            allrows, start = [], START_MS
            while True:
                b = get(f"{API}/klines?symbol={s}&interval=1d&startTime={start}&limit=1000", ok404=True)
                if b is None:
                    break
                k = [x for x in json.loads(b) if x[0] < END_MS]
                allrows += k
                if len(k) < 1000:
                    break
                start = k[-1][0] + 86_400_000
            p.write_text(json.dumps(allrows))
        else:  # only on data.binance.vision: its monthly zips
            for m in r["months"]:
                f = zips / f"{s}-1d-{m}.zip"
                if not f.exists():
                    b = get(f"{VISION}/data/spot/monthly/klines/{s}/1d/{s}-1d-{m}.zip", ok404=True)
                    f.write_bytes(b or b"")
        if i % 25 == 0:
            print(i, len(rows), flush=True)


def cmd_crosscheck():
    d = newdir("vision_crosscheck")
    rows = [r for r in kept_pairs() if r["in_api"] and r["months"]]
    rng = random.Random(20261201)
    pick = rng.sample(rows, 20)
    plan = []
    for r in pick:
        m = rng.choice(r["months"])
        plan.append([r["symbol"], m])
        f = d / f"{r['symbol']}-1d-{m}.zip"
        if not f.exists():
            b = get(f"{VISION}/data/spot/monthly/klines/{r['symbol']}/1d/{r['symbol']}-1d-{m}.zip", ok404=True)
            f.write_bytes(b or b"")
    (d / "plan.json").write_text(json.dumps(plan))


def cmd_perps():
    """Monthly USD-M 1d klines and funding for the (perp symbol, month) list written by prepare.py perplist."""
    kd = newdir("um_klines_1d")
    fd = newdir("um_funding")
    plan = json.loads((scratch() / "listing" / "perp_plan.json").read_text())
    for i, (s, m, *_) in enumerate(plan):
        if not SYM_RE.fullmatch(s) or not re.fullmatch(r"\d{4}-\d{2}", m):
            continue
        for folder, key in ((kd, f"data/futures/um/monthly/klines/{s}/1d/{s}-1d-{m}.zip"),
                            (fd, f"data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip")):
            f = folder / key.rsplit("/", 1)[-1]
            if not f.exists():
                b = get(f"{VISION}/{key}", ok404=True, gap=VISION_GAP)
                f.write_bytes(b or b"")
        if i % 100 == 0:
            print(i, len(plan), flush=True)


def cmd_tbills():
    d = newdir("treasury")
    url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
           "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
    for y in range(2019, 2027):
        f = d / f"bills-{y}.csv"
        if not f.exists():
            f.write_bytes(get(url.format(y=y)))


def cmd_spy():
    d = newdir("yahoo_spy")
    f = d / "spy.json"
    if not f.exists():
        p1 = int(datetime(2018, 12, 1, tzinfo=timezone.utc).timestamp())
        f.write_bytes(get(f"https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1={p1}&period2={END_MS // 1000}"
                          "&interval=1d&events=div,split"))


def cmd_spy2():
    """Yahoo refused (Dec 1, 2026): SPY closes from Nasdaq's public quote API, dividends from stockanalysis.com.
    Nasdaq answers curl but refuses Python's urllib (403), so curl is used, with the same User-Agent."""
    import subprocess
    import time
    d = newdir("nasdaq_spy")
    for name, url, extra in (
            ("history.json", "https://api.nasdaq.com/api/quote/SPY/historical?assetclass=etf&fromdate=2024-07-01"
                             "&limit=9999&todate=2026-11-30", ["-H", "Accept: application/json"]),
            ("dividends.json", "https://stockanalysis.com/api/symbol/e/spy/dividend", [])):
        f = d / name
        if not f.exists():
            subprocess.run(["curl", "-s", "-m", "60", "-A", "research-script", *extra, "-o", str(f), url], check=True)
            time.sleep(1)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "spot":
        cmd_spot(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        {"crosscheck": cmd_crosscheck, "perps": cmd_perps, "tbills": cmd_tbills, "spy": cmd_spy,
         "spy2": cmd_spy2}[c]()
    print("done", c)
