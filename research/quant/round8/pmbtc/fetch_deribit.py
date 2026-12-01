"""Download Deribit's public BTC option trades around every decision time (history.deribit.com, no key) into scratch.

    python -I fetch_deribit.py --frame <scratch>/frame/frame.csv --out <scratch>/deribit [--max-seconds N]

Decision times (PLAN.md section 4): each Polymarket market's daily t0 (T - 23 h), t0 + 1 h and t0 + 4 h, the weekly
t0 (T - 6 days), and Kalshi's daily t0 (5pm New York time - 23 h) for Jul 1 - Nov 30, 2026. Each gets [t - 60 min,
t + 60 min]; overlapping windows are merged. Per merged window one gzip CSV: trade_id, timestamp (ms), instrument,
price (BTC), iv (%), index_price, amount. Resumes (skips windows already saved).
"""
import argparse
import csv
import gzip
import os
import sys
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DERIBIT_HIST, Client  # noqa: E402

PAD = 3600
KALSHI_FROM, KALSHI_TO = date(2026, 7, 1), date(2026, 11, 30)


def decision_times(frame_path):
    ts = set()
    for r in csv.DictReader(open(frame_path)):
        t = int(r["t_daily"])
        ts.update([t, t + 3600, t + 4 * 3600])
        if r["t_weekly"]:
            ts.add(int(r["t_weekly"]))
    ny, utc = ZoneInfo("America/New_York"), ZoneInfo("UTC")
    d = KALSHI_FROM
    while d <= KALSHI_TO:
        T = datetime(d.year, d.month, d.day, 17, tzinfo=ny).astimezone(utc).timestamp()
        ts.add(int(T - 23 * 3600))
        d += timedelta(days=1)
    return sorted(ts)


def merged(times):
    out = []
    for t in times:
        a, b = t - PAD, t + PAD
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--max-seconds", type=float, default=1e9)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    wins = merged(decision_times(a.frame))
    print("windows", len(wins), "hours", round(sum(b - a for a, b in wins) / 3600), flush=True)
    cl = Client(a.sleep)
    t_start = time.time()
    for i, (w0, w1) in enumerate(wins):
        path = os.path.join(a.out, f"{w0}_{w1}.csv.gz")
        if os.path.exists(path):
            continue
        if time.time() - t_start > a.max_seconds:
            print("time limit reached", flush=True)
            break
        rows, seen, start = [], set(), w0 * 1000
        ok = True
        while True:
            j = cl.get(DERIBIT_HIST + "get_last_trades_by_currency_and_time",
                       {"currency": "BTC", "kind": "option", "start_timestamp": start, "end_timestamp": w1 * 1000,
                        "count": 1000, "sorting": "asc"})
            if j is None or "result" not in j:
                ok = False
                break
            tr = j["result"].get("trades") or []
            for x in tr:
                if x["trade_id"] in seen:
                    continue
                seen.add(x["trade_id"])
                rows.append([x["trade_id"], x["timestamp"], x["instrument_name"], x["price"], x.get("iv"),
                             x.get("index_price"), x.get("amount")])
            if not j["result"].get("has_more") or not tr:
                break
            nxt = tr[-1]["timestamp"]
            start = nxt if nxt > start else start + 1
        if not ok:
            print("failed window", w0, flush=True)
            continue
        tmp = path + ".part"
        with gzip.open(tmp, "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["trade_id", "ts", "instrument", "price", "iv", "index", "amount"])
            w.writerows(rows)
        os.replace(tmp, path)
        if i % 50 == 0:
            print("window", i + 1, "of", len(wins), "trades", len(rows), "requests", cl.n, flush=True)
    print("done, requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
