"""late-curve's finalists (2), frozen: FINALISTS = {"name": fn}; fn(lab, day) -> the day's trades.

Both are the late-curve rule (strat-pool's finalist 1: buy the end of the curve, sell into the pool's spike) on the
bot's own 5-s scanner clock (the auditor's version), at two entry levels:
- 99%: the auditor's version as this folder rebuilds it (the centre of RESULTS.md's stress tests);
- 99.7%: the one change that held on the check weeks in both clocks (chosen on Aug 10-30: the higher the level,
  the better, at every step from 97% to 99.7%; checked on Aug 31 - Sep 13 at 2 s and 3 s latency).
Nothing is fitted; the rules are fixed numbers. The two share most of their trades (the second is a subset of the
first's coins): one mechanism, not two bets.

Each fn reads `day` through qlab alone: lc.load_day -> strat-pool's poolsim.load_day takes the day's rows from
lab.day_coins(day), the curve from lab.curve and the pool from lab.pools; on an exam day (QLAB_FINAL_EXAM=1) it
neither reads nor writes a cache. Every decision uses only what its time allows (lc.entry / lc.sim: a look at P
reads curve trades with ts <= P - 1; the buy fills 2 s after the look and not at all if the curve completed by
then; g is used only once it has happened; each pool sale reads swaps up to its own time; the agent's buys are
those seen so far).

REFERENCE is strat-pool's finalist 1 as this folder rebuilds it (the trade stream at 99%), for the exam's paired
comparison.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import lc  # noqa: E402

lc.use_cache()                      # discovery arrays cache under this folder's cache/ (never on an exam day)

LOOK = (5.0, 0.0, 1.0)              # a look every 5 s (at ts % 5 == 0) that sees trades up to 1 s before it


def late_curve(x: float, poll=LOOK):
    """Buy the end of the curve, sell into the pool's spike.
    - Watch every coin the scanner sees (seen at 60%+, standard curve, creator fee <= 1%, under 12 h old), from its
      first look to 2 h after its trigger.
    - Buy 0.07 SOL at the first 5-s look whose last visible curve trade (ts <= look - 1) is at `x` to 101% of the
      graduation price, on a curve not yet complete. The fill is the curve's last price 2 s after the look; if the
      curve completed by then, no buy (and no second try). No buy filled in 00-05 UTC.
      (poll=None: decide at the first such trade's own second instead: strat-pool's trade-stream rule.)
    - While still on the curve: sell on the curve 2 s after the first trade 20% or more under the fill; a coin that
      never completes is otherwise sold by the 2 h curve stop.
    - Once it graduates, in the pool: sell 2 s after the first swap at 1.7x the fill or more; else 2 s after the
      buyback agent's first buy from g+294 s (at the latest g+306 s)."""
    p = lc.params(x=x, poll=poll)

    def fn(lab, day):
        out = []
        for c in lc.load_day(day, lab, min_x=min(x, 0.97)):
            t = lc.sim(c, p)
            if t is not None:
                out.append({"mint": t["mint"], "day": t["day"], "entry_ts": float(t["entry_ts"]),
                            "exit_ts": float(t["exit_ts"]), "ret": float(t["ret"]), "size": 1.0})
        return out
    return fn


FINALISTS: dict = {
    "look5-99.7 stop20 tp1.7 day": late_curve(0.997),
    "look5-99 stop20 tp1.7 day": late_curve(0.99),
}

REFERENCE: dict = {"strat-pool's finalist 1 rebuilt (trade stream, 99%)": late_curve(0.99, poll=None)}
