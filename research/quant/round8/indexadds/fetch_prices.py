"""Download daily prices from Yahoo's public chart API (keyless) for every ticker in tickers.txt: PLAN.md section 2.

Gentle: one request at a time, about a second apart, slower after a refusal; generic User-Agent, nothing else sent.
Each ticker is saved gzipped to <raw>/yahoo/<T>.json.gz; a ticker already saved is skipped (resume). A log of what
came back (status, bars, first date, Yahoo's name) goes to fetch_log.csv in this folder (no prices in it).

Usage: python -I fetch_prices.py [start_index] [end_index]
"""
import csv
import gzip
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8IDX_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8indexadds")
OUT = os.path.join(RAW, "yahoo")
P1 = 801964800  # 1995-06-01 00:00 UTC
UA = "research-script/1.0"
CTX = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return r.status, r.read()


def main():
    os.makedirs(OUT, exist_ok=True)
    tick = [t.split(",")[0].strip() for t in open(os.path.join(HERE, "tickers_priority.txt")) if t.strip()]
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    b = int(sys.argv[2]) if len(sys.argv) > 2 else len(tick)
    logp = os.path.join(HERE, "fetch_log.csv")
    done = set()
    if os.path.exists(logp):
        with open(logp) as f:
            done = {r["ticker"] for r in csv.DictReader(f) if r["status"] in ("200", "404")}  # retry the rest
    new = not os.path.exists(logp)
    logf = open(logp, "a", newline="")
    w = csv.writer(logf)
    if new:
        w.writerow(["ticker", "status", "bars", "first", "last", "name", "fetched_utc"])
    now = int(time.time())
    n = 0
    for i, t in enumerate(tick[a:b], start=a):
        if t in done:
            continue
        url = (f"https://query{1 + i % 2}.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(t)}"
               f"?period1={P1}&period2={now}&interval=1d&events=div%2Csplit&includeAdjustedClose=true")
        status, body, wait = None, b"", 2
        for k in range(8):
            try:
                status, body = get(url)
                break
            except urllib.error.HTTPError as e:
                status = e.code
                body = e.read() if hasattr(e, "read") else b""
                if e.code == 404:
                    break
                if e.code in (429, 500, 502, 503, 504):
                    wait = 30 * (k + 1)
                    print(f"{t}: HTTP {e.code}, waiting {wait}s", flush=True)
                    time.sleep(wait)
                    continue
                break
            except Exception as e:  # network hiccup
                status = f"err:{type(e).__name__}"
                time.sleep(15 * (k + 1))
        bars, first, last, name = 0, "", "", ""
        try:
            d = json.loads(body)
            res = (d.get("chart") or {}).get("result")
            if res:
                r0 = res[0]
                ts = r0.get("timestamp") or []
                bars = len(ts)
                if bars:
                    first = time.strftime("%Y-%m-%d", time.gmtime(ts[0]))
                    last = time.strftime("%Y-%m-%d", time.gmtime(ts[-1]))
                m = r0.get("meta", {})
                name = (m.get("longName") or m.get("shortName") or "").replace(",", " ")
                if bars:
                    with gzip.open(os.path.join(OUT, f"{t}.json.gz"), "wb") as f:
                        f.write(body)
        except (ValueError, AttributeError):
            pass
        w.writerow([t, status, bars, first, last, name, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())])
        logf.flush()
        n += 1
        if n % 50 == 0:
            print(f"{i + 1}/{len(tick)} done", flush=True)
        time.sleep(5.0)
    logf.close()
    print("finished", a, b, flush=True)


if __name__ == "__main__":
    main()
