"""Polite downloader for Nasdaq's public historical quotes (10 years, keyless), saved in fetch_yahoo.py's format.

Usage: python -I fetch_nasdaq.py --out DIR --symbols symbols.txt --screener screener.json --sleep 1.0

For each symbol: DIR/<SYM>.npz (days since 1970, open, close, adjclose = close, volume) and a line in DIR/meta.jsonl
(type EQUITY for stocks in Nasdaq's screener, ETF for SPY; the screener's company name; the first day in the data
as the first trade). Nasdaq's prices are split-adjusted and do not include dividends, so returns from these files
are price-only. Symbols already done are skipped. One request at a time, a generic User-Agent with no contact.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time

import numpy as np

UA = "research-script"
URL = ("https://api.nasdaq.com/api/quote/{s}/historical?assetclass={cls}&fromdate=2016-11-01&limit=9999"
       "&todate=2026-11-30")


def get(url, timeout=60, tries=3):
    """curl, not urllib: Nasdaq's edge answers Python's HTTP/1.1 client with 403 but serves curl (same User-Agent)."""
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-sS", "-m", str(timeout), "-A", UA, "-H", "Accept: application/json",
                            "-w", "\n%{http_code}", url], capture_output=True)
        if p.returncode == 0:
            body, _, code = p.stdout.rpartition(b"\n")
            code = int(code or 0)
            if code == 200 or code in (400, 404, 410):
                return code, body
            last = f"HTTP {code}"
        else:
            last = p.stderr.decode(errors="replace").strip()[:200]
        time.sleep(30 * (i + 1))
    print(f"FAIL {url}: {last}", file=sys.stderr, flush=True)
    return None, b""


def num(s):
    try:
        return float(str(s).replace("$", "").replace(",", ""))
    except ValueError:
        return np.nan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--screener", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    names = {}
    for r in json.load(open(a.screener))["data"]["rows"]:
        names[r["symbol"].strip().upper().replace(".", "-").replace("/", "-")] = (r["symbol"], r.get("name") or "")
    mpath = os.path.join(a.out, "meta.jsonl")
    done = set()
    if os.path.exists(mpath):
        done = {json.loads(x)["symbol"] for x in open(mpath)}
    syms = [s.strip() for s in open(a.symbols) if s.strip()]
    n_ok = n_miss = n_fail = 0
    with open(mpath, "a") as mf:
        for k, s in enumerate(syms):
            if s in done:
                continue
            t0 = time.time()
            raw, name = names.get(s, (s, ""))
            cls = "etf" if s == "SPY" else "stocks"
            status, body = get(URL.format(s=raw.replace("/", "%2F").replace("^", "%5E"), cls=cls))
            if status is None:
                n_fail += 1
                if n_fail >= 3:
                    print("stopping: 3 symbols failed in a row", flush=True)
                    sys.exit(2)
                continue
            n_fail = 0
            info = {"symbol": s, "http": status, "status": "missing", "type": "ETF" if s == "SPY" else "EQUITY",
                    "long_name": name, "short_name": "", "exchange": "", "currency": "USD"}
            rows = None
            if status == 200:
                try:
                    rows = ((json.loads(body).get("data") or {}).get("tradesTable") or {}).get("rows")
                except ValueError:
                    rows = None
            if rows:
                d, o, c, v = [], [], [], []
                for r in rows:
                    m, dd, y = (int(x) for x in r["date"].split("/"))
                    d.append((dt.date(y, m, dd) - dt.date(1970, 1, 1)).days)
                    o.append(num(r["open"]))
                    c.append(num(r["close"]))
                    v.append(num(r["volume"]))
                order = np.argsort(d)
                arr = {"days": np.array(d, dtype=np.int32)[order], "open": np.array(o)[order],
                       "close": np.array(c)[order], "volume": np.array(v)[order]}
                arr["adjclose"] = arr["close"].copy()
                np.savez_compressed(os.path.join(a.out, s + ".npz"), **arr)
                info.update({"status": "ok", "n": len(rows), "first_trade": int(arr["days"][0]) * 86400})
                n_ok += 1
            else:
                n_miss += 1
            mf.write(json.dumps(info) + "\n")
            mf.flush()
            if k % 250 == 0:
                print(f"{k}/{len(syms)} ok {n_ok} missing {n_miss}", flush=True)
            time.sleep(max(0.2, a.sleep - (time.time() - t0)))
    print(f"done ok {n_ok} missing {n_miss}", flush=True)


if __name__ == "__main__":
    main()
