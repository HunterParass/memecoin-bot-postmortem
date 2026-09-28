"""After graduation, react to how the BOOST is going instead of always selling at 300 s (Ideas #181).

Entry as the bot (85% of the graduation price, no stop, give up after 2 h on the curve). After graduation:

  runner  at 300 s, if the price is at least R x the entry, keep holding with a trailing stop T% below the
          high since then (fills halfway to the candle's low, as every stop in these studies), for at most
          H minutes after graduation; otherwise sell at 300 s as now
  dud     at the first candle close at least C s after graduation, if the price is below D x the entry, sell
          at the next candle's open; otherwise hold to 300 s

1-minute candles; the sale inside a minute is priced by interpolating the candle, as research/boost_sweep.py.
Periods H1, H2 (called coins) and F (every new coin).

  python research/boost_postgrad_study.py --calls data/call_candles --grad data/calls_all/grad \\
      --sol-prices sol_daily.json --forward data/fwd [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402
from entry_features_study import load_sol  # noqa: E402
from memebot.strategy.boost import STOP_FILL  # noqa: E402

T, O, H, L, C = range(5)
COSTS = bs.COSTS


def price_at(cs: list, t: float) -> float | None:
    """Price at time t, interpolated inside its minute."""
    for x in cs:
        if x[T] <= t < x[T] + 60:
            return x[O] + (x[C] - x[O]) * (t - x[T]) / 60
    return None


def net(e: float, px: float, amm: bool = True) -> float:
    side = COSTS.sell_amm_pct if amm else COSTS.sell_curve_pct
    return (px / e * (1 - COSTS.buy_pct / 100) * (1 - side / 100) - COSTS.fixed_pct / 100 - 1) * 100


def trade(coin: bs.Coin, mode: str, a: float, b: float, c: float) -> float | None:
    base = bs.simulate(coin, bs.Rule(0.85, None, None, 120.0, 300.0))
    if base is None or coin.g is None:
        return None if base is None else base[2]
    cs, g = coin.cs, coin.g
    i = next((k for k, x in enumerate(cs[:-1]) if x[C] >= 0.85 and x[T] + 60 <= g), None)
    e = cs[i + 1][O]
    if mode == "dud":            # a: seconds after graduation, b: below this x entry
        # decide on the close of the first candle that ends at least `a` seconds after graduation (no peeking
        # inside a minute), sell at the next candle's open; only if that comes before the 300 s sale
        k = next((k for k, x in enumerate(cs[:-1]) if x[T] + 60 >= g + a), None)
        if k is not None and cs[k][T] + 60 < g + 300 and cs[k][C] < b * e:
            return net(e, cs[k + 1][O])
        return base[2]
    # runner: a = R, b = trail %, c = max minutes after graduation
    px300 = price_at(cs, g + 300)
    if px300 is None or px300 < a * e:
        return base[2]
    peak = px300
    for x in cs:
        if x[T] + 60 <= g + 300:
            continue
        if x[T] >= g + c * 60:
            return net(e, x[O])
        level = peak * (1 - b / 100)
        if x[L] <= level:
            return net(e, min(x[O], level - STOP_FILL * (level - x[L])))
        peak = max(peak, x[H])
    return net(e, cs[-1][C])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True)
    ap.add_argument("--mayhem")
    args = ap.parse_args()
    coins = bs.load_history(Path(args.calls), Path(args.grad), load_sol(args.sol_prices)) + bs.load_forward(Path(args.forward))
    rows = [("hold, sell at 300 s (the bot now)", "dud", 1e9, 0.0, 0.0)]
    rows += [(f"dud: at {a:.0f}s below {b:.2f}x entry, sell", "dud", a, b, 0.0)
             for a in (30.0, 60.0, 120.0, 180.0) for b in (0.7, 0.85, 1.0)]
    rows += [(f"runner: >= {a:.1f}x at 300s, trail {b:.0f}%, max {c:.0f} min", "runner", a, b, c)
             for a in (1.3, 2.0, 3.0) for b in (20.0, 35.0, 50.0) for c in (30.0, 120.0)]
    for label, mode, a, b, c in rows:
        cells = []
        for p in ("H1", "H2", "F"):
            xs = [r for coin in coins if coin.period == p and (r := trade(coin, mode, a, b, c)) is not None]
            cells.append(f"{p} {statistics.mean(xs):+6.1f}±{statistics.stdev(xs) / len(xs) ** .5:4.1f}")
        print(f"{label:44} " + " | ".join(cells), flush=True)


if __name__ == "__main__":
    main()
