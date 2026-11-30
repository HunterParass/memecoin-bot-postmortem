# Buying stocks that are joining the S&P 500: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** When S&P Dow Jones Indices announces (in the evening) that a stock will join the S&P 500, index funds
must buy it at the close before the change takes effect. Does buying it at the next open or close and selling at or
after that index-fund close beat (a) holding SPY on the same days and (b) a random stock of the same size and sector
on the same days, after costs, on events not used to choose the rule (2015 - Nov 2026)? Is there a reversal after
the effective date (added stocks falling back; deleted stocks rebounding)? Has the effect shrunk since it was
published (Shleifer 1986; Harris and Gurel 1986)?

Written at about 19:30 UTC on Nov 30, 2026, before any price was downloaded. Seen so far, event metadata only (no
price, volume or return): Wikipedia's "Historical components of the S&P 500" change table (414 rows; sparse before
2007: 29 rows 1976-2006, 115 rows 2007-2014, 270 rows 2015-2026), its references (most 2015+ rows cite an S&P press
release whose URL or date gives the announcement date; 2007-2014 rows cite S&P releases or news stories), the
current S&P 500, 400 and 600 member lists (with GICS sectors) and the S&P 400 change table (2012-2026); the
fja05680/sp500 daily membership file on GitHub (1996-01-02 to 2026-08-18; about 15-55 additions a year); probes:
Yahoo's chart API answers (status only), S&P's own site and press site refuse this network (403), Stooq resets the
connection, the Wayback Machine holds copies of S&P's press releases. Anything changed later goes in the Amendments
table at the end, with the time and whether it was decided before any of its data was read.

Long only, one position at a time, as a beginner would. Nothing is built or traded.

## 1. Events (the dates, fixed now)

- **Source 1, with announcement dates: Wikipedia's change table** (`Historical_components_of_the_S%26P_500`, raw
  wikitext). Each row: effective date E, added ticker and name, removed ticker and name, reason, references.
- **Announcement date A** (never invented): (1) the date in an S&P press-release URL (`.../announcements/YYYYMMDD-`
  on spglobal.com / spindices.com, `press.spglobal.com/YYYY-MM-DD-`); else (2) the `date=` of the row's citation (an
  S&P release on spice-indices.com / standardandpoors.com / PR Newswire, or a news story). Valid only if
  0 <= E - A <= 45 calendar days; otherwise A is "missing". Each A is tagged "press" (an S&P release) or "news".
  Rows without a valid A are counted by year and used only where no A is needed (deletions, effective-day paths).
- **Timing.** S&P announces after the US close (about 5:15 pm New York time). So A is treated as known after A's
  close; **T1 = the first trading day after A** is the first day one can trade. (A news story dated the morning
  after a release makes T1 a day late: that can only shrink the measured effect; the "press only" sensitivity shows
  it.)
- **D0, the index-fund trade day** (index funds trade at its close; the change is "effective prior to the open" of
  the next day). By default D0 = the last trading day before E. Because Wikipedia sometimes lists the last day in
  (or out of) the index instead, D0 = the trading day with the highest volume among the trading days from 3 before
  to 2 after E (E itself if a trading day, else the next one), counting only days after A. Volume is mechanism data
  and the date was public at announcement, so this only repairs the listing. **Identity check:** volume on D0 must be
  at least 3 times the median daily volume of the 60 trading days ending 11 trading days before E; an event failing
  it (wrong company behind a reused ticker, a ticker change, a wrong date) is dropped and counted. The offsets of D0
  from E are reported.
- **Source 2, effective dates only: fja05680/sp500** (`S&P 500 Historical Components & Changes (Updated).csv`, daily
  membership from 1996). A ticker's first day in a run of membership is its E (addition), the first day after its
  last day is its E (deletion). Used for 1996-2006 (descriptive paths) and for deletions in every year. Rows that are
  the same event as a Wikipedia row (same ticker, E within 10 calendar days) are merged and Wikipedia's dates kept.
  Ticker renames show up as an add and a delete on the same day; the identity check (no index volume spike) drops
  them.
- **Excluded additions:** spin-offs and new share classes (the added stock has fewer than 60 trading days of history
  before A); additions without a valid A (from the A-based rules); additions where T1 is after D0 (no time to trade).
- **Yahoo tickers.** The Wikipedia link of the added company is matched to the current S&P 500/400/600 lists to get
  today's ticker (renames such as FB to META); otherwise the historical ticker is tried. `.` becomes `-` (BRK.B).
  The Yahoo name (chart meta) is compared with the Wikipedia name and reported; the volume check decides.

## 2. Prices and other data (public, keyless, about one request a second or slower, User-Agent "research-script/1.0")

| What | Source |
|---|---|
| Daily open, high, low, close (split-adjusted), adjusted close, volume for every event stock, every pool stock (current S&P 500, 400 and 600 members), SPY; BTC-USD and SOL-USD (context) | Yahoo chart API `query1/2.finance.yahoo.com/v8/finance/chart/<T>?period1=<1995-06-01>&period2=<now>&interval=1d&events=div,split` |
| Second price source (check only) for SPY and about 20 event stocks | Stooq if it answers; else stockanalysis.com's public history API |
| Press releases, a sample of about 30 (cross-check of A and E) | Wayback Machine copies of the S&P release URLs cited by Wikipedia (`archive.org/wayback/available`, then the snapshot), text by `pdftotext` |

Raw files go to `.../scratchpad/r8indexadds/<source>/` (one new, empty folder per source; Yahoo files gzipped),
never the repo; deleted at the end. Last complete trading day: **Fri Nov 27, 2026**.

**Returns.** Total return with dividends: adjusted close ratios; an adjusted open = open x adjusted close / close
on that day. An event whose stock lacks a usable open (missing or 0) is dropped from the open-entry rules only.
Checks (to `checks.json`, before any rule is computed on the scored events): bars per stock, missing opens, daily
moves above 50% (listed), Yahoo against the second source for the overlap, SPY's total return against the second
source, the press-release sample against Wikipedia (A, E and D0).

**Survivorship.** Yahoo keeps only stocks that still trade (or recently did), so added companies later bought out
and deleted companies later delisted are missing. The count missing is reported by year and type, and what it can
bias is stated (deletions most: the ones that later failed are the ones missing).

## 3. The rules tested (k = 5, fixed now)

| # | Name | Events | Buy | Sell |
|---|---|---|---|---|
| 1 | **ADD-OPEN-D0** | additions with A | T1 open | D0 close (into the index funds' buying) |
| 2 | **ADD-CLOSE-D0** | additions with A, T1 before D0 | T1 close | D0 close |
| 3 | **ADD-OPEN-D5** | additions with A | T1 open | close 5 trading days after D0 |
| 4 | **ADD-OPEN-D20** | additions with A | T1 open | close 20 trading days after D0 |
| 5 | **DEL-REBOUND** | deletions whose stock keeps trading (reason not an acquisition, merger or spin-off where Wikipedia gives one), any source | D0 close (a market-on-close order, the same auction where index funds sell) | close 20 trading days after D0 |

Exit days after Nov 27, 2026 drop the event from that rule (counted).

**Descriptive, no verdict (cannot pass):** the same rules split into additions moving up from the S&P 400 (the added
ticker or company is listed as removed from the S&P 400 within 30 calendar days of E in Wikipedia's S&P 400 change
table; 2012 on) vs all others, and recent listings (fewer than 3 years of Yahoo history at A); "press only" dates;
buying added stocks after inclusion (D0 close to D0+5/+20/+60: the reversal); deletions bought at the D0+1 close;
costs doubled; block lengths 1 and 6 months; including the events that failed the identity check where the Yahoo
name matches.

## 4. Costs (fixed now)

Per side, by the stock's median daily dollar volume (close x volume) over the 60 trading days ending at A
(additions) or ending 11 trading days before E (deletions; also additions without A):

| Median dollar volume | Cost a side |
|---|---|
| $500M a day or more | 0.05% |
| $100M - $500M | 0.10% |
| under $100M | 0.20% |

Plus **0.10% slippage on any trade at the open** (wider spreads and a fast-moving price on a news morning). Closing
trades use the closing auction (no extra). Round trip: 0.10% to 0.50%. Doubled in a sensitivity.

## 5. Nulls (the same days)

- **SPY:** SPY's total return from the same entry (open or close of the same day) to the same exit close, **with no
  cost** (the alternative is simply holding SPY). Rule edge = rule net return - SPY gross return.
- **A random stock of the same size and sector:** the pool is every stock with Yahoo data in the current S&P 500,
  400 and 600 lists plus every event stock. For an event: pool stocks of the same GICS sector (current Wikipedia
  sectors; an event stock with no known sector is matched on size alone), with prices over the whole window and the
  60 trading days before it, and not themselves an S&P 500 addition or deletion within 60 trading days of the
  window; the **10 nearest in log median dollar volume** (same 60-day measure). The null return is the average of
  the 10 over the same entry and exit (what a random pick among them gives on average), **charged the event's own
  costs**. Rule edge = rule net - null net. (The pool is today's index members, so it carries survivorship too, as
  the event stocks do; stated.)

## 6. Time split and the bar (fixed now)

- **Fit ("before") events:** A (additions) or D0 (deletions) up to Dec 31, 2014. `train.py` computes them only (it
  cuts every price series at Apr 30, 2015). Nothing is tuned (the five rules are fixed above from the literature);
  the fit period checks the pipeline and gives the "before" numbers. Any fix it forces goes in the Amendments table,
  then `frozen.json` is committed, then the score is run **once**.
- **Scored events:** A or D0 from Jan 1, 2015 to Nov 27, 2026.
- **The bar (each rule, scored events): passes only if** its net mean is above 0, **and** beats SPY, **and** beats
  the random stock, both with **P < 0.05 / 5 = 0.01**, one-sided.
- **P:** circular block bootstrap over calendar months (the months Jan 2015 - Nov 2026, each carrying the events
  whose entry falls in it; blocks of 3 months; 10,000 resamples; seed 20261130). Statistic: mean edge per event over
  the resampled events. Centred on the observed mean: P = (1 + #{m* - m >= m}) / 10,001.
- **By decade/era (descriptive):** 1996-1999, 2000-2006 (effective-date paths only: no A), 2007-2014, 2015-2019,
  2020-2026.

## 7. What gets reported (RESULTS.md and TABLES.md)

1. **The average path** from the last close before the announcement to 60 trading days after D0, by era: raw, minus
   SPY and minus the random stock, at A close (0), T1 open, T1 close, D0 close, D0+1, +5, +20, +60 (additions);
   D0-5 to D0+60 for every era including 1996-2006 (additions and deletions).
2. **Each rule's net results**, fit and scored: events, mean, median, share of winners, mean edge over SPY and over
   the random stock, P values, the worst trade, events a year.
3. **Dollars on $2,000, one event at a time:** events in date order; an event whose entry falls while money is in
   a trade is skipped; events with the same entry day share the money equally; cash earns nothing between trades.
   Against $2,000 in SPY held over the same span, BTC and SOL (SOL from 2020), staking SOL (~5% a year, from the
   brief) and the memecoin rule (about -5% a trade, from the brief; no bot data is opened).
4. Survivorship counts, date checks, and the literature's numbers for the decades before this data (cited, marked
   as from the papers).
5. If a rule passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## 8. Order of work and commits

1. This plan (commit, before any price download). 2. Downloads; `events.py` (event table, no prices) and
`checks.py`. 3. `train.py` on fit events; amendments if needed; `frozen.json` (commit). 4. `score.py` once,
`report.py` (TABLES.md), RESULTS.md (commit).

**Known before starting, from general knowledge (not from this data):** the inclusion effect was a few percent on
the announcement day in the 1980s-90s and has been reported near zero in the 2010s (Greenwood and Sammon 2022);
Tesla rose a lot between its Nov 2020 announcement and its Dec 2020 inclusion and fell back after; deleted stocks
have been reported to rebound after deletion (e.g. Chen, Noronha and Singal 2004). The "The answer" sections of
rounds 5 to 8 were read (no tested rule beat holding SPY after costs).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 19:45 | The Wayback Machine's snapshot host (web.archive.org) resets every connection from this network (its lookup API answers, the files don't). The press-release cross-check uses **PR Newswire's copies of S&P DJI's releases** instead (S&P DJI posts them there, with the New York date and time): every S&P 500 change release in its S&P DJI listing (date, time, title), and the "effective prior to the open" date read from 30 of them spread over time. The release times also test the "announced after the close" assumption. | Yes: no release had been read. |
| Nov 30, 19:45 | The average path's effective-date version starts from the close **10** trading days before D0 (the plan's table said "D0-5 to D0+60"); D0-5 is kept as a point. Reason: in 1996-2006 S&P announced about 5 trading days ahead, so a D0-5 base would cut part of the run-up off. | Yes: no price had been read. |
| Nov 30, 19:45 | Deletions bought at the D0+1 close (a descriptive variant) are held to D0+21 (20 trading days, as rule 5). Descriptive additions to the reversal question: deletions held D0 to D0+5 and D0 to D0+60. No verdict. | Yes. |
| Nov 30, 19:50 | **Timing of T1 from PR Newswire.** PR Newswire's S&P DJI listing (Jul 2012 - Nov 2026, 301 index-change releases) shows S&P DJI's index releases went out at about 5:30-6:45 am New York time in 2012-2016 (and about half of 2018), and at about 5:45-7:30 pm from 2017. So "announced after the close" would make T1 a day late in those morning years. New rule: where a PR Newswire release matches an addition (dated within 3 days of A, or within 45 days before E when Wikipedia gives no A; the company's first distinctive name word or its ticker in the title or summary), A = the release date and **T1 = that day if released before 9:30 am, else the next trading day**. Unmatched additions (mostly 2006-2011) keep the plan's rule. The base "A close" is always the close before T1. 5 additions without a Wikipedia A get one from PR Newswire (tagged "prn"). A "PR Newswire-timed only" split is added to the descriptive splits. | Yes: no price had been read (only release dates, times and titles). |
| Nov 30, 19:54 | **Yahoo throttles this network** (HTTP 429; 3-25 tickers a minute, falling as other jobs share the route), so the 2,102 tickers are fetched in priority order (`priority.py`): (1) SPY, BTC, SOL; (2) additions with an announcement date; (3) Wikipedia's deletions; (4) today's S&P 500 and 400 members; (5) events only in the fja05680 file; (6) today's S&P 600 members. Alphabetical inside a category. If the download cannot finish by about 23:30 UTC, it stops there and the rest is dropped and counted; the random-stock pool is then every downloaded stock with a known sector (event stocks included, as planned), and the size gap of the matches is reported. | Yes: 260 tickers were saved by then, none had been read. |
| Nov 30, 20:28 | Yahoo slowed to 1-2 tickers a minute, so the order was refined: after the additions, first Wikipedia's deletions that are not takeovers (the only ones rule 5 can use), then today's S&P 500 members, then the S&P 400, then the takeover deletions, then the fja-only events, then the S&P 600. Requests paced at one per 5 seconds or slower. The 23:30 UTC cut-off stands. | Yes: no price had been read. |
| Nov 30, 20:50 | **The first announcement, not a follow-up.** Wikipedia sometimes cites a later release (Tesla: the Dec 11, 2020 release with the details, not the Nov 16 announcement that it would join). A is the announcement date by definition (section 1), so the PR Newswire search now also looks back to 45 days before E for an earlier release whose title names the company and says it joins (or is added to) the S&P 500; the earliest wins. It changed 5 additions: Delta Air Lines (Sep 10 to Sep 6, 2013), Michael Kors (Nov 13 to Oct 28, 2013), Essex Property Trust (Apr 2 to Mar 26, 2014), Tesla (Dec 11 to Nov 16, 2020), Kenvue (Aug 21 to Aug 9, 2023). Honesty note: I noticed the problem on Tesla, whose big run-up before inclusion I know from general knowledge; the fix is generic and follows the plan's own definition. | Yes for this data: no price had been read. |
| Nov 30, 21:03 | **Identity fixes found while checking the fit period** (`train.py` was run once on the data downloaded by 21:02 to test the pipeline; its fit numbers were seen). Two events passed the volume check with the wrong company behind the ticker: Amoco's 1998 deletion (Yahoo's AN is AutoNation) and the fja-only "CNC" deletion of Jul 2002 (Conseco; Yahoo's CNC is Centene, listed Dec 2001); and MasterBrand's addition mapped to its parent Fortune Brands. Fixes: (1) `identity_review.csv` lists every event that passed but whose Yahoo name differs from Wikipedia's, with a keep (a rename of the same company) or drop decision made from company histories, not returns; (2) a deletion found only in the fja file needs Yahoo history starting at least 250 trading days before E. The list is re-checked on the final download before scoring. The fit numbers are recomputed on the final data. | No for the fit events (their returns had been seen); yes for the scored events (none read). |
| Nov 30, 21:25 | **Download cut-off brought forward to 22:00 UTC.** Yahoo now serves this network under one ticker a minute (one took 14 minutes of retries), so the rest of the list (about 230 S&P 500, 290 S&P 400, 400 S&P 600 members and the fja-only events) cannot arrive tonight. The download stops at 22:00 (or earlier if Wikipedia's non-takeover deletions, the last category rule 5 needs, are done). The random-stock pool is then the downloaded stocks with a known sector: 458 at 21:25 (268 of today's S&P 500, 69 of the S&P 400, 121 of the S&P 600, plus event stocks), thin in utilities (12), communication services (16), energy (18) and consumer staples (19); the size gap of the matches is reported. The 1996-2006 era has few events with prices (most of its tickers were in the fja-only category). | Yes: no scored return had been read. |
| Nov 30, 22:00 | **Final data state, frozen before scoring.** The download was stopped at 22:00: 635 tickers asked, 496 saved (the rest 404 or not reached). `checks.py` and `train.py` re-run on it. The identity review was re-checked on the final download: no new name mismatches; one more drop, an fja-only "addition" of EchoStar in Jun 2026 that is its ticker change (SATS to ECHO) after its Mar 2026 addition. `frozen.json` then committed. | Yes for the scored events. |
| Nov 30, 22:03 | **The scoring run crashed and was re-run once.** At 22:02 `score.py` computed and printed the five tested rules and three descriptive ones, then stopped in the by-era loop: an era's last deletion had its D0+1 entry in the next month, outside the bootstrap's month range. Fix: the month range widens to cover every entry (`month_bootstrap`). Re-run at 22:03 with nothing else changed; the five tested rules' numbers are identical to the crashed run's. | No: the tested rules' scored numbers had been printed (none passed); the fix cannot change them. |
| Nov 30, 22:06 | After the scoring run, `extra.py` adds descriptive numbers only (no test, no verdict): the overnight jump (close before the news to the first tradable open) and the move from that open to D0, by year and for S&P 400 movers against the rest, from `paths.csv`. | No: written after the results were seen; descriptive only. |
