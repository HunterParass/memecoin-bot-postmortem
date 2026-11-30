# Leverage with a 200-day filter (Gayed & Bilello): the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Since the paper came out (scored: Sep 2016 - Nov 2026, real funds), and on the years before it (fit:
simulated funds, 1928 / 1986 - Aug 2016), does "hold a 2x or 3x index fund only while the index is above its 200-day
average, else T-bills" beat simply holding SPY or QQQ, on return AND on risk, after the funds' real costs (fee,
borrowing cost, daily-reset volatility decay) and our trading costs? Holding the leveraged funds with no filter is
reported as the warning case.

Written before any price, rate or dividend was downloaded. Probing which sources answer showed only HTTP headers
(file sizes and dates): FRED refuses this network (empty reply); Yahoo, Ken French, Shiller's monthly data (a public
mirror) and stockanalysis.com answer. No price or return of any kind had been read. Later changes go in the
Amendments table at the end, with the time and whether they were decided before any of their data was read.

Nothing is built, bought or traded. Public keyless sources only, about one request a second or slower, User-Agent
"research-script/1.0".

## 1. The rule, as published, and the departures fixed now

Gayed and Bilello, "Leverage for the Long Run - A Systematic Approach to Managing Risk and Magnifying Returns in
Stocks" (SSRN, dated March 3, 2016; 2016 Charles H. Dow Award). As summarized publicly (CXO Advisory, Apr 1, 2016):
daily, when the **S&P 500 Total Return Index closes above its 200-day simple moving average**, hold the index with
leverage (1.25x, 2x or 3x, daily reset, an assumed 1% a year cost of leverage); when it closes below, hold
**Treasury bills**. Sample Oct 1928 - Oct 2015. Reported: 2x rotation Sharpe 0.51 against 0.30 for holding; worst
fall -78% against -86%; switching costs ignored.

Fixed now:
- **Signal:** at each close, in if the index's total-return level is above the simple average of its last 200
  closes, that day included (strictly above; equal counts as out). Index: the S&P 500 total return for the S&P
  variants, the Nasdaq-100 total return for the Nasdaq variants. The 200-day length is the paper's; it is never tuned.
- **Trade at the next trading day's close** (a beginner reads the signal after the close and acts the next day).
  So the position that earns day d's return is the signal from the close of day d-2. Sensitivities (shown, not
  tested): the same close (the paper; not doable in practice) and **a day late** (the close two days after).
- **Out = T-bills.** Scored years: the real BIL fund (SPDR 1-3 month T-bill ETF). Fit years: the T-bill rate minus
  0.10% a year (a T-bill fund's fee).
- **In = the leveraged fund.** Scored years: the real funds SSO and UPRO (S&P 500 2x, 3x), QLD and TQQQ (Nasdaq-100
  2x, 3x). Their prices already hold their fees, borrowing costs and volatility decay. Fit years: simulated (section 3).
- The publication date: the paper is dated March 2016; the brief fixes the split at **Sep 1, 2016** (later is the
  safer side: every scored day is after the first public version). Mar-Aug 2016 sits in the fit years.

## 2. Data (raw files in the scratch folder, one new empty folder per source, deleted at the end)

| What | Source | Expected span |
|---|---|---|
| ^GSPC (S&P 500 price), ^SP500TR (S&P 500 total return), ^NDX (Nasdaq-100 price), ^XNDX (Nasdaq-100 total return, if served), ^IRX (13-week T-bill discount rate, %) | Yahoo chart API `query1/2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | ^GSPC 1927-12; ^SP500TR 1988-01; ^NDX 1985-10; ^IRX 1960 |
| SPY, QQQ, SSO, UPRO, QLD, TQQQ, BIL daily close (split-adjusted) and dividends; BTC-USD, SOL-USD (comparison only) | Yahoo chart API, same URL | SPY 1993, QQQ 1999, SSO/QLD 2006-06, UPRO 2009-06, TQQQ 2010-02, BIL 2007-05 |
| S&P 500 monthly dividends (Shiller) | `raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv` (public mirror of Shiller's data) | 1871 on |
| Daily RF (1-month T-bill return) | Ken French data library, `F-F_Research_Data_Factors_daily_CSV.zip` | 1926-07 to ~2026-09 |
| Second source, closes only | stockanalysis.com history API (SPY, QQQ, SSO, UPRO, QLD, TQQQ, BIL) | about the last 10 years |

FRED (the brief's first choice for T-bills) refuses this network: **^IRX is the T-bill rate**, French RF the check.

**Series built (fixed now):**
- **Daily T-bill return:** from ^IRX's previous close d (discount, %): yield y = 365 d / (36000 - 91 d) (bond
  equivalent), accrued over the calendar days to this trading day: (1 + y)^(days/365) - 1. Before ^IRX's first day:
  French RF. Days with no ^IRX quote reuse the last one.
- **S&P 500 total return (the index):** ^SP500TR from its first day; before that, ^GSPC's daily price return plus
  Shiller's dividend for that month (his annualized dividend / 12, spread evenly over the month's trading days,
  divided by the previous close).
- **Nasdaq-100 total return:** ^XNDX from its first day if Yahoo serves it; else QQQ's total return plus QQQ's fee
  (0.20% a year) from QQQ's first day; before either, ^NDX's price return plus **0.5% a year** of dividends (an
  assumption: the Nasdaq-100 paid little; it shifts holding and the rules alike).
- **Funds:** daily total return = (close + dividend paid that day) / previous close - 1 (the ex-date). Yahoo's
  adjusted close is a check.
- **Holding in the fit years:** the index total return minus the fund's fee (SPY 0.0945%, QQQ 0.20% a year).
- **Last day:** 2026-11-27 (the last complete US trading day; the downloads also hold today's unfinished bar).

**Checks before any rule is computed (`checks.json`):** missing or duplicate rows; Yahoo against stockanalysis on
every common day (daily close-to-close changes; the data rule: if they differ by more than 0.5% on more than 1% of
common days, I stop, find out why and log the fix as an amendment); the adjusted close against close + dividends;
the built S&P total return against ^SP500TR where both exist; ^IRX against French RF (yearly averages); BIL against
the T-bill rate.

## 3. Simulated funds (fit years) and the one thing fitted

Daily: r_k = k x r_index - (k - 1) x (r_bill + s_k x days/365) - fee x days/365, where r_bill is the day's T-bill
return, fee = **0.95% a year** (the four funds' expense ratio for most of their lives) and s_k is a borrowing spread.
**s_k is estimated once per fund on that real fund's days before Sep 1, 2016** (the value that makes the simulated
and real fund grow the same over those days; no limits), then frozen. The simulation is used for the whole fit
period (also over years where the real fund exists, so the fit years are one consistent series). The tracking gap is
reported: on the pre-Sep-2016 days (in-sample) and on Sep 2016 - Nov 2026 (out of sample; read in the scoring run).

## 4. Periods

- **Fit (simulated, shown, no verdict):** S&P from the first day with a 200-day average (about Oct 1928) to
  2016-08-31; Nasdaq from its first such day (about mid-1986) to 2016-08-31.
- **Scored (real funds, computed once):** 2016-09-01 to 2026-11-27. Signals may use earlier prices; returns are
  counted only inside the period. Every strategy starts in the state its signal says, with no entry cost; holding
  likewise.

## 5. Variants: 5 frozen tests (k = 5), nothing else added

| # | Test | Strategy | Against |
|---|---|---|---|
| T1 | SPY-2x | S&P 500 above its 200-day average: SSO, else T-bills | holding SPY |
| T2 | SPY-3x | same signal: UPRO, else T-bills | holding SPY |
| T3 | QQQ-2x | Nasdaq-100 above its 200-day average: QLD, else T-bills | holding QQQ |
| T4 | QQQ-3x | same signal: TQQQ, else T-bills | holding QQQ |
| T5 | Same-risk fixed leverage | always hold a fixed mix of SPY and SSO giving L x the S&P (weights 2 - L and L - 1), rebalanced at each month's last close | holding SPY |

**L (the only other fitted number):** on the fit years, the ratio of T1's volatility to holding SPY's, rounded to the
nearest 0.1 and kept within [1.1, 2.0]. It is frozen before scoring. T5 is the fair yardstick: "plain extra leverage
with the same risk, no timing".

**Shown, not tested:** holding SSO, UPRO, QLD and TQQQ with no filter (the warning case); the same-close and
day-late versions; costs at 0 and doubled; the filter at 1x (SPY or QQQ, else T-bills) to separate what the
filter does from what the leverage does; the signal on the price index instead of total return.

## 6. Costs (fixed now)

- The funds' own costs are inside their real prices (scored) or the simulation (fit).
- **Trading: 0.05% a side + slippage 0.05% a side = 0.10% a side** on every fund bought or sold. A switch sells
  one fund and buys the other: 0.20% of the money moved. The slippage is several times these funds' usual quoted
  spread (about 0.01-0.03%), to cover market orders on volatile days. T5 pays 0.10% on each side of its monthly
  rebalancing trades.
- Taxes are not modelled; every sale is counted (in most places each sale is taxable).

## 7. Nulls and the bar

- **Holding** SPY (T1, T2, T5) or QQQ (T3, T4), no costs.
- **Random timing:** 10,000 shuffles of the rule's own timing in the scored period: its in-spells in a random
  order and its out-spells in a random order, alternating as in the rule from the same starting state (time in
  market, switches and spell lengths kept exactly; costs charged the same way; same fund).
- **Same-risk mix (shown, with its P):** a fixed mix with the rule's own volatility over the scored period: the base
  fund plus its 2x fund if the rule swung more than holding, the base fund plus BIL if less, rebalanced monthly.
  Also T5's mix.

**Statistics (monthly, calendar months of the period):** return = yearly growth, exp(12 x mean log(1 + monthly
return)) - 1; Sharpe = mean / standard deviation of monthly returns above the T-bill's, x sqrt(12).

**P values:** **P_boot**, a paired circular block bootstrap over months (blocks of 6 months, 10,000 resamples,
one-sided, centred on the observed difference d: P = (1 + #{d* - d >= d}) / 10,001); **P_rand**, the share of the
10,000 random timings that did at least as well as the rule ((1 + #) / 10,001).

**The bar (level 0.05 / 5 = 0.01): a test passes only if it beats holding on return AND on Sharpe, each with
P_boot < 0.01, AND beats random timing on return AND on Sharpe, each with P_rand < 0.01** (T5 has no timing: only
the two P_boot). Verdicts: "passes"; "more return, not more per unit of risk" (return ahead, Sharpe not); "no
evidence". Every number is reported whether it passes or not. In the fit years the same P_boot values are shown
(2,000 random timings), no verdict.

## 8. What gets reported

Per strategy and period: dollars on $2,000; yearly return; Sharpe; volatility; worst drawdown (% and dollars); the
drawdown inside fixed windows: 1929-32 (1929-09-01 to 1932-07-31), 1987 (1987-08-01 to 1987-12-31), 2000-02
(2000-03-01 to 2002-10-31), 2008 (2007-10-01 to 2009-03-31), 2020 (2020-02-01 to 2020-04-30), 2022 (2022-01-01 to
2022-12-31), where the data cover them; time in market; switches a year; the worst single day while invested;
calendar years ahead of holding. Per leveraged fund (scored years): its yearly return against k x the index's, split
into volatility decay (k x the index's log growth minus the log growth of a cost-free daily k x fund) and costs (the
rest: fee, borrowing, tracking). The tracking gap of the simulation. Then the comparison with holding SPY, BTC, SOL,
staking SOL (~5% a year) and the memecoin rule (about -5% a trade), and what it takes in practice with $700-$2,000.
If a test passes: a sketch of a forward paper test and a plain-English risk warning (proposed, not built).

## 9. Order of work and commits

1. This plan (commit). 2. `fetch.sh` downloads; `checks.py` writes `checks.json` (commit). 3. `selftest.py`: the
lag, costs, the spell shuffle and the bootstrap on synthetic data. 4. `train.py` cuts every series at 2016-08-31
before computing anything: the spreads s_k, L and the fit-year results, written to `train_results.json` and
`frozen.json` (commit before scoring). 5. `score.py` runs once on the scored period (`results.json`); `report.py`
writes `TABLES.md`; RESULTS.md (commit).

Known before starting, from general knowledge (not from this data): the big falls (1929-32, 1987, 2000-02, 2008,
2020, 2022), that SPY and QQQ rose strongly in 2016-2026, and that TQQQ and UPRO were popular and rose a lot over
that decade with deep falls in 2020 and 2022. Round 6's trend study (research/quant/round6/trend/RESULTS.md) found
the 200-day line on SPY cut drawdowns but did not beat holding on Sharpe after 1993; its unleveraged numbers were
read before this plan.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, ~20:00 | Exposure note, not a change: checking the Shiller file's layout printed its last two lines, the S&P 500's monthly average level for Oct and Nov 2026 (about 7,727 and 7,619); the data checks listed the days UPRO or TQQQ moved more than 25% (March 2020 and 2025-04-09). No strategy return had been computed; nothing was changed because of it. | - |
| Nov 30, ~20:00 | Yahoo does not serve ^XNDX (HTTP 422 on 12 tries): the Nasdaq-100 total return is QQQ's total return plus its 0.20% fee from 1999-03-10, as section 2's fallback says; before that ^NDX + 0.5% a year. No change to the plan. | Yes: no Nasdaq return had been computed. |
| Nov 30, ~20:00 | stockanalysis.com's "10Y" history returned 5 years (from 2021-11-30): the second-source check covers those 1,254 days (every fund agreed within 0.02% on every daily change). | Yes (a data check; no rule computed). |
