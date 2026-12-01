# Crypto short-term reversal across the ~100 biggest Binance coins: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Among the ~100 largest Binance USDT coins (as listed on each date, delisted coins kept, no
stablecoins or pump.fun tokens), does buying the worst performers of the last 1 day / 3 days / 1 week (and, in one
test, shorting the best) beat the equal-weight basket of the same coins and holding BTC, after costs, on years not
used to choose anything?

Written Dec 1, 2026, 14:10-14:45 UTC, before any price was downloaded. What had been looked at: data.binance.vision's
file names (spot monthly 1d klines, USD-M funding-rate files: symbols and months), Binance's exchangeInfo (symbol,
base, quote, status), CoinGecko's public coin list (tickers, names, contract addresses; for the pump.fun check), and
the earlier studies listed in section 0. No price, return or volume was read. Changes after this commit go in the
Amendments table with the time and whether they were made before any of their data was read.

Research only: no account, key, wallet, payment or trade. Public keyless sources only, about one request a second
(two a second for data.binance.vision's static zip files, a CDN), User-Agent "research-script". Nothing about pump.fun or the owner's bot is opened. Names of AI labs and models never
appear in any file: tickers containing one are dropped by `namefilter.py` (which holds only hashes), counted, never
named.

## 0. What I already knew before writing this (honesty)

The scored years overlap studies I have read, so they are **not** untouched:
- **Round 6 (`research/quant/round6/altmom/`)** tested, on Binance USDT coins with a $5M median volume floor
  (median 99 coins), long-only "buy the N biggest losers" (N = 5/10/20; past 1 day held 1 day, and past 1 week held
  1 week, weekly on Mondays) on Dec 2023 - Nov 2026: all lost heavily (-75% to -99% a year; vs random picks
  P 0.98-1.00, i.e. the losers did worse than random coins), with 24%-180% a year in costs. In the same years the
  top-minus-bottom fifth by past 1-week return (momentum, long-short) made +1.1% a week before costs (P 0.016),
  +0.16% after; in Jan 2018 - Nov 2023 +1.1% to +1.6% a week before costs. So at one week the cross-section showed
  **momentum, not reversal**, in both periods, and the long-only weekly version of my test 2 is expected to fail.
- **Round 8 folklore (`research/quant/round8/folklore/`)** tested "buy the dip" on BTC, SOL and SPY alone (time
  series, not across coins): no rule beat holding.
- **Round 8 anomalies (`research/quant/round8/anomalies/`)**: the 1-week reversal in S&P 500 stocks was real before
  costs (+2.8% a year ahead of SPY, beat 99.5% of random baskets) but costs (~8% a year) ate it.
What is new here: the decile sorts inside the top 100 by volume, the 3-day horizon, the comparison with the
equal-weight basket of the same coins (a cross-sectional effect should beat its own basket even when all alts
fall), the long-short with real perpetual-futures prices and funding, the volatility-scaled signal, and the liquid
top 30. Nothing here re-uses round 6's numbers; every price is downloaded again.

## 1. Sources (the effect and its costs)

| Source | What it reports |
|---|---|
| Lehmann (1990), "Fads, Martingales, and Market Efficiency", Quarterly Journal of Economics 105(1), 1-28; Jegadeesh (1990), "Evidence of Predictable Behavior of Security Returns", Journal of Finance 45(3), 881-898 | US stocks: last week's (last month's) losers beat its winners the next week (month): short-term reversal. |
| Jegadeesh & Titman (1993), "Returns to Buying Winners and Selling Losers", Journal of Finance 48(1), 65-91 | The overlapping-portfolio method used here (each period a new portfolio held K periods, 1/K of the money each). |
| Liu, Tsyvinski & Wu (2022), "Common Risk Factors in Cryptocurrency", Journal of Finance 77(2), 1133-1177 | 1,707 coins, 2014-2018, weekly sorts: **momentum** at 1-4 weeks (top minus bottom fifth +2.5% to +4.1% a week), stronger among larger coins. |
| Zaremba, Bilgin, Long, Mercik & Szczygielski (2021), "Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets", International Review of Financial Analysis 78, 101908 | 3,600+ coins: **1-day reversal** across coins, living in small, illiquid coins; the largest, most traded coins show daily momentum instead. |
| Bianchi, Babiak & Dickerson (2022), "Trading volume and liquidity provision in cryptocurrency markets", Journal of Banking & Finance 142, 106547 (Riksbank WP 413) | Daily reversal pays +2.2% a day equal-weighted, +0.6% value-weighted, before costs; concentrated in low-volume pairs (liquidity provision). |
| Dobrynskaya (2023), "Cryptocurrency Momentum and Reversal", Journal of Alternative Investments 26(1), 65-76 | ~2,000 of the largest coins, 2014-2020: momentum at 2-4 weeks (strongest at 2 weeks), reversal from about a month on, driven by past losers. |
| Binance fee schedule (binance.com/en/fee/schedule; binance.com/en/fee/futureFee) | Spot, regular tier: 0.10% maker and taker (0.075% paying in BNB). USD-M futures, regular tier: 0.02% maker, 0.05% taker. |
| Brauneis, Mestel, Riordan & Theissen (2021), "How to measure the liquidity of cryptocurrency markets?", Journal of Banking & Finance 124, 106041 | Against order-book benchmarks, volume-based measures (Amihud; Kyle & Obizhaeva) track crypto liquidity levels best: the reason slippage here is set by each coin's volume. |

So the literature is split by horizon and size: reversal at 1 day mainly in small coins, momentum at 1-4 weeks,
momentum at 1 day among the largest coins. Whether the top 100 of Binance shows reversal at 1, 3 or 7 days is the
open question; the fit years (section 7) are reported by year to show which sign it has and whether it flips.

## 2. Data

- **Spot daily klines, every Binance USDT pair ever listed** (the list: data.binance.vision's monthly-kline symbol
  folders plus exchangeInfo, which keeps delisted pairs with status BREAK). Downloaded from Binance's public
  market-data host `data-api.binance.vision/api/v3/klines` (1,000 daily candles a request; ~3 requests a pair) for
  pairs exchangeInfo knows; from data.binance.vision's monthly zips for the rest. Same files, fewer requests than one
  zip a month (as in round 6). **Cross-check:** one random month of data.binance.vision zips for 20 random kept pairs
  must match the API candle for candle (open time, close, quote volume); a mismatch on more than 1% of candles stops
  the study until explained. Candles from Jan 1, 2018 to the candle of Nov 30, 2026 (closing Dec 1, 00:00 UTC).
- **USD-M perpetual futures (test 3 only):** data.binance.vision monthly 1d klines and monthly funding-rate files
  (Binance's futures API refuses this network), for each coin that is in the top-100 universe at some close of test
  3's scored period and has a perp that month (`prepare.py perplist`: built from volume ranks and file names only,
  no return). Perp symbols with a multiplier (1000PEPEUSDT, 1MBABYDOGEUSDT, ...) are mapped to their base; returns are
  unaffected by the multiplier. Test 3's scored period ends with the last month for which the archive has monthly
  files for both klines and funding (checked from file names when the download list is built; logged).
- **T-bills:** US Treasury daily bill rates CSV (home.treasury.gov, one file a year), the 13-week (3-month)
  coupon-equivalent rate, accrued per calendar day (rate/365), last value carried over non-business days.
- **SPY (comparison only):** daily close and dividends from Yahoo's chart API (one request).
- **BTC, SOL:** from the spot panel (BTCUSDT, SOLUSDT).
- Raw files go to the scratch folder named by the environment variable `R9CR_SCRATCH` (one folder per source),
  never into the repo, and are deleted at the end.
- **Data checks before any return (`checks.json`):** the cross-check above; every single-day close-to-close change
  beyond 20x either way (redenominations that keep the symbol; only those moves are read). Rule fixed now: a jump
  that follows at least 2 days without candles is a redenomination and splits the pair's history like a long gap
  (held coins are frozen at the last price and sold); a jump with no halt before it is a real move and is kept
  (e.g. LUNA's crash). Candle counts and gaps.

## 3. Universe

1. **Coins only** (by base asset; `universe.py`): stablecoins, fiat and pegged tokens; wrapped and staked tokens;
   leveraged tokens (UP/DOWN/BULL/BEAR); tokenized stocks and ETFs are excluded (round 6's lists).
2. **No pump.fun tokens** (`blinding.json`): every kept base whose ticker matches a CoinGecko coin with a Solana mint
   ending in "pump" (pump.fun's mint suffix) was reviewed by name; pump.fun tokens and uncertain cases are excluded
   and never downloaded (round 8 shortnew's decisions were the starting point; PUMP itself is excluded).
3. **Name filter:** a base containing the name of an AI lab or model is dropped (counted only).
4. **Blinding cutoff (project rule):** a pair whose first Binance day is on or after 2026-10-17 is never downloaded.
5. **Eligible at decision close t:** a candle on the day ending at t; at least 35 days since the start of the pair's
   current history segment (a gap of more than 7 days without candles, or a confirmed redenomination jump, starts a
   new segment); a price at t-7 days in the same segment (forward-filled over gaps of up to 7 days); and a median
   daily USDT quote volume over the 30 days before t (missing days count as 0) of at least **$1M**.
6. **Top 100:** the eligible coins with the 100 highest 30-day median volumes (all of them when fewer than 100 are
   eligible) form the universe U(t). Volume stands in for size: Binance has no keyless market-cap history. BTC and
   ETH are members like any coin. **Top 30:** the 30 highest of U(t) (test 5).
7. **Perp universe (test 3):** the coins of U(t) whose USD-M perp has a daily candle at t and is at least 7 days old.

Counts from the file names (`universe_counts.txt`): see section 12.

## 4. Signals, portfolios, timing

- **Decision closes** are the daily closes at 00:00 UTC. The past L-day return of coin i at t is
  P_i(t) / P_i(t - L days) - 1, L in {1, 3, 7}; both prices are known at t.
- **Volatility-scaled signal (test 4):** z = ln(1 + past L-day return) / (sigma_i x sqrt(L)), with sigma_i the
  standard deviation of the coin's last 30 daily log returns (at least 20 of them in the segment). It ranks a drop
  by how unusual it is for that coin, so the losers are not just the wildest coins.
- **Deciles:** coins of the universe sorted by the signal; the bottom decile (losers) is the round(n/10) lowest
  (at least 3); the top decile (winners) the round(n/10) highest. With n = 100: 10 coins each.
- **Holding period = lookback** (H = L days) with **overlapping cohorts** (Jegadeesh & Titman 1993): the money is
  split into H equal cohorts; each decision close, one cohort is sold and re-bought as the current bottom decile,
  equal weight; each cohort holds H days. H = 1 is plain daily rebalancing. All cohorts are formed on the first
  day of a period. This gives one daily portfolio return series with no start-day luck.
- **Trading price:** the decision close itself (the same instant; in practice a few minutes later), with the costs
  of section 5. A one-day-delay version (trade at the next close) is reported as context: if the effect is a
  bid-ask bounce or a few minutes' overreaction, the delay removes it.
- **Halts and delistings:** a held coin without a candle keeps its last price (return 0); if it is still without a
  candle when its cohort next trades, it is sold at its last price at the forced-exit slippage. Delisted coins stay
  in the data and in the test.
- **Cash** (only when a cohort has nothing to buy) earns 0.

## 5. Costs (each side, every buy and sell)

- **Spot fee 0.10%** (Binance regular tier, taker, no BNB discount).
- **Spot slippage by the coin's 30-day median USDT volume:** >= $100M a day 0.05%; $20-100M 0.10%; $5-20M 0.25%;
  $1-5M 0.50%; a forced exit (no candle) twice the bucket, at least 0.50%. The buckets are round 6's (plus a $1-5M
  bucket for this study's lower floor): modelled, not measured from order books; a double-cost version is reported.
- **Perps (test 3):** fee **0.05%** a side (USD-M regular tier, taker), slippage by the **perp's** own 30-day median
  quote volume with the same buckets, and **funding**: at each funding time (every 8 hours for most perps; the
  archive's own times and rates) a long pays rate x notional, a short receives it (negative rates the other way).
  A position held from close t to close t+1 takes the funding times in (t, t+1].
- Cost each rebalance = sum over coins of |target - current position| x (fee + slippage). Holding BTC, SOL or SPY
  pays one buy. Taxes not modelled.

## 6. The tests (k = 5) and the variants the fit years choose from

| # | Test | Universe | Fixed | Chosen on the fit years |
|---|---|---|---|---|
| T1 | **Daily losers, long only:** hold the bottom decile by past 1-day return, rebalanced daily | top 100 | L = H = 1 | nothing |
| T2 | **Weekly losers, long only:** bottom decile by past 7-day return, 7 overlapping cohorts | top 100 | L = H = 7 | nothing |
| T3 | **Long-short with perps and funding:** $0.50 long the bottom decile and $0.50 short the top decile per $1, on USD-M perps (1x gross, no leverage) | top 100 with a perp | sorted by the spot signal | L = H in {1, 3, 7} |
| T4 | **Volatility-scaled losers, long only:** bottom decile by the volatility-scaled signal | top 100 | | L = H in {1, 3, 7} |
| T5 | **Liquid top 30, long only:** bottom decile (3 coins) by past return | top 30 | | L = H in {1, 3, 7} |

- **How the fit years choose (T3-T5):** the variant with the highest mean daily log return after costs (the
  highest compounded growth) on the fit years. For T3 the fit years use **spot prices for both legs** with the perp
  fee and slippage and no funding (perps and funding are not downloaded for the fit years; many coins had no perp
  before 2021); the scored years use the perps' own prices and funding.
- The frozen choices go in `frozen.json`, committed before the scored years are computed. Then the scored years are
  computed **once**, for every variant (3 horizons x {long only, long-short, volatility-scaled, top 30}), but only
  the five tests can pass.
- **Direction is fixed:** every test buys losers (and T3 shorts winners). If the fit years show momentum instead,
  that is reported; no momentum test is added (round 6 already scored momentum on these years).

## 7. Time split

- History: decision closes from **2020-01-01** (the first January with at least ~60 kept USDT pairs: 85 had a
  January 2020 file, only 22 a January 2019 one; section 12) to **2026-12-01 00:00 UTC** (the close of the Nov 30
  candle). Earlier data are used only for lookbacks and volumes. With fewer than 10 coins in the pool on a day, no
  portfolio is formed that day (cash).
- **Fit:** decision closes 2020-01-01 to 2024-07-31; returns through 2024-08-01 00:00 (1,674 days, 66%).
- **Scored once:** a fresh start at the 2024-08-01 00:00 close (every cohort formed then) to 2026-12-01 00:00
  (852 days, 34%; T3 to the end of the perp archive's last month with monthly files: November 2026 files are
  listed). Nothing about the scored period's returns is computed before `frozen.json` is committed (except what
  section 0 says was already known).

## 8. Nulls and benchmarks

1. **Equal-weight basket** of the same universe (top 100, or top 30 for T5), rebalanced weekly at the Monday 00:00
   close (and on the period's first day), with the same costs. The cross-sectional benchmark.
2. **Holding BTC** from the period's first close (one buy).
3. **Random portfolios:** 1,000 simulated portfolios with the same cohorts, the same number of coins and the same
   number of swaps at each rebalance as the test (coins that left the universe are dropped first), filled at random
   from the same universe, same costs (T3: random long and random short legs from the perp universe, same funding
   rules).
4. Context only (no test): T-bills; holding SOL; staking SOL (~5% a year on top); SPY with dividends; the memecoin
   rule (~-5% a trade, from the project's earlier work; nothing about it is opened).

## 9. The bar (fixed now)

k = 5, so the level is **P < 0.05/5 = 0.01**, one-sided, on the scored period. P values: circular block bootstrap of
the daily differences in log returns (test minus benchmark), blocks of 28 days, 10,000 resamples, seed 20261201,
centred: P = (1 + #{resampled mean - observed >= observed}) / 10,001. The **uncentred position** is reported next to
it: the share of resampled histories in which the test was not ahead (resampled mean <= 0).

- **Long-only tests (T1, T2, T4, T5) pass only if all three hold:** beats the equal-weight basket (P < 0.01), beats
  holding BTC (P < 0.01), and beats the random portfolios: P_random = (1 + #{random portfolios ending with at least
  as much money}) / 1,001 < 0.01.
- **T3 (long-short, market neutral) passes only if:** it beats T-bills (P < 0.01) and the random long-short
  portfolios (P_random < 0.01). Against BTC and the basket it is reported, not tested.
- `selftest.py` checks the engine on made-up numbers and the bootstrap's false-alarm rate with overlapping 7-day
  holds on a made-up market with no predictability (reported in `selftest.json`; first run, before this commit:
  1.75% of 400 made-up markets gave P < 0.01 and 4.75% gave P < 0.05, so the bootstrap is about right, slightly
  generous in the far tail; the three-part bar is stricter than any one P).

## 10. Reported

- **Fit years, the relation itself:** for L = 1, 3, 7, each decile's average next-L-day return minus the universe's
  average, by calendar year, with the bottom-minus-top spread (positive = reversal, negative = momentum) and a
  block-bootstrap P; the same for the top 30 and the volatility-scaled signal. After scoring, the same table for the
  scored years.
- For every variant, fit and scored: yearly growth after costs and before costs, worst drawdown, $2,000 becomes,
  trading a day (buys plus sells as a share of the money) and the yearly cost drag, coins held, funding paid or
  received (T3), the P values (centred and uncentred) against each benchmark, and the random-portfolio position.
- Calendar-year returns of the five tests and the benchmarks. Context (no verdict): the one-day delay, double
  costs, the weekly-on-Mondays version of T2 (one cohort, as a beginner would do it).
- The comparison with T-bills, BTC, SOL, staked SOL, SPY and the memecoin rule; what it would take with
  $700-$2,000.

## 11. Files

`common.py` (paths, costs, HTTP), `namefilter.py` (hashed name filter), `list_symbols.py` (names and months),
`universe.py` (rules 3.1-3.4; `universe_counts.txt`), `blinding.json` (pump.fun decisions), `fetch.py` (downloads),
`prepare.py` (panel, checks, universe, perp list), `engine.py` (cohorts, random null, bootstrap), `selftest.py`,
`study.py` (`--period fit`, `--freeze`, `--period scored`, `--context`), `report.py`. Results: `results_fit.json`,
`frozen.json`, `results_scored.json`, `TABLES.md`, `RESULTS.md`.

## 12. Counts from file names (no price)

From `universe_counts.txt` (Dec 1, 2026): 793 USDT pairs in the S3 listing or exchangeInfo; excluded: 120
tokenized stocks, 50 leveraged tokens, 29 stablecoins/fiat/pegged, 4 wrapped/staked, 3 pump.fun tokens (ACT, PNUT,
PUMP; the other 18 names in `blinding.json` have no Binance USDT spot pair), 5 by the name filter (4 coins and 1
tokenized stock), 1 blinded (a tokenized stock first listed after Oct 17, 2026). **Kept: 581 pairs** (386 trading,
194 delisted (status BREAK), 1 only on data.binance.vision). Kept pairs with a monthly file in January: 2018: 6,
2019: 22, 2020: 85, 2021: 186, 2022: 309, 2023: 317, 2024: 358, 2025: 380, 2026: 420. The pump.fun review: 63 kept
bases share a ticker with some CoinGecko coin whose Solana mint ends in "pump"; all 63 are older or non-Solana
projects that only share the ticker (e.g. ETH, SOL, DOT, PEPE, WIF), so all are kept (`blinding.json`).

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-12-01 14:59 | Data checks (`checks.json`): the API matched data.binance.vision's zips on all 597 sampled candles (20 pairs); 6 jumps beyond 20x: BNX, COCOS, DREP, QUICK, SUN after 3-5 days without candles (redenominations: split, by the rule fixed in section 2) and LUNA's May 2022 crash (no halt: kept). | Yes for returns: only those 6 single-day moves were read |
| 2026-12-01 15:00 | Perp download list (`prepare.py perplist`): one perp per coin and month (the same-name perp first, else a multiplier perp such as 1000PEPEUSDT), and multiplier perps' prices divided by the multiplier (the price of one coin), so a coin whose perp changed name between months keeps one continuous price. 4,143 perp-months, 358 coins; funding files exist through November 2026. | Yes (names and months only; no perp file opened) |
| 2026-12-01 15:01 | Fit run done; picks (`frozen.json`): T3 = 7 days, T4 = 7 days, T5 = 7 days (every family's least-bad horizon; all 12 variants lost money after costs in the fit years, and before costs too). | n/a (the choice rule of section 6, applied as written) |
| 2026-12-01 15:12 | SPY (comparison only): Yahoo's chart API refused after 5 tries (rate limit; other agents use it), so SPY's daily closes come from Nasdaq's public quote API (api.nasdaq.com, fetched with curl: it refuses Python's urllib) and its dividends from stockanalysis.com's public dividend list, added back on each ex-dividend date. | Yes for the tests (SPY is context only and not part of any test) |
| 2026-12-01 16:13 | Perp files downloaded (4,143 perp-months): every planned kline and funding file exists through October 2026; November 2026's funding files exist but its monthly kline files are not published yet. By the rule of section 2, **T3 is scored on Aug 1, 2024 - Nov 1, 2026 00:00** (822 days); the other tests to Dec 1. (Section 7's "November 2026 files are listed" referred to funding files only.) | Yes (file presence only; no perp price or funding value read) |
