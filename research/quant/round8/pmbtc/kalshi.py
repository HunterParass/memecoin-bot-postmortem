"""Kalshi's KXBTCD 5pm New York time daily markets, Jul 1 - Nov 30, 2026 (public API, no key), into scratch.

    python -I kalshi.py list --out <scratch>/kalshi            # markets of each day's 5pm event (no prices)
    python -I kalshi.py candles --jobs <jobs.json> --out <scratch>/kalshi

list: thresholds, tickers and times; every price field dropped on receipt; `result` and settlement go to
sealed_outcomes.jsonl, read only at scoring. Settled before Oct 1, 2026: /historical/markets (one request every ~5 s,
the endpoint's budget); later: /markets.
candles: hourly candles (real best bid/ask at each hour's close, trade prices and volume) for [t0 - 1 h, t0 + 1 h]:
per market from /historical/markets/{t}/candlesticks before Oct 1, per event from
/series/KXBTCD/events/{e}/candlesticks after. jobs.json maps an event ticker to [t0, [tickers]].
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import KALSHI, Client  # noqa: E402

NY, UTC = ZoneInfo("America/New_York"), ZoneInfo("UTC")
FROM, TO = date(2026, 7, 1), date(2026, 11, 30)
HIST_BEFORE = date(2026, 10, 1)
KEEP = ["ticker", "event_ticker", "strike_type", "floor_strike", "cap_strike", "open_time", "close_time",
        "expected_expiration_time", "yes_sub_title", "rules_primary"]
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def event_ticker(d):
    return f"KXBTCD-{d:%y}{MON[d.month - 1]}{d.day:02d}17"


def cmd_list(a):
    os.makedirs(a.out, exist_ok=True)
    cl = Client(1.0)
    path = os.path.join(a.out, "markets.jsonl")
    have = {json.loads(x)["event_ticker"] for x in open(path)} if os.path.exists(path) else set()
    d = FROM
    while d <= TO:
        ev = event_ticker(d)
        if ev in have:
            d += timedelta(days=1)
            continue
        hist = d < HIST_BEFORE
        url = KALSHI + ("/historical/markets" if hist else "/markets")
        j = cl.get(url, {"event_ticker": ev, "limit": 1000}, sleep=5.0 if hist else 1.0)
        ms = (j or {}).get("markets") or []
        T = datetime(d.year, d.month, d.day, 17, tzinfo=NY).astimezone(UTC).timestamp()
        with open(path, "a") as f, open(os.path.join(a.out, "sealed_outcomes.jsonl"), "a") as g:
            for m in ms:
                row = {k: m.get(k) for k in KEEP}
                row["T"] = int(T)
                row["hist"] = hist
                f.write(json.dumps(row) + "\n")
                g.write(json.dumps({"ticker": m.get("ticker"), "result": m.get("result"),
                                    "settlement_ts": m.get("settlement_ts"),
                                    "expiration_value": m.get("expiration_value")}) + "\n")
            if not ms:
                f.write(json.dumps({"event_ticker": ev, "ticker": None, "T": int(T), "hist": hist}) + "\n")
        print(ev, len(ms), "markets", flush=True)
        d += timedelta(days=1)


def cmd_candles(a):
    jobs = json.load(open(a.jobs))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "candles.jsonl")
    have = {json.loads(x)["ticker"] for x in open(path)} if os.path.exists(path) else set()
    cl = Client(1.0)
    for ev, (t0, tickers) in sorted(jobs.items()):
        todo = [t for t in tickers if t not in have]
        if not todo:
            continue
        p = {"start_ts": int(t0 - 3600), "end_ts": int(t0 + 3600), "period_interval": 60}
        got = {}
        d = datetime.fromtimestamp(t0 + 23 * 3600, UTC).astimezone(NY).date()
        if d < HIST_BEFORE:
            for t in todo:
                j = cl.get(KALSHI + f"/historical/markets/{t}/candlesticks", p, sleep=5.0)
                got[t] = (j or {}).get("candlesticks") or []
        else:
            j = cl.get(KALSHI + f"/series/KXBTCD/events/{ev}/candlesticks", p, sleep=1.5)
            for t, c in zip((j or {}).get("market_tickers") or [], (j or {}).get("market_candlesticks") or []):
                if t in todo:
                    got[t] = c or []
            for t in todo:
                got.setdefault(t, [])
        with open(path, "a") as f:
            for t, c in got.items():
                f.write(json.dumps({"ticker": t, "event": ev, "t0": t0, "candles": c}) + "\n")
        print(ev, len(got), "markets", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "candles"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs")
    a = ap.parse_args()
    {"list": cmd_list, "candles": cmd_candles}[a.cmd](a)


if __name__ == "__main__":
    main()
