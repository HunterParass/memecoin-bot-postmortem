# Exchange trading bots vs just holding: the plan, fixed before any return was computed (Nov 30, 2026)

The question: do the trading bots that crypto exchanges sell to beginners (grid, infinity grid, DCA "safety order"
bot, recurring buy, buy the dip) beat simply holding, or a plain 50/50 coin/USDT mix, after fees, on BTC, ETH and
SOL? And the classic beginner question: put money in all at once, or spread it out (DCA vs lump sum)?

Written before any price file was downloaded. Nothing below changes once scoring starts; anything changed later goes
in the Amendments table at the end with the time (UTC) and "before any of its data was read?".

What had been looked at when this was written: the exchanges' help pages (section 1). No price data of any kind.

## 1. The bots as the exchanges document them (cited)

- **Spot grid (Binance).** Orders at fixed price lines between a lower and an upper price; "In Arithmetic mode, each
  grid has an equal price difference. In Geometric mode, each grid has an equal price difference ratio." At the
  start the bot buys at market the coin needed for the sell orders above the price. A filled buy places a sell one
  line up, a filled sell places a buy one line down. "The system will no longer execute orders when the market price
  falls below the Lower Price" / "exceeds the Upper Price", and resumes when it comes back (so below the range it
  holds only coin, above it only cash). 2-500 grids (170 with Trailing Up). One "Qty per order". Fees: "Spot Grid
  Trading follows the spot market trading fee rates." Stop loss / take profit are optional, no default.
  https://www.binance.com/en/support/faq/d5f441e8ab544a5b98241e00efb3a4ab ,
  https://www.binance.com/en/support/faq/detail/688ff6ff08734848915de76a07b953dd
- **Binance's AI range** ("How to Use Spot Grid Trading Auto Parameters?",
  https://www.binance.com/au/support/faq/76bd4effa3c4456c971a1c6835762742): on 1-day klines with look-back
  n = 7, 30 or 180 days, UB = MA + 3 x SD, LB = MA - 3 x SD; on 1-hour klines, average price = (O + H + L + C) / 4 and
  DR = (average price - MA) / MA; upper = (1 + DR) x UB if 1% n^(1/3) < UB / average price - 1 <= 15% n^(1/3), else
  average price x (1 + 5% n^(1/3)); lower = (1 + DR) x LB if 1% n^(1/3) < 1 - LB / average price <= 15% n^(1/3),
  else average price x (1 - 5% n^(1/3)). The grid count is not given.
- **Pionex grid:** its AI uses backtests over the past 7, 30 and 180 days and targets "approximately 0.3% (before
  fees)" a grid; outside the range "the bot will temporarily stop".
  https://intercom.help/pionex/en/articles/14616349-grid-trading-bot . Bybit: 2-200 grids, the maximum lowered so a
  grid's profit beats fees; above the range the bot stops placing orders until the price returns.
  https://www.bybit.com/en/help-center/article/How-to-Get-Started-with-Spot-Grid-Bot ,
  https://www.bybit.com/en/help-center/article/How-Trailing-Up-Works-in-Spot-Grid-Bot
- **Infinity grid (Pionex):** no upper limit; it keeps the coin's value constant: in the example 500 USDT invested,
  ~450 USDT of BTC bought, and at +1% "sell a portion of BTC" back to 450 USDT; it buys as the price falls, down to a
  lowest price. https://intercom.help/pionexus/en/articles/14319690-infinity-grid
- **DCA bot.** 3Commas: base order, then safety ("averaging") orders every "price deviation" %, "volume scale"
  multiplies each next order's size, "step scale" the gaps; take profit by default "Percentage from average price";
  no defaults are given for the numbers (examples: 1% deviation, scale 2).
  https://help.3commas.io/en/articles/3108940-main-settings-of-dca-bot . Binance Spot DCA: deviation 0.1-15%, both
  multipliers default 1, take profit from the average price, then "start a new round" after a 60-second cooldown;
  orders are limit orders; spot fees, "no additional fees"; example base = DCA order size.
  https://www.binance.com/en/support/faq/797f6e465186474fac2add2f7ce0474a ,
  https://www.binance.com/en/support/faq/what-is-spot-dca-and-how-does-it-work-27713d3ddb3c406da52f36b9aaaa1360
- **Recurring buy:** Binance Convert "Recurring" (replaced Auto-Invest) says zero fees but trades at a quoted price.
  https://www.binance.com/en/support/faq/5026705ac87942069b1bdcf5a99ffc48
- **Lump sum vs DCA:** Vanguard (Shtekhman, Tasopoulos & Wimmer, July 2012, "Dollar-cost averaging just means taking
  risk later"): lump sum beat 12-month DCA about two-thirds of the time (US, UK, Australia).

## 2. Data (public, keyless)

- Binance spot klines from data.binance.vision (sha256 CHECKSUM checked for every file):
  1-minute BTCUSDT and ETHUSDT from Dec 2019, SOLUSDT from Aug 2020, monthly files to Oct 2026 and daily files for
  Nov 2026 to the last day published (expected Nov 29, 2026); 1-day BTCUSDT and ETHUSDT Aug 2017 - Nov 2019 (only for
  the 180-day look-back of the AI range and the lump-sum history before 2020).
- Daily bars from Dec 2019 on are built from the 1-minute bars (UTC days). Timestamps in ms or us (Binance switched in
  2025) are both handled. Missing minutes are simply absent (no bar, no fill).
- Tick: the price step of that symbol in that month, read from the data (the smallest gap between distinct prices).

## 3. Definitions

- **Starts:** every Monday 00:00 UTC. A $1,000 bot, all in USDT at the start.
- **Horizon:** 13 weeks (91 days) is the primary horizon. Also shown (no bar): 4 weeks and 52 weeks.
- **Value:** cash + coins x the last 1-minute close (no exit fee; holding is valued the same way). Return r = value /
  1000 - 1. **Coin terms:** (value / end price) / (1000 / start price) - 1 (coins at the end vs coins $1,000 bought at
  the start, fee-free). Dollars on $1,000 = 1000 x (1 + r).
- **Fills:** market orders fill at the bar's open (taker fee). A resting limit buy at p fills only if the bar's low <=
  p - 1 tick; a limit sell at p only if the high >= p + 1 tick (through, not a touch). Within a 1-minute bar the price
  path is open -> low -> high -> close if close >= open, else open -> high -> low -> close; on each leg the orders it
  crosses fill in price order, and an order placed on one leg can fill on a later leg of the same bar (the price
  really did cross it). No slippage beyond this ($1,000 is tiny on these books).
- **Fees (primary):** Binance regular user (VIP 0): maker 0.1%, taker 0.1%, charged in USDT value (as if paid in BNB,
  but without the BNB discount). Sensitivity, no bar: 0.075% / 0.075% (BNB discount), 0.05% (Pionex), 0 (gross).
- **Idle cash earns 0%.**

## 4. The bots (6 bots x 3 coins = k = 18 scored tests)

Settings with choices are chosen on the training starts (section 5) from the listed candidates, defaults first.

1. **Grid, arithmetic** and 2. **Grid, geometric** (Binance rules above). Equal base quantity per order. Start: lines
   p_0 < ... < p_N; the line nearest the start price gets no order; the coin for every sell line above it is bought
   at market; buys rest at the lines below. No stop loss, no take profit, no trailing. Range rule x grid step: 9
   candidates each: range = Binance AI with n = 7, 30, 180 (the hourly bar is the last complete hour before the start;
   daily bars are those before the start day) x step s = 0.5%, 1%, 2% (geometric: N = round(ln(U/L) / ln(1 + s));
   arithmetic: N = round((U - L) / (s x (U + L) / 2)); N clipped to 2-170: 170 keeps ~$6 an order above Binance's
   $5 minimum). If the start price is outside the range the bot starts all-cash (above) or all-coin (below).
3. **Infinity grid** (Pionex): buy V of coin at market; lines at P0 x (1 + g)^k; crossing a line up sells back to value
   V, crossing down buys up to V, down to the lowest price L, below which it can't buy. Candidates: g = 0.5%, 1%, 2% x
   L = 0.9 x P0 (~90% in coin, like Pionex's example), 0.5 x P0; V is set so the cash covers every buy down to L.
4. **DCA bot** (3Commas / Binance Spot DCA): base order (market) = safety order size; 6 safety orders (limit) at
   -d, -2d, ... -6d from the base fill (step scale 1, Binance's default), sizes x v each; take profit (limit) at the
   average price x (1 + tp) for the whole position; after it fills, a new round 60 s later (the open of the bar after
   next). No stop loss. Sizes so the base and all 6 safety orders use exactly $1,000. Candidates: d = 1%, 2%, 3% x
   v = 1.5, 2 x tp = 1.5%, 3% (12).
5. **Recurring buy:** $1,000 / 13 at the open of each of the 13 weekly start days (days 0, 7, ..., 84), taker fee, held
   to the horizon. No choices.
6. **Buy the dip:** if a UTC day closes X% or more below the previous close, buy with all the cash at the next day's
   open, sell at the open N days later (taker both); one position at a time; signals while holding are ignored.
   Candidates: X = 5%, 10% x N = 7, 30 days (4).

## 5. Time split and choosing

- **Training starts:** 2020-01-06 to 2024-11-25 (BTC and ETH 256 starts; SOL from 2021-02-08, the first Monday with
  180 daily bars of history, 199 starts). A training bot still running on 2024-12-02 00:00 is valued at the last
  price before that, so no test-period price touches the choices.
- **Choice:** per bot, the candidate with the highest score = mean over the 3 coins of min(mean(r_bot - r_hold),
  mean(r_bot - r_5050)) over the training starts (ties: the earlier listed). Written to `frozen_choices.json` and
  committed before any test-period return is computed.
- **Test starts:** 2024-12-02 to 2026-11-23 (104 per coin), scored once with the frozen choices. Bots still running at
  the data end are valued at the last price (also shown: complete 13-week runs only).

## 6. Benchmarks (same starts, same horizon, same fees)

- **Hold:** buy the coin at the start open (taker), hold. **Cash:** 0%.
- **50/50 rebalanced daily:** buy 50% coin at the start; at every 00:00 UTC open after, trade back to 50/50 (taker on
  the traded amount). A grid is roughly a rebalanced mix, so this is its honest benchmark.
- Context only: staking SOL (~5% a year, round4/beyond) and the memecoin rule (~-5% a trade).

## 7. The bar (fixed now)

A (bot, coin) passes only if, on the test starts, mean(r_bot - r_hold) > 0 and mean(r_bot - r_5050) > 0, each with a
one-sided P < 0.05 / 18 = 0.0028. P: moving-block bootstrap over the start dates (blocks of 13 consecutive weekly
starts = one horizon, 20,000 resamples, seed 6), P = share of resampled (mean - observed mean) >= observed mean.
Every variant is reported regardless.

## 8. Lump sum vs DCA (descriptive, no bar)

Lump sum (all $1,000 at the start) vs 52 weekly buys of $1,000 / 52 (and vs 13 weekly buys), taker fee, both valued
at the end of the buying period (after that both are fully invested, so the winner is decided then). Weekly starts
from 2018-01-01 (BTC, ETH; daily opens) and 2020-08-17 (SOL). Report: how often lump sum ended with more, the median
and mean gap in dollars on $1,000, by coin and window (2018-19, training, test), next to Vanguard's ~2 in 3.

## 9. What gets reported

For each bot x coin, training (all candidates) and test (the frozen choice): the mean, median, 10th and 90th
percentile result (USDT and coin terms, dollars on $1,000), how often it lost money, how often it beat holding and
50/50, the bar's P values; grids: time out of range; all: trades and fees paid; DCA bot: the worst bag (the largest
unrealized loss of an open round, % of $1,000), how often all safety orders were filled, how long a round was
stuck; the 4- and 52-week horizons and the fee tiers for the frozen choices; complete runs only. RESULTS.md opens
with "## The answer" in plain English.

## Amendments

| Time (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| 2026-11-30 15:18 | Clarifications, no change of substance: the Bollinger SD is the population SD (ddof 0); the data end is 2026-11-29 23:59 UTC (Binance's last published day); the price data checks (data_check.json: gaps, ticks, OHLC sanity) were mechanism only | implementation details the plan left open | yes, before any return was computed |
