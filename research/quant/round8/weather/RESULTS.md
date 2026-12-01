# Weather markets vs the free NOAA forecast: results

## The answer

1. **No. Every version lost money, badly.** On the test months (May 16 - Nov 29, 2026), betting where the free
   forecast disagreed with the price lost **23% to 41% of every dollar bet**. The bar was a P below 0.01; the
   P values were 0.88 to 1.00. Nothing came close.
2. **The price was smarter than the forecast.** By 10 am the market's prices predicted the day's high better than
   NOAA's overnight forecast (a score of 0.091 vs 0.120; lower is better). When the two disagreed, the market was
   usually right: the brackets the forecast liked best cost 11 cents and the forecast gave them 34%. They won 7% of
   the time.
3. **The forecast itself was fine.** When it said "22%", it happened 24% of the time. The market simply knew more
   by then (newer model runs, the morning's real temperatures). Betting on the gap meant betting against people who
   knew more.
4. **It was worse than picking at random.** A random bracket bought the same morning lost 18% a bet; the rule lost
   41%. Even the "know-nothing" placebo (the normal temperature for the date) lost less (24%).
5. **In dollars:** $20 bets with the main rule would have used up a $2,000 account by **July 1** (about 6 weeks)
   and lost $11,400 by November. Over the same months SPY was -1%, BTC -24%, SOL -20%, and staking SOL earned about
   +2.7%. The memecoin rule loses about 5% a trade; these bets lost about 41% a bet.

What it means for the owner: these weather markets are not slow or sleepy. The free NOAA forecast that any careful
amateur can download is already in the price, plus fresher information on top. A person using it is not the one
with the edge; they are the one being picked off. This is also betting: prediction-market trading is a form of
gambling, and these results show the house-like players (fast, well-informed traders) win.

Next action for you: none.

## How it was done

- **Question.** Kalshi lists daily "highest temperature in <city>" markets: about six price brackets a day (two
  open-ended tails and four 2-degree brackets), settled on the National Weather Service's daily climate report for
  one weather station. NOAA publishes a free forecast for the same stations (the National Blend of Models, NBM).
  Rule: at a fixed time, turn the latest published forecast into a chance for each bracket; buy the bracket whose
  chance beats its price plus fee by the most, if by more than X points. At most one bet a city a day.
- **Markets.** Kalshi's US daily-high markets in all 24 cities that settle on an NWS station (25 series; Houston
  has two) (NYC Central Park, Chicago Midway,
  Miami, Austin, Los Angeles, Denver, Philadelphia, Houston Hobby, Dallas-Fort Worth, Boston, Newark, Trenton,
  Minneapolis, San Diego, New Orleans, Las Vegas, Oklahoma City, Louisville, San Francisco, San Antonio, Seattle,
  Phoenix, Washington National, Atlanta): 13,046 settled city-days, Aug 2021 - Nov 29, 2026. Check before any price
  was read: in 12,718 of 12,721 city-days the official high fell inside the bracket Kalshi paid out.
- **Prices.** Kalshi's hourly candles carry the real best bid and ask; the price at a moment is the last candle at
  or before it. Bets buy at the ask, as a $20 order, with Kalshi's taker fee: 0.07 x contracts x price x (1 - price),
  rounded up to the cent (the series are listed with this "quadratic" fee, multiplier 1). Bought only between 5 and
  95 cents.
- **Forecast, as issued.** NBM text guidance from the Iowa Environmental Mesonet's archive: the daytime maximum
  from the 07 UTC run (06 UTC after the cycles moved in May 2026) for a 10 am decision, and the 19 UTC (18 UTC) run
  of the day before for a 6 pm decision. Each run is used only once at least 3 hours old. Its errors against the
  official reports were fit on May 2023 - May 2026 (before the split), by station, lead time and season. In that
  window the real high fell inside the forecast's middle 50% range 56% of the time and its middle 90% range 93%; in
  the test months 54% and 91%, so the forecast stayed honest.
- **Placebo.** The same rule with a forecast that knows nothing about the day: the NWS normal high for the date and
  the usual spread around it.
- **Split.** Fit on dates up to May 15, 2026 (a random 1,000 city-days, to choose X), test on every city-day May 16 -
  Nov 29, 2026 (4,348 city-days, 26,088 brackets), scored once.
- **Bar (5 tests, so 0.05 / 5 = 0.01).** Net return per dollar above 0; a bootstrap over weeks with P below 0.01;
  beating two random-bracket nulls (a random bracket of the same city-day; a random bracket at the same price) in
  all but under 1% of 2,000 random portfolios; at least 50 bets. P = the share of resampled histories that lose.

## Results (test months, scored once)

| Test | What | X (fit) | Bets | Bets a week | Won | Avg price | Forecast said | Net per $1 | P | Random same-day bracket | Random same-price bracket | Worst week ($20 bets) | Passes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | Kalshi, 24 cities, 10 am | 0.15 | 1,302 | 46 | 7.0% | 11.1c | 34% | **-41.4%** | 1.00 | -18.0% (rule worse than 100%) | -27.0% (rule worse than 97%) | -$1,153 | no |
| T2 | Kalshi, 24 cities, 6 pm the day before | 0.10 | 2,102 | 74 | 9.0% | 12.8c | 32% | **-36.9%** | 1.00 | -16.8% | -28.0% | -$1,481 | no |
| T3 | Kalshi, top 3 by volume (NYC, LA, Chicago), 10 am | 0.10 | 291 | 10 | 9.6% | 12.1c | 33% | **-30.9%** | 0.98 | -16.4% | -26.3% | -$296 | no |
| T4 | Kalshi, 24 cities, 10 am, X fixed at 5 points | 0.05 | 2,957 | 105 | 9.7% | 13.2c | 29% | **-29.7%** | 1.00 | -15.3% | -24.6% | -$1,640 | no |
| T5 | Polymarket, 10 US cities, 10 am (sample) | 0.05 | 152 | 5 | 14.5% | 16.3c | 30% | **-22.9%** | 0.88 | -14.0% | -18.9% | -$141 | no |
| placebo | Kalshi, normal-temperature "forecast", 10 am | 0.00 | 2,422 | 86 | 11.4% | 12.5c | 33% | -24.1% | 1.00 | -16.8% | -25.6% | -$1,268 | no |

"Random ..." columns: the average return of 2,000 random portfolios, and the share of them that did at least as
well as the rule (the uncentred position). Without fees the rules still lost 22% to 38% (T1 -37.7%). The other X
values (0 to 20 points) all lost too: T1 from -29% to -43%, T2 from -31% to -44%, T5 from -8% to -35%
(TABLES.md).

**The fit sample looked tempting and did not hold.** On the 1,000 fit city-days, T2 at X = 10 points made +26.7% a
bet (P 0.04) and T1 at 15 points +10.4%. On the test months the same choices lost 37% and 41%. The fit bets were few
(239-305) and the best X was picked from six, which is how flukes look.

### How well-calibrated were the prices? (Kalshi, test months, every bracket, 10 am)

| Market price (mid) | Brackets | Avg price | Actually won | What the forecast said |
|---|---|---|---|---|
| 0-5c | 12,839 | 1.3c | 0.9% | 7.8% |
| 5-15c | 3,555 | 9.0c | 7.8% | 17.9% |
| 15-30c | 2,979 | 22.2c | 21.0% | 23.6% |
| 30-50c | 3,791 | 40.0c | 38.3% | 27.2% |
| 50-70c | 2,348 | 58.5c | 59.5% | 33.0% |
| 70-85c | 412 | 75.3c | 78.9% | 35.8% |
| 85-100c | 164 | 92.7c | 93.9% | 32.0% |

| Forecast chance | Brackets | Avg | Actually won | Market price (mid) |
|---|---|---|---|---|
| 0-5% | 7,122 | 2.1% | 2.1% | 3.0c |
| 5-15% | 6,765 | 9.2% | 8.9% | 9.0c |
| 15-30% | 6,732 | 22.5% | 24.0% | 23.3c |
| 30-50% | 5,163 | 37.4% | 36.4% | 38.9c |
| 50%+ | 162 | 64.6% | 50.0% | 48.5c |

Brier score (lower is better), all 25,944 brackets with a price: market 0.091, forecast 0.120, climatology 0.181.
At 6 pm the evening before: market 0.105, forecast 0.124. The market was sharper than the free forecast even the
evening before. Both are honest on average (the forecast is overconfident only in its rare 50%+ calls); the market is simply
more confident and right more often. The
one bias: cheap brackets are a little overpriced (5-15c brackets won 7.8% vs a 9.0c price), the same long-shot
bias as the earlier prediction-market study; it is smaller than the spread and fee on a 9-cent bracket. On the
Polymarket sample (2,651 brackets): market 0.051, forecast 0.064 (describe.json).

### By city and month (T1, descriptive)

22 of 24 cities lost; Denver (+14%, 59 bets) and San Diego (+9%, 25 bets) made a little, which is what chance alone
gives out of 24. Every month lost: from -27% (November) to -56% (July).

## Capacity: what $700-$2,000 could bet

- In the hour before 10 am, the bracket the rule picked traded a median of **254 contracts** (about $28 at 11
  cents); over its whole life a median of **7,300 contracts**. The top-3 cities trade far more (1,600 in that hour,
  36,000 over the bracket's life).
- The typical gap between bid and ask at 10 am was 2 cents (median; mean 3.9 cents), and the fee came to about 5%
  of the price paid (median).
- A snapshot of today's books (Dec 1, ~05:40 UTC, overnight, when books are thin): a median of 25 contracts
  (about $6) resting at the best ask of brackets priced 5-95 cents; a quarter had under $2. So a $20 order would
  often take more than the best price on offer and pay a cent or two more; $100+ orders on cheap brackets in the
  smaller cities would move the price. Capacity is not the problem: the rule loses at any size.

## Compared with holding (same months, May 16 - Nov 29, 2026, on $2,000)

| Option | Return | In dollars | Worst fall on the way |
|---|---|---|---|
| T1 weather rule, $20 a bet | account gone by July 1 | -$11,409 by November (more than the account) | |
| T4 (fixed 5 points), $20 a bet | gone by June 29 | -$18,590 | |
| SPY (S&P 500 fund) | -1.0% | -$19 | -11.5% |
| BTC | -24.1% | -$483 | -31.9% |
| SOL | -20.0% | -$400 | -43.6% |
| Staking SOL (~5% a year) | about +2.7% | about +$54 | (SOL's price moves on top) |
| Memecoin rule | about -5% a trade | | |

## What it would take in practice (no country assumed)

- An account with a regulated prediction-market exchange (Kalshi) or a crypto-wallet venue (Polymarket). Who may
  use them depends on where you live: some places allow them, some restrict them, and some treat them as gambling.
  Check local rules before anything else.
- About 50 bets a week at 10 am local time in up to 24 cities, each with the forecast and the book checked by hand
  or by script. Fees on these cheap brackets are about 5% of the price, on top of a spread of about 2 cents.
- None of that matters here: the rule loses money. Nothing is proposed to build or paper-trade.

## Honesty

- **Tests:** exactly the 5 planned (T1-T5) plus the placebo; X chosen on the fit sample only and committed before any
  test price was read (commit c694ea1). The test was scored once (Dec 1 ~05:40 UTC).
- **Seen before the plan:** the market listings without prices (tickers, strikes, times, results, volumes), one day
  of forecasts and one year of climate reports (formats), and the shape of the candle replies (no values).
- **Amendments (PLAN.md):** (1) NOAA moved the forecast bulletin's run times in early May 2026; the matching run at
  the same lead time is used (logged before any price was read). (2) The machine restarted mid-download; the
  download resumed where it stopped, nothing changed.
- **After the test:** describe.py (spreads, Polymarket Brier, today's books) and bench.py (holding) are descriptive.

## Limits

- The forecast is the overnight NBM run, the free product an amateur would download. A trader who also uses the
  newest model runs and the morning's live temperatures could do better than this rule, but that is exactly the
  information the market already had at 10 am, and the bots that trade these markets read it faster.
- NOAA changed the forecast's run times (and likely its version) in May 2026, right at the split. The forecast's
  calibration in the test months (54% in its middle half, 91% in its middle 90%) matched the fit window, so this did
  not cause the losses.
- The fit sample was 1,000 of 8,698 fit city-days; prices are the last hourly quote, not a live fill.
- Polymarket (T5): a random 250 test city-days (248 usable); mid prices plus a half-spread measured on today's books
  (0.7c below 10c, 2c from 10-70c, 3.2c above); settles on airport reports (Wunderground/METAR), so its errors were
  fit on hourly airport reports. Its fee (0.01 x p x (1 - p) for weather) was applied to all dates.
- Not tested: selling the overpriced cheap brackets (buying NO). The table hints at a small long-shot bias, smaller
  than the costs; it would need its own pre-registered test, and with hundreds of tries, flukes will pass.

## Sources

| What | Where | Used for |
|---|---|---|
| Kalshi public market data (no key) | https://api.elections.kalshi.com/trade-api/v2 (`/series`, `/historical/markets`, `/markets`, `/historical/markets/{ticker}/candlesticks`, `/series/{s}/events/{e}/candlesticks`, `/markets/{ticker}/orderbook`) | markets, results, hourly bid/ask, volume, today's books |
| Kalshi fee schedule | https://kalshi.com/docs/kalshi-fee-schedule.pdf (taker fee 0.07 x C x P x (1 - P), rounded up); series `fee_type` "quadratic", `fee_multiplier` 1 in `/series` | fees |
| NBM text guidance (NBS), as issued | https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py?model=NBS | the forecast |
| NWS Daily Climate Reports (CLI) | https://mesonet.agron.iastate.edu/json/cli.py | official highs, normal highs |
| Hourly airport reports (METAR) | https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py | Polymarket's settlement-style highs |
| Polymarket events and prices | https://gamma-api.polymarket.com (`/series`, `/events`), https://clob.polymarket.com/prices-history | T5 |
| Polymarket fees | https://docs.polymarket.com/trading/fees (weather taker rate 0.01) | T5 fee |
| SPY, BTC, SOL | https://query1.finance.yahoo.com/v8/finance/chart/SPY, https://data-api.binance.vision/api/v3/klines | holding comparison |
| Earlier study | research/quant/round5/predmarkets/RESULTS.md | the long-shot bias on Kalshi/Polymarket |

## Files and rerun

Folder: `research/quant/round8/weather/`.

- `PLAN.md` (plan, frozen before prices; amendments), `RESULTS.md` (this), `TABLES.md` (all tables, generated).
- `fit_choice.json` (the frozen X values), `results_fit.json`, `results_test.json`, `bets_test.csv` (every test
  bet), `describe.json` (spreads, books, Polymarket Brier), `benchmarks.json` (holding).
- Scripts: `list_kalshi.py`, `list_polymarket.py`, `probe_endpoints.py` (structure only), `fetch_kalshi_quotes.py`,
  `fetch_iem.py`, `fetch_polymarket.py`, `fetch_extras.py`, `common.py`, `score.py`, `report.py`, `describe.py`,
  `bench.py`.

```
P=/home/user/ClaudeBot/.venv/bin/python; R=research/quant/round8/weather; S=<new empty scratch folder>
mkdir $S/klist $S/kquotes $S/iem_cli $S/iem_nbs $S/iem_asos $S/pmlist $S/pmprices $S/pmsnap $S/kbooks $S/bench
$P -I $R/list_kalshi.py --out $S/klist --series KXHIGHNY,KXHIGHCHI,KXHIGHMIA,KXHIGHAUS,KXHIGHLAX,KXHIGHDEN,\
KXHIGHPHIL,KXHIGHHOU,KXHIGHTHOU,KXHIGHTDAL,KXHIGHTBOS,KXHIGHTEWR,KXHIGHTTTN,KXHIGHTMIN,KXHIGHTSAN,KXHIGHTNOLA,\
KXHIGHTLV,KXHIGHTOKC,KXHIGHTSDF,KXHIGHTSFO,KXHIGHTSATX,KXHIGHTSEA,KXHIGHTPHX,KXHIGHTDC,KXHIGHTATL
$P -I $R/list_polymarket.py --out $S/pmlist
$P -I $R/fetch_iem.py --what cli --out $S/iem_cli; $P -I $R/fetch_iem.py --what nbs --out $S/iem_nbs
$P -I $R/fetch_iem.py --what asos --out $S/iem_asos
$P -I $R/fetch_kalshi_quotes.py --list $S/klist --out $S/kquotes --deadline <start + 9 h>   # ~7 h, rerun to resume
$P -I $R/fetch_polymarket.py --what snapshot --out $S/pmsnap
$P -I $R/fetch_polymarket.py --what prices --list $S/pmlist --out $S/pmprices                # ~2 h
$P -I $R/score.py --stage fit --data $S --out $R; $P -I $R/score.py --stage test --data $S --out $R
$P -I $R/fetch_extras.py --what books --out $S/kbooks; $P -I $R/fetch_extras.py --what bench --out $S/bench
$P -I $R/describe.py --data $S --out $R; $P -I $R/bench.py --bench $S/bench --out $R; $P -I $R/report.py --dir $R
```

(SPY came from one direct request to the same Yahoo URL saved as `$S/bench/spy.json`. Today's books and the
Polymarket snapshot change daily, so those two numbers will differ on a rerun.)
