# Classic chart patterns on US stocks after publication: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Lo, Mamaysky & Wang (2000, Journal of Finance, "Foundations of Technical Analysis"; LMW) found ten
classic chart patterns by algorithm (kernel-smoothed turning points) in 1962-1996 US stocks and reported that several
changed the distribution of the next day's return, mostly on Nasdaq. Do these patterns still predict the next 1-10
days' returns of S&P 500 stocks (2004 - Nov 2026), and does trading them in the textbook direction beat holding and
random entries after costs, on years not used to choose anything?

**What was seen before this plan was written (Dec 1, ~13:55-14:20 UTC):** the brief; `ideas.md` sections 1 and 3
only; the method, answer, limits and files sections of `round8/anomalies/PLAN.md` and `RESULTS.md` and the answer and
method of `round8/folklore/RESULTS.md`; the formats of the PEAD study's committed member files and `context.json`
(BTC and SOL summary numbers from 2017) and the anomalies study's `checks.json` coverage table (share of members with
prices, by year); the LMW working paper (NBER w7613, public PDF); one Federal Reserve paper on spreads and a web
search about S&P 500 spreads; synthetic random walks run through the detector (`calibrate.py`). **No price of any
stock or ETF has been downloaded or read.**

## 1. Rules for this work

Public, keyless sources only, gently: Nasdaq at least 2 s between requests; Yahoo only for what Nasdaq lacks, one
request per symbol, 5 minutes' wait after any 429; `curl` with the User-Agent "research-script" (never changed). No
accounts, keys, payments or trades. Raw downloads go to a scratch folder named by the environment variable
`R9CS_SCRATCH` (one new folder per source), are never committed, and are deleted at the end. Nothing here touches the
memecoin bot or its data. Heavy work runs with `nice -n 10` on one core (`OMP_NUM_THREADS=1`). No company names are
saved; tickers in saved files pass a word filter (`common.clean_label`) first.

## 2. Data

| What | Source | Span |
|---|---|---|
| Index membership, point in time; ticker -> company (SEC CIK) | the PEAD study's committed `members.csv.gz`, `universe_tickers.csv`, `ticker_cik.csv`, `ticker_overrides.csv`, used exactly as the anomalies study did (one company per CIK, its ticker with the most member days that Nasdaq serves; reused tickers dropped) | 2004 - Nov 2026 |
| Prices (split-adjusted daily closes and volumes, no dividends) | Nasdaq's public chart endpoint `api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30` (`assetclass=etf` for SPY, QQQ, IWM), one request per ticker | Jan 2003 (warm-up) - Nov 30, 2026 |
| T-bills | US Treasury daily bill rates CSV (13-week bank discount), one file a year | 2003 - 2026 |
| Context only: SPY with dividends; BTC | Yahoo chart API, one request each (Nasdaq has no dividends and no BTC) | 2019 - 2026 |

**Reach check (after this plan is committed, dates only):** one Nasdaq chart request for SPY from 1993 to see how far
the endpoint goes. The study stays on 2004 - Nov 2026 whatever it shows (the member files start in 2004); the answer
is reported for the brief.

**Data rules (the anomalies study's, reused):** trading days = SPY's Nasdaq days; a missing close is filled from the
last close for at most 5 trading days (return 0); a one-day move beyond 10x up or down ends the earlier part of a
series; its fixes are reused (unadjusted spin-offs get a 0 return that day: JCI 2007-06-29, WY 2010-07-20, EXPE
2011-12-21, ABT 2013-01-02, HON 2026-06-29; GIS 2010-06-08's bad print is replaced by the close before). Member-day
moves beyond +-50% are listed (price only) before any pattern return is computed; a new unadjusted spin-off or bad
print found there is fixed by the same two rules and logged as an amendment.

**Survivorship (measured, reported):** the share of member-days with a price, by year (the anomalies study found 52%
in 2004, 87% in 2019, 99% in 2026). The missing are mostly companies taken over (which jump on the bid) or failed
(which slide first). Likely direction: the missing failures would have helped the short side (head-and-shoulders,
double and broadening tops) and hurt the long side; the missing take-overs the reverse; for a 1-10 day hold both are
small. The random-entry null draws from the same priced stocks, so the comparison with it shares the bias.

## 3. The patterns (LMW's rules, written down)

- **Windows:** for each stock, every window of l + d = 35 + 3 = 38 consecutive trading days with 38 real closes
  (none filled). The window starting on day t covers t .. t+37 and is scanned at its last day, **the detection day
  D = t+37**; only closes up to D are used.
- **Smoothing:** a Nadaraya-Watson kernel regression of the close on the day number inside the window, Gaussian
  kernel, bandwidth h (trading days).
- **Turning points:** the sign of the smoothed curve's derivative at each whole day tau; a change from + to - between
  tau and tau+1 is a maximum, - to + a minimum (a zero carries the previous sign). Each is mapped to the highest
  (lowest) actual close in days tau-1 .. tau+1: the extrema E1, E2, ... alternate between maxima and minima.
- **Completion:** a pattern counts only if its final extremum falls on day t+34 (= t+l-1, three days before D).
- **The ten definitions** (E1..E5 = five consecutive extrema ending on day t+34; "within x%" = each within x% of
  their average):
  - HS: E1 a max; E3 > E1 and E3 > E5; E1, E5 within 1.5%; E2, E4 within 1.5%. IHS: the mirror (E1 a min, E3 lowest).
  - BTOP: E1 a max; E1 < E3 < E5; E2 > E4. BBOT: E1 a min; E1 > E3 > E5; E2 < E4.
  - TTOP: E1 a max; E1 > E3 > E5; E2 < E4. TBOT: E1 a min; E1 < E3 < E5; E2 > E4.
  - RTOP: E1 a max; tops (E1, E3, E5) within 0.75%; bottoms (E2, E4) within 0.75%; lowest top > highest bottom.
    RBOT: E1 a min; the same with tops E2, E4 and bottoms E1, E3, E5.
  - DTOP: E1 = the window's first extremum, a max; the highest max after it is on day t+34, within 1.5% of E1, more
    than 22 trading days after E1. DBOT: the mirror (first extremum a min; the lowest min after it).
- **Bandwidth (fixed before any real price, on synthetic data only):** the paper uses 0.3 x the cross-validated
  bandwidth. Implemented literally (leave-one-out CV per window on a grid from 0.5 to 40 days), CV picks the smallest
  bandwidth on random-walk prices (the best guess for a left-out day of a random walk is the average of its two
  neighbours), so 0.3 x CV smooths nothing and finds 2-16 times more patterns than the paper's own count in simulated
  prices (its Table I, "Sim. GBM": e.g. 1.36 HS per 1,000 windows; the literal rule gives 12.9). So the bandwidth is
  a **fixed h = 1.75 trading days**, the value in {1.0, 1.25, ..., 2.5} whose counts on simulated random walks (daily
  volatility 1.5-5%, 200 series of 1,260 days, seed 20261201) come closest to the paper's simulated counts
  (root-mean-square log ratio 0.54 over the ten patterns; `calibrate.py` -> `calibration.json`). This is the one
  departure from the paper's rules.
- **Members only:** a stock's pattern counts if it is an S&P 500 member on D. SPY, QQQ and IWM are scanned the same
  way (always eligible).

## 4. Trades (textbook direction)

- **Reversal patterns, fixed direction** (Edwards & Magee, the paper's source): HS, DTOP, BTOP = bearish -> **short**;
  IHS, DBOT, BBOT = bullish -> **long**. Signal day = D. **Entry at the close of D+1**: the paper's own one-day gap
  (its conditional return is the close-to-close return from D+1 to D+2); in practice a market-on-close order placed
  the day after the pattern is seen.
- **Breakout patterns** (TTOP, TBOT, RTOP, RBOT: continuation patterns traded on the breakout): upper = the pattern's
  last peak, lower = its last trough. The breakout day b is the first day in D .. D+10 whose close is above upper
  (-> **long**) or below lower (-> **short**). Entry at the close of b+1. No breakout in those 11 days = no trade.
- **Exit** at the close H trading days after entry (filled closes allowed; if a stock's prices end, the last close).
- **One open position per stock per test:** a signal whose entry day is on or before the exit day of that stock's
  open trade in the same test is skipped. Same stock, same entry day, two patterns: the first in the order HS, IHS,
  BTOP, BBOT, TTOP, TBOT, RTOP, RBOT, DTOP, DBOT wins.
- **Costs, per side (commission $0: US online brokers since Oct 2019):** half the effective spread plus 0.02%
  slippage, by the stock's median daily dollar volume over the 63 trading days before the trade: at least $500M:
  0.03% + 0.02% = **0.05%**; $100-500M: 0.05% + 0.02% = **0.07%**; below $100M: 0.10% + 0.02% = **0.12%**; doubled on
  a day the stock moved more than 4% close to close. (Jahan-Parvar & Zikes 2019, Federal Reserve FEDS 2019-051:
  average effective spreads 2003-2017 of 4.3 bps for the Dow 30, 6.1 bps for S&P 500 members, 9.1 bps for the S&P 400
  and 20 bps for the S&P 600; half of that is paid per side.) ETFs: **0.02%** per side (SPY's spread is about a cent).
  Shorts pay a borrow fee of **0.5% a year** (D'Avolio 2002, Journal of Financial Economics: most stocks lend for
  about 0.25% a year; doubled for a retail broker). Stress line (no verdict): costs x2. Zero-cost line (no verdict).
  Taxes not modelled.

## 5. The portfolio (one per test) and the benchmarks

- **Calendar-time portfolio:** every open trade gets an equal share of the account each day (a short's day return is
  minus the stock's). Day return = the average of the open trades' day returns, net of costs (entry cost on the first
  day, exit cost on the last, the borrow fee daily). A day with no open trade earns the T-bill rate. (The daily
  re-weighting among open trades is not charged: a standard simplification.)
- **Benchmarks ("holding"):** for the S&P 500 tests, the **equal-weight index** of all members with prices (the same
  priced stocks, rebalanced daily, price only, free); for the ETF test, an equal-weight hold of SPY, QQQ and IWM.
  Reported beside them (no verdict): SPY (price only, and with dividends for context) and T-bills.

## 6. The frozen tests (k = 5)

| # | Test | Patterns, direction | Universe |
|---|---|---|---|
| T1 | Head-and-shoulders family | HS short, IHS long | S&P 500 members |
| T2 | Double tops and bottoms | DTOP short, DBOT long | S&P 500 members |
| T3 | Triangle and rectangle breakouts | TTOP, TBOT, RTOP, RBOT, breakout direction | S&P 500 members |
| T4 | All ten pooled | T1 + T2 + T3 + BTOP short, BBOT long | S&P 500 members |
| T5 | The ETFs | all ten, as T4 | SPY, QQQ, IWM |

**The only choice: the holding period H in {1, 3, 5, 10} trading days per test**, chosen on the fitting years as the
one with the highest mean daily net log return above the test's benchmark (20 runs, all reported), frozen in
`frozen.json` and committed before the scored years are run.

**Time split:** history = detection days Jan 2, 2004 - Nov 30, 2026 (22.9 years). **Fitting years: trades entered
Jan 2, 2004 - Dec 31, 2018** (15.0 years, 65%; the fitting portfolio stops at Dec 31, 2018). **Scored years: trades
entered Jan 2, 2019 - Nov 30, 2026** (7.9 years), run once for the 5 frozen choices; trades still open on Nov 30,
2026 end there.

## 7. Nulls

1. **Random entries (the bar):** 1,000 random portfolios (seed 20261201). Each replaces every trade the strategy took
   by a trade in the **same stock (or ETF), same direction, same holding period**, entered on a random day of the
   **same calendar year** on which that stock was a member with a real close (and could be entered), then builds the
   same calendar-time portfolio with the same costs. It keeps the stocks, their number of trades, the long/short mix
   and the era; only the pattern's timing is removed.
2. **Holding:** the benchmark of section 5 (equal-weight members; the ETF trio), plus SPY and T-bills reported.
3. **Context (no verdict):** a second random null, same entry day and direction but a random member stock (does the
   pattern pick better stocks than chance on the same day?).

## 8. The bar (each test at P < 0.05 / 5 = 0.01), on the scored years

- **(a) Beats holding:** the mean daily log return of the strategy minus its benchmark is above 0, and fewer than 1% of
  10,000 moving-block bootstrap resamples of the daily differences (blocks of 20 trading days, seed 20261201) have a
  mean at or below 0.
- **(b) Beats random entries (uncentred position):** fewer than 1% of the 1,000 random-entry portfolios have a mean
  daily log return at or above the strategy's.

A test passes only if (a) and (b) both hold. Also reported (no verdict): the null-centred bootstrap P (resampled
differences shifted to mean zero; the share at or above the observed mean), the same P against SPY, the mean net
return per trade with a P from the same portfolio bootstrap, the context null's position, costs x2 and zero costs.
Overlapping holds are handled by testing the daily portfolio series, not single trades.

## 9. The paper's own test (reported, no verdict)

For each pattern and period (fitting, scored), LMW's comparison of distributions: the **conditional return** = the
log return from the close of D+1 to the close of D+2, normalized by subtracting the stock's mean and dividing by its
standard deviation of daily log returns over its member days in that period; the **unconditional sample** = all
normalized daily log returns of the same stocks on member days in that period. Reported: the **Kolmogorov-Smirnov**
two-sample statistic and P (asymptotic, as in the paper), the paper's decile goodness-of-fit Q (chi-square, 9 degrees
of freedom) and P, and the mean and standard deviation of the conditional normalized returns (a KS rejection can come
from a different spread rather than a different direction). With 10 patterns, P < 0.005 is the Bonferroni line. The
ETFs get one pooled row.

## 10. What gets reported

1. **Pattern frequencies:** count per pattern, per 1,000 windows and per stock-year, beside the paper's counts (real
   NYSE/AMEX and Nasdaq data, and simulated) and those of the synthetic random walks.
2. **The average path after each pattern vs random days:** for every detection on a member (before the overlap rule),
   the cumulative return from the close of D+1 after 1, 3, 5 and 10 days, raw and minus the equal-weight index, plus
   the waiting day (D to D+1); against the same numbers averaged over all member stock-days (random days); 95% ranges
   by a bootstrap over months. Scored years (fitting years for the record).
3. **The frozen tests on the scored years, once:** growth a year, $2,000 became, the gap to the benchmark, Sharpe,
   worst drawdown, trades a year, hit rate, average net return per trade, average number of open positions, costs a
   year, each P, the random nulls' medians and positions; costs x2 and zero cost; long side and short side separately
   (no verdict).
4. **Dollars on $2,000** and **how many stocks a $2,000 account can hold:** a slot version of each test (10 slots of
   $200; also 7 slots at $700): a signal is taken only when a slot is free, same-day signals in random order; median
   and 5-95% range over 200 random orders; orders a year; the share of entries whose one share costs more than a slot
   (fractional shares needed).
5. **Context (no verdict):** T-bills, SPY (price and with dividends), BTC held, staking SOL (~5% a year, assumed), the
   memecoin rule (about -5% a trade, from the brief).
6. **Self-test before any real price** (`selftest.py` on synthetic panels): no look-ahead (cutting a series at D gives
   the same detections up to D); on random walks with no signal the tests' positions among the random nulls average
   about 0.5 and the bar is rarely met; a planted signal (after bullish patterns +0.3% a day for 5 days, after bearish
   ones -0.3%) is found.
7. If a test passes: a sketch of a forward paper test (proposed only; the owner decides).

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~14:22 | **Note (no change): the reach check.** Nasdaq's chart endpoint served SPY from 1993-01-29 (its first trading day) to 2026-11-30 (8,517 rows; only the first and last dates were printed). The study stays on 2004 - Nov 2026 as planned. | Yes: dates only; no price looked at. |
| Dec 1 ~14:30 | **Note (no change): code and synthetic self-test committed before any stock price was opened.** `selftest.json`: no look-ahead; on 12 random-walk panels the tests' average positions among the random-entry nulls were 0.31-0.57 (0.5 expected; T4's 0.31 is the low one) and the bar was met 0 times in 60 tries; 30 more T4 runs (not saved) averaged 0.47, with z-scores against the null of mean 0.16 and spread 1.08 (calibrated); a planted signal passed T1, T2 and T4 (P 0.000, beat every random path) but not T5 (the three ETFs alone, 75 trades; null position 0.055): T5 has little power. | Yes. |
| Dec 1 ~14:30 | **Note (no change): a dry run on partial data.** While Nasdaq downloaded, `prepare.py` and `fit.py` were run once on the first 69 companies to catch bugs; that printed the 2004-2018 runs for those 69 (fitting years only; nothing after 2018 was computed). The full run overwrote them. | Yes for the scored years: nothing after Dec 31, 2018 was computed. |
| Dec 1 ~14:32 | **Small code fix (distribution test only):** a stock with fewer than 60 member days in a period is now left out of both the conditional and the unconditional samples (before, only of the unconditional one); it also silences a warning. | Yes: no distribution test had been run on the full data. |
| Dec 1 ~15:09 | **Note (no change): the data check needed no new fix.** Nasdaq served 626 of 628 symbols (not BRK.B, BF.B, as in the anomalies study; not fetched from Yahoo, so they stay missing like the 4 other unpriced companies: DDS, FNMA, ANSS, FMCC). The 27 member-day moves beyond +-50% are the ones the anomalies and earnings-premium studies judged real (2008-09 financials, PG&E 2019, OXY and APA 2020-03-09, Globe Life 2024, Moderna 2026-08-19); the 6 reused fixes applied; the 10x rule cut the early parts of SIG (2008) and CZR (2014). Member-days priced: 67% in 2004-2018, 93% in 2019-2026. | Yes: only single-day moves were looked at. |
| Dec 1 ~15:10 | **Note (no change): fitting run and frozen choices.** H = 10 days for T1-T4 and 1 day for T5 (`frozen.json`, committed before the scored years were run). | Yes for the scored years. |
| Dec 1 ~15:13 | **Note (after scoring, context only):** `extra.py` (year by year against 200 random-entry copies) was added after the scored run to see where the gap to the random entries came from; no verdict depends on it. Line-length fixes in four scripts afterwards (layout only; outputs identical). | No: added after the scored run. |
