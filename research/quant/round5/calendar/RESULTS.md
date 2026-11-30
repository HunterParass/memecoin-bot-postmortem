# Calendar and macro-news effects: do they still pay after costs? (Nov 30, 2026)

## The answer

1. **No. None of them works well enough to use.** I tested 76 versions of 5 famous effects (the night drift, the
   turn of the month, the drift before Fed meetings, CPI and jobs-report days, and crypto weekdays and Fear & Greed)
   on SPY, QQQ, IWM, BTC and SOL. None passed the bar on the years after it was published. The best was buying QQQ
   at the close and selling at the next open, with P = 0.009 (P is the chance that luck alone looks this good). The
   bar was 0.00066.
2. **They were real once, then faded.** Before they were published, the night drift and the Fed drift were strong
   in this data too. SPY nights: P 0.00015. The day before plus the day of a Fed decision: +0.48% each time, P 0.0003.
   After publication the Fed drift fell to +0.20% a meeting, and to -0.20% in the last 3 years. The night drift is
   still there before costs, but buying and selling every day eats most of it.
3. **Just holding an index fund beat all of them.** From 2008 to 2026, SPY's nights made +2.3% a year after a
   1-bp spread (+7.6% even with free trading). Holding SPY made +10.9% a year. From 1993 to 2026, the turn of the
   month made +3.3% a year (+5.4% if the idle cash sat in T-bills); holding SPY with the same risk made +4.8%. Over
   the last 3 years, holding SPY made +18.3% a year.
4. **News days move more, but in no direction you can know.** On CPI and jobs-report days, SPY moved 5-16% more
   than usual and opened with gaps 11-25% bigger. But it rose on 55-57% of those days, the same as on other days.
   Buying when the open jumped up and holding to the close lost 0.02-0.03% a trade after costs. The direction comes
   from the number itself, and by the open that number is already in the price.
5. **The crypto calendar is noise.** No weekday, no weekend and no Fear & Greed rule beat random days or holding.
   BTC on Mondays made +10% a year against +42% for holding BTC. "Buy when extremely fearful" made +3% against
   +22%. Every rule here makes about 0 a trade. That is better than the bot's rule (about -5% a trade), but well
   below just holding, and none of it is as simple as staking SOL (~5% a year, paid in SOL).

What it means for the owner: famous calendar and news effects are either gone, or too small to survive trading
costs. A beginner can't trade the direction of macro news, because the price moves before an order can go in.
None of this needs building or a paper test. If the aim is to grow money outside the bot, the one thing that beat
every rule here was buying a broad index fund and holding it. That is the owner's call, not financial advice.

## The scoreboard: the main rules, before and after publication

"Net a trade" is after costs (1 bp a side on the funds, 0.1% a side on Binance). "B+H" means the years after each
effect was published, up to now: B runs to Nov 2023 and H is the last 3 years (Dec 2023 - Nov 2026), scored once.
"Hold" means buy and hold over the same years. "Same risk" means holding a smaller amount of the same fund, so its
ups and downs match the rule's (the rest in cash at 0).

| Rule | Before publication: net a trade, P | After, to Nov 2023 | Last 3 years | B+H: P | B+H: a year (hold; same risk) | Time in market | Worst drop (hold) |
|---|---|---|---|---|---|---|---|
| SPY nights (buy close, sell open) | +0.031%, 0.00015 | +0.007%, 0.26 | +0.041%, 0.048 | 0.12 | +2.3% (+10.9; +7.0) | 81% of hours | -30% (-52%) |
| SPY days (buy open, sell close) | -0.027%, 0.97 | -0.003%, 0.55 | -0.008%, 0.59 | 0.56 | -2.1% (+10.9; +8.6) | 19% | -43% (-52%) |
| QQQ nights | +0.058%, 0.006 | +0.019%, 0.044 | +0.062%, 0.025 | 0.009 | +5.7% (+15.3; +9.5) | 81% | -31% (-50%) |
| IWM nights | +0.050%, 0.0007 | +0.023%, 0.042 | +0.051%, 0.072 | 0.014 | +6.1% (+8.5; +5.6) | 81% | -31% (-54%) |
| Turn of the month, SPY (since 1993) | (none: SPY began 1993) | +0.30%, 0.077 | +0.23%, 0.60 | 0.092 | +3.3% (+10.6; +4.8) | 20% | -18% (-55%) |
| Turn of the month, S&P index (1975 on) | +0.47%, 0.015 | +0.32%, 0.021 | +0.22%, 0.59 | 0.026 | +3.5% (+9.1; +4.2) | 20% | -20% (-57%) |
| Fed day, SPY (close before to close of) | +0.33%, 0.002 | +0.15%, 0.15 | -0.12%, 0.83 | 0.30 | +0.7% (+15.0; +2.7) | 2% | -9% (-34%) |
| Fed day before + day of, SPY | +0.48%, 0.0003 | +0.20%, 0.14 | -0.20%, 0.88 | 0.31 | +0.9% (+15.0; +3.1) | 3% | -13% (-34%) |
| CPI day, SPY | +0.12%, 0.12 | -0.01%, 0.71 | +0.02%, 0.59 | 0.73 | -0.1% (+13.7; +3.3) | 3% | -17% (-34%) |
| Jobs-report day, SPY | +0.14%, 0.078 | +0.09%, 0.25 | -0.23%, 0.97 | 0.52 | +0.3% (+13.7; +3.2) | 4% | -13% (-34%) |
| CPI day, follow the opening jump, SPY | +0.04%, 0.23 | -0.03%, 0.67 | -0.02%, 0.52 | 0.66 | -0.2% (+13.7; +1.3) | 1% | -9% (-34%) |
| BTC Mondays | -0.09%, 0.49 | +0.23%, 0.15 | +0.29%, 0.012 | 0.023 | +10.0% (+42.1; +22.3) | 14% | -50% (-77%) |
| BTC weekend | +0.25%, 0.26 | -0.02%, 0.69 | -0.08%, 0.51 | 0.67 | -4.5% (+42.1; +19.5) | 29% | -56% (-77%) |
| SOL weekend | (none) | +1.33%, 0.13 | +0.16%, 0.30 | 0.11 | +33.0% (+66.3; +47.7) | 29% | -46% (-96%) |
| BTC while "extreme fear" | (none) | +0.59%, 0.45 | +0.12%, 0.60 | 0.48 | +2.9% (+22.1; +17.8) | 22% | -55% (-77%) |
| BTC fear-to-greed swing | (none) | -5.3% (5 trades), 0.96 | +7.9% (5), 0.50 | 0.87 | -1.3% (+22.1; +21.5) | 70% | -78% (-77%) |

- **Before publication** means: nights to 2007, turn of the month to 1987, the Fed drift Sept 1994 - Sept 2011,
  macro days to 2009, crypto weekdays to 2018 (PLAN.md section 2). The buy-and-hold years differ from family to
  family for the same reason: SPY made +15.0% a year from Oct 2011 but +10.9% from 2008.
- **Verdict on all 76 variants:** 0 pass the bar on B+H. 8 come under 0.05, which is more than the ~4 that luck
  alone would give. But 4 of those 8 are the night rule on different funds, which share the same nights: that is one
  small, real drift, not four findings, and it still loses to holding. In the before-publication years, 13 of 52
  came under 0.05 and 2 cleared the bar (SPY nights; the Fed day before + day of on SPY). So the test could find
  these effects in the years they were found in.
- **The 2 bps stress** (double the spread): SPY nights go to -0.008% a night; QQQ and IWM nights stay barely above
  0 (+0.006%, +0.008%). The turn of the month and the Fed rules hardly change (one trade a month or less).

## Night against day, at a few costs (2008-2026, not a registered test; context only)

| Fund | Nights, free trading | Nights, 0.5 bp a side | Nights, 1 bp (registered) | Days, free trading | Hold |
|---|---|---|---|---|---|
| SPY | +7.6% a year | +4.9% | +2.3% | +3.0% | +10.9% |
| QQQ | +11.2% | +8.4% | +5.7% | +3.7% | +15.3% |
| IWM | +11.6% | +8.8% | +6.1% | -2.8% | +8.5% |

The night drift is real: since 2008 most of the market's gain came overnight, and small caps (IWM) lost money
during the day. But SPY and QQQ also gained during the day, so holding through both made more than nights alone.
For IWM, nights at a near-zero cost would have matched holding with less risk. That is the only place the effect
comes close to useful, it failed the bar, and it means about 500 orders a year at exact times.

## Yearly results, 2008-2026 (net, %)

| Year | SPY nights | SPY days | Hold SPY | Turn of month SPY | Fed day SPY | Jobs day SPY | BTC Mondays | Hold BTC |
|---|---|---|---|---|---|---|---|---|
| 2008 | -18.1 | -30.3 | -36.8 | -9.5 | +11.9 | -0.4 | | |
| 2009 | +2.2 | +11.8 | +26.3 | +2.0 | +9.4 | +4.3 | | |
| 2010 | +2.3 | +1.7 | +15.1 | +15.5 | +1.3 | -1.0 | | |
| 2011 | -0.2 | -7.7 | +1.9 | -1.8 | +1.4 | -5.7 | | |
| 2012 | +0.8 | +4.2 | +16.0 | +8.4 | +5.0 | -3.2 | | |
| 2013 | +8.7 | +10.1 | +32.3 | +4.1 | +0.3 | +8.1 | | |
| 2014 | +5.5 | -2.8 | +13.5 | -1.5 | +1.3 | +2.5 | | |
| 2015 | -2.7 | -5.9 | +1.2 | -2.3 | +2.6 | +0.6 | | |
| 2016 | -8.0 | +10.1 | +12.0 | -1.3 | -1.0 | +0.1 | | |
| 2017 | +9.5 | +0.5 | +21.7 | +4.4 | +0.7 | +3.6 | +41.2 (from Aug 17) | +228.6 |
| 2018 | +9.0 | -20.8 | -4.6 | -1.8 | -3.4 | -2.4 | -39.5 | -73.1 |
| 2019 | +9.3 | +8.5 | +31.2 | +2.9 | +0.1 | +8.0 | +23.1 | +94.0 |
| 2020 | +8.8 | -1.7 | +18.3 | +16.0 | +4.8 | -0.3 | +71.4 | +303.5 |
| 2021 | +11.8 | +4.1 | +28.7 | +1.7 | +0.2 | +6.0 | -14.9 | +60.1 |
| 2022 | -17.6 | -10.2 | -18.2 | -2.7 | +3.9 | -5.6 | -13.7 | -64.2 |
| 2023 | +0.7 | +13.4 | +26.2 | +6.4 | +0.1 | +5.0 | -5.0 | +155.7 |
| 2024 | +17.8 | -4.1 | +24.9 | -4.9 | -1.3 | +1.0 | +40.6 | +121.3 |
| 2025 | +3.0 | +3.4 | +17.7 | +1.1 | +1.3 | -8.3 | -12.1 | -6.3 |
| 2026 (to Nov 27/28) | +9.4 | -10.2 | +7.6 | +12.7 | -4.4 | -1.1 | +16.4 | -32.3 |

Every rule had losing years, and none beat holding SPY in most years. The Fed rule's best years (2008, 2009) were
the crisis years of emergency rate cuts. It has made about nothing since 2016.

## Macro news days: does the market move the same way? (SPY, 2010-2026)

| | CPI days | Jobs-report days | Fed days | Other days |
|---|---|---|---|---|
| Days | 202 | 202 | 120 (from Oct 2011) | ~4,000 |
| Share of days up (close to close) | 55.4% | 57.4% | 50.0% | 55.2-55.3% |
| Average move up or down | 0.75% | 0.83% | 0.78% | 0.70-0.72% |
| Average opening gap up or down | 0.48% | 0.54% | 0.30% | 0.43% |
| Opening gap and rest of day go the same way | 52% | 54% | 47% | 50% |
| Buy at the open after a gap up, sell at the close (net) | -0.03% | -0.02% | -0.02% | 0.00% |

- News days move a bit more, mostly at the open (CPI and jobs numbers come out at 8:30 am New York time, an hour
  before the open). Their direction is a coin flip with the market's usual slight upward tilt, like any other day.
  The 2010-2026 reaction doesn't keep going after the open often enough to pay (52-54% against 50%, after costs
  about 0).
- Before 2010, CPI and jobs days did rise more often (58-60% against 53%) and by more (+0.14-0.16% against +0.03%).
  That was Savor and Wilson's finding. It has faded since.
- QQQ and IWM look the same (results_final.json, `macro`). On IWM, following the CPI-day opening move lost 0.17% a
  trade.

## How it compares

| Option | What it made | Risk |
|---|---|---|
| The bot's memecoin rule | about -5% a trade today (from the brief; not recomputed here) | loses on average |
| Calendar rules on SPY/QQQ (best after costs: QQQ nights) | +5.7% a year 2008-2026; +15.5% a year in the last 3 years | worst drop -31%; ~500 orders a year |
| Turn of the month, SPY, idle cash in T-bills | +5.4% a year 1993-2026; +6.3% in the last 3 years | worst drop -18%; 24 orders a year |
| Fed days, CPI days, jobs days | about 0 to +1% a year (up to +2.4% with idle cash in T-bills) | tiny, but so is the return |
| Holding SPY (an S&P 500 index fund) | +10.9% a year 2008-2026; +18.3% a year Dec 2023 - Nov 2026 | worst drop -52% (2008-09) |
| Holding QQQ | +15.3% a year 2008-2026; +19.5% in the last 3 years | worst drop -50% (more since 2000: -83%) |
| Staking SOL (round 4) | ~5-7% a year in SOL (JitoSOL 6.7% over 2 years, 4.8% now) | SOL's own price: -96% at its worst here |
| T-bills / a money-market fund | +1.5% a year 2008-2026 (near 0 for years); +4.5% in the last 3 years | almost none |

Every calendar rule makes about 0 a trade: the stock rules -0.2% to +0.4% a trade, the crypto rules mostly -0.8%
to +1.4% (apart from the 7-9-trade fear-to-greed swings). That is far better than -5% a trade, but at most a
fraction of what holding an index fund made.

## What trading one would take in practice (described, not assumed)

The owner's country isn't assumed here. Whatever it is, using any of these rules would need:

1. **A brokerage account** that sells the fund and takes orders at the close and the open ("market-on-close" and
   "market-on-open" orders). Without those order types, fills cost more than the 1-2 bps assumed, and the night
   rule's small edge goes. No margin is needed: everything here is buy-only.
2. **The right currency and the right fund.** SPY, QQQ and IWM trade in US dollars on US exchanges. If the account
   is in another currency, converting money costs more than these edges (often 0.5-2% each way at retail brokers),
   unless the account can hold US dollars. Many countries have their own S&P 500 funds; in Europe, retail buyers
   generally get European (UCITS) versions instead of SPY. Those trade on local exchanges whose close is not the
   US close, so the night/day split there is not the same trade.
3. **Rules on frequent trading.** In the US, the night rule is not a "day trade", but the day rule is a day trade
   every day. Margin accounts under $25,000 are limited to 3 day trades in 5 business days (the pattern-day-trader
   rule; FINRA has proposed changing it, so check the current rule). Cash accounts must wait one business day for
   sale money to settle. Trading the same money every day can
   break the broker's settlement rules in a cash account. Other countries have their own versions; check with the
   broker.
4. **Taxes.** Each sale is a taxable event in most countries; short holds are often taxed at higher rates, and some
   tax-free accounts treat frequent trading as a business. None of that is counted here.
5. **Time.** The turn of the month is 2 orders a month. The Fed rule is 16 orders a year. The night rule is about
   500 orders a year at fixed times (before 3:50 pm and 9:28 am New York time). For crypto: an exchange that is
   licensed where the owner lives (Binance is not available everywhere), fees ~0.1% a side.

None of this is recommended. Nothing here beat holding an index fund, which needs one order and no timing.

## Sources (all public and keyless; read at a gentle pace on Nov 29-30, 2026)

| Data | Source (URL) | Span used | Gaps and checks |
|---|---|---|---|
| SPY, QQQ, IWM daily open/high/low/close, dividends, splits | Yahoo Finance chart API: `https://query2.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2=<now>&interval=1d&events=div,split` (and QQQ, IWM) | SPY 1993-01-29 (8,516 days), QQQ 1999-03-10 (6,974), IWM 2000-05-26 (6,666), all to 2026-11-27 | Only market closures (Sept 11-14 2001, Jan 2 2007, Oct 29-30 2012). Splits QQQ 2000-03-20, IWM 2005-06-09 (adjusted). 136 / 90 / 107 dividends. No open outside the day's range. Stale opens (open = previous close) at most 14% of a year's days (SPY 1993; 10% in 1994, under 8% from 1995): no year skipped |
| Second source | stockanalysis.com: `https://stockanalysis.com/api/symbol/e/spy/history?range=10Y&period=Daily` (and qqq, iwm) | 2021-11-29 to 2026-11-27, 1,255 days a fund | Every common day agrees: opens and closes within 0.003% |
| S&P 500 index close | CBOE: `https://cdn.cboe.com/api/global/us_indices/daily_prices/SPX_History.csv` | 1975-01-02 to 2026-11-27 (13,086 days) | No 1999-12-31; 2026-06-26 looks off (outside every rule's window). SPY against it: correlation 0.984; the 288 days that differ by more than 0.5 points are almost all 1997-2002 and 2008 (SPY then closed at 4:15 pm, after the index's 4:00 pm close); none 2010-2019 |
| VIX close | CBOE: `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` | 1990-01-02 to 2026-11-27 | |
| BTCUSDT, SOLUSDT daily candles | Binance public data: `https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/` (and SOLUSDT; the daily folder for November) | BTC 2017-08-17 (3,391 days), SOL 2020-08-11 (2,301), to 2026-11-28 | No missing day; no open more than 1% from the previous close |
| Crypto Fear & Greed | alternative.me: `https://api.alternative.me/fng/?limit=0&format=json` | 2018-02-01 to 2026-11-30 (3,221 values) | 4 days missing (Apr 14-16 2018, Oct 26 2024), carried forward |
| FOMC scheduled meetings | Federal Reserve: `https://www.federalreserve.gov/monetarypolicy/fomchistorical1994.htm` ... `fomchistorical2020.htm`, and `https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm` | 266 announcement days from 1994-09-27 (257 inside the data) | Calls, unscheduled, cancelled and notation votes dropped; Sept 15-16 2003 merged (amendment 1) |
| CPI and jobs-report release dates | ALFRED (St. Louis Fed): `https://alfred.stlouisfed.org/release/downloaddates?rid=10&ff=txt` (CPI) and `rid=50` (Employment Situation) | 441 CPI and 442 jobs dates, 1990 to Nov 2026 | One a month (21 extra CPI and 8 extra jobs dates dropped by rule); 3 CPI and 10 jobs dates fell on market holidays (e.g. Good Friday) and moved to the next trading day |
| 3-month T-bill | FRED: `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3` | to 2026-11-25 | Idle-cash column only |

The brief's suggested sources and what happened: Stooq now answers scripts with a browser proof-of-work check, and
the Bureau of Labor Statistics refuses automated readers. Neither was worked around. Yahoo replaced Stooq, with a
second source to check it, and ALFRED replaced BLS (it records BLS's own release dates).

## How it was done

- **Plan first.** PLAN.md (commit 098ccca) fixed every rule, cost, benchmark, filter, the bar and the periods before
  any price history was downloaded. One amendment came after the data checks and before any return (f00fd7c): the
  FOMC date fixes and three clarifications. The study code was checked on synthetic prices with two planted effects
  (selftest.py: both found with the smallest P, the other 71 rules looked like chance) and committed (3747872)
  before it touched real data. The first run used data cut at 2023-11-30 (d148aeb). The final run with the holdout
  ran once (09dc552). Nothing changed between the two runs.
- **Rules** (long only, all in or all cash): S1 nights, S2 days; S3 turn of the month (buy at the close the day
  before the month's last trading day, sell at the close of the 3rd trading day); S4 FOMC-1 (close before to close
  of the announcement day), S5 FOMC-2 (open of the day before to close of the day); S6/S9 CPI or jobs day (close
  before to close of), S7/S10 follow (buy at the open after a gap up, sell at the close), S8/S11 fade (the same after
  a gap down); C1-C7 one weekday (UTC), C8 weekend (Saturday open to Sunday close), C9 hold while yesterday's Fear &
  Greed is below 25, C10 buy below 25 and sell above 75. Filters: F1 fund above its 200-day average, F2 VIX below
  20, F3 coin above its 200-day average, each read before the order. Dividends are credited overnight on the
  ex-date.
- **Costs:** stocks 1 bp a side (2 bps stress), commission 0; crypto 0.1% a side. A round trip multiplies the
  return by (1 - c) / (1 + c).
- **Random timing (the main test):** 20,000 draws of the same trades at random times, with the same length, the
  same costs and the same grouping. Turn of the month: a random 4-day window in the same month. Event days: a random
  non-event day of the same year. Crypto weekdays: a random day of the same week. Fear & Greed and the filtered
  night/weekend rules: the same in-market days shifted by a random offset. P = the share of draws that did at least
  as well. The night and day rules are always in the market, so their P is a block bootstrap (20-day blocks) of "the
  net nightly return is 0 or less".
- **Bar:** P < 0.05 / 76 = 0.00066 on B+H. "Works" would also need a positive net average a trade on B+H and on the
  last 3 years alone; "worth doing" would also need a better yearly return than holding at the same risk. No
  variant reached the first step.

## Honesty

- **Tried:** 76 variants, all fixed in advance and all reported (the tables below). Not counted and not tested:
  the zero-cost night/day context table, the macro-day descriptions, and the observation below.
- **An observation, not a finding:** BTC on Thursdays lost 0.49% a trade after costs (2019-2026; worse than 99.8%
  of random days). Among 14 weekday rules, one looking this extreme in either direction happens by chance about 6%
  of the time. It wasn't a registered rule and isn't proposed.
- **The holdout was not unknown to me.** I know the broad market history to mid-2026 (e.g. that stocks rose in
  2024-2025). No rule was fitted to it, and its returns were computed once, after the first run was committed.
- **The test could see these effects.** With ~120 Fed meetings since 2011 and SPY's daily swings (~1.1%), passing
  the bar needed about +0.3% a meeting above random days. The published drift was about +0.5% (+0.33% to +0.48%
  here before 2011, by the two daily versions); since 2011 it was about +0.1% a meeting. The turn of the month
  needed about +0.35% a window above random 4-day windows and showed about +0.14%. So the effects that failed were
  too small, not unseeable.
- **Code bugs** were found on synthetic data before any real return: two helpers that crashed, and event dates
  before a fund's first trading day being mapped to that day. All were fixed before the real runs.
- **The 76-variant bar is strict.** Without it, QQQ nights (P 0.009) would look like a discovery. It is one of 76
  tries, and it still made less than holding QQQ.

## Limits

- **Daily data only.** Daily data has no 2 pm price, so the Fed drift as Lucca and Moench define it (2 pm the day
  before to 2 pm the day of) can't be isolated. The close-to-close day includes the 2 pm reaction, which they found
  averages about zero but which adds noise. The first 5-minute candle of the US open is another agent's study
  (round5/orb).
- **Costs.** 1 bp a side flatters the early years (before 2001, SPY's tick was 1/16 or 1/8 of a dollar, several bps
  a side), so the before-publication numbers look better than a trader could have got. For SPY today, 1 bp is a
  little harsh; the night table shows 0 and 0.5 bp.
- **Fills.** Yahoo's open is the day's first trade, not always the opening auction a market-on-open order gets. From
  1993 to about 2008, SPY's close was the 4:15 pm print.
- **Not counted:** taxes, currency conversion, and interest on idle cash (except the T-bill column). The idle-cash
  column ignores money-market fees.
- **Crypto:** Binance UTC days. SOL's history is short (2020 on) and holds one huge bull run, which flatters
  holding SOL more than any rule. The Fear & Greed swing rule traded only 9 times in 9 years: too few to judge.
- **Survivorship:** BTC and SOL are winners among coins, which flatters buying and holding them, not the rules.

## All 76 variants

P is the random-timing P (the bootstrap P for unfiltered nights and days). "+F1" means only when the fund is
above its 200-day average, "+F2" only when VIX is below 20, "+F3" only when the coin is above its 200-day average.
The B+H columns: the yearly return (hold; hold at the same risk), the share of time in the market and the worst
drop, and the net a trade at 2 bps a side.

### Night vs day (S1, S2)

| Rule | A: trades, net a trade %, P | B: trades, net a trade %, P | H: trades, net a trade %, P | B+H: trades, net a trade %, P | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % | 2 bps: net a trade % |
|---|---|---|---|---|---|---|---|
| S1 Night SPY | 3758, +0.031, 0.00015 | 4007, +0.007, 0.255 | 750, +0.041, 0.048 | 4757, +0.012, 0.117 | +2.33 (+10.85, +6.97) | 81%, -30 | -0.008 |
| S1 Night SPY+F1 | 2582, +0.045, 0.131 | 2967, +0.014, 0.065 | 690, +0.040, 0.351 | 3657, +0.019, 0.042 | +3.56 (+10.85, +4.21) | 62%, -17 | -0.001 |
| S1 Night SPY+F2 | 2256, +0.022, 0.727 | 2447, -0.003, 0.840 | 614, +0.032, 0.734 | 3061, +0.004, 0.814 | +0.45 (+10.85, +3.38) | 53%, -20 | -0.016 |
| S2 Day SPY | 3759, -0.027, 0.968 | 4007, -0.003, 0.552 | 750, -0.008, 0.589 | 4757, -0.004, 0.558 | -2.05 (+10.85, +8.62) | 19%, -43 | -0.024 |
| S1 Night QQQ | 2216, +0.058, 0.006 | 4007, +0.019, 0.044 | 750, +0.062, 0.025 | 4757, +0.026, 0.009 | +5.74 (+15.32, +9.47) | 81%, -31 | +0.006 |
| S1 Night QQQ+F1 | 1179, +0.056, 0.542 | 3101, +0.031, 0.044 | 680, +0.063, 0.270 | 3781, +0.036, 0.023 | +7.06 (+15.32, +6.94) | 65%, -21 | +0.016 |
| S1 Night QQQ+F2 | 1152, +0.019, 0.839 | 2447, +0.011, 0.741 | 614, +0.052, 0.698 | 3061, +0.019, 0.734 | +2.83 (+15.32, +5.49) | 53%, -23 | -0.001 |
| S2 Day QQQ | 2217, -0.072, 0.981 | 4007, +0.005, 0.339 | 750, -0.021, 0.687 | 4757, +0.001, 0.409 | -1.38 (+15.32, +12.58) | 19%, -44 | -0.019 |
| S1 Night IWM | 1908, +0.050, 0.00070 | 4007, +0.023, 0.042 | 750, +0.051, 0.072 | 4757, +0.028, 0.014 | +6.10 (+8.46, +5.58) | 81%, -31 | +0.008 |
| S1 Night IWM+F1 | 1137, +0.042, 0.701 | 2577, +0.026, 0.286 | 637, +0.073, 0.072 | 3214, +0.036, 0.138 | +5.84 (+8.46, +3.64) | 55%, -17 | +0.016 |
| S1 Night IWM+F2 | 1137, +0.036, 0.920 | 2447, +0.007, 0.911 | 614, +0.054, 0.343 | 3061, +0.016, 0.825 | +2.40 (+8.46, +3.08) | 53%, -25 | -0.004 |
| S2 Day IWM | 1909, -0.048, 0.968 | 4007, -0.024, 0.902 | 750, -0.020, 0.783 | 4757, -0.023, 0.919 | -7.56 (+8.46, +7.38) | 19%, -80 | -0.043 |

### Turn of the month (S3)

| Rule | A: trades, net a trade %, P | B: trades, net a trade %, P | H: trades, net a trade %, P | B+H: trades, net a trade %, P | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % | 2 bps: net a trade % |
|---|---|---|---|---|---|---|---|
| S3 TOM SPY | - | 369, +0.296, 0.077 | 35, +0.234, 0.597 | 405, +0.291, 0.092 | +3.27 (+10.60, +4.81) | 20%, -18 | +0.271 |
| S3 TOM SPY+F1 | - | 259, +0.279, 0.607 | 32, +0.180, 0.763 | 292, +0.268, 0.692 | +2.20 (+10.60, +3.33) | 14%, -15 | +0.248 |
| S3 TOM SPY+F2 | - | 218, +0.143, 0.939 | 32, -0.045, 0.908 | 251, +0.120, 0.976 | +0.81 (+10.60, +2.61) | 12%, -17 | +0.100 |
| S3 TOM QQQ | - | 296, +0.408, 0.080 | 35, +0.321, 0.517 | 332, +0.396, 0.092 | +4.18 (+10.29, +5.39) | 20%, -35 | +0.376 |
| S3 TOM QQQ+F1 | - | 201, +0.313, 0.804 | 32, +0.238, 0.660 | 234, +0.299, 0.843 | +2.29 (+10.29, +3.50) | 14%, -16 | +0.279 |
| S3 TOM QQQ+F2 | - | 168, +0.174, 0.929 | 32, -0.038, 0.851 | 201, +0.136, 0.966 | +0.83 (+10.29, +2.81) | 12%, -15 | +0.116 |
| S3 TOM IWM | - | 282, +0.162, 0.465 | 35, -0.167, 0.860 | 318, +0.135, 0.591 | +1.13 (+8.39, +4.26) | 20%, -28 | +0.114 |
| S3 TOM IWM+F1 | - | 179, +0.136, 0.933 | 30, -0.154, 0.880 | 209, +0.094, 0.965 | +0.52 (+8.39, +2.89) | 13%, -26 | +0.074 |
| S3 TOM IWM+F2 | - | 168, +0.024, 0.965 | 32, -0.469, 0.969 | 201, -0.039, 0.991 | -0.50 (+8.39, +2.72) | 13%, -43 | -0.059 |
| S3 TOM SPX | 155, +0.470, 0.015 | 430, +0.315, 0.021 | 35, +0.219, 0.590 | 466, +0.308, 0.026 | +3.50 (+9.09, +4.19) | 20%, -20 | +0.288 |

### Pre-FOMC (S4, S5)

| Rule | A: trades, net a trade %, P | B: trades, net a trade %, P | H: trades, net a trade %, P | B+H: trades, net a trade %, P | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % | 2 bps: net a trade % |
|---|---|---|---|---|---|---|---|
| S4 FOMC-1 SPY | 137, +0.334, 0.002 | 96, +0.146, 0.151 | 24, -0.124, 0.831 | 120, +0.092, 0.297 | +0.68 (+15.04, +2.71) | 2%, -9 | +0.072 |
| S4 FOMC-1 SPY+F1 | 94, +0.247, 0.027 | 78, +0.074, 0.411 | 22, -0.203, 0.904 | 100, +0.013, 0.650 | +0.06 (+15.04, +2.10) | 2%, -8 | -0.007 |
| S4 FOMC-1 SPY+F2 | 63, +0.214, 0.050 | 69, +0.079, 0.365 | 20, -0.190, 0.882 | 89, +0.019, 0.630 | +0.09 (+15.04, +1.81) | 2%, -7 | -0.001 |
| S5 FOMC-2 SPY | 136, +0.484, 0.00030 | 96, +0.195, 0.144 | 24, -0.197, 0.878 | 120, +0.116, 0.314 | +0.86 (+15.04, +3.07) | 3%, -13 | +0.096 |
| S4 FOMC-1 QQQ | 101, +0.421, 0.020 | 96, +0.264, 0.050 | 24, +0.023, 0.557 | 120, +0.216, 0.087 | +1.65 (+19.08, +3.58) | 2%, -7 | +0.196 |
| S4 FOMC-1 QQQ+F1 | 54, +0.425, 0.039 | 80, +0.227, 0.127 | 22, -0.052, 0.665 | 102, +0.167, 0.219 | +1.09 (+19.08, +2.74) | 2%, -7 | +0.147 |
| S4 FOMC-1 QQQ+F2 | 42, +0.298, 0.079 | 69, +0.194, 0.156 | 20, -0.064, 0.677 | 89, +0.136, 0.279 | +0.77 (+19.08, +2.27) | 2%, -6 | +0.116 |
| S5 FOMC-2 QQQ | 101, +0.575, 0.010 | 96, +0.323, 0.063 | 24, -0.060, 0.665 | 120, +0.246, 0.115 | +1.87 (+19.08, +4.15) | 3%, -11 | +0.226 |
| S4 FOMC-1 IWM | 91, +0.541, 0.00080 | 96, +0.120, 0.252 | 24, -0.117, 0.752 | 120, +0.073, 0.376 | +0.49 (+11.51, +2.48) | 2%, -10 | +0.053 |
| S4 FOMC-1 IWM+F1 | 53, +0.284, 0.092 | 64, -0.034, 0.677 | 20, -0.276, 0.886 | 84, -0.092, 0.832 | -0.55 (+11.51, +1.82) | 2%, -14 | -0.112 |
| S4 FOMC-1 IWM+F2 | 42, +0.344, 0.050 | 69, +0.006, 0.588 | 20, -0.132, 0.751 | 89, -0.025, 0.703 | -0.18 (+11.51, +1.72) | 2%, -8 | -0.045 |
| S5 FOMC-2 IWM | 91, +0.532, 0.007 | 96, +0.251, 0.084 | 24, -0.246, 0.829 | 120, +0.151, 0.207 | +1.09 (+11.51, +2.82) | 3%, -15 | +0.131 |

### CPI and jobs days (S6-S11)

| Rule | A: trades, net a trade %, P | B: trades, net a trade %, P | H: trades, net a trade %, P | B+H: trades, net a trade %, P | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % | 2 bps: net a trade % |
|---|---|---|---|---|---|---|---|
| S6 CPI day SPY | 202, +0.116, 0.116 | 167, -0.009, 0.714 | 35, +0.018, 0.585 | 202, -0.004, 0.727 | -0.13 (+13.72, +3.25) | 3%, -17 | -0.024 |
| S7 CPI follow SPY | 121, +0.041, 0.225 | 92, -0.031, 0.668 | 24, -0.022, 0.516 | 116, -0.029, 0.658 | -0.21 (+13.72, +1.32) | 1%, -9 | -0.049 |
| S8 CPI fade SPY | 77, -0.026, 0.479 | 73, -0.069, 0.763 | 11, -0.055, 0.612 | 84, -0.067, 0.776 | -0.36 (+13.72, +1.84) | 0%, -10 | -0.087 |
| S9 Jobs day SPY | 203, +0.136, 0.078 | 167, +0.088, 0.247 | 35, -0.227, 0.966 | 202, +0.034, 0.520 | +0.33 (+13.72, +3.22) | 4%, -13 | +0.014 |
| S10 Jobs follow SPY | 118, +0.038, 0.220 | 104, +0.011, 0.460 | 24, -0.153, 0.843 | 128, -0.020, 0.623 | -0.17 (+13.72, +1.62) | 1%, -8 | -0.040 |
| S11 Jobs fade SPY | 80, +0.086, 0.199 | 61, +0.049, 0.314 | 11, -0.616, 0.992 | 72, -0.053, 0.696 | -0.25 (+13.72, +1.74) | 0%, -7 | -0.073 |
| S6 CPI day QQQ | 130, +0.157, 0.189 | 167, +0.077, 0.406 | 35, +0.172, 0.301 | 202, +0.093, 0.329 | +1.01 (+18.01, +4.23) | 3%, -15 | +0.073 |
| S7 CPI follow QQQ | 74, -0.058, 0.497 | 100, +0.004, 0.541 | 24, +0.133, 0.225 | 124, +0.029, 0.396 | +0.19 (+18.01, +2.00) | 1%, -8 | +0.009 |
| S8 CPI fade QQQ | 54, +0.446, 0.032 | 66, -0.004, 0.517 | 11, -0.153, 0.657 | 77, -0.025, 0.569 | -0.15 (+18.01, +2.30) | 0%, -12 | -0.045 |
| S9 Jobs day QQQ | 129, +0.197, 0.141 | 167, +0.021, 0.638 | 35, -0.197, 0.895 | 202, -0.017, 0.800 | -0.32 (+18.01, +4.38) | 4%, -18 | -0.037 |
| S10 Jobs follow QQQ | 73, -0.045, 0.442 | 103, +0.072, 0.255 | 24, -0.111, 0.683 | 127, +0.037, 0.357 | +0.24 (+18.01, +2.40) | 1%, -9 | +0.017 |
| S11 Jobs fade QQQ | 53, -0.032, 0.479 | 64, -0.066, 0.678 | 11, -0.871, 0.995 | 75, -0.184, 0.927 | -0.85 (+18.01, +2.42) | 0%, -14 | -0.204 |
| S6 CPI day IWM | 115, +0.192, 0.108 | 167, -0.054, 0.785 | 35, -0.124, 0.805 | 202, -0.066, 0.855 | -0.93 (+10.60, +2.89) | 3%, -28 | -0.086 |
| S7 CPI follow IWM | 63, +0.043, 0.329 | 88, -0.140, 0.843 | 21, -0.273, 0.870 | 109, -0.165, 0.921 | -1.10 (+10.60, +1.59) | 0%, -25 | -0.185 |
| S8 CPI fade IWM | 47, +0.299, 0.053 | 77, -0.028, 0.535 | 14, -0.231, 0.790 | 91, -0.059, 0.630 | -0.36 (+10.60, +1.54) | 0%, -10 | -0.079 |
| S9 Jobs day IWM | 115, -0.029, 0.614 | 167, +0.142, 0.127 | 35, -0.359, 0.977 | 202, +0.055, 0.395 | +0.54 (+10.60, +2.77) | 4%, -19 | +0.035 |
| S10 Jobs follow IWM | 68, -0.207, 0.811 | 103, -0.012, 0.451 | 18, -0.382, 0.928 | 121, -0.067, 0.675 | -0.52 (+10.60, +1.55) | 1%, -12 | -0.087 |
| S11 Jobs fade IWM | 45, -0.177, 0.767 | 62, +0.084, 0.222 | 16, -0.089, 0.633 | 78, +0.049, 0.290 | +0.19 (+10.60, +1.35) | 0%, -5 | +0.029 |

### Crypto day of week and weekend (C1-C8)

| Rule | A: trades, net a trade %, P | B: trades, net a trade %, P | H: trades, net a trade %, P | B+H: trades, net a trade %, P | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % |
|---|---|---|---|---|---|---|
| C1 Mon BTC | 72, -0.093, 0.488 | 256, +0.227, 0.155 | 156, +0.290, 0.012 | 412, +0.251, 0.023 | +9.97 (+42.10, +22.31) | 14%, -50 |
| C2 Tue BTC | 71, -0.369, 0.711 | 257, -0.020, 0.516 | 156, -0.448, 0.954 | 413, -0.181, 0.802 | -11.24 (+42.10, +18.65) | 14%, -70 |
| C3 Wed BTC | 71, -0.196, 0.561 | 257, +0.291, 0.083 | 156, +0.237, 0.024 | 413, +0.270, 0.017 | +11.74 (+42.10, +20.65) | 14%, -39 |
| C4 Thu BTC | 72, -0.274, 0.669 | 257, -0.464, 0.991 | 156, -0.534, 0.987 | 413, -0.491, 0.998 | -25.86 (+42.10, +23.13) | 14%, -91 |
| C5 Fri BTC | 72, +0.051, 0.383 | 256, +0.141, 0.245 | 157, -0.163, 0.597 | 413, +0.025, 0.310 | -1.51 (+42.10, +20.18) | 14%, -59 |
| C6 Sat BTC | 72, +0.207, 0.252 | 256, -0.044, 0.502 | 157, -0.220, 0.665 | 413, -0.111, 0.570 | -6.54 (+42.10, +12.03) | 14%, -54 |
| C7 Sun BTC | 72, -0.094, 0.452 | 256, -0.169, 0.745 | 156, -0.060, 0.349 | 412, -0.128, 0.658 | -8.03 (+42.10, +15.81) | 14%, -56 |
| C8 Weekend BTC | 72, +0.253, 0.261 | 256, -0.016, 0.694 | 156, -0.075, 0.513 | 412, -0.038, 0.672 | -4.48 (+42.10, +19.50) | 29%, -56 |
| C8 Weekend BTC+F3 | 1, +3.083, 0.267 | 140, +0.201, 0.413 | 97, +0.095, 0.249 | 237, +0.158, 0.359 | +3.13 (+42.10, +15.21) | 16%, -44 |
| C1 Mon SOL | - | 172, -0.006, 0.727 | 156, +0.006, 0.387 | 328, -0.001, 0.659 | -9.22 (+66.33, +41.78) | 14%, -82 |
| C2 Tue SOL | - | 173, +0.142, 0.576 | 156, -0.669, 0.968 | 329, -0.242, 0.853 | -17.80 (+66.33, +35.92) | 14%, -77 |
| C3 Wed SOL | - | 173, +0.252, 0.675 | 156, +0.380, 0.059 | 329, +0.313, 0.357 | +2.34 (+66.33, +47.72) | 14%, -78 |
| C4 Thu SOL | - | 173, -0.062, 0.759 | 156, -0.387, 0.840 | 329, -0.217, 0.868 | -18.59 (+66.33, +41.13) | 14%, -80 |
| C5 Fri SOL | - | 172, +0.646, 0.272 | 157, +0.010, 0.375 | 329, +0.342, 0.251 | +7.83 (+66.33, +43.83) | 14%, -72 |
| C6 Sat SOL | - | 172, +0.403, 0.366 | 157, -0.060, 0.419 | 329, +0.182, 0.347 | +3.17 (+66.33, +34.67) | 14%, -41 |
| C7 Sun SOL | - | 172, +0.762, 0.146 | 156, +0.026, 0.333 | 328, +0.412, 0.130 | +15.83 (+66.33, +36.12) | 14%, -50 |
| C8 Weekend SOL | - | 172, +1.326, 0.130 | 156, +0.160, 0.296 | 328, +0.772, 0.110 | +33.00 (+66.33, +47.74) | 29%, -46 |
| C8 Weekend SOL+F3 | - | 69, +2.452, 0.084 | 84, +0.590, 0.110 | 153, +1.430, 0.049 | +33.32 (+66.33, +33.55) | 13%, -41 |

### Crypto Fear & Greed (C9, C10)

| Rule | A: trades, net a trade %, P | B: trades, net a trade %, P | H: trades, net a trade %, P | B+H: trades, net a trade %, P | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % |
|---|---|---|---|---|---|---|
| C9 Fear-in BTC | - | 85, +0.589, 0.452 | 25, +0.115, 0.603 | 110, +0.482, 0.484 | +2.91 (+22.05, +17.76) | 22%, -55 |
| C10 Fear-to-greed BTC | - | 5, -5.270, 0.955 | 5, +7.913, 0.496 | 9, +0.726, 0.868 | -1.25 (+22.05, +21.53) | 70%, -78 |
| C9 Fear-in BTC+F3 | - | 17, -0.049, 0.582 | 3, +4.827, 0.019 | 20, +0.682, 0.300 | +0.98 (+22.05, +6.07) | 1%, -30 |
| C9 Fear-in SOL | - | 43, -2.026, 0.951 | 25, +1.368, 0.329 | 68, -0.778, 0.886 | -16.99 (+66.33, +48.49) | 20%, -83 |
| C10 Fear-to-greed SOL | - | 3, -24.000, 0.976 | 5, +13.234, 0.397 | 7, -7.513, 0.896 | -13.11 (+66.33, +63.89) | 61%, -96 |
| C9 Fear-in SOL+F3 | - | 21, -0.706, 0.745 | 3, +1.460, 0.272 | 24, -0.435, 0.769 | -5.14 (+66.33, +33.86) | 4%, -56 |

Notes: in the mask rules (nights, Fear & Greed, the filtered night and weekend rules), a trade cut by the
B/H boundary counts in both periods, so B + H can exceed B+H by one. In the event rules, a window crossing the
boundary is dropped from both B and H but kept in B+H, so B + H can be one less. BTC's buy-and-hold differs between the weekday table (from 2019) and the Fear & Greed table
(from Feb 2018). "C8 Weekend BTC+F3" before 2019 traded once (BTC was below its average for almost all of 2018).

## Exposure

None. Nothing here touches the bot, its journal, its coins or any memecoin result. The "-5% a trade" for the bot
is the figure from the brief, not recomputed.

## Files and how to rerun

- `PLAN.md`: the plan, fixed first, and amendment 1.
- `fetch.sh`: downloads every input into a scratch folder (each source in its own new folder; ~5 minutes, ~8 MB).
- `clean.py`: parses and checks the downloads (prices and dates only), writes cleaned files to scratch and
  `data/` here: `fomc_dates.csv`, `cpi_dates.csv`, `jobs_dates.csv`, `data_checks.json`.
- `selftest.py`: the mechanics check on synthetic prices with planted effects.
- `study.py`: every rule, benchmark and test; `--stage pre` (data cut at 2023-11-30) and `--stage final`.
- `report.py`: prints the tables above from a results file (`--yearly`, `--macro` for more).
- `night_costs.py`: the night/day table at 0 and 0.5 bp (context only, not a registered test).
- `results_pre.json` (the first run) and `results_final.json` (the holdout run): every number above, per variant
  and period (no price data; Yahoo's terms don't allow redistributing it).

Rerun (about 6 minutes; one core):

    S=<scratch folder>; D=research/quant/round5/calendar; PY=/home/user/ClaudeBot/.venv/bin/python
    bash $D/fetch.sh $S/data
    $PY -I $D/clean.py --data $S/data --out $S/clean --repo $D
    $PY -I $D/selftest.py --work $S/selftest --repo $D
    $PY -I $D/study.py --clean $S/clean --repo $D --stage pre
    $PY -I $D/study.py --clean $S/clean --repo $D --stage final
    $PY -I $D/report.py $D/results_final.json --yearly --macro
    $PY -I $D/night_costs.py $D/study.py $S/clean

A rerun downloads data up to its own day, so later numbers will differ a little, and the holdout won't be fresh.
