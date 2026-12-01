# Buying new US spin-offs after the early forced selling: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Does buying each new US spin-off (the new company's shares) after the early forced selling and holding
it 6, 12 or 24 months beat SPY and a small-cap index (IWM) after costs, on spin-offs that were not used to look at
the rule? And does it beat random stocks of similar size bought and sold on the same days? The ready-made spin-off
ETF (Invesco S&P Spin-Off ETF, CSD) is tested as the lazy option.

Background: when a company spins off a unit, many holders of the parent get shares they did not choose (index funds
whose index drops the new company, funds that cannot own small caps) and sell them in the first days or weeks.
Cusatis, Miles & Woolridge (1993, Journal of Financial Economics, "Restructuring through spinoffs") found US
spin-offs of 1965-1988 beat matched firms over the following 1-3 years, mostly the ones later taken over. McConnell &
Ovtchinnikov (2004, Journal of Investment Management) found the edge smaller with more data and concentrated in the
early years. Greenblatt (1997, "You Can Be a Stock Market Genius") made the forced-selling story popular, so it is
well known.

**What was seen before this plan was written (Dec 1, ~03:20-03:30 UTC):** the brief; `ideas.md` sections 1 and 3
only; the method sections of `round8/indexadds/RESULTS.md`, `round8/ipos/RESULTS.md`, `round8/anomalies/RESULTS.md`
(whose answer sections were also visible) and `round8/earnprem/PLAN.md`; the earlier studies' download helpers. Probes
(no prices): EDGAR full-text search for Form 10-12B in 2005 (30 documents, 19 filers: Live Nation, Ameriprise,
TreeHouse, Omega Flex, Chaparral Steel, Novelis, and misfiled late-filing notices of existing companies), hit counts
for a few years and for the query words "spin-off" and "information statement", and Live Nation's EDGAR filing list
(10-12B Aug 2005, CERTNYS Dec 1, 2005, 8-Ks in Dec 2005). No price, return or list of spin-off outcomes was opened.

## 1. Rules for this work

Public, keyless sources only, gently (SEC about 1 request a second; Nasdaq at least 2 s apart; Yahoo one request per
symbol, waiting 5 minutes after a refusal, never changing the request). User-Agent "research-script" (no name, email
or contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads go to the scratch folder
(`.../scratchpad/r8spinoffs/<source>/`), are never committed and are deleted at the end. Nothing here touches
memecoins, the owner's bot or its data.

## 2. Data

| What | Source | Span |
|---|---|---|
| Spin-off registrations | EDGAR full-text search (`efts.sec.gov/LATEST/search-index`), forms 10-12B and 10-12G (with amendments), documents containing "spin-off", "spinoff", "spin off" or "spun off" | filed Jul 2004 - Nov 2026 |
| Each registrant's filing history, tickers, exchanges, SIC, former names | EDGAR submissions JSON (`data.sec.gov/submissions/CIK##########.json` and its older files) | 2004 - Nov 2026 |
| Prices | Nasdaq's public chart API through curl (`api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2004-01-01&todate=2026-11-30`): split-adjusted daily closes and volumes, listed symbols only | 2004 - Nov 2026 |
| Delisted spin-offs | Yahoo chart API, only for a delisted spin-off whose old ticker is in its EDGAR record (one request each) | |
| Benchmarks | SPY, IWM, IJH, CSD from Nasdaq's chart API (`assetclass=etf`); their dividends from Nasdaq's dividend history if served | |
| The random-stock pool | Nasdaq's stock screener (today's listed US common stocks), a seeded random sample of 1,500, prices as above | |
| T-bills | US Treasury daily bill rates CSV (`home.treasury.gov`, 13-week bank-discount rate), one request a year | 2004 - 2026 |
| BTC, SOL (context only) | Coinbase Exchange daily candles (public) | |

## 3. The event list (rules fixed now)

1. **Candidates:** every filer (CIK) with a Form 10-12B or 10-12G document (or amendment) filed Jul 1, 2004 - Nov 30,
   2026 that full-text search finds for "spin-off" OR "spinoff" OR "spin off" OR "spun off".
2. **A new company:** the filer filed no 10-K, 10-K405, 10-KSB, 10-Q, 10-QSB, 20-F or 40-F before its first Form 10
   (so not an existing public company re-registering, nor a late-filing notice filed under the wrong form). Its first
   Form 10 filing is on or after Jul 1, 2004.
3. **It went ahead:** it filed at least one 10-Q or 10-K after its first Form 10. Dropped: registrations withdrawn
   (an RW filing and no later 10-Q/10-K) and registrations never completed.
4. **Not a fund, shell or tracking stock:** dropped if SIC 6770 (blank checks), SIC 6722/6726 (funds, BDCs), the
   name contains "tracking", "acquisition corp" or "capital trust", or the filer's entity type is not "operating".
5. **Exchange-listed in the US:** the filer has an exchange certification (CERTNYS, CERTNAS, CERTAMEX, CERTARCA,
   CERTPAC, CERTBATS, CERTCBO, CERTPHLX, CERTBSE, CERTCHX) within 400 days after its first Form 10, or its current
   EDGAR exchanges include NYSE, Nasdaq, NYSE American/AMEX, NYSE Arca or Cboe/BATS. Otherwise it is counted as
   "not shown listed on a US exchange" (mostly over-the-counter spin-offs) and dropped. A foreign-incorporated company
   listed on a US exchange stays.
6. **Date before prices (the "listing proxy"):** the exchange certification date if any, else the date of the first
   8-K filed after the last Form 10 filing (or amendment), else the last Form 10 filing date + 30 days. Used only for
   the time split and for matching; returns use the true first trading day (below).
7. **Ticker and first trading day:** the ticker is the filer's current EDGAR ticker (the first one listed on a US
   exchange, common stock: not a preferred, warrant, unit or note symbol). Matched if Nasdaq's chart series for it
   starts between 10 days before the listing proxy and 120 days after it, and not before the filer's first Form 10.
   **Day 1** = the first trading day of the matched series (the first regular-way day). A series that starts outside
   the window is a reused or changed ticker and is not matched. A delisted filer with no current ticker is unpriced
   unless its EDGAR record still names an old ticker that Yahoo serves with a series starting in the same window.
8. **Duplicates:** one event per filer. Two filers whose day 1 and ticker coincide count once.
9. **Merged at the spin (Reverse Morris Trusts):** a filer that never trades under its own ticker (it merges with
   another company at distribution) is not matched; counted.
10. **End states (for the survivorship count, no prices needed):** from each filer's EDGAR filings after day 1 (or the
    proxy): **bankrupt** = an 8-K with item 1.03; **acquired / taken private** = a DEFM14A, DEFM14C, PREM14A, PREM14C,
    SC 14D9, SC TO-T or SC 13E3 filing followed by a 25-NSE or Form 15; **other delisting** = a 25-NSE or Form 15 with
    neither; **still filing** = a 10-K or 10-Q filed in 2026. The date of the 25-NSE or Form 15 says how long after
    listing it ended.

## 4. Definitions

- **Trading days** = SPY's trading days in Nasdaq's data.
- **Entry:** at the close of day 1 or of day 20 (after the first index deletions and most forced selling).
- **Hold:** 126, 252 or 504 trading days after entry (6, 12, 24 months); sold at that day's close. If the series
  ends before then, sold at its last close; if the end state is bankrupt or "other delisting" within 10 trading days
  after the last close, the last close is cut by 30% (Shumway 1997's average performance-delisting return). Positions
  still open at the data end are valued at the last close (no exit cost).
- **Size** = the median daily dollar volume (close x volume) over the 20 trading days ending at the entry day (for a
  spin-off entering on day 20, its days 1-20; for day-1 entries, day 1 alone). Dollar volume stands in for market
  value: no keyless point-in-time share counts exist before 2009.
- **Small (variant T4):** size below the median size of all priced spin-offs whose day 20 fell in the 1,095 calendar
  days before this one's day 20 (at least 10 such; spin-offs with fewer earlier ones are left out of T4).
- **Returns:** price returns from Nasdaq's split-adjusted closes for the spin-offs, the random stocks and the
  benchmarks in T1-T4 alike (Nasdaq gives dividends only for Nasdaq-listed stocks, so leaving them out of every side
  keeps it like for like; SPY yields about 1.5-2% a year, IWM about 1-1.5%, which is reported). T5 (the ETFs) uses
  total returns if Nasdaq serves all four ETFs' dividends, else price returns.

**Data fixes (fixed now; applied the same way to every stock and reported):** a single-day move of 10x or more up or
down ends the earlier part of a series (a bad stitch); a close more than 50% away from both neighbouring closes while
those two are within 10% of each other is a bad print and is replaced by the close before; a held day where a stock
falls more than 20% and more than 20 points below SPY, with an 8-K item 2.01 (a completed disposition) from the same
filer within 3 trading days, is an unadjusted spin-off or distribution of its own and gets a return of 0 (Nasdaq
does not adjust all of these: earnprem Amendment 5). A missing close is filled from the last close for at most 5
trading days.

## 5. Costs (fixed now), per side

- **Commission: $0** (Schwab, TD Ameritrade, E*Trade and Fidelity dropped online stock commissions to $0 in Oct
  2019; before that about $5-10 a trade, which the $2,000 section discusses).
- **Half-spread by size** (median daily dollar volume of the 20 trading days ending at the trade day): $100M or more:
  0.05%; $20-100M: 0.10%; $5-20M: 0.20%; $1-5M: 0.40%; below $1M: 0.80%. Plus **0.05% slippage**. The whole cost
  doubles on a day the stock moved more than 4% close to close, and always on day 1 (no prior close; first-day
  spreads are wide). Sources for the scale: Corwin & Schultz (2012, Journal of Finance), whose high-low spread
  estimates run from well under 0.5% for large stocks to 1-3% for the smallest; the earlier round 8 studies'
  0.05-0.20% schedule for large stocks.
- Holding SPY, IWM, IJH or CSD as a benchmark is free. **Stress check (no verdict):** every stock cost doubled.
- Taxes and currency conversion are not modelled (discussed in plain words).

## 6. The tests (k = 5), all long only

| # | What | Entry | Hold |
|---|---|---|---|
| T1 (headline) | every priced spin-off | close of day 20 | 12 months (252 trading days) |
| T2 | every priced spin-off | close of day 1 | 12 months |
| T3 | every priced spin-off | close of day 20 | 24 months (504 trading days) |
| T4 | small spin-offs only (size below the trailing median, section 4) | close of day 20 | 12 months |
| T5 | the spin-off ETF CSD, held | | the scored months |

Context only (no verdict): 6-month holds from day 20; the average path; costs doubled; 3- and 12-month blocks.
Not tested: the parents (buying the parent too). The parent's ticker is only in the filings' text, which this network
cannot read (www.sec.gov refuses the generic client), so there is no keyless way to match ~500 parents reliably.

**The monthly portfolio (calendar time; overlapping holds are tested this way, not per trade).** Each calendar month,
every position open at any time in the month is in the portfolio with an equal weight. A position's month return is
its close at the month's end (or its exit) over its close at the previous month's end (or its entry), less the entry
cost in its first month and the exit cost in its last. The benchmark's month return is computed over exactly the same
days for each position and averaged the same way. **Excess** = portfolio minus benchmark, month by month. Months with
no open position are left out of the test series (counted). T5: CSD's monthly return minus SPY's (and IWM's).

## 7. Nulls

1. **SPY and IWM** over the same days (the benchmarks in the bar); IJH reported.
2. **Random stocks of similar size, same days (the uncentred null):** 1,000 null portfolios per test (T1-T4). In each,
   every position is replaced by a stock drawn at random (seed 20261201) from the 20 pool stocks nearest in log size
   on the entry day (size measured the same way over the 20 trading days ending at entry), among pool stocks with a
   close on the entry day, at least 252 trading days of history before it, not on the spin-off list. Same entry and
   exit days, same cost rule (by the drawn stock's own size and moves), same monthly weighting. Listing age cannot be
   matched: a spin-off at day 20 is 20 days old, and only IPOs are that young (with their own known drift).
   Pool stocks are today's survivors, as are almost all priced spin-offs.

## 8. The time split and the bar

- **Fit events:** listing proxy from Jan 1, 2005 up to the split date; **scored events:** from the split date to
  Nov 30, 2026. **The split date** is the Jan 1 nearest to the point where two thirds of the listed events (after
  rules 1-6 and 8, priced or not, proxy on or after Jan 1, 2005) have been reached in date order. It is computed from
  the event list before any price is downloaded and committed with the list.
- The fit events are used to check the code and the data, to show the average path, and to report every variant
  there; **nothing in the rules is tuned** (every parameter is fixed above). The scored events are run once, after a
  commit that freezes the code and any data fixes (`frozen.json`).
- **Scored months:** from the first scored entry's month to Nov 2026 (Nov 2026 partial). T5 is scored on the same
  calendar months.
- **P against a benchmark:** moving-block bootstrap of the monthly excess series (blocks of 6 months, drawn with
  replacement to the same length, 10,000 resamples, seed 20261201). P = the share of resamples whose mean excess is 0
  or below. **The uncentred position** is reported next to it: the series is demeaned, resampled the same way, and
  P_u = the share of resamples whose mean is at least the observed mean. The bar uses the larger of the two.
- **P against the random null (uncentred):** P = (1 + the number of null portfolios whose mean monthly net return is at
  least the test's) / 1,001.
- **A test passes** (T1-T4) if on the scored events its mean monthly excess is above zero against SPY and against IWM,
  each with P < 0.05 / 5 = **0.01**, and its P against the random null is below **0.01**. T5 passes if CSD's mean
  monthly excess over SPY and over IWM each have P < 0.01. If none passes, the answer is no.

## 9. What gets reported

1. The event list: candidates and each rule's drops; events by year; coverage (how many have prices) by year; end
   states of the unpriced ones (bankrupt, acquired, other, still filing) and how soon they ended; which way the
   missing ones likely bias the result, from those counts.
2. The average path on the fit events first: from the day-1 close to days 20, 63, 126, 252, 504, minus SPY and IWM
   over the same days (mean, median, share ahead), and day 1's open-to-close move where Nasdaq gives an open.
3. Every variant on the fit events, then T1-T5 on the scored events once: trades, average and median net return a
   trade (positions with a full hold), the share beating SPY, the monthly excess and its P (centred and uncentred),
   P against the random null, worst drawdown of the monthly portfolio, open positions (mean, most), trades a year.
4. Dollars: $2,000 at the start of the scored months in (a) the monthly portfolio (no open position: T-bills), (b) a
   buy-and-hold account: each new spin-off gets the account's value divided by the fit period's average number of
   open positions (or the cash left), cash earns T-bills, nothing is rebalanced. How many stocks a $2,000 account
   holds and the dollars per stock (fractional shares or not).
5. Comparisons over the scored months: T-bills, SPY, IWM, IJH, CSD, BTC, SOL staked (~5% a year on top of SOL's price)
   and the memecoin rule (about -5% a trade, from the brief).
6. Taxes in plain words (a spin-off itself can be taxable for some holders; no country assumed), and what it takes in
   practice with $700-$2,000.
7. **Checks before any return** (`checks.json`): the matching (series start vs the listing proxy), data fixes found,
   single-day moves beyond +-50% in held windows (by price only), duplicate tickers.
8. **A self-test before scoring:** on the fit-period layout, the code must find a planted edge (+1% a month added to
   every spin-off position) and must not pass when the "spin-offs" are random pool stocks (false-pass rate over 100
   such runs, at the 0.01 bar).
9. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~03:50 | **1. Rule 1 tightened: an information statement.** Reviewing the kept filers' names (no prices) showed that rules 1-6 also keep companies that are not spin-offs but registered on an exchange with a Form 10 that mentions a spin-off somewhere (uplistings, IPO companies, redomiciles, banks; e.g. General Motors 2010, LPL Financial, ServisFirst, Mirati, Limoneira). A spin-off's Form 10 carries the information statement sent to the parent's holders. **New rule 1b:** at least one of the filer's Form 10 filings (same accession number) must contain both a spin-off word and the phrase "information statement" (a second full-text query, `"information statement"`, same forms and dates). This drops 60 of the 380 events (nearly all clearly not spin-offs), leaving 320 from 2005 on. The split rule gives the same split date (Jan 1, 2019): 219 fit events, 101 scored. Known real spin-offs lost to rule 2 (a reused filer number with old reports: Ticketmaster 2008, Virtus 2008, Lands' End 2014) stay lost: no rule change for them. | Yes: no spin-off price had been downloaded (only SPY, IWM, IJH and CSD, whose series were not looked at beyond their first and last dates, and the screener list). |
| Dec 1 ~03:50 | **2. Matching also tries OTC tickers; the self-test plants on pool stocks.** Rule 7 also tries a filer's current ticker when EDGAR shows it quoted over the counter (a spin-off that later fell from its exchange), under the same date window; this lowers survivorship bias. The planted self-test (section 9.8) puts random size-matched pool stocks in the T1 positions' slots and adds +1% a month to them (rather than to the real spin-offs), so the planted and the no-edge runs use the same kind of stock. | Yes: no spin-off price had been downloaded. |
| Dec 1 ~04:05 | **3. Day 1 skips when-issued trading.** Nasdaq's series for a new spin-off start with its when-issued trading (1-3 weeks before the distribution) under the regular symbol: for 13 well-known spin-offs (Ameriprise, Live Nation, Western Union, Tyco Electronics, Philip Morris Intl, AbbVie, PayPal, HPE, Fortive, Kyndryl, GE HealthCare, Solventum, Sandisk) the series began 4-15 trading days before regular-way trading. So rule 7's "day 1 = the series start" would put a day-20 entry inside the forced-selling weeks. **New day 1** (`match.py`, `regular_way_day1`): (a) the first series day after the event date of the separation 8-K (the filer's first 8-K filed within 120 days of the series start with item 5.02 and item 1.01 or 5.03), if that date is 5 days before to 45 days after the series start (150 of 176 matched); else (b) the first of the series' first 25 trading days whose volume is at least half the largest volume of those 25 days (26). Against the regular-way dates known from memory for 22 spin-offs, the rule is exact for 12 and within 1-3 trading days for 9; one (Babcock & Wilcox Enterprises 2015) lands 5 trading days early. The match window (series start vs listing proxy) is unchanged; 176 of 320 events are matched (96 of 219 fit, 80 of 101 scored). | Yes: only filing dates and the first 25 days' volumes of these series were looked at; no close, return or path was read. |
| Dec 1 ~04:15 | **4. The own-distribution fix ignores the spin-off's own separation 8-K.** The planned check (section 9.7) showed the rule "a >20% fall with an item 2.01 8-K within 3 trading days gets a return of 0" firing on the first days after listing (Clearwater Paper Dec 2008, Red Violet, Korsana 2019, N-able, Orion Office REIT, Net Lease Office Properties), where the 8-K is the spin-off's own separation filing and the fall is real forced selling. The rule was meant for the stock's later spin-offs of its own. Now only item 2.01 8-Ks dated more than 30 trading days after day 1 count. This can only lower spin-off returns (real falls are no longer erased). | Partly: the dates of these falls (the planned price-only check over all events) and the fit events' T1 result (a code test: +1.24% a month over SPY, P 0.027) had been seen; no scored-event return had been computed. |
| Dec 1 ~05:30 | **5. Frozen (no rule change).** Before freezing, the fit events were run (`fit_results.json`), the self-test passed (`selftest.json`), and `dryrun.py` ran the whole scoring script on the fit years cut at the split date (fit events in the "scored" role), which found and fixed one crash (a reused variable name) and made the SOL line skip a start before SOL's first day. `frozen.json` holds the digests of the code and lists; nothing was tuned. | Yes for the scored events: none of their returns had been computed. |
