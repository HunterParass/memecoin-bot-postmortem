"""Data-availability probe (no performance read): which price-history grain exists for old tokens?

Takes a few early trades from one long-history leaderboard wallet's activity (token id and time only) and asks the
CLOB and v2 price-history endpoints for the 2 hours after each trade at the finest grain. Prints point counts and
spacing only, never returns. Used once while writing PLAN.md.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

API = "https://data-api.polymarket.com/v2"
CLOB = "https://clob.polymarket.com"


def day(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")


def spacing(ts):
    ts = sorted(ts)
    gaps = sorted(b - a for a, b in zip(ts, ts[1:]))
    return gaps[len(gaps) // 2] if gaps else None


def main():
    u = net.get(f"{API}/leaderboard", {"time_period": "all", "sort_by": "PNL", "limit": 3})["data"][2]["user_id"]
    for start in (1722470400, 1727740800, 1735689600, 1751328000):  # 2025-01-01, 2025-07-01, 2026-01-01, 2026-07-01
        a = net.get(f"{API}/activity", {"user": u, "start": start, "sort_direction": "ASC", "limit": 3,
                                        "type": "TRADE"})["data"]
        if not a:
            print("no activity after", day(start))
            continue
        t, tok = a[0]["timestamp"], a[0]["token_id"]
        c = net.get(f"{CLOB}/prices-history", {"market": tok, "startTs": t, "endTs": t + 7200, "fidelity": 1})
        h = c.get("history") or []
        v = net.get(f"{API}/prices-history", {"token_id": tok, "start": t, "end": t + 7200})
        vd = v.get("data") or {}
        pts = vd.get("points") if isinstance(vd, dict) else vd
        pts = pts or []
        vts = [p.get("timestamp") or p.get("t") for p in pts]
        print(day(t), "| clob fidelity=1:", len(h), "pts, median gap", spacing([x["t"] for x in h]),
              "| v2:", len(pts), "pts, gap", spacing([x for x in vts if x]),
              "res", vd.get("resolution_seconds") if isinstance(vd, dict) else None)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
