# BDC discounts: results (Dec 1, 2026)

## The answer

1. **No rule passed.** From March 2022 to November 2026, each quarter buying the business development companies
   (BDCs) with the widest discounts to their NAV did not beat simply holding all of them, by more than luck.
   **$2,000 in the 10 widest became $2,222** (+2.3% a year). All BDCs: $2,040 (+0.4%). The 5 widest: $1,778
   (-2.5%). **SPY: $3,426** (+12.2% a year).
2. **The cheap BDCs' prices did hold up better than the group's, but what they owned lost value.** The 10 cheapest
   gained about 9.5 points a year on the group from their discounts (P 0.001), but their NAV fell (-1.1% a year
   with payouts) while the group's NAV grew (+5.8%). Net gain over the group: +2.5% a year, luck-sized (P 0.21).
3. **Cheap was often cheap for a reason.** When a BDC traded 25% or more below its NAV, its next reported NAV fell
   by more than 2% about half the time (52%). Near NAV: 19%. Picking only BDCs whose NAV had held steady did not
   help (+0.5% a year over the group).
4. **The whole sector got cheaper.** The typical BDC went from 4% below NAV (Mar 2022) to 26% below (2026) in a
   sector-wide sell-off in 2025 - 26. A BDC 20% or more below NAV was narrower a year later only 53% of the time.
   In the 2020 crash BDCs fell 58% in a month (SPY 34%), then more than doubled; Feb - Dec 2020: -8% (SPY +13%).
5. **This weakens the closed-end fund lead.** The same idea on a different set of funds did not work. Caveats:
   only 4.7 years could be tested (BDC NAVs exist in machine-readable form from 2021 only), and six BDCs that
   were merged away are missing (no free prices or NAVs); they would probably have helped the rule a little.

**What it means for the owner.** The CEF rule (buy the 10 widest-discount closed-end funds) now looks less like a
general law and more like something that may be specific to CEFs, or to its own years. In BDCs, a wide discount
often warned that the loans inside were going bad. Nothing here is worth money or a paper test, and it has nothing
to do with the memecoin bot. The CEF paper-test proposal stands on its own and needs the survivor check first.

**Next action for you: none.**

## How it was done

- **The BDCs.** Every company that files 10-Qs and 10-Ks as a BDC (SEC file numbers 814-), filed a report since
  Jul 2021, and whose shares trade on NYSE or Nasdaq: 58 found from SEC data (XBRL frames of "NAV per share",
  BDC election forms N-54A/N-54C, and each company's filing history). 53 have prices; 5 dead ones (BKCC, FCRD, LRFC,
  MRCC, OBDE, all merged 2023 - 2026) have no price anywhere free, and SLR Senior (merged Apr 2022) has no NAV
  data. 37 - 45 BDCs passed the liquidity screens at each decision.
- **NAV per share** from SEC company facts (XBRL), as first published, dated by the filing day of the company's own
  10-Q or 10-K (never the quarter end), put on today's share basis for splits. **Prices and volumes** from
  Nasdaq's public API (Yahoo for AFCG and SVVC), **dividends and splits** from Yahoo, **T-bills** from the US Treasury.
- **Why only from March 2022.** BDCs only had to file machine-readable (XBRL) financial data from 2022, so SEC
  company facts hold quarterly NAVs from late 2021. The test starts at the first quarter when at least 80% of
  listed BDCs had their latest NAV in the data (Mar 21, 2022: 54 of 57). The brief's 2017 - 2026 test with a fit
  period through 2016 was not possible; nothing was fitted (every setting fixed in PLAN.md beforehand).
- **The signal.** Four times a year, on the first trading day on or after Mar 20, May 20, Aug 20 and Nov 20 (just
  after each filing season): discount = yesterday's close / the NAV of the company's latest filed report - 1. Buy
  at that day's close, equal weight, hold until the next decision.
- **Eligible:** price at least $2, listed at least 6 months, median trading at least $100,000 a day, latest NAV
  at most 200 days old. **Costs:** 0.10% - 0.50% each way by liquidity plus 0.05% slippage, on every trade.
- **The bar** (fixed before any price was read): beat the equal-weight basket of all eligible BDCs AND the held
  BDCs' own NAV return, each with P < 0.01 (5 rules, 0.05 / 5) from a block bootstrap over months (6-month blocks),
  and beat 99% of 2,000 random portfolios of the same size from the same pool with the same number of swaps (the
  share of random paths at least as good: the uncentred check).

## Results (Mar 21, 2022 - Nov 25, 2026, 57 months, after costs)

| Rule | a year | $2,000 became | vs basket | P | vs own NAV | P | random P | Pass? |
|---|---|---|---|---|---|---|---|---|
| 1. 5 widest discounts | -2.5% | $1,778 | -2.0% | 0.72 | +6.3% | 0.13 | 0.68 | no |
| 2. 10 widest discounts | +2.3% | $2,222 | +2.5% | 0.21 | +6.6% | 0.14 | 0.084 | no |
| 3. 5 widest by z-score (from Aug 2022) | +1.1% | $2,095 | -0.2% | 0.54 | +2.5% | 0.37 | 0.25 | no |
| 4. 5 widest with NAV steady or rising | +0.2% | $2,016 | +0.5% | 0.49 | +1.5% | 0.44 | 0.88 | no |
| 5. Discount part alone (rule 2's picks) | (+2.3%) | | +9.5%* | 0.001 | +6.6%* | 0.14 | 0.0005 | no |

\* Rule 5 is scored on its narrowing return (price return minus NAV return, after costs): against the basket's
narrowing (-2.9% a year: the sector's discounts widened) and against zero. It passed two of its three tests but
not "better than zero". "vs" columns are average monthly gaps x 12; "a year" is compounded.

| Same months | a year | $2,000 became | worst fall (month ends) |
|---|---|---|---|
| Rule 2 (10 widest) | +2.3% | $2,222 | -31% |
| Rule 2's BDCs, NAV only (to Sep 30, 2026) | -1.2% | $1,895 | -9% |
| All BDCs, equal weight | +0.4% | $2,040 | -22% |
| SPY | +12.2% | $3,426 | -20% |

**By year** (rule 2 / all BDCs / SPY): 2022 (from Mar 21) -13% / -13% / -13%; 2023 +36% / +25% / +26%; 2024
+17% / +10% / +25%; 2025 -10% / -4% / +18%; 2026 (to Nov 25) -10% / -11% / +6%. Rule 2 swapped about 11 BDCs a
year (turnover 108%); costs about 0.7% a year. Every rule trailed SPY by 8 - 13% a year.

**Where the result came from (rule 2, to Sep 30, 2026).** Price return +5.4% a year (average month x 12) against
the basket's +2.9%; the same BDCs' NAV return -1.1% against the basket's +5.8%. So their discounts closed about
9.5 points a year relative to the group, and their NAVs lost about 7 points a year relative to it.

**Power.** The gap to the basket wobbled by about 7.5% a year (rule 2) to 11% (rule 1); with 57 months a rule
needed to beat the basket by roughly 8 - 12% a year to reach P < 0.01. Rule 2 did +2.5%.

**The average discount** (median eligible BDC, at the quarterly decisions): Mar 2022 -4%, Nov 2022 -11%, Mar 2023
-14% (the bank scare), Nov 2023 -5%, May 2024 +0.4% (the narrowest), Nov 2024 -5%, Aug 2025 -9%, Nov 2025 -20%,
Mar - Aug 2026 -26%. In Mar 2022 37% of BDCs traded above NAV; in May 2026 11%.

**Did wide discounts narrow?** (BDC-decisions in the test; next decision is about 3 months later)

| BDC-decisions | narrower 3 months later | average change | narrower a year later | average change |
|---|---|---|---|---|
| all | 45% | -1.1 points | 40% | -4.1 points |
| 10% or more below NAV | 48% | -0.4 | 47% | -1.8 |
| 20% or more below NAV | 48% | +0.1 | 53% | +0.8 |
| at a premium | 44% | -2.0 | 38% | -5.3 |

Compared with all BDCs, wide discounts held up (they were the ones least likely to widen further), but in plain
terms they did not close: the CEF study found 84% of funds 15% below NAV closer a year later; here 53%.

**Value traps** (the next reported NAV fell by more than 2%):

| BDC-decisions | NAV fell > 2% | ... and the discount widened too | next 3 months' price: NAV fell / the rest |
|---|---|---|---|
| all | 28% | 15% | -2.9% / +2.3% |
| 15% or more below NAV | 41% | 20% | -2.5% / +3.5% |
| 25% or more below NAV | 52% | 26% | -2.3% / +6.2% |
| within 5% of NAV or above | 19% | 11% | -3.4% / +1.9% |

The wider the discount, the likelier the NAV was to fall next. Where it did not fall, wide discounts paid well
(+6.2% in 3 months); but the past NAV change (rule 4's filter) did not tell the two apart in advance.

**The 2020 crash** (prices only; the 40 BDCs with prices then): Feb 19 - Mar 23, 2020: -58% (SPY -34%); Mar 23 -
Dec 31: +127% (SPY +70%); the year from Feb 19: -8% (SPY +13%). Quarterly NAVs for 2020 are not in the data, so the
quarterly rules cannot be run there.

**The annual look (information only, not part of the bar).** Once a year in April, using fiscal-year-end NAVs,
Apr 2019 - Nov 2026 (8 decisions): the 10 widest +5.1% a year ($2,000 became $2,921), all BDCs +3.9% ($2,682),
SPY +14.4% ($5,595). Gap to the basket +2.4% a year (P 0.17), random P 0.10: not proven either. Its worst fall was
-56% (2020: in April 2020 the median BDC stood 49% below its Dec 2019 NAV).

## Against our other options ($2,000 from Mar 21, 2022 to Nov 25, 2026)

| Option | Result | Worst fall |
|---|---|---|
| 10 widest-discount BDCs (rule 2) | $2,222 (+2.3% a year) | -31% |
| All BDCs | $2,040 (+0.4%) | -22% |
| SPY | $3,426 (+12.2%) | -22% (daily) |
| BTC | $2,940 (+8.6%) | -67% |
| SOL | $1,586 (-4.8%) | -93% |
| SOL staked (~5% a year on top) | about $1,990 | -93% |
| The memecoin rule | about -5% a trade | |

Over these years BDCs were a poor place to be: SPY beat every BDC rule by 8 - 13% a year. The rule still beat SOL
and the memecoin rule.

## What it would take in practice ($700 - $2,000)

- A broker that sells US-listed shares with no or tiny commissions. 10 BDCs of $70 - $200 each; most BDC shares
  cost $5 - $30, so whole shares work. A $1 commission on a $70 position is 1.4% each way: it would eat the whole
  (unproven) edge.
- Four times a year (about 30 minutes): look up each BDC's latest NAV per share (in its quarterly report or
  earnings release), divide the price by it, buy the 10 widest that trade at least $100,000 a day, sell the rest.
  About 11 swaps a year.
- BDCs pay out about 10 - 12% a year in cash, taxed as ordinary income in the US; outside the US part of it is
  often withheld at source. Taxes are not in these numbers. Check your own rules.
- Expect drops like 2020 (-58% in a month) and 2025 - 26 (-31% at the worst month end for rule 2).

## Honesty

- **Tried:** 5 rules fixed before any price was read (k = 5, so P < 0.01 each), plus one annual look declared
  beforehand as information only. Nothing was fitted. Plan committed Dec 1, 2026 01:15 UTC (d0d267a); data
  cleaning and frozen choices 01:26 (aae5d14); scored 01:26.
- **A bug fixed after the first run** (Amendment 3): the monthly series also had a point at each decision day, so
  the yearly gaps were overstated by about a third. Fixed to month ends (as the plan said) and rerun once at 01:27;
  every verdict was the same in both runs (the first run's numbers are in PLAN.md).
- **Seen before scoring:** SEC metadata, NAV dates, source spans, split and dividend events, and a data check that
  printed every discount beyond -50% / +50% or moving more than 30 points (it showed the sharp widening of March
  2026). No portfolio or holding return had been computed.
- **Departures from the brief:** test window Mar 2022 - Nov 2026 instead of 2017 - Nov 2026, and no fit period
  (no quarterly NAV data before late 2021 can be had keylessly: BDC XBRL starts in 2022 and the filings themselves
  sit on www.sec.gov, which refuses a generic User-Agent); the 2020 crash is reported from prices and the annual
  look only; rule 5 uses rule 2's picks.

## Limits

- **Short and one-sided window.** 4.7 years, during which the whole sector's discount widened from -4% to -26%
  (a sector-wide sell-off in 2025 - 26). A longer history could look different; the CEF study's 10 years were
  mostly calm for discounts.
- **Survivorship.** Six listed BDCs alive during the test are missing (BKCC, FCRD, LRFC, MRCC, OBDE: no free price
  history; SUNS: no NAV data). All six were merged into other BDCs, usually at exchange ratios based on NAV, which
  pays holders of a discounted BDC; several traded at wide discounts before. So the gap probably makes the rules
  look a little worse than they were; how much is unknown. The CEF study's gap went the other way in size (about
  half the funds missing) with an unknown direction.
- NAVs are dated at the 10-Q / 10-K filing; most BDCs announce them a few days earlier. NAVs are marked only
  quarterly, so the own-NAV return between quarter ends is interpolated (a measurement, not a trade).
- Trades at the close plus modelled costs; first-published NAVs (2 restatements ignored); 2018 - 2021 discounts
  (annual look only) use fiscal-year-end NAVs only.
- One market, quarterly rebalancing only, taxes ignored.

## Sources

- SEC XBRL frames: https://data.sec.gov/api/xbrl/frames/us-gaap/NetAssetValuePerShare/USD-per-shares/CY2023Q4I.json
- SEC company facts: https://data.sec.gov/api/xbrl/companyfacts/CIK0001287750.json
- SEC submissions (filing history): https://data.sec.gov/submissions/CIK0001287750.json
- SEC full-text search (forms N-54A and N-54C): https://efts.sec.gov/LATEST/search-index?forms=N-54A
- Nasdaq public API (prices): https://api.nasdaq.com/api/quote/ARCC/historical?assetclass=stocks&fromdate=2000-01-01&todate=2026-11-30&limit=9999
- Yahoo chart API (dividends, splits; SPY, BTC-USD, SOL-USD): https://query1.finance.yahoo.com/v8/finance/chart/ARCC?period1=0&period2=1796083200&interval=1d&events=div,split
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_bill_rates&field_tdr_date_value=2026&page&_format=csv
- SEC, "Securities Offering Reform for Closed-End Investment Companies" (Release 33-10771, 2020): the rule that
  brought BDC financial data into XBRL from 2022.
- The CEF lead: research/quant/round8/cef/RESULTS.md.

## Files and rerun

In research/quant/round8/bdc/: PLAN.md (plan and amendments), RESULTS.md, TABLES.md (all tables, picks at every
decision), bdc_list.csv (every BDC found), universe.csv and universe_left_out.csv (the 58 members, 2 left out),
nav_points.csv (every NAV per share and its publication day), frozen.json (hand-made entries, start date),
checks.json, results.json (with monthly series), annual.json, describe.json, context.json; scripts below.

```
P="/home/user/ClaudeBot/.venv/bin/python -I"; R=<scratch>/r8bdc     # raw downloads, not committed
$P fetch_sec.py $R all                     # candidates, filing histories, company facts -> bdc_list.csv
$P navs.py $R coverage                     # nav_points.csv + NAV coverage by date (fixes the start)
$P universe.py                             # universe.csv (+ frozen.json)
$P fetch_prices.py $R nasdaq; $P fetch_prices.py $R yahoo; $P fetch_prices.py $R tbill
$P spans.py $R; $P prepare.py $R; $P datacheck.py $R    # panel + checks.json
$P dryrun.py $R                            # engine checks on made-up data
$P test.py $R                              # the one-time score: results.json
$P annual.py $R; $P describe.py $R; $P context.py $R; $P report.py
```
