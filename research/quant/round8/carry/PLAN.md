# Crypto cash-and-carry on Binance (long spot, short the perpetual): the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** After all costs, does a market-neutral cash-and-carry (hold a coin on spot and short the same amount of
its USD-M perpetual future on Binance, collecting the funding that longs pay) beat US T-bills and lending USDC, on
years not used to choose the rule? And what are its real risks: funding turning negative, the short being liquidated
in a price spike when its margin is thin, and the exchange failing (FTX, Nov 2022)?

Written ~19:55-20:30 UTC on Nov 30, 2026, before any price, funding, rate or yield value was downloaded or read.
Probing showed only metadata (HTTP status codes, file sizes, listing names and date spans, field names): Binance's
archive (data.binance.vision) and its public spot market-data API (data-api.binance.vision) answer; Binance's live
futures API refuses this machine (HTTP 451); Bybit's API refuses (403) and its public archive has no USDT-perp funding
(premium index for two inverse contracts only); OKX's API keeps only 3 months of funding and no archive URL was found;
Kraken Futures returns only the last year; BitMEX refuses (403); **Deribit's public API answers with hourly funding
back to at least Jan 2020 (BTC) and Apr 2019 (ETH)**; FRED refuses and Yahoo rate-limits, but **the US Treasury's
daily bill-rate CSV answers**; DefiLlama's yields API answers (pool ids looked up below; no yield read). Changes after
this commit go in the Amendments table at the end, with the time and whether they were decided before any of their
data was read.

**Known beforehand, not from this data (honesty).** Round 8's positioning study (research/quant/round8/positioning,
"The answer") reported that holding the BTC or ETH perpetual long paid about 7.3% a year in funding on Binance in
Dec 2023 - Nov 2026 (11.9-13.6% in 2024, 3% or less in 2026), i.e. a short received about that. Round 4
(research/quant/round4/beyond) found a SOL carry on Hyperliquid funding earned 13.0% then 3.8% a year (Nov 2024 -
Nov 2026), Kamino USDC lending 5.2% a year (6.5%, then 4.0%), shorts paying funding in 8 of 25 months, and a thin
margin liquidated by SOL's +28% day (Mar 2, 2025). General knowledge to mid-2026: funding was very high in early 2021
and late 2024 and negative after crashes (May 2021, the 2022 bear market); US T-bills paid ~0% in 2020-21 and ~4-5.3%
in 2023-25; Ethena's sUSDe paid very high yields in early 2024 and less later; FTX failed in Nov 2022. So I expect
the carry to look strong in 2021 and 2024 and weak in 2023, 2025 and 2026. Nothing about memecoins, pump.fun or the
owner's bot is touched.

## 1. What the literature says

| Source | What it found | Bearing |
|---|---|---|
| Christin, Routledge, Soska and Zetlin-Jones, "The Crypto Carry Trade" (CMU, 2022) https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf | Long spot + short perp earned very high in-sample Sharpe ratios; the long side pays to be leveraged. | The premium exists: who pays it and why. |
| Schmeling, Schrimpf and Todorov, "Crypto carry", BIS Working Paper 1087 https://www.bis.org/publ/work1087.htm | Futures-spot carry averaged over 10% a year, up to 40-60% at times; driven by leveraged demand and scarce arbitrage capital; high carry comes before crashes. | Rich funding = crowded longs; the payment is for supplying leverage. |
| Borri, Liu, Tsyvinski and Wu, "Cryptocurrency as an Investable Asset Class: Coming of Age", arXiv 2510.14435 (2026) https://arxiv.org/abs/2510.14435 | The carry trade's Sharpe fell after 2024 and turned negative in 2025: funding premia compressed. | The scored years may be exactly the fading years. |
| He, Manela, Ross and von Wachter, "Fundamentals of Perpetual Futures", arXiv 2212.06888 https://arxiv.org/abs/2212.06888 | Perp-spot gaps are large but shrank over time; past returns predict the gaps. | The edge may have been arbitraged away. |

## 2. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source |
|---|---|
| Spot daily candles `<C>USDT` (open, high, low, close, quote volume) | Binance public market-data API `data-api.binance.vision/api/v3/klines` (1d, 1,000 days a request), to 2026-11-29 |
| USD-M perpetual daily candles `<C>USDT` | data.binance.vision `futures/um/monthly/klines/<S>/1d/` (to Oct 2026) + `daily/` for Nov 1-29, 2026 |
| Funding settlements (every 8 h, or 4 h/1 h where the file says) | data.binance.vision `futures/um/monthly/fundingRate/<S>/` (BTC, ETH from Jan 2020; to Oct 2026) |
| November 2026 funding | rebuilt from the 1-minute premium index (`premiumIndexKlines`, monthly Sep-Oct 2026 for the check, daily Nov 1-29) with Binance's formula, as round 8's positioning study did (rule below) |
| Mark-price daily candles | `futures/um/monthly/markPriceKlines/<S>/1d/`: **only** for a coin and month where the last-price check flags a liquidation (rule in section 4) |
| Second venue: Deribit BTC-PERPETUAL, ETH-PERPETUAL | `deribit.com/api/v2/public/get_funding_rate_history` (hourly `interest_1h`, and `index_price`, a USD spot index) and `get_tradingview_chart_data` (1D perp candles) |
| US T-bills | US Treasury daily bill rates CSV (home.treasury.gov, `daily_treasury_bill_rates`, one file a year 2019-2026), column "13 WEEKS COUPON EQUIVALENT" |
| USDC lending | DefiLlama `yields.llama.fi/chart/<pool>`, field `apyBase` (interest only, no token rewards): Aave v3 Ethereum USDC (`aa70268e-4b52-42bf-a116-608b370f9501`); before its first day, Compound v2 Ethereum USDC (`cefa9bb8-c230-459a-a855-3b94e96acd8c`). Cross-check: round 4's Kamino USDC (research/quant/round4/beyond/lending_monthly.csv, Nov 2024 - Nov 2026) |
| Context only, not tested: Ethena sUSDe | DefiLlama pool `66985a81-9c51-46ca-9977-42b4fe7bc6df` ("SUSDE", ethena-usde, Ethereum), field `apy` |
| Variant 3's universe | CoinMarketCap's public historical snapshot of 2022-11-27 (https://coinmarketcap.com/historical/20221127/): names, symbols, ranks and tags only (rule in section 5) |

**November 2026 funding (rule).** Binance's monthly funding file for November is not out and its live API refuses
this machine. Each settlement after the last real one is rebuilt from the 1-minute premium index: funding = P +
clamp(0.01% - P, -0.05%, +0.05%), scaled by N/8 for an N-hour interval, P = the time-weighted average premium over
the interval (weights 1..n). Checked per coin on Sep 1 - Oct 31, 2026 before any return: if the daily sums correlate
>= 0.95 with the real ones and the median absolute error per settlement is <= 0.0005 percentage points, the rebuild is
used for Nov 1-29; a coin that fails gets **zero** funding in November (conservative for a short), reported.

**Checks before any return (`checks.json`):** missing days per series; days where perp and spot closes differ by over
2%; funding settlements per day and their intervals; the rebuild check; Deribit's hourly coverage; T-bill and
lending coverage. A series missing over 5% of its days in a period it is used for is dropped from that period
(amendment logged).

Raw files go to the scratch folder, one folder per source; never into the repository; deleted at the end.

## 3. Timing

- A **day** is a UTC day; prices are daily closes (00:00 UTC). Funding settlements at 08:00 and 16:00 of day t and
  00:00 of t+1 belong to day t (for other intervals, every settlement in (00:00 t, 00:00 t+1]). Deribit's hourly
  values are assigned the same way and summed.
- Weekly decisions (variants 3 and 4) are made at the close of each Sunday (00:00 UTC Monday) using funding up to
  and including that day; the new positions earn from Monday. The first decision is at the close of the day before a
  run starts.
- **Fit (tuning) period:** each series' first day (BTC and ETH: Jan 1, 2020; others: their first perp day + D days)
  to **Nov 30, 2022** (includes the FTX collapse). **Scored period, once: Dec 1, 2022 - Nov 29, 2026** (1,460 days),
  starting from fresh capital with entry costs at the start and exit costs at the end.
- A separate continuous run from each variant's first day to Nov 29, 2026 gives the calendar-year table (2020-2026);
  the years before Dec 2022 are in-sample for the tuned variants and are labelled so.

## 4. The position (one "sleeve" per coin), fixed now

- **Split at a fixed 2x leverage on the short:** a sleeve with capital V buys spot worth 2V/3 and shorts the same
  number of coins on the perpetual (notional 2V/3), with V/3 as USDT margin in an isolated futures position.
- **Daily P&L** = spot change (q x change in spot close) + short change (-q x change in perp close) + funding
  received (q x perp close x the day's funding sum; positive funding pays the short, negative funding is paid) -
  costs. USDT is taken as $1.
- **Margin earns nothing** (USDT in Binance's futures wallet pays nothing). Sensitivity, shown: margin earns T-bills.
- **Liquidation check, every day, on the intraday high:** liquidated if margin equity at the high, E(t-1) - q x
  (perp high(t) - perp close(t-1)) + min(0, funding(t)), is at or below the maintenance margin 2% x q x perp high(t)
  (2% is above Binance's first-tier rates for the coins used: conservative). The check uses the **last-price** high
  (stricter than the mark price Binance liquidates on); if it flags a liquidation, the mark-price daily candle for
  that coin and month is downloaded and decides. On a liquidation the whole margin is lost, the spot leg is kept, and
  the hedge is rebuilt at that day's close from what is left (with costs). Any liquidation in the scored period fails
  the bar.
- **Rebalancing when the hedge drifts:** at each close, if the short's leverage (q x perp close / margin equity) is
  above 3.0 or below 1.5, the sleeve is reset to 2x: q' = (2/3 x (q x spot close + margin)) / spot close on both legs,
  trading |q' - q| on spot and on the perp (costs charged). A 2x sleeve is reset after a rise of about 12% or a fall
  of about 10% since its last reset; a perp spike of about +30% within one day from a 3.0x close would liquidate it.
- **Costs, a side, on the traded value:** spot 0.10% fee + slippage; perp 0.05% fee + slippage; slippage 0.05% for
  BTC and ETH, 0.10% for every other coin. Opening a BTC sleeve costs 2/3 x (0.15% + 0.10%) = 0.17% of its capital;
  closing the same again. Transfers between Binance wallets are free. Taxes are not modelled.
- **T-bills:** the previous published 13-week coupon-equivalent yield / 365 for each calendar day. A sleeve or slot
  that is "off" earns T-bills.
- **Closest call:** each day's buffer = how much further (in %) the perp high would have had to rise to liquidate;
  the smallest buffer in each period is reported, with its date and coin.

## 5. The variants (k = 5, all frozen before scoring)

| # | Rule | Tuned on the fit period |
|---|---|---|
| V1 | BTC only, always on (one sleeve). | nothing |
| V2 | BTC + ETH, always on: two sleeves, half the capital each, never re-split. | nothing |
| V3 | Top N coins by trailing funding, weekly: each Sunday, rank the eligible coins by the sum of their last D days' funding; the target set is the top N with that sum > 0. N equal slots; a held coin still in the target set stays; a slot whose coin left the set is closed and refilled with the next target coin not held, or earns T-bills if none. | N in {1, 3, 5} x D in {7, 30}; default N = 3, D = 30 |
| V4 | BTC + ETH, switched: each Sunday, each coin's slot is on when its average daily funding over the last D days, x 365, is above a threshold θ; otherwise that half earns T-bills. | θ in {0%, 5%, 10%, 20%} a year x D in {7, 30}; default θ = 10%, D = 30 |
| V5 | **Second venue:** V2's rule (BTC + ETH, always on, same mechanics and costs) with Deribit's funding, Deribit's perp candles (closes, highs) and Deribit's USD spot index (`index_price` at 00:00 UTC) as the spot leg. | nothing |

**Variant 3's universe, fixed now (the memecoin exclusion is part of it).** Walk down CoinMarketCap's 2022-11-27
snapshot by market-cap rank and take the first **15** coins that pass all of:
1. not a stablecoin or a gold token (anything designed to hold a fixed price: USDT, USDC, BUSD, DAI, TUSD, USDP,
   USDD, GUSD, FRAX, PAXG, XAUT and the like);
2. not a wrapped or staked copy of another coin (WBTC, stETH and the like);
3. **not a memecoin**: excluded are DOGE and SHIB by name, every coin the snapshot tags "memes", and, if the page has
   no tags, every coin whose own name or project presents it as a joke/meme token (dog, cat, frog, "Elon" coins:
   e.g. FLOKI, BabyDoge, ELON, SAMO, AKITA, KISHU, LEASH, BONE, PEOPLE) - and every Binance contract with a "1000"
   prefix. Nothing about memecoins is downloaded or analysed;
4. has both a Binance spot `<C>USDT` pair and a Binance USD-M `<C>USDT` perpetual with daily data in November 2022
   (from the archive listing).
BTC and ETH are inside it. The list is written to `universe.json` (committed) before any price or funding of those
coins is read. In the fit years this universe has look-ahead (it uses coins that were big in Nov 2022), said plainly;
in the scored years it is point-in-time. A coin whose spot or perp data ends (a delisting or a ticker change, e.g.
MATIC to POL in 2024) is closed at its last common close (costs charged) and leaves the universe; its slot refills at
the next Sunday. A coin is eligible on a Sunday only with spot, perp and funding on all of its last D days.

**Selection on the fit period only:** for V3 and V4, the grid point with the highest Sharpe ratio of weekly net
returns in excess of T-bills (mean / sd x sqrt(52)); if the default is within 0.05 of the best, the default is kept.
`fit.py` cuts every series at Nov 30, 2022 before computing anything and writes `frozen.json` (committed before
scoring). If no grid point beats T-bills in the fit years, the best is still frozen and scored.

## 6. Nulls and the bar

- **Main null: T-bills.** Weekly returns = the run's daily net returns compounded over consecutive 7-day chunks from
  Dec 1, 2022 (the last chunk partial). Statistic: mean weekly log return of the variant minus T-bills. Paired
  circular block bootstrap (blocks of 4 weeks, 10,000 resamples, seed 20261130), one-sided and centred:
  P = (1 + #{d* - d >= d}) / 10,001.
- **The bar (k = 5, level P < 0.05/5 = 0.01).** A variant **passes** only if, on the scored period: (1) its net
  yearly growth (CAGR) is above T-bills'; (2) P_tbill < 0.01; and (3) no simulated liquidation at 2x. Otherwise "no
  evidence". Every grid point is reported with its numbers; only the five frozen variants get a verdict.
- **Second null: USDC lending** (the series above). The same bootstrap and level; reported as "also beats USDC
  lending" (yes / no). The question is answered on both.
- **V4 only: random on/off timing.** 10,000 shuffles of V4's own weekly on-spells and off-spells per coin in the
  scored period (each kind put in a random order and alternated from the same starting state: weeks on, spell
  lengths and switches kept), run through the same engine with the same costs; P_rand = (1 + #{random total net log
  return >= the rule's}) / 10,001. Reported as "does the switch itself add value" at the same 0.01 level; not part
  of the pass bar.

## 7. What gets reported (RESULTS.md)

- Per variant, scored period: CAGR, $2,000 at the end, excess over T-bills and over USDC lending a year, Sharpe,
  worst week, worst drawdown, losing weeks, funding received a year, costs a year, rebalances a year, the closest
  call to a liquidation (and at 3x and 5x leverage: how many liquidations), P values and the verdict.
- Calendar-year net returns 2020-2026 for every variant next to T-bills and USDC lending; the share of days with
  negative funding per coin and year; the yearly average funding (how the yield shrank); Deribit vs Binance funding.
- **Sensitivities, shown, not tested:** leverage 1.5x, 3x and 5x (liquidations); margin earning T-bills; costs
  doubled; the mark-price instead of the last-price liquidation check; maintenance margin 0.5%.
- Exchange failure: not in the returns (no failure happened on Binance or Deribit in 2020-2026); reported as
  arithmetic: how many years of the carry's excess over T-bills one total loss of the capital on the exchange would
  erase, and the yearly failure chance at which the trade breaks even.
- Context: sUSDe's yield history (not tested); the comparison with T-bills, USDC lending (incl. round 4's Kamino),
  holding BTC and SOL (Binance spot, no costs), staking SOL (~5% a year, round 4) and the memecoin rule (~-5% a trade);
  dollars on $2,000 and $700; Binance's minimum order sizes and quantity steps on spot and perps (from Binance's
  public documentation or its spot exchangeInfo; the futures API refuses this machine).
- Honesty (every variant, what was seen when), limits, sources with URLs, files and rerun commands.
- If anything passes: a sketch of a forward paper test (what to record, how long, the bar) and a plain-English risk
  warning. Propose only; build nothing.

## 8. Order of work and commits

1. This plan (commit). 2. `fetch.py` downloads; `universe.json` from the snapshot (commit with the universe before any
of its prices are read). 3. `prepare.py` builds per-coin daily panels in scratch; `checks.py` writes `checks.json`
(incl. the November rebuild check). 4. `selftest.py` checks the engine on synthetic data (funding sign, costs,
liquidation trigger, rebalance band, slot swaps, spell shuffle). 5. `fit.py` (fit period only) writes
`fit_results.json` and `frozen.json` (commit before scoring). 6. `score.py` runs the scored period once and writes
`results.json`; `report.py` writes the tables; RESULTS.md (commit).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 19:56 | Record: this plan was committed at 19:56 UTC (b750287), not "~20:30" as its header guessed. | - |
| Nov 30, ~19:59 | Variant 3's universe: the snapshot page renders only its first 20 rows (no tags), so ranks, symbols and tags were read from CoinMarketCap's public listing API for the same date (the page's own data source; URL in universe.json). Only DOGE and SHIB carry the "memes" tag in its top 60; both are excluded. Skipped: USDT, USDC, BUSD, DAI (stable), DOGE, SHIB (memes), LEO (not on Binance), WBTC (wrapped). **Universe: BTC, ETH, BNB, XRP, ADA, MATIC, DOT, LTC, SOL, TRX, UNI, AVAX, LINK, ATOM, ETC** (universe.json). | Yes: names, ranks and tags only; no price or funding of these coins had been read. |
| Nov 30, ~20:05 | Code details: the fit runs and the calendar-year runs all start on Feb 1, 2020 (opening at the Jan 31 close), so BTC and ETH have the 30-day look-back; every grid point shares that start. In the leverage sensitivities the rebalance band scales with the target (0.75x to 1.5x of it: 1.5-3.0 at 2x, as planned). V5's liquidation check uses Deribit's last-price daily high (its public chart API has no mark-price candles). | Yes: no price or funding had been read. |
| Nov 30, ~20:05 | Lending coverage (dates only): DefiLlama's Aave v3 Ethereum USDC history starts Feb 6, 2023 and Compound v2's on Feb 11, 2022, so Compound v2 covers Dec 1, 2022 - Feb 6, 2023 as planned. sUSDe starts Feb 16, 2024. | Yes: dates and field names only. |
| Nov 30, ~20:15 | Deribit's daily candles run 08:00-08:00 UTC (seen from their start hour, a layout check). V5 therefore builds UTC-day perp closes and highs from Deribit's 1-hour candles (168 more requests); the spot leg stays its index price at 00:00 UTC. | Yes: only the candles' start hours had been looked at. |
| Nov 30, ~21:00 (commit eb54206, 21:02) | Checks (checks.json), before any return: the November rebuild passes for 12 coins (daily correlation 0.976-0.994, median error 0.00003-0.00046 pp) and **fails for BNB** (correlation 0.59, median error 0.0099 pp: its interest component looks different) **and ATOM** (correlation 0.99 but median error 0.00066 pp, above 0.0005). As planned, BNB and ATOM get zero funding on their rebuilt days (Oct 31 - Nov 29, 2026: Oct 31 is included because its 00:00 Nov 1 settlement is rebuilt; conservative). MATIC's data end on Sep 10, 2024 (the MATIC-to-POL switch); the delisting rule applies. XRP, LTC, SOL and TRX miss 5 perp days in 2022 (the fit years; under 1%): carried forward. No series misses over 5% of a period. Deribit: complete (one day with 22 hourly funding values). Lending: Compound v2 covers the first 69 scored days, Aave v3 the other 1,391. | - (checks, as planned) |
| Nov 30, ~21:03 | The liquidation rule at work in the fit runs (fit years only): the last-price check flagged 13 coin-months, so their mark-price candles were downloaded. BTCUSDT's monthly mark file for Jul 2021 misses 5 days, including Jul 26 (the day Binance's BTC perpetual wicked about +36% above the previous close), so Binance's daily mark files for those 5 days were used (same archive). With mark-price highs, BTC and ETH had no liquidation in the fit; V3 grid points still had 2-9 (real alt pumps in 2020-21: XRP, MATIC, UNI, SOL, BNB). `fit.py` and `score.py` now stop and list any coin-month that still needs its mark candles. | Rule applied as written; fit-period data only. |
| Nov 30, 21:05 (commit 1522f68) | Frozen (frozen.json, committed before any scored day was computed): **V3 = top 1 coin by 30-day funding** (fit Sharpe vs T-bills 1.14; the default N = 3 had 0.30), **V4 = BTC/ETH on when 30-day funding > 0% a year** (4.26; the default 10% had 3.94). The selection rule did not exclude grid points with liquidations; the frozen V3 had 2 in the fit (MATIC, Mar 2021). | - |
| Nov 30, 21:05 | Record, not a change: `score.py` ran once on the scored period with the frozen picks (no mark-price candles were needed there). Afterwards only `report.py` (TABLES.md) and RESULTS.md were written, lint-only edits were made to the scripts, and one exploratory computation was done after seeing the results: V1/V2 with the margin earning T-bills, with P values (labelled in RESULTS.md as not a test). | - |
