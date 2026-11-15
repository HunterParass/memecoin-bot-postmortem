"""pool-lp's frozen finalists (the quant round, Ideas #404): the drained-pool scalp.

pump.fun's buyback agent buys every graduated pool ~0.62 SOL every ~11.8 s, ~30 times (17.585 SOL a pool), whatever
the price. Once a coin has crashed and its pool is drained (effective SOL, real + the BOOST's 17.585 virtual, at
21-23 SOL or under: 4-5 real SOL), each of those buys lifts the price ~2 x 0.62 / x = 5-6%, more than a pool round
trip costs (2 x 1.33% + network fees). The scalp buys just before the agent's next buy is due and sells into it.

Each finalist: fn(lab, day) -> the day's trades (mint, day, entry_ts, exit_ts, ret: net % through lab.net at the
audited costs, one stake each, size 1). Nothing is fitted: the rule's numbers are fixed below (chosen on the
discovery days before Aug 31 by the low end of the 90% interval, checked on Aug 31 - Sep 13).

What a live bot would see, and what stands in for it here:
- The pool's reserves: rebuilt swap by swap from lab.pools() (poolmodel.py; 99.5%+ of swaps reproduced within
  0.4%); a live bot reads them from the pool account. Where the data misses a swap the rebuild re-anchors, deciding
  that from the next two swaps (~1 s): a data repair, not a signal.
- The agent's buys: its wallet in the data (the one whose buys add to its 17.585 SOL, or every agent-like wallet
  when none does); a live bot sees each buy as it lands by the mint's supply falling (the agent's tokens are burned).
- What the agent has left: 17.585 SOL less what it has bought so far (the BOOST's fixed budget).
Decisions use swaps up to the decision time only; a decision at t fills at the pool's state at t + 2 s with our own
impact, and our trade's effect on the pool is carried through the other swaps while we hold.

On an exam day the pools are read through qlab and kept in memory only (no cache).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mm  # noqa: E402
import poolmodel as pm  # noqa: E402
import strategies as st  # noqa: E402

SCALP_A = dict(x_max=21.0, early=1.0, min_left=1.0, size=0.07)   # chosen on Aug 10-30 (lo90 +2.70)
SCALP_B = dict(x_max=23.0, early=3.0, min_left=1.0, size=0.07)   # the runner-up, 3.5x the trades (lo90 +2.60)

_POOLS: dict = {}
USE_CACHE = True      # discovery days only; False reads every day through lab (what an exam day does)


def day_pools(lab, day: str) -> list:
    """The day's graduated pools, rebuilt (mm.Coin). Discovery days may use pool-lp's cache; any other day is read
    through lab (qlab) and kept in memory."""
    if day in _POOLS:
        return _POOLS[day]
    if USE_CACHE and lab.split_of(day) == "discovery" and (pm.CACHE / f"pool_{day}.parquet").exists():
        coins = mm.load(day)
    else:
        import extract

        df, info = pm.rebuild_day(extract.raw_day(day))
        coins = mm.coins_of(df, info)
    _POOLS.clear()
    _POOLS[day] = coins
    return coins


def _scalp(params):
    def fn(lab, day):
        rows = st.agent_scalp(day_pools(lab, day), day, **params)
        return [{k: r[k] for k in ("mint", "day", "entry_ts", "exit_ts", "ret", "size")} for r in rows]
    return fn


FINALISTS = {
    "drained-pool scalp (x<=21, 1 s early)": _scalp(SCALP_A),
    "drained-pool scalp (x<=23, 3 s early)": _scalp(SCALP_B),
}


if __name__ == "__main__":
    import qlab

    TRIED = 170          # every variant and slice looked at, see RESULTS.md
    for name, fn in FINALISTS.items():
        rows = [r for d in qlab.days("discovery") for r in fn(qlab, d)]
        print(qlab.report(name, rows, TRIED), f"| at most {mm.most_open(rows)} open")
    print(qlab.report("BASELINE (today's rule)", qlab.baseline()))
