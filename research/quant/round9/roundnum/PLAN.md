# Round numbers as support and resistance: BTC, ETH, SOL, SPY, QQQ (plan)

Written Dec 1, 2026, 14:00-14:11 UTC, before any price, rate or level file was downloaded or read. Anything changed
later goes in the Amendments table at the end, with the time and whether it was decided before any of its data was
read.

Long only for every trading rule, spot only, no leverage, no shorting. Nothing is built or traded. Nothing here
touches the bot, its data or any memecoin.

## 1. The question and the papers

Traders say round numbers ($100,000 BTC, $5,000 ETH, $500 SPY) act as support and resistance. Carol Osler found
this in currencies:

- Osler (2000), "Support for Resistance: Technical Analysis and Intraday Exchange Rates", FRBNY Economic Policy
  Review 6(2): published support/resistance levels stopped intraday trends more often than arbitrary levels did.
- Osler (2003), "Currency Orders and Exchange Rate Dynamics: An Explanation for the Predictive Success of Technical
  Analysis", Journal of Finance 58(5): take-profit orders cluster at round numbers (so trends reverse there more
  often) and stop-loss orders cluster just beyond them (so moves speed up after a round number is crossed). Her test
  compared round levels with arbitrary levels placed a fixed distance away on the same price path.
- Related: Donaldson and Kim (1993, JFQA) on price barriers at round Dow levels; Urquhart (2017, Economics Letters)
  on prices clustering at round numbers in Bitcoin.

Questions: (1) Do prices bounce off round numbers more often than off arbitrary levels nearby? (2) Do they move
faster in the crossing direction after crossing one? (3) Does a simple long-only rule built on either (buy the first
touch of a round support; buy a confirmed upward cross; buy a confirmed new all-time high) beat arbitrary levels,
random entries, T-bills and holding, after costs, on a period not used to choose anything?

## 2. Data (public, keyless; gently; generic User-Agent "research-script/1.0")

Raw files go in `$R9_SCRATCH/<source>/` (a new empty folder per source; the scratch root is read from the
environment variable R9_SCRATCH and is never written into a committed file). Nothing raw is committed; raw files are
deleted at the end.

| Use | Source | Notes |
|---|---|---|
| BTCUSDT, ETHUSDT (Aug 2017 - Nov 2026), SOLUSDT (Aug 2020 - Nov 2026), 5-minute spot klines | `https://data.binance.vision/data/spot/monthly/klines/<SYM>/5m/<SYM>-5m-<YYYY-MM>.zip`; daily files (`.../spot/daily/klines/...`) for any month without a monthly file yet | SHA-256 checked against each `.CHECKSUM` file; at least 1 s between requests. USDT prices are read as dollars (they are the numbers Binance traders see). From 2025 the archive's timestamps are in microseconds; handled. |
| SPY, QQQ daily open/high/low/close (unadjusted traded prices) | Nasdaq: `https://api.nasdaq.com/api/quote/<T>/historical?assetclass=etf&fromdate=2000-01-01&limit=9999&todate=2026-12-01`, through curl, at least 2 s between requests | Earlier studies got about 10 years (from Nov 28, 2016). Daily bars only (no keyless intraday history). |
| T-bills | US Treasury daily bill rates CSV (home.treasury.gov), 4-week coupon-equivalent rate (13-week if the 4-week is missing on a day), 2016-2026 | Accrued per calendar day; FRED is not used. |

Events for BTC and ETH count from Jan 1, 2018 (the months before only seed volatility and the all-time high). SOL
counts from its 31st day of data, SPY and QQQ from their 31st trading day.

**Data checks (mechanical, no rule computed; stop and amend if one fails):** crypto: no duplicate or misaligned
5-minute timestamps, no price <= 0, high >= max(open, close) and low <= min(open, close) on every bar, missing bars
under 1% of the expected count (gaps over 30 minutes listed, never filled); ETFs: no gap over 5 calendar days except
known market closures, no daily move beyond 15%, SPY and QQQ share at least 99% of dates; T-bills: a rate in every
month. Results go to `checks.json`.

## 3. Definitions (all fixed here)

**Bars.** Crypto: 5-minute bars, UTC days. SPY/QQQ: daily bars, trading days. All decisions use closes, so the order
of events inside a bar never matters, except "touch", which uses the bar's high or low.

**Volatility.** sigma = standard deviation of the last 30 daily log returns (crypto: UTC-day closes; ETFs: trading-day
closes), ending the day before; it applies to every bar of the day. X = kappa x sigma, with kappa in
{0.25, 0.5, 1.0} (chosen on the fit period, see section 5).

**Levels (the "fine" grid; spacing S).** BTC 1,000; ETH 100; SOL 10; SPY 10; QQQ 10. Round levels are k x S.
Descriptive only: the "coarse" grid (BTC 10,000; ETH 1,000; SOL 100; SPY 100; QQQ 100).

**Non-round levels (Osler's null).** The same grid shifted by a fixed fraction of the spacing: (k + f) x S with
f in {0.163, 0.337, 0.409, 0.591, 0.663, 0.837} (six control grids; symmetric around 0.5, at least 0.08 x S away from
the half and quarter points, and none a round number at a finer scale, e.g. BTC 61,163 or SPY 504.09). The control
side of every comparison pools the six.

**Random levels (the uncentred position for levels).** 200 more shifted grids, f drawn uniformly from [0.1, 0.9]
with at least 0.06 between f and 0.25, 0.5 and 0.75 (seed 20261201). Placebo position = share of the 200 whose
statistic is at least the round grid's (with +1 in numerator and denominator).

**Touch and bounce (question 1).** For a level L, approaching from below (a resistance test):
- *Armed* when a bar closes at or below L x (1 - X).
- *Touch*: the first later bar whose high reaches L x (1 - X/10). Then disarmed until a later close at or below
  L x (1 - X) again (so only the first touch after a real approach counts).
- *Race* on closes from the touch bar's close (included): **bounce** if a close at or below L x (1 - X) comes first,
  **cross** if a close at or above L x (1 + X) comes first, **unresolved** if neither within 3 days (crypto) or 10
  trading days (ETFs). X is fixed at the touch.
- Approaching from above (a support test) is the mirror image (armed by a close at or above L x (1 + X), touch when
  the low reaches L x (1 + X/10), bounce = a close at or above L x (1 + X) first).
- **Bounce rate** = bounces / (bounces + crosses). Unresolved touches are counted and reported, not used.

**Cross and speed (question 2).** For a level L, from below: armed as above; **cross** = the first later close at or
above L x (1 + X/10); then disarmed until a close at or below L x (1 - X). From above: the mirror image. **Speed** =
the log move from the cross close over the next h bars, signed in the crossing direction, divided by sigma
("continuation"). h: crypto one of {15 minutes, 1 hour, 4 hours} (chosen on the fit period); ETFs 1 trading day.
Also reported: the unsigned size of the move.

**All-time high.** ATH at a bar = the highest high of all earlier bars in the data (from Binance's first month for
crypto, from Nasdaq's first day for ETFs; QQQ's and SPY's pre-2016 highs are below their 2024+ prices, so every
scored ATH is real). Cross from below as above (armed by a close at or below ATH x (1 - X), event at the first later
close at or above ATH x (1 + X/10)). Its non-round null: the same rule at ATH x (1 - m x g), m = 1..6, where
g = 0.5 x the asset's median daily sigma over the fit period; random levels: m drawn uniformly from [0.5, 6.5]
(200 draws).

## 4. Trading rules (long only; spot; one position at a time per asset)

Entry at the close of the event bar. Exit at the first close at or above entry x (1 + X) (target) or at or below
entry x (1 - X) (stop), else at the close 3 days later (crypto) or 10 trading days later (ETFs); X fixed at entry.
A signal while the asset already holds a position is skipped.

- **R1, fade the touch (buy at support):** event = a round-level touch from above (question 1's support test).
- **R2, follow the cross:** event = a round-level upward cross (question 2's cross from below).
- **R3, all-time high breakout:** event = an upward cross of the all-time high.

**Costs (per side).** Crypto: 0.10% Binance spot taker fee (regular user, no BNB discount;
https://www.binance.com/en/fee/schedule) + 0.05% slippage = 0.15% a side, 0.30% a round trip. ETFs: 0.02% a side
($0 online commission at major US brokers; about 0.002% half-spread on SPY/QQQ; the SEC fee of about 0.003% on
sales; the rest is room for the closing auction). Sensitivity (reported, not tested): no costs, and 0.075% + 0.02%.

**Portfolio (the level the trading tests are judged at, so overlapping trades are handled).** Five sleeves (BTC,
ETH, SOL, SPY, QQQ), 20% each, rebalanced daily. A sleeve holds its asset during a trade and earns the T-bill rate
otherwise. Daily marks: crypto at 00:00 UTC, ETFs at the close (0 on non-trading days). Before SOL's data starts its
sleeve is cash (fit period only). Excess return = portfolio daily return - T-bill daily return.

**Random entries (null).** For each asset, as many entry times as the round rule's raw signals in the period, drawn
uniformly over the period's bars, then the same skip rule, exits and costs; 1,000 portfolios (seed 20261202).
Position = share with total net return at least the rule's.

**Holding (benchmark, not a test).** Buy and hold each asset, and the equal-weight five-asset basket (rebalanced
daily), one round trip of costs; ETF holding is price only (dividends would add about 1.3% a year for SPY, 0.6% for
QQQ; stated where compared).

## 5. Time split and fitting

- **Fit period:** data start - Dec 31, 2023 (BTC/ETH 6 years from 2018; SOL 3.3 years; SPY/QQQ about 7 years).
  **Scored period:** Jan 1, 2024 - the last data day (about Nov 30, 2026; 2.9 years), read once. The fit scripts get
  data truncated at Dec 31, 2023 23:59 UTC, so nothing in them can see the scored period.
- **What the fit chooses** (nothing else is tuned):
  - T1: kappa in {0.25, 0.5, 1.0}, the largest fit-period z = statistic / bootstrap standard error.
  - T2: kappa in {0.25, 0.5, 1.0} x crypto horizon in {15 min, 1 h, 4 h}, the largest z.
  - T3-T5: kappa in {0.25, 0.5, 1.0}, the largest min(z_a, z_b) of the fit-period portfolio (z_a: excess over
    T-bills; z_b: round minus non-round levels).
  - If every candidate has z <= 0, kappa = 0.5 (and 1 h) by default. Ties go to 0.5.
- The choices go into `frozen.json`, committed before `score.py` runs.

## 6. The tests (k = 5; each at P < 0.05/5 = 0.01, one-sided)

| # | Test | Statistic (scored period) |
|---|---|---|
| T1 | Bounce at round levels | Equal-weight mean over the 5 assets of (round bounce rate - non-round bounce rate), both directions pooled |
| T2 | Speed after a cross | Equal-weight mean over the 5 assets of (round mean continuation - non-round mean continuation), in sigma units |
| T3 | R1 fade the touch | Portfolio, see bar |
| T4 | R2 follow the cross | Portfolio, see bar |
| T5 | R3 all-time high breakout | Portfolio, see bar (the non-round null = ATH x (1 - m g)) |

**Bootstrap.** Moving blocks of 20 calendar days over the scored period's days, the same days for all assets (keeps
the assets' links), 10,000 resamples (seed 20261203). T1/T2 recompute the rates and means from the resampled days'
event counts and sums. P = share of centred resamples (statistic* - statistic) at or above the statistic.
**Uncentred position** = share of resamples whose statistic* is at or below 0.

**The bar (all must hold; at least 30 scored events or trades in total, else "too few to judge").**
- T1, T2: statistic > 0, bootstrap P < 0.01, and placebo position <= 0.05 among the 200 random level grids.
- T3-T5: (a) mean daily excess return over T-bills > 0 with P < 0.01; (b) mean daily (round - non-round) portfolio
  return difference > 0 with P < 0.01; (c) placebo position <= 0.05 among the 200 random-level portfolios (by
  total net return).
- Practical bar (reported, not a test): a passing rule is called "worth trying on paper" only if its scored Sharpe
  ratio also beats holding the five-asset basket; otherwise "real but not worth doing".
- Anything that passes still needs a registered forward paper test (the owner's yes) before any money.

## 7. Self-test (before the fit; on synthetic prices only)

- 40 synthetic random-walk histories (5-minute bars, 3 years, daily sigma 3%, no round-number effect): T1 and T2
  statistics should centre on 0 and the bootstrap should reject at about the nominal rate (at most 3 of 40 at 0.05).
- One history with a planted effect (a touch of a round level reverses with 20% extra probability): T1 must detect
  it (P < 0.01).
- The trading pipeline on a null history must not pass T3-T5.
Results go to `selftest.json`. If the self-test fails, the code is fixed (amendment) before the fit.

## 8. What gets reported (RESULTS.md, TABLES.md, results.json)

Bounce rates and post-cross speeds at round vs non-round levels per asset (fine and coarse grids; fit and scored
periods; event counts and unresolved shares); the five frozen tests on the scored period once (statistic, P, the
uncentred position, the placebo position, pass/fail); for the rules: trades, win rate, mean net per trade, the
portfolio's CAGR, Sharpe, worst drawdown, vs non-round levels, random entries, T-bills, holding BTC/SOL/SPY and the
basket, staking SOL (~5% a year) and the memecoin rule (~-5% a trade); dollars on $2,000; cost sensitivity.

## 9. Files

`common.py` (paths, constants, loaders), `fetch.py` (downloads), `prepare.py` (bars, sigma, checks), `engine.py`
(events, races, trades, portfolios, bootstrap), `selftest.py`, `fit.py` (writes fit_results.json and frozen.json),
`score.py` (the one scored run; results.json), `report.py` (TABLES.md).

## Amendments

| # | Time (UTC) | Change | Before any of its data was read? |
|---|---|---|---|
| 1 | Dec 1, 14:20 | T2's speed is divided by sigma x sqrt(h / 1 day) (the standard deviation of a move of that length), not by daily sigma, so crypto 1-hour moves and ETF 1-day moves are on one scale in the equal-weight mean | Yes (no asset price read yet; only the files' layout) |
| 2 | Dec 1, 14:20 | The fit-period portfolios for T3-T5 run Jan 1, 2018 - Dec 31, 2023 (the ETFs' 2017 events are used only in T1/T2's fit) | Yes |
| 3 | Dec 1, 14:20 | Self-test: the planted effect is "the first touch after arming turns back with probability 0.2 and is pushed X back"; a first version (a barrier that reflects every crossing in both directions) gives no first-touch excess by symmetry and was replaced (synthetic data only) | Yes |
| 4 | Dec 1, 14:20 | The header's writing time corrected to 14:00-14:11 UTC (the plan was committed at 14:11) | Yes |
| 5 | Dec 1, 14:25 | Data check: BTC and ETH have 241 bars (Feb 9 09:58 - Feb 10 05:58, 2018, after Binance's 34-hour outage) that start 3 minutes off the 5-minute grid. They are real 5-minute bars and are kept; the check now allows off-grid bars below 0.1% (fit period only) | No: decided after the check listed them; no rule or outcome had been computed |
