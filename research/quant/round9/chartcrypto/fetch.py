"""Download the study's public inputs into $R9CC_RAW (never the repo). Resumable: files already there are skipped.

Usage (python -I fetch.py <stage>):
  rank1d    the 1d file of every eligible USDT pair for each ranking month (needs listing/months_1d.json)
  bars4h    the 4h files of every member (needs derived/universe.json from universe.py)
  treasury  the Treasury daily bill-rate CSVs, 2018-2026

Gentle: two download threads, a short pause after each request, User-Agent "research-script/1.0"; failures are
retried with growing pauses; a 404 is recorded as missing.
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from queue import Queue

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I leaves the script's folder off the path; this folder is ours
import common as C  # noqa: E402

UA = "research-script/1.0"
BASE = "https://data.binance.vision/data/spot/monthly/klines"
PAUSE = 0.12
THREADS = 2


def get(url, out):
    url = urllib.parse.quote(url, safe=":/?&=%")    # some tickers are not ASCII
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            tmp = out + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, out)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "404"
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    return "failed"


def run(jobs, log_path):
    q = Queue()
    for j in jobs:
        q.put(j)
    status = {}
    lock = threading.Lock()
    n = len(jobs)

    def worker():
        while True:
            try:
                url, out = q.get_nowait()
            except Exception:
                return
            s = get(url, out)
            with lock:
                status[os.path.basename(out)] = s
                if len(status) % 250 == 0:
                    print(f"{len(status)}/{n}", flush=True)
            time.sleep(PAUSE)

    ts = [threading.Thread(target=worker) for _ in range(THREADS)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    bad = {k: v for k, v in status.items() if v != "ok"}
    old = {}
    if os.path.exists(log_path):
        old = json.load(open(log_path))
    old.update(bad)
    json.dump(old, open(log_path, "w"), indent=0)
    print(f"done: {len(status)} requests, {len(bad)} not ok", flush=True)


def newdir(name):
    d = os.path.join(C.raw_dir(), name)
    os.makedirs(d, exist_ok=True)
    return d


def main():
    stage = sys.argv[1]
    raw = C.raw_dir()
    months = json.load(open(os.path.join(raw, "listing", "months_1d.json")))
    if stage == "rank1d":
        d = newdir("binance1d")
        elig = C.eligible_bases(months)
        jobs = []
        for q in C.quarter_starts():
            m = C.ranking_month(q)
            for b in sorted(elig):
                if m in months.get(b + "USDT", []):
                    out = os.path.join(d, f"{b}USDT-1d-{m}.zip")
                    if not os.path.exists(out):
                        jobs.append((f"{BASE}/{b}USDT/1d/{b}USDT-1d-{m}.zip", out))
        print(len(jobs), "files to get", flush=True)
        run(jobs, os.path.join(d, "_not_ok.json"))
    elif stage == "bars4h":
        d = newdir("binance4h")
        uni = C.load_universe()
        last = pd.Timestamp(C.SCORE[1]).strftime("%Y-%m")
        jobs = []
        for b, spans in C.membership(uni).items():
            have = set(months.get(b + "USDT", []))
            need = set()
            for s, e in spans:
                for m in pd.period_range(s - pd.DateOffset(months=2), e - pd.Timedelta(days=1), freq="M"):
                    need.add(str(m))
            for m in sorted(need):
                if m in have and m <= last:
                    out = os.path.join(d, f"{b}USDT-4h-{m}.zip")
                    if not os.path.exists(out):
                        jobs.append((f"{BASE}/{b}USDT/4h/{b}USDT-4h-{m}.zip", out))
        print(len(jobs), "files to get", flush=True)
        run(jobs, os.path.join(d, "_not_ok.json"))
    elif stage == "treasury":
        d = newdir("treasury")
        jobs = []
        for y in range(2018, 2027):
            url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                   f"{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
            jobs.append((url, os.path.join(d, f"bills_{y}.csv")))
        run(jobs, os.path.join(d, "_not_ok.json"))


if __name__ == "__main__":
    main()
