"""How much a faster pool poll adds to the agent-timed sales (Oct 22, the tenth outside review's Part B, idea 2)

QUESTION
The bot's two sales of a graduate both start from its pool poll, every exits.fast_price_interval_s (2 s): the ~300 s
sale goes on the buyback agent's next buy (Ideas #263), seen as a fall in the mint's supply; the g+30 hybrid (#265)
sells a coin under 1.1x at the first poll from 30 s (at once: timing it to the agent too was #312, not adopted). The
agent's buy lifts the price ~1.9% for ~3 s, so a buy seen up to 2 s late leaves part of the lift behind; a hybrid call
up to 2 s late sells a sliding coin lower. The outside review proposed polling every 0.5 s in the two windows. research/margin_study.py (Oct 7) compared 1 s and 2 s polls
side by side (+0.84 vs +0.58 pts at 1 s to landing) but never paired them or tried the live path's 1.5-2.5 s.

METHOD
- margin_study.py's own tapes, pool rebuild and sale pricing: 55 complete trade tapes of Oct 4-6 (exploratory data,
  before every registered window). No downloads.
- The ~300 s sale: the sale time T swept over 285-315 s every 0.5 s (margin_study's sweep); the first agent buy from
  T - 6 s within 14 s; a poll every `poll` s sees it a uniform 0-`poll` s late; the sale lands `lat` s after that.
- The g+30 hybrid: the coins under 1.1x the graduation price at 30 s (the ones it sells); the first poll from 30 s comes
  a uniform 0-`poll` s later, the sale lands `lat` s after that; 200 draws a coin.
- Each faster poll is paired with today's 2 s poll on the same draw (u x poll against u x 2), so only the poll
  differs.
- Points of the stake (our 0.053 SOL buy's tokens, sold into the rebuilt pool); 95% CI resampling coins. Graduates
  only (the tapes are of graduates; a never-graduate isn't sold into the pool).

RESULT (Oct 22): nothing to gain at the live path's latency. Points of the stake, faster poll minus today's 2 s:
- near 300 s: lands 1.5 s after it's seen, 0.5 s polls +0.19 [-0.19, +0.68], 1 s +0.09 [-0.19, +0.43]; 2.0 s: +0.07
  [-0.31, +0.50] / -0.03; 2.5 s: -0.10 [-0.39, +0.18] / -0.02.
- the g+30 hybrid's sale: HYBRID_RESULT
- Why: the lift fades over ~3 s (+1.28% 0-1 s after the buy, +1.13% 1-2 s, +0.81% 2-3 s, margin_study.py), and with
  1.5 s+ between seeing the buy and landing, a buy seen up to 1.5 s sooner lands on nearly the same part of it.
  margin_study's +0.84 vs +0.58 (1 s vs 2 s polls) was at 1 s to landing, which the live path (two balance reads,
  /build, simulation, send: ~1.5-2.5 s) doesn't reach.
- Not built: exits.fast_price_interval_s stays 2 s. The lever is the time from deciding to landing, not the poll:
  measured only by the live pilot (EDGE_TEST.md, the first live stage); reading the balances before the sale time
  (margin_study's note) is the cheap part of it.

Run: python research/poll_speed_study.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from margin_study import GRAD_PRICE_SOL, boot, ci, first_agent_after, gain, load_all, price_at  # noqa: E402

POLLS = (0.5, 1.0)
LATS = (1.5, 2.0, 2.5)
HYBRID_AT, HYBRID_X = 30.0, 1.1


def agent_sale(coins: list[dict], poll: float, lat: float) -> list[list[float]]:
    """Per coin: (points of the stake) a sale on the agent buy seen by `poll` s polls minus one seen by 2 s polls."""
    rnd = random.Random(23)
    out = []
    for c in coins:
        v = []
        T = 285.0
        while T <= 315.0:
            a = first_agent_after(c, T - 6.0, 14.0)
            if a is not None:
                u = rnd.random()                      # the same phase of the poll's cycle for both
                v.append(gain(c, a + u * poll + lat, a + u * 2.0 + lat)[1])
            T += 0.5
        out.append(v)
    return out


def hybrid_sale(coins: list[dict], poll: float, lat: float) -> list[list[float]]:
    """Per coin the hybrid sells: its g+30 sale on `poll` s polls minus on 2 s polls (points of the stake)."""
    rnd = random.Random(29)
    out = []
    for c in coins:
        if price_at(c, HYBRID_AT) >= HYBRID_X * GRAD_PRICE_SOL:
            continue                                  # held to the ~300 s sale
        v = []
        for _ in range(200):
            u = rnd.random()
            v.append(gain(c, HYBRID_AT + u * poll + lat, HYBRID_AT + u * 2.0 + lat)[1])
        out.append(v)
    return out


def main() -> None:
    coins = load_all()
    print(f"{len(coins)} coins (Oct 4-6 tapes)")
    for name, fn in (("the ~300 s sale on the agent's buy", agent_sale), ("the g+30 hybrid's sale", hybrid_sale)):
        n = len(fn(coins, 2.0, 1.5)) if fn is agent_sale else sum(1 for v in fn(coins, 2.0, 1.5) if v)
        print(f"\n== {name} ({n} coins): a faster poll against today's 2 s, paired (pts of the stake)")
        for lat in LATS:
            row = [f"{poll:.1f} s polls {ci(boot(fn(coins, poll, lat)))}" for poll in POLLS]
            print(f"   lands {lat:.1f} s after the poll: " + "; ".join(row))


if __name__ == "__main__":
    main()
