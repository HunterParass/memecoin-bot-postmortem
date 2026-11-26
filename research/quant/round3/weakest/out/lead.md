# The lead taken apart: buy at 87.5% (and 90%) with today's 15 s look (wk_lead.py)

## By period

| variant | period | today's buys, mean | its buys, mean | gain a buy (90%) | lift a buy, random-skip p | skipped: n, mean, never-grad share | both buy: n, price paid (change) |
|---|---|---|---|---|---|---|---|
| L87.5_C15 | old | 4005, -2.72 | 3024, -1.50 | +1.59 (+0.51 to +2.65) | +1.22, 0.0370 | 1143, -9.74, 23% | 2862, -1.32 |
| L87.5_C15 | fresh | 919, +6.44 | 696, +7.24 | -0.96 (-2.67 to +0.66) | +0.80, 0.2514 | 247, +1.45, 17% | 672, -1.32 |
| L87.5_C15 | all 58 days | 4924, -1.01 | 3720, +0.14 | +1.12 (+0.15 to +2.07) | +1.15, 0.0260 | 1390, -7.75, 22% | 3534, -1.32 |
| L90_C15 | old | 4005, -2.72 | 2087, -3.47 | +0.92 (-0.61 to +2.39) | -0.75, 0.7656 | 2032, -4.43, 20% | 1973, -2.76 |
| L90_C15 | fresh | 919, +6.44 | 468, +10.35 | -1.17 (-4.23 to +2.01) | +3.91, 0.0465 | 474, -0.84, 19% | 445, -4.27 |
| L90_C15 | all 58 days | 4924, -1.01 | 2555, -0.94 | +0.53 (-0.88 to +1.89) | +0.07, 0.5032 | 2506, -3.75, 20% | 2418, -3.04 |

## By week (gain a buy over today's, and the lift a buy)

| week | today's buys | today's mean | L87.5_C15: gain / lift | L90_C15: gain / lift |
|---|---|---|---|---|
| 2026-08-10 | 551 | -2.06 | +2.66 / +2.84 | -0.47 / -2.81 |
| 2026-08-17 | 595 | -0.66 | -0.19 / -0.55 | +0.23 / -0.24 |
| 2026-08-24 | 578 | -1.02 | +1.41 / +1.53 | -0.79 / -2.88 |
| 2026-08-31 | 267 | -2.73 | +1.10 / +0.66 | +3.72 / +4.54 |
| 2026-09-07 | 187 | +3.31 | +0.67 / +1.86 | -4.77 / -6.22 |
| 2026-09-14 | 299 | -9.11 | +6.63 / +5.74 | +7.41 / +5.98 |
| 2026-09-21 | 629 | -11.26 | +1.75 / -1.36 | +4.22 / -2.21 |
| 2026-09-28 | 636 | -0.72 | +0.34 / +0.24 | -0.19 / -0.85 |
| 2026-10-05 | 756 | +6.70 | +0.02 / +2.00 | -2.30 / +1.36 |
| 2026-10-12 | 426 | +5.73 | -0.94 / +0.72 | +0.15 / +6.99 |

## With the plain g+300 sale (the hybrid's clock sale, not the agent-timed one)

Today: 4924 buys at -1.52.

| variant | gain a buy (90%) | old 48 / fresh 10 | lift a buy, random-skip p |
|---|---|---|---|
| L87.5_C15 | +1.27 (+0.31 to +2.21), 9/10 weeks | +1.73 / -0.77 | +1.19, 0.0205 |
| L90_C15 | +0.84 (-0.56 to +2.20), 6/10 weeks | +1.19 / -0.70 | +0.20, 0.4598 |

## The registered level test's measure, with today's buys at -5.0% a buy

Shifted by -2.28 points, on the old 48 days today's rule made -5.00% a buy, 0.219 buys a trigger. A rule that keeps a share of those buys at random, read on the registered level test's measure (its minus today's, points a trigger, 28-day windows, the 95% day-resampled interval with Bonferroni for two levels):

| share kept at random | mean difference a trigger | share of 28-day windows whose lower end is above 0 (a false WIN) |
|---|---|---|
| 80% | +0.222 | 32% |
| 75% | +0.267 | 32% |
| 70% | +0.331 | 36% |
| 50% | +0.549 | 57% |
