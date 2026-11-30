# Recession-signal timing: tables

Scored decision months 2000-01 - 2026-11 (from the close of Jan 3, 2000 to the close of 2026-11-30). Market: Ken French's US market (daily Mkt-RF + RF) to 2026-09-30, then SPY's total return. Cash: French RF, then the Treasury 13-week bill. Costs 0.05% a switch. Bar: P < 0.005 (5 rules x 2 routes).

## 1. The five frozen rules, scored once (2000 - Nov 2026)

| Rule | Setting | Yearly growth | $2,000 became | Sharpe | Worst fall (daily) | Worst year | Months in T-bills | Switches a year | Years beating holding | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Hold the market | - | +8.3% | $17,195 | 0.44 | -55% (-$1,091) | 2008 -34% | 0 | 0 | - | - |
| Yield curve 10y-3m | L=0, H=12 | +6.2% | $10,105 | 0.37 | -47% (-$941) | 2008 -26% | 104 of 323 (32%) | 0.3 | 6 of 27 | no evidence |
| Yield curve 10y-2y | L=0, H=0 | +7.4% | $13,611 | 0.40 | -55% (-$1,091) | 2008 -34% | 50 of 323 (15%) | 0.4 | 2 of 27 | no evidence |
| Sahm rule | theta=0.3 | +7.8% | $15,201 | 0.50 | -34% (-$684) | 2022 -21% | 86 of 323 (27%) | 0.5 | 6 of 27 | no evidence |
| Growth-trend | p=10, n=12 | +9.9% | $25,575 | 0.62 | -34% (-$684) | 2022 -21% | 42 of 323 (13%) | 0.7 | 4 of 27 | no evidence |
| Any two of three | 2 of: YC3M, SAHM, GT | +8.3% | $16,920 | 0.52 | -34% (-$684) | 2022 -21% | 68 of 323 (21%) | 0.6 | 5 of 27 | no evidence |
| Trend alone (10-month average) | p=10 | +7.7% | $14,777 | 0.58 | -25% (-$495) | 2000 -12% | 84 of 323 (26%) | 1.6 | 5 of 27 | shown, not tested |

Worst fall in $ is on $2,000 invested at the peak before the fall.

## 2. The tests (P values; the bar is P < 0.005 on both, and for route A the rule keeps >= 85% of the growth)

| Rule | Sharpe gap | P_boot | Share of resamples not better | P_rand (random timing, same time out) | Random median Sharpe | Growth gap (log, a year) | P_boot | P_rand | Keeps share of growth | P_boot Sharpe, 6-month blocks |
|---|---|---|---|---|---|---|---|---|---|---|
| Yield curve 10y-3m | -0.075 | 0.7458 | 0.72 | 0.4134 | 0.34 | -1.97% | 0.8482 | 0.4277 | 75% | 0.7540 |
| Yield curve 10y-2y | -0.038 | 0.7443 | 0.73 | 0.4200 | 0.39 | -0.87% | 0.8157 | 0.3984 | 89% | 0.7558 |
| Sahm rule | +0.054 | 0.3647 | 0.39 | 0.1376 | 0.36 | -0.46% | 0.5672 | 0.1877 | 94% | 0.3569 |
| Growth-trend | +0.175 | 0.1060 | 0.11 | 0.0140 | 0.40 | +1.47% | 0.2087 | 0.0318 | 119% | 0.1155 |
| Any two of three | +0.079 | 0.3036 | 0.33 | 0.1053 | 0.38 | -0.06% | 0.4942 | 0.1717 | 99% | 0.3008 |

## 3. Same time out, no timing: a fixed mix (rebalanced monthly, no costs)

| Rule | Its share in stocks | Rule: growth, Sharpe, worst month-end fall | Fixed mix: growth, Sharpe, worst month-end fall |
|---|---|---|---|
| Yield curve 10y-3m | 68% | +6.2%, 0.37, -44% | +6.6%, 0.44, -38% |
| Yield curve 10y-2y | 85% | +7.4%, 0.40, -52% | +7.5%, 0.44, -46% |
| Sahm rule | 73% | +7.8%, 0.50, -27% | +6.9%, 0.44, -41% |
| Growth-trend | 87% | +9.9%, 0.62, -24% | +7.7%, 0.44, -47% |
| Any two of three | 79% | +8.3%, 0.52, -24% | +7.2%, 0.44, -43% |
| Trend alone (10-month average) | 74% | +7.7%, 0.58, -20% | +6.9%, 0.44, -41% |

## 4. Before and during the long inversion

| Rule | 2000-2021: rule growth (Sharpe) | holding | 2022 - Nov 2026: rule growth (Sharpe) | holding | Months in T-bills 2022-2026 |
|---|---|---|---|---|---|
| Yield curve 10y-3m | +7.8% (0.49) | +7.9% (0.44) | -0.7% (-0.47) | +10.1% (0.45) | 42 of 59 |
| Yield curve 10y-2y | +8.0% (0.45) | +7.9% (0.44) | +4.6% (0.10) | +10.1% (0.45) | 26 of 59 |
| Sahm rule | +7.8% (0.53) | +7.9% (0.44) | +8.1% (0.34) | +10.1% (0.45) | 16 of 59 |
| Growth-trend | +11.0% (0.72) | +7.9% (0.44) | +5.1% (0.14) | +10.1% (0.45) | 4 of 59 |
| Any two of three | +9.4% (0.63) | +7.9% (0.44) | +3.3% (0.00) | +10.1% (0.45) | 20 of 59 |
| Trend alone (10-month average) | +8.1% (0.65) | +7.9% (0.44) | +5.8% (0.22) | +10.1% (0.45) | 15 of 59 |

$2,000 put in on Jan 3, 2022 (end of Nov 2026):

- Yield curve 10y-3m: $1,931 against $3,206 holding; 42 months in T-bills (2022-12 - 2026-05)
- Yield curve 10y-2y: $2,492 against $3,206 holding; 26 months in T-bills (2022-08 - 2024-09)
- Any two of three: $2,342 against $3,206 holding; 20 months in T-bills (2023-11 - 2026-04)

## 5. Sensitivities (shown, not tested)

| Rule | Same-close switch: rule (hold) growth | Revised unemployment data: growth, Sharpe (months that differ) | SPY instead of French: rule growth, Sharpe | SPY holding | Direction holds on SPY? |
|---|---|---|---|---|---|
| Yield curve 10y-3m | +6.3% (+8.3%) | - | +6.2%, 0.37 | +8.1%, 0.44 | Sharpe up: no; more money: no |
| Yield curve 10y-2y | +7.2% (+8.3%) | - | +6.8%, 0.38 | +8.1%, 0.44 | Sharpe up: no; more money: no |
| Sahm rule | +8.0% (+8.3%) | +8.1%, 0.52 (11) | +8.0%, 0.52 | +8.1%, 0.44 | Sharpe up: yes; more money: no |
| Growth-trend | +10.1% (+8.3%) | +9.2%, 0.57 (4) | +10.2%, 0.66 | +8.1%, 0.44 | Sharpe up: yes; more money: yes |
| Any two of three | +8.5% (+8.3%) | +8.3%, 0.53 (8) | +8.5%, 0.56 | +8.1%, 0.44 | Sharpe up: yes; more money: yes |
| Trend alone (10-month average) | +8.1% (+8.3%) | - | +7.6%, 0.57 | +8.1%, 0.44 | - |

## 6. Fit period (1949/1953/1976 - 1999): every setting tried

| Rule | From | Setting | Growth | Sharpe | Worst month-end fall | Time in T-bills | Switches | Holding: growth, Sharpe |
|---|---|---|---|---|---|---|---|---|
| YC3M | 1953-05 | L=0, H=0 | +13.7% | 0.663 | -29% | 13% | 24 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=0, H=6 | +13.7% | 0.710 | -29% | 21% | 12 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=0, H=12 **(frozen)** | +13.4% | 0.727 | -29% | 27% | 10 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=0, H=18 | +12.2% | 0.642 | -29% | 32% | 10 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=6, H=0 | +13.9% | 0.640 | -31% | 5% | 8 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=6, H=6 | +14.1% | 0.703 | -29% | 13% | 24 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=6, H=12 | +13.0% | 0.671 | -29% | 21% | 12 | +13.0%, 0.566 |
| YC3M | 1953-05 | L=6, H=18 | +11.7% | 0.584 | -29% | 27% | 10 | +13.0%, 0.566 |
| YC2Y | 1976-07 | L=0, H=0 **(frozen)** | +16.9% | 0.759 | -29% | 17% | 14 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=0, H=6 | +15.6% | 0.755 | -29% | 28% | 6 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=0, H=12 | +13.8% | 0.645 | -29% | 35% | 6 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=0, H=18 | +13.3% | 0.617 | -29% | 41% | 5 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=6, H=0 | +16.5% | 0.707 | -29% | 8% | 4 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=6, H=6 | +15.7% | 0.687 | -29% | 17% | 14 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=6, H=12 | +14.3% | 0.638 | -29% | 28% | 6 | +16.1%, 0.653 |
| YC2Y | 1976-07 | L=6, H=18 | +13.8% | 0.611 | -29% | 34% | 5 | +16.1%, 0.653 |
| SAHM | 1949-08 | theta=0.3 **(frozen)** | +9.4% | 0.419 | -29% | 33% | 31 | +13.5%, 0.625 |
| SAHM | 1949-08 | theta=0.4 | +9.2% | 0.401 | -29% | 29% | 25 | +13.5%, 0.625 |
| SAHM | 1949-08 | theta=0.5 | +8.7% | 0.350 | -39% | 26% | 23 | +13.5%, 0.625 |
| GT | 1949-05 | p=8, n=6 | +13.2% | 0.667 | -29% | 12% | 49 | +13.5%, 0.627 |
| GT | 1949-05 | p=8, n=12 | +13.6% | 0.683 | -29% | 10% | 39 | +13.5%, 0.627 |
| GT | 1949-05 | p=10, n=6 | +13.6% | 0.690 | -29% | 11% | 47 | +13.5%, 0.627 |
| GT | 1949-05 | p=10, n=12 **(frozen)** | +14.0% | 0.707 | -29% | 9% | 31 | +13.5%, 0.627 |
| GT | 1949-05 | p=12, n=6 | +13.3% | 0.670 | -29% | 11% | 43 | +13.5%, 0.627 |
| GT | 1949-05 | p=12, n=12 | +13.8% | 0.698 | -29% | 10% | 31 | +13.5%, 0.627 |
| ANY2 | 1953-05 | - (shown) | +12.5% | 0.598 | -29% | 16% | 24 | +13.0%, 0.566 |
| TREND | 1927-05 | p=10 (shown) | +10.1% | 0.525 | -46% | 28% | 108 | +10.8%, 0.445 |

## 7. Track record at each recession since 1950

Months from the month the signal switched on (as known at the time) to the NBER peak: positive = warning before the peak, negative = after it. Window: 24 months before the peak to the trough. "on since earlier" = still on from an older episode when the window opened. n/a = no data yet.

| Recession (peak - trough) | YC3M raw (10y-3m < 0) | YC2Y raw (10y-2y < 0) | SAHM raw (>= 0.5) | GT (default) | YC3M frozen | SAHM frozen (0.3) | ANY2 |
|---|---|---|---|---|---|---|---|
| 1953-07 - 1954-05 | n/a | n/a | -6 | missed | n/a | 18 | n/a |
| 1957-08 - 1958-04 | missed | n/a | -5 | 6 | missed | 11 | 5 |
| 1960-04 - 1961-02 | missed | n/a | 3 (on since earlier) | -1 (on since earlier) | missed | 4 (on since earlier) | -6 (on since earlier) |
| 1969-12 - 1970-11 | 11 | n/a | 0 | 5 | 11 (on since earlier) | 1 (on since earlier) | 5 (on since earlier) |
| 1973-11 - 1975-03 | 4 | n/a | -6 (on since earlier) | 24 | 4 | -5 (on since earlier) | 24 |
| 1980-01 - 1980-07 | 13 | 15 | -5 | -3 | 13 | -3 | -3 |
| 1981-07 - 1982-11 | 8 (on since earlier) | 9 (on since earlier) | 13 | 15 | on since earlier | 15 | 15 |
| 1990-07 - 1991-03 | 12 | 17 | -6 | 5 | 12 | -4 | 5 |
| 2001-03 - 2001-11 | 7 | 12 | -5 | 0 | 7 | -2 | 0 |
| 2007-12 - 2009-06 | 15 | 21 | -6 | -1 | 15 | -2 | -1 |
| 2020-02 - 2020-04 | 7 | missed | missed | missed | 7 | missed | missed |

## 8. Bear markets since 1950 (falls of 20%+ in the total-return index)

Months from the switch-on to the market's peak (window: 12 months before the peak to the trough); "out at trough" = the signal was on in the trough's month.

| Bear market (peak - trough, fall) | YC3M raw (10y-3m < 0) | YC2Y raw (10y-2y < 0) | SAHM raw (>= 0.5) | GT (default) | YC3M frozen | SAHM frozen (0.3) | ANY2 |
|---|---|---|---|---|---|---|---|
| 1957-07-15 - 1957-10-22 (-21%) | missed | n/a | missed | 5, out at trough | missed | 10, out at trough | 4, out at trough |
| 1961-12-12 - 1962-06-26 (-28%) | missed | n/a | 12 | missed | missed | on since earlier | missed |
| 1966-02-09 - 1966-10-07 (-20%) | 0, out at trough | n/a | missed | missed | 0, out at trough | missed | missed |
| 1968-11-29 - 1970-05-26 (-37%) | -2 | n/a | -13, out at trough | -8, out at trough | -2 (on since earlier), out at trough | 12, out at trough | 12, out at trough |
| 1973-01-11 - 1974-10-03 (-48%) | -6, out at trough | n/a | -16, out at trough | -14, out at trough | -6, out at trough | -15 (on since earlier), out at trough | -14, out at trough |
| 1981-08-11 - 1982-08-12 (-20%) | 9 | 10 | -5 (on since earlier), out at trough | -3, out at trough | on since earlier, out at trough | -4 (on since earlier), out at trough | -3 (on since earlier), out at trough |
| 1987-08-25 - 1987-12-04 (-33%) | missed | missed | missed | missed | missed | on since earlier | missed |
| 1990-07-16 - 1990-10-11 (-21%) | 12 | 10 (on since earlier) | missed | 5, out at trough | 12, out at trough | missed | 5, out at trough |
| 1998-07-17 - 1998-10-08 (-22%) | missed | 0 | missed | missed | missed | missed | missed |
| 2000-03-24 - 2002-10-09 (-49%) | -5 | 0 | -17, out at trough | -12, out at trough | -5 | -14, out at trough | -12, out at trough |
| 2007-10-09 - 2009-03-09 (-55%) | on since earlier | 4 (on since earlier) | -8, out at trough | -3, out at trough | on since earlier | -4, out at trough | -3, out at trough |
| 2018-09-20 - 2018-12-24 (-20%) | missed | missed | missed | missed | missed | missed | missed |
| 2020-02-19 - 2020-03-23 (-34%) | 7, out at trough | missed | missed | missed | 7, out at trough | missed | missed |
| 2021-11-08 - 2022-10-14 (-26%) | missed | -9, out at trough | on since earlier | missed | on since earlier | on since earlier | on since earlier |

**The frozen rules' fall over each bear market (market's peak close to its trough close):**

| Bear market | Market | Yield curve 10y-3m | Yield curve 10y-2y | Sahm rule | Growth-trend | Any two of three |
|---|---|---|---|---|---|---|
| 1957-07-15 - 1957-10-22 | -21% | -21% | n/a | -7% | -12% | -12% |
| 1961-12-12 - 1962-06-26 | -28% | -28% | n/a | -24% | -28% | -28% |
| 1966-02-09 - 1966-10-07 | -20% | +3% | n/a | -20% | -20% | -20% |
| 1968-11-29 - 1970-05-26 | -37% | +6% | n/a | -6% | -7% | -2% |
| 1973-01-11 - 1974-10-03 | -48% | -10% | n/a | -19% | -16% | -16% |
| 1981-08-11 - 1982-08-12 | -20% | +13% | -6% | +3% | -1% | +2% |
| 1987-08-25 - 1987-12-04 | -33% | -33% | -33% | -33% | -33% | -33% |
| 1990-07-16 - 1990-10-11 | -21% | +2% | -21% | -21% | -12% | -12% |
| 1998-07-17 - 1998-10-08 | -22% | -22% | -16% | -22% | -22% | -22% |
| 2000-03-24 - 2002-10-09 | -49% | -32% | -38% | -18% | -25% | -23% |
| 2007-10-09 - 2009-03-09 | -55% | -45% | -55% | -9% | -5% | -5% |
| 2018-09-20 - 2018-12-24 | -20% | -20% | -20% | -20% | -20% | -20% |
| 2020-02-19 - 2020-03-23 | -34% | +0% | -34% | -34% | -34% | -34% |
| 2021-11-08 - 2022-10-14 | -26% | -26% | -15% | -26% | -26% | -26% |

## 9. False alarms since 1950

On-episodes (gaps of up to 3 months merged) that started neither within 24 months before a recession or during one, nor within 12 months before a bear market or during one. "Late" = switched on within 12 months after a recession had already ended.

- **YC3M raw (10y-3m < 0)**: 1 of 12 episodes (0 of them late): 2022-12 to 2025-05
- **YC2Y raw (10y-2y < 0)**: 0 of 8 episodes (0 of them late): none
- **SAHM raw (>= 0.5)**: 3 of 14 episodes (2 of them late): 1950-01 to 1950-06 (late), 2020-06 to 2021-05 (late), 2024-09 to 2024-11
- **GT (default)**: 4 of 16 episodes (1 of them late): 2020-05 to 2020-05 (late), 2023-11 to 2023-11, 2025-04 to 2025-05, 2026-04 to 2026-04
- **YC3M frozen**: 1 of 9 episodes (0 of them late): 2022-12 to 2026-05
- **SAHM frozen (0.3)**: 7 of 22 episodes (2 of them late): 1950-01 to 1950-07 (late), 1976-10 to 1977-02, 1986-06 to 1986-08, 2003-08 to 2003-12, 2020-05 to 2021-05 (late), 2023-12 to 2025-03, 2026-01 to 2026-03
- **ANY2**: 3 of 15 episodes (1 of them late): 2020-05 to 2021-03 (late), 2023-11 to 2025-05, 2026-01 to 2026-04

## 10. Calendar years (decision months Jan-Dec; 2026 to Nov)

| Year | Hold | Yield curve 10y-3m | Yield curve 10y-2y | Sahm rule | Growth-trend | Any two of three | Trend alone (10-month average) |
|---|---|---|---|---|---|---|---|
| 2000 | -14% | +0% | +5% | -14% | -14% | -14% | -12% |
| 2001 | -8% | +4% | -14% | +1% | -0% | -0% | +4% |
| 2002 | -18% | -17% | -18% | +3% | -4% | -1% | -5% |
| 2003 | +26% | +26% | +26% | +16% | +37% | +33% | +24% |
| 2004 | +11% | +11% | +11% | +11% | +11% | +11% | +8% |
| 2005 | +8% | +8% | +8% | +8% | +8% | +8% | +8% |
| 2006 | +14% | +6% | +4% | +14% | +14% | +14% | +14% |
| 2007 | +4% | +5% | +2% | +4% | +4% | +4% | +4% |
| 2008 | -34% | -26% | -34% | -2% | +2% | +2% | +2% |
| 2009 | +27% | +27% | +27% | +0% | +22% | +22% | +22% |
| 2010 | +17% | +17% | +17% | +20% | +17% | +17% | -0% |
| 2011 | +1% | +1% | +1% | +1% | +1% | +1% | -5% |
| 2012 | +18% | +18% | +18% | +18% | +18% | +18% | +12% |
| 2013 | +30% | +30% | +30% | +30% | +30% | +30% | +30% |
| 2014 | +13% | +13% | +13% | +13% | +13% | +13% | +13% |
| 2015 | -1% | -1% | -1% | -1% | -1% | -1% | -9% |
| 2016 | +16% | +16% | +16% | +16% | +16% | +16% | +13% |
| 2017 | +21% | +21% | +21% | +21% | +21% | +21% | +21% |
| 2018 | -5% | -5% | -5% | -5% | -5% | -5% | -7% |
| 2019 | +32% | +21% | +32% | +32% | +32% | +32% | +8% |
| 2020 | +21% | +1% | +21% | -13% | +11% | -13% | +21% |
| 2021 | +27% | +16% | +27% | +12% | +27% | +16% | +27% |
| 2022 | -21% | -15% | -14% | -21% | -21% | -21% | -11% |
| 2023 | +27% | +5% | +5% | +23% | +16% | +13% | +7% |
| 2024 | +26% | +5% | +8% | +7% | +26% | +7% | +26% |
| 2025 | +19% | +5% | +19% | +26% | +13% | +20% | +13% |
| 2026 | +7% | -2% | +7% | +12% | -2% | +3% | -2% |

## 11. Before and after the signals became famous ($2,000, chained calendar years; added after the verdict, descriptive)

Growth-trend was published in 2016 and the Sahm rule in 2019; the 10y-3m curve's record was published in 1991-1998 (before the scored years).

| Years | Hold | Yield curve 10y-3m | Yield curve 10y-2y | Sahm rule | Growth-trend | Any two of three | Trend alone (10-month average) |
|---|---|---|---|---|---|---|---|
| 2000-2015 | $3,954 | $5,534 | $4,027 | $6,013 | $8,075 | $8,056 | $5,295 |
| 2016-2026 | $8,698 | $3,652 | $6,761 | $5,056 | $6,334 | $4,200 | $5,582 |
| 2019-2026 | $6,497 | $2,728 | $5,050 | $3,777 | $4,732 | $3,138 | $4,372 |
