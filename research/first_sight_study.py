"""What the bot's actual rule makes: buy at first sight of 85% (7 s reaction, not past 97%), sell 300 s after
graduation or after 2 hours on the curve (Ideas #182, #184).

The candle studies bought at the open of the minute after a candle closed at 85%, which skips the coins that
graduate within that minute and buys the rest later and higher. This replays the live rule on the trades
around each coin's climb (research/fast_grads_download.py): every coin that touched 85% on the curve and
could be bought, the ones that never graduated weighted to their real share (the download fetched them all
first). Coins created and graduated at once are not buyable and not counted.

  python research/first_sight_study.py --forward data/fwd --climbs data/climb_trades \\
      --calls data/call_candles --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402
from entry_flags_study import RULE  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, first_buy, net  # noqa: E402

REACT, CAP = 7.0, 0.97


def sizing(rows: list, weight: dict, trades: int = 300, paths: int = 4000, start: float = 0.8) -> None:
    """0.8 SOL, `trades` trades drawn from the replayed first-sight results (each period's coins at their real
    mix), each trade a fixed share of current equity: how the bankroll ends up."""
    rng = random.Random(9)
    for label, keep in (("all periods", ("H1", "H2", "F")), ("the losing month (H1) only", ("H1",))):
        sel = [r for r in rows if r[0] in keep]
        w = [weight[(r[0], r[1])] for r in sel]
        rets = [r[2] / 100 for r in sel]
        print(f"{label}: {len(sel)} trades to draw from, weighted average {sum(r * x for r, x in zip(rets, w)) / sum(w) * 100:+.1f}%")
        for f in (0.02, 0.05, 0.10, 0.20):
            finals, deep = [], 0
            for _ in range(paths):
                eq, peak, worst = start, start, 0.0
                for r in rng.choices(rets, weights=w, k=trades):
                    eq *= 1 + f * max(r, -1.0)
                    peak = max(peak, eq)
                    worst = max(worst, 1 - eq / peak)
                finals.append(eq)
                deep += worst >= 0.5
            finals.sort()
            print(f"   {f:4.0%} a trade: median {finals[paths // 2]:.2f} SOL after {trades} trades "
                  f"(worst 10%: {finals[paths // 10]:.2f}, best 10%: {finals[-paths // 10]:.2f}); "
                  f"ends below 0.8: {sum(x < start for x in finals) / paths:.0%}; halves from a high: {deep / paths:.0%}")


def covers_touch(data: dict, cs: list) -> bool:
    """Does a never-graduated coin's download reach back to the minute its candles first touched 85%? A spike
    to 85% on a busy coin can take hundreds of trades; a single page ending after the minute misses the
    crossing, and the coin would then look like it never reached 85% (a real loser dropped from the mix)."""
    if data.get("touch_covered"):
        return True
    touch = next((x[0] for x in cs if x[2] >= 0.85), None)
    first = min((x[0] for x in data.get("trades") or []), default=None)
    return touch is not None and first is not None and first < touch


def replay(args) -> tuple[list, dict]:
    """Every buyable coin replayed under the first-sight rule: rows of (period, graduated, return %, "trades" or
    "candle", time of the 85% crossing, mint, time of the sale), and the weight of each (period, graduated)
    class."""
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population: dict[tuple, int] = defaultdict(int)
    downloaded: dict[tuple, int] = defaultdict(int)
    rows, unseen = [], defaultdict(int)
    for period, mint, cs, g, in_rule in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            continue   # the crossing isn't in the download: counted as not downloaded (weighted up) instead
        downloaded[key] += 1
        tr = [x for x in data["trades"] if x[4] > 0 and (g is None or x[0] < g)]
        if not tr:
            continue   # created and graduated at once
        times = [x[0] for x in tr]
        prices = [x[3] / x[4] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if i85 is None:
            continue   # its trades never reached 85% (the candles' USD scaling overstated it)
        if i85 == 0:
            unseen[key] += 1   # the crossing is before the downloaded trades: priced by the candle rule instead
            res = bs.simulate(bs.Coin(period, cs, g, None), RULE)
            if res is not None:
                t_in = next((x[0] for x in cs if x[2] >= 0.85), cs[0][0])
                rows.append((period, g is not None, res[2], "candle", t_in, mint, res[1]))
            continue
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        t85 = times[i85]
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][4]
        fill = first_buy(times, prices, t85, g, CAP, args.react)
        if exit_px is None or fill is None:
            continue   # graduated (or passed 97%) before a first-sight buy could land
        rows.append((period, g is not None, net(fill, exit_px * k, g is not None), "trades", t85, mint,
                     g + 300 if g is not None else t85 + 7200))
    weight = {key: population[key] / max(1, downloaded[key]) for key in population}
    return rows, weight


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--react", type=float, default=REACT)
    ap.add_argument("--sizing", action="store_true", help="bankroll paths at several position sizes")
    args = ap.parse_args()
    rows, weight = replay(args)
    if args.sizing:
        sizing(rows, weight)
        return
    rng = random.Random(5)
    for p in ("H1", "H2", "F"):
        sel = [r for r in rows if r[0] == p]
        if not sel:
            continue
        w = [weight[(p, r[1])] for r in sel]
        avg = sum(r[2] * x for r, x in zip(sel, w)) / sum(w)
        grad = sum(r[1] * x for r, x in zip(sel, w)) / sum(w)
        # a weighted bootstrap of the average
        boots = []
        for _ in range(2000):
            idx = [rng.randrange(len(sel)) for _ in sel]
            boots.append(sum(sel[i][2] * w[i] for i in idx) / sum(w[i] for i in idx))
        boots.sort()
        lo, hi = boots[50], boots[1949]
        print(f"{p}: {len(sel)} buyable coins ({sum(not r[1] for r in sel)} never graduated, "
              f"{sum(r[3] == 'candle' for r in sel)} priced from candles); first sight makes {avg:+.1f}% a trade "
              f"at the real mix (95%: {lo:+.1f} to {hi:+.1f}), {grad:.0%} graduate")


if __name__ == "__main__":
    main()
