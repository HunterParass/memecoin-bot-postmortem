"""Polite Yahoo chart downloader that keeps only what the study needs (the raw JSON for 23 years is ~0.7 MB a symbol).

Usage: python -I fetch_yahoo.py --out DIR --symbols symbols.txt --sleep 1.0 [--keep-json SPY,AAPL]
(--sleep is the time from one request's start to the next, at least 0.2 s of rest.)

For each symbol: DIR/<SYM>.npz (days since 1970, open, close, adjclose, volume; Yahoo's daily bars) and one line in
DIR/meta.jsonl (instrument type, names, first trade date, status). Symbols already done are skipped, so a run can
be resumed. One request at a time, a pause between requests, a generic User-Agent with no name or contact.
"""
import argparse
import gzip
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

import numpy as np

UA = "research-script"
# Yahoo's two public chart hosts: the second is tried when the first answers 429 (too many requests)
BASE = ("https://{host}.finance.yahoo.com/v8/finance/chart/{s}?period1=1041379200&period2=1796083200"
        "&interval=1d&events=div%2Csplit&includeAdjustedClose=true")
HOSTS = ["query2", "query1"]


def get(sym, timeout=60, tries=3):
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE"))
    last = None
    for i in range(tries):
        n429 = 0
        for host in HOSTS:
            try:
                req = urllib.request.Request(BASE.format(host=host, s=sym), headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                if e.code in (400, 404, 410):
                    return e.code, e.read() if e.fp else b""
                last = e
                if e.code == 429:
                    n429 += 1
                    time.sleep(2)
                    continue
                break
            except Exception as e:  # network hiccup: back off and retry
                last = e
                break
        time.sleep((90 if n429 == len(HOSTS) else 10) * (i + 1))  # both hosts refused: slow down a lot
    print(f"FAIL {sym}: {last}", file=sys.stderr, flush=True)
    return None, b""


def compact(body):
    d = json.loads(body)
    res = (d.get("chart") or {}).get("result")
    if not res:
        return {"status": "no_data"}, None
    r = res[0]
    m = r.get("meta", {}) or {}
    info = {"status": "ok", "type": m.get("instrumentType", ""), "long_name": m.get("longName", "") or "",
            "short_name": m.get("shortName", "") or "", "first_trade": m.get("firstTradeDate"),
            "exchange": m.get("exchangeName", ""), "currency": m.get("currency", "")}
    ts = r.get("timestamp") or []
    q = (r.get("indicators", {}).get("quote") or [{}])[0]
    adj = (r.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose")
    if not ts or not adj:
        info["status"] = "no_prices"
        return info, None
    off = m.get("gmtoffset", 0) or 0
    arr = {"days": np.array([(t + off) // 86400 for t in ts], dtype=np.int32)}
    for k in ("open", "close", "volume"):
        arr[k] = np.array([np.nan if v is None else v for v in q.get(k, [None] * len(ts))], dtype=np.float64)
    arr["adjclose"] = np.array([np.nan if v is None else v for v in adj], dtype=np.float64)
    info["n"] = len(ts)
    return info, arr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--keep-json", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    keep = set(x for x in a.keep_json.split(",") if x)
    done = set()
    mpath = os.path.join(a.out, "meta.jsonl")
    if os.path.exists(mpath):
        for line in open(mpath):
            try:
                done.add(json.loads(line)["symbol"])
            except (ValueError, KeyError):
                pass
    syms = [s.strip() for s in open(a.symbols) if s.strip()]
    n_ok = n_miss = n_fail = 0
    with open(mpath, "a") as mf:
        for k, s in enumerate(syms):
            if s in done:
                continue
            t_req = time.time()
            status, body = get(s)
            info = {"symbol": s, "http": status}
            if status == 200:
                try:
                    i2, arr = compact(body)
                except ValueError:
                    i2, arr = {"status": "bad_json"}, None
                info.update(i2)
                if arr is not None:
                    np.savez_compressed(os.path.join(a.out, s + ".npz"), **arr)
                    n_ok += 1
                if s in keep:
                    with gzip.open(os.path.join(a.out, s + ".json.gz"), "wb") as f:
                        f.write(body)
            elif status is None:  # refused again and again (429): not recorded, so a later run retries it
                n_fail += 1
                if n_fail >= 2:
                    print(f"stopping: {n_fail} symbols refused in a row (Yahoo busy); rerun later", flush=True)
                    sys.exit(2)
                continue
            else:
                info["status"] = "missing"
                n_miss += 1
            n_fail = 0
            mf.write(json.dumps(info) + "\n")
            mf.flush()
            done.add(s)
            if k % 250 == 0:
                print(f"{k}/{len(syms)} ok {n_ok} missing {n_miss}", flush=True)
            time.sleep(max(0.2, a.sleep - (time.time() - t_req)))  # about one request per --sleep seconds
    print(f"done ok {n_ok} missing {n_miss}", flush=True)


if __name__ == "__main__":
    main()
