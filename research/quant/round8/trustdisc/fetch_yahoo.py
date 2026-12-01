"""Download daily trust prices (and split events) from Yahoo's chart API: one request per symbol, gently.
Before the plan's commit it is run in probe mode: it saves the raw file to scratch and prints only the row count,
the first and last dates and the split events (no price).

Usage: python -I fetch_yahoo.py <out-dir> SYMBOL [SYMBOL ...]
Waits 5 minutes after any 429 (Yahoo's limit is shared with other studies) and retries that symbol once.
"""
import datetime as dt
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net import get  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
P1, P2 = 1388534400, 1796083200  # 2014-01-01 .. 2026-12-01 UTC


def day(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()


for sym in sys.argv[2:]:
    out = os.path.join(OUT, f"{sym}.json")
    if os.path.exists(out):
        print(sym, "already saved")
        continue
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={P1}&period2={P2}"
           f"&interval=1d&events=split%7Cdiv&includeAdjustedClose=true")
    for attempt in range(2):
        st, body = get(url, min_gap=4.0, tries=2)
        if st != 429:
            break
        print(sym, "429: waiting 5 minutes", flush=True)
        time.sleep(300)
    if st != 200:
        print(sym, "status", st, flush=True)
        continue
    open(out, "wb").write(body)
    res = json.loads(body)["chart"]["result"][0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    nvol = sum(1 for v in (q.get("volume") or []) if v)
    splits = [(day(int(k)), v.get("splitRatio")) for k, v in (res.get("events") or {}).get("splits", {}).items()]
    print(sym, "rows", len(ts), "span", day(ts[0]) if ts else None, "->", day(ts[-1]) if ts else None,
          "| days with volume", nvol, "| splits", sorted(splits), "| exchange", res["meta"].get("exchangeName"),
          flush=True)
