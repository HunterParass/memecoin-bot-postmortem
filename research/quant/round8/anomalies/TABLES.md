# Tables (written by report.py)

All returns are price returns (no dividends) for the stocks, the random portfolios and SPY alike. "Gap" = the mean monthly log return minus SPY's, times 12 (the gap in growth a year). Costs are in unless marked "gross".

## 1. Scored years (Jan 2017 - Nov 2026), scored once

| Variant | N, schedule | A year | $2,000 became | Gap to SPY a year (P) | Sharpe vs SPY (P) | Random paths as good: growth / Sharpe | Worst fall | Months ahead | Passes? |
|---|---|---|---|---|---|---|---|---|---|
| V1 52-week high | 20, quarterly | 4.8% | $3,176 | -7.3% (0.9838) | 0.22 vs 0.69 (0.9760) | 97.5% / 97.0% | -41.3% | 46.2% | no |
| V2 12-1 momentum | 10, monthly | 12.7% | $6,538 | -0.0% (0.4107) | 0.46 vs 0.69 (0.7777) | 5.8% / 31.8% | -50.9% | 50.4% | no |
| V3 low volatility | 10, quarterly | 5.1% | $3,282 | -7.0% (0.9635) | 0.26 vs 0.69 (0.9428) | 92.4% / 89.0% | -35.1% | 37.8% | no |
| V4 weekly reversal | 20, biweekly | 6.7% | $3,795 | -5.5% (0.8570) | 0.29 vs 0.69 (0.9680) | 0.5% / 0.9% | -56.3% | 43.7% | no |
| V5 blend of V1-V3 | 20, monthly | 5.6% | $3,443 | -6.5% (0.9814) | 0.29 vs 0.69 (0.9732) | 87.6% / 80.8% | -33.8% | 46.2% | no |

SPY over the same months: 12.7% a year, $2,000 became $6,558 (price only). Bar: gap > 0 with P < 0.01, Sharpe gap > 0 with P < 0.01, and fewer than 1% of 1,000 random same-size, same-turnover portfolios as good on growth and on Sharpe.

Null-centred bootstrap P (no verdict): V1 growth 0.9782, Sharpe 0.9705; V2 growth 0.5930, Sharpe 0.8670; V3 growth 0.9396, Sharpe 0.8933; V4 growth 0.8629, Sharpe 0.9559; V5 growth 0.9647, Sharpe 0.9385

## 2. Before and after costs (scored years)

| Variant | Gap a year, gross | Net (base costs) | Net (costs x2) | Random median: a year / gap | Costs a year | One-way turnover a year | Names replaced per rebalance | Rebalances a year |
|---|---|---|---|---|---|---|---|---|
| V1 | -6.1% | -7.3% | -8.5% | 8.8% / -3.5% | 1.2% | 374.1% | 18.6 of 20 | 4 |
| V2 | +1.3% | -0.0% | -1.4% | 8.3% / -4.0% | 1.3% | 419.6% | 3.3 of 10 | 12 |
| V3 | -6.6% | -7.0% | -7.4% | 9.5% / -2.9% | 0.4% | 133.9% | 3.2 of 10 | 4 |
| V4 | +2.8% | -5.5% | -13.9% | 1.6% / -10.4% | 8.3% | 2428.4% | 18.5 of 20 | 26 |
| V5 | -4.8% | -6.5% | -8.2% | 8.0% / -4.3% | 1.7% | 530.4% | 8.8 of 20 | 12 |

## 3. By era (gap to SPY a year; the chosen N and schedule)

| Variant | Era | Gross | Net | Random median net | Strategy a year | SPY a year |
|---|---|---|---|---|---|---|
| V1 | 2005-2010 | -3.8% | -5.1% | +2.8% | -4.3% | 0.7% |
| V1 | 2011-2016 | -3.3% | -4.7% | -0.2% | 5.0% | 10.1% |
| V1 | 2017-2021 | -8.2% | -9.5% | -3.2% | 5.7% | 16.3% |
| V1 | 2022-2026 | -4.0% | -5.1% | -4.0% | 3.8% | 9.2% |
| V2 | 2005-2010 | +1.4% | -0.4% | +2.2% | 0.3% | 0.7% |
| V2 | 2011-2016 | +3.0% | +1.5% | -0.4% | 11.7% | 10.1% |
| V2 | 2017-2021 | -7.5% | -8.9% | -3.7% | 6.3% | 16.3% |
| V2 | 2022-2026 | +10.2% | +9.0% | -4.4% | 19.5% | 9.2% |
| V3 | 2005-2010 | +1.8% | +1.4% | +3.6% | 2.2% | 0.7% |
| V3 | 2011-2016 | +0.0% | -0.4% | +0.5% | 9.6% | 10.1% |
| V3 | 2017-2021 | -6.5% | -6.9% | -2.2% | 8.5% | 16.3% |
| V3 | 2022-2026 | -6.7% | -7.0% | -3.3% | 1.8% | 9.2% |
| V4 | 2005-2010 | +13.0% | +3.1% | -4.9% | 3.9% | 0.7% |
| V4 | 2011-2016 | +1.3% | -7.8% | -7.7% | 1.8% | 10.1% |
| V4 | 2017-2021 | +8.0% | -1.1% | -10.5% | 15.1% | 16.3% |
| V4 | 2022-2026 | -2.5% | -10.1% | -10.2% | -1.2% | 9.2% |
| V5 | 2005-2010 | -1.6% | -3.6% | +2.3% | -2.8% | 0.7% |
| V5 | 2011-2016 | +0.0% | -2.2% | -1.1% | 7.7% | 10.1% |
| V5 | 2017-2021 | -3.8% | -5.8% | -4.0% | 9.7% | 16.3% |
| V5 | 2022-2026 | -5.8% | -7.2% | -4.5% | 1.7% | 9.2% |

Papers: Jegadeesh & Titman 1993 (momentum), Lehmann 1990 and Jegadeesh 1990 (reversal), George & Hwang 2004 (52-week high), Ang et al. 2006 and Baker, Bradley & Wurgler 2011 (low volatility). Every era here is after the first three; 2005-2010 is before the 2011 low-volatility paper.

## 4. Fitting years (Jan 2005 - Dec 2016): the 30 grid points

| Variant | Schedule | N | Gap a year net | Gross | Sharpe (SPY) | A year | Worst fall | Costs a year | Chosen |
|---|---|---|---|---|---|---|---|---|---|
| V1 | monthly | 10 | -7.6% | -3.5% | -0.18 (0.35) | -2.4% | -60.3% | 4.1% |  |
| V1 | monthly | 15 | -6.8% | -2.9% | -0.14 (0.35) | -1.7% | -59.0% | 3.9% |  |
| V1 | monthly | 20 | -5.0% | -1.2% | -0.01 (0.35) | 0.2% | -54.5% | 3.7% |  |
| V1 | quarterly | 10 | -6.3% | -4.8% | -0.06 (0.35) | -1.1% | -57.7% | 1.5% |  |
| V1 | quarterly | 15 | -6.2% | -4.8% | -0.07 (0.35) | -1.1% | -58.8% | 1.4% |  |
| V1 | quarterly | 20 | -4.9% | -3.5% | 0.01 (0.35) | 0.3% | -54.7% | 1.3% | yes |
| V2 | monthly | 10 | +0.5% | +2.2% | 0.32 (0.35) | 5.9% | -66.2% | 1.7% | yes |
| V2 | monthly | 15 | -0.9% | +0.7% | 0.25 (0.35) | 4.4% | -64.2% | 1.6% |  |
| V2 | monthly | 20 | -1.1% | +0.5% | 0.24 (0.35) | 4.1% | -61.8% | 1.6% |  |
| V2 | quarterly | 10 | -1.9% | -1.1% | 0.20 (0.35) | 3.3% | -66.3% | 0.9% |  |
| V2 | quarterly | 15 | -3.9% | -3.0% | 0.11 (0.35) | 1.3% | -63.0% | 0.8% |  |
| V2 | quarterly | 20 | -3.6% | -2.8% | 0.12 (0.35) | 1.5% | -63.3% | 0.8% |  |
| V3 | monthly | 10 | -0.0% | +0.6% | 0.44 (0.35) | 5.3% | -35.2% | 0.6% |  |
| V3 | monthly | 15 | -1.1% | -0.5% | 0.34 (0.35) | 4.2% | -38.6% | 0.6% |  |
| V3 | monthly | 20 | +0.1% | +0.7% | 0.46 (0.35) | 5.4% | -37.5% | 0.5% |  |
| V3 | quarterly | 10 | +0.5% | +0.9% | 0.50 (0.35) | 5.8% | -32.1% | 0.4% | yes |
| V3 | quarterly | 15 | -0.3% | +0.1% | 0.41 (0.35) | 5.0% | -38.0% | 0.4% |  |
| V3 | quarterly | 20 | -0.1% | +0.2% | 0.44 (0.35) | 5.2% | -36.4% | 0.4% |  |
| V4 | weekly | 10 | -13.8% | +5.8% | -0.23 (0.35) | -8.3% | -79.2% | 19.5% |  |
| V4 | weekly | 15 | -12.2% | +6.9% | -0.22 (0.35) | -6.8% | -74.3% | 19.1% |  |
| V4 | weekly | 20 | -11.6% | +7.0% | -0.22 (0.35) | -6.3% | -70.6% | 18.6% |  |
| V4 | biweekly | 10 | -4.4% | +5.6% | 0.13 (0.35) | 0.8% | -84.4% | 10.0% |  |
| V4 | biweekly | 15 | -3.0% | +6.7% | 0.17 (0.35) | 2.2% | -77.9% | 9.7% |  |
| V4 | biweekly | 20 | -2.3% | +7.1% | 0.19 (0.35) | 2.9% | -74.7% | 9.5% | yes |
| V5 | monthly | 10 | -4.7% | -2.2% | -0.01 (0.35) | 0.5% | -50.0% | 2.5% |  |
| V5 | monthly | 15 | -4.4% | -2.1% | 0.02 (0.35) | 0.8% | -46.8% | 2.2% |  |
| V5 | monthly | 20 | -2.9% | -0.8% | 0.15 (0.35) | 2.3% | -45.5% | 2.1% | yes |
| V5 | quarterly | 10 | -4.7% | -3.6% | -0.01 (0.35) | 0.5% | -49.0% | 1.1% |  |
| V5 | quarterly | 15 | -3.9% | -2.9% | 0.06 (0.35) | 1.2% | -49.1% | 1.0% |  |
| V5 | quarterly | 20 | -3.6% | -2.6% | 0.09 (0.35) | 1.5% | -50.3% | 1.0% |  |

Random null on the fitting years for the chosen points (share of 1,000 paths as good, growth / Sharpe): V1 100.0% / 100.0%; V2 55.5% / 63.4%; V3 76.3% / 29.0%; V4 1.4% / 1.3%; V5 99.1% / 99.0%

## 5. A $2,000 account: the last scored rebalance

| Variant | Date | Stocks | Slot on $2,000 | Picks priced above that slot | Picks |
|---|---|---|---|---|---|
| V1 | 2026-10-01 | 20 | $100 | 17 | RVTY, NDSN, PFE, TMO, WST, TECH, BIIB, WAT, NTAP, MTD, A, CRL, ILMN, FTNT, PANW, P, IQV, CRWD, ABBV, HPE |
| V2 | 2026-11-02 | 10 | $200 | 7 | INTC, WDC, MU, ILMN, STX, DELL, LITE, MRNA, MRVL, SNDK |
| V3 | 2026-10-01 | 10 | $200 | 0 | FRT, L, LNT, O, ATO, WEC, REG, FE, DUK, EVRG |
| V4 | 2026-11-23 | 20 | $100 | 16 | AMD, AMAT, TER, LRCX, MU, FCX, INTU, NVDA, FSLR, MPWR, ORCL, SMCI, TWLO, DELL, LITE, BE, COIN, HOOD, MRVL, SNDK |
| V5 | 2026-11-02 | 20 | $100 | 15 | KO, NDSN, PFE, TRV, CVX, UNP, JNJ, GWW, CSX, IEX, CB, DGX, ED, MAR, HST, EG, AIZ, TRGP, KMI, XOM |

## 6. Context (no verdict)

- Equal weight of all eligible members (about 384 stocks, monthly, same costs): scored 10.1% a year (gap -2.4%, Sharpe 0.51 vs 0.69); fitting 8.3% (gap +2.8%).
- Weekly reversal before costs, gap a year: traded at the signal-day close (impossible) vs the next close: 2005-2010 +17.0% vs +13.0%; 2011-2016 +1.0% vs +1.3%; 2017-2021 -1.9% vs +8.0%; 2022-2026 -1.2% vs -2.5%; 2005-2016 +9.0% vs +7.1%; 2017-2026 -1.5% vs +2.8%
- Low volatility + 1.5% a year (dividend allowance): gap -5.5% (P 0.9268), Sharpe 0.38 vs 0.69 (P 0.8831).
- SPY 2016-12-30 - 2026-11-30: price only $6,558 (12.7% a year); with dividends (Yahoo) $7,634 (14.5% a year).
- BTC from 2017-01-03: $2,000 -> $114,704 (50.5% a year, worst fall -83.4%); SOL from 2020-04-10: $150,528 (staked $208,030).
- Stocks exactly at their 52-week high on monthly signal days (scored years): median 18, most 119; more than 10 on 67.8% of them, more than 20 on 46.6%. Eligible stocks a signal day: about 454.

## 7. Reversal before and after its papers (Ken French, all US stocks, monthly, before costs)

| Span | Reversal factor (low minus high last month), % a year (t) | Big-stock losers minus the market (t) |
|---|---|---|
| before_1990 (192607-198912) | +11.11 (7.52) | +2.16 (1.41) |
| after_1990 (199001-202609) | +1.57 (0.78) | -1.05 (-0.52) |
| since_2005 (200501-202609) | -0.74 (-0.31) | -2.70 (-1.04) |
| since_2017 (201701-202609) | -1.14 (-0.3) | -2.75 (-0.69) |

## 8. Data checks

- Calendar 2003-01-02 - 2026-11-30 (6016 days). Companies: 621 matched, 615 priced by Nasdaq, 6 without Nasdaq history.
- Member-days covered: 66.0% on the fitting years, 91.3% on the scored years.

| Year | Priced members a day | Members a day | Share |
|---|---|---|---|
| 2004 | 257.3 | 494.8 | 52.0% |
| 2005 | 262.1 | 495.9 | 52.9% |
| 2006 | 274.6 | 497.0 | 55.3% |
| 2007 | 286.9 | 497.0 | 57.7% |
| 2008 | 303.2 | 497.4 | 61.0% |
| 2009 | 318.1 | 498.8 | 63.8% |
| 2010 | 327.2 | 498.2 | 65.7% |
| 2011 | 333.8 | 497.0 | 67.2% |
| 2012 | 346.1 | 497.0 | 69.6% |
| 2013 | 357.8 | 497.0 | 72.0% |
| 2014 | 364.5 | 497.4 | 73.3% |
| 2015 | 374.6 | 499.0 | 75.1% |
| 2016 | 394.0 | 501.6 | 78.5% |
| 2017 | 412.5 | 502.0 | 82.2% |
| 2018 | 424.0 | 501.6 | 84.5% |
| 2019 | 436.0 | 501.0 | 87.0% |
| 2020 | 446.7 | 501.0 | 89.2% |
| 2021 | 455.8 | 501.0 | 91.0% |
| 2022 | 464.9 | 500.3 | 92.9% |
| 2023 | 474.5 | 500.0 | 94.9% |
| 2024 | 478.8 | 500.0 | 95.8% |
| 2025 | 485.9 | 500.0 | 97.2% |
| 2026 | 494.2 | 500.0 | 98.8% |

- Fixes applied: [['zero', 'ABT', '2013-01-02', -0.511], ['bad_print', 'GIS', '2010-06-08', -0.495], ['zero', 'WY', '2010-07-20', -0.619], ['zero', 'HON', '2026-06-29', -0.509], ['zero', 'JCI', '2007-06-29', -0.751], ['zero', 'EXPE', '2011-12-21', -0.502]]; 10x cuts: [['SIG', '2008-09-11', 21.018], ['CZR', '2014-09-22', 435.0]].
- Member-day moves beyond +-50%: 27 (listed in checks.json).

