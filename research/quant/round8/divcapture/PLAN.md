# Dividend capture: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** After costs (taxes shown in general terms, no country assumed), does buying a stock at the close the
day before it goes ex-dividend, collecting the dividend and selling at the ex-date close (or 5 days later) beat
holding SPY, or beat the same trades on ordinary days? How big is the average ex-day "drop gap" (the price drop
minus the dividend, as a share of the dividend)? And does capturing the monthly payouts of high-yield income ETFs
beat simply holding them?

Background: in theory a stock's price falls by about the dividend on the ex-date (the buyer no longer gets it).
Elton & Gruber (1970) and Kalay (1982) found the fall a bit smaller than the dividend (ratio about 0.8-0.9), and later
work (after decimal prices in 2001; high-frequency ex-day studies) finds the gap smaller, close to what taxes and
trading costs eat. "Dividend capture" sells that small gap to beginners as a free income stream.

Written at about 21:30 UTC on Nov 30, 2026, before any return was computed. What was probed so far (formats and
coverage only): Nasdaq's public API (`api.nasdaq.com`) serves 10 years of daily open/high/low/close/volume
(from Nov 28, 2016), **split-adjusted but not dividend-adjusted** (AAPL's Aug 28, 2020 close is shown as $124.8075,
a quarter of the pre-split price; NVDA's Jul 19, 2021 close $18.7798, a fortieth; WMT's Feb 23, 2024 close $58.6967,
a third: only prices next to those split dates were looked at); its dividend history (`/dividends`: ex-date, type,
amount, declaration, record and payment dates) **is not split-adjusted** (AAPL $0.82 before its 4:1 split, $3.29
before its 7:1) and is **served only for Nasdaq-listed symbols** (GE, MMM, SPY, SDIV, SPHD, JEPI, XYLD, DIV, PGX,
RYLD answer "Dividend History for Non-Nasdaq symbols is not available"); its dividend calendar and stock screener
are Nasdaq-only too and the screener list is incomplete (FITB, KHC and EA missing), so it is not used. The 10 income
ETFs above were checked only for whether Nasdaq serves their dividend list and how many payouts they had in 2017.
Three price histories (AAPL, NVDA, WMT) and the dividend lists probed sit in the scratch probe folder; only the
rows named above were printed, and no return of any kind was computed. Anything changed later goes in the Amendments
table at the end, with the time and whether it was decided before any of its data was read.

## 1. Rules for this work

Public, keyless sources only, about one request a second or slower, User-Agent "research-script" (no name, email
or contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in
`.../scratchpad/r8divcapture/<source>/`, are never committed, and are deleted at the end. Nothing here touches the
memecoin bot, its data or memecoins. Long only.

## 2. Data

| What | Source | Span |
|---|---|---|
| Index membership, point in time | `research/quant/round8/pead/members.csv.gz` (the member list on each change date, from the fja05680/sp500 list extended with Wikipedia's changes; see that folder's PLAN.md), carried forward after its last row (Oct 30, 2026) | Nov 2016 - Nov 2026 |
| Ticker -> company | `research/quant/round8/pead/ticker_cik.csv` and `ticker_overrides.csv` (SEC CIK; reused tickers marked) | |
| Dividend records (ex-date, amount, declaration date) | Nasdaq `api.nasdaq.com/api/quote/<SYM>/dividends?assetclass=stocks` (or `etf`) | as served |
| Daily prices (open, high, low, close, volume) | Nasdaq `api.nasdaq.com/api/quote/<SYM>/historical?assetclass=stocks&fromdate=2016-01-01&limit=9999&todate=2026-11-30` | Nov 28, 2016 - Nov 27, 2026 |
| SPY prices | Nasdaq (assetclass=etf) | same |
| SPY dividends (Nasdaq does not serve them) | Yahoo chart API, one request | same |
| T-bills | US Treasury daily bill rates CSV, one file a year (`home.treasury.gov ... daily_treasury_bill_rates`), 13-week coupon equivalent | 2016 - 2026 |
| Cross-check sample (no verdict) | Yahoo chart API `query1.finance.yahoo.com/v8/finance/chart/<T>?period1=946684800&period2=1796083200&interval=1d&events=div%2Csplit&includeAdjustedClose=true`, one request each, at least 3 s apart: 6 Nasdaq names (AAPL, MSFT, CSCO, PEP, COST, NVDA), 30 NYSE members (rule below), SDIV, SPHD, XYLD, DIV, JEPI. About 42 requests in all | 2000 - Nov 2026 |

**Which stocks (the main test).** Every ticker that was in the S&P 500 at some point from Nov 28, 2016 (726
tickers). A ticker marked in PEAD's files as reused by a different company, or with no SEC company today, is left
out (counted: these are mostly companies that were taken over and no longer trade). Tickers of the same company
(same CIK) count once, under the ticker that is current today (FB -> META, WLTW -> WTW); two share classes of one
company (FOXA/FOX, NWSA/NWS, GOOGL/GOOG) count once, under the class with the most member days. For each company
Nasdaq is asked for its dividend list; **only companies Nasdaq serves (Nasdaq-listed today) are in the test.** This
is forced by the free source and is the biggest limit: about a quarter to a third of the index, tilted to tech,
health care, a few utilities and banks. The NYSE sample from Yahoo (below) checks whether NYSE stocks behave the same.
Former members that were taken over are missing (survivorship); counted.

**NYSE cross-check sample (rule fixed now):** the current members (PEAD's universe_tickers.csv, is_current = 1)
that Nasdaq does not serve, sorted by Wikipedia's "Date added" then ticker, the first 30 (the longest-standing
members; nearly all pay dividends). Yahoo's closes and dividends are both split-adjusted, so they match.
Yahoo gives no declaration dates, so for this sample the "declared in advance" filter cannot be applied (noted).

**Split adjustment (the dividend must be in the same units as the price).** Nasdaq's prices are divided by every
later split, its dividends are not. The split factor A on each day is read from the prices themselves: real opening
and closing prices are in whole cents, so a price divided by A shows extra decimals that disappear only when
multiplied back by the true A. For each day, a candidate factor f (products of up to three of 1.25, 4/3, 1.5, 2, 3,
4, 5, 6, 7, 8, 10, 15, 20, 25, and of the reverse-split factors 1/2, 1/3, 1/4, 1/5, 1/8, 1/10, 1/20; within
1/100 - 400) passes if both the open and the close times f are whole cents within 0.005·f + 0.001 cents (Nasdaq
rounds to 4 decimals). A(d) = the smallest candidate that passes on at least 90% of the days in d's window of
21 trading days (d-10 to d+10). An event is used only if A is the same on every day from its ex-date - 10 to
ex-date + 10 trading days (so events near a split are dropped; counted). The dividend in price units is then
D = amount / A(ex-date). This is checked against Yahoo's split list and split-adjusted dividends for the 6 Nasdaq
cross-check names, and against known splits (AAPL Aug 2020, NVDA Jul 2021 and Jun 2024, WMT Feb 2024, AVGO Jul
2024); if it fails, I stop and log the fix as an amendment before any return.

**Data checks before any return (written to `checks.json`):** counts per source and the left-out companies; events
per company-year; the share with no declaration date and how many days before the ex-date dividends are declared;
the detected splits (date, factor) against Yahoo for the 6 names; Nasdaq's closes and dividends against Yahoo for
those 6 (closes within 0.5%, the same ex-dates and amounts after the split factor); price gaps; single-day moves
beyond +-25% in the test's stocks (listed with dates, by price only); dividends above 5% of the price (specials,
listed). **Data rule fixed now:** a trade window that contains a single-day move beyond +-25% is cross-checked
against Yahoo's adjusted close for that stock (one request each, at most 15); if Yahoo's move differs by more than
3 points (an unadjusted spin-off or a bad print on Nasdaq), the trade and its null draws are dropped (counted).

## 3. Definitions

- **Trading days** = SPY's trading days on Nasdaq. Days are New York dates.
- **Event:** one ex-date of one company: all of its "Cash" dividend rows with that ex-date, amounts summed (a
  regular and a special dividend on the same day count as one event; specials are included: they are dividends).
  Ex-dates come from the dividend record only, never from price drops.
- **Ex-date E**, **cum day C** = the trading day before E (the last day a buyer still gets the dividend).
- **Known in advance:** a stock event is used only if its declaration date is given and falls on a calendar date
  before C (the trade is decided before the buying close; most dividends are declared weeks ahead). Counted.
- **Eligible stock event:** the company is an S&P 500 member on C; it has closes on C-1, C and E (and E+5 for
  variant 3); its split factor is clean (section 2); at least 40 days with volume in the 63 trading days before C;
  yield y = D / close(C-1) above 0 and at most 20% (a bigger one is treated as a data error; counted, listed).
- **Prices:** Nasdaq's split-adjusted, not dividend-adjusted prices, with D in the same units, so the dividend is
  counted exactly once: trade gross return = (exit close + D) / close(C) - 1. The dividend's pay date (days to
  weeks later) is ignored.
- **The ex-day drop:** drop = close(C) - close(E). Market-adjusted drop = close(C)·(1 + SPY's total return on E) -
  close(E). **Drop ratio** = drop / D; **drop gap** = (drop - D) / D = ratio - 1 (negative = the price fell by
  less than the dividend). At the open: close(C) - open(E).
- **Size** = the median daily dollar volume (close x volume) over the 63 trading days before C.

## 4. Costs (fixed now)

- **Per side, by size:** median daily dollar volume at least $500 million: 0.03%; $100-500 million: 0.05%; below
  $100 million: 0.10%.
- **Slippage:** plus 0.02% a side on every trade (market-on-close orders); the whole per-side cost doubles on a day
  the stock's total return (dividend included, so the ex-day drop itself is not a "big move") was beyond +-4%.
- The random-day null pays costs by the same rule (its own size and days). SPY and holding an ETF pay nothing.
- **Stress (not a variant):** every cost doubled; and zero cost (gross).
- **Taxes, illustrative only (not part of the bar):** a dividend tax of 15% and of 30% of the dividend, with no
  credit for the price drop (in many places a dividend held only days is taxed as ordinary income, and a foreign
  holder often has 15-30% withheld; whether the price-drop loss offsets it differs by country). Net after tax =
  net - tax rate x D / close(C). Holding SPY pays tax on its own dividends too (about 1.5% a year of yield);
  shown the same way.

## 5. The variants (k = 5)

| # | Rule | Kind |
|---|---|---|
| V1 | Every eligible event: buy at the close of C, sell at the close of E | trade-level |
| V2 | V1, only events with yield y above 1% (one payment above 1% of the price) | trade-level |
| V3 | V1, but sell at the close of the 5th trading day after E (hold 6 trading days) | trade-level |
| V4 | **Rotation:** at every close, hold the 5 eligible stocks with the nearest upcoming ex-date (after today; declared before today; ties: higher yield y), 20% each, rebalanced daily; a stock is sold when it drops out of the 5 (normally at its ex-date's close) | portfolio vs SPY |
| V5 | **Monthly income ETFs:** QYLD (Nasdaq-100 covered calls), KBWD (high-dividend financials), KBWY (high-yield REITs), PEY (high-yield dividend achievers), SRET (SuperDividend REITs), PFF (preferred stocks): every Nasdaq-listed monthly payer of this kind that Nasdaq serves with payouts through 2017; each month buy at the close of C, sell at the close of E, T-bills in between; equal weight across the 6, rebalanced monthly | portfolio vs holding the 6 and vs SPY |

For V5 the declaration filter is not applied: these funds publish their yearly payout calendars in advance, and the
rule buys every month whatever the amount. V4 uses the same eligibility as V1. Ties in V4 beyond yield: ticker.

Reported as context only (no verdict): selling at the ex-date open; V1 by yield size; the drop gap at the open;
the Yahoo NYSE sample's drop gap (2001-2008, 2009-2016, 2017-2026) and its V1/V2 results for 2017-2026; SDIV,
SPHD, XYLD, DIV and JEPI captured vs held (Yahoo); V1-V3 by year.

## 6. Nulls

1. **SPY**, total return (Nasdaq closes plus Yahoo's dividend list), held over exactly the same days, no cost.
2. **Random days, same stock (for V1-V3):** for each trade, 20 entry days for the same stock drawn without
   replacement from the trading days within 250 days either side of C, with the same hold (1 or 6 days), such that
   no ex-date of that stock falls between 3 days before the null's entry and 3 days after its exit, with prices on
   both days; same cost rule. Fewer than 20 possible: all of them; none: the trade is left out of the null
   comparison (counted). Compared on a market-adjusted basis: (trade net - SPY over the trade's days) minus the
   draws' average (net - SPY over their own days), since raw returns on different dates carry different market moves.
3. **For V4 and V5:** SPY; for V5 also holding the same 6 ETFs (dividends reinvested at the ex-date close).

Random draws use seed 20261130.

## 7. The bar and the time split

- **Time split.** Nasdaq's history starts on Nov 28, 2016, so the "fit through 2016" period is only December 2016.
  Nothing needs fitting: every rule, threshold and cost is fixed above. December 2016 is used only to run the code
  end to end (its results are reported). **Scored once: trades entered from Jan 3, 2017 to the last price day
  (Nov 27, 2026)**; for V4 and V5, the months Jan 2017 - Nov 2026 (November partial).
- **Trade-level (V1-V3) passes if both:** (a) the mean net return per trade is above 0, and (b) the mean of
  (trade's market-adjusted net minus its null's) is above 0; each with **P < 0.05 / 5 = 0.01**. P = the share of
  10,000 block-bootstrap resamples (calendar months of entry, moving blocks of 3 months, drawn with replacement to the
  same number of months; the mean recomputed over all trades in the drawn months; seed 20261130) whose mean is 0 or
  below.
- **Portfolio-level passes if:** V4: beats SPY on both (a) the mean monthly return difference and (b) the Sharpe
  ratio difference (monthly returns over T-bills, annualized), each above 0 with P < 0.01 by the same bootstrap
  over paired months. V5: the same against holding the 6 ETFs **and** against SPY (four conditions).
- The bar is after costs and before tax; the tax rows show whether a pass would survive.
- If none passes, the answer is no.

## 8. What gets reported

1. **The drop gap:** the dividend-weighted mean drop ratio (sum of drops / sum of dividends, each as a share of
   close(C)), raw and market-adjusted, with a bootstrap 95% range; the median ratio; at the open and at the close;
   by era (2017-2019, 2020-2022, 2023 - Nov 2026; and since T+1 settlement, May 28, 2024) and by yield size
   (y below 0.25%, 0.25-0.5%, 0.5-1%, 1-2%, 2% or more). The same for the NYSE sample back to 2001.
2. **Each variant:** trades, trades a year, mean and median gross and net return per trade, share of winners,
   mean excess over SPY, over the null, P values, before and after the illustrative tax, with costs doubled and
   zero; by year.
3. **In money:** $2,000 from Jan 3, 2017, compounded. V1-V3: the account is split into as many equal sleeves as
   the hold length in days (1 for V1/V2, 6 for V3); a free sleeve puts its money equally into all trades entered at
   that close, or earns T-bills for a day if there are none. V4 and V5: the portfolio itself. Final dollars, yearly
   growth, Sharpe, worst fall, against SPY (and the held ETFs). Trades a year.
4. **Comparisons:** holding SPY (computed here), BTC, SOL and staking SOL (~5% a year) (quoted from round 8's
   folklore study, same period where it overlaps), the memecoin rule (~-5% a trade, as given in the brief).
5. **What it takes with $700-$2,000:** position sizes, trades a day, the dollars per trade, costs in cents.
6. **Honesty:** every variant computed, what was seen when, departures from the brief.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 21:24 | Record: this plan was committed at 21:24 UTC (39a14fc), a little before the "about 21:30" in its header. | - |
| Nov 30, ~21:28 | **1. Split-factor candidates capped at 80, not 400.** Above about 100 the rounding tolerance (0.005·f + 0.001 cents) reaches half a cent, so any wrong factor would pass and could be picked when no smaller one fits (a dividend would then shrink to almost nothing). At 80 a wrong factor passes a day about 64% of the time and so almost never on 90% of a 21-day window. The largest factor expected in these 10 years is 40 (NVDA before Jul 2021). Days where no candidate up to 80 passes get no factor, and their events are dropped (counted). | Yes: the downloads had just started; no file had been opened. |
| Nov 30, ~21:35 | **2. The split factor is read from the close only, over 41 days, and events within 20 days of a change are dropped.** Tried on the three probe histories (AAPL, NVDA, WMT): Nasdaq's open is sometimes a sub-penny trade (AAPL's Dec 22, 2022 open is $134.352; about 1 open in 8 since 2021), so with the open in the test the factor flipped between 1 and 2 dozens of times. The close (the closing auction) is in whole cents. With the close alone and a 21-day window, WMT still showed one false 1.5 for 8 days in July 2019 (19 of 21 even-cent closes by chance), so the window is widened to 41 days (d-20 to d+20, still 90%), and an event is used only if the factor is the same from ex-date - 20 to ex-date + 20 trading days. Result on the probes: AAPL 4 -> 1 (Aug 2020), NVDA 40 -> 10 (Jul 2021) and 10 -> 1 (Jun 2024), WMT 3 -> 1 (Feb 2024), each placed within 20 trading days after the real date (inside the dropped zone), nothing else. Self-test updated. | Yes for the main data: only the three probe price histories had been read (closes and opens, no dividend matched to them, no return). |
| Nov 30, ~22:05 | **3. The big-move data rule, applied.** The check found 47 single-day moves beyond +-25% in the 118 stocks (2020 crash days, earnings jumps, and HON's -51% on Jun 29, 2026, a spin-off Nasdaq did not adjust), and **none inside a trade window** (C to E + 5 of an eligible event), so no Yahoo request was needed for the trades. Because the random-day draws and the rotation (V4) hold stocks on other days, every one of these 47 days is kept out of the random-day draws and out of V4's candidates' holding windows (listed in checks.json). | Yes: only dates and single-day moves were looked at; no trade, drop or null had been computed. |
| Nov 30, ~22:08 | **4. The split factor made robust (seen in the data checks, before any return).** On all 118 stocks the amendment-2 rule still gave false factors: (a) some periods have many half-cent closes (GT's $17.085, HBAN's $14.205, mostly 2019-2020), which made a false 2 win; (b) four companies' histories are adjusted by Nasdaq for a spin-off (CMCSA/Versant 2026, EXC/Constellation 2022, HON/Solstice 2025, WDC/Sandisk 2025), so their earlier closes fit no split ratio and odd large factors (63-80) passed by rounding alone; (c) a year-long false 2 in IBKR (2018-19, truly 4), a false 0.5 in FOXA before Mar 2019 (the old Twenty-First Century Fox history), and false factors in the last weeks of XRX and WYNN. Changes: candidates are only products of plain split ratios (1.5, 2, 3, 4, 5, 7, 10 and the reverse 1/2, 1/3, 1/4, 1/5, 1/10), at most 50 (tolerance stays at or below a quarter cent); the pass share is 80% (was 90%), so up to a fifth of closes may be half-cents; then stretches shorter than 41 days, stretches lower than a later stretch (a reverse split: none expected in these stocks) and a last stretch other than 1 are set to "no factor". Events without a clean factor within 20 days are dropped (123 of 3,941). Result: 23 split steps, all plain ratios (AAPL, ACGL, AVGO, BKNG, COO, CSX, CTAS, FAST x2, GOOGL, IBKR, KLAC, LRCX, MCHP, NDAQ, NVDA x2, ODFL x2, PCAR, TECH, TSCO, WMT); the five checked against known split dates (AAPL, NVDA x2, WMT, AVGO) are placed 3-13 trading days after the real date (inside the dropped zone); AAPL's 40 ex-dates and amounts match Yahoo's split-adjusted list exactly; the payout-yield series show no lasting step of a split ratio that was missed (checks.json, "payout_yield_steps": all are dividend raises, cuts, specials or price moves). | Yes: only prices, dividend amounts, dates and payout yields were looked at; no drop, trade or null had been computed. |
| Nov 30, ~22:08 | **5. ETFs' factors from their payout yields, not the cent grid.** ETF closes on Nasdaq are often sub-penny (QYLD $23.2725), so the grid cannot work. Their payout yields (payout / previous close) show one lasting step of about 3x: SRET between its Dec 5 and Dec 29, 2022 payouts (a 1-for-3 reverse split); the other five have none (their steps are year-end specials and the March 2020 crash). So the factor is 1 for QYLD, KBWD, KBWY, PEY and PFF, and 1/3 for SRET before Dec 29, 2022 (none for the days between). | Yes: payout yields only; no return computed. |
| Nov 30, ~22:08 | **6. The Yahoo sample is computed separately (context.py), after the single scoring run.** Yahoo is answering 429 most of the time; the 6-name and NYSE cross-checks are still downloading slowly. They carry no verdict, so score.py (the five tests) runs now and context.py later. Before the run, score.py was run once on synthetic random-walk prices (the real calendar, events and gaps; `DIVCAP_DRYRUN=1`) to test the code; no real return was read. Note: December 2016 has no eligible trade (the size rule needs 40 days of volume and the data start on Nov 28), so nothing at all was fitted or seen before the scored years. | Yes. |
| Nov 30, ~22:05 | Record: Nasdaq's histories end on Nov 25, 2026 (Nov 27 was a half day and is not in them), so the data end is Nov 25, not Nov 27. SPY's dividends: Yahoo answered 429 (rate limit) to the first try; it is retried slowly (one request every 10 s or more, waiting 2-8 minutes after a 429), with the same User-Agent. | - |
| Nov 30, ~22:15 | **7. The Yahoo context sample, reordered and capped (after the scored run).** Yahoo kept answering 429: in 20 minutes only SPY, AAPL and MSFT came through. The fetch was restarted with the 30 NYSE names first (the only part that says something new: whether NYSE stocks behave differently), then the 5 other income ETFs, SRET (to confirm amendment 5's reverse-split date), then the other Nasdaq names; one request every 15 s, one retry after 3 minutes on a 429, then the symbol is skipped (listed in context.json). Whatever arrived is used; the order was fixed before any of it was read. No verdict depends on it. Outcome: the NYSE run was stopped at 23:10 UTC after 14 names (ABT, BMY and DTE refused twice); then SRET, SDIV, SPHD, XYLD, DIV, JEPI, GD, GE and GIS came through quickly, and HAL was refused, so the fetch stopped there (23:20). Used: 17 NYSE names, the 5 funds, SRET, and AAPL and MSFT for the cross-check. | Yes: none of these files had been read. |
