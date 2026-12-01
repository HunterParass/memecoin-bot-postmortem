# Round numbers as support and resistance: results

Study run Dec 1, 2026 (UTC). Plan: PLAN.md (committed before any price was downloaded). Tables: TABLES.md.
Scored period: Jan 1, 2024 - Nov 30, 2026 (2.9 years), read once with choices frozen beforehand.

## The answer

1. **Round numbers did not hold better. They broke slightly more often.** Out of 100 touches, a round number
   ($60,000 BTC, $2,000 ETH, $150 SOL, $600 SPY) turned the price back about 50 times; made-up levels nearby
   about 52 times. All five assets showed the same small gap, the wrong way for the folklore.
2. **Prices did not move faster after crossing a round number.** The move after a cross was the same size as after
   crossing a made-up level (difference -0.02 standard deviations; random levels range -0.04 to +0.04).
3. **"Buy when the price dips to a round number" lost badly.** 3,106 trades: $2,000 became $254 after fees. Even
   with zero fees it lost 28%. It did worse than buying at random times.
4. **"Buy when the price breaks above a round number" also lost.** 2,520 trades: $2,000 became $547. With zero fees
   +11%, still less than T-bills (+14%).
5. **"Buy a new all-time high" was harmless but pointless.** 89 trades: $2,000 became $2,213. Plain T-bills made
   $2,273; holding SPY made $3,101.

**What it means for the owner:** "Round numbers are support and resistance" is a story, not an edge, at least in
BTC, ETH, SOL, SPY and QQQ in 2024-2026. Trading it often (crypto rules fired about once a day per coin) mostly pays
the exchange. Nothing passed any of the five tests.

**Next action for you: none.**

## How it was done

- **Data (public, keyless).** Binance spot 5-minute bars for BTCUSDT and ETHUSDT (Aug 2017 - Nov 30, 2026) and
  SOLUSDT (Aug 2020 - Nov 30, 2026), SHA-256-checked; Nasdaq daily open/high/low/close for SPY and QQQ
  (Nov 30, 2016 - Nov 30, 2026; no keyless intraday history); US Treasury daily bill rates (4-week). All data checks
  passed (amendment 5: 241 BTC/ETH bars from Feb 2018 start 3 minutes off the 5-minute grid; kept).
- **Levels.** Round: multiples of 1,000 (BTC), 100 (ETH), 10 (SOL, SPY, QQQ); the coarse grid (10,000 / 1,000 / 100)
  is shown too. Osler's null: the same grid shifted by a fixed fraction of the spacing (six shifts, e.g. BTC
  61,163 or 61,409), plus 200 randomly shifted grids as a placebo.
- **Touch, bounce, cross** (PLAN.md section 3). X = kappa x the asset's daily volatility (last 30 days). A level is
  "armed" once a close is X away; a touch is the first bar that reaches within X/10 of it. Bounce = a close X back on
  the approach side comes first; cross = a close X beyond comes first. Speed = the move in the crossing direction
  after the first close past the level, in standard deviations of a move of that length.
- **Rules (long only, spot, one position per asset).** R1 buy a round-level support touch; R2 buy an upward round
  cross; R3 buy an upward cross of the all-time high. Exit at +X, -X or after 3 days (crypto) / 10 trading days
  (ETFs). Costs: crypto 0.10% fee + 0.05% slippage a side; ETFs 0.02% a side. Portfolio: $400 per asset, idle money
  in T-bills.
- **Split.** Fit 2018-2023 (ETF T1/T2 from 2017); scored 2024 - Nov 2026, once. The fit only chose kappa (and T2's
  horizon). For T1, T3 and T4 every candidate scored below zero in the fit, so the plan's default (0.5) was used;
  T2 got kappa 1.0 and 15 minutes; T5 kappa 0.5.
- **Bar** (k = 5, each at P < 0.01, one-sided): statistic above 0, block-bootstrap P < 0.01 (20-day blocks,
  10,000 resamples), placebo position <= 0.05 among 200 random level grids; for the rules also a gain over T-bills
  at P < 0.01. Self-test on synthetic prices first (selftest.json): code matched plain loops exactly; 40 random-walk
  histories gave 0 (T1) and 3 (T2) false alarms at 5%; a planted round-number effect was found (z 4.8).

## Results

### The five tests (scored period)

| Test | Result | Bootstrap P | Uncentred share <= 0 | Placebo position | Events / trades | Pass |
|---|---|---|---|---|---|---|
| T1 bounce: round - non-round | -2.19 points | 0.9985 | 1.000 | 1.000 (worst of 200) | 8,034 touches | No |
| T2 speed after a cross | -0.018 sd | 0.73 | 0.72 | 0.62 | 3,502 crosses | No |
| T3 R1 fade the touch: vs T-bills | -73.7% a year | 1.00 | 1.00 | | 3,106 | No |
| T3 R1: round - non-round levels | -16.4% a year | 0.995 | 0.997 | 1.000 | | |
| T4 R2 follow the cross: vs T-bills | -48.0% a year | 1.00 | 1.00 | | 2,520 | No |
| T4 R2: round - non-round levels | -1.3% a year | 0.59 | 0.60 | 0.58 | | |
| T5 R3 ATH breakout: vs T-bills | -0.9% a year | 0.83 | 0.83 | | 89 | No |
| T5 R3: ATH - levels below the ATH | +1.1% a year | 0.10 | 0.11 | 0.13 | | |

"Uncentred share <= 0" = the share of bootstrap resamples in which the round level did no better than the null.

### Bounce rates (scored, kappa 0.5)

| Asset | Round touches | Round held | Made-up levels held | 200 random grids held | Coarse round held (touches) |
|---|---|---|---|---|---|
| BTC | 4,042 | 54.3% | 55.5% | 55.4% | 53.5% (384) |
| ETH | 1,885 | 52.8% | 55.6% | 55.6% | 45.2% (169) |
| SOL | 1,397 | 54.3% | 56.5% | 56.3% | 49.3% (138) |
| SPY | 326 | 44.6% | 47.8% | 47.2% | 51.7% (29) |
| QQQ | 407 | 44.9% | 46.5% | 46.4% | 53.2% (47) |

The rates sit near 50-55% for every kind of level because of how a touch is defined (the race starts just short of
the level); only the gap between round and made-up levels matters. In the fit period (2018-2023) the gap was -0.9
points (crypto lower, ETFs slightly higher). Read the other way, the scored gap would be significant (z -3.1, below
all 200 random grids), but the plan tested only "round numbers hold better", so this is a hint, not a finding, and
2 points is far too small to trade after costs (see R1).

### Speed after a cross (scored, kappa 1.0)

Mean move in the crossing direction, in standard deviations of a move of that length (negative = it fell back):

| Asset | Horizon | Round crosses | Round | Made-up levels | Random grids |
|---|---|---|---|---|---|
| BTC | 15 min | 1,720 | -0.37 | -0.28 | -0.29 |
| ETH | 15 min | 826 | -0.07 | -0.02 | 0.00 |
| SOL | 15 min | 548 | -0.26 | -0.30 | -0.32 |
| SPY | 1 day | 179 | -0.18 | -0.21 | -0.22 |
| QQQ | 1 day | 229 | -0.18 | -0.16 | -0.17 |

After any level cross the price tended to slip back a little (short-term reversal), round or not. The unsigned size
of the move was the same at round and made-up levels (BTC 15 min: 2.01 vs 2.01). More horizons: TABLES.md.

### The rules in dollars ($2,000, $400 per asset, Jan 2024 - Nov 2026, costs included)

| Rule or holding | $2,000 became | Total | Sharpe | Worst drop | Trades |
|---|---|---|---|---|---|
| R1 buy the dip to a round number | $254 | -87% | -4.46 | -88% | 3,106 |
| R1 with no costs at all | $1,440 | -28% | | | |
| R2 buy the break above a round number | $547 | -73% | -3.78 | -73% | 2,520 |
| R2 with no costs at all | $2,226 | +11% | | | |
| R3 buy a new all-time high | $2,213 | +11% | -0.61 | -2% | 89 |
| Same rules at made-up levels (R1 / R2 / R3) | $414 / $572 / $2,145 | | | | |
| Random entry times, same exits (R1 / R2 / R3 median) | $530 / $704 / $2,230 | | | | |
| T-bills | $2,273 | +14% | | 0% | |
| Hold BTC | $2,804 | +40% | 0.39 | -53% | |
| Hold SOL / with ~5% staking | $1,414 / about $1,630 | -29% / about -18% | 0.18 | -76% | |
| Hold SPY / with dividends | $3,101 / about $3,220 | +55% / about +61% | 0.74 | -19% | |
| Hold all five (equal weight) | $2,671 | +34% | 0.34 | -43% | |
| Memecoin rule (about -5% a trade) | about $720 after 20 trades | | | | |

Per trade (net): R1 lost 0.34% (BTC), 0.37% (ETH), 0.46% (SOL), about 0% on SPY and +0.13% on QQQ; trades lasted
about 3 hours in crypto. The crypto rules fired 500-1,400 times per coin in 2.9 years, so a 0.30% round-trip cost
did most of the damage. The only non-losing pieces were the SPY/QQQ sleeves (R1: +8% and +28%; R3: +18% and +14%),
all well below simply holding SPY (+55%) or QQQ (+64%).

## What it would take in practice with $700-$2,000

Nothing worth doing. To run R1 or R2 on crypto you would need alerts on every round number and about one trade a day
per coin; at Binance's regular fees that cost more than the rules made, even before tax. With the BNB discount and
tighter fills (0.095% a side) R1 still lost 76% and R2 55% (TABLES.md). On SPY/QQQ the rules trade about once every
1-2 weeks; their sleeves made +8% to +28% (T-bill interest included), far below holding's +55-64%. Holding SPY, or T-bills for money that must not drop,
beat every rule here.

## Honesty and limits

- One scored period (Jan 2024 - Nov 2026): BTC rose to $126,000 and fell back to $59,600; ETH and SOL ended lower.
  A different 3 years could look different, but the fit period (2018-2023) told the same story.
- SPY/QQQ use daily bars, so intraday touches and bounces are invisible; their samples are small (326 and 407
  round touches).
- Fills are at 5-minute (crypto) or daily (ETF) closes, with an assumed 0.05% slippage; resting limit orders at the
  level (maker fees) and short selling (fading resistance) were not tested.
- USDT prices are read as dollars.
- The tests were one-sided ("round numbers help"). The opposite gap in T1 is reported but was not a planned test.
- The fit picked nothing for T1, T3 and T4 (every candidate scored below zero), so they ran on the plan's defaults.
- Amendments (PLAN.md): 1-4 before any price was read (T2's unit, the fit portfolio's start, the self-test's planted
  effect, a header time); 5 after the data check (the off-grid February 2018 bars, kept).
- About 90 earlier studies found little that beats holding; this one is another honest "no".

## Sources

- Binance public data archive (spot 5-minute klines): https://data.binance.vision/ (format:
  https://github.com/binance/binance-public-data)
- Nasdaq public API, daily history: https://api.nasdaq.com/api/quote/SPY/historical?assetclass=etf&fromdate=2000-01-01&limit=9999&todate=2026-12-01 (and QQQ)
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates
- Binance spot fees: https://www.binance.com/en/fee/schedule
- Osler, C. (2000), "Support for Resistance: Technical Analysis and Intraday Exchange Rates", FRBNY Economic Policy
  Review 6(2): https://www.newyorkfed.org/research/epr
- Osler, C. (2003), "Currency Orders and Exchange Rate Dynamics: An Explanation for the Predictive Success of
  Technical Analysis", Journal of Finance 58(5): https://onlinelibrary.wiley.com/journal/15406261
- Background only (not re-read here): Donaldson and Kim (1993), "Price Barriers in the Dow Jones Industrial
  Average", JFQA 28(3); Urquhart (2017), "Price clustering in Bitcoin", Economics Letters.

## Files and rerun

In `research/quant/round9/roundnum/`: PLAN.md, RESULTS.md, TABLES.md; common.py (constants), fetch.py (downloads),
prepare.py (bars, volatility, checks.json), engine.py (events, races, trades, bootstrap), study.py (statistics),
selftest.py (selftest.json), fit.py (fit_results.json, frozen.json), score.py (results.json; `--dry` = a code check
on 2022-2023 only, results_dry.json), report.py (TABLES.md). Raw downloads (about 125 MB) are not kept.

```
export R9_SCRATCH=<an empty scratch folder>; PY=<the repository's .venv/bin/python>
cd research/quant/round9/roundnum
$PY -I fetch.py binance; $PY -I fetch.py nasdaq; $PY -I fetch.py treasury   # about 15 minutes
nice -n 10 $PY -I prepare.py && nice -n 10 $PY -I selftest.py 40
nice -n 10 $PY -I fit.py          # rewrites frozen.json (new timestamp); compare with git
nice -n 10 $PY -I score.py && $PY -I report.py      # about 4 minutes
```

A rerun downloads data up to its own day, so the numbers will move a little and the scored years won't be fresh.
