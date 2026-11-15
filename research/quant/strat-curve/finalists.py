"""strat-curve's finalists (quant round, Ideas #404): FINALISTS = {"name": fn}, fn(lab, day) -> the day's trades.

Frozen: nothing is fitted; every threshold below was chosen on discovery (RESULTS.md says how). Each fn reads only the
day's coins and trades through `lab` (qlab), decides on the 5-s clock from trades already over, and prices its exits
with lab.net (the pool to g+900 s only).
"""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import scurve_sim as sim  # noqa: E402
import scurve_entries as S  # noqa: E402
from scurve_run import run_coin  # noqa: E402
from scurve_sim import Exit  # noqa: E402

KEYS = ("mint", "day", "entry_ts", "exit_ts", "ret", "size")


def _make(strategy):
    def fn(lab, day):
        rows = []
        for c in sim.load_day(lab, day, use_cache=False):
            r, _ = run_coin(strategy, c)
            rows += r
        return [{k: r[k] for k in KEYS} for r in rows]
    return fn


# The late buy (RESULTS.md): 15 min after a coin's first 85% (as a 5-s look sees it), buy at the first look that finds
# it at 85-97% of the graduation price and still on its curve, by t60 + 2 h, not 00-06 UTC; out as the rule (the hybrid
# at graduation, else the 2 h curve time stop). Chosen on the tuning weeks (to Aug 30); it lost on the check weeks.
FINALISTS = {
    "late900": _make(partial(S.late, after=900.0, lo=0.85, hi=0.97, check_s=0.0, ex=Exit())),
}
