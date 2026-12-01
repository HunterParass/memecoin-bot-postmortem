"""Today's expense ratios from stockanalysis.com fund pages (descriptive only; Nasdaq's summary shows "N/A"): every specialized launch 2008-2025, a random
250 broad launches (seed 20261201) and the famous examples. One request every 2.5 s.

Usage: R8THEME_RAW=<scratch> python -I fetch_er.py   -> $R8THEME_RAW/expense/meta.jsonl
"""
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import SEED, get, num, pace, raw  # noqa: E402
from core import SCORE_END, START_LAUNCH, Panel, launches  # noqa: E402
from fetch_prices import FAMOUS  # noqa: E402

URL = "https://stockanalysis.com/etf/{s}/"


def main():
    P = Panel()  # launch dates only; not cached (the download may still be running)
    recs = launches(P, START_LAUNCH, SCORE_END)
    spec = [r["sym"] for r in recs if r["kind"] == "specialized" and not r["closed"]]
    broad = sorted(r["sym"] for r in recs if r["kind"] == "broad" and not r["closed"])
    broad = random.Random(SEED).sample(broad, min(250, len(broad)))
    want = list(dict.fromkeys(spec + broad + [s for s in FAMOUS if s in P.j and not P.closed[P.j[s]]]))
    path = raw("expense", "meta.jsonl")
    done = {json.loads(x)["symbol"] for x in open(path)} if os.path.exists(path) else set()
    todo = [s for s in want if s not in done]
    print(len(todo), "to fetch", flush=True)
    for i, s in enumerate(todo, 1):
        pace("stockanalysis", 2.5)
        code, body = get(URL.format(s=s.lower()), accept="text/html")
        er = None
        if code == 200:
            m = re.search(rb'expenseRatio:"([0-9.]+)%"', body)
            er = num(m.group(1).decode()) if m else None
        with open(path, "a") as f:
            f.write(json.dumps({"symbol": s, "code": code, "er": er}) + "\n")
        if i % 100 == 0:
            print(i, flush=True)


if __name__ == "__main__":
    main()
