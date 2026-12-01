# Cross-venue arbitrage: tables

Made by `report.py` from the result files. Percentages of pair-hours and pairs; returns per $1-payout pair.

## Matched pairs in the price sample

| Category | Flag | Pairs |
|---|---|---|
| culture | none | 70 |
| culture | rule | 37 |
| economics | none | 12 |
| economics | rule | 26 |
| mentions | rule | 67 |
| politics | none | 35 |
| politics | rule | 34 |
| politics | time | 13 |
| sports | none | 235 |
| sports | rule | 700 |
| tech | none | 2 |
| tech | rule | 2 |
| weather | src | 124 |

## Fit period (642 pairs)

### How often a net gap appears

| Group | Pair-hours | Net gap > 0 | >= 1 cent | >= 1 cent, trade-confirmed | >= 3 cents | >= 5 cents | Pairs | Pairs with any gap > 0 | >= 1 cent | >= 1 cent confirmed | >= 3 cents |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 124562 | 14.9% | 7.4% | 0.89% | 3.1% | 1.7% | 624 | 55.6% | 45.7% | 23.9% | 32.1% |
| culture | 7401 | 22.3% | 12.4% | 3.36% | 3.6% | 1.8% | 34 | 91.2% | 79.4% | 64.7% | 47.1% |
| economics | 4858 | 31.8% | 17.4% | 2.04% | 7.5% | 3.2% | 21 | 100.0% | 90.5% | 76.2% | 71.4% |
| mentions | 10916 | 23.2% | 10.1% | 0.43% | 3.8% | 1.7% | 28 | 100.0% | 96.4% | 53.6% | 57.1% |
| politics | 14312 | 39.2% | 23.1% | 4.21% | 8.4% | 4.5% | 43 | 97.7% | 97.7% | 90.7% | 95.3% |
| sports | 86808 | 8.1% | 3.3% | 0.10% | 1.7% | 1.1% | 475 | 42.5% | 31.2% | 9.3% | 19.4% |
| weather | 267 | 57.7% | 51.7% | 8.61% | 40.4% | 29.2% | 23 | 100.0% | 95.7% | 56.5% | 87.0% |

Positive net gaps: 18555 pair-hours; median 0.98 cents, 90th percentile 5.76 cents. Episodes (runs of hours with a gap of 1 cent or more, same direction): 851; median 1.0 hours; 80.8% seen at one hour only; 0.4% lasted 6 hours or more; median biggest gap in an episode 2.27 cents.

### Resolved differently (all pairs of the period with both results)

| Group | Pairs resolved | Resolved apart | Share |
|---|---|---|---|
| all | 642 | 11 | 1.7% |
| cat:culture | 34 | 0 | 0.0% |
| cat:economics | 21 | 0 | 0.0% |
| cat:mentions | 29 | 1 | 3.4% |
| cat:politics | 43 | 0 | 0.0% |
| cat:sports | 491 | 1 | 0.2% |
| cat:weather | 24 | 9 | 37.5% |
| flag:none | 215 | 0 | 0.0% |
| flag:rule | 397 | 2 | 0.5% |
| flag:src | 24 | 9 | 37.5% |
| flag:time | 6 | 0 | 0.0% |

### The five variants

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 134 | 44 | 3.16% | 12.2 | 80.7% | 4.2% | 76.5% (5.6% to 144.0%) | 0.0398 | 35.1% | 5 ($-1.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 72 | 36 | 6.39% | 13.0 | 149.1% | 4.2% | 144.9% (44.3% to 261.0%) | 0.0119 | 74.4% | 4 ($+0.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 113 | 41 | 2.09% | 7.7 | 58.7% | 4.2% | 54.5% (-31.6% to 134.9%) | 0.1429 | 2.0% | 5 ($-1.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 71 | 30 | 4.08% | 13.7 | 89.3% | 4.3% | 85.0% (51.0% to 124.8%) | 0.0000 | 85.0% | 0 ($+0.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 44 | 28 | 9.57% | 6.3 | 209.0% | 4.2% | 204.7% (47.9% to 580.2%) | 0.0000 | 94.0% | 2 ($+2.00 a $1 pair, summed) |

### V1 by category

| Category | Trades | Mean net a pair | R | T | E | P |
|---|---|---|---|---|---|---|
| culture | 22 | 2.80% | 66.8% | 4.2% | 62.6% | 0.000 |
| economics | 15 | 4.15% | 77.3% | 4.3% | 73.1% | 0.000 |
| mentions | 15 | 2.62% | 77.9% | 4.0% | 73.9% | 0.000 |
| politics | 28 | 7.28% | 105.4% | 4.2% | 101.1% | 0.000 |
| sports | 41 | 2.25% | 98.0% | 4.2% | 93.8% | 0.000 |
| weather | 13 | -2.76% | -731.6% | 4.2% | -735.8% | 0.616 |

### Null 1: the same Polymarket markets against other pairs' Kalshi markets

Pair-hours 304462: net gap > 0 in 86.3%, >= 1 cent in 80.6%, >= 3 cents in 72.4%.

### Null 1 run through the same variants

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 2276 | 52 | 4.47% | 9.7 | -38.1% | 4.1% | -42.2% (-165.3% to 81.4%) | 0.7250 | -338.2% | 0 ($+0.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 2148 | 52 | 5.04% | 9.4 | -32.3% | 4.1% | -36.4% (-171.3% to 97.5%) | 0.6865 | -342.2% | 0 ($+0.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 1964 | 50 | 5.86% | 7.5 | -64.6% | 4.1% | -68.7% (-228.6% to 84.7%) | 0.7765 | -422.5% | 0 ($+0.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 781 | 35 | 13.22% | 24.0 | -17.1% | 4.2% | -21.3% (-140.7% to 92.9%) | 0.6135 | -97.0% | 0 ($+0.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 2248 | 54 | 4.88% | 9.1 | -28.8% | 4.1% | -32.9% (-162.6% to 92.6%) | 0.6745 | -348.3% | 0 ($+0.00 a $1 pair, summed) |

### A $700 and a $2,000 account

| Variant | Start | End | Profit | Pairs taken |
|---|---|---|---|---|
| V1 | $700 | $931.41 | $+231.41 | 122 |
| V1 | $2000 | $2531.14 | $+531.14 | 129 |
| V2 | $700 | $954.68 | $+254.68 | 70 |
| V2 | $2000 | $2535.41 | $+535.41 | 72 |
| V3 | $700 | $877.19 | $+177.19 | 106 |
| V3 | $2000 | $2406.21 | $+406.21 | 112 |
| V4 | $700 | $803.93 | $+103.93 | 64 |
| V4 | $2000 | $2259.31 | $+259.31 | 67 |
| V5 | $700 | $802.68 | $+102.68 | 44 |
| V5 | $2000 | $2190.30 | $+190.30 | 44 |

## Test period (715 pairs)

### How often a net gap appears

| Group | Pair-hours | Net gap > 0 | >= 1 cent | >= 1 cent, trade-confirmed | >= 3 cents | >= 5 cents | Pairs | Pairs with any gap > 0 | >= 1 cent | >= 1 cent confirmed | >= 3 cents |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 144754 | 17.3% | 8.0% | 1.26% | 4.5% | 3.4% | 706 | 57.6% | 48.3% | 30.0% | 38.1% |
| culture | 22170 | 41.9% | 25.1% | 3.87% | 13.2% | 10.3% | 73 | 97.3% | 93.2% | 68.5% | 75.3% |
| economics | 10781 | 30.2% | 10.5% | 0.86% | 6.5% | 5.3% | 17 | 100.0% | 70.6% | 35.3% | 29.4% |
| mentions | 10951 | 17.9% | 7.7% | 0.37% | 4.5% | 3.7% | 38 | 100.0% | 92.1% | 44.7% | 78.9% |
| politics | 14837 | 28.5% | 9.5% | 0.88% | 4.7% | 3.4% | 35 | 94.3% | 71.4% | 57.1% | 60.0% |
| sports | 82568 | 5.2% | 2.0% | 0.07% | 1.1% | 0.7% | 439 | 33.0% | 22.6% | 4.8% | 13.9% |
| tech | 2054 | 47.4% | 3.7% | 1.17% | 1.0% | 0.5% | 4 | 100.0% | 75.0% | 50.0% | 25.0% |
| weather | 1393 | 74.3% | 66.5% | 44.22% | 54.5% | 43.2% | 100 | 99.0% | 99.0% | 96.0% | 96.0% |

Positive net gaps: 25017 pair-hours; median 0.89 cents, 90th percentile 13.13 cents. Episodes (runs of hours with a gap of 1 cent or more, same direction): 1067; median 1.0 hours; 69.3% seen at one hour only; 3.7% lasted 6 hours or more; median biggest gap in an episode 2.37 cents.

### Resolved differently (all pairs of the period with both results)

| Group | Pairs resolved | Resolved apart | Share |
|---|---|---|---|
| all | 715 | 46 | 6.4% |
| cat:culture | 73 | 6 | 8.2% |
| cat:economics | 17 | 1 | 5.9% |
| cat:mentions | 38 | 2 | 5.3% |
| cat:politics | 39 | 0 | 0.0% |
| cat:sports | 444 | 1 | 0.2% |
| cat:tech | 4 | 0 | 0.0% |
| cat:weather | 100 | 36 | 36.0% |
| flag:none | 139 | 2 | 1.4% |
| flag:rule | 469 | 8 | 1.7% |
| flag:src | 100 | 36 | 36.0% |
| flag:time | 7 | 0 | 0.0% |

### The five variants

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 208 | 46 | 3.11% | 3.2 | 77.3% | 3.7% | 73.6% (-144.1% to 294.3%) | 0.2714 | -241.9% | 41 ($-9.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 159 | 38 | 2.69% | 1.7 | 38.1% | 3.7% | 34.4% (-331.9% to 393.4%) | 0.4192 | -421.1% | 39 ($-13.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 200 | 43 | 3.66% | 2.7 | 108.8% | 3.7% | 105.1% (-129.1% to 373.0%) | 0.2312 | -261.4% | 40 ($-8.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 41 | 22 | 3.69% | 21.1 | -6.5% | 3.7% | -10.1% (-197.6% to 158.0%) | 0.4962 | -10.1% | 2 ($-2.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 129 | 38 | -1.06% | 1.6 | -57.6% | 3.7% | -61.3% (-367.1% to 240.9%) | 0.6168 | -520.9% | 32 ($-10.00 a $1 pair, summed) |

### V1 by category

| Category | Trades | Mean net a pair | R | T | E | P |
|---|---|---|---|---|---|---|
| culture | 50 | -2.85% | -90.2% | 3.7% | -94.0% | 0.710 |
| economics | 6 | 28.48% | 378.0% | 3.7% | 374.3% | 0.000 |
| mentions | 17 | 4.95% | 88.7% | 3.7% | 85.0% | 0.288 |
| politics | 20 | 6.21% | 92.3% | 3.7% | 88.6% | 0.000 |
| sports | 17 | 1.79% | 66.8% | 3.6% | 63.2% | 0.000 |
| tech | 2 | 115.16% | 830.1% | 3.7% | 826.4% | 0.000 |
| weather | 96 | 1.55% | 350.8% | 3.6% | 347.2% | 0.406 |

### Null 1: the same Polymarket markets against other pairs' Kalshi markets

Pair-hours 394734: net gap > 0 in 73.8%, >= 1 cent in 66.8%, >= 3 cents in 61.3%.

### Null 1 run through the same variants

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 2343 | 57 | -4.48% | 9.9 | -177.5% | 3.7% | -181.2% (-318.8% to -60.4%) | 0.9930 | -468.5% | 0 ($+0.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 2193 | 57 | -3.91% | 9.5 | -168.3% | 3.7% | -172.0% (-309.9% to -39.7%) | 0.9870 | -474.9% | 0 ($+0.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 1974 | 55 | -5.75% | 8.6 | -217.1% | 3.7% | -220.8% (-367.2% to -96.2%) | 0.9995 | -571.2% | 0 ($+0.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 317 | 22 | 24.15% | 23.2 | 26.9% | 3.7% | 23.2% (-202.8% to 250.3%) | 0.4360 | -40.1% | 0 ($+0.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 2312 | 57 | -4.17% | 9.4 | -178.0% | 3.7% | -181.7% (-317.6% to -62.7%) | 0.9925 | -476.3% | 0 ($+0.00 a $1 pair, summed) |

### A $700 and a $2,000 account

| Variant | Start | End | Profit | Pairs taken |
|---|---|---|---|---|
| V1 | $700 | $743.79 | $+43.79 | 203 |
| V1 | $2000 | $1974.73 | $-25.27 | 207 |
| V2 | $700 | $470.87 | $-229.13 | 150 |
| V2 | $2000 | $1495.76 | $-504.24 | 158 |
| V3 | $700 | $767.00 | $+67.00 | 194 |
| V3 | $2000 | $1914.76 | $-85.24 | 196 |
| V4 | $700 | $659.22 | $-40.78 | 41 |
| V4 | $2000 | $1957.12 | $-42.88 | 41 |
| V5 | $700 | $599.67 | $-100.33 | 127 |
| V5 | $2000 | $1510.96 | $-489.04 | 129 |

### Test period, shown beside the verdict: quality rules, Polymarket midpoints without trade confirmation

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 335 | 54 | 7.76% | 5.9 | 180.4% | 3.7% | 176.7% (59.6% to 309.1%) | 0.0081 | -8.0% | 45 ($-6.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 269 | 52 | 11.02% | 4.6 | 277.3% | 3.7% | 273.6% (79.6% to 465.8%) | 0.0126 | 38.0% | 44 ($-9.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 314 | 52 | 7.59% | 4.6 | 195.9% | 3.7% | 192.2% (60.4% to 341.2%) | 0.0075 | -25.1% | 45 ($-6.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 86 | 23 | 8.31% | 23.3 | 96.7% | 3.7% | 93.0% (-23.4% to 205.4%) | 0.0872 | 93.0% | 2 ($-2.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 289 | 51 | 5.71% | 6.2 | 138.0% | 3.7% | 134.3% (5.9% to 265.6%) | 0.0444 | -55.9% | 43 ($-8.00 a $1 pair, summed) |

### Test period, shown beside the verdict: as first registered (no quality rules, no trade confirmation)

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 373 | 54 | 9.76% | 5.7 | 204.3% | 3.7% | 200.6% (64.2% to 347.7%) | 0.0109 | 64.3% | 46 ($-15.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 308 | 54 | 14.59% | 5.0 | 346.9% | 3.7% | 343.2% (172.3% to 527.6%) | 0.0007 | 144.4% | 46 ($-13.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 351 | 53 | 8.70% | 4.8 | 192.5% | 3.7% | 188.8% (32.0% to 355.5%) | 0.0271 | 40.4% | 46 ($-17.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 91 | 25 | 17.52% | 23.8 | 240.9% | 3.7% | 237.3% (139.4% to 380.4%) | 0.0000 | 214.1% | 2 ($+0.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 321 | 53 | 7.76% | 5.6 | 172.9% | 3.7% | 169.2% (32.1% to 310.6%) | 0.0254 | 8.8% | 45 ($-14.00 a $1 pair, summed) |

### Test period, shown beside the verdict: trade-confirmed, Polymarket half-spread doubled

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 199 | 46 | 1.13% | 1.9 | -13.2% | 3.7% | -16.9% (-267.1% to 209.1%) | 0.5316 | -306.0% | 41 ($-13.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 152 | 39 | 4.68% | 1.7 | 140.4% | 3.7% | 136.7% (-182.3% to 487.4%) | 0.2334 | -350.0% | 37 ($-9.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 192 | 42 | 1.61% | 1.7 | 4.0% | 3.7% | 0.3% (-282.9% to 269.0%) | 0.4851 | -331.6% | 40 ($-12.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 38 | 24 | 3.13% | 20.1 | -16.1% | 3.7% | -19.7% (-239.2% to 159.6%) | 0.5217 | -19.7% | 2 ($-2.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 123 | 36 | -2.89% | 1.6 | -178.1% | 3.7% | -181.9% (-562.7% to 147.7%) | 0.8243 | -643.1% | 33 ($-13.00 a $1 pair, summed) |

### Test period, shown beside the verdict: trade-confirmed, Polymarket half-spread plus 1 cent

| Variant | Trades | Weeks | Mean net a pair | Median days locked | Return a locked dollar-year R | T-bills T | Excess E (90%) | P | E with windfalls capped | Pairs resolved apart (cost) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 base (gap >= 1 cent, beats T-bills by 5 points on paper) | 200 | 43 | 2.28% | 2.5 | 36.4% | 3.7% | 32.7% (-238.9% to 284.7%) | 0.4004 | -294.6% | 41 ($-11.00 a $1 pair, summed) |
| V2 wide gap (>= 3 cents) | 152 | 38 | 5.53% | 1.7 | 219.3% | 3.7% | 215.6% (-62.6% to 542.8%) | 0.1015 | -359.0% | 40 ($-8.00 a $1 pair, summed) |
| V3 short (<= 30 days to the scheduled end) | 191 | 40 | 2.82% | 1.7 | 61.8% | 3.7% | 58.1% (-240.3% to 350.6%) | 0.3612 | -318.6% | 40 ($-10.00 a $1 pair, summed) |
| V4 clean rules (no flag) | 38 | 22 | 3.70% | 11.9 | -9.0% | 3.7% | -12.7% (-254.0% to 192.2%) | 0.5003 | -12.7% | 2 ($-2.00 a $1 pair, summed) |
| V5 lasted an hour (also there the hour before) | 122 | 38 | -2.29% | 1.6 | -157.9% | 3.7% | -161.6% (-593.0% to 203.8%) | 0.7612 | -684.5% | 32 ($-12.00 a $1 pair, summed) |

## Minute check

Episodes checked 100, with 1-minute data on both venues 100; the gap was also there at the same minute in 93; median minutes it lasted from the hour: 39.0.

## Live snapshot (real books on both venues, Nov 30, 2026 ~20:25 UTC)

Pairs read 119, both books present 111. Net gap after fees at the best asks: > 0 in 14.4%, >= 1 cent in 5.4%, >= 3 cents in 2.7%; median -0.86 cents. Pairs with a gap: 16; their capacity (walking both books while the next pair still costs under $1): median 866 pairs costing $834 for $2.53; all of them together $342.30. Median top-of-book depth (smaller side), all pairs: 213. Real half-spreads: Polymarket 0.0040, Kalshi 0.0050.

Re-read about an hour later: 16 gap pairs, 16 still showed a net gap.

