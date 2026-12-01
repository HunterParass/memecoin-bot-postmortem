"""Data-availability probe (no performance read): how many Polymarket events end each month above a volume line?

Counts Gamma events (closed) for three sample months at three volume lines. Used once for an amendment to PLAN.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

GAMMA = "https://gamma-api.polymarket.com/events"


def count(lo, hi, vmin):
    n, off = 0, 0
    while True:
        d = net.get(GAMMA, {"closed": "true", "end_date_min": lo, "end_date_max": hi, "volume_min": vmin,
                            "limit": 100, "offset": off})
        n += len(d)
        if len(d) < 100:
            return n
        off += 100


def main():
    for lo, hi in (("2024-06-01", "2024-06-30"), ("2025-06-01", "2025-06-30"), ("2026-06-01", "2026-06-30")):
        print(lo[:7], {v: count(lo, hi, v) for v in (250000, 1000000, 5000000)})
        sys.stdout.flush()


if __name__ == "__main__":
    main()
