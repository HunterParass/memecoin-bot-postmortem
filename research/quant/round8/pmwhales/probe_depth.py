"""Data-availability probe (no performance read): how far back do wallet PnL series and the trade feeds reach?

Prints only first/last dates and row counts, never profits. Used once while writing PLAN.md.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

API = "https://data-api.polymarket.com/v2"


def day(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")


def main():
    users = []
    for sort in ("PNL", "VOLUME"):
        d = net.get(f"{API}/leaderboard", {"time_period": "all", "sort_by": sort, "limit": 15})
        users += [r["user_id"] for r in d["data"]]
    for u in users:
        d = net.get(f"{API}/user-pnl", {"user": u, "interval": "all", "fidelity": "1d"})["data"]
        pts = (d or {}).get("points") or []
        first = day(pts[0]["timestamp"]) if pts else None
        a = net.get(f"{API}/activity", {"user": u, "start": 1, "sort_direction": "ASC", "limit": 1})["data"]
        first_act = day(a[0]["timestamp"]) if a else None
        print(u[:6] + ".." + u[-4:], "pnl points", len(pts), "first", first, "| first activity", first_act)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
