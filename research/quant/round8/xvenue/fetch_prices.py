"""Price history for the frozen pairs (PLAN.md section 5), one venue per run so the two can go side by side.

    python -I fetch_prices.py --jobs <scratch>/jobs.jsonl --venue kalshi --out <empty scratch folder>
    python -I fetch_prices.py --jobs <scratch>/jobs.jsonl --venue poly --out <empty scratch folder>
    ... --minute  (1-minute data: jobs carry their own short windows; PLAN.md section 9, the minute check)

jobs.jsonl (written by make_jobs.py from pairs.csv): {"pair", "k_ticker", "k_series", "k_source", "p_token", "w0",
"w1"}. Kalshi: hourly candles (period 60) from the historical endpoint for markets settled before Kalshi's cutoff,
else the series endpoint; each request costs 50 of a 600-a-minute budget, so one every ~5 s. Polymarket: the
token's midpoint history at fidelity 60, in 14-day pieces (the API's limit). Writes <out>/<venue>.jsonl; resumes.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLOB, DAY, KALSHI, Client  # noqa: E402


def kalshi_rows(j):
    rows = []
    for k in (j or {}).get("candlesticks", []):
        def f(side, name="close"):
            d = k.get(side) or {}
            v = d.get(name + "_dollars", d.get(name))
            return None if v is None else float(v)
        rows.append([k.get("end_period_ts"), f("yes_bid"), f("yes_ask"), f("price"),
                     k.get("volume_fp", k.get("volume"))])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--venue", choices=["kalshi", "poly"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--minute", action="store_true")
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--max-seconds", type=float, default=1e9, help="stop after this long (run in chunks)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, a.venue + ".jsonl")
    have = {json.loads(x)["key"] for x in open(path)} if os.path.exists(path) else set()
    jobs = [json.loads(x) for x in open(a.jobs)]
    cl = Client(a.sleep)
    period = 1 if a.minute else 60
    t_start = time.time()
    for i, jb in enumerate(jobs):
        if time.time() - t_start > a.max_seconds:
            print("chunk time reached; rerun to resume", flush=True)
            break
        key = jb.get("key") or jb["pair"]
        if key in have:
            continue
        w0, w1 = int(jb["w0"]), int(jb["w1"])
        if a.venue == "kalshi":
            p = {"start_ts": w0, "end_ts": w1, "period_interval": period}
            if jb["k_source"] == "hist":
                url = f"{KALSHI}/historical/markets/{jb['k_ticker']}/candlesticks"
            else:
                url = f"{KALSHI}/series/{jb['k_series']}/markets/{jb['k_ticker']}/candlesticks"
            j = cl.get(url, p, sleep=5.2)
            out = {"key": key, "pair": jb["pair"], "ok": j is not None, "candles": kalshi_rows(j)}
        else:
            pts, ok, t = [], True, w0
            step = int(14 * DAY) if not a.minute else int(DAY)
            while t < w1:
                e = min(w1, t + step)
                j = cl.get(f"{CLOB}/prices-history",
                           {"market": jb["p_token"], "startTs": t, "endTs": e, "fidelity": period})
                if j is None:
                    ok = False
                else:
                    pts += [[int(x["t"]), float(x["p"])] for x in j.get("history", [])]
                t = e
            out = {"key": key, "pair": jb["pair"], "ok": ok, "points": sorted({tuple(x) for x in pts})}
        with open(path, "a") as f:
            f.write(json.dumps(out) + "\n")
        if i % 100 == 0:
            print(a.venue, i, len(jobs), "requests", cl.n, flush=True)
    print("done", a.venue, "requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
