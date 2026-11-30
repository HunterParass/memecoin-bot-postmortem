# Buying on exchange listing announcements: the plan, fixed before any return was computed (Nov 30, 2026)

The question: when a big exchange (Upbit, Binance, Coinbase) announces it will list a coin, the coin often jumps on
the exchanges where it already trades. Could a bot that reads the announcement and buys on another venue N seconds
later make money after costs, on years it wasn't tuned on? How fast does the move happen, and has it shrunk?

Written after collecting the announcement lists, counting events and checking which price files exist, and before
any price was read for any event. Nothing below changes once scoring starts; later changes go in the Amendments
table at the end with the time and whether any of their data had been read.

What I had seen before writing this (so it is on record): a third-party table's README (github.com/pianist161/
crypto-exchange-listings) quotes median moves after announcements for Nov 2024 - Nov 2026 (e.g. Upbit listings
+17.9% at 5 minutes, Binance spot listings +6.2%, medians, from the announcement, no costs, no delays). Those are
in-sample figures for part of my holdout; I read them while looking for announcement times. The news feed's items
also carry its own after-post price moves; I printed two of them (two 2021 Upbit deposit notices, not listings)
before I noticed, then made the download script drop those fields.

## Data (public, keyless, about one request a second, generic User-Agent)

**Announcement times**

| Exchange | Source | T (the announcement time) | Checked against | Result of the check |
|---|---|---|---|---|
| Upbit | Tree of Alpha's news history API (news.treeofalpha.com/api/history?source=Upbit): every Upbit notice the feed caught since Jul 2020, with the ms it arrived | the feed's arrival time | Upbit's own `first_listed_at` (to the second) from a public copy of 96 notices (Apr 2024 - Oct 2025) and a third-party table (Nov 2024 - Nov 2026) | the feed is later than Upbit's own time by a median **1.4 s** (10th-90th percentile 0.8-2.6 s, max 5.3 s; 95 notices); never earlier. The third-party table agrees (median 1.3 s). |
| Upbit (gaps) | the third-party table above: 11 Upbit listings in Nov 2024 - Nov 2026 the feed missed | its time (Upbit's own) + 1.4 s | - | only its time and title columns are read (it also holds price moves: never opened) |
| Binance | Binance's CMS article list, catalog 48 "New Cryptocurrency Listing" (2,306 articles), `releaseDate` in ms | `releaseDate` | the same feed's arrival time for 172 "Will List" articles 2020-2026 | the feed is later by a median 0.4-4.4 s depending on the year; earlier only once (by 0.5 s); one article (2021) 990 s later. So releaseDate is not backdated by more than about a second. The third-party table matches it to 0.0 s on 42 of 42. |
| Coinbase | the same feed's Coinbase source ("X is launching on Coinbase Pro", 2020-2021; "Coinbase Roadmap: X Added", 2023-2025) | the feed's arrival time | nothing (Coinbase's posts carry no time to the second that I can reach) | **unverified**; the feed's Coinbase source stops in June 2025 and is thin in 2022-2023 |

Not reachable: Upbit's own notice API (Cloudflare answers 403 to this machine, with any User-Agent), the Wayback
Machine (times out). Coinbase's @CoinbaseMarkets posts on X (no keyless archive). So **Upbit's T is the moment a
fast public feed had the post, about 1.4 s after Upbit published it**; a bot reading Upbit directly sees it earlier.
Binance's T is Binance's own time.

**Which announcements count** (events.py): Upbit: a coin added to a market (KRW, BTC or USDT; titles "... 신규
거래지원 안내", "... 마켓 디지털 자산 추가", "원화마켓 신규 상장", and the feed's English copies "Market Support
for ..."); not warnings, delistings, deposits, NFT or event notices. Binance: "Binance Will List / Lists X",
"... and Will List X", "End the Pre-Market and List X", and Launchpool / HODLer Airdrops / Megadrop introductions
(they announce a spot listing). Coinbase: "launching on Coinbase (Pro)" and "Roadmap ... Added"; not "now available"
(trading already live) or custody sightings. Stablecoins, BTC and quote currencies are dropped. One event per
(exchange, coin) within 7 days (the first). A coin announced by a second exchange within 60 minutes of the first is
dropped (its move is the first one's). Events from 2020-01-01; the feed starts in July 2020.

**Prices**

- Upbit and Coinbase events: the coin's Binance spot USDT pair, **1-second klines** (data.binance.vision, daily
  files covering T - 25 h to T + 66 min). If Binance has no spot pair for the coin but a USD-M perpetual, the event
  is priced on the perpetual (**aggTrades**: every trade, ms; perpetual fees) - many 2024-26 Upbit listings are
  coins Binance trades only as perpetuals. For F5, events with both: the perpetual's aggTrades as well. (1-minute
  klines are not needed: the 1-second files hold everything. Futures have no 1-second klines.) Symbols tried: X,
  1000X, 1000000X, 1MX + USDT.
- Binance events: the coin's USDT pair on **Gate** (download.gatedata.org monthly trade files, every trade), else
  on **Bybit** spot (public.bybit.com monthly trade files). Months covering T - 24 h to T + 66 min.
- USDT is taken as US$. Raw files go to a scratch folder one at a time, the needed window is kept in a compact
  form, and the file is deleted.

**Counts before any price was read** (events.py; universe.py looks only at Binance's symbol list):

| Exchange | 2020 (by-year only) | Discovery 2021 - Nov 2023 | Holdout Dec 2023 - Nov 2026 | ...with a Binance spot or perp symbol (disc / hold) |
|---|---|---|---|---|
| Upbit | 50 | 66 | 260 | 54 / 222 |
| Binance | 76 | 136 | 170 | (Gate or Bybit: found when fetched) |
| Coinbase | 16 | 99 | 58 | 67 / 44 |

More will drop when fetched: the venue must have traded 24 h before T and in the 10 minutes before T. 11 events
fall on or after 2026-10-17 (the blinding rule below decides them before any of their prices is downloaded).

## The clock and the prices

- T in ms as above. **The reference price** p0 = the last trade before T - 10 s (Upbit's and Coinbase's T can be a
  few seconds after the post, so the move must be measured from just before; the follower's returns don't use p0).
- **A fill at time t** (buy or sell) = the first trade at or after t (1-second klines: the open of the candle that
  opens at ceil(t); a second without trades repeats the last close). Tick files: the first trade in [t, t + 120 s];
  if none, the last trade before t (counted as stale).
- **The event is dropped** (and counted) if: the venue has no trade in [T - 10 min, T); the venue's first trade is
  less than 24 h before T (the coin must already trade there); or no trade in [T, T + 5 min].
- The path p(t)/p0 - 1 at t = T - 24 h, -60 min, -10 min, -1 min, +1 s, +5 s, +15 s, +30 s, +60 s, +2 min, +5 min,
  +15 min, +60 min (before T: the last trade before t; after T: the fill at t).

## The follower

- **Buys** at T + d, d = 1, 5, 15, 30, 60, 300 s. **Sells** h after the buy, h = 5, 15, 60 min. 18 cells.
- Net = p(sell)(1 - c_sell) / (p(buy)(1 + c_buy)) - 1.
- **Costs, fixed now.** c = fee + slippage, per side:
  - fee: 0.10% spot (any venue), 0.05% perpetual (taker, base tier);
  - slippage by the coin's US$ volume on the venue it is bought on, over [T - 24 h, T - 1 h] scaled to 24 h:
    100 M+ : 0.05%; 10-100 M: 0.10%; 1-10 M: 0.20%; under 1 M: 0.50%;
  - wider when the market is racing: x3 for a fill within 60 s after T, x2 within 60 s - 5 min after T, x1 later.
  - Example: a coin trading $5 M a day, bought at T + 5 s, sold 5 minutes later: 0.1 + 0.6 + 0.1 + 0.2 = 1.0% round
    trip. A $500 M coin: 0.1 + 0.15 + 0.1 + 0.05 = 0.4%.
  - Stress line (reported, not tested): slippage doubled.
- Reference lines (reported, not tested): the **insider** (buys at T - 60 s, sells at T + 5 min, normal costs) and
  the **instant bot** (buys at the first trade after T, sells at T + 5 min).

## How fast, and has it shrunk

- The share of the move done by delay d: mean r(T -> T + d) / mean r(T -> T + 5 min) (ratio of means, 90%
  interval), for d = 1, 5, 15, 30, 60 s; also of the 15-minute move. On all events and on clear jumps (5-minute
  move above the 90th percentile of the same coin's random 5-minute moves, null A). Median seconds to half the
  5-minute move on clear jumps.
- By year (2020 - 2026) and exchange: events, mean and median 5-minute move, the share done by 1, 5 and 30 s, the
  instant bot and the follower at 5 s and 30 s (sell 5 min later), net.

## The nulls

- **A, the same coin at random times:** 20 times drawn uniformly in [T - 24 h, T - 3 h] (seed 7); each draw is
  treated exactly like an announcement (same delays, holds, costs relative to the draw). An event's null = the mean of
  its valid draws. Lift = the event's net minus its null's.
- **B, the run-up before T (leaks):** the path before T (from T - 24 h, - 60 min, - 10 min, - 1 min to T - 10 s),
  against the same windows before the null-A times.

## The filters (at most 5)

| | Filter | One side | Other side | Applied to |
|---|---|---|---|---|
| F1 | Size (market cap is not available keyless; 24 h US$ volume on the venue stands in) | volume above the discovery median (all exchanges' discovery events) | below | all events |
| F2 | Already pumped before T | r(T - 60 min -> T - 10 s) above the 90th percentile of the same coin's null-A moves over the same window | not | all events |
| F3 | Korean daytime | T in 00:00 - 08:59 UTC (09:00 - 17:59 KST) | other hours | all events |
| F4 | Korean-won market | Upbit listing includes the KRW market | BTC/USDT markets only | Upbit events |
| F5 | Venue | the Binance USD-M perpetual (0.05% fee) | the spot pair, on the same events | Upbit + Coinbase events whose coin has both a spot pair and a perpetual trading 24 h before T |

## The split and the bar

- **Discovery ("fit"): 2021-01-01 to 2023-11-30.** It fixes F1's threshold and is the first look at every variant.
  2020 events are reported by year only (not fit, not scored).
- **Holdout, scored once: 2023-12-01 to the end of the data** (2026-11-29 for Binance's daily files; Gate's and
  Bybit's November 2026 monthly files may not exist yet, then those Binance events are dropped and counted).
- **Variants, k = 252:** 4 sets (Upbit, Binance, Coinbase, all) x 18 cells = 72; F1-F3 x 2 sides x 18 on all events =
  108; F4 x 2 x 18 = 36; F5 x 2 x 18 = 36. **Bar: P < 0.05/252 = 0.000198.**
- **P** = the share of 20,000 block-bootstrap means at or below zero (seed 7), resampling whole ISO weeks (UTC) of
  events with replacement; P = (count + 1)/(20,000 + 1).
- **A variant passes** only if, on the holdout: mean net > 0, P < 0.000198, the mean without the top 1% of trades
  (the top ceil(1% of n)) > 0, at least 20 events, and the mean lift over null A > 0; and on discovery its mean net
  was > 0. Anything else is "no".
- **Blinding (must keep):** an announcement on or after 2026-10-17 is kept only if its coin provably predates
  pump.fun (its price venue has data before 2024-01-01; pump.fun opened in January 2024); otherwise it is excluded,
  whatever the coin, and this is decided before any of its price files is downloaded. No memecoin outcome of the
  owner's bot, no journal, nothing about the bot is opened.

## What gets reported

1. The path (gross, mean and median, with null A) by exchange; the share of the move done by each delay; by year.
2. The follower's net by delay and hold, by exchange, discovery vs holdout; the verdict table for all 252 variants.
3. The run-up before T (leaks) vs null; the insider and instant-bot lines.
4. Events a month (by exchange and year); dollars on $2,000 a trade (mean net x $2,000, x events a month).
5. The comparison with holding, staking SOL (~5% a year) and the memecoin rule (~-5% a trade).
6. If something passes: a forward paper test the owner's bot could run (proposal only, nothing built).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-11-30 16:38 | The discovery stage ran (frozen.json: F1's threshold = the discovery events' median volume, $3.26 M a day; 178 discovery events, 45 from 2020). I then read the discovery tables. | - (discovery only) |
| 2026-11-30 16:40 | **Added a reported depth check (not part of the pass rule):** for each variant, the holdout result again on only the events where at least $20,000 (10x a $2,000 order) traded on the venue in the minute after the buy and in the minute after the sale. Reason: the discovery tables show very large Binance-listing moves on Gate, often on thin books, where a fill at the next trade price may be unrealistic. | Yes for the holdout (nothing after 2023-11-30 scored); after reading the discovery results. |
| 2026-11-30 17:30 | Fetching: newer Bybit monthly trade files carry a sixth field their header lacks, which broke 33 Binance-event reads (logged as errors); the reader now reads Bybit columns by position, and those 33 events were fetched again (all 33 then had no venue trading before T). | Yes (no holdout event had been scored). |
| 2026-11-30 17:33 | **The holdout was scored, once** (score.py --stage all). | - |
| 2026-11-30 17:35 | **Post-hoc checks, reported only, never tested against the bar** (posthoc.py): the Binance events' move second by second after the release time; the follower re-timed to the public feed's arrival time (a bot exactly as fast as that feed); every passing cell by year and without 2024; the perpetual vs spot gap on the same events. Reason: the 21 passing variants all buy 1 second after T, faster than the public feed. | No: after the holdout results were read. |
