# Shorting VIX futures with a term-structure filter: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does holding an inverse-VIX fund (SVXY: always, or only while the VIX term structure is in contango),
else T-bills, beat holding SPY on return AND on risk, after costs, on years not used to choose the rule (2017 -
Nov 2026), a span that includes the Feb 2018, Mar 2020, Aug 2024 and Apr 2025 volatility blowups?

Written Nov 30, 2026, 20:50 UTC, before any price or index level was downloaded. Probing which sources answer showed
only metadata: CBOE's public index files exist for VIX, VIX3M, SPVXSP (the S&P 500 VIX Short-Term Futures Index)
and SHORTVOL (last modified Nov 27-28, 2026; first dates not yet seen); CBOE serves per-contract VIX futures files
for recent expiries (a 2018 contract answers; a 2010 one is refused) and a JSON list of them; Yahoo's first trade
dates are SVXY 2011-10-04, UVXY 2011-10-04, VIXY 2011-01-04, VXX (Series B) 2018-01-25, SVIX 2022-03-30, ^VIX3M
2006-07-17, BTC-USD 2014-09-17, SOL-USD 2020-04-10; Yahoo no longer serves XIV or ZIV ("delisted"). No price, level
or return of any kind had been read. Changes go in the Amendments table at the end, with the time and whether they
were decided before any of their data was read.

Nothing is built, bought or traded. Public keyless sources only, about one request a second or slower, User-Agent
"research-script/1.0". Nothing here touches memecoins, pump.fun or the owner's bot.

## 1. The idea, as published

VIX futures usually trade above the VIX and the curve usually slopes up (contango), so a short position in the
nearest futures, rolled every day, earns the "roll" as the futures drift down toward the VIX. Short-VIX funds did
this (XIV, -1x, 2010 - Feb 2018; SVXY, -1x until Feb 27, 2018, -0.5x since Feb 28, 2018; SVIX, -1x since 2022).
When volatility jumps the curve inverts (backwardation) and the short loses fast: XIV lost about 96% on Feb 5, 2018
and was closed. Simon and Campasano (2014, "The VIX Futures Basis: Evidence and Trading Strategies", Journal of
Derivatives) find the basis (futures minus VIX) predicts futures returns; Cheng (2019, "The VIX Premium", Review of
Financial Studies) finds the premium shrinks when risk rises. The popular rule: be short only while the VIX is
below the 3-month VIX (VIX3M), or the front future below the second.

## 2. The variants: k = 4 tests (one family reported only)

Every strategy holds one fund or T-bills, long only, no margin, no shorting by the investor.

| # | Strategy | Test? | Benchmark (section 6) |
|---|---|---|---|
| H1 | **SVXY always** (the real fund: -1x until Feb 27, 2018, -0.5x from Feb 28, 2018; its price includes its fee and the leverage change) | yes | SPY |
| H2 | **SVXY when VIX < VIX3M** at the signal close, else T-bills | yes | SPY; random timing |
| H3 | **SVXY when VIX / VIX3M < c**, else T-bills, with the margin c chosen on the fit years from {0.80, 0.85, 0.90, 0.95} (section 4) | yes | SPY; random timing |
| H4 | **Sleeve: 10% in the H2 or H3 rule (the one with the higher fit Sharpe) + 90% SPY**, rebalanced to 10/90 at each month's last close | yes | SPY; random timing |
| R5 | **The mirror, long VIX (reported only, no verdict):** VIXY always (real 1x long fund, 2011-); UVXY always (2x until Feb 2018, 1.5x after); VXX (Series B, 2018-); VIXY only when VIX > VIX3M, else T-bills; a 10% VIXY + 90% SPY hedge sleeve (monthly rebalanced) | no | SPY |

Also reported, no verdict (they cannot "pass"): the H2/H3 rules on the **front-future < second-future** signal (CBOE
futures settlements, where available); a **constant -1x short-VIX fund simulated** from SPVXSP over the scored years
(what an XIV that had not been closed would have done) with and without the H2 filter; **SVIX** (-1x) since 2022;
**trading at the same close as the signal** (needs the signal minutes before the close: an upper bound, not the
rule); costs at 0x and 3x; H3 at every c in the grid on the scored years.

## 3. Data

| What | Source | Use |
|---|---|---|
| VIX, VIX3M (formerly VXV) daily closes | `cdn.cboe.com/api/global/us_indices/daily_prices/<SYM>_History.csv`; Yahoo ^VIX, ^VIX3M as a check | the signal |
| SPVXSP (S&P 500 VIX Short-Term Futures Index, excess return) daily; SHORTVOL (identified in the checks; context only) | same CBOE path | simulating a -1x fund before SVXY existed; the constant -1x what-if; validation |
| VIX futures daily settlements, monthly contracts | `www.cboe.com/us/futures/market_statistics/historical_data/product/list/VX/` (list) and `cdn.cboe.com/data/us/futures/market_statistics/historical_data/VX/VX_<expiry>.csv` | the front < second signal (reported only); the roll yield (descriptive) |
| SVXY, VIXY, UVXY, VXX, SVIX, SPY daily open/close (split-adjusted), adjusted close, dividends; ^IRX (13-week T-bill yield, the cash rate); BTC-USD, SOL-USD (comparison only) | Yahoo chart API `query2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | the funds, SPY, cash |

Raw files go to `/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8shortvol/<source>/`
(one new empty folder per source), never the repo; deleted at the end. FRED refuses this network; ^IRX is the cash rate.

**Returns.** Funds: (close + dividend that day) / previous close - 1, on Yahoo's split-adjusted close (checked against
Yahoo's adjusted close). The market price, not NAV (what a buyer actually gets). Cash: the previous trading day's
^IRX / 100 / 252 a trading day. The calendar is SVXY's trading days (SPY's before Oct 2011); the VIX and VIX3M are
carried forward over a missing day (counted in the checks).

**Simulated -1x fund (only before SVXY's first full day, and for the reported what-if):** daily return = -1 x
SPVXSP's daily return + cash - 0.95% / 252 (SVXY's fee; the fund earns T-bill interest on its collateral). It is
used in the fit only if it tracks the real SVXY over Oct 5, 2011 - Dec 30, 2016 (the -1x era, fit years only):
**weekly-return correlation at least 0.97 and yearly growth within 3 percentage points**. If it fails, the fit uses
the real SVXY only (Oct 2011 - 2016), and that is logged. A known timing difference: SPVXSP uses futures
settlements (4:15 pm ET) and SVXY's price is the 4:00 pm close, so single days differ, weeks much less.

**Checks before any return (checks.json):** rows, date gaps and missing values per file; CBOE VIX and VIX3M against
Yahoo's ^VIX and ^VIX3M on common days; Yahoo close against adjusted close for each fund (splits); first and last
dates. Data rule fixed now: if two sources disagree by more than 0.5% on more than 1% of common days, I stop, find
out why, and log the fix before going on. Fund returns are not computed in the checks.

## 4. Definitions, the time split and costs (fixed now)

- **Signal and trade:** at each close t, the signal is in (1) if VIX_t / VIX3M_t < c (H2: c = 1; H3: frozen c), else
  out (0). The position is changed at the **next** trading day's close t+1 and held to close t+2. So a signal seen
  on a Friday evening is acted on at Monday's close. Front < second (reported): the two nearest monthly futures still
  trading after day t, by settlement price, same lag.
- **Fit ("before") years:** from the first day the signal, the cash rate and the SVXY series (real or simulated) all
  exist, to Dec 30, 2016. Only two choices are made there, then frozen in `frozen.json` and committed before any
  2017+ return is computed: **c for H3** (the c in {0.80, 0.85, 0.90, 0.95} with the highest fit-period Sharpe net
  of costs; if several are within 0.02 of the best, the largest c, the least filtering) and **the sleeve's rule for
  H4** (H2 or the frozen H3, whichever has the higher fit Sharpe; within 0.02, H2, the simpler).
- **Scored years, computed once:** returns from Jan 3, 2017 (positions held from the close of Dec 30, 2016, set by
  the 2016 signal) to **Nov 27, 2026** (the last full trading day). Monthly grid: calendar months, Jan 2017 - Nov
  2026 (119 months; the last one partial).
- **Costs per side, fixed now:** 0.05% commission/fees plus slippage: **0.10% for the VIX funds** (SVXY, VIXY, UVXY,
  VXX, SVIX; wider spreads, worse in a panic) and **0.01% for SPY**: 0.15% and 0.06% a side. T-bills cost nothing
  (a money-market or bill fund is a few basis points a year; ignored). Charged on the traded value at the trade's
  close: on entry, on every switch, on each monthly sleeve or mix rebalance; not on the final day. Fund fees are in
  the prices. Sensitivities shown: 0x and 3x costs. Taxes not modelled (no country assumed).

## 5. What gets measured

For every strategy, fit and scored years: yearly growth (CAGR), the end value of $2,000, volatility (monthly, x
sqrt 12), Sharpe (monthly returns over T-bills, mean / sd x sqrt 12), the worst fall from a peak (daily values; % and
dollars), **the worst day and the worst month** with their dates, each calendar year's return, the time in the fund
and **switches a year**, and these named windows: **Feb 5 and Feb 6, 2018** (and Feb 1 - 9), **Mar 2020** (the
month, and Feb 20 - Mar 31), **Aug 5, 2024** (and Aug 1 - 9), **Apr 2025** (Apr 1 - 10; a known shock, added by me).

**Blowups, defined now:** a blowup day is a day the real SVXY (the simulated one before Oct 5, 2011) closes 10% or
more below the previous close. Blowup days less than 10 trading days apart form one episode. For each rule, each
episode is **dodged** (out on every blowup day of it), **partly caught** or **caught** (in on all), counted for the
fit and scored years, with each episode's loss in the rule against SVXY always.

**Gap risk the filter can't avoid:** from Yahoo's opens, SVXY's close-to-open gaps; the worst gaps and the worst
single days while each rule was in; and how many days a blowup came on the first day after the signal turned
(already out on the signal, still in on the return).

**Descriptive:** the share of days in contango (VIX < VIX3M; F1 < F2), the average monthly roll yield (F2 / F1 - 1)
where futures data exist.

## 6. Nulls and the bar (fixed now)

- **SPY** held, dividends reinvested, one purchase.
- **The same-risk mix:** a fixed weight w in SPY and 1 - w in T-bills, rebalanced monthly, w set so that its
  monthly volatility equals the strategy's over the same months (w capped at 1: for a strategy riskier than SPY the
  mix is SPY itself).
- **Random timing (H2, H3, H4):** 10,000 shuffles of the rule's own daily in/out spells over the scored years (the
  in-spells in a random order and the out-spells in a random order, alternating as in the rule, same starting state:
  time in the fund and the number of switches kept exactly, costs at each switch).

**The bar:** k = 4, level **P < 0.05 / 4 = 0.0125**, each one-sided, on the scored months. A test passes only if
- **Return:** CAGR beats the same-risk mix (SPY itself when the strategy is as risky as SPY or more), P_boot < 0.0125;
- **Sharpe:** beats SPY's, P_boot < 0.0125;
- **and for H2, H3, H4, random timing:** the share of the 10,000 random timings with a Sharpe at least the rule's,
  (1 + #) / 10,001 < 0.0125.

P_boot: a paired circular block bootstrap over months (blocks of 6 months, 10,000 resamples, w fixed), centred on the
observed difference d: P = (1 + #{d* - d >= d}) / 10,001. Seeds fixed in the code. Verdicts: **"better"** (passes),
**"safer for less"** (lower volatility and worst fall than SPY but fails), **"no evidence"**, **"worse"** (lower CAGR
and Sharpe than SPY and a deeper worst fall). If the frozen rule is never in SVXY in the scored years, it fails.

## 7. What gets reported

RESULTS.md (the answer first, in plain English) and TABLES.md: section 5 for every strategy, the four tests with
their P values, the extras, the comparison with holding SPY, BTC and SOL over the same span (Yahoo), staking SOL
(about 5% a year on top of SOL's price) and the memecoin rule (about -5% a trade, the owner's figure; no bot data
is read), what it takes with $700 - $2,000 (no country assumed), honesty (every variant tried and what was seen
when), limits and sources. If something passes: a forward paper test and a plain risk warning, proposed only.

## 8. Order of work and commits

1. This plan (commit). 2. `fetch.sh` downloads; `checks.py` writes `checks.json` (levels and counts only).
3. `selftest.py`: the lag, costs, the spell shuffle, the mix weight and the bootstrap on synthetic data.
4. `train.py` cuts every series at Dec 30, 2016 before computing anything; validates the simulation; writes
`train_results.json` and `frozen.json` (commit before scoring). 5. `score.py` (committed first) runs once on
2017 - Nov 2026 and writes `results.json`; `report.py` makes `TABLES.md`; RESULTS.md (commit).

Known before starting, from general knowledge (not from this data): XIV's -96% on Feb 5, 2018 and its closure;
SVXY's fall of roughly 80-90% around the same days and its cut to -0.5x; the VIX near 82 in Mar 2020, its intraday
spike to about 65 on Aug 5, 2024, and the Apr 2025 tariff shock; that the VIX curve is in contango most of the time;
that short-VIX funds rose strongly in 2012-2017. The "The answer" sections of round 8's studies were skimmed (vrp:
selling S&P 500 options was "safer for less"; leverage, factors, folklore, onchain, pead, positioning: no winner).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 20:59 | **The simulated -1x fund uses CBOE's SHORTVOL, not SPVXSP.** CBOE's SPVXSP file holds only Sep 28 - Nov 27, 2026 (44 rows). SHORTVOL is the Short VIX Futures Index, the benchmark of SVIX: "the daily inverse performance of a theoretical portfolio of first and second month VIX futures contracts that are rolled daily", valued from a time-weighted average over the last 15 minutes of the equity session (so it matches the funds' 4:00 pm close better than a 4:15 pm settlement), history from Dec 20, 2005. Identified in the checks on the fit years only: daily-return correlation +0.989 with SVXY (weekly +0.995) and -0.991 with VIXY (2011-2016). No public document found says whether it includes interest; it is treated as **excess return** (futures only, like S&P's VIX futures indexes), so the simulated fund is r(SHORTVOL) + cash - 0.95% / 252 (the -1x is already in the index). The validation rule (weekly correlation >= 0.97, yearly growth within 3 points of SVXY, Oct 2011 - 2016) is unchanged. The constant -1x what-if on the scored years uses the same formula. | Yes: only row counts, dates and the fit-year correlations above had been computed; no strategy return. |
| Nov 30, 20:59 | **VIX3M before Sep 18, 2009 comes from Yahoo.** CBOE's VIX3M file starts Sep 18, 2009; Yahoo's ^VIX3M has 800 earlier rows (from Jul 17, 2006) and agrees with CBOE within 0.5% on 99.9% of the 4,325 common days. So the fit years run from **Jul 31, 2006 (base close) to Dec 30, 2016** (`common.FIT_BASE`: the first full month with every input). The fit before Oct 5, 2011 uses the simulated fund. | Yes: levels and counts only. |
| Nov 30, 21:02 | **A sign bug fixed, then the simulation failed its validation, so the fit uses the real SVXY only.** The first run of `train.py` (fit years only) applied -1x to SHORTVOL, which is already the -1x index, against the 20:59 amendment's own formula; fixed (`common.sim_short`, lev = +1) and rerun. Validation, Oct 5, 2011 - Dec 30, 2016: weekly correlation **0.995** (passes 0.97) but the simulation grew **+62.9% a year against the real SVXY's +50.9%** (a 12-point gap; the 3-point rule fails), higher in every year. So, as planned, **the fit uses the real SVXY only: base close Oct 4, 2011 to Dec 30, 2016** (no simulated years, so no 2008 in the fit). The SHORTVOL-based constant -1x what-if stays reported only, flagged as about 12 points a year too kind. Both runs saw fit-year numbers only and both used the real-SVXY fit (the buggy simulation failed validation too), so the frozen choices did not depend on the bug. **Frozen: c = 0.90 for H3; the H4 sleeve uses H3 (c = 0.90)**, whose fit Sharpe (1.15) beat H2's (0.79) by more than 0.02 (`frozen.json`). | Yes for every 2017+ number: none computed. The fit-year numbers were seen (as intended). |
| Nov 30, 21:10 | After the single scored run (21:05): no test, threshold or cost changed. Found when reading the output: the SHORTVOL-based simulated -1x rows miss the Feb 5, 2018 spike (SHORTVOL is valued at 3:45-4:00 pm; the spike came after 4:00 pm: simulated Feb 5-6 -30% and -1%, real SVXY -32% and -83%), and they ran about 9 points a year above the real -1x SVIX in 2022-2026; flagged as far too kind in TABLES.md and RESULTS.md. `report.py` (tables and that note) was written after the run. | No: seen after the run; reported rows only. |
| Nov 30, 20:59 | **VIX futures files start with the Jan 2013 contract** (CBOE refuses older ones): the front < second signal (reported only) exists from May 20, 2013. A day without both settlements keeps the previous signal. | Yes: counts only. |
