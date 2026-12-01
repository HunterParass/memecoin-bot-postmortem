# Chart patterns on crypto (head-and-shoulders, double tops, triangles...): the plan, fixed before any price was read (Dec 1, 2026)

**Question.** On crypto, do chart patterns found by algorithm (Lo, Mamaysky and Wang 2000) change what the next 1-10
days' returns look like, and does trading them the textbook way beat holding and random entries after costs, on
years not used to choose anything?

Written 14:00-14:45 UTC, Dec 1, 2026, before any price was downloaded. Done before this plan: (1) the paper's text
was read (NBER working-paper scan, and the published version via a course page; section 9); (2) the pattern code
was run on **synthetic random walks only** to see what the paper's bandwidth rule does (section 2.2); (3) the
Binance archive was listed: symbol names and which monthly files exist (no file content, no price, no volume).
Nothing else. Changes go in the Amendments table at the end, with the time and whether they were decided before
any of their data was read.

Earlier work used, not repeated: research/quant/round8/folklore (RSI, MACD, Bollinger, CME gaps, buy-the-dip on BTC,
SOL, SPY) and research/quant/round6/trend (moving-average and momentum rules). Their methods were read (costs,
next-bar execution, random-timing nulls, block bootstrap); their result tables were not used to choose anything here.
Round 6's SPY figure for Dec 2023 - Nov 2026 is quoted in the comparison (section 8) instead of downloading SPY again.

No accounts, keys, trades or money. Nothing is built.

## 1. Data (public, keyless, User-Agent "research-script/1.0", one request at a time with a short pause)

| What | Source |
|---|---|
| Spot candles, 4-hour (`4h`) and daily (`1d`), every USDT pair including delisted ones | data.binance.vision, `data/spot/monthly/klines/<SYM>/<interval>/<SYM>-<interval>-<YYYY-MM>.zip` (bucket listing at `s3-ap-northeast-1.amazonaws.com/data.binance.vision`) |
| 13-week T-bill rate (the cash comparison) | US Treasury daily bill rates CSV, `home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates...` |

Raw files go to the scratch folder named by the environment variable `R9CC_RAW` (one new empty folder per source),
never into the repo, and are deleted at the end. Binance's timestamps switch from milliseconds to microseconds in
2025; both are handled.

**Data end.** The last month whose monthly file exists for BTCUSDT when downloading starts (2026-10 or 2026-11; the
listing is re-checked just before the download). Daily files for a part month are not used.

**Universe ("the ~50 largest USDT pairs by volume, as they were").** At each quarter start (Jan 1, Apr 1, Jul 1,
Oct 1; from 2018-01-01), every eligible USDT pair is ranked by its total quote volume (USDT) over the previous
calendar month, from its `1d` file for that month; the top 50 are members for the quarter. BTC, ETH and SOL are
always members once listed (SOL from Q4 2020). A pair delisted during a quarter stays a member until its data ends;
open trades exit at its last close. Early 2018 has fewer than 50 USDT pairs: all eligible ones are members.

**Not eligible (by name of the base asset, fixed now):**
- Stablecoins, fiat and pegged: USDC, BUSD, TUSD, PAX, USDP, USDS, USDSB, DAI, FDUSD, USDE, PYUSD, USD1, RLUSD,
  XUSD, EURI, AEUR, EUR, GBP, AUD, BRL, TRY, RUB, UAH, NGN, ZAR, IDRT, BIDR, BVND, BKRW, GYEN, SUSD, UST, USTC, VAI,
  FRAX, LUSD, USDD, USDJ, BFUSD, PAXG, XAUT; wrapped or staked copies: WBTC, WBETH, BETH, BNSOL, BTCB.
  Safety net (prices only, before any return): a member whose daily closes in its ranking month all lie within
  0.97-1.03 is treated as an unlisted stablecoin and dropped (logged as an amendment).
- Leveraged tokens: a base equal to X + UP / DOWN / BULL / BEAR where X is another listed base or empty.
- pump.fun-born tokens (the owner's rule: none at all): PNUT, ACT, GOAT, MOODENG, CHILLGUY, FARTCOIN, PIPPIN,
  ZEREBRO, GRIFFAIN, VINE, JELLYJELLY, PUMP, BAN, SWARMS, ALCH, ARC, LUCE, MICHI, RETARDIO, SIGMA, FWOG. Any other
  pair later found to be pump.fun-born is dropped and logged.
- Ticker names: any ticker containing a word on a hashed blocklist (names of AI models and labs; the words are
  stored only as SHA-256 hashes) is masked as `MASKED<n>` in every saved file. The coin stays in the analysis.

**Downloads.** (a) `1d` files of every eligible pair for each ranking month (the month before each quarter start):
about 10,000 small files. (b) `4h` files for every member for each month of each quarter it is a member, plus the two
months before each membership spell (warm-up: a 38-day window needs 38 days). Daily candles are built from the 4h
candles (UTC days; close = the last 4h close of the day; quote volume summed). (c) The Treasury CSVs for 2018-2026.

**Checks on prices only, before any return (`checks.json`):** missing 4h bars inside downloaded spans (forward-filled
on the regular grid, as the paper fills missing prices with the last one; counted per coin); days with fewer than six
4h bars; for BTC, ETH and SOL, the daily closes built from 4h against Binance's own `1d` file for the ranking months
(expected identical); members by quarter (count, any stablecoin safety-net hit). Data rule fixed now: if more than
0.5% of member bars are filled, the affected coins are listed and the reason looked for before going on.

## 2. Pattern detection (Lo, Mamaysky and Wang 2000, Section II; bar units, the same code for 1d and 4h)

### 2.1 As in the paper

- **Windows.** Rolling windows of l + d = 38 bars (l = 35, d = 3), one starting at every bar.
- **Smoothing.** Nadaraya-Watson kernel regression of the closes on the bar index inside each window, Gaussian
  kernel (eqs. 9, 10, 14). Prices, not log prices (the fit is scale-free; each window is divided by its first close).
- **Extrema.** Bar k is an extremum when the sign of the fit's slope at k differs from that at k + 1 (eq. after 14;
  a maximum when it goes + to -), using the analytic slope of the kernel fit; a slope of exactly 0 takes the sign
  of the bar before. Each extremum takes the highest (maximum) or lowest (minimum) close within bars [k-1, k+1].
  Pattern conditions use those closes. Extrema alternate maximum / minimum by construction.
- **Completion and lag.** A pattern counts in a window only if its final extremum is at bar l - 1 = 34 of the
  window (0-based), so each is counted once; it is "seen" at the close of the window's last bar (bar 37), d = 3 bars
  after completion. Trades start there (section 3). The paper's conditional return is the one-bar log return from
  the close of bar 38 to the close of bar 39 (its log(1 + R_{t+l+d+1})).
- **The ten patterns** on five consecutive extrema E1..E5 (E5 the one at bar 34):
  - HS: E1 a maximum; E3 > E1, E3 > E5; E1 and E5 within 1.5% of their average; E2 and E4 within 1.5% of their
    average. IHS: the mirror (E1 a minimum, E3 below both, same 1.5% conditions).
  - BTOP: E1 a maximum; E1 < E3 < E5; E2 > E4. BBOT: E1 a minimum; E1 > E3 > E5; E2 < E4.
  - TTOP: E1 a maximum; E1 > E3 > E5; E2 < E4. TBOT: E1 a minimum; E1 < E3 < E5; E2 > E4.
  - RTOP: E1 a maximum; the tops (E1, E3, E5) each within 0.75% of their average; the bottoms (E2, E4) each within
    0.75% of theirs; lowest top > highest bottom. RBOT: E1 a minimum, tops E2, E4, bottoms E1, E3, E5, same.
  - DTOP: E1 a maximum; Ea = the highest maximum after E1 among the window's extrema; E1 and Ea within 1.5% of their
    average; Ea more than 22 bars after E1. DBOT: the mirror with the lowest minimum Eb. Reading fixed now (the paper
    leaves it open): E1 is the window's first extremum, Ea is taken among the extrema up to bar 34, and Ea must be the
    extremum at bar 34 (the one that completes the pattern); the 22-bar gap uses the dates of the matched closes.
  - "Within x% of their average": |E - mean| <= x% of the mean, for each one.
- **Not used:** the paper's volume-trend split (it splits each 5-year period into halves; not a trading signal).

### 2.2 The bandwidth: where this study departs from the paper, and why

The paper sets the bandwidth to 0.3 x h*, with h* the window's cross-validation (CV) bandwidth, chosen "through trial
and error, and by polling professional technical analysts" (Section I.C, footnote 5). On synthetic random walks
(`calibrate.py`, no market data; 2% and 4.5% daily volatility, 38-bar windows, CV grid 0.5-40 bars):
- The CV **as printed** (eq. 13: the left-out close leaves the weighted sum but its weight stays in the denominator
  g_h of eq. 8) picks h* near the top of any grid (median 37 bars at 2% volatility, 11 at 4.5%); at 0.3 h* the
  curve keeps about 0.7-1.7 extrema per window, so five-extremum patterns almost never appear (0 in 9,784 windows).
- The **usual** leave-one-out CV picks the bottom of the grid (h* about 0.5); the curve then traces every wiggle
  (about 12 extrema per window) and gives 6 to 12 times the paper's random-walk counts.
- Neither reproduces the paper's own random-walk counts (Table I, "Sim. GBM": e.g. 1,227 broadening tops, 1,049
  triangle tops and 577 head-and-shoulders in 423,556 stock-days).

**Frozen choice:** one fixed bandwidth of **h = 1.4 bars** for every window: the value at which synthetic random
walks give the paper's random-walk frequency of the four patterns that depend only on the order of the extrema, not
on volatility (BTOP + BBOT + TTOP + TBOT: 105.8 per 10,000 windows in the paper; 109.8 at h = 1.4 and 90.1 at 1.5;
`calibration.json`). At h = 1.4 the random-walk counts of the other patterns also land near the paper's for the
daily volatility of a small stock or a large coin (4.5%: HS 13.2, BTOP 31.9, TTOP 30.5, RTOP 1.6, DTOP 13.8 per
10,000 windows, against the paper's 13.6, 29.0, 24.8, 2.9, 12.6; at 3%: HS 24.3, RTOP 3.5, DTOP 19.4). About 5.7
extrema per 38-bar window: patterns span the window, as in the paper's figures. Reported without a verdict: h = 1.0 and h = 2.0 (counts, KS), and the paper's printed CV
rule on the real windows (h* and extrema per window: a diagnostic).

### 2.3 Trades (the textbook direction; my reading of Edwards and Magee, Bulkowski, the usual beginner sources)

- **Reversal patterns, entered at the close of the bar the pattern is seen** (the paper's timing): HS -> short
  (bearish top); IHS -> buy; DTOP -> short; DBOT -> buy. "Short" also stands for "sell what you hold and buy it back
  later": against holding, the money is the same (section 4 has the short's extra costs).
- **Triangles, rectangles and broadening formations: trade the breakout.** Upper line: rectangles, the highest top;
  triangles and broadening, the least-squares line through the tops. Lower line: the lowest bottom / the line through
  the bottoms. From the bar the pattern is seen (inclusive) through the 10th bar after it, the first close above the
  upper line -> buy at that close; below the lower line -> short at that close. If the lines have crossed (a
  triangle's apex) or there is no breakout by then: no trade.
- **Exit:** after H bars, at the close. **One position per coin per test:** a signal on a coin that already has an
  open position in the same test is skipped. A coin's own data ending (delisting) exits at its last close.
- **H (holding) is the only thing chosen on the fit period**, per test, from {1, 3, 5, 10} days (4-hour test: {6, 18,
  30, 60} bars): the H with the highest average net return per trade on the fit period (ties: the shorter).
  Frozen in `frozen.json` with the code's hash and committed before any scored-period number is computed.

## 3. Execution and the portfolio

- Signals are read at a bar's close; the trade fills at that close (crypto trades around the clock: the next bar's
  open is the same price a moment later).
- **Portfolio (calendar time):** each bar the money is split equally across the open positions of the test; with none
  open it sits in cash (USDT, 0%). Bar return = the average over open positions of (direction x the coin's bar return
  - costs falling on that bar). Daily portfolio returns compound the bars of each UTC day (4-hour test).
- Each period starts flat. Signals may use prices from before the period; only positions entered inside the period
  count; positions still open at its end are closed at the last close (with the exit cost).

## 4. Costs (each side, every buy and every sell, including short entries and exits)

- **Fee 0.10%** (Binance spot standard taker fee, VIP 0, without the BNB discount: binance.com/en/fee/schedule).
- **Slippage by volume**, from the coin's average daily quote volume over the 30 days before entry: at least $100M
  0.02%; $20-100M 0.05%; $5-20M 0.10%; under $5M 0.25%. Kaiko measured Binance bid-ask spreads of about 2-8 basis
  points even for meme coins in mid-2024 (Axios, Jun 21, 2024, "Charted: Meme coin liquidity, by exchange"; Kaiko,
  "A cheatsheet for bid-ask spreads", Jan 2023: BTC and ETH tightest on Binance); a market order pays about half the
  spread, so the tiers are set well above that to cover 2018-2019 and fast markets right after a breakout.
- **Shorts** also pay a borrow cost of 10% a year (charged per bar held), about the middle of Binance margin rates for
  large altcoins (binance.com/en/margin/interest-history); sensitivity at 0% and 25%.
- Holding (benchmarks): no cost. Taxes: not modelled.

## 5. Time split

- **Fit (first look; chooses H only):** 2018-01-01 to 2023-11-30 (about two thirds of the history).
- **Scored once:** 2023-12-01 to the data end (section 1).

## 6. The tests (k = 5), the nulls and the bar

| # | Test | Bars | Patterns and direction |
|---|---|---|---|
| T1 | Head-and-shoulders family | daily | HS short, IHS buy |
| T2 | Double tops and bottoms | daily | DTOP short, DBOT buy |
| T3 | Triangle and rectangle breakouts | daily | TTOP, TBOT, RTOP, RBOT: the breakout's direction |
| T4 | All ten patterns pooled | daily | as above; BTOP, BBOT: the breakout's direction |
| T5 | All ten patterns pooled | 4-hour | as T4 |

**Nulls and benchmarks (scored period):**
- **Random entries:** 2,000 random portfolios. Each keeps, for every coin, the test's number of trades with the same
  directions and holding H, at random entry bars among the bars when that coin was a member in the scored period
  (with H bars of data after), never overlapping on a coin (placed uniformly among all non-overlapping layouts); the
  same costs. P_rand = (1 + # random portfolios with an end value >= the test's) / 2,001. This is the uncentred
  position: the share of random portfolios at least as good.
- **Holding the equal-weight basket** of the members (rebalanced daily, no costs) and **holding BTC.**
- **Bootstrap:** circular block bootstrap (blocks of 20 days, 10,000 resamples) of the daily difference between the
  test's portfolio return and the benchmark's (basket; BTC). One-sided. P_centred = (1 + #{mean* - mean >= mean}) /
  10,001; uncentred position = (1 + #{mean* <= 0}) / 10,001. A benchmark's P is the larger of the two.

**The bar:** P < 0.05 / 5 = **0.01** for all three of P_basket, P_BTC and P_rand. A test "passes" only then; otherwise
"no evidence", stated in dollars on $2,000. Anything that passes would still need a registered forward paper test
(the owner's yes) before any money.

## 7. The paper's own test (reported for fit and scored periods, daily and 4-hour; no verdict)

- **Returns normalised per coin and period:** each one-bar log return minus the coin's mean, divided by its standard
  deviation, over the bars it was a member in that period (the paper's eq. 21, with coins for stocks and fit/scored
  for its 5-year subperiods). Unconditional = all member bars of all coins, pooled.
- **Conditional** = the normalised one-bar return from the close of bar 38 to bar 39 of each pattern's window.
- **Kolmogorov-Smirnov** (eq. 19; asymptotic P from eq. 20) and the **decile goodness-of-fit Q** (eqs. 15-17; chi-square,
  9 degrees of freedom), per pattern. Also an **empirical P**: the same KS against 1,000 random sets of the same coins
  at random member bars (crypto coins move together; the asymptotic P assumes independence, which the paper itself
  calls "not plausible"). Bonferroni across the 10 patterns is shown next to each.

## 8. What gets reported (RESULTS.md, TABLES.md, results.json)

- **How often** each pattern appears (count, per coin-year), daily and 4-hour, fit and scored.
- **The average path after it**: mean return from the seen close to 1, 3, 5 and 10 days later (4-hour: 6, 18, 30, 60
  bars), raw and minus the basket over the same days, next to random member days (the unconditional mean) and the
  random-day percentile.
- **The five tests on the scored period, once:** trades, hit rate, average net trade, end value of $2,000, worst fall,
  P_basket, P_BTC, P_rand (and the centred and uncentred bootstrap numbers), the verdict. The same on the fit period,
  without verdicts.
- **Sensitivities (no verdict):** zero costs; borrow 0% / 25%; bandwidth 1.0 / 2.0 (counts and KS only); the long
  side only of each test (what a spot-only beginner can do).
- **Comparison on $2,000 over the scored period:** T-bills (Treasury 13-week rate), holding BTC, holding SOL and SOL
  staked (+~5% a year), holding SPY (round 6's trend study, Dec 2023 - Nov 2026: about 18.3% a year), the memecoin
  rule (about -5% a trade, from the project's earlier work; nothing about it is read here). What it takes in practice
  with $700-$2,000.

## 9. Sources

- Lo, A. W., H. Mamaysky and J. Wang (2000), "Foundations of Technical Analysis: Computational Algorithms,
  Statistical Inference, and Empirical Implementation", Journal of Finance 55(4), 1705-1765; NBER Working Paper 7613
  (nber.org/papers/w7613). Text read from the published version at cis.upenn.edu/~mkearns/teaching/cis700/lo.pdf.
- Edwards, R. D. and J. Magee, *Technical Analysis of Stock Trends* (the paper's pattern source); Bulkowski,
  *Encyclopedia of Chart Patterns* (breakout entries).
- Binance fee schedule (binance.com/en/fee/schedule); Binance margin interest rates
  (binance.com/en/margin/interest-history); Kaiko via Axios (axios.com/2024/06/21/charted-meme-coin-liquidity-by-exchange-crypto);
  Kaiko, "A cheatsheet for bid-ask spreads" (kaiko.com/resources/a-cheatsheet-for-bid-ask-spreads).

## 10. Order of work and commits

1. This plan, `patterns.py`, `calibrate.py`, `calibration.json`, `listing.py` (commit, before any price).
2. `fetch.py` downloads; `universe.py` builds the members; `checks.py` writes `checks.json` (prices only).
3. `selftest.py`: the pattern rules on hand-made extrema, the kernel slope against finite differences, the trade and
   portfolio accounting, costs, the non-overlapping random placement and the bootstrap, on synthetic data.
4. `fit.py` computes the fit period only (it cuts the data at 2023-11-30 before computing anything) and writes
   `fit_results.json` and `frozen.json` (commit before scoring).
5. `score.py` runs once on the scored period and writes `results.json`; `report.py` makes `TABLES.md`; RESULTS.md
   (commit).

Known before starting, from general knowledge (not from this data): the 2018 and 2022 crypto crashes, BTC's highs in
2021, 2024 and 2025, and that this project's earlier rounds found almost nothing that beats holding after costs.
The paper found that several patterns change the one-day return distribution (strongly for Nasdaq stocks, mixed for
NYSE/AMEX) but did not test trading profits.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 14:30 | **Data end, by the rule of section 1:** BTCUSDT's 2026-11 monthly file did not exist yet (HTTP 404 on a header request), so the data end is **2026-10-31** and the scored period is Dec 1, 2023 - Oct 31, 2026 (35 months). | Yes. |
| Dec 1, 14:31 | **Bug fix, listing:** newer archive entries carry extra checksum fields, so the first listing stopped at 2025-01 for every pair; the key pattern was fixed and the listing redone before any download. | Yes. |
| Dec 1, 15:21 | **Bug fix, downloads:** four ranking files of pairs with non-ASCII tickers (two Chinese-named BNB-chain meme coins) failed because the URL was not encoded; fixed and fetched; the universe was rebuilt. | Yes: names and ranking-month volumes only. |
| Dec 1, 15:22 | **Stablecoin safety net triggered as planned:** the pair "U" (closes all within 0.97-1.03 in its ranking months) was dropped in Q2-Q4 2026. | Yes: only the 0.97-1.03 check. |
| Dec 1, 15:22 | **New exclusion: tokenized stocks and ETFs.** In 2025-26 Binance listed stock and ETF tokens with a "B" suffix (AAPLB, NVDAB, SPYB, TQQQB, CRCLB, SNDKB, SPCXB...); three reached the top 50 in 2026. They are not crypto coins, so every USDT pair whose base ends in "B" and first appears in the archive in 2025-06 or later is not eligible (105 pairs; all look like stock or ETF tickers). The next pairs by volume fill their places. | Yes: names and ranking-month volumes only; no 4h file had been read. |
| Dec 1, 15:52 | **After the first fit run, before any scored-period number:** (1) bug fix: the T-bill comparison had no rate for Jan 1 (no quote), which made its value missing; the first quote is now carried back. (2) Added, descriptive only: the standard deviation of the conditional normalised returns (the fit showed the paper's KS rejects mostly because returns after a pattern are calmer, sd 0.5-0.85 of a random bar's). No test, rule, choice or bar changed; the fit was re-run (same H for every test) and frozen.json re-made. | Yes: the scored period had not been computed or read. |
| Dec 1, 15:22 | **Note, not a change:** two Chinese-named BNB-chain meme coins (launched on four.meme, not pump.fun) are members in Q3 and Q4 2026; they stay, by the rules. Three tickers are masked as MASKED1-3. | - |
