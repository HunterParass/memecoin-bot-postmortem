# Added after the plan: the mechanism behind the cost

## 1. Which inputs point at the jackpots now

Spearman correlation of each feature with ret among the eligible graduates (old 2,345, fresh 591). A feature whose coefficient and correlation have the same sign pushes the score UP on the graduates that make more: those are the ones that make the skip cost.

- Correlation of the old and fresh columns across A's 87 features: -0.21. Features with |rho| >= 0.10: old 3, fresh 67.
- The A score's own correlation with graduates' ret: old +0.050 (in sample), fresh +0.423.

| feature | coef | rho old | rho fresh | coef x rho fresh |
|---|---|---|---|---|
| w_out_share | +0.019 | -0.004 | -0.396 | -0.007 |
| x_logn_b | -0.091 | -0.014 | -0.388 | +0.035 |
| x_smart_held | +0.122 | -0.053 | -0.387 | -0.047 |
| x_heavy_held | -0.032 | -0.007 | -0.386 | +0.013 |
| x_smart_b | -0.394 | -0.016 | -0.386 | +0.152 |
| w_churn | -0.344 | -0.014 | -0.385 | +0.133 |
| x_smart_n | -0.025 | -0.038 | -0.381 | +0.010 |
| x_known_b | -0.053 | -0.029 | -0.381 | +0.020 |
| x_top10_known | +0.187 | -0.004 | -0.378 | -0.071 |
| f_farm_held (B) | n/a | -0.058 | -0.376 | n/a |
| x_known_held | -0.275 | -0.040 | -0.375 | +0.103 |
| x_new_held | +0.275 | +0.040 | +0.375 | +0.103 |
| x_loser_b | +0.058 | +0.054 | -0.371 | -0.022 |
| x_top10_heavy | +0.045 | +0.005 | -0.371 | -0.017 |
| x_serialcr_n | +0.087 | -0.017 | -0.368 | -0.032 |
| x_heavy_b | +0.046 | -0.007 | -0.364 | -0.017 |

## 2. The score-return link among graduates, day by day

| day | source | buys | graduates | Spearman(A score, ret) | (e) score | A lift (frozen) | base mean |
|---|---|---|---|---|---|---|---|
| 2026-09-21 | old pack | 53 | 32 | +0.15 | +0.37 | +25.4 | -19.2 |
| 2026-09-22 | old pack | 53 | 29 | +0.26 | -0.04 | +23.7 | -26.1 |
| 2026-09-23 | old pack | 57 | 41 | -0.31 | -0.15 | +48.0 | -8.1 |
| 2026-09-24 | old pack | 62 | 48 | -0.24 | -0.26 | +11.5 | -21.1 |
| 2026-09-25 | old pack | 73 | 61 | -0.26 | -0.28 | +14.8 | -8.8 |
| 2026-09-26 | old pack | 64 | 52 | +0.01 | -0.02 | -2.0 | -9.3 |
| 2026-09-27 | old pack | 86 | 73 | -0.12 | -0.03 | +0.5 | -0.9 |
| 2026-09-28 | old pack | 97 | 88 | +0.03 | -0.14 | -2.2 | -6.3 |
| 2026-09-29 | old pack | 81 | 68 | +0.05 | +0.09 | +1.4 | -7.4 |
| 2026-09-30 | old pack | 93 | 81 | +0.30 | +0.25 | +0.8 | -2.3 |
| 2026-10-01 | old pack | 81 | 71 | -0.03 | +0.18 | +4.0 | +0.2 |
| 2026-10-04 | old pack | 117 | 99 | -0.04 | +0.02 | +4.1 | +5.2 |
| 2026-10-05 | old pack | 88 | 74 | +0.17 | +0.13 | +9.7 | -1.5 |
| 2026-10-06 | old pack | 92 | 80 | +0.14 | +0.22 | +14.2 | +15.7 |
| 2026-10-07 | fresh pack | 91 | 80 | +0.55 | +0.54 | -10.3 | +5.5 |
| 2026-10-08 | fresh pack | 79 | 70 | +0.26 | +0.07 | -16.4 | +30.9 |
| 2026-10-09 | fresh pack | 99 | 93 | +0.40 | +0.43 | -14.1 | +17.1 |
| 2026-10-10 | fresh pack | 57 | 47 | +0.20 | -0.00 | +2.8 | -2.3 |
| 2026-10-11 | fresh pack | 42 | 32 | +0.28 | -0.08 | +14.6 | -11.5 |
| 2026-10-12 | fresh pack | 80 | 66 | +0.46 | +0.39 | -11.7 | +8.9 |
| 2026-10-13 | fresh pack | 73 | 60 | +0.47 | +0.51 | -26.8 | +8.0 |
| 2026-10-14 | fresh pack | 66 | 65 | +0.67 | +0.65 | -35.7 | +22.7 |
| 2026-10-15 | fresh pack | 60 | 53 | +0.52 | +0.42 | -9.9 | +1.8 |
| 2026-10-16 | fresh pack | 34 | 25 | +0.23 | +0.49 | +10.7 | -16.0 |

Old weeks pooled for comparison: Spearman(A score, ret) among graduates by week, min / median / max: -0.13 / +0.08 / +0.16 (in sample).

## 3. What the skipped graduates were (A frozen)

| period | graduates | skipped / kept: median seconds from the decision to graduation | mean ret | share ret > +50% | ret's Spearman with time to graduation |
|---|---|---|---|---|---|
| old | 2345 | 104 / 109 | +17.7 / +10.8 | 17% / 10% | +0.15 |
| fresh | 591 | 140 / 128 | +44.4 / +7.1 | 39% / 10% | +0.06 |

The hybrid exit's branch (the shadow book's reason) among graduates:

| period | branch | share of skipped / kept graduates | mean ret skipped / kept |
|---|---|---|---|
| old | held to ~g+300 | 40% / 29% | +44.7 / +35.4 |
| old | other | 0% / 1% | +nan / +21.8 |
| old | sold at g+30 (under 1.1x) | 60% / 70% | +0.0 / +0.6 |
| fresh | held to ~g+300 | 74% / 28% | +58.3 / +34.3 |
| fresh | other | 0% / 1% | +nan / +19.4 |
| fresh | sold at g+30 (under 1.1x) | 26% / 70% | +3.8 / -4.1 |

## 4. The pool side by day: mechanism counts of the eligible graduates' pools, g .. g + 330 s (chain clock)

No price or return. If the fresh pack's pool data were built differently, a step at Oct 7 would show.

| day | pack | graduates | swaps (median) | buy share | the agent's buys / SOL (median) | other sellers (median) | SOL sold (median) | first swap after g (s, median) |
|---|---|---|---|---|---|---|---|---|
| 2026-09-21 | old | 32 | 826 | 0.55 | 26 / 15.7 | 275 | 187.8 | 1.5 |
| 2026-09-22 | old | 29 | 410 | 0.57 | 28 / 16.4 | 134 | 102.2 | 1.0 |
| 2026-09-23 | old | 41 | 1069 | 0.55 | 28 / 16.4 | 292 | 185.5 | 1.0 |
| 2026-09-24 | old | 48 | 1388 | 0.59 | 28 / 16.4 | 308 | 156.1 | 1.0 |
| 2026-09-25 | old | 61 | 1265 | 0.59 | 28 / 16.5 | 250 | 121.7 | 1.0 |
| 2026-09-26 | old | 52 | 860 | 0.58 | 28 / 16.3 | 208 | 119.4 | 1.0 |
| 2026-09-27 | old | 73 | 1048 | 0.59 | 28 / 16.5 | 210 | 141.0 | 0.8 |
| 2026-09-28 | old | 88 | 1180 | 0.66 | 28 / 16.5 | 288 | 136.2 | 0.0 |
| 2026-09-29 | old | 68 | 1422 | 0.65 | 28 / 16.4 | 323 | 152.6 | 1.0 |
| 2026-09-30 | old | 81 | 1497 | 0.65 | 28 / 16.4 | 348 | 153.1 | 1.0 |
| 2026-10-01 | old | 71 | 1422 | 0.65 | 28 / 16.3 | 292 | 149.4 | 1.0 |
| 2026-10-04 | old | 99 | 1900 | 0.69 | 28 / 16.5 | 388 | 178.8 | 1.0 |
| 2026-10-05 | old | 74 | 1507 | 0.60 | 28 / 16.5 | 348 | 160.3 | 1.0 |
| 2026-10-06 | old | 80 | 1388 | 0.59 | 28 / 16.5 | 312 | 174.1 | 0.7 |
| 2026-10-07 | fresh | 80 | 1431 | 0.60 | 28 / 16.4 | 369 | 158.2 | 0.6 |
| 2026-10-08 | fresh | 70 | 1202 | 0.61 | 28 / 16.5 | 320 | 142.1 | 0.0 |
| 2026-10-09 | fresh | 93 | 1375 | 0.58 | 28 / 16.4 | 349 | 198.5 | 0.0 |
| 2026-10-10 | fresh | 47 | 867 | 0.57 | 28 / 16.5 | 278 | 201.1 | 0.0 |
| 2026-10-11 | fresh | 32 | 963 | 0.56 | 28 / 16.6 | 308 | 212.9 | 0.0 |
| 2026-10-12 | fresh | 66 | 2241 | 0.58 | 28 / 16.5 | 430 | 191.6 | 0.0 |
| 2026-10-13 | fresh | 60 | 1684 | 0.61 | 28 / 16.5 | 395 | 198.2 | 0.0 |
| 2026-10-14 | fresh | 65 | 1489 | 0.61 | 28 / 16.3 | 446 | 182.0 | 0.0 |
| 2026-10-15 | fresh | 53 | 1223 | 0.59 | 28 / 16.5 | 302 | 168.4 | 0.0 |
| 2026-10-16 | fresh | 25 | 1525 | 0.59 | 28 / 16.4 | 398 | 215.9 | 0.0 |

