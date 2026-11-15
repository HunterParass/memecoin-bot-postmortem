# The quant round's exam, round 1 (Nov 15 2026, ~06:33 UTC; Ideas #404)

The plan in `EXAM_PLAN.md` was fixed and committed (c20e5d8, 05:49 UTC) before any holdout day was scored. Twelve
frozen finalists from seven agents were each scored once on the holdout: trigger days Sep 14 - Oct 6, 19 days with
data. Full output: `EXAM_ROUND1.log`, `EXAM_RESULTS_20261115_0633.json`.

## The verdict: nothing passes, and nothing makes money on the hidden weeks

- **No finalist passed.** The bar was the day bootstrap's P(mean <= 0) under 0.05/30, with the mean above zero
  without the top 1%. Every finalist's holdout mean is below zero.
- **The owner's goal of +3% a trade is not met by any rule.**
- **The hidden weeks were a hard stretch.** Today's rule lost -6.08% a buy there: weeks -14.9, -12.2, -1.7, +7.3,
  against -1.71% on discovery.
- **The new rules lost much less than today's rule.** The column "against today's rule" pairs each finalist with
  today's rule day by day: a buy it skipped counts 0. For a filter, that is the gain on the same coins. A strategy
  trades mostly other coins, so for it the column says little more than "lost that much less than today's rule's
  -6.08%". The filters' gains were +1.3 to +5.9 points; ml_grad_skip10 and tape_quiet_5s had intervals touching
  zero. No rule carries a profit.

| Finalist | Discovery mean a trade | Holdout mean a trade | Holdout, without the top 1% | Holdout weeks | Against today's rule (see above) |
|---|---|---|---|---|---|
| auditor: late_poll99 (the 5-s look at 99%) | +7.62% (601) | -0.61% (330) | -1.87% | +3.1 / -14.0 / +8.6 / -1.0 | +5.69 (+1.60 to +10.05) |
| strat-pool: late-curve-99 tp1.5, all hours | +3.58% (2,229) | -0.47% (1,399) | -1.53% | +4.6 / -3.7 / +0.6 / -2.3 | +4.55 (+0.22 to +9.18) |
| strat-pool: late-curve-99 tp1.7, day | +3.90% (1,724) | -1.52% (1,047) | -2.61% | +7.2 / -7.1 / +0.7 / -4.7 | +4.80 (+0.34 to +9.50) |
| strat-wild: wild_look_gbm | +6.16% (412) | -0.72% (448) | -3.99% | -8.0 / +5.7 / +2.4 / -15.0 | +6.57 (+1.62 to +11.72) |
| strat-wild: wild_knn_look | +9.09% (490) | -1.74% (617) | -4.62% | -5.7 / +1.8 / -5.3 / +3.4 | +5.01 (+1.16 to +9.17) |
| filter-ml: rule_quiet_frenzy | +2.07% (949) | -0.37% (567) | -4.29% | -1.0 / +1.2 / +1.2 / -7.1 | +5.91 (+1.84 to +10.45) |
| filter-ml: ml_grad_skip10 | +1.41% (1,392) | -3.93% (1,105) | -7.62% | | +2.70 (-0.38 to +5.94) |
| filter-tape: tape_quiet_5s | +0.79% (1,123) | -4.34% (949) | -8.22% | | +2.88 (-0.18 to +6.13) |
| strat-curve: late900 | +2.58% (216) | -3.17% (178) | -10.21% | | +5.83 (+2.70 to +9.23) |
| exits: dead_coin | -1.37% (1,547) | -4.82% (1,288) | -9.35% | | +1.26 (+0.49 to +2.10) |
| exits: dead_coin_pop_sale | +0.30% | -6.47% | -8.42% | | -0.40 |
| exits: dead_coin_sale_g30 | -0.06% | -6.41% | -7.62% | | -0.34 |
| **Today's rule (the baseline)** | -1.71% (1,547) | **-6.08% (1,288)** | -10.50% | -14.9 / -12.2 / -1.7 / +7.3 | |

Conservative pricing on the holdout (unpriced graduates at -100%, failed buys charged): late_poll99 -1.02%,
strat-pool tp1.7 -2.81%, strat-pool tp1.5 -1.55%.

## What it means

1. **Every big discovery number shrank to about zero or below on weeks no one tuned on.** The +3% to +9% a trade
   was mostly the search finding luck in five weeks of data. That held even for rules that passed every stress
   test, reproduced exactly in two or three independent builds, and showed no leak under audit. Passing those
   checks shows the code is right, not that the edge is real.
2. **The late-curve family is the most robust, and it still isn't a profit.** Its holdout weeks swing between
   +8.6% and -14.0% a trade on 50 to 100 trades a week: the noise is about as big as the edge it showed on
   discovery.
3. **The filters' gains hint at what matters.** The late-curve rules avoid the coins that never graduate. The
   quiet/frenzy filter skips the coins whose last minute looks thin or one-sided. Both cut losses in a bad market,
   but neither turns a bad market into a profit.
4. **The market changed after the data.** pump.fun's Oct 8 change lets the buyer who completes a curve go
   straight into the pool. The speed agent found that today far fewer curves stay open at 99% (3 of 11 in a
   37-minute sample, against 46% in the data). So even the late-curve rule's relative edge may not exist today.

## Next

- **Round 2.** It sits the finalists frozen before round 1 was scored: late-curve (2), replicator (1), pool-lp
  (2), skipped-coins (2) and strat-wild's wild_early_gbm (1). The agents still working (filter-crowd,
  copy-trade, the auditor) may add theirs. None of them has been told round 1's result. The bar stays 0.05/30.
- **The holdout's outcome files** were moved out of the data folder after the scoring.
- **Blinding.** Every day scored is before Oct 17, so nothing goes in EXPOSURE_LOG.
