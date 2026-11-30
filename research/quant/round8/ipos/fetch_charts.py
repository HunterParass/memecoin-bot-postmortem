"""Download Nasdaq daily price series (split-adjusted open/close, volume) from 2007 for a list of symbols.

Usage: python -I fetch_charts.py SYMBOLS_FILE [--workers 3] [--etf SYM,SYM]
Each symbol -> <scratch>/charts/<SYM>.npz (date as YYYYMMDD ints, open, close, volume) and a line in
<scratch>/charts/meta.jsonl. Symbols already in meta.jsonl are skipped. Requests start at most one a second
overall; a few run at once because each reply takes ~3 s to build on Nasdaq's side.
"""
import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import get, mdy, num, raw  # noqa: E402

URL = "https://api.nasdaq.com/api/quote/{s}/chart?assetclass={cls}&fromdate=2007-01-01&todate=2026-11-30"
_lock = threading.Lock()
_next = [0.0]


def pace(gap=1.0):
    with _lock:
        now = time.time()
        t = max(now, _next[0])
        _next[0] = t + gap
    time.sleep(max(0.0, t - now))


def one(sym, cls):
    pace()
    code, body = get(URL.format(s=sym.replace("/", "%2F"), cls=cls), timeout=120)
    rec = {"symbol": sym, "cls": cls, "code": code, "n": 0}
    if code != 200:
        return rec, None
    try:
        d = json.loads(body).get("data") or {}
    except ValueError:
        rec["code"] = "badjson"
        return rec, None
    ch = d.get("chart") or []
    rec["company"] = d.get("company")
    rec["exchange"] = d.get("exchange")
    dates, op, cl, vo = [], [], [], []
    for p in ch:
        z = p.get("z") or {}
        ds = mdy(z.get("dateTime"))
        c = num(z.get("close"))
        if ds is None or c is None:
            continue
        dates.append(int(ds.replace("-", "")))
        o = num(z.get("open"))
        v = num(z.get("volume"))
        op.append(np.nan if o is None else o)
        cl.append(c)
        vo.append(np.nan if v is None else v)
    if not dates:
        return rec, None
    order = np.argsort(dates, kind="stable")
    arr = {"date": np.asarray(dates, dtype=np.int32)[order], "open": np.asarray(op, dtype=np.float64)[order],
           "close": np.asarray(cl, dtype=np.float64)[order], "volume": np.asarray(vo, dtype=np.float64)[order]}
    rec.update(n=len(dates), first=int(arr["date"][0]), last=int(arr["date"][-1]))
    return rec, arr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("symbols")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--etf", default="")
    a = ap.parse_args()
    etf = set(x for x in a.etf.split(",") if x)
    mpath = raw("charts", "meta.jsonl")
    done = set()
    if os.path.exists(mpath):
        done = {json.loads(x)["symbol"] for x in open(mpath)}
    syms = []
    for s in open(a.symbols):
        s = s.strip().upper()
        if s and s not in done and s not in syms:
            syms.append(s)
    print("to fetch", len(syms), flush=True)
    n = [0, 0]
    with open(mpath, "a") as mf, ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(one, s, "etf" if s in etf else "stocks") for s in syms]
        for k, fu in enumerate(futs):
            rec, arr = fu.result()
            if arr is not None:
                np.savez_compressed(raw("charts", f"{rec['symbol'].replace('/', '_')}.npz"), **arr)
                n[0] += 1
            else:
                n[1] += 1
            mf.write(json.dumps(rec) + "\n")
            mf.flush()
            if k % 200 == 0:
                print(k, len(syms), "ok", n[0], "none", n[1], flush=True)
    print("done ok", n[0], "none", n[1], flush=True)


if __name__ == "__main__":
    main()
