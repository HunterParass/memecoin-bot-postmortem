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

## RESULTS (added Oct 13, after the run; nothing above was changed)

Commands: `python research/leads_validation_study.py --set ALL --data data/fresh_oct13 --w2 data/nongrad/watch29`
and `python research/agent_sale_validation.py --data data/fresh_oct13`. F1: 244 graduations Oct 12 01:51 - Oct 13
00:37 UTC (0.95 days); the rule buys 98, 95 of them held at graduation (3 sold on the curve by the time stop: F1 is
pump.fun's graduated list, so it holds only coins that graduated). The hybrid sold 45 at g+32 and held 53.

| Lead | F1 | S24 | Pooled 90% | Verdict (the rule above) |
|---|---|---|---|---|
| L3 agent-timed sale | +1.06 [+0.24, +1.94] (53 held coins, the agent found on all 53) | no tapes | F1's | **CONFIRMED: on in paper** |
| L1 judge at 15 s | +3.0 [+0.4, +5.8] (95) | -0.9 [-7.0, +4.4] (137) | +0.7 [-3.2, +3.9] | **INCONCLUSIVE: keep measuring** (the amendment) |
| L1 (20 s, 1.1x), not decided | +2.3 | -2.9 | -1.0 [-4.2, +1.7] | would be inconclusive |
| L1 (30 s, 1.2x), not decided | -1.2 | +1.2 | +0.4 [-1.6, +2.4] | would be rejected |
| L1 (30 s, 1.3x), not decided | -2.1 | +0.3 | -0.5 [-3.8, +2.6] | would be rejected |
| L2 (a) 5x take-profit | fired on 0 | - | - | **not enough coins** |
| L2 (b) 3x-armed 40% trail | fired on 1 (UZICAT, +26 points on it) | - | - | **not enough coins** |
| L4 night (00-06 UTC) | 9 graduates +10.8% vs 86 +29.9% (-19.1 points) | - | - | reported, not decided |

Points of the stake a graduate, before costs (L3 costs the same: one sale either way). L3 in detail: it sold on the
agent's buy on 46 coins (a median 2.2 s after the buy) and at the 306 s deadline on 7; a coin it sells +1.96 [+0.39,
+3.61] points (+1.26% of the sale), better on 31 of 53; with only pool_of's own pick of the agent (52 coins) +1.02
[+0.19, +1.92]. L1 split on S24: the home PC's shadow coins +2.4, the live watches' -7.8: the 15 s look helps on some
days and hurts on others, the same pattern as the October grid.

**W2** (the live watch, Oct 13 00:36-01:59 UTC, 83 minutes before the container restart): 3 buys, 2 graduated (67%
[Wilson 95% 21%, 94%]); with the small-buy skip 2 of 2. Too few to read alone. Pooled with the 55 earlier watch buys
(separate line): 48 of 58 graduated, **82.8% [71.1%, 90.4%]**, under the ~85-88% break-even with an interval that
covers it. Night on the pooled watches: 17 of 22 (77.3%) vs day 31 of 36 (86.1%).

**Health (descriptive).** The graduates did better on F1 than on Oct 4-7: mean +28.1% a graduate vs +17.0%
(median +10.6% vs +8.1%; without the best 2 coins +23.4% vs +13.6%), 2x+ at the sale 6.3% vs 7.0%, 3x+ 3.2% vs
2.0%. The early slide was gentler: the median coin at g+30 was 1.126x the graduation price (Oct: 1.016x) and at g+300
1.035x (0.958x), so the hybrid held more coins (56% vs 32%). Fewer coins: 103 graduates a day the rule buys vs 137.
So the graduates' side of the edge held up; the side that decides it, the graduation share, is only measured on the
watches (82.8%, not enough to call).

**The platform (read on chain and on the web Oct 13).** BOOST unchanged: still on (buyback 50% of fees), the agent
still buys every ~12.0 s and each coin still gets 17.58 SOL. pump.fun upgraded its fee program on Oct 12 17:40 UTC
without notice (the curve and PumpSwap programs unchanged); Mayhem coins (no buyback) 26% of launches; recurring
users -35% since Oct 10, PumpSwap fees -22%. The bot now checks the three programs' deploy slots every hour and
alerts once when one changes (c4e8dab).
