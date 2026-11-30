# Price drift around Binance funding settlements: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Binance's USD-M perpetual futures settle funding at 00:00, 08:00 and 16:00 UTC. Traders who would pay
funding can close just before the timestamp and reopen after it. Is there a predictable price drift in the 60 minutes
before and after each settlement on BTC, ETH and SOL (spot and perpetual), conditional on the sign and size of the
funding rate known before the trade, and is it big enough to trade after costs, on years not used to choose the rule?

Written ~21:45-22:15 UTC on Nov 30, 2026, before any price, premium or funding value was downloaded or read. Probing
showed only metadata (archive listings: months and file sizes): data.binance.vision has 1-minute klines for BTC and
ETH perpetuals and the perpetuals' 1-minute premium index from Jan 2020, SOL from Sep 2020 (spot from Aug 2020), and
funding-rate files over the same months, all to Oct 2026; about 1.2 GB of 1-minute zips in all. Changes after this
commit go in the Amendments table at the end, with the time and whether they were decided before any of their data
was read.

**Known beforehand, not from this data (honesty).** Round 8's positioning study (research/quant/round8/positioning,
"The answer") found funding levels useless as a weekly signal, and round 8's carry study found that collecting funding
paid about the T-bill rate in Dec 2022 - Nov 2026, with BTC funding near the 0.01%-per-8-hours default most of 2025-26
(about 3-5% a year). From general knowledge: funding was very high in early 2021 and in parts of 2024, and negative
after crashes; a 30-minute BTC move has a typical size of about 0.2-0.3%, while a taker round trip on the perp costs
about 0.10% before slippage, so any edge must be large relative to fees. Nothing about memecoins, pump.fun or the
owner's bot is touched.

## 1. What is known (literature and Binance's rules)

| Source | What it says | Bearing |
|---|---|---|
| Binance FAQ, "Introduction to Binance Futures Funding Rates" https://www.binance.com/en/support/faq/introduction-to-binance-futures-funding-rates-360033525031 | Settled at 00:00/08:00/16:00 UTC by default (transfer may deviate up to 15 s). Premium index sampled every 5 s; average premium P time-weighted 1, 2, ..., n (equal weights for 1-hour intervals). F = [P + clamp(I - P, -0.05%, +0.05%)] / (8/N), I = 0.01% per 8 h. Only positions open at the timestamp pay or receive. Since May 2, 2025 a settlement that hits the cap or floor moves the symbol to 1-hour settlement; it reverts later. | The rule definitions below; the interval can change, so events come from the files, not the clock. |
| Binance announcement, Sep 16, 2025 https://www.binance.com/en/support/announcement/detail/c00588a7e8504b3eb28d02a2da00530b | From Sep 18, 2025 the formula is divided by 8/N (before, a 4-hour symbol's rate was not scaled). | Rates are put on a per-8-hours basis for thresholds (section 3). |
| Binance announcement, May 2, 2025 https://www.binance.com/en/support/announcement/3243c81a35bd4f0c86a37315c3dc96cc | Cap/floor hit -> 1-hour settlement. | Same. |
| "Perpetual Futures Contracts and Cryptocurrency Market Quality" (AFA 2025 programme; Cornell summary https://business.cornell.edu/centers/2025/02/18/perpetual-futures-contracts-and-cryptocurrency/ ; https://afajof.org/management/viewp.php?n=169764) | Spot volume and quoted spreads are U-shaped over the 8-hour funding cycle, higher around settlement, attributed to informed trading, more so when funding is large. | Activity clusters at settlement; spreads widen then (slippage). Says nothing about a tradable return drift. |
| Kim and Hansen, "The Quarter-Hour Effect", arXiv 2607.09426 https://arxiv.org/abs/2607.09426 | Volume and volatility bursts at 1-, 5- and 15-minute marks on Binance perps from algorithms; opening returns at quarter-hour marks are predictable out of sample (no cost analysis in the abstract). | Scheduled-time effects exist in this market; hence the placebo at non-funding scheduled times. |
| He, Manela, Ross and von Wachter, "Fundamentals of Perpetual Futures", arXiv 2212.06888 https://arxiv.org/abs/2212.06888 | Funding tracks the average perp-spot gap over the preceding interval. | Funding is mostly a known, smooth quantity: little news at the timestamp itself. |
| Practitioner lore (exchange blogs, e.g. https://www.kucoin.com/news/flash/bitcoin-perpetuals-funding-rate-analysis-the-0-01-benchmark-and-its-impact) | Traders close before the timestamp to avoid paying. | The claimed mechanism; no controlled study of returns around the timestamp was found. |

## 2. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source |
|---|---|
| 1-minute spot klines BTCUSDT, ETHUSDT, SOLUSDT | data.binance.vision `spot/monthly/klines/<S>/1m/` (Jan 2020 or first month - Oct 2026) + `spot/daily/...` for Nov 1-29, 2026 |
| 1-minute USD-M perpetual klines, same symbols | `futures/um/monthly/klines/<S>/1m/` + `futures/um/daily/...` for Nov 1-29, 2026 |
| 1-minute premium index of each perpetual | `futures/um/monthly/premiumIndexKlines/<S>/1m/` + daily for Nov 1-29, 2026 |
| Funding settlements (time, interval hours, rate) | `futures/um/monthly/fundingRate/<S>/` (to Oct 2026) |

Each 1-minute zip is converted at once into per-minute arrays (close and quote volume) on a grid from 2020-01-01
00:00 UTC, and the zip is deleted. Spot files from 2025 use microsecond times (handled). Raw files go to the scratch
folder (one subfolder per source), never into the repository, and are deleted at the end.

**November 2026.** The archive has no November funding file. November settlements are taken at the scheduled times of
the symbol's interval in its last October settlement, and their rates are rebuilt from the 1-minute premium index
(section 3) if the rebuild check passes for that coin; otherwise November events are dropped for that coin.

**Checks before any return (`checks.json`):** missing minutes per series and year; settlement count per day and the
intervals seen per coin (any non-8-hour settlement listed); the rebuild check; perp vs spot close gaps over 2% (count
only). An event with a missing price at any minute a rule or path needs is skipped and counted.

## 3. Definitions

- **Price at time t** of a series: the close of the 1-minute bar that opens at t - 1 minute (the last trade before t).
  The settlement at T: "before" prices are P(T - m), the exit of a pre-settlement trade is P(T) (the last trade before
  the timestamp: no funding is paid or received, since the position is closed before T).
- **Event**: a funding settlement of the coin's perpetual, from the funding files (calc_time rounded to the minute).
- **Settled rate F(T)**: the file's rate for settlement T. Put per 8 hours for thresholds: F8 = F x 8/N for N-hour
  settlements from Sep 18, 2025, and F8 = F for earlier settlements of any interval (the old formula was not scaled).
  For BTC/ETH/SOL I expect N = 8 throughout (checked).
- **Predicted rate at time e, F^(e)**: what Binance displays during the interval, rebuilt from the 1-minute premium
  index closes p_j of the bars that open in [S_prev, e - 1 min] (S_prev = the previous settlement): P^ = sum(j p_j) /
  sum(j) with j = 1..n, F^ = P^ + clamp(0.01% - P^, -0.05%, +0.05%) (per 8 hours; the cap and floor are not
  applied). Only data before e are used. **Rebuild check (before any return, per coin, fit period):**
  the full-interval rebuild against the file's settled rate must have correlation >= 0.95 and median absolute error
  <= 0.0005 percentage points; a coin that fails uses the last settled rate F(S_prev) as its pre-settlement signal
  instead (logged as an amendment).
- **Funding buckets** (per 8 h, for the descriptive paths): B1 < -0.01%; B2 [-0.01%, 0); B3 [0, 0.01%); B4 = 0.01%
  (the default; |F - 0.01%| < 1e-7 %); B5 (0.01%, 0.03%); B6 >= 0.03%.
- **Costs (fixed now).** Perp: taker 0.05% a side + slippage 0.02% a side = 0.14% a round trip. Spot: 0.10% a side +
  slippage 0.02% a side = 0.24% a round trip. Maker sensitivity (not a test): perp 0.02% a side, spot 0.075% a side
  (fees paid in BNB), no slippage (fills assumed: optimistic).
- **Fit period:** events before 2023-12-01 00:00 UTC (from Jan 2020; SOL from Sep 2020). **Scored period, once:**
  events from 2023-12-01 00:00 to 2026-11-29 16:00 UTC (the last event with a full hour after it inside Nov 29).

## 4. The rules and the five frozen tests (k = 5)

**Pre-settlement rule ("V1").** At entry e = T - m: if F^(e) >= hi, short the perp; if F^(e) <= lo, buy the perp;
otherwise no trade. Exit at P(T) (just before the timestamp). Net = side x (P(T)/P(e) - 1) - costs. Grid (fit only):
m in {60, 30, 15, 5} minutes; hi in {0.02%, 0.03%, 0.05%, 0.10%}; lo in {no long side, < 0, <= -0.01%, <= -0.03%}
(64 points).

**Post-settlement rebound rule ("V2").** If the just-settled rate F8(T) >= hi (published at T, known at entry), buy
spot at P(T + 1 min) (after the first minute) and sell at P(T + 1 + h). Grid (fit only): h in {15, 30, 60} minutes;
hi in {0.02%, 0.03%, 0.05%, 0.10%} (12 points). Long only, spot, no funding.

**Selection on the fit period:** the grid point with the highest t-statistic of net returns per trade (mean / (sd /
sqrt(n))) among points with at least 100 fit trades (ties: more trades). It is frozen even if its fit mean is <= 0.

| Test | What | Chosen on |
|---|---|---|
| T1 | V1 on the BTC perpetual | BTC fit events |
| T2 | V2 on BTC spot | BTC fit events |
| T3 | V1 on the ETH and SOL perpetuals, trades pooled (one parameter set for both) | ETH + SOL fit events |
| T4 | V2 on ETH and SOL spot, pooled | ETH + SOL fit events |
| T5 | **Placebo, "any scheduled hour":** each coin's frozen V1 rule (T1 for BTC, T3 for ETH/SOL) at two scheduled times that are not settlements: the Hong Kong/Shanghai stock open (01:30 UTC every day) and the New York stock open (09:30 New York time: 13:30 UTC in US summer time, 14:30 UTC otherwise), weekdays only, pooled over coins and both opens; the signal is F^ at entry (with m = 60 the 01:30 window starts 30 minutes after the 00:00 settlement: noted, not changed) | no fitting (uses T1/T3's frozen values) |

The maker-fee version (perp 0.02% a side) is a sensitivity on T1, T3 and T5 only; it cannot make a test pass.

## 5. The bar (each test, scored period, taker costs)

A test **passes** only if all hold:
1. net mean per trade > 0;
2. **block bootstrap over ISO weeks** (UTC, Monday-Sunday; 10,000 resamples of weeks with replacement; statistic = the
   pooled mean net per trade): one-sided P = share of centred resampled means (resample - observed) >= observed, and
   **P < 0.05/5 = 0.01**; the uncentred share of resampled means <= 0 is reported too;
3. **beats the random-minute null:** each scored trade is redrawn 2,000 times at a random minute r of the same UTC
   day as its event (same coin, same side, same window length, same costs), at least 90 minutes from every settlement
   of that coin, and meeting the same funding condition at its own entry (V1: F^(r - m) >= hi for a short, <= lo for
   a long; V2: the last rate settled before r >= hi); if the day has no eligible minute, the same ISO week; if none,
   the trade is left out of that draw's mean. P_null = (1 + #draws with mean >= observed) / 2,001, uncentred, and
   **P_null < 0.01**;
4. at least 30 scored trades.

The placebo T5 uses the same bar. If T5 passes, that is reported as a scheduled-hour effect that is not about funding
(it would need its own forward test). If T1 or T3 passes while T5 shows a comparable mean, the RESULTS say the effect
may not be about funding.

**Holding comparison (reported, not part of the bar):** $2,000 in each passing or failing rule (compounded trade by
trade at full notional, no leverage; pooled tests as two $1,000 sleeves, one per coin) against buy-and-hold BTC and SOL
spot over the scored period (one 0.12% cost each side), staking SOL (~5% a year, round 4) and the memecoin rule
(~-5% a trade).

## 6. What gets reported (RESULTS.md, TABLES.md, results.json)

- The average minute-by-minute path (cumulative return from T - 60 to T + 60, spot and perp) by funding bucket, by
  year, per coin; the same at the random non-settlement minutes and at the session opens; and quote volume around the
  timestamp relative to the random minutes (a mechanism check).
- How the pre- and post-settlement drift changed year by year (2020-2026).
- Each test: fit choice, scored trades, trades a day, gross and net mean per trade, hit rate, P (bootstrap, centred
  and uncentred), P_null, pass/fail; the maker sensitivity; the rules with the last-settled rate as the signal
  (sensitivity, not a test).
- Dollars on $2,000 over the scored period, and whether Binance's minimum order sizes and fee tiers allow it.
- If something passes: a forward paper-test sketch (proposed only, nothing built).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 21:47 | Record: this plan was committed at 21:47 UTC (e7ee4f8). | - |
| Nov 30, ~21:55 | Code details fixed before any return: the descriptive paths bucket each settlement by the pre-settlement signal known 60 minutes before it (the same signal the rules use); random comparison minutes for the paths are 6 a day, drawn among minutes at least 90 minutes from any settlement; T5's stock-market opens are Monday-Friday without holiday calendars; the post-settlement null's condition uses the last rate settled at or before r - 1. | Yes: no price had been read. |
| Nov 30, ~22:05 | Rebuild check (checks.json), before any return: **BTC fails** (fit correlation 0.938 < 0.95; median error 0.00007 pp passes). The failure comes from 2020: the file shows BTC's floor of -0.30% on Mar 13, 2020 08:00 while the uncapped rebuild gives -0.96% (plus other early-2020 gaps); 2021-2026 correlate 0.992-0.999. As written in the plan, BTC's pre-settlement signal (T1 and BTC's part of T5) is therefore **the last settled rate**, not the rebuilt predicted rate, and BTC's November 2026 events are dropped. Not changed after the fact; the rebuilt-signal version is reported for BTC as a sensitivity. ETH passes (0.984). | Yes: funding values only; no price or return had been read. |
| Nov 30, ~22:12 | Rebuild check, SOL: **fails** (fit correlation 0.755), again from capped settlements: SOL's floor of -0.75% (Jan 6-7, 2021; Nov 9, 2022) and -2% during the FTX crash (Nov 9-18, 2022, when SOL settled every 2 hours: 99 two-hour and 2 four-hour settlements, the only non-8-hour ones in the three coins). 2023-2026 correlate 0.998-0.999. As planned, SOL's pre-settlement signal is the last settled rate and its November 2026 events are dropped; so T3 uses F^ for ETH and the last settled rate for SOL. Both all-F^ and all-last-settled versions are reported as sensitivities. Coverage: no perp minute missing for BTC or ETH; under 1.4% of premium minutes missing in any year. | Yes: funding values and coverage only; no return had been read. |
| Nov 30, 22:11 (commit 2e8a9f0) | Frozen (frozen.json, from fit.py on fit events only, committed before any scored event was computed): **T1** = enter 15 min before, short if the signal >= 0.10%, long if <= -0.03% (fit: 117 trades, net +0.006% a trade, t 0.09; only 1 of 60 eligible grid points had a positive fit net mean, though all 60 had a positive gross mean); **T2** = buy spot 1 min after a settlement >= 0.05%, hold 60 min (fit net -0.24%, t -3.3; no grid point positive net); **T3** = enter 60 min before, short >= 0.10%, long <= -0.03% (fit: 568 trades, net +0.059%, t 0.60; 2 of 64 positive net, 61 positive gross); **T4** = buy spot after a settlement >= 0.10%, hold 60 min (fit net -0.30%, t -3.0; none positive). | - |
| Nov 30, 22:11:37 | Record, not a change: `score.py` ran once (7 seconds after the freeze commit) on the scored period with the frozen picks (nothing passed; T1 had 0 scored trades because BTC's signal never reached >= 0.10% or <= -0.03% after Nov 2023), then `paths.py` (descriptive). | - |
| Nov 30, ~22:14-22:20 | After seeing the results (exploratory, not tests, labelled so in RESULTS.md): added to the descriptive output a fit-vs-scored table by funding bucket with the move in the first minute after the timestamp, a count of settlements per funding level per year, and the volume ratio at other round hours (04/12/20 UTC); and one computation: buying just before a high-funding settlement (signal >= 0.03%) and selling 1 minute after, on spot (maker 0.075% a side) and on the perp (paying the settled funding, maker 0.02% a side). | No: done after the scored results were seen. |
