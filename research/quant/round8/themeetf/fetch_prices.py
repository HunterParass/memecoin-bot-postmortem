"""Download prices for every US-equity ETF in lists.csv (plus SPY and the famous examples): resumable.

  Nasdaq daily chart (split-adjusted close, volume), from 2007   -> $R8THEME_RAW/nasdaq/<SYM>.npz, meta.jsonl
  stockanalysis monthly history (raw close c, adjusted close a)  -> $R8THEME_RAW/stockanalysis/<SYM>.json
  Yahoo daily chart with dividends (closed tickers Nasdaq lacks) -> $R8THEME_RAW/yahoo/<SYM>.json

Usage: R8THEME_RAW=<scratch> python -I fetch_prices.py [--only nasdaq,stockanalysis,yahoo] [--limit N]
Paces: Nasdaq one request start every 2 s (3 in flight: each reply takes seconds to build), stockanalysis one every
2.5 s, Yahoo one every 5 s and a 5-minute wait after any 429. Prices are only stored, never printed.
"""
import argparse
import csv
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, get, mdy, num, pace, raw  # noqa: E402

NASDAQ = "https://api.nasdaq.com/api/quote/{s}/chart?assetclass=etf&fromdate=2007-01-01&todate=2026-11-30"
SA = "https://stockanalysis.com/api/symbol/e/{s}/history?range=10Y&period=Monthly"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1167609600&period2=1796083200&interval=1d" \
        "&events=div%2Csplit"
FAMOUS = ("ARKK ARKG ARKW ARKQ ARKF ARKX BOTZ ROBO AIQ MJ MSOS YOLO BLOK BITQ METV HERO ESPO BETZ UFO TAN ICLN PBW "
          "QCLN LIT DRIV IPO HACK CIBR SKYY CLOU WCLD FINX IBUY ONLN SOCL JETS BUZZ CHAT BUG URA").split()
_mlock = threading.Lock()


def symbols():
    rows = list(csv.DictReader(open(os.path.join(HERE, "lists.csv"))))
    live = [r["symbol"] for r in rows if r["kind"] in ("specialized", "broad") and r["listed_now"] == "1"]
    closed = [r["symbol"] for r in rows if r["kind"] in ("specialized", "broad") and r["listed_now"] == "0"
              and not r["note"].startswith("renamed")]
    extra = [s for s in ["SPY"] + FAMOUS if s not in live]
    return live + extra, closed


def done_set(path):
    if not os.path.exists(path):
        return set()
    return {json.loads(x)["symbol"] for x in open(path) if x.strip()}


def log(path, rec):
    with _mlock, open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def nasdaq_one(sym):
    pace("nasdaq", 2.0)
    code, body = get(NASDAQ.format(s=sym), timeout=120)
    rec = {"symbol": sym, "code": code, "n": 0}
    if code == 200:
        try:
            d = json.loads(body).get("data") or {}
        except ValueError:
            d, rec["code"] = {}, "badjson"
        dates, cl, vo = [], [], []
        for p in d.get("chart") or []:
            z = p.get("z") or {}
            ds, c = mdy(z.get("dateTime")), num(z.get("close"))
            if ds is None or c is None:
                continue
            v = num(z.get("volume"))
            dates.append(int(ds.replace("-", "")))
            cl.append(c)
            vo.append(np.nan if v is None else v)
        if dates:
            o = np.argsort(dates, kind="stable")
            np.savez_compressed(raw("nasdaq", f"{sym}.npz"), date=np.asarray(dates, np.int32)[o],
                                close=np.asarray(cl)[o], volume=np.asarray(vo)[o])
            rec.update(n=len(dates), first=int(min(dates)), last=int(max(dates)))
    log(raw("nasdaq", "meta.jsonl"), rec)
    return rec


def sa_one(sym):
    pace("stockanalysis", 2.5)
    code, body = get(SA.format(s=sym.lower()), timeout=60)
    rec = {"symbol": sym, "code": code, "n": 0}
    if code == 200:
        try:
            rows = json.loads(body).get("data") or []
            keep = [{"t": r["t"], "c": r["c"], "a": r["a"]} for r in rows if r.get("c") and r.get("a")]
            json.dump(keep, open(raw("stockanalysis", f"{sym}.json"), "w"))
            rec["n"] = len(keep)
        except (ValueError, KeyError, TypeError, AttributeError):
            rec["code"] = "badjson"
    log(raw("stockanalysis", "meta.jsonl"), rec)
    return rec


def yahoo_one(sym):
    pace("yahoo", 5.0)
    code, body = get(YAHOO.format(s=sym), timeout=60, tries=2, wait429=300)
    rec = {"symbol": sym, "code": code, "n": 0}
    if code == 200:
        try:
            r = (json.loads(body)["chart"]["result"] or [None])[0]
        except (ValueError, KeyError, TypeError):
            r = None
        if r and r.get("timestamp"):
            m = r.get("meta") or {}
            q = r["indicators"]["quote"][0]
            adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose")
            keep = {"t": r["timestamp"], "close": q.get("close"), "volume": q.get("volume"), "adjclose": adj,
                    "events": r.get("events") or {}, "type": m.get("instrumentType"),
                    "first": m.get("firstTradeDate")}
            json.dump(keep, open(raw("yahoo", f"{sym}.json"), "w"))
            rec["n"] = len(r["timestamp"])
    log(raw("yahoo", "meta.jsonl"), rec)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="nasdaq,stockanalysis,yahoo")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    which = set(a.only.split(","))
    live, closed = symbols()
    jobs = []
    if "nasdaq" in which:
        todo = [s for s in live + closed if s not in done_set(raw("nasdaq", "meta.jsonl"))]
        jobs.append(("nasdaq", nasdaq_one, todo[: a.limit or None], 3))
    if "stockanalysis" in which:
        todo = [s for s in live if s not in done_set(raw("stockanalysis", "meta.jsonl"))]
        jobs.append(("stockanalysis", sa_one, todo[: a.limit or None], 1))
    print({j[0]: len(j[2]) for j in jobs}, flush=True)

    def run(name, fn, todo, workers):
        with ThreadPoolExecutor(workers) as ex:
            for i, rec in enumerate(ex.map(fn, todo), 1):
                if i % 100 == 0:
                    print(name, i, "of", len(todo), flush=True)
        print(name, "done", flush=True)

    threads = [threading.Thread(target=run, args=j) for j in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if "yahoo" in which:  # closed tickers that Nasdaq did not serve, after the Nasdaq pass
        served = {json.loads(x)["symbol"] for x in open(raw("nasdaq", "meta.jsonl")) if json.loads(x)["n"] > 0}
        todo = [s for s in closed if s not in served and s not in done_set(raw("yahoo", "meta.jsonl"))]
        print("yahoo", len(todo), flush=True)
        run("yahoo", yahoo_one, todo[: a.limit or None], 1)


if __name__ == "__main__":
    main()
