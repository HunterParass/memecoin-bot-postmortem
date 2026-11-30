"""Data-availability probe (no performance read): does 1-minute CLOB price history exist for early-2024 markets?

Lists a few high-volume markets that ended in a given month (Gamma) and asks the CLOB for one day of 1-minute
points ten days before the end. Prints point counts and spacing only. Used once for PLAN.md.
"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import json  # noqa: E402

import net  # noqa: E402

GAMMA = "https://gamma-api.polymarket.com/markets"
CLOB = "https://clob.polymarket.com/prices-history"


def main():
    for lo, hi in (("2024-02-01", "2024-02-29"), ("2024-05-01", "2024-05-31"), ("2025-03-01", "2025-03-31")):
        ms = net.get(GAMMA, {"closed": "true", "end_date_min": lo, "end_date_max": hi, "volume_num_min": 1000000,
                             "limit": 3})
        for m in ms:
            tok = json.loads(m["clobTokenIds"])[0]
            end = datetime.fromisoformat(m["endDate"].replace("Z", "+00:00")).timestamp()
            t0 = int(end - 10 * 86400)
            h = net.get(CLOB, {"market": tok, "startTs": t0, "endTs": t0 + 86400, "fidelity": 1}).get("history") or []
            ts = [x["t"] for x in h]
            gaps = sorted(b - a for a, b in zip(ts, ts[1:]))
            print(lo[:7], "points in a day:", len(h), "median gap", gaps[len(gaps) // 2] if gaps else None)
            sys.stdout.flush()
    _ = timezone


if __name__ == "__main__":
    main()
