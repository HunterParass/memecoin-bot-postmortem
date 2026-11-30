# The first 5-minute candle of the US open: the plan, fixed before any return was computed (Nov 30, 2026)

The owner: "a common day trading strat is to look into the first 5 minute candle of the US open and somehow people
can predict the pattern of the market from that", with our own filters on top. The question: does the first 5-minute
candle after 9:30 New York time predict the rest of the day well enough to trade after costs, on years the rules were
not tuned on?

Written before any return, any first-candle-vs-day agreement or any strategy result was computed on any data.
Nothing below changes once scoring starts; anything added later goes in the amendments table at the end with the
reason and whether it came before or after a result was seen.

What had been looked at when this was written (mechanism only): which sources answer and their date spans; bar
counts per day (390 regular bars, all six bars 9:30-9:35 present) and timestamps in two monthly SPY/QQQ files; one
Dukascopy day decoded (390 bid bars, 9:30-15:59 ET). No price change over any span was computed.

## 1. The published rules (cited, then tested as written)

**A. Zarattini & Aziz, "Can Day Trading Really Be Profitable?"** (first published Apr 10, 2023; SSRN 4416622;
PDF read at https://wealth-lab.com/api/discussion/download/pdf/6590-ORB-Strategy-pdf). Instrument QQQ (and TQQQ).
Rules (their Table 1): the first 5-minute candle 9:30-9:35 ET; if it closed up, buy at the open of the second
5-minute candle (9:35); if down, sell short there; no trade on a doji (open ~ close). Stop at the first candle's low
(long) or high (short); the distance entry-to-stop is 1R. Profit target 10R, else exit at the close. Sizing: shares =
int(min(0.01 x A / R$, 4 x A / P)): 1% of the account at risk, at most 4x leverage. Commission $0.0005 a share,
no slippage. $25,000 start, Jan 1 2016 - Feb 17 2023, data from Interactive Brokers.
Claimed: $25,000 -> $192,806 (+675%, 31% a year, Sharpe 1.12, alpha 33% a year), 1,795 trades (51% long), win rate
24%, average +0.13R a trade; without the 4x cap +1,630%; on TQQQ +1,484% (46% a year, Sharpe 1.18, +0.18R). Their
"further investigation" (chosen after a grid search over stops and targets): a stop at 5% of the 14-day ATR, no
target, exit at the close: TQQQ +9,350% (no slippage; they warn this may be unrealistic).

**B. Zarattini, Barbon & Aziz, "A Profitable Day Trading Strategy For The U.S. Equity Market"** (Feb 16, 2024;
SSRN 4729284; Swiss Finance Institute RP 24-98; PDF read at the University of St.Gallen repository,
https://www.alexandria.unisg.ch/server/api/core/bitstreams/3c2989c4-688d-4d78-8a71-f02690990d51/content).
All US stocks 2016-2023 (CRSP + IQFeed, unadjusted). A stock is eligible on day t if its opening price > $5, its
average daily volume over the previous 14 days >= 1,000,000 shares and its 14-day ATR > $0.50. Relative volume = the
first 5 minutes' volume / the average first-5-minute volume of the previous 14 days. "Stocks in play": relative volume
>= 100%, the top 20 by relative volume. Direction from the first 5-minute candle (doji: no order); a stop order to
enter at the 5-minute high (bullish candle) or low (bearish); a stop loss 10% of the ATR from the fill; exit at the
close (4:00 pm). 1% risk a position, 4x leverage cap, $0.0035 a share, $25,000 start.
Claimed: all eligible stocks +29% over 8 years (3.2% a year, Sharpe 0.48, hit 41.4%); stocks in play +1,637% (41.6% a
year, Sharpe 2.81, hit 48.4%, max drawdown 12%, alpha 35.8%); S&P 500 +198%.

Context, not tested: a third-party replication on five index CFDs (https://www.mql5.com/en/blogs/post/776235,
2015 - Jun 2026) reproduced paper A's gross edge (Nasdaq +0.131R, hit 23%) but found net about zero after CFD
spreads (Nasdaq +0.002R; S&P -0.081R). The same authors' SPY "noise boundary" momentum paper (May 2024) is a
different strategy and is out of scope.

## 2. Data (public, keyless)

- **SPY and QQQ, 1-minute, Jan 2007 - Mar 2026:** Hugging Face `mito0o852/OHLCV-1m` (all US tickers, sourced from
  Finnhub, monthly parquet files, timestamps UTC, unadjusted, 4:00-20:00 ET). Only the SPY/QQQ row groups are read by
  HTTP range requests. QQQ traded as QQQQ until Mar 23, 2011: QQQQ is used before that.
- **SPY and QQQ, Apr 1 - Nov 27, 2026:** Dukascopy's free 1-minute bid and ask candles for its SPY and QQQ CFDs
  (`datafeed.dukascopy.com`, 2017 on), mid = (bid + ask) / 2; its volume is Dukascopy's own. Fetched from Feb 15, 2026
  so the 14-day look-backs and the overlap check sit inside one source.
- **BTC and SOL:** Binance USD-M perpetuals BTCUSDT and SOLUSDT, 1-minute klines and funding history from
  `data.binance.vision` (monthly files to Oct 2026, daily files Nov 1-28). BTC from Sep 2019, SOL from Sep 2020.
- **VIX:** CBOE's daily history, `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv`.
- **Cross-checks (prices only, never strategy results):** Hugging Face `Maxim37/timeseries-1m-QQQ-10y` (QQQ
  2014-01-02 - 2024-01-10, New York time, dividend-adjusted, so compared in percent moves) against Finnhub; Dukascopy
  against Finnhub on Feb 15 - Mar 31, 2026 and on 40 random weekdays 2017-2026. Measured: first-candle sign agreement,
  and the absolute difference in bps of the 9:30 open, the first candle's high and low, the 9:35 open and the close
  (each source's own levels; for the adjusted file, the percent move 9:30 -> each point).
- **Acceptance (fixed now):** Dukascopy fills the Apr - Nov 2026 tail if, on the overlap days, the first-candle sign
  agrees on >= 95% of days and the median difference of the 9:35 open is <= 2 bps. Otherwise the SPY/QQQ holdout ends
  Mar 31, 2026 and the tail is shown apart. Finnhub stays the primary source for anything earlier.

Not used: Stooq (a JavaScript browser check), Kaggle (login), Polygon/Alpaca/Alpha Vantage (keys). The S&P 500 cash
index file on Hugging Face is not used: an index's 9:30 value is partly the previous close (stocks open late), which
fakes a first-candle move in the gap's direction.

## 3. Definitions

- **Day:** a NYSE full trading day. Half days are dropped: SPY's volume 13:00-15:59 ET < 15% of its 9:30-12:59 volume.
  A day is kept for an instrument if it has the 9:30 and 9:35 bars, >= 4 of the five bars 9:30-9:34 and >= 370 of
  390 regular bars. Crypto uses the same days (from the SPY calendar), at the same New York times.
- **First candle:** the 1-minute bars 9:30-9:34 ET: O = the 9:30 open, H = max high, L = min low, C = the 9:34
  close, V = summed volume. Up if C > O, down if C < O, doji if equal (ETFs: prices rounded to the cent; crypto:
  exact). Doji days: no trade.
- **Entry:** the 9:35 bar's open. **Close:** the 15:59 bar's close (stands for the 4:00 pm close).
- **Rest of the day:** close / 9:35 open - 1.
- **Gap:** the 9:30 open / the previous kept day's close - 1.
- **ATR14:** the simple mean of the previous 14 days' true range (ETFs: regular-session daily bars; crypto: UTC
  calendar days, the 14 completed before the current day). **VIX:** the previous trading day's close.
- **Relative volume:** V / the mean V of the previous 14 kept days (within one source).
- **Fills on 1-minute bars:** a stop fills at the stop, or at the bar's open if the bar opens beyond it; a target
  fills at the target (or the better open); if one bar touches both, the stop comes first. Else exit at the close.
- **Bad ticks:** a regular bar whose high (low) is more than 2% above (below) both the previous close and the next
  open has its high (low) cut to max (min) of its open, close and the previous close. Counted and reported.

## 4. Strategies (every variant counted in k)

On each of SPY, QQQ, BTC, SOL:
- **P1 (paper A as written):** direction of the first candle, entry 9:35 open, stop at the first candle's low/high,
  target 10R, else the close. A day with R <= 0 (the 9:35 open already past the stop) is not traded.
- **P2 (paper A, close only):** P1 without the target.
- **P3 (paper A's best variant):** P1's entry and direction, stop 5% of ATR14 from the entry, no target, the close.

Stage 2, run only if the data can be pulled gently in this session (about 10-14 GB through range requests, one month
at a time, deleted after use): **S1 (paper B as written)** and **S0 (paper B's base: every eligible stock)** on all
tickers in `mito0o852/OHLCV-1m`, Jan 2024 - Mar 2026 (after paper B's sample), with 2023 as an in-sample sanity year
if time allows (not a test). Tickers of 5+ letters ending in F or Y (OTC foreign shares) are excluded; the paper's
exchange-listed universe can't be rebuilt exactly. Entry by a stop order at the 5-minute high/low from 9:35 on
(filled at the level or the bar's open if it opens beyond); stop 10% of ATR14 from the fill; exit at the close.

## 5. Costs (fixed now)

- **SPY/QQQ:** $0.0035 a share a side (Interactive Brokers' tiered entry rate, paper B) plus 1 bp a side for spread
  and slippage on entries, targets and the close; stop exits 2 bps. Shorting: SPY/QQQ are easy to borrow and a short
  closed the same day pays no borrow fee: 0. Sensitivity: the paper's (A: $0.0005 a share, no slippage) and double ours.
- **Stocks (stage 2):** $0.0035 a share plus 5 bps a side (stop exits 10 bps); borrow 0 for same-day shorts (locate
  limits and the SEC's short-sale restriction after a 10% drop are not modelled: they can only make it worse).
- **Crypto:** Binance USD-M taker 0.05% a side (VIP 0) plus slippage 1 bp a side for BTC and 2 bps for SOL; stop exits
  1 bp more; funding: each funding payment between entry and exit at the recorded rate (longs pay a positive rate,
  shorts receive it).
- **Small accounts (reported, not tested):** a $0.35 minimum a commission at Interactive Brokers' tiered rate, which
  on $700 is 5 bps a side.

## 6. Nulls

- **N1, random direction:** the same days, entry and exit rules as the strategy tested, the stop at the same distance
  from the entry (the same R in percent) and the same target rule (10R for P1, none for P2/P3), but the direction is
  a fair coin each day. 20,000 draws; P = the share with a mean at least the rule's.
- **N2, buy-and-hold the same hours:** long at 9:35, out at the close, every kept day, the same costs (one round
  trip). Also shown: plain buy-and-hold (overnight included) for each year.

## 7. Time split and the bar

- **Holdout (scored once):** Dec 1, 2024 - Nov 27, 2026 (the last 2 years), for every instrument. **Training:** all
  earlier days (SPY/QQQ from Jan 2007, BTC from Sep 2019, SOL from Sep 2020).
- **Second reading for the published rules:** all days outside the papers' own samples (paper A for P1-P3 on
  SPY/QQQ: Jan 1 2016 - Feb 17 2023 excluded; crypto: all days; plain prediction: all days). More days, so more power.
- **Tests (k):** plain prediction 4 instruments x 2 readings = 8; P1-P3 x 4 instruments x 2 readings = 24; filters
  5 x 4 instruments (holdout only) = 20; stage 2: S1, S0 (post-sample only) = 2. **k = 54; the bar is P < 0.05/54 =
  0.00093.** If stage 2 is not run, k stays 54 (the bar is not loosened).
- **A rule passes** if, on that reading: the mean net return a trade > 0 at P < 0.00093 (20,000 bootstrap resamples
  of days), it beats N1 at P < 0.00093, and its mean without the top 1% of trades is > 0. A plain-prediction test
  passes if the first candle's sign agrees with the rest of the day's sign more often than the shuffled-days chance
  level (20,000 permutations) at P < 0.00093.
- **A filter helps** if the filtered P1 passes on the holdout and its holdout mean beats random subsets of the same
  size of the holdout's unfiltered P1 trades at P < 0.00093 (20,000 draws).
- **Power (an estimate before any data, from typical moves):** a QQQ trade's net return has a spread of roughly 0.6%;
  over ~480 holdout days the standard error is ~2.7 bps, so the holdout can only confirm an edge of ~10 bps a trade or
  more. Paper A's +0.13R at a typical R of ~0.25% is ~3 bps. The holdout alone is therefore unlikely to confirm an
  edge of the published size; the second reading (~3,000 SPY/QQQ days) can confirm ~4-5 bps. Both are reported, and
  "not proven" is said plainly when that's the result.

## 8. Our filters (five, fixed now; applied to P1 only)

Each is fitted on the training days of each instrument separately. For F1, F2, F4, F5: the training distribution's
terciles give four options: keep the low third, the high third, the low two-thirds or the high two-thirds; the option
with the best training mean net return a trade is frozen (ties: the larger set). F3: keep the weekdays whose training
mean net is > 0 (if none, the best one).
- **F1, candle size:** the first candle's high-low range / ATR14.
- **F2, the gap:** the gap in the trade's direction (gap x direction: > 0 when the candle continued the gap).
- **F3, day of week.**
- **F4, VIX:** the previous day's VIX close.
- **F5, volume:** the first candle's relative volume.
The frozen choices are written to a file and committed before the holdout is scored.

## 9. What is measured and reported

Per strategy and reading, at 1x (no leverage: a trade's notional = the account): trades, mean, median, mean without
the top 1%, win rate, average win and average loss, the worst drawdown (cumulative, non-compounded), each year's sum
and mean, long and short apart; in R units too (to compare with the papers). The plain prediction: agreement rate, the
chance level, and the rest-of-day move after up and after down candles (bps).
- **Replication check:** paper A's rules, costs and sizing on QQQ, Jan 1 2016 - Feb 17 2023: total return, trades,
  win rate, average R, against their 675% / 1,795 / 24% / 0.13R; also uncapped and with a 3x QQQ (TQQQ-like) leg.
- **After publication:** P1 on SPY/QQQ before paper A's sample (2007-2015), in it (2016 - Feb 17 2023) and after
  it was published (Apr 10 2023 - Nov 2026), with 95% intervals (descriptive, not in k).
- **Leverage as in the papers:** 1% risk, 4x cap, and the TQQQ-like 3x leg: equity curve, worst day, worst drawdown,
  described in plain words.
- **A beginner with $700-$2,000:** dollars a year at 1x, with commission-free and $0.35-minimum costs; long-only for
  an account that can't short; what the US rules say today (the pattern-day-trader rule) and that other countries
  differ (described, no country assumed).
- **The comparison:** next to the memecoin rule (about -5% a trade) and staking (~5% a year).
- **If anything passes:** a paper-test sketch (what to record, how long, the bar). Proposal only.

## Amendments

| Date | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30 | Dukascopy: bid candles only, not the bid/ask mid (13 early cross-check days have both). | Dukascopy rate-limits to about one file every 12-25 s; bid and ask for every day would take ~5 h. A trade's entry and exit are both on the bid, so only the half-spread is lost; costs are modelled separately. | Yes: no Dukascopy price was compared or used. |
| Nov 30 | Half days: the exchange's early closes (July 3, the day after Thanksgiving, Dec 24, whenever they are sessions) are dropped as well as days flagged by the volume rule. | The volume rule found 13 of the 42 early closes (after-hours trading on those afternoons is 15-46% of the morning's volume); a kept half day would have used a post-market price as "the close". | Yes: found while building the day table; no return computed. |
| Nov 30 | Added (descriptive, not in k): P1 on the second QQQ file (Maxim37) next to Finnhub on the same days of paper A's window. | The cross-check found the two sources' first-candle high/low ~3 bps apart (Finnhub's range narrower, matching Dukascopy's quotes), and R depends on that range. | Yes for the holdout (training days only); added after the training results were seen. |
| Nov 30 | Crypto funding for Nov 1-25, 2026 is missing (Binance publishes the month's funding file after the month ends); those 18 days carry no funding. | A data gap, ~0.01% a day. | Yes. |
| Nov 30 | Stage 2 scorer: run first on 2023 alone (paper B's own last year, the planned sanity year) to debug it; then cost-sensitivity means added (the paper's commission-only costs, half and double our slippage), not tests. | Debugging; and for stocks the slippage assumption decides the result. | Yes for the 2024 - Mar 2026 test period (not scored until pass 1 finished); after the 2023 sanity numbers were seen. |
| Nov 30 | Stage 2 details the plan didn't fix: a ticker-day needs a 9:30 bar (its opening price); a stop-loss in the entry minute counts only if that minute closed beyond the stop (the order of high and low inside a minute is unknown); the random-direction null for stocks enters the other way by the other side's stop order (a buy stop at the 5-minute high, a sell stop at the low). | Needed to write the code. | Yes: one look-back month (Dec 2023, inside paper B's own sample) was run to test the code; no result was aggregated or read. |
