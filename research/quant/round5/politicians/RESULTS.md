# Copying US politicians' disclosed stock trades: does a follower beat SPY? (Nov 30, 2026)

## The answer

1. **No.** Buying every stock a member of Congress disclosed buying, at the next open after the filing, did a bit
   **worse than just holding SPY** after costs: about **1-1.5% a year behind** at 3-12 month holds and **4% a year
   behind** at 1 month (Feb 2014 - Nov 2026, 16,413 purchases; SPY +13.5% a year, the follower +9.5% to +12.4%). It
   beat SPY in only 40-49% of months.
2. **Their picks were ordinary, and the delay cost nothing.** Random stocks of the same sector and size, bought the
   same days, did about as well (+9.9% to +12.5% a year): single stocks simply lagged the big-company index in these
   years. Between a politician's trade and the public filing (a median 26 days) their stocks did no better than SPY
   (-0.25%), and copying on the trade date itself would not have beaten SPY either.
3. **No filter cleared the bar on the fitting years (2014-2024).** The nearest miss: stocks that two or more members
   bought within 30 days, held 12 months, beat SPY by 3.6% a year (P 0.0006) but not clearly random stocks like them
   (P 0.058; the bar is 0.0021). They are mostly the giants everyone owns (Microsoft, Apple, Amazon, Nvidia), and a
   plain Nasdaq-100 fund beat SPY by more over the same years (+18.0% vs +13.5% a year), no politicians needed.
4. **The latest two years, scored once, confirm it:** that near-miss shrank to +1.7% a year over SPY (P 0.10) and
   nothing over random similar stocks. Big trades and quick filers looked ahead, but rest on few trades (138
   big-trade signals from 11 members; without the 10 best the gain is gone). Copying everything was even with SPY.
5. **For the owner: an S&P 500 index fund did as well or better with one purchase.** Copying means ~100 new buys a
   month (215 a month in 2025), tax on every sale and maybe currency fees. The copy ETF NANC made +18.5% a year since
   Feb 2023 vs SPY's +17.8%: about the same, for a ~0.75% yearly fee. Nothing to build.

What it means: the "Congress beats the market" stories don't survive a fair test after the 2012 STOCK Act. Members'
disclosed purchases, copied the way a normal person can copy them, behave like random stock picks. An index fund was
the better deal, and it takes no daily work.

## How it was done

1. **The plan came first** (PLAN.md, commit cb2a2a3, before any price was downloaded): the follower, the costs, the
   benchmark and null, 5 strategies plus a sales test, 4 holds (k = 24), the bar P < 0.05 / 24 = 0.0021, and the time
   split (fit on filings before Dec 1, 2024; score the latest two years once).
2. **Disclosures.** Every electronic House Periodic Transaction Report since 2015 (5,722 PDFs from the House Clerk,
   read at about one a second; all 56,070 transaction lines parsed, each PDF checked against its count of date
   pairs) and the Senate's reports from a public mirror (1,442 reports, 2012 - Mar 2021; trades from 2014 on).
3. **Stocks only, priced honestly.** Each ticker is matched to a Yahoo price series that must be a stock, must have
   traded before the trade date, and must carry the same company's name (tickers get reused: "FB" is now an ETF). 69
   renamed companies were mapped to their new tickers by hand and 340 failed tickers reviewed and left out
   (aliases.csv), before any return was computed (6 of them after, see Honesty). 85% of disclosed stock trades got a
   usable series.
4. **The follower** buys at the open of the first trading day after the filing date (equal dollars in each), holds 21,
   63, 126 or 252 trading days, pays 0.10% a side (stress check 0.50%), and gets dividends. Its real portfolio
   (buy-and-hold value of everything it owns; SPY on empty days) is compared month by month with SPY over the same
   days, and with a **null**: for each buy, 20 random stocks of the same sector and size fifth, bought and sold on the
   same days. Intervals and P come from resampling months in 3-month blocks (10,000 times).
5. **Changes after the plan**, all in PLAN.md: two data rules after a first run printed only its verdict (a $1M a day
   liquidity floor; a cut for broken share histories), then two code fixes found after reading the tables (the null
   had drawn funds too; the Senate's 2014 rows had been dropped). The verdict was the same in every run.

## Data

| What | Count |
|---|---|
| House transaction reports listed, 2015 - Nov 27, 2026 | 7,753 (5,722 electronic, read; 2,031 paper scans, 26%, not read) |
| Senate reports (mirror), 2012 - Mar 2021 | 1,442 (979 with trades, from 2014) |
| Transaction lines | 64,100 (House 56,070; Senate 8,030) |
| Stock trades with a ticker | 51,340; 48,509 after removing amended repeats |
| ... with a usable price series | 41,169 (85%); purchases 20,244 of 23,939 |
| ... left out: no history on Yahoo (acquired, merged, delisted) | 5,137 |
| ... left out: the ticker is a fund, or another kind of security now | 1,522 |
| ... left out: Yahoo's series starts after the trade (reused ticker, relisting) | 610 |
| ... left out: the ticker now belongs to another company (name check) | 71 |
| Not stocks, left out before the above | options (825 rows), bonds, Treasuries, funds coded as such |
| Buy signals (one member, one stock, one filing day) | 16,883; 16,413 after the data rules (440 below the liquidity floor, 30 broken series) |
| ... House / Senate | 15,169 / 1,714 |
| Sale signals | 18,266; 17,623 after the data rules |
| Delay from the last trade to the filing (buys) | median 26 days (quartiles 15 and 37); 15% over 45 days; 24% within 14 days |
| Buy signals a month | 70-125 most years; 188 in 2020, 215 in 2025 |

Prices: Yahoo's chart data was checked against Nasdaq's public history on SPY and 10 random tickers from the set
(price_check.json): closes identical on every common day over 10 years, opens within 0.5% on 99.8%+ of days, and the
10-year open-to-open returns equal to 3 decimals. One sampled ticker (Berry, BRY) is gone from both.

## The main table

"A month over SPY" is the follower portfolio's average monthly return minus SPY's, in percentage points, with its P
(the share of resamples at or below 0; the bar is 0.0021). "Over the null" is the same against random stocks of the
same sector and size. "A year over SPY" is the follower's yearly growth minus SPY's. Fit = filings from 2014
(Senate) and 2015 (House) to Nov 2024; scored = filings Dec 2024 - Nov 2026 (House only).

| Strategy | Hold | Fit: a year over SPY | Fit: a month over SPY, P | Fit: over the null, P | Candidate? | Scored: signals | Scored: a year over SPY | Scored: a month over SPY, P | Scored: over the null, P |
|---|---|---|---|---|---|---|---|---|---|
| B all purchases | 1m | -5.0 | -0.35, 0.9855 | -0.12, 0.8291 | no | 3822 | +0.8 | +0.06, 0.4083 | +0.23, 0.1420 |
| B all purchases | 3m | -1.9 | -0.12, 0.8359 | -0.07, 0.6750 | no | 3822 | +0.4 | +0.02, 0.5058 | -0.01, 0.6107 |
| B all purchases | 6m | -1.8 | -0.12, 0.8404 | -0.05, 0.6206 | no | 3822 | +0.2 | +0.00, 0.5583 | -0.07, 0.7978 |
| B all purchases | 12m | -1.2 | -0.07, 0.7088 | -0.01, 0.4286 | no | 3822 | +0.0 | -0.00, 0.5256 | -0.07, 0.7859 |
| F1 big ($50k+) | 1m | -5.5 | -0.25, 0.7600 | -0.04, 0.5441 | no | 138 | +19.9 | +1.77, 0.0975 | +1.23, 0.1568 |
| F1 big ($50k+) | 3m | +1.3 | +0.19, 0.2007 | +0.16, 0.2033 | no | 138 | +11.9 | +1.33, 0.0625 | +0.52, 0.1683 |
| F1 big ($50k+) | 6m | +0.3 | +0.07, 0.3183 | +0.13, 0.1574 | no | 138 | +6.3 | +0.58, 0.0635 | +0.16, 0.3103 |
| F1 big ($50k+) | 12m | +0.4 | +0.07, 0.3329 | +0.02, 0.3580 | no | 138 | +6.4 | +0.57, 0.0412 | +0.23, 0.2823 |
| F2 cluster | 1m | -2.2 | -0.14, 0.8551 | +0.10, 0.4310 | no | 1096 | +3.0 | +0.30, 0.1584 | +0.88, 0.0287 |
| F2 cluster | 3m | +0.7 | +0.07, 0.3925 | +0.01, 0.5649 | no | 1096 | +3.6 | +0.29, 0.1267 | +0.27, 0.2208 |
| F2 cluster | 6m | +2.8 | +0.21, 0.0257 | +0.22, 0.1149 | no | 1096 | +1.0 | +0.08, 0.2416 | -0.01, 0.6406 |
| F2 cluster | 12m | +3.6 | +0.27, 0.0006 | +0.27, 0.0576 | no | 1096 | +1.7 | +0.14, 0.1007 | +0.04, 0.6109 |
| F3 quick (<=14 d) | 1m | -0.8 | -0.02, 0.5277 | +0.21, 0.1756 | no | 760 | +9.6 | +0.71, 0.0589 | +0.94, 0.0185 |
| F3 quick (<=14 d) | 3m | +0.3 | +0.04, 0.4032 | +0.16, 0.0688 | no | 760 | +5.8 | +0.43, 0.1638 | +0.51, 0.1217 |
| F3 quick (<=14 d) | 6m | +0.9 | +0.08, 0.2427 | +0.11, 0.0924 | no | 760 | +2.9 | +0.21, 0.4427 | +0.10, 0.6147 |
| F3 quick (<=14 d) | 12m | +0.4 | +0.05, 0.2686 | +0.09, 0.0910 | no | 760 | +6.9 | +0.50, 0.0655 | +0.32, 0.3089 |
| F4 past winners | 1m | -4.8 | -0.34, 0.9755 | -0.07, 0.6753 | no | 1185 | +7.5 | +0.58, 0.1757 | +0.57, 0.2160 |
| F4 past winners | 3m | -3.1 | -0.20, 0.9205 | -0.18, 0.8940 | no | 908 | +4.9 | +0.37, 0.1781 | +0.33, 0.2791 |
| F4 past winners | 6m | -1.5 | -0.08, 0.6880 | -0.00, 0.4176 | no | 815 | +0.1 | +0.02, 0.4437 | -0.52, 0.9459 |
| F4 past winners | 12m | -0.0 | +0.03, 0.3865 | +0.02, 0.2982 | no | 526 | -0.4 | -0.02, 0.5860 | -0.16, 0.7763 |
| S sales (short) | 1m | -2.9 | -0.22, 0.9442 | +0.05, 0.3780 | no | 4286 | -5.0 | -0.31, 0.7144 | +0.05, 0.2829 |
| S sales (short) | 3m | +0.1 | +0.00, 0.4771 | +0.03, 0.4605 | no | 4286 | -4.1 | -0.25, 0.6722 | -0.06, 0.5094 |
| S sales (short) | 6m | +1.3 | +0.09, 0.2064 | +0.08, 0.1767 | no | 4286 | -4.0 | -0.25, 0.7176 | -0.15, 0.7523 |
| S sales (short) | 12m | +0.9 | +0.06, 0.2702 | +0.05, 0.2937 | no | 4286 | -3.4 | -0.22, 0.7351 | -0.08, 0.6989 |

No variant is a candidate (a candidate must beat both SPY and the null with P < 0.0021), so the plan's answer is
**"no filter found an edge"**; the scored years are shown for completeness and cannot pass. On the fitting years 2
of the 48 P values fall below 0.05 and on the scored years 3; chance alone gives about 2.4 each time. The one very
small P (the cluster's 0.0006 against SPY) is explained next.

**The near-miss, in detail** (cluster, 12 months; the composition and QQQ lines are checks added after the
results): on the fitting years +0.27 points a month over SPY (P 0.0006) and +0.27 over the null (P 0.058); per
trade +3.1% over SPY, while the random similar stocks bought on the same days made +3.6% a trade. It was ahead of
SPY in all 13 calendar years (2014-2026, by 0.6 to 14 points; ahead of the null in 9), and +2.5% a year even at
0.50% a side. Two things temper it. 2014 (+24.9% vs SPY's +10.5%, holding 2-8 stocks; one month +8.1 points)
carries part of it: without 2014 the fit mean is +0.19 a month (the run before the 2014 rows were added had +0.16,
P 0.006).
And the stocks are the giants: 92% of cluster signals sit in the biggest size fifth (all purchases: 69%), led by
Microsoft, Apple, Amazon, Home Depot and Nvidia; tech is 28% (all purchases: 19%). The "same size fifth" of the null
is wider than "the ten biggest companies", so the null can't fully match a mega-cap tilt. Over Feb 2014 - Nov 2026
the Nasdaq-100 fund QQQ made +18.0% a year to SPY's +13.5%: owning the giants beat SPY in this era, whoever bought
them (that is hindsight, not a forecast: nobody knew in 2014 that the giants would win). Scored years: +0.14 a month
over SPY (P 0.10), +0.04 over the null (P 0.61).

## What a follower would have lived through (full sample, Feb 2014 - Nov 2026)

| Strategy | Hold | Months | Follower a year | SPY a year | Difference | Months beat SPY | Worst stretch vs SPY | 0.5% a side: a year over SPY |
|---|---|---|---|---|---|---|---|---|
| B all purchases | 1m | 154 (2014-02 to 2026-11) | +9.5 | +13.5 | -4.0 | 40% | -41% (2014-10-29 to 2026-05-15) | -14.0 |
| B all purchases | 3m | 154 (2014-02 to 2026-11) | +12.0 | +13.5 | -1.4 | 45% | -23% (2021-02-09 to 2026-05-14) | -5.1 |
| B all purchases | 6m | 154 (2014-02 to 2026-11) | +12.0 | +13.5 | -1.5 | 47% | -22% (2021-02-09 to 2026-10-07) | -3.4 |
| B all purchases | 12m | 154 (2014-02 to 2026-11) | +12.4 | +13.5 | -1.0 | 49% | -18% (2021-03-12 to 2026-10-07) | -2.1 |
| F1 big ($50k+) | 1m | 154 (2014-02 to 2026-11) | +11.2 | +13.2 | -2.0 | 46% | -59% (2015-04-01 to 2023-08-29) | -11.0 |
| F1 big ($50k+) | 3m | 154 (2014-02 to 2026-11) | +15.6 | +13.2 | +2.4 | 55% | -38% (2026-09-29 to 2026-11-04) | -1.3 |
| F1 big ($50k+) | 6m | 154 (2014-02 to 2026-11) | +13.8 | +13.2 | +0.7 | 53% | -20% (2015-05-26 to 2020-03-18) | -1.3 |
| F1 big ($50k+) | 12m | 154 (2014-02 to 2026-11) | +13.5 | +13.2 | +0.3 | 52% | -19% (2015-05-26 to 2020-03-18) | -0.7 |
| F2 cluster | 1m | 152 (2014-04 to 2026-11) | +11.9 | +13.1 | -1.2 | 47% | -32% (2017-01-09 to 2026-02-18) | -11.3 |
| F2 cluster | 3m | 152 (2014-04 to 2026-11) | +14.1 | +13.1 | +1.0 | 51% | -20% (2021-02-09 to 2026-02-23) | -2.8 |
| F2 cluster | 6m | 152 (2014-04 to 2026-11) | +15.8 | +13.1 | +2.7 | 52% | -10% (2021-02-09 to 2024-07-15) | +0.7 |
| F2 cluster | 12m | 152 (2014-04 to 2026-11) | +16.4 | +13.1 | +3.3 | 58% | -5% (2021-11-08 to 2022-04-22) | +2.2 |
| F3 quick (<=14 d) | 1m | 154 (2014-02 to 2026-11) | +13.8 | +13.5 | +0.3 | 48% | -33% (2015-04-14 to 2019-07-29) | -10.0 |
| F3 quick (<=14 d) | 3m | 154 (2014-02 to 2026-11) | +14.2 | +13.5 | +0.7 | 53% | -20% (2021-02-09 to 2024-08-02) | -3.0 |
| F3 quick (<=14 d) | 6m | 154 (2014-02 to 2026-11) | +14.3 | +13.5 | +0.8 | 49% | -14% (2021-02-09 to 2021-08-19) | -1.2 |
| F3 quick (<=14 d) | 12m | 154 (2014-02 to 2026-11) | +14.6 | +13.5 | +1.1 | 52% | -9% (2014-02-04 to 2020-03-18) | +0.1 |
| F4 past winners | 1m | 148 (2014-08 to 2026-11) | +10.1 | +13.2 | -3.1 | 47% | -45% (2015-02-17 to 2024-08-02) | -12.8 |
| F4 past winners | 3m | 150 (2014-06 to 2026-11) | +11.3 | +13.1 | -1.8 | 47% | -30% (2014-11-14 to 2024-11-26) | -5.3 |
| F4 past winners | 6m | 148 (2014-08 to 2026-11) | +11.9 | +13.1 | -1.2 | 51% | -26% (2021-02-09 to 2025-08-21) | -3.1 |
| F4 past winners | 12m | 141 (2015-03 to 2026-11) | +13.0 | +13.0 | -0.0 | 52% | -17% (2021-03-12 to 2026-05-15) | -1.1 |
| S sales (short) | 1m | 154 (2014-02 to 2026-11) | +10.2 | +13.5 | -3.3 | 44% | -32% (2014-02-04 to 2026-11-24) | -13.4 |
| S sales (short) | 3m | 154 (2014-02 to 2026-11) | +12.9 | +13.5 | -0.6 | 48% | -20% (2020-03-18 to 2021-02-09) | -4.2 |
| S sales (short) | 6m | 154 (2014-02 to 2026-11) | +13.9 | +13.5 | +0.4 | 51% | -15% (2020-03-18 to 2021-03-12) | -1.5 |
| S sales (short) | 12m | 154 (2014-02 to 2026-11) | +13.7 | +13.5 | +0.2 | 53% | -16% (2020-03-18 to 2021-03-12) | -0.8 |

"Worst stretch vs SPY" is the largest fall of the follower's wealth relative to SPY's, with its peak and trough.
For the 1-month copier it is a slow 11-year slide: -41% against SPY from Oct 2014 to May 2026.

## Trade date vs disclosure date: how much was gone before the public saw it?

Per trade, net % over SPY (90% interval). "Insider-timed" buys at the open after the member's last trade instead of
after the filing. "Gone before the public date" is the stock against SPY between those two opens.

| Strategy | Hold | Trades | Insider-timed: per trade over SPY | Gone before the public date | Follower: per trade over SPY | Insider-timed portfolio: a month over SPY |
|---|---|---|---|---|---|---|
| B all purchases | 1m | 16312 | -0.19 (-0.46 to +0.13) | -0.25 (-0.52 to +0.03) | -0.13 (-0.41 to +0.17) | -0.33 (-0.57 to -0.06) |
| B all purchases | 3m | 16149 | +0.09 (-0.54 to +0.87) | -0.24 (-0.51 to +0.04) | -0.25 (-0.74 to +0.33) | -0.19 (-0.42 to +0.02) |
| B all purchases | 6m | 15893 | -0.31 (-0.99 to +0.36) | -0.23 (-0.50 to +0.05) | -0.41 (-1.17 to +0.32) | -0.16 (-0.37 to +0.03) |
| B all purchases | 12m | 15069 | +0.14 (-1.78 to +2.20) | -0.27 (-0.56 to +0.03) | +0.11 (-1.73 to +2.27) | -0.15 (-0.36 to +0.03) |
| F1 big ($50k+) | 1m | 1143 | +0.16 (-0.49 to +0.76) | +0.04 (-0.51 to +0.61) | +0.03 (-0.48 to +0.58) | +0.19 (-0.54 to +0.70) |
| F1 big ($50k+) | 3m | 1141 | +1.10 (+0.07 to +2.23) | +0.04 (-0.51 to +0.60) | +0.84 (-0.05 to +1.88) | +0.26 (-0.15 to +0.75) |
| F1 big ($50k+) | 6m | 1135 | +1.13 (-0.40 to +2.56) | +0.04 (-0.49 to +0.61) | +0.75 (-0.79 to +2.30) | +0.07 (-0.24 to +0.41) |
| F1 big ($50k+) | 12m | 1104 | +2.73 (+0.15 to +5.49) | +0.10 (-0.44 to +0.68) | +2.35 (-0.18 to +5.17) | +0.10 (-0.21 to +0.47) |
| F2 cluster | 1m | 4118 | +0.13 (-0.17 to +0.45) | -0.03 (-0.53 to +0.54) | +0.26 (-0.13 to +0.67) | -0.12 (-0.38 to +0.26) |
| F2 cluster | 3m | 4093 | +0.49 (-0.16 to +1.19) | -0.03 (-0.54 to +0.54) | +0.29 (-0.27 to +0.85) | -0.02 (-0.20 to +0.24) |
| F2 cluster | 6m | 4047 | +0.58 (-0.21 to +1.25) | -0.05 (-0.56 to +0.51) | +0.79 (-0.01 to +1.49) | +0.01 (-0.11 to +0.16) |
| F2 cluster | 12m | 3855 | +2.15 (+0.30 to +4.13) | -0.08 (-0.60 to +0.50) | +2.61 (+0.98 to +4.56) | +0.08 (-0.04 to +0.22) |
| F3 quick (<=14 d) | 1m | 3854 | +0.05 (-0.37 to +0.55) | +0.01 (-0.20 to +0.21) | +0.24 (-0.21 to +0.73) | +0.27 (-0.24 to +0.74) |
| F3 quick (<=14 d) | 3m | 3825 | +0.77 (-0.00 to +1.74) | +0.03 (-0.18 to +0.23) | +0.73 (+0.08 to +1.55) | +0.18 (-0.11 to +0.39) |
| F3 quick (<=14 d) | 6m | 3755 | +1.12 (+0.25 to +1.98) | +0.02 (-0.19 to +0.23) | +1.19 (+0.26 to +2.04) | +0.12 (-0.11 to +0.27) |
| F3 quick (<=14 d) | 12m | 3602 | +3.21 (+1.21 to +5.33) | +0.04 (-0.19 to +0.25) | +3.32 (+1.16 to +5.60) | +0.16 (-0.05 to +0.28) |
| F4 past winners | 1m | 4914 | -0.04 (-0.50 to +0.49) | -0.08 (-0.38 to +0.26) | -0.07 (-0.45 to +0.33) | -0.15 (-0.39 to +0.12) |
| F4 past winners | 3m | 5380 | +0.22 (-0.48 to +1.01) | -0.03 (-0.26 to +0.21) | -0.11 (-0.69 to +0.52) | -0.09 (-0.24 to +0.12) |
| F4 past winners | 6m | 4490 | -0.59 (-1.57 to +0.39) | -0.14 (-0.44 to +0.15) | -0.80 (-1.69 to +0.08) | -0.06 (-0.26 to +0.14) |
| F4 past winners | 12m | 3741 | +1.99 (-1.24 to +6.00) | -0.17 (-0.40 to +0.06) | +1.81 (-1.14 to +5.18) | +0.05 (-0.14 to +0.21) |

Nothing was gone, because there was nothing to lose: the stocks members bought did no better than SPY between the
trade and the filing (-0.25% over the median 26-day delay), and the insider-timed copy did no better than the
follower. The research literature agrees: studies of the STOCK Act years find members' trades look like random stock
picks (Belmont, Sacerdote, Sehgal and Van Hoek, Journal of Public Economics 2022; NBER working paper w35041, "Capital
in the Capitol"). Studies of the 1990s and 2000s, before the STOCK Act, did find an edge.

## Year by year: did it fade once apps made it popular?

Copy-all-purchases (B), the full-sample portfolio's return in each calendar year: follower / SPY / null, in %.

| Year | Signals filed | 1m hold: follower / SPY / null | 3m | 12m | Per trade, 3m hold: mean (median) |
|---|---|---|---|---|---|
| 2014 | 157 | +15.2 / +18.2 / +12.3 | +14.2 / +18.2 / +15.4 | +15.0 / +18.2 / +14.0 | -0.27 (-0.88), n 157 |
| 2015 | 934 | -8.2 / -0.8 / -5.6 | -1.0 / -0.8 / -5.1 | -2.4 / -0.8 / -4.6 | -0.16 (-0.25), n 934 |
| 2016 | 1031 | +13.8 / +14.7 / +15.0 | +15.7 / +14.7 / +18.1 | +17.0 / +14.7 / +17.5 | +0.38 (-0.18), n 1031 |
| 2017 | 1263 | +20.4 / +21.3 / +22.6 | +21.6 / +21.3 / +22.2 | +22.6 / +21.3 / +22.5 | +0.02 (+0.23), n 1263 |
| 2018 | 1340 | -17.7 / -6.4 / -12.0 | -10.5 / -6.4 / -9.7 | -8.6 / -6.4 / -9.5 | -0.91 (-0.20), n 1340 |
| 2019 | 1494 | +30.3 / +34.0 / +29.7 | +34.4 / +34.0 / +32.8 | +34.3 / +34.0 / +32.6 | -0.78 (-0.94), n 1494 |
| 2020 | 2250 | +20.2 / +18.2 / +27.2 | +21.8 / +18.2 / +27.6 | +20.4 / +18.2 / +27.4 | +2.21 (-0.86), n 2250 |
| 2021 | 1432 | +22.1 / +28.6 / +17.1 | +22.8 / +28.6 / +22.1 | +23.4 / +28.6 / +23.1 | -2.01 (-1.83), n 1432 |
| 2022 | 934 | -12.7 / -18.0 / -18.1 | -14.8 / -18.0 / -16.9 | -14.3 / -18.0 / -16.9 | +1.23 (+1.19), n 934 |
| 2023 | 977 | +14.3 / +24.7 / +17.5 | +16.4 / +24.7 / +20.5 | +18.4 / +24.7 / +20.8 | -1.76 (-2.94), n 977 |
| 2024 | 843 | +7.2 / +26.4 / +11.9 | +16.6 / +26.4 / +17.0 | +17.8 / +26.4 / +16.2 | -1.78 (-2.78), n 843 |
| 2025 | 2579 | +17.7 / +17.7 / +13.2 | +15.7 / +17.7 / +16.3 | +16.9 / +17.7 / +18.3 | -0.45 (-2.80), n 2579 |
| 2026 | 1179 | +11.3 / +6.7 / +8.8 | +11.8 / +6.7 / +10.3 | +9.2 / +6.7 / +10.9 | -0.76 (-3.00), n 915 |

There was nothing to fade. Before the tracker apps spread (2014-2019) the 1-month copier was behind SPY in all 6
years; after (2020-2026) it was behind in 3, ahead in 3, even in 1. The worst years, 2023-2024, are the years a
handful of giant companies carried SPY: every equal-dollar basket of single stocks lagged, the random null too.

## Checks

- **House vs Senate** (copy all purchases; the Senate data ends Mar 2021): the Senate's 1,692 buys did no better.
  A month over SPY, House / Senate: 1m -0.30 (P 0.98) / +0.06 (P 0.46); 3m -0.07 / -0.16; 6m -0.09 / +0.02; 12m
  -0.05 / -0.11.
- **Costs at 0.50% a side** (an expensive broker or thin stocks): copy-all-purchases falls to -14.0% a year vs SPY at
  1m, -5.1% at 3m, -3.4% at 6m, -2.1% at 12m.
- **The null vs SPY** (added after the results): random same-sector, same-size stocks made +9.9% (1m), +12.3% (3m),
  +12.2% (6m) and +12.5% (12m) a year against SPY's +13.4% (monthly compounding); the follower +9.5%, +12.0%, +12.0%,
  +12.4%.
- **The scored-year bright spots** (added after the results): big trades (F1) were 138 signals from 11 members; per
  trade +1.5% (1m), +5.0% (3m), +7.6% (12m) over SPY, but without the 10 best trades -0.2%, +0.7%, -5.9%; the 1-month
  portfolio held about 6 stocks. Quick filers (F3): 760 signals from 33 members; +1.0%, +0.7%, +6.9% per trade,
  without the 10 best +0.4%, -0.5%, +0.7%.
- **Run to run:** the first run (before the data rules), the run before the null fix and the run before the Senate
  fix all gave "no filter found an edge". Copy-all-purchases moved by at most 0.04 points a month (1m: -0.39 first,
  -0.35 final). The cluster 12m variant moved most (+0.16, P 0.006 -> +0.27, P 0.0006), from the 2014 rows.

## NANC and KRUZ (context: the real, fee-paying version of the idea)

| Fund | From | To | Total return | SPY, same days | A year | SPY a year |
|---|---|---|---|---|---|---|
| NANC (copies Democrats) | 2023-02-07 | 2026-11-27 | +90.1% | +86.1% | +18.5% | +17.8% |
| KRUZ (copies Republicans) | 2023-02-07 | - | no data | - | - | - |

NANC by year (NANC / SPY): 2023 (from Feb 7) +23.3 / +18.3, 2024 +28.7 / +26.5, 2025 +19.0 / +18.0, 2026 to Nov 27
+2.2 / +6.7. Its prices already include its fee (about 0.72-0.75% a year, by fund-data sites). It mostly holds the
same giant companies as SPY, so it moves with SPY. KRUZ has no price history on Yahoo any more; fund-data sites list
it as no longer active (around mid-2026; not checked further).

## What it would take in practice (if the owner still wanted to try)

Not recommended, since the test found no edge. For completeness, a normal person would need:

1. **A broker that sells US stocks to residents of their country.** Where the owner lives decides the details:
   - In the **US**: any zero-commission broker. In a normal (taxable) account each sale held under a year is taxed
     as ordinary income; tax-sheltered retirement accounts avoid that but lock the money up.
   - **Outside the US**: a broker with US market access, a W-8BEN form (it sets the US tax on dividends at the treaty
     rate, often 15%), and US dollars. Converting currency at many banks costs 1-2% each way; a US-dollar account
     avoids paying it on every trade. Local tax rules decide whether frequent trading is taxed as income.
   - **UK and EU** residents usually can't buy US-listed funds such as SPY or NANC (local disclosure rules); single US
     stocks are fine, and a locally listed S&P 500 fund is the usual substitute. In **Canada**, tax-sheltered
     accounts (TFSA, RRSP) can hold US stocks; US dividends lose 15% in a TFSA but not in an RRSP.
2. **The disclosures, daily.** The House Clerk's site is free and public; the Senate's needs an agreement click.
   Tracker apps repackage both.
3. **About 100 buys a month and as many sales** (215 buys a month in 2025), with fractional shares to keep equal
   amounts. The US pattern-day-trader rule doesn't apply (holds are 1 month or more).
4. Or an ETF that does it for you (NANC), which so far has matched SPY for a higher fee.

The simple alternative that won here: one S&P 500 index fund, bought once.

## Honesty

- **Tried:** 6 strategies x 4 holds = 24 variants, the bar fixed first (P < 0.0021 on the fitting years, against SPY
  and against the null). Also measured, with no bar: the insider-timed copy, the gap, year by year, House vs Senate,
  the cost stress. Added after the results and labelled so: the concentration of the scored-year bright spots, the
  null's own return vs SPY, and the near-miss's months.
- **What was seen when.** The plan (cb2a2a3) before any price; the alias review (b23142f) before any return. The
  first full run printed only its verdict line ("no filter found an edge") and a warning; prices-only checks then
  found broken series, and amendment 1 (8072c94) added two data rules before any table was read. After the tables
  were read, two code-vs-plan mismatches were fixed (PLAN.md, "Correction" and "Correction 2"): the null pool held
  293 ETFs and 27 mutual funds (now stocks only; the null comparisons moved by at most about 0.1 points a month),
  and the Senate's 2014 rows had been dropped (now in; 166 more Senate buy signals). Six tickers that crossed the
  review's 5-row line only because of those rows were reviewed by the same rule afterwards (2 more House signals).
  No verdict changed. The one number that moved a lot, the cluster near-miss, crossed the bar against SPY (P 0.006
  to 0.0006) but not against the null, and is reported above with why.
- **Departures from the brief:** Stooq now sits behind a JavaScript bot check, so Yahoo's public chart data is the
  price source and Nasdaq's public history the second check; the old Stock Watcher files are gone (403), so the House
  comes from the Clerk's own PDFs and the Senate from a GitHub mirror that ends Mar 2021 (the Senate's own site needs
  an agreement click-through and session cookies, not used); the scored years are House only; the House's paper
  filings (26%, scanned images) were not read (no OCR here); the committee filter was dropped (the disclosures don't
  give committee seats); "purchases only" is the base rather than a filter (a beginner can't easily short), and the
  sales are tested on their own as a 5th signal; KRUZ has no data.
- **Survivorship.** Yahoo keeps no history for most companies that were taken over or delisted, including several
  2025-2026 takeovers (Walgreens, Hess, US Steel, Skechers, Hologic, Electronic Arts) whose whole history is gone.
  15% of disclosed stock trades had no usable series. The null has the same gap. It would take the missing 15% to be
  far better than the rest to turn a 1% a year lag into a gain.
- **The literature agrees** (see the timing section), so this is not a surprising result.

## Limits

- **The public date.** The follower buys at the open after the filing date. The Clerk usually posts a report the day
  it is filed; if it posts later, this follower is a day early, which flatters the follower.
- **Dollar ranges, not amounts.** "Big" (F1) uses the range's lower end ($50,001 and up); the follower puts equal
  dollars in every signal whatever the member's size.
- **Sectors are today's** (Nasdaq's list); 981 buy signals (6%) are on stocks not in today's list and are matched
  among those ("Unknown"). The null draws from the 2,427 stocks members disclosed at some point, not the whole market.
- **Options are left out.** A member's call options are not copied as a stock purchase.
- **Costs** are a flat 0.10% a side; taxes and currency conversion are not in the backtest (both cost a trader more
  than an index holder).
- **The scored years have little power** at 6-12 month holds (one or two independent stretches).

## Files

- `PLAN.md`: the plan, its amendment and the two corrections.
- `fetch.py` (polite downloader), `parse_disclosures.py` (House PDFs and the Senate mirror to one table),
  `ticker_urls.py`, `build_prices.py` (the price panel), `prepare.py` (stock rows, aliases, the three checks,
  signals), `analyze.py` (the registered test), `report.py` (the tables), `check_prices.py` (Yahoo vs Nasdaq),
  `checks_after.py`, `check_cluster_months.py`, `check_cluster_mix.py` (the checks added after the results),
  `selftest_synthetic.py` (the pipeline on synthetic prices with a planted edge: it finds it).
- `aliases.csv`: every reviewed ticker and its decision (69 renamed with a new ticker, 18 renamed with the same
  ticker, 340 left out, each with why).
- `signals.csv.gz`: the 35,149 tested signals before the data rules (side, chamber, member, stock, filing date, trade
  dates, delay, the range's lower end). No other personal details.
- `results.json` (every number above), `monthly_B.csv` (copy-all-purchases by month: follower, SPY, null),
  `price_check.json`, `parse_stats.json`, `prep_stats.json`, `checks.json`.

## Rerun

About 3 hours, nearly all of it the polite downloads (about one request a second). `S` is a scratch folder
outside the repo; each source goes in its own new, empty folder; scripts run with `python -I` from the repo.

    S=<scratch>; Q=research/quant/round5/politicians; PY="python -I"
    # 1. the House index (one zip a year) and every electronic report it lists (DocID starting with 2)
    for y in $(seq 2015 2026); do curl -sS -o $S/dl_house_index/${y}FD.zip \
        https://disclosures-clerk.house.gov/public_disc/financial-pdfs/${y}FD.zip; sleep 2; done
    for y in $(seq 2015 2026); do mkdir -p $S/dl_house_index/x$y; (cd $S/dl_house_index/x$y && unzip -o ../${y}FD.zip); done
    for y in $(seq 2015 2026); do awk -F'\t' -v y=$y 'NR>1 && $5=="P" && substr($9,1,1)=="2" {gsub(/\r/,"",$9);
        print "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/" y "/" $9 ".pdf\t" $9 ".pdf"}' \
        $S/dl_house_index/x$y/${y}FD.txt; done > $S/house_ptr_urls.tsv
    $PY $Q/fetch.py --out $S/dl_house_ptr --sleep 1.0 --list $S/house_ptr_urls.tsv
    # 2. the Senate mirror
    $PY $Q/fetch.py --out $S/dl_senate --sleep 2 \
        https://raw.githubusercontent.com/timothycarambat/senate-stock-watcher-data/master/aggregate/all_daily_summaries.json
    # 3. parse; prices (fetch again after adding aliases); sectors; panel; signals
    $PY $Q/parse_disclosures.py --house-index $S/dl_house_index --house-pdfs $S/dl_house_ptr \
        --senate $S/dl_senate/all_daily_summaries.json --out $S/trades.csv --stats $Q/parse_stats.json
    $PY $Q/ticker_urls.py --trades $S/trades.csv --aliases $Q/aliases.csv --out $S/yahoo_urls.tsv
    $PY $Q/fetch.py --gzip --out $S/dl_yahoo --sleep 1.2 --list $S/yahoo_urls.tsv
    curl -sS -A "Mozilla/5.0 (X11; Linux x86_64)" -H "Accept: application/json" -o $S/dl_nasdaq/screener.json \
        "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25000&download=true"
    $PY $Q/build_prices.py --yahoo $S/dl_yahoo --out-panel $S/work/panel.npz --out-meta $S/work/meta.csv
    $PY $Q/prepare.py --trades $S/trades.csv --panel $S/work/panel.npz --meta $S/work/meta.csv \
        --aliases $Q/aliases.csv --screener $S/dl_nasdaq/screener.json --out-signals $S/work/signals.csv \
        --out-failed $S/work/failed.csv --stats $Q/prep_stats.json
    # 4. the registered test (about 1 minute, under 1 GB) and the tables
    $PY $Q/analyze.py --panel $S/work/panel.npz --signals $S/work/signals.csv --screener $S/dl_nasdaq/screener.json \
        --meta $S/work/meta.csv --out $S/work/results.json --monthly $S/work/monthly_B.csv
    $PY $Q/report.py $S/work/results.json
    # 5. the checks (the second price source: fetch Nasdaq's history for the sample into $S/dl_nasdaq_hist first,
    #    with the same browser user agent as the screener; checks_after.py also wants the first run's results file)
    $PY $Q/check_prices.py --yahoo $S/dl_yahoo --nasdaq $S/dl_nasdaq_hist \
        --symbols SPY,AAPL,ACN,AMP,BAH,BAX,BMY,BRY,CVS,DEO,EMR --out $Q/price_check.json
    $PY $Q/checks_after.py $Q $S/work $S/dl_nasdaq/screener.json
    $PY $Q/check_cluster_months.py $Q $S/work $S/dl_nasdaq/screener.json
    $PY $Q/check_cluster_mix.py $Q $S/work $S/dl_nasdaq/screener.json
    $PY $Q/selftest_synthetic.py $Q $S/selftest

Prices and listings change daily (Yahoo drops the history of companies taken over), so a rerun later will differ a
little.

## Appendix: per trade and per month, every variant

Per trade: net % over SPY a trade (90% interval by resampling months of entry), median, share that beat SPY.
Portfolio: the follower's monthly excess over SPY and over the null, in points a month.

### Fitting years (filings before Dec 1, 2024)

| Strategy | Hold | Signals | Trades done | Per trade: mean (90%) | median | beat SPY | Portfolio: a month over SPY (90%) | P | over the null (90%) | P | a year over SPY | Bar |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B all purchases | 1m | 12591 | 12505 | -0.1 (-0.5 to +0.2) | -0.4 | 47% | -0.35 (-0.60 to -0.09) | 0.9855 | -0.12 (-0.30 to +0.09) | 0.8291 | -5.0 | no |
| B all purchases | 3m | 12591 | 12412 | -0.2 (-0.7 to +0.5) | -0.7 | 47% | -0.12 (-0.28 to +0.08) | 0.8359 | -0.07 (-0.18 to +0.10) | 0.6750 | -1.9 | no |
| B all purchases | 6m | 12591 | 12043 | -0.3 (-1.2 to +0.7) | -1.3 | 47% | -0.12 (-0.27 to +0.07) | 0.8404 | -0.05 (-0.15 to +0.10) | 0.6206 | -1.8 | no |
| B all purchases | 12m | 12591 | 11778 | +0.4 (-1.8 to +2.9) | -2.5 | 46% | -0.07 (-0.23 to +0.12) | 0.7088 | -0.01 (-0.10 to +0.11) | 0.4286 | -1.2 | no |
| F1 big ($50k+) | 1m | 1006 | 1005 | -0.2 (-0.7 to +0.4) | -0.3 | 48% | -0.25 (-0.85 to +0.32) | 0.7600 | -0.04 (-0.72 to +0.61) | 0.5441 | -5.5 | no |
| F1 big ($50k+) | 3m | 1006 | 1002 | +0.3 (-0.6 to +1.2) | +0.1 | 50% | +0.19 (-0.17 to +0.56) | 0.2007 | +0.16 (-0.17 to +0.53) | 0.2033 | +1.3 | no |
| F1 big ($50k+) | 6m | 1006 | 991 | +0.4 (-1.2 to +2.2) | -0.1 | 50% | +0.07 (-0.18 to +0.33) | 0.3183 | +0.13 (-0.09 to +0.35) | 0.1574 | +0.3 | no |
| F1 big ($50k+) | 12m | 1006 | 982 | +2.1 (-0.7 to +5.0) | -0.2 | 50% | +0.07 (-0.18 to +0.32) | 0.3329 | +0.02 (-0.15 to +0.22) | 0.3580 | +0.4 | no |
| F2 cluster | 1m | 3033 | 3012 | +0.2 (-0.3 to +0.7) | -0.2 | 49% | -0.14 (-0.47 to +0.10) | 0.8551 | +0.10 (-0.34 to +0.42) | 0.4310 | -2.2 | no |
| F2 cluster | 3m | 3033 | 2977 | +0.3 (-0.2 to +0.9) | -0.2 | 49% | +0.07 (-0.17 to +0.25) | 0.3925 | +0.01 (-0.35 to +0.29) | 0.5649 | +0.7 | no |
| F2 cluster | 6m | 3033 | 2875 | +1.1 (+0.4 to +1.8) | -0.3 | 49% | +0.21 (+0.03 to +0.34) | 0.0257 | +0.22 (-0.07 to +0.43) | 0.1149 | +2.8 | no |
| F2 cluster | 12m | 3033 | 2840 | +3.1 (+1.1 to +5.2) | +0.0 | 50% | +0.27 (+0.11 to +0.38) | 0.0006 | +0.27 (-0.01 to +0.47) | 0.0576 | +3.6 | no |
| F3 quick (<=14 d) | 1m | 3113 | 3053 | +0.1 (-0.4 to +0.7) | -0.4 | 47% | -0.02 (-0.49 to +0.48) | 0.5277 | +0.21 (-0.16 to +0.63) | 0.1756 | -0.8 | no |
| F3 quick (<=14 d) | 3m | 3113 | 2999 | +0.7 (-0.1 to +1.8) | -0.1 | 49% | +0.04 (-0.21 to +0.32) | 0.4032 | +0.16 (-0.02 to +0.41) | 0.0688 | +0.3 | no |
| F3 quick (<=14 d) | 6m | 3113 | 2958 | +1.3 (+0.4 to +2.4) | +0.0 | 50% | +0.08 (-0.12 to +0.30) | 0.2427 | +0.11 (-0.03 to +0.31) | 0.0924 | +0.9 | no |
| F3 quick (<=14 d) | 12m | 3113 | 2892 | +2.8 (+0.4 to +5.4) | -0.5 | 49% | +0.05 (-0.11 to +0.24) | 0.2686 | +0.09 (-0.03 to +0.27) | 0.0910 | +0.4 | no |
| F4 past winners | 1m | 3743 | 3737 | -0.1 (-0.5 to +0.3) | -0.5 | 47% | -0.34 (-0.70 to -0.06) | 0.9755 | -0.07 (-0.36 to +0.21) | 0.6753 | -4.8 | no |
| F4 past winners | 3m | 4500 | 4481 | -0.2 (-0.8 to +0.6) | -0.6 | 48% | -0.20 (-0.41 to +0.03) | 0.9205 | -0.18 (-0.35 to +0.05) | 0.8940 | -3.1 | no |
| F4 past winners | 6m | 3760 | 3656 | -0.5 (-1.4 to +0.5) | -1.1 | 47% | -0.08 (-0.27 to +0.17) | 0.6880 | -0.00 (-0.15 to +0.20) | 0.4176 | -1.5 | no |
| F4 past winners | 12m | 3576 | 3249 | +2.4 (-0.9 to +6.0) | -1.7 | 47% | +0.03 (-0.16 to +0.24) | 0.3865 | +0.02 (-0.11 to +0.21) | 0.2982 | -0.0 | no |
| S sales (short) | 1m | 13337 | 13294 | -0.4 (-0.8 to -0.0) | -0.1 | 49% | -0.22 (-0.47 to +0.01) | 0.9442 | +0.05 (-0.16 to +0.23) | 0.3780 | -2.9 | no |
| S sales (short) | 3m | 13337 | 13108 | -0.2 (-0.9 to +0.6) | +0.3 | 51% | +0.00 (-0.22 to +0.22) | 0.4771 | +0.03 (-0.13 to +0.15) | 0.4605 | +0.1 | no |
| S sales (short) | 6m | 13337 | 12827 | +0.4 (-0.9 to +1.7) | +1.7 | 54% | +0.09 (-0.10 to +0.28) | 0.2064 | +0.08 (-0.05 to +0.18) | 0.1767 | +1.3 | no |
| S sales (short) | 12m | 13337 | 12495 | -0.1 (-3.3 to +2.8) | +2.6 | 54% | +0.06 (-0.12 to +0.24) | 0.2702 | +0.05 (-0.06 to +0.13) | 0.2937 | +0.9 | no |

### Scored years (filings Dec 1, 2024 - Nov 27, 2026, House only)

| Strategy | Hold | Signals | Trades done | Per trade: mean (90%) | median | beat SPY | Portfolio: a month over SPY (90%) | P | over the null (90%) | P | a year over SPY | Bar |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B all purchases | 1m | 3822 | 3721 | -0.1 (-0.5 to +0.3) | -1.0 | 45% | +0.06 (-0.45 to +0.58) | 0.4083 | +0.23 (-0.14 to +0.70) | 0.1420 | +0.8 | no |
| B all purchases | 3m | 3822 | 3558 | -0.5 (-1.3 to +0.4) | -2.8 | 43% | +0.02 (-0.44 to +0.44) | 0.5058 | -0.01 (-0.21 to +0.16) | 0.6107 | +0.4 | no |
| B all purchases | 6m | 3822 | 3302 | -0.7 (-1.9 to +0.2) | -4.5 | 42% | +0.00 (-0.44 to +0.36) | 0.5583 | -0.07 (-0.29 to +0.11) | 0.7978 | +0.2 | no |
| B all purchases | 12m | 3822 | 2478 | +0.1 (-1.1 to +2.2) | -8.3 | 41% | -0.00 (-0.39 to +0.36) | 0.5256 | -0.07 (-0.32 to +0.12) | 0.7859 | +0.0 | no |
| F1 big ($50k+) | 1m | 138 | 137 | +1.5 (+0.4 to +3.0) | +0.7 | 53% | +1.77 (-0.47 to +4.97) | 0.0975 | +1.23 (-0.98 to +4.51) | 0.1568 | +19.9 | no |
| F1 big ($50k+) | 3m | 138 | 135 | +5.0 (+2.8 to +9.2) | +2.7 | 60% | +1.33 (-0.13 to +4.46) | 0.0625 | +0.52 (-0.87 to +3.48) | 0.1683 | +11.9 | no |
| F1 big ($50k+) | 6m | 138 | 129 | +3.6 (+1.0 to +6.5) | +1.1 | 53% | +0.58 (-0.06 to +1.82) | 0.0635 | +0.16 (-0.52 to +1.43) | 0.3103 | +6.3 | no |
| F1 big ($50k+) | 12m | 138 | 98 | +7.6 (+4.2 to +15.7) | -0.9 | 50% | +0.57 (+0.04 to +1.76) | 0.0412 | +0.23 (-0.57 to +1.33) | 0.2823 | +6.4 | no |
| F2 cluster | 1m | 1096 | 1085 | +0.3 (-0.3 to +0.9) | -0.2 | 49% | +0.30 (-0.27 to +1.41) | 0.1584 | +0.88 (+0.12 to +1.93) | 0.0287 | +3.0 | no |
| F2 cluster | 3m | 1096 | 1060 | +0.3 (-0.9 to +2.2) | -2.1 | 46% | +0.29 (-0.13 to +1.01) | 0.1267 | +0.27 (-0.19 to +0.56) | 0.2208 | +3.6 | no |
| F2 cluster | 6m | 1096 | 1014 | +0.1 (-2.1 to +2.3) | -3.9 | 44% | +0.08 (-0.12 to +0.33) | 0.2416 | -0.01 (-0.67 to +0.36) | 0.6406 | +1.0 | no |
| F2 cluster | 12m | 1096 | 822 | +2.4 (+0.1 to +6.4) | -6.0 | 43% | +0.14 (-0.04 to +0.35) | 0.1007 | +0.04 (-0.52 to +0.28) | 0.6109 | +1.7 | no |
| F3 quick (<=14 d) | 1m | 760 | 741 | +1.0 (+0.5 to +1.3) | +0.2 | 51% | +0.71 (-0.03 to +1.15) | 0.0589 | +0.94 (+0.19 to +1.58) | 0.0185 | +9.6 | no |
| F3 quick (<=14 d) | 3m | 760 | 712 | +0.7 (-0.0 to +1.8) | -2.0 | 47% | +0.43 (-0.23 to +0.78) | 0.1638 | +0.51 (-0.13 to +0.87) | 0.1217 | +5.8 | no |
| F3 quick (<=14 d) | 6m | 760 | 642 | +0.8 (-2.0 to +2.3) | -3.2 | 43% | +0.21 (-0.48 to +0.41) | 0.4427 | +0.10 (-0.49 to +0.37) | 0.6147 | +2.9 | no |
| F3 quick (<=14 d) | 12m | 760 | 489 | +6.9 (+2.7 to +11.6) | -5.4 | 43% | +0.50 (-0.04 to +0.69) | 0.0655 | +0.32 (-0.21 to +0.49) | 0.3089 | +6.9 | no |
| F4 past winners | 1m | 1185 | 1171 | +0.1 (-0.7 to +1.0) | -1.2 | 46% | +0.58 (-0.48 to +1.84) | 0.1757 | +0.57 (-0.56 to +1.75) | 0.2160 | +7.5 | no |
| F4 past winners | 3m | 908 | 880 | +0.3 (-0.4 to +1.2) | -2.1 | 46% | +0.37 (-0.22 to +0.72) | 0.1781 | +0.33 (-0.23 to +0.53) | 0.2791 | +4.9 | no |
| F4 past winners | 6m | 815 | 730 | -1.9 (-3.9 to +0.1) | -6.2 | 41% | +0.02 (-0.47 to +0.52) | 0.4437 | -0.52 (-0.82 to +0.01) | 0.9459 | +0.1 | no |
| F4 past winners | 12m | 526 | 165 | -1.0 (-4.8 to +4.8) | -6.2 | 43% | -0.02 (-0.46 to +0.38) | 0.5860 | -0.16 (-0.58 to +0.20) | 0.7763 | -0.4 | no |
| S sales (short) | 1m | 4286 | 4147 | -0.1 (-0.6 to +0.5) | +0.5 | 53% | -0.31 (-0.78 to +0.36) | 0.7144 | +0.05 (-0.23 to +0.46) | 0.2829 | -5.0 | no |
| S sales (short) | 3m | 4286 | 3878 | +0.1 (-1.1 to +1.3) | +2.1 | 56% | -0.25 (-0.75 to +0.43) | 0.6722 | -0.06 (-0.35 to +0.39) | 0.5094 | -4.1 | no |
| S sales (short) | 6m | 4286 | 3580 | -0.5 (-1.6 to +0.7) | +3.8 | 57% | -0.25 (-0.70 to +0.34) | 0.7176 | -0.15 (-0.38 to +0.16) | 0.7523 | -4.0 | no |
| S sales (short) | 12m | 4286 | 2791 | -3.7 (-8.9 to +1.3) | +9.2 | 60% | -0.22 (-0.65 to +0.27) | 0.7351 | -0.08 (-0.26 to +0.14) | 0.6989 | -3.4 | no |
