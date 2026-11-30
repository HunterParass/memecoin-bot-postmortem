# Calendar and macro-event effects: the plan, fixed before any return was computed (Nov 29, 2026)

The owner asked what else could work besides the memecoin rule, including trading on political and macro news.
The question here: **do the best-known calendar and macro-event effects still pay after costs on the years they were
not found on?** Daily data only, public and keyless, long only (all in or all in cash), nothing built or traded.

Written before any price history was downloaded. Only the event calendars (dates, no prices) had been read, to fix
the date rules below; probing which sources answer showed a handful of recent prices (SPY's last four days, VIX's
last two), and no return of any kind had been computed. Nothing below changes once returns are computed; anything added later goes in the Amendments
section at the end, marked with when and why.

Not covered here: the first 5-minute candle of the US open (another agent, research/quant/round5/orb).

## 1. Data (public, keyless, read gently; raw files stay in a scratch folder)

| What | Source | Expected span |
|---|---|---|
| SPY, QQQ, IWM daily open/high/low/close (split-adjusted), dividends | Yahoo Finance chart API, `https://query2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | SPY 1993-01-29, QQQ 1999-03-10, IWM 2000-05-26 to 2026-11-27 |
| Second source for the check | stockanalysis.com's public history API (`/api/symbol/e/<t>/history?range=10Y&period=Daily`) | ~2021-11 to 2026-11 |
| S&P 500 index close (turn of the month before 1993 only) | CBOE, `https://cdn.cboe.com/api/global/us_indices/daily_prices/SPX_History.csv` | 1975 on |
| VIX daily close (filter) | CBOE, `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` | 1990 on |
| BTC, SOL daily candles (UTC days) | Binance public data, `https://data.binance.vision/data/spot/monthly/klines/<SYM>/1d/` (+ the daily folder for the last month) | BTCUSDT 2017-08-17, SOLUSDT 2020-08-11 on |
| Crypto Fear & Greed index | alternative.me, `https://api.alternative.me/fng/?limit=0` | 2018-02-01 on |
| FOMC scheduled meetings | Federal Reserve, `https://www.federalreserve.gov/monetarypolicy/fomchistorical<YYYY>.htm` (1994-2020) and `.../fomccalendars.htm` (2021 on) | 1994 on |
| CPI and Employment Situation (jobs report) release dates | ALFRED (St. Louis Fed's archive of release dates), `https://alfred.stlouisfed.org/release/downloaddates?rid=10&ff=txt` (CPI) and `rid=50` (jobs) | 1949 / 1955 on |
| 3-month T-bill rate (idle cash, extra column only) | FRED, `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3` | 1954 on |

Why not the sources the brief suggested: Stooq now answers scripts with a browser proof-of-work check, and the
Bureau of Labor Statistics refuses automated readers; neither is worked around. ALFRED records BLS's own release dates.

**Checks (prices only, before any return):** rows with a missing price are dropped; days whose open is outside
[low, high] are counted; per year, the share of days whose open equals the previous close exactly (a sign of a
stale open). **Data rule fixed now:** for any instrument-year where more than 20% of opens equal the previous close,
or more than 1% of opens fall outside [low, high], the strategies that use the open (night, day, FOMC-2, the
follow/fade rules) skip that year for that instrument; close-to-close strategies keep it. Yahoo against
stockanalysis on every common day since 2021-11 (open and close; agreement within 0.05%), and SPY's close-to-close
moves against the SPX index's (correlation, days that differ by more than 0.5 points). Binance: missing days counted.

**Event dates, fixed rules:**
- FOMC: every scheduled meeting in the Fed's archive; the announcement day is the meeting's last day. Conference
  calls, "(unscheduled)", "(cancelled)" and "(notation vote)" entries are dropped. From the Sept 27, 1994 meeting
  (the start of Lucca and Moench's sample). Meetings after the data end are dropped.
- CPI: one date a calendar month from ALFRED's list; where a month lists two or more dates, keep the LATEST (the
  extra February date is the seasonal-factor revision a few days before the January CPI).
- Jobs report: one date a month; where a month lists two or more, keep the EARLIEST (the extras are corrections and
  benchmark notices later in the month).
- A release on a day the stock market is closed (e.g. a Good Friday jobs report) moves to the next trading day.

## 2. Periods: before publication, after, and the last 3 years scored once

The holdout **H = 2023-12-01 to the data end** (about 3 years) for every family. It is computed once, in a final
run, after the first run (A and B only) has been written down and committed; no rule changes after that.

| Family | Published or popular | A: before | B: after, to 2023-11-30 |
|---|---|---|---|
| Night vs day | Cooper, Cliff and Gulen, "Like night and day" (first circulated 2008) | start to 2007-12-31 | 2008-01-01 on |
| Turn of the month | Ariel (1987), Lakonishok and Smidt (1988) | 1975 to 1987-12-31 (SPX index only) | 1988-01-01 on (SPY/QQQ/IWM are all B) |
| Pre-FOMC drift | Lucca and Moench, NY Fed Staff Report 512 (Sept 2011; J. Finance 2015) | 1994-09-27 to 2011-09-30 | 2011-10-01 on |
| CPI and jobs days | Savor and Wilson (sample to 2009; JFQA 2013) | start to 2009-12-31 | 2010-01-01 on |
| Crypto day of week, weekend | Caporale and Plastun (Finance Research Letters 2019) | BTC 2017-08-17 to 2018-12-31 (SOL has none) | 2019-01-01 on |
| Fear & Greed | the index itself launched Feb 2018 | none | 2018-02-01 on |

**"Out of sample" = B and H together (B+H).** That is where the bar is applied. A is shown for comparison only.

## 3. The rules (long only, 100% in when in, cash otherwise)

Stocks, on SPY, QQQ and IWM (days are the instrument's own trading days; dividends credited on the ex-date to
whoever held at the previous close):
- **S1 Night:** buy at the close, sell at the next open, every trading day.
- **S2 Day:** buy at the open, sell at the close, every trading day.
- **S3 Turn of the month:** buy at the close of the trading day before the month's last trading day; sell at the
  close of the next month's 3rd trading day (holds the last day and the first 3: four days). Also on the SPX index.
- **S4 FOMC-1:** buy at the close of the trading day before the announcement day; sell at the close of the
  announcement day.
- **S5 FOMC-2:** buy at the open of the trading day before the announcement day; sell at the close of the
  announcement day ("the day before and the day of"; daily data has no 2 pm price, so "the morning of" can't be
  isolated: the 2 pm reaction is inside both, and Lucca and Moench found it averages about zero).
- **S6 CPI day:** buy at the close before the release day, sell at the close of the release day (CPI comes out at
  8:30 am New York time, before the open).
- **S7 CPI follow:** on a release day, if the open (dividend-adjusted) is above the previous close, buy at the open
  and sell at the close; otherwise no trade.
- **S8 CPI fade:** on a release day, if the open is below the previous close, buy at the open and sell at the close.
- **S9, S10, S11:** the same three for jobs-report days.

Crypto, on BTCUSDT and SOLUSDT (Binance UTC days; open 00:00, close 24:00):
- **C1-C7 Day of week:** buy at the open of that weekday, sell at its close, every week (7 rules a coin).
- **C8 Weekend:** buy at Saturday's open, sell at Sunday's close.
- **C9 Fear-in:** hold on day D (open to close) when the index value dated D-1 is below 25 ("extreme fear");
  consecutive days are one trade. A missing value carries the last one forward up to 3 days, else out.
- **C10 Fear-to-greed:** when flat, buy at the open of day D if the value dated D-1 is below 25; when in, sell at the
  open of day D if the value dated D-1 is above 75 ("extreme greed").

(The value dated D-1 is used to trade on day D: a one-day lag, so nothing is used before it was published.)

## 4. Filters: 3 of the 5 allowed, fixed now; no other filter will be added

Each filter is read at the close of the trading day before the day the entry order is placed.
- **F1 Trend (stocks):** only enter when the instrument's close is above its 200-trading-day average.
- **F2 Calm (stocks):** only enter when the VIX close is below 20.
- **F3 Trend (crypto):** only enter when the coin's close is above its 200-day average.

Applied to: F1 and F2 on S1, S3 and S4 (SPY, QQQ, IWM); F3 on C8 and C9 (BTC, SOL). Before an average has 200
values the filtered rule does not trade. (S1 filtered: a night is held only if the filter passed at the close of
the day before the buy.)

## 5. Costs

- Stocks: commission 0; **1 bp a side** (the base: generous for older years, about fair for today's SPY, whose spread
  is a cent on ~$700 plus the closing and opening auctions' impact); **2 bps a side** as the stress test. A round trip
  multiplies the gross return by (1 - c) / (1 + c).
- Crypto: Binance's standard spot fee, **0.1% a side** (0.075% with the BNB discount is not used); the BTC and SOL
  spreads (~0.01%) sit inside that.
- Idle cash earns 0 in the main tables. One extra column adds the 3-month T-bill rate on the days out (FRED DTB3).

## 6. Benchmarks and the bar

- **Buy and hold** of the same instrument over the same period (dividends in), and buy and hold **scaled to the same
  risk**: its daily returns times (the strategy's volatility / buy and hold's), the rest in cash at 0.
- **Random timing:** 20,000 draws (seed 20261129) of the same trades placed at random, same lengths, same costs:
  - turn of the month: for each month, a 4-day window starting on a random trading day of that month;
  - FOMC, CPI, jobs (S4-S11): for each event, a random trading day of the same calendar year that is not an event
    day of that type, with the strategy's own window shape (S7/S8: an open-to-close day, unconditional);
  - day of week and weekend: for each week, a random start day of that week, the same window length;
  - Fear & Greed and all filtered rules: the in-market days shifted by a random offset (wrapping around, at least 20
    days from zero), keeping how many days and how they cluster; filtered event rules place their surviving
    events at random as above.
  The statistic is the total net log return over the period; P = (1 + draws at least as good) / 20,001.
- **S1 and S2 unfiltered** are always in, so random timing does not apply: their P is the share of 20,000
  moving-block bootstrap means (blocks of 20 days) of the net nightly (daily) return at or below 0.
- **Variants:** S1, S2 x 3 = 6; S3 x 4 = 4; S4, S5 x 3 = 6; S6-S8 x 3 = 9; S9-S11 x 3 = 9; C1-C7 x 2 = 14; C8 x 2 = 2;
  C9, C10 x 2 = 4; filters 18 + 4 = 22. **k = 76.** The bar: **P < 0.05 / 76 = 0.00066**, on B+H.
- **Verdict for each rule:**
  - "Still works after costs": passes the bar on B+H, its net mean a trade is above 0 on B+H **and** on H alone.
  - "Worth doing instead of an index fund": also beats buy and hold scaled to the same risk on B+H (annual return).
  - A rule that passes only at 1 bp and not at 2 bps a side is reported as fragile.

## 7. What gets reported

For every variant and period (A, B, H, B+H): trades, share of time in the market (S1/S2: share of clock hours;
others: share of trading days, or of calendar days for crypto), mean and median net return a trade, share of
winning trades, annual return (compounded), annual volatility, Sharpe ratio (cash at 0), worst drawdown, buy and hold
and buy and hold at the same risk, the random-timing P and the bootstrap P. Yearly net returns for the main rules.
The 2 bps stress. Descriptive extras for the macro days: the share of up days and the average size of the move
(absolute) against other days, and the follow rule applied to all other days for comparison.

The answer then compares the survivors (if any) with an index fund (buy and hold), staking SOL (~5% a year, round 4)
and the bot's memecoin rule (about -5% a trade today), and describes what trading one would take in practice.

## 8. Honesty notes written in advance

- About 76 variants: by luck alone, ~4 of them should show P < 0.05. The bar is there for that.
- Published effects usually shrink after publication (McLean and Pontiff, J. Finance 2016: about a third smaller on
  average). Expect weaker numbers on B+H than in the papers.
- I know the broad market history to mid-2026 (e.g. that stocks rose in 2024-2025) from general knowledge, so the
  holdout is not unknown to me in that sense; no rule above was fitted to it, and no return on it is computed until
  the final run.
- No blinded memecoin data is used or touched (none of this involves the bot or its coins).

## Amendments

**1. Nov 30, ~00:20 UTC, after the data checks, before any return was computed.**
- FOMC dates: the Fed's 2003 archive lists a "September 15 Meeting" and a "September 16 Meeting" (the statement is
  on the 16th). Archive meetings 2 days apart or less are merged into one, ending on the later day (one event).
  The parser also reads the archive's "Jan/Feb 31-1" style headers (2017-2018), which it first missed. Result: 266
  dates from 1994-09-27 (8 a year; 1994 has 3 from Sept 27; 2020 has 7: the March meeting was cancelled and
  replaced by an unscheduled one, both dropped as registered).
- Clarifications of section 6 (no change of intent): the random-offset shift is used for S1 filtered, C8 filtered
  (weekend + trend), C9, C10 and C9 filtered; the filtered turn-of-the-month and FOMC rules place their surviving
  events at random. F3 (crypto) is read at the close of day D-1, which is the instant of the 00:00 UTC entry (the
  coin trades around the clock; a bot needs seconds); the stock filters are read a day earlier because a closing
  order must be in before the close.
- A trade whose window crosses a period boundary is dropped from event rules (at most one a boundary); in the
  mask rules (S1, C9, C10 and the shifted filtered rules) it is cut at the boundary.
- Data checks (data/data_checks.json): no year of SPY, QQQ or IWM fails the open rule (stale opens at most 14% in
  1993, 0-7% after; no open outside the day's range), so no year is skipped. Yahoo and stockanalysis agree on every
  common day since 2021-11-29 (1,255 days a fund; opens and closes within 0.003%). SPY's daily moves against the
  SPX index's: correlation 0.984; 288 days differ by more than 0.5 points, almost all 1997-2002 and 2008 (SPY then
  closed at 4:15 pm on the AMEX, after the index's 4:00 pm close), none 2010-2019. CBOE's SPX value for 2026-06-26
  looks off (SPX/SPY ratio 10.09 against ~10.03 either side); it is in no turn-of-the-month window. Binance: no
  missing day for BTC (2017-08-17 to 2026-11-28) or SOL (2020-08-11 on). Fear & Greed: 4 missing days (Apr 14-16,
  2018; Oct 26, 2024), carried forward as registered. CPI's 1996-02-01 date is dropped by the "latest in the month"
  rule (February 1996 lists two dates after the 1995-96 shutdown); kept as registered.
