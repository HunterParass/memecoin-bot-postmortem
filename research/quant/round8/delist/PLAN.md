# Shorting (or selling) after Binance's warning notices: the plan, fixed before any price was read (Nov 30, 2026)

The question: when Binance announces it will delist a coin, or puts a "Monitoring Tag" on it (its formal warning),
the coin usually drops. Does it keep sliding afterwards, slowly enough for a follower to act? Concretely: does
shorting the coin's perpetual future from a realistic delay (1 hour, or the next day's close) until the delisting
date or 30 days later make money after fees, slippage, funding and squeezes, more than the same coins do on random
days, on events not used to choose the rule? Does buying coins whose Monitoring Tag is removed beat random days? And
for a plain holder: when Binance announces a delisting, did selling within the hour beat waiting?

Written after collecting the announcement lists, building the event table and checking which price files exist (file
lists and HEAD requests only), and before any price, volume or funding figure was read for any event coin. Later
changes go in the Amendments table at the end with the time and whether any of their data had been read.

What I knew before writing this (on record): the common claim that delisted coins "dump on the announcement" (general
knowledge, no figures from this data); the round 7 listings study (research/quant/round7/listings), whose result was
that the move is over within about a second. I have not seen any price data for these events.

## Data (public, keyless, about one request a second, generic User-Agent "research-script")

**Announcements** (fetch_announcements.py, candidates.py, events.py)

| Source | What | Used for |
|---|---|---|
| Binance CMS article list API (www.binance.com/bapi/composite/v1/public/cms/article/list/query), catalogs 161 "Delisting" (447 articles) and 49 "Latest Binance News" (4,534) | title, releaseDate in ms | the event list and T |
| Binance CMS article detail API (.../cms/article/detail/query?articleCode=...) | the article body | the coins and the time spot trading stops |
| Tree of Alpha news history (news.treeofalpha.com/api/history?source=Binance EN), 9,703 posts since Jul 2020 | when that public feed first had each post, ms; its price fields are dropped by the download script | checking releaseDate; 5 warning posts (2020, and TORN 2023) that the CMS list no longer shows |

Check of T: on the 81 candidate posts found in both, the feed is later than releaseDate by a median of 3.3 s
(0.2 - 20.4 s), never earlier. So T = releaseDate (Binance's own time); for the 5 feed-only posts (four 2020
delistings and the May 2023 TORN move), T = the feed's time (a few seconds late at most).

**The events** (events.csv: one row per (announcement, coin); events_excluded.csv: everything dropped, with why;
hand-checked against the titles and bodies; no price seen):

| Type | Definition (from the title) | Fit (2019-01-01 - 2023-11-30) | Holdout (2023-12-01 - 2026-10-31) |
|---|---|---|---|
| D | "Binance Will Delist X, Y ..." and "... Vote to Delist Results and Will Delist ..." (spot, all pairs). The delisting time (when spot trading stops) is read from the body (e.g. "cease trading ... at 2024-02-20 03:00 (UTC)"); for GFT a later notice moved it earlier (2024-12-03 08:00), and that later time is used | 73 coins, 25 announcements | 114 coins, 25 announcements |
| M+ | a warning tag added to a coin already trading: "Will Extend the Monitoring Tag to Include ..."; before the Monitoring Tag existed (Jul 2023), its predecessor, moves of trading coins "into the Innovation Zone" (Oct 2020: BEL, BZRX, CREAM, SUSHI, WING, WNXM; May 2023: 18 coins; May 2023: TORN) | 29 coins, 4 announcements | 128 coins, 24 announcements |
| M- | "... Remove the Monitoring Tag for ..." | 0 | 8 coins, 5 announcements |
| S- | "... Remove the Seed Tag for ..." (reported only, not tested) | 0 | 26 coins, 8 announcements |

Excluded (28 rows, events_excluded.csv): stablecoins, fiat and pegged tokens (VAI, IDRT, SUSD, RENBTC, USDP, AEUR,
XAUT; ZAR pairs; the EEA stablecoin pairs), token migrations (COVER-old 2020, MCO 2020), "update" notices, futures
notices, the 2023 tag introduction (no coin), 3 listings with a Seed Tag, the 2023 move of four coins *out* of the
Innovation Zone (they were placed there at listing: not a warning removal), the 2018 delisting (before 2019), and
**ACT (blinding: a pump.fun token, mint ending in "pump"), 1 event**. The 8 events of 2026-11-20 (period "after")
fall after the holdout and are never fetched.

**Blinding (kept):** no token created on pump.fun (the list in events.py; ACT is the only one among the event coins;
none of the others is a Solana "pump" mint or launched on pump.fun), so no event on or after 2026-10-17 involves
one. Nothing about the owner's bot is opened.

**Prices** (fetch_prices.py; raw files go to a new empty scratch folder each, are read and deleted)

1. **The home series H (spot, 1-hour bars, US$):** Binance spot 1h klines (data.binance.vision monthly files) for the
   coin's USDT pair, else BUSD (taken as US$), else BTC or ETH pair times BTCUSDT / ETHUSDT's 1h close; over
   [T - 200 days, T + 32 days]. After Binance spot stops trading the coin, **Gate spot** (download.gatedata.org monthly
   trade files, COIN_USDT, made into 1h bars) is chain-linked on at the last hour both traded, only if Gate's price at
   T - 24 h is within x0.8 - x1.25 of Binance's (the same token); else H ends with Binance.
2. **The minute series (spot):** Binance spot 1m klines over [T - 60 min, T + 48 h] (daily files where they exist,
   else the monthly file).
3. **The short series P (perpetual):** the first of (a) Binance USD-M perpetual (COINUSDT or 1000COINUSDT),
   (b) Bybit USDT perpetual (public.bybit.com/trading daily trade files), (c) Gate USDT perpetual (download.gatedata.org
   futures_usdt monthly trade files) that has a trade in the 10 minutes after the entry time and had traded 24 h before
   it. 1m bars around the entry, 1h bars over [T - 8 days, exit + 1 day].
   **Funding:** Binance's fundingRate monthly files; Gate's funding_updates monthly files; Bybit has no keyless
   funding archive, so a Bybit short uses the same coin's Binance or Gate funding at the same times where one exists,
   else **0.3% a day charged to the short** (about -0.1% per 8 h; how many used it is reported).
   OKX is not used (one more venue; its archive is not needed if the three above cover most perpetuals).
   **No perpetual at the entry time: the event is "not tradeable" for the short variants** (counted). Margin borrowing
   is not modelled (Binance's margin desks usually drop a coin before or at its delisting notice).
4. **T-bills:** the US Treasury's daily 13-week bill rate (home.treasury.gov daily_treasury_bill_rates CSV, by year).
5. **Comparisons:** BTCUSDT and SOLUSDT daily klines (data.binance.vision) for holding BTC/SOL over the holdout.

   Missing funding records inside a hold (e.g. November 2026 has no monthly file yet, and Binance's futures API
   refuses this machine): if at least a third of the hold's 8-hour slots have a record, the funding received is scaled
   up to the whole hold; otherwise the 0.3%-a-day charge applies. Gate's archive gives the rate in force each minute;
   the rate in the minute before each 8-hour settlement is used (a contract on 4-hour or 1-hour funding is
   undercounted: a limit). Gate's perpetual trade files count contracts: the US$ volume uses the contract size from
   Gate's API where it answers; else the volume is unknown and the widest slippage tier (0.50%) applies.

**Before any price, the file lists say** (universe.csv; a symbol existing somewhere, not yet trading at the entry):

| Type, period | Events | Binance spot symbol (BTC/ETH pair only) | Binance perp | Bybit perp | Gate perp file in T's month | any perp | Gate spot file in T's month |
|---|---|---|---|---|---|---|---|
| D, fit | 73 | 72 (44) | 7 | 7 | 9 | 12 | 38 |
| D, holdout | 114 | 114 (0) | 70 | 73 | 66 | 82 | 104 |
| M+, fit | 29 | 29 (0) | 15 | 16 | 11 | 19 | 23 |
| M+, holdout | 128 | 128 (0) | 90 | 92 | 81 | 98 | 117 |
| M-, holdout | 8 | 8 (0) | 8 | 8 | 5 | 8 | 8 |
| S-, holdout | 26 | 26 (0) | 26 | 26 | 26 | 26 | 26 |

So the short rules have at most about 12 fit trades for D (few perpetuals existed for 2019-2021's delisted coins) and
the fit check of V1/V2 may not apply (it needs 10 trades); V4 has 8 events in all, below the 20 the bar needs, so V4
**cannot pass** (it is still scored and reported, as registered in the brief).

## The clock and fills

- T = the announcement time (ms). p0 = the close of the last whole minute before T (minute series).
- **A fill at time t:** on 1m bars, the open of the first minute starting at or after t that has a trade, within
  10 minutes (else no fill: the event is counted as "no fill"); on 1h bars (exits), the open of the first hour
  starting at or after t that has a trade within 6 hours (else the last close before t, counted as stale).
- **The path** p(t)/p0 - 1 on H (closes) at t = -7 d, -1 d, -1 h, then on the minute series +1, +5, +15, +60 min,
  then on H the next day's close (00:00 UTC of T's day + 2), +7 d, +14 d, +30 d, and for D the delisting time.

## The rules: k = 5 frozen tests

| | Event | Trade | Entry | Exit |
|---|---|---|---|---|
| V1 | D | short the perpetual (P) | T + 60 min | the delisting time (spot trading stops) |
| V2 | D | short the perpetual (P) | the next day's close: 00:00 UTC two calendar days after T's date | the delisting time; if the entry is later than 1 h before it, "too late" (counted) |
| V3 | M+ | short the perpetual (P) | T + 60 min | entry + 30 days |
| V4 | M- | buy spot on Binance | T + 60 min | entry + 30 days (or Binance's last hour of trading if it stops sooner) |
| V5 | D | the holder: sell spot on Binance at T + 60 min instead of selling in the last hour before trading stops (D - 60 min) | | value = loss avoided = 1 - p(D - 60 min)(1 - c) / (p(T + 60 min)(1 - c) x (1 + T-bill over the wait)) |

**If the short venue stops trading before the planned exit** (its own delisting), the short is closed at its last
trade (a forced close, counted). **Squeezes:** the worst rise against the short (the highest 1h high over the hold /
entry - 1) is reported for every trade; with 1x margin a rise of +90% or more liquidates the position: **net = -100%**.

## Costs (fixed now)

- **Fees** per side: spot 0.10%, perpetual 0.05% (taker, base tier).
- **Slippage** per side by the coin's mean daily US$ volume on the venue traded, over [T - 8 d, T - 1 d]: $100 M or
  more: 0.05%; $10 - 100 M: 0.10%; $1 - 10 M: 0.20%; under $1 M: 0.50%. **Widened after a delisting notice:** x2 for
  every fill after T on a D event (the book thins out; the exit at the delisting time is the thinnest). Stress line
  (reported, not tested): slippage doubled again.
- **Short:** net = (p_in(1 - c_in) - p_out(1 + c_out)) / p_in + funding received, where funding received = the sum of
  the funding rates over the funding times in (entry, exit], each times p(t)/p_in (positive rates pay the short).
- **Long:** net = p_out(1 - c_out) / (p_in(1 + c_in)) - 1.
- Example: a $3 M-a-day coin shorted after a delisting notice: 0.05 + 0.4 in, 0.05 + 0.4 out = 0.9% round trip,
  plus funding.

## The nulls

- **Random days (same coins):** for each event, 50 entry times drawn uniformly in [T - 180 d, T - 10 d - hold]
  (seed 7; hold = the event's planned hold), skipping times within 30 days after another event of the same coin, on the
  home series H, with the event's own fees and slippage and no funding (conservative for the rule: funding is charged
  only to the event trade). The path's null: the same offsets from 20 random times in [T - 180 d, T - 40 d]
  (seed 11). A null short earns -(p_out/p_in - 1) less costs; V4's null is a long; V5's null is the same "sell now
  vs sell at the end of the hold". Lift = event net - the mean of its null draws.
- **Uncentred position (path-dependent check):** 20,000 null portfolios, each drawing one random day per event (seed
  7); P_null = (number of null portfolio means >= the observed mean + 1) / 20,001: the share of random-day portfolios
  at least as good.
- **T-bills:** the 13-week bill rate at entry over the mean hold.

## The split and the bar

- **Fit: events 2019-01-01 to 2023-11-30.** Nothing is tuned on it (every rule above is fixed); it is the first look,
  and only mechanics may change after it (Amendments, logged). **Holdout: 2023-12-01 to 2026-10-31, scored once.**
- **A variant passes only if, on the holdout:** at least 20 trades; mean net > 0 with **P_boot < 0.05/5 = 0.01**
  (block bootstrap: 20,000 resamples of calendar months of entry, with replacement, seed 7; P = share of resampled
  means <= 0, (count + 1)/20,001); **P_null < 0.01** and mean lift > 0 (it beats the same coins on random days);
  mean net > the T-bill return over the mean hold; the mean without the single best trade > 0; and on the fit period
  its mean net > 0 (where the fit has at least 10 trades; V4 has none). Anything else is "no".

## What gets reported

1. The average (mean and median) path from -7 days to +30 days around each event type, by year, with the random-day
   null; how much of the move to the delisting time is already done at +1, +5, +15, +60 minutes and the next day's
   close (a race?), as a ratio of means.
2. How many events were tradeable (perpetual venue at the entry; forced closes; liquidations).
3. The 5 rules' net results, fit and holdout, against the bar; the worst squeezes; the stress line.
4. Reported only, never tested: a grid of delays (5 min, 1 h, next day's close) x exits (delisting time, +7 d, +30 d)
   for D shorts and (7 d, 30 d) for M+ shorts; the Seed Tag removals' path.
5. Dollars on $2,000 (split equally across an announcement's coins), events a year; holding BTC/SOL, staking SOL
   (~5% a year), T-bills and the memecoin rule (~-5% a trade).
6. The holder's lesson: when Binance announces a delisting, did selling within the hour beat waiting? (V5, by year.)
7. If something passes: a forward paper test to propose (nothing built) and a risk warning on shorting.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-11-30 23:51 | **Same token on the perpetual venues** (as for Gate spot): a perpetual is used only if its price 24 h before the entry is within x0.8 - x1.25 of the home spot price (or of 1000x it, for "1000X" contracts). Reason: today's symbol lists include later tokens reusing old tickers (e.g. Bybit's FUELUSDT is a 2024 token, not 2020's Etherparty). Bybit day files are fetched only if the days of T - 1 d and T exist. | Yes (nothing scored; the fetch had stored 9 fit events, no perpetual among them). |
| 2026-11-30 23:51 | For coins whose Binance pair is BTC or ETH (44 fit delistings, 2019-21) the minute series is in BTC/ETH: the path's minute points are measured from the minute series' own p0, its hourly points from the US$ hourly series' price at the start of T's hour; V5's sale at T + 1 h is priced on the US$ hourly series (the first hour starting at or after T + 1 h). Requests are spaced to about one a second. | Yes (nothing scored). |
| 2026-11-30 23:58 | **The home pair:** if the universe's Binance pair has no trade in the day before T (a symbol folder can exist for months the pair did not trade, e.g. CREAMUSDT in Oct 2020), the coin's other pairs are tried in the order USDT, BUSD, BTC, ETH, BNB (BNB pairs x BNBUSDT). Seen: one fit event (CREAM, Oct 2020) had no home series; it is fetched again. | Yes (nothing scored). |
| 2026-12-01 00:15 | **The fit stage ran** (score.py --stage fit -> results_fit.json; 102 fit events) and I read its tables. | - (fit only) |
| 2026-12-01 00:23 | **Added a depth check (makes the bar stricter, never looser):** for each rule, the result again on only the trades whose venue traded at least $200,000 a day (100x a $2,000 order) in the week before T (unknown volume = fails). A rule that passes the registered bar but whose holdout depth-checked trades number under 20 or lose on average is labelled "PASS on paper only (too thin to trade)". Reason: the fit's delisting shorts were mostly on Gate perpetuals trading $2,000 - $800,000 a day (BCD $3,250 a day), where a $2,000 short is not realistic at the next trade's price. | Yes for the holdout (nothing after 2023-11-30 scored); after reading the fit results. |
| 2026-12-01 01:41 | **The holdout was scored, once** (score.py --stage all -> results.json, events_scored.csv, paths.csv). Nothing was changed afterwards. | - |
