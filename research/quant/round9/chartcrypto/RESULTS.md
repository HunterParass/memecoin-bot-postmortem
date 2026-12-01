# Chart patterns on crypto (head-and-shoulders, double tops, triangles...): results (Dec 1, 2026)

## The answer

1. **No. Trading chart patterns did not beat holding or random trades, after costs, on the fresh years.**
   0 of 5 tests passed (the bar was P < 0.01; the closest was P = 0.62). Scored on Dec 2023 - Oct 2026, never used
   to choose anything.
2. **In dollars, $2,000 traded on the patterns became $44 to $2,571.** Holding BTC instead: **$4,113**. Staked SOL:
   **$3,716**. T-bills: **$2,275**. The best pattern test (triangle and rectangle breakouts) made $2,571, but random
   trades of the same kind did that well 14% of the time.
3. **The patterns are common, but they don't point the way.** A big coin shows about 7 textbook patterns a year on
   the daily chart and about 80 on the 4-hour chart. Trades were right 44-53% of the time: a coin flip. After a
   "bearish" head-and-shoulders, prices actually rose over the next 10 days (+2.8%, against -0.5% on random days).
4. **The famous paper's test "works" on 4-hour charts, but only says "calmer", not "up" or "down".** After a
   pattern, the next 4-hour move is about 10-25% smaller than usual (P < 0.005). Its average direction is near
   zero. On daily charts nothing held up in the fresh years.
5. **It looked great on old data, then failed.** In 2018-2023 the pooled daily rule turned $2,000 into **$11,847**.
   On the fresh years the same rule turned $2,000 into **$337**. Fast 4-hour trading (6,599 trades) lost 98%: fees
   ate it.

**What it means for the owner.** Chart patterns are real shapes that a computer can find the way a chart reader
does. But on crypto they don't tell you where the price goes next, and trading them costs fees each time. Per trade
they lost less than the memecoin rule (between -0.8% and +1.8% a trade, against about -5%), but every version made
less than simply holding BTC, and most made less than T-bills. If a video shows a perfect head-and-shoulders, it's
showing you one that worked.

**Next action for you: none.**

---

## Results

### How often the patterns appear (all ~50 coins together)

| | Fit years (Jan 2018 - Nov 2023) | Scored years (Dec 2023 - Oct 2026) |
|---|---|---|
| Daily chart: patterns found | 1,558 (6.4 per coin a year) | 1,020 (7.0 per coin a year) |
| 4-hour chart: patterns found | 18,592 (76 per coin a year) | 11,695 (80 per coin a year) |

Most common on the daily chart: triangles (TTOP 220, TBOT 174 in the scored years), then broadening bottoms (150),
double bottoms (110) and head-and-shoulders (106 tops, 91 inverse). Rectangles are rare (9 + 9): crypto moves too
much for the paper's 0.75% band. Full counts per pattern: [TABLES.md](TABLES.md).

### What happened after them (daily chart, scored years; average move from the close the pattern is seen)

| Pattern | Textbook says | 1 day | 3 days | 5 days | 10 days | Share of random sets lower (10 days) |
|---|---|---|---|---|---|---|
| Head-and-shoulders (top) | down | -0.45% | -0.02% | +2.33% | +2.81% | 0.92 (went **up**) |
| Inverse head-and-shoulders | up | +0.75% | +1.78% | +2.06% | +4.29% | 0.995 |
| Double top | down | +0.01% | -0.31% | -0.24% | +1.12% | 0.57 |
| Double bottom | up | -0.24% | -0.80% | -0.35% | -0.85% | 0.36 (went **down**) |
| Triangle top / bottom | breakout | -0.24% / -0.80% | -0.09% / -1.25% | -0.01% / -1.10% | +1.24% / -0.12% | 0.94 / 0.54 |
| *Random member days* | | -0.06% | -0.17% | -0.28% | -0.53% | |

The inverse head-and-shoulders was followed by rises in both periods (after 5 days: +2.6% in the fit years and +2.1%
in the scored years, against +0.5% and -0.3% on random days). That is 1 of 80 pattern-horizon-period comparisons on
the daily chart, and trading it alone still lost money ($2,000 became $1,711; not a frozen test, no verdict). The others are mixed or point the wrong way. 4-hour paths and the fit years:
[TABLES.md](TABLES.md).

### The paper's own test (Kolmogorov-Smirnov: is the next return after a pattern distributed like any other?)

| | Patterns that differ (P < 0.005, i.e. 0.05 / 10) | How they differ |
|---|---|---|
| Daily, fit years | triangle top, triangle bottom (P 0.002) | means -0.15 and +0.12 standard deviations |
| Daily, scored years | **none** (smallest P 0.037, head-and-shoulders) | - |
| 4-hour, fit years | 7 of 10 (P < 0.001) | six: the next move is 0.53-0.88 times as big as usual, mean within +-0.04 sd; the triangle top: normal size, mean -0.12 sd |
| 4-hour, scored years | 5 of 10 (P < 0.004) | the next move is 0.75-0.90 times as big as usual; mean within +-0.05 sd |

Nearly the same answer with an empirical P (random member bars of the same coins, 1,000 sets), which the paper's
asymptotic P matches closely. Lo, Mamaysky and Wang found the same kind of "difference" on US stocks in 1962-1996; here it is
mostly that patterns form in quiet stretches, and quiet stretches tend to stay quiet. It says nothing about which
way to bet.

### The five frozen tests (scored years, run once)

| Test | Hold | Trades | Right | Avg trade after costs | $2,000 became | Random trades (median) | Worst fall | P vs basket | P vs BTC | P vs random | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 Head-and-shoulders family | 5 days | 184 | 47% | -0.45% | $835 | $634 | -68% | 0.51 | 0.94 | 0.38 | no evidence |
| T2 Double tops and bottoms | 3 days | 171 | 44% | -0.80% | $1,420 | $632 | -64% | 0.38 | 0.90 | 0.20 | no evidence |
| T3 Triangle and rectangle breakouts | 5 days | 191 | 53% | +1.83% | $2,571 | $711 | -59% | 0.20 | 0.62 | 0.14 | no evidence |
| T4 All ten patterns, daily | 5 days | 574 | 49% | +0.14% | $337 | $497 | -90% | 0.65 | 0.96 | 0.61 | no evidence |
| T5 All ten patterns, 4-hour | 1 day | 6,599 | 46% | -0.15% | $44 | $34 | -98% | 0.96 | 1.00 | 0.38 | no evidence |

P vs basket and vs BTC: the larger of the centred block-bootstrap P and the uncentred position (they agree within
0.02 everywhere). P vs random: the share of 2,000 random-entry portfolios (same coins, same number of trades, same
directions and holding) that ended at least as high (this is the uncentred position). Every number is in
[TABLES.md](TABLES.md), with the sensitivities.

**Why a positive average trade can still lose money (T4: +0.14% a trade, $2,000 -> $337).** The money sits in two or
three altcoins at a time, and altcoins swing 5-10% a day. Big swings eat a compounding account: lose 50%, gain 50%,
and you are down 25%. Random trades of the same shape lost even more (median $497), and the 50 coins held equally lost
76% ($483). The patterns didn't make it worse; they didn't make it better.

**Fit years vs scored years.** On Jan 2018 - Nov 2023 the daily rules looked good against random trades (pooled: P vs
random 0.003, $11,847) but not against holding (P 0.29 vs the basket, 0.36 vs BTC). On the fresh years they fell
apart. The holding period was the only thing chosen on the fit years.

**Sensitivities (no verdict).** Zero costs: T5 $1,676 instead of $44; T3 $3,892. No borrowing cost for shorts: within
$200 of the frozen numbers. Long side only (what a spot account can do): T1 $1,711, T2 $961, T3 $2,583, T4 $222, T5
$22. The holding periods not chosen: T3 with 10 days would have made $7,365 (it was 1.06% a trade on the fit years
against 1.27% at 5 days), T1 with 1 day $2,676; picking these after the fact is exactly the trap the split avoids.

### Against your other options ($2,000, Dec 1, 2023 - Oct 31, 2026)

| Choice | $2,000 became | A year | Worst fall | Trades |
|---|---|---|---|---|
| T-bills (13-week, 4.4% average) | $2,275 | +4.5% | 0% | 0 |
| Hold BTC | $4,113 | +28% | -53% | 0 |
| Hold SOL | $3,222 | +18% | -76% | 0 |
| Hold SOL staked (+5% a year) | $3,716 | +24% | -75% | 0 |
| Hold SPY (round 6's trend study, Dec 2023 - Nov 27, 2026: about 18.3% a year) | about $3,300 | +18% | -19% | 0 |
| Hold the same ~50 coins equally (rebalanced daily) | $483 | -39% | -91% | 0 |
| Best pattern test (T3 breakouts) | $2,571 | +9% | -59% | 191 |
| Pattern tests T1, T2, T4, T5 | $44 - $1,420 | -11% to -73% | -64% to -98% | 171 - 6,599 |
| The memecoin rule | about -5% a trade | | | many |

### What it would take in practice with $700-$2,000

- A program that scans ~50 coins every day (or every 4 hours) for the ten shapes: no one does this by eye.
- About 5 trades a month (daily tests T1-T3), 16 for all daily patterns, 190 on 4-hour charts.
- Half the trades are shorts: that needs a margin or futures account, borrowing costs, and the risk of a squeeze. On a
  spot account you can only take the buy side (numbers above).
- Fees and slippage of 0.24-0.70% a round trip. With $700 split over 2-3 open trades, each order is $250-$350: fine
  for Binance's minimums, but the costs in percent are the same.
- And a stomach for -60% to -90% falls along the way.

## How it was done

- **Plan first.** [PLAN.md](PLAN.md) was committed at 14:29 UTC on Dec 1, 2026, before any price was downloaded: the
  pattern rules, entries, exits, costs, the five tests, the nulls, the split and the bar. Changes are in its
  Amendments table (none touched a test, a rule or the bar after any return was seen).
- **The pattern finder** is Lo, Mamaysky and Wang's (2000). In every 38-bar window it smooths the closes with a kernel
  regression, finds the turning points, and checks ten textbook shapes on the last five of them: head-and-shoulders
  (three peaks, the middle highest, shoulders within 1.5% of each other) and its inverse; broadening tops and
  bottoms; triangles; rectangles (within 0.75%); double tops and bottoms (within 1.5%, more than 22 bars apart). A
  pattern counts when its last turning point is 3 bars before the window ends, so it is "seen" 3 bars after it
  completes, as in the paper.
- **One departure from the paper: the smoothing.** The paper's bandwidth rule (0.3 x a cross-validated bandwidth)
  can't be reproduced: as printed it smooths almost every turn away (on the real windows: 2.7 turns per window, only
  16% of windows have the 5 a pattern needs), and the usual version follows every wiggle. The smoothing was set once,
  on made-up random prices only, so that they show the paper's own random-walk frequency of the broadening and
  triangle shapes: 1.4 bars, about 5.7 turns per window (`calibrate.py`, `calibration.json`). Fixed before any real
  price was read. At 1.0 and 2.0 bars the counts change a lot but the KS picture is the same (TABLES.md).
- **Coins.** At each quarter start from 2018, the 50 Binance USDT pairs with the most trading volume in the month
  before (BTC, ETH and SOL always in), delisted pairs included: 322 coins over 36 quarters ([members.csv](members.csv);
  2018 had only 6-19 USDT pairs). Not eligible: stablecoins and fiat, wrapped copies, leveraged tokens, pump.fun
  tokens, and (an amendment) Binance's 2025-26 tokenized stocks and ETFs. Candles: Binance's 4-hour files from
  data.binance.vision; daily candles built from them (identical to Binance's own daily closes on 99.996% of 47,523
  checked days; [checks.json](checks.json)).
- **Trades, textbook direction.** Head-and-shoulders and double tops: short (or "sell what you hold"). Inverse
  head-and-shoulders and double bottoms: buy. Triangles, rectangles and broadening shapes: trade the breakout (buy a
  close above the upper line, short a close below the lower line, within 10 bars). Hold H, then exit. One position
  per coin. The money is split equally across open trades; idle money earns 0.
- **Costs.** 0.10% fee plus 0.02-0.25% slippage by the coin's trading volume, on every buy and every sell; shorts pay
  10% a year to borrow.
- **Split.** Jan 2018 - Nov 2023 chose H (1, 3, 5 or 10 days; the only choice). Dec 2023 - Oct 2026 scored once
  (the data end: Binance's November 2026 files were not out yet).
- **The bar.** Five tests, so P < 0.01 against all three: the equal-weight basket of the same coins, holding BTC
  (circular block bootstrap of daily return differences, 20-day blocks, 10,000 resamples, centred and uncentred), and
  2,000 random-entry portfolios.

## Honesty

- Everything was written down and committed before the data it concerns: the plan (14:29), the data checks and code
  (15:47), the holding periods (15:52, from the fit years only), then one scored run (15:53). The code that scored is
  the code that was frozen (hashes match).
- Two changes after the first fit run, before any scored number: a T-bill bug fix and an added descriptive column
  (the size of the move after a pattern). No test, rule or bar changed.
- The bandwidth is my calibration, not the paper's literal rule (which can't be used as printed). The breakout
  entries for triangles, rectangles and broadening shapes are the usual textbook reading; the paper itself only
  compared return distributions and did not trade.
- The paths table holds 80 comparisons per chart; a few will look "significant" by chance. The KS empirical null
  draws random bars independently, so it ignores that crypto coins move together; the 4-hour KS "passes" are about
  quieter returns anyway.
- No blinded data was touched: no pump.fun token, nothing about the bot. Three tickers are masked in saved files.

## Limits

- Fixed holding periods. Textbook traders also use price targets (the pattern's height) and stop-losses; those were
  not tested, and no volume confirmation was used (the paper's volume split is not a trading signal).
- Binance spot only; shorts are priced as margin borrowing, not futures funding. Taxes ignored.
- Before 2019 there were few USDT pairs, so the fit years lean on 2019-2023.
- The scored years were bad for altcoins (the basket fell 76%); a different market could look different. But the
  test is against random trades on the same coins and days, which carries the same market.

## Sources

- Lo, A. W., H. Mamaysky and J. Wang (2000), "Foundations of Technical Analysis: Computational Algorithms,
  Statistical Inference, and Empirical Implementation", Journal of Finance 55(4), 1705-1765. Working paper:
  https://www.nber.org/papers/w7613 ; text read from https://www.cis.upenn.edu/~mkearns/teaching/cis700/lo.pdf
- Binance public data archive: https://data.binance.vision (listing:
  https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/spot/monthly/klines/)
- US Treasury daily bill rates:
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_bill_rates&field_tdr_date_value=2025&page&_format=csv
- Binance spot fees: https://www.binance.com/en/fee/schedule ; margin interest:
  https://www.binance.com/en/margin/interest-history
- Bid-ask spreads (Kaiko): https://www.axios.com/2024/06/21/charted-meme-coin-liquidity-by-exchange-crypto ;
  https://www.kaiko.com/resources/a-cheatsheet-for-bid-ask-spreads
- Edwards, R. D. and J. Magee, *Technical Analysis of Stock Trends* (the paper's pattern source); Bulkowski, T.,
  *Encyclopedia of Chart Patterns* (breakout entries).
- This project: research/quant/round8/folklore and research/quant/round6/trend (methods; SPY's figure from round 6's
  RESULTS.md).

## Files and rerun

| File | What |
|---|---|
| PLAN.md | the plan and its Amendments |
| patterns.py | the pattern finder (kernel fit, turning points, ten shapes, breakout lines) |
| calibrate.py, calibration.json | the bandwidth calibration on random walks |
| listing.py, fetch.py | archive listing and downloads (to `$R9CC_RAW`, never the repo) |
| universe.py, members.csv | the quarterly top-50 coins |
| checks.py, checks.json | price checks before any return |
| common.py, analysis.py, study.py | the computations; `study.py fit` and `study.py score` |
| selftest.py | tests on made-up data (all pass) |
| frozen.json, fit_results.json, results.json | the frozen choices and the outputs |
| report.py, TABLES.md | all tables |

Rerun (about 1.5 hours, almost all of it downloading ~15,000 small files):

```
export R9CC_RAW=<an empty scratch folder>
mkdir -p $R9CC_RAW/listing
python -I listing.py symbols $R9CC_RAW/listing/symbols.json
python -I -c "import json; s=json.load(open('$R9CC_RAW/listing/symbols.json')); json.dump([x for x in s if x.endswith('USDT')], open('$R9CC_RAW/listing/usdt.json','w'))"
python -I listing.py months $R9CC_RAW/listing/usdt.json 1d $R9CC_RAW/listing/months_1d.json
python -I fetch.py rank1d && python -I universe.py && python -I fetch.py bars4h && python -I fetch.py treasury
python -I checks.py && python -I selftest.py
python -I study.py fit      # writes fit_results.json, frozen.json
python -I study.py score    # writes results.json
python -I report.py         # writes TABLES.md
```

(Use the project's `.venv/bin/python`; the listing has grown since Dec 1, 2026, so a rerun's universe can differ
slightly in 2026.)
