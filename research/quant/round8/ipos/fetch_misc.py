"""Small downloads: T-bill yields (FRED), BTC and SOL daily closes (Coinbase), and a Yahoo cross-check.

Usage: python -I fetch_misc.py fred|coinbase|yahoo [SYM ...]
  fred      -> <scratch>/fred/DTB3.csv
  coinbase  -> <scratch>/coinbase/<PAIR>.json (daily candles, 300 a request, one request a second)
  yahoo SYM -> <scratch>/yahoo/<SYM>.json (chart API, daily, with dividends; a few symbols, 3 s apart)
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import get, raw  # noqa: E402


def fred():
    code, body = get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3", accept="text/csv")
    print("DTB3", code, len(body))
    if code == 200:
        open(raw("fred", "DTB3.csv"), "wb").write(body)


def coinbase():
    for pair, start in (("BTC-USD", "2017-12-01"), ("SOL-USD", "2021-06-01")):
        out, t = [], datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
        end = datetime(2026, 11, 30, tzinfo=timezone.utc)
        while t < end:
            t2 = min(t + timedelta(days=299), end)
            url = (f"https://api.exchange.coinbase.com/products/{pair}/candles?granularity=86400"
                   f"&start={t.strftime('%Y-%m-%dT%H:%M:%SZ')}&end={t2.strftime('%Y-%m-%dT%H:%M:%SZ')}")
            code, body = get(url)
            if code == 200:
                out.extend(json.loads(body))
            print(pair, t.date(), code, flush=True)
            t = t2 + timedelta(days=1)
            time.sleep(1.0)
        json.dump(out, open(raw("coinbase", f"{pair}.json"), "w"))


def yahoo(syms):
    for s in syms:
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1262304000&period2=1796083200"
               "&interval=1d&events=div%2Csplit")
        code, body = get(url, tries=2)
        print(s, code, len(body), flush=True)
        if code == 200:
            open(raw("yahoo", f"{s}.json"), "wb").write(body)
        time.sleep(3.0)


def tbills():
    """Treasury's monthly average rate on outstanding T-bills (FRED refused the connection)."""
    url = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/avg_interest_rates"
           "?filter=security_desc:eq:Treasury%20Bills,record_date:gte:2009-01-01"
           "&fields=record_date,avg_interest_rate_amt&page%5Bsize%5D=1000&sort=record_date")
    code, body = get(url)
    print("tbills", code, len(body))
    if code == 200:
        open(raw("fred", "tbill_avg.json"), "wb").write(body)


def splits(listfile):
    """Yahoo split events (monthly bars keep the reply small) for the IPOs whose day-1 close looks split-shifted.

    One request every 8 s; after a refusal (429) the run waits 10 minutes; after 6 refusals it stops (the rest stay
    unresolved). Yahoo is shared with other agents, so the pace is slow on purpose.
    """
    out = raw("yahoo_splits", "splits.jsonl")
    done = set()
    if os.path.exists(out):
        done = {json.loads(x)["symbol"] for x in open(out)}
    todo = [x.split() for x in open(listfile) if x.strip()]
    n429 = 0
    with open(out, "a") as f:
        for sym, d1 in todo:
            if sym in done:
                continue
            t0 = int(datetime.strptime(d1, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()) - 10 * 86400
            url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={t0}&period2=1796083200"
                   "&interval=1mo&events=split")
            code, body = get(url, tries=1)
            rec = {"symbol": sym, "code": code, "splits": []}
            if code == 200:
                try:
                    res = (json.loads(body).get("chart") or {}).get("result") or [{}]
                    ev = ((res[0] or {}).get("events") or {}).get("splits") or {}
                    rec["splits"] = sorted([int(v["date"]), float(v["numerator"]), float(v["denominator"])]
                                           for v in ev.values())
                except (ValueError, KeyError, TypeError):
                    rec["code"] = "badjson"
            elif code is None:
                n429 += 1
                if n429 >= 6:
                    print("stopping: Yahoo refused 6 times", flush=True)
                    return
                time.sleep(600)
                continue
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(sym, code, rec["splits"], flush=True)
            time.sleep(8.0)


def ritter(longrun=False):
    """Ritter's public files: the deal list, monthly counts, direct listings; the long-run file only after scoring.
    PDFs are turned into text with `pdftotext -layout` (dl.txt, longrun.txt) in the same folder."""
    base = "https://site.warrington.ufl.edu/ritter/files/"
    names = ["IPO-age.xlsx", "IPOALL.xlsx", "Direct-Listings.pdf"] + (["IPOs-long-run-returns-on-IPOs.pdf"]
                                                                      if longrun else [])
    for n in names:
        code, body = get(base + n, accept="*/*")
        print(n, code, len(body))
        if code == 200:
            open(raw("ritter", n), "wb").write(body)
        time.sleep(1.0)


def screener_nasdaq():
    """Today's Nasdaq-listed stocks only (amendment 9: the only symbols with Nasdaq dividend histories)."""
    code, body = get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true&exchange=nasdaq")
    print("screener_nasdaq", code, len(body))
    if code == 200:
        open(raw("screener_nasdaq", "screener.json"), "wb").write(body)


if __name__ == "__main__":
    {"fred": lambda: fred(), "coinbase": lambda: coinbase(), "yahoo": lambda: yahoo(sys.argv[2:]),
     "tbills": lambda: tbills(), "splits": lambda: splits(sys.argv[2]), "ritter": lambda: ritter(),
     "ritter_longrun": lambda: ritter(True), "screener_nasdaq": lambda: screener_nasdaq()}[sys.argv[1]]()
