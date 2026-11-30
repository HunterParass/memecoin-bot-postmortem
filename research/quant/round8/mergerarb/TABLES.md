# Merger and SPAC arbitrage: tables

Made by report.py from results.json, train_b.json and facts_a.json. Bar: mean monthly return over T-bills above zero with P < 0.010 (k = 5), circular block bootstrap over months (6-month blocks, 10,000 resamples). $2,000 end values for funds are after a 0.1% cost in and out.

## C: the merger-arbitrage funds

### Whole history (the scored test)

| Variant | Fund | Months | CAGR | Over T-bills a year | $2,000 became | T-bills | SPY CAGR | SPY $2,000 | Same-risk SPY/T-bill mix | Vol | Sharpe | Beta to SPY | Worst month | Worst fall (daily) | P | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | MNA | 204 (2009-12 - 2026-11) | +2.7% | +1.21% | $3,143 | $2,574 | +13.8% | $17,907 | $5,103 (w 0.33) | 4.7% | 0.27 | 0.14 | -8.6% 2020-03 ($-171) | -16.7% ($-334) | 0.1052 | no evidence |
| C2 | MRGR | 167 (2013-01 - 2026-11) | +2.3% | +0.48% | $2,736 | $2,568 | +14.3% | $12,923 | $4,071 (w 0.27) | 3.8% | 0.15 | 0.05 | -4.2% 2020-03 ($-84) | -13.2% ($-265) | 0.2854 | no evidence |
| C3 | ARB | 78 (2020-06 - 2026-11) | +4.6% | +1.53% | $2,667 | $2,429 | +16.0% | $5,235 | $2,861 (w 0.20) | 3.0% | 0.49 | 0.06 | -1.9% 2022-11 ($-38) | -5.6% ($-112) | 0.0724 | no evidence |
| C4 | MERFX | 454 (1989-02 - 2026-11) | +4.9% | +1.99% | $12,120 | $5,892 | +10.6% | $60,602 | $9,882 (w 0.27) | 4.8% | 0.43 | 0.12 | -7.6% 1990-09 ($-152) | -15.1% ($-302) | 0.0030 | beats T-bills |

MERFX: SPY (and beta, the mix) from 1993-02 only; the fund over those same months: +5.1% a year, $2,000 -> $10,630.

### 2019 - Nov 2026 (shown, no verdict; ARB from Jun 2020)

| Variant | Fund | Months | CAGR | Over T-bills a year | $2,000 became | T-bills | SPY CAGR | SPY $2,000 | Same-risk SPY/T-bill mix | Vol | Sharpe | Beta to SPY | Worst month | Worst fall (daily) | P | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | MNA | 95 (2019-01 - 2026-11) | +2.4% | -0.41% | $2,403 | $2,486 | +16.1% | $6,535 | $3,418 (w 0.31) | 5.0% | -0.06 | 0.11 | -8.6% 2020-03 ($-171) | -16.7% ($-334) | 0.5583 | no evidence |
| C2 | MRGR | 95 (2019-01 - 2026-11) | +4.4% | +1.66% | $2,817 | $2,486 | +16.1% | $6,535 | $3,159 (w 0.23) | 3.7% | 0.45 | 0.06 | -4.2% 2020-03 ($-84) | -13.2% ($-265) | 0.1166 | no evidence |
| C3 | ARB | 78 (2020-06 - 2026-11) | +4.6% | +1.53% | $2,667 | $2,429 | +16.0% | $5,235 | $2,861 (w 0.20) | 3.0% | 0.49 | 0.06 | -1.9% 2022-11 ($-38) | -5.6% ($-112) | 0.0724 | no evidence |
| C4 | MERFX | 95 (2019-01 - 2026-11) | +3.7% | +0.89% | $2,656 | $2,486 | +16.1% | $6,535 | $2,943 (w 0.16) | 2.6% | 0.34 | 0.07 | -2.5% 2020-03 ($-50) | -9.4% ($-187) | 0.1605 | no evidence |

### Other funds (shown, no verdict)

| Variant | Fund | Months | CAGR | Over T-bills a year | $2,000 became | T-bills | SPY CAGR | SPY $2,000 | Same-risk SPY/T-bill mix | Vol | Sharpe | Beta to SPY | Worst month | Worst fall (daily) | P | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ARBFX | ARBFX | 314 (2000-10 - 2026-11) | +3.6% | +1.73% | $4,998 | $3,222 | +8.3% | $16,117 | $7,916 (w 0.51) | 7.7% | 0.26 | 0.16 | -16.5% 2001-03 ($-330) | -38.0% ($-760) | 0.0382 | no evidence |
| ARBFX_2019 | ARBFX | 95 (2019-01 - 2026-11) | +3.7% | +0.93% | $2,665 | $2,486 | +16.1% | $6,535 | $3,056 (w 0.20) | 3.2% | 0.30 | 0.10 | -2.8% 2020-03 ($-56) | -11.9% ($-238) | 0.1541 | no evidence |
| GABCX | GABCX | 402 (1993-06 - 2026-11) | +4.6% | +2.09% | $9,008 | $4,588 | +10.6% | $58,608 | $9,537 (w 0.26) | 3.8% | 0.55 | 0.15 | -6.3% 1998-08 ($-126) | -10.8% ($-216) | 0.0004 | no evidence |
| GABCX_2019 | GABCX | 95 (2019-01 - 2026-11) | +4.4% | +1.58% | $2,800 | $2,486 | +16.1% | $6,535 | $3,184 (w 0.24) | 3.8% | 0.42 | 0.18 | -4.5% 2020-03 ($-89) | -10.8% ($-216) | 0.0646 | no evidence |

### Falls in the bad spells (worst drop inside each window, daily)

| Fund | 2008 (Oct 2007 - Jun 2009) | 2020 (Feb - Mar) | 2022 |
|---|---|---|---|
| MNA | - | -16.3% | -6.4% |
| MRGR | - | -13.2% | -5.7% |
| ARB | - | - | -4.1% |
| MERFX | -12.2% | -9.4% | -3.6% |
| ARBFX | -14.5% | -11.9% | -5.6% |
| GABCX | -9.5% | -10.8% | -4.4% |

### Year by year: the fund, T-bills and SPY

**MNA**

| Year | Fund | T-bills | SPY |
|---|---|---|---|
| 2009 | +1.4% | +0.0% | +1.9% |
| 2010 | -1.8% | +0.1% | +15.1% |
| 2011 | -0.5% | +0.0% | +1.9% |
| 2012 | +2.6% | +0.1% | +16.0% |
| 2013 | +6.5% | +0.0% | +32.3% |
| 2014 | +5.2% | +0.0% | +13.5% |
| 2015 | +1.5% | +0.0% | +1.3% |
| 2016 | +4.6% | +0.3% | +12.0% |
| 2017 | +6.0% | +0.9% | +21.7% |
| 2018 | +2.1% | +1.9% | -4.6% |
| 2019 | +4.7% | +2.1% | +31.2% |
| 2020 | +2.7% | +0.3% | +18.4% |
| 2021 | -3.2% | +0.0% | +28.7% |
| 2022 | -1.6% | +2.0% | -18.2% |
| 2023 | +0.2% | +5.1% | +26.2% |
| 2024 | +4.9% | +5.1% | +24.9% |
| 2025 | +8.6% | +4.1% | +17.7% |
| 2026 | +3.0% | +3.4% | +7.6% |

**MERFX**

| Year | Fund | T-bills | SPY |
|---|---|---|---|
| 1989 | +6.8% | +7.7% | +nan% |
| 1990 | -5.3% | +7.8% | +nan% |
| 1991 | +10.6% | +5.6% | +nan% |
| 1992 | -0.0% | +3.5% | +nan% |
| 1993 | +8.5% | +3.1% | +nan% |
| 1994 | +7.1% | +4.3% | +0.4% |
| 1995 | +14.2% | +5.6% | +38.0% |
| 1996 | +10.0% | +5.2% | +22.5% |
| 1997 | +11.7% | +5.2% | +33.5% |
| 1998 | +5.4% | +4.9% | +28.7% |
| 1999 | +17.4% | +4.7% | +20.4% |
| 2000 | +17.6% | +6.0% | -9.7% |
| 2001 | +2.0% | +3.4% | -11.8% |
| 2002 | -5.7% | +1.6% | -21.6% |
| 2003 | +11.0% | +1.0% | +28.2% |
| 2004 | +2.7% | +1.4% | +10.7% |
| 2005 | +0.8% | +3.2% | +4.8% |
| 2006 | +11.0% | +4.8% | +15.8% |
| 2007 | +3.0% | +4.4% | +5.1% |
| 2008 | -2.3% | +1.4% | -36.8% |
| 2009 | +8.5% | +0.1% | +26.4% |
| 2010 | +3.4% | +0.1% | +15.1% |
| 2011 | +1.7% | +0.0% | +1.9% |
| 2012 | +3.5% | +0.1% | +16.0% |
| 2013 | +3.7% | +0.0% | +32.3% |
| 2014 | +1.4% | +0.0% | +13.5% |
| 2015 | -0.8% | +0.0% | +1.3% |
| 2016 | +2.6% | +0.3% | +12.0% |
| 2017 | +2.4% | +0.9% | +21.7% |
| 2018 | +7.7% | +1.9% | -4.6% |
| 2019 | +6.0% | +2.1% | +31.2% |
| 2020 | +4.9% | +0.3% | +18.4% |
| 2021 | -0.2% | +0.0% | +28.7% |
| 2022 | +0.7% | +2.0% | -18.2% |
| 2023 | +4.2% | +5.1% | +26.2% |
| 2024 | +3.3% | +5.1% | +24.9% |
| 2025 | +8.1% | +4.1% | +17.7% |
| 2026 | +2.4% | +3.4% | +7.6% |

### Holding BTC and SOL over the same months (context)

| Over the months of | BTC | SOL |
|---|---|---|
| MNA | - | - |
| MRGR | - | - |
| ARB | +32.8% a year, $2,000 -> $12,655 (from 2020-06) | +110.3% a year, $2,000 -> $251,149 (from 2020-06) |
| MERFX | - | - |

### Added after the scored run (descriptive): excess over T-bills by era, and a distribution repair

| Fund | Era | Fund a year | T-bills a year | Over T-bills a year | P (no verdict) |
|---|---|---|---|---|---|
| MERFX | 1989-02..1999-12 | +7.7% | +5.3% | +2.46% | 0.0888 |
| MERFX | 2000-01..2009-12 | +4.7% | +2.7% | +1.95% | 0.1245 |
| MERFX | 2010-01..2018-12 | +2.8% | +0.4% | +2.43% | 0.0003 |
| MERFX | 2019-01..2026-11 | +3.7% | +2.8% | +0.89% | 0.1605 |
| GABCX | 1993-06..1999-12 | +6.9% | +4.8% | +2.04% | 0.1561 |
| GABCX | 2000-01..2009-12 | +5.0% | +2.7% | +2.26% | 0.0063 |
| GABCX | 2010-01..2018-12 | +2.8% | +0.4% | +2.39% | 0.0011 |
| GABCX | 2019-01..2026-11 | +4.4% | +2.8% | +1.58% | 0.0646 |
| ARBFX | 2000-10..2009-12 | +5.1% | +2.5% | +2.64% | 0.1200 |
| ARBFX | 2010-01..2018-12 | +1.9% | +0.4% | +1.51% | 0.0057 |
| ARBFX | 2019-01..2026-11 | +3.7% | +2.8% | +0.93% | 0.1541 |
| MNA | 2010-01..2018-12 | +2.9% | +0.4% | +2.48% | 0.0176 |
| MNA | 2019-01..2026-11 | +2.4% | +2.8% | -0.41% | 0.5583 |
| MRGR | 2013-01..2018-12 | -0.5% | +0.5% | -1.03% | 0.7982 |
| MRGR | 2019-01..2026-11 | +4.4% | +2.8% | +1.66% | 0.1166 |

Yahoo misses some year-end distributions (a December one-day drop of more than 2% with no dividend recorded). Treating those days as distributions:

| Fund | Days treated | Over T-bills a year | P |
|---|---|---|---|
| MNA | 0 () | +1.21% | 0.1052 |
| MRGR | 2 (2013-12-27, 2015-12-17) | +0.82% | 0.1864 |
| ARB | 1 (2021-12-20) | +2.06% | 0.0519 |
| MERFX | 4 (1990-12-24, 1991-12-24, 1992-12-24, 1993-12-27) | +2.66% | 0.0001 |
| ARBFX | 12 (2000-12-04, 2000-12-07, 2000-12-12, 2000-12-13...) | +3.51% | 0.0593 |
| GABCX | 5 (1993-12-31, 1994-12-28, 1995-12-28, 2003-12-30...) | +2.84% | 0.0001 |

Holding over the same windows ($2,000 became):

| Window | SPY | BTC | SOL | SOL staked ~5% | MNA | MERFX | BIL (T-bill ETF) |
|---|---|---|---|---|---|---|---|
| 2019-01..2026-11 | $6,535 | $31,991 | - | - | $2,408 | $2,662 | $2,466 |
| 2021-01..2026-11 | $4,207 | $4,128 | $94,752 | $126,461 | $2,239 | $2,395 | $2,407 |
| 2009-12..2026-11 | $17,907 | - | - | - | $3,149 | $3,441 | $2,519 |

## B: SPAC trust arbitrage

### Coverage: the SPAC universe and the SPACs with prices

| IPO year | SPACs | merged (8-K 5.06) | still pending | liquidated / other | usable (Yahoo prices) |
|---|---|---|---|---|---|
| 2016 | 15 | 8 | 0 | 7 | 3 |
| 2017 | 34 | 23 | 0 | 11 | 10 |
| 2018 | 46 | 22 | 0 | 24 | 9 |
| 2019 | 58 | 40 | 0 | 18 | 21 |
| 2020 | 248 | 117 | 1 | 130 | 60 |
| 2021 | 597 | 132 | 7 | 458 | 79 |
| 2022 | 83 | 18 | 7 | 58 | 15 |
| 2023 | 34 | 6 | 5 | 23 | 8 |
| 2024 | 56 | 8 | 23 | 25 | 26 |
| 2025 | 143 | 7 | 105 | 31 | 110 |
| 2026 | 117 | 0 | 102 | 15 | 102 |

### Fit (entries 2018-2020): choosing Y

| Y | Trades | Months | Mean monthly excess | t | Redeemed / sold / open | Mean discount at entry |
|---|---|---|---|---|---|---|
| 0.0% | 80 | 73 | +0.081% | 0.43 | 75 / 5 / 0 | 2.03% |
| 0.5% | 78 | 73 | +0.088% | 0.46 | 73 / 5 / 0 | 2.15% |
| 1.0% | 76 | 73 | +0.090% | 0.47 | 71 / 5 / 0 | 2.28% |
| 2.0% | 59 | 73 | +0.072% | 0.39 | 54 / 5 / 0 | 2.97% |
| 3.0% | 46 | 47 | +0.166% | 1.51 | 41 / 5 / 0 | 4.09% |

Chosen: Y = 0.03.

### B1 scored (entries Jan 2021 - Nov 2026)

| Trades | Months | CAGR (pooled) | Over T-bills a year | Mean monthly excess | Vol | Worst month | P_boot | P_rand (random entries) | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 73 | 71 | +5.4% | +2.05% | +0.169% | 3.3% | -2.5% | 0.0384 | 0.0015 | no evidence |

Random entries: mean monthly excess -0.137%, 95th percentile +0.001% (407 eligible SPACs). The vectorized pool reproduces B1's mean monthly excess: +0.1688% vs +0.1688%.

Pooled portfolio: $2,000 -> $2,727 (T-bills $2,427, SPY $4,207); days with at least one position 96.4%; positions open on an average day 16.3.

$2,000 account (5 slots): $2,549, trades taken 20, signals skipped (slots full) 53, worst fall -10.3% ($-273). With a $25 fee per redemption: $2,248.

Capacity: SPACs below their trust by Y on an average day: 2.2 (median 2); by year: 2021 4.4, 2022 2.8, 2023 0.5, 2024 0.9, 2025 2.1, 2026 2.6.

### B1 sensitivities (no verdict)

| Version | Trades | Over T-bills a year | Mean monthly excess | P_boot |
|---|---|---|---|---|
| exit_sale | 73 | +7.24% | +0.589% | 0.0066 |
| exit_best | 73 | +7.39% | +0.600% | 0.0047 |
| Y0 | 358 | -1.40% | -0.114% | 0.9956 |
| fee25 | 73 | -0.56% | -0.041% | 0.6496 |
| spread1pct | 73 | +1.11% | +0.094% | 0.1613 |

### B1 trades by entry year

| Year | Trades | Mean discount | Median days held | Mean return a trade | Mean over T-bills a trade | Losing trades |
|---|---|---|---|---|---|---|
| 2021 | 38 | 3.35% | 497 | +6.03% | +1.58% | 0 |
| 2022 | 10 | 4.71% | 465 | +6.66% | +0.49% | 1 |
| 2023 | 8 | 8.84% | 53 | +2.92% | +0.05% | 2 |
| 2024 | 2 | 4.44% | 406 | +8.06% | +3.46% | 0 |
| 2025 | 4 | 8.04% | 277 | -2.39% | -5.41% | 1 |
| 2026 | 11 | 5.86% | 74 | +2.31% | +1.23% | 4 |
| all | 73 | 4.80% | 314 | +4.81% | +0.88% | 8 |

Worst 8 trades:

| SPAC (ticker now) | Entry | Exit | How | Price | Return |
|---|---|---|---|---|---|
| Priveterra Acquisition Corp. (AEON) | 2023-01-23 | 2023-06-26 | sale | $9.87 | -24.57% |
| AlphaVest Acquisition Corp. (AMCI) | 2025-10-06 | 2025-12-03 | sale | $10.50 | -17.97% |
| Mana Capital Acquisition Corp. (CDIO) | 2022-10-20 | 2022-10-21 | sale | $8.67 | -8.65% |
| ROC Energy Acquisition Corp. (DTI) | 2023-05-26 | 2023-05-30 | sale | $8.16 | -5.12% |
| Ribbon Acquisition Corp. (RIBB) | 2026-09-14 | 2026-11-27 | open | $8.40 | -3.99% |
| Horizon Space Acquisition I Corp. (HSPOF) | 2026-06-03 | 2026-11-27 | open | $11.50 | -3.01% |
| Cactus Acquisition Corp. 1 Ltd (CCTSF) | 2026-09-30 | 2026-11-27 | open | $11.01 | -0.50% |
| Praetorian Acquisition Corp. (PTOR) | 2026-11-05 | 2026-11-27 | open | $9.95 | -0.10% |

## A: US cash takeovers in the filings (no prices; descriptive)

| Deals | Count | Completed | Broken | Broken, then sold to another | Unresolved | No filing list | Broken share (of resolved) | Days to close p10 / median / p90 |
|---|---|---|---|---|---|---|---|---|
| announced through 2018 | 977 | 943 | 13 | 10 | 11 | 0 | 2.4% | 52 / 139 / 249 |
| announced 2019 - Nov 2026 | 672 | 618 | 14 | 13 | 27 | 0 | 4.2% | 65 / 154 / 267 |
| 2009 - Nov 2026 | 1649 | 1561 | 27 | 23 | 38 | 0 | 3.1% | 56 / 145 / 261 |

| Year announced | Deals | Completed | Broken | Broken, then sold | Unresolved |
|---|---|---|---|---|---|
| 2008 | 15 | 14 | 1 | 0 | 0 |
| 2009 | 68 | 64 | 3 | 0 | 1 |
| 2010 | 135 | 132 | 0 | 2 | 1 |
| 2011 | 100 | 97 | 0 | 2 | 1 |
| 2012 | 113 | 111 | 1 | 1 | 0 |
| 2013 | 104 | 102 | 1 | 1 | 0 |
| 2014 | 71 | 69 | 1 | 0 | 1 |
| 2015 | 87 | 85 | 0 | 1 | 1 |
| 2016 | 104 | 99 | 3 | 1 | 1 |
| 2017 | 93 | 89 | 1 | 1 | 2 |
| 2018 | 87 | 81 | 2 | 1 | 3 |
| 2019 | 83 | 80 | 0 | 3 | 0 |
| 2020 | 55 | 52 | 1 | 1 | 1 |
| 2021 | 81 | 78 | 1 | 1 | 1 |
| 2022 | 102 | 96 | 3 | 3 | 0 |
| 2023 | 83 | 81 | 1 | 1 | 0 |
| 2024 | 96 | 89 | 3 | 3 | 1 |
| 2025 | 101 | 95 | 4 | 1 | 1 |
| 2026 | 71 | 47 | 1 | 0 | 23 |

Deals pending on an average weekday, 2019-2025: 40 (min 19, max 74).

Broken deals whose target still trades with history on Yahoo: 18 of 18 broken targets with a ticker.

| Price change from 5 days before the break 8-K | Mean | Median | 1 in 10 worst | Worst |
|---|---|---|---|---|
| to 5 trading days after | -12.8% | -8.3% | - | -72.5% |
| to 20 trading days after | -10.2% | -5.3% | -38.5% | -56.9% |
| in dollars on a $400 position (20 days) | $-41 | | $-154 | $-228 |

Worst 10 breaks:

| Target (ticker now) | Announced | Break 8-K | 5 days | 20 days |
|---|---|---|---|---|
| LISATA THERAPEUTICS, INC. (LSTA) | 2026-01-21 | 2026-07-24 | -72.5% | -56.9% |
| LENSAR, Inc. (LNSR) | 2025-03-24 | 2026-03-17 | -52.4% | -46.5% |
| BATTALION OIL CORP (BATL) | 2024-04-11 | 2024-12-20 | -37.7% | -35.1% |
| SPORTSMAN'S WAREHOUSE HOLDINGS, INC. (SPWH) | 2020-12-21 | 2021-12-02 | -30.5% | -31.6% |
| TaskUs, Inc. (TASK) | 2025-04-08 | 2025-10-09 | -23.4% | -28.3% |
| MARTIN MIDSTREAM PARTNERS L.P. (MMLP) | 2024-10-03 | 2024-12-26 | -15.0% | -13.5% |
| PACIFIC BIOSCIENCES OF CALIFORNIA, INC. (PACB) | 2018-09-14 | 2020-01-02 | -11.8% | -11.2% |
| TherapeuticsMD, Inc. (TXMD) | 2022-03-10 | 2022-07-14 | -37.2% | -8.7% |
| SPAR Group, Inc. (SGRP) | 2024-09-03 | 2025-05-23 | -6.3% | -7.1% |
| TALOS ENERGY INC. (TALO) | 2022-09-22 | 2024-02-07 | -5.2% | -3.5% |
