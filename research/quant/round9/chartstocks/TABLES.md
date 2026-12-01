# Chart patterns on US stocks: all tables

Made by `report.py` from the JSON files in this folder. Returns are price only (no dividends), after the costs in PLAN.md section 4 unless stated.

## Data

Companies with a usable SEC match: 621; priced by Nasdaq: 615; no Nasdaq history: 6 (BF.B, DDS, FNMA, ANSS, FMCC, BRK.B). Calendar: 2003-01-02 to 2026-11-30 (6016 days). 10x cuts: 2; fixes applied: 6; member-day moves beyond +-50%: 27.

| Year | Priced members a day | Members a day | Share priced |
|---|---|---|---|
| 2004 | 257 | 495 | 52% |
| 2005 | 262 | 496 | 53% |
| 2006 | 275 | 497 | 55% |
| 2007 | 287 | 497 | 58% |
| 2008 | 303 | 497 | 61% |
| 2009 | 318 | 499 | 64% |
| 2010 | 327 | 498 | 66% |
| 2011 | 334 | 497 | 67% |
| 2012 | 346 | 497 | 70% |
| 2013 | 358 | 497 | 72% |
| 2014 | 364 | 497 | 73% |
| 2015 | 375 | 499 | 75% |
| 2016 | 394 | 502 | 78% |
| 2017 | 412 | 502 | 82% |
| 2018 | 424 | 502 | 84% |
| 2019 | 436 | 501 | 87% |
| 2020 | 447 | 501 | 89% |
| 2021 | 456 | 501 | 91% |
| 2022 | 465 | 500 | 93% |
| 2023 | 474 | 500 | 95% |
| 2024 | 479 | 500 | 96% |
| 2025 | 486 | 500 | 97% |
| 2026 | 494 | 500 | 99% |

Share of member-days priced: 2004-2018 67%, 2019-2026 93%.

## Bandwidth calibration (synthetic random walks only)

Patterns per 1,000 windows. "Paper (sim.)" = LMW Table I, simulated prices. The chosen fixed bandwidth is 1.75 trading days.

| Bandwidth (days) | HS | IHS | BTOP | BBOT | TTOP | TBOT | RTOP | RBOT | DTOP | DBOT | RMS log ratio |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Paper (sim.) | 1.36 | 1.36 | 2.90 | 2.43 | 2.48 | 2.78 | 0.29 | 0.27 | 1.26 | 1.35 | |
| 1.0 | 7.34 | 7.45 | 5.56 | 4.97 | 5.06 | 5.51 | 2.20 | 2.10 | 2.84 | 2.71 | 1.31 |
| 1.25 | 5.03 | 5.08 | 4.08 | 3.72 | 3.79 | 4.04 | 1.30 | 1.32 | 2.88 | 2.78 | 1.00 |
| 1.5 | 3.47 | 3.56 | 2.96 | 2.62 | 2.65 | 2.65 | 0.81 | 0.82 | 2.76 | 2.69 | 0.72 |
| 1.75 | 2.41 | 2.50 | 2.02 | 1.79 | 1.86 | 1.83 | 0.53 | 0.51 | 2.58 | 2.57 | 0.54 |
| 2.0 | 1.73 | 1.74 | 1.39 | 1.28 | 1.25 | 1.25 | 0.39 | 0.39 | 2.44 | 2.36 | 0.56 |
| 2.25 | 1.10 | 1.26 | 0.95 | 0.82 | 0.85 | 0.80 | 0.25 | 0.31 | 2.20 | 2.24 | 0.76 |
| 2.5 | 0.72 | 0.81 | 0.56 | 0.49 | 0.53 | 0.51 | 0.17 | 0.22 | 2.06 | 1.97 | 1.09 |
| Literal 0.3 x CV | 12.89 | 13.65 | 7.96 | 7.26 | 7.70 | 8.19 | 4.68 | 4.22 | 2.90 | 2.63 | |

Cross-validated bandwidths on random walks: median 0.5 days (the grid's floor is 0.5).

## Pattern frequencies

Per 1,000 windows of 38 days (S&P 500 members on the detection day); the paper's real-data rates for comparison (1962-1996).

| Pattern | 2004-2018 count | per 1,000 | per stock-year | 2019-2026 count | per 1,000 | per stock-year | Paper NYSE/AMEX | Paper Nasdaq | ETFs 2004-2026 |
|---|---|---|---|---|---|---|---|---|---|
| HS | 5,842 | 4.61 | 1.16 | 3,311 | 3.57 | 0.90 | 3.80 | 2.24 | 101 |
| IHS | 5,419 | 4.28 | 1.08 | 3,260 | 3.51 | 0.89 | 3.91 | 1.99 | 87 |
| BTOP | 2,647 | 2.09 | 0.53 | 2,000 | 2.16 | 0.54 | 1.71 | 1.01 | 35 |
| BBOT | 2,297 | 1.81 | 0.46 | 1,630 | 1.76 | 0.44 | 1.77 | 1.24 | 24 |
| TTOP | 2,436 | 1.92 | 0.48 | 1,680 | 1.81 | 0.46 | 3.06 | 2.07 | 34 |
| TBOT | 2,757 | 2.18 | 0.55 | 1,913 | 2.06 | 0.52 | 2.82 | 1.92 | 34 |
| RTOP | 3,090 | 2.44 | 0.61 | 1,354 | 1.46 | 0.37 | 3.50 | 2.76 | 86 |
| RBOT | 2,594 | 2.05 | 0.52 | 1,200 | 1.29 | 0.33 | 3.82 | 3.21 | 49 |
| DTOP | 5,903 | 4.66 | 1.17 | 3,384 | 3.65 | 0.92 | 4.90 | 2.94 | 114 |
| DBOT | 4,653 | 3.67 | 0.93 | 2,883 | 3.11 | 0.78 | 4.90 | 2.79 | 70 |

Windows: 2004-2018 1,266,649 stock windows; 2019-2026 927,607.

## Average path after each pattern vs random days

### Scored years (detections 2019 - Nov 2026)

Average return after the pattern, from the entry close (D+1), minus the equal-weight index of members over the same days; 95% range from a bootstrap over months. "Wait day" = detection close to entry close.

| Pattern | n | Wait day | 1 day | 3 days | 5 days | 10 days | 10 days raw |
|---|---|---|---|---|---|---|---|
| HS | 3,296 | -0.00% (-0.06% to +0.05%) | -0.03% (-0.09% to +0.04%) | -0.10% (-0.22% to +0.03%) | -0.13% (-0.29% to +0.03%) | -0.28% (-0.53% to -0.04%) | +0.08% |
| IHS | 3,255 | -0.07% (-0.13% to -0.01%) | -0.02% (-0.09% to +0.06%) | -0.08% (-0.20% to +0.04%) | -0.11% (-0.26% to +0.06%) | -0.20% (-0.44% to +0.04%) | +0.46% |
| BTOP | 1,988 | +0.11% (-0.01% to +0.24%) | -0.01% (-0.10% to +0.07%) | -0.06% (-0.23% to +0.11%) | -0.01% (-0.25% to +0.22%) | -0.24% (-0.54% to +0.06%) | +0.28% |
| BBOT | 1,615 | +0.02% (-0.12% to +0.17%) | +0.06% (-0.04% to +0.16%) | +0.05% (-0.12% to +0.22%) | +0.14% (-0.09% to +0.35%) | +0.11% (-0.27% to +0.45%) | +0.14% |
| TTOP | 1,672 | -0.02% (-0.11% to +0.07%) | +0.01% (-0.07% to +0.10%) | +0.06% (-0.11% to +0.23%) | +0.09% (-0.14% to +0.31%) | +0.07% (-0.30% to +0.46%) | +1.24% |
| TBOT | 1,902 | -0.02% (-0.10% to +0.06%) | -0.00% (-0.10% to +0.10%) | +0.02% (-0.13% to +0.18%) | +0.02% (-0.16% to +0.22%) | -0.12% (-0.38% to +0.15%) | +0.31% |
| RTOP | 1,351 | -0.02% (-0.10% to +0.07%) | -0.04% (-0.12% to +0.03%) | -0.19% (-0.34% to -0.04%) | -0.13% (-0.33% to +0.09%) | -0.14% (-0.45% to +0.17%) | +0.28% |
| RBOT | 1,198 | -0.02% (-0.10% to +0.04%) | -0.03% (-0.11% to +0.05%) | +0.05% (-0.09% to +0.19%) | -0.07% (-0.28% to +0.12%) | -0.15% (-0.48% to +0.15%) | +0.39% |
| DTOP | 3,379 | -0.05% (-0.12% to +0.02%) | -0.02% (-0.07% to +0.05%) | -0.06% (-0.17% to +0.05%) | -0.10% (-0.24% to +0.04%) | -0.22% (-0.44% to +0.01%) | +0.30% |
| DBOT | 2,852 | -0.00% (-0.09% to +0.09%) | -0.07% (-0.15% to +0.01%) | -0.09% (-0.29% to +0.07%) | -0.02% (-0.19% to +0.16%) | +0.07% (-0.18% to +0.33%) | +0.54% |
| random days | 184,302 | -0.00% (-0.00% to +0.00%) | -0.00% (-0.00% to -0.00%) | -0.00% (-0.00% to +0.00%) | +0.00% (-0.00% to +0.01%) | -0.01% (-0.01% to -0.00%) | +0.51% |

### Fitting years (detections 2004-2018), for the record

Average return after the pattern, from the entry close (D+1), minus the equal-weight index of members over the same days; 95% range from a bootstrap over months. "Wait day" = detection close to entry close.

| Pattern | n | Wait day | 1 day | 3 days | 5 days | 10 days | 10 days raw |
|---|---|---|---|---|---|---|---|
| HS | 5,827 | +0.01% (-0.03% to +0.05%) | +0.02% (-0.02% to +0.05%) | +0.06% (-0.01% to +0.13%) | +0.09% (-0.01% to +0.18%) | +0.15% (+0.02% to +0.27%) | +0.56% |
| IHS | 5,418 | +0.04% (+0.00% to +0.08%) | +0.04% (-0.01% to +0.08%) | +0.08% (+0.02% to +0.15%) | +0.07% (-0.02% to +0.15%) | +0.14% (+0.02% to +0.27%) | +0.46% |
| BTOP | 2,646 | -0.09% (-0.15% to -0.03%) | +0.03% (-0.03% to +0.09%) | +0.07% (-0.03% to +0.18%) | +0.08% (-0.05% to +0.22%) | -0.05% (-0.27% to +0.18%) | +0.13% |
| BBOT | 2,266 | -0.01% (-0.09% to +0.07%) | -0.08% (-0.14% to -0.01%) | -0.08% (-0.23% to +0.05%) | -0.07% (-0.26% to +0.11%) | -0.04% (-0.34% to +0.23%) | +0.40% |
| TTOP | 2,427 | -0.03% (-0.14% to +0.06%) | -0.05% (-0.12% to +0.02%) | +0.02% (-0.12% to +0.16%) | +0.11% (-0.09% to +0.31%) | +0.12% (-0.12% to +0.36%) | +0.33% |
| TBOT | 2,755 | +0.04% (-0.03% to +0.11%) | +0.02% (-0.04% to +0.07%) | +0.10% (-0.00% to +0.21%) | +0.09% (-0.04% to +0.24%) | +0.14% (-0.04% to +0.30%) | +0.24% |
| RTOP | 3,087 | +0.04% (-0.01% to +0.09%) | +0.01% (-0.03% to +0.06%) | +0.05% (-0.04% to +0.13%) | +0.10% (-0.02% to +0.22%) | +0.09% (-0.08% to +0.26%) | +0.44% |
| RBOT | 2,593 | -0.01% (-0.06% to +0.04%) | -0.02% (-0.08% to +0.03%) | +0.00% (-0.10% to +0.09%) | -0.01% (-0.13% to +0.10%) | +0.01% (-0.17% to +0.20%) | +0.22% |
| DTOP | 5,903 | +0.00% (-0.03% to +0.04%) | +0.01% (-0.03% to +0.05%) | +0.05% (-0.03% to +0.13%) | -0.01% (-0.09% to +0.09%) | +0.01% (-0.14% to +0.15%) | +0.32% |
| DBOT | 4,648 | -0.03% (-0.08% to +0.01%) | +0.03% (-0.01% to +0.08%) | +0.01% (-0.06% to +0.09%) | +0.10% (+0.00% to +0.20%) | +0.08% (-0.07% to +0.23%) | +0.48% |
| random days | 252,676 | -0.00% (-0.00% to -0.00%) | +0.00% (-0.00% to +0.00%) | -0.00% (-0.00% to -0.00%) | -0.01% (-0.01% to -0.00%) | -0.01% (-0.02% to -0.01%) | +0.37% |

## The paper's distribution test (Kolmogorov-Smirnov)

### Scored years (2019 - Nov 2026)

The paper's test: next-day-but-one log return (D+1 to D+2), normalized per stock, vs all normalized daily returns. Bonferroni line for 10 patterns: P < 0.005.

| Pattern | n | Mean (sd units) | SD | KS statistic (gamma) | KS P | Decile Q | Q P | Paper 1962-96: NYSE/AMEX gamma (P) | Nasdaq gamma (P) |
|---|---|---|---|---|---|---|---|---|---|
| HS | 3,308 | -0.033 | 0.896 | 1.32 | 0.062 | 21.9 | 0.009 | 1.89 (0.002) | 2.31 (0.000) |
| IHS | 3,260 | -0.005 | 0.902 | 1.40 | 0.038 | 26.0 | 0.002 | 1.22 (0.104) | 2.68 (0.000) |
| BTOP | 2,000 | +0.037 | 0.919 | 1.08 | 0.194 | 15.0 | 0.091 | 1.15 (0.139) | 1.60 (0.012) |
| BBOT | 1,630 | +0.035 | 1.085 | 1.01 | 0.256 | 20.2 | 0.017 | 1.76 (0.004) | 1.84 (0.002) |
| TTOP | 1,679 | +0.042 | 0.908 | 1.21 | 0.103 | 15.1 | 0.087 | 0.90 (0.393) | 2.81 (0.000) |
| TBOT | 1,913 | -0.014 | 0.923 | 0.99 | 0.275 | 10.6 | 0.306 | 1.09 (0.185) | 2.34 (0.000) |
| RTOP | 1,354 | -0.021 | 0.818 | 1.67 | 0.007 | 36.2 | 0.000 | 1.84 (0.002) | 2.69 (0.000) |
| RBOT | 1,200 | +0.003 | 0.823 | 1.42 | 0.034 | 35.3 | 0.000 | 2.45 (0.000) | 1.90 (0.001) |
| DTOP | 3,383 | +0.013 | 0.837 | 1.82 | 0.003 | 42.3 | 0.000 | 1.51 (0.021) | 2.29 (0.000) |
| DBOT | 2,882 | -0.041 | 0.838 | 1.46 | 0.027 | 16.8 | 0.051 | 1.06 (0.215) | 2.06 (0.000) |
| ETFs pooled | 190 | +0.048 | 0.978 | 1.00 | 0.254 | 15.1 | 0.090 |  |  |

### Fitting years (2004-2018)

The paper's test: next-day-but-one log return (D+1 to D+2), normalized per stock, vs all normalized daily returns. Bonferroni line for 10 patterns: P < 0.005.

| Pattern | n | Mean (sd units) | SD | KS statistic (gamma) | KS P | Decile Q | Q P | Paper 1962-96: NYSE/AMEX gamma (P) | Nasdaq gamma (P) |
|---|---|---|---|---|---|---|---|---|---|
| HS | 5,842 | -0.003 | 0.877 | 1.11 | 0.168 | 19.1 | 0.025 | 1.89 (0.002) | 2.31 (0.000) |
| IHS | 5,419 | +0.010 | 0.875 | 2.24 | 0.000 | 61.0 | 0.000 | 1.22 (0.104) | 2.68 (0.000) |
| BTOP | 2,647 | +0.009 | 0.882 | 0.83 | 0.492 | 8.5 | 0.482 | 1.15 (0.139) | 1.60 (0.012) |
| BBOT | 2,268 | -0.021 | 1.014 | 1.16 | 0.134 | 10.4 | 0.321 | 1.76 (0.004) | 1.84 (0.002) |
| TTOP | 2,435 | -0.038 | 1.101 | 1.84 | 0.002 | 36.0 | 0.000 | 0.90 (0.393) | 2.81 (0.000) |
| TBOT | 2,757 | -0.003 | 0.946 | 0.83 | 0.492 | 9.6 | 0.387 | 1.09 (0.185) | 2.34 (0.000) |
| RTOP | 3,090 | +0.007 | 0.792 | 2.01 | 0.001 | 57.1 | 0.000 | 1.84 (0.002) | 2.69 (0.000) |
| RBOT | 2,594 | -0.031 | 0.827 | 2.40 | 0.000 | 56.3 | 0.000 | 2.45 (0.000) | 1.90 (0.001) |
| DTOP | 5,902 | +0.014 | 0.851 | 1.57 | 0.014 | 44.0 | 0.000 | 1.51 (0.021) | 2.29 (0.000) |
| DBOT | 4,652 | +0.007 | 0.909 | 0.87 | 0.436 | 11.4 | 0.250 | 1.06 (0.215) | 2.06 (0.000) |
| ETFs pooled | 444 | -0.089 | 0.907 | 1.06 | 0.204 | 6.6 | 0.680 |  |  |

## Fitting years: the 20 runs (holding period choice)

| Test | H (days) | Trades | Growth a year | Benchmark | Gap a year (log) | Random-null position |
|---|---|---|---|---|---|---|
| T1 Head-and-shoulders family | 1 | 11,176 | -27.4% | +8.8% | -40.6% | 0.00 |
| T1 Head-and-shoulders family | 3 | 10,636 | -18.3% | +8.8% | -28.7% | 0.85 |
| T1 Head-and-shoulders family | 5 | 10,140 | -9.7% | +8.8% | -18.7% | 0.39 |
| T1 Head-and-shoulders family | 10 **(chosen)** | 9,732 | -5.3% | +8.8% | -13.9% | 0.42 |
| T2 Double tops and bottoms | 1 | 10,527 | -30.7% | +8.8% | -45.2% | 0.01 |
| T2 Double tops and bottoms | 3 | 10,487 | -22.5% | +8.8% | -34.0% | 0.89 |
| T2 Double tops and bottoms | 5 | 10,246 | -17.9% | +8.8% | -28.2% | 0.99 |
| T2 Double tops and bottoms | 10 **(chosen)** | 9,641 | -6.6% | +8.8% | -15.3% | 0.17 |
| T3 Triangle and rectangle breakouts | 1 | 8,688 | -33.7% | +8.8% | -49.5% | 0.53 |
| T3 Triangle and rectangle breakouts | 3 | 8,316 | -20.4% | +8.8% | -31.3% | 0.99 |
| T3 Triangle and rectangle breakouts | 5 | 7,925 | -18.3% | +8.8% | -28.7% | 1.00 |
| T3 Triangle and rectangle breakouts | 10 **(chosen)** | 7,300 | -10.3% | +8.8% | -19.3% | 1.00 |
| T4 All ten pooled (S&P 500) | 1 | 32,910 | -38.1% | +8.8% | -56.4% | 0.33 |
| T4 All ten pooled (S&P 500) | 3 | 30,205 | -21.3% | +8.8% | -32.4% | 1.00 |
| T4 All ten pooled (S&P 500) | 5 | 27,479 | -16.6% | +8.8% | -26.6% | 1.00 |
| T4 All ten pooled (S&P 500) | 10 **(chosen)** | 23,342 | -6.9% | +8.8% | -15.6% | 0.72 |
| T5 All ten on SPY, QQQ, IWM | 1 **(chosen)** | 377 | +1.9% | +7.4% | -5.2% | 0.07 |
| T5 All ten on SPY, QQQ, IWM | 3 | 342 | -1.0% | +7.4% | -8.1% | 0.55 |
| T5 All ten on SPY, QQQ, IWM | 5 | 313 | -0.7% | +7.4% | -7.8% | 0.47 |
| T5 All ten on SPY, QQQ, IWM | 10 | 256 | -1.2% | +7.4% | -8.3% | 0.45 |

Random-null position = the share of random-entry portfolios at least as good (200 paths here).

## The 5 frozen tests, scored years (entries Jan 2, 2019 - Nov 30, 2026), run once

| Test | H | Trades a year | Growth a year | Benchmark | $2,000 became (benchmark) | Sharpe (bench.) | Worst fall | P beats holding | P centred | Random-null median / position | Pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 Head-and-shoulders family | 10 | 733 | +2.5% | +12.5% | $2,422 ($5,059) | 0.04 (0.55) | -18% | 0.8545 | 0.8833 | -4.9% / 0.001 | no |
| T2 Double tops and bottoms | 10 | 733 | -3.0% | +12.5% | $1,571 ($5,059) | -0.41 (0.55) | -36% | 0.9581 | 0.9710 | -7.3% / 0.012 | no |
| T3 Triangle and rectangle breakouts | 10 | 561 | -5.3% | +12.5% | $1,305 ($5,059) | -0.40 (0.55) | -57% | 0.9184 | 0.9708 | -1.2% / 0.948 | no |
| T4 All ten pooled (S&P 500) | 10 | 1893 | -3.6% | +12.5% | $1,498 ($5,059) | -0.73 (0.55) | -31% | 0.9803 | 0.9926 | -6.0% / 0.037 | no |
| T5 All ten on SPY, QQQ, IWM | 1 | 20 | +0.0% | +15.0% | $2,002 ($6,009) | -0.50 (0.63) | -16% | 0.9594 | 0.9767 | +1.4% / 0.747 | no |

Benchmark: the equal-weight index of members (T1-T4) or the equal-weight SPY/QQQ/IWM trio (T5). Position = the share of 1,000 random-entry portfolios (same stock, direction and holding, random day of the same year) at least as good: the bar needs both P and position below 0.01.

### Trades, costs and the other nulls

| Test | Trades | Hit rate | Avg per trade before costs | after costs | Open positions a day | Days with none | Costs a year | Long share | vs SPY gap a year (P) | Same-day random-stock null median / position |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 | 5,785 | 50% | +0.22% | +0.06% | 29.1 | 0% | 4.0% | 49% | -11.2% (0.911) | +0.2% / 0.181 |
| T2 | 5,779 | 48% | +0.09% | -0.07% | 28.9 | 1% | 4.0% | 46% | -16.7% (0.986) | -9.0% / 0.001 |
| T3 | 4,429 | 49% | -0.11% | -0.27% | 22.2 | 1% | 4.2% | 54% | -19.0% (0.949) | -6.0% / 0.401 |
| T4 | 14,934 | 48% | -0.01% | -0.17% | 74.9 | 0% | 4.0% | 48% | -17.3% (0.996) | -6.3% / 0.018 |
| T5 | 154 | 45% | -0.07% | -0.11% | 0.1 | 93% | 0.7% | 45% | -13.6% (0.975) | -0.2% / 0.353 |

### Before and after costs, and each side alone (growth a year; $2,000 became)

| Test | Zero cost | Planned costs | Costs x2 | Long side only | Short side only |
|---|---|---|---|---|---|
| T1 | +6.7%; $3,331 | +2.5%; $2,422 | -1.6%; $1,761 | +4.8%; $2,898 | -11.4%; $769 |
| T2 | +0.9%; $2,147 | -3.0%; $1,571 | -6.8%; $1,150 | +9.8%; $4,183 | -14.0%; $608 |
| T3 | -1.3%; $1,811 | -5.3%; $1,305 | -9.1%; $940 | +6.2%; $3,218 | -14.4%; $589 |
| T4 | +0.3%; $2,050 | -3.6%; $1,498 | -7.4%; $1,094 | +5.7%; $3,096 | -15.6%; $523 |
| T5 | +0.7%; $2,111 | +0.0%; $2,002 | -0.7%; $1,899 | +2.6%; $2,447 | +0.2%; $2,037 |

### By pattern and side (scored trades)

| Test | Pattern, side | Trades | Avg net | Hit rate |
|---|---|---|---|---|
| T1 | HS short | 2,940 | -0.23% | 46% |
| T1 | IHS long | 2,845 | +0.37% | 53% |
| T2 | DTOP short | 3,125 | -0.50% | 45% |
| T2 | DBOT long | 2,654 | +0.44% | 52% |
| T3 | TTOP long | 555 | +0.57% | 52% |
| T3 | TTOP short | 955 | -1.62% | 41% |
| T3 | TBOT long | 1,055 | +0.15% | 52% |
| T3 | TBOT short | 339 | -0.45% | 48% |
| T3 | RTOP long | 348 | +0.20% | 52% |
| T3 | RTOP short | 553 | -0.42% | 47% |
| T3 | RBOT long | 415 | +0.62% | 56% |
| T3 | RBOT short | 209 | -0.29% | 44% |
| T4 | HS short | 2,470 | -0.14% | 47% |
| T4 | IHS long | 2,263 | +0.31% | 53% |
| T4 | BTOP short | 1,543 | -0.40% | 45% |
| T4 | BBOT long | 1,194 | -0.06% | 53% |
| T4 | TTOP long | 453 | +0.68% | 51% |
| T4 | TTOP short | 757 | -1.90% | 40% |
| T4 | TBOT long | 824 | +0.08% | 51% |
| T4 | TBOT short | 271 | -0.90% | 45% |
| T4 | RTOP long | 125 | +0.22% | 53% |
| T4 | RTOP short | 251 | -0.77% | 47% |
| T4 | RBOT long | 205 | +0.54% | 55% |
| T4 | RBOT short | 95 | -0.84% | 38% |
| T4 | DTOP short | 2,407 | -0.58% | 45% |
| T4 | DBOT long | 2,076 | +0.31% | 50% |
| T5 | HS short | 28 | -0.44% | 36% |
| T5 | IHS long | 25 | +0.27% | 64% |
| T5 | BTOP short | 14 | +0.29% | 57% |
| T5 | BBOT long | 9 | +0.64% | 33% |
| T5 | TTOP long | 6 | +0.16% | 50% |
| T5 | TTOP short | 6 | -1.16% | 33% |
| T5 | TBOT long | 5 | +0.19% | 60% |
| T5 | RTOP long | 3 | -0.66% | 0% |
| T5 | RTOP short | 6 | -0.15% | 50% |
| T5 | RBOT long | 3 | +0.45% | 100% |
| T5 | RBOT short | 3 | -0.56% | 0% |
| T5 | DTOP short | 28 | +0.01% | 46% |
| T5 | DBOT long | 18 | -0.69% | 33% |

### A small account (slots; median and 5-95% range over 200 random orders of same-day signals)

| Test | $2,000, 10 slots of $200 | trades a year | $700, 7 slots of $100 | One share above $200 / $100 | Median entry price |
|---|---|---|---|---|---|
| T1 | $2,136 ($1,662-$2,844) | 237 | $740 ($544-$1,010) | 23% / 53% | $106 |
| T2 | $1,249 ($982-$1,607) | 231 | $489 ($365-$652) | 24% / 53% | $108 |
| T3 | $1,718 ($1,252-$2,808) | 225 | $708 ($492-$1,263) | 24% / 53% | $107 |
| T4 | $1,292 ($881-$2,110) | 250 | $356 ($229-$664) | 23% / 52% | $106 |
| T5 | $2,447 ($2,446-$2,449) | 20 | $850 ($850-$851) | 84% / 100% | $369 |

## Context over the scored years ($2,000 from Jan 2, 2019 to Nov 30, 2026)

| Option | $2,000 became | Growth a year | Worst fall |
|---|---|---|---|
| T-bills | $2,490 | +2.8% | -0% |
| Equal-weight members (price) | $5,059 | +12.5% | -40% |
| SPY (price) | $5,859 | +14.6% | -34% |
| QQQ (price) | $8,499 | +20.1% | -36% |
| IWM (price) | $4,064 | +9.4% | -41% |
| SPY/QQQ/IWM equal weight (price) | $6,009 | +15.0% | -34% |
| SPY with dividends | $6,566 | +16.3% | |
| BTC | $30,195 | +41.1% | -77% |
| Staking yield alone (~5% a year) | $2,939 | +5.0% | (SOL price moves not included) |
| The memecoin rule | about -5% a trade | | |

## Year by year (added after scoring; context, no verdict)

Return in each calendar year: the strategy, the median of 200 random-entry copies, the share of copies at least as good, and the benchmark (equal-weight members).

| Test | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| T1 strategy | +13% | +10% | -0% | +6% | +1% | -11% | -1% | +3% |
| T1 random median | -4% | -7% | -5% | -4% | -4% | -6% | -6% | -2% |
| T1 share of copies as good | 0.00 | 0.03 | 0.10 | 0.10 | 0.11 | 0.87 | 0.17 | 0.21 |
| T2 strategy | -11% | -3% | -10% | -5% | -6% | +6% | +7% | +1% |
| T2 random median | -11% | -9% | -8% | -8% | -5% | -5% | -6% | -5% |
| T2 share of copies as good | 0.59 | 0.24 | 0.72 | 0.33 | 0.56 | 0.00 | 0.00 | 0.20 |
| T4 strategy | +0% | -2% | -10% | -5% | -2% | -6% | -1% | -3% |
| T4 random median | -7% | -5% | -8% | -6% | -5% | -5% | -7% | -4% |
| T4 share of copies as good | 0.00 | 0.32 | 0.84 | 0.43 | 0.13 | 0.60 | 0.04 | 0.36 |
| Benchmark | +28% | +12% | +28% | -12% | +13% | +11% | +10% | +13% |
