"""How much does test C's crowd score move with the day on F? (the fifteenth review, Nov 8; F only)

research/review15_stats_sim.py C1 shows the registered trend test's false-alarm rate rises steeply when a day factor
moves both the crowd score and the jackpot rate (a busy day has bigger crowds and more jackpots). This measures, on
F's scored buys (research/retail_crowd_screen.load, triggers Oct 2-14, already-read exploratory data), how much of the
score's variance is between days (its intraclass correlation; the simulation's c 0.3 is an ICC of ~8%), and re-reads
F's own lead three ways: the registered trend z, the same trend's p from permutations within days, and the 3-vs-0 gap's
interval from a bootstrap over days. Not a new test: the exploratory read, made robust.

  python research/review15_f_check.py
"""

from __future__ import annotations

import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import retail_crowd_screen as rc  # noqa: E402
import review15_stats_sim as rs  # noqa: E402


def icc(values: np.ndarray, groups: np.ndarray) -> float:
    """One-way ANOVA intraclass correlation of `values` by `groups`."""
    ids, inv = np.unique(groups, return_inverse=True)
    k = len(ids)
    n = np.bincount(inv)
    means = np.bincount(inv, values) / n
    grand = values.mean()
    msb = (n * (means - grand) ** 2).sum() / (k - 1)
    msw = ((values - means[inv]) ** 2).sum() / (len(values) - k)
    n0 = (len(values) - (n ** 2).sum() / len(values)) / (k - 1)
    return float((msb - msw) / (msb + (n0 - 1) * msw))


def main() -> int:
    buys = rc.load()
    rows = [(b["day"][:10], rc.crowd_score(b["f"]), b["ret"] >= rc.JACKPOT) for b in buys
            if rc.crowd_score(b["f"]) is not None]
    day = np.array([r[0] for r in rows])
    s = np.array([r[1] for r in rows], dtype=float)
    j = np.array([r[2] for r in rows], dtype=float)
    print(f"F: {len(rows)} scored buys on {len(set(day))} days, jackpots {j.mean():.1%}, mean score {s.mean():.2f}")
    print(f"  the score's ICC by day {icc(s, day):.3f} (the simulation's c 0.3 ~ 0.08, c 0.6 ~ 0.26); "
          f"the jackpot flag's ICC by day {icc(j, day):.3f}")
    by: dict[str, list] = defaultdict(list)
    for d, sc, jk in rows:
        by[d].append((sc, jk))
    ms = np.array([np.mean([x[0] for x in v]) for v in by.values()])
    mj = np.array([np.mean([x[1] for x in v]) for v in by.values()])
    print(f"  across days: corr(day's mean score, day's jackpot rate) {np.corrcoef(ms, mj)[0, 1]:+.2f} on "
          f"{len(by)} days (a real within-day effect also makes this positive)")
    rng = np.random.default_rng(7)
    z = rs.trend_z(s, j)
    p_perm = rs.within_day_p(s, j, np.unique(day, return_inverse=True)[1].astype(float), rng, shuffles=4000)
    print(f"  the registered trend z {z:+.2f} (one-sided p {0.5 * math.erfc(z / math.sqrt(2)):.4f}); the same "
          f"trend's p from 4,000 within-day permutations {p_perm:.4f}")
    days = list(by)
    gaps = []
    for _ in range(4000):
        pick = rng.choice(len(days), len(days))
        ss = np.concatenate([[x[0] for x in by[days[i]]] for i in pick])
        jj = np.concatenate([[x[1] for x in by[days[i]]] for i in pick])
        if (ss == 3).any() and (ss == 0).any():
            gaps.append(jj[ss == 3].mean() - jj[ss == 0].mean())
    gap = j[s == 3].mean() - j[s == 0].mean()
    lo, hi = np.percentile(gaps, [5, 95])
    print(f"  3 of 3 minus 0 of 3: {gap:+.3f}; 90% interval over days {lo:+.3f} to {hi:+.3f} (the registered "
          f"within-group bootstrap read +0.072 to +0.185)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
