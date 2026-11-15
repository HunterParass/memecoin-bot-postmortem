"""Robustness of the leads (no new selection): the pop sale's judge time either side of g+30, the fill latency at 5 s
instead of 2 s, and how much of each difference a handful of coins carries. Counted in RESULTS.md's tries."""

from __future__ import annotations

import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exitsim as xs  # noqa: E402
import qlab as lab  # noqa: E402

DEAD = dict(stop_pct=70, stop_hold_s=180)
LEADS = {
    "dead coin + hybrid": xs.P(**DEAD),
    "dead coin + hybrid, popped >= 1.2x sold at g+30": xs.P(**DEAD, sell_above_x=1.2),
    "dead coin + reverse g+45 (>= 1.2x or < 1.0x sold, else g+300)": xs.P(**DEAD, judge_s=45, hold_x=1.0,
                                                                         sell_above_x=1.2),
    "dead coin + plain sale g+30": xs.P(**DEAD, judge_s=None, sale_s=30),
}
NEAR = {
    "dead coin + popped >= 1.2x at g+20": xs.P(**DEAD, judge_s=20, sell_above_x=1.2),
    "dead coin + popped >= 1.2x at g+45": xs.P(**DEAD, judge_s=45, sell_above_x=1.2),
    "dead coin + popped >= 1.3x at g+30": xs.P(**DEAD, sell_above_x=1.3),
    "dead coin + popped >= 1.15x at g+30": xs.P(**DEAD, sell_above_x=1.15),
}


def line(name, rows, ref):
    pr = xs.paired(rows, ref)
    refm = {r["mint"]: r["ret"] for r in ref}
    d = sorted(r["ret"] - refm[r["mint"]] for r in rows if r["mint"] in refm)
    k = 5
    wo = statistics.mean(d[k:-k])
    return (f"  {name:<62} d {pr['d']:+.2f} [{pr['lo']:+.2f},{pr['hi']:+.2f}]  without the 5 best and 5 worst "
            f"{wo:+.2f}  best {[round(x) for x in d[-3:]]} worst {[round(x) for x in d[:3]]}")


def main():
    coins = xs.load(lab, lab.days())
    cost = lab.costs()
    ref = xs.run(lab, coins, xs.P(), cost)
    print("the leads and their neighbours, against the sim hybrid (2 s fills):")
    for name, p in {**LEADS, **NEAR}.items():
        print(line(name, xs.run(lab, coins, p, cost), ref))
    xs.LAT = 5.0
    ref5 = xs.run(lab, coins, xs.P(), cost)
    print("\nwith every sale filled 5 s after its decision (the reference at 5 s too):")
    print(f"  sim hybrid at 5 s: mean {xs.mean(ref5):+.2f} vs {xs.mean(ref):+.2f} at 2 s")
    for name, p in LEADS.items():
        print(line(name, xs.run(lab, coins, p, cost), ref5))
    xs.LAT = 2.0


if __name__ == "__main__":
    main()
