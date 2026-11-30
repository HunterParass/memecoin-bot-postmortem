# Lazy portfolios and small crypto sleeves, rebalanced: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does a simple fixed mix, rebalanced on a schedule, beat holding one thing on return for the risk? Two
families: (a) the classic lazy portfolios (60/40 stocks/bonds; the permanent portfolio; an all-weather-style mix,
reported only), scored Jan 2007 - Nov 2026; (b) SPY with a 5% or 10% BTC sleeve, or a 10% SOL sleeve, rebalanced back
to target, scored Dec 2021 - Nov 2026 after the rebalancing schedule is chosen on Jan 2015 - Nov 2021. Each must beat
(1) 100% SPY on Sharpe and (2) the same mix never rebalanced on Sharpe, by more than luck. The size of the
"rebalancing bonus" (rebalanced minus unrebalanced) is reported in % a year and in dollars.

Written at about 21:00 UTC on Nov 30, 2026, before any file was downloaded and before any return of any kind was
computed. Long only, no leverage, nothing is built or traded. Anything changed later goes in the Amendments table at
the end, with the time and whether it was decided before any of its data was read.

## 1. The five tests (k = 5, fixed now)

| # | Portfolio | Weights | Rebalancing rule (fixed now) | Scored on |
|---|---|---|---|---|
| T1 | 60/40 | 60% SPY, 40% AGG (US total bond market) | once a year, at the last close of December (the most common lazy-portfolio rule) | Jan 2007 - Nov 2026 |
| T2 | Permanent portfolio (Browne) | 25% each: SPY, TLT (long Treasuries), GLD (gold), T-bills | Browne's own band: back to 25% each when any part is below 15% or above 35%, checked at each month's last close | Jan 2007 - Nov 2026 |
| T3 | 90/10 SPY/BTC | 90% SPY, 10% BTC | chosen on the fit years (section 4) from: monthly; quarterly; a 5-point band (BTC outside 5-15%), checked at each month's last close | Dec 2021 - Nov 2026 |
| T4 | 95/5 SPY/BTC | 95% SPY, 5% BTC | the schedule chosen for T3; a band is scaled to half the sleeve (BTC outside 2.5-7.5%) | Dec 2021 - Nov 2026 |
| T5 | 90/10 SPY/SOL | 90% SPY, 10% SOL (unstaked) | the schedule chosen for T3 (SOL has only 15 months before the scored years, too few to choose its own) | Dec 2021 - Nov 2026 |

**Why these.** The brief fixes the five. The lazy portfolios have no tuning: each uses the rule its followers use
(60/40: once a year; the permanent portfolio: Browne's 15/35 band), fixed here before any data. Quarterly = the last
close of March, June, September and December; monthly = every month's last close. A rebalance sets every part back
to its target weight.

**Reported, no verdict (they can't "pass"):**
- All-weather-style mix (the popular retail version): 30% SPY, 40% TLT, 15% IEF (7-10 year Treasuries), 7.5% GLD,
  7.5% DBC (commodities), once a year, Jan 2007 - Nov 2026.
- 60/40 with BND instead of AGG (from BND's first full month, May 2007); 60/40 with Vanguard's index mutual funds
  VFINX / VBMFX from the first full month both have on Yahoo (VBMFX began in Dec 1986; long context; distributions
  reinvested, the funds' own fee inside the price).
- Every portfolio under every schedule: monthly, quarterly, once a year, a 5-point band checked monthly (for the
  permanent portfolio also Browne's band; for the crypto mixes the band is "half the sleeve"), and the band checked
  at every daily close.
- The crypto mixes on the fit years (with the choice) and the lazy portfolios on the crypto mixes' scored years.
- 100% BTC, 100% SOL, SOL with a flat 5% a year staking yield added (an approximation), 100% AGG/TLT/GLD/T-bills.
- Sensitivities: crypto costs of 0.6% a side (a retail exchange's taker fee) and zero costs; bootstrap blocks of 3
  and 12 months.

## 2. Data (public, keyless, about one request a second, generic User-Agent "research-script")

| What | Source | Expected span |
|---|---|---|
| Daily close (split-adjusted), adjusted close, dividends: SPY, AGG, BND, TLT, IEF, GLD, IAU, DBC, BIL, VFINX, VBMFX; ^IRX (13-week T-bill yield); BTC-USD and SOL-USD (checks only) | Yahoo chart API `query1/2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | first trade to Nov 27, 2026 |
| BTCUSDT and SOLUSDT daily candles | `data.binance.vision/data/spot/monthly/klines/<SYM>/1d/` (+ `daily/` for Nov 2026) | BTC Aug 2017 on, SOL Aug 2020 on |
| BTC and SOL PriceUSD (daily reference rate) | Coin Metrics community API `community-api.coinmetrics.io/v4/timeseries/asset-metrics` | BTC 2014 on, SOL 2020 on |

Raw files go to `/tmp/.../scratchpad/r8lazy/<source>/` (one new, empty folder per source), never the repo; deleted
at the end. Nov 2026 ends at the close of Nov 27 (the last day with both a US close and a published Binance daily
file at the time of writing).

**BTC series (fixed now):** Binance BTCUSDT daily close from Aug 17, 2017; before that, Coin Metrics' PriceUSD,
spliced by returns. SOL: Binance SOLUSDT. Cross-checks: Coin Metrics against Binance on every common day, Coin Metrics
against Yahoo's BTC-USD in 2014-2017, Yahoo's SOL-USD and Coin Metrics' SOL against Binance. **Data rule:** if two
sources' month-end prices differ by more than 1% at more than 5% of common month-ends, or Yahoo's close-plus-
dividends total return drifts from its adjusted close by more than 0.2% in any year, I stop, find out why and log the
fix as an amendment before any comparison. Checks report agreement statistics only (`checks.json`).

## 3. Definitions

- **Calendar.** US trading days (SPY's). On each, an ETF is valued at its close; a coin at its Binance daily close
  of that UTC date (about 3-4 hours after the US close). Month-end = the month's last US trading day; crypto's
  month-end price is its close on that same date, so both legs of a rebalance trade on the same day.
- **Total return.** Daily return = (close + dividend on its ex-date) / previous close - 1. Dividends are reinvested in
  the same fund at no cost. The funds' fees are inside their prices.
- **T-bills.** Accrual of the previous trading day's ^IRX / 100 / 252 per trading day. As the risk-free rate for
  Sharpe: that accrual. As a holding (the permanent portfolio's T-bill part, the same-volatility mix): that accrual
  less 0.10% a year (about the fee of a T-bill ETF such as BIL or SGOV), traded like an ETF. BIL's own total return
  is a check.
- **Simulation.** Start with $2,000 at the target weights at the window's first close (the start month's previous
  month-end). Between rebalances the number of units is fixed (dividends reinvested). On a rebalance date, at that
  close, every part is set back to its target weight. **Costs (fixed now):** every trade pays, on its dollar size,
  0.02% a side for an ETF (SPY, AGG, BND, TLT, IEF, GLD, DBC, the T-bill part), and for crypto 0.10% exchange fee
  plus slippage, 0.05% for BTC and 0.10% for SOL (0.15% and 0.20% a side in all). The first purchase pays the same
  costs in every strategy (SPY alone too); there is no final sale. Money moving between broker and exchange is
  assumed free and instant (stated as a limit). The mutual-fund context mix pays no costs.
- **Never rebalanced** = the same start, the same first purchase, then held unchanged to the end.
- **Same-volatility mix (the "less stock" null).** w = min(1, the portfolio's monthly volatility / SPY's, same
  months); w in SPY and 1 - w in the T-bill holding, rebalanced monthly with ETF costs.
- **Monthly return** = month-end value / previous month-end value - 1. **CAGR** = (product of 1 + monthly
  return)^(12 / months) - 1. **Volatility** = standard deviation of monthly returns x sqrt(12). **Sharpe** = mean /
  standard deviation of monthly returns over T-bills x sqrt(12). **Worst drawdown** = the largest fall from a high
  on daily values (% and $ on $2,000). **End value** of $2,000. **Rebalancing bonus** = CAGR(rebalanced) - CAGR(never
  rebalanced), and the end values' difference in dollars. **Rebalance trades a year** = number of rebalances and of
  single-fund trades per year; **their cost** in $ in total and in % a year (total cost / average value / years).
- Calendar-year returns; for the lazy portfolios 2008, 2020 and 2022 shown on their own (return and worst fall).

## 4. Choosing the crypto schedule (fit years Jan 2015 - Nov 2021, 83 months)

On the fit years, 90/10 SPY/BTC is run with each candidate (monthly, quarterly, 5-point band checked monthly), with
costs. **The choice = the candidate with the highest Sharpe**; a tie (within 0.005) goes to the one with fewer trades.
The choice is written to `frozen.json` and committed before any month after Nov 2021 of any portfolio is computed.
95/5 BTC and 90/10 SOL use the same choice (95/5's band is half its sleeve). The fit-year numbers of all three
candidates, of 95/5 and of SOL (Sep 2020 - Nov 2021 only), are reported.

## 5. The test and the bar (fixed now)

k = 5, level **P < 0.05 / 5 = 0.01**, one-sided. A portfolio **passes** only if both:
1. its Sharpe beats 100% SPY's on the scored months, P_boot < 0.01;
2. its Sharpe beats the same mix never rebalanced, P_boot < 0.01.

**P_boot:** a circular block bootstrap over months (blocks of 6, 10,000 resamples, seed 20261130). Each resample
draws months of the assets' monthly returns together (SPY, the other parts, T-bills), keeps each position's calendar
month (for "quarterly" and "once a year"), and re-runs every strategy on the resampled path, costs and bands
included, so the never-rebalanced mix drifts on each path as it would. d = observed Sharpe difference;
P = (1 + #{d* - d >= d}) / 10,001. The rebalancing bonus (CAGR difference) gets the same P, reported, not part of
the bar.

**Verdicts:** "better" (passes); "safer for less" (fails, but lower volatility AND smaller worst drawdown than SPY;
the trade-off is put in dollars against the same-volatility mix); "no evidence" otherwise. A sign of the bonus
(positive or negative) is reported as "rebalancing helped / cost" only with its P. Five years is short: with monthly
data, beating SPY's Sharpe at P < 0.01 needs a large gap (about 0.3-0.5 in Sharpe, a rough guess; the bootstrap's
spread is reported), so a "no" says "not shown", not "proven worse".

**Expected before data (general knowledge):** stock-bond rebalancing bonuses are small (tenths of a percent a year),
and when stocks beat bonds the never-rebalanced mix drifts to more stock and usually ends with more money; for
volatile, weakly correlated assets the bonus can be larger. In 2022 stocks and bonds fell together.

## 6. What gets reported (RESULTS.md, TABLES.md, results.json)

For every portfolio and its nulls: end value of $2,000, CAGR, volatility, Sharpe, worst drawdown (% and $), the
rebalancing bonus (% a year and $), rebalances and trades a year and their cost, calendar-year returns, the P values,
the verdict. The comparison with holding SPY, BTC or SOL alone, staking SOL (~5% a year) and the memecoin rule (about
-5% a trade, a number from the brief; no bot data is opened). What a beginner would actually do with $700-$2,000
(which funds, how often, minimum trade sizes, taxes on rebalancing in general terms; no country assumed). If a
portfolio passes: a forward paper test is sketched (proposed only, nothing built).

## 7. Order of work and commits

1. This plan (commit, before any data). 2. `fetch.py` downloads; `checks.py` writes `checks.json` (agreement only).
3. `selftest.py`: the simulator (daily and monthly agree; costs; bands; never-rebalanced), the bootstrap. 4.
`train.py` on the fit years writes `frozen.json` (commit). 5. `score.py` and `report.py` committed before the single
scoring run; then `results.json`, `TABLES.md`, RESULTS.md (commit).

**Known before starting (not from this data):** the "The answer" sections of rounds 5-8 were skimmed as the brief
asks; they quote SPY, BTC and SOL returns over overlapping windows (e.g. BTC and SOL from Dec 2022, BTC bought in Oct
2025 down 46%, SOL bought in Jan 2025 down 70%). From general knowledge: BTC was near $57,000 at the end of Nov 2021,
fell to about $16,000 in late 2022 and peaked above $120,000 in 2025; SOL fell from about $200 to under $10 in 2022
and rose near $290 in Jan 2025; stocks and bonds both fell in 2022; gold rose strongly in 2024-2025. So a rebalanced
crypto sleeve over Dec 2021 - Nov 2026 is likely to have bought low in 2022 and sold high later. The variants were set
by the brief, the schedules here and in section 4 by convention, before any data.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 21:09 | **The data rule fired for BTC** (`checks.json`): Coin Metrics and Binance differ by more than 1% at 7 of 112 common month-ends (6.2%; Nov 2017, Dec 2017, Jan 2018, Oct 2018, Nov 2018, Apr 2019, Jun 2022), and Coin Metrics and Yahoo's BTC-USD at 3 of 35 month-ends in Sep 2014 - Aug 2017 (8.6%). Why: Binance quotes BTC in USDT, which traded off $1 in late 2018 and April 2019; venue premia in the Dec 2017 - Jan 2018 boom; and different end-of-day snapshots on fast days (Jun 30, 2022: Coin Metrics 3.1% below Binance, Yahoo in between). No source is broken: the mean monthly-return gap is 0.3-0.5 points and the signs are mixed. **Fix:** the planned series stays (Binance from Aug 17, 2017, Coin Metrics before); two source sensitivities are added with no verdict, BTC from Coin Metrics throughout and from Yahoo's BTC-USD throughout, both for the fit-year choice (reported; the frozen choice is the planned series') and for T3 and T4 (with P values). If another source would change a verdict, RESULTS says so. SOL passed the rule (Coin Metrics 3.9%, Yahoo 0%). | Yes: only agreement statistics and the signed price gaps at the flagged month-ends were looked at; no portfolio or strategy return had been computed. |
| Nov 30, 21:09 | The daily calendar started at SPY's first day (Jan 29, 1993), which would have cut the VFINX/VBMFX context to 1993. The calendar is now SPY's plus VFINX's trading days, so the context starts with VBMFX's first full month (Jan 1987) as planned. No test changes. | Yes. |
| Nov 30, 21:12 | After the single scoring run (21:11), `extra.py` adds descriptive numbers only, no test or verdict: for each test, where the observed Sharpe gaps and rebalancing bonus sit among the 10,000 reshuffled histories (the same resamples), not centred on the observed value; and the last prices (for the small-account section). It showed the plan's centred bootstrap P is misleading for the rebalancing bonus (P 0.0001-0.0004 for the crypto mixes, while reshuffled histories average a bonus of about zero and reach the observed one 8-11% of the time) and too generous for "vs never" (the permanent portfolio's P 0.0095 against 14%). The registered P values and verdicts are reported unchanged (none passed either way), with these positions next to them. | No: added after the results were seen; descriptive only. |
