"""Data-availability probe (no performance read): do market- and event-anchored trade queries reach old fills?

The global feed stopped at 2026-10-01 (its floor). This asks /v2/trades for a few old high-volume markets and their
events (fills of $5,000+) and prints row counts and date ranges only. Used once for an amendment to PLAN.md.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

GAMMA = "https://gamma-api.polymarket.com/markets"
API = "https://data-api.polymarket.com/v2/trades"


def day(t):
    return time.strftime("%Y-%m-%d", time.gmtime(t))


def walk(params, pages=3):
    n, lo, hi, cur = 0, None, None, None
    for _ in range(pages):
        p = dict(params, limit=1000, filter_type="CASH", filter_amount=5000, taker_only="false")
        if cur:
            p["cursor"] = cur
        d = net.get(API, p)
        ts = [r["timestamp"] for r in d.get("data") or []]
        if ts:
            n += len(ts)
            lo = min(ts + ([lo] if lo else []))
            hi = max(ts + ([hi] if hi else []))
        cur = (d.get("pagination") or {}).get("next_cursor")
        if not cur:
            break
    return n, day(lo) if lo else None, day(hi) if hi else None, bool(cur)


def main():
    for lo, hi in (("2024-05-01", "2024-05-31"), ("2025-03-01", "2025-03-31"), ("2026-06-01", "2026-06-30")):
        ms = net.get(GAMMA, {"closed": "true", "end_date_min": lo, "end_date_max": hi, "volume_num_min": 1000000,
                             "limit": 2})
        for m in ms:
            ev = (m.get("events") or [{}])[0].get("id")
            print(lo[:7], "market:", walk({"condition": m["conditionId"]}), "| event:", walk({"event_id": ev}))
            sys.stdout.flush()
    _ = json


if __name__ == "__main__":
    main()
