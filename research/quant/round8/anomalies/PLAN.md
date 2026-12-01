# Classic stock-picking anomalies inside the S&P 500: the plan, fixed before any return was computed (Dec 1, 2026)

**Question.** Inside the point-in-time S&P 500, does a long-only portfolio of the top N stocks by a classic anomaly
signal (N = 10, 15 or 20: small enough for a $2,000 account with fractional shares), rebalanced on the signal's
natural schedule, beat SPY on growth AND on Sharpe ratio after costs, and beat random portfolios of the same size and
turnover, on years not used to choose N or the schedule (Jan 2017 - Nov 2026)?

Background (all long-short, all US stocks, in the papers): stocks near their 52-week high keep outperforming (George
& Hwang 2004, Journal of Finance); last week's (or month's) biggest losers bounce back (Lehmann 1990, Quarterly
Journal of Economics; Jegadeesh 1990, Journal of Finance); last year's winners, skipping the latest month, keep
winning (Jegadeesh & Titman 1993, Journal of Finance); the calmest stocks earn as much as or more than the wild ones
(Ang, Hodrick, Xing & Zhang 2006, Journal of Finance; Baker, Bradley & Wurgler 2011, Financial Analysts Journal).
The earlier factor-fund study here (`round8/factors`) found the long-short premia roughly halved after publication
and that factor ETFs did not beat SPY. This test asks the small-investor question: a handful of S&P 500 stocks,
long only, after costs.

**What was seen before this plan was written (Dec 1, ~01:30-01:50 UTC):** the brief; `ideas.md` sections 1 and 3
only; the first "The answer" points of the round 5-8 studies (the round 8 ones in more detail); the PEAD study's
`PLAN.md` (how its member file was built) and the formats of its committed `members.csv.gz`, `universe_tickers.csv`,
`ticker_cik.csv`, `ticker_overrides.csv`, `companies.csv`, `context.json` (BTC and SOL holding results, 2017-2026);
the earnings-premium study's `PLAN.md`, its amendments (Nasdaq's chart endpoint, the spin-off fixes it found) and the
data and limits sections of its `RESULTS.md`; the factor study's before/after-publication table; one probe of
Nasdaq's chart endpoint for AAPL (format only: daily open, high, low, close and volume from 2003-01-02 to
2026-11-30, split-adjusted, no dividends; its first and last rows were printed). No return of any portfolio, signal
or stock was computed.

## 1. Rules for this work

Public, keyless sources only, about one request a second or slower, with `curl` and the User-Agent
"research-script" (no name, email or contact; never changed to get round a limit). No accounts, logins, keys,
payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8anomalies/<source>/`, one new folder per source), are never committed, and are deleted at the
end. Nothing here touches the memecoin bot, its data or memecoins. Heavy computing runs with `nice -n 10`, one core.

## 2. Data

| What | Source | Span |
|---|---|---|
| Index membership, point in time; ticker -> company (SEC CIK) | The PEAD study's committed `members.csv.gz` (fja05680's daily member list to 2026-08-18, extended with Wikipedia's changes table), `universe_tickers.csv`, `ticker_cik.csv` + its hand review `ticker_overrides.csv`, reused as they are | 2004 - Nov 2026 |
| Prices (every return) | Nasdaq's public chart endpoint (`api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30`; SPY with `assetclass=etf`): split-adjusted daily closes and volumes, one request per ticker | Jan 2, 2003 - Nov 30, 2026 |
| T-bills (Sharpe's risk-free rate) | US Treasury daily 13-week bill rate (`home.treasury.gov`, one file a year) | 2004 - 2026 |
| SPY total return (context: the size of the dividend gap) | Yahoo's chart API, one request (SPY only) | |
| Long history before and after the reversal papers (context) | Ken French's data library: the short-term reversal factor and the 25 portfolios on size and prior 1-month return, plus the market factor (3 files) | 1926 - 2026 |
| BTC, SOL (context) | The PEAD study's committed `context.json` (Yahoo, 2017 - Nov 27, 2026) | |

**Which companies (as in the PEAD and earnings-premium studies):** a company (one CIK) is a member on a day if one of
its tickers is in the membership list that day or, for a current member, the day is on or after Wikipedia's "Date
added" (keeps renamed tickers such as FB -> META). Share classes (GOOGL/GOOG etc.) count once, priced from the
ticker with the most member days that Nasdaq serves. Tickers the PEAD review found reused by another company stay
dropped; former members' tickers with no SEC match are not used (a reused ticker would bring the wrong company's
prices).

**Price returns only, on both sides.** Nasdaq's closes carry no dividends, so every return (stocks, SPY, random
portfolios) is a price return. The gap to total return is about the dividend yield: roughly 1.5-2% a year for SPY
(measured from Yahoo's SPY, reported). It is not the same for every signal: the calmest stocks (utilities, staples)
pay more than SPY, so price-only data **understate low volatility** against SPY by roughly its extra yield (about 1
point a year, a guess to be stated as such); 52-week-high and momentum picks pay about SPY's yield or less. A
sensitivity line (no verdict) adds 1.5% a year to the low-volatility portfolio to show whether that gap could
change its verdict.

**Survivorship gap (unavoidable here, reported):** Nasdaq has no history for most companies that were taken over or
went bankrupt, and former members with no SEC match are dropped. Reported: the share of member-days covered, by
year (the earnings-premium study found about 53% in 2005, 81% in 2017, 98% in 2026). Likely direction, by signal:
- every equal-weight portfolio of survivors is flattered against SPY (the dead are missing); the random null draws
  from the same survivors, so the comparison with it is much fairer than the one with SPY;
- **weekly reversal is flattered most**: big recent losers include stocks on their way to bankruptcy, and those are
  exactly the ones missing;
- 52-week high and momentum: firms near their highs rarely fail soon, but take-over targets (which jump) are
  missing: roughly neutral, perhaps a slight understatement;
- low volatility: calm firms rarely fail; take-overs of calm firms are missing: roughly neutral.
The bias is larger on the fitting years (fewer survivors covered) than on the scored years.

**Data rules (fixed now):**
- Trading days = SPY's Nasdaq days. A stock's missing close is filled from its last close for at most 5 trading
  days (return 0 on those days); a longer gap means the stock is not trading (a held position becomes cash at its
  last close until the next trade day).
- A single-day move of more than 10x up or down ends the earlier part of that series (a bad stitch).
- The earnings-premium study's fixes to Nasdaq's closes are reused: unadjusted spin-offs or distributions get a
  return of 0 that day (JCI 2007-06-29, WY 2010-07-20, EXPE 2011-12-21, ABT 2013-01-02, HON 2026-06-29) and one bad
  print is replaced by the close before (GIS 2010-06-08).
- **Data check before any return (to `checks.json`):** member-day coverage by year; every member-day move beyond
  +-50% listed and looked at by price only; any new unadjusted spin-off or bad print found there is fixed by the same
  two rules and logged as an amendment before any portfolio return is computed. Also: whether Nasdaq's volumes are
  split-adjusted (dollar volume across a few known splits), and how often several stocks tie at exactly their
  52-week high.

## 3. Signals (only data known at the signal day's close)

Let t be a signal day and P a stock's split-adjusted close.

| # | Variant | Signal | Picks |
|---|---|---|---|
| V1 | 52-week high (George & Hwang 2004) | P(t) / the highest close over the 252 trading days ending at t | the N highest (closest to the high); exact ties broken by a seeded random order |
| V2 | 12-1 momentum (Jegadeesh & Titman 1993) | P(t-21) / P(t-252) - 1 (the last 12 months, skipping the latest month) | the N highest |
| V3 | Low volatility (Ang et al. 2006; Baker et al. 2011) | standard deviation of daily log returns over the 252 trading days ending at t (at least 200 returns) | the N lowest |
| V4 | Weekly reversal (Lehmann 1990; Jegadeesh 1990) | P(t) / P(t-5) - 1 (the latest 5 trading days) | the N lowest (biggest losers) |
| V5 | Blend of V1-V3 | the average of the stock's three percentile ranks among the eligible stocks (V1 and V2 high = good, V3 low = good) | the N best |

(The blend combines the three signals into one ranking so it holds the same N stocks as the others; holding three
separate portfolios would mean 30-60 stocks on $2,000.)

**Eligible on signal day t:** a member of the S&P 500 that day; a real (not filled) close on t; at least 240 real
closes in the 252 trading days ending at t; the closes the signal needs (filled closes allowed for t-5, t-21,
t-252). The same eligibility for every variant and for the random null.

## 4. The portfolio rule

- **Schedules:** monthly = signal on the last trading day of each month; quarterly = the last trading day of March,
  June, September and December; weekly = the last trading day of each calendar week; every 2 weeks = every other
  weekly signal day.
- **Trading:** at the close of the next trading day after the signal day (the trade day), market-on-close: the
  portfolio becomes the N best-ranked eligible stocks that have a real close on the trade day (a pick without one is
  skipped for the next in rank), in equal weights; kept stocks are rebalanced back to equal weight too. Between
  trade days the holdings drift with prices. A stock that leaves the index is held until the next trade day.
- **One run per variant and grid point, continuous** from the first trade day in Jan 2005 (signals from the last
  trading day of 2004) to Nov 30, 2026. Monthly returns: from the first trade day's close (Jan 3, 2005) to each
  month's last close. SPY and the random null are measured over exactly the same days.
- **Costs (fixed now), per side on the traded amount of each stock:** by the stock's median daily dollar volume
  (close x volume) over the 63 trading days before the trade day: at least $500M: 0.05%; $100-500M: 0.10%; below
  $100M: 0.20%; plus 0.05% slippage on every trade; the whole per-side cost doubles on a day the stock moved more
  than 4% close to close (the trade day). Holding SPY as the benchmark is free. Cash earns nothing (rare: only after
  a stock stops trading mid-period). **Stress check (no verdict):** every cost doubled. Taxes and currency
  conversion are not modeled (they favour an index holder; discussed).

## 5. The time split, the grid and the choice

- **Grid (fitting years only):** N in {10, 15, 20} x schedule in {monthly, quarterly} for V1, V2, V3, V5, and
  {weekly, every 2 weeks} for V4 (the signal stays the latest 5 days). 6 grid points per variant, 30 runs, every one
  reported.
- **Fitting years: Jan 2005 - Dec 2016** (144 months). For each variant the grid point with the highest mean monthly
  log return minus SPY's (net of costs) is chosen and frozen (`frozen.json`, committed before the scored years are
  run). The fitting years' Sharpe ratios and random-null positions are reported too.
- **Scored years: Jan 2017 - Nov 2026** (119 months), run once, only for the 5 frozen choices.

## 6. Nulls

1. **SPY**, held throughout (price return, no cost).
2. **Random portfolios of the same size and turnover (1,000 paths per variant, seed 20261201):** each path starts
   with N random eligible stocks on the first trade day. At every later trade day it first drops any holding that is
   no longer eligible; then, if the strategy replaced m names at that trade day, the path replaces a total of m names
   (the dropped ones count; the rest are chosen at random among its holdings) with random eligible stocks it does not
   hold. Equal weights at each trade day, the same cost rule, the same days. So it holds as many stocks and changes
   as many names as the strategy, from the same members, but picks them blindly.

## 7. The bar (k = 5 frozen tests, each at P < 0.05 / 5 = 0.01)

On the scored months, with r = the strategy's net monthly return and s = SPY's:
- **(a) Growth:** the mean of log(1 + r) - log(1 + s) is above 0, and in 10,000 moving-block bootstrap resamples of
  the months (blocks of 3 months, seed 20261201) fewer than 1% have a mean at or below 0.
- **(b) Sharpe:** the annualized Sharpe ratio (monthly return minus the 13-week T-bill's monthly rate, mean over
  standard deviation, times the square root of 12) is above SPY's, and fewer than 1% of the same resamples (the
  strategy's and SPY's months drawn together) have the gap at or below 0.
- **(c) Random null, uncentred:** fewer than 1% of the 1,000 random paths reach the strategy's growth (mean monthly
  log return), and fewer than 1% reach its Sharpe ratio.

A variant passes only if (a), (b) and (c) all hold. Also reported (no verdict): the null-centred bootstrap P (the
resampled means shifted to zero, the share at or above the observed gap) next to the percentile P above.

## 8. What gets reported

1. For each variant (the chosen grid point), fitting and scored years: growth a year, $2,000 became, the gap to SPY a
   year before and after costs, Sharpe (SPY's alongside), worst drawdown, the share of months ahead of SPY, the
   random null's median and the strategy's position among the random paths, each P.
2. **By era:** 2005-2010, 2011-2016, 2017-2021, 2022 - Nov 2026: the gap to SPY before and after costs. Every paper
   but Baker, Bradley & Wurgler (2011) was out before 2005, so the S&P 500 data show only "after publication" (for low
   volatility: before and after the 2011 paper). Before vs after for reversal from Ken French's long history
   (1926-1989 vs 1990 - 2026: the reversal factor, and big-cap losers minus the market); for momentum and low
   volatility the factor study's own before/after numbers are quoted; for the 52-week high no public long history
   exists (the paper's own result is quoted from the paper, if it can be checked).
3. **Turnover:** names replaced per rebalance, one-way turnover a year, costs a year; the stress check (costs x2).
4. **A $2,000 account:** the number of stocks and dollars per stock; how many of the last scored picks cost more than
   one slot a share (fractional shares needed); orders a year; dollar costs a year.
5. **Context (no verdict):** an equal-weight portfolio of all eligible members (monthly, same costs: what equal
   weighting of survivors alone gives); the weekly reversal traded at the signal-day close before costs (impossible
   in practice: shows how much of it is a one-day bounce); the low-volatility dividend sensitivity (section 2);
   SPY's total return; holding BTC and SOL, staking SOL (~5% a year), and the memecoin rule (about -5% a trade).
6. A synthetic self-test before scoring (`selftest.py`): the code must find a planted signal and must not find one
   in a panel with no signal; the random null must match the strategy's names replaced.
7. If a variant passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~01:55 | **Note (no change): French's reversal context was computed early.** `context.py` (the planned Ken French context for section 8, item 2) was run while prices downloaded. It printed the monthly reversal factor and big-stock losers minus the market for 1926-1989, 1990-2026, since 2005 and since 2017 (all US stocks, monthly, before costs). That is a related but different signal over the scored years. No choice depends on it: the grid choice in section 5 is mechanical. | No: seen before the fitting run; logged so the reader knows. |
| Dec 1 ~02:17 | **Note (no change): the machine restarted mid-download.** Nasdaq's download stopped at 607 of 626 files; it was resumed at 02:18, skipping files already there (each file is written in full or not at all, so no partial file was kept). BRK.B and BF.B are not served by Nasdaq under either spelling tried (404 / "Symbol not exists"), as in the earnings-premium study. | Yes: no price file had been opened. |
| Dec 1 ~02:21 | **Note (no change): the data check needed no new fix.** The 27 member-day moves beyond +-50% are the 2008-09 financials, PG&E 2019, OXY and APA on 2020-03-09, Globe Life 2024 and Moderna 2026-08-19, all judged real by the earnings-premium study; the 6 reused fixes applied; the 10x rule cut the early parts of SIG (2008) and CZR (2014). Nasdaq's volumes are split-adjusted (shares a day continuous across AAPL, NVDA, TSLA, GOOGL, AMZN splits). | Yes: only single-day moves and volumes were looked at; no portfolio return had been computed. |
