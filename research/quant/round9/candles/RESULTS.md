# Japanese candlestick patterns on crypto and SPY/QQQ: results (Dec 1, 2026)

## The answer

1. **No. Candlestick patterns did not work.** Five tests were fixed in advance and run once on years nobody had
   looked at. None passed. None beat random buy dates, and none clearly beat just holding. Two lost less than
   holding the coins in a falling market, but only because they sat in cash; random trades did as well.
2. **The famous hit rates are coin flips.** After a "bullish engulfing" candle on a crypto daily chart, the price was
   higher 5 days later 46% of the time. After *any* day it was also 46%. On SPY/QQQ the same pattern was right 34%
   of the time, against 61% for any day.
3. **Winning often is not making money.** On SPY/QQQ the candle trader won 60% of its trades. It still turned $2,000
   into $2,940 in 11 years. Just holding SPY and QQQ turned $2,000 into $10,732.
4. **On crypto, buying bullish candles lost about 2% a trade after fees.** $2,000 became $1,175 from Jan 2024 to
   Nov 2026. Holding the same 20 big coins gave $1,362, holding BTC alone $2,815, T-bills $2,271.
5. **Patterns that "worked" in the old years stopped working.** The morning star on 4-hour crypto candles beat the
   coins' average by 0.59% per trade in 2018-2023 (2.4 standard errors). In 2024-2026 it was 0.06%, nothing.

**What it means for the owner.** Candlestick patterns are not an edge on big coins or on SPY/QQQ, and they should not
go into the bot. They lose less per trade than the memecoin rule (about -2% against about -5%), but they still lose.
Holding BTC or SPY did better than every candle rule tested here.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed before any price was downloaded (commit 582e272). The choices made on the
  older years (fit) were frozen in `frozen.json` before the newer years were scored (commit 450a2ca). The scored run
  was done once. Changes after the plan are in PLAN.md's Amendments table.
- **Patterns.** 16 signals from 14 shapes: hammer, hanging man, inverted hammer, shooting star, bullish/bearish
  engulfing, piercing line, dark cloud cover, morning/evening star, three white soldiers, three black crows,
  bullish/bearish harami, and doji (bullish after a fall, bearish after a rise). The rules are TA-Lib's C code with
  its default settings (the most used open-source TA library; Nison's patterns), written out in PLAN.md section 2.
  Each pattern needs a prior trend to reverse: the close before the pattern below its 10-bar EMA for bullish ones,
  above it for bearish ones (Morris 1995, used by Marshall, Young & Rose 2006). On crypto, which trades 24/7 and
  has no overnight gaps, the gap conditions were relaxed to "at or beyond the prior close" (PLAN.md 2.2).
- **Markets.** Crypto: BTC, ETH, SOL plus the 20 largest coins by market cap at each year-end (CoinMarketCap's
  historical ranking) with a Binance USDT pair; no stablecoins, wrapped tokens or pump.fun tokens; delisted pairs
  kept (LUNA in 2022, for example). 47 Binance pairs, 4-hour candles from Binance's public archive, daily candles
  built from them. Stocks: SPY and QQQ daily from Nasdaq, dividends from Yahoo.
- **Trades.** Signal at a candle's close, trade at the next open, hold H bars. Three rules, all spot (no shorting):
  *buy* on bullish patterns; *sell* (for someone who holds) on bearish patterns and buy back H bars later; *both*:
  buy on bullish, sell on bearish or after H bars. Each coin (or fund) gets an equal share of the money.
- **Costs.** Crypto 0.15% a side (Binance's 0.10% fee + 0.05% slippage); SPY/QQQ 0.03% a side. Cash earns 0% on
  crypto and the 13-week T-bill rate on SPY/QQQ.
- **Time split.** Fit (choices): crypto 2018-2023, SPY/QQQ 2001-2015. Scored once: crypto Jan 2024 - Nov 2026 (2.9
  years), SPY/QQQ Jan 2016 - Nov 2026 (10.9 years). On the fit years each test chose its hold H from 1, 2, 3, 5 or
  10 bars and kept only the patterns that had beaten their coin's average move there.
- **The bar (k = 5 tests, level 0.01).** Beat holding: mean daily return above holding's, P < 0.01 by a circular
  block bootstrap of the daily differences (20-day blocks, 10,000 resamples). And beat random entries: P < 0.01
  against 10,000 random placements of the rule's own trades (same coins, same number and length of trades, random
  dates, same costs). That second P is the "uncentred position": the share of random traders who did at least as
  well.

## Results: the five frozen tests (scored years, once)

| Test | Patterns kept by the fit | Hold | Trades a year | Won (after costs) | $2,000 became: rule / holding / random | P_hold (uncentred) | P_rand | Verdict |
|---|---|---|---|---|---|---|---|---|
| T1 Crypto daily, buy on bullish | hammer, piercing line, morning star | 10 days | 165 | 41% | $1,175 / $1,362 / $1,836 | 0.77 (77%) | 0.998 | no evidence |
| T2 Crypto daily, sell on bearish | hanging man | 3 days | 22 | 60% | $1,411 / $1,362 / $1,356 | 0.29 (30%) | 0.089 | no evidence |
| T3 Crypto daily, all patterns | hammer, piercing line, morning star | 10 days | 165 | 41% | $1,175 / $1,362 / $1,831 | 0.77 (77%) | 0.9996 | no evidence |
| T4 Crypto 4-hour, all patterns | morning star | 10 bars (40 h) | 145 | 42% | $1,818 / $1,329 / $1,877 | 0.60 (60%) | 0.68 | no evidence |
| T5 SPY + QQQ daily, all patterns | hammer, inverted hammer, bullish engulfing, bullish harami, hanging man, bearish harami, doji after a rise | 3 days | 13 | 60% | $2,940 / $10,732 / $2,859 | 0.997 (99.7%) | 0.33 | no evidence |

"Holding" = the same coins (or SPY and QQQ) always held in equal shares. "Random" = the median of 200 random traders
with the rule's own trades. P_hold's uncentred share is the share of bootstrap resamples in which the rule did no
better than holding. Full numbers (CAGR, drawdowns, Sharpe, 5- and 60-day blocks) are in TABLES.md section 4.

How to read them:
- **T1 and T3** (identical: the fit kept no bearish pattern for T3) lost 16.7% a year, worse than holding (-12.3%)
  and far worse than random buy dates (-2.9%): 998 of 1,000 random traders did better. Bullish candles on crypto
  were, if anything, followed by *weaker* days than average.
- **T2** sold the coin after a hanging man 22 times a year; the coin fell in 60% of those 3-day breaks, but the
  breaks were small and few, so the money barely moved: $1,411 against $1,362 for holding (P 0.29), and 9% of random
  exits did as well (P 0.089).
- **T4** lost only 3.2% a year while the coins fell 13.1% a year. That is not skill: the rule sat in cash 97% of
  the time during a falling market, and random trades with the same time in the market did slightly better
  (-2.1% a year). Its mean daily return was below holding's (the test's measure); its smaller loss comes from
  being out of the market.
- **T5** won 60% of its trades and made 3.6% a year; holding SPY + QQQ made 16.7% a year. The rule was in the market
  8% of the time, so it missed most of the bull market; random entries did about the same (+3.3% a year).
- On the fit years (where the choices were made) none of the same rules beat holding by the bar either (P_hold
  0.48 to 0.92); only T5 beat random entries there (P 0.0005), which is expected after picking the patterns on those
  same years. It vanished on the new years (P 0.33).

## Results: each pattern's hit rate against the coin flip

"Hit" = the share of signals followed by a move in the pattern's direction over the next 5 bars (entry at the next
open). "Base" = the same share for every bar on that market, i.e. what you get without any pattern. Scored years.

| Pattern | Claim (Bulkowski, stocks) | Crypto daily: hit (base), signals | Crypto 4-hour: hit (base), signals | SPY/QQQ: hit (base), signals |
|---|---|---|---|---|
| Bullish engulfing | "acts as a bullish reversal 63% of the time" | 46% (46%), 988 | 48% (49%), 5,839 | 34% (61%), 41 |
| Morning star | 78% reversal | 37% (46%), 92 | 52% (49%), 436 | 50% (61%), 14 |
| Three white soldiers | 82% reversal | 67% (46%), 6 | 41% (49%), 37 | 100% (61%), 2 |
| Hammer | | 43% (46%), 392 | 48% (49%), 2,285 | 41% (61%), 22 |
| Bearish engulfing | | 56% (54%), 874 | 52% (51%), 5,810 | 32% (39%), 125 |
| Dark cloud cover | | 62% (54%), 196 | 57% (51%), 1,302 | 29% (39%), 14 |
| Doji after a rise | | 55% (54%), 1,308 | 54% (51%), 9,505 | 37% (39%), 547 |

All 16 patterns, at 1, 5 and 10 bars, with the average move, the excess over the coin's own drift (with standard
errors) and the money per trade after costs, are in TABLES.md section 5. In summary, on the scored years:

- Of the pattern-and-hold cells with at least 30 signals, the pattern beat its coin's average move in 22 of 70
  (crypto daily), 19 of 75 (crypto 4-hour) and 19 of 40 (SPY/QQQ): no better than chance, and mostly worse. After a
  round trip's costs, 12 of 70, **0 of 75** and 12 of 40 made money per trade.
- Averaged over all signals, the hit rate minus the base rate was +0.0 points (crypto daily), +1.5 (crypto
  4-hour) and -2.7 (SPY/QQQ).
- Bulkowski's percentages measure something else (whether the price later closes beyond the pattern's top or bottom,
  however long it takes, on stocks), and they say nothing about the money. Rare patterns with impressive hit rates
  here (three white soldiers: 6 signals on 20 coins in 3 years) are too rare to trade or to trust.
- On 24/7 crypto, the gap patterns barely exist under TA-Lib's own rules: in the scored years the strict rules found
  0 piercing lines and 0 dark cloud covers on daily candles (they need the price to open beyond the prior candle's
  range). Doji, by contrast, appear about once a week on every coin (57 a year, with the trend filter): far too
  common to mean much.

## Comparison (scored years; $2,000 at the start)

| What | Jan 2024 - Nov 2026 (crypto window) | Jan 2016 - Nov 2026 (stock window) |
|---|---|---|
| Best candle rule (T4: crypto 4-hour) | $1,818 | |
| Candle rule on SPY/QQQ (T5) | | $2,940 |
| Holding the 20 big coins (equal shares) | $1,362 | |
| Holding BTC | $2,815 (+12.4% a year) | |
| Holding SOL / SOL staked at ~5% a year | $1,425 / $1,643 | |
| Holding SPY (dividends in) | | $8,674 (+14.4% a year) |
| Holding QQQ | | $12,964 |
| T-bills | $2,271 | $2,586 |
| The memecoin rule (about -5% a trade, from the project's earlier work) | loses about $100 a trade on $2,000 | |

The crypto candle rules lost about 2% a trade (T1, T3), 0.4% a trade (T4) or made 0.8% per exit (T2); none beat
holding BTC or T-bills over these years.

## What it would take in practice ($700-$2,000)

- Crypto daily rules: about 8 trades per coin a year across 20 coins (165 a year), checking every daily close
  (00:00 UTC). With $2,000 split 20 ways, each trade is about $100; Binance takes $0.20 a round trip in fees, plus
  slippage. The 4-hour rule needs a check every 4 hours, night included.
- SPY/QQQ: about 13 trades a year in a normal brokerage account, no fees; the problem is not the cost but sitting in
  cash 92% of the time.
- Nothing here passed, so none of this is worth doing. A forward paper test is not proposed.

## Honesty

- The scored crypto years were a falling market for the big coins on average (-12% a year in equal shares), while
  BTC rose. A rule that is mostly in cash looks "less bad" than holding in such years without any skill; the random
  trader with the same time in the market is the check, and it did as well as or better than every rule.
- The fit kept only 1 to 7 patterns per test. Patterns that looked best on 2018-2023 (or 2001-2015) did not repeat.
- One variant looked good against random exits on the scored crypto years: selling on *any* bearish pattern for 1-2
  days (P_rand 0.007 and 0.009). It did not beat holding (P_hold 0.63 and 0.52), it was among the worst against
  random exits on the fit years (P 1.0), and it is 2 of the 63 variant results reported. Noise.
- The test's measure is the mean daily return (as planned). For T4 it disagrees with the yearly growth because the
  rule's cash avoided the volatility drag that holding suffered; both readings agree that random trades did as well.
- My choices that a reader could make differently: the 24/7 relaxation of gap conditions on crypto (the strict counts
  are reported); TA-Lib's hammer needs a lower shadow longer than the body (Nison says twice the body); the 10-bar
  EMA trend rule; equal shares rebalanced every bar at no cost (the same for the rule, holding and random).
- The bootstrap's self-test showed about 8% false alarms at a nominal 5% on autocorrelated noise, a little liberal;
  no test came anywhere near the bar, so this does not matter here.

## Limits

- Big coins only (16 to 21 a year) and SPY/QQQ; no small caps, no forex, no single stocks.
- No shorting (the "sell" rule exits instead). The bearish patterns' excess moves were mostly near zero or wrong-way,
  so a short side would not have helped.
- Candle traders also use volume, support/resistance and a next-day "confirmation" candle; these were not tested.
  The 1- to 10-bar holds cover the "confirmation" horizon only roughly.
- SPY/QQQ fit years start in 2001: Nasdaq's opens are missing before May 2000 (PLAN.md amendment).
- 2.9 scored years on crypto is short; but the effects are near zero or negative, not "promising but unproven".

## Departures from the brief

- Dividends for SPY/QQQ come from Yahoo (one request each): Nasdaq and stockanalysis.com have no full dividend
  history, and the brief allowed Yahoo only as a cross-check. Yahoo also served the price cross-check.
- "The ~20 largest" coins = CoinMarketCap's year-end market-cap ranking (its public historical listing), not
  trading volume. The 2018 universe has 16 coins (only 16 of the top 60 had a Binance USDT pair by mid-2018).
- Cash for 1993-2001 would have come from the Treasury's yield-curve CSV (3-month); unused in the end, because the
  SPY/QQQ years before 2001 were dropped for missing opens.
- TA-Lib's C source was read on GitHub for the exact rules (no prices).

## Sources

- Binance public data archive: https://data.binance.vision/?prefix=data/spot/monthly/klines/ (4-hour and daily
  klines); listing via https://s3-ap-northeast-1.amazonaws.com/data.binance.vision
- Binance fee schedule: https://www.binance.com/en/fee/schedule
- CoinMarketCap historical listings: https://api.coinmarketcap.com/data-api/v3/cryptocurrency/listings/historical?date=2023-12-31&limit=60&start=1&convertId=2781
  (one per year-end; the same data as https://coinmarketcap.com/historical/)
- Nasdaq chart API: https://api.nasdaq.com/api/quote/SPY/chart?assetclass=etf&fromdate=1990-01-01&todate=2026-11-30
- Yahoo chart API (dividends, cross-check): https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2=1796083200&interval=1d&events=div
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_bill_rates&field_tdr_date_value=2024&page&_format=csv
- TA-Lib source (pattern rules): https://github.com/TA-Lib/ta-lib (src/ta_func/ta_CDL*.c, src/ta_common/ta_global.c)
- Nison, S. (1991; 2nd ed. 2001), *Japanese Candlestick Charting Techniques*. Morris, G. (1995), *Candlestick
  Charting Explained*.
- Marshall, B., Young, M., Rose, L. (2006), "Candlestick technical trading strategies: Can they create value for
  investors?", Journal of Banking & Finance 30(8), 2303-2323: https://ideas.repec.org/a/eee/jbfina/v30y2006i8p2303-2323.html;
  their working paper "Market Timing with Candlestick Technical Analysis" (10-day EMA trend after Morris, 10-day holds).
- Bulkowski's claims: https://thepatternsite.com/BullEngulfing.html (63%), https://thepatternsite.com/ThreeWhiteSoldiers.html
  (82%), https://www.thepatternsite.com/CandleReverse.html (morning star 78%); read through search-result excerpts
  (the site refused direct requests).

## Files and how to rerun

| File | What |
|---|---|
| PLAN.md | the plan, fixed before any price was read, with the Amendments table |
| common.py, data.py | paths, gentle downloader, universe exclusions; loaders |
| candles.py | the 16 pattern signals (TA-Lib rules + trend + the 24/7 change) |
| engine.py, study.py | slots, rules, portfolios, random entries, bootstrap; the five tests |
| fetch.py | downloads into `$R9CANDLES_RAW` (never the repository) |
| universe.json | the coins by year and why others were skipped (names only) |
| checks.py, checks.json | data checks on prices only |
| selftest.py | 70 checks on hand-made candles and synthetic returns |
| fit.py, fit.json, frozen.json | the fit-year choices, frozen before scoring (with code hashes) |
| score.py, results.json | the one scored run, variants and context |
| report.py, TABLES.md | all tables |

```
export R9CANDLES_RAW=<an empty folder outside the repository>
python -I fetch.py cmc universe binance sample1d nasdaq yahoo treasury   # about 25 minutes, ~35 MB
python -I checks.py && python -I selftest.py
python -I fit.py      # writes fit.json, frozen.json
python -I score.py    # writes results.json (about 30 seconds)
python -I report.py   # writes TABLES.md
```
Raw downloads were deleted after the run.
