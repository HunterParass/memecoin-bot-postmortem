# Part 1 numbers the repo hadn't measured (58 days, Aug 10 - Oct 16; wk_costs.py)

## 1. Buy latency: today's rule (85%, 15 s), 14731 triggers that reached 85% (18 left out: a sale the pool data can't price)

| fill after the look | look buys | failed (curve completed) | failed % | mean a filled buy (90%) | points a trigger | vs 2 s, a trigger (90%) |
|---|---|---|---|---|---|---|
| 1 s | 5132 | 127 | 2.5% | -0.98 (-3.06 to +1.06) | -0.336 | +0.005 (-0.074 to +0.105) |
| 2 s | 5132 | 208 | 4.1% | -1.01 (-3.14 to +1.13) | -0.340 | +0.000 (+0.000 to +0.000) |
| 3 s | 5132 | 291 | 5.7% | -0.88 (-3.07 to +1.30) | -0.293 | +0.048 (-0.006 to +0.100) |
| 4 s | 5132 | 363 | 7.1% | -0.86 (-3.03 to +1.32) | -0.281 | +0.060 (-0.017 to +0.134) |
| 5 s | 5132 | 431 | 8.4% | -1.21 (-3.40 to +1.00) | -0.391 | -0.051 (-0.232 to +0.112) |
| 6 s | 5132 | 486 | 9.5% | -1.35 (-3.49 to +0.89) | -0.429 | -0.089 (-0.295 to +0.098) |

The buys a 4 s fill loses against a 2 s fill: 155, worth -1.08% each at 2 s (graduated 100% in the pool).

## 4. Today's buys (85%, 15 s look, 2 s fill), graduates and never-graduates

| period | buys | mean a buy | graduates: share, mean | never-graduates: share, mean | never-graduates' points a buy |
|---|---|---|---|---|---|
| old 48 days | 4005 | -2.72 | 82.4%, +13.60 | 17.6%, -79.37 | -13.93 |
| fresh 10 days | 919 | +6.44 | 86.3%, +20.03 | 13.7%, -79.07 | -10.84 |
| all 58 days | 4924 | -1.01 | 83.2%, +14.84 | 16.8%, -79.32 | -13.35 |

("never-graduates" here: sold on the curve, i.e. not graduated within 2 h of the buy.)

## 2. Sale latency: the 1274 held graduates sold on the agent's buy at g+294-306 s (chain clock), net % of the sale k seconds after the agent's buy

| k | mean net % | k minus 0 (90%) | old 48 days | fresh 10 days |
|---|---|---|---|---|
| 0 s | +42.59 | +0.00 (+0.00 to +0.00) | +0.00 | +0.00 |
| 0.5 s | +42.53 | -0.06 (-0.18 to +0.06) | -0.12 | +0.14 |
| 1 s | +42.47 | -0.12 (-0.37 to +0.17) | -0.04 | -0.34 |
| 1.5 s | +42.32 | -0.27 (-0.52 to +0.03) | -0.25 | -0.31 |
| 2 s | +42.74 | +0.15 (-0.32 to +0.66) | +0.26 | -0.17 |
| 3 s | +42.11 | -0.48 (-1.04 to +0.11) | -0.25 | -1.16 |
| 4 s | +41.51 | -1.08 (-1.69 to -0.43) | -0.96 | -1.43 |
| 5 s | +41.27 | -1.32 (-1.97 to -0.68) | -1.36 | -1.21 |
| 6 s | +40.73 | -1.86 (-2.52 to -1.15) | -1.78 | -2.11 |
| 8 s | +40.49 | -2.10 (-2.89 to -1.33) | -2.02 | -2.31 |
| 10 s | +40.26 | -2.33 (-3.27 to -1.38) | -2.24 | -2.59 |
| 15 s | +41.05 | -1.54 (-2.74 to -0.38) | -1.60 | -1.34 |
| 20 s | +40.63 | -1.96 (-3.30 to -0.64) | -1.87 | -2.23 |
| 30 s | +41.13 | -1.46 (-3.23 to +0.23) | -2.02 | +0.20 |
## 3. Entry timing, hindsight: today's buys bought at the lowest curve price of the 2 min after the look (or until graduation) instead of the look's fill: +15.87 points a buy (+15.29 to +16.44). A ceiling, never a rule.

