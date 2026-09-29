"""Check the price again just before the buy goes out? (Sept 29)

Many coins that never graduate spike to 85% for a few seconds and collapse: a buyer at first sight lands
7 s later at ~65-75% of the graduation price and loses most of it. The bot builds the buy transaction
in a second or two after its scan sees 85%; one more curve read right before sending could drop the
coins that have already fallen back. This replays that on complete climbs (research/first_sight_study.py
with its buy step changed): decide at the first trade at 85%+, read the price again `--at` seconds later,
skip if it is below the threshold, else fill `--react` seconds after the decision as before. Each rule is
compared with buying every time, per coin (skipped coins count as 0), so a rule that skips winners too
shows up.

  python research/recheck_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import first_sight_study as fs  # noqa: E402

RULE = [None]   # (seconds after the decision, minimum price as a share of the graduation price) or None


def first_buy(times: list, prices: list, t0: float, end: float | None, cap: float, react: float):
    """first_sight_study's buy, with an optional second look before sending. Returns the fill, None if never
    bought, or 0.0 if the second look skipped it (counted as no trade)."""
    i = bisect.bisect_left(times, t0)
    for k in range(max(0, i - 1), len(times)):
        t = max(times[k], t0)
        if end is not None and t + react >= end:
            return None
        if 0.85 <= prices[k] <= cap:
            if RULE[0] is not None:
                at, floor = RULE[0]
                if prices[bisect.bisect_right(times, t + at) - 1] < floor:
                    return 0.0
            fill = prices[bisect.bisect_right(times, t + react) - 1]
            return fill if fill <= cap + 0.02 else None
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--react", type=float, default=fs.REACT)
    args = ap.parse_args()
    fs.first_buy = first_buy
    real_net = fs.net
    fs.net = lambda e, px, amm: 0.0 if e == 0.0 else real_net(e, px, amm)   # a skipped buy makes nothing
    base = None
    for rule in (None, (2, 0.80), (2, 0.83), (2, 0.85), (4, 0.80), (4, 0.83), (4, 0.85)):
        RULE[0] = rule
        rows, weight = fs.replay(args)
        cells = []
        for p in ("H1", "H2", "F"):
            sel = [r for r in rows if r[0] == p]
            w = [weight[(p, r[1])] for r in sel]
            per_coin = sum(r[2] * x for r, x in zip(sel, w)) / sum(w)
            skipped = sum(x for r, x in zip(sel, w) if r[2] == 0.0) / sum(w)
            lost = sum(x for r, x in zip(sel, w) if not r[1] and r[2] == 0.0) / max(1e-9, sum(x for r, x in zip(sel, w) if not r[1]))
            cells.append(f"{p} {per_coin:+6.1f}% a coin (skips {skipped:4.0%}; of the losers {lost:4.0%})")
        name = "buy every time" if rule is None else f"second look at +{rule[0]} s, skip below {rule[1]:.0%}"
        print(f"{name:38s} " + " | ".join(cells))


if __name__ == "__main__":
    main()
