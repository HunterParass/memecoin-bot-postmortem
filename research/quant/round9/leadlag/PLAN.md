# Does BTC move first and altcoins follow? Plan, fixed before any price or volume was read (Dec 1, 2026)

**Question.** At 1-minute (and 5-minute) resolution, do the ~30 largest Binance USDT altcoins follow BTC's moves with
a measurable lag? How long is the lag, and has it shrunk over 2019-2026? Can a retail rule profit from it after taker
fees and realistic latency: after BTC moves more than X% in N minutes, take the same side in the altcoins that have
not moved yet, and hold M minutes?

Written ~14:25 UTC on Dec 1, 2026. Before writing it I read only archive listings (which symbols and months exist,
and file sizes; `probe.py`). No price, return or volume value has been downloaded or read. Changes after this commit
go in the Amendments table at the end, with the time and whether they were decided before any of their data was
read. Nothing about memecoins on pump.fun or the owner's bot is touched.

## 0. Known beforehand (honesty), and arithmetic done now with no data

- **This repo:** research/BEYOND_MEMECOINS_OCT26.md test 6 (SOL on Jupiter after a 5 bp Binance move in 30 s: an
  edge on one window that did not replicate; "nothing left to catch up after 30 s"); research/quant/round8/xvenue
  (cross-venue gaps in prediction markets; lesson: price only at trade-confirmed prices); round8/fundtime (the minute
  after a funding settlement moves about as much as the fee); round8/sessions (hour-of-day rules: fees took 15-57% a
  year). research/ANOMALY_LITERATURE_NOV06.md lists exchange lead-lag among "races won in seconds by professional
  bots". This study is the first BTC-to-altcoin lag test here.
- **Literature (web search Dec 1; abstracts and summaries, full texts not read):** Kurihara and Matsumoto, "Price
  Transmission from Bitcoin to Altcoins: High-Frequency Evidence and Implications for Trading Strategy", Asia-Pacific
  Financial Markets (2026), DOI 10.1007/s10690-026-09589-z: lagged transmission from BTC to altcoins, strongest in
  small caps and in downturns; their strategy is said to beat buy-and-hold (cost treatment not seen). A Copenhagen
  Business School thesis (https://research-api.cbs.dk/ws/portalfiles/portal/59795067/612646_High_Frequency_Lead_Lag_Relationships_in_The_Bitcoin_Market.pdf)
  finds BTC prices on some venues follow others by up to ~15 seconds, with fees, slippage and liquidity the main
  limits to arbitrage. Price discovery in crypto increasingly happens on perpetual futures (e.g.
  https://arxiv.org/pdf/2506.08718).
- **Arithmetic (no data).** BTC's volatility of ~50-70% a year is ~0.07-0.1% a minute. A spot round trip costs
  0.20% in fees alone (0.10% each way) plus slippage; a perp round trip 0.10% plus slippage. If an altcoin catches up
  a fifth of a 0.5% BTC minute in the next minute, the gross gain is ~0.1% a trade: half the spot fees. A rule passes
  on spot only if the catch-up after a signal is ~0.25-0.4% or more a trade; on perps ~0.15-0.3%. Unless the lag is
  much larger than the literature suggests for liquid coins, the study measures how far short it falls.

## 1. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source | Used for |
|---|---|---|
| USDT spot pairs, months, file sizes | `https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=...` listings | the frame |
| aggTrades monthly file sizes (spot) | listing of `data/spot/monthly/aggTrades/<S>/` | a pre-filter for the volume ranking (no download) |
| Daily spot klines (quote volume only) | `data.binance.vision/data/spot/monthly/klines/<S>/1d/` | the volume ranking (section 2) |
| 1-minute spot klines | `data.binance.vision/data/spot/monthly/klines/<S>/1m/` | everything else |
| 1-minute USD-M perpetual klines, funding rates | `data/futures/um/monthly/klines/<S>/1m/`, `data/futures/um/monthly/fundingRate/<S>/` | test T3 only |
| T-bills | US Treasury daily bill rates CSV, `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<year>&page&_format=csv` (FRED refuses this network) | comparison |
| SPY daily closes | Nasdaq's public quote API `https://api.nasdaq.com/api/quote/SPY/historical?assetclass=etf&...` (one request; Yahoo's chart API as fallback) | comparison |

**Window:** Jan 1, 2019 to Oct 31, 2026 (the monthly archive ends with October 2026). **Download plan (volume):**
1-minute spot files are ~1.3-2.3 MB a symbol-month. All 94 months for 30 altcoins would be ~5.5 GB, above the
"few GB" limit, so:
- BTCUSDT spot: all 94 months (~0.2 GB).
- Altcoins, fit period (Jan 2019 - Feb 2024): the **odd months only** (Jan, Mar, May, Jul, Sep, Nov; 31 months),
  enough for every lag measure and the choices (~1.4 GB).
- Altcoins, scored period (Mar 2024 - Oct 2026): **all 32 months** (~1.8 GB).
- Perpetuals (T3 only): BTCUSDT and the scored universe's altcoins that have a USD-M perpetual, **even months of the
  scored period only** (Apr 2024, Jun 2024, ..., Oct 2026: 16 months; ~1.0 GB), with those months' funding files.
Each zip is converted at once into per-minute arrays (open, close, quote volume) in the scratch folder (its path read
from the `R9LEADLAG_SCRATCH` environment variable, one subfolder per source) and deleted. Raw data are never committed
and are deleted at the end.

**Checks before any return (prices only, `checks.json`):** minutes missing or with zero volume per symbol and month;
bars whose open differs from the previous close by more than 5%; the share of signal minutes at which each altcoin has
a traded bar; spot vs perp close gaps over 1% (count).

## 2. The universe (point in time; volume only, read before any price)

- **Eligible:** USDT spot pairs whose base is a crypto asset other than BTC: no stablecoins or fiat (USDC, BUSD, TUSD,
  FDUSD, DAI, EUR, TRY, ...), no gold tokens (PAXG), no wrapped or staked copies (WBTC, BETH, WBETH, BNSOL), no
  leveraged tokens (UP/DOWN/BULL/BEAR), no tokenised stocks, no coin that launched on pump.fun (and not the pump.fun
  token itself): the list is in `common.py`. A hashed word filter (`blocklist.sha256`) also drops any ticker containing
  the name of an AI model or lab, before the ticker is written anywhere. Delisted pairs are kept while they traded.
- **Ranking, at each half-year start (Jan 1 and Jul 1, 2019-2026; 16 dates):** candidates are the eligible pairs with
  a 1-minute file in the half-year's first month; the 60 with the largest previous-month aggTrades file (a trade-count
  proxy, from the listing) get their previous-month daily klines downloaded; the **30 with the largest quote volume in
  the 30 days before the date** (at least 15 days traded) form that half-year's universe. A coin delisted mid
  half-year stays in until its data ends. The names are checked by hand for anything non-crypto before any price is
  read (exclusions listed in `universe.json`). The check of the pre-filter (how many of the 30 came from trade-count
  ranks 46-60) is reported.
- Each altcoin's **slippage tier** comes from its average daily quote volume in that ranking window (section 5).

## 3. Lead-lag measures (descriptive; no P values)

On 1-minute log returns from closes (a minute without a trade carries the last close forward), per altcoin and
calendar year (the months downloaded), and on 5-minute returns (closes at :04, :09, ...):
- **Cross-correlation** rho(k) = corr(r_BTC(t), r_alt(t + k)) for k = -5..+10 minutes (k > 0: BTC leads; k < 0: the
  altcoin leads); 5-minute bars: k = -3..+6.
- **Distributed-lag response:** r_alt(t) = a + sum_{k=0..10} b_k r_BTC(t - k) + e (OLS). The **lagged response**
  L5 = b_1 + ... + b_5 (how much of a BTC move arrives 1-5 minutes later, per unit of the move); the **lagged share**
  = (b_1 + ... + b_10) / (b_0 + ... + b_10); the **lag** = the smallest k with b_0 + ... + b_k >= 90% (and 99%) of
  the 0-10 total.
- **Predictive R-squared** of r_alt(t + 1) on r_BTC(t).
- **Event view:** after a BTC minute of at least +0.5% (and at most -0.5%), the average altcoin return in BTC's
  direction over the next 1, 2, 5, 10 and 30 minutes (from the close of the signal minute), and that of altcoins that
  had moved less than half as much as BTC in the signal minute.
- Reported by year: the median across the year's universe altcoins, and the pooled values. The fit years are computed
  before the frozen choices; the scored months only after the scored run.

## 4. The rules and the five frozen tests (k = 5)

**Common mechanics.**
- At the end of minute t (signal window N: 1 minute for the 1-minute signal; for the 5-minute signal, 5-minute bars
  aligned to :00, :05, ...), BTC's return R_B = ln C_BTC(t) - ln C_BTC(t - N). A **signal** is |R_B| >= X; its side
  s = sign(R_B). Spot rules act on s = +1 only (no shorting on spot).
- **"Has not moved yet":** an altcoin of the current universe with R_i = ln C_i(t) - ln C_i(t - N) and
  s x R_i <= 0.5 x |R_B| (it moved less than half as much as BTC in BTC's direction), with a traded bar in minute t.
  The K altcoins with the smallest s x R_i (the most behind) are bought (s = +1) or shorted (s = -1, perps only); fewer
  if fewer qualify; none if none qualify (no trade).
- **Entry:** the open of minute t + 1 (the first trade after the signal; latency about zero, optimistic) for each
  chosen altcoin that trades in minute t + 1 (others are dropped). **Exit:** the close of minute t + M (the last trade
  at or before the end of the hold). Money is split equally across the chosen altcoins; a trade's return is the
  average of their net returns. One trade at a time: signals during a hold are ignored. A trade must enter and exit in
  the same calendar month (the fit months are not contiguous); signals in a month's last M + 2 minutes are skipped.
- **Daily P&L** = the sum of the day's trades' net log returns on the whole account (UTC day of entry). Days without a
  trade count as 0 (idle money earns nothing; a savings product could add ~3-5% a year: mentioned, not counted).

**Fit grids (fit period only; a choice needs at least 100 fit trades):**
- 1-minute signal: X in {0.3, 0.5, 0.75, 1.0, 1.5}%, M in {1, 2, 3, 5, 10, 15, 30} minutes, K in {3, 10} (70 points).
- 5-minute signal: X in {0.5, 0.75, 1.0, 1.5, 2.0}%, M in {5, 10, 15, 30, 60} minutes, K in {3, 10} (50 points).
- Criterion: the highest **net mean per trade** at base spot costs (if every point loses, this is the least-losing
  edge per trade, not the one that trades least). Ties: more trades.

**The tests (scored period, Mar 1, 2024 - Oct 31, 2026, once):**
1. **T1, 1-minute signal, spot, long only:** the 1-minute grid's choice.
2. **T2, 5-minute signal, spot, long only:** the 5-minute grid's choice.
3. **T3, perpetuals, both sides:** T1's X, M and K, long after a BTC jump and short after a BTC drop, on USD-M
   perpetual prices (signal from the BTCUSDT perp), perp costs plus funding; scored on the 16 even months.
4. **T4, the most-lagging altcoins only:** T1's rule on spot, trading only the 10 altcoins with the largest fit-period
   lagged response L5 (pooled over the fit months, among coins with at least 6 fit months of data); in the scored
   period they are traded whenever they are in the universe.
5. **T5, latency:** T1 with one extra bar: entry at the close of minute t + 1, exit at the close of minute t + 1 + M.

Descriptive only (no P value): every grid point's fit and scored results; T1 and T2 on both sides at perp costs using
spot prices (a proxy); "large moves only" (X = 1.5% / 2.0%) rows from the grids.

## 5. Costs (fixed now; per side; fee + slippage)

| Scenario | Spot fee | Perp fee | Slippage |
|---|---|---|---|
| Gross | 0 | 0 | 0 |
| Low (fees paid in BNB) | 0.075% | 0.045% | half the tier |
| **Base (the bar)** | **0.10%** taker | **0.05%** taker | **the tier** |
| Stress | 0.10% | 0.05% | twice the tier |

**Slippage tiers** by the altcoin's average daily spot quote volume in the ranking window: at least $100M: 0.02%;
$20M-$100M: 0.05%; under $20M: 0.10% (each side). Sources: Binance spot fee schedule, VIP 0, 0.10% maker and taker,
25% off when paid in BNB (https://www.binance.com/en/fee/schedule); Binance USD-M futures, regular user 0.02% maker,
0.05% taker, 10% off in BNB (https://www.binance.com/en/support/faq/360033544231); Kaiko data via Axios
(https://www.axios.com/2024/06/21/charted-meme-coin-liquidity-by-exchange-crypto): average Binance spreads of popular
meme coins above 2 bp, PEPE ~8 bp; Kaiko's liquidity method (https://research.kaiko.com/insights/q1-liquidity-ranking).
The tiers add a half-spread and a small move while a $150-700 market order fills, at the busy moment right after a
BTC jump, when spreads widen (hence the stress row). Order sizes are far above Binance's minimum notional (~$5).
**Funding (T3):** a settlement of that symbol inside (entry, exit] is charged at its archived rate (long pays a
positive rate, short receives it).

## 6. Nulls

- **N1, random entry times:** each scored trade is moved to a random minute of the same UTC day (where its altcoins
  trade and the hold stays inside the day), same altcoins, side, hold and costs; 10,000 draws. **P_N1** = (1 + draws
  whose total net log P&L >= the rule's) / 10,001: the uncentred position (the share of random paths at least as
  good).
- **N2, shuffled BTC signals:** BTC's return series is shifted in time within each calendar month by a random offset
  (1 day to the month's length minus 1 day, wrapping around), and the whole rule is rerun on the true altcoin prices
  (same X, M, K, laggard filter and costs): signals at times unrelated to BTC's real moves, with the same frequency.
  This separates following BTC from plain short-term reversal of laggards. 1,000 draws. **P_N2** = (1 + draws >=)/1,001.

## 7. The bar (each test; scored period; base costs; k = 5, so 0.05/5 = 0.01)

A test **passes** only if all hold:
1. Mean daily net P&L > 0, with a **circular block bootstrap** of the scored days' daily P&L (7-day blocks, 20,000
   draws): centred P (share of resamples centred on zero whose mean >= the observed mean) **< 0.01**, and the
   uncentred position (share of plain resamples whose mean <= 0) **< 0.01**. Both are reported.
2. **P_N1 < 0.01 and P_N2 < 0.01.**
Anything that passes is only a candidate for a registered forward paper test (sketched in RESULTS.md, nothing built),
never a reason to trade money.

Seeds: 20261201 plus the test number.

## 8. What gets reported

- The lag structure by year (1-minute and 5-minute): rho at each lag, the lagged response and share, the 90%/99% lag,
  the predictive R-squared, the event view; has it vanished?
- For each test: fit and scored results at gross, low, base and stress costs: trades a day, net and gross mean per
  trade, how much of the gross the fees eat, the share of winning trades, worst drawdown, yearly results, $2,000 at
  the end of the scored period, the bootstrap Ps and both null Ps.
- Comparison over the scored period: T-bills, holding BTC, SOL and SPY, staking SOL (~5% a year) and the memecoin rule
  (~-5% a trade). What it would take with $700-$2,000.

## 9. Order of work and commits

1. This plan (committed before any price or volume is downloaded).
2. `universe.py` (volume ranking), `fetch.py`, `checks.py`, `selftest.py` (the engine on synthetic data with a planted
   lag, and without one).
3. `fit.py` reads only the fit months; writes `fit_results.json` and `frozen.json`; committed before scoring.
4. `score.py` runs once on the scored period; `describe.py` (lag structure for the scored years), `report.py`
   (`TABLES.md`), RESULTS.md; committed.

## Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Dec 1, 14:55 | **Amendment 1: the ranking's pre-filter widens from 60 to 100 coins** at a date where 3 or more of the 30 came from the pre-filter's last 15 ranks (it happened on Jul 2025, Jan 2026 and Jul 2026; after widening, at most 2 of the 30 sit in ranks 86-100). | The trade-count proxy ranks large-volume coins lower in recent years, so 60 risked dropping real top-30 coins. | Yes for prices (none read). Decided after the 30-day quote volumes of the first 60 candidates were read. |
| Dec 1, 15:30 | No design change: `score.py` split into a spot run and a perpetual run (the perpetual months were still downloading); SPY's history fetched with curl (the Nasdaq API refuses Python's HTTP client; same User-Agent, one request). | Practical. | Yes. |
| Dec 1, 15:45 | Added `robust.py`, a descriptive look at how much of each rule's result comes from its best days (fit and scored months). It changes no test and no verdict. | The scored trades showed one crash day dominating. | **No**: written after the scored results were seen. |
| Dec 1, 14:55 | Universe check by hand (planned): SPCXB excluded, a tokenised SpaceX share (Binance lists stock tokens with a "B" suffix from June 2026). Committed files name coins by their base (e.g. "OP"), not the pair, because one pair name contains a blocked word. Perpetuals of low-priced coins trade as 1000-unit contracts (e.g. 1000PEPEUSDT): fetched under that name, same returns. | Plan section 2; the word rule; Binance's naming. | Yes (no price read). |
