# Buying new stock listings (IPOs) at the first-day close: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does buying US-listed IPOs of operating companies (no SPACs, no funds) at the close of their first
trading day, and holding 1, 6, 12 or 36 months, beat SPY and same-size, same-sector seasoned stocks bought on the
same days, after costs, on IPOs not used to choose the rule? Is there a tradeable pattern around the lock-up expiry
(stay out before, buy after)? How did the Renaissance IPO ETF (ticker IPO, since Oct 2013) do against SPY?

Background: retail buyers rarely get shares at the offer price; they buy after the first-day pop. Ritter (1991),
Loughran & Ritter (1995) and later work find IPOs trail similar companies for years (the "new issues puzzle"), and
Field & Hanka (2001) and Brav & Gompers (2003) find a price drop around the lock-up expiry (~180 days). SPACs were
covered in research/quant/round8/mergerarb/ and are left out here.

Written before any IPO list, price history or filing history was downloaded. Probing which sources answer showed
only formats, field names and counts: Nasdaq's IPO calendar for June 2010 (deal rows: symbol, name, exchange, offer
price, shares, priced date, offer amount); one deal overview (Tesla's: it has "Shares Outstanding", "Lockup Period
(days)", "Lockup Expiration" and the SEC CIK); Nasdaq's 10-year "historical" endpoint starts at Nov 28, 2016 and has
no delisted symbols (LNKD: "Symbol not exists"); Nasdaq's "chart" endpoint goes back further (AAPL from 2009; TSLA's
series starts on its first trading day, 6/29/2010, row count only); both are split-adjusted, without dividends;
Nasdaq's dividend endpoint gives cash amounts as paid (not split-adjusted); the stock screener (7,372 rows: symbol,
name, market cap, sector, industry, country, IPO year); Python's own HTTP client gets 403 from Nasdaq while curl with
the same User-Agent is served. No IPO price was printed and no return was computed. Anything changed later goes in
the Amendments table at the end, with the time and whether it was decided before any of its data was read.

## 1. Rules for this work

Public, keyless sources only, about one request a second per host, User-Agent "research-script" (no name, email or
contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8ipos/<source>/`), are never committed, and are deleted at the end. Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Span |
|---|---|---|
| IPO deals (symbol, company, exchange, offer price, shares, priced date, offer amount) | Nasdaq IPO calendar, `api.nasdaq.com/api/ipo/calendar?date=YYYY-MM`, "priced" rows | Jan 2009 - Nov 2026 |
| Shares outstanding after the IPO, lock-up days and expiry date, SEC CIK | Nasdaq deal overview, `api.nasdaq.com/api/ipo/overview/?dealId=...` | each kept deal |
| SIC code, state/country of incorporation, filer type, current tickers, filing history (forms, dates, 8-K items) | SEC EDGAR `data.sec.gov/submissions/CIK##########.json` | each kept deal with a CIK |
| Daily prices (split-adjusted open and close) | Nasdaq `api.nasdaq.com/api/quote/<SYM>/chart?assetclass=stocks&fromdate=2007-01-01` | 2007 - Nov 2026 |
| Cash dividends (ex-date, amount) | Nasdaq `api.nasdaq.com/api/quote/<SYM>/dividends` | per symbol used |
| Seasoned-stock pool: today's US-listed stocks with sector and market cap | Nasdaq stock screener (`api.nasdaq.com/api/screener/stocks?download=true`) | snapshot, Nov 30, 2026 |
| SPY, the IPO ETF (IPO); QQQ and IWM as context | Nasdaq chart + dividends (assetclass=etf) | |
| T-bills (idle cash) | FRED DTB3 (3-month T-bill), `fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3` | |
| BTC, SOL (comparison only) | Coinbase Exchange public daily candles (keyless) | |
| Cross-checks | Jay Ritter's public IPO statistics (yearly counts, first-day returns, long-run returns; read only after scoring for the long-run tables); Yahoo Finance chart API for SPY, IPO and ~10 sample IPOs only (a small check of Nasdaq's closes and dividends) | |

**Which deals (the IPO selection rule, fixed now).** A priced deal in the calendar is kept if all of these hold:
1. Listed on the NYSE, Nasdaq (any tier) or NYSE American (calendar exchange text); not OTC, not NYSE Arca.
2. Offer price at least $5.00 (Ritter's floor; it removes most penny deals).
3. Not a SPAC or blank check: name without "Acquisition", "Merger", "SPAC", "Blank Check"; not (offer price exactly
   $10.00 and symbol ending in U); EDGAR SIC not 6770.
4. Not a fund or trust vehicle: name without "Fund", "ETF", "Trust" (as an issuer word), "Income Shares"; EDGAR SIC not
   6722, 6726 or 6799 (BDCs, closed-end funds, investment offices). Not a REIT (SIC 6798, or "REIT"/"Realty Trust" in
   the name). Not a bank or savings institution (SIC 6020-6036, or "Bancorp", "Bancshares", "Bank", "Savings" in the
   name). Not a limited partnership (name ending "LP", "L.P.", "Partners LP"), not units, warrants, rights, notes or
   preferred shares. (These follow Ritter's exclusions, so his yearly counts can check completeness.)
5. Deduplicated on the deal ID; a company priced twice (a re-filed deal) keeps the first priced deal.
Foreign companies (ADRs and ordinary shares) are kept: a retail buyer can buy them on the day. Whether the issuer is
foreign (incorporated outside the US per EDGAR, or an F-1/20-F filer) is recorded; US-only results are shown as context.
Direct listings (no offer price) are not in the calendar's priced rows and are not tested.

**Matching a deal to prices (fixed now).** The deal's symbol is looked up on Nasdaq's chart endpoint. If it has no
data, or its series does not start near the IPO, the symbol EDGAR lists today for the deal's CIK is tried. A series
belongs to the IPO only if its first day is between the priced date and 7 calendar days after it. A series that starts
earlier is a different company or an uplisting from OTC (left out, counted); one that starts later is a reused symbol
or missing history (no prices, counted).

**Survivorship (unavoidable, measured).** Nasdaq (and Yahoo) only keep symbols that trade today. IPOs later taken
over, gone bankrupt or delisted have no prices here. For every kept deal without prices, EDGAR's filings give its fate:
bankrupt (an 8-K with item 1.03), acquired (DEFM14A, DEFM14C, PREM14A, SC 14D9 or SC TO-T filed under its CIK, or an
8-K with item 5.01), other delisting (Form 25/25-NSE or 15-12B/15-12G only), still filing in 2026 (10-K, 10-Q, 20-F,
40-F or 6-K) or unknown, in that order. The share with prices and the fates are reported by year. Failures push the
survivors' average up; takeovers (bought at a premium) push it down. After scoring, Ritter's published long-run returns
(CRSP data, which keep delisted stocks) for the overlapping cohorts show the size and direction of the gap. The
seasoned pool is also today's survivors, which pushes the null's returns up.

**Data checks before any return (written to `checks.json`):** deals per year (kept, SPAC, other exclusions) against
Ritter's yearly counts; share with prices by year; first-day series dates; single-day moves above +-50% in the price
series listed and inspected by price only. Data rule fixed now: a single-day close move of more than 10x up or down
ends the earlier part of that series (a bad stitch of two records): prices before it are dropped.

## 3. Definitions

- **Trading days** = SPY's trading days in Nasdaq's series. A stock missing on a day uses its last close.
- **Day 1** = the first day of the IPO's matched series. **Entry** at the close of day 1.
- **First-day pop** = day-1 close / offer price - 1 (what an investor who got shares at the offer price made; retail
  buyers usually do not).
- **Holds** H = 21, 126, 252 and 756 trading days (1, 6, 12 and 36 months) after day 1. **Exit** at the close of day
  1+H. A trade whose exit day is after the last price day is unfinished and left out of that hold.
- **Returns with dividends:** Nasdaq's split-adjusted closes, plus each cash dividend with ex-date after entry and on or
  before exit, reinvested at the previous close (the payment's yield = amount / the previous split-adjusted close).
  Nasdaq's dividend amounts are not split-adjusted, so a later split misstates a yield; a single payment above 15% of the
  previous close is dropped (counted). Most IPOs pay nothing in their first years, so this matters mainly for the
  seasoned null and SPY (SPY never split).
- **Size** (market value) on a day: for an IPO on day 1, Nasdaq's post-IPO shares outstanding x the day-1 close (if
  missing: as for seasoned stocks). For a seasoned stock: today's screener market cap x (that day's close / the last
  close). This ignores share issuance and buybacks since then (stated as a limit).
- **Sector** = the Nasdaq screener's sector today (12 groups).
- **Lock-up expiry date**: Nasdaq's "Lockup Expiration" if it lies 60-400 days after pricing; else pricing date +
  "Lockup Period (days)" if given; else pricing date + 180 days (flagged as assumed). Day 0 = the first trading day on
  or after that date.

## 4. Costs (fixed now)

- **Per side, by size on the trade day:** at least $2 billion: 0.10%; $300 million - $2 billion: 0.20%; below $300
  million: 0.30%.
- **Slippage:** plus 0.05% a side on every stock trade (market-on-close orders), and the whole per-side cost doubles
  on a day the stock moved more than 4% (close to previous close; on day 1, close to day-1 open).
- The seasoned null stocks pay costs by the same rule. SPY is charged nothing. The IPO ETF pays 0.05% a side once
  (its 0.60% yearly fee is already in its price).
- **Stress check (not a variant):** every stock cost doubled. Taxes and currency conversion are not modeled.

## 5. The variants (k = 5)

| # | Rule | Hold |
|---|---|---|
| V1 | All kept IPOs, bought at the day-1 close | 252 days (12 months) |
| V2 | Biggest IPOs: offer amount at or above the 80th percentile of the kept IPOs priced in the previous 365 days (at least 30 of them; else all kept IPOs since Jan 2009, at least 10) | 252 days |
| V3 | "Hot" IPOs: first-day pop at or above X, X chosen on the fitting IPOs (below) | 252 days |
| V4 | After the lock-up: bought at the close of day +2 after the lock-up expiry (day 0) | 126 days (6 months) |
| V5 | The IPO ETF (Renaissance IPO ETF) bought and held, against SPY | its whole life, Nov 2013 - Nov 2026 |

The 1-, 6- and 36-month holds of all IPOs are reported with their P values as context, not as verdicts.

**Choosing X (V3), on the fitting IPOs only:** from {10%, 20%, 30%, 40%, 50%, 75%, 100%}, the X with the highest value
of min(mean excess over SPY, mean excess over the null) at 252 days, among X with at least 30 fitting trades (ties:
the lower X). Written to `frozen.json` and committed before the scored IPOs' returns are computed.

**Context around the lock-up (no verdict):** the mean path of the return above SPY and above the null from day -20
to day +20; and "stay out before": the return from the close of day -10 to the close of day +2, with its P.

## 6. Nulls

1. **SPY**, held over exactly the trade's days with dividends, no cost.
2. **Seasoned stocks of the same sector and size:** for each trade, the 10 stocks in the seasoned pool with the same
   sector and the nearest log market value on the entry day, bought and sold on the same days with dividends and the
   same cost rule; the null return is their average. The pool: today's screener stocks with a sector, minus SPACs
   (industry "Blank Checks", names with "Acquisition"), funds (names with "Fund", "ETF"), warrants, rights, units,
   notes and preferreds; a pool stock is seasoned on a day if its series started at least 3 calendar years earlier (a
   series starting at the first day fetched, Jan 2007, counts as older), it has a close that day and that close is at
   least $1. Fewer than 10 in the sector: all of them; fewer than 3: the 10 nearest in the whole pool (counted).
3. **Random days, same stock (a check for V4 only, not part of the bar):** for each V4 trade, 20 entry days for the same
   stock drawn from its trading days 60-500 days after day 1, leaving out days within 15 days of its lock-up day 0, the
   126-day exit inside its data; same costs; compared as excess over SPY. Reported: the share of 1,000 random sets whose
   mean is at least the real one (the uncentred position).

Random draws use seed 20261130.

## 7. The bar and the time split

- **Fitting IPOs:** priced 2010-01-01 to 2017-12-31. Used only to choose X (V3); every variant's result on them is
  reported.
- **Scored IPOs, scored once:** priced 2018-01-01 to 2025-11-30 (each has about 12 months of later prices) for the 1-,
  6- and 12-month holds and V1-V4; the 36-month hold on IPOs priced 2018-01-01 to 2023-11-30. Unfinished trades are left
  out.
- **Per trade:** excess over SPY = the trade's net return - SPY's return; excess over the null = the trade's net
  return - the null's average net return.
- **The statistic** is the mean over trades. **P** = the share of 10,000 moving-block bootstrap resamples of calendar
  months of entry (months without trades included, drawn with replacement to the same number of months; the mean
  recomputed over all trades in the drawn months; seed 20261130) whose mean is 0 or below. Block length = the hold in
  months (1-month hold: 3; 6-month: 6; 12-month: 12; 36-month: 12, capped by the span), because trades bought in nearby
  months overlap.
- **V5:** the monthly total-return difference (IPO ETF - SPY), months Nov 2013 - Nov 2026, 3-month blocks; P = the
  share of resampled mean differences at or below 0.
- **A variant passes** if its mean excess over SPY and (V1-V4) over the null are both above 0, each with
  P < 0.05 / 5 = 0.01, on the scored IPOs. If none passes, the answer is no.

## 8. What gets reported

1. The IPO list: kept deals by year, exclusions, against Ritter's counts; the share with prices and the fates of the
   rest, by year.
2. The first-day pop (mean, median, share that popped), by year: the gain retail buyers usually miss.
3. All IPOs by hold (1, 6, 12, 36 months): mean and median net return, share beating SPY, mean excess over SPY and the
   null, P; fitting and scored IPOs; by IPO year (2018-19, the 2020-21 boom, 2022 onward); US-only and foreign.
4. The share of IPOs below their offer price after 1 and 3 years (with prices; and with the missing counted by fate).
5. The lock-up window path, and V4.
6. The 5 variants on fitting and scored IPOs; the cost stress.
7. The IPO ETF against SPY (and QQQ, IWM as context): $2,000 from its start, yearly return, worst fall, by year.
8. Dollars on $2,000: per IPO ($2,000 in the average IPO for 12 months against SPY and the null), and a calendar-time
   portfolio (all V1 positions open each day in equal weights, idle money in T-bills) from Jan 2018.
9. Comparisons: holding SPY, BTC and SOL over the scored years; staking SOL (~5% a year); the memecoin rule (about -5%
   a trade).
10. Survivorship: Ritter's published long-run returns for the overlapping cohorts against this sample's.
11. A synthetic self-test before scoring: the code must find a planted edge and must not find one where none exists.
12. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Nov 30 ~21:45 | **1. T-bills from the US Treasury, not FRED.** FRED refused the connection (empty reply). Idle cash now earns Treasury's monthly average rate on outstanding T-bills (`api.fiscaldata.treasury.gov`, avg_interest_rates, "Treasury Bills"). It only affects the $2,000 portfolio's idle days. | Yes. |
| Nov 30 ~21:57 | **2. A second, calendar-time condition in the bar.** The synthetic self-test showed that the plan's per-trade bootstrap P falls below 0.01 in about 8% of samples with no edge at all when 12-month holds bought in nearby months overlap (the common shocks run past the 12-month blocks). Added, for V1-V4: the calendar-time portfolio (each day the equal-weight average of all open positions after costs, of their matched null stocks, and SPY; days with no position count as 0 for all three), compounded by month; its mean monthly excess over SPY and over the null portfolio must also be above 0 with P < 0.01 (3-month moving blocks; the self-test puts this P's false-alarm rate at about 1.5%). A variant now passes only if all four conditions hold, so the bar only got stricter. | Yes: no IPO price had been downloaded. |
| Nov 30 ~22:00 | **3. SPACs that later merged.** The calendar (and the deal overview) shows each deal under the company's name today, so a SPAC that merged appears as the merged company (e.g. a $10.00 shares-only SPAC listed as a biotech), and its SIC is no longer 6770. Added rule: a deal priced at exactly $10.00 is a SPAC if, after its IPO, it filed an 8-K with item 5.06 (change in shell company status, which only a shell files when it completes a merger) or one of EDGAR's former names has SPAC words ("Acquisition Corp/Co/Inc/Ltd/Holdings", "Merger Corp", "Blank Check", "SPAC"), or within 18 months of its IPO it filed one 8-K with items 2.01, 5.01 and 4.01 together (a merger that changed control and the auditor at once: how two SPACs that never tagged item 5.06, FS Development Corp. I and II, completed their mergers; checked against all kept $10.00 deals, it catches only those two). A trial rule using "10 or fewer employees" was dropped: it also caught small real biotech IPOs (e.g. Stemline, 8 employees). Result: 44 SPACs removed by SIC 6770 or these rules, on top of 1,504 by name. | Yes: only names, employee counts and filing forms were looked at. |
| Nov 30 ~22:00 | **4. Splits since the IPO.** Nasdaq's prices are split-adjusted to today's shares, but the offer price is in the shares of the day, so the pop, "below the offer" and the "hot" rule need the split factor since day 1. Rule: if the split-adjusted day-1 close / offer price is outside 0.8 - 3.0 (a pop below -20% or above +200% is rare, a later split is not), the split history is read from Yahoo's chart API (monthly bars, one request every 4 s, stop after repeated refusals): actual price = adjusted price x the splits after that day. If none is found and the ratio stays outside 0.5 - 6.0, the pop is unknown: that IPO is left out of the pop tables, of "below the offer" and of V3 (counted; it is still in V1, V2 and V4, whose returns do not need the offer price). This uses Yahoo for a few hundred requests, more than the brief's "small cross-check". | Yes: decided before any IPO price was read. |
| Nov 30 ~22:00 | **5. Completeness check uses Ritter's deal list.** Besides his yearly counts (IPOALL.xlsx), the Field-Ritter list (IPO-age.xlsx: offer date, name, ticker, ADR flag, 1975-2025) is matched to the calendar by ticker or first name word within 10 days. Neither file holds returns; the long-run returns file is read only after scoring. | Yes. |
| Dec 1 ~00:15 | **6. Yahoo refused most split look-ups; unresolved pops stay unknown, and V3 must also pass with them counted as hot.** Yahoo answered 429 (rate limit, shared with other agents) after about 20 of the 238 flagged IPOs; the slow retry (one request every 8 s, 10-minute waits) is kept running until the dividend download ends, and whatever it has resolved by then is used. A fallback was tried and rejected: inferring splits from SEC XBRL share counts (`fetch_xbrl.py`) agreed with Yahoo's split factor for only 11 of the 22 IPOs both covered (share issuance in the same quarter as a reverse split, and ADS ratio changes, fool it). So a flagged IPO without Yahoo's answer has an unknown pop. Because those are mostly IPOs that later did reverse splits (usually losers), leaving them out would flatter V3: **V3 now passes only if it passes both as planned (pop known) and with every unknown-pop IPO counted as hot.** X is still chosen on fitting IPOs with a known pop. The headline average first-day pop is taken from Ritter's IPOALL.xlsx (all his IPOs, delisted ones included); this study's own pops are shown beside it. | Yes: only split factors (no prices after day 1, no returns) had been looked at. |
| Dec 1 ~00:55 | **7. Price-series cleaning after the data checks.** (a) Nasdaq's series include days with no shares traded whose prices are placeholders (3% of rows; in 497 series they come before the real first trade, and some carry wild values such as $0.0004 or $3,060). Those days are dropped (the last traded close is carried), and an IPO is matched on its first day with shares traded. (b) A lone 10x jump that reverses by 5x or more the next day is a bad print: that day is dropped (40 days). (c) The plan's 10x cut rule is kept for the seasoned pool (79 series) but not for the matched IPOs' own series: of the 20 IPO series it would have cut, most are real one-day collapses or spikes (drug-trial failures such as Edge Therapeutics in Mar 2018 and InflaRx in Jun 2019, pump-and-dump collapses such as JBDI in Sep 2024, the Greenwich LifeSciences squeeze in Dec 2020), and cutting would have removed those IPOs from the sample entirely; two or three look like merger re-baselines (e.g. Aerovate/Jade in Jun 2024) and stay as they are (noted as a limit). Pool stocks skipped from the download: the 374 the screener lists as listed in 2024 or later (they cannot be 3 years seasoned before Dec 2026). | Yes: only single-day price moves and volumes were looked at, as the plan's checks allow; no hold return had been computed. |
| Dec 1 ~00:50 | **8. Direct listings out; size at the offer price when the split factor is unknown.** (a) The calendar does list direct listings as "priced" deals, with the reference price as the offer price (Spotify, Slack, Palantir, Roblox, Coinbase...). The plan leaves direct listings out, so the 15 kept deals that match Ritter's Table 13a (Direct-Listings.pdf: ticker and listing date within 10 days) are excluded. (b) For a flagged IPO whose split factor is unknown, the day-1 close in today's shares says nothing about the day-1 size (one showed a $2,666 trillion "market value" after many reverse splits), so its day-1 size = Nasdaq's post-IPO shares outstanding x the offer price (for costs and for choosing the seasoned null stocks). | Yes: only deal lists and day-1 sizes were looked at; no hold return had been computed. |
| Dec 1 ~02:00 | **9. Dividends: Nasdaq only has them for Nasdaq-listed symbols.** The dividend download showed that Nasdaq returns no history for anything listed elsewhere ("Dividend History for Non-Nasdaq symbols is not available"): no NYSE stock, and not SPY, IPO or IWM (NYSE Arca). Changes: (a) SPY, IPO and IWM take their dividends from Yahoo's chart reply (3 requests; checked: Nasdaq closes plus these dividends match Yahoo's adjusted close to within 0.1% over 2010-2026). (b) The seasoned null pool is limited to Nasdaq-listed stocks (3,125 of the 5,175), whose dividend histories are complete; the full pool with NYSE stocks price-only is shown as a sensitivity. (c) NYSE-listed IPOs stay in the sample price-only (their first-year dividends are small; the average dividend part of Nasdaq-listed IPOs' 12-month returns is reported to size this). The Stop rule of amendment 6 was applied: the Yahoo split look-ups were stopped when the dividend download ended, with 120 of the 347 flagged IPOs answered. | Yes for every scored return. Seen before this change: a dry run of the fitting step (fitting IPOs only, with partial dividends, before amendments 7-8) and this cross-check's whole-period growth of SPY, IPO and IWM (V5 has no parameter to choose). |
| Dec 1 ~02:15 | **10. After the first scoring run (changes that cannot make anything pass).** (a) A data fix: one matched series was a warrant (EDBLW, Edible Garden), because EDGAR's ticker list also holds warrants, units and rights; 5-letter tickers ending W, U or R from that list are now skipped (that IPO drops out). Effect: 834 -> 833 scored trades; V1's mean excess over SPY -29.6% -> -29.5%, over the null -25.5% -> -25.5%; no verdict changed. (b) A buy-and-hold version of the $2,000 account was added next to the plan's daily-equal-weight one: daily equal weights sell every one-day spike of a tiny IPO at the close (50 of the 833 positions had a day above +100%), a gain no buy-and-hold buyer gets, and the warrant alone had moved that portfolio from $2,120 to $2,627. Both are reported. The bar's calendar-time condition uses the same daily equal weights, so it flatters IPOs; it still failed for every variant. (c) Ritter's long-run file was read (after scoring, as planned) and his Table 19 is compared with this sample's survivors. | No: after the first scoring run. |
