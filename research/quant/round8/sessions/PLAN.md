# Crypto hour-of-day, sessions and intraday momentum: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** On BTC, ETH and SOL (Binance spot; USD-M perpetuals for the momentum rule), are there hour-of-day or
trading-session return patterns, or intraday momentum (the first half-hour of a day predicting its last half-hour),
strong enough that a long-only rule (hold only during the good hours, else USDT) or a long/short perpetual rule beats
holding after costs, on years not used to choose the hours?

Written ~23:30 UTC on Nov 30, 2026, before any price was downloaded or read. Probing showed only metadata (archive
listings: months and file sizes): data.binance.vision has 30-minute spot klines for BTCUSDT and ETHUSDT from Aug 2017
and SOLUSDT from Aug 2020; 30-minute USD-M perpetual klines from Jan 2020 (BTC, ETH) and Sep 2020 (SOL); funding-rate
files over the same months; monthly files to Oct 2026 and daily files Nov 1-29, 2026 (about 40 MB in all). Changes
after this commit go in the Amendments table at the end, with the time and whether they were decided before any of
their data was read. Nothing about memecoins, pump.fun or the owner's bot is touched.

**Known beforehand, not from this data (honesty).**
- Earlier studies in this repo: research/quant/round5/calendar (crypto day of week, weekend, Fear & Greed: noise);
  research/quant/round5/orb (BTC and SOL's first 5-minute candle at the US open predicted the rest of the day 48-51%
  of the time: chance); research/quant/round8/fundtime (the minute after a funding settlement moves 0.05-0.09%, about
  equal to the funding fee). This study does not repeat them: it looks at whole hours and sessions inside the UTC day
  and at the first-half-hour/last-half-hour link.
- Published or industry claims found while writing this plan (web search, Nov 30; secondary summaries, full texts
  not read): Arcane Research (early 2021) said
  Asian hours carried most of BTC's late-2020 rally; in 2022 it said BTC had lost 41.7% during Asian hours year to
  date against 25% during US hours; NYDIG (2021) said Asian-hours returns had been negative since Jan 2020 and
  European and US hours the best; a 2025-26 note on Velo data (8-hour UTC blocks) said Asia-Pacific and US sessions led
  a recent rebound. Baur, Cahill, Godfrey and Liu (2019) found time-of-day anomalies in BTC returns but no persistent
  effect. So the folklore has already flipped at least once in published accounts. Shen, Urquhart and Wang (2022)
  report that BTC's first half-hour predicts its last half-hour (in and out of sample); Gao, Han, Li and Zhou (2018)
  found the same for the S&P 500 ETF (predictive R-squared about 1.6%).
- Arithmetic done now, with no data: a daily in-and-out spot rule makes 365 round trips a year; at 0.12% a side
  (section 5) that is (1 - 0.0012)^730 = 0.42, i.e. **costs alone take about 58% of the money each year**. A session
  rule must out-earn holding by that much before it can win. For the momentum rule, a perp round trip costs 0.14%;
  with a predictive correlation of about 0.1 and a typical half-hour move of about 0.3%, the expected gross gain is
  roughly 0.1 x 0.3% x 0.8 = 0.02-0.03% a trade, a fifth of the cost. Unless the data show far stronger patterns than
  the literature, no rule here can pass; the study measures how far short they fall.

## 1. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source |
|---|---|
| 30-minute spot klines BTCUSDT, ETHUSDT, SOLUSDT | data.binance.vision `data/spot/monthly/klines/<S>/30m/` (first month - Oct 2026) + `data/spot/daily/klines/<S>/30m/` for Nov 1-29, 2026 |
| 30-minute USD-M perpetual klines, same symbols | `data/futures/um/monthly/klines/<S>/30m/` + `.../daily/...` for Nov 1-29, 2026 |
| Funding settlements (time, rate) | `data/futures/um/monthly/fundingRate/<S>/` (to Oct 2026) |

Each zip is converted at once into per-bar arrays (open, high, low, close, quote volume) on a 30-minute UTC grid from
2017-08-01 and deleted. Raw files go to the scratch folder (one subfolder per source), never into the repository, and
are deleted at the end. Hourly prices are the 30-minute closes on the hour (no separate hourly download).

**Checks before any return (`checks.json`, prices only):** missing bars per series and year; the longest gap; bars
whose open differs from the previous close by more than 2% (count); perp vs spot close gaps over 2% (count); the
funding settlement times seen per coin (any time not on a whole hour, and any settlement inside a momentum holding
window, listed).

## 2. Definitions

- **Price at time T** (T on a half-hour): the close of the 30-minute bar that opens at T - 30 min (the last trade
  before T). A missing bar's close is carried forward from the last bar with data (the last trade price); missing bars
  are counted in the checks. Returns are log returns unless said otherwise.
- **Hour h return** (UTC hour h = 0..23 of day D): ln P(D h+1:00) - ln P(D h:00).
- **Sessions (fixed UTC blocks, every day including weekends):**
  - **Asia (A): 00:00-08:00 UTC** = 09:00-17:00 in Tokyo (JST = UTC+9, no daylight saving), covering the Tokyo
    (09:00-15:30 JST since Nov 2024, 15:00 before), Hong Kong and Singapore stock trading days.
  - **Europe (E): 08:00-16:00 UTC** = London's trading day (08:00-16:30 London time; London opens at 07:00 UTC in
    British Summer Time).
  - **US (U): 16:00-24:00 UTC**: the second half of the New York stock session (09:30-16:00 New York time =
    13:30-20:00 UTC in US daylight time, 14:30-21:00 UTC otherwise) and the US evening.
  - Three equal 8-hour UTC blocks are how crypto data dashboards commonly split the day (e.g. Velo, per the 2025-26
    note above); the US stock open falls inside the Europe block, which is why variant 4 uses exact New York hours.
- **US stock hours (NY):** Monday-Friday 09:30-16:00 America/New_York, converted to UTC with the IANA time-zone
  database (daylight saving handled: 13:30-20:00 UTC in US daylight time, 14:30-21:00 UTC otherwise). US market
  holidays are not removed (about 9 weekdays a year; a simplification fixed now). Sessions are defined from these
  exchange hours, not from returns. Sources:
  - NYSE: https://www.nyse.com/markets/hours-calendars
  - JPX (Tokyo): https://www.jpx.co.jp/english/equities/trading/domestic/01.html
  - London Stock Exchange (Main Market 08:00-16:30):
    https://www.londonstockexchange.com/discover/news-and-insights/london-stock-exchange-launch-lse-24
- **Fit years:** 2018-01-01 to 2022-11-30 for BTC and ETH spot; SOL spot from its first full UTC day of data to
  2022-11-30; perpetuals from their first full UTC day of data (BTC and ETH Jan 2020, SOL Sep 2020) to 2022-11-30.
  Data before 2018 is not used.
- **Scored years:** 2022-12-01 00:00 UTC to 2026-11-30 00:00 UTC (the last full day is Nov 29, 2026), about 4 years,
  computed once, after the frozen choices are committed. A rule's trade belongs to a period if its entry and exit
  both fall inside it; each rule starts and ends a period in cash.

## 3. The rules (k = 5 frozen tests)

All spot rules are long only: 100% in the coin when in, 100% in USDT (earning 0) when out. One round trip a cycle.

1. **V1 BTC best session.** Candidates (6): A, E, U alone (8 hours) and the three pairs A+E (00-16), E+U (08-24),
   U+A (16:00 to 08:00 the next day) (16 hours). Every day: buy BTC at the block's start, sell at its end. Chosen on
   the fit years: the highest net annual log growth at base costs (all candidates make the same number of trades, so
   this is the same as the highest gross return); a tie goes to fewer hours.
2. **V2 ETH and SOL best session.** The same, each coin choosing its own block on its own fit years. One test: it
   passes only if **both** ETH's and SOL's rules pass the bar.
3. **V3 Intraday momentum on the perpetuals (long/short).** BTC, ETH and SOL perps, one third of the money each,
   1x (no leverage). Two anchors, one chosen on the fit years:
   - (a) **UTC day:** signal = return 00:00-00:30 UTC; trade 23:30-24:00 UTC; every day.
   - (b) **US stock day:** signal = return 09:30-10:00 New York time; trade 15:30-16:00 New York time; Mon-Fri.
   At the start of the trade half-hour, go long the perp if the signal is above 0, short if below 0 (no trade at 0 or
   with a missing price); exit at the end of the half-hour (the last trade before the boundary, so a settlement at the
   boundary is not paid; any settlement strictly inside the window, which the 1-, 4- and 8-hour schedules never
   produce, would be charged). The anchor with the higher pooled net mean per trade on the fit years (base costs,
   coins equally weighted) is frozen. A day's return = the average over the three coins of each coin's net return
   (a coin without a trade that day counts 0; in fit years before SOL's perp existed, the average is over the coins
   that existed).
4. **V4 "Avoid US hours" folklore, as stated, no fitting.** "BTC rises in Asia and falls in US hours": hold BTC spot
   at all times except US stock hours: Mon-Fri sell at 09:30 New York time, buy back at 16:00 New York time (about
   261 round trips a year).
5. **V5 Placebo.** BTC spot, a block of the same length as V1's chosen block, held every day, starting at an hour
   drawn now with `numpy.random.default_rng(20261130).integers(0, 24, size=5)` = **[19, 15, 10, 7, 21]**: the first
   draw that is not V1's start hour is used (19:00 UTC unless V1 starts at 19). Same bar; it should fail. If it
   passes, the machinery is suspect.

Descriptive extras (no P value, not tests, named as such): the long/short perp version of V4 (long outside US hours,
short during them), and V1's chosen block applied to ETH and SOL.

## 4. Nulls

- **Holding:** buy at the start of the scored period, sell at the end (one round trip of costs).
- **Random hours (same time in market, same trades, same costs):** for V1, V2 and V5, the period is cut into 24-hour
  windows starting at the rule's entry hour; in each window, independently, the rule's L-hour block is placed at a
  random whole-hour offset u in {0, ..., 24 - L} (u = 0 is the rule itself); each window costs one round trip, as in
  the rule. For V4, on each weekday the 6.5-hour out-of-market block is placed at a random 30-minute start from 00:00
  to 17:30 UTC within that UTC day (weekends: in the market all day, as the rule). 20,000 draws. Statistic: the total
  net log return over the scored period. **P_random = (1 + draws at least as good as the rule) / 20,001**: this is
  the uncentred position (the share of random-hours paths at least as good).
- **Random direction (V3):** the same days and coins, each trade's direction set by a fair coin, same costs; 20,000
  draws; P_random = (1 + draws with a total at least as good) / 20,001.

## 5. Costs (fixed now; a side, fee + slippage)

| Scenario | Spot | Perp | Use |
|---|---|---|---|
| Gross | 0 | 0 | shows what costs do |
| Low | 0.085% (0.075% fee with the BNB discount + 0.01%) | 0.03% (0.02% maker fee + 0.01%) | descriptive: needs maker fills, not guaranteed |
| **Base** | **0.12%** (0.10% fee + 0.02% slippage) | **0.07%** (0.05% taker fee + 0.02% slippage) | **the bar** |
| Stress | 0.15% (0.10% + 0.05%) | 0.10% (0.05% + 0.05%) | robustness |

A spot round trip multiplies wealth by (1 - c)^2; a perp trade's net return is s x (P_exit / P_entry - 1) - 2c
(s = +1 long, -1 short). The top-of-book spread on these pairs is about 0.001-0.01%; 0.02% covers it plus small moves
while a $700-2,000 market order fills at a busy boundary. Idle USDT earns 0 (a savings product could add ~3-5% a year
on the idle share; mentioned, not counted).

## 6. The bar (k = 5, so P < 0.05 / 5 = 0.01), on the scored years only, base costs

- **V1, V2 (each of ETH and SOL), V4, V5:** the rule beats holding the same coin on **both** annual net log return and
  Sharpe ratio (daily simple returns, x sqrt(365), cash at 0), each with **bootstrap P < 0.01**, **and P_random <
  0.01**. Bootstrap: the scored period's daily net returns of the rule and of holding (paired) are cut into 7-day
  units from Dec 1, 2022 (the last unit has 4 days); a circular moving-block bootstrap draws blocks of 4 units,
  20,000 times; P = (1 + draws where the difference is <= 0) / 20,001, for each of the two differences.
- **V3:** net mean daily return above 0 with the same weekly block bootstrap P (share of resampled means <= 0)
  **< 0.01**, **and** P_random (random direction) < 0.01.
- Anything that passes is a candidate for a registered forward paper test (sketched in RESULTS.md; nothing is built),
  never a reason to trade money.

Seeds: 20261130 plus the variant number for each test's random draws.

## 7. What gets reported

- Mean return by UTC hour of day (24 rows) and by session (A, E, U, US stock hours, the rest), for each coin and each
  calendar year 2018-2026 (SOL from 2020), with t-statistics; the fit-period vs scored-period hour profiles
  (correlation, hours whose sign flipped); per-year sign of each session (does the pattern flip?).
- The momentum link per coin and year: correlation of the last half-hour on the first, and the hit rate.
- For every rule: fit and scored results at gross, low, base and stress costs: annual return, Sharpe, worst
  drawdown, time in the market, trades a year, net mean per trade, $2,000 at the end of the scored years, holding the
  same coin, the bootstrap Ps and P_random; yearly net returns.
- All six candidate blocks' fit results (so the choice can be checked), and their scored results as a descriptive
  table after the frozen tests are scored.
- Comparison with holding BTC and SOL, staking SOL (~5% a year), and the memecoin rule (~-5% a trade).

## 8. Order of work and commits

1. This plan (committed before any price is downloaded).
2. `fetch.py`, `checks.py` (prices only); `selftest.py` (the engine on synthetic data with a planted effect).
3. `fit.py` reads only bars before 2022-12-01 (the arrays are cut at load) and writes `fit_results.json` and
   `frozen.json`; committed before `score.py` runs.
4. `score.py` runs once on the scored years; `report.py` writes `TABLES.md`; RESULTS.md; committed.

## Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30, 23:49 | **Amendment 1: a second random-hours null, and the bar now needs both.** The planned null places a block at an offset 0..24-L inside a 24-hour window anchored at the rule's entry hour, so a 16-hour block's random copies always hold the window's middle 8 hours. The added "circular" null lets the block start at any hour (any half-hour for V4, whose block may now also sit in the late UTC evening) and wrap around inside the window, so every hour of the clock is equally likely to be held; same hours a day, one round trip charged per window as in the rule (a wrapped copy may really need two, which only favours the null). A rule must now beat **both** nulls at P < 0.01 (the bar only gets stricter). Both P values are reported. | The fit run showed all three chosen blocks are 16 hours long; the self-test then showed the anchored null cannot see a planted 16-hour effect (P 0.22) while the circular one can (P 0.0005). | **Yes for the scored years** (none read). Decided after the fit-year results (in-sample P values) were seen. |
| Nov 30, 23:49 | Bug fix, no design change: grid points were turned into timestamps with an array product pandas rejects (fit.py stopped before writing anything). | - | Yes (no output had been produced). |
