# The earnings announcement premium in S&P 500 stocks: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does holding S&P 500 stocks only in a short window around their *expected* earnings dates (always
fully invested in whichever stocks are in their window; the rest of the money in SPY or T-bills) beat simply holding
SPY, on return and on return for the risk (Sharpe), after costs, on years that were not used to choose the rule
(Jan 2017 - Nov 2026)? And does it beat the same portfolio built from random S&P 500 stocks held on the same days?

Background: stocks earn higher average returns in the days around their scheduled earnings announcements than at
other times (Beaver 1968; Chari, Jagannathan & Ofer 1988; Ball & Kothari 1991; Cohen, Dey, Lys & Sunder 2007;
Frazzini & Lamont 2007, "The Earnings Announcement Premium and Trading Volume", where the premium is concentrated in
stocks whose past announcements drew heavy volume; Barber, De George, Lehavy & Trueman 2013; Savor & Wilson 2016,
"Earnings Announcements and Systematic Risk"). The bet is placed before the news, using only the date.

**What was seen before this plan was written (Nov 30, ~21:38-21:44 UTC):** the brief; `ideas.md` sections 1 and 3
only; the "The answer" sections of the earlier studies (round 5-8); the PEAD study's `PLAN.md` and `RESULTS.md` in
full (`research/quant/round8/pead/`), whose results show the mean 3-day announcement return of each surprise decile
(e.g. top decile +10.4% against SPY, bottom -10.0%) but not the average over all announcements; the formats of the
PEAD study's committed files (`announcements.csv.gz` header and first rows, `filings_8k.csv.gz`, `members.csv.gz`,
`companies.csv`, `universe_tickers.csv`, `ticker_cik.csv`, `ticker_overrides.csv`, `adjust_flags.csv`); one probe of
Nasdaq's historical API for AAPL (the format; it starts on 2016-11-28, only 10 years; closes are split-adjusted)
and of its dividend endpoint (cash amounts are **not** split-adjusted). No return of any kind was computed. The
`ear` column of the PEAD study's `announcements.csv.gz` (a 3-day announcement return) is never read by this study:
the announcement table is rebuilt from the filings.

## 1. Rules for this work

Public, keyless sources only, about one request a second or slower, User-Agent "research-script" (no name, email or
contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8earnprem/<source>/`), are never committed, and are deleted at the end. Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Span |
|---|---|---|
| Index membership, point in time; ticker -> SEC filer (CIK); company names and SIC | The PEAD study's committed `members.csv.gz`, `universe_tickers.csv`, `ticker_cik.csv` + `ticker_overrides.csv` (its hand review), `companies.csv` (reused as they are) | 2004 - Nov 2026 |
| Announcement dates and times | The PEAD study's committed `filings_8k.csv.gz`: every 8-K with Item 2.02 (Item 12 before Aug 23, 2004) and its EDGAR acceptance time, 621 companies | Oct 2003 - Nov 2026 |
| Prices (the source used for every return) | Yahoo Finance chart API, daily: adjusted close (dividends and splits), close, volume; one request per ticker, at least 2 s apart, waiting (not changing anything) on a refusal | 2003 - Nov 27, 2026 |
| Price cross-check (no return in the test uses it) | Nasdaq's public historical API (`api.nasdaq.com/api/quote/<T>/historical`), closes and volumes, about 1 request a second | Nov 28, 2016 - Nov 2026, listed stocks only |
| SPY (benchmark and idle money), ^IRX (13-week T-bill yield: idle cash and the Sharpe ratio's risk-free rate) | Yahoo | 2003 - Nov 2026 |
| BTC, SOL (context only) | The PEAD study's `context.json` (Yahoo, Jan 3, 2017 - Nov 27, 2026: the same span as the scored years here) | |

**Why Yahoo and not Nasdaq for the returns (a departure from the brief, decided before any price was downloaded):**
Nasdaq's API serves only the last 10 years (from Nov 28, 2016), so it can't cover the fitting years 2005-2016; it
has no delisted stocks; and its dividends are not split-adjusted while its closes are, so it can't give total
returns without Yahoo's split data. Yahoo is needed for 2005-2016 anyway, one request per ticker covers the whole
span, so the returns come from Yahoo alone (one consistent total-return source, as in the PEAD study) and Nasdaq
serves as an independent check of Yahoo's daily price moves on 2017-2026 (share of stock-days where the two
close-to-close moves differ by more than 0.5 and 2 percentage points; reported).

**Which companies:** as in the PEAD study: a company (one CIK) is a member on a day if its ticker is in the membership
list that day, or, for a current member, the day is on or after Wikipedia's "Date added"; share classes count once,
priced from the ticker with the most member days; reused tickers dropped by the PEAD study's hand review stay dropped.

**Known gaps (reported, not fixed):** Yahoo keeps no history for most companies that were taken over or went
bankrupt (PEAD: ~54% of members priced in 2004, ~83% in 2017, ~99% in 2026; ~90% over 2017-2026); about 2.9% of
company-years have no Item 2.02 filings (Exxon reports results without Item 2.02; some companies changed CIK, e.g.
Alphabet, Disney, Medtronic, Linde). A stock with no announcement last year gets no window.

**Data rules (fixed now):** a single-day move of more than 10x up or down ends the earlier part of a series (a bad
stitch); a day where Yahoo's adjusted return differs from its close-plus-dividend return by more than 3 percentage
points (a broken spin-off adjustment; the PEAD study found 9) has its return set to 0 (re-scanned on this download).
A stock's missing close is filled from its last close for at most 5 trading days (return 0 on those days).

**Pre-announced dates:** no keyless source of the dates companies *announced in advance* exists for past years
(Nasdaq's earnings calendar shows past dates as they happened, which would be hindsight). So the expected date comes
from last year (below). A pre-announced date would only matter for a forward test (section 9).

## 3. Definitions

- **Trading days** = SPY's trading days (Yahoo), 2003-01-02 to the last complete day (Nov 27, 2026, if present).
- **Announcement day 0** (as in the PEAD study): the 8-K's acceptance time in New York time; at or after 4:00 pm ->
  the next trading day; before 4:00 pm on a trading day -> that day; on a non-trading day -> the next trading day.
  Filings of one company whose day 0s are within 5 trading days of the previous one are **one announcement**; its
  first day 0 is F. Every Item 2.02 announcement counts (including the few that are not quarterly results).
- **The expected date (known a year ahead):** each announcement of a company, with first day 0 on calendar date d,
  forecasts one a year later on d + 364 days (52 weeks: the same weekday). E = the first trading day on or after it.
  Nothing from the current quarter's filings is used to place the window.
- **The window [-a, +b]:** the position earns the returns of trading days E-a to E+b: bought at the close of day
  E-a-1 (the buy day), sold at the close of E+b. Two windows are tried on the fitting years only: **[-5, +1]**
  (7 days) and **[-10, +2]** (13 days).
- **Skip rule (only past information):** a window is skipped if the company already had an announcement with F
  between 25 trading days before the buy day and the buy day itself (this quarter's results are already out; an F on
  the buy day means a filing before 4 pm that day or after 4 pm the day before, both public by the buy-day close).
- **Eligible on the buy day:** the company is an S&P 500 member that day, has a close that day, at least 40 days with
  volume in the 63 trading days before, and a size. **Size** = the median daily dollar volume (close x volume) over
  the 63 trading days before the buy day. Membership is checked on the buy day only; a position is held to the end of
  its window. If a stock's prices end inside its window (takeover, delisting), it is sold at its last close.
- Windows of one stock that overlap are merged (the stock is held once over the union of the days).
- **Returns** are total returns from Yahoo's adjusted close.
- **Expected volume (Frazzini & Lamont's sort, for variant T3):** for the window forecast from last year's
  announcement with first day 0 = F': EV = the mean dollar volume on days F' and F'+1 divided by the median dollar
  volume over the 63 trading days ending at F'-11 (last year's attention relative to that stock's normal trading).
  Each window's EV is ranked against the EVs of all windows whose buy day fell in the 365 calendar days before its own
  buy day (at least 400 needed, else unranked); **high** = at or above the two-thirds point (the top third).

## 4. The portfolio rule

Each trading day t, the stocks in their window that day (eligible on their buy day, not skipped) are held:

- **Weights:** equal (EW), or value-weighted (VW, below), with **no stock above 5%** of the account. With fewer than
  20 stocks in window, each EW stock gets 5% and the rest stays idle; VW weights above 5% are capped and the excess
  spread over the others in proportion (repeated until none exceeds 5%), and what can't be placed stays idle.
- **Value weight (a stand-in):** weights proportional to size (the 63-day median dollar volume before the buy day).
  Market values back to 2005 are not available from a keyless source (SEC's XBRL share counts start in 2009), and
  trading value tracks market value closely in the S&P 500. This is a departure from a true value weight.
- **Idle money:** SPY (or T-bills, ^IRX, in T4).
- **Trading:** at each close the portfolio is moved from its drifted weights to the next day's target weights
  (market-on-close orders): stocks leaving their window are sold, stocks entering are bought, the rest are
  rebalanced to the targets. Daily net return = the weighted returns minus the day's trading costs.
- **Costs (fixed now), per side on the traded amount of each stock:** median daily dollar volume at least $500M:
  0.05%; $100-500M: 0.10%; below $100M: 0.20%; plus 0.05% slippage; the whole per-side cost doubles on a day the
  stock moved more than 4% close to close (the trade day). SPY bought or sold as idle money: 0.02% a side. T-bills:
  free. Holding SPY as the benchmark is free. **Stress check (no verdict):** every stock cost doubled. Taxes and
  currency conversion are not modeled (discussed).
- The strategy runs continuously from the first buy day in Jan 2005; returns before 2005-01-03 are not used.

## 5. The tests (k = 4), all long only, using the window picked on the fitting years

| # | Stocks | Weights | Idle money |
|---|---|---|---|
| T1 (headline) | all windows | EW, 5% cap | SPY |
| T2 | all windows | VW (dollar-volume stand-in), 5% cap | SPY |
| T3 | high expected volume (top third) only | EW, 5% cap | SPY |
| T4 | all windows | EW, 5% cap | T-bills |

**Choosing the window (fitting years only):** T1 is run with [-5, +1] and [-10, +2] on 2005-2016; the window with
the higher mean monthly net return minus SPY is kept for all four tests (tie: the higher Sharpe ratio). Every
fitting-year result of both windows and all four tests is reported.

**Context only (no verdict):** the premium as a long-short: each day, the equal-weighted return of all eligible
stocks in their window minus that of all other eligible members (no cap, before costs; short-side costs and borrow
fees not counted), by era. The same window rule placed around the *actual* announcement day (hindsight, not
tradable), to show how much the one-year-old date costs. Costs doubled.

## 6. Nulls

1. **SPY**, held throughout (no cost).
2. **Random stocks in the same windows (the placebo):** 1,000 placebo portfolios for each test. In each, every held
   run of the real portfolio (a stock held over consecutive days) is replaced by a run over exactly the same days in
   a stock drawn at random (seed 20261130) from the members eligible on the run's buy day, excluding the real stock and
   any stock whose own expected window (same rule, same length) overlaps those days; runs sharing a buy day draw
   without replacement. The placebo uses the same weights rule (VW: the drawn stock's own size), cap, idle money and
   cost rule. So the market, the number of stocks held each day and the idle share are identical; only "around an
   expected announcement or not" differs.

## 7. The bar and the time split

- **Fitting years:** daily returns 2005-01-03 to 2016-12-30 (the window choice; everything reported).
- **Scored years, scored once:** daily returns 2017-01-03 to the last price day (late Nov 2026). The strategy is
  run continuously, so positions open on Dec 30, 2016 carry into 2017.
- **Monthly returns:** daily net returns compounded within calendar months (Nov 2026 is a partial month).
  **Sharpe** = mean monthly return over T-bills / its standard deviation x sqrt(12).
- **P against SPY:** moving-block bootstrap of the scored months (blocks of 3 months, drawn with replacement to the
  same number of months, 10,000 resamples, seed 20261130), the strategy and SPY resampled together. P(return) = the
  share of resamples where the strategy's mean monthly return minus SPY's is 0 or below; P(Sharpe) = the share where
  the strategy's Sharpe minus SPY's is 0 or below.
- **P against the placebo (uncentred):** P = (1 + the number of placebo portfolios whose mean monthly net return is at
  least the test's) / 1,001.
- **A test passes** if, on the scored years, its mean monthly net return beats SPY's and its Sharpe beats SPY's,
  each with P < 0.05 / 4 = **0.0125**, and P against the placebo < **0.0125**. All four tests face the same bar. If
  none passes, the answer is no.

## 8. What gets reported

1. **How good last year's date is:** the share of windows with an actual announcement (F) inside the window; the
   distribution of the nearest actual F minus E (trading days; within 0, +-1, +-2, +-5, none within 20); by era.
2. **The average excess return in the window, by era** (2005-2008, 2009-2016, 2017-2021, 2022-2026): per window, the
   stock's buy-and-hold return over its window minus SPY's over the same days, before and after a round trip of
   costs; the same for the hindsight windows (actual dates) and for the placebo windows.
3. **The rules' net results:** for T1-T4 on the fitting and scored years: return a year, mean monthly return minus
   SPY, Sharpe vs SPY's, each P, P against the placebo, worst drawdown, $2,000 at the start of the scored years,
   turnover a year and costs a year (entries and exits vs rebalancing), stocks held per day (mean, median, most),
   the idle share; the cost stress; the share of placebo portfolios ending at or above the test's value and above
   SPY's (uncentred positions).
4. **The long-short premium** (context) by era.
5. **A small account:** how many positions $700-$2,000 would have to hold and their dollar sizes.
6. **Comparisons:** holding SPY, BTC and SOL over the scored years; staking SOL (~5% a year); the memecoin rule
   (about -5% a trade).
7. **Data checks before any return** (`checks.json`): coverage of members by year, announcements per company-year,
   the Yahoo-Nasdaq cross-check, single-day moves above +-50% (looked at by price only), spin-off flags, gaps.
8. **A synthetic self-test before scoring:** the code must find a planted premium (in-window stocks +0.10% a day) in a
   copy of the data and must not find one when the windows are shuffled.
9. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Nov 30 ~22:05 | **1. Price sources.** Yahoo answered "429 Too Many Requests" from its first request (its limit is shared with other agents); the download now waits 5 minutes between tries and never changes the request. Nasdaq's *chart* endpoint (`api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30`, found after the plan) serves split-adjusted daily closes and volumes for Jan 2003 - Nov 27, 2026 in one request, but no dividends or spin-off adjustments (its dividend history exists only for Nasdaq-listed stocks). **New rule:** a stock's returns, size and dollar volume come from Yahoo (adjusted close = total return) if Yahoo has served its file by **23:30 UTC, Nov 30** (when the fitting run starts); otherwise from Nasdaq's chart closes (price only, no dividends; counted and reported: the share of member-days and of the strategy's held stock-days on this fallback). The Yahoo-Nasdaq cross-check covers 2003-2026 for stocks with both. **T-bills:** the US Treasury's daily 13-week bill rate (bank discount, the same rate as ^IRX; `home.treasury.gov` daily T-bill rate files, one request a year); FRED could not be reached and ^IRX was dropped from the Yahoo list to save a request. SPY from Yahoo (served). Added check: for stocks with Yahoo dividends, the share of ex-dividend days that fall on the strategy's held days vs the placebo's (how much price-only data could bias the comparison). | Yes: no price file had been opened; only the formats were probed (AAPL's chart reply; GE's and MMM's dividend replies, which were empty). |
| Nov 30 ~22:05 | **2. Placebo draws without overlap.** Any two placebo runs whose days overlap get different stocks (clashes redrawn up to 200 times; any left are merged and counted), instead of "runs sharing a buy day draw without replacement". A test on a made-up panel (random numbers, no real data) showed that drawing with replacement across overlapping runs left the placebo holding about 20% fewer stocks a day than the strategy (more idle money), which would bias the comparison. | Yes: found on synthetic data only. |
| Nov 30 ~22:05 | **3. Note: expected dates after the data end.** To place a window whose expected date falls after Nov 27, 2026, trading days beyond the data are taken as weekdays (holidays ignored). This only affects positions in the last days of the scored years. | Yes. |
| Nov 30 ~22:15 | **4. Price returns from Nasdaq for everything (replaces Amendment 1's source rule).** In 25 minutes Yahoo served 3 files (SPY, ^IRX, A) and refused the rest, so its download was stopped (the limit is shared). **Every return is now a price return from Nasdaq's chart closes (split-adjusted, no dividends): every stock, and SPY as the benchmark and as the idle money.** Leaving dividends out of both sides keeps the comparison like for like; every level (a year, $2,000) is then about 1.5-2% a year below its total return. Yahoo's SPY file is used only to show SPY's total return for context and the size of that gap. Size and dollar volume from Nasdaq's closes and volumes. **Dividend timing check (replaces Amendment 1's):** ex-dividend dates from Nasdaq's dividend history (`api.nasdaq.com/api/quote/<T>/dividends`, Nasdaq-listed stocks only): the share of ex-dividend days among the strategy's held stock-days vs the placebo's, for those stocks; a lower share in the windows would mean price-only data flatters the strategy against the placebo (and the other way round). **Spin-offs:** Nasdaq's closes are not adjusted for them (a spin-off shows as a one-day drop). Robustness check (no verdict): member days where the stock fell more than 20% and more than 20 points below SPY, with no announcement by the company within 2 trading days, are listed (by price only), and the headline test is rerun with those days' returns set to 0. The Yahoo spin-off flag rule no longer applies; the 10x stitch rule stays. The Yahoo-Nasdaq cross-check covers SPY and A only. | Yes: no price file had been opened. |
| Nov 30 ~22:50 | **5. Data fixes from the planned checks.** The check of member moves beyond +-50% (price only) found Nasdaq closes not adjusted for 5 spin-offs or distributions (Nasdaq does adjust most others: GE 2023/2024, 3M 2024, RTX 2020, AT&T 2022, Danaher 2023, IBM 2021 look normal) and 1 bad print. Spin-off days get a return of 0 (the value went to the holders); the bad close is replaced by the one before: JCI 2007-06-29 (Tyco's split-up), WY 2010-07-20 (Weyerhaeuser's special distribution), EXPE 2011-12-21 (TripAdvisor spin-off), ABT 2013-01-02 (AbbVie spin-off), HON 2026-06-29 (Honeywell's separation); GIS 2010-06-08 (a close at half price around its 2:1 split, reversed the next day). The other 27 moves beyond +-50% look real (2008-09 financials, PG&E 2019, OXY/APA Mar 2020, Globe Life 2024, Moderna Aug 2026 on ~100x its normal trading value) and stay. A general "spike that reverses" rule was tried and dropped: it also caught real moves (GME and HOOD in 2021). Smaller unadjusted spin-offs may remain (e.g. DowDuPont/Corteva 2019-06-03, -17%); the planned spin-off robustness check covers drops beyond 20%. | Yes: only single-day moves were looked at; no window, strategy or announcement return had been computed. |
