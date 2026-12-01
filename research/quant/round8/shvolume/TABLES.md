# FINRA short volume: all tables

Made by `report.py` from the JSON files in this folder. Returns are price returns (no dividends). "Gap" = growth a year over the benchmark (mean monthly log return difference x 12).

## 1. Data checks

**coverage_by_year**

| year | priced members a day | members a day | share |
|---|---|---|---|
| 2009 | 318.1 | 498.8 | 0.638 |
| 2010 | 327.2 | 498.2 | 0.657 |
| 2011 | 333.8 | 497.0 | 0.672 |
| 2012 | 346.1 | 497.0 | 0.696 |
| 2013 | 357.8 | 497.0 | 0.72 |
| 2014 | 364.5 | 497.4 | 0.733 |
| 2015 | 374.6 | 499.0 | 0.751 |
| 2016 | 394.0 | 501.6 | 0.785 |
| 2017 | 412.5 | 502.0 | 0.822 |
| 2018 | 424.0 | 501.6 | 0.845 |
| 2019 | 436.0 | 501.0 | 0.87 |
| 2020 | 446.7 | 501.0 | 0.892 |
| 2021 | 455.8 | 501.0 | 0.91 |
| 2022 | 464.9 | 500.3 | 0.929 |
| 2023 | 474.5 | 500.0 | 0.949 |
| 2024 | 478.8 | 500.0 | 0.958 |
| 2025 | 485.9 | 500.0 | 0.972 |
| 2026 | 494.2 | 500.0 | 0.988 |

**finra_coverage_by_year**

| year | trading days | days with a FINRA file | priced member-days with a FINRA row |
|---|---|---|---|
| 2009 | 252 | 106 | 0.9943 |
| 2010 | 252 | 252 | 0.9999 |
| 2011 | 252 | 252 | 1.0 |
| 2012 | 250 | 250 | 0.9971 |
| 2013 | 252 | 252 | 0.9972 |
| 2014 | 252 | 252 | 1.0 |
| 2015 | 252 | 252 | 0.9996 |
| 2016 | 252 | 252 | 0.9999 |
| 2017 | 251 | 251 | 1.0 |
| 2018 | 251 | 251 | 0.9996 |
| 2019 | 252 | 252 | 0.9998 |
| 2020 | 253 | 253 | 1.0 |
| 2021 | 252 | 252 | 1.0 |
| 2022 | 251 | 251 | 1.0 |
| 2023 | 250 | 250 | 1.0 |
| 2024 | 252 | 252 | 1.0 |
| 2025 | 250 | 250 | 1.0 |
| 2026 | 229 | 229 | 1.0 |

**ratio_by_year**

| year | median daily ratio | mean | 10th pct | 90th pct |
|---|---|---|---|---|
| 2009 | 0.3874 | 0.3886 | 0.229 | 0.5451 |
| 2010 | 0.4078 | 0.4107 | 0.2462 | 0.578 |
| 2011 | 0.4365 | 0.4403 | 0.26 | 0.6256 |
| 2012 | 0.4395 | 0.4425 | 0.2632 | 0.6245 |
| 2013 | 0.4191 | 0.4225 | 0.2522 | 0.5967 |
| 2014 | 0.4122 | 0.4171 | 0.244 | 0.5964 |
| 2015 | 0.4456 | 0.4499 | 0.2583 | 0.6479 |
| 2016 | 0.4578 | 0.4603 | 0.2719 | 0.6517 |
| 2017 | 0.4319 | 0.4368 | 0.2443 | 0.6369 |
| 2018 | 0.4131 | 0.422 | 0.2332 | 0.6235 |
| 2019 | 0.4326 | 0.4388 | 0.2494 | 0.6376 |
| 2020 | 0.4397 | 0.4445 | 0.264 | 0.6312 |
| 2021 | 0.437 | 0.4417 | 0.2655 | 0.6239 |
| 2022 | 0.4861 | 0.4844 | 0.3055 | 0.6606 |
| 2023 | 0.503 | 0.502 | 0.3248 | 0.6783 |
| 2024 | 0.493 | 0.4937 | 0.3151 | 0.6734 |
| 2025 | 0.522 | 0.5185 | 0.328 | 0.7039 |
| 2026 | 0.5165 | 0.5146 | 0.3276 | 0.6978 |

**finra_share_of_volume**

| year | median FINRA total / Nasdaq volume |
|---|---|
| 2009 | 0.226 |
| 2010 | 0.214 |
| 2011 | 0.195 |
| 2012 | 0.223 |
| 2013 | 0.252 |
| 2014 | 0.244 |
| 2015 | 0.235 |
| 2016 | 0.245 |
| 2017 | 0.235 |
| 2018 | 0.222 |
| 2019 | 0.229 |
| 2020 | 0.247 |
| 2021 | 0.245 |
| 2022 | 0.26 |
| 2023 | 0.286 |
| 2024 | 0.31 |
| 2025 | 0.354 |
| 2026 | 0.36 |

**missing_price_share_by_ratio_fifth** (month-end daily ratio of member tickers listed by FINRA; share of each fifth with no Nasdaq price)

| years | fifth 1 (lowest ratio) | 2 | 3 | 4 | fifth 5 (highest) |
|---|---|---|---|---|---|
| 2009-2014 | 0.2948 | 0.2541 | 0.2489 | 0.2733 | 0.3051 |
| 2015-2020 | 0.1822 | 0.1477 | 0.1427 | 0.1523 | 0.1641 |
| 2021-2026 | 0.0616 | 0.0479 | 0.0387 | 0.0374 | 0.0379 |

Companies: {'usable_ciks_member_since_2009': 607, 'priced': 604, 'no_nasdaq_history': 3}. FINRA days missing: 0 (). Mean member ratio 20 days before / after the Aug 1, 2018 seam: [0.4213, 0.4209]. Member-day moves beyond +-50%: 12. 10x cuts: [['CZR', '2014-09-22', 435.0]]. Fixes: [['zero', 'ABT', '2013-01-02', -0.511], ['bad_print', 'GIS', '2010-06-08', -0.495], ['zero', 'WY', '2010-07-20', -0.619], ['zero', 'HON', '2026-06-29', -0.509], ['zero', 'EXPE', '2011-12-21', -0.502]].

Priced members missing from FINRA on more than 20 member-days: {'SPGI': 252, 'JCI': 250, 'WELL': 145, 'GHC': 92, 'ES': 32}

**Seam check** (facility sum vs consolidated, 24 days): passes = True; {'median_short': 0.0, 'median_total': 0.0, 'share_short_within_2pct': 1.0, 'share_total_within_2pct': 1.0}

## 2. Fitting years (2009-01-02 - 2020-12-31): next-period return by fifth, before costs

Each fifth's mean next-period return minus the mean of all eligible stocks (fifth 1 = lowest ratio or biggest drop). t = Newey-West t-value. Top minus bottom a year = fifth 5 minus fifth 1, times periods a year.

| signal | periods | fifth 1 | 2 | 3 | 4 | fifth 5 | t (5 minus 1) | 5 minus 1 a year | periods 5 > 1 |
|---|---|---|---|---|---|---|---|---|---|
| level L5 weekly | 578 | +0.041% | -0.001% | -0.005% | -0.003% | -0.033% | -2.26 | -3.8% | 44% |
| level L5 monthly | 132 | +0.083% | -0.021% | +0.015% | +0.020% | -0.098% | -1.51 | -2.2% | 45% |
| level L20 weekly | 578 | +0.047% | +0.000% | +0.000% | -0.014% | -0.035% | -2.62 | -4.3% | 44% |
| level L20 monthly | 132 | +0.123% | -0.086% | +0.045% | -0.062% | -0.022% | -1.23 | -1.7% | 43% |
| jump L5 weekly | 578 | +0.020% | +0.020% | -0.020% | -0.005% | -0.017% | -1.49 | -1.9% | 46% |
| jump L5 monthly | 132 | +0.041% | -0.012% | +0.127% | -0.082% | -0.074% | -1.26 | -1.4% | 48% |
| jump L20 weekly | 578 | +0.031% | +0.019% | -0.008% | -0.003% | -0.040% | -3.03 | -3.7% | 47% |
| jump L20 monthly | 132 | -0.028% | +0.086% | +0.062% | -0.051% | -0.070% | -0.39 | -0.5% | 46% |

## 3. The grid on the fitting years (after costs; the chosen point per test in bold)

| test | grid point | gap a year | before costs | costs a year | rebalances a year | names replaced (long/short) |
|---|---|---|---|---|---|---|
| T1 | L=5, weekly, high ratio bad | -2.1% | +0.7% | 2.8% | 52 | 38.2/0.0 |
| T1 | L=5, weekly, high ratio good | -3.0% | -0.3% | 2.8% | 52 | 40.1/0.0 |
| T1 | L=5, monthly, high ratio bad | -0.4% | +0.4% | 0.9% | 12 | 47.6/0.0 |
| T1 | L=5, monthly, high ratio good | -1.0% | -0.1% | 0.8% | 12 | 50.0/0.0 |
| T1 | L=10, weekly, high ratio bad | -1.2% | +0.7% | 1.9% | 52 | 24.7/0.0 |
| T1 | L=10, weekly, high ratio good | -2.3% | -0.4% | 1.9% | 52 | 26.2/0.0 |
| T1 | **L=10, monthly, high ratio bad** | -0.3% | +0.5% | 0.8% | 12 | 43.3/0.0 |
| T1 | L=10, monthly, high ratio good | -1.1% | -0.3% | 0.8% | 12 | 47.0/0.0 |
| T1 | L=20, weekly, high ratio bad | -0.5% | +0.7% | 1.3% | 52 | 15.2/0.0 |
| T1 | L=20, weekly, high ratio good | -1.6% | -0.4% | 1.3% | 52 | 16.2/0.0 |
| T1 | L=20, monthly, high ratio bad | -0.5% | +0.2% | 0.7% | 12 | 38.2/0.0 |
| T1 | L=20, monthly, high ratio good | -1.0% | -0.3% | 0.7% | 12 | 41.1/0.0 |
| T2 | L=5, weekly, high ratio bad | -19.0% | +3.2% | 21.2% | 52 | 39.9/38.0 |
| T2 | L=5, weekly, high ratio good | -26.8% | -4.6% | 21.2% | 52 | 38.0/39.9 |
| T2 | L=5, monthly, high ratio bad | -5.7% | +1.4% | 6.1% | 12 | 49.2/46.8 |
| T2 | L=5, monthly, high ratio good | -9.8% | -2.7% | 6.1% | 12 | 46.8/49.2 |
| T2 | L=10, weekly, high ratio bad | -11.4% | +3.5% | 14.0% | 52 | 26.0/24.6 |
| T2 | L=10, weekly, high ratio good | -19.9% | -4.9% | 14.0% | 52 | 24.6/26.0 |
| T2 | **L=10, monthly, high ratio bad** | -4.5% | +2.2% | 5.6% | 12 | 46.1/42.5 |
| T2 | L=10, monthly, high ratio good | -10.1% | -3.5% | 5.6% | 12 | 42.5/46.1 |
| T2 | L=20, weekly, high ratio bad | -6.2% | +3.6% | 8.8% | 52 | 16.0/15.0 |
| T2 | L=20, weekly, high ratio good | -14.9% | -5.1% | 8.8% | 52 | 15.0/16.0 |
| T2 | L=20, monthly, high ratio bad | -4.9% | +1.1% | 5.0% | 12 | 40.3/37.4 |
| T2 | L=20, monthly, high ratio good | -8.4% | -2.4% | 5.0% | 12 | 37.4/40.3 |
| T3 | L=5, weekly, high ratio bad | -25.4% | +1.1% | 25.4% | 52 | 47.0/47.4 |
| T3 | L=5, weekly, high ratio good | -28.8% | -2.3% | 25.4% | 52 | 47.4/47.0 |
| T3 | L=5, monthly, high ratio bad | -7.6% | +0.7% | 7.4% | 12 | 59.3/58.9 |
| T3 | L=5, monthly, high ratio good | -10.4% | -2.0% | 7.4% | 12 | 58.9/59.3 |
| T3 | L=10, weekly, high ratio bad | -16.9% | +1.9% | 17.8% | 52 | 32.5/32.7 |
| T3 | L=10, weekly, high ratio good | -21.9% | -3.2% | 17.8% | 52 | 32.7/32.5 |
| T3 | **L=10, monthly, high ratio bad** | -7.5% | +0.8% | 7.3% | 12 | 59.0/58.3 |
| T3 | L=10, monthly, high ratio good | -10.4% | -2.0% | 7.3% | 12 | 58.3/59.0 |
| T3 | L=20, weekly, high ratio bad | -10.2% | +3.0% | 12.3% | 52 | 21.9/22.4 |
| T3 | L=20, weekly, high ratio good | -17.6% | -4.3% | 12.3% | 52 | 22.4/21.9 |
| T3 | L=20, monthly, high ratio bad | -8.4% | -0.3% | 7.1% | 12 | 56.6/56.6 |
| T3 | L=20, monthly, high ratio good | -9.1% | -1.0% | 7.1% | 12 | 56.6/56.6 |
| T4 | L=5, weekly, high ratio bad, N=10 | -14.9% | +3.5% | 18.4% | 52 | 8.5/0.0 |
| T4 | L=5, weekly, high ratio bad, N=20 | -14.2% | +2.7% | 16.9% | 52 | 15.9/0.0 |
| T4 | L=5, weekly, high ratio good, N=10 | -19.7% | -0.9% | 18.8% | 52 | 8.5/0.0 |
| T4 | L=5, weekly, high ratio good, N=20 | -18.6% | -1.4% | 17.2% | 52 | 16.0/0.0 |
| T4 | L=5, monthly, high ratio bad, N=10 | -4.0% | +0.8% | 4.8% | 12 | 9.5/0.0 |
| T4 | **L=5, monthly, high ratio bad, N=20** | -2.7% | +1.8% | 4.5% | 12 | 18.3/0.0 |
| T4 | L=5, monthly, high ratio good, N=10 | -6.3% | -1.3% | 4.9% | 12 | 9.5/0.0 |
| T4 | L=5, monthly, high ratio good, N=20 | -6.0% | -1.4% | 4.7% | 12 | 18.6/0.0 |
| T4 | L=10, weekly, high ratio bad, N=10 | -10.8% | +2.8% | 13.6% | 52 | 6.3/0.0 |
| T4 | L=10, weekly, high ratio bad, N=20 | -8.3% | +3.9% | 12.2% | 52 | 11.5/0.0 |
| T4 | L=10, weekly, high ratio good, N=10 | -15.4% | -1.1% | 14.2% | 52 | 6.4/0.0 |
| T4 | L=10, weekly, high ratio good, N=20 | -13.8% | -1.1% | 12.7% | 52 | 11.8/0.0 |
| T4 | L=10, monthly, high ratio bad, N=10 | -3.7% | +1.0% | 4.7% | 12 | 9.5/0.0 |
| T4 | L=10, monthly, high ratio bad, N=20 | -3.5% | +1.0% | 4.5% | 12 | 18.5/0.0 |
| T4 | L=10, monthly, high ratio good, N=10 | -5.9% | -1.0% | 4.9% | 12 | 9.5/0.0 |
| T4 | L=10, monthly, high ratio good, N=20 | -6.8% | -2.3% | 4.5% | 12 | 18.1/0.0 |
| T4 | L=20, weekly, high ratio bad, N=10 | -5.8% | +3.8% | 9.6% | 52 | 4.4/0.0 |
| T4 | L=20, weekly, high ratio bad, N=20 | -6.1% | +2.4% | 8.5% | 52 | 7.9/0.0 |
| T4 | L=20, weekly, high ratio good, N=10 | -12.9% | -2.7% | 10.2% | 52 | 4.6/0.0 |
| T4 | L=20, weekly, high ratio good, N=20 | -11.8% | -2.8% | 9.0% | 52 | 8.4/0.0 |
| T4 | L=20, monthly, high ratio bad, N=10 | -4.5% | +0.1% | 4.6% | 12 | 9.3/0.0 |
| T4 | L=20, monthly, high ratio bad, N=20 | -5.4% | -1.0% | 4.3% | 12 | 17.9/0.0 |
| T4 | L=20, monthly, high ratio good, N=10 | -4.6% | +0.1% | 4.7% | 12 | 9.3/0.0 |
| T4 | L=20, monthly, high ratio good, N=20 | -6.7% | -2.3% | 4.4% | 12 | 17.9/0.0 |
| T5 | L=5, weekly, high ratio bad, N=10 | -10.5% | +5.7% | 16.3% | 52 | 7.9/0.0 |
| T5 | L=5, weekly, high ratio bad, N=20 | -7.9% | +6.8% | 14.7% | 52 | 14.5/0.0 |
| T5 | L=5, weekly, high ratio good, N=10 | -16.2% | +0.8% | 17.0% | 52 | 7.5/0.0 |
| T5 | L=5, weekly, high ratio good, N=20 | -13.7% | +1.4% | 15.1% | 52 | 13.6/0.0 |
| T5 | L=5, monthly, high ratio bad, N=10 | -0.9% | +3.3% | 4.2% | 12 | 9.0/0.0 |
| T5 | L=5, monthly, high ratio bad, N=20 | -0.1% | +3.9% | 4.0% | 12 | 17.0/0.0 |
| T5 | L=5, monthly, high ratio good, N=10 | -5.6% | -1.0% | 4.5% | 12 | 8.6/0.0 |
| T5 | L=5, monthly, high ratio good, N=20 | -4.7% | -0.6% | 4.1% | 12 | 15.8/0.0 |
| T5 | L=10, weekly, high ratio bad, N=10 | -6.1% | +5.4% | 11.5% | 52 | 5.6/0.0 |
| T5 | L=10, weekly, high ratio bad, N=20 | -5.8% | +4.3% | 10.0% | 52 | 9.9/0.0 |
| T5 | L=10, weekly, high ratio good, N=10 | -13.4% | -1.5% | 11.9% | 52 | 5.2/0.0 |
| T5 | L=10, weekly, high ratio good, N=20 | -9.0% | +1.2% | 10.2% | 52 | 9.1/0.0 |
| T5 | **L=10, monthly, high ratio bad, N=10** | +0.6% | +4.8% | 4.2% | 12 | 8.8/0.0 |
| T5 | L=10, monthly, high ratio bad, N=20 | -0.6% | +3.2% | 3.8% | 12 | 16.3/0.0 |
| T5 | L=10, monthly, high ratio good, N=10 | -4.3% | -0.0% | 4.2% | 12 | 8.0/0.0 |
| T5 | L=10, monthly, high ratio good, N=20 | -3.8% | +0.0% | 3.8% | 12 | 14.8/0.0 |
| T5 | L=20, weekly, high ratio bad, N=10 | -5.1% | +2.2% | 7.4% | 52 | 3.6/0.0 |
| T5 | L=20, weekly, high ratio bad, N=20 | -1.9% | +4.4% | 6.3% | 52 | 6.2/0.0 |
| T5 | L=20, weekly, high ratio good, N=10 | -7.2% | +0.3% | 7.5% | 52 | 3.2/0.0 |
| T5 | L=20, weekly, high ratio good, N=20 | -9.0% | -2.7% | 6.3% | 52 | 5.6/0.0 |
| T5 | L=20, monthly, high ratio bad, N=10 | -1.7% | +2.1% | 3.8% | 12 | 8.1/0.0 |
| T5 | L=20, monthly, high ratio bad, N=20 | -1.5% | +1.9% | 3.4% | 12 | 14.8/0.0 |
| T5 | L=20, monthly, high ratio good, N=10 | -3.5% | +0.2% | 3.7% | 12 | 7.0/0.0 |
| T5 | L=20, monthly, high ratio good, N=20 | -4.9% | -1.5% | 3.3% | 12 | 13.0/0.0 |

**The chosen points on the fitting years**

| test | frozen | a year | benchmark a year | gap | P (centred) | random position (200) | random median gap |
|---|---|---|---|---|---|---|---|
| T1 skip a fifth (long only) | L=10, monthly, high ratio bad | 11.7% | 12.1% | -0.3% | 0.9512 | 0.050 | -0.6% |
| T2 long-short, level | L=10, monthly, high ratio bad | -3.8% | 0.6% | -4.5% | 0.9996 | 0.005 | -7.0% |
| T3 long-short, jump | L=10, monthly, high ratio bad | -6.8% | 0.6% | -7.5% | 1.0000 | 0.175 | -8.6% |
| T4 shorts leaving, N stocks | L=5, monthly, high ratio bad, N=20 | 9.1% | 12.1% | -2.7% | 0.9850 | 0.185 | -4.2% |
| T5 least shorted, N stocks | L=10, monthly, high ratio bad, N=10 | 12.8% | 12.1% | +0.6% | 0.3734 | 0.020 | -4.0% |

Equal-weight index on the fitting years: 12.1% a year, costs 0.14% a year.

## 4. Scored years (2021-01-04 - 2026-11-30, 71 months), run once

| test | frozen | a year | $2,000 became | benchmark (a year / $2,000) | gap a year | P centred / uncentred | random position | Sharpe | worst fall | months ahead | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 skip a fifth (long only) | L=10, monthly, high ratio bad | 9.7% | $3,450 | 9.9% / $3,494 | -0.2% | 0.8096 / 0.6430 | 0.146 | 0.46 | -21% | 52% | no |
| T2 long-short, level | L=10, monthly, high ratio bad | -2.4% | $1,729 | 3.4% / $2,439 | -5.8% | 0.9924 / 0.9799 | 0.042 | -0.89 | -16% | 41% | no |
| T3 long-short, jump | L=10, monthly, high ratio bad | -5.8% | $1,404 | 3.4% / $2,439 | -9.3% | 1.0000 / 1.0000 | 0.263 | -1.67 | -34% | 30% | no |
| T4 shorts leaving, N stocks | L=5, monthly, high ratio bad, N=20 | 4.8% | $2,638 | 9.9% / $3,494 | -4.8% | 0.9803 / 0.9820 | 0.661 | 0.16 | -25% | 44% | no |
| T5 least shorted, N stocks | L=10, monthly, high ratio bad, N=10 | 12.8% | $4,070 | 9.9% / $3,494 | +2.6% | 0.2071 / 0.2756 | 0.050 | 0.62 | -16% | 54% | no |

Equal-weight index: 9.9% a year, $2,000 -> $3,494, worst fall -23%, Sharpe 0.47, costs 0.15% a year, 495 stocks at the end. SPY (price only): 12.3% a year, $2,000 -> $3,975, worst fall -25%, Sharpe 0.63. T-bills: 3.4% a year, $2,000 -> $2,439.

**Costs and turnover (scored years)**

| test | gap before costs | after | stress (costs x2, borrow 3%) | costs a year | one-way turnover a year | rebalances a year | names replaced (long/short) | stocks held (long/short) | gap to SPY | random median gap | random 5th-95th |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 skip a fifth (long only) | +0.4% | -0.2% | -0.9% | 0.7% | 1.9x | 12 | 49.8/0.0 | 396/0 | -2.4% | -0.5% | -0.9% to -0.1% |
| T2 long-short, level | -0.5% | -5.8% | -12.2% | 4.3% | 6.6x | 12 | 51.6/49.1 | 99/99 | -14.1% | -8.7% | -11.4% to -6.0% |
| T3 long-short, jump | -2.3% | -9.3% | -17.4% | 6.0% | 9.2x | 12 | 73.2/70.5 | 99/99 | -17.6% | -10.5% | -13.3% to -7.8% |
| T4 shorts leaving, N stocks | -1.0% | -4.8% | -8.6% | 3.8% | 11.3x | 12 | 19.0/0.0 | 20/0 | -6.9% | -3.6% | -8.1% to +0.4% |
| T5 least shorted, N stocks | +5.9% | +2.6% | -0.7% | 3.3% | 10.5x | 12 | 8.7/0.0 | 10/0 | +0.4% | -3.8% | -9.9% to +2.5% |

**By calendar year (rule / benchmark)**

| test | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|
| T1 skip a fifth (long only) | +28% / +30% | -12% / -13% | +13% / +13% | +11% / +11% | +9% / +9% | +12% / +13% |
| T2 long-short, level | -12% / +0% | +8% / +2% | -5% / +5% | -1% / +5% | +3% / +4% | -7% / +4% |
| T3 long-short, jump | -12% / +0% | -1% / +2% | -2% / +5% | -7% / +5% | -9% / +4% | -2% / +4% |
| T4 shorts leaving, N stocks | +24% / +30% | -12% / -13% | +16% / +13% | +2% / +11% | -5% / +9% | +7% / +13% |
| T5 least shorted, N stocks | +26% / +30% | -3% / -13% | +19% / +13% | +8% / +11% | +24% / +9% | +5% / +13% |

T4 shorts leaving, N stocks, last picks (signal 2026-10-30; Nov 30 close): BDX ($217), RVTY ($154), F ($12), HAS ($112), IFF ($85), ES ($72), TYL ($415), VMRK ($65), MCK ($1,077), WAB ($293), VLO ($340), ARE ($43), BXP ($63), DXCM ($83), EG ($431), ILMN ($213), VEEV ($265), ULTA ($650), XYL ($96), VLTO ($119)

T5 least shorted, N stocks, last picks (signal 2026-10-30; Nov 30 close): HWM ($221), BAC ($49), KLAC ($146), COO ($61), PTC ($197), FLEX ($75), NRG ($96), CSGP ($33), BKNG ($150), IBKR ($79)

**Scored years: next-period return by fifth, before costs (context, after scoring)**

| signal | periods | fifth 1 | 2 | 3 | 4 | fifth 5 | t (5 minus 1) | periods 5 > 1 |
|---|---|---|---|---|---|---|---|---|
| level L5 weekly | 308 | +0.053% | -0.001% | -0.035% | +0.008% | -0.025% | -1.52 | 42% |
| level L5 monthly | 70 | +0.154% | +0.096% | +0.038% | -0.156% | -0.132% | -1.28 | 47% |
| level L20 weekly | 308 | +0.061% | +0.015% | +0.001% | -0.061% | -0.016% | -1.40 | 45% |
| level L20 monthly | 70 | +0.244% | +0.140% | +0.005% | -0.297% | -0.094% | -1.61 | 44% |
| jump L5 weekly | 308 | -0.018% | -0.009% | +0.028% | -0.001% | +0.001% | 0.45 | 51% |
| jump L5 monthly | 70 | -0.039% | +0.038% | +0.036% | +0.070% | -0.102% | -0.30 | 56% |
| jump L20 weekly | 308 | -0.007% | +0.034% | -0.017% | +0.018% | -0.028% | -0.47 | 50% |
| jump L20 monthly | 70 | -0.000% | +0.163% | -0.041% | +0.039% | -0.161% | -1.01 | 50% |

## 5. Context over the scored span

| what | span | a year | $2,000 became | worst fall |
|---|---|---|---|---|
| SPY with dividends (Yahoo) | 2021-01-04 - 2026-11-30 | 13.8% | $4,291 | -24% |
| BTC (Coinbase) | 2021-01-04 - 2026-11-30 | 11.1% | $3,719 | -77% |
| SOL (Yahoo) | 2021-01-04 - 2026-11-29 | 76.6% | $57,417 | -96% |
| SOL staked, +5% a year (assumed) | 2021-01-04 - 2026-11-29 | 85.5% | $76,570 | -96% |
