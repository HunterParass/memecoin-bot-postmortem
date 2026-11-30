# Post-earnings-announcement drift (PEAD) in S&P 500 stocks: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** After a big earnings surprise, does buying the stock and holding it 5, 20 or 60 trading days beat
SPY, and beat a random stock of the same size and sector bought on the same days, after costs, on years that were
not used to choose the rule (2017 - Nov 2026)? The long-short spread (best minus worst surprises) is shown as
context only. A beginner can't easily short, so only long trades get a verdict.

Background: Ball & Brown (1968) and Bernard & Thomas (1989, 1990) found that stocks keep drifting for weeks in the
direction of an earnings surprise. Chan, Jegadeesh & Lakonishok (1996) and Brandt, Kishore, Santa-Clara &
Venkatachalam (2008) found the same using the stock's own move on the announcement days as the surprise. Recent
work (e.g. Martineau 2022, "Rest in Peace Post-Earnings Announcement Drift") says the drift has mostly gone in large
US stocks.

Written before any price history or filing history was downloaded. Probing which sources answer showed only
formats and counts: EDGAR's submissions file for one company (Apple: its 8-K items and acceptance times, which are
in UTC, e.g. 21:30Z = 4:30 pm New York in winter); Yahoo's chart reply header for AAPL (no price was used, no
return computed); Yahoo has no data for a delisted ticker (LEH); Stooq answers with a JavaScript bot check;
www.sec.gov refuses the generic User-Agent (data.sec.gov and efts.sec.gov accept it); Nasdaq's earnings-surprise
endpoint returns only the last 4 quarters (Apple's last 4 surprises were displayed); the membership lists' sizes
(993 tickers were in the index at some point since 2004; 497 of them are not current members). Anything changed
later goes in the Amendments table at the end, with the time and whether it was decided before any of its data was
read.

## 1. Rules for this work

Public, keyless sources only, about one request a second, User-Agent "research-script" (no name, email or contact).
No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8pead/<source>/`), are never committed, and are deleted at the end. Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Span |
|---|---|---|
| Index membership, point in time | `github.com/fja05680/sp500`, "S&P 500 Historical Components & Changes (Updated).csv": the member tickers on each date (from Clenow's Norgate-based list, updated from Wikipedia), 1996 - 2026-08-18; extended to the data end with Wikipedia's "Historical components of the S&P 500" changes table; plus, for current members, Wikipedia's "List of S&P 500 companies" (its "Date added" and CIK columns) | 2004 - Nov 2026 |
| Ticker -> company (SEC CIK) | Current members: Wikipedia's CIK column. Former members: EDGAR's public entity search (`efts.sec.gov/LATEST/search-index?keysTyped=<TICKER>`), exact ticker match only | |
| Announcement dates and times | EDGAR's submissions files (`data.sec.gov/submissions/CIK##########.json` and its older pages): every form "8-K" (amendments "8-K/A" left out) listing Item 2.02 (Results of Operations), or Item 12 before Aug 23, 2004, with its acceptance time; also the company's SIC code | 2004 - Nov 2026 |
| Prices | Yahoo Finance chart API, daily: adjusted close (dividends and splits) for returns; close x volume for size | 2003 - Nov 27, 2026 |
| SPY (benchmark), ^IRX (13-week T-bill yield: idle cash), BTC-USD and SOL-USD (context only) | Yahoo | |
| Industries | Fama-French 12 industries from the SIC code (Ken French's `Siccodes12.zip`) | |

**Surprise measure (b), EPS against the analyst consensus, is dropped.** Nasdaq's public page has only the last 4
quarters for each stock (its vendor is Zacks); a history of analyst forecasts (I/B/E/S, Zacks) needs a paid account.
Four quarters can't be split into fitting and scored years. The test uses measure (a) only.

**Which companies:**
- A company (one CIK) is a member on a day if its ticker is in the membership list that day, or, for a current
  member, the day is on or after Wikipedia's "Date added" (this keeps current members whose ticker changed, e.g.
  FB -> META).
- Several share classes of one company (GOOGL/GOOG, FOXA/FOX, NWSA/NWS) count once, priced from the ticker with the
  most member days. Yahoo's ticker = the index ticker with "." -> "-".
- A former member's ticker whose current SEC holder shares no name word with the removed company's name in
  Wikipedia's changes table (where it is listed) is treated as a reused ticker and dropped (counted).
- **Survivorship bias that remains (unavoidable here):** Yahoo has no history for most companies that were taken
  over or went bankrupt, so most former members that no longer trade are missing. Companies that changed their SEC
  CIK (e.g. a new holding company) lose the filings made under the old CIK. Both are counted and reported as shares
  of all member-announcements. The bias can go either way (takeovers jump, bankruptcies fall).

**Data checks before any return (written to `checks.json`):** counts per source; announcements per company-year;
the share of filings accepted after 4 pm, before 9:30 am and in between; series with gaps; single-day moves above
+-50% in an S&P 500 member listed and looked at by price only. Data rule fixed now: a single-day move of more than
10x up or down ends the earlier part of that series (a bad stitch of two records); prices before it are dropped.

## 3. Definitions

- **Trading days** = SPY's trading days. A stock's missing day is filled from its last close (at most 5 days);
  a stock with no close for longer is treated as not trading.
- **Announcement day 0.** The 8-K's acceptance time, in New York time. At or after 4:00 pm -> the next trading
  day (an after-close release moves the next day's price). Before 4:00 pm on a trading day -> that day. On a
  non-trading day -> the next trading day.
- **One announcement.** Filings by the same company whose day 0 falls within 5 trading days of the previous one in
  the chain are one announcement (a pre-release and the release, or a release and a corrected filing); first day 0
  = F, last = L. Every Item 2.02 filing counts, including the few that are not quarterly results (monthly sales,
  preliminary results): each is news the market reacts to. How many companies file more than 6 a year is reported.
- **Eligible:** the company is a member on day L; it has closes on days F-2 and L+2; it has at least 40 days of
  volume in the 63 trading days before L+2.
- **The surprise (measure a), the earnings-announcement return (EAR):** the stock's buy-and-hold return from the
  close of day F-2 to the close of day L+1 (days -1 to +1), minus SPY's over the same days.
- **Rolling ranks (known in advance):** an announcement's EAR is ranked against all eligible announcements whose day
  L+1 fell in the 365 calendar days before its own day L+1. At least 400 are needed (so the first tradable
  announcements are in early 2005). Top 10% = at or above the 90th percentile of that window; top 5% = at or above
  the 95th; deciles 1-10 the same way.
- **Entry** at the close of day L+2 (the surprise is known at the close of day L+1; a day's slack so the rule only
  uses known information). **Exit** at the close of day L+2+H. If the stock's series ends before the exit (a
  takeover or delisting), the trade exits at its last close.
- **Returns** are total returns from Yahoo's adjusted close.
- **Size** = the median daily dollar volume (close x volume) over the 63 trading days before entry.

## 4. Costs (fixed now)

- **Per side, by size:** median daily dollar volume at least $500 million: 0.05%; $100-500 million: 0.10%; below
  $100 million: 0.20%.
- **Slippage rule:** plus 0.05% a side on every trade (a market-on-close order), and the whole per-side cost doubles
  on a day the stock moved more than 4% close to close (entry or exit day).
- The random null picks pay costs by the same rule (their own size and moves). SPY is charged nothing.
- **Stress check (not a variant):** every stock cost doubled.
- Taxes and currency conversion are not modeled; discussed in the write-up (both favour an index holder).

## 5. The variants (k = 5), all long only, measure (a)

| # | Signal | Hold |
|---|---|---|
| V1 | EAR in the top 10% | 5 trading days |
| V2 | EAR in the top 10% | 20 trading days |
| V3 | EAR in the top 10% | 60 trading days |
| V4 | EAR in the top 5% | 20 trading days |
| V5 | EAR in the top 5% | 60 trading days |

Context only (no verdict): the bottom 10% held long; the long-short spread (top 10% long, bottom 10% short, equal
weights) for 5, 20 and 60 days, before and after costs.

## 6. Nulls

1. **SPY:** SPY held over exactly the trade's days, no cost.
2. **Random same-size, same-sector stock:** for each trade, 20 stocks drawn without replacement from the other
   members eligible on the entry day (a close on the entry day and 40+ days of volume) in the same Fama-French
   industry and the same size third (thirds of the 63-day median dollar volume across all such members that day),
   bought and sold on the same days with the same cost rule; the null return is their average. If fewer than 5
   qualify: same industry, any size; then any member (counted). Fewer than 20 qualifying: all of them.
3. **Random days, same stock (a check, not part of the bar):** 20 entry days for the same stock drawn from the
   250 trading days either side of the real entry, leaving out entries within days 0 to +7 of any of its own
   announcements (its day L), with the exit inside its data; same hold and costs.

Random draws use seed 20261130.

## 7. The bar and the time split

- **Per trade:** excess over SPY = the trade's net return - SPY's return; excess over the null = the trade's net
  return - the null's average net return.
- **The statistic** is the mean over trades. **P** = the share of 10,000 block-bootstrap resamples (calendar months
  of entry, moving blocks of 3 months, drawn with replacement to the same number of months; the mean recomputed
  over all trades in the drawn months; seed 20261130) whose mean is 0 or below.
- **Fitting years:** trades that exit by 2016-12-30 (entries from early 2005). They are used to choose the
  headline rule: of the 5 variants, the one with the highest mean excess over the null among those with both means
  above 0 (if none, the highest mean excess over the null anyway). Every result for them is reported.
- **Scored years, scored once:** trades that enter from 2017-01-03 and exit by the last price day (late Nov 2026).
- **A variant passes** if, on the scored years, its mean excess over SPY and its mean excess over the null are both
  above 0, each with P < 0.05 / 5 = 0.01. All 5 variants are judged by this same bar (so choosing the headline rule
  on the fitting years doesn't loosen it). If none passes, the answer is no.

## 8. What gets reported

1. **The drift by surprise decile:** the mean abnormal return (the stock's buy-and-hold return minus SPY's) over days
   2-5, 2-20 and 2-60 (from the close of day L+1 to the close of day L+5, L+20, L+60) for each rolling decile, and the
   top-minus-bottom spread; the share of announcements without prices.
2. **By era:** 2005-2008 (before Brandt et al. 2008 was out), 2009-2016, 2017-2021, 2022 - Nov 2026 (after Martineau
   2022); and fitting vs scored years (pre/post 2016). Ball & Brown, Bernard & Thomas and Chan et al. all predate the
   data (8-K Item 2.02 began in Aug 2004), so for them only "after publication" can be shown; their own numbers are
   quoted from the papers.
3. **The rules:** trades, trades a year, mean and median net return per trade, the share that beat SPY, mean excess
   over SPY, over the random-stock null and over random days, each P, on fitting and scored years; the cost stress.
4. **The portfolio:** all open positions held in equal weights each day, idle money in T-bills (^IRX): yearly
   return, worst drawdown, and $2,000 at the start of the scored years; positions open at once (mean, most).
   **A small account:** $2,000 in 10 slots: each signal takes a tenth of the account's current value if a slot is
   free (same-day signals by the largest EAR first), skipped otherwise, idle money in T-bills; end value, yearly
   return, worst drawdown, signals skipped.
5. **Comparisons:** holding SPY, BTC and SOL over the scored years; staking SOL (~5% a year); the memecoin rule
   (about -5% a trade).
6. A synthetic self-test before scoring: the code must find a planted drift and must not find one in shuffled data.
7. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Nov 30 ~19:08 | **1. Hand review of former members' tickers.** The automatic name check (section 2) only works where Wikipedia's changes table names the removed company, and its word match can fail both ways (Kohl's vs KOHLS: false alarm; Anadarko Petroleum vs ARKO Petroleum: missed). I reviewed all 163 former members' tickers that EDGAR's entity search matched (the SEC holder's name today vs the company that was in the index) and decided each by hand from public knowledge: 6 kept that the check had dropped (same company renamed), 25 dropped as reused tickers (e.g. BBT is now Beacon Financial, not BB&T; LB is LandBridge, not L Brands). Decisions and reasons: `ticker_overrides.csv`. | Yes: only names and membership dates were looked at; no price or filing history had been read. |
| Nov 30 ~19:42 | **2. Broken spin-off adjustments in Yahoo's prices.** The plan's data check (moves above +-50%) found Tyco's 2007 split-up (shown as -53% in a day, under today's JCI) and Danaher's 2016 Fortive spin-off (+61%): on those days Yahoo applied both a "split" factor and a large "dividend". A scan of every series (`scan_adjust.py`) for days where the adjusted return differs from the close-plus-dividend return by more than 3 points found 9 such days (`adjust_flags.csv`); each of those days' return is set to 0 (the true value is unknown; 0 is neutral). The other 29 moves above +-50% are real (2008 banks and insurers, PG&E 2019, Globe Life 2024, Tenet 2010...) and stay. | Yes: only single-day price moves were looked at (as the plan's checks allow); no strategy, decile or announcement return had been computed. |
| Nov 30 ~19:42 | **3. Clarification of null 3 (random days).** The comparison with random days uses each window's excess over SPY (the trade's net return minus SPY, minus the random days' average net return minus SPY over their own windows), since raw returns on different dates mix in different market moves. It stays a check, not part of the bar. | Yes: before any return was computed. |
| Nov 30 ~19:50 | **4. Note (no change): the first ranked announcements are in late April 2004, not early 2005.** The rule says a rank needs at least 400 announcements in the previous 365 days; the filings start in Dec 2003, so by late April 2004 one earnings season already gave 400. The rule is kept as written (the plan's "early 2005" was a wrong guess): the fitting years run from Apr 30, 2004 (trades entered in 2004 are in them; the era table's first era still starts in 2005). | No: noticed in the fitting-years output, so nothing was changed. The scored years are not affected. |
