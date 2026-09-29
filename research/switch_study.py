"""Does the shadow switch help the 85% rule, and can it even turn on? (Sept 29)

The bot buys a BOOST coin only while the shadow trades that closed in the last `window` hours number at
least `min_trades` and average above `bar` (memebot.strategy.boost.switch_on). The shadow book used to
score the 85% rule like the candle studies: bought at the open after a 1-minute candle CLOSED at 85%.
That skips the coins that graduate within the minute, which the live bot (buying at first sight) does
buy, and leaves so few shadow trades that "20 in 24 h" was met in 6% of hours on every new coin and
never on the history.

Here the shadow is scored at first touch instead: bought when a curve candle's high first reaches 85%, at
85% plus `--overshoot` (the bot's first-sight fills on coins that graduate had a median of 87.8%), sold
300 s after graduation (inside its candle) or after 2 hours on the curve. First the touch replay is set
next to the trade-by-trade one (research/first_sight_study.py) to check it tells the same story, then
the switch is replayed in time order with no look-ahead, under several windows, minimums and bars.

The history is only the coins called in Telegram groups (~10-20 buyable coins a day), fewer than the
live bot sees, so short windows are starved there; the forward period (every new coin) is only 2-3 days.

  python research/switch_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from first_sight_study import REACT, replay  # noqa: E402
from realtime_entry_study import candle_price, coins_touching_85, net  # noqa: E402

T, H, C = 0, 2, 4   # candle fields: time, high, close
LEVEL = 0.85


def touch(cs: list, g: float | None, overshoot: float) -> tuple[float, float, float] | None:
    """(entry time, exit time, net %) buying when a curve candle's high first reaches 85% (as the shadow book
    does since Sept 29: mid-minute, not if the coin graduated within 7 s of that)."""
    k = next((k for k, x in enumerate(cs) if x[H] >= LEVEL and (g is None or x[T] + 37 <= g)), None)
    if k is None:
        return None
    t0, e = cs[k][T] + 30, LEVEL * (1 + overshoot)
    if g is not None:
        px, t1 = candle_price(cs, g + 300), g + 300
    else:
        px, t1 = candle_price(cs, t0 + 7200), t0 + 7200
        if px is None:
            px, t1 = cs[-1][C], cs[-1][T]
    if px is None:
        return None
    return t0, t1, net(e, px, g is not None)


def switch(rows: list[tuple[float, float, float]], window_s: float, min_n: int, bar: float) -> list[bool]:
    """For rows (entry, exit, ret) sorted by entry: on or off at each entry, from trades closed before it."""
    by_exit = sorted((x, r) for _, x, r in rows)
    exits = [x for x, _ in by_exit]
    pref = [0.0]
    for _, r in by_exit:
        pref.append(pref[-1] + r)
    out = []
    for t, _, _ in rows:
        lo, hi = bisect.bisect_left(exits, t - window_s), bisect.bisect_left(exits, t)
        n = hi - lo
        out.append(n >= min_n and (pref[hi] - pref[lo]) / n > bar)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--react", type=float, default=REACT)
    ap.add_argument("--overshoot", type=float, default=0.03)
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}

    per: dict[str, list] = {"H1": [], "H2": [], "F": []}
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        pre = [x for x in cs if g is None or x[T] < g]
        if len(pre) < 2:
            continue   # created and graduated at once: never buyable
        r = touch(cs, g, args.overshoot)
        if r is not None:
            per[period].append(r)
    rows, weight = replay(args)
    print("Touch replay (all coins) next to the trade-by-trade replay (first sight, real mix):")
    for p, xs in per.items():
        sel = [r for r in rows if r[0] == p]
        w = [weight[(p, r[1])] for r in sel]
        fs = sum(r[2] * x for r, x in zip(sel, w)) / sum(w) if sel else float("nan")
        days = (max(x[0] for x in xs) - min(x[0] for x in xs)) / 86400
        print(f"  {p}: touch {statistics.mean(r[2] for r in xs):+.1f}% on {len(xs)} coins ({len(xs) / days:.0f} a day)"
              f" | first sight {fs:+.1f}%")

    print("\nThe switch on the touch replay (trades taken, their average; always on for comparison):")
    settings = [(24, 20, 5.0), (24, 10, 5.0), (24, 5, 5.0), (48, 10, 5.0), (72, 15, 5.0),
                (24, 10, 0.0), (48, 10, 0.0), (72, 15, 0.0), (168, 30, 0.0), (168, 30, 5.0)]
    for p, xs in per.items():
        xs.sort()
        print(f"  {p}: always on {len(xs)} trades, {statistics.mean(r[2] for r in xs):+.1f}%")
        for hours, n, bar in settings:
            on = switch(xs, hours * 3600, n, bar)
            taken = [r[2] for r, o in zip(xs, on) if o]
            share = len(taken) / len(xs)
            avg = f"{statistics.mean(taken):+.1f}%" if taken else "  -  "
            print(f"     {hours:3d} h, {n:2d}+ trades, above {bar:+.0f}%: on for {share:4.0%} of coins, "
                  f"{len(taken):4d} trades, {avg}; skipped ones {statistics.mean([r[2] for r, o in zip(xs, on) if not o] or [0]):+.1f}%")


if __name__ == "__main__":
    main()
