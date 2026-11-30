# Factor ("smart beta") funds against plain SPY: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Since each fund's launch, did any widely held US factor ETF (value, small-cap value, momentum,
quality, low volatility; equal weight and multi-factor reported too) beat simply holding SPY, on return and on risk,
after its fee? And does each factor's own academic history (Ken French's data library, from 1926/1963) say the
premium survived after its paper was published (McLean and Pontiff 2016)?

Written at about 18:55 UTC on Nov 30, 2026 (committed 18:56), before any price or factor file was downloaded. Probed so far, metadata only:
the Ken French files below exist (HEAD requests: sizes; all last modified Oct 27, 2026, so they probably end in
Sep 2026); Yahoo's chart API answers (status code only); Stooq answers a HEAD request with an HTML page (it may want
a key; tried once in the fetch, and dropped with a note if refused); FRED refuses this network (as in rounds 6 and
8). No price, dividend, factor value or return of any kind had been read. Anything changed later goes in the
Amendments table at the end, with the time and whether it was decided before any of its data was read.

Long only, buy once and hold, one fund at a time, as a beginner would. Nothing is built or traded.

## 1. The funds (fixed now)

| Family | Tested fund (k) | Also reported (no verdict) | Academic factor it targets (French series) |
|---|---|---|---|
| Value | **VTV** Vanguard Value (CRSP US Large Cap Value), Jan 2004 | IWD iShares Russell 1000 Value (May 2000); RPV Invesco S&P 500 Pure Value (Mar 2006) | HML (value) |
| Small-cap value | **VBR** Vanguard Small-Cap Value, Jan 2004 | IJS iShares S&P SmallCap 600 Value (Jul 2000); AVUV Avantis US Small Cap Value (Sep 2019); DFSV Dimensional US Small Cap Value (Jun 2022) | SMB and HML |
| Momentum | **MTUM** iShares MSCI USA Momentum Factor, Apr 2013 | - | UMD (momentum) |
| Quality | **QUAL** iShares MSCI USA Quality Factor, Jul 2013 | - | RMW (profitability) |
| Low volatility | **USMV** iShares MSCI USA Min Vol Factor, Oct 2011 | SPLV Invesco S&P 500 Low Volatility (May 2011) | low minus high variance (section 5) and market beta below 1 |
| Equal weight | - | RSP Invesco S&P 500 Equal Weight (Apr 2003) | SMB (a size tilt; not a published factor) |
| Multi-factor | - | LRGF iShares U.S. Equity Factor (Apr 2015) | several |
| Context | - | VT Vanguard Total World Stock (Jun 2008); VTI Vanguard Total Stock Market (May 2001, the second benchmark) | - |

Launch months above are from general knowledge; the data's own first trade decides (amendment if they differ).

**Why these five are tested (k = 5).** One fund per family whose target is an academic factor in French's library
(value, size-and-value, momentum, profitability, low volatility), and in each family the fund with the most assets
(general knowledge of fund sizes, not of returns: VTV over IWD and RPV, VBR over AVUV, IJS and DFSV, USMV over
SPLV). Equal weight is not a published factor and multi-factor is a blend, so RSP and LRGF are reported, not tested.
Funds computed on the scored data, all told: 14 (5 tested, 9 reported) plus the benchmarks SPY and VTI.

## 2. Data (public, keyless, about one request a second or slower, generic User-Agent "research-script/1.0")

| What | Source | Expected span |
|---|---|---|
| Daily close (split-adjusted), Yahoo's adjusted close and cash dividends: SPY, VTI, VT, VTV, IWD, RPV, VBR, IJS, AVUV, DFSV, MTUM, QUAL, USMV, SPLV, RSP, LRGF; ^IRX (13-week T-bill yield); BTC-USD and SOL-USD (context only) | Yahoo chart API `query2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | first trade to Nov 27, 2026 (the last complete US trading day; Nov 30 has not closed) |
| Second price source (check only), SPY and the 5 tested funds | Stooq `stooq.com/q/d/l/?s=<t>.us&i=d`, if it answers without a key | |
| Monthly Mkt-RF, SMB, HML, RF | Ken French `F-F_Research_Data_Factors_CSV.zip` | 1926-07 to ~2026-09 |
| Monthly Mkt-RF, SMB, HML, RMW, CMA, RF | `F-F_Research_Data_5_Factors_2x3_CSV.zip` | 1963-07 on |
| Monthly momentum (UMD) | `F-F_Momentum_Factor_CSV.zip` | 1927-01 on |
| Portfolios sorted on variance (value-weighted quintiles) | `Portfolios_Formed_on_VAR_CSV.zip` | 1963-07 on |
| Long-only legs: 6 portfolios on size and book-to-market, size and prior return, size and profitability, size and investment | `6_Portfolios_2x3_CSV.zip`, `6_Portfolios_ME_Prior_12_2_CSV.zip`, `6_Portfolios_ME_OP_2x3_CSV.zip`, `6_Portfolios_ME_INV_2x3_CSV.zip` | 1926-07 / 1927-01 / 1963-07 on |
| Expense ratios | each issuer's fund page (Vanguard, iShares, Invesco, Avantis, Dimensional, State Street), cited with the date read | today |

Raw files go to `.../scratchpad/r8factors/<source>/` (one new, empty folder per source), never the repo; deleted
at the end.

**Checks before any comparison (written to `checks.json`):** rows, date gaps and missing values per file; Yahoo's
adjusted close against my close-plus-dividends total return (yearly drift within 0.1% expected); Stooq against
Yahoo, day by day (if Stooq answers); monthly ^IRX against French RF (levels). French files: the 5-factor file's
Mkt-RF, SMB and HML against the 3-factor file's (close, not identical: SMB is built differently); that each 2x3 file's
"Big High minus Big Low" and "Small High minus Small Low" average rebuilds the published factor where French defines
it that way (HML, UMD, RMW, CMA). **Data rule fixed now:** if two price sources disagree by more than 0.5% on more
than 1% of common days, I stop, find out why, and log the fix as an amendment before going on.

## 3. Definitions

- **Total return.** Daily return = (close + dividend paid that day) / previous close - 1, the dividend on its ex-date.
  The fund's fee is already inside its price (that is "after its fee"); nothing else is charged: one purchase, held,
  dividends reinvested. Taxes are not modelled (no country assumed; described in RESULTS).
- **Monthly.** Calendar months, last close to last close, compounding the daily returns. November 2026 ends Nov 27.
- **Each fund's period.** From its first full calendar month after its first trade (a fund whose first trade is the
  month's first trading day counts that month) to Nov 2026. SPY, VTI, T-bills and the mix are measured on exactly
  the same months.
- **T-bills (cash).** For the fund tests: the previous trading day's ^IRX / 100 / 252 per trading day, compounded
  within each month (covers to Nov 27, 2026). For regressions and factors: French's monthly RF.
- **CAGR** = (product of 1 + monthly return)^(12 / months) - 1. **Volatility** = standard deviation of monthly
  returns x sqrt(12). **Sharpe** = mean / standard deviation of monthly returns over T-bills x sqrt(12).
  **Worst drawdown** = the largest fall from a high, on daily total-return values inside the period (in % and in
  dollars on $2,000). **End value** of $2,000 put in at the start of the period. **Calendar-year returns** (partial
  first and last years marked).
- **The same-volatility mix (the "less stock" null).** w = min(1, the fund's monthly volatility / SPY's, same
  months); each month w in SPY and 1 - w in T-bills (rebalanced monthly, no cost: a small tilt in the mix's favour of
  at most ~0.05% a year). For a fund at least as jumpy as SPY, w = 1 and the mix is SPY itself (no borrowing).

## 4. The test and the bar (fixed now)

k = 5 hypotheses (VTV, VBR, MTUM, QUAL, USMV, each against SPY over the fund's own period), level
**P < 0.05 / 5 = 0.01**, each one-sided. A fund passes ("better") only if both:

1. **Return:** its CAGR beats the same-volatility mix's (for a fund as jumpy as SPY or more, that is SPY's CAGR),
   P_boot < 0.01;
2. **Risk-adjusted:** its Sharpe beats SPY's, P_boot < 0.01.

**P_boot:** a paired circular block bootstrap over months (blocks of 6 months, 10,000 resamples, fund, SPY and
T-bills resampled together, w held fixed, seed 20261130), centred on the observed difference d:
P = (1 + #{d* - d >= d}) / 10,001.

**Verdicts:** "better" (passes); "safer for less" (lower volatility AND smaller worst drawdown than SPY, but fails;
the trade-off is stated in dollars); "no evidence" (otherwise; "behind" is added when its CAGR is below SPY's).
The other 9 funds get the same numbers and P values, but no verdict: they can't "pass".

**Sensitivities (shown, no verdict):** VTI instead of SPY (over the months both exist); blocks of 3 and 12 months;
the last 10 years (Dec 2016 - Nov 2026) and last 5 years (Dec 2021 - Nov 2026) for every fund that existed then,
side by side on the same months.

## 5. What each fund is actually exposed to (descriptive)

OLS of each fund's monthly return over French RF on Mkt-RF, SMB, HML, RMW, CMA and UMD (French), from the fund's
first full month to French's last month; Newey-West standard errors (6 lags). Reported: the six loadings with t,
alpha (intercept x 12, net of the fee) with t, R². Low-volatility funds also get a second fit with the low-volatility
factor added: **LowVol = value-weighted lowest-variance quintile minus highest-variance quintile** (French's
portfolios formed on variance). VT holds non-US stocks too, so its US-factor fit is shown with that caveat.

**"Did the fund deliver its factor?" (fixed now; descriptive, not part of k):** value funds: HML loading > 0 with
t > 2; small-cap value: SMB > 0 and HML > 0, both t > 2; MTUM: UMD > 0, t > 2; QUAL: RMW > 0, t > 2; low volatility:
market beta below 1 with t(beta - 1) < -2, and LowVol > 0 with t > 2 in the second fit; RSP: SMB > 0, t > 2; LRGF:
reported only. Also shown: each target factor's own average since the fund launched (did the factor pay while the
fund was live?).

## 6. Each factor before and after its publication (descriptive)

Split dates are the month the journal issue appeared (McLean and Pontiff 2016 use the publication date). "Before" =
from the start of French's series to the publication month (inclusive); "after" = the following month to French's
last month. Also shown, McLean-Pontiff style: the paper's own sample, from its sample end to publication, and after.

| Factor (French series) | Data from | Paper that published it (main split) | Published | Its own sample | Sensitivity split |
|---|---|---|---|---|---|
| Size: SMB | 1926-07 | Banz (1981), "The relationship between return and market value of common stocks", Journal of Financial Economics 9(1) | Mar 1981 | 1936-1975 (NYSE stocks, data from 1926) | - |
| Value: HML | 1926-07 | Fama and French (1992), "The cross-section of expected stock returns", Journal of Finance 47(2) | Jun 1992 | Jul 1963 - Dec 1990 | Rosenberg, Reid and Lanstein (1985), "Persuasive evidence of market inefficiency", Journal of Portfolio Management 11(3), Spring (Apr) 1985 |
| Momentum: UMD | 1927-01 | Jegadeesh and Titman (1993), "Returns to buying winners and selling losers", Journal of Finance 48(1) | Mar 1993 | 1965-1989 | - |
| Profitability: RMW | 1963-07 | Novy-Marx (2013), "The other side of value: the gross profitability premium", Journal of Financial Economics 108(1) | Apr 2013 | Jul 1963 - Dec 2010 | Fama and French (2015), "A five-factor asset pricing model", Journal of Financial Economics 116(1), Apr 2015 |
| Investment: CMA | 1963-07 | Titman, Wei and Xie (2004), "Capital investments and stock returns", Journal of Financial and Quantitative Analysis 39(4) | Dec 2004 | Jul 1973 - Jun 1996 | - |
| Low volatility: LowVol | 1963-07 | Ang, Hodrick, Xing and Zhang (2006), "The cross-section of volatility and expected returns", Journal of Finance 61(1) | Feb 2006 | Jul 1963 - Dec 2000 | Haugen and Heins (1975), "Risk and the rate of return on financial assets", Journal of Financial and Quantitative Analysis 10(5), Dec 1975 |

(Samples: Titman-Wei-Xie and Banz checked against the papers' text on Nov 30; the others are as stated in the
papers' abstracts and data sections, from general knowledge.)

**The premium.** For SMB, HML, UMD, RMW and CMA: the long-short factor's mean monthly return x 12 (% a year), with a
Newey-West t (6 lags), its Sharpe, and its CAPM alpha. For LowVol the anomaly is about risk, not raw return (low-
variance stocks have low beta, so the raw difference is negative in rising markets): its premium is the **CAPM alpha**
of LowVol (raw mean shown too). **"Survived"** = the after-publication premium is above zero with t >= 2.
**Decline** = 1 - after / before. The change after minus before gets a Newey-West t (a regression on an "after"
dummy). McLean and Pontiff's yardstick: on average, anomalies earned 26% less out of sample and 58% less after
publication.

**The long-only side a large-cap fund can buy** (what VTV, MTUM or QUAL can reach without shorting): Big-High B/M,
Big-High prior return, Big-Robust profitability, Big-Conservative investment (from the 2x3 files), Small-High B/M
(for small-cap value) and the low-variance quintile, each minus the market (Mkt = Mkt-RF + RF): mean x 12 and CAPM
alpha, before and after publication.

## 7. "Tracking-error regret": how long each fund trailed SPY

The relative value R = (fund value) / (SPY value), monthly, starting at 1. Reported: (a) **the longest stretch
behind**: the longest run of months with R below its previous high, from that high to the month R regained it (or
"still behind" at Nov 2026), with how far behind it fell at worst; (b) the longest run of months in which someone who
bought at launch was behind SPY (R < 1); (c) the share of rolling 5-year windows in which the fund ended behind SPY.

## 8. What gets reported (RESULTS.md and TABLES.md)

For every fund: launch, fee (cited), months, end value of $2,000 against SPY's on the same months, CAGR, volatility,
Sharpe, worst drawdown (% and $), the falls in 2008 (Oct 2007 - Jun 2009), 2020 (Feb - Jun) and 2022 (calendar year)
where covered, calendar-year returns, the test's P values (sections 4), factor fits (section 5) and regret (section
7). Each factor before and after publication (section 6). The comparison with holding SPY, BTC and SOL, staking SOL
(~5% a year) and the memecoin rule (about -5% a trade, from the brief; no bot data is opened). What it takes with
$700-$2,000 (no country assumed). If a fund passes, a beginner's version and a forward check are sketched (proposed
only).

## 9. Order of work and commits

1. This plan and `frozen.json` (commit, before any data). 2. `fetch.sh` downloads; `checks.py` writes `checks.json`
(data checks only). 3. `selftest.py`: the bootstrap, the mix weight, Newey-West, the regret measures on synthetic
data. 4. `score.py` (the tests, fits and factor history) and `report.py` (TABLES.md) committed before the single
scoring run. 5. One run: `results.json`, `TABLES.md`, then RESULTS.md (commit).

Nothing here is tuned, so there is no fit period: every choice (funds, dates, bar, splits) is fixed in this plan.

**Known before starting, from general knowledge (not from this data):** US value stocks lagged growth stocks badly
from about 2007 to 2020 and recovered partly in 2022; equal-weight S&P 500 lagged the cap-weighted index during the
mega-cap rally of the 2020s; minimum-volatility funds fell less in 2020 and 2022 but lagged in strong years; MTUM and
QUAL have broadly tracked the S&P 500; McLean and Pontiff (2016) found anomaly returns 26% lower out of sample and
58% lower after publication; the HML premium has been weak since the early 1990s. The "The answer" sections of
rounds 5 to 8 were read (round 6's trend test is the closest: no trend rule beat holding SPY on Sharpe).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 19:05 | Stooq refused (an HTML page, then a reset connection), so the second price source is stockanalysis.com's public history API (as in round 6) for SPY and the 5 tested funds. It returned 5 years of daily closes (Nov 2021 - Nov 2026), not the 10 asked for, so the cross-check covers those 5 years; Yahoo's own adjusted close is checked over each fund's whole life. | Yes: only whether it answered. |
| Nov 30, 19:05 | Launch months come from the data's first trades (the plan's rule): DFSV first traded Feb 24, 2022 (not Jun 2022 as the table said), so its first full month is Mar 2022; RSP's first Yahoo bar is May 1, 2003, the month's first trading day, so May 2003 counts, with SPY and T-bills measured from the same first close; VTI's first bar is Jun 15, 2001 (first month Jul 2001). No rule changed. | Yes: first dates only, no return. |
| Nov 30, 19:12 | After the single scoring run (19:10), `extra.py` adds descriptive numbers only, no test or verdict: each fund's tracking error against SPY and the years of history a true 1% or 2% a year edge would need to clear P < 0.01; the last 12 months' dividend yield (for the tax note); the last share price (for the small-account section). | No: added after the results were seen; descriptive only. |
