"""Training months only: the picks of a rule month by month (name, TVL, gross return), to check the data by eye.
Usage: python -I inspect_picks.py --raw <scratch>/r7vaults/raw --rank tvl --n 5 --age 30 --tvl 0
"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TEST_START, month_starts, ms  # noqa: E402
from rules import build_panel, load_vaults, run_rule  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--rank", default="tvl")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--age", type=int, default=30)
    ap.add_argument("--tvl", type=float, default=0)
    a = ap.parse_args()
    cut = ms(TEST_START)
    vaults, _, _ = load_vaults(a.raw, cut)
    utc = dt.timezone.utc
    starts = month_starts(dt.datetime(2024, 2, 1, tzinfo=utc), dt.datetime(2025, 11, 1, tzinfo=utc))
    p = build_panel(vaults, starts, cut)
    o = run_rule(p, a.rank, a.n, a.age, a.tvl, null_min_tvl=100_000)
    for j, mo in enumerate(o["picks"]):
        print(starts[j].strftime("%Y-%m"), f"rule {100 * o['net'][j]:+.1f}%")
        for x in mo:
            v = p["vaults"][x["i"]]
            print(f"    {v.meta['name'][:28]:28s} tvl {p['tvl'][x['i'], j] / 1e6:7.2f}M",
                  f"gross {100 * x['gross']:+7.1f}%  tr30 {100 * p['tr30'][x['i'], j]:+7.1f}%")


if __name__ == "__main__":
    main()
