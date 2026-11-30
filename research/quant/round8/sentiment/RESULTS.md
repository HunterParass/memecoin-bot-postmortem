# Fear & Greed, Hash Ribbons and stock-to-flow: do the daily crypto signals beat holding?

## The answer

1. **No. None of the three signals beat holding, or buying a bit every week, by more than luck.** 0 of 5 tests
   passed (the bar was P < 0.01). The closest, Hash Ribbons, had P = 0.17 to 0.38.
2. **"Be greedy when others are fearful" lost money on BTC.** From Dec 2021, $2,000 under the Fear & Greed rule
   became **$1,843**. Holding BTC made **$2,087**, buying weekly **$2,974**, T-bills alone **$2,430**. "Extreme fear"
   bought too early (at **$115,000** in Oct 2025, six days after the top). "Extreme greed" sold too early (at
   **$46,000** in Jan 2024). Buying more in fear ($150 instead of $100 a week) ended **$539 behind** plain weekly
   buying ($35,610 against $36,149, on $26,100 put in).
3. **On SOL the same rule only lost less.** $2,000 became **$859**; holding SOL **$684**; buying SOL weekly
   **$2,912**. SOL fell from $209 to $71 in these five years.
4. **Hash Ribbons came closest, and it is still luck-sized.** From Dec 2020, $2,000 became **$7,260** against
   **$6,060** for holding BTC, with a smaller worst fall (-68% against -77%). But it traded 30 times (5 a year, some a
   day apart). Random dates with the same time in BTC did as well 22% of the time. It was behind holding in 2012-2020.
   Proving a gap this size would take about **470 years** of data.
5. **The stock-to-flow model broke.** It says BTC "should" be about **$725,000** today. BTC is **$59,675**, 8% of
   that. Price was below the model on 98% of days since 2022, so "buy below the model" just meant "always hold": it
   made exactly what holding made ($6,060).

**What it means for the owner.** These signals describe the mood; they don't time it. In 2022 "extreme fear" lasted
193 days while prices kept falling; "extreme greed" showed up early in rallies and sold them. Hash Ribbons' miner
signal is too rare and too noisy to prove anything in a lifetime. The stock-to-flow model fitted the past well and
then missed by 12 times. Holding BTC, or buying it weekly, stayed the simple choice, as in about 25 earlier tests.
Nothing here bears on the memecoin bot.

**Next action for you: none.**

---

## How it was done

- **Plan first.** `PLAN.md` was committed at 21:19 UTC on Nov 30, 2026, before any data was downloaded (commit
  42e71f8). Every level, cost, null and the bar were fixed there. Later changes are in its Amendments table.
- **Data.** Fear & Greed: alternative.me's keyless API, daily from Feb 1, 2018 (3,221 days, 4 missing, carried
  forward). BTC: Coin Metrics' community API (`PriceUSD`, `HashRate`, `SplyCur`, `IssTotNtv`,
  `AssetEODCompletionTime`; all on the free tier). SOL: Binance's SOLUSDT daily closes (data.binance.vision).
  T-bills: Yahoo's `^IRX`, checked against the US Treasury's own 13-week rate. Binance's BTCUSDT and Coin Metrics' SOL
  price were checks only.
- **No look-ahead.** Every trade is at a day's close (00:00 UTC). The index for day d is published at 00:00 UTC of d
  (checked: every timestamp is at midnight and the next update was due at midnight), so a trade at the close of d
  used it, about 24 hours old. Coin Metrics' numbers for a day were final a median 4 hours after it ended; trades used
  them one day later.
- **Costs.** 0.10% fee + 0.05% slippage = 0.15% of every dollar traded. Cash earned 13-week T-bills.
- **The 5 rules (k = 5).**
  1. **Fear & Greed bands, BTC:** into BTC the first day the index is below 25 ("extreme fear"), into T-bills the
     first day it is above 75 ("extreme greed"); otherwise stay.
  2. **Tiered Fear & Greed DCA, BTC:** $100 a week goes into a cash pot; buy $150 / $100 / $75 / $50 / $25 of BTC as
     the day's label is extreme fear / fear / neutral / greed / extreme greed (a Reddit plan reported by
     Cointelegraph, Mar 2024), never more than the pot holds. Never sells.
  3. **Fear & Greed bands, SOL:** rule 1's exact dates, on SOL.
  4. **Hash Ribbons (Charles Edwards, 2019):** miners "capitulate" when the 30-day average hash rate falls under the
     60-day one. After the 30-day climbs back above, buy BTC on the first close when the 10-day average price is above
     the 20-day one. The indicator has no exit, so the rule goes to T-bills when the next capitulation starts.
  5. **Stock-to-flow deviation (PlanB, 2019):** model market value = e^14.6 x SF^3.3, with SF = coins in existence
     (less 1 million lost coins) / new coins of the last 365 days. In BTC from the first close below the model price;
     out above 4 times it (4 was the best of 1.5, 2, 3, 4 on 2012-2020, the only fitted choice).
- **Time split.** Fear & Greed: levels as published; fit years Feb 2018 - Nov 2021 (in-sample only); scored once on
  Dec 1, 2021 - Nov 29, 2026 (1,825 days, 60 months). Hash Ribbons and S2F: fit 2012 - Nov 2020; scored once on Dec 1,
  2020 - Nov 29, 2026 (2,190 days, 72 months).
- **The bar.** A lump rule had to beat holding AND the same $2,000 dripped in weekly (DCA), on yearly return AND
  Sharpe, each with P < 0.01 in a paired block bootstrap over months (3-month blocks, 10,000 resamples), AND beat
  10,000 random timings with the same time in the coin and the same number of switches (P < 0.01). The tiered DCA had
  to beat plain $100-a-week DCA on time-weighted return and Sharpe (bootstrap), on end value, and against random
  orderings of its own weekly amounts.

## Results

**Scored years, lump sum ($2,000).** Full tables, every switch and all P values are in `TABLES.md`.

| Strategy | $2,000 became | Yearly | Sharpe | Worst fall | Months mostly in T-bills | Trades a year | Passed? |
|---|---|---|---|---|---|---|---|
| *Dec 2021 - Nov 2026* | | | | | | | |
| Hold BTC | $2,087 | +0.9% | 0.19 | -72% | 0 of 60 | 0.2 | - |
| Same $2,000 into BTC weekly | $2,974 | +8.3% | 0.28 | -48% | 24 of 60 | 52 | - |
| **1. Fear & Greed bands, BTC** | **$1,843** | -1.6% | 0.10 | -72% | 16 of 60 | 1.8 | no |
| Hold SOL | $684 | -19.3% | 0.19 | -96% | 0 of 60 | 0.2 | - |
| Same $2,000 into SOL weekly | $2,912 | +7.8% | 0.33 | -71% | 23 of 60 | 52 | - |
| **3. Fear & Greed bands, SOL** | **$859** | -15.6% | 0.15 | -96% | 16 of 60 | 1.8 | no |
| T-bills only | $2,430 | +4.0% | - | 0% | 60 of 60 | 0 | - |
| *Dec 2020 - Nov 2026* | | | | | | | |
| Hold BTC | $6,060 | +20.3% | 0.55 | -77% | 0 of 72 | 0.2 | - |
| Same $2,000 into BTC weekly | $2,974 | +6.8% | 0.26 | -49% | 35 of 72 | 52 | - |
| **4. Hash Ribbons** | **$7,260** | +24.0% | 0.62 | -68% | 22 of 72 | 5.0 | no |
| **5. Stock-to-flow (out above 4x)** | **$6,060** | +20.3% | 0.55 | -77% | 0 of 72 | 0.2 | no |
| T-bills only | $2,431 | +3.3% | - | 0% | 72 of 72 | 0 | - |

**Scored years, $100 a week (Dec 2021 - Nov 2026, 261 buys, $26,100 put in)**

| Strategy | End value | Of which cash | Yearly (on money put in) | Sharpe | Worst paper loss | Passed? |
|---|---|---|---|---|---|---|
| Plain DCA | $36,149 | $0 | +13.2% | 0.19 | -$2,202 (-43%, Nov 2022) | - |
| **2. Tiered Fear & Greed DCA** | **$35,610** | $4,780 | +12.6% | 0.15 | -$2,195 (-43%, Nov 2022) | no |
| Same, plus sell 5% each extreme-greed week (shown, no verdict) | $40,104 | $19,696 | +17.4% | 0.17 | -$2,195 | - |

**P values of the 5 tests** (one-sided; each needed < 0.01; "boot" = against holding / against DCA, return and Sharpe)

| Rule | Return gap vs holding | P boot (return, Sharpe) vs holding | P boot vs DCA | P random timing (return, Sharpe) |
|---|---|---|---|---|
| 1. F&G bands, BTC | -2.5 pts a year | 0.61, 0.69 | 0.75, 0.70 | 0.47, 0.46 |
| 2. Tiered DCA | -0.7 pts a year (time-weighted), -$539 | 0.63, 0.95 (vs plain DCA) | - | 0.37, 0.88 |
| 3. F&G bands, SOL | +3.8 pts a year | 0.38, 0.58 | 0.83, 0.67 | 0.47, 0.44 |
| 4. Hash Ribbons | +3.7 pts a year | 0.38, 0.34 | 0.20, 0.17 | 0.22, 0.22 |
| 5. Stock-to-flow | 0 (never switched) | 1.00, 1.00 | 0.28, 0.20 | 1.00, 1.00 |

Shown without a verdict (all fail the same bar; details in `TABLES.md`): the Fear & Greed rules with one more day of
lag ($1,925 BTC, $859 SOL); with the API's own "extreme fear" class, which includes 25 ($1,512 BTC, $723 SOL); Hash
Ribbons "buy and hold one year after each signal" ($6,807); stock-to-flow with an exit at 1.5x the model ($3,953; at
2x and 3x it never sold).

### How each signal behaved at the tops and bottoms (as known that day)

| Turn | BTC | Fear & Greed | Hash rate | Price / S2F model | Rule 1 | Rule 4 | Rule 5 |
|---|---|---|---|---|---|---|---|
| Top Dec 4, 2013 | $1,135 | (not yet) | normal | 9.6x | - | in | out |
| Bottom Jan 14, 2015 | $176 | (not yet) | normal | 0.87x | - | out | in |
| Top Dec 16, 2017 | $19,641 | (not yet) | normal | 5.1x | - | in | out |
| Bottom Dec 15, 2018 | $3,185 | 11 extreme fear | capitulation | 0.70x | in | out | in |
| Top Nov 8, 2021 | $67,542 | 75 greed | normal | 1.1x | out | in | in |
| Bottom Nov 9, 2022 | $15,758 | 29 fear | normal | 0.26x | in | in | in |
| Top Oct 6, 2025 | $124,824 | 71 greed | normal | 0.19x | out | in | in |
| Bottom so far Jun 30, 2026 | $58,525 | 15 extreme fear | capitulation | 0.08x | in | out | in |

- **Fear & Greed** never reached "extreme greed" at either recent top (75 and 71). It read extreme fear at the 2018
  and 2026 lows, but also for 193 days of 2022 while BTC kept falling, and at 24 six days after the Oct 2025 top
  (the rule bought there). In 2023, a +155% year for BTC, it never once reached "extreme greed".
- **Hash Ribbons** flagged capitulation at the 2018 and 2026 lows, as Edwards described. But Coin Metrics' daily hash
  rate gave 9 capitulations in 2025 alone, some lasting a day, so the rule sold and bought back repeatedly.
- **Stock-to-flow.** The model's error over time (price / model price): 9.6x at the 2013 top, 5.1x at 2017's, 1.1x at
  2021's, 0.19x at 2025's. Yearly medians: 1.3 (2020), 0.88 (2021), 0.39 (2022), 0.44 (2023), 0.66 (2024), 0.17
  (2025), 0.10 (2026). The model price jumped from about $62,000 in 2023 to $680,000 by the end of 2025 as the 2024
  halving cut new supply; BTC did not follow. Price was above the model only on 43 days since 2022 (Mar 4 - Apr 23,
  2024).

### In the fit years (in-sample, no verdict)

- Fear & Greed bands, Feb 2018 - Nov 2021: $2,000 became $2,187 against $12,613 for holding BTC. On SOL (Aug 2020 -
  Nov 2021) $2,110 against $110,878. The rule lost badly even in the years before the test.
- Hash Ribbons, 2012 - Nov 2020: behind holding ($6.1 million against $8.3 million on $2,000; BTC went from $5 to
  $19,000). Stock-to-flow looked brilliant in-sample ($19.7 million): it sold in Apr 2013 ($104) and Dec 2017
  ($17,032) and bought back in Jan 2015 ($176) and Nov 2018 ($4,290), as a model fitted to those same years would.

## Against the owner's other options

- **Holding BTC:** +0.9% a year from Dec 2021 (+20% a year from Dec 2020), with falls of -72% to -77%. No rule here
  beat it by more than luck.
- **Holding SOL / staking SOL (about +5% a year):** SOL lost 66% of its value from Dec 2021; staked, $2,000 became
  about $873. The Fear & Greed rule on SOL ($859) did no better than staking.
- **The memecoin rule (about -5% a trade):** every rule here lost far less per trade. The Fear & Greed rule lost about
  1.6% a year over 9 trades in five years. But "loses less than the memecoin rule" is not "beats holding".

## What it would take in practice ($700 - $2,000, no country assumed)

- **Fear & Greed bands:** look at the index once a day (it updates at 00:00 UTC); about 2 trades a year; cash needs a
  T-bill-like home (a money-market fund or short Treasury fund where available). Each sale may be a taxable event.
- **Tiered DCA:** a weekly buy of $25-$150, which needs an exchange with low fees on small orders. Many "buy" buttons
  charge 1-1.5% a buy, far more than the 0.15% assumed here; that alone would erase any small edge.
- **Hash Ribbons:** 5 trades a year, some a day apart, and a daily hash-rate source. Fees and taxes grow with trades.
- **Stock-to-flow:** nothing to do: it has said "buy" since 2021.

## Honesty

- **Variants:** 5 frozen tests (k = 5). Shown without a verdict: Fear & Greed with one more day of lag (BTC, SOL); the
  API's own class, index 25 included (BTC, SOL; added at 21:29 after the label check, before any return); the tiered
  DCA that also sells 5% in extreme greed (the article's best version); Hash Ribbons held one year after each signal;
  stock-to-flow exits at 1.5x, 2x, 3x. All 9 fail the same bar.
- **What was seen when (UTC, Nov 30, 2026):** plan written and committed 21:18-21:19 before any download; data
  downloaded 21:20-21:28; checks (no return) 21:29; the S2F exit level fitted on 2012-2020 at 21:30 (commit 67eb86e);
  a debugging run on fit-period data only at 21:31 (commit 8619f3c); the single scored run 21:31:31-21:32:03.
  `report.py` and this file came after; the "470 years" size check and the S2F day counts were computed after the
  results and are descriptive.
- **Known before starting:** BTC's rough path to 2026, and (from round 8's on-chain and folklore studies) that holding
  BTC turned $2,000 into about $6,060 from Dec 2020. Search snippets said the S2F model's projections had failed and
  mentioned Hash Ribbons signals in 2025. So the scored years were not blind to the researcher. That is why every
  level is the published one and the one fitted choice was made mechanically on 2012-2020.
- **Data rule (a) tripped for SOL** (Binance and Coin Metrics differ by more than 1% on 2% of days, 5.5% in 2022): no
  bias, gaps only on violent days; Binance kept, as planned (PLAN Amendments).

## Limits

- Five or six years is very little: the Fear & Greed rule switched 9 times, stock-to-flow never. Only a huge edge
  could pass; a real but modest one would not be seen.
- The Fear & Greed index is built for Bitcoin (volatility, volume, social media, dominance, trends; its survey part is
  paused). Its history may have been revised; only today's vintage was available. Applying it to SOL is a stretch.
- Hash Ribbons: Edwards' original page refused this network; the definition comes from consistent secondary sources.
  Coin Metrics' hash rate is an estimate from block times; a smoother source would give fewer whipsaws. The exit
  ("sell at the next capitulation") is this study's choice: the indicator only says when to buy.
- Stock-to-flow: PlanB used monthly data; here the flow is the trailing 365 days of new coins, so the model price
  rises over the year after a halving instead of jumping. Without the 1-million lost-coin correction the model price
  is about 18% higher; it changes nothing (price is 7% of that model today).
- Costs are 0.15% a side for BTC and SOL alike; taxes, withdrawal fees and minimum order sizes are left out.

## Sources

- Fear & Greed: alternative.me, https://alternative.me/crypto/fear-and-greed-index/ ; API
  https://api.alternative.me/fng/?limit=0&format=json (keyless).
- Buffett: "be fearful when others are greedy and greedy only when others are fearful", Berkshire Hathaway 1986
  shareholder letter, https://www.berkshirehathaway.com/letters/1986.html ; "Buy American. I Am.", New York Times,
  Oct 16, 2008.
- Tiered DCA: Cointelegraph, Mar 22, 2024,
  https://cointelegraph.com/news/bitcoin-dca-strategy-extreme-greed-most-profitable
- Hash Ribbons: C. Edwards, "Hash Ribbons & Bitcoin Bottoms", Capriole (2019),
  https://medium.com/capriole/hash-ribbons-bitcoin-bottoms-60da13095836 (refused here); definitions via Bitcoin
  Magazine, https://bitcoinmagazine.com/markets/rare-signal-says-now-best-time-to-buy-bitcoin ; BeInCrypto,
  https://beincrypto.com/hash-ribbons-for-bitcoin-btc-has-flashed-blue-is-this-a-macro-low/ ; LuxAlgo,
  https://www.luxalgo.com/library/indicator/kT7jIvqv-hash-ribbons/ ; TradingView,
  https://www.tradingview.com/script/LNBaioYl-BUY-in-HASH-Ribbons (seen through search or page summaries).
- Stock-to-flow: PlanB, "Modeling Bitcoin's Value with Scarcity", Mar 22, 2019,
  https://medium.com/@100trillionusd/modeling-bitcoins-value-with-scarcity-91fa0fc03e25 (read via
  https://cryptowords.github.io/modeling-bitcoins-value-with-scarcity).
- Coin Metrics community API: https://community-api.coinmetrics.io/v4/timeseries/asset-metrics (`assets=btc`:
  PriceUSD, HashRate, SplyCur, IssTotNtv, AssetEODCompletionTime; `assets=sol`: PriceUSD).
- Binance public data: https://data.binance.vision/data/spot/monthly/klines/SOLUSDT/1d/ and .../BTCUSDT/1d/ (daily
  files for Nov 2026).
- T-bills: Yahoo `^IRX`, https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX ; US Treasury daily bill rates,
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_bill_rates
  (one file a year, 2012-2026).

## Files and how to rerun

All in `research/quant/round8/sentiment/`: `PLAN.md` (plan and Amendments), `fetch.py` (downloads), `checks.py` ->
`checks.json` (data checks), `common.py` (signals, rules, engines), `selftest.py` (synthetic checks), `train.py` ->
`train_results.json`, `frozen.json` (fit and freeze), `score.py` -> `results.json` (the single scored run),
`report.py` -> `TABLES.md`. Raw downloads were kept outside the repo and deleted at the end.

```
PY=/home/user/ClaudeBot/.venv/bin/python
export R8SENT_RAW=<an empty scratch folder>
$PY -I fetch.py "$R8SENT_RAW"          # about 8 minutes, about one request a second
$PY -I checks.py && $PY -I selftest.py
$PY -I train.py                        # rewrites frozen.json (the same X = 4 if the data are the same)
$PY -I score.py && $PY -I report.py    # about 30 seconds
```

A rerun later will download newer data (the index, Coin Metrics and Binance keep adding days); `fetch.py` asks for
data up to Nov 29, 2026, but the index's single request returns its whole history.
