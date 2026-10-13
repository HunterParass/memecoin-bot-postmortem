# Four open leads on untouched data, and the edge's health in mid-October (pre-registered Oct 13, Ideas #310)

Written and committed before any data below was downloaded or any result computed. Nothing here may be re-tuned
after the results are seen; anything added later is marked as added.

## Why

Four exit and timing tweaks looked good on the October sets they were found on and were left "measuring" on the home
PC's own trades: together they could be worth several points a trade, about the size of the whole edge. The home PC
can't be updated or read for ~4 days, so they are tested here on data none of them was found on. The same data also
answers whether the edge is holding up: the graduation share of the rule's buys and the graduates' result today.

## Data

- **F1, fresh (primary):** every coin that graduated in the ~24 h before the download (pump.fun's graduated list, as
  far back as it reaches), standard SOL-paired BOOST coins the rule can buy (60 s+ on the curve, not Mayhem, not a
  one-buy launch, SOL quote), 1-second candles from 120 s before graduation to 420 s after, the pool's trades from
  g+285 to g+312 s for the rule's buys (to see the buyback agent's buys), saved under data/fresh_oct13/. The rule:
  the bot's full V4 (research/longwin_study.run, nominal graduation price, the +15 s look, fill 7 s after the look).
- **S24 (secondary, where its prices allow):** the 198 graduates of research/runner_study.py (the home PC's shadow
  book Sept 25 - Oct 2, the live watches Oct 6-11). Its shadow coins' 1-second prices have gaps between anchors, so
  only exits that need the price at a few fixed times can be read on them (the hybrid timings); the watch coins'
  candles are complete.
- **W2, a live watch (graduation share):** research/nongrad_study.py's watch for as long as the session allows today,
  the rule's buys resolved after; pooled with the 55 earlier watch buys only as a separate line.

## The leads (as their Ideas entries define them) and the comparison

All against today's exit, the hybrid: at g+30 s sell unless at 1.1x+ the nominal graduation price, else sell at g+300
(research/stop_loss_study.exit_of; the g+30 decision filled at g+32, a later sale at its 1-second close). A trigger is
read on 1-second closes and fills at the close 2 s later. Points of the stake a graduate, before costs (the costs are
the same for every variant, except where noted).

- **L1 hybrid timing (#283):** judge at 15 s instead of 30 s (bar 1.1x). Secondary, from the same grid, reported not
  decided: (20 s, 1.1x), (30 s, 1.2x), (30 s, 1.3x).
- **L2 spike exits (#281), on top of the hybrid:** (a) sell at a 1-second close of 5x the entry or more; (b) once a
  close reaches 3x the entry, sell on a close 40% under the highest close since, or at 5x. Only while the hybrid still
  holds the coin (it has passed its 30 s look); never past the 300 s sale.
- **L3 agent-timed sale (#263):** a coin the hybrid holds to the 300 s sale is sold instead at the first buy of the
  buyback agent at or after g+294 s, filled at the first pool trade 2 s or more after it (the bot reads the pool every
  2 s), at the latest at g+306 s; the agent is the wallet that buys every ~12 s from graduation (research/flow_study
  identification). Read on F1's tapes only (none of the 55 tapes it was found on).
- **L4 night (#285):** the rule's buys whose fill is 00:00-05:59 UTC against the rest: the graduation share on W2 and
  the result a graduate on F1. Its adoption rule needs 10+ new nights, which one day can't give: reported, not
  decided.

## Statistics and verdicts (fixed now)

- For L1-L3, the change a graduate against the hybrid, with a bootstrap 90% interval (coins resampled, 5,000 times,
  seed 1), on F1 and, for L1, on S24.
- **CONFIRMED (switch on in paper):** the mean change is above 0 on F1 AND on S24 where measurable, AND the 90%
  interval of F1 and S24 pooled is above 0.
- **CONSISTENT (keep measuring):** above 0 on both, the pooled interval crosses 0.
- **REJECTED:** at or below 0 on F1.
- L2 fires on few coins; with fewer than 5 coins fired on F1 it is "not enough coins", whatever the sign.
- ADDED Oct 13, before any F1 data existed (the validator found the gap): above 0 on F1 but at or below 0 on S24 is
  **INCONCLUSIVE (keep measuring, don't switch on)**.

## The health check (descriptive, no verdict)

On F1 with today's exit: the result a graduate (mean, median, without the best 2 coins), the share 2x+ / 3x+ at the
sale, the median price at g+30 and g+300 over the graduation price, the coins a day the rule buys; next to the same
numbers on the Oct 4-7 sets with identical code. On W2: the graduation share of the rule's buys with a Wilson 95%
interval, against the ~85-88% break-even (research/LIVE_READINESS.md).
