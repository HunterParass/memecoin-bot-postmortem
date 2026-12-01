# The Coinbase premium: the plan, fixed before any premium or return was computed (Dec 1, 2026)

**Question.** Traders quote the "Coinbase premium" (BTC's price on Coinbase in US dollars minus Binance's BTC/USDT
price) as a sign of US institutional buying or selling. (a) Does it predict BTC's, ETH's or SOL's return over the next
1-24 hours or 1-7 days well enough that a long-only rule (hold while the premium is positive or high, else cash) or a
long/short perpetual-futures rule beats holding after costs, on years the rule was not tuned on? (b) Is the gap itself
ever large enough, after fees and transfer times, to buy on one venue and sell on the other?

Written at 00:05 UTC on Dec 1, 2026, before any price history was downloaded. Probing showed only metadata:
Coinbase Exchange's public API answers for BTC-USD, ETH-USD, SOL-USD and USDT-USD (status "online"; USDT-USD's
price step is 0.00001) and has **no USDC-USD market** (404: Coinbase converts USDC and US dollars 1:1 instead);
data.binance.vision lists hourly spot files for USDCUSDT from 2018-12 (90 monthly files to 2026-10, so a few months
are missing), BUSDUSDT 2019-09 to 2023-12, SOLUSDT from 2020-08, SOL's perpetual from 2020-09, BTC funding from
2020-01, and 1-minute premium-index files. **No price, premium, funding rate or return of any kind had been read.**
Anything changed later goes in the Amendments table at the end, with the time and whether it was decided before any
of its data was read.

Nothing is traded. No account, key or login is used. Memecoins and the owner's bot are left out entirely.

Known beforehand (honesty): from this project's earlier studies (read before this plan): holding BTC on Binance
turned $2,000 into about $3,182 from Dec 2023 to Nov 2026 (round 8 positioning) and about $7,046 from Dec 2022
(round 8 kimchi); crowding signals, clock patterns and the Korean premium all failed to beat holding. From general
knowledge (not from this data): the Coinbase premium is a popular chart (CryptoQuant's "Coinbase Premium Index",
which uses Binance's BTC/USDT price with USDT taken as $1); commentators read it as bullish in early 2024 around the
US spot-ETF launch and bearish in some 2024-2025 sell-offs; USDT traded below $1 for a few days in May 2022 and above
$1 during the USDC wobble of March 2023; the Oct 10, 2025 crash was a record liquidation day.

## 1. Definitions

- **Hourly premium** of coin c (BTC, ETH, SOL) at UTC hour h:
  `p(c,h) = C(c,h) / (B(c,h) x U(h)) - 1`, where
  - C = Coinbase c-USD close of the 1-hour candle starting at h (the last trade before h+1);
  - B = Binance c-USDT close of the 1-hour spot kline opening at h (the same instant);
  - U(h) = **US dollars per USDT** at hour h: **Coinbase's own USDT-USD hourly close** (the price at which a Coinbase
    user actually swaps USDT and dollars). Before USDT-USD's first Coinbase candle, and in any hour it is missing:
    `1 / (Binance USDCUSDT hourly close)` (USDC counts as exactly $1 because Coinbase converts USDC and dollars 1:1
    with no market in between). If both are missing, the last U within the previous 6 hours; else the hour has no
    premium.
  - p > 0 means the coin costs more on Coinbase (US buyers paying up).
- **USDT's own small deviations** are kept, hour by hour, not smoothed: they are a real part of the price a dollar
  holder pays on Binance. To show how much they matter, the **raw premium** `C / B - 1` (USDT taken as $1, the way
  the popular chart computes it) is reported next to it, and so is U - 1 by year. The rules use the adjusted premium;
  each frozen rule is also run on the raw premium (shown, no verdict).
- **Missing candles.** Coinbase and Binance omit candles for hours with no trade or an outage. An hour with C or B
  missing has no premium; it is never filled. Signals average whatever premium hours exist in their window (at least
  half of them; else the signal is missing and the position stays as it was).
- **Daily premium** P(c,d) = the mean of p(c,h) over UTC day d's hours (at least 12 hours; else missing).
- **Prices for returns.** Binance spot: the open of each hourly kline (the first trade after the hour starts); a
  missing kline takes the last earlier open (so the position simply rides through an outage). Perpetuals: the same
  with Binance USD-M perpetual hourly klines. Daily rules use the 00:00 UTC opens.

## 2. Timing: what is known when

- **Hourly rules.** The signal at hour h uses premium hours up to and including h (closes known at h+1:00). The new
  position is taken at the open of Binance's kline starting at h+1 and earns `open(h+2) / open(h+1) - 1`. The signal
  reads the closes; the trade is at the next kline's first trade, so the bid-ask bounce in the signal does not leak
  into the return.
- **Daily rules.** The signal of day d uses day d's premium hours (all known at 00:00 of d+1). The position is taken
  at the 00:00 UTC open of d+1 and held to the 00:00 open of d+2.
- **Perpetual funding** at a settlement instant t_f is charged to the position held over the hour (or day) that ends
  at t_f (the trade at t_f is made just after the snapshot). A long pays a positive rate, a short receives it.
- **November 2026 funding.** The monthly funding file for November is not published. As in round 8's positioning
  study: rebuild each settlement from Binance's 1-minute premium index (funding = time-weighted average premium P,
  weights 1..n through the interval, + clamp(0.01% - P, -0.05%, +0.05%), times N/8 for an N-hour interval), checked
  against the real settlements of Sep 1 - Oct 31, 2026 before any return: if the correlation of daily sums is >= 0.95
  and the median absolute error per settlement <= 0.0005 percentage points, the rebuild is used from the first
  settlement after the October file ends; otherwise the perpetual rules' scored period ends Oct 30, 2026 00:00 UTC
  (the last whole week; the spot rules are unaffected) and this is logged.

## 3. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source | Span |
|---|---|---|
| Coinbase BTC-USD, ETH-USD, SOL-USD, USDT-USD hourly candles | `api.exchange.coinbase.com/products/<id>/candles?granularity=3600` (300 a request) | 2019-09-01 (warm-up) or listing, to 2026-11-29 |
| Binance spot BTCUSDT, ETHUSDT, SOLUSDT, USDCUSDT 1h klines | data.binance.vision `spot/monthly/klines/<S>/1h/` (to 2026-10) and `spot/daily/` (Nov 1-29, 2026) | 2019-09 or listing |
| Binance USD-M perpetual BTCUSDT, ETHUSDT, SOLUSDT 1h klines and funding | `futures/um/monthly/klines/<S>/1h/`, `futures/um/daily/...` (Nov 2026), `futures/um/monthly/fundingRate/<S>/` | 2020-01 (SOL 2020-09) |
| Binance 1-minute premium index (November funding rebuild and its check) | `futures/um/monthly/premiumIndexKlines/<S>/1m/` (Sep, Oct 2026), `daily/` (Nov 1-29) | Sep-Nov 2026 |
| Minute candles for the arbitrage view (variant 5): Coinbase BTC-USD and USDT-USD (`granularity=60`), Binance BTCUSDT and USDCUSDT 1m daily files | as above | the sample days below |

**Minute sample days (fixed now).** (1) One random day per month, Jan 2020 - Nov 2026 (83 days), drawn by
`numpy.random.default_rng(20261201)` (a uniform day of each month; November 2026 limited to days 1-29). (2) Event
windows of three UTC days: the COVID crash (Mar 11-13, 2020), the May 2021 crash (May 18-20, 2021), Terra/UST and the
USDT wobble (May 11-13, 2022), FTX (Nov 8-10, 2022), the USDC wobble (Mar 10-12, 2023), the US spot-ETF launch
(Jan 10-12, 2024), the yen-carry crash (Aug 4-6, 2024), the US election (Nov 5-7, 2024), the Oct 10, 2025 crash
(Oct 10-12, 2025). (3) After the scored run (descriptive only): the UTC days holding the 10 largest absolute hourly
BTC premia of 2020-2026.

Raw files go to the scratch folder (`.../scratchpad/r8cbpremium/<source>/`, one new empty folder per source), never
the repository, and are deleted at the end.

**Checks before any premium or return (written to `checks.json`; prices and conversion rates only):** rows and
missing hours per series and period; the first candle of each Coinbase product; the two USDT-to-dollar routes
compared on the hours both exist (Coinbase USDT-USD close vs 1 / Binance USDCUSDT close); the November funding
rebuild check. **Data rules fixed now:** (a) if the two USDT routes differ by more than 0.2% on more than 2% of common
hours, stop and find out why before going on (logged as an amendment); (b) a series with more than 2% of its hours
missing in a period it is used for is reported, and if more than 5%, that coin-period is dropped (amendment);
(c) premium hours beyond +-5% are counted and listed in the results (kept: a trader would have seen them too).

## 4. Time split

- **Fit period:** decision hours from 2020-01-03 00:00 UTC (a Friday) to 2023-12-01 00:00 UTC = **204 whole weeks**
  (SOL: from the first Friday at least 90 days after SOL's first premium hour). `fit.py` cuts **every** input series at
  2023-12-01 00:00 UTC before computing anything, writes `fit_results.json` and `frozen.json`, and is committed before
  any scored number exists. Data from Sep-Dec 2019 serve only as signal warm-up.
- **Scored period, computed once:** 2023-12-01 00:00 UTC to 2026-11-27 00:00 UTC = **156 whole weeks** (Friday to
  Friday; 1,092 days; 26,208 hours). It includes the US spot-ETF era (trading from Jan 11, 2024). Signals may look
  back into the fit years; returns count only inside the scored period.
- The descriptive numbers (the premium over time, events, correlations, the arbitrage view) cover 2020-2026, shown
  by era and year; they are computed by `score.py` after the freeze. Eras: **E1** 2020-01-01 to 2021-12-31, **E2**
  2022-01-01 to 2023-11-30, **E3** 2023-12-01 to 2026-11-26 (the scored, ETF era).

## 5. The variants (k = 5; four can pass, the fifth is descriptive)

Signals (premium in fractions; 0.05% = 0.0005):
- `S_L(h)` = the mean of p over hours h-L+1..h (hourly rules); `D_L(d)` = the mean of the daily premium over days
  d-L+1..d (daily rules).
- **Level** form: the signal itself. **Relative** form: the signal minus the median premium of the 720 hours (hourly)
  or 90 days (daily) just before its window (at least two-thirds present).
- **Forms of trading:** *spot long-only* (in the coin on Binance spot while the condition holds, else USDT) and
  *perp long/short* (long the Binance USD-M perpetual while the condition holds, short it otherwise, 1x the account).

1. **BTC, hourly decisions: hold while the premium is above X.** Grid: form {spot, perp} x L {1, 6, 24} hours x
   threshold {level X in -0.05%, 0, +0.05%, +0.10%; relative X in 0, +0.05%} = 36 candidates.
2. **BTC, daily decisions: the same.** Grid: form {spot, perp} x L {1, 7} days x the same six thresholds = 24.
3. **ETH and SOL, daily decisions.** For each coin separately: the daily grid of variant 2 x signal source {the coin's
   own Coinbase premium, BTC's premium} = 48 candidates per coin. Each coin has its own test at P < 0.005 (half the
   variant's level), and the variant passes if either coin passes.
4. **BTC, "the premium flips negative" exit rule (spot only, hourly decisions).** In BTC by default; out to USDT when
   `S_L < -Y`; back in when `S_L > Z`; in between, keep the last state. Grid: L {1, 24, 168} hours x Y {0, 0.05%,
   0.10%} x Z {0, +0.05%} = 18 candidates.
5. **The arbitrage window (descriptive only, no verdict).** How often the adjusted premium was beyond each cost
   level, how long it lasted, and what was left after costs and transfer time (section 6).

**Choice on the fit period:** for each variant (each coin in variant 3), the candidate with the highest fit-period
Sharpe ratio net of costs (weekly returns x sqrt(52)); a candidate within 0.01 of the best with fewer switches wins
the tie. Frozen in `frozen.json` with every candidate's fit numbers, whether or not any beat holding on the fit
period. A frozen rule that never switches in the scored period equals holding and fails.

**Shown on the scored period without verdict (decided now):** every other candidate's scored CAGR and Sharpe; each
frozen rule run on the raw premium (USDT = $1); holding the perpetual long (paying funding).

## 6. Costs (fixed now)

- **Spot rules:** Binance 0.10% a side on every buy or sell; no extra slippage (BTC, ETH, SOL spreads are about
  0.01%). A rule starts in USDT and pays its buys; holding pays one buy at the start; the end value is taken before
  any sale. Out of the market = USDT, earning nothing.
- **Perp rules:** 0.05% a side of the notional; a flip from long to short trades twice (0.10%); opening the first
  position costs 0.05%. Funding is paid or received as in section 2. The position is kept at 1x the account each
  hour or day (that rebalancing is not charged). The margin earns nothing.
- **The arbitrage view (variant 5),** one "crossing" = buy on the cheaper venue and sell on the dearer one:
  - *Professional* (large VIP volume on both venues, coins and dollars pre-positioned on both, no transfer per
    trade): about **0.10%** (Coinbase's top VIP taker fee is a few hundredths of a percent; Binance VIP about
    0.02-0.04%).
  - *Small account on Coinbase Advanced* (under $10,000 a month): Coinbase's entry-level taker fee has been 0.60% to
    1.20% depending on the year and region (0.90% in the US after the Sep 16, 2026 change), plus Binance 0.10%:
    about **1.0%** (shown for 0.7% and 1.3% too).
  - *Coinbase app (simple buy/sell)*: a spread of about 0.5% plus a Coinbase fee of about 1.49% from a bank balance,
    plus Binance 0.10%: about **2.1%**.
  - *Moving the coins* (no inventory on the other venue): a Bitcoin network withdrawal fee of about 0.0002 BTC and
    about **1 hour** until the coins can be sold (block confirmations plus processing); the money's way back (dollars
    to USDT on Coinbase, then a USDT transfer) about $5 a trip. Fee schedules change and differ by country: these are
    stated approximations, not quotes.
- **Capture** (variant 5): with inventory, `|p(h)|` read at the hourly close and acted on one hour later:
  `sign(p(h)) x p(h+1) - cost`; with a transfer, `(B(h+1)/B(h)) x (1 + sign(p(h)) x p(h+1)) - 1 - cost` in the
  direction of the gap (the coin's own move during the transfer included). On the minute sample days the same with
  one-minute steps (the inventory case acting one minute later).

## 7. Benchmarks, nulls and the bar (fixed now)

- **Holding:** BTC (variants 1, 2, 4), ETH and SOL (variant 3) on Binance spot over the same hours or days, one buy at
  the start. Shown for comparison, not as a bar: holding the perp long; staking SOL (about 5% a year); the memecoin
  rule (about -5% a trade).
- **Random timing:** 10,000 shuffles of the frozen rule's own spells over the scored period (in-spells and
  out-spells, or long-spells and short-spells, each put in a random order and alternated from the same starting
  state): the same time in the market, the same spell lengths and the same number of switches, costs charged the
  same way.
- **The bar:** k = 5, level **P < 0.05 / 5 = 0.01** (variant 3: **0.005** per coin), each one-sided, on the 156
  scored weeks. A variant passes only if **all** of these hold:
  1. **Return:** the rule's yearly growth (CAGR, compounding its weekly returns) above holding's, with
     **P_boot < 0.01**: a paired circular block bootstrap over weeks (blocks of 4 weeks, 10,000 resamples, seed
     20261201), centred on the observed difference d: `P = (1 + #{d* - d >= d}) / 10,001`.
  2. **Sharpe** (weekly mean / sd x sqrt(52), no risk-free rate) above holding's, with P_boot < 0.01 the same way.
  3. **Random timing:** the share of the 10,000 random timings whose CAGR, and separately whose Sharpe, is at least
     the rule's: `(1 + #) / 10,001 < 0.01` on both. This is the uncentred position (the share of random paths at
     least as good). Also reported, uncentred: the share of bootstrap resamples in which the rule did not beat
     holding (d* <= 0).
- Variant 5 is descriptive and cannot pass.

## 8. What gets reported (RESULTS.md, TABLES.md)

- **The premium over time:** by year (mean, median, 5th/95th percentile, share of hours above 0, the highest and
  lowest hour, hours beyond +-5%), adjusted vs raw, and USDT's own deviation (U - 1); daily and hourly paths around
  the events listed in section 3, with the minute peaks.
- **Its link with what comes next, by era (E1, E2, E3):** Spearman correlation of the hourly premium (and its 24-hour
  mean) with the next 1, 4 and 24 hours' return; of the daily premium with the next 1 and 7 days' return; the mean
  next-24-hour and next-7-day return by premium quintile; 95% intervals by circular block bootstrap (blocks of one
  week; four weeks for 7-day returns).
- **For each frozen rule, fit and scored:** CAGR, Sharpe, $2,000 at the end, worst fall (% and $ on $2,000), time in
  the market (or time short), switches a year, costs a year, funding a year (perp), P_boot, P_rand, the uncentred
  bootstrap share, the verdict.
- **The arbitrage view:** share of hours (and of minutes on the sample days) beyond 0.10%, 0.25%, 0.5%, 1.0% and
  2.0% by year; how often the gap was still there an hour (a minute) later; the average capture after each cost
  scenario; dollars a year on $2,000 (one trip at a time, at most one every 2 hours).
- The comparison with holding BTC and SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade); what it
  would take in practice with $700-$2,000 (no country assumed); honesty (every variant, what was seen when); limits;
  sources with URLs; files and rerun commands. If something passes: a sketch of a forward paper test (proposed only,
  nothing built).

## 9. Order of work and commits

1. This plan (commit). 2. `fetch.py` downloads; `checks.py` writes `checks.json` (prices and conversion rates only;
commit). 3. `selftest.py`: the premium formula, the timing lag, positions, costs, funding sign, the spell shuffle and
the bootstrap on synthetic data. 4. `fit.py` (fit period only) writes `fit_results.json` and `frozen.json` (commit
before scoring). 5. `score.py` runs once and writes `results.json`; `report.py` makes `TABLES.md` (commit with
RESULTS.md).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 00:05 | Housekeeping: the first download attempt wrote its log in the scratch folder's root by mistake; it was stopped after 20 seconds and the log moved to `r8cbpremium/logs/`. Downloads restarted with the logs there. | Yes (no data read). |
| Dec 1, 00:09 | Exposure note, not a change: checking download progress printed two Coinbase BTC-USD hourly candles from July 2025 (prices around $106,000). Prices only; no premium or return was computed. | - |
| Dec 1, 00:10 | Detail fixed for the minute view (variant 5, descriptive): U at a minute = the last Coinbase USDT-USD minute close within the previous 60 minutes (USDT-USD does not trade every minute); else the last 1 / Binance USDCUSDT minute close within 60 minutes; else that hour's U. A minute with a BTC close missing on either venue has no premium. | Yes: no minute data had been read. |
| Dec 1, 00:10 | Code names: `fit.py` (the fit) and `score.py` (the single scored run); the minute view is a separate script, `minute.py`, run after the scored run. | Yes. |
| Dec 1, 00:27 | Check results (`checks.json`), no change: Coinbase's USDT-USD starts 2021-05-04 (so the USDC route covers Sep 2019 - May 3, 2021) and SOL-USD 2021-06-17. The two USDT routes agree to a median 0.01% (0.12% of common hours differ by more than 0.2%: rule (a) not tripped). Binance's USDCUSDT has no files for Oct 2022 - Feb 2023 (Coinbase's USDT-USD covers those months). Every series misses under 0.5% of its hours (rule (b) not needed); 0.075% of warm-up and fit hours have no U. The November funding rebuild passed (daily-sum correlation 0.995-0.998, median error 0.00016-0.00028 percentage points), so it is used from Nov 1, 00:00 and the perp rules are scored to Nov 27 as planned. | - (checks, as planned) |
| Dec 1, 00:26 | Record, not a change: `fit.py` ran once on data cut at 2023-12-01 and froze one rule per variant (`frozen.json`). A sanity check on fit-period data only followed: Coinbase and Binance hours line up (the premium's spread is 12 times smaller at zero shift than one hour off), and the fit-period BTC premium was small (yearly means +0.005% to +0.026%). Nothing was changed after it. | - |
| Dec 1, 00:27-00:29 | Record: the single scored run of `score.py` (00:27:03-00:29:02). Nothing in the rules or the bar changed afterwards. | - |
| Dec 1, ~00:37 | `minute.py` (descriptive) first stopped on an index-alignment bug in its own code before printing any number; fixed and rerun. The top-gap days for the minute view were fetched after the scored run, as planned. | - |
| Dec 1, ~00:40 | After the results: checking the 10 largest hourly gaps against minute candles (a scratch script) showed 5 were data artifacts (Binance halted on Mar 24, 2023; Binance minutes missing at the end of the hour on Dec 21, 2020 and Feb 11, 2021; Coinbase hourly candles closing at a price their minute candles never showed on Apr 6 and Apr 16, 2026). `extra.py` added: hours more than 0.5 points from the median of the previous 24 hours are treated as missing and the five frozen rules rerun. No verdict changed. | No: added after the results were seen; descriptive only. |
| Dec 1, ~00:45 | `report.py` and RESULTS.md written (display only; no number changed). | - |
