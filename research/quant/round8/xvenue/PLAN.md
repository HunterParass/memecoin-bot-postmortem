# Cross-venue arbitrage, Polymarket vs Kalshi: plan (written before any price was read)

Written Nov 30, 2026 ~17:20 UTC. Before writing it I looked only at API field lists, Kalshi's series list (titles,
categories, frequencies, lifetime volumes, fee types), Kalshi's fee-change log, and the fee pages cited below. No
price, quote, order book or outcome of any market was read. Later changes go in the Amendments table (section 12).

## 1. The question

When the same event trades on Polymarket and on Kalshi, how often are the two prices far enough apart that buying
YES on one venue and NO on the other locks in a profit after both venues' fees, the spread actually paid, and the
cost of money locked until both legs pay (against T-bills)? How big is a gap, how long does it last, how much could
a $700-$2,000 account capture, and how often do "the same" markets resolve differently?

## 2. Data (public, keyless, about one request a second, User-Agent "research-script")

| Source | URL | Used for |
|---|---|---|
| Kalshi series | `https://api.elections.kalshi.com/trade-api/v2/series?include_volume=true` | the frame (section 3), fee type and multiplier |
| Kalshi fee-change log | `.../series/fee_changes?show_historical=true` | fee multiplier in force at each hour (log starts Oct 2025) |
| Kalshi markets | `.../historical/markets?series_ticker=` (settled before Oct 1, 2026) and `.../markets?series_ticker=` | titles, rules, dates, volume, result |
| Kalshi hourly candles | `.../historical/markets/{t}/candlesticks`, `.../series/{s}/markets/{t}/candlesticks` (period 60; period 1 for the minute check) | the real best YES bid and ask at the end of each hour |
| Kalshi order books | `.../markets/{t}/orderbook` | the live snapshot (section 9) |
| Polymarket markets | `https://gamma-api.polymarket.com/markets` | titles, rules text, dates, volume, tags, fee schedule, resolution |
| Polymarket price history | `https://clob.polymarket.com/prices-history` (fidelity 60; 1 for the minute check) | hourly midpoints (round 5 found these points are midpoints, not trades) |
| Polymarket order books | `https://clob.polymarket.com/book?token_id=` and Gamma `bestBid`/`bestAsk` on open markets | the live snapshot and the half-spread model |
| Fees | https://docs.polymarket.com/trading/fees , https://docs.polymarket.com/market-data/market-details.md , https://pineanalytics.substack.com/p/polymarket-fee-rollout , https://kalshi.com/docs/kalshi-fee-schedule.pdf , https://www.cftc.gov/filings/orgrules/rule091222kexdcm001.pdf | section 6 |
| T-bill yield | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3` | the cost of locked money |

Raw downloads go to the scratch folder (one new empty folder per source), are never committed, and are deleted at
the end. Scripts and small result files live in this folder.

**Blinding filter (applied by script when listing, before any title is shown to me):** drop every market whose
title, rules, event title or tags mention "pump" (pump.fun, pumpfun, PUMP), "meme" (memecoin, meme coin), or any
crypto asset other than Bitcoin, Ethereum, Solana and XRP (Kalshi category Crypto and Polymarket tag Crypto: only
markets naming one of those four are kept). Nothing about the owner's bot is opened.

**Sealed outcomes:** the listing scripts write each market's result (Kalshi `result`, `settlement_value`;
Polymarket `outcomePrices`) to a separate file that matching never reads, and keep no price or quote field at all
(`last_price`, bids, asks, `outcomePrices`, `lastTradePrice`, price changes are dropped on receipt).

## 3. The frame (which markets are looked at)

- **Kalshi:** series with lifetime volume >= 100,000 contracts (Nov 30, 2026), not hourly or 15-minute. Sports
  series only if they are (a) the game/match/fight winner series of these leagues: NFL, NBA, MLB, NHL, college
  football, men's college basketball, WNBA, Premier League, Champions League, La Liga, Serie A, Bundesliga, Ligue 1,
  MLS, men's World Cup games, ATP, WTA, UFC; or (b) annual or one-off (season futures, awards). All other
  categories are in. Markets: binary, not combinations (`mve`), volume >= 10,000 contracts, scheduled to close
  2024-01-01 to 2026-11-25 (history) or open now (the live snapshot).
- **Polymarket:** every market with lifetime volume >= $10,000 whose scheduled end falls 2024-01-01 to 2026-11-25
  (history; listed one end-day at a time as in round 5), and open markets with volume >= $10,000 ending within 60
  days (the live snapshot).
- Before Kalshi's court win (Sep 2024) and its sports launch (Jan 2025) the overlap is mostly economics; the frame
  does not try to cover anything earlier than 2024.

## 4. The matching rule (decided from titles, rules text and dates only)

A Kalshi market K and a Polymarket market P (or one of P's two outcome tokens) are **the same event** when all of
these hold:

1. **Same occurrence:** the same game (same two teams or players, same date), the same election or race, the same
   meeting or data release, the same award, the same period ("by Dec 31", "in 2025", "on Jun 1").
2. **Same outcome:** K's YES pays in exactly the situations where one named P token pays: same winner, same
   threshold or bucket (equal bounds; "above 4.0%" vs "4.1% or more" counts as equal only where the reported data
   comes in steps that make them equal), same side. The P token that pays with K's YES is recorded (`p_side`).
3. **Same deadline:** the moment the outcome is fixed is the same, or within 24 hours with the difference only in
   the time zone or the time of day of the same date.

Each pair is then **flagged** (it stays in the study; flags are reported separately and one variant uses only
unflagged pairs):

- `src`: the resolution sources differ (e.g. Binance vs CF Benchmarks, Weather Underground vs the National Weather
  Service, a different data series or report).
- `time`: the deadlines differ by any amount, or one counts a period the other doesn't (overtime, extra time, a
  later certification, "announced" vs "takes effect").
- `rule`: any other written difference that could make them resolve apart (ties, postponements, retirements and
  walkovers, cancellation, a 50-50 rule on one side only, ambiguity clauses).

**How candidates are found** (`match.py`, no prices): every Kalshi market is compared with every Polymarket market
whose scheduled end is within 3 days of K's expected expiration (or close); score = TF-IDF cosine of the two
normalised titles (K: title + yes subtitle; P: question + group item title + event title), with numbers in the text
required to agree. Sports winners are matched by a written entity rule (league, game date within 1 day, the two
teams' or players' names, one pair per game: the Kalshi market for P's first-listed side; soccer: the home-win
market only).

**Hand check:** I read every non-sports candidate above the score cut (title, yes subtitle, dates, and the rules
text where the titles leave doubt) and accept, reject, orient and flag it. Sports pairs found by the entity rule are
hand-checked on a random 10% (at least 100) plus every pair whose names matched only partly; if more than 2% of the
checked sample is wrong, all are checked. The result is `pairs.csv` (one line a pair: tickers, ids, p_side, family,
category, flags, reason), committed before any price of those markets is read.

**Sample for prices:** all accepted non-sports pairs, at most 1,500 (if more, a random 1,500, seed 20261130); sports
winner pairs at most 40 per league per period (fit/test), random, same seed; sports futures as non-sports.

## 5. Definitions

- **Observation hours:** for each pair, every hour H (UTC, on the hour) at which (a) Kalshi's hourly candle ending
  at H has a YES bid and/or ask, and (b) Polymarket has a history point within 10 minutes of H, between the later
  of the two opening times and 1 hour before the earlier scheduled end (sports: 1 hour before the scheduled game
  start, so no in-game hours), over at most the last 30 days before that point.
- **Prices paid (asks):** Kalshi YES ask = the candle's closing YES ask; Kalshi NO ask = 1 - the closing YES bid
  (both real). Polymarket ask for the side aligned with K's YES = midpoint + half-spread h; for the other side =
  (1 - midpoint) + h (modelled; h from section 6). A direction is impossible at H when the needed Kalshi quote is
  missing (no YES ask below $1, or no YES bid above $0).
- **Two directions:** A = buy YES on Kalshi + the opposite token on Polymarket; B = buy NO on Kalshi + the aligned
  token on Polymarket. Each pays $1 if both venues resolve the same way.
- **Cost** of one pair c = ask_K + ask_P + fee_K + fee_P. **Net gap** g = 1 - c. A **net gap appears** when g > 0 in
  either direction (the better direction is used).
- **Carry:** D = days from H to the later of the two scheduled ends (what a trader knows in advance). The pair beats
  T-bills on paper when g / c x 365 / D > y, y = the 3-month T-bill rate on that day (DTB3, last value at or
  before H, as a decimal).
- **Episode:** a run of consecutive observation hours with g >= 1 cent in the same direction; a missing hour ends
  it. Duration = the number of hours (1 = seen at one hour only).
- **Payout:** Polymarket token pays its final `outcomePrices` value (1, 0 or 0.5); Kalshi YES pays 1 on `yes`, 0 on
  `no`, NO the reverse; a void or any other Kalshi result refunds that leg's cost. A pair **resolves differently**
  when K's YES payout differs from the aligned P token's payout (including any 50-50 or void).
- **Money locked:** from H to the later of the two actual payouts (Polymarket `closedTime`; Kalshi `settlement_ts`,
  else `close_time`).
- **Period:** a pair is fit if its later actual payout is before 2025-12-01 00:00 UTC, test if from 2025-12-01 to
  2026-11-30. The test period is scored once, after the fit results and the choices in section 7 are committed.

## 6. Costs (fixed now)

- **Kalshi fee (taker):** round-up-to-the-cent of 0.07 x m x C x P x (1 - P) per order, with P the price paid and
  m the series' multiplier in force at H (the fee-change log from Oct 2025; before a series' first logged change,
  m = 1, except index series (INX, NASDAQ100 and their KX versions) at m = 0.5, as in the 2022 CFTC filing). Rounding
  is applied to a 100-contract order (at most 1 cent per 100 contracts). Kalshi charges no settlement fee.
- **Polymarket fee (taker):** fee = C x rate x p x (1 - p), raised to the market's `feeSchedule.exponent` on
  p x (1 - p) when it isn't 1, with the market's own `feeSchedule.rate` when `feesEnabled` is true; zero before the
  category's rollout: crypto 2026-01-05 (15-minute markets only) and 2026-03-06 (all crypto), sports 2026-02-18,
  everything else 2026-03-30; geopolitics never. If `feesEnabled` is true but no schedule is listed, the docs' table
  rate for the category. Before 2026 Polymarket charged no trading fee on these markets.
- **Polymarket half-spread h (modelled):** from today's books (section 9): the median of (best ask - best bid) / 2
  over open markets with volume >= $10,000, by price group (min(p, 1 - p): 0-5, 5-15, 15-35, 35-50 cents) and
  volume group (< $100k, $100k-$1M, > $1M); a cell with under 20 markets uses its price group alone. Today's books are
  probably tighter than 2024's, which flatters the early months.
- **Not counted:** deposits, withdrawals, bridging, gas, taxes; Kalshi's interest on balances and Polymarket's
  holding rewards (shown as a sensitivity only: they lower the cost of locked money for people who get them).

## 7. The trade, the variants (k = 5) and the choice

Each variant enters **once per pair**, at the first observation hour that qualifies, in the better direction, holds
to payout. Common to all: g >= 1 cent and the pair beats T-bills on paper by 5 points (g / c x 365 / D >= y + 0.05).

| Variant | Extra condition |
|---|---|
| V1 base | none |
| V2 wide gap | g >= 3 cents |
| V3 short | D <= 30 days |
| V4 clean rules | the pair has no flag |
| V5 lasted an hour | the same direction also qualified at the previous observation hour (enter at the second) |

The fit period shows all five; the headline variant is the one with the best fit-period excess return (section 8)
among those with at least 30 fit trades. **All five are scored on the test period against the bar.** Nothing else
is tuned.

## 8. The bar and the nulls

- **Return per locked dollar-year:** R = sum(profit_i) / sum(c_i x days_i / 365) for $1-payout pairs, and the T-bill
  return on the same money T = sum(c_i x y_i x days_i / 365) / sum(c_i x days_i / 365). Excess E = R - T.
- **P:** one-sided, the share of 10,000 resamples of whole weeks (by entry hour, UTC ISO weeks; seed 20261130) in
  which E <= 0.
- **The bar:** a variant passes only if, on the test period, E > 0 with P < 0.05 / 5 = 0.01, with every mismatched
  resolution counted at its actual payout (a double loss is a loss of the whole cost). Its result with any windfall
  (both legs paying) capped at $1 is shown beside it.
- **Null 1, random re-pairing:** each pair's Polymarket market against the Kalshi market of another accepted pair of
  the same category and period whose observation hours overlap by at least 24 (5 re-pairings each, seed 20261130),
  run through the same gap counts and the same five variants. It shows what "gaps" between different events look
  like and how they pay.
- **Null 2, just hold T-bills:** T above; the bar.

## 9. The live snapshot (real books on both sides, once)

After `pairs.csv` is committed: (1) Gamma's open markets (volume >= $10,000, ending in 2-60 days) give best bid and
ask for the half-spread table; (2) open Kalshi markets of the frame are matched to open Polymarket markets by the
same rule and hand check (`pairs_live.csv`, committed before their books are read); (3) both order books of up to
300 such pairs are read once; for each, the real net gap after fees at the best asks, and the capacity: walking both
books level by level, how many pairs could be bought while the marginal pair still costs less than $1 after fees.
(4) Pairs that show a net gap are read again about an hour later, to see whether it lasted. This calibrates the
capacity assumed in history: a historical trade fills at most the median capacity of the snapshot's gap pairs (or,
if none, the median of min(top-of-book depth on the two sides)), stated as modelled.

**Minute check:** for up to 100 random episodes found in history (fit period first), 1-minute data on both venues
for 2 hours around the hour, to see whether the gap was there at the same minute and how many minutes it lasted.

## 10. What gets reported

Matched pairs by category, family and flag; how often a net gap appears (share of pair-hours and of pairs, at > 0,
>= 1, >= 3, >= 5 cents); gap size; episode duration; the minute check; resolutions that differ (count, rate, by flag,
and what each cost the trade); for each variant and period: trades, mean net return, R, T, E with a 90% interval,
P, the capped version, and the same for null 1; capacity from the live snapshot; a $700 and a $2,000 account run
through the test period (half the money on each venue, at most 10% of the account per pair, money released when
each leg pays) in dollars against T-bills; comparisons with holding BTC/SOL, staking SOL (~5% a year) and the
memecoin rule (~-5% a trade); a forward paper test only if a variant passes.

## 11. Honesty notes fixed in advance

Polymarket's side is a midpoint plus a modelled half-spread (Kalshi's is real). Hourly data can't see gaps shorter
than the gap between two hours, and can't tell whether a gap at the hour was there for a person to take; V5 and the
minute check are the guards. A gap in the data may be a matching error; flags and null 1 are the guards. Capacity in
history is modelled from today's books.

## 12. Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30 ~17:30 | T-bill rate from the US Treasury's daily bill rates CSV (13-week bank discount, `home.treasury.gov`), the same 3-month bill as FRED's DTB3. | FRED refused every request through this session's network proxy (as in round 6). | Yes: no rate had been read. |
| Nov 30 ~17:30 | Kalshi frame: series with lifetime volume >= 1,000,000 contracts (was 100,000): 1,201 series instead of 3,698, listed largest first. | Kalshi's historical-markets endpoint costs 50 of a 600-a-minute budget (one request every ~5 s): 3,698 series would take 5+ hours. The frame now covers the liquid series, where capacity exists. | Yes: no price or outcome had been read (only the first 18 series' titles while measuring the rate). |
| Nov 30 ~19:35 | Kalshi frame: the 800 most-traded series of the 1,201 (lifetime volume >= ~2.15 million contracts); listing stops there. | The listing ran at ~5 series a minute (the endpoint's budget); the last 400 would take another 80 minutes, and the price sample is capped anyway (below). | Yes. |
| Nov 30 ~19:40 | Sports: the league of a Polymarket game is read from its slug prefix as well as its tags (`mlb-`, `cbb-`, `atp-`, `wta-`, `sea-`... carry no league tag); when two games of the same teams fall within a day (a baseball series), the one on Kalshi's date is kept. Every sports pair is flagged `rule`: read for each league, a cancelled or long-postponed game settles at a "fair price" on Kalshi and at 50-50 (soccer: "No") on Polymarket; winners, overtime and the 90-minute rule for soccer agree. The hand check covered a random 140 of the sampled sports pairs (10%): 0 wrong, so no full check. | The first run found no tennis or college basketball and almost no baseball. | Yes. |
| Nov 30 ~19:40 | Non-sports matching: the cosine cut of 0.30 gave 42,000+ candidates (22,000 daily temperatures, 10,000 "mention" words), too many to read one by one. Instead an automatic shortlist: each Kalshi market's best Polymarket candidate, kept only when it is also that Polymarket market's best Kalshi market, scores >= 0.5, the scheduled ends are within 2 days and the numbers in the two titles agree (years aside), and for daily weather the Kalshi series' city and high/low are the ones in the Polymarket question; then **every pair drawn into the price sample is read by hand** (accept, orient, flag) and the rejected are dropped, not replaced. | Reading 42,000 lines by hand isn't possible; a sample read in full keeps the check honest. | Yes. |
| Nov 30 ~19:45 | Live snapshot: open Polymarket markets ending within 13 months (was 60 days), volume >= $10,000; open Kalshi markets of the 800 series, volume >= 10,000. Matched and hand-checked the same way: 119 live pairs (not "up to 300": that is all the overlap the frame held that day). | With a 60-day window only ~75 pairs matched. | Yes: no book had been read. |
| Nov 30 ~20:40 | Added two sensitivities, reported beside the results and not part of the bar: Polymarket's modelled half-spread doubled, and plus 1 cent. | A debug run on the first ~50 fit pairs (awards markets) showed many 1-3 cent gaps; the modelled spread is the weakest input. | No: added after that debug run read part of the fit period (no test-period price or outcome read). |
| Nov 30 ~23:45 | Data-quality rules for an observation hour: not in the first 6 hours of the window (opening quotes), not before the Polymarket price first moves (an empty book shows 0.50), and Kalshi's YES spread no wider than 10 cents. The plan as first written is still run and shown ("as registered"). | The fit run as registered showed +12.6% a pair on average, far above any gap a real arbitrage could hold: the biggest "gaps" were Polymarket's 0.50 placeholder on new markets and Kalshi's first-hour quotes (e.g. 0.13/0.14 for a 70% favourite). | No: after the fit period was read; before any test-period price or outcome was read. |
| Dec 1 ~00:10 | Trade confirmation: a modelled Polymarket ask (midpoint + half-spread) counts only if the public trade record shows someone actually bought that token at or below it within 30 minutes of the hour (`data-api.polymarket.com/v2/trades`, taker BUYs). Applied to the gap counts, the episodes and the five variants (null 1 stays on midpoints). The bar is judged on this version; "as registered" and "quality rules only" are shown beside it. | Even after the quality rules, the largest fit "gaps" were midpoints of near-empty books (e.g. 0.485 for a golfer Kalshi priced at 0.10, with no Polymarket trade within 2 hours). A midpoint plus a typical half-spread cannot see that a book was empty; a real trade can. | No: after the fit period was read; before any test-period price or outcome was read. The test-period trades are fetched only after this table and the fit results are committed. |
| Dec 1 ~00:30 | The account runs ($700, $2,000) cap each trade at the Polymarket shares actually bought at or below the modelled price in that half hour (as well as the snapshot capacity). Headline variant by the plan's rule (best fit excess with >= 30 fit trades): V5. | The confirmed fit trades were small (often 10-250 shares); the snapshot's 866-pair median would overstate what history could fill. | No: after the fit period was read; before any test-period price or outcome was read. |
| Dec 1 ~00:50 | Minute check: Kalshi's 1-minute candles exist only for minutes with activity, so its last bid and ask are carried forward (for up to an hour) to each Polymarket minute. | The first read matched a Kalshi candle to only ~28 of 120 minutes a window (33 of 100 episodes "seen"); a quote stands until it changes. | No: after the first minute-check read (fit-period episodes only). |
| Nov 30 ~19:40 | Price sample: sports winners at most 20 per league per period (was 40), non-sports at most 900, drawn at random within three groups: daily weather 150, "mention" words 150, everything else 600 (seed 20261130). | Kalshi's candles cost one request every ~5 s: ~2,900 pairs would take 4+ hours. Without the groups, daily temperatures (all flagged `src`: different weather stations) would fill half the non-sports sample. | Yes. |
