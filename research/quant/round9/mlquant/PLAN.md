# A walk-forward machine-learning forecast for BTC and the ~20 largest Binance perps: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Can a model fed many price, volume and positioning numbers at once (past returns, volatility, volume,
funding, open interest, top-trader and taker long/short ratios, BTC's own numbers, day and hour) forecast the next
day's or the next 4 hours' return of BTC and of the ~20 largest Binance USDT perpetual futures well enough that
trading its forecasts beats holding BTC, and a simple momentum rule, after costs and funding, on months never used to
fit or tune it?

Written Dec 1, 2026 from ~14:10 UTC, before any price, volume, funding, open-interest or ratio value was downloaded.
Probing showed only metadata: the archive's folder names, symbol names and file dates and sizes for a handful of
listings (data.binance.vision: 1,080 USD-M symbol folders, 923 ending in USDT; BTCUSDT 4-hour candles monthly
2020-01 to 2026-10, funding monthly 2020-01 to 2026-11, daily metrics files 2020-09-01 to 2026-11-30; ETH and SOL
metrics from 2021-12-01). Changes after this commit go in the Amendments table at the end, with the time and whether
they were decided before any of their data was read. Nothing about memecoins, pump.fun or the owner's bot is touched.

**Known beforehand, not from this data (honesty).** The plans (method sections) of research/quant/round8/positioning
(in full), round6/altmom and round8/sessions (most) and round6/trend and round8/folklore (headings and costs) were
read; their results files were not opened.
From the positioning plan's own honesty note: holding BTC from Dec 2023 to Nov 2026 made about +14% a year (worst
drop -52%) and SOL about +4% a year. General knowledge to mid-2026: the large crypto falls (May 2021, the 2022
Luna and FTX collapses, Aug 2024, the Oct 10, 2025 liquidation crash). From the literature (below, from general
knowledge; not re-read here): machine-learning forecasts of crypto returns usually show small out-of-sample skill
(daily direction accuracy of about 50-56%, cross-sectional rank correlations of a few percent), concentrated in small,
illiquid coins and short horizons, and largely eaten by trading costs in liquid coins.

## 1. Background reading (general knowledge, cited for the method; full texts not re-read for this plan)

| Source | Bearing on this study |
|---|---|
| Gu, Kelly and Xiu (2020), "Empirical Asset Pricing via Machine Learning", Review of Financial Studies 33(5) | The template: many predictors, trees and penalised linear models compared out of sample, recursive (expanding) refits, hyperparameters fixed or tuned on a validation slice inside the training window. |
| Lopez de Prado (2018), "Advances in Financial Machine Learning" (Wiley), ch. 7 | Purging training rows whose label overlaps the test period, plus an embargo gap, to stop label leakage. |
| Liu, Tsyvinski and Wu (2022), "Common Risk Factors in Cryptocurrency", Journal of Finance 77(2) | Crypto momentum at 1-4 weeks; size and market factors. Motivates the momentum baseline. |
| Jaquart, Dann and Weinhardt (2021), "Short-term bitcoin market prediction via machine learning", Journal of Finance and Data Science 7 | Bitcoin direction accuracy of roughly 50-56% at minute-to-hour horizons; trading gains vanish once costs are charged. |
| Earlier studies in this repo (method sections read): round8/positioning (funding, open interest, basis as one-at-a-time timing signals), round6/altmom (cross-sectional momentum and reversal), round6/trend, round8/sessions, round8/folklore | This study puts such inputs in one model instead of one at a time; it reuses their data source, timing conventions and the spell-shuffle null. |

## 2. Data (public, keyless; one connection, one request at a time, at most four a second; User-Agent "research-script")

| What | Source | Span |
|---|---|---|
| USD-M perpetual 4-hour candles (open, high, low, close, quote volume, taker-buy quote volume) | data.binance.vision `data/futures/um/monthly/klines/<S>/4h/`; November 2026 from `data/futures/um/daily/klines/<S>/4h/` | 2020-01 (the archive's start) to 2026-11-30 |
| Funding settlements (time, interval, rate) | `data/futures/um/monthly/fundingRate/<S>/` | 2020-01 to 2026-11 |
| Metrics, 5-minute rows: open interest (coins and US$), top-trader long/short ratio by accounts and by positions, all-account long/short ratio, taker long/short volume ratio | `data/futures/um/daily/metrics/<S>/` (one file per symbol-day) | BTC from 2020-09-01, most others from 2021-12-01, to 2026-11-30 |
| Activity pre-filter for the universe (file sizes only) | the archive's listing of `data/futures/um/monthly/aggTrades/<S>/` (sizes of the monthly aggregated-trade files) | 2020-01 to 2026-10 |
| Spot daily closes BTCUSDT, ETHUSDT, SOLUSDT (the holding benchmark and the comparison) | Binance's public spot market-data host `data-api.binance.vision/api/v3/klines` (1d) | 2020-01 to 2026-11-30 |
| US Treasury bill rates (comparison only) | home.treasury.gov daily bill rates CSV (`daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates`) | 2024-2026 |
| SPY daily closes (comparison only) | api.nasdaq.com historical quotes (one request); if refused, stockanalysis.com's public history API | 2024-08 to 2026-11 |

Raw files go to a scratch folder named by the environment variable `R9ML_SCRATCH` (one subfolder per source), never
into the repository, and are deleted at the end. Each zip is checked (`testzip`) when saved. Binance's futures API is
not used (it refuses this network); GeckoTerminal is not used.

**Checks, before any return is computed (`checks.json`, mechanics only):** per symbol, missing 4-hour bars inside its
listed life; bars with zero volume; funding settlements per day and the interval hours seen; metrics rows per day
(288 expected), days missing, zero or empty open interest and ratio cells; the universe pre-filter's recall (below);
the share of member-days with each feature family present. Data rule: a member-month with more than 5% of its 4-hour
bars missing is dropped from that month (counted and reported); a missing metrics day leaves those features empty.

## 3. Universe (point in time, monthly)

1. **Candidates:** USD-M perpetuals quoted in USDT (symbol folders ending in USDT, no underscore). **Excluded by name,
   before any price:** stablecoins and pegged tokens (USDC, BUSD, TUSD, FDUSD, USDP, DAI, USDE, USD1, RLUSD, PYUSD,
   USTC, EUR, GBP, AEUR, FRAX and any base that starts with "USD"); gold, silver, oil, gas, copper and index
   contracts (PAXG, XAUT, XAU, XAG, XPT, XPD, COPPER, NATGAS, CL, BZ, BTCDOM, DEFI, FOOTBALL, BLUEBIRD); tokenized or
   synthetic stocks, ETFs and listed-company contracts (207 names, all first listed in 2026, in `universe.py`, made
   from symbol names only; tickers that would have to be masked (rule 4) and were first listed in 2026 are
   company contracts too and are excluded); **pump.fun-launched tokens** (PNUT, GOAT, ACT, MOODENG, CHILLGUY,
   FARTCOIN, ZEREBRO, GRIFFAIN, PIPPIN, SWARMS, ARC, ALCH, AVAAI, VINE, BAN, JELLYJELLY, PUMP, and FWOG, LUCE, GIGA,
   TROLL, HOUSE, MOTHER, DADDY should they appear; any 1000-prefixed form too); and every symbol whose first monthly
   candle file is 2026-10 or later (blinding; such a symbol could never be a member anyway, see rule 3). Delisted
   symbols are kept: their folders remain in the archive. After these rules 673 of the 923 USDT symbols remain. 2026
   listings whose names are ambiguous (crypto or not) stay in; any that becomes a member is named in `checks.json`
   and, if it is not a crypto asset, dropped by an amendment made from its name alone.
2. **Activity pre-filter (cheap, point in time):** for month M, the 50 candidates with the largest monthly
   aggregated-trade file for month M-1 (a count of trades, known when M-1 ends). Only these are ranked in step 3, so
   that ~900 symbols need not be downloaded every month. Recall check (reported): for each month, the pre-filter rank
   of the 20th member and of every member; if any member ranks 41-50 in more than 10% of months the check is flagged.
   For months where the aggregated-trade listing has no file for a symbol that has candles, the symbol is added as a
   candidate.
3. **Members of month M (fixed at 00:00 UTC on the 1st):** the 20 pre-filtered candidates with the highest median
   daily quote volume over calendar month M-1 (days without candles count as 0), among those whose first monthly
   candle file is month M-3 or earlier (about 60-90 days of history before M). BTCUSDT is always a member (the time-series tests trade it). Fewer than 20 eligible: all
   eligible. A member delisted during M leaves at its last candle (its position is closed at the last close).
4. Tickers are written in files through `common.masked()`: any ticker whose letters (base and quote together)
   contain the name of an AI model or lab (stored only as hashes in `banned_hashes.txt`) is replaced by a code
   such as X1A2B3C. Crypto tickers masked this way stay in the universe under their code.

## 4. Timing: what is known when

- Decision times: **daily** at 00:00 UTC; **4-hour** at 00:00, 04:00, ..., 20:00 UTC. A decision at time t uses only
  candles that closed at or before t, funding settlements at or before t, and metrics rows stamped at or before
  t - 5 minutes (one row of safety for publication lag).
- The trade is done at the close at t (the last trade before t; slippage covers acting a few minutes late). The new
  position earns the return from t to t + h (h = 24 hours or 4 hours).
- **Funding:** a settlement at time s is charged to the position held over the interval (t, t + h] that contains s
  (a settlement exactly at the next decision time is charged to the outgoing position). A long pays the rate, a
  short receives it (negative rates the other way), on the position's notional.
- Universe membership for month M uses only month M-1.

## 5. Features (54, fixed; the same set for both horizons; every one known at t)

c = the perp's close on the 4-hour grid; r_x = ln(c_t / c_{t-x}). Volumes are quote (US$) volumes. "Last 24h" means
the six 4-hour candles ending at t.

| # | Family | Features |
|---|---|---|
| 1-7 | Past returns | r_4h, r_12h, r_1d, r_3d, r_7d, r_14d, r_30d |
| 8-11 | Volatility | sd of 4-hour log returns over the last 1, 7 and 30 days (6, 42, 180 candles); ratio 7d/30d |
| 12-14 | Range | ln(highest high / lowest low) over the last 24h; ln(c_t / highest high over 30d); ln(c_t / lowest low over 30d) |
| 15-17 | Volume | ln(last-24h volume / average daily volume over 30d); ln(last-4h volume / average 4-hour volume over 7d); ln(average daily volume over 30d) |
| 18-20 | Taker flow (candles) | taker-buy share of volume over the last 24h; over the last 4h; last-24h share minus its 30-day share |
| 21-23 | Funding | last settlement rate (scaled to 8 hours: rate x 8 / interval hours); sum of settlements over the last 24h; over the last 7 days |
| 24-27 | Open interest (metrics) | ln change of open interest in coins over 4h, 1d, 7d; ln(open interest in US$ / last-24h volume) |
| 28-32 | Long/short ratios (metrics) | ln top-trader ratio by accounts; ln top-trader ratio by positions; ln all-account ratio; 1-day change of the ln top-trader position ratio; 1-day change of the ln all-account ratio |
| 33-34 | Taker ratio (metrics) | ln mean taker long/short volume ratio over the last 4h; over the last 24h |
| 35-42 | BTC context | BTC's r_1d, r_7d, r_30d, 7-day volatility, 24h funding sum, 1-day open-interest change, ln top-trader position ratio, 24h taker-buy share |
| 43-45 | Market context | equal-weight mean of the members' r_1d; of r_7d; share of members with r_7d > 0 |
| 46-52 | Cross-sectional ranks (percentile among the members at t) | of r_1d, r_7d, r_30d, 24h funding, 7d open-interest change, 30d volatility, 24h volume ratio |
| 53-54 | Calendar | day of week (0 = Monday); hour of day (0 at the daily horizon) |

Missing inputs (metrics before they exist, a missing day) leave the feature empty (NaN). LightGBM handles NaN
natively. The linear models standardise each feature (below) and then set NaN to 0 (the average).

## 6. Targets

- y = ln(c_{t+h} / c_t), the perp's price return over the next h (funding is a cost in the trading rules, and is a
  feature). Rows need c_t and c_{t+h}.
- **Time-series target (TS):** up = 1 if y > 0, else 0.
- **Cross-sectional target (XS):** the rank of y among the members at t, scaled to (rank - 0.5) / n - 0.5 (from -0.5
  to +0.5; ties share the average rank). Robust to the huge moves of small coins.
- Training rows: (coin, t) where the coin was a member at t (point-in-time membership).

## 7. Models and hyperparameters (fixed now)

| Model | Used for | Settings |
|---|---|---|
| **TS-GBM**: LightGBM classifier, objective binary, pooled over all members | BTC long/flat | 300 trees, learning rate 0.02, 15 leaves, min 300 rows a leaf, feature fraction 0.7, bagging fraction 0.7 every iteration, L2 10, max_bin 63, seed 20261201, num_threads 1, deterministic. No early stopping, no grid. |
| **TS-LIN**: L2 logistic regression, pooled | BTC long/flat | features z-scored with the training window's mean and sd, clipped at +-5, NaN to 0; day of week one-hot (hour one-hot at 4h). C chosen inside each training window from {0.001, 0.01, 0.1, 1} (lbfgs, 1,000 iterations). |
| **XS-GBM**: LightGBM regressor, objective L2 on the rank target | cross-section | as TS-GBM; at 4 hours min 1,500 rows a leaf. |
| **XS-LIN**: ridge regression on the rank target | cross-section | features z-scored across the members at each t (clipped at +-3, NaN to 0; features equal across coins drop out); alpha chosen inside each training window from {1, 10, 100, 1000}. |

**The only tuning (the linear models' penalty) happens inside each training window:** the last 90 days of the window
are the validation slice; the model is fit on the rows before it (purged and embargoed as below), the penalty with
the best validation log-loss (TS) or mean daily Spearman correlation (XS) is kept, and the model is refit on the whole
window with it. LightGBM has no grid.

## 8. Walk-forward scheme (expanding window, purge and embargo)

- Training rows start 2020-03-01 (the first month with 60 days of archive history).
- Refit at 00:00 UTC on the 1st of every month from **2021-01-01 to 2026-11-01** (71 refits). The model fitted at
  the start of month M forecasts every decision time in M.
- **Purge and embargo:** a training row (coin, t) is used only if its label is fully known one day before the refit:
  t + h + 24 hours <= refit time. The same rule cuts the validation slice from the inner-fit rows.
- Feature importances (LightGBM gain, normalised to sum 1) are kept for every refit.

## 9. Trading rules (fixed now)

- **TS long/flat on BTC:** at each decision time, hold 1x the account long the BTCUSDT perp if the forecast
  probability of an up move is > 0.5, else hold USDT (earning 0).
- **XS long/short:** rank the members with a forecast at t; n = max(1, floor(N / 5)) (4 when N = 20); long the top n,
  short the bottom n, weights +0.5/n and -0.5/n (gross 1x the account, no leverage, market neutral in dollars); ties
  broken by symbol name. Held until the next decision time; rebalanced to target weights each time (the trade is the
  gap between the drifted and the target positions).
- **Momentum baseline (same rule shape, same costs):** TS: long BTC when BTC's r_30d > 0, else USDT; XS: the same
  long/short sort on r_30d instead of the forecast, at the test's own rebalance frequency.
- A held coin that is delisted is closed at its last close; that leg sits in USDT until the next decision.

## 10. Costs (per side, on the traded notional)

- **Fee 0.05%:** Binance USD-M regular (VIP 0) taker rate (https://www.binance.com/en/fee/futureFee; maker 0.02%).
  Every trade is assumed taker. Before 2023 the taker rate was 0.04%; 0.05% is used throughout.
- **Slippage by the coin's average daily volume over the previous 30 days (feature 17):** >= US$1B: 0.05%;
  US$200M-1B: 0.10%; < US$200M: 0.20%. (Quoted spreads on these perps are usually far smaller; the buckets follow
  the round8/positioning study's 0.05% for BTC, ETH and SOL and are deliberately cautious.)
- **Funding:** the real settlements (section 4).
- **The bar uses doubled costs** (fee and slippage x2: 0.20% a side on BTC). Base costs and no costs (gross) are
  reported too.
- Cash earns 0 (USDT on the exchange). Taxes are not modelled.

## 11. The frozen tests (k = 5)

| # | Test | Model | Horizon | Rule |
|---|---|---|---|---|
| T1 | BTC long/flat, daily | TS-GBM | 24h | section 9, TS |
| T2 | Cross-section long/short, daily | XS-GBM | 24h | section 9, XS |
| T3 | Cross-section long/short, 4-hourly | XS-GBM (4h) | 4h | section 9, XS, rebalanced every 4 hours |
| T4 | Cross-section long/short, daily, the linear rival | XS-LIN | 24h | section 9, XS |
| T5 | BTC long/flat, daily, the linear rival | TS-LIN | 24h | section 9, TS |

## 12. Nulls and baselines (all on the scored period, all at the same doubled costs)

1. **Holding BTC** (spot BTCUSDT bought at the period's first close and held; no costs, no funding). The bar's
   benchmark for every test. Shown too: holding SOL and ETH spot, an equal-weight long of the members, cash.
2. **Shuffled-target model:** the whole walk-forward (same features, same refits, same penalty search) with the
   training labels randomly permuted at each refit (TS: across all training rows; XS: within each decision time),
   traded with the same rule. S = 39 runs for T1, T2, T4, T5 and S = 19 for T3 (compute). P_shuf = (1 + number of
   runs with a mean daily net log return >= the model's) / (S + 1).
3. **Random signals with the same turnover:** TS: 10,000 shuffles of the rule's own spells (long spells and flat
   spells put in a random order, alternating from the same starting state: time in market, spell lengths and the
   number of trades kept exactly). XS: 2,000 random portfolios that at every rebalance replace exactly as many names
   on each side as the model did (names leaving the universe first), filling at random from the members not held,
   same weights and costs. P_rand = (1 + number of random paths with a mean daily net log return >= the model's) /
   (paths + 1).
4. **Momentum baseline** (section 9).

## 13. Time split

- **Development (out of sample, walk-forward, reported, nothing chosen from it):** decisions from 2021-01-01 00:00
  to 2024-07-31 (the last daily target ends 2024-08-01 00:00 UTC). The development run cuts every price series at
  2024-08-01 00:00 UTC before computing anything.
- **Scored, once:** decisions from **2024-08-01 00:00 UTC to 2026-11-30** (the last target ends 2026-12-01 00:00 UTC):
  28 of the 83 months of data (34%). The refits in the scored months train on everything before them (purged),
  as a live trader would; no choice is made from scored results.
- Every setting above is fixed now; `frozen.json` records the code's hash and is committed after the development run
  and before the scored run.

## 14. The bar (each test, scored period, doubled costs)

A test **passes** only if all four hold:

1. **Beats holding BTC, P < 0.05 / 5 = 0.01:** paired circular block bootstrap of the daily net log-return
   differences (rule minus holding BTC; the 4-hour test's returns summed by UTC day), blocks of 20 days, 10,000
   resamples, seed 20261201; statistic = the mean daily difference; one-sided, centred:
   P = (1 + #{mean* - mean >= mean}) / 10,001. The **uncentred position** is reported too: the share of resampled
   means at or below 0.
2. **Beats random signals with the same turnover:** P_rand < 0.01.
3. **Beats the shuffled-target model:** P_shuf <= 0.05 (with S = 39, beaten by at most one run; with S = 19, by none).
   The limit is computing time; said plainly.
4. **Beats the momentum baseline** on the mean daily net log return (point estimate).

Verdict per test: **pass** or **no evidence**. Anything that passes still needs a registered forward paper test
(the owner's yes) before any money.

## 15. What gets reported (RESULTS.md, TABLES.md)

- Out of sample, by calendar year, development and scored: TS models' AUC and accuracy (pooled over members and for
  BTC alone); XS models' mean daily Spearman information coefficient (IC), its t-statistic and the share of days with
  IC > 0; the gross top-minus-bottom spread.
- Feature importances: the average normalised gain of each feature over the refits, the top 15, how often each is in
  a refit's top 10, and stability (Spearman correlation of the importance vectors between consecutive refits and
  between the first and last refit).
- Rules: gross, base-cost and doubled-cost results: CAGR, $2,000 at the end, Sharpe, worst drawdown, time in market,
  trades and turnover a year, costs a year, funding a year; each calendar year; the three P values, the uncentred
  positions and the verdicts.
- Descriptive extras (no verdict): BTC long/short on the forecast's sign; ETH and SOL long/flat; the XS model
  long-only (top quintile) against the equal-weight members; 4-hour BTC long/flat; every result on the development
  period.
- Comparison with T-bills, holding BTC, SOL and SPY, staked SOL (~5% a year on top of SOL) and the memecoin rule
  (~-5% a trade); what it would take in practice with $700-$2,000; honesty (what was seen when); limits; sources;
  files and rerun commands.

## 16. Order of work and commits

1. This plan (commit). 2. Fetch scripts, the universe and `checks.json` (commit). 3. `selftest.py` on synthetic
data: the lag (a forecast at t moves the position for (t, t + h]), the purge, costs, funding sign, the spell shuffle
and random portfolios keep turnover, the bootstrap. 4. The development run (commit with `frozen.json`). 5. The scored
run, once (`results.json`), then `report.py`, TABLES.md and RESULTS.md (commit).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, ~14:25 | Code only (found by the self-test): pandas 3 stores times in microseconds, so grid and metrics times are converted with `as_unit("ms")`; the random same-turnover portfolios also copy the model's flips (names moving straight from long to short or back), so their turnover equals the model's exactly unless a name leaves the universe. The self-test's random-walk check uses 12 months instead of 6 and allows an IC of +-0.05. | Yes: no market data had been read. |
| Dec 1, ~14:30 | The first member month is **2020-04** (11 members; about 20 from 2020-05): the archive starts 2020-01 and rule 3 asks for a first candle file in month M-3 or earlier. Training rows therefore start 2020-04. Seen from the pre-filter's counts (file listing), before any candle was read. | Yes. |
| Dec 1, ~14:35 | SPY (comparison only): Nasdaq's quote API gave no answer within minutes, so the plan's fallback, stockanalysis.com's public history API (adjusted closes, dividends included), is used. | Yes (comparison data). |
| Dec 1, ~14:45 | Downloads: requests answer in ~0.4 s, so one connection managed only ~2.3 a second. The members' files are fetched over **two connections at two requests a second each (still at most four a second in all)**, metrics oldest day first. | Yes (download logistics). |
| Dec 1, ~14:58 | **The pre-filter's recall check flagged** (as section 3 foresaw): with the top 50 by trade-file size, 103 of 1,591 member-months came from pre-filter ranks 41-50 and 50 of 81 months had one, rising over time (38 in 2026), so true top-20 coins may sit beyond rank 50. The pre-filter is widened to the **top 100** for every month and the members are picked again; the recall check now looks at ranks 81-100. Decided from file sizes and monthly volume ranks only. | Yes: no return had been computed. |
| Dec 1, ~15:20 | With the top 100, 26 member-months still came from ranks 81-100 (19 of them in 2026; 15 of 81 months, above the 10% flag). Widened once more, to the **top 150** for every month; the check looks at ranks 121-150. Same basis (file sizes, volume ranks). | Yes. |
| Dec 1, ~15:55 | Record from the candle and funding checks (mechanics only): the 5% data rule drops 8 member-months, all in April 2022 (LUNA, SOL, FTM, WAVES, XRP, NEAR, SAND, MANA: the archive lacks Apr 1-2, 2022 for them); ICP has no funding files for its three 2021 member months (its funding there counts as 0 and its funding features are empty); two members first listed in 2026 have names that could not be classified (BSB, BTW) and stay in, as the plan says when the name alone does not show a non-crypto asset. A two-month "smoke" run of the development pipeline (2021-01, 2021-02) checked the mechanics; its output stayed in the scratch folder and was not used. | Yes: no return had been looked at. |
| Dec 1, ~16:06 | Downloads: the metrics files came at ~2.6 a second over two connections (answers slowed to ~0.75 s); switched to **three connections at 80 requests a minute each (still at most four a second in all)**. Code only: feature frames are kept as float32 so a run stays under the machine's 1.5 GB budget. | Yes. |
| Dec 1, ~17:41 | Record, not a change: the development run (dev_results.json) was read. Two look-ahead checks on development data only, because the cross-sectional IC (~0.13 a day) looked high: (1) metrics timestamps are UTC snapshot times (the implied price, open interest in US$ / in coins, matches the candle close stamped at the same time to 0.005%, and is 0.4% off at +-4 hours), so the 5-minute safety lag is right; (2) the cross-sectional forecast still ranks returns over hours 4-24 (IC 0.12) and even the following day (0.09), so it is not a quirk of the 00:00 price. Nothing was changed; frozen.json was then written. | - |
| Dec 1, ~18:45 | Record from the full checks (checks.json; mechanics only): all 38,883 listed metrics files were fetched; open interest covers 99.6-99.9% of member candles from 2022 on, but the top-trader and all-account ratios cover only 12.8% in 2022 (the archive's 2022 files mostly leave those columns empty) and 99.6-99.9% from 2023; before Dec 2021 only BTC has metrics. Recall of the pre-filter: 2 of 1,591 member-months came from ranks 121-150. No change. The scored run follows. | - |
| Dec 1, 18:45-20:48 | Record, not a change: the code hash matched frozen.json; the scored run ran once (18:45-18:57, scored_core.json); the shuffled-target runs ran in two or three streams (each run seeded 900000 + run number; T5 runs 18-19 were computed twice by two streams with the same seeds, the same result); then `run.py finalize` (results.json). Afterwards only report.py's output, TABLES.md and RESULTS.md were written. | - |
| Dec 1, ~14:40 | Code only: member-months dropped by the 5%-missing-candles data rule are removed from membership in `features.build` (the list comes from `checks.py`). | Yes. |
