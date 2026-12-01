# Net share issuance inside the S&P 500: results (Dec 1, 2026)

## The answer

1. **No. None of the 4 share-count rules passed** on Jan 2022 - Nov 2026, months not used to choose them (the bar was
   P < 0.0125). The best one held **the 20 S&P 500 companies that shrank their share count most over 3 years**,
   swapped each June. $2,000 became **$3,244**. SPY made **$3,086**, an equal-weight mix of the same S&P 500 stocks
   **$2,810** (all price only). Its +1.0% a year over SPY is what luck often gives (P 0.34; 22% of random 20-stock baskets did as well).
2. **The effect is real but small.** In 2013-2021, the fifth of companies that shrank most beat the fifth that grew
   most by about **5.7% a year** before costs, as the papers say. But one year (2020-21) made most of it. Since 2022,
   buying shrinkers and shorting issuers made **+1.7% a year** (P 0.19), down from +4.0% in the fitting years.
3. **The big baskets did nothing useful.** Skipping the top fifth of issuers (about 330 stocks) matched the
   equal-weight index (+0.1% a year). Holding the bottom fifth (about 84 stocks) beat it by 1.2% a year, but trailed
   SPY by 0.7% a year.
4. **Costs and dividends don't change it.** Once-a-year swaps cost only 0.1-0.2% a year. With dividends added, the
   20-stock rule made **$3,462** against SPY's **$3,288**: still not a reliable edge.
5. **Other options, same months ($2,000):** T-bills **$2,425**; SPY with dividends **$3,288**; BTC **$2,580** (it fell
   64% on the way); SOL **$854** (staked about **$1,085**). The memecoin rule loses about 5% a trade.

**What it means for the owner.** Companies that buy back their own shares did a bit better than companies that keep
printing new ones, just as the papers found. But the gap was too small and too uneven to beat one S&P 500 index fund
in the years it was tested. The fund stays the simple choice. Nothing here to paper-trade.

**Next action for you: none.**

---

## How it was done

- **Question.** Inside the S&P 500 as it was on each date, does a monthly or yearly rule built on each company's
  change in shares outstanding beat the equal-weight S&P 500 and SPY after costs, on months not used to choose the
  rule (Jan 2022 - Nov 2026)? Background: Pontiff & Woodgate (2008), Daniel & Titman (2006) and Fama & French (2008)
  found that companies whose share count grows most (new stock sold, stock-paid deals, option grants) earn less than
  companies that shrink it (buybacks).
- **The plan came first.** `PLAN.md` (question, data, definitions, costs, 4 rules, nulls, the bar, the time split)
  was committed at 03:52 UTC Dec 1 (0a39f65) before any share count or price was read. Changes are in its Amendments
  table.
- **Share counts (SEC XBRL, keyless).** One "company facts" file per company from `data.sec.gov` (602 companies that
  were S&P 500 members at some point since 2012). The measure: a 10-Q shows the latest quarter's average share count
  next to the same quarter a year earlier, and a 10-K shows this year next to last year. Accounting rules restate
  both columns after a stock split, so their ratio is a split-safe 12-month change ("ISSUE12"). The 36-month change
  ("ISSUE36") chains three of these yearly changes. Only filings filed before the decision day count (the filed date,
  not the quarter end). Where a company has no such pair (1-2% of member-months for the 12-month change), the
  cover-page share count is used, adjusted with a split list (the splits study's Yahoo split events). Check: across
  the 115 member splits of 2010-2026 with a value, the within-filing ratio right after the split stayed between 0.88
  and 1.24 (no split showed up as issuance); the two methods agree closely (rank correlation 0.84-0.99).
- **Members and prices.** The PEAD study's point-in-time member list (past and present members, one company per SEC
  filer). Prices: Nasdaq's public chart data (split-adjusted daily closes and volumes); Yahoo's chart data for BF.B
  and BRK.B, which Nasdaq doesn't serve. Price returns on all sides, plus a dividend allowance that is part of the
  bar (below). T-bills: the US Treasury's 13-week rate.
- **The pool on each decision day:** S&P 500 members with a close that day and the next, 40+ closes in the last 63
  days, and both ISSUE12 and ISSUE36 known (90-98% of priced members). Fifths are fifths of this pool.
- **The 4 rules (k = 4).** Each chose, on the fitting months only, between the 12- or 36-month change and a monthly or
  yearly (end of June) rebalance:
  - V1: hold the whole equal-weight pool except the top fifth of issuers (about 330 stocks);
  - V2: hold only the bottom fifth (the biggest shrinkers, about 84 stocks);
  - V3: hold the 10 or 20 biggest shrinkers (what a $2,000 account can hold);
  - V4: long the bottom fifth, short the top fifth (the papers' test; a beginner can't short).
- **Trading and costs.** Decide at a month-end close, trade at the next day's close, equal weights. Per side: $0
  commission, a 0.05-0.20% half-spread by the stock's daily dollar volume, plus 0.05% slippage, doubled on a day the
  stock moved more than 4%. The short leg pays 0.5% a year to borrow. A holding that stops trading is cash at its last
  price until the next rebalance. Stress check: all costs doubled.
- **Benchmarks and nulls.** The equal-weight pool (same schedule, same costs), SPY (held, no cost), and 1,000 random
  portfolios of the same size that swap as many names at each rebalance as the rule does (same members, same costs).
- **The time split.** Start: June 28, 2013, the first June-end at which the pool held at least 80% of priced members
  (the 3-year change needs 3 years of XBRL filings). Fitting months: Jul 2013 - Dec 2021 (102, 63% of the history),
  run on prices cut at Dec 31, 2021. Scored months: Jan 2022 - Nov 2026 (59), run once after the 4 choices were
  committed (b08c5b2).
- **The bar (each rule, P < 0.05/4 = 0.0125).** On the scored months: (a) growth (mean monthly log return) above the
  equal-weight pool's and (b) above SPY's, each with a block-bootstrap P below 0.0125 (10,000 resamples of 6-month
  blocks; P = the share of resamples at or below 0); (c) fewer than 1.25% of the random portfolios at least as good
  (the uncentred position); (d) all of this again with a dividend allowance added to everything: each stock's
  trailing yield (cash dividends paid over its last fiscal year, from its 10-K, divided by its market value), and
  SPY's real dividends. V4 needs its net spread above 0 with P < 0.0125 and to beat 98.75% of random long-short
  pairs, with and without dividends.
- **Self-test before any real price** (`selftest.json`): on made-up prices the code found a planted issuance effect
  (P 0.0000, better than every random portfolio) and passed nothing in 8 panels with no effect (average position among
  random portfolios 0.44; 0.5 expected); the random portfolios swapped exactly as many names as the rules.

## Results

All tables are in `TABLES.md`. "Gap" = the mean monthly log-return difference x 12 ("a year").

### First: the relation in the fitting years (June formations held 12 months, before costs, equal weights)

| Formed (July) | Issuers (top fifth) | 2 | 3 | 4 | Shrinkers (bottom fifth) | Shrinkers minus issuers |
|---|---|---|---|---|---|---|
| 2013 | +19.4% | +30.8% | +22.8% | +22.8% | +24.9% | +5.5% |
| 2014 | +5.0% | -1.0% | +4.9% | +7.7% | +11.7% | +6.7% |
| 2015 | +7.0% | +3.2% | +3.2% | -0.8% | -5.5% | -12.6% |
| 2016 | +7.7% | +8.6% | +20.9% | +23.1% | +23.6% | +15.8% |
| 2017 | +7.7% | +12.0% | +11.8% | +12.1% | +10.4% | +2.7% |
| 2018 | +8.7% | +7.5% | +11.8% | +8.7% | +6.9% | -1.8% |
| 2019 | -2.5% | -4.4% | -2.9% | -13.5% | -7.6% | -5.1% |
| 2020 | +33.7% | +40.7% | +46.9% | +54.0% | +67.9% | +34.2% |
| **Mean** | **+10.9%** | +12.2% | +14.9% | +14.3% | **+16.5%** | **+5.7%** |

(12-month change; about 77 stocks per fifth. With the 36-month change: issuers +9.5%, shrinkers +15.0%, gap +5.4%.
From 2011 with the 12-month change alone: gap +5.6%. Formed every month instead: gap +1.1% a year (12-month) and
+3.7% (36-month).) Shrinkers beat issuers in 5 of 8 years; without the 2020 rebound year the mean gap is about +1.6%.

### The 4 frozen rules on the scored months (Jan 2022 - Nov 2026), scored once, after costs

| Rule (frozen choice) | A year | $2,000 became | Gap to equal-weight pool (P) | Gap to SPY (P) | Random portfolios as good | Passes? |
|---|---|---|---|---|---|---|
| V1 pool minus top fifth (36-month, yearly) | 7.2% | $2,821 | +0.1% (0.38) | -1.8% (0.86) | 28% | no |
| V2 bottom fifth (12-month, yearly) | 8.4% | $2,977 | +1.2% (0.18) | -0.7% (0.74) | 21% | no |
| V3 20 biggest shrinkers (36-month, yearly) | 10.3% | $3,244 | +2.9% (0.025) | +1.0% (0.34) | 22% | no |
| V4 long shrinkers, short issuers (36-month, yearly) | spread +1.7% | | (P 0.19) | | 22% | no |
| Equal-weight pool (yearly) | 7.2% | $2,810 | | | | |
| SPY | 9.2% | $3,086 | | | | |

**With the dividend allowance** (the same months): V1 9.0% a year ($3,061), V2 10.0% ($3,195), V3 11.8% ($3,462),
the equal-weight pool 9.0% ($3,055), SPY 10.6% ($3,288). Gaps: V1 +0.0% / -1.5% (pool / SPY), V2 +0.9% / -0.6%, V3
+2.5% (P 0.037) / +1.0% (P 0.34); V4 spread +1.3% (P 0.23). Random portfolios as good: 25-31%. No change in any
verdict. The null-centred P values (in `TABLES.md`) are all above 0.26.

**In the fitting years, for comparison** (after costs): V1 +0.8% a year over the pool, V2 +1.4%, V3 +2.8%, V4 spread
+4.0%. Every rule kept the same sign in the scored months but shrank, except V3, which held its +2.9% over the pool
(P 0.025: not enough with 4 tests, and it beat only 78% of random 20-stock baskets: a 20-stock basket of S&P 500
stocks is very spread out).

### By calendar year (scored, price only)

| Year | V3 20 shrinkers | Equal-weight pool | SPY | V4 spread |
|---|---|---|---|---|
| 2022 | -11.1% | -12.5% | -19.5% | -3.7% |
| 2023 | +15.9% | +13.3% | +24.3% | +2.0% |
| 2024 | +18.2% | +11.5% | +23.3% | +5.3% |
| 2025 | +21.4% | +8.6% | +16.4% | +6.8% |
| 2026 (to Nov) | +9.7% | +17.1% | +7.5% | -3.0% |

### Costs, turnover and risk (scored, price only)

| Rule | Gap to pool before costs | After costs | Costs x2 | Costs a year | One-way turnover a year | Names swapped each June | Sharpe (SPY 0.39) | Worst fall (SPY -25%) |
|---|---|---|---|---|---|---|---|---|
| V1 | +0.1% | +0.1% | +0.1% | 0.07% | 16% | 32 of ~330 excluded | 0.27 | -23% |
| V2 | +1.3% | +1.2% | +1.1% | 0.18% | 49% | 39 of ~84 | 0.34 | -22% |
| V3 | +3.0% | +2.9% | +2.8% | 0.16% | 42% | 7.5 of 20 | 0.43 | -24% |
| V4 | +1.7% (spread) | +1.7% | +1.7% | 0.25% (both legs) | | | | |

Costs are not what stopped these rules: yearly rebalancing keeps them near 0.1-0.25% a year. Monthly versions
traded 2-3 times as much and mostly did worse in the fitting years (all 20 grid runs are in `TABLES.md` section 3).

### Compared with the owner's other options (Jan 2022 - Nov 2026, $2,000 at the end of Dec 2021)

| Option | $2,000 became | Notes |
|---|---|---|
| T-bills (13-week) | $2,425 | 4.0% a year, no falls |
| SPY, price only / with dividends | $3,086 / $3,288 | worst fall -25% |
| RSP (equal-weight S&P 500 ETF), with dividends | $2,899 | |
| Best rule here (V3, 20 shrinkers), price only / with dividends | $3,244 / $3,462 | worst fall -24%; about 15-40 orders a year |
| BTC | $2,580 | fell 64% at month-ends on the way |
| SOL / SOL staked (~5% a year) | $854 / $1,085 | fell 94% |
| The memecoin rule | about -5% a trade | |

## What it would take in practice ($700 - $2,000)

- **V3 (the only one a small account can hold):** 20 stocks, about $100 each on $2,000 ($35 each on $700). Each early
  July: rank the S&P 500 by the 3-year change in shares (from SEC filings, free; a few hours of work or a screener),
  sell about 7-8 names and buy their replacements (15-40 orders a year, more if you top up every position). Half of
  the last picks (July 2026: e.g. HCA $393, JBL $375, VLO $269, MPC $265, EXPE $265) cost more than one $100 slot a
  share, so you need a broker with fractional shares.
- **V2 (about 84 stocks) and V1 (about 330 stocks)** mean $6-25 per stock on $2,000: only possible with fractional
  shares and a lot of clicking, and they did not beat SPY anyway.
- **V4** needs a margin account and shorting: not for a beginner, and its edge was +1.7% a year before tax.
- **Taxes (plain words, no country assumed):** every June swap sells some winners, and in many countries each sale
  is a taxable event; holding about one year can also fall on the wrong side of a "short-term vs long-term" line
  where one exists. An index fund held for years usually lets tax wait. That alone could eat a 1% a year edge.

## Honesty: what was tried and seen, when (UTC, Dec 1)

- **Variants:** 4 rules (k = 4), each tuned over 4 grid points (8 for V3): 20 fitting runs, all reported. The choices
  were mechanical (best gap to the equal-weight pool, or best spread, in the fitting months) and committed before
  the scored months were run, once.
- **Timeline:** 03:52 plan committed (0a39f65) before any data; 03:54-04:27 Treasury, Binance, SEC facts (602 files)
  and Nasdaq (608 requests, 2+ s apart) downloads; 04:00 one company's facts looked at for format (Abbott); 04:04 code
  and synthetic self-test committed (cfbcbcd) before any price was opened; 04:05 the most extreme share changes looked
  at, Amendment 1 (a units slip in American Tower's 2017 10-K is not a change) and 2 (implementation details)
  committed (a55c347); 04:28 Yahoo, 5 requests (SPY, RSP, BF.B, BRK.B, ANSS); 04:29-04:32 price panel and data
  checks, no new fix needed (8bdc059, 04:32); 04:32 fitting run and frozen choices committed (b08c5b2, 04:32);
  04:33-04:35 scored run, once, committed (4e8c239, 04:35).
- **After scoring:** while reading the last picks I found one data error. Amcor's 1-for-5 reverse split (between
  Nov 2025 and Feb 2026) is not in the split list (forward splits only), so its cover-page count looked like a 68%
  buyback; it really grew its share count about 60% (the Berry Global merger). It sat in the shrinker portfolios for
  Jul - Nov 2026. A scan of every June-end found no other such value. `sensitivity.py` reran the frozen rules with Amcor corrected: results moved
  by at most 0.4 points a year (V3 $3,244 -> $3,250; V4 spread +1.7% -> +2.1%), no verdict changed. Logged in the
  plan's Amendments; the scored results stay as run. Alphabet also shows wrong cover-count values in Jul-Sep 2022,
  2023 and 2025, never at a June-end, so the yearly rules never used them (the monthly grid runs, fitting years only,
  were not affected either: those errors are all after 2021).
- **Departures from the brief:** (1) SEC company facts instead of the frames API (frames carry no filed date, so they
  can't say what was known on a date); (2) no "price and market cap" variant: no keyless market-cap history here;
  the cover-count method served as the cross-check instead; (3) 4 frozen tests, not 5: the 12- vs 36-month window and
  monthly vs yearly were chosen inside each rule on the fitting months; (4) Nasdaq's dividend endpoint returned empty
  rows to this script, so returns are price only plus a dividend allowance from XBRL (part of the bar); (5) Yahoo was
  needed for only 3 symbols: delisted former members have no SEC mapping in the shared member files, so neither
  prices nor share counts exist for them here (see Limits); (6) the fitting months start in Jul 2013, not 2009-2010,
  because the 3-year change needs 3 years of XBRL filings.
- Nothing about the memecoin bot, its data or memecoins was opened or used.

## Limits

- **Survivorship.** Companies taken over or bankrupt before today are missing (no SEC mapping, no prices): covered
  member-days were 72% in 2013, 79% in 2016, 91% in 2021, 93% in 2022 and 99% in 2026. Heavy issuers that later
  failed are among the missing, which flatters the issuers and works against the rules; the random portfolios share
  the bias, so that comparison is the fairer one. Ansys (taken over in 2025) has no prices here at all.
- **Short scored window.** 59 months. A real edge of 2% a year over the equal-weight index would often fail to
  reach P < 0.0125 in 5 years; the papers' effect may well still exist at that size. What the data rule out is a
  large, reliable edge over SPY for a small long-only account.
- **Ten years led by a few giant stocks.** Since 2022 SPY beat the equal-weight S&P 500 by about 2-3 points a year;
  any equal-weight basket started behind. That is why the bar also asks for the equal-weight index and random
  baskets, and none of the rules cleared those either.
- **Measurement.** Average share counts lag the true count by about half a quarter; a firm's filing can be up to 200
  days old at a decision. One known error (Amcor 2026) and possibly others of the same kind (reverse splits are not
  in the split list; they are rare in the S&P 500 and the within-filing method usually handles them).
- **Dividends are estimated** for the allowance (last fiscal year's dividends over market value), not paid on the
  real dates; costs are assumed, not measured; Nasdaq's closes were checked for unadjusted spin-offs only through
  single-day moves beyond 40% (as in the earlier studies).
- Only S&P 500 stocks. The papers find the effect stronger in small stocks, which cost more to trade.

## Sources

- SEC XBRL company facts: `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` (tags
  `WeightedAverageNumberOfSharesOutstandingBasic`, `WeightedAverageNumberOfShareOutstandingBasicAndDiluted`,
  `dei:EntityCommonStockSharesOutstanding`, `CommonStockSharesOutstanding`, `PaymentsOfDividendsCommonStock`,
  `PaymentsOfDividends`).
- Nasdaq public chart data: `https://api.nasdaq.com/api/quote/<TICKER>/chart?assetclass=stocks&fromdate=2008-01-01&todate=2026-11-30`
  (SPY and RSP with `assetclass=etf`).
- Yahoo Finance chart API (SPY and RSP dividends; BF.B and BRK.B prices):
  `https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>?interval=1d&events=div,split`.
- US Treasury daily bill rates: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<YEAR>&page&_format=csv`
- Binance public data (BTC, SOL): `https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1M`
- S&P 500 membership and ticker-to-SEC mapping: the PEAD study's committed files (`../pead/`), built from
  https://github.com/fja05680/sp500 and https://en.wikipedia.org/wiki/List_of_S%26P_500_companies; split list:
  the splits study's `../splits/split_candidates.csv` (Yahoo split events).
- Pontiff, J. and Woodgate, A. (2008), "Share Issuance and Cross-sectional Returns", Journal of Finance 63(2).
- Daniel, K. and Titman, S. (2006), "Market Reactions to Tangible and Intangible Information", Journal of Finance
  61(4).
- Fama, E. F. and French, K. R. (2008), "Dissecting Anomalies", Journal of Finance 63(4).
- Costs: Frazzini, A., Israel, R. and Moskowitz, T. J. (2018), "Trading Costs", SSRN working paper 3229719; D'Avolio,
  G. (2002), "The market for borrowing stock", Journal of Financial Economics 66; zero online commissions at large US
  brokers since Oct 2019 (e.g. Charles Schwab's announcement of Oct 1, 2019).

## Files and rerun commands

All in `research/quant/round8/netissue/`.

| File | What |
|---|---|
| `PLAN.md` | the plan, committed before any data, and its Amendments table |
| `common.py`, `fetch.py` | paths, the gentle curl downloader (User-Agent "research-script"), the downloads |
| `issuance.py` | share-count changes known at each month-end (Methods B and A), dividend inputs |
| `prepare.py` -> `checks_prices.json` | the price panel and price checks |
| `checks.py` -> `checks.json` | issuance checks (coverage, splits, method agreement, extremes, dividend yields) |
| `core.py` | pools, fifths, the portfolio engine, random portfolios, statistics |
| `selftest.py` -> `selftest.json` | the synthetic self-test |
| `fit.py` -> `train_results.json`, `frozen.json` | the fitting months: relation by fifth, 20 grid runs, frozen choices |
| `score.py` -> `results.json` | the scored months, run once, and the context lines |
| `sensitivity.py` -> `sensitivity.json` | after scoring, context only: the Amcor correction |
| `report.py` -> `TABLES.md` | all tables |

```
cd research/quant/round8/netissue
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
$P fetch.py treasury binance sec nasdaq   # ~35 min: 602 SEC files, 608 Nasdaq requests 2 s apart
$P fetch.py yahoo                         # 5 requests
$P selftest.py; $P issuance.py; $P prepare.py; $P checks.py; $P fit.py; $P score.py; $P sensitivity.py; $P report.py
```

Raw downloads go to the scratch folder named in `common.py` (deleted at the end, not committed). A rerun on a later
day downloads newer filings and prices; Nasdaq's split adjustment can change past closes after a new split (results
would move slightly).
