"""strat-curve's look at the paths (the TUNING weeks only, Aug 9-30: the check weeks stay unread for this):
after a coin's first 85%, how deep it dips, how often a dip comes back, and where the graduates are.

  python research/quant/strat-curve/explore.py
"""

from __future__ import annotations

import collections
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402
import scurve_sim as sim  # noqa: E402
from scurve_run import TUNE_TO  # noqa: E402

G = sim.G


def main() -> int:
    ds = [d for d in qlab.days() if d < TUNE_TO]
    rows = []
    for d in ds:
        for c in sim.load_day(qlab, d):
            F = sim.feats(c, c.seen, min(c.t60 + sim.WAIT_S, c.g if c.grad else math.inf, c.end))
            if F is None or not F.armed.any():
                continue
            a = F.armed & sim.entry_ok(c, F.P, F.px, top=1.0)
            if not a.any():
                continue
            px = F.px[a] / G
            dd = 1 - F.px[a] / F.hi[a]
            rows.append({"grad": c.grad, "min_after": float(px.min()), "max_dd": float(dd.max()),
                         "t_grad": (c.g - F.t_arm[0]) if c.grad else math.nan,
                         "arm_lag": F.t_arm[0] - c.seen})
    n = len(rows)
    g = sum(r["grad"] for r in rows)
    print(f"tuning weeks: {n} armed trigger coins, {g} graduated ({g / n:.0%})")
    for cut in (0.05, 0.10, 0.15, 0.20, 0.30, 0.40):
        hit = [r for r in rows if r["max_dd"] >= cut]
        gg = sum(r["grad"] for r in hit)
        print(f"  dipped {cut:.0%}+ under the high after 85%: {len(hit)} coins, {gg} graduated "
              f"({gg / max(1, len(hit)):.0%})")
    for lvl in (0.80, 0.75, 0.70, 0.60):
        hit = [r for r in rows if r["min_after"] < lvl]
        gg = sum(r["grad"] for r in hit)
        print(f"  under {lvl:.0%} after 85%: {len(hit)} coins, {gg} graduated ({gg / max(1, len(hit)):.0%})")
    tg = np.array([r["t_grad"] for r in rows if r["grad"]])
    print("  graduates: time from the first 85% to graduation, s: " +
          ", ".join(f"p{q}={np.percentile(tg, q):.0f}" for q in (10, 25, 50, 75, 90)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
