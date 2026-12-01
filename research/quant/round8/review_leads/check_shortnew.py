"""Reviewer check: rebuild test 1 of round8/shortnew from its committed trades_score.csv (no download).

Usage: python -I check_shortnew.py <path to research/quant/round8/shortnew>
Prints the mean, the month-block bootstrap P for several seeds, the P with 2-month blocks, and the P if the two
listings left out for blinding (ACT, PNUT) had each been one more wipe-out.
"""
import csv
import sys

import numpy as np


def boot_p(vals, months, seed=20261130, draws=10_000):
    """The study's own P (study.py month_boot_p): centred block bootstrap over listing months."""
    vals = np.asarray(vals, float)
    labs = sorted(set(months))
    idx = {m: i for i, m in enumerate(labs)}
    g = np.array([idx[m] for m in months])
    s = np.bincount(g, weights=vals, minlength=len(labs))
    n = np.bincount(g, minlength=len(labs)).astype(float)
    obs = vals.mean()
    dr = np.random.default_rng(seed).integers(0, len(labs), size=(draws, len(labs)))
    bm = s[dr].sum(1) / n[dr].sum(1)
    return float(np.mean(bm - obs >= obs))


def main(folder):
    rows = [r for r in csv.DictReader(open(folder + "/trades_score.csv", encoding="utf-8"))
            if r["option"] == "h7_x1_nostop"]
    ret = np.array([float(r["ret"]) for r in rows])
    tb = np.array([float(r["tbill"]) for r in rows])
    nm = np.array([float(r["null_mean"] or "nan") for r in rows])
    mon = [r["day"][:7] for r in rows]
    x = ret - tb
    print("trades", len(rows), "mean", round(ret.mean(), 4), "median", round(float(np.median(ret)), 4),
          "wiped out", int((ret <= -1).sum()))
    print("P vs T-bills (study seed)", boot_p(x, mon), "| P vs random shorts", boot_p(ret - nm, mon))
    print("P vs T-bills, seeds 1-10", [round(boot_p(x, mon, seed=s), 4) for s in range(1, 11)])
    labs = sorted(set(mon))
    two = {m: labs[(i // 2) * 2] for i, m in enumerate(labs)}
    print("P vs T-bills, 2-month blocks", boot_p(x, [two[m] for m in mon]))
    for k in (1, 2):
        x2 = np.append(x, [-1.0] * k)
        p2 = boot_p(x2, mon + ["2024-11"] * k)
        print(f"with {k} more wipe-out(s) in 2024-11: mean", round(x2.mean(), 4), "P", p2)
    for w in sorted({r["when"] for r in rows}):
        s = np.array([float(r["ret"]) for r in rows if r["when"] == w])
        print("perp opened", w, "| trades", len(s), "mean", round(s.mean(), 4), "wiped out", int((s <= -1).sum()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
