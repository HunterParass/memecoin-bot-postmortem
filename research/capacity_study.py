"""How much money can BOOST put to work? (Oct 10, the user's question; Ideas #292)

"If there was a million dollars in our account it doesn't benefit us because of the size of the coins." Right: a
trade's own price impact grows with its size, and the curve is nearly full when we buy. This works it out from the
pump.fun curve's exact constant-product math and the pool's depth, at the sizes the bot could trade:

  1. room: at 85% / 89% / 95% of the graduation price the curve holds 106 / 108.5 / 112.1 SOL of virtual SOL, so only
     9.0 / 6.5 / 2.9 SOL of buying is left before the coin graduates (115.0 SOL): a buy of a few SOL completes the
     curve itself
  2. the round-trip cost of a trade of X SOL, exact: the average buy price on the curve over its pre-trade price, and
     the average sale price in the pool (~90 SOL of depth after the slide) under its pre-trade price
  3. profit a trade X * (E - cost(X)) at an edge of E a trade at small size, its best size, and the bankroll at which
     the bot's 5%-a-trade sizing reaches it (memebot/portfolio/capacity.py uses the linear version of 2)

  python research/capacity_study.py

Results (Oct 10):
  The exact round trip costs ~2.0% of the trade per SOL (0.05 SOL: 0.1%, 1 SOL: 2.0%, 2 SOL: 4.0%, 5 SOL: 9.8%), the
  linear rule within 0.4 points up to 5 SOL. Best trade: 0.49 / 0.98 / 1.48 / 2.46 SOL at a 2 / 4 /
  6 / 10% edge; the bankroll for it at 5% a trade 10 / 20 / 30 / 49 SOL. At 70 trades a day the strategy can make
  ~0.3 / 1.4 / 3.1 / 8.6 SOL a day at most, whatever the bankroll: a million dollars (~8,700 SOL) would put ~435 SOL
  into each trade, many times the ~6.5 SOL the curve has left.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import PUMP_COMPLETE_VIRTUAL_SOL  # noqa: E402
from memebot.portfolio import capacity  # noqa: E402

FEE = 0.0125


def curve_room(frac: float) -> tuple[float, float]:
    v = math.sqrt(frac) * PUMP_COMPLETE_VIRTUAL_SOL
    return v, PUMP_COMPLETE_VIRTUAL_SOL - v


def round_trip_cost(x: float, frac: float = capacity.BUY_FRAC, pool: float = capacity.POOL_DEPTH_SOL) -> float:
    """Exact constant product, fees left out (they are the same share at any size)."""
    v, room = curve_room(frac)
    if x * (1 - FEE) >= room:
        return float("nan")                     # the buy would complete the curve itself
    buy = x * (1 - FEE) / v                     # average price paid over the pre-trade price, minus 1
    sell = 1 - 1 / (1 + x / pool)               # average price received under the pre-trade price
    return buy + sell


def main() -> None:
    print("== room left on the curve when the bot buys")
    for f in (0.85, 0.89, 0.95):
        v, room = curve_room(f)
        print(f"   at {f:.0%} of the graduation price: {v:.1f} SOL virtual, {room:.1f} SOL of buying left")
    print("\n== a trade's own round-trip price impact (exact vs the linear rule the bot uses)")
    for x in (0.05, 0.25, 0.5, 1, 2, 3, 5):
        print(f"   {x:>5} SOL: exact {round_trip_cost(x) * 100:5.2f}%, linear {capacity.impact_per_sol() * x * 100:5.2f}%")
    print("\n== best size and the bankroll for it (the bot's 5% a trade), 70 trades a day")
    for e in (2, 4, 6, 10):
        best = capacity.optimal_size_sol(e)
        per = capacity.profit_per_trade_sol(best, e)
        print(f"   edge {e:>2}%: best {best:.2f} SOL a trade, bankroll {best / 0.05:5.1f} SOL, {per:.4f} SOL a trade, "
              f"{70 * per:.2f} SOL a day; no profit past {2 * best:.2f} SOL")
    sol_usd = 115.0
    million = 1_000_000 / sol_usd
    print(f"\n== a million dollars ({million:,.0f} SOL at ${sol_usd:.0f}): 5% a trade is {million * 0.05:,.0f} SOL, "
          f"against {curve_room(0.89)[1]:.1f} SOL of curve left at 89%")


if __name__ == "__main__":
    main()
