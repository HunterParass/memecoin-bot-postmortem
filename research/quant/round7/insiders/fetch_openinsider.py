"""Polite downloader for OpenInsider's screener pages (public, no login): one month of filings at a time.

Usage: python -I fetch_openinsider.py --out DIR --side P --start 2003-07 --end 2026-11 --sleep 3

Each page (5,000 rows at most) is saved gzipped as DIR/<side>_<YYYY-MM>_p<n>.html.gz; a month gets a further page
only while the last one was full. Files already there are skipped, so a run can be resumed. One request at a time,
a pause between requests, a generic User-Agent with no name or contact.
"""
import argparse
import calendar
import gzip
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request

UA = "research-script"
CNT = 5000
URL = ("http://openinsider.com/screener?s=&o=&pl=&ph=&ll=&lh=&fd=-1&fdr={m1}%2F{d1}%2F{y}+-+{m1}%2F{d2}%2F{y}"
       "&td=0&tdr=&fdlyl=&fdlyh=&daysago=&{side}=1&vl=&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh="
       "&nil=&nih=&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt={cnt}&page={page}")
SIDE = {"P": "xp", "S": "xs"}


def get(url, timeout=120, tries=4):
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE"))
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410):
                return e.code, b""
            last = e
        except Exception as e:  # network hiccup: back off and retry
            last = e
        time.sleep(10 * (i + 1))
    print(f"FAIL {url}: {last}", file=sys.stderr)
    return None, b""


def n_rows(body):
    m = re.search(rb'<table[^>]*class="tinytable"[^>]*>(.*?)</table>', body, re.S)
    if not m:
        return -1
    return max(0, len(re.findall(rb"<tr", m.group(1))) - 1)  # minus the header row


def months(start, end):
    y, m = map(int, start.split("-"))
    y2, m2 = map(int, end.split("-"))
    while (y, m) <= (y2, m2):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--side", choices=["P", "S"], required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--sleep", type=float, default=3.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    total = 0
    for y, m in months(a.start, a.end):
        page = 1
        while True:
            path = os.path.join(a.out, f"{a.side}_{y:04d}-{m:02d}_p{page}.html.gz")
            if os.path.exists(path):
                body = gzip.open(path).read()
            else:
                url = URL.format(m1=f"{m:02d}", d1="01", d2=f"{calendar.monthrange(y, m)[1]:02d}", y=y,
                                 side=SIDE[a.side], cnt=CNT, page=page)
                status, body = get(url)
                for k in range(3):  # a page without the table is usually a hiccup: wait and ask again
                    if status == 200 and n_rows(body) >= 0:
                        break
                    time.sleep(30 * (k + 1))
                    status, body = get(url)
                if status != 200 or n_rows(body) < 0:
                    print(f"{y}-{m:02d} p{page}: status {status}, no table; stopping", file=sys.stderr, flush=True)
                    sys.exit(1)
                with gzip.open(path + ".part", "wb") as f:
                    f.write(body)
                os.replace(path + ".part", path)
                time.sleep(a.sleep)
            k = n_rows(body)
            total += k
            print(f"{a.side} {y}-{m:02d} p{page}: {k} rows (total {total})", flush=True)
            if k < CNT:
                break
            page += 1
    print("done", total, flush=True)


if __name__ == "__main__":
    main()
