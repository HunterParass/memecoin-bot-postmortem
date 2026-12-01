# Tables: month-end rebalancing study

Frozen 2026-12-01 03:15 UTC (code hash 2c378ba9b71fe998); scored once on 2016-12-01 - 2026-11-30 (120 months). Bar: P (bootstrap) < 0.01 and random days < 0.01. Costs 1 bp a side, commission $0. 'Gain a window' = what being out (or in, for V5) earned over the window against the benchmark, before costs. Shares of random paths are uncentred (share at least as good as the rule).

## The frozen rules

- V1 Month-end, top third, T-bills: the paper's week (T-3..T+1), D > +2.81%, kind tbills.
- V2 Month-end, fitted, T-bills: last 3 days (T-2..T), D > +3.70%, kind tbills.
- V3 Quarter-end only, top third, T-bills: the paper's week (T-3..T+1), D > +6.59% (quarter to date, quarter-end months), kind tbills.
- V4 Month-end, top third, switch into IEF: the paper's week (T-3..T+1), D > +2.81%, kind bonds.
- V5 Reverse: bonds beat stocks, hold SPY only then: the paper's week (T-3..T+1), D < -1.20%, kind reverse.

## Results

### Scored once: 2016-12-01 - 2026-11-30 (SPY, IEF, T-bills)

| Rule | Events (a year) | Gain a window | Windows that gained | Rule: a year, $2,000 ends at | Benchmark: a year, ends at | Difference on $2,000 | P (bootstrap) | Random days: share at least as good | Random months: share | Every month instead: ends at | Sharpe (bench) | Worst drop (bench) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 Month-end, top third, T-bills | 41 (4.1) | -0.30% | 34% | +13.2%, $6,878 | +14.6%, $7,794 | -915 | 0.936 | 0.560 | 0.376 | $4,944 | 0.76 (0.81) | -34% (-34%) |
| V2 Month-end, fitted, T-bills | 31 (3.1) | +0.03% | 52% | +14.7%, $7,838 | +14.6%, $7,794 | +44 | 0.467 | 0.293 | 0.281 | $6,742 | 0.82 (0.81) | -34% (-34%) |
| V3 Quarter-end only, top third, T-bills | 14 (1.4) | -0.85% | 21% | +13.3%, $6,918 | +14.6%, $7,794 | -876 | 0.989 | 0.907 | 0.820 | $6,434 | 0.74 (0.81) | -34% (-34%) |
| V4 Month-end, top third, switch into IEF | 41 (4.1) | -0.19% | 41% | +13.6%, $7,138 | +14.6%, $7,794 | -656 | 0.794 | 0.410 | 0.485 | $5,953 | 0.76 (0.81) | -34% (-34%) |
| V5 Reverse: bonds beat stocks, hold SPY only then | 31 (3.1) | +0.90% | 65% | +5.2%, $3,327 | +2.5%, $2,560 | +767 | 0.020 | 0.056 | 0.044 | $3,847 | 0.50 (-) | -6% (0%) |

Verdicts: V1 fail; V2 fail; V3 fail; V4 fail; V5 fail.

### Fit years, in sample: 1997-09-02 - 2016-11-30 (Ken French market, GSW 10-year note, French RF; V2 was picked here, so its P means nothing)

| Rule | Events (a year) | Gain a window | Windows that gained | Rule: a year, $2,000 ends at | Benchmark: a year, ends at | Difference on $2,000 | P (bootstrap) | Random days: share at least as good | Random months: share | Every month instead: ends at | Sharpe (bench) | Worst drop (bench) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 Month-end, top third, T-bills | 76 (4.0) | -0.34% | 37% | +5.7%, $5,803 | +7.1%, $7,495 | -1,691 | 0.977 | 0.788 | 0.230 | $2,245 | 0.30 (0.39) | -54% (-55%) |
| V2 Month-end, fitted, T-bills | 58 (3.0) | +0.23% | 55% | +7.8%, $8,511 | +7.1%, $7,495 | +1,017 | 0.041 | 0.139 | 0.040 | $4,736 | 0.43 (0.39) | -54% (-55%) |
| V3 Quarter-end only, top third, T-bills | 26 (1.4) | -0.68% | 23% | +6.1%, $6,276 | +7.1%, $7,495 | -1,219 | 0.985 | 0.870 | 0.761 | $5,430 | 0.33 (0.39) | -55% (-55%) |
| V4 Month-end, top third, switch into IEF | 76 (4.0) | -0.01% | 43% | +7.0%, $7,285 | +7.1%, $7,495 | -209 | 0.568 | 0.500 | 0.142 | $3,257 | 0.37 (0.39) | -53% (-55%) |
| V5 Reverse: bonds beat stocks, hold SPY only then | 76 (4.0) | +1.18% | 63% | +6.5%, $6,752 | +2.0%, $2,945 | +3,807 | 0.0018 | 0.0001 | 0.0051 | $8,963 | 0.59 (-) | -16% (0%) |

## Sensitivities on the scored years (no verdict)

| Rule | Main: difference, P | 5 bp a side | Cash at 0% | Signal one day earlier | Blocks 3 / 24: P | TLT instead of IEF |
|---|---|---|---|---|---|---|
| V1 | -915, 0.936 | -1,137, 0.968 | -1,044, 0.959 | -402, 0.702 | 0.895 / 0.942 | - |
| V2 | +44, 0.467 | -148, 0.651 | -12, 0.521 | +26, 0.483 | 0.458 / 0.473 | - |
| V3 | -876, 0.989 | -953, 0.994 | -927, 0.994 | -876, 0.989 | 0.976 / 0.993 | - |
| V4 | -656, 0.794 | -1,109, 0.920 | - | -247, 0.624 | 0.768 / 0.824 | -176, 0.548 |
| V5 | +767, 0.020 | +685, 0.029 | +642, 0.016 | +740, 0.022 | 0.051 / 0.0046 | - |

## Inside and after the paper's sample (context, no verdict; $2,000 from each start)

| Rule | Period | Events | Gain a window | Difference on $2,000 | P (bootstrap) |
|---|---|---|---|---|---|
| V1 | in the paper's sample (Dec 2016 - Mar 2023) | 28 | -0.24% | -270 | 0.806 |
| V1 | after the paper's sample (Apr 2023 - Nov 2026) | 13 | -0.44% | -211 | 0.957 |
| V1 | after its first public version (Mar 2025 - Nov 2026) | 5 | -0.35% | -44 | 0.784 |
| V2 | in the paper's sample (Dec 2016 - Mar 2023) | 20 | +0.03% | +12 | 0.482 |
| V2 | after the paper's sample (Apr 2023 - Nov 2026) | 11 | +0.04% | +10 | 0.460 |
| V2 | after its first public version (Mar 2025 - Nov 2026) | 4 | -0.02% | -4 | 0.644 |
| V3 | in the paper's sample (Dec 2016 - Mar 2023) | 8 | -1.13% | -364 | 0.993 |
| V3 | after the paper's sample (Apr 2023 - Nov 2026) | 6 | -0.46% | -103 | 0.745 |
| V3 | after its first public version (Mar 2025 - Nov 2026) | 3 | -0.95% | -72 | 1.000 |
| V4 | in the paper's sample (Dec 2016 - Mar 2023) | 28 | -0.23% | -291 | 0.776 |
| V4 | after the paper's sample (Apr 2023 - Nov 2026) | 13 | -0.08% | -58 | 0.615 |
| V4 | after its first public version (Mar 2025 - Nov 2026) | 5 | -0.07% | -12 | 0.643 |
| V5 | in the paper's sample (Dec 2016 - Mar 2023) | 20 | +1.13% | +517 | 0.027 |
| V5 | after the paper's sample (Apr 2023 - Nov 2026) | 11 | +0.44% | +107 | 0.190 |
| V5 | after its first public version (Mar 2025 - Nov 2026) | 8 | +0.50% | +81 | 0.139 |

## SPY around month-end, by thirds of the month-to-date signal D

Thirds use the fit years' cutoffs for every period (the window's own decision day). Fit and context use the Ken French market for SPY and French RF for T-bills.

### last 5 days (T-4..T)

| Period | Signal third | Months | SPY (proxy before 2016) % | T-bills % | SPY minus T-bills % | t | Share of windows up |
|---|---|---|---|---|---|---|---|
| Fit 1997-2016 | bottom (bonds beat stocks) | 76 | +1.19 | 0.04 | +1.14 | +2.61 | 64% |
| Fit 1997-2016 | middle | 79 | -0.19 | 0.04 | -0.23 | -1.29 | 52% |
| Fit 1997-2016 | top (stocks beat bonds) | 76 | -0.01 | 0.03 | -0.04 | -0.24 | 51% |
| Fit 1997-2016 | all months | 231 | +0.32 | 0.04 | +0.28 | +1.63 | 56% |
| Scored 2016-2026 | bottom (bonds beat stocks) | 32 | +1.40 | 0.05 | +1.35 | +3.01 | 66% |
| Scored 2016-2026 | middle | 47 | +0.35 | 0.05 | +0.30 | +1.48 | 60% |
| Scored 2016-2026 | top (stocks beat bonds) | 41 | -0.18 | 0.04 | -0.22 | -0.56 | 56% |
| Scored 2016-2026 | all months | 120 | +0.45 | 0.05 | +0.40 | +1.97 | 60% |
| Context 1971-1997 | bottom (bonds beat stocks) | 102 | +0.43 | 0.14 | +0.28 | +1.26 | 62% |
| Context 1971-1997 | middle | 151 | +0.45 | 0.12 | +0.33 | +2.39 | 66% |
| Context 1971-1997 | top (stocks beat bonds) | 59 | +0.22 | 0.13 | +0.09 | +0.38 | 59% |
| Context 1971-1997 | all months | 312 | +0.40 | 0.13 | +0.27 | +2.48 | 63% |

### first 5 days of next month (T+1..T+5)

| Period | Signal third | Months | SPY (proxy before 2016) % | T-bills % | SPY minus T-bills % | t | Share of windows up |
|---|---|---|---|---|---|---|---|
| Fit 1997-2016 | bottom (bonds beat stocks) | 76 | -0.23 | 0.04 | -0.27 | -0.66 | 51% |
| Fit 1997-2016 | middle | 78 | +0.35 | 0.04 | +0.31 | +1.22 | 60% |
| Fit 1997-2016 | top (stocks beat bonds) | 76 | +0.67 | 0.04 | +0.63 | +2.99 | 64% |
| Fit 1997-2016 | all months | 230 | +0.26 | 0.04 | +0.22 | +1.25 | 59% |
| Scored 2016-2026 | bottom (bonds beat stocks) | 26 | +0.34 | 0.05 | +0.30 | +0.45 | 65% |
| Scored 2016-2026 | middle | 49 | +0.81 | 0.06 | +0.75 | +2.41 | 67% |
| Scored 2016-2026 | top (stocks beat bonds) | 44 | +0.25 | 0.05 | +0.21 | +0.74 | 64% |
| Scored 2016-2026 | all months | 119 | +0.50 | 0.05 | +0.45 | +2.07 | 66% |
| Context 1971-1997 | bottom (bonds beat stocks) | 98 | +0.46 | 0.14 | +0.32 | +1.21 | 62% |
| Context 1971-1997 | middle | 121 | +0.20 | 0.12 | +0.08 | +0.48 | 56% |
| Context 1971-1997 | top (stocks beat bonds) | 92 | +0.61 | 0.13 | +0.48 | +2.25 | 64% |
| Context 1971-1997 | all months | 311 | +0.40 | 0.13 | +0.27 | +2.24 | 60% |

### the paper's week (T-3..T+1)

| Period | Signal third | Months | SPY (proxy before 2016) % | T-bills % | SPY minus T-bills % | t | Share of windows up |
|---|---|---|---|---|---|---|---|
| Fit 1997-2016 | bottom (bonds beat stocks) | 76 | +1.22 | 0.04 | +1.18 | +2.94 | 63% |
| Fit 1997-2016 | middle | 79 | +0.16 | 0.04 | +0.11 | +0.49 | 65% |
| Fit 1997-2016 | top (stocks beat bonds) | 76 | +0.37 | 0.04 | +0.34 | +1.50 | 63% |
| Fit 1997-2016 | all months | 231 | +0.58 | 0.04 | +0.54 | +3.11 | 64% |
| Scored 2016-2026 | bottom (bonds beat stocks) | 31 | +0.95 | 0.05 | +0.90 | +2.04 | 65% |
| Scored 2016-2026 | middle | 48 | +0.16 | 0.06 | +0.11 | +0.50 | 56% |
| Scored 2016-2026 | top (stocks beat bonds) | 41 | +0.35 | 0.05 | +0.30 | +1.10 | 66% |
| Scored 2016-2026 | all months | 120 | +0.43 | 0.05 | +0.38 | +2.20 | 62% |
| Context 1971-1997 | bottom (bonds beat stocks) | 96 | +0.70 | 0.14 | +0.55 | +2.22 | 71% |
| Context 1971-1997 | middle | 152 | +0.47 | 0.12 | +0.35 | +2.59 | 63% |
| Context 1971-1997 | top (stocks beat bonds) | 64 | +0.17 | 0.13 | +0.04 | +0.17 | 59% |
| Context 1971-1997 | all months | 312 | +0.48 | 0.13 | +0.35 | +3.13 | 65% |

### the paper's week, quarter-end months (quarter-to-date signal)

| Period | Signal third | Months | SPY (proxy before 2016) % | T-bills % | SPY minus T-bills % | t | Share of windows up |
|---|---|---|---|---|---|---|---|
| Fit 1997-2016 | bottom (bonds beat stocks) | 26 | +0.56 | 0.05 | +0.51 | +0.78 | 58% |
| Fit 1997-2016 | middle | 25 | +0.12 | 0.04 | +0.08 | +0.22 | 64% |
| Fit 1997-2016 | top (stocks beat bonds) | 26 | +0.71 | 0.03 | +0.68 | +2.35 | 81% |
| Fit 1997-2016 | all months | 77 | +0.47 | 0.04 | +0.43 | +1.61 | 68% |
| Scored 2016-2026 | bottom (bonds beat stocks) | 5 | +0.30 | 0.05 | +0.25 | +0.15 | 20% |
| Scored 2016-2026 | middle | 21 | +0.34 | 0.05 | +0.29 | +0.88 | 52% |
| Scored 2016-2026 | top (stocks beat bonds) | 14 | +0.90 | 0.05 | +0.85 | +2.04 | 79% |
| Scored 2016-2026 | all months | 40 | +0.53 | 0.05 | +0.48 | +1.62 | 57% |
| Context 1971-1997 | bottom (bonds beat stocks) | 27 | +0.43 | 0.14 | +0.30 | +0.71 | 70% |
| Context 1971-1997 | middle | 56 | +0.15 | 0.13 | +0.02 | +0.07 | 59% |
| Context 1971-1997 | top (stocks beat bonds) | 21 | +0.03 | 0.13 | -0.09 | -0.31 | 48% |
| Context 1971-1997 | all months | 104 | +0.20 | 0.13 | +0.07 | +0.37 | 60% |

## V2's grid on the fit years (mean monthly gain over holding, T-bills when out)

| Window | Percentile | D above | Events | Gain a month (bp) | Difference on $2,000 |
|---|---|---|---|---|---|
| the paper's week (T-3..T+1) | 50 | +0.62% | 115 | -7.1 | -1,141 |
| the paper's week (T-3..T+1) | 60 | +1.84% | 92 | -11.5 | -1,749 |
| the paper's week (T-3..T+1) | 67 | +2.81% | 76 | -11.1 | -1,691 |
| the paper's week (T-3..T+1) | 75 | +3.63% | 58 | -4.7 | -770 |
| the paper's week (T-3..T+1) | 80 | +4.53% | 46 | -5.1 | -827 |
| the paper's week (T-3..T+1) | 90 | +6.85% | 23 | -2.0 | -340 |
| last 5 days (T-4..T) | 50 | +0.88% | 115 | +4.9 | +899 |
| last 5 days (T-4..T) | 60 | +1.86% | 92 | -0.4 | -76 |
| last 5 days (T-4..T) | 67 | +2.93% | 76 | +1.2 | +216 |
| last 5 days (T-4..T) | 75 | +3.84% | 58 | -1.3 | -217 |
| last 5 days (T-4..T) | 80 | +4.62% | 46 | -1.0 | -166 |
| last 5 days (T-4..T) | 90 | +6.38% | 23 | -0.3 | -43 |
| last 3 days (T-2..T) | 50 | +0.59% | 115 | -1.7 | -286 |
| last 3 days (T-2..T) | 60 | +1.75% | 92 | +2.9 | +511 |
| last 3 days (T-2..T) | 67 | +2.57% | 76 | +3.3 | +599 |
| last 3 days (T-2..T) | 75 | +3.70% | 58 | +5.5 | +1,017 |
| last 3 days (T-2..T) | 80 | +4.80% | 46 | +4.4 | +795 |
| last 3 days (T-2..T) | 90 | +6.69% | 23 | +1.4 | +255 |
| first 3 days of next month | 50 | +0.62% | 115 | -26.2 | -3,400 |
| first 3 days of next month | 60 | +1.83% | 92 | -21.3 | -2,911 |
| first 3 days of next month | 67 | +2.50% | 76 | -20.6 | -2,836 |
| first 3 days of next month | 75 | +3.37% | 58 | -17.0 | -2,432 |
| first 3 days of next month | 80 | +4.14% | 46 | -9.5 | -1,478 |
| first 3 days of next month | 90 | +6.89% | 23 | -5.9 | -955 |
| first 5 days of next month (T+1..T+5) | 50 | +0.62% | 115 | -28.7 | -3,631 |
| first 5 days of next month (T+1..T+5) | 60 | +1.83% | 92 | -26.2 | -3,406 |
| first 5 days of next month (T+1..T+5) | 67 | +2.50% | 76 | -20.7 | -2,851 |
| first 5 days of next month (T+1..T+5) | 75 | +3.37% | 58 | -17.3 | -2,469 |
| first 5 days of next month (T+1..T+5) | 80 | +4.14% | 46 | -10.0 | -1,546 |
| first 5 days of next month (T+1..T+5) | 90 | +6.89% | 23 | -9.1 | -1,423 |

## Benchmarks, 2016-12-01 - 2026-11-30 ($2,000)

| Option | A year | $2,000 ends at | Worst drop |
|---|---|---|---|
| Hold SPY | +14.6% | $7,794 | -34% |
| 60/40 SPY/IEF, rebalanced monthly | +9.3% | $4,852 | -21% |
| Hold IEF (bonds) | +1.0% | $2,210 | -24% |
| T-bills only | +2.5% | $2,560 | -0% |
| BTC (context) | +55.1% | $160,561 | -84% |
| Staking SOL | about 5% a year paid in SOL (from the brief); the dollar result depends on SOL's price | | |
| The memecoin rule | about -5% a trade (from the brief; not recomputed): ~$1,550 after 5 trades, ~$1,200 after 10 | | |
