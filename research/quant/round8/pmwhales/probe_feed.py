"""Data-availability probe (no performance read): how much time does one page of the global large-trade feed cover?

Prints the time span of a few pages at a few size floors, with and without maker rows. Used once for PLAN.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

API = "https://data-api.polymarket.com/v2"


def main():
    for floor in (1000, 5000):
        for taker_only in ("true", "false"):
            cur, spans = None, []
            for _ in range(3):
                p = {"limit": 1000, "filter_type": "CASH", "filter_amount": floor, "taker_only": taker_only}
                if cur:
                    p["cursor"] = cur
                d = net.get(f"{API}/trades", p)
                ts = [r["timestamp"] for r in d["data"]]
                spans.append(round((max(ts) - min(ts)) / 3600, 1))
                cur = d["pagination"]["next_cursor"]
            print(f"floor ${floor} taker_only={taker_only}: hours per 1,000 rows {spans}")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
