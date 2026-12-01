# Tables: split and buyback drift (all numbers from results.json, train_results.json, checks.json)

X (fitted on 2004-2014 events) = **0.5%** of market value. Scored span 2015-01-02 to 2026-11-27. Bar: both means > 0, each P < 0.01. Passed: none.

## Scored events (entries 2015 - Nov 2026), net of costs

| Rule | Trades | a year | Mean net | Median net | Beat SPY | vs SPY (P) | vs random stocks (P) | Random at least as good |
|---|---|---|---|---|---|---|---|---|
| V1 Splits, 3 months | 77 | 6.6 | +0.23% | +1.30% | 47% | -2.44% (0.924) | -1.14% (0.725) | 78.5% |
| V2 Splits, 12 months | 71 | 6.5 | +4.50% | +3.28% | 42% | -7.98% (0.998) | -4.96% (0.862) | 94.0% |
| V3 Buybacks >= X%, 12 months | 230 | 21.1 | +12.47% | +13.75% | 52% | -0.97% (0.587) | +0.64% (0.190) | 38.4% |
| V4 All buybacks, 3 months | 972 | 83.3 | +2.82% | +2.10% | 45% | -0.75% (0.960) | +0.31% (0.223) | 23.5% |
| V5 Splits + buybacks >= X%, 12 months | 301 | 27.6 | +10.59% | +11.32% | 50% | -2.62% (0.863) | -0.62% (0.479) | 66.8% |

P = block bootstrap over months of entry (share of resamples with mean <= 0). "Random at least as good" = share of 2,000 random same-industry, same-size portfolios (same days) whose mean excess over SPY was at least the rule's (the uncentred position).

## Fitting events (entries 2004-2014), net of costs

| Rule | Trades | a year | Mean net | Median net | Beat SPY | vs SPY (P) | vs random stocks (P) |
|---|---|---|---|---|---|---|---|
| V1 Splits, 3 months | 99 | 9.0 | +4.36% | +3.12% | 56% | +1.89% (0.058) | +2.08% (0.046) |
| V2 Splits, 12 months | 99 | 9.0 | +17.52% | +15.20% | 63% | +8.56% (0.000) | +4.44% (0.009) |
| V3 Buybacks >= X%, 12 months | 80 | 7.3 | +20.16% | +21.20% | 62% | +5.77% (0.060) | +4.16% (0.091) |
| V4 All buybacks, 3 months | 675 | 61.4 | +2.85% | +3.21% | 51% | +0.85% (0.021) | +0.71% (0.025) |
| V5 Splits + buybacks >= X%, 12 months | 178 | 16.2 | +18.45% | +18.30% | 62% | +7.08% (0.000) | +4.06% (0.005) |

## Cost stress (every stock cost doubled), scored events

| Rule | Mean net | vs SPY (P) | vs random (P) |
|---|---|---|---|
| V1 | -0.13% | -2.80% (0.950) | -1.24% (0.743) |
| V2 | +4.13% | -8.35% (0.998) | -5.06% (0.847) |
| V3 | +12.04% | -1.40% (0.676) | +0.65% (0.161) |
| V4 | +2.42% | -1.15% (0.997) | +0.18% (0.336) |
| V5 | +10.17% | -3.04% (0.909) | -0.60% (0.436) |

## Context: announcements outside earnings releases only (scored)

| Rule | Trades | Mean net | vs SPY (P) | vs random (P) |
|---|---|---|---|---|
| V1_not_in_earnings_release | 50 | -0.50% | -2.89% (0.920) | -1.76% (0.817) |
| V2_not_in_earnings_release | 46 | +3.41% | -8.26% (0.978) | -5.68% (0.906) |
| V3_not_in_earnings_release | 90 | +16.80% | +2.43% (0.210) | +3.60% (0.027) |
| V4_not_in_earnings_release | 395 | +2.56% | -1.17% (0.948) | +0.04% (0.468) |
| V5_not_in_earnings_release | 136 | +12.27% | -1.19% (0.665) | +0.18% (0.342) |

## The average path after the announcement, by era (gross, before costs)

Announcement = from the last close before the filing to the entry close. Then from the entry close to +N trading days. "vs SPY" and "vs random" are mean differences.

**splits**

| Era | Events | Announcement vs SPY | +5 vs SPY | +21 vs SPY | +63 vs SPY | +63 vs random | +126 vs SPY | +252 vs SPY | +252 vs random |
|---|---|---|---|---|---|---|---|---|---|
| 2004-2008 | 67 | +1.10% | +1.54% | +3.54% | +3.57% | +3.57% | +5.68% | +10.30% | +4.85% |
| 2009-2015 | 43 | +1.35% | +0.81% | +1.69% | +1.71% | +1.19% | +4.42% | +3.46% | +1.75% |
| 2016-2020 | 21 | +2.08% | -0.14% | -1.27% | -5.40% | -6.26% | -8.08% | -10.91% | -13.28% |
| 2021-2026 | 46 | +1.60% | -1.12% | +0.29% | -2.87% | -0.69% | -0.89% | -6.49% | -0.59% |

**buybacks_all**

| Era | Events | Announcement vs SPY | +5 vs SPY | +21 vs SPY | +63 vs SPY | +63 vs random | +126 vs SPY | +252 vs SPY | +252 vs random |
|---|---|---|---|---|---|---|---|---|---|
| 2004-2008 | 300 | +0.58% | +0.17% | +0.66% | +1.40% | +1.36% | +1.12% | +0.81% | -0.48% |
| 2009-2015 | 463 | +0.59% | +0.22% | +0.48% | +0.97% | +0.20% | +1.59% | +4.35% | +2.15% |
| 2016-2020 | 372 | +1.07% | +0.07% | +0.18% | -0.27% | +0.10% | +0.50% | -1.38% | -0.05% |
| 2021-2026 | 543 | +0.94% | +0.10% | +0.16% | -0.44% | +0.65% | -1.64% | -2.14% | +1.50% |

**buybacks_size_ge_0.5**

| Era | Events | Announcement vs SPY | +5 vs SPY | +21 vs SPY | +63 vs SPY | +63 vs random | +126 vs SPY | +252 vs SPY | +252 vs random |
|---|---|---|---|---|---|---|---|---|---|
| 2004-2008 | 0 |  |  |  |  |  |  |  |  |
| 2009-2015 | 106 | +0.95% | +0.04% | +0.85% | +0.44% | +0.10% | +2.50% | +4.33% | +2.99% |
| 2016-2020 | 88 | +1.65% | -0.03% | +0.69% | -0.25% | -0.11% | +1.99% | +2.64% | +2.75% |
| 2021-2026 | 128 | +1.02% | -0.87% | -1.00% | -1.62% | -1.16% | -4.08% | -2.68% | -1.15% |

## Money: $2,000 from Jan 2, 2015 to Nov 27, 2026

| Rule | All open positions, equal weights: end | a year | worst fall | positions (mean / most) | 10 slots: end | a year | worst fall | signals taken / skipped |
|---|---|---|---|---|---|---|---|---|
| V1 | $1,162 | -4.5% | -61% | 1.6 / 7 | $2,410 | +1.6% | -12% | 78 / 0 |
| V2 | $5,082 | +8.2% | -35% | 6.2 / 15 | $2,620 | +2.3% | -34% | 72 / 6 |
| V3 | $10,160 | +14.6% | -43% | 20.1 / 31 | $9,619 | +14.1% | -28% | 105 / 137 |
| V4 | $7,414 | +11.6% | -43% | 20.7 / 40 | $5,449 | +8.8% | -40% | 441 / 562 |
| V5 | $7,918 | +12.3% | -41% | 26.3 / 40 | $7,348 | +11.6% | -39% | 111 / 209 |
| SPY | $8,606 | +13.0% | -34% | | | | | |
| T-bills | $2,566 | +2.1% | -0% | | | | | |

## Context: holding other things

| Holding | From | $2,000 became | a year | worst fall |
|---|---|---|---|---|
| BTC-USD | 2015-01-02 | $422,093 | +56.8% | -83% |
| SOL-USD | 2020-04-09 | $148,169 | +91.4% | -96% |
| SOL staked (+5% a year, assumed) | 2020-04-09 | $204,797 | +100.9% | -96% |
| SPY | 2015-01-02 | $8,606 | +13.0% | -34% |
| Memecoin rule (from the brief) | | about -5% a trade | | |

## Fitting the size threshold X (V3 on 2004-2014 events with a size; 12-month hold)

| X | V3 trades | V3 vs SPY | V3 vs random | V5 trades | V5 vs SPY | V5 vs random |
|---|---|---|---|---|---|---|
| 0.5% | 80 | +5.77% | +4.12% | 178 | +7.08% | +3.96% |
| 1.0% | 76 | +5.87% | +4.08% | 174 | +7.16% | +4.05% |
| 2.0% | 70 | +6.43% | +3.80% | 168 | +7.43% | +3.85% |
| 3.0% | 63 | +5.01% | +2.64% | 161 | +6.92% | +3.40% |
| 5.0% | 47 | +4.31% | +2.58% | 145 | +6.91% | +3.43% |
| 7.5% | 31 | +2.40% | +1.72% | 130 | +7.09% | +3.62% |
| 10.0% | 21 | -1.02% | -1.03% | 120 | +6.88% | +3.45% |

Chosen: X = 0.5% (highest mean excess over the null among X with >= 30 fitting events and both means > 0). Fitting buybacks: 675, with a size: 81.

## Completeness and data checks

**Splits: S&P 500 members' forward splits (Yahoo) with an announcement 8-K found**, by ex-date year (splits, found):

2004: 15/21, 2005: 21/24, 2006: 16/20, 2007: 13/16, 2008: 4/5, 2009: 1/1, 2010: 0/2, 2011: 7/11, 2012: 9/9, 2013: 9/9, 2014: 6/7, 2015: 10/10, 2016: 6/6, 2017: 4/4, 2018: 4/5, 2019: 2/2, 2020: 6/6, 2021: 8/8, 2022: 8/9, 2023: 3/4, 2024: 15/16, 2025: 5/5, 2026: 7/7

Ratio words found in the announcement filing: 100%. Days from announcement to ex-date (5/25/50/75/95th percentile): 16, 27, 36, 56, 104.

**Events by filing year** (events / priced / member / eligible / eligible with a size):

- Buybacks: 2003: 27/27/15/15/0, 2004: 59/59/33/33/0, 2005: 78/78/48/48/0, 2006: 104/104/77/75/0, 2007: 131/131/91/91/0, 2008: 93/93/53/53/0, 2009: 52/52/37/37/0, 2010: 77/77/49/49/3, 2011: 115/115/79/79/20, 2012: 80/80/56/56/17, 2013: 110/110/84/84/21, 2014: 113/113/70/70/20, 2015: 115/115/88/88/26, 2016: 107/107/79/79/11, 2017: 99/99/68/68/19, 2018: 128/128/100/100/28, 2019: 105/105/75/74/22, 2020: 78/78/51/51/10, 2021: 120/120/84/84/26, 2022: 118/118/78/78/15, 2023: 106/106/79/79/28, 2024: 128/128/95/95/24, 2025: 125/125/101/101/26, 2026: 135/135/107/106/11
- Splits: 2003: 3/3/2/2/0, 2004: 40/40/14/14/0, 2005: 48/48/22/22/0, 2006: 28/28/14/14/0, 2007: 31/31/14/14/0, 2008: 5/5/3/3/0, 2009: 3/3/1/1/0, 2010: 11/11/2/2/0, 2011: 12/12/6/6/0, 2012: 15/15/9/9/0, 2013: 14/14/9/9/0, 2014: 7/7/5/5/0, 2015: 15/15/11/11/0, 2016: 6/6/5/5/0, 2017: 5/5/4/4/0, 2018: 6/6/5/5/0, 2019: 2/2/1/1/0, 2020: 7/7/6/6/0, 2021: 10/10/8/8/0, 2022: 10/10/8/8/0, 2023: 4/4/4/4/0, 2024: 16/16/14/14/0, 2025: 6/6/5/5/0, 2026: 7/7/7/7/0

**XBRL authorised-amount changes (member companies, from 2011) with a buyback event from 100 days before to 15 days after** (changes, with event): 2011: 3/24, 2012: 13/34, 2013: 15/47, 2014: 17/50, 2015: 18/50, 2016: 12/53, 2017: 13/56, 2018: 16/73, 2019: 19/64, 2020: 5/41, 2021: 21/88, 2022: 14/70, 2023: 17/61, 2024: 20/61, 2025: 18/65, 2026: 11/49

**Survivorship gap.** Member events of searched companies without Yahoo prices: B: 0 of 1697 (0.0%); S: 0 of 179 (0.0%). The bigger gap is earlier: S&P 500 members the PEAD study could not map to an SEC company number (mostly taken over or bankrupt long ago) were never searched. Share of S&P 500 member-days covered by the searched companies, by year: 2004: 54%, 2005: 55%, 2006: 57%, 2007: 59%, 2008: 61%, 2009: 64%, 2010: 66%, 2011: 67%, 2012: 70%, 2013: 72%, 2014: 73%, 2015: 74%, 2016: 77%, 2017: 80%, 2018: 82%, 2019: 84%, 2020: 88%, 2021: 89%, 2022: 92%, 2023: 94%, 2024: 96%, 2025: 97%, 2026: 99%

**Buyback sizes**: {"5": 0.733, "25": 2.977, "50": 5.251, "75": 8.83, "95": 17.374} (percent of market value, 5/25/50/75/95th percentiles); sources {"usd": 332, "shares": 40}.

**Prices**: 620 companies priced, 1 without; member-days without prices 0.1%; broken-adjustment days zeroed 9; stitch cuts 0; split ex-days moving more than 25%: [].

**Nasdaq cross-check**: 150 tickers, 368934 stock-days; daily moves differ by more than 0.5 points on 0.35% of days and by more than 2 points on 0.12%; split ex-days (Yahoo, Nasdaq move): [['AMZN', '2022-06-06', 0.0199, 0.0199], ['APH', '2021-03-05', 0.0253, 0.0253], ['APH', '2024-06-12', 0.0219, 0.0219], ['APH', '2026-09-03', 0.0254, 0.0254], ['BALL', '2017-05-17', -0.0105, -0.0105], ['CMCSA', '2017-02-21', 0.0061, 0.0061], ['CMG', '2024-06-26', 0.003, 0.003], ['CRWD', '2026-07-02', 0.0041, 0.0041], ['CSX', '2021-06-29', -0.0067, -0.0067], ['CTAS', '2024-09-12', 0.0052, 0.0052], ['DECK', '2024-09-17', -0.0076, -0.0076], ['ETR', '2024-12-13', 0.0014, 0.0014], ['FISV', '2018-03-20', -0.0022, -0.0022], ['ISRG', '2017-10-06', -0.0048, -0.0048], ['ISRG', '2021-10-05', 0.0203, 0.0203], ['MKC', '2020-12-01', 0.0016, 0.0016], ['MNST', '2023-03-28', -0.014, -0.014], ['MNST', '2026-08-11', -0.004, -0.004], ['NOW', '2025-12-18', -0.0198, -0.0198], ['ORLY', '2025-06-10', 0.0204, 0.0204], ['PANW', '2022-09-14', -0.0049, -0.0049], ['PANW', '2024-12-16', 0.0302, 0.0302], ['RJF', '2021-09-22', 0.0119, 0.0119], ['ROL', '2018-12-11', -0.0004, -0.0004], ['ROL', '2020-12-11', 0.016, 0.016], ['TJX', '2018-11-07', 0.0118, 0.0118]].

