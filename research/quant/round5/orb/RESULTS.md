# The first 5-minute candle of the US open: does it predict the day, and does trading it pay? (round 5, Nov 30 2026)

## The answer

1. **Does the first candle predict the day? For QQQ a little, for SPY barely, for BTC and SOL no.** QQQ's first
   5-minute candle (9:30-9:35 New York time) pointed the same way as the rest of the day on **53.3%** of 4,805 days
   since 2007, against 50.0% by chance (P 0.00005: real), and on 58% of the last two years' days. SPY: 51.9% (P 0.006,
   short of our bar). BTC and SOL at the same moment: 48-51%, chance. It's small: after an up candle QQQ rose a
   further 0.08% on average, after a down candle it fell 0.04%.
2. **The published strategy loses money after costs on years it wasn't tuned on.** The 5-minute opening range
   breakout of Zarattini & Aziz (2023) (buy or short at 9:35 the way the candle went, stop at the candle's other end,
   target 10x the risk, else out at the close) lost **0.02% a trade on SPY and QQQ in the last two years** (its two
   published variants -0.002% to -0.024%), about 0.01% a trade over the 13 years outside the paper's window, and
   0.05-0.13% a trade on BTC and SOL. Its edge before costs (about 0.02-0.03% a trade over the long run, less lately)
   is real but no bigger than realistic costs (about 0.03% a round trip). With the paper's
   own zero-slippage costs we reproduce its result on its own years ($25,000 -> $182,500 against their $192,800);
   with realistic costs those years made +10%, and since it was published it lost 42% (both at its 4x leverage).
   Paper B's "stocks in play" version (each day's 20 US stocks with the most unusual opening volume, Jan 2024 -
   Mar 2026, after its sample) had a real edge before costs (+0.17% a trade) that our assumed slippage erased
   exactly (-0.001% a trade, P 0.52); it lives in the best 1% of trades.
3. **Our filters don't help.** None of the 20 filter tests (the candle's size, the overnight gap, weekday, the VIX,
   volume; on four markets) passed. Choices that looked best on the training years did no better than random days on
   the last two: "trade only when the VIX is high", among the best training picks, did the worst on SPY and QQQ
   (-0.09% and -0.14% a trade).
4. **How sure: sure it doesn't pay at our costs; there may be a sliver of edge too small to use.** 54 tests at
   P < 0.00093: only QQQ's direction tests passed, and no strategy came close (the best P was 0.52). The 13-year
   reading could have seen an edge of ~0.04% a trade; it found -0.01%. One check made after seeing the results
   (so not a test): following QQQ's candle with no stop, out at the close, made +0.035% a trade after costs since
   2007 (P 0.014, max drawdown 59% at 1x): something to re-test, not an edge.
5. **What it would take to trade: more than it's worth.** At 1x (no leverage) it loses about 0.6-6% a year on
   SPY/QQQ (~$12-$116 a year on $2,000) and 17-32% a year on BTC/SOL: far better than the memecoin rule (about -5%
   every trade), worse than staking (~+5% a year). The US $25,000 day-trading minimum is gone (FINRA, effective June
   4 2026; brokers may phase in until Oct 20 2027), but shorting still needs a margin account ($2,000 minimum), and
   a $0.35 minimum commission alone costs a $700 account ~24% a year. **Recommendation: don't trade it; no paper test.**

What it means for the owner: the "first candle" idea is real in a weak, statistical sense on the Nasdaq-100 ETF,
but the move it predicts (a few hundredths of a percent) is the size of the cost of trading it, so nobody following
it at retail costs keeps money. The papers' big numbers come from zero slippage, 4x leverage and their own years.

Next action for you: none.

## How it was done

- **Data (public, keyless).** SPY and QQQ 1-minute bars Jan 2007 - Mar 2026 from a public Hugging Face dataset
  (sourced from Finnhub; QQQ was "QQQQ" until Mar 2011), read by HTTP range requests (only the SPY/QQQ pieces, ~6.5 GB
  transferred); Apr - Nov 2026 from Dukascopy's free SPY/QQQ candles (bid side). BTC and SOL: Binance USD-M
  perpetuals, 1-minute bars and funding, from data.binance.vision. VIX from CBOE. 4,951 SPY days, 4,948 QQQ, 1,719
  BTC (from Jan 2020), 1,540 SOL (from Sep 2020), all on full NYSE days (43 half days dropped).
- **Checks between sources (prices only, before any return).** A second QQQ file (Hugging Face, 2014 - Jan 2024)
  agrees on the first candle's direction on 98.7% of 2,493 days and on the 9:35 price within 0.02 bp (median);
  its first-candle high/low sit ~3 bps wider. Dukascopy agrees with Finnhub on 44 overlap days (direction 95.5% SPY,
  97.7% QQQ; 9:35 price within 0.4-0.6 bp), which met the plan's bar for using it from April 2026.
- **The rules, as published** (PLAN.md section 1): P1 = paper A (stop at the candle's low/high, 10R target, else
  the close); P2 = the same without the target; P3 = paper A's best variant (stop 5% of the 14-day ATR, close only);
  stage 2 = paper B's "stocks in play" on every US stock.
- **Costs** (fixed in advance): SPY/QQQ $0.0035 a share plus 1 bp a side (stop exits 2 bps), no borrow fee for
  same-day shorts; crypto 0.05% taker a side plus 1-2 bps slippage and the actual funding paid or received;
  stocks $0.0035 a share plus 5 bps a side (stops 10).
- **Nulls:** the same trades in a random direction (same stop distance, same exits; 20,000 draws), and simply
  holding from 9:35 to the close.
- **Time split:** filters fitted on everything before Dec 1, 2024 and frozen (filters_frozen.json, committed in
  5e2c261 before scoring); the holdout Dec 1 2024 - Nov 25 2026 scored once. A second reading for the published
  rules: every day outside paper A's own window (Jan 1 2016 - Feb 17 2023).
- **The bar:** k = 54 tests, P < 0.05/54 = 0.00093, plus beating the random direction at the same P and a positive
  mean without the top 1% of trades.

## Results

Readings: **holdout** = Dec 1 2024 - Nov 25 2026 (scored once); **second** = every day outside paper A's window
(SPY/QQQ: 2007 - 2015 and Feb 18 2023 on; BTC/SOL: all days); **all** = every day. 1 bp = 0.01%. "R" = a trade's
result in units of its own stop distance (the papers' measure). P1 = paper A as written; P2 = without the target;
P3 = paper A's 5%-of-ATR stop.

### Data kept

| Instrument | Days kept | First | Last | Dropped (gaps) | Bad-tick fixes | By source |
|---|---|---|---|---|---|---|
| SPY | 4951 | 2007-01-03 | 2026-11-25 | 10 | 119 | {'finnhub': 4786, 'dukascopy': 165} |
| QQQ | 4948 | 2007-01-03 | 2026-11-25 | 13 | 46 | {'finnhub': 4784, 'dukascopy': 164} |
| BTC | 1719 | 2020-01-02 | 2026-11-25 | 0 | 24 | {'binance': 1719} |
| SOL | 1540 | 2020-09-15 | 2026-11-25 | 2 | 126 | {'binance': 1540} |

Half days dropped: 43. NYSE sessions found: 5004.

### Source cross-checks (prices only)

Finnhub QQQ vs Maxim37 QQQ: 2493 days; first-candle sign agrees on 98.7% (33 days differ).

| Move from the 9:30 open to | median diff (bps) | 95th pct | max |
|---|---|---|---|
| h5 | 3.12 | 4.81 | 6.0 |
| l5 | 2.82 | 5.82 | 7.4 |
| c5 | 0.49 | 1.23 | 11.3 |
| E | 0.02 | 0.61 | 14.9 |
| close | 0.47 | 1.17 | 16.1 |

Dukascopy (bid) vs Finnhub, SPY: 44 days (2017-03-03 to 2026-03-31); first-candle sign agrees 95.5%; tail accepted: True.

| Level | median diff (bps) | 95th pct | max |
|---|---|---|---|
| o | 0.74 | 2.64 | 3.7 |
| h5 | 0.42 | 1.04 | 2.3 |
| l5 | 0.31 | 1.65 | 2.5 |
| c5 | 0.44 | 0.81 | 0.9 |
| E | 0.35 | 0.82 | 0.9 |
| close | 0.64 | 3.31 | 4.2 |

Dukascopy (bid) vs Finnhub, QQQ: 44 days (2017-03-03 to 2026-03-31); first-candle sign agrees 97.7%; tail accepted: True.

| Level | median diff (bps) | 95th pct | max |
|---|---|---|---|
| o | 0.82 | 2.88 | 3.9 |
| h5 | 0.72 | 1.70 | 2.3 |
| l5 | 0.55 | 1.45 | 2.8 |
| c5 | 0.48 | 1.36 | 1.9 |
| E | 0.58 | 1.39 | 1.9 |
| close | 0.76 | 2.78 | 3.7 |

### 1. Does the first candle predict the rest of the day?

| Instrument | Reading | Days | Agrees | Chance | Edge (points) | P (shuffled days) | Rest of day after an up candle (bps) | after a down candle | Following it, gross (bps) | Rank correlation |
|---|---|---|---|---|---|---|---|---|---|---|
| SPY | holdout | 491 | 54.8% | 50.1% | +4.7 | 0.024 | +4.3 | -5.1 | +4.7 | +0.090 |
| SPY | all | 4863 | 51.9% | 50.1% | +1.8 | 0.006 | +5.3 | -2.6 | +4.0 | +0.065 |
| QQQ | holdout | 486 | 58.0% | 49.9% | +8.1 | 0.00020 | +6.4 | -6.1 | +6.2 | +0.134 |
| QQQ | all | 4805 | 53.3% | 50.0% | +3.3 | 0.00005 | +8.5 | -4.1 | +6.3 | +0.084 |
| BTC | holdout | 494 | 50.2% | 50.0% | +0.2 | 0.504 | +2.0 | -17.0 | +10.1 | +0.020 |
| BTC | all | 1718 | 48.5% | 50.0% | -1.5 | 0.895 | -1.7 | -2.5 | +0.4 | -0.019 |
| SOL | holdout | 485 | 51.1% | 50.1% | +1.0 | 0.353 | -12.4 | -14.6 | +1.5 | -0.005 |
| SOL | all | 1526 | 49.3% | 49.9% | -0.6 | 0.710 | -11.0 | -7.0 | -2.2 | +0.002 |

### 2. The published rules, after costs, at 1x

| Instrument | Rule | Reading | Trades | Mean (bps) | 95% interval | Median | Mean w/o top 1% | Win rate | Avg win | Avg loss | Mean R | Worst drawdown (% of account) | P(mean<=0) | P vs random direction | Passes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SPY | P1 | holdout | 491 | -2.0 | -5.3 to +1.6 | -13.0 | -4.3 | 22% | +54.9 | -17.7 | -0.211 | 15.2 | 0.872 | 0.099 | no |
| SPY | P1 | second | 3128 | -0.9 | -2.6 to +1.0 | -13.8 | -4.2 | 19% | +76.6 | -18.8 | -0.193 | 55.8 | 0.838 | 0.001 | no |
| SPY | P2 | holdout | 491 | -2.4 | -5.6 to +1.0 | -13.0 | -4.3 | 21% | +54.3 | -17.6 | -0.246 | 17.2 | 0.915 | 0.181 | no |
| SPY | P2 | second | 3128 | -0.9 | -2.7 to +0.9 | -13.8 | -4.2 | 18% | +78.7 | -18.7 | -0.212 | 57.3 | 0.847 | 0.002 | no |
| SPY | P3 | holdout | 491 | -1.2 | -3.7 to +1.6 | -8.1 | -3.1 | 11% | +66.8 | -9.2 | -0.217 | 11.8 | 0.813 | 0.113 | no |
| SPY | P3 | second | 3114 | -1.4 | -2.6 to -0.1 | -8.7 | -4.1 | 9% | +87.3 | -10.5 | -0.290 | 56.2 | 0.977 | 0.002 | no |
| QQQ | P1 | holdout | 487 | -2.3 | -7.1 to +2.9 | -19.9 | -5.2 | 27% | +68.7 | -28.7 | -0.040 | 20.8 | 0.819 | 0.291 | no |
| QQQ | P1 | second | 3075 | -1.0 | -3.1 to +1.3 | -18.5 | -4.7 | 22% | +87.4 | -25.8 | -0.142 | 65.1 | 0.814 | 0.002 | no |
| QQQ | P2 | holdout | 487 | -0.2 | -6.3 to +7.0 | -19.9 | -4.8 | 27% | +76.2 | -28.7 | +0.065 | 18.8 | 0.551 | 0.163 | no |
| QQQ | P2 | second | 3075 | -0.3 | -2.6 to +2.0 | -18.5 | -4.4 | 22% | +91.7 | -25.7 | -0.107 | 51.5 | 0.614 | 0.00060 | no |
| QQQ | P3 | holdout | 487 | -0.4 | -3.5 to +2.8 | -10.5 | -2.5 | 12% | +80.1 | -11.7 | -0.050 | 8.5 | 0.612 | 0.083 | no |
| QQQ | P3 | second | 3064 | -0.8 | -2.4 to +0.7 | -10.6 | -3.7 | 10% | +99.5 | -12.5 | -0.171 | 40.7 | 0.857 | 0.00015 | no |
| BTC | P1 | holdout | 494 | -7.7 | -16.6 to +1.3 | -36.1 | -12.5 | 16% | +182.9 | -45.1 | -0.446 | 59.9 | 0.951 | 0.404 | no |
| BTC | P1 | second | 1718 | -6.1 | -11.1 to -1.1 | -34.5 | -12.1 | 17% | +185.8 | -44.9 | -0.431 | 119.6 | 0.989 | 0.483 | no |
| BTC | P2 | holdout | 494 | -6.8 | -15.9 to +2.8 | -36.1 | -12.4 | 16% | +190.8 | -45.0 | -0.426 | 56.2 | 0.920 | 0.352 | no |
| BTC | P2 | second | 1718 | -5.0 | -10.5 to +0.6 | -34.6 | -12.0 | 15% | +212.0 | -44.6 | -0.396 | 101.1 | 0.955 | 0.397 | no |
| BTC | P3 | holdout | 494 | -10.7 | -16.9 to -3.8 | -28.1 | -15.2 | 9% | +179.0 | -30.1 | -0.658 | 58.7 | 0.999 | 0.561 | no |
| BTC | P3 | second | 1709 | -9.6 | -13.8 to -5.3 | -31.9 | -15.8 | 11% | +191.3 | -35.4 | -0.467 | 172.0 | 1.000 | 0.882 | no |
| SOL | P1 | holdout | 487 | -12.4 | -25.0 to +1.0 | -52.4 | -20.3 | 16% | +255.7 | -65.1 | -0.319 | 75.9 | 0.965 | 0.428 | no |
| SOL | P1 | second | 1529 | -8.9 | -17.4 to -0.1 | -53.6 | -19.1 | 16% | +307.1 | -69.5 | -0.294 | 181.6 | 0.974 | 0.098 | no |
| SOL | P2 | holdout | 487 | -10.4 | -23.6 to +3.7 | -52.4 | -18.5 | 16% | +283.4 | -64.8 | -0.233 | 64.7 | 0.925 | 0.478 | no |
| SOL | P2 | second | 1529 | -8.3 | -18.0 to +1.5 | -53.6 | -20.5 | 15% | +339.9 | -69.1 | -0.268 | 177.4 | 0.949 | 0.091 | no |
| SOL | P3 | holdout | 487 | -13.0 | -22.8 to -2.4 | -42.6 | -19.4 | 10% | +285.3 | -45.6 | -0.444 | 70.9 | 0.993 | 0.700 | no |
| SOL | P3 | second | 1520 | -11.9 | -19.0 to -4.5 | -48.8 | -21.0 | 12% | +321.4 | -56.4 | -0.340 | 209.4 | 0.999 | 0.591 | no |

#### Costs: the same trades at other cost levels (mean bps a trade)

| Instrument | Rule | Holdout: no costs / paper's | ours | double | Second reading: no costs / paper's | ours | double | Gross (holdout / second) |
|---|---|---|---|---|---|---|---|---|
| SPY | P1 | +0.9 | -2.0 | -4.9 | +2.2 | -0.9 | -4.1 | +0.9 / +2.3 |
| SPY | P2 | +0.5 | -2.4 | -5.3 | +2.2 | -0.9 | -4.1 | +0.5 / +2.3 |
| SPY | P3 | +1.8 | -1.2 | -4.2 | +1.9 | -1.4 | -4.7 | +1.8 / +1.9 |
| QQQ | P1 | +0.5 | -2.3 | -5.1 | +2.6 | -1.0 | -4.7 | +0.6 / +2.7 |
| QQQ | P2 | +2.6 | -0.2 | -3.1 | +3.2 | -0.3 | -4.0 | +2.6 / +3.4 |
| QQQ | P3 | +2.6 | -0.4 | -3.4 | +2.8 | -0.8 | -4.7 | +2.6 / +3.0 |
| BTC | P1 | +5.1 | -7.7 | -20.5 | +6.7 | -6.1 | -18.9 | +5.1 / +6.7 |
| BTC | P2 | +6.0 | -6.8 | -19.7 | +7.8 | -5.0 | -17.8 | +6.0 / +7.8 |
| BTC | P3 | +2.2 | -10.7 | -23.6 | +3.2 | -9.6 | -22.5 | +2.2 / +3.2 |
| SOL | P1 | +2.4 | -12.4 | -27.2 | +5.8 | -8.9 | -23.8 | +2.4 / +5.8 |
| SOL | P2 | +4.4 | -10.4 | -25.3 | +6.4 | -8.3 | -23.2 | +4.4 / +6.4 |
| SOL | P3 | +1.9 | -13.0 | -27.9 | +3.0 | -11.9 | -26.8 | +1.9 / +3.0 |

#### Long and short apart (holdout, mean bps a trade, trades)

| Instrument | Rule | Long | Short |
|---|---|---|---|
| SPY | P1 | -3.1 (257) | -0.9 (234) |
| SPY | P2 | -2.8 (257) | -1.9 (234) |
| SPY | P3 | -1.4 (257) | -1.0 (234) |
| QQQ | P1 | -2.1 (233) | -2.5 (254) |
| QQQ | P2 | +1.4 (233) | -1.8 (254) |
| QQQ | P3 | +1.5 (233) | -2.2 (254) |
| BTC | P1 | -17.9 (229) | +1.1 (265) |
| BTC | P2 | -18.6 (229) | +3.4 (265) |
| BTC | P3 | -18.2 (229) | -4.1 (265) |
| SOL | P1 | -24.1 (236) | -1.4 (251) |
| SOL | P2 | -23.0 (236) | +1.4 (251) |
| SOL | P3 | -24.7 (236) | -2.0 (251) |

#### Buy-and-hold for the same hours (long 9:35 to the close every day, after costs)

| Instrument | Holdout: days | mean (bps) | sum (%) | Second reading: days | mean (bps) | sum (%) |
|---|---|---|---|---|---|---|
| SPY | 493 | -2.5 | -12.3 | 3175 | -1.4 | -44.1 |
| QQQ | 491 | -1.9 | -9.3 | 3172 | -1.6 | -51.3 |
| BTC | 494 | -20.6 | -101.9 | 1719 | -15.2 | -261.4 |
| SOL | 494 | -27.9 | -137.8 | 1540 | -23.5 | -362.4 |

#### P1 year by year (all days; mean bps a trade, and the year's sum in % at 1x)

| Year | SPY | QQQ | BTC | SOL |
|---|---|---|---|---|
| 2007 | -4.4 (-10.6%) | -5.6 (-12.8%) | - | - |
| 2008 | +10.2 (+25.2%) | +14.2 (+34.4%) | - | - |
| 2009 | +0.8 (+1.9%) | +1.3 (+3.1%) | - | - |
| 2010 | -2.6 (-6.4%) | -6.0 (-14.6%) | - | - |
| 2011 | -1.9 (-4.7%) | -2.6 (-6.2%) | - | - |
| 2012 | -2.4 (-5.7%) | -2.6 (-6.3%) | - | - |
| 2013 | -1.6 (-3.8%) | -0.2 (-0.4%) | - | - |
| 2014 | +0.9 (+2.2%) | +1.9 (+4.5%) | - | - |
| 2015 | -1.1 (-2.6%) | -6.8 (-16.6%) | - | - |
| 2016 | -2.1 (-5.2%) | +3.0 (+7.3%) | - | - |
| 2017 | -3.1 (-7.6%) | -2.3 (-5.5%) | - | - |
| 2018 | -0.3 (-0.8%) | +4.6 (+11.2%) | - | - |
| 2019 | +0.3 (+0.6%) | -0.2 (-0.5%) | - | - |
| 2020 | -5.9 (-14.5%) | -2.7 (-6.6%) | -5.5 (-13.8%) | -20.1 (-14.9%) |
| 2021 | -0.1 (-0.3%) | -0.1 (-0.1%) | -3.2 (-8.0%) | +4.1 (+10.4%) |
| 2022 | +3.2 (+7.9%) | +5.2 (+12.8%) | -6.4 (-16.0%) | -16.9 (-41.1%) |
| 2023 | -3.5 (-8.4%) | -3.5 (-8.6%) | -11.0 (-27.1%) | -5.9 (-14.5%) |
| 2024 | -5.0 (-12.3%) | +0.1 (+0.2%) | -1.3 (-3.2%) | -11.7 (-28.8%) |
| 2025 | -2.3 (-5.7%) | -1.7 (-4.2%) | -3.7 (-9.2%) | -6.9 (-17.0%) |
| 2026 | -1.2 (-2.7%) | -4.1 (-9.3%) | -12.2 (-27.6%) | -13.7 (-30.4%) |

(Training run to Nov 30 2024, holdout from Dec 1 2024; 2024 combines both. 2026 ends Nov 25.)

### 3. Did the edge shrink after the paper? (P1, mean bps a trade, 95% interval, mean R)

| Instrument | Before the sample (2007-2015) | The paper's sample (2016 - Feb 17 2023) | After publication (Apr 10 2023 on) |
|---|---|---|---|
| SPY | -0.2 (-2.6 to +2.1), -0.163R, n 2201 | -1.5 (-3.8 to +0.9), -0.220R, n 1748 | -2.4 (-4.7 to -0.0), -0.249R, n 897 |
| QQQ | -0.7 (-3.3 to +2.1), -0.161R, n 2151 | +0.7 (-2.2 to +3.8), -0.013R, n 1758 | -1.4 (-4.9 to +2.1), -0.083R, n 894 |

### 4. Our filters on P1 (fitted on training, scored once on the holdout)

| Instrument | Filter | Frozen rule | Training: all / kept (bps) | Holdout kept | Holdout mean (bps) | Unfiltered holdout | P(mean<=0) | P vs random direction | P helps (vs random subsets) | Passes | Helps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SPY | F1 candle size / ATR | high2 (q 0.125/0.174) | -1.0 / -0.7 | 71% (349) | -3.6 | -2.0 | 0.951 | 0.309 | 0.912 | no | no |
| SPY | F2 gap in trade direction | high (q -0.00198/0.00178) | -1.0 / +0.7 | 36% (177) | -3.3 | -2.0 | 0.859 | 0.298 | 0.704 | no | no |
| SPY | F3 weekday | weekdays M,T | - / - | 40% (197) | +1.2 | -2.0 | 0.341 | 0.010 | 0.072 | no | no |
| SPY | F4 VIX | high (q 15/20.9) | -1.0 / +1.4 | 19% (95) | -9.3 | -2.0 | 0.950 | 0.776 | 0.986 | no | no |
| SPY | F5 relative volume | high2 (q 0.805/1.08) | -1.0 / -0.1 | 77% (378) | -3.1 | -2.0 | 0.930 | 0.238 | 0.874 | no | no |
| QQQ | F1 candle size / ATR | low2 (q 0.148/0.207) | -0.1 / +0.6 | 57% (277) | -0.7 | -2.3 | 0.604 | 0.116 | 0.240 | no | no |
| QQQ | F2 gap in trade direction | low (q -0.00262/0.00175) | -0.2 / +3.8 | 35% (172) | -5.3 | -2.3 | 0.915 | 0.551 | 0.812 | no | no |
| QQQ | F3 weekday | weekdays M,T,T | - / - | 60% (291) | -2.0 | -2.3 | 0.740 | 0.268 | 0.458 | no | no |
| QQQ | F4 VIX | high (q 15/20.9) | -0.2 / +2.1 | 19% (93) | -13.5 | -2.3 | 0.964 | 0.934 | 0.988 | no | no |
| QQQ | F5 relative volume | high (q 0.769/1.06) | -0.1 / +1.4 | 24% (119) | -4.8 | -2.3 | 0.805 | 0.846 | 0.702 | no | no |
| BTC | F1 candle size / ATR | high (q 0.0643/0.104) | -5.4 / -0.6 | 60% (298) | -4.6 | -7.7 | 0.758 | 0.327 | 0.197 | no | no |
| BTC | F2 gap in trade direction | low2 (q -0.00757/0.00948) | -5.4 / -3.6 | 71% (351) | -7.9 | -7.7 | 0.928 | 0.189 | 0.525 | no | no |
| BTC | F3 weekday | weekdays M | - / - | 19% (96) | -2.5 | -7.7 | 0.610 | 0.182 | 0.279 | no | no |
| BTC | F4 VIX | low (q 17.1/22.8) | -5.5 / -4.2 | 47% (233) | -6.8 | -7.7 | 0.865 | 0.257 | 0.427 | no | no |
| BTC | F5 relative volume | high (q 0.599/1.08) | -5.3 / -0.7 | 32% (158) | -6.9 | -7.7 | 0.777 | 0.266 | 0.444 | no | no |
| SOL | F1 candle size / ATR | low (q 0.0619/0.0972) | -6.6 / -1.6 | 9% (46) | -15.5 | -12.4 | 0.923 | 0.501 | 0.527 | no | no |
| SOL | F2 gap in trade direction | low (q -0.0156/0.0193) | -7.3 / +14.1 | 32% (157) | -17.2 | -12.4 | 0.918 | 0.353 | 0.680 | no | no |
| SOL | F3 weekday | weekdays T | - / - | 21% (101) | -16.6 | -12.4 | 0.876 | 0.230 | 0.610 | no | no |
| SOL | F4 VIX | low (q 16.9/21.6) | -7.3 / -4.5 | 45% (220) | -10.5 | -12.4 | 0.883 | 0.415 | 0.398 | no | no |
| SOL | F5 relative volume | low (q 0.639/1.12) | -7.1 / -4.6 | 31% (153) | -14.1 | -12.4 | 0.934 | 0.552 | 0.558 | no | no |

### 5. The papers' sizing (1% risk a trade, at most 4x), compounded from $25,000

**QQQ, paper A's own window and costs (Jan 1 2016 - Feb 17 2023, $0.0005 a share, no slippage):** 1758 trades, win rate 24%, mean +0.187R, long 51%; capped at 4x +630% (max drawdown 24%); uncapped +1454%; 3x leg (TQQQ-like) +1159% (max drawdown 31%).

**SPY, paper A's own window and costs (Jan 1 2016 - Feb 17 2023, $0.0005 a share, no slippage):** 1748 trades, win rate 20%, mean +0.099R, long 50%; capped at 4x +131% (max drawdown 26%); uncapped +221%; 3x leg (TQQQ-like) +203% (max drawdown 38%).

| Instrument | Period (our costs) | 4x cap: total | a year | worst drawdown | worst trade | 3x leg: total | a year | worst drawdown | worst trade |
|---|---|---|---|---|---|---|---|---|---|
| QQQ | pre_paper | -82% | -17.6% | 85% | -1.2% | -25% | -3.1% | 79% | -1.3% |
| QQQ | paper_sample | +10% | +1.4% | 39% | -1.1% | +235% | +18.5% | 38% | -1.3% |
| QQQ | post_pub | -42% | -13.8% | 55% | -1.2% | -10% | -2.8% | 44% | -1.2% |
| QQQ | holdout | -29% | -16.0% | 49% | -1.2% | +8% | +4.1% | 38% | -1.2% |
| SPY | pre_paper | -65% | -11.1% | 75% | -1.2% | -29% | -3.7% | 80% | -1.2% |
| SPY | paper_sample | -68% | -14.9% | 77% | -1.1% | -53% | -10.1% | 76% | -1.3% |
| SPY | post_pub | -61% | -23.0% | 68% | -1.1% | -59% | -21.6% | 75% | -1.2% |
| SPY | holdout | -36% | -20.3% | 45% | -1.1% | -29% | -15.6% | 48% | -1.2% |

### 6. Stage 2: paper B on every stock (after its sample), our costs

| Set | Days | Trades | A day | Mean (bps) | Median | w/o top 1% | Win | Mean R (gross R) | Stop size (bps) | P(mean<=0) | P vs random direction | Passes | 1x portfolio a year | Paper sizing total (max drawdown) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 top-20 relative volume | 563 | 9136 | 16.2 | -0.1 | -50.0 | -22.4 | 15% | -0.173 (+0.355) | 35 | 0.515 | 0.024 | no | -0.1% | -16% (49%) |
| S0 all eligible | 563 | 499520 | 887.2 | -8.9 | -43.5 | -20.2 | 19% | -0.396 (+0.158) | 33 | 1.000 | 0.006 | no | -21.6% | - |
| S1 in 2023 (paper B's own last year) | 250 | 4195 | 16.8 | -11.4 | -47.5 | -26.5 | 14% | -0.388 (+0.184) | 32 | 0.999 | 0.351 | no | -24.1% | -61% (62%) |
| S0 in 2023 | 250 | 178783 | 715.1 | -10.9 | -41.0 | -19.2 | 19% | -0.473 (+0.138) | 29 | 1.000 | 0.003 | no | -26.7% | - |

Costs (mean bps a trade): gross / the paper's (commission only) / half our slippage / ours / double

| Set | Gross | Paper's | Half ours | Ours | Double |
|---|---|---|---|---|---|
| S1 top-20 relative volume | +16.8 | +14.1 | +7.0 | -0.1 | -16.9 |
| S0 all eligible | +7.3 | +5.1 | -1.9 | -8.9 | -25.0 |
| S1 in 2023 (paper B's own last year) | +5.3 | +2.8 | -4.3 | -11.4 | -28.2 |
| S0 in 2023 | +5.2 | +3.1 | -3.9 | -10.9 | -27.0 |

## Stocks in play (stage 2), in plain words

Paper B (Zarattini, Barbon & Aziz 2024) claims +1,637% over 2016-2023 by trading, each morning, the 20 stocks whose
first 5 minutes had the most unusual volume (news days), entering when the price breaks the 5-minute high or low
and stopping out at 10% of the stock's daily range. We rebuilt it on every US stock in the same public minute-bar
dataset (~11,000-13,000 tickers a day, ~800-1,500 passing the paper's price, volume and range screens), Jan 2023 - Mar 2026:
- **After the paper's sample (Jan 2024 - Mar 2026):** 9,136 trades (16 a day). Before costs +16.8 bps (+0.17%) a
  trade, +0.36R: a real edge, bigger than in 2023 (+5.3 bps). With the paper's costs (commissions only) +14.1 bps.
  With half our slippage (2.5 bps a side) +7.0 bps. **With ours (5 bps a side, 10 on stops) -0.1 bps: zero.**
  P(mean <= 0) 0.52; against a random direction P 0.024; without the best 1% of trades -22 bps. Not a pass.
- **Where the edge sits:** 85% of trades are stopped out (the stop is ~0.35% away), 15% win, and the average is
  carried by a few big trend days on news stocks. That is exactly the kind of trade where real fills are worst: a
  stop order triggered in a fast-moving stock at 9:35-10:00 often fills several cents past the level.
- **The paper's sizing** (1% risk a trade, 20 positions, 4x cap) with our costs: -16% from Jan 2024 to Mar 2026
  (worst drawdown 49%); in 2023 -61%.
- **For a small account it is impractical anyway:** ~16 positions a day means each one is 1/20 of the account at
  1x ($35-$100 on $700-$2,000), so a $0.35 minimum commission is 0.35-1% a side on each trade; and half the trades
  are shorts in volatile stocks (a margin account, borrow availability, the short-sale restriction after a 10% drop).
- **What would change the answer:** proof of cheap fills. A broker's own execution reports showing stop entries in
  such stocks filling within ~2 bps of the level would make it worth a registered forward test; we can't measure
  fills from public bars.

## The leveraged versions, in plain words

The papers size each trade so that a stop costs 1% of the account, with up to 4x the account in the market (or 4x in
TQQQ, a fund that moves 3x the Nasdaq-100: up to 12x exposure).
- **What it did here.** With the paper's zero-slippage costs on its own years, QQQ at 4x turned $25,000 into
  $182,500 (+630%; the paper says +675%), uncapped +1,454% (paper +1,630%), the 3x fund +1,159% (paper TQQQ
  +1,484%). With our realistic costs the same years made +10% at 4x (+235% with the 3x fund), the years before the
  paper lost 82% at 4x, and the years since publication lost 42% (-10% with the 3x fund). SPY at 4x lost 36-68% in
  every period. (The 3x fund does better than 4x QQQ here only because a round trip is paid on a third of the
  exposure; we assumed the same 1 bp a side on it, which flatters it: its spread is wider than QQQ's.)
- **Why leverage made it worse, not better.** The 1%-risk rule puts the biggest positions on the days with the
  tightest stops, and on those days the fixed cost of a round trip is the largest share of the risk. A loss of 0.02%
  a trade at 1x becomes a steady bleed at 4x-12x.
- **The risk you'd carry.** In 19 years of 1-minute bars no stop was jumped badly (the worst trade at 4x was -1.2%),
  but 1-minute bars can't see a gap inside the minute, a trading halt, or a broker outage. At 12x exposure a 5% move
  against you before the stop fills is a 60% loss of the account. The worst stretches at 4x lost 39-85% of the
  account on QQQ and 45-77% on SPY: months of small daily losses, not one crash.

## A beginner with $700-$2,000

- **At 1x** (each trade the size of the account), the last two years: QQQ P1 -0.023% a trade, ~243 trades a year:
  -5.6% a year, **-$39 on $700, -$112 on $2,000**. QQQ P2 (no target): -0.6% a year (-$12 on $2,000). SPY P1: -4.9%
  a year (-$98). BTC P1: -19% a year (-$380); SOL P1: -30% (-$600).
- **Commissions on a small account.** Our costs assume $0.0035 a share. A broker with a $0.35 minimum a trade
  (Interactive Brokers' tiered rate) charges $0.70 a round trip: about $170 a year at one trade a day, **24% a year
  of $700, 9% of $2,000**, on top of the losses above. A commission-free broker saves that, but usually fills a bit
  worse (the 1 bp of slippage we assumed is about what such fills cost).
- **The US rules today (described, not assuming your country).** FINRA replaced the pattern-day-trader rule: the
  $25,000 minimum and the "4 day trades in 5 days" count were eliminated from June 4, 2026, and brokers may take until
  Oct 20, 2027 to switch (some may still apply the old rule until then). A margin account still needs at least
  $2,000 under FINRA's general margin rule, and intraday margin is now checked against maintenance margin. Without a
  margin account (a cash account, or under $2,000) you can't short, so you'd get only the long half of the trades:
  on QQQ in the last two years those lost 0.021% a trade (P1). A cash account can day trade with settled money;
  US trades settle the next business day, so one round trip a day with the whole balance works.
- **Outside the US.** The rules depend on the country and the broker, and some apply no day-trading minimum. Many
  countries offer index CFDs instead of ETFs (not for US residents); in the EU and UK retail CFD leverage on major
  indices is capped at 20:1 and brokers must publish the share of retail accounts that lose money (typically
  70-80%). A third-party test of this exact rule on index CFDs found it nets about zero after CFD spreads
  (https://www.mql5.com/en/blogs/post/776235), consistent with ours. Binance perpetuals are not offered in every
  country either.

## Compared with the memecoin rule and staking

| What | A trade (after costs) | A year at 1x | On $2,000, a year | Risk |
|---|---|---|---|---|
| The bot's memecoin rule (BOOST, today) | about -5% | - | - | lost money in today's market (Nov 28) |
| ORB on QQQ (P1), last 2 years | -0.023% | -5.6% | -$112 | worst drawdown 21% at 1x |
| ORB on QQQ (P2, no target), last 2 years | -0.002% | -0.6% | -$12 | 19% |
| ORB on SPY (P1), last 2 years | -0.020% | -4.9% | -$98 | 15% |
| ORB on BTC / SOL (P1), last 2 years | -0.077% / -0.124% | -19% / -30% | -$380 / -$600 | 60% / 76% |
| Holding QQQ, overnight included (price only), last 2 years | - | +12% (25.4% over 2 years) | +$240 | -33% in 2022 |
| Staking (JitoSOL, round 4) | - | ~+5% (4.8% now) | ~+$100 | low |

The ORB loses about 200 times less per trade than the memecoin rule, but it still loses: at 1x, P1 lost money in
15 of 20 years on SPY, 13 of 20 on QQQ (its good years were the crises, 2008 and 2022), 7 of 7 on BTC and 6 of 7 on
SOL, and it needs someone at the screen at the open every trading day. Staking beats it with no work.

## A paper test?

Not proposed: nothing passed. The one lead (following QQQ's candle with no stop, found after the results) would need
its own registered forward test: record each day's first candle and close for QQQ, ~250 days, and require +0.035% a
trade after costs at P < 0.05. With a day-to-day spread of ~1.15% that has about 13% power in a year; detecting it
reliably (80% power) would take ~25 years of trading days. It isn't worth the owner's time.

## Honesty

- **Variants tried:** 3 published rules x 4 markets x 2 readings, 5 filters x 4 markets, 4 direction tests x 2
  readings, 2 stage-2 sets: k = 54, as planned. Cost levels (the paper's, double ours) are sensitivity, not extra
  tests. Nothing was added to k after the plan.
- **What passed:** only the plain direction test on QQQ (holdout P 0.0002, all days P 0.00005). Every strategy test
  failed, stage 2 included; QQQ P2 beat the random direction on the second reading (P 0.0006) but its mean after
  costs was negative.
- **Changes after the plan** (all in PLAN.md's amendments table): Dukascopy bid-only (rate limit); half days by the
  exchange calendar (the volume rule missed 29 of 42); stage-2 details; the November funding gap. All before any
  return was computed. The stage-2 scorer was debugged on 2023 (the planned sanity year) before the test period was
  scored, and cost-sensitivity lines were added then (means only). Added after the training results were seen: P1 on the second QQQ file (descriptive). Added
  after the holdout was scored: the no-stop "follow the candle" check (labelled post-hoc everywhere) and plain
  buy-and-hold by year (promised in the plan's section 6 but first computed then).
- **Fitting:** the filters' choices were made on training days only and frozen in a commit before the holdout was
  read. The training run was repeated on the final build and gave identical choices.

## Limits

- **Data.** Finnhub's minute bars (via a third-party upload) are not the exchange's official feed; the opening range
  depends on the source (the second QQQ file's range was ~6 bps wider, and P1 on it made +0.05R a trade against
  Finnhub's +0.19R on the paper's years at the paper's costs; both are about zero after ours). Dukascopy's last 8
  months are CFD bid quotes, not trades. Finnhub's 2007-2009 bars had ~150 bad prints (clipped by the plan's rule;
  none in the opening bars).
- **Fills.** A 1-minute bar can't tell what happened first inside the minute; a stop and target in the same bar
  count as the stop. The close is the 15:59 bar's close, not the closing auction. Real stops at the open can slip more
  than 1 bp on news days.
- **Crypto.** "The close" for BTC/SOL is the US close (16:00 New York); the funding file for November 2026 isn't
  published yet (18 days without funding).
- **Stage 2's universe** is every ticker in the public dataset minus 5-letter tickers ending in F or Y (OTC foreign
  shares); ETFs are in, and delisted stocks may be missing (no survivorship check was possible). The paper used
  CRSP's exchange-listed universe and IQFeed bars.
- **Not tested:** other opening-range lengths (15-60 minutes), other markets (futures), other exits.
- **Taxes, data fees and the owner's time** are not counted.

## Sources

Papers and claims (read in full, PDFs from public pages):
- Zarattini & Aziz (2023), "Can Day Trading Really Be Profitable? Evidence of Sustainable Long-term Profits from
  Opening Range Breakout (ORB) Day Trading Strategy vs. Benchmark in the US Stock Market", SSRN 4416622,
  https://papers.ssrn.com/abstract=4416622 (PDF read at https://wealth-lab.com/api/discussion/download/pdf/6590-ORB-Strategy-pdf).
- Zarattini, Barbon & Aziz (2024), "A Profitable Day Trading Strategy For The U.S. Equity Market", SSRN 4729284,
  Swiss Finance Institute RP 24-98, https://papers.ssrn.com/abstract=4729284 (PDF read at
  https://www.alexandria.unisg.ch/server/api/core/bitstreams/3c2989c4-688d-4d78-8a71-f02690990d51/content).
- Zarattini, Aziz & Barbon (2024-2025), "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF
  (SPY)" (its commission and slippage assumptions only: $0.0035 a share, $0.001 a share of slippage).
- A third-party replication of paper A on five index CFDs: https://www.mql5.com/en/blogs/post/776235.
- FINRA Regulatory Notice 26-10 (the pattern-day-trader rule replaced): https://www.finra.org/rules-guidance/notices/26-10;
  King & Spalding's summary: https://www.kslaw.com/insights/articles/finra-adopts-sweeping-changes-to-margin-requirements-for-day-trading.
- Binance futures fees (VIP 0: 0.02% maker, 0.05% taker): https://www.binance.com/support/faq/360033544231 and
  third-party fee guides; the official table was not opened.

Data (all public, no account, no key):
- US ETF minute bars 2007 - Mar 2026: https://huggingface.co/datasets/mito0o852/OHLCV-1m (Finnhub-sourced, all US
  tickers, monthly parquet; only SPY/QQQ/QQQQ row groups were read by range requests, ~6.5 GB transferred).
- QQQ cross-check 2014 - Jan 2024: https://huggingface.co/datasets/Maxim37/timeseries-1m-QQQ-10y.
- SPY/QQQ Apr - Nov 2026: Dukascopy's free candles, `https://datafeed.dukascopy.com/datafeed/SPYUSUSD/...` (bid side).
- BTC and SOL: https://data.binance.vision/ (USD-M perpetual 1-minute klines and funding history).
- VIX: https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv.

Tried and not used: Stooq (asks the browser to solve a JavaScript check), Kaggle (needs a login), Polygon, Alpaca,
Alpha Vantage, Tiingo (need a key), the S&P 500 cash index on Hugging Face (its 9:30 value is partly yesterday's close).

### What a free account would add


Nothing essential for SPY/QQQ: the free public files covered 2007-2026. A free Alpaca or Polygon account would add
official consolidated (SIP) bars for the last few months instead of Dukascopy's CFD quotes, the opening and closing
auction prints, and quotes (real spreads at 9:35). It would not change the answer unless the edge is within ~1 bp.

## Files and how to rerun

- `PLAN.md`: the plan (commit e0a67aa, before any return) and its amendments.
- `fetch_finnhub.py` + `httprange.py` (SPY/QQQ minute bars by range requests), `fetch_dukascopy.py`,
  `fetch_binance.py`; `build.py` (minute matrices and day features); `crosscheck.py`; `orb.py` (stages `train`,
  `holdout`, `srccheck`, `posthoc`, `buyhold`); `stocks.py` + `stocks_run.sh` (stage 2); `report.py` (the tables).
- Results: `results_train.json`, `filters_frozen.json`, `results.json` (holdout and second reading),
  `results_source.json`, `results_posthoc.json`, `results_buyhold.json`, `stocks_results.json`, `crosscheck.json`,
  `calendar.json`. No per-trade files are kept; the scripts rebuild them.

Rerun (about 2 hours, mostly downloads; raw files stay in a scratch folder, each source in its own folder):

    S=<scratch>; H=research/quant/round5/orb; PY="/home/user/ClaudeBot/.venv/bin/python -I"
    $PY $H/fetch_finnhub.py --out $S/dl_ohlcv1m --tickers SPY,QQQ --start 2007-01 --end 2026-03
    $PY $H/fetch_finnhub.py --out $S/dl_qqqq --tickers QQQQ --start 2007-01 --end 2011-03 && cp $S/dl_qqqq/QQQQ_* $S/dl_ohlcv1m/
    $PY $H/fetch_dukascopy.py --out $S/dl_dukascopy --start 2026-02-15 --end 2026-11-27 --sides BID
    $PY $H/fetch_binance.py --out $S/dl_binance --start 2019-09 --end 2026-10 --daily-to 2026-11-28
    curl -L -o $S/dl_vix/VIX_History.csv https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv
    curl -L -o $S/dl_maxim37/qqq_1m_10y.parquet \
      https://huggingface.co/datasets/Maxim37/timeseries-1m-QQQ-10y/resolve/main/data/train-00000-of-00001.parquet
    $PY $H/build.py --finnhub $S/dl_ohlcv1m --dukascopy $S/dl_dukascopy --binance $S/dl_binance \
      --vix $S/dl_vix/VIX_History.csv --maxim $S/dl_maxim37/qqq_1m_10y.parquet --out $S/work
    $PY $H/crosscheck.py --finnhub $S/dl_ohlcv1m --dukascopy $S/dl_dukascopy --maxim $S/dl_maxim37/qqq_1m_10y.parquet --out $H/crosscheck.json
    for st in train holdout srccheck posthoc buyhold; do $PY $H/orb.py --work $S/work --stage $st --out $H; done
    bash $H/stocks_run.sh $S 2022-12 2026-03     # stage 2: ~40 monthly files of ~350 MB, one at a time, deleted after
    $PY $H/stocks.py score --trades $S/stocks_trades --out $H/stocks_results.json --start 2024-01-01 --sanity-to 2023-12-31
    $PY $H/report.py $H > tables.md

Note: `orb.py --stage train` overwrites `filters_frozen.json` (it gives the same choices on the same data).
