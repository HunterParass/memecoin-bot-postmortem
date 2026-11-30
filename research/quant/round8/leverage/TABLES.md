# Leverage with a 200-day filter: all tables

Made by report.py from results.json (scored, real funds) and train_results.json (fit years, simulated funds). Yearly = compound growth a year; Sharpe = monthly, above T-bills, a year; worst fall = deepest peak-to-trough drop of the daily value. P values: one-sided; the bar is 0.01 for each.

## 1. Scored: 2016-09-01 to 2026-11-27 (real funds, computed once)

| Test | Strategy | $2,000 became | Yearly | Sharpe | Worst fall | 2020 fall | 2022 fall | Time in | Switches a year | Worst day while in | P_boot return | P_boot Sharpe | P_rand return | P_rand Sharpe | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| - | Hold SPY | $7,892 | +14.3% | 0.80 | -34% | -34% | -24% | 100% | 0 | -10.9% | - | - | - | - | benchmark |
| - | Hold QQQ | $11,994 | +19.1% | 0.89 | -35% | -29% | -35% | 100% | 0 | -12.0% | - | - | - | - | benchmark |
| T1 | SPY-2x: S&P above 200-day -> SSO, else T-bills | $7,771 | +14.2% | 0.57 | -44% | -24% | -36% | 84% | 5.0 | -11.6% | 0.521 | 0.882 | 0.840 | 0.688 | no evidence |
| T2 | SPY-3x: S&P above 200-day -> UPRO, else T-bills | $11,375 | +18.5% | 0.59 | -59% | -34% | -49% | 84% | 5.0 | -17.5% | 0.347 | 0.864 | 0.694 | 0.607 | more return, not more per unit of risk |
| T3 | QQQ-2x: Nasdaq-100 above 200-day -> QLD, else T-bills | $21,010 | +25.8% | 0.81 | -45% | -41% | -39% | 84% | 4.4 | -18.7% | 0.167 | 0.649 | 0.402 | 0.249 | more return, not more per unit of risk |
| T4 | QQQ-3x: Nasdaq-100 above 200-day -> TQQQ, else T-bills | $39,451 | +33.8% | 0.80 | -61% | -57% | -52% | 84% | 4.4 | -27.6% | 0.148 | 0.671 | 0.290 | 0.213 | more return, not more per unit of risk |
| T5 | Same-risk fixed leverage: SPY + SSO mix, no timing | $10,447 | +17.5% | 0.75 | -45% | -45% | -34% | 100% | 0.0 | -15.5% | 0.069 | 1.000 | - | - | more return, not more per unit of risk |

T5's leverage L = 1.4 (fit years: T1's volatility / holding SPY's = 1.363).

Random timing (10,000 shuffles of each rule's own in- and out-spells): median and 99th percentile.

| Test | Rule yearly (monthly growth) | Random median | Random 99th pct | Rule Sharpe | Random median | Random 99th pct |
|---|---|---|---|---|---|---|
| T1 | +14.2% | +17.6% | +27.7% | 0.57 | 0.62 | 0.96 |
| T2 | +18.5% | +21.3% | +39.8% | 0.59 | 0.62 | 0.97 |
| T3 | +25.8% | +24.6% | +40.6% | 0.81 | 0.72 | 1.12 |
| T4 | +33.8% | +28.9% | +56.6% | 0.80 | 0.69 | 1.08 |

## 2. Scored: the leveraged funds held with no filter (the warning case)

| Fund | $2,000 became | Yearly | Sharpe | Volatility | Worst fall | 2020 fall | 2022 fall | Worst day |
|---|---|---|---|---|---|---|---|---|
| SPY | $7,892 | +14.3% | 0.80 | 18% | -34% | -34% | -24% | -10.9% (2020-03-16) |
| SSO | $14,728 | +21.5% | 0.71 | 36% | -59% | -59% | -47% | -23.4% (2020-03-16) |
| UPRO | $20,965 | +25.8% | 0.68 | 54% | -77% | -77% | -64% | -34.9% (2020-03-16) |
| QQQ | $11,994 | +19.1% | 0.89 | 23% | -35% | -29% | -35% | -12.0% (2020-03-16) |
| QLD | $28,073 | +29.4% | 0.80 | 45% | -64% | -52% | -63% | -24.3% (2020-03-16) |
| TQQQ | $40,688 | +34.2% | 0.75 | 67% | -82% | -70% | -81% | -34.5% (2020-03-16) |
| BIL | $2,526 | +2.3% | -1.20 | 0% | -0% | -0% | -0% | -0.0% (2016-11-11) |

BIL's Sharpe is negative because it is measured against the T-bill rate itself: it earned the rate less its fee, with almost no ups and downs.

## 3. Scored: each rule against a fixed mix with the same volatility (no timing)

| Test | Rule yearly | Rule worst fall | Same-volatility mix | Mix $2,000 | Mix yearly | Mix Sharpe | Mix worst fall | P rule beats mix (return) | P (Sharpe) |
|---|---|---|---|---|---|---|---|---|---|
| T1 | +14.2% | -44% | 64% SPY + 36% SSO | $10,163 | +17.2% | 0.75 | -44% | 0.748 | 0.818 |
| T2 | +18.5% | -59% | 98% SSO + 2% UPRO | $14,885 | +21.7% | 0.71 | -60% | 0.674 | 0.718 |
| T3 | +25.8% | -45% | 48% QQQ + 52% QLD | $19,669 | +25.0% | 0.82 | -52% | 0.434 | 0.493 |
| T4 | +33.8% | -61% | 72% QLD + 28% TQQQ | $32,460 | +31.3% | 0.78 | -70% | 0.372 | 0.398 |

T1 against T5 (the fixed 1.4x mix): P(T1 ahead on return) = 0.771, on Sharpe = 0.816.

## 4. Scored: sensitivities (shown, not tested)

| Test | Version | $2,000 became | Yearly | Sharpe | Worst fall | Switches a year |
|---|---|---|---|---|---|---|
| T1 | as tested (next close, 0.10% a side) | $7,771 | +14.2% | 0.57 | -44% | 5.0 |
| T1 | same close (paper; not doable) | $9,564 | +16.5% | 0.66 | -39% | 5.0 |
| T1 | a day late | $6,851 | +12.8% | 0.52 | -42% | 5.0 |
| T1 | no trading costs | $8,606 | +15.3% | 0.61 | -42% | 5.0 |
| T1 | trading costs doubled | $7,015 | +13.0% | 0.53 | -46% | 5.0 |
| T1 | signal on the price index | $8,734 | +15.5% | 0.64 | -43% | 5.6 |
| T2 | as tested (next close, 0.10% a side) | $11,375 | +18.5% | 0.59 | -59% | 5.0 |
| T2 | same close (paper; not doable) | $15,541 | +22.2% | 0.67 | -52% | 5.0 |
| T2 | a day late | $9,229 | +16.1% | 0.53 | -57% | 5.0 |
| T2 | no trading costs | $12,597 | +19.7% | 0.61 | -57% | 5.0 |
| T2 | trading costs doubled | $10,269 | +17.3% | 0.56 | -60% | 5.0 |
| T2 | signal on the price index | $13,665 | +20.6% | 0.65 | -57% | 5.6 |
| T3 | as tested (next close, 0.10% a side) | $21,010 | +25.8% | 0.81 | -45% | 4.4 |
| T3 | same close (paper; not doable) | $18,422 | +24.2% | 0.76 | -43% | 4.4 |
| T3 | a day late | $31,072 | +30.7% | 0.94 | -39% | 4.4 |
| T3 | no trading costs | $22,991 | +26.9% | 0.84 | -44% | 4.4 |
| T3 | trading costs doubled | $19,197 | +24.7% | 0.78 | -47% | 4.4 |
| T3 | signal on the price index | $22,259 | +26.5% | 0.84 | -41% | 3.8 |
| T4 | as tested (next close, 0.10% a side) | $39,451 | +33.8% | 0.80 | -61% | 4.4 |
| T4 | same close (paper; not doable) | $33,906 | +31.8% | 0.76 | -57% | 4.4 |
| T4 | a day late | $69,357 | +41.4% | 0.93 | -53% | 4.4 |
| T4 | no trading costs | $43,170 | +35.0% | 0.82 | -60% | 4.4 |
| T4 | trading costs doubled | $36,046 | +32.6% | 0.78 | -62% | 4.4 |
| T4 | signal on the price index | $43,189 | +35.0% | 0.82 | -57% | 3.8 |
| 1x | filter on SPY itself (no leverage) | $4,856 | +9.1% | 0.57 | -25% | 5.0 |
| 1x | filter on QQQ itself (no leverage) | $8,703 | +15.4% | 0.84 | -25% | 4.4 |

## 5. Scored: calendar years

| Year | SPY | T1 SSO rule | T2 UPRO rule | QQQ | T3 QLD rule | T4 TQQQ rule | SSO held | UPRO held | QLD held | TQQQ held |
|---|---|---|---|---|---|---|---|---|---|---|
| 2016 (Sep-Dec) | +4% | +7% | +10% | +2% | +4% | +5% | +7% | +10% | +4% | +5% |
| 2017 | +22% | +44% | +71% | +33% | +70% | +118% | +44% | +71% | +70% | +118% |
| 2018 | -5% | -14% | -23% | -0% | +6% | +4% | -15% | -25% | -8% | -20% |
| 2019 | +31% | +25% | +37% | +39% | +34% | +51% | +63% | +102% | +82% | +134% |
| 2020 | +18% | +32% | +45% | +48% | +69% | +96% | +22% | +10% | +89% | +110% |
| 2021 | +29% | +61% | +99% | +27% | +55% | +83% | +61% | +99% | +55% | +83% |
| 2022 | -18% | -35% | -48% | -33% | -37% | -50% | -39% | -57% | -61% | -79% |
| 2023 | +26% | +17% | +21% | +55% | +62% | +93% | +47% | +69% | +118% | +198% |
| 2024 | +25% | +43% | +64% | +26% | +43% | +58% | +43% | +64% | +43% | +58% |
| 2025 | +18% | +13% | +16% | +21% | +21% | +26% | +26% | +32% | +30% | +34% |
| 2026 | +8% | -9% | -17% | +6% | -10% | -20% | +8% | +7% | +2% | -7% |

## 6. Scored: what each fund lost to volatility decay and costs (log growth, a year)

Decay = k x the index's log growth minus a cost-free daily k x fund's; costs = the cost-free fund minus the real fund (fee, borrowing, tracking).

| Fund | k | Index vol | Index log growth | k x index | Cost-free kx | Real fund | Decay | Formula (k^2-k)/2 x var | Costs | Real fund, simple yearly | k x index, simple yearly |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SSO | 2 | 18% | +13.5% | +27.0% | +23.6% | +19.5% | -3.3% | -3.3% | -4.1% | +21.5% | +28.9% |
| UPRO | 3 | 18% | +13.5% | +40.5% | +30.4% | +22.9% | -10.1% | -9.9% | -7.4% | +25.8% | +43.3% |
| QLD | 2 | 23% | +17.7% | +35.4% | +30.1% | +25.8% | -5.2% | -5.2% | -4.3% | +29.4% | +38.7% |
| TQQQ | 3 | 23% | +17.7% | +53.1% | +37.3% | +29.4% | -15.8% | -15.6% | -7.8% | +34.2% | +58.1% |

## 7. The simulation against the real funds

| Fund | Spread fitted (a year) | In-sample days | In-sample tracking error | In-sample mean abs yearly gap | Out-of-sample gap a year (sim - real, log) | Out-of-sample tracking error | Out-of-sample worst yearly gap |
|---|---|---|---|---|---|---|---|
| SSO | +0.65% | 2567 (from 2006-06-22) | 5.05% | 0.45% | +0.11% | 1.72% | +0.71% |
| UPRO | +0.46% | 1809 (from 2009-06-26) | 3.72% | 0.54% | +0.69% | 2.79% | +1.93% |
| QLD | +1.07% | 2567 (from 2006-06-22) | 5.32% | 0.60% | -0.10% | 1.64% | -0.61% |
| TQQQ | +0.52% | 1650 (from 2010-02-12) | 2.84% | 0.31% | +0.98% | 3.08% | +3.59% |

## 8a. Fit years, simulated: 1928-10-22 to 2016-08-31 (S&P 500)

| Strategy | $2,000 became | Yearly | Sharpe | Volatility | Worst fall | 1929-32 | 1987 | 2000-02 | 2008 | Time in | Switches a year | Worst day while in | P_boot return | P_boot Sharpe | P_rand return | P_rand Sharpe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hold SPY (index - fee) | $5.2 million | +9.4% | 0.39 | 19% | -84% | -84% | -33% | -48% | -55% | 100% | 0.0 | -20.5% | - | - | - | - |
| Filter 1x (SPY / T-bills) | $3.6 million | +8.9% | 0.47 | 13% | -48% | -22% | -33% | -13% | -18% | 71% | 5.5 | -20.6% (1987-10-19) | - | - | - | - |
| Hold SSO (no filter) | $8.7 million | +10.0% | 0.35 | 38% | -98% | -98% | -61% | -79% | -84% | 100% | 0.0 | -41.0% | - | - | - | - |
| Filter -> SSO | $88.3 million | +12.9% | 0.47 | 26% | -76% | -40% | -59% | -29% | -32% | 71% | 5.5 | -41.1% (1987-10-19) | 0.067 | 0.185 | 0.0055 | 0.0015 |
| Hold UPRO (no filter) | $1.5 million | +7.9% | 0.36 | 57% | -100% | -100% | -80% | -92% | -96% | 100% | 0.0 | -61.5% | - | - | - | - |
| Filter -> UPRO | $949.6 million | +16.0% | 0.50 | 39% | -91% | -56% | -78% | -43% | -44% | 71% | 5.5 | -61.6% (1987-10-19) | 0.053 | 0.127 | 0.0025 | 0.0010 |
| T5: fixed 1.4x mix | $9.4 million | +10.1% | 0.37 | 26% | -93% | -93% | -45% | -63% | -70% | 100% | 0.0 | -28.0% | 0.238 | 1.000 | - | - |

| Filter | Version | $2,000 became | Yearly | Sharpe | Worst fall | Switches a year |
|---|---|---|---|---|---|---|
| -> SSO | as tested | $88.3 million | +12.9% | 0.47 | -76% | 5.5 |
| -> SSO | same close | $270.4 million | +14.4% | 0.53 | -75% | 5.5 |
| -> SSO | a day late | $132.5 million | +13.5% | 0.49 | -72% | 5.5 |
| -> SSO | no trading costs | $232.7 million | +14.2% | 0.52 | -75% | 5.5 |
| -> SSO | costs doubled | $33.4 million | +11.7% | 0.43 | -77% | 5.5 |
| -> SSO | price-index signal | $134.1 million | +13.5% | 0.51 | -81% | 6.1 |
| -> UPRO | as tested | $949.6 million | +16.0% | 0.50 | -91% | 5.5 |
| -> UPRO | same close | $6.1 billion | +18.5% | 0.55 | -90% | 5.5 |
| -> UPRO | a day late | $1.7 billion | +16.8% | 0.52 | -88% | 5.5 |
| -> UPRO | no trading costs | $2.5 billion | +17.3% | 0.53 | -91% | 5.5 |
| -> UPRO | costs doubled | $359.6 million | +14.8% | 0.47 | -91% | 5.5 |
| -> UPRO | price-index signal | $2.6 billion | +17.4% | 0.53 | -93% | 6.1 |

## 8b. Fit years, simulated: 1986-07-22 to 2016-08-31 (Nasdaq-100)

| Strategy | $2,000 became | Yearly | Sharpe | Volatility | Worst fall | 1929-32 | 1987 | 2000-02 | 2008 | Time in | Switches a year | Worst day while in | P_boot return | P_boot Sharpe | P_rand return | P_rand Sharpe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hold QQQ (index - fee) | $72,712 | +12.7% | 0.48 | 27% | -83% | - | -40% | -83% | -53% | 100% | 0.0 | -15.1% | - | - | - | - |
| Filter 1x (QQQ / T-bills) | $28,913 | +9.3% | 0.39 | 19% | -38% | - | -27% | -32% | -19% | 73% | 7.7 | -15.2% (1987-10-19) | - | - | - | - |
| Hold QLD (no filter) | $70,074 | +12.5% | 0.43 | 53% | -99% | - | -67% | -99% | -83% | 100% | 0.0 | -30.2% | - | - | - | - |
| Filter -> QLD | $59,325 | +11.9% | 0.40 | 38% | -67% | - | -49% | -62% | -35% | 73% | 7.7 | -30.4% (1987-10-19) | 0.551 | 0.654 | 0.246 | 0.267 |
| Hold TQQQ (no filter) | $13,099 | +6.4% | 0.43 | 80% | -100% | - | -84% | -100% | -95% | 100% | 0.0 | -45.4% | - | - | - | - |
| Filter -> TQQQ | $60,658 | +12.0% | 0.42 | 56% | -85% | - | -66% | -81% | -48% | 73% | 7.7 | -45.5% (1987-10-19) | 0.533 | 0.593 | 0.143 | 0.219 |

| Filter | Version | $2,000 became | Yearly | Sharpe | Worst fall | Switches a year |
|---|---|---|---|---|---|---|
| -> QLD | as tested | $59,325 | +11.9% | 0.40 | -67% | 7.7 |
| -> QLD | same close | $70,482 | +12.6% | 0.41 | -86% | 7.7 |
| -> QLD | a day late | $31,697 | +9.6% | 0.35 | -81% | 7.7 |
| -> QLD | no trading costs | $94,396 | +13.7% | 0.44 | -65% | 7.7 |
| -> QLD | costs doubled | $37,249 | +10.2% | 0.36 | -69% | 7.7 |
| -> QLD | price-index signal | $63,846 | +12.2% | 0.41 | -71% | 8.0 |
| -> TQQQ | as tested | $60,658 | +12.0% | 0.42 | -85% | 7.7 |
| -> TQQQ | same close | $84,190 | +13.2% | 0.44 | -96% | 7.7 |
| -> TQQQ | a day late | $22,711 | +8.4% | 0.38 | -93% | 7.7 |
| -> TQQQ | no trading costs | $96,517 | +13.7% | 0.45 | -84% | 7.7 |
| -> TQQQ | costs doubled | $38,087 | +10.3% | 0.40 | -86% | 7.7 |
| -> TQQQ | price-index signal | $69,416 | +12.5% | 0.43 | -87% | 8.0 |

## 9. 2008 on the real funds (Oct 2007 - Mar 2009, worst fall inside the window)

| Fund | Filter rule, real fund + BIL | Fund held | SPY/QQQ held |
|---|---|---|---|
| SSO | -32% | -85% | -55% |
| QLD | -36% | -83% | -53% |

## 10. For comparison: crypto held (Yahoo daily closes, to the same last day)

| Asset | From | $2,000 became | Yearly | Worst fall |
|---|---|---|---|---|
| BTC-USD | 2016-08-31 | $208,060 | +57.4% | -83% |
| SOL-USD | 2020-04-10 | $150,528 | +91.9% | -96% |

SPY over SOL's span: $2,000 became $5,727.
