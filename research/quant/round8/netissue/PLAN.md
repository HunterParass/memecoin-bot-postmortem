# Net share issuance inside the S&P 500: the plan, fixed before any share count or price was read (Dec 1, 2026)

**Question.** Inside the S&P 500 as it was on each date, does a monthly or yearly rule built on each company's change
in shares outstanding (new stock sold, stock-paid deals and option grants push it up; buybacks push it down) beat the
equal-weight S&P 500 and SPY after costs, on months not used to choose the rule (Jan 2022 - Nov 2026)?

Background: firms whose share count grows most have earned less than firms that shrink their share count, in US
stocks since the 1970s (Pontiff & Woodgate 2008, Journal of Finance, "Share Issuance and Cross-sectional Returns";
Daniel & Titman 2006, Journal of Finance, "Market Reactions to Tangible and Intangible Information", composite
issuance; Fama & French 2008, Journal of Finance, "Dissecting Anomalies", net share issues). It is one of the
anomalies that survive most replications. The round 8 anomalies study (52-week high, momentum, low volatility,
reversal) found that none beat SPY inside the S&P 500 after costs; the buyback-announcement study found no drift
left after new buyback plans; the crypto "holder yield" study found that "least dilution" came closest of its rules.

**What was seen before this plan was written (Dec 1, ~03:30-03:51 UTC):** the brief; `ideas.md` sections 1 and 3
only; the method sections of `round8/anomalies` (PLAN, RESULTS, `common.py`, `fetch.py`, `prepare.py`, `core.py`),
`round8/splits` (PLAN, RESULTS) and the first part of `round8/tokenyield/RESULTS.md`; the PEAD study's PLAN (how its
member list was built) and the formats (headers, row counts) of its committed `members.csv.gz`,
`universe_tickers.csv`, `ticker_cik.csv`, `ticker_overrides.csv`, `companies.csv` and `context.json` (keys only);
the header and first two rows of the splits study's `split_candidates.csv` (Yahoo split events: AFL 2-for-1 on
2018-03-19, BALL 2-for-1 on 2004-08-24) and the header of its `xbrl_facts.csv.gz`. Two probes of Nasdaq's dividend
endpoint for KO (`api.nasdaq.com/api/quote/KO/dividends`): both answered HTTP 200 with empty rows, so Nasdaq gives
no dividends to this script (not retried with other headers). No share count, price or return of any kind was read.

## 1. Rules for this work

Public, keyless sources only, gently (Nasdaq at least 2 s between requests; data.sec.gov about 2 a second; Yahoo one
request per symbol, at least 2 s apart, and a 5-minute wait after any 429), with `curl` and the User-Agent
"research-script" (no name, email or contact; never changed to get round a limit or a bot check). No accounts,
logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8netissue/<source>/`, one new folder per source), are never committed, and are deleted at the end.
Nothing here touches the memecoin bot, its data or memecoins. Heavy computing runs with `nice -n 10`, one core.

## 2. Data

| What | Source | Span |
|---|---|---|
| Index membership, point in time; ticker -> company (SEC CIK) | The PEAD study's committed `members.csv.gz` (fja05680's daily list, extended with Wikipedia), `universe_tickers.csv`, `ticker_cik.csv` + its hand review `ticker_overrides.csv`, reused as they are, with the anomalies study's rules (one CIK = one company, priced from its ticker with the most member days that has prices; current members count from Wikipedia's "Date added") | 2004 - Nov 2026 |
| Share counts, dividends paid | SEC XBRL company facts, one file per CIK (`data.sec.gov/api/xbrl/companyfacts/CIK##########.json`). Kept, the rest of each file deleted at once: `us-gaap:WeightedAverageNumberOfSharesOutstandingBasic`, `us-gaap:WeightedAverageNumberOfShareOutstandingBasicAndDiluted`, `dei:EntityCommonStockSharesOutstanding`, `us-gaap:CommonStockSharesOutstanding`, `us-gaap:PaymentsOfDividendsCommonStock`, `us-gaap:PaymentsOfDividends`; each fact with its period, value, form, accession number and **filed date** | 2009 - Nov 2026 |
| Prices (every return) | Nasdaq's public chart endpoint (`api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2008-01-01&todate=2026-11-30`; SPY and RSP with `assetclass=etf`): split-adjusted daily closes and volumes, no dividends, one request per ticker | 2008 - Nov 30, 2026 |
| Prices of former members Nasdaq lacks | Yahoo's chart API (`query1.finance.yahoo.com/v8/finance/chart/<T>`, daily, `events=div,split`), one request per symbol, only for usable tickers that were members on or after 2012-01-01 and that Nasdaq does not serve; its split-adjusted `close` (not `adjclose`, so every stock is price-only alike), its dividends for the dividend allowance | 2008 - Nov 2026 |
| SPY and RSP (equal-weight S&P 500 ETF) total return | Yahoo's chart API, one request each (dividends) | |
| Split list (dividend allowance and the share-count check) | The splits study's committed `split_candidates.csv` (Yahoo's forward splits of 5-for-4 or more for its 629 symbols, 2004 - 2026), plus the split events of the Yahoo files above | |
| T-bills | US Treasury daily bill rates, one CSV a year (`home.treasury.gov`, 13-week bank discount rate) | 2009 - 2026 |
| BTC, SOL (context) | Binance's public data API (`data-api.binance.vision/api/v3/klines`, BTCUSDT and SOLUSDT, monthly), 2 requests | 2021 - Nov 2026 |

**Departures from the brief, decided now:**
- **Company facts instead of the frames API.** A frame (e.g. `CY2015Q1I`) lists one value per company but no
  filed date, so it cannot say what was known on a decision date. Company facts carry the filed date of every fact.
- **No "price and market cap" variant.** No keyless source here has a market-cap history (Nasdaq's chart has none;
  the tokenyield study found the same for crypto). The brief's variant (5) is replaced by a data check: the agreement
  between the two share-count methods of section 3 (no verdict).
- **Price returns, both sides alike** (as in the anomalies study): Nasdaq's closes carry no dividends and its
  dividend endpoint answers empty rows here. Because issuers include high-yield REITs and utilities, price-only data
  could flatter the rule; so a **dividend allowance** (section 4) is part of the bar: a variant passes only if it
  also passes with dividends added to both sides.

**Survivorship gap (unavoidable here, reported):** Nasdaq has no history for most companies that were taken over or
went bankrupt; Yahoo rarely has them either. Reported: the share of member-days covered, by year. Likely direction:
heavy issuers that later failed or were taken over cheaply are missing, which flatters the top issuers and works
against the rule; take-over targets (which jump) are missing on both ends. The random null draws from the same
covered stocks, so the comparison with it is fairer than the one with SPY.

## 3. Net share issuance (only facts filed before the decision date)

Let d be a decision date (the last trading day of a month). A fact is known at d if its **filed date is before d**
(strictly; the filed date, not the period end). Filings used: forms 10-Q, 10-K, 10-QT, 10-KT (amendments left out).

**Method B (primary): the change within one filing.** A 10-Q reports the latest quarter's weighted-average basic
share count and the same quarter a year earlier, side by side; a 10-K does the same for the fiscal year. Accounting
rules require both columns on the same basis after a stock split (retroactive restatement), so their ratio needs
no split list. For one filing: the current value = the fact (in that filing) with the latest period end among those
lasting 80-100 days, and the comparative = the same tag's fact in the same filing lasting 80-100 days whose end is
350-380 days earlier; if there is no such quarterly pair, the same with periods lasting 350-380 days (the 10-K's
years). Tag: `WeightedAverageNumberOfSharesOutstandingBasic`, else
`WeightedAverageNumberOfShareOutstandingBasicAndDiluted`.
The filing's yearly change g = log(current / comparative); the current period must end 0-120 days before the filed
date.
- **ISSUE12 at d** = g of the latest filing (by filed date, then accession number) with filed date before d and a
  valid g, if that filing was filed within 200 days before d; else none.
- **ISSUE36 at d** = g(F0) + g(F1) + g(F2): F0 as for ISSUE12; F1 = the latest filing known at d with a valid g whose
  current period ends 320-410 days before F0's; F2 the same relative to F1. Each g is split-safe, so the sum is the
  3-year log change. None if any part is missing.

**Method A (fallback and check): the cover-page count.** S(f) = `dei:EntityCommonStockSharesOutstanding` of filing f
(the count on its cover date; if several values share the latest date without class labels, their sum); else
`CommonStockSharesOutstanding` at the filing's latest balance-sheet date. ISSUE12_A at d = log(S(F0) / S(F1') x
1/split factor), F0 = the latest filing known at d (filed within 200 days), F1' = the filing known at d whose cover
date is 320-410 days before F0's (the latest such); split factor = the product of the ratios of listed splits with
ex-dates after F1's cover date up to F0's cover date. ISSUE36_A likewise with 3 years (1,050-1,140 days).
- **Rule:** Method B where it exists; Method A only where B has no value at d (counted by year).
- **Split safety rule (fixed now):** if a Method B change has |g| > log(1.25) and a listed split with ratio r has its
  ex-date between the comparative period's end and the filing date, and exp(g) is within 10% of r (or 1/r), that g is
  treated as unrestated and replaced by g - log(r) (counted and listed in `checks.json`).
- Extreme values stay (real ones exist: all-stock mergers); only the rank matters.

**Data checks before any return (to `checks.json`):** issuance coverage among members by month (B, A, none); the
quantiles of ISSUE12 and ISSUE36 by year; the 20 largest and 20 smallest ISSUE12 values in the fit years by company
and date, looked at against public knowledge of stock deals and buybacks (only share counts, no price); every member
split of 2010-2026 in the split list with the Method A and B changes around it; the rank agreement of Methods A and B
(Spearman correlation and the share of stocks in the same fifth) at each June-end; price coverage by year; every
member-day move beyond +-40% (by price only), with the anomalies study's fixes reused (an unadjusted spin-off or
distribution gets a return of 0 that day: ABT 2013-01-02, HON 2026-06-29 and the earlier ones; one bad print, GIS
2010-06-08, replaced by the close before; a one-day move beyond 10x up or down ends the earlier part of a series).
Any new fix found there is made by the same rules and logged as an amendment before any portfolio return.

## 4. Portfolios, costs and the dividend allowance

- **Eligible at decision date d (the pool):** a member of the S&P 500 on d; a real close on d and on the trade day;
  at least 40 real closes in the 63 trading days before d; ISSUE12 and ISSUE36 both known at d. The same pool for
  every variant, grid point, benchmark and null, so they compare like with like.
- **Fifths:** the pool ranked by the issuance measure; the top fifth = the ceil(n/5) highest (biggest issuers), the
  bottom fifth = the ceil(n/5) lowest (biggest shrinkers); exact ties in a seeded random order (seed 20261201).
- **Schedules:** monthly = every month-end; yearly = the last trading day of June each year.
- **Trading:** at the close of the next trading day (the trade day), equal weights; kept stocks are topped up or cut
  back to equal weight at each trade day; between trade days the holdings drift. A stock that leaves the index is
  held until the next trade day. **A holding whose prices stop (delisted)** becomes cash at its last close, earning
  nothing, until the next trade day.
- **Start and the time split:** D0 = the first June-end decision date at which the pool covers at least 80% of the
  priced members (decided from filed dates and price availability only). Every run (all variants, grid points,
  benchmarks, nulls) starts trading the day after D0 and runs continuously to Nov 30, 2026. **Fit months:** from
  the first trade to Dec 31, 2021 (expected ~102-114 months, about 2/3 of the history; the grid is run on a panel
  cut at Dec 31, 2021 so later data cannot be touched). **Scored months: Jan 2022 - Nov 2026 (59 months), run once**
  for the frozen choices.
- **Costs (fixed now), per side on each traded amount:** commission $0 (the large US online brokers have charged no
  commission on US stock trades since Oct 2019, e.g. Charles Schwab's announcement of Oct 1, 2019); half-spread by the
  stock's median daily dollar volume over the 63 trading days before the trade day: at least $500M: 0.05%;
  $100-500M: 0.10%; below $100M: 0.20%; plus 0.05% slippage on every trade; the whole per-side cost doubles on a day
  the stock moved more than 4% close to close (the trade day). These are the round 8 studies' rule, deliberately
  above the 1-5 basis-point quoted half-spreads of most S&P 500 stocks and in line with institutional estimates of
  10-20 basis points (Frazzini, Israel & Moskowitz 2018, "Trading Costs", SSRN 3229719). Holding SPY is free.
  **Short side (V4 only):** a borrowing fee of 0.5% a year on the short leg (S&P 500 stocks are nearly all "general
  collateral", whose fees are well under 1% a year: D'Avolio 2002, Journal of Financial Economics, "The market for
  borrowing stock"); short proceeds earn nothing. **Stress check (no verdict):** every cost doubled. Taxes are not
  modelled (discussed in plain words).
- **Dividend allowance (part of the bar, section 7):** each stock's trailing dividend yield y at d = cash dividends
  to common shareholders over the latest fiscal year (`PaymentsOfDividendsCommonStock`, else `PaymentsOfDividends`,
  a 350-380 day fact from the latest 10-K filed before d) / (Method A's cover count of that 10-K x the stock's
  unadjusted close on its cover date, i.e. the split-adjusted close x the ratios of listed splits after that date);
  0 if no dividend fact (counted); capped at 15% a year. For Yahoo-priced stocks, y = Yahoo's dividends over the 12
  months before d / the close at d. Each holding earns y/252 a trading day on top of its price return. SPY's
  allowance = its actual dividends (Yahoo).

## 5. The variants (k = 4 frozen tests) and the grid

| # | Variant | Holds |
|---|---|---|
| V1 | Long only: the equal-weight pool **minus the top fifth of issuers** | ~4/5 of the pool (~350-400 stocks) |
| V2 | Long only: **the bottom fifth** (biggest shrinkers) | ~90-100 stocks |
| V3 | Long only: **the N biggest shrinkers** (what a $2,000 account can hold) | N stocks |
| V4 | Long-short: **bottom fifth minus top fifth** (the papers' test; no verdict for a small account, which can't short) | ~95 long, ~95 short |

**Grid (fit months only):** window in {ISSUE12, ISSUE36} x schedule in {monthly, yearly}; for V3 also N in {10, 20}.
4 grid points each for V1, V2, V4 and 8 for V3: 20 fit runs, every one reported. **The choice:** for V1-V3 the grid
point with the highest mean monthly log return minus the equal-weight pool's (same schedule, same costs), net of
costs; for V4 the highest mean net monthly spread. The 4 choices are written to `frozen.json` and committed before
any scored month is computed.

## 6. Nulls and benchmarks

1. **The equal-weight pool** (the brief's "equal-weight S&P 500"): every stock in the pool, equal weights, the same
   schedule and cost rule as the variant it is compared with. Context: RSP's total return (an equal-weight S&P 500
   ETF, fee included) and the equal weight of all priced members.
2. **SPY**, held throughout (price return; total return for the dividend allowance version), no cost.
3. **Random fifths (1,000 paths, seed 20261201), turnover-matched** as in the anomalies study: each path starts with a
   random set of the same size from the pool; at every later trade day it first drops holdings no longer in the
   pool, then replaces in all as many names as the variant did (the rest chosen at random among its holdings) with
   random pool stocks it does not hold. V1's null removes a random set the size of the top fifth from the pool
   (turnover-matched on the removed set); V2 and V3 hold a random set of their size; V4 holds a random long set and a
   disjoint random short set of fifth size. Same costs, same days.

## 7. The bar (k = 4, each at P < 0.05 / 4 = 0.0125), on the scored months only

With r = the variant's net monthly return, e = the equal-weight pool's (same schedule), s = SPY's:
- **(a) vs the equal-weight pool:** the mean of log(1 + r) - log(1 + e) is above 0, and fewer than 1.25% of 10,000
  moving-block bootstrap resamples of the months (blocks of 6 months, seed 20261201) have a mean at or below 0.
- **(b) vs SPY:** the same with s in place of e.
- **(c) the random null, uncentred:** fewer than 1.25% of the 1,000 random paths have a mean monthly log return at or
  above the variant's (the share of random paths at least as good: its uncentred position).
- **(d) dividends:** (a)-(c) also hold with the dividend allowance added to the variant, the pool, the random paths
  and SPY (SPY's real dividends).
- **V1-V3 pass** only if (a), (b), (c) and (d) all hold. **V4 passes** if its mean net monthly spread (long minus
  short, after both legs' costs and the borrowing fee) is above 0 with fewer than 1.25% of the block-bootstrap
  resamples at or below 0, (c) holds for the random long-short paths, and both hold with the allowance (d). V4 is
  not compared with SPY: it is the papers' test of whether the effect is still there, not something a $2,000
  account can do.
- Also reported, no verdict: the null-centred bootstrap P next to the percentile P; a variant that meets (a) and (c)
  but not (b) is described as "beat the equal-weight index but not SPY" (not a pass).

## 8. What gets reported

1. **First, the fit-period relation:** for each June-end formation in the fit years (held 12 months, so the last
   one formed June 2020), the equal-weight return of each issuance fifth over the next year, before costs, for
   ISSUE12 and ISSUE36; the same for monthly formations (next-month return by fifth, a year); the spread and the
   number of stocks. ISSUE12 from the first June-end with 80% coverage of ISSUE12 alone, as context.
2. The 20 fit runs (growth a year, gap to the equal-weight pool and to SPY, Sharpe, turnover, costs) and the frozen
   choices.
3. **The 4 frozen rules on the scored months, run once:** growth a year, $2,000 became, the gap to the pool and to SPY
   a year (P), the random null's median and the variant's uncentred position, Sharpe (with T-bills), worst
   drawdown, the share of months ahead; with and without the dividend allowance; before costs and with costs x2.
4. **Turnover:** names replaced per rebalance, one-way turnover a year, costs a year.
5. **A $2,000 account:** what each rule would mean in orders and dollars per stock; how many of the latest picks cost
   more than one slot a share (fractional shares needed); the 10-20 stock version (V3) is the one a small account
   can hold.
6. **Context (no verdict):** T-bills, SPY (price and total return), RSP, BTC, staking SOL (~5% a year on SOL's
   price), the memecoin rule (about -5% a trade, a figure given in the brief) over the scored months.
7. A synthetic self-test before any real return (`selftest.py`): the code must find a planted issuance effect and
   must not find one in a panel with none; the random null must match the variant's names replaced.
8. If a variant passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~04:00 | **Note (no change): company facts do list both columns under each filing.** A look at one file (Abbott) showed each 10-Q's current and year-earlier quarters under the same accession number, so Method B works as written. | Yes: share counts of one company only; no price or return. |
| Dec 1 ~04:06 | **1. A units slip is not a change.** The 25 most extreme filing-level changes of 2012-2021 (all companies, members or not) were looked at. Most are real (AIG's 2011 recapitalisation, DuPont's 2021 exchange offer, Quanta's and DaVita's buybacks) or come from recent listings (weighted averages before an IPO), but American Tower's 10-K of Feb 2017 shows a 1,014x rise: its comparative year was filed in thousands. Rule: a Method B or Method A change beyond 100x up or down is treated as a units slip and gives no value (Method A is then used for B, none for A). | Yes: only share counts; no price or return had been read. |
| Dec 1 ~04:06 | **2. Two implementation details written down.** (a) Method A: identical cover-count values at the same cover date in one filing count once before distinct values are summed (one fact can be listed twice). (b) Yahoo prices are used for a former member only if Yahoo's series covers at least half of the company's member days since 2012 (otherwise the symbol may now belong to another company; counted in `checks_prices.json`). | Yes: decided before any price file was opened. |
| Dec 1 ~04:31 | **Note (no change): the data checks needed no new fix.** (a) Yahoo was needed for only 3 symbols (BF.B and BRK.B, used; ANSS, for which Yahoo returned no usable series, so Ansys is left out): the PEAD member file maps only former members whose ticker still has an SEC holder, and all of those still trade on Nasdaq. Delisted former members (take-overs, bankruptcies) have no CIK in that file, so neither prices nor share counts exist for them here; price coverage of member-days is 72% in 2013, 91% in 2021, 99% in 2026. (b) The 20 moves beyond +-40% since mid-2009 are all real or already fixed (AIG 2009, Tenet 2010, Netflix 2013, PG&E 2019, the March 9, 2020 oil crash, EPAM 2022, Globe Life 2024, Moderna 2026 ...; Expedia Dec 2011 is before the start). (c) Method B is split-safe: across the 115 member splits of 2010-2026 with a value, its ratio right after the split is 0.88-1.24 (the far ones are real deals: Ball-Rexam, Broadcom-VMware), so the split safety rule changed nothing. (d) Methods A and B agree (Spearman 0.84-0.98 at June-ends). (e) The largest issuers in the fit years are stock-paid mergers (Charter-TWC, IFF-N&B, Coty-P&G Beauty, Raytheon-UTC, Truist ...) and the largest shrinkers known buyback programmes (DuPont, Quanta, DaVita, H&R Block, eBay, Qualcomm ...). D0 = 2013-06-28: fit months Jul 2013 - Dec 2021 (102), scored Jan 2022 - Nov 2026 (59). | Yes: only share counts, single-day moves and coverage were looked at; no portfolio return had been computed. |
| Dec 1 ~04:40 | **Note after scoring (no change to the scored results): one data error found.** Looking at the scored rules' last picks, Amcor (AMCR) showed a -1.14 log change at the June 2026 formation. Its cover count fell from 2.31 to 0.46 billion between Nov 2025 and Feb 2026, a 1-for-5 reverse split; the split list holds forward splits only and its filings gave no Method B value, so Method A read the reverse split as a buyback. Amcor really grew its share count (the Berry Global merger, about +60%). It was wrongly in the shrinker portfolios (and outside V1's excluded fifth) for Jul - Nov 2026. A scan of every June-end since 2013 found no other such value (the other values beyond +-0.9 / +-1.2 are real deals: AIG, Charter, TechnipFMC, Caesars, PG&E); Alphabet shows wrong Method A values in Jul-Sep 2022 and 2023 and a wrong chain in Jul-Sep 2025, but never at a June-end, so the yearly rules never used them. `sensitivity.py` reruns the frozen rules with Amcor corrected: the results move by at most 0.4 points a year and no verdict changes (`sensitivity.json`). | No: found after the scored run; reported as context only. |
