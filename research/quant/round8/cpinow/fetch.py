"""Hourly candles and trades around the decision times of each release (PLAN.md sections 3-4).

    python -I fetch.py jobs --klist <scratch>/klist --out <scratch>/jobs.jsonl
    python -I fetch.py get --jobs <scratch>/jobs.jsonl --period fit --out <empty scratch folder> [--max-seconds N]

`jobs` lists, for every market of every release (excluded months dropped), the scheduled release day R, the decision
times DB (15:00 New York, R - 1) and MO (08:00 New York, R) and the fetch window [DB - 6 h, min(MO, close)].
`get` downloads, for the chosen period only (fit: R before 2025-01-01; test: from 2025-01-01), one hourly-candle call
and the trades in [DB - 60 min, min(MO, close)] (paged) per market. Historical endpoints (settled or traded before
Kalshi's archive cutoff) are called every 6 s, the others every 2 s. Writes <out>/candles.jsonl and
<out>/trades.jsonl; resumes where it stopped.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ET, KALSHI, Client, et_ts, ts  # noqa: E402

SERIES = {"KXCPI": "headline", "KXCPICORE": "core"}
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
EXCLUDED = {"2025-10", "2025-11"}  # PLAN.md section 3
SPLIT = date(2025, 1, 1)
CUTOFF = datetime.fromisoformat("2026-10-01T00:00:00+00:00").timestamp()  # Kalshi's archive cutoff, Dec 1, 2026


def month_of(event):
    m = re.search(r"-(\d\d)([A-Z]{3})", event)
    return f"20{m.group(1)}-{MON.index(m.group(2)) + 1:02d}"


def strike_of(m):
    if m.get("floor_strike") is not None:
        return float(m["floor_strike"])
    t = " ".join(str(m.get(k) or "") for k in ("yes_sub_title", "title"))
    x = re.search(r"(?:above|more than)\s*(-?\d+(?:\.\d+)?)\s*%", t, re.I)
    return float(x.group(1)) if x else None


def make_jobs(a):
    jobs = []
    for s, kind in SERIES.items():
        ms = [json.loads(x) for x in open(os.path.join(a.klist, f"meta_{s}.jsonl"))]
        by = {}
        for m in ms:
            by.setdefault(month_of(m["event_ticker"]), []).append(m)
        for mo, L in sorted(by.items()):
            if mo in EXCLUDED:
                continue
            # R: the New York date of the latest close; evening closes (2021) mean the next day.
            c = max(ts(m["close_time"]) for m in L)
            cd = datetime.fromtimestamp(c, ET)
            R = cd.date() + timedelta(days=1) if cd.hour >= 12 else cd.date()
            if R > date(2026, 11, 30):
                continue
            db = et_ts(R - timedelta(days=1), 15)
            mo_t = et_ts(R, 8)
            for m in L:
                close = ts(m["close_time"])
                if close < db:
                    continue  # not tradable at either decision time (e.g. an early-closed duplicate event)
                jobs.append({"key": m["ticker"], "ticker": m["ticker"], "event": m["event_ticker"], "series": s,
                             "kind": kind, "month": mo, "R": R.isoformat(), "db": db, "mo": mo_t,
                             "has_mo": close >= mo_t, "close": close, "strike": strike_of(m),
                             "strike_type": m.get("strike_type"), "cap": m.get("cap_strike"),
                             "period": "fit" if R < SPLIT else "test",
                             "volume": float(m.get("volume_fp") or m.get("volume") or 0)})
    with open(a.out, "w") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")
    n = {}
    for j in jobs:
        n.setdefault((j["kind"], j["period"]), set()).add(j["month"])
    print("markets", len(jobs), {k: len(v) for k, v in sorted(n.items())},
          "no strike", sum(j["strike"] is None for j in jobs))


def candle_rows(j):
    rows = []
    for k in (j or {}).get("candlesticks", []):
        def f(side, name="close"):
            d = k.get(side) or {}
            v = d.get(name + "_dollars")
            if v is not None:
                return float(v)
            v = d.get(name)  # the historical endpoint's `close` is in dollars too (API spec)
            return None if v is None else float(v)
        rows.append([k.get("end_period_ts"), f("yes_bid"), f("yes_ask"), f("price"),
                     k.get("volume_fp", k.get("volume"))])
    return rows


def trade_rows(trades):
    out = []
    for t in trades:
        yp = t.get("yes_price_dollars")
        yp = float(yp) if yp is not None else float(t.get("yes_price")) / 100.0
        side = t.get("taker_outcome_side") or t.get("taker_side")
        cnt = t.get("count_fp", t.get("count"))
        out.append([ts(t.get("created_time")), yp, side, float(cnt), bool(t.get("is_block_trade"))])
    return sorted(out)


def get(a):
    os.makedirs(a.out, exist_ok=True)
    jobs = [json.loads(x) for x in open(a.jobs)]
    jobs = [j for j in jobs if j["period"] == a.period]
    pc, pt = os.path.join(a.out, "candles.jsonl"), os.path.join(a.out, "trades.jsonl")
    have_c = {json.loads(x)["key"] for x in open(pc)} if os.path.exists(pc) else set()
    have_t = {json.loads(x)["key"] for x in open(pt)} if os.path.exists(pt) else set()
    cl = Client(2.0)
    t0 = time.time()
    for i, j in enumerate(jobs):
        if time.time() - t0 > a.max_seconds:
            print("chunk time reached; rerun to resume", flush=True)
            break
        end = int(min(j["mo"], j["close"]))
        if j["key"] not in have_c:
            p = {"start_ts": int(j["db"] - 6 * 3600), "end_ts": end, "period_interval": 60}
            if j["close"] < CUTOFF:
                r = cl.get(f"{KALSHI}/historical/markets/{j['ticker']}/candlesticks", p, sleep=6.0)
            else:
                r = cl.get(f"{KALSHI}/series/{j['series']}/markets/{j['ticker']}/candlesticks", p, sleep=2.0)
            with open(pc, "a") as f:
                f.write(json.dumps({"key": j["key"], "ok": r is not None, "candles": candle_rows(r)}) + "\n")
        if j["key"] not in have_t:
            hist = j["db"] < CUTOFF
            url = f"{KALSHI}/historical/trades" if hist else f"{KALSHI}/markets/trades"
            trades, cur, ok = [], None, True
            while True:
                p = {"ticker": j["ticker"], "min_ts": int(j["db"] - 3600), "max_ts": end, "limit": 1000}
                if cur:
                    p["cursor"] = cur
                r = cl.get(url, p, sleep=6.0 if hist else 2.0)
                if r is None:
                    ok = False
                    break
                trades += r.get("trades", [])
                cur = r.get("cursor")
                if not cur:
                    break
            with open(pt, "a") as f:
                f.write(json.dumps({"key": j["key"], "ok": ok, "trades": trade_rows(trades)}) + "\n")
        if i % 25 == 0:
            print(a.period, i, len(jobs), "requests", cl.n, round(time.time() - t0), "s", flush=True)
    print("done", a.period, "requests", cl.n, flush=True)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    j = sp.add_parser("jobs")
    j.add_argument("--klist", required=True)
    j.add_argument("--out", required=True)
    g = sp.add_parser("get")
    g.add_argument("--jobs", required=True)
    g.add_argument("--period", choices=["fit", "test"], required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--max-seconds", type=float, default=1e9)
    a = ap.parse_args()
    make_jobs(a) if a.cmd == "jobs" else get(a)


if __name__ == "__main__":
    main()
