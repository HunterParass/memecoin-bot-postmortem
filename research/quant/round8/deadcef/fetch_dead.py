"""Try the public keyless price and NAV sources for each dead fund (PLAN.md section 3, sources 2-3).

Usage: python -I -B fetch_dead.py <scratch-root> tickers|nasdaq|yahoo
  tickers: <root>/lists/dead_tickers.json: for each dead fund its candidate tickers: the SEC's own (display names
           in its full-text search, keyed by CIK; <root>/sec_efts/ids_*.json from fetch_ids.py) first, then the
           memory candidates in candidates.csv here. Candidate NAV symbols: "X" + ticker + "X" (padded to the
           Nasdaq Fund Network's 5 letters only when the ticker has 3 letters).
  nasdaq:  api.nasdaq.com historical, assetclass=stocks for each ticker and assetclass=mutualfunds for each NAV
           symbol -> <root>/nasdaq_dead/<symbol>.json (at least 2 s apart)
  yahoo:   Yahoo chart API, each ticker and NAV symbol, period1=0, events=div,split -> <root>/yahoo_dead/<symbol>.json
           (at least 1.5 s apart; on a 429: wait 5 minutes, then go on; stop after 3 429s in a row)
Raw JSON only; nothing is computed. Files already saved are skipped (resume).
"""
import collections
import csv
import json
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

END = 1796083200  # 2026-11-30 00:00 UTC


def sec_tickers(root, cik):
    p = os.path.join(root, "sec_efts", f"ids_{cik}.json")
    if not os.path.exists(p):
        return []
    c = collections.Counter()
    for x in json.load(open(p))["rows"]:
        for n, k in zip(x["names"] or [], x["ciks"] or []):
            if k == cik:
                for t in re.findall(r"\(([A-Z0-9.\-, ]{1,20})\)\s+\(CIK", n):
                    for u in t.split(","):
                        c[u.strip()] += 1
    return [t for t, _ in c.most_common()]


def tickers(root):
    mem = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(HERE, "candidates.csv"))):
        mem[r["cik"]].append(r["ticker"])
    out = []
    for r in common.dead_funds():
        sec = sec_tickers(root, r["cik"])
        cand = [(t, "sec") for t in sec] + [(t, "memory") for t in mem.get(r["cik"], []) if t not in sec]
        out.append({"cik": r["cik"], "name": r["name"], "death": r["death"], "nse_last": r["nse_last"],
                    "energy": r["energy"], "tickers": cand,
                    "nav_symbols": ["X" + t + "X" for t, _ in cand if len(t) == 3]})
    os.makedirs(os.path.join(root, "lists"), exist_ok=True)
    json.dump(out, open(os.path.join(root, "lists", "dead_tickers.json"), "w"), indent=1)
    print(len(out), "funds;", sum(1 for x in out if x["tickers"]), "with a ticker;",
          sum(1 for x in out if any(s == "sec" for _, s in x["tickers"])), "from the SEC")


def curl(url, accept=None, timeout=90):
    cmd = ["curl", "-s", "-m", str(timeout), "-A", common.UA, "-w", "\n%{http_code}", url]
    if accept:
        cmd[1:1] = ["-H", f"Accept: {accept}"]
    r = subprocess.run(cmd, capture_output=True)
    body, _, code = r.stdout.rpartition(b"\n")
    return (code.decode(errors="replace") if r.returncode == 0 else f"curl{r.returncode}"), body


def fetch(root, which):
    funds = json.load(open(os.path.join(root, "lists", "dead_tickers.json")))
    d = os.path.join(root, which + "_dead")
    os.makedirs(d, exist_ok=True)
    jobs = []
    for f in funds:
        for t, _ in f["tickers"]:
            jobs.append((t, "stocks"))
        for s in f["nav_symbols"]:
            jobs.append((s, "mutualfunds"))
    seen, n429, last = set(), 0, 0.0
    for i, (s, ac) in enumerate(jobs):
        out = os.path.join(d, s + ".json")
        if s in seen or os.path.exists(out):
            continue
        seen.add(s)
        wait = last + (2.2 if which == "nasdaq" else 1.6) - time.time()
        if wait > 0:
            time.sleep(wait)
        last = time.time()
        if which == "nasdaq":
            code, body = curl(f"https://api.nasdaq.com/api/quote/{s}/historical?assetclass={ac}"
                              f"&fromdate=2000-01-01&todate=2026-11-27&limit=9999", accept="application/json",
                              timeout=150)
        else:
            code, body = curl(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=0&period2={END}"
                              f"&interval=1d&events=div,split")
            if code == "429":
                n429 += 1
                print("429 on", s, time.strftime("%H:%M:%S"), "- waiting 5 minutes", flush=True)
                if n429 >= 3:
                    sys.exit("stopping: Yahoo answered 429 three times in a row")
                seen.discard(s)
                time.sleep(300)
                continue
            n429 = 0
        if code not in ("200", "404"):
            print("failed", s, code, flush=True)
            seen.discard(s)
            continue
        with open(out, "wb") as fh:
            fh.write(body)
        if i % 40 == 0:
            print(which, i, len(jobs), time.strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("tickers", "nasdaq", "yahoo"):
        sys.exit(__doc__)
    if sys.argv[2] == "tickers":
        tickers(sys.argv[1])
    else:
        fetch(*sys.argv[1:])
