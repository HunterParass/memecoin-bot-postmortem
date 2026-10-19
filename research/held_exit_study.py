"""Protect the coins the hybrid holds? A "protect the gain" rule for the graduates held past g+30 (Oct 19, Ideas #322)

QUESTION
The 30 s hybrid (#265) holds a graduate whose price at g+30 is 1.1x+ the graduation price and sells it ~300 s after
graduation. On the home PC's own coins (Oct 2-14, Ideas #321) those held coins are the whole profit (402 of 1,167
buys, +43.6% a trade, +17,526 points), but 37 of them pumped and then dumped 50%+ before the sale (-2,819 points). Can
a rule that sells a held coin on the way down save more on those than it gives up on the 160 that made 50%+? Oct 7's
exit study (research/exit_edge_study.py) found trailing stops lost against the plain 300 s sale ("graduates' dips
come back"); this asks the narrower question for the coins the hybrid keeps, judged against the hybrid itself.

PRE-REGISTERED (written before any number below was computed)
- Coins: the bot's buy rule on 1-second candles (research/longwin_study.run, V4: the nominal graduation price, the
  +15 s look, fill 7 s later), graduates sold at g+300 (not the 2 h time stop), HELD by the hybrid: the close at g+30
  is 1.1x+ GRAD_PRICE_SOL. TRAIN = the October sets in data/longwin (cliff, cliff_oct6, cliff_oct7: Oct 4-6, the
  sets Oct 7's study used); TEST = data/fresh_oct13 (every BOOST graduation of the ~24 h to Oct 13, not used for
  any exit question). [Corrected Oct 19, a second outside review: it was used for exit questions. Oct 13's leads
  (research/LEADS_OCT13.md) read the agent-timed sale on the same 53 held coins and the hybrid's other variants there.
  None of those asked about selling a held coin on the way down, and the variants here were picked on TRAIN alone,
  but TEST was not untouched.]
- BASE: the hybrid as the bot runs it: hold, sell at the close of g+300+2 s.
- Variants, armed from g+30 to g+300, decided on each 1-second close (the bot reads prices every ~2 s), filled at
  the close 2 s later (TICK_DELAY_S), else the base sale:
    P1  back under the graduation price (close < 1.0x GRAD_PRICE_SOL)
    P2  30% under the high since g+30 (closes)
    P3  50% under the high since g+30
    P4  under our buy price
- Measure: points of the stake a held coin, (variant sale - base sale) / our buy x 100 (gross: one sale either way,
  so the fees are about the same); its median; coins it saved (sold above a base sale under our buy) and winners it
  cut (a base sale 2x+ our buy sold under 1.5x).
- Decision: the variant with the best TRAIN mean difference (ties: the higher median) is the pick. It passes only if
  its TEST mean difference is above 0 with a 90% interval above 0 (coins resampled, 5,000 draws, seed 7). A pass puts
  it in the bot as a measured shadow line only; trading changes only if it holds again on our own coins' 1-second
  paths on the home PC (same measure, mean > 0 with its 90% interval > 0). The other variants on TEST: reported only.

  python research/held_exit_study.py

RESULTS (Oct 19, the first run; nothing above changed)
  TRAIN Oct 4-6: 90 held coins, the base sale +47.4% a coin (median +25.8%), 11 lost 50%+, 19 made 100%+.
  TEST Oct 12-13: 53 held coins, +49.1% (median +44.3%), 1 lost 50%+, 5 made 100%+.
    P1 under the graduation price   TRAIN -6.7 points a held coin (saved 20, cut 7 winners)  TEST -1.7 [-7.9, +4.7]
    P2 30% under the high           TRAIN -8.0 (saved 19, cut 5)                              TEST -2.2 [-9.8, +5.7]
    P3 50% under the high           TRAIN -6.2 (saved 11, cut 2)                              TEST -2.3 [-5.1, +0.4]
    P4 under our buy price          TRAIN -4.9 (saved 18, cut 3)                              TEST -2.9 [-7.8, +2.2]
  Every median 0 (most held coins never trigger). The pick, P4, fails on TEST. Real fills in a crash land under the
  1-second close this replay uses, so a live stop would do worse still.
ANSWER: no. Each rule saves some of the coins that dump, and sells more dips that come back; on both sets the held
  coins are worth more held. Same as Oct 7's study on the plain sale. Keep the hybrid as it is.
  What "no" means (second review, Oct 19): the pick failed the adoption bar. TEST's intervals all reach above 0,
  so harm isn't shown on TEST; it is on TRAIN (every variant below 0). Checked then: no held coin was dropped for
  candles that stop before g+302 (0 of 90 and 0 of 53; a dead pool's last price would stand, and none needed it), and
  no base sale read a close more than 10 s old. A confirmation, if this is asked again, needs coins no exit question
  has seen (the home PC's own paths).
"""

from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import longwin_study as lw  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

HYBRID_AT_S, HOLD_X, SALE_S, DELAY_S = 30.0, 1.1, 300.0, 2.0
VARIANTS = ("P1", "P2", "P3", "P4")
DRAWS, SEED = 5000, 7
TRAIN_SETS = ["data/cliff", "data/cliff_oct6", "data/cliff_oct7"]
TEST_SETS = ["data/fresh_oct13"]


def held_trades(sets: list[str], longwin_dir: str) -> list[tuple]:
    """(coin, entry price) for each graduate the rule buys and the hybrid holds past g+30."""
    _, old = lw.selection([str(ROOT / s) for s in sets])
    out = []
    for c in lw.load(ROOT / longwin_dir, old):
        r = lw.run(c, den="nominal")
        if not r.get("trade") or r.get("time_stop"):
            continue
        seen = c.at(c.g + HYBRID_AT_S)
        e = c.at(r["fill_t"])
        if seen is None or not e or seen < HOLD_X * GRAD_PRICE_SOL:
            continue
        if c.ts[-1] < c.g + SALE_S + DELAY_S:
            continue                                  # the candles don't reach the sale
        out.append((c, e))
    return out


def sale(c, e: float, variant: str | None) -> float:
    """The sale price under `variant` (None: the base sale at g+300+2)."""
    base = c.at(c.g + SALE_S + DELAY_S)
    if variant is None:
        return base
    i = lw.bisect.bisect_left(c.ts, c.g + HYBRID_AT_S)
    hi = 0.0
    for t, _h, _l, close in c.cs[i:]:
        if t >= c.g + SALE_S:
            break
        hi = max(hi, close)
        fire = (close < GRAD_PRICE_SOL if variant == "P1" else close < 0.7 * hi if variant == "P2"
                else close < 0.5 * hi if variant == "P3" else close < e)
        if fire:
            return c.at(t + DELAY_S) or close
    return base


def measure(trades: list[tuple], variant: str) -> dict:
    diffs, saved, cut = [], 0, 0
    for c, e in trades:
        b, v = sale(c, e, None), sale(c, e, variant)
        diffs.append((v - b) / e * 100)
        saved += b < e and v > b
        cut += b >= 2 * e and v < 1.5 * e
    return {"mean": st.mean(diffs), "median": st.median(diffs), "diffs": diffs, "saved": saved, "cut": cut,
            "n": len(diffs)}


def ci(diffs: list[float]) -> tuple[float, float]:
    rng = random.Random(SEED)
    ms = sorted(st.mean(rng.choice(diffs) for _ in diffs) for _ in range(DRAWS))
    return ms[int(0.05 * DRAWS)], ms[int(0.95 * DRAWS) - 1]


def main() -> None:
    train = held_trades(TRAIN_SETS, "data/longwin")
    test = held_trades(TEST_SETS, "data/fresh_oct13/longwin")
    for name, trades in (("TRAIN Oct 4-6", train), ("TEST Oct 12-13", test)):
        base = [(sale(c, e, None) / e - 1) * 100 for c, e in trades]
        print(f"== {name}: {len(trades)} held coins; the base sale {st.mean(base):+.1f}% a coin (median "
              f"{st.median(base):+.1f}%), lost 50%+ {sum(b <= -50 for b in base)}, made 100%+ {sum(b >= 100 for b in base)}")
    res = {(n, v): measure(t, v) for n, t in (("train", train), ("test", test)) for v in VARIANTS}
    for v in VARIANTS:
        a, b = res[("train", v)], res[("test", v)]
        lo, hi = ci(b["diffs"])
        print(f"  {v}: TRAIN {a['mean']:+6.1f} points a held coin (median {a['median']:+5.1f}, saved {a['saved']}, cut "
              f"{a['cut']} winners) | TEST {b['mean']:+6.1f} [{lo:+.1f}, {hi:+.1f}] (median {b['median']:+5.1f}, "
              f"saved {b['saved']}, cut {b['cut']})")
    pick = max(VARIANTS, key=lambda v: (res[("train", v)]["mean"], res[("train", v)]["median"]))
    lo, hi = ci(res[("test", pick)]["diffs"])
    ok = res[("test", pick)]["mean"] > 0 and lo > 0
    print(f"PICK (best on TRAIN): {pick}; TEST {res[('test', pick)]['mean']:+.1f} [{lo:+.1f}, {hi:+.1f}] -> "
          + ("PASSES: measure it in the bot's shadow book, then on our own coins" if ok else "NO: keep the hybrid as it is"))


if __name__ == "__main__":
    main()
