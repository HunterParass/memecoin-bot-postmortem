"""strat-pool's finalists (at most 3), frozen: FINALISTS = {"name": fn}; fn(lab, day) -> the day's trades.

Each fn reads `day` through qlab alone: poolsim.load_day takes the day's rows from lab.day_coins(day), the curve from
lab.curve and the pool from lab.pools, and on an exam day (QLAB_FINAL_EXAM=1) it neither reads nor writes a cache.
Every decision uses only what its time allows (poolsim: fills 2 s later, the agent's buys up to the decision only, g
only once it has happened). Trades: dicts with mint, day, entry_ts, exit_ts, ret (net % through lab.net, one stake)
and size (1). Nothing here is fitted: the rules are fixed numbers chosen on discovery's earlier half (RESULTS.md).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conservative as cv  # noqa: E402  (imported here: the exam takes this folder off sys.path after loading)
import families as fam  # noqa: E402
import poolsim as ps  # noqa: E402


def _wrap(variant):
    def fn(lab, day):
        coins = ps.load_day(day, lab)
        out = []
        for t in variant(coins):
            out.append({"mint": t["mint"], "day": t["day"], "entry_ts": float(t["entry_ts"]),
                        "exit_ts": float(t["exit_ts"]), "ret": float(t["ret"]),
                        "size": float(t.get("size", 1.0))})
        return out
    return fn


def late_curve(tp: float, night: bool):
    """Buy at the end of the curve, sell into the pool's spike.
    - Watch every coin the scanner sees (seen at 60%+, standard curve, creator fee <= 1%, under 12 h old) for the
      bot's 2 h wait from its trigger. At the first curve trade at 99%+ of the graduation price, buy (0.07 SOL;
      the fill is the curve's last price 2 s later; if the curve completes in those 2 s, no buy).
    - While still on the curve: sell on the curve at the first trade 20% or more under the fill (filled 2 s later);
      a coin that never completes is otherwise sold by the 2 h curve stop.
    - Once it graduates, in the pool: sell at the first swap at `tp` x the fill or more (filled 2 s later), else on
      the buyback agent's first buy from g+294 s (at the latest g+306 s).
    - night=False: no buy filled in 00-05 UTC (the certification's night skip)."""
    return fam.eoc(0.99, {"kind": "tp", "x": tp, "then": fam.AGENT}, curve_drop=0.20, night=night)


FINALISTS: dict = {
    # tp chosen on discovery's earlier half among 1.3 / 1.4 / 1.5 / 1.7 / 2.0 (earlier half +6.13%, later +1.92%)
    "late-curve-99 stop20 tp1.7 day": _wrap(late_curve(1.7, night=False)),
    # the level fixed before the tp sweep (round 3), at all hours: more trades, the same mechanism (correlated)
    "late-curve-99 stop20 tp1.5 all-hours": _wrap(late_curve(1.5, night=True)),
}


def _conservative(tp: float, night: bool):
    """The same rule, the honest worst case (Nov 15 audit): a filled buy whose exit can't be priced (a graduate with
    no swaps, or pool data starting after the sale window) counts -100% instead of being dropped, and each of the
    day's failed buy attempts (every 99% decision that didn't fill: the curve completed first) is charged 0.15% of a
    stake, spread over the day's trades (conservative.py)."""
    def fn(lab, day):
        coins = ps.load_day(day, lab)
        return [{"mint": t["mint"], "day": t["day"], "entry_ts": float(t["entry_ts"]), "exit_ts": float(t["exit_ts"]),
                 "ret": float(t["ret"]), "size": float(t.get("size", 1.0))}
                for t in cv.conservative_day(coins, day, tp, night, strict=True)]
    return fn


CONSERVATIVE: dict = {
    "late-curve-99 stop20 tp1.7 day": _conservative(1.7, night=False),
    "late-curve-99 stop20 tp1.5 all-hours": _conservative(1.5, night=True),
}
