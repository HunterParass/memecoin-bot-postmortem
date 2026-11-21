# The fresh-days test: the read (Nov 21 2026, ~22:55 UTC, scored once)

Oct 7 - 16 2026. These 10 days are before the blind, and no candidate was fitted or tuned on them. The run was
registered in `TEST.md` and committed (eeefaf4) before it. The full output is in
`score_fresh_2026-10-07_2026-10-16.log` and `.json`. k = 7, so the bar is P < 0.0071.

## The answer

**None of the seven holds. The three wallet-record filters worked backwards: they skipped the better coins.**

| candidate | what | result | holds? |
|---|---|---|---|
| today's rule (the base) | 681 buys | **+9.36% a buy** (90% +2.51 to +15.51), median +5.18%, without the top 1% +7.24% | no pass line |
| A (sudden-death score, full record) | skips 44% | lift **-11.34** (-16.98 to -4.78); kept buys -1.98% | no |
| B (A or farmer-held) | skips 54% | lift **-11.77** (-17.26 to -6.00); kept buys -2.41% | no |
| (e) (SD300's free version) | skips 35% | lift **-6.32** (-9.87 to -1.87); kept buys +3.04% | no |
| late_poll99 (L99) | 73 trades | +2.06% (-7.54 to +14.05), P(mean<=0) 0.35 | no |
| wild_early_gbm (E120) | 229 trades | -3.99% (-7.63 to -0.31) | no |
| instant_pool_pos | 386 trades | -6.82% (-10.77 to -2.75) | no |
| pool_scalp23 | 71 trades | -0.66% (-1.80 to -0.00) | no |

Reported beside, not judged. Oct 9 - 16 alone, after pump.fun's Oct 8 change:
- the base: +6.72% (511 buys);
- A: -10.84;
- B: -11.92;
- (e): -5.62;
- late_poll99: +11.65% on 50 trades.

## What it means

- **Today's rule made money on these 10 days.** It made +9.4% a buy, against -3.7% on the 48 old days and about
  -5% a trade since Oct 17 (test T's registered read). Its result swings with the stretch of market more than with
  anything a filter can see.
- **The filters' signal flipped.** On the old days, the coins A and B flag died suddenly more often. Here, the
  coins they flag did better than the coins they keep, by 11 points a buy. The interval is well below zero, so this
  isn't noise around zero. Who holds a coin at 85% meant something different after early October.
  - This matches the earlier signs: round 1's survivors faded after Sep 24; r2-stack's QF|TQ went the wrong way on
    F; r2-nevergrad's A was weak before Sep 14 and carried by two weeks.
- **SD300**, the live paper test of (e), now has a strong prior against it: -6.3 on these days. It stays as
  registered; its own read decides.
- **E120** lost here (-4.0%). **L99** was positive but far from proven (+2.1%, and +11.7% on Oct 9 - 16 on 50
  trades). L99's live paper test keeps running.
- **No reason now to pay for A's data** (the $49 plan) or to build the free all-trades feed for A and B: both
  failed hard here.

## Notes

- The data checked out: Oct 6 from this source matched the old data (the laptop's CHECK). The scorer reproduced
  every old-day number exactly in its dry run. On the fresh days the pools run on block times.
- The bar was fixed before the run. Nothing was re-run.
