# Buying after an activist's Schedule 13D: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** When an investor crosses 5% of a US company with intent to influence it, it must file a Schedule 13D
on EDGAR. Does buying the company's stock at the first close after a public **initial** Schedule 13D (not an
amendment) and holding it 6 or 12 months beat (a) holding SPY and (b) random stocks of similar size bought and sold on
the same days, after costs, on filings not used to look at the data first? Two universes, fixed here: **ACT**,
filings by a fixed list of activist investors (named below from public sources before any price), and **ALL**,
initial 13Ds by any filer.

Background: Brav, Jiang, Partnoy & Thomas (2008, Journal of Finance, "Hedge Fund Activism, Corporate Governance,
and Firm Performance") found about +7% above the market in the 40 days around a hedge fund's 13D (2001-2006) and no
reversal over the next year; Bebchuk, Brav & Jiang (2015, Columbia Law Review, "The Long-Term Effects of Hedge Fund
Activism") found no reversal over five years. Greenwood & Schor (2009, Journal of Financial Economics, "Investor
activism and takeovers") found the long-run gains concentrated in targets that were later taken over.

Written at about 03:30-04:00 UTC on Dec 1, 2026 (the commit time is the record), before any price history was downloaded
and before any return was computed. Seen so far (formats, counts and metadata only, no price of any 13D target, no
return): EDGAR full-text search for forms "SC 13D" (and "SCHEDULE 13D", the structured form used since Dec 2024)
returns initial filings and amendments, ~400-750 documents a month, each hit with the filing date, the form, two CIKs
and names (the subject company first, then the filing person; checked on 15 Starboard filings and ~30 others), the
subject's current ticker(s) in the name when it has one, SIC and states; the full download of these hits for
2004 - Nov 2026 (metadata only; counts by year in `fts_counts.json`); the entity-name suggestions endpoint; Nasdaq's chart endpoint
for one stock (BCO: row count and first/last date only, 2000 to Nov 2026, with open/high/low/close/volume fields);
Yahoo's chart endpoint for three delisted tickers (SPLS and BLOX now belong to other securities, MCRL is "not
found": Yahoo keeps no history of delisted names, counts only); the Treasury's daily bill rates CSV (header and row
count); Wikipedia's "Shareholder activism" article as of Dec 26, 2018 (revision 875486095) and Dec 21, 2016
(revision 756090840), and the Dec 2018 articles of five people on its list; the Wayback Machine is blocked from this
network; one EDGAR submissions file (Starboard's, for the time-zone check in 3d); the filer names each activist
pattern matches, with counts (`act_matches.csv`), which led to three pattern fixes before this plan was committed
(Icahn's pattern caught "Icahn School of Medicine"; ValueAct files as "VA Partners"; Steel Partners also as "SPH
Manager"). Two rows of the earlier IPO study's committed screener file (`../ipos/pool.csv`, its
header check) showed today's price of two large stocks; nothing else about prices. Anything changed later goes in
the Amendments table at the end, with the time and whether it was decided before any of its data was read.

Long only, as a beginner would. Nothing is built or traded.

## 1. Rules for this work

Public, keyless sources only, gently (EDGAR about 1-2 requests a second; Nasdaq at least 2 s apart; Yahoo one
request per symbol, at least 4 s apart, 5-minute wait after any 429), User-Agent "research-script" (no name, email or
contact; never changed to get around a limit). Raw downloads stay in the scratch folder
(`.../scratchpad/r8activist/<source>/`), are never committed and are deleted at the end (so is the parsed filing list,
1.7 MB; the committed `events.csv.gz` keeps the events). Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Span |
|---|---|---|
| Schedule 13D filings (date, form, subject CIK/name/current ticker, filer CIK/name, SIC) | EDGAR full-text search `efts.sec.gov/LATEST/search-index?forms=SC 13D,SCHEDULE 13D&dateRange=custom...`, month by month, all pages | Jan 2004 - Nov 2026 |
| Acceptance time of each filing; the subject's SIC, current tickers and exchanges, and later filings (for end states) | `data.sec.gov/submissions/CIK##########.json` and its older pages | |
| Daily prices: split-adjusted open, close, volume (no dividends) | Nasdaq `api.nasdaq.com/api/quote/<SYM>/chart?assetclass=stocks&fromdate=2004-01-01&todate=2026-11-30` (curl) | 2004 - Nov 2026 |
| The same for 13D targets Nasdaq lacks | Yahoo chart API `query1.finance.yahoo.com/v8/finance/chart/<SYM>` (split-adjusted close, volume; US symbols only, currency USD) | |
| Null pool: today's US-listed common stocks | The IPO study's committed Nasdaq screener file `../ipos/pool.csv` (Nov 30, 2026: 5,175 stocks, funds, SPACs, warrants, units and preferreds already removed) plus every priced 13D target | |
| SPY (benchmark), price only; SPY's cash dividends (stricter check) | Nasdaq chart (assetclass=etf) and `api.nasdaq.com/api/quote/SPY/dividends` | |
| T-bills (idle cash in the $2,000 account) | US Treasury daily bill rates CSV (`home.treasury.gov/.../daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates`), 13-week coupon equivalent | |
| BTC, SOL (comparison only) | Coinbase Exchange public daily candles | |

**Prices are price-only (no dividends) for every stock, the null stocks and SPY alike**, because Nasdaq's chart has
no dividends. Against the random null this cancels on average; against SPY it slightly favours the targets (SPY
yields ~1.5-2% a year, small targets usually less). So the SPY test is also run with SPY's dividends added (SPY
total return), as a stricter check that is part of the bar (section 7).

**Survivorship (unavoidable here, measured).** Nasdaq and Yahoo keep only symbols that trade today; the SEC's
current tickers (in the search hits) exist only for companies that still file. A target taken over, bankrupt or
delisted since has no price and drops out. For 13D targets this matters a lot: many are later taken over (at a
premium), so the priced sample under-represents the winners Greenwood & Schor found, and also the failures. Both nulls
are drawn from the same "still listed today" universe, so the comparison with random stocks is the fairer one; the
SPY comparison is biased by survivorship in an unknown direction. Reported: the share of events with prices, by
year and universe, and the **end states** of unpriced events from EDGAR (all unpriced ACT events and 300 random
unpriced ALL events, seed below): acquired (after the 13D, the subject filed DEFM14A, DEFM14C, PREM14A, SC 14D9 or
SC 13E3, or someone filed SC TO-T on it), bankrupt (8-K item 1.03), other delisting or deregistration (Form 25,
25-NSE, 15-12B, 15-12G, 15-15D), still filing in 2026, or unknown, in that order.

## 3. Events (from filings only; no price is used to define an event)

**3a. Initial filings.** Form "SC 13D" or "SCHEDULE 13D" (amendments "/A" dropped), filed 2005-01-01 to
2026-11-30. Subject = the first CIK of the hit, filer = the second. Dropped (counted): the filer is the subject itself;
the subject is a fund or shell: SIC 6722, 6726, 6770 or 6221 (from the subject's submissions file, else the hit), or
a name matching `\bFUND\b|\bETF\b|\bETN\b|INCOME SHARES|MUNICIPAL|ACQUISITION CORP|BLANK CHECK`; no current US
ticker in the hit or the submissions file (no price possible: counted, end states sampled).

**3b. The activist list (ACT), fixed now** (`activists.csv`: each activist and the regular expression matched
against the filer's name, case-insensitive). Two groups:
- **Group A, a dated public list:** everyone named under "Notable activist investors" in English Wikipedia's
  "Shareholder activism" article as it stood at the end of the fitting years (Dec 21, 2016, revision 756090840) who
  files in the US, with their firms: Carl Icahn, Nelson Peltz (Trian), Bill Ackman (Pershing Square), Daniel Loeb
  (Third Point), Ralph Whitworth (Relational Investors), Kirk Kerkorian (Tracinda), Warren Lichtenstein (Steel
  Partners), T. Boone Pickens (BP Capital), Phillip Goldstein (Bulldog Investors), Guy Wyser-Pratte, D. Kyle
  Cerminara (Fundamental Global); plus the activist funds the same revision names in its text (Icahn Management,
  Santa Monica Partners, CalPERS, Florida's State Board of Administration). Left out: Alexey Navalny, Stephen Mayne,
  Theo Botha, David Webb (not US filers). (The Dec 2018 revision adds Barry Rosenstein of JANA and Isaac Le Maire;
  JANA is in group B.)
- **Group B, prominent US activist hedge funds named by the analyst now** from general public knowledge (press
  coverage and industry reviews of activism) as established activists by 2016: Elliott, Starboard (with its
  predecessor Ramius), JANA, ValueAct, Corvex, Sachem Head, Engaged Capital, Land & Buildings, Marcato, Barington, TCI,
  Cevian, Biglari, Harbinger, Pirate Capital, Clinton Group, Sandell, Legion Partners, Blue Harbour, Lone Star Value,
  Ancora. Those sources could not be re-read here (the web archive is blocked), so this group is a judgement list,
  fixed before any price: it may carry some hindsight about which funds became famous (stated as a limit). As a
  record only, `fetch_wiki.py` checks whether each firm's own Wikipedia article (as of Dec 31, 2016) calls it an
  activist (`wiki_check.csv`; Wikipedia answers this script slowly, so the check may be
  partial); the list does not change with that check.
- GAMCO (it files 13Ds on hundreds of holdings as routine) and Greenlight/Glenview (mostly passive) are not on it.
- Before any price, the distinct filer names each pattern matches are listed (`act_matches.csv`) and patterns that
  catch an unrelated filer are narrowed (an amendment, metadata only).
A filing is ACT if its filer's name matches any pattern. Group A alone is reported as context, not as a variant.

**3c. One event per company.** In each universe, an initial 13D on a subject is an event only if that universe had no
event on the same subject in the previous 365 calendar days (several funds of one group, or a second activist
joining, are not new events).

**3d. Timing.** The filing's acceptance time (EDGAR submissions files) in New York time. EDGAR's
`acceptanceDateTime` carries a "Z" and is UTC: checked on Starboard's last 1,000 filings, most were accepted at
20:00-22:59 UTC (4-7 pm New York, after the close) and those dated the next business day were accepted at 21:00-23:59
UTC (after 5:30 pm New York, when EDGAR moves the date). **Day 0 (entry) = the close of the acceptance day if it was
accepted before 3:30 pm on a trading day; otherwise the close of the next trading day.** No acceptance time: the close
of the first trading day after the filing date (counted). Trading days = SPY's days in Nasdaq's series.

**3e. Eligible trade.** The target has a close on day 0 and at least 40 days with volume in the 63 trading days before
day 0; **size** DV = the median daily dollar volume (close x volume) over those 63 days; **DV at least $1 million**
(a liquidity floor; tiny stocks cost too much to trade). A target's ticker list is tried in order and the first whose
series covers day 0 is used.

**3f. Exit.** At the close H trading days after day 0 (H = 126 for 6 months, 252 for 12 months). If the series ends
earlier (delisted or taken over), at its last close (the end state is looked up in EDGAR and reported). Paths also at
+21 and +63 days (1 and 3 months).

**Data rules (before any return).** A one-day close move beyond 10x up or down ends the earlier part of a series (a bad
stitch); days with a zero or missing close are skipped; Nasdaq's volume is checked to be split-adjusted like its
closes on three known splits (if not, volume is adjusted by Yahoo's split list for the affected symbols); one-day
moves above +-50% are counted. Data checks go to `checks.json`.

## 4. Costs (fixed now)

Per side, by DV on day 0 (estimated half-spread plus 0.05% slippage for a market-on-close order):

| DV (median daily $ volume) | Half-spread | + slippage | Per side |
|---|---|---|---|
| $100 million or more | 0.05% | 0.05% | 0.10% |
| $20-100 million | 0.15% | 0.05% | 0.20% |
| $5-20 million | 0.30% | 0.05% | 0.35% |
| $1-5 million | 0.60% | 0.05% | 0.65% |

The per-side cost doubles on a day the stock moved more than 4% close to close (entry or exit day; 13D days often
do). Commission: $0 (US online brokers since Oct 2019); the practice section discusses fixed commissions on small
orders. The half-spreads follow the size of effective spreads reported for US stocks after decimalisation, from a few
basis points for the largest stocks to about 1% for the smallest (e.g. Corwin & Schultz 2012, Journal of Finance, "A
Simple Way to Estimate Bid-Ask Spreads from Daily High and Low Prices"; Novy-Marx & Velikov 2016, Review of Financial
Studies, "A Taxonomy of Anomalies and Their Trading Costs"). The random null stocks pay costs by the same rule; SPY
is charged nothing. **Stress check (not a variant):** every stock cost doubled. Taxes are not modeled (discussed).

## 5. The variants (k = 5), all long only, fixed now

| # | Universe | Entry | Hold | Targets |
|---|---|---|---|---|
| V1 | ACT | day 0 | 252 trading days (12 months) | all eligible |
| V2 | ACT | day 0 | 126 trading days (6 months) | all eligible |
| V3 | ALL | day 0 | 252 trading days | all eligible |
| V4 | ACT | day 0 | 252 trading days | small: DV below $10 million |
| V5 | ACT | the close 5 trading days after day 0 (after the jump) | 252 trading days | all eligible |

Nothing is fitted. The 1- and 3-month paths, ALL at 6 months, ACT large targets and group A alone are reported as
context with their P values, not as verdicts.

## 6. Nulls

1. **SPY** over exactly the trade's days, no cost (price only; with dividends for the stricter check).
2. **Random stocks of similar size**, for each trade: the pool is every priced stock (screener pool plus priced
   targets) that on the entry day has a close, at least 40 days with volume in the 63 before, and DV at least $1
   million, other than the target itself; the 50 pool stocks nearest in log DV; 20 of them drawn at random; each
   bought and sold on the same days with the same cost rule (its own DV tier); the null leg is their equal-weight
   average. Seed 20261201.
3. **Uncentred position:** 1,000 times, each trade's stock is replaced by one stock drawn at random from its 50
   nearest, the portfolio (section 7) is rebuilt, and its mean monthly excess over SPY computed; reported: the share
   of these random portfolios at least as good as the real one.

## 7. The portfolio, the bar and the time split

**Portfolio (calendar time).** Each trade puts $1 in at its entry close (less the entry cost) and holds it
(buy and hold) to its exit close (less the exit cost). Each day the portfolio's return is the change in the total value
of all open trades (a trade entered that day counts with its entry cost only; trades exiting that day count that
day, with their exit cost). Months compound the days. The null portfolio is built the same way from the trades' null
legs; the SPY portfolio the same way from SPY legs (the same $1 in SPY over each trade's days, no cost), so it earns
SPY's return on days with open trades. A month with no open trade has excess 0. Monthly excess over SPY = the
portfolio's monthly return - SPY's; over the null = the portfolio's - the null portfolio's.

**Time split.** Events with day 0 from 2005-01-03 up to the boundary date B are the **fitting** events; events from B
on are the **scored** events, scored once. B is the first January 1 such that at least two thirds of the initial 13D
filings (section 3a forms, before exclusions) filed from 2005-01-01 to 2025-11-30 come before it, computed from the
filing counts (34,864 initial filings; 64.4% before 2016, 68.4% before 2017): **B = 2017-01-01**. Fitting events:
day 0 in 2005-2016; scored events: day 0 from Jan 3, 2017. B is written to `frozen.json`. Scored trades must have their exit on or before the last price day; 12-month
trades therefore enter by about Nov 2025, 6-month trades by about May 2026. Nothing is chosen on the fitting events:
their results are computed, reported and committed first, then the scored events are run once.

**The bar (each variant, scored events, k = 5 so 0.05 / 5 = 0.01):**
1. the portfolio's mean monthly excess over SPY is above 0 with P < 0.01, **and** the same holds against SPY with
   dividends;
2. its mean monthly excess over the null portfolio is above 0 with P < 0.01;
3. fewer than 1% of the 1,000 random same-size portfolios have a mean monthly excess over SPY at least as high
   (the uncentred position < 0.01).
**P** = the share of 10,000 moving-block bootstrap resamples of the monthly excess series (blocks of 12 months for
12-month holds, 6 for 6-month holds; drawn with replacement to the series' length; seed 20261201) whose mean is 0 or
below. A variant passes only if all three hold. If none passes, the answer is no.

Per-trade figures (mean and median net return, share beating SPY, mean excess over SPY and the null, with a block
bootstrap over entry months) are reported as context; overlapping holds make per-trade P values too optimistic, so
they are not the bar.

## 8. What gets reported

1. **Fitting events first:** filings and events a year, exclusions, coverage (share with prices) and end states; the
   jump around the filing (the gross move above SPY from the close 11 trading days before day 0 to each of days -10
   to +5, and the filing-day jump from the last close before acceptance to day 0); the drift after day 0 (gross and
   net, +1, 3, 6 and 12 months, against SPY and the null); the five rules on fitting events.
2. Then the five rules on scored events, once: trades, trades a year, positions open at once, mean and median net
   return per trade, share beating SPY, mean monthly excess over SPY (price only and with dividends) and over the
   null with P, the uncentred position; the cost stress; the same paths as above.
3. **Money on $2,000:** the portfolio as a growth path (yearly return, worst fall) and a small account: $2,000 in 10
   slots, each signal takes a tenth of the account's current value if a slot is free (same-day signals in filing
   order), idle money in T-bills; how many stocks $2,000 can hold; trades a year.
4. **Comparisons** over the scored years: T-bills, holding SPY, BTC, staking SOL (~5% a year), and the memecoin rule
   (about -5% a trade, a figure given in the brief).
5. Checks: the search's yearly counts, the ACT pattern matches, the acceptance-time zone check, hand checks of 20
   random ACT events against public knowledge (by date and names), price-series coverage, the synthetic self-test.
6. A synthetic self-test before scoring: the code must find a planted drift and must not find one in drift-free data
   (and the false-alarm rate of the monthly bootstrap on overlapping 12-month holds is measured).
7. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~03:58 | **1. Which symbols go to Nasdaq.** Nasdaq's chart answers "200, no rows" for over-the-counter symbols (3 of the first 6 target tickers). So Nasdaq is asked only for SPY, the screener pool and the target tickers in Nasdaq's own stock screener (5,882 symbols); the other 2,674 target tickers go straight to Yahoo (ACT targets first), and screener symbols Nasdaq returns empty also go to Yahoo. Four Nasdaq requests may be in flight at once (a reply takes ~5 s), but starts stay at least 2 s apart. | Yes: only status codes and row counts. |
| Dec 1 ~04:05 | **2. Self-test fake market fixed.** The first self-test run raised a false alarm against SPY in 74% of drift-free fake markets: the fake stocks' log returns had no drift, so their simple returns had a built-in gain over the fake SPY (a property of the fake, not of the scoring code). The fake noise is now centred (minus half its variance); rerun: planted drift found (P = 0 against SPY and the null), false alarms 0% against SPY and 2% against the null at P < 0.01. | Yes: synthetic data only. |
| Dec 1 ~04:33 | **3. A debug run on part of the data.** To test the code, the fitting-period analysis was run once on a partial price panel (1,314 of ~8,500 symbols downloaded by then); one fitting trade was recomputed by hand (entry, costs, SPY, portfolio compounding all matched). Only fitting events (which the plan reports first anyway) were computed; nothing from 2017 on. No rule or number was changed after it. | Fitting events only; scored events not read. |
| Dec 1 ~04:36 | **4. Yahoo series must be an equity.** A few target tickers Yahoo serves now belong to an ETF (Yahoo's instrument type), i.e. the symbol was reused; a Yahoo series is used only if Yahoo calls it an equity quoted in USD. | Yes: only Yahoo's metadata. |
| Dec 1 ~07:12 | **5. SPY's dividends from yearly yields.** Nasdaq has no dividend history for SPY ("not available for non-Nasdaq symbols"), SPDR's file link is gone, and Yahoo answered 429 to every request from ~05:45. So the stricter SPY check adds SPY's dividends as a daily accrual at its approximate yearly yield (1.1-2.2% a year by calendar year; table in `analysis.py`). Decided before the fitting run. | Yes: no return computed with it. |
| Dec 1 ~07:12 | **6. Yahoo coverage is partial.** Yahoo refused nearly every request from ~05:45 (shared rate limit). Done by then: all 127 ACT tickers Nasdaq lacks, and 963 of the other 2,547 (a seeded random order) plus none of the 17 screener symbols Nasdaq returned empty. The rest count as "no series" (mostly over-the-counter stocks; most would fall below the $1 million floor). | Yes: decided before any return. |
| Dec 1 ~07:19 | **7. End states finished after scoring.** The EDGAR histories for the end-state counts (`fates.json`) finished downloading two minutes after the scored run (07:17); they feed no rule or number of the bar. | They feed no rule; counted after scoring. |
| Dec 1 ~07:25 | **8. A survivorship what-if, added after scoring (context, not a result).** For 2017-2025 activist events without prices: those with a merger proxy or tender offer within 12 months credited +25% over SPY, bankruptcies -60%, the rest SPY's return; and the takeover gain needed to break even. Reported in RESULTS.md as a what-if. | No: made after the scored results were seen; context only. |
