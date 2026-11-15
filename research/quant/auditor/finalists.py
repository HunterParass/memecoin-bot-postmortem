"""auditor's finalist (the lead's request, Nov 15): strat-pool's late-curve rule on the scanner's own 5-s clock
(AUDIT.md round 5; the rule in full in aud_late.py). Frozen: no parameter is fitted; it reads lab.day_coins(day)
and that day's lab.curve / lab.pools only.

- FINALISTS: unpriced graduates left out (as qlab's NO_POOL coins are).
- CONSERVATIVE: the same trades, an unpriced graduate at -100%, and every unfilled buy (the curve completed within
  the 2 s) charged one failed transaction (0.15% of a stake), spread over the day's trades (a day with failed buys
  and no trade gets one row carrying their cost, as strat-pool's conservative.py does).

Tries: strat-pool's 67 variants plus this one (68): it was built after seeing theirs.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("auditor_aud_late", HERE / "aud_late.py")
_eng = importlib.util.module_from_spec(_spec)
sys.modules["auditor_aud_late"] = _eng
_spec.loader.exec_module(_eng)


def _rows(rows):
    return [{k: r[k] for k in ("mint", "day", "entry_ts", "exit_ts", "ret", "size")} for r in rows]


def late_poll99_tp17_day(lab, day):
    return _rows(_eng.day_trades(lab, day))


def late_poll99_tp17_day_conservative(lab, day):
    return _rows(_eng.day_trades(lab, day, conservative=True))


FINALISTS = {"late_poll99_tp17_day": late_poll99_tp17_day}
CONSERVATIVE = {"late_poll99_tp17_day": late_poll99_tp17_day_conservative}
