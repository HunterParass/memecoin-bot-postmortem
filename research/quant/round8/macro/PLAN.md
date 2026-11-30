# Recession signals for stock timing: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does holding US stocks (Ken French's US market; SPY as a cross-check) but switching to T-bills when
(1) the yield curve is inverted, (2) the Sahm rule has triggered, or (3) the growth-trend rule says so, beat plain
holding on return AND on risk, after costs and each data release's delay, on years not used to choose any setting?

Written 22:47-23:15 UTC, Nov 30, 2026, before any data was downloaded. Probing which sources answer showed only HTTP
status codes and one HTML page (the Philadelphia Fed's page listing its unemployment-rate files): the Federal
Reserve's H.15 download, the US Treasury's yield-curve CSVs, the Philadelphia Fed, Ken French's library and NBER
answer; FRED/ALFRED refuse this network (no reply); BLS's flat files answer 403 (BLS refuses automated readers). No
yield, unemployment rate, price or return had been read. Later changes go in the Amendments table at the end, with
the time and whether they were decided before any of their data was read.

Long only, no leverage: each rule is 100% in the stock market or 100% in T-bills. Nothing is built or traded.

Not repeated here: price-trend rules alone (Faber's 10-month average, 200-day average, absolute momentum: round 6,
research/quant/round6/trend/), calendar and macro-announcement-day effects (round 5, research/quant/round5/calendar/).
Faber's 10-month rule alone is shown here only as a reference line (no test), because growth-trend builds on it.

## 1. Data (public, keyless, about one request a second, User-Agent "research-script/1.0")

| What | Source | Span expected |
|---|---|---|
| 10-year and 2-year Treasury constant-maturity yields and the 3-month T-bill (secondary market, discount basis), **monthly averages** | Federal Reserve Board, H.15 Selected Interest Rates, Data Download Program, all-series package `federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip` | 10y from 1953-04, 2y from 1976-06, 3m bill from 1934 |
| Daily par yield curve (3 Mo, 2 Yr, 10 Yr), cross-check only | US Treasury, `home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_yield_curve...` | 1990 on |
| Daily 13-week bill rate (cash after French's last day) | US Treasury daily bill rates CSV, same site, `type=daily_treasury_bill_rates` | 2025-2026 |
| Unemployment rate (civilian, seasonally adjusted, U-3), **real-time vintages** | Philadelphia Fed Real-Time Data Set for Macroeconomists, variable RUC, `rucQvMd.xlsx` (quarterly vintages, monthly observations, vintages 1965:Q4 to now) | data 1948-01 on |
| Unemployment rate, latest revised, cross-check only | BLS public API v1 (keyless), series LNS14000000, if it answers | 1948 on |
| US stock market and T-bill returns, daily | Ken French data library, `F-F_Research_Data_Factors_daily_CSV.zip` (Mkt-RF + RF; RF = 1-month T-bill) | 1926-07 to ~2026-09/10 |
| SPY daily close and dividends (splice after French's last day; cross-check) | Yahoo chart API, one request, `query2.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2=<now>&interval=1d&events=div,split` | 1993-01 on |
| US recession dates (track record only) | NBER Business Cycle Dating Committee, `nber.org/research/data/us-business-cycle-expansions-and-contractions` | 1854 on |

Why not the brief's other sources: FRED refuses this network; BLS flat files refuse automated readers (403); the
Philadelphia Fed offers the unemployment rate only with quarterly vintages (no monthly-vintage file). Shiller's long
rate is not needed (H.15 covers 1953 on).

Raw files go to the scratch folder, one new empty folder per source; never into the repo; deleted at the end.

**Checks before any return (written to `checks.json`):** H.15 monthly averages against the Treasury's daily par
yields averaged by month, 1990 on (10y and 2y: mean absolute gap expected < 0.05 points; 3m: H.15 converted to bond
equivalent vs Treasury's 3 Mo); months where the two sources disagree on the sign of 10y-3m or 10y-2y. Philadelphia
Fed vintages: the last observation in each vintage (expected: the month before the vintage month), the size of
revisions between vintages, and the latest vintage against BLS's revised series (if BLS answers). French against
SPY: correlation of monthly market returns 1993 on (expected > 0.99). **Data rule fixed now:** if H.15 and Treasury
disagree on the sign of a spread in more than 5% of common months, or the latest unemployment vintage differs from
BLS by more than 0.1 point in any month, I stop, find out why and log the fix as an amendment before going on.

## 2. Timing: what is known when (fixed now)

Monthly decisions. The decision for month m is made after the last close of month m-1 and **executed at the close of
the first trading day of month m** (a beginner reads the data after the close and acts the next day). The position
then earns the market (or T-bill) return from that close to the close of the first trading day of month m+1: the
"decision month" m. Holding earns the market over the same days. All rule and holding statistics use these
decision-month returns, built from daily returns.

Information used for decision month m (only what was public by the execution close):
- **Yields:** the H.15 monthly average for month m-1 (H.15 publishes each day's yields the next business day, so the
  whole month is public by the first trading day of month m). Yields are not revised.
- **Unemployment:** the rate for months up to m-2 (the report for month m-1 comes out on the first Friday of month m,
  usually after the execution close; using m-2 is the safe side). Real-time values (section 3). Two known delays are
  coded: the September 2025 report came out on Nov 20, 2025 (so Sep 2025 is first used for decision month Dec 2025),
  and October 2025's rate was never published (skipped). Averages and lows use the months that exist.
- **Price trend:** the market's total-return level at the last close of month m-1 (French: Mkt-RF + RF compounded
  daily; SPY: close plus dividends) against the average of the last p month-end levels, month m-1 included.

Sensitivity (shown, not tested): the same-close version (decide and switch at the last close of month m-1).

## 3. Real-time unemployment (fixed now)

The Philadelphia Fed's vintage dated quarter q is the data as of the middle of the second month of that quarter (Feb,
May, Aug, Nov). For a decision executed in month m, the information set is: the history in the latest vintage dated
on or before the execution day, plus, for later months up to m-2, each month's value as it first appears in a later
vintage. The seasonally adjusted rate is changed only by the yearly revision released each January, so this equals
the first-published value except when a January revision falls between the first release and that later vintage
(a few tenths of a point at most; stated as a limit). Decisions before Nov 1965 use the 1965:Q4 vintage, i.e. data
as revised by 1965, with the same two-month delay (stated as a limit). Sensitivity (shown, not tested): every rule on
the latest revised data with the same delay.

## 4. The signals and their settings (the whole grid; nothing else will be added)

Defaults are the published or textbook versions. Settings are chosen only on the fit period (section 5).

| # | Rule | Out of stocks (in T-bills) when | Grid | Default |
|---|---|---|---|---|
| 1 | **YC3M** yield curve 10y-3m (Estrella and Mishkin 1998; the New York Fed's recession model) | the 10y-3m spread was negative in month m-1, or a negative month ended at most H months before (stay out H months after the curve turns positive again); with L > 0, each inversion episode only takes effect L months after its first negative month (out from episode start + L to episode end + H) | L in {0, 6}, H in {0, 6, 12, 18} | L = 0, H = 0 |
| 2 | **YC2Y** yield curve 10y-2y (the media's version) | as YC3M with the 10y-2y spread | L in {0, 6}, H in {0, 6, 12, 18} | L = 0, H = 0 |
| 3 | **SAHM** Sahm rule (Sahm 2019, Hamilton Project) | the real-time Sahm indicator (3-month average of the unemployment rate minus the lowest 3-month average of the previous 12 months) for the latest known month is at least theta | theta in {0.3, 0.4, 0.5} | 0.5 |
| 4 | **GT** growth-trend timing (Livermore, "Growth and Trend", Philosophical Economics, May 2016) | the latest known unemployment rate is above its n-month average (that month included) AND the total-return level is below its p-month average | p in {8, 10, 12}, n in {6, 12} | p = 10, n = 12 |
| 5 | **ANY2** any two of three | at least two of: YC3M, SAHM, GT (each with its frozen setting) say out | none | - |

Spreads: 10y CMT minus the 3-month bill converted to bond equivalent, 365 d / (360 - 91 d) (d the discount rate as a
decimal; the New York Fed's convention); 10y CMT minus 2y CMT. An inversion episode is a run of consecutive negative
months. The grids give 8 + 8 + 3 + 6 = 25 settings, all reported on the fit period; **5 frozen rules are scored
(k = 5).**

## 5. Time split

- **Fit:** decision months from the first month each rule can run through Dec 1999 (YC3M and ANY2 from about 1953-05,
  YC2Y 1976-07, SAHM and GT about 1949-05). **Selection rule:** the highest Sharpe ratio net of costs; the default is
  kept if it is within 0.02 of the best (less fitting). `train.py` cuts every series at the end of decision month
  1999-12 (the close of Jan 3, 2000) before computing anything and writes `frozen.json`, committed before scoring.
- **Scored, once:** decision months Jan 2000 - Nov 2026 (from the close of Jan 3, 2000 to the last complete trading
  day, Nov 27 or Nov 30, 2026). It includes 2001, 2008, 2020 and 2022. Signals may use data from before 2000 (look-
  backs); returns count only inside the period. Each rule starts the period in the state its signal says, no cost.
- Shown, not tested: each frozen rule over 2000-2021 (before the 2022-2024 inversion) and 2022-2026 separately.

## 6. Returns and costs (fixed now)

- **Market:** French daily Mkt-RF + RF to French's last day, then SPY's daily total return (close plus dividend paid
  on the ex-date, over the previous close). Stated in the results.
- **T-bills (cash):** French daily RF to its last day, then the Treasury's 13-week bill rate (discount, %) / 100 / 252
  per trading day.
- **Costs: 0.05% of the money on every switch** (in to out, or out to in), charged on the execution day. Holding pays
  nothing. Taxes not modelled (each sale is counted: in most places it is a taxable event).
- **SPY cross-check:** every frozen rule run on SPY's total return (its own trend signal), Jan 2000 - Nov 2026, same
  cash and costs. Reported, not tested.

## 7. Nulls and benchmarks

- **Hold:** the same market, no costs.
- **Random timing (the null for the bar):** 10,000 random paths over the scored period with the rule's own out-spells
  (same number, same lengths, in a random order) placed at random: the months in stocks are split at random into the
  gaps between them (each inner gap at least one month; a first or last gap of zero only if the rule itself starts or
  ends the period out). So time out of the market, the number of switches and the costs are exactly the rule's.
- **Fixed mix** with the same time in stocks (e.g. 85% market, 15% T-bills, rebalanced monthly; no costs): shown, not
  tested (the "just hold less" alternative).
- **Trend alone** (Faber: out when the total-return level is below its 10-month average): shown, not tested.

## 8. The bar (fixed now)

Each of the 5 frozen rules can pass by one of two routes, so the level is **P < 0.05 / (5 x 2) = 0.005**.

- **Route A, better for the risk:** Sharpe ratio (decision-month returns in excess of the T-bill return, x sqrt(12))
  above holding's with P_boot < 0.005 AND P_rand < 0.005, AND the rule keeps at least **85% of holding's yearly
  growth** (CAGR_rule >= 0.85 x CAGR_hold; it gives up at most 15% of the return).
- **Route B, more money:** yearly growth (mean log return of the decision months) above holding's with P_boot < 0.005
  AND P_rand < 0.005.

**P_boot:** a paired circular block bootstrap of the decision-month returns of rule and holding (blocks of 12 months,
10,000 resamples, one-sided, centred on the observed difference d: P = (1 + #{d* - d >= d}) / 10,001). The share of
resamples with d* <= 0 is reported too. **P_rand:** the uncentred position against random timing, (1 + #{random
path at least as good}) / 10,001. Both must be small: beating holding, and beating random timing with the same time
out (so being in cash part of the time, by itself, does not count).

A pass on the French series is reported as **confirmed on SPY** if the same route's point estimates (Sharpe and
CAGR conditions) also hold on SPY, else "not confirmed". Every rule gets a verdict: **pass**, or **no evidence**.

## 9. What gets reported (RESULTS.md, TABLES.md)

- **Track record of each raw signal** (YC3M, YC2Y, SAHM at 0.5, GT default) at every NBER recession since 1950 and
  every bear market since 1950 (a fall of at least 20% in the French daily total-return index from its previous
  high; the trough is the low before it regains that high). The signal is dated by when it became known (section 2).
  - Recessions: the first month on within 24 months before the NBER peak to the trough (lead in months; negative =
    after the peak), or "missed".
  - Bear markets: the first month on within 12 months before the market's peak to its trough; whether the rule was
    in T-bills at the trough; the rule's fall over the bear market against the market's.
  - False alarms: on-episodes (gaps of up to 3 off-months merged) that start neither within 24 months before a
    recession peak or during a recession, nor within 12 months before a bear market's peak or during one.
- **Rules:** CAGR and end value of $2,000; Sharpe; worst drawdown (decision-month and daily, % and $ on $2,000);
  worst calendar year; months in T-bills; switches (and sales) a year; years beating holding; P_boot, the uncentred
  share, P_rand; fit and scored periods; 2000-2021 and 2022-2026; SPY cross-check; the sensitivities (same close,
  revised data, 6-month blocks).
- **The 2022-2024 inversion:** months each yield-curve rule spent in T-bills from 2022 on, and the gain it missed in
  $ on $2,000.
- The comparison with holding SPY, BTC and SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade), from
  the earlier studies' published figures (no new crypto data is downloaded), and what it takes with $700-$2,000.
- If a rule passes: a sketch of a forward paper test (what to record, how long, the bar); proposed, not built.

## 10. Order of work and commits

1. This plan (commit). 2. `fetch.sh` downloads; `load.py` parses; `checks.py` writes `checks.json` (data only, no
rule return). 3. `selftest.py`: the timing (what is known when), the spread conversion, the Sahm indicator, the
costs, the random placement (keeps time out, switches and spell lengths) and the bootstrap, on synthetic data.
4. `train.py` (fit period only) writes `train_results.json` and `frozen.json` (commit before scoring). 5. `score.py`
runs once on the scored period and writes `results.json`; `report.py` writes `TABLES.md` (commit with RESULTS.md).

**Known before starting, from general knowledge (not from this data):** NBER recessions to 2020; the big falls
(1973-74, 1987, 2000-02, 2008-09, 2020, 2022); that the 10y-3m curve inverted before 2001 and 2008, in 2019, and
from late 2022 to late 2024 with no recession declared by mid-2026; that the real-time Sahm rule crossed 0.5 in
mid-2024 with no recession; that Livermore reported growth-trend beating trend alone in US data back to the 1930s;
that round 6 found Faber's trend rule alone did not beat holding on Sharpe after 2007. No figure from this study's
data had been seen.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 22:52 | BLS API v1 answers a GET with only the last 3 years; the cross-check uses its POST form (same keyless API, 10 years a request, 8 requests). Mechanics only. | Yes: no unemployment rate had been used. |
| Nov 30, 22:57 | Notes from the checks (`checks.json`), nothing changed: the data end is **Nov 30, 2026** (Yahoo's regular-market time for SPY's last bar is that day's 16:00 close); French's daily file ends **Sep 30, 2026**, so Oct 1 - Nov 30, 2026 use SPY's total return and the Treasury 13-week bill (as planned); the Philadelphia Fed's 1965:Q4 vintage starts in Apr 1948 (later vintages in Jan 1948), so SAHM and GT can start a few months later than the plan's "about 1949-05"; French vs SPY monthly correlation is **0.987**, a bit under the 0.99 the plan expected: French is the whole US market (small and Nasdaq stocks too), and the dates line up (daily correlation 0.979 same day, -0.06 a day apart). Both data rules hold: H.15 and Treasury disagree on the sign of 10y-3m in 4 of 442 months (0.9%; 2019-05, 2025-06 to 2025-08, spreads near zero) and never on 10y-2y; the latest unemployment vintage equals BLS's series in every month (Oct 2025 missing in both). | Yes: no rule or holding return had been computed. |
| Nov 30, 22:58 | Train ran once (fit only) and `frozen.json` was committed (f545fa9) before `score.py` existed. Exposure note, not a change: the fit picked SAHM theta = 0.3, the best of three settings that all trailed holding in 1949-1999 (the selection rule says so). | - |
| Nov 30, 23:00-23:03 | After the one scored run, `score.py` was run twice more to add output only: holding's yearly returns (for the calendar-year table) and a clearer track record (the month each signal *switched on* inside the window, with "on since earlier" when it was still on from an older episode; false alarms that started within 12 months after a recession ended are marked "late"). Same seeds and code paths: every test number is identical to the first run (checked against a saved copy). | No: decided after the scored numbers were seen; descriptive tables only, no test or setting changed. |
| Nov 30, 23:03 | Correction of the header: the plan was written about 22:35-22:48 and committed at 22:48 (9d78d7d); "22:47-23:15" was an estimate written before it was finished. | - |
| Nov 30, 23:08 | Lint-only edits after the run (two unused imports in `common.py` and `train.py`, one unused variable in `score.py`); `train.py`, `score.py` and `report.py` were rerun and `frozen.json`, `train_results.json`, `results.json` and `signals.csv` came out byte-identical. A descriptive table (section 11 of TABLES.md: $2,000 before and after each rule was published) was added to `report.py` after the verdict. | No: after the verdict; no test or setting changed. |
