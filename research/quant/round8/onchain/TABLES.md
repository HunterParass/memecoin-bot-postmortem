# On-chain valuation signals: tables (2020-12-01 to 2026-11-29, 2190 days)

Made by `report.py` from `results.json` (the single scored run) and `extra.json` (descriptive, added after).
Costs: 0.15% of every dollar traded. Cash earns 13-week T-bills. P values are one-sided; the bar is P < 0.01 for every test of a rule (k = 5).

## 1. Lump-sum rules on $2,000 (scored period)

| Strategy | End value | Yearly | Sharpe | Worst fall | ... on $2,000 | Months mostly T-bills | Trades a year |
|---|---|---|---|---|---|---|---|
| Hold BTC | $6,060 | +20.3% | 0.55 | -77% | -$1,533 | 0 of 72 | 0.2 |
| DCA, same $2,000 over 313 weeks | $2,974 | +6.8% | 0.26 | -49% | -$985 | 35 of 72 | 52.2 |
| T-bills only | $2,431 | +3.3% | - | +0% | $0 | 72 of 72 | 0.0 |
| 1. MVRV bands (in < 1, out > 3.5) | $10,765 | +32.4% | 0.80 | -53% | -$1,062 | 17 of 72 | 0.5 |
| 4. Puell bands (in < 0.5, out > 4) | $6,060 | +20.3% | 0.55 | -77% | -$1,533 | 0 of 72 | 0.2 |
| 5. Halving cycle, 18 months in | $12,718 | +36.1% | 0.90 | -53% | -$1,062 | 43 of 72 | 0.7 |
| 1b. MVRV bands, out > 3.7 (no verdict) | $11,194 | +33.2% | 0.81 | -53% | -$1,062 | 17 of 72 | 0.5 |
| 5b. Halving, 12 months (no verdict) | $8,705 | +27.8% | 0.85 | -28% | -$561 | 55 of 72 | 0.7 |
| 5c. Halving, 24 months (no verdict) | $3,788 | +11.2% | 0.39 | -62% | -$1,233 | 31 of 72 | 0.7 |
| 3b. Wait for MVRV < 1.1, then hold (no verdict) | $5,415 | +18.1% | 0.53 | -53% | -$1,062 | 18 of 72 | 0.2 |

### The tests (lump-sum rules)

| Rule | Yearly vs hold (P) | Sharpe vs hold (P) | Yearly vs DCA (P) | Sharpe vs DCA (P) | Random timing: P yearly / P Sharpe | Passes? |
|---|---|---|---|---|---|---|
| 1. MVRV bands (in < 1, out > 3.5) | +12.1% (0.23) | +0.24 (0.18) | +25.6% (0.09) | +0.54 (0.05) | 0.23 / 0.17 | no |
| 4. Puell bands (in < 0.5, out > 4) | +0.0% (1.00) | +0.00 (1.00) | +13.5% (0.28) | +0.29 (0.20) | 1.00 / 1.00 | no |
| 5. Halving cycle, 18 months in | +15.8% (0.25) | +0.35 (0.18) | +29.3% (0.13) | +0.64 (0.12) | 0.18 / 0.18 | no |
| 1b. MVRV bands, out > 3.7 (no verdict) | +13.0% (0.21) | +0.26 (0.17) | +26.4% (0.09) | +0.55 (0.05) | 0.20 / 0.14 | no verdict |
| 5b. Halving, 12 months (no verdict) | +7.5% (0.39) | +0.30 (0.23) | +20.9% (0.18) | +0.59 (0.14) | 0.22 / 0.19 | no verdict |
| 5c. Halving, 24 months (no verdict) | -9.1% (0.70) | -0.16 (0.71) | +4.4% (0.41) | +0.13 (0.38) | 0.80 / 0.80 | no verdict |
| 3b. Wait for MVRV < 1.1, then hold (no verdict) | -2.2% (0.55) | -0.02 (0.53) | +11.2% (0.13) | +0.27 (0.04) | 1.00 / 1.00 | no verdict |

### When the lump-sum rules switched (scored period)

| Rule | Date | Into | Trade price (close before) | MVRV known | Puell known |
|---|---|---|---|---|---|
| 1. MVRV bands (in < 1, out > 3.5) | 2020-12-01 | BTC | $19,664 | 2.46 | 1.39 |
| 1. MVRV bands (in < 1, out > 3.5) | 2021-01-08 | T-bills | $39,216 | 3.60 | 3.10 |
| 1. MVRV bands (in < 1, out > 3.5) | 2022-06-15 | BTC | $22,073 | 0.96 | 0.46 |
| 1b. MVRV bands, out > 3.7 (no verdict) | 2020-12-01 | BTC | $19,664 | 2.46 | 1.39 |
| 1b. MVRV bands, out > 3.7 (no verdict) | 2021-01-09 | T-bills | $40,775 | 3.74 | 3.13 |
| 1b. MVRV bands, out > 3.7 (no verdict) | 2022-06-15 | BTC | $22,073 | 0.96 | 0.46 |
| 4. Puell bands (in < 0.5, out > 4) | 2020-12-01 | BTC | $19,664 | 2.46 | 1.39 |
| 5. Halving cycle, 18 months in | 2020-12-01 | BTC | $19,664 | 2.46 | 1.39 |
| 5. Halving cycle, 18 months in | 2021-11-12 | T-bills | $64,963 | 2.72 | 1.55 |
| 5. Halving cycle, 18 months in | 2024-04-21 | BTC | $64,908 | 2.23 | 1.68 |
| 5. Halving cycle, 18 months in | 2025-10-21 | T-bills | $110,640 | 1.97 | 1.03 |
| 5b. Halving, 12 months (no verdict) | 2020-12-01 | BTC | $19,664 | 2.46 | 1.39 |
| 5b. Halving, 12 months (no verdict) | 2021-05-12 | T-bills | $56,612 | 2.78 | 2.68 |
| 5b. Halving, 12 months (no verdict) | 2024-04-21 | BTC | $64,908 | 2.23 | 1.68 |
| 5b. Halving, 12 months (no verdict) | 2025-04-21 | T-bills | $85,102 | 1.94 | 1.06 |
| 5c. Halving, 24 months (no verdict) | 2020-12-01 | BTC | $19,664 | 2.46 | 1.39 |
| 5c. Halving, 24 months (no verdict) | 2022-05-12 | T-bills | $28,797 | 1.28 | 0.73 |
| 5c. Halving, 24 months (no verdict) | 2024-04-21 | BTC | $64,908 | 2.23 | 1.68 |
| 5c. Halving, 24 months (no verdict) | 2026-04-21 | T-bills | $75,814 | 1.36 | 0.83 |

## 2. DCA rules on $100 a week (313 weeks, $31,300 put in)

| Strategy | End value | Money-weighted yearly | Sharpe (time-weighted) | Worst fall (time-weighted) | Worst paper loss on money put in | Cash left at the end | Weeks buying |
|---|---|---|---|---|---|---|---|
| Plain DCA, $100 a week | $43,866 | +11.2% | 0.56 | -77% | -$5,385 (-52%) | $0 | 313 |
| 2. MVRV-scaled DCA | $45,950 | +12.8% | 0.55 | -69% | -$4,860 (-48%) | $0 | 310 |
| 3. Floor DCA (buy only when MVRV < 1.1) | $53,941 | +18.2% | 0.54 | -42% | -$2,787 (-27%) | $21,336 | 32 |
| 3c. Floor DCA, MVRV < 1.0 (no verdict) | $53,264 | +17.8% | 0.54 | -42% | -$2,764 (-27%) | $21,929 | 26 |
| 3d. Floor DCA, MVRV < 1.2 (no verdict) | $52,542 | +17.3% | 0.52 | -45% | -$2,794 (-27%) | $0 | 44 |

Variant 2's weeks by multiplier: {'3': 26, '2': 86, '1': 160, '0.5': 38, '0': 3}.

| Rule | End value vs plain DCA, log ratio (P) | Sharpe vs plain DCA (P) | Random timing: P end value / P Sharpe | Passes? |
|---|---|---|---|---|
| 2. MVRV-scaled DCA | +0.046 (0.0001) | -0.008 (0.92) | 0.0014 / 0.60 | no |
| 3. Floor DCA (buy only when MVRV < 1.1) | +0.207 (0.04) | -0.021 (0.50) | 0.09 / 0.14 | no |
| 3c. Floor DCA, MVRV < 1.0 (no verdict) | +0.194 (0.05) | -0.027 (0.50) | 0.09 / 0.14 | no verdict |
| 3d. Floor DCA, MVRV < 1.2 (no verdict) | +0.180 (0.02) | -0.040 (0.72) | 0.07 / 0.14 | no verdict |

Caution on the DCA rules' bootstrap P for the end value: re-running a DCA with a cash pot on months in a shuffled order breaks the order its edge depends on (save while MVRV is high, spend when it is low later), so the resampled differences are not centred on the observed one (variant 2: observed +0.046, 90% of resamples between -0.031 and +0.022). That P is too small to trust; the random-timing P is the fairer test of the end value. No verdict depends on it (see RESULTS.md).

## 3. Calendar years in the scored period (2020 = December only; descriptive)

| Year | BTC price on Jan 1 | Hold BTC | 1. MVRV bands | 4. Puell bands | 5. Halving | T-bills |
|---|---|---|---|---|---|---|
| 2020 | - | +47% | +47% | +47% | +47% | +0.0% |
| 2021 | $29,381 | +60% | +35% | +60% | +124% | +0.0% |
| 2022 | $47,560 | -64% | -25% | -64% | +2% | +2.0% |
| 2023 | $16,607 | +155% | +155% | +155% | +5% | +5.2% |
| 2024 | $44,049 | +121% | +121% | +121% | +46% | +5.1% |
| 2025 | $94,456 | -6% | -6% | -6% | +19% | +4.2% |
| 2026 | $88,684 | -32% | -32% | -32% | +3% | +3.5% |

## 4. Each halving cycle separately (descriptive; C0-C2 and most of C3 are in the fit years)

Lump-sum rules carry their position from the full history; each cycle starts with $2,000 in cash (a rule that is in BTC at the start pays one buy, like holding). Each cycle's DCA starts afresh.

| Cycle | Hold BTC | DCA same money | 1. MVRV bands | 1b. MVRV out > 3.7 | 4. Puell | 5. Halving |
|---|---|---|---|---|---|---|
| C0 2010-07-19 to 2012-11-28 | $286,886 (+715%/yr, worst -93%) | $58,451 (+316%/yr, worst -92%) | $5,198 (+50%/yr, worst -66%) | $5,198 (+50%/yr, worst -66%) | $5,917 (+58%/yr, worst -50%) | $2,004 (+0%/yr, worst +0%) |
| C1 2012-11-29 to 2016-07-09 | $105,576 (+200%/yr, worst -85%) | $10,794 (+59%/yr, worst -79%) | $15,028 (+75%/yr, worst -58%) | $20,776 (+91%/yr, worst -58%) | $21,073 (+92%/yr, worst -58%) | $93,827 (+190%/yr, worst -71%) |
| C2 2016-07-10 to 2020-05-11 | $26,318 (+96%/yr, worst -84%) | $7,120 (+39%/yr, worst -78%) | $16,831 (+74%/yr, worst -61%) | $105,343 (+181%/yr, worst -61%) | $61,449 (+144%/yr, worst -61%) | $45,887 (+126%/yr, worst -36%) |
| C3 2020-05-12 to 2024-04-20 | $15,087 (+67%/yr, worst -77%) | $5,275 (+28%/yr, worst -57%) | $26,800 (+93%/yr, worst -35%) | $27,866 (+95%/yr, worst -35%) | $15,087 (+67%/yr, worst -77%) | $16,433 (+71%/yr, worst -53%) |
| C4 2024-04-21 to 2026-11-29 | $1,836 (-3%/yr, worst -53%) | $1,626 (-8%/yr, worst -40%) | $1,836 (-3%/yr, worst -53%) | $1,836 (-3%/yr, worst -53%) | $1,836 (-3%/yr, worst -53%) | $3,543 (+24%/yr, worst -28%) |

| Cycle | $100 a week put in | Plain DCA | 2. MVRV-scaled DCA | 3. Floor DCA (MVRV < 1.1) |
|---|---|---|---|---|
| C0 | $12,400 | $362,387 | $58,377 | $26,254 (cash left $2,501) |
| C1 | $18,900 | $101,988 | $94,804 | $34,548 (cash left $3,403) |
| C2 | $20,100 | $71,091 | $69,304 | $40,681 (cash left $800) |
| C3 | $20,600 | $53,903 | $56,058 | $50,297 (cash left $6,291) |
| C4 | $13,700 | $10,292 | $10,356 | $14,426 (cash left $14,426) |

**Fit period, in-sample (2011-01-01 to 2020-11-30):** hold BTC +206%/yr (Sharpe 1.62); MVRV bands +82%/yr (1.31); out > 3.7 +126%/yr (1.59); Puell +117%/yr (1.56); halving +120%/yr (1.60). $100 a week from Jan 2011: plain $82,622,118, scaled $49,251,080, floor $34,146,937 (all dominated by 2011's buys at a few dollars).

## 5. The signals at each cycle's top and bottom

Top = the highest close from the halving to 24 months after (C0: before the first halving); bottom = the lowest close from that top to the next halving (C4: so far). Price / realized price = MVRV.

| Cycle | Top: date, price | MVRV | Z-score | NUPL | Puell | Bottom: date, price | MVRV | Z-score | NUPL | Puell | Realized price at the bottom |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C0 | 2011-06-08, $29 | 7.39 | 7.68 | 0.86 | - | 2011-11-18, $2 | 0.42 | -0.59 | -1.36 | 0.31 | $5 |
| C1 | 2013-12-04, $1,135 | 4.72 | 7.71 | 0.79 | 8.22 | 2015-01-14, $176 | 0.56 | -0.60 | -0.77 | 0.31 | $312 |
| C2 | 2017-12-16, $19,641 | 4.43 | 9.36 | 0.77 | 6.35 | 2018-12-15, $3,185 | 0.69 | -0.49 | -0.45 | 0.39 | $4,613 |
| C3 | 2021-11-08, $67,542 | 2.85 | 3.53 | 0.65 | 1.47 | 2022-11-09, $15,758 | 0.75 | -0.36 | -0.33 | 0.48 | $20,901 |
| C4 | 2025-10-06, $124,824 | 2.29 | 2.53 | 0.56 | 1.07 | 2026-06-30, $58,525 | 1.10 | 0.18 | 0.09 | 0.66 | $53,070 |

### Each cycle's highest and lowest values, and days at the quoted levels

| Cycle | Highest MVRV (date) | Highest Z-score | Highest Puell | Lowest MVRV (date) | Lowest Puell | Days MVRV >= 3.5 / >= 3.7 | NUPL >= 0.75 | Z >= 7 | Puell >= 4 | MVRV < 1 / < 1.1 | Puell < 0.5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C0 | 7.74 (2011-06-04) | 7.68 | 3.88 | 0.39 (2011-10-19) | 0.29 | 95 / 87 | 77 | 2 | 0 | 152 / 241 | 56 |
| C1 | 5.88 (2013-11-18) | 10.66 | 10.49 | 0.56 (2015-01-14) | 0.31 | 57 / 52 | 44 | 26 | 81 | 304 / 364 | 60 |
| C2 | 4.72 (2017-12-07) | 10.09 | 6.62 | 0.69 (2018-12-15) | 0.30 | 24 / 14 | 10 | 14 | 23 | 140 / 143 | 56 |
| C3 | 3.96 (2021-02-21) | 7.15 | 3.46 | 0.75 (2022-11-09) | 0.35 | 25 / 8 | 0 | 2 | 0 | 179 / 225 | 97 |
| C4 | 2.74 (2024-11-21) | 3.35 | 1.59 | 1.10 (2026-06-30) | 0.51 | 0 / 0 | 0 | 0 | 0 | 0 / 0 | 0 |

C0's highest and lowest values and day counts start in 2011. Latest (2026-11-29): price $59,675, realized price $52,965, MVRV 1.13, Z-score 0.22, NUPL 0.11, Puell 0.72.

## 6. Context

- Holding SOL over the same days: $2,000 became $71,888 (+82% a year; worst fall -96%); with ~5% a year of staking, about $96,337. SOL cost $1.97 on Nov 30, 2020 and $70.91 on Nov 29, 2026: a one-time start in its first year of trading.
- BTC's yearly return over the scored period without its best days: without the best 5: +8.2%, without the best 10: -0.7%, without the best 20: -15.2% (all days: +20.3%).
- Floor DCA buy weeks (MVRV < X, scored period): X = 1.0: 26 (2022-06-14 to 2023-01-10); X = 1.1: 32 (2022-06-14 to 2023-02-14); X = 1.2: 44 (last 2026-11-24; 6 of them in 2026).
- MVRV was at or above 3.5 on 25 scored days, all between 2021-01-06 and 2021-03-19; BTC's 2021 price tops came later (2021-04-13 at $63,446, MVRV 3.43; and 2021-11-08).
- 1. MVRV bands (in < 1, out > 3.5): its gap to holding was 9.6 log points a year, with a yearly spread of 37 points; to clear a one-sided 1% test, a gap this size would need about 81 years of data (there are 6).
- 5. Halving cycle, 18 months in: its gap to holding was 12.3 log points a year, with a yearly spread of 41 points; to clear a one-sided 1% test, a gap this size would need about 58 years of data (there are 6).
