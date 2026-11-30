"""Raw allTime points of the vaults whose name matches, between two dates (training-period data checks).
Usage: python -I inspect_raw.py --raw <scratch>/r7vaults/raw --name DJ_ --from 2024-05-15 --to 2024-07-15
"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import interval_returns, load_details, load_list, window  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--from", dest="a", required=True)
    ap.add_argument("--to", dest="b", required=True)
    a = ap.parse_args()
    t0 = dt.datetime.fromisoformat(a.a).replace(tzinfo=dt.timezone.utc).timestamp() * 1000
    t1 = dt.datetime.fromisoformat(a.b).replace(tzinfo=dt.timezone.utc).timestamp() * 1000
    for m in load_list(a.raw):
        if m["name"] != a.name:
            continue
        ts, av, pn = window(load_details(a.raw, m["addr"]), "allTime")
        r = interval_returns(av, pn)
        print(m["name"], "closed" if m["is_closed"] else "open")
        for i in range(len(ts)):
            if t0 <= ts[i] <= t1:
                d = dt.datetime.fromtimestamp(ts[i] / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
                ri = f"{100 * r[i - 1]:+8.1f}%" if i else ""
                print(f"  {d}  AV {av[i]:14,.0f}  pnl {pn[i]:14,.0f}  r {ri}")


if __name__ == "__main__":
    main()
