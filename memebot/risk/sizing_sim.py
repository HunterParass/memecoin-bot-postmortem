"""How big can a BOOST trade be before the kill switch is likely to stop a normal month? (Ideas #228)

BOOST is a lottery: most trades lose a little, a few coins make the month. A drawdown kill switch sized for a
steady strategy trips in good months too (#199: 97-100% of runs at 5% a trade). This resamples our own closed
shadow trades into months and replays them at several position sizes, compounding, with the kill switch on.
Pure Python (numpy is optional in this project).
"""

from __future__ import annotations

import random
import statistics
from dataclasses import dataclass


@dataclass
class SizeRow:
    position_pct: float      # each trade's size, % of the balance
    trip_share: float        # months in which the kill switch would have stopped trading
    median_pct: float        # the typical month's result
    bad_pct: float           # a bad month (10th percentile)
    losing_share: float      # months that ended below the start


def simulate(rets: list[float], trades: int, position_pct: float, max_dd_pct: float, sims: int = 2000,
             seed: int = 7) -> SizeRow:
    """`sims` months of `trades` trades drawn from `rets` (net % each), each trade `position_pct` of the balance."""
    rng = random.Random(seed)
    f = position_pct / 100.0
    results, tripped = [], 0
    for _ in range(sims):
        equity = peak = 1.0
        for _ in range(trades):
            equity *= max(0.0, 1.0 + f * rng.choice(rets) / 100.0)
            peak = max(peak, equity)
            if (peak - equity) / peak * 100.0 >= max_dd_pct:
                tripped += 1
                break
        results.append((equity - 1.0) * 100.0)
    results.sort()
    return SizeRow(position_pct, tripped / sims, statistics.median(results), results[len(results) // 10],
                   sum(r < 0 for r in results) / sims)


def size_table(rets: list[float], trades: int, max_dd_pct: float, sizes=(1.0, 2.0, 3.0, 5.0, 7.0, 10.0),
               sims: int = 2000) -> list[SizeRow]:
    return [simulate(rets, trades, s, max_dd_pct, sims) for s in sizes]


def largest_safe(rows: list[SizeRow], max_trip: float = 0.10) -> SizeRow | None:
    """The biggest size whose kill switch trips in at most `max_trip` of months."""
    ok = [r for r in rows if r.trip_share <= max_trip]
    return max(ok, key=lambda r: r.position_pct) if ok else None
