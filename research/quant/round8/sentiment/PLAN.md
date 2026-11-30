# Fear & Greed, Hash Ribbons and stock-to-flow: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Do three signals beginners see quoted every day, used as simple long-only rules (all in, or in
T-bills; or a weekly buy that grows in fear), beat holding and plain weekly dollar-cost averaging (DCA), on return
AND on risk, after costs, on years not used to choose them?

- The Crypto Fear & Greed Index ("be fearful when others are greedy, and greedy when others are fearful").
- Hash Ribbons (miners capitulate, then the hash rate recovers: "buy").
- The stock-to-flow (S2F) model's deviation (price far below the model value: "buy").

Written at 21:18 UTC on Nov 30, 2026 (committed 21:19), before any index value, hash rate, supply figure, price or T-bill rate was
downloaded. Probing showed only metadata: Coin Metrics' community API answered a one-day request for `HashRate`,
`SplyCur`, `IssTotNtv`, `PriceUSD` and `AssetEODCompletionTime` for BTC (only the column names were printed, no
value); alternative.me's API, data.binance.vision and the US Treasury's bill-rate CSV answered with HTTP 200 (status
codes only, nothing saved or read). **No value or return had been read.** Later changes go in the Amendments table at
the end, with the time and whether they were decided before any of their data was read.

Nothing is traded. No account, key or login is used. Memecoins and the owner's bot are left out entirely.

## 1. Data (public, keyless, about one request a second, User-Agent "research-script")

| What | Source and exact field | Span used |
|---|---|---|
| Crypto Fear & Greed Index | alternative.me, `https://api.alternative.me/fng/?limit=0&format=json` (one request): `value`, `value_classification`, `timestamp`; the newest row's `time_until_update` and the download time are kept to check when the index updates | 2018-02-01 on |
| BTC daily price | Coin Metrics community API `PriceUSD` (`community-api.coinmetrics.io/v4/timeseries/asset-metrics`, `assets=btc`, `frequency=1d`); `PriceUSD(d)` is day d's close in dollars (checked against Binance below) | 2010-07-18 to 2026-11-29 |
| BTC hash rate | Coin Metrics `HashRate` (mean hashes per second that day, from block count and difficulty) | 2009 on |
| BTC supply and new coins | Coin Metrics `SplyCur` (coins in existence at the end of the day), `IssTotNtv` (new coins issued that day) | 2009 on |
| When each day's data was complete | Coin Metrics `AssetEODCompletionTime` | 2009 on |
| SOL daily price | Binance spot SOLUSDT daily klines, `data.binance.vision/data/spot/monthly/klines/SOLUSDT/1d/` (daily files for Nov 2026); close = 23:59:59 UTC | 2020-08-11 to 2026-11-29 |
| Price checks | Binance spot BTCUSDT daily klines (Nov 2020 on); Coin Metrics `PriceUSD` for SOL | check only |
| T-bills | Yahoo `^IRX` (13-week T-bill discount rate, daily; one request); US Treasury "Daily Treasury Bill Rates" CSV (13-week bank discount, `home.treasury.gov`, one file a year 2012-2026), check and fallback | 2012 on |

**One BTC price series.** The brief named Binance for BTC from 2017. BTC uses Coin Metrics' `PriceUSD` throughout
instead: one dollar series 2010-2026 with no splice, and round 8's on-chain study found Binance's BTCUSDT closes off
the dollar by more than 1% on 10-31% of days in 2017-2019 (USDT off its peg), inside this study's Fear & Greed fit
years. Binance's BTCUSDT closes are a check. SOL uses Binance's SOLUSDT closes, as the brief says (Coin Metrics' SOL
price is the check).

**Timing (no look-ahead).** Trades happen at a day's close (00:00 UTC). The position over day t's return (close of
t-1 to close of t) is decided at the close of t-1, so:
- **Fear & Greed:** the value stamped day d (timestamp 00:00 UTC of d) is taken as published at about 00:00 UTC of d,
  computed from data before then. A trade at the close of t uses values stamped up to t (about 24 hours old). If data
  rule (c) trips, values stamped up to t-1 only.
- **Hash rate, supply, new coins:** Coin Metrics' day d is final the next day. A trade at the close of t uses them up
  to day t-1 (data rule (b) may make this t-2).
- **Prices:** a trade at the close of t knows closes up to t.

**T-bills.** Cash earns the 13-week T-bill: the previous day's `^IRX` discount rate d (in %) turned into a
bond-equivalent yield y = 365 d / (36000 - 91 d), accrued per calendar day, (1 + y)^(1/365) - 1 (the same as round
8's on-chain and leverage studies).

**Checks before any return (`checks.json`; values and dates only, never a return; no data line is printed):** row
counts and gaps of every series; the hour of every Fear & Greed timestamp and the update time implied by
`time_until_update`; which numbers carry which `value_classification` label (the label ranges); Coin Metrics'
`PriceUSD(d)` against Binance's BTCUSDT close of d; Binance's SOLUSDT close against Coin Metrics' SOL `PriceUSD`;
`AssetEODCompletionTime(d)` against the close of d+1; `^IRX` against the Treasury's rate.
**Data rules, fixed now:**
- (a) If two price sources differ by more than 1% on more than 1% of the days in a scored period, stop and find out
  why (an amendment).
- (b) If Coin Metrics' day d was completed after 00:00 UTC of d+2 on more than 5% of days in 2022-2026, the on-chain
  lag grows by one day for v4 and v5.
- (c) Fear & Greed: if any timestamp in 2021-2026 is not at 00:00 UTC, or the next update implied by
  `time_until_update` is not between 00:00 and 03:00 UTC, the index lag grows by one day (a trade at the close of t
  uses values stamped up to t-1). Either way the version with one more day of lag is shown without a verdict.
- (d) A missing day (index, price, metric) is carried forward from the last known day; the gaps are counted.
- (e) If `^IRX` and the Treasury rate differ by more than 0.25 points on more than 2% of common days, or Yahoo fails,
  the Treasury rate is used.

## 2. Time split (each scored period is computed once)

| Signal | Fit / in-sample period | Scored period (returns from the close of the first date to the close of the last) |
|---|---|---|
| Fear & Greed (v1, v2, v3) | 2018-02-01 to 2021-11-30 (SOL from 2020-08-11) | close of 2021-11-30 to close of 2026-11-29: 1,825 days, 60 calendar months (Dec 2021 - Nov 2026, the last a day short); DCA buys every 7 days from 2021-12-01: 261 buys |
| Hash Ribbons, S2F (v4, v5) | 2012-01-01 to 2020-11-30 | close of 2020-11-30 to close of 2026-11-29: 2,190 days, 72 months (Dec 2020 - Nov 2026); 313 weekly buys from 2020-12-01 |

- Every Fear & Greed level, the DCA amounts and Edwards' four averages are used as published (section 3), not fitted.
  Only one choice is fitted: v5's "far above the model" level X, by `train.py`, which cuts every series at 2020-11-30
  before computing anything and writes `frozen.json`. `frozen.json` is committed before any scored number exists.
- State machines run over each signal's whole history (Fear & Greed from 2018-02-01, the others from 2010-07-18),
  starting in T-bills, so the position on the first scored day comes from data before it.
- Each halving cycle separately (descriptive, no verdict): C1 2012-11-28 to 2016-07-09, C2 to 2020-05-11, C3 to
  2024-04-20, C4 to 2026-11-29 (unfinished).
- **How little data this is.** Five and six years. Fear & Greed's 25/75 rule switches a handful of times; Hash Ribbons
  a few times a year; S2F perhaps never. Only a very large edge could be told from luck, and RESULTS.md must say so.

## 3. The variants (k = 5; every one can pass)

Lump-sum rules (v1, v3, v4, v5) start with $2,000 and are either all in the coin (1) or all in T-bills (0). The DCA rule
(v2) gets $100 every 7 days. "State machine": the position changes only when a level is crossed and otherwise stays.

1. **Fear & Greed bands on BTC (lump sum).** State machine on the index value FG: into BTC at the close of the first
   day FG < 25 ("Extreme Fear"), into T-bills at the close of the first day FG > 75 ("Extreme Greed"), else
   unchanged. The levels are alternative.me's own classes (0 = "Extreme Fear", 100 = "Extreme Greed"; the page says
   "Extreme fear can be a sign that investors are too worried. That could be a buying opportunity"; the exact class
   ranges are read from the API's labels in the checks), and the motto is Warren Buffett's ("be fearful when others
   are greedy, and greedy when others are fearful", 1986 letter; New York Times, Oct 16, 2008).
2. **Fear & Greed tiered DCA on BTC ($100 a week).** Every 7 days $100 arrives in a cash pot that earns T-bills; the
   rule buys BTC for m x $100 at that day's close, capped at the cash in the pot, with m set by that day's
   `value_classification`: **Extreme Fear 1.5, Fear 1.0, Neutral 0.75, Greed 0.5, Extreme Greed 0.25** (the tiered
   plan of $150 / $100 / $75 / $50 / $25 a week, Reddit user skogsraw, reported by Cointelegraph on Mar 22, 2024).
   It never sells; cash left at the end counts. Shown without a verdict: the same plan that also sells 5% of its BTC
   each week the label is "Extreme Greed" (the version that article called the most profitable; the proceeds go to
   the pot).
3. **Fear & Greed bands on SOL (lump sum).** Rule 1's exact positions, applied to SOL instead of BTC.
4. **Hash Ribbons on BTC (lump sum)**, as Charles Edwards defined them ("Hash Ribbons & Bitcoin Bottoms", Capriole,
   2019; the original page refused this network, so the definition is taken from the consistent secondary accounts
   cited in section 9). HR30 and HR60 = the simple 30- and 60-day averages of `HashRate`. **Capitulation**: HR30 <
   HR60. **Recovery**: the day HR30 crosses back above HR60 (HR30 >= HR60 after a capitulation day). **Buy**: from a
   recovery until the next capitulation, the first close at which the 10-day simple average of price is above the
   20-day one ("only once price momentum has gone positive, using the 10-20 SMA cross"). The indicator has no
   published exit, so the long-only rule is: **in BTC from each buy signal; into T-bills at the close after a new
   capitulation starts; else unchanged.** With the lags of section 1, the decision at the close of t uses HR30 and
   HR60 up to day t-1 and prices up to t. Shown without a verdict: "buy at each buy signal and hold 365 days, else
   T-bills".
5. **Stock-to-flow deviation on BTC (lump sum)**, with the model's own formula (PlanB, "Modeling Bitcoin's Value with
   Scarcity", Mar 22, 2019): **model market value = exp(14.6) x SF^3.3** in dollars (ln(market value) = 3.3 ln(SF) +
   14.6, fitted on monthly data Dec 2009 - Feb 2019). SF = stock / flow, "flow is the yearly production": here
   **flow(d) = the new coins of the 365 days d-364..d (sum of `IssTotNtv`), stock(d) = `SplyCur`(d) - 1,000,000**
   (PlanB's lost-coin correction, "disregarding the first million coins"). **Model price MP(d) = model market value /
   `SplyCur`(d)**. Deviation D at the close of t = price(t) / MP(t-1). State machine: **into BTC from the first close
   with D < 1; into T-bills from the first close with D > X; else unchanged.** X is chosen among **{1.5, 2, 3, 4}** on
   the fit period: for each 4-year window starting on the 1st of each month from Jan 2012 to Nov 2016 (59 windows, all
   ending by 2020-11-30), the log of the rule's end value over holding BTC's (costs and T-bills included; the state
   carried in from 2010); the X with the highest median wins; within 0.01 of the best, the higher X wins (fewer
   trades). Shown without a verdict: the other X values, and the model's error without the lost-coin correction.

## 4. Costs (fixed now)

- **0.10% fee plus 0.05% slippage a side = 0.15% of every dollar traded**, for BTC and SOL alike (each switch in or out;
  each DCA buy or sale).
- Holding pays one buy at the start; end values are taken before any final sale, for every strategy alike.
- No tax, withdrawal fee or minimum order size (a stated simplification).

## 5. Benchmarks and nulls

- **Holding** the same coin: $2,000 bought at the close of the period's first date.
- **Same-money weekly DCA:** for the lump rules, $2,000 waits in T-bills and $2,000 / N moves into the coin on each of
  the N weekly buy days (N = 261 for Fear & Greed, 313 for v4 and v5). For v2, plain DCA: $100 bought on each buy day
  (261 x $100 = $26,100 in all); for $100 a week, "holding" is plain DCA.
- **Random timing (10,000 draws):** lump rules: random 0/1 paths with the same starting position, the same number of
  in-spells and out-spells (so the same number of switches) and the same total days in the coin; the in-days and the
  out-days are each split by a uniformly random composition, alternating as in the rule. v2: the rule's spells of
  equal multiplier put in a random order, each multiplier's total weeks split over its spells by a random composition.
  A rule that never switches in a scored period equals its benchmark and fails.
- Shown for comparison, not as a bar: holding BTC and SOL, staking SOL (about 5% a year), and the memecoin rule (about
  -5% a trade, from the project's earlier results; no bot data is opened).

## 6. The bar (fixed now)

k = 5, level **P < 0.05 / 5 = 0.01**, each one-sided, on the scored period.

- **Return:** yearly return (CAGR) from daily returns. **Risk:** Sharpe = mean daily return over T-bills / its
  standard deviation x sqrt(365).
- **P_boot:** a paired circular block bootstrap over calendar months: blocks of 3 consecutive months (20 blocks a
  resample for Fear & Greed, 24 for v4 and v5; 10,000 resamples), each block carrying its days' coin return, T-bill
  return and every strategy's realized daily return. Centred on the observed difference d:
  `P = (1 + #{d* - d >= d}) / 10,001`.
- **P_rand:** the share of the 10,000 random timings with a return (and, separately, a Sharpe) at least the rule's:
  `(1 + #) / 10,001`.
- **A lump rule passes** when its CAGR AND its Sharpe beat holding with P_boot < 0.01, AND beat the same-money DCA with
  P_boot < 0.01, AND beat random timing with P_rand < 0.01 on both.
- **v2 passes** when its time-weighted yearly return AND its time-weighted Sharpe (daily returns of pot plus coins, not
  counting new money) beat plain DCA's with P_boot < 0.01 (paired daily series, as above), AND its end value is above
  plain DCA's, AND its end value and Sharpe beat random timing with P_rand < 0.01. (Round 8's on-chain study re-ran
  its cash pots on shuffled months, which breaks the order a pot depends on and made its end-value P too small; here
  the realized daily series are resampled instead, as for the lump rules, and the end value is judged by random
  timing.)

## 7. What gets reported (RESULTS.md, TABLES.md)

For every strategy on its scored period: end value of $2,000 (v2: of $100 a week), yearly return, Sharpe, worst
drawdown (% and dollars; v2: the time-weighted drawdown and the worst paper loss on the money put in), months mostly
in T-bills (time in cash), trades a year, P_boot and P_rand, and every switch with its date and price. In-sample
results on each fit period and for each halving cycle (descriptive). How each signal behaved at each cycle's top and
bottom, found mechanically as in round 8's on-chain study: the top = the highest close from the halving to 24 months
after; the bottom = the lowest close from that top to the next halving (C4: so far); for SOL, its highest close and
the lowest close after it; at each: the Fear & Greed value and its 7-day average, the Hash Ribbons state, the S2F
deviation, and each rule's position. **The S2F model's error over time:** by calendar year, the median, lowest and
highest D, and the share of days below the model; the model price at each year's end. Days spent in each Fear & Greed
class by year. The comparison with holding BTC and SOL, staking SOL and the memecoin rule; what it would take in
practice with $700-$2,000. If something passes, a forward paper test is sketched (proposed only, nothing built).

## 8. Order of work and commits

1. This plan (commit). 2. `fetch.py` downloads into the scratch folder (one new folder per source); `checks.py` writes
`checks.json` (values and dates only; commit). 3. `selftest.py`: positions, timing, costs, the DCA pot, the random
compositions and the bootstrap on synthetic data. 4. `train.py` (fit period only, every series cut at 2020-11-30)
writes `train_results.json` and `frozen.json` (commit before scoring). A debugging run of `score.py --dry` may use
fit-period data only. 5. `score.py` runs once and writes `results.json`; `report.py` makes `TABLES.md` (commit with
RESULTS.md). Raw downloads are deleted at the end.

**Known before starting, from general knowledge and earlier reading (not from this study's data):** BTC's rough path
(tops near $19,000 in Dec 2017 and $64,000-$69,000 in 2021, lows near $3,200 in Dec 2018 and $15,500 in Nov 2022, new
highs above $100,000 from Dec 2024, a peak near $126,000 in Oct 2025 and a fall since). From reading round 8's
on-chain and folklore "The answer" sections before this plan: holding BTC turned $2,000 into about $6,060 over Dec
2020 - Nov 2026 and into about $6,982 from Dec 2022; SOL from Dec 2022 into about $10,061. While searching for the
definitions above (21:00-21:17 UTC), result snippets said that the S2F model's projections have not held up (a
tracker: BTC's market cap "well below $2 trillion" in mid-2026 against about $5.5 trillion for the model), headline
titles mentioned Hash Ribbons "buy" signals and miner capitulation in 2025, the Cointelegraph article gave index
values of 90 (Mar 5, 2024) and 75 (Mar 22, 2024), and a page title mentioned "Bitcoin at Extreme Fear (17)". So the
scored years are not blind to the researcher, which is why every level is the published one, fixed here, and the one
fitted choice (X) is made mechanically on 2012-2020.

## 9. Sources for the definitions

- Fear & Greed: alternative.me, https://alternative.me/crypto/fear-and-greed-index/ (classes from 0 "Extreme Fear" to
  100 "Extreme Greed"; "updated daily"); API https://api.alternative.me/fng/ . Buffett: Berkshire Hathaway 1986
  shareholder letter; "Buy American. I Am.", New York Times, Oct 16, 2008.
- Tiered DCA: Cointelegraph, Mar 22, 2024, https://cointelegraph.com/news/bitcoin-dca-strategy-extreme-greed-most-profitable
- Hash Ribbons: C. Edwards, "Hash Ribbons & Bitcoin Bottoms", Capriole (Medium, 2019),
  https://medium.com/capriole/hash-ribbons-bitcoin-bottoms-60da13095836 (HTTP 403 here); definition as given by
  Bitcoin Magazine (https://bitcoinmagazine.com/markets/rare-signal-says-now-best-time-to-buy-bitcoin), BeInCrypto
  (https://beincrypto.com/hash-ribbons-for-bitcoin-btc-has-flashed-blue-is-this-a-macro-low/), LuxAlgo
  (https://www.luxalgo.com/library/indicator/kT7jIvqv-hash-ribbons/) and a TradingView script
  (https://www.tradingview.com/script/LNBaioYl-BUY-in-HASH-Ribbons), all seen through search summaries or a page
  summary: 30-day and 60-day simple averages of the hash rate; buy when the 30-day is back above the 60-day and the
  10-day price average crosses above the 20-day.
- Stock-to-flow: PlanB, "Modeling Bitcoin's Value with Scarcity", Mar 22, 2019,
  https://medium.com/@100trillionusd/modeling-bitcoins-value-with-scarcity-91fa0fc03e25 (read through a mirror,
  https://cryptowords.github.io/modeling-bitcoins-value-with-scarcity).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 21:20-21:29 | **Checks (`checks.json`; counts, shares, dates and gap sizes only, no return).** Fear & Greed: 3,221 days from 2018-02-01, 4 missing (Apr 14-16, 2018; Oct 26, 2024; carried forward); every timestamp at 00:00 UTC and the next update due at 00:00 UTC, so **data rule (c) did not trip**: a trade at the close of t uses the value stamped t. Coin Metrics: no missing day; day d complete a median 4.0 hours after it ended, after the close of d+1 on 0.39% of days since 2022 (**rule (b) not tripped**, 1-day lag). `PriceUSD(d)` matches Binance's BTCUSDT close of d (median gap 0.10%, over 1% on 0.59% of scored days; against the open 1.34%). `^IRX` and the Treasury rate differ by more than 0.25 points on 0.03% of days (**rule (e) not tripped**; `^IRX` used). Yahoo answered 429 twice, then the file (3 requests in all). | Yes: no return computed. |
| Nov 30, 21:29 | **Data rule (a) tripped for SOL and explained.** Binance's SOLUSDT close and Coin Metrics' SOL price differ by more than 1% on 1.97% of the Fear & Greed scored days (5.5% in 2022). No bias (mean signed gap 0.00%, median -0.01%); the gaps sit on wide-range days (3.7% of days with Binance's high-low range above its median, 0.4% below) and in 2022's crash months (May, June, July, November); the largest is 3.5%. Two methods of taking a day-end price on violent days, not a misalignment. **No change:** Binance's SOLUSDT close (the price a trader gets) stays SOL's price, as planned. | Yes: price levels, ranges and dates only. |
| Nov 30, 21:29 | **The API's "Extreme Fear" class is 0-25** (value 25 is labelled "Extreme Fear" on 61 days; "Fear" 26-46, "Neutral" 47-54, "Greed" 55-75, "Extreme Greed" 76-100; every value has one label). The frozen v1/v3 rule keeps **FG < 25** as written in this plan and the brief; the class version (FG <= 25, i.e. buy on the "Extreme Fear" label) is shown without a verdict. v2 uses the labels, as planned. | Yes: labels and values only, no return. |
| Nov 30, 21:30 | `train.py` (every series cut at 2020-11-30) chose **X = 4** for v5, the top of the grid (median log end value against holding over 59 four-year windows: -0.12 at 1.5, 0.61 at 2, 1.01 at 3, 1.39 at 4; X = 3 and 4 both switch 4 times from 2012). In-sample the S2F rule beat holding by a wide margin, as expected of a model fitted to those same years (PlanB fitted it on Dec 2009 - Feb 2019). Frozen in `frozen.json` with every other choice (commit 67eb86e). | Yes: fit-period data only. |
| Nov 30, 21:31 | `score.py --dry` debugged the scoring code on fit-period data only (Fear & Greed data cut at 2021-11-30, a pretend window Dec 2019 - Nov 2021; v4/v5 data cut at 2020-11-30, a pretend window Dec 2014 - Nov 2020; 400 resamples; output in the scratch folder). In-sample it showed: S2F far ahead of holding (it was out of BTC at the 2013 and 2017 tops), Hash Ribbons a little ahead, Fear & Greed bands and the tiered DCA behind holding. Coin Metrics' daily hash rate gives about 12 capitulations in 2012-2020 (the 30-day average dips under the 60-day often), so v4 trades about 3 times a year. Details fixed before the scored run: (1) each rule's switch list starts with its position on the first scored day (a rule already in the coin then pays one buy, like holding); (2) v2's label for a day with no index value is carried forward (no buy day lacks one). No frozen choice was changed. | Yes: fit-period data only; nothing after the fit periods had been computed. |
| Nov 30, 21:31:31-21:32:03 | The single scored run of `score.py` (commit 8619f3c's code, unchanged). **0 of 5 passed.** | - |
| Nov 30, 21:33-21:45 | `report.py` builds `TABLES.md` (display only), adding one rough size check (years of data Hash Ribbons' gap would need for P 0.01, from the bootstrap's 90% interval). For RESULTS.md, three descriptive counts were computed after the results: days above the S2F model since 2022 (43, Mar 4 - Apr 23, 2024), 2022's days below 25 on the index (193), and the S2F rule's in-sample switch dates (2011-2018). No test or verdict depends on them. | No: added after the results were seen; descriptive only. |
