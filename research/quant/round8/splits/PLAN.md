# Stock splits and buyback authorisations in S&P 500 stocks: the plan, fixed before any return was computed (Dec 1, 2026)

**Question.** After an S&P 500 company announces a forward stock split, or a new (or enlarged) open-market share
repurchase authorisation, does buying the stock at the next close after the filing and holding it 3 or 12 months
beat (a) holding SPY over the same days and (b) random S&P 500 stocks of the same size and sector bought and sold on
the same days, after costs, on announcements not used to choose the rule (2015 - Nov 2026)? Has the drift that the
papers found shrunk since they were published?

Background: Ikenberry, Rankine & Stice (1996) found about +7% over the year after split announcements (1975-1990);
later work (e.g. Boehme & Danielsen 2007) says much of it is gone. Ikenberry, Lakonishok & Vermaelen (1995) found
about +12% over 4 years after buyback announcements (1980-1990); Fu & Huang (2016) report that the drift
disappeared after 2003.

Written at about 00:50 UTC on Dec 1, 2026 (committed 00:55), before any price history was downloaded and before any return was
computed. Seen so far (formats and filing metadata only, no price, no return): EDGAR full-text search answers the
generic User-Agent, supports exact phrases, OR between phrases, one required wildcard term and a list of CIKs, and
covers 2001 onward; its hits give the filing date, form, 8-K items, exhibit type and description, never the text
(the text is on www.sec.gov, which refuses the generic User-Agent, so it cannot be read here); hits of draft phrase
lists for 13 large companies (buybacks) and 7 companies with well-known splits (dates, items and exhibit types
only); data.sec.gov's XBRL company-concept files for Apple (authorised buyback amounts, shares outstanding) and
Alphabet (shares outstanding); Yahoo's chart reply for AAPL over June 1-12, 2014 (the format and its split event, no
price used); Nasdaq's split calendar (it ignores the date asked and lists only June - Dec 2026). The PEAD study's
committed membership and ticker files (`../pead/`) are reused; its prices are not (they were deleted). Anything
changed later goes in the Amendments table at the end, with the time and whether it was decided before any of its
data was read.

Long only, as a beginner would. Nothing is built or traded.

## 1. Rules for this work

Public, keyless sources only, about one request a second, User-Agent "research-script" (no name, email or contact).
Raw downloads stay in the scratch folder (`.../scratchpad/r8splits/<source>/`), are never committed and are deleted
at the end. Nothing here touches the memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Span |
|---|---|---|
| S&P 500 membership on each day; ticker -> SEC CIK; SIC code | The PEAD study's committed files: `members.csv.gz`, `universe_tickers.csv`, `ticker_cik.csv` + its hand review `ticker_overrides.csv`, `companies.csv` (same rules: one CIK = one company, priced from its ticker with the most member days) | 2004 - Nov 2026 |
| Prices: adjusted close (dividends and splits) for returns, close and volume for size, split events (ex-date, ratio) | Yahoo chart API, daily, 2003-01-01 to Nov 30, 2026, about one request every 1.5 s | |
| SPY (benchmark), ^IRX (T-bills: idle cash), BTC-USD, SOL-USD (context) | Yahoo | |
| Announcement filings | EDGAR full-text search (`efts.sec.gov/LATEST/search-index`), form 8-K, by CIK | 2003-07 - Nov 2026 |
| Filing time (acceptance time) of each announcement filing | EDGAR submissions files (`data.sec.gov/submissions/CIK##########.json` and older pages) | |
| Buyback size (dollars or shares authorised) and shares outstanding | EDGAR XBRL company facts (`data.sec.gov/api/xbrl/companyfacts/`): `StockRepurchaseProgramAuthorizedAmount1`, `StockRepurchaseProgramAuthorizedAmount` (older tag), `StockRepurchaseProgramNumberOfSharesAuthorizedToBeRepurchased`, `dei:EntityCommonStockSharesOutstanding` (else `CommonStockSharesOutstanding`); only these are kept, the rest of each file is deleted at once | about 2009 - Nov 2026 |
| Industries | Fama-French 12 industries from the SIC code (Ken French's `Siccodes12.zip`) | |
| Price cross-check only | Nasdaq's public historical API (`api.nasdaq.com/api/quote/<T>/historical`), 150 randomly drawn event tickers that still trade | Nov 2016 - Nov 2026 |

**Departures from the brief, decided now:**
- **Prices come from Yahoo, not Nasdaq.** Nasdaq's API serves only the last 10 years (from Nov 2016) and no
  delisted stocks, so it cannot cover the fitting years 2004-2014 or 2015-2016; it is used only to cross-check
  Yahoo's daily moves (share of stock-days whose moves differ by more than 0.5 and 2 points; and that neither shows a
  jump on a split's ex-date).
- **Buyback size cannot come from the filing text** (www.sec.gov refuses the generic User-Agent; the brief forbids
  contact details). It comes from the company's own XBRL tags in later 10-Q/10-K filings (rule in section 3), which
  exist from about 2009-2011. So the size threshold is fitted on sized events of about 2010-2014 only, and events
  without a size are left out of the size-threshold rules (counted).
- **Split ratios** are Yahoo's. They are checked against the announcement filing by a second full-text search for
  the ratio's words in that same filing ("two for one" or "2 for 1", and so on); Nasdaq's split calendar covers only
  2026.

**Survivorship gap (unavoidable here):** Yahoo has no history for most companies that were taken over or went
bankrupt, so their announcements drop out (and they drop out of the random null too). Counted by year and reported
as a share of all events found for member companies.

**Data checks before any return (written to `checks.json`):** counts per source and year; the PEAD study's data
rules: a one-day move beyond 10x up or down ends the earlier part of a series, and days where Yahoo's adjusted
return disagrees with its close plus dividend by more than 3 points (broken spin-off adjustments) get a 0 return
(the scan is rerun on these downloads); one-day moves above +-50% and split ex-days whose adjusted move exceeds
+-25% are listed and looked at by price only (a wrong split ratio shows up there).

## 3. Event definitions (from filings only; no price is used to define an event)

Common to both: the company is one of the PEAD study's usable CIKs; the filing is a form 8-K (amendments left out);
the matched document is the 8-K itself or an exhibit 99 (press release), not a bylaw, charter, contract or plan
exhibit (EX-3, EX-4, EX-10 ...); and its description does not mark it as a restated MD&A, financial statements,
annual report, financial supplement, presentation, slides or transcript (regular expression in `events.py`).

**Splits (S).**
1. Yahoo's split events for the company with ratio (numerator / denominator) at least 1.25 (forward splits of 5-for-4
   or more; reverse splits and small stock dividends are left out), ex-date from 2004-01-01.
2. The announcement is the earliest 8-K whose text matches any phrase in `phrases_split.txt` ("stock split", "for 1
   split", "for one split", "split of its common stock" ...), filed from 200 calendar days before the ex-date to the
   day before it. A split with no such filing has no announcement and is not traded (counted by year: this is the
   completeness measure for splits).
3. Ratio check (report only): a second search of that filing for the ratio's words.
4. One filing that announces two splits (share classes) is one event.
Known look-ahead, accepted and stated: the list starts from splits that happened, so a split that was announced
and then cancelled is missed (rare for S&P 500 companies).

**Buyback authorisations (B).**
1. Every 8-K of the company whose text has a word starting with "repurchas" and at least one phrase of
   `phrases_buyback.txt` (33 phrases such as "authorized a new share repurchase", "authorized an additional",
   "authorized the repurchase of up to", "new share repurchase program", "increased its share repurchase
   authorization", "authorizes share repurchase"), filed 2003-07-01 to Nov 30, 2026. The list aims at the words a
   company uses when it announces a new or larger authorisation; mentions of an existing programme use other words
   most of the time, but not always.
2. **Repeats are not new events.** Matching filings of a company are chained: a filing within 120 calendar days
   after the previous matching filing belongs to the same chain (later quarterly releases often repeat the news), but
   a chain stops 365 days after its first filing. The first filing of each chain is an event.
3. **Size (from XBRL, as defined now).** Facts of the two authorised-amount tags (dollars) are pooled. A_prev = the
   value of the latest fact whose period end is 11 to 450 days before the filing date; A_new = the value of the
   earliest-ending fact whose period end is from 10 days before to 100 days after the filing date and whose value
   differs from A_prev (any value if there is no A_prev). Size = A_new - A_prev if A_prev exists and A_new > A_prev
   (an increase), else A_new (a new programme). If no such A_new exists, the same rule is applied to the share-count
   tag. Market value = shares outstanding (the sum of the values of the latest-ending shares fact that ends 1 to 200
   days before the filing date) x the close on that end date, unadjusted for later splits (Yahoo's split-adjusted
   close x the ratios of splits after that date). **Size % = dollars / market value, or shares / shares outstanding.**
   No size if any part is missing (counted by year). The size is information published at the announcement, read
   from a later filing; events of companies that stopped filing before their next 10-Q get no size (stated).
4. Completeness (report only): events per year; the share with a size; and, from 2011, the share of XBRL
   authorised-amount changes (a fact whose value differs from the previous one) that have an event from 100 days
   before to 15 days after the change's period end.

**Timing (both).** The acceptance time of the filing (EDGAR submissions files), in New York time. **Entry = the
close of the filing day if it was accepted before 3:30 pm on a trading day; otherwise the close of the next trading
day** (the next close after the filing, with 30 minutes to act). If no acceptance time is found: the close of the
first trading day after the filing date. The announcement move (the close before the filing to the entry close,
minus SPY's) is reported as context only.

**Eligible trade:** the company is an S&P 500 member on the entry day; it has a close on the entry day and at least
40 days of volume in the 63 trading days before; a size (median daily close x volume over the 63 trading days
before entry). **Exit** at the close H trading days after entry; if the series ends earlier (takeover, delisting),
at its last close. Returns are total returns (Yahoo's adjusted close). Holds: H = 63 (3 months) and 252 (12 months);
21 (1 month) appears in the path tables only.

## 4. Costs (fixed now, the PEAD study's rule)

- **Per side, by size:** median daily dollar volume at least $500 million: 0.05%; $100-500 million: 0.10%; below
  $100 million: 0.20%. **Slippage:** plus 0.05% a side on every trade, and the whole per-side cost doubles on a day
  the stock moved more than 4% close to close (entry or exit day).
- The random null picks pay costs by the same rule; SPY is charged nothing. **Stress check (not a variant):** every
  stock cost doubled. Taxes and currency conversion are not modeled (discussed in the write-up).

## 5. The variants (k = 5), all long only

| # | Events | Hold |
|---|---|---|
| V1 | Splits | 63 trading days (3 months) |
| V2 | Splits | 252 trading days (12 months) |
| V3 | Buybacks with size >= X% of market value (X fitted) | 252 trading days |
| V4 | Buybacks, every new authorisation (any size, sized or not) | 63 trading days |
| V5 | Both as one portfolio: splits + buybacks >= X% (a company's split and buyback with the same entry day count once) | 252 trading days |

**Fitting X:** the grid 0.5, 1, 2, 3, 5, 7.5 and 10%. On the fitting events (below) with a size, for each X with at
least 30 events: the mean net excess over SPY and over the random null of the V3 rule. X = the value with the
highest mean excess over the null among those with both means above 0; if none, the highest mean excess over the null
anyway. X is written to `frozen.json` and committed before any scored-years return is computed. Nothing else is
fitted.

## 6. Nulls

1. **SPY:** SPY's total return over exactly the trade's days, no cost.
2. **Random same-size, same-sector stocks:** for each trade, 20 stocks drawn without replacement from the other
   members eligible on the entry day (a close that day and 40+ days of volume) in the same Fama-French industry and
   the same size third (thirds of the 63-day median dollar volume across all eligible members that day), bought and
   sold on the same days with the same cost rule; the null is their average net return. Fewer than 5 qualify: same
   industry, any size; then any member (counted). Seed 20261201.
3. **Uncentred position (path check, reported, not part of the bar):** 2,000 times, one random stock is drawn for
   every trade from the same pool as null 2, and the mean net excess over SPY of those random trades is computed;
   the share of these means at least as high as the real trades' mean is reported.

## 7. The bar and the time split

- **Per trade:** excess over SPY = net return - SPY's return; excess over the null = net return - the null's average.
- **The statistic** is the mean over trades. **P** = the share of 10,000 block-bootstrap resamples whose mean is 0 or
  below. Resampling unit: calendar months of entry (months without trades included), moving blocks of 3 months for
  63-day holds and 12 months for 252-day holds (overlapping holds), drawn with replacement to the same number of
  months; seed 20261201.
- **Fitting events:** entry from 2004-01-01 to 2014-12-31 (all results reported; only X is chosen on them).
  **Scored events, scored once:** entry from 2015-01-02 with the exit on or before the last price day (Nov 27,
  2026); trades whose exit would fall later are left out (12-month trades therefore enter by about Nov 2025).
- **A variant passes** if, on the scored events, its mean excess over SPY and its mean excess over the null are both
  above 0, each with P < 0.05 / 5 = 0.01. All 5 are judged by this same bar. If none passes, the answer is no.

## 8. What gets reported

1. **The average path after each event type by era:** the mean move above SPY (gross) from the close before the
   filing to the entry close (the announcement move), and from the entry close to +5, +21, +63, +126 and +252 trading
   days; and the same against the random null; by era 2004-2008, 2009-2015, 2016-2020, 2021-2026. All data come
   after Ikenberry et al. (1995, 1996); 2016 onward is after Fu & Huang (2016); their own numbers are quoted.
2. **The rules:** trades, trades a year, mean and median net return per trade, the share that beat SPY, mean excess
   over SPY and over the null with P and the uncentred position, on fitting and scored events; the cost stress; the
   share of announcements made inside an earnings release (8-K item 2.02) and the results without them (context).
3. **The portfolio:** all open positions in equal weights each day, idle money in T-bills: yearly return, worst
   drawdown, $2,000 at the start of the scored years, positions open at once. **A small account:** $2,000 in 10
   slots: each signal takes a tenth of the account's current value if a slot is free (same-day signals: splits
   first, then larger buybacks first, then by ticker), otherwise skipped; idle money in T-bills.
4. **Comparisons:** holding SPY, BTC and SOL over the scored years; staking SOL (~5% a year); the memecoin rule
   (about -5% a trade, a figure given in the brief).
5. **Completeness and checks:** events by year (found, priced, eligible), the split-announcement match rate, the
   buyback size and XBRL coverage, the survivorship gap, the ratio check, the Nasdaq cross-check, and a hand check of
   40 events (20 of each, drawn at random with seed 20261201) plus well-known events, by date, items and exhibit
   (the text cannot be read here), with what was found.
6. A synthetic self-test before scoring: the code must find a planted drift and must not find one in shuffled data.
7. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~01:00 | **Typo fixed:** the header said the plan was written "about 01:30 UTC"; it was written about 00:50 and committed at 00:55 (the commit time is the record). | Yes: no data yet. |
| Dec 1 ~01:05 | **Split search done in batches, same result:** instead of one search per split over its own window, one search per 25 companies over 2003-07 to Nov 2026 (the same phrases and form), then the same 200-day window and document filter applied offline (`fetch_fts_split.py`). It gives the same filings with fewer requests, and could start while Yahoo was refusing requests. | Yes: no split hit had been looked at. |
| Dec 1 ~01:08 | **1. Buyback size tags also under the `srt` namespace.** The first XBRL download had authorised-amount facts for about 130 companies a year in 2011-2023, 41 in 2024 and none after. Lowe's file showed why: from the 2023 taxonomy the same tag (`StockRepurchaseProgramAuthorizedAmount1`, and the share-count tag) is filed under `srt`, not `us-gaap`. Both namespaces are now pooled (the XBRL facts are downloaded again). | Yes: only fact counts by year and one company's tag list were looked at; no price or return. |
| Dec 1 ~01:55 | **2. Split events tightened.** The first match (for the 287 tickers downloaded by then) showed two problems in the filing metadata: (a) Yahoo also lists spin-off price adjustments as "splits" with odd ratios (Abbott 10000:4798 for AbbVie, GE 1281:1000, HP 2202:1000 ...), so a split must have whole-number terms with a denominator of at most 10; (b) some earliest "stock split" 8-Ks were not the announcement (a purchase agreement or an incentive plan that mentions splits, up to 185 days early; an early date would enter before the real news). So the ratio check is now part of the rule, not report-only: the announcement is the earliest split-phrase 8-K in the window that also contains the ratio's words ("2 for 1" or "two for one", found by a second search over the same window); a split without one has no announcement (counted). | Yes: only filing dates, items and exhibit names were looked at; no price or return. |
| Dec 1 ~03:10 | **2b. Mixed ratio wordings.** Alphabet's 2022 announcement says "20-for-one", which neither "20 for 1" nor "twenty for one" matches; the ratio search now also accepts the mixed forms ("20 for one", "twenty for 1"). Rerun over all splits: one more announcement found (Alphabet, Feb 1, 2022); no other date changed. | Yes: found while hand-checking well-known splits by date; no return. |
| Dec 1 ~03:05 | **3. Buyback sizes above 50% of market value count as no size.** The full event list had 10 eligible buybacks (of 337 with a size) "worth" 55% to 2.5 billion % of market value; each is a tagging error seen in the facts (dollars filed under the share-count tag, e.g. Vertex's $500 million as 500 million shares; a shares-outstanding fact of 1 for CSX). Real ones top out near 40% (Best Buy 2011, H&R Block 2015). Those 10 are treated as having no size, so they are out of V3 and V5 (they stay in V4). | Yes: only sizes, share counts and market values were looked at; no return. |
| Dec 1 ~02:20 | **Note (no change): the machine restarted at about 02:17** and killed the Yahoo download (494 of 629 symbols saved, none half-written: every saved file was checked). It was restarted and skips saved files. Nothing else was running; no rule changed. | Yes: no return had been computed. |
