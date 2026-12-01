"""Compare two live snapshots: does the competition behind the paper ceiling last?

Usage: python -I compare.py --a <scratch>/live_1_markets.json --b <scratch>/live_2_markets.json
       --sets set.csv partT_set.csv --res compare.json
"""

import argparse
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, save  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--sets", nargs="+", required=True)
    ap.add_argument("--res", required=True)
    a = ap.parse_args()
    A = {r["condition_id"]: r for r in load(a.a)}
    B = {r["condition_id"]: r for r in load(a.b)}
    res = {}
    both = [c for c in A if c in B and "q_central" in A[c] and "q_central" in B[c]]
    ratio = np.array([(B[c]["q_central"] + 1) / (A[c]["q_central"] + 1) for c in both])
    res["all_markets"] = {"n": len(both), "q_ratio_b_over_a_median": float(np.median(ratio)),
                          "q_ratio_p10_p90": [float(np.percentile(ratio, 10)), float(np.percentile(ratio, 90))],
                          "mid_moved_cents_median": float(np.median([abs(B[c]["mid"] - A[c]["mid"]) * 100
                                                                     for c in both]))}
    for p in a.sets:
        with open(p) as f:
            ids = [r["condition_id"] for r in csv.DictReader(f)]
        rows = []
        for c in ids:
            if c in A and c in B and "q_central" in A[c]:
                qb = B[c].get("q_central")
                rows.append({"qa": A[c]["q_central"], "qb": qb, "gone": qb is None,
                             "share_a": A[c]["min_size"] * A[c]["q_ps_0.5"] /
                             (A[c]["min_size"] * A[c]["q_ps_0.5"] + A[c]["q_central"]),
                             "share_b": (B[c]["min_size"] * B[c]["q_ps_0.5"] /
                                         (B[c]["min_size"] * B[c]["q_ps_0.5"] + qb)) if qb is not None else None,
                             "rate": A[c]["rate"]})
        ok = [r for r in rows if not r["gone"]]
        ra = sum(r["rate"] * r["share_a"] for r in ok)
        rb = sum(r["rate"] * r["share_b"] for r in ok)
        res[os.path.basename(p)] = {
            "markets": len(rows), "missing_or_one_sided_in_b": sum(r["gone"] for r in rows),
            "q_ratio_median": float(np.median([(r["qb"] + 1) / (r["qa"] + 1) for r in ok])) if ok else None,
            "min_size_quote_reward_a": ra, "min_size_quote_reward_b": rb}
    save(a.res, res)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
