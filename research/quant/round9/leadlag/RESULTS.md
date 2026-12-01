# Does BTC move first and altcoins follow? Results (Dec 1, 2026)

## The answer

1. **Altcoins do follow BTC, but now within about a minute.** In 2019, about 40% of an altcoin's reaction to a BTC
   minute came in the following minutes. Since 2022 it is about 7-12%, and 90% of it lands within a minute.
   The link from one BTC minute to the next altcoin minute fell from 0.08 (2019) to 0.02-0.03 (2024-2026).
2. **For normal moves the catch-up is far smaller than the fees.** After BTC jumps 0.3% in a minute, buying the 3
   altcoins that hadn't moved yet made **+0.09% a trade** before costs in 2024-2026. Fees and slippage cost about
   0.28% a trade. Net: **-0.19% a trade**, about 2 trades a day, **-76% a year**.
3. **The frozen "big move" rule made money on paper, but only because of one crash.** Rule: BTC up 1.5% or more in
   one minute, buy the 3 laggards, hold 10 minutes. It traded **11 times in 32 months**. $2,000 became **$3,952**.
   But **84% of the gain came from one day**: the Oct 10, 2025 crash (one trade made +77% in 10 minutes). Without
   that day it made about +11% in 2.7 years, mostly from one other crash (Mar 5, 2024).
4. **None of the 5 tests passed.** The luck test said the big-move rules beat random timing (P 0.0001-0.003), but
   with ~4 trades a year the money result is too lumpy to trust (P 0.05-0.37; the bar was 0.01). The perpetual
   version (long and short, half the fee) **lost**: $2,000 became $1,922.
5. **In calm 2026 there is nothing left.** After a 1% BTC minute in 2026 the laggards gained +0.05% in 10 minutes
   (13 trades): less than a fifth of the fees. The only "edge" is crash minutes, when order books are thin and the
   exchange is overloaded, so a real order may not fill at those prices.

**What it means for the owner:** "BTC moves first" is true, but the gap is now under a minute (other studies find
seconds), and fast bots take it. A
retail rule pays more in fees than it catches, except on rare crash days you cannot plan for or count on. Per
trade it loses far less than the memecoin rule (-0.19% against about -5%), but it trades twice a day, so a year
loses most of the money. Holding BTC ($2,529 from $2,000 over the same 32 months) or T-bills ($2,239) stay better
bets than chasing the lag.

**Next action for you: none.**

## How it was done

- **Plan first.** [PLAN.md](PLAN.md) was committed at 14:25 UTC on Dec 1, 2026, before any price or volume was
  downloaded (only archive listings had been read). Universe and scripts were committed at 14:57 (volumes only), the
  fit-period choices at 15:20 ([frozen.json](frozen.json)); the scored months were then read once (about 15:40
  spot, 16:00 perpetuals).
- **Data:** Binance's public archive (data.binance.vision), 1-minute spot candles. BTCUSDT every month Jan 2019 - Oct
  2026. Altcoins: the 30 largest eligible USDT pairs by quote volume in the 30 days before each Jan 1 and Jul 1
  (point in time; delisted pairs kept while they traded; 147 different coins over 16 half-years). No stablecoins,
  wrapped or staked copies, leveraged tokens, tokenised stocks (SPCXB was dropped by hand) or pump.fun coins.
  Download budget (~4.2 GB): the fit period used the odd months only (Jan, Mar, ..., 31 months), the scored period
  every month; USD-M perpetuals and their funding for the 16 even scored months (test T3 only).
- **Fit period:** Jan 2019 - Feb 2024 (odd months). **Scored period:** Mar 1, 2024 - Oct 31, 2026, read once.
- **Lag measures** (per altcoin and year, 1- and 5-minute bars): correlation of BTC's return with the altcoin's
  return k minutes later; a regression of each altcoin minute on BTC's last 0-10 minutes (how much of a BTC move
  arrives late, and by when 90% / 99% has arrived); what laggards do in the minutes after a big BTC minute.
- **The rule:** at the end of a minute in which BTC moved X% or more, take the altcoins that moved less than half as
  much (in BTC's direction), buy the K most behind (spot: only after BTC rises), enter at the next trade after the
  minute closes, hold M minutes, one trade at a time. Choices on the fit months only: the best net result a trade
  among 70 (1-minute) and 50 (5-minute) grid points, at least 100 fit trades.
- **The five tests (k = 5):** T1 1-minute signal (chose X 1.5%, M 10, K 3); T2 5-minute bars (chose X 2%, M 30, K
  3); T3 T1 on perpetuals, long and short, perp fees plus funding; T4 T1 on the 10 altcoins that lagged most in the
  fit period (FET, TFUEL, QTUM, IOTA, UNFI, IOST, BTT, ONT, ICX, XTZ); T5 T1 entered one full minute later
  (latency).
- **Costs a side:** spot taker fee 0.10%, perp 0.05%, plus slippage by the coin's daily volume (0.02% above $100M a
  day, 0.05% at $20-100M, 0.10% below). Also shown: no costs, a low level (BNB-discounted fees, half the slippage)
  and a stress level (double slippage).
- **The bar (each P below 0.05 / 5 = 0.01):** mean daily net result above zero by a circular block bootstrap of
  daily P&L (7-day blocks, 20,000 draws; both the centred P and the uncentred position below 0.01), and beating two
  nulls: N1 the same trades at random minutes of the same day (10,000 draws) and N2 the whole rule rerun with
  BTC's minutes shifted in time (1,000 draws).

## Results

### The lag by year (spot, 1-minute bars; medians across that year's ~30-47 universe altcoins)

| Year | Next-minute link (rho 1) | Same-minute link (rho 0) | Share of the reaction that comes late | 90% of it arrived by | Next-minute R-squared |
|---|---|---|---|---|---|
| 2019 | 0.081 | 0.37 | 41% | 2 minutes | 0.66% |
| 2020 | 0.070 | 0.55 | 25% | 1 minute | 0.49% |
| 2021 | 0.049 | 0.63 | 10% | 1 minute | 0.24% |
| 2022 | 0.040 | 0.66 | 10% | under 1 minute | 0.16% |
| 2023 | 0.030 | 0.53 | 8% | same minute | 0.09% |
| 2024 | 0.016 | 0.58 | 7% | same minute | 0.03% |
| 2025 | 0.032 | 0.57 | 7% | same minute | 0.11% |
| 2026 (to Oct) | 0.019 | 0.55 | 12% | 1 minute | 0.04% |

On 5-minute bars the next-bar link was 0.035 in 2019 and 0.000-0.010 in 2024-2026: nothing. On the perpetuals
(2024-2026) it was 0.000-0.032. The altcoins never lead BTC (rho at -1 minute: -0.004 to +0.03). Full tables,
including the pooled regressions, are in [TABLES.md](TABLES.md).

**After a BTC minute of 0.5% or more, the laggards' next minute in BTC's direction (before costs):** 2019 +0.13%,
2020 +0.28%, 2021 +0.09%, 2022 +0.11%, 2023 +0.06%, 2024 +0.16%, 2026 +0.02% (2025 is dominated by the Oct 10
crash). A spot round trip costs about 0.24-0.40%.

### The five tests, scored period (Mar 2024 - Oct 2026), base costs

| Test | Trades | A day | Gross a trade (mean) | Net a trade | $2,000 became | Worst drop | P bootstrap (centred / uncentred) | P random times | P shuffled BTC | Passes? |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 1-min, BTC up 1.5%, hold 10 | 11 | 0.011 | +8.35% | +8.06% | $3,952 | -1.6% | 0.104 / 0.052 | 0.0001 | 0.001 | no |
| T2 5-min bar, BTC up 2%, hold 30 | 10 | 0.010 | +12.54% | +12.26% | $4,444 | -1.3% | 0.185 / 0.206 | 0.003 | 0.001 | no |
| T3 perps, long and short | 8 | 0.017 | -0.31% | -0.48% | $1,922 | -4.9% | 0.772 / 0.777 | 0.991 | 0.796 | no |
| T4 most-lagging altcoins | 1 | 0.001 | +97.6% | +97.3% | $3,945 | 0% | 0.265 / 0.366 | 0.0005 | 0.001 | no |
| T5 T1 one minute later | 11 | 0.011 | +6.01% | +5.72% | $3,313 | -2.2% | 0.117 / 0.087 | 0.0009 | 0.001 | no |

- **Gross vs net:** on these rare big-move trades the fees eat only 3-6% of the gross, because the gross is huge
  on crash days. On the everyday version (BTC 0.3% in a minute, hold 10, 3 altcoins: 1,987 trades) costs were
  about 3 times the gross: +0.09% before costs, -0.19% after, **-76% a year**.
- **One day decides it:** the Oct 10, 2025 crash gave T1 +77% (SEI, FET, VIRTUAL bought at 21:22 UTC), T2 +123%,
  T4 +97% (FET alone), T5 +58%. On Mar 5, 2024 (BTC's crash from its then record high) T1 made +11%. The other 9 T1
  trades averaged +0.35% before costs and +0.06% after. By year, T1 made +10.5% (2024), +57.9% (2025) and -0.3% (2026, log returns).
- **Post-hoc check (descriptive, [robust.py](robust.py)):** for the same rule at thresholds 0.75-1.5%, the best day
  holds 74-84% of the scored gross (35% at 0.5%); the median trade made +0.05% to +0.6%. The fit period looked the same
  (2020-03-12/13, 2021-05-19, 2022-05-11 the LUNA crash). In 2026 (calm), the 1% version averaged +0.05% a trade.
- The fit choice sat at the edge of the grid (the biggest threshold, 105 fit trades, just above the 100 minimum),
  which already said the edge lived only in rare big minutes.

### Comparison over the same 32 months (Mar 1, 2024 - Oct 31, 2026), $2,000 at the start

| Option | $2,000 became |
|---|---|
| T-bills (13-week, average 4.33% a year; US Treasury) | $2,239 |
| Hold BTC (spot, one round trip of costs) | $2,529 (+26.8%) |
| Hold SOL | $1,513 (-24.2%) |
| Stake SOL (~5% a year on top) | $1,723 |
| SPY (price only; dividends add ~1.3% a year) | $2,975 (+48.7%) |
| T1 on paper (one crash day is 84% of it; failed the bar) | $3,952 |
| Everyday lag rule (BTC 0.3% minute, hold 10) | about -76% a year |
| Memecoin rule (about -5% a trade) | loses far faster per trade |

## What it would take in practice with $700-$2,000

- A bot running all day and night, close to Binance's servers, reading BTC's price every second and sending market
  orders within a second. The base test assumed the first trade after the minute closed: faster than a home bot.
- Binance's minimum order (~$5) is no problem: $700 split over 3 coins is ~$233 each.
- The big-move version fires about 4 times a year. A forward paper test would need many years to show anything,
  and it lives on crash minutes, when Binance was overloaded (Oct 10, 2025 was the largest liquidation day in
  crypto's history). Whether a $233 market order would have filled near the printed price then is unknown.
- On spot you can only act after BTC rises. Perpetuals allow both sides but are not available in every country, and
  the perpetual version lost here.

## Honesty

- The plan, the frozen choices and the scored run are committed in order; the scored months were read once. Two
  amendments, both before any price was read (PLAN.md): the volume pre-filter was widened from 60 to 100 coins for
  three dates, and a tokenised stock was dropped by hand.
- Everything after the five tests (the scored grid, the "without the best day" numbers, robust.py) is descriptive
  and chosen after seeing the results.
- The study read no pump.fun coin and nothing about the owner's bot; no BOOST-rule outcome was touched, so nothing
  goes in the exposure log.

## Limits

- Prices are 1-minute candle trades, not order books. A "laggard" can be a coin whose last trade is stale; the entry
  is the next real trade, but a market order pays the ask, which can be far away in a crash.
- Latency: the base entry is about zero seconds after the signal (optimistic); T5 waits a full minute (pessimistic).
  No 1-second data were used.
- The fit period used only odd months (download budget); the perpetual test only the even scored months, with its
  settings taken from spot.
- Renamed coins drop out at the rename (RNDR became RENDER in Aug 2024, FTM became S in 2025), as listed at each date.
- The volume ranking used a trade-count pre-filter (60 or 100 coins); at most 2 of each 30 came from its last 15
  places, so a few borderline coins may be missing.
- With ~4 big-move signals a year, no test of this kind can reach P < 0.01 in 2.7 years unless almost every trade
  wins big.

## Sources

- Binance public data archive: https://data.binance.vision/ (listing: https://s3-ap-northeast-1.amazonaws.com/data.binance.vision)
- Binance spot fees (VIP 0: 0.10% maker and taker; 25% off in BNB): https://www.binance.com/en/fee/schedule
- Binance USD-M futures fees (0.02% maker, 0.05% taker; 10% off in BNB): https://www.binance.com/en/support/faq/360033544231
- Spreads: Kaiko data via Axios, https://www.axios.com/2024/06/21/charted-meme-coin-liquidity-by-exchange-crypto ;
  Kaiko's liquidity method, https://research.kaiko.com/insights/q1-liquidity-ranking
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates
- SPY daily closes: Nasdaq's public quote API, https://api.nasdaq.com/api/quote/SPY/historical?assetclass=etf
- Kurihara and Matsumoto, "Price Transmission from Bitcoin to Altcoins: High-Frequency Evidence and Implications
  for Trading Strategy", Asia-Pacific Financial Markets (2026), https://doi.org/10.1007/s10690-026-09589-z
  (abstract only)
- "High Frequency Lead Lag Relationships in The Bitcoin Market" (Copenhagen Business School thesis):
  https://research-api.cbs.dk/ws/portalfiles/portal/59795067/612646_High_Frequency_Lead_Lag_Relationships_in_The_Bitcoin_Market.pdf
- "Price Discovery in Cryptocurrency Markets": https://arxiv.org/pdf/2506.08718

## Files and rerun

Files: [PLAN.md](PLAN.md), [TABLES.md](TABLES.md), [universe.json](universe.json), [frozen.json](frozen.json),
[fit_results.json](fit_results.json), [results.json](results.json) (every scored trade), [describe.json](describe.json)
(lag by year), [robust.json](robust.json), [bench.json](bench.json), [checks.json](checks.json),
[selftest.json](selftest.json); scripts `common.py`, `engine.py`, `lagsum.py`, `probe.py`, `universe.py`, `fetch.py`,
`checks.py`, `selftest.py`, `fit.py`, `score.py`, `describe.py`, `robust.py`, `bench.py`, `report.py`,
`wordcheck.py` (with `blocklist.sha256`).

Rerun (about 2 hours, mostly downloads, ~4.2 GB; set the scratch folder first):

```
export R9LEADLAG_SCRATCH=<an empty scratch folder>
PY="nice -n 10 python -I"
$PY probe.py && $PY universe.py agg && $PY universe.py rank
for w in btc fit scored perp funding; do $PY fetch.py $w; done
$PY checks.py fit && $PY selftest.py && $PY fit.py
$PY checks.py scored && $PY checks.py perp && $PY score.py spot && $PY score.py perp
$PY describe.py && $PY bench.py fetch && $PY bench.py calc && $PY robust.py && $PY report.py
```
