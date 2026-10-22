"""Does a faster pool poll pay at the BOOST sales? (Oct 22, the tenth outside review's Part B, idea 2; the eleventh)

QUESTION
The bot's two sales of a graduate both start from its pool poll, every exits.fast_price_interval_s (2 s): the ~300 s
sale goes on the buyback agent's next buy (Ideas #263), seen as a fall in the mint's supply; the g+30 hybrid (#265)
calls the coin at the first poll from 30 s and sells it at once if it's under 1.1x (timing that sale to the agent too
was #312, not adopted). The agent's buy lifts the price ~1.9% for ~3 s, so a buy seen up to 2 s late leaves part of
the lift behind; a hybrid call up to 2 s late sells a sliding coin lower. The outside review proposed polling every
0.5 s in the two windows. research/margin_study.py (Oct 7) compared 1 s and 2 s polls side by side (+0.84 vs +0.58
pts at 1 s to landing) but never paired them or tried the live path's 1.5-2.5 s.

METHOD
- margin_study.py's own tapes, pool rebuild and sale pricing: 55 complete trade tapes of Oct 4-6 (exploratory data,
  before every registered window). No downloads.
- The ~300 s sale: the sale time T swept over 285-315 s every 0.5 s (margin_study's sweep); the first agent buy from
  T - 6 s within 14 s; a poll every `poll` s sees it a uniform 0-`poll` s late; the sale lands `lat` s after that.
- The hybrid's sale alone (hybrid_sale): the coins under 1.1x at exactly 30 s, sold `lat` s after the first poll.
- The whole hybrid exit (hybrid_policy, the eleventh review: the sale alone fixed the call at 30 s, but a faster read
  can call a coin differently): every graduate; each poll's first read from 30 s makes the call on the price it sees,
  sells under 1.1x or holds to the ~300 s agent-timed sale (the same draw for both polls). 200 draws a coin.
- Each faster poll is paired with today's 2 s poll on the same draw (u x poll against u x 2), so only the poll
  differs. Points of the stake (our 0.053 SOL buy's tokens, sold into the rebuilt pool); 95% CI resampling coins.
  Graduates only (the tapes are of graduates; a never-graduate isn't sold into the pool).

RESULT (Oct 22): nothing to gain. Points of the stake, faster poll minus today's 2 s:
- near 300 s: lands 1.5 s after it's seen, 0.5 s polls +0.19 [-0.19, +0.68], 1 s +0.09 [-0.19, +0.43]; 2.0 s: +0.07
  [-0.31, +0.50] / -0.03; 2.5 s: -0.10 [-0.39, +0.18] / -0.02. The lift fades over ~3 s (+1.28% 0-1 s after the buy,
  +1.13% 1-2 s, +0.81% 2-3 s), and with 1.5 s+ between seeing the buy and landing, a buy seen up to 1.5 s sooner lands
  on nearly the same part of it; margin_study's +0.84 vs +0.58 was at 1 s to landing, which the live path (two
  balance reads, /build, simulation, send: ~1.5-2.5 s) doesn't reach.
- the hybrid's sale alone, on the 38 coins under 1.1x at 30 s: +0.26 [-0.18, +0.77] / +0.24 at 1.5 s, +0.59 / +0.50 at
  2.0 s, +0.72 [-0.11, +1.79] / +0.41 at 2.5 s (0.5 s / 1 s polls).
- the whole hybrid exit, every graduate: -0.02 [-1.36, +1.27] / +0.13 at 1.5 s, +0.25 [-1.23, +1.66] / +0.27 at 2.0 s,
  +0.20 [-1.37, +1.68] / +0.04 at 2.5 s. A 0.5 s read calls ~5% of draws differently, mostly selling a coin the 2 s
  read holds (381 of 11,000 against 150 the other way): a coin rising through 1.1x between 30 and 32 s, which the
  later read keeps, and those are worth what the earlier sales gain.
- So the poll stays at 2 s. A 0.5 s burst around g+30 was built on the sale-alone result (bdd19b5) and taken out
  again on the whole exit's. The lever is the time from deciding to landing, measured only by the first live stage.

Run: python research/poll_speed_study.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from margin_study import (GRAD_PRICE_SOL, TRADE_SOL, boot, ci, first_agent_after, gain, load_all,  # noqa: E402
                          our_tokens, price_at, sale_at)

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


def hybrid_policy(coins: list[dict], poll: float, lat: float) -> list[list[float]]:
    """Per graduate: the whole g+30 exit on `poll` s polls minus on 2 s polls (points of the stake). Each poll's first
    read from 30 s makes the call on the price it sees: under 1.1x it sells (landing `lat` s later), else the coin is
    held to the ~300 s sale on the agent's next buy (the same draw for both). A faster read can flip the call either
    way (the eleventh review: hybrid_sale fixed the call at exactly 30 s)."""
    rnd = random.Random(31)
    tok = our_tokens()
    out = []
    for c in coins:
        v = []
        for _ in range(200):
            u, w = rnd.random(), rnd.random()
            a = first_agent_after(c, 294.0, 14.0)
            held_at = (a + w * 2.0 + lat) if a is not None else 306.0 + lat

            def value(p: float) -> float:
                seen = HYBRID_AT + u * p
                at = seen + lat if price_at(c, seen) < HYBRID_X * GRAD_PRICE_SOL else held_at
                return sale_at(c, at, tok)
            v.append((value(poll) - value(2.0)) / TRADE_SOL)
        out.append(v)
    return out


def flips(coins: list[dict], poll: float) -> tuple[int, int]:
    """How many of 200 draws a coin the faster read calls differently from the 2 s read (sell -> hold, hold -> sell)."""
    rnd = random.Random(31)
    s2h = h2s = 0
    for c in coins:
        for _ in range(200):
            u = rnd.random()
            rnd.random()
            fast = price_at(c, HYBRID_AT + u * poll) < HYBRID_X * GRAD_PRICE_SOL
            slow = price_at(c, HYBRID_AT + u * 2.0) < HYBRID_X * GRAD_PRICE_SOL
            s2h += fast and not slow
            h2s += slow and not fast
    return s2h, h2s


def main() -> None:
    coins = load_all()
    print(f"{len(coins)} coins (Oct 4-6 tapes)")
    for name, fn in (("the ~300 s sale on the agent's buy", agent_sale), ("the g+30 hybrid's sale", hybrid_sale)):
        n = len(fn(coins, 2.0, 1.5)) if fn is agent_sale else sum(1 for v in fn(coins, 2.0, 1.5) if v)
        print(f"\n== {name} ({n} coins): a faster poll against today's 2 s, paired (pts of the stake)")
        for lat in LATS:
            row = [f"{poll:.1f} s polls {ci(boot(fn(coins, poll, lat)))}" for poll in POLLS]
            print(f"   lands {lat:.1f} s after the poll: " + "; ".join(row))
    print(f"\n== the whole g+30 exit, every graduate ({len(coins)}): the call on the faster read, then its sale or "
          "the hold")
    for lat in LATS:
        row = [f"{poll:.1f} s polls {ci(boot(hybrid_policy(coins, poll, lat)))}" for poll in POLLS]
        print(f"   lands {lat:.1f} s after the poll: " + "; ".join(row))
    for poll in POLLS:
        a, b = flips(coins, poll)
        print(f"   {poll:.1f} s polls change the call on {a + b} of {200 * len(coins)} draws: sells where 2 s holds "
              f"{a}, holds where 2 s sells {b}")


if __name__ == "__main__":
    main()
