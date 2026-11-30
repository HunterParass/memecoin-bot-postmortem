"""List matched IPOs whose split-adjusted day-1 close is far from the offer price (amendment 4): a later split is
suspected and Yahoo's split history is read for them.

Usage: python -I flag_splits.py   -> <scratch>/lists/split_check.txt ("SYMBOL YYYYMMDD" per line)
Only the day-1 close is read (to compare with the offer price); no later price and no return.
"""
import csv
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, raw  # noqa: E402


def main():
    out, n = [], 0
    for r in csv.DictReader(open(os.path.join(HERE, "matched.csv"))):
        if r["match"] != "matched" or r["priced"] < "2010-01-01":
            continue
        z = np.load(raw("charts", f"{r['msym']}.npz"))
        k = int(np.searchsorted(z["date"], int(r["day1"])))
        ratio = float(z["close"][k]) / float(r["offer"])
        n += 1
        if not 0.8 <= ratio <= 3.0:
            out.append(f"{r['msym']} {r['day1']}")
    with open(raw("lists", "split_check.txt"), "w") as f:
        f.write("\n".join(out) + "\n")
    print("matched", n, "flagged", len(out))


if __name__ == "__main__":
    main()
