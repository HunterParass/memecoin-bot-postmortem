"""Do coins pushed through graduation soon after reaching 85% sell off after it? Candles, all periods (#182).

For every coin whose 1-minute candles touched 85% of the graduation price on the curve (with at least two
minutes of curve candles, so not created-and-graduated at once): minutes from the first candle whose high
reached 85% to graduation, and the price 300 s after graduation (the bot's BOOST sale, interpolated) over
an entry at `--entry` of the graduation price (a fast buyer's fill). Coins that never graduated are shown
apart. Periods H1, H2 (called coins) and F (every new coin).

  python research/grad_speed_study.py --calls data/call_candles --grad data/calls_all/grad \\
      --sol-prices sol_daily.json --forward data/fwd [--mayhem mayhem.json] [--entry 0.9]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402
from realtime_entry_study import candle_price, coins_touching_85, net  # noqa: E402

T, O, H, L, C = range(5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True)
    ap.add_argument("--mayhem")
    ap.add_argument("--entry", type=float, default=0.9)
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    rows = []
    for period, mint, cs, g, in_rule in coins_touching_85(args, may):
        pre = [x for x in cs if g is None or x[T] + 60 <= g]
        if len(pre) < 2:
            continue   # (nearly) no curve before graduating: never buyable
        k = next(i for i, x in enumerate(cs) if x[H] >= 0.85)
        if g is None:
            rows.append((period, None, net(args.entry, candle_price(cs, cs[k][T] + 7200) or cs[-1][C], False), in_rule))
            continue
        ex = candle_price(cs, g + 300)
        if ex is None:
            continue
        rows.append((period, (g - cs[k][T]) / 60, net(args.entry, ex, True), in_rule))
    buckets = [(0, 1, "within the minute"), (1, 2, "1-2 min"), (2, 5, "2-5 min"), (5, 30, "5-30 min"), (30, 1e9, "30+ min")]
    for p in ("H1", "H2", "F"):
        sel = [r for r in rows if r[0] == p]
        if not sel:
            continue
        lose = [r[2] for r in sel if r[1] is None]
        print(f"== {p}: {len(sel)} coins touched 85% on the curve; {len(lose)} never graduated "
              f"(avg {statistics.mean(lose or [0]):+.0f}%)")
        for lo, hi, label in buckets:
            xs = [r[2] for r in sel if r[1] is not None and lo <= r[1] < hi]
            if len(xs) > 1:
                print(f"   graduated {label:18} after first touching 85%: {len(xs):4d} coins, avg {statistics.mean(xs):+6.1f}% "
                      f"± {statistics.stdev(xs) / len(xs) ** .5:4.1f}, median {statistics.median(xs):+6.1f}%, "
                      f"win {sum(x > 0 for x in xs) / len(xs):.0%}")


if __name__ == "__main__":
    main()
