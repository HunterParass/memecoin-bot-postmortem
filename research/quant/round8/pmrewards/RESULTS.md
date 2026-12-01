# Polymarket liquidity rewards for a small passive market maker: results

## The answer

1. **The rewards are real money, but you cannot test them on the past.** Polymarket pays about **$107,000 a day**
   to people who keep orders resting near the price, spread over 7,554 markets. But old order books and old reward
   pools are not public, so a full historical test is impossible. Today's books and November's trades were used.
2. **Resting orders get picked off.** On the 40 biggest long-running reward markets (Nov 21-30), the orders earned
   the spread and some rewards, but people who knew more traded against them. The main version lost about
   **$4 a day on $2,000** (-77% a year against T-bills' +4%). None of the 3 versions passed. Random buying and
   selling did at least as well 93% of the time.
3. **The "free money" on paper is a trap.** If your orders were never filled, $700 could collect about
   **$1,000-$1,300 a day** from today's pools. That money sits in tiny, empty markets: daily weather, esports,
   brand-new questions. There, your order gets hit by people who already know the answer. In 170 daily-temperature
   markets that ended Nov 27-29, resting orders lost **$1,136** at the results, more than the **$957** of rewards
   a generous estimate gives them. In 20 markets that ended in November (19 games) they lost about $35 each.
4. **Real makers mostly earn crumbs.** Of 100 real accounts that rested orders on these markets, the median was
   paid **$0.39 a day** in November. The top 10% took 92% of all rewards. Small makers lost their fee rebates
   around Nov 21 (now only for $200,000+ a month of fills).
5. **Compared:** T-bills +4.1% a year; SPY +8.9% (Dec 2025 - Nov 2026); BTC -23% in November alone; staking SOL
   about +5%; the memecoin rule about -5% a trade. Market making on Polymarket did worse than T-bills in the test.

**What it means for the owner.** The reward program pays most of its money to a few large accounts, most likely
fast bots that move their orders in seconds. A small account with simple resting orders earns the spread and a sliver of rewards, and
gives it back when the price jumps. It is not a way to grow $700-$2,000.

**Next action for you: none.**

---

## How it was done

- **Plan first.** PLAN.md was committed (Dec 1, 03:51 UTC) before any price, book or trade was read. Every later
  change is in its Amendments table with the time and whether its data had been read.
- **The rules (docs, read Dec 1, 2026).** Each eligible market has a daily pool, a minimum order size (20-300
  shares, mostly 20) and a maximum distance v from the midpoint (1.5-8.5 cents, mostly 4.5). An order at
  distance s scores ((v - s) / v)^2 x size. Both sides are scored; the smaller side counts (one-sided quotes count a third, and not at
  all when the price is below 10 or above 90 cents). The book is sampled every minute; each maker gets the pool times
  its share of all makers' scores. Paid daily; under $1 is not paid. Makers pay no fee and no gas. Maker rebates
  need $200,000 of weighted fills in 30 days.
- **Part F, feasibility:** which public data exists (table below).
- **Part L, live snapshot (Dec 1, 04:09 UTC):** the full rewards listing, then the order books of every market
  (7,553 two-token books, one pass). For each market: the size-adjusted midpoint, the competing score of all
  resting orders inside the band ("central": the smaller of the two sides; "optimistic": the larger side / 3,
  only orders of qualifying size), and a greedy allocation of $700 or $2,000 to the markets paying the most per
  extra dollar, assuming the orders are never filled.
- **Part H, trade-history test (hybrid):** 40 markets frozen before any trade was read (the highest pools among
  markets created before Nov 1, at most 2 per event). A bid and an ask at d = v/4, v/2 or 3v/4 around a
  **trade-confirmed** reference (the average of the last taker buy and last taker sell, both within 60 minutes;
  no quote otherwise), size = the market's minimum, filled only when a trade prints *through* the price (queue
  position last), inventory capped at 3 x size, marked each day at the day's last trade. Rewards per minute from the
  formula, with today's pool and today's competition (the only version that exists). Capital = 4 x size dollars.
  Fit Nov 1-20 picked the headline (V2); the test Nov 21-30 was scored once. Bar: excess over T-bills > 0 with
  P < 0.05/3 (10,000 resamples of market-days) and beat a random-entry null (each fill replaced by a coin-flip
  buy or sell at a random trade price of the same day; 1,000 draws; uncentred position = share of null draws at
  least as good).
- **Part T (added after the snapshot):** the 40 markets that carry the paper ceiling, with their real trades since
  Nov 17 (or creation) and the same simulation.
- **Part S:** 20 random markets that closed in November (volume >= $100,000; 19 were sports or esports games),
  trading leg only, to the result.
- **Part S2 (added after the second snapshot):** 170 daily-temperature markets that ended Nov 27-29, creation to
  result, against a generous modelled reward.
- **Part W:** 100 random wallets that rested orders on the 40 markets; their public November reward and rebate
  payouts.

## What data exists (part F)

| Question | Public, keyless? | What was found |
|---|---|---|
| Today's reward pools and settings | Yes | CLOB `/rewards/markets/multi`: 9,500 rows, 8,237 with a pool today |
| Past reward pools | **No** | Closed markets keep min size and max spread but lose the pool (29 of 30 checked); CLOB per-market rewards return nothing for closed markets (10 of 10); configs on open markets are re-issued often (start dates Nov 5 - Dec 1 in the fixed set); the Wayback Machine holds at least one copy of the first listing page (Apr 10, 2026), but its index could not be searched from here, and odd copies are not a history |
| Past order books (needed for competition) | **No** | Books and the websocket are live only; price history holds midpoints, not depth |
| Past trades | Yes | data-api `/v2/trades` by market (taker rows; full history) |
| Past reward payouts | Per wallet only | `/v2/activity?type=REWARD` gives each wallet's daily total (no market id, back to 2023); per-market or total payouts need an account's keys (401) |
| Maker rebates | Per wallet | `/v2/activity?type=MAKER_REBATE`, `/rebates/current`, maker tiers for 100 addresses at a time |

So: **a true historical test of rewards is impossible.** Trades allow a test of the trading side; the rewards side
can only be modelled from today's books.

## Results

### Live snapshot (Dec 1, 04:09 UTC)

| Item | Value |
|---|---|
| Markets with a pool today (after the blinding filter) | 7,554 |
| Total pool | $106,829 a day |
| Median market pool | $3 a day (90th percentile $24; 289 markets >= $100; 6 >= $1,000) |
| Top 50 markets' share of the pool | 21% |
| Median best spread / resting depth inside the band | 2 cents / $781 |
| Paper ceiling, never filled ($700 / $2,000, d = v/2, central) | **$1,033 / $1,734 a day** |
| Same, optimistic competition | $1,128 / $1,989 a day |
| Second snapshot (05:00-05:02, 53 minutes later), central | $1,344 / $2,284 a day |

The ceiling is not a forecast. It comes from markets with almost nobody quoting: the biggest single slice was a
"highest temperature in Busan on Dec 1" bucket paying $184 a day, ending 8 hours later, with books 4 cents either
side of the midpoint. Two other big slices were index-range markets whose trading window had just ended. Daily
temperature markets hold about $10,000 a day of the pools. The empty books were still empty 53 minutes later
(median change in competing score: none, for all markets and for the ceiling's own markets).

### Part H: the 40 long-running markets (verdict)

| Variant | Period | Fills | Spread earned | Adverse moves + inventory | Rewards (modelled) | Net | Excess a year (90% range) | P | Null position | Passes |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 d = v/4 | fit | 3,362 | $3,698 | -$4,827 | $536 | -$593 | -81% (-220% to +36%) | 0.86 | 0.99 | - |
| V2 d = v/2 | fit | 1,129 | $2,538 | -$2,604 | $219 | +$152 | +16% (-59% to +91%) | 0.34 | 0.55 | - |
| V3 d = 3v/4 | fit | 464 | $1,590 | -$1,661 | $66 | -$5 | -5% (-66% to +55%) | 0.54 | 0.56 | - |
| V1 | **test** | 2,285 | $2,241 | -$3,648 | $436 | -$971 | **-257%** (-434% to -95%) | 1.00 | 1.00 | no |
| **V2 (headline)** | **test** | 838 | $1,786 | -$2,278 | $197 | -$295 | **-81%** (-238% to +57%) | 0.81 | 0.93 | **no** |
| V3 | **test** | 375 | $1,211 | -$1,433 | $46 | -$176 | **-50%** (-181% to +69%) | 0.74 | 0.76 | no |

Capital was $14,000 a day across the 40 markets (4 x the minimum size each). In dollars for a $2,000 account, the
headline in the test: rewards **+$2.81 a day**, trading **-$7.02 a day**, net **-$4.21 a day**. T-bills: +$0.23.
The fit period (V2) made +$1.09 a day on $2,000; it did not hold up.

Sensitivities (test, V2; shown, not judged):

| Change | Excess a year | P | Null position |
|---|---|---|---|
| Optimistic competition | -50% | 0.69 | 0.93 |
| Rewards only from each pool's current start date | -112% | 0.90 | 0.93 |
| Fills also at my price (first in the queue) | -64% | 0.75 | 0.90 |
| Rewards as if quoting all day (added after the fit) | +199% | 0.029 | 0.93 |
| Same, without the 2 index-range markets | +8% | 0.44 | 0.94 |

The trade-confirmed reference exists only ~23-32% of the minutes, so the registered model pays rewards for under a
third of the day. "All day" fixes that, and looks good, but 57% of its rewards come from 2 markets whose
competition was read in their last hour (empty books), and it still counts fills only when the reference exists
(the jumps after quiet hours, the worst fills, are left out). Without those 2 markets it is +8% a year, P 0.44.

### Part T: the paper ceiling's own markets, with real fills

40 markets, 93 market-days (most markets were hours to days old), 191 fills: spread +$110, adverse moves
-$183, rewards (modelled) +$277, net **+$205**, i.e. +2.3% a dollar a day (+$47 a day on $2,000 on paper). Do not
trust it: the markets were picked because their books were empty at one moment, that moment's competition was
applied to their whole past, none had reached its result (Part S shows that is where the losses come), and one
weather market made 30% of the rewards.

### Part S: 20 markets that closed in November (trading leg only)

569 fills: spread +$638, net **-$696** (-4.6% a dollar a day; about -$35 a market on $200 of capital). 17 of 20
ended holding inventory, 13 of them on the losing side: during a game the price runs one way, and the resting
order on the wrong side keeps getting filled until the inventory cap stops it. Today's game markets pay small pools (about 400 found by slug,
median about $1 a day), far below what would cover this.

### Part S2: daily-temperature markets that ended Nov 27-29 (the ceiling's biggest slice)

10 city/kind pairs drawn at random from today's weather reward markets, all their buckets for Nov 27, 28 and 29
with volume >= $1,000: 170 markets, 462 market-days, 2,897 fills, from creation to the result (V2, 20 shares a
side). Trading including the result: **-$1,136** (spread +$1,300 earned, then lost to the moves). Rewards, modelled
generously (today's pool and competition for the same city, quoting every minute of the market's life): **+$957**.
Net **-$179** (-0.5% a dollar a day; -$10 a day on $2,000). 108 of 170 markets came out ahead (median market:
trading -$1.34, reward +$5.02), but the losers lost much more: the bucket that turns out right jumps to $1 and the
others to $0, and a resting order is filled on the way.

### Part W: what real makers were paid in November

| Item | Value |
|---|---|
| Maker wallets found on the 40 markets / sampled | 981 / 100 |
| Paid any liquidity reward in November | 68% |
| Reward a day: 25th / median / 75th / 90th / 99th percentile | $0 / $0.39 / $4.45 / $55 / $815 |
| Top 10% of the sample's share of its rewards | 92% |
| Maker rebates | 58% got some in November, but tier-0 wallets (95 of 100) were last paid on Nov 21; tiers 1-2 still paid on Dec 1 |

Wallet capital is unknown, so these are not returns. They show who gets the pool: a few large, fast accounts.

## Compared with the alternatives

| Option | Over the test or year | On $2,000 |
|---|---|---|
| Passive rewards market making, headline (test, Nov 21-30) | -77% a year (before T-bills) | about -$4 a day |
| 3-month T-bills (13-week rate, Nov 2026) | +4.1% a year | about +$0.23 a day |
| Holding SPY (Dec 1, 2025 - Nov 30, 2026) | +8.9% (Nov 2026: -3.0%) | +$178 a year |
| Holding BTC (Dec 2025 - Nov 2026, from round8/xvenue) | -34% (Nov 2026: -23%) | -$670 a year |
| Staking SOL | about +5% a year on top of SOL's price | |
| The memecoin rule | about -5% a trade | |

## What it would take in practice ($700-$2,000)

- An account: a crypto wallet holding USDC/pUSD on Polygon. Polymarket's international site blocks or limits some
  countries; check your local rules first. This is a form of betting; only adults where it is allowed may use it.
- A bot that keeps a bid and an ask within a few cents of the midpoint on dozens of markets, resizes them to the
  minimum size, and cancels within seconds on news or a game event. Resting orders that are not moved are what Part
  H and Part S simulate, and they lose.
- Money tied up in every quote (a two-sided quote of 200 shares holds about $200) and in the inventory it builds.
- Rewards under $1 a day are not paid; maker rebates need $200,000 of weighted fills a month.
- **A forward recorder (sketch only; the owner decides, nothing was built):** every 5-10 minutes, record the books
  of ~100 reward markets and the rewards listing once a day; for 2-4 weeks, paper-quote at v/2 with fills on trades
  through the price, compute the reward share from the recorded books, and settle at the results. This would replace
  the one-snapshot assumption, the part no historical data can test.

## Honesty

- **Order of work:** plan (03:51) -> listing and Gamma metadata -> fixed set frozen (04:07) -> books read -> part T
  list and a wider blinding filter committed (04:13) -> trades -> fit (a bug fixed: the feed's side field) -> fit
  results, the "all day" sensitivity and the headline committed (04:16) -> test scored once -> parts W, S, F ->
  second snapshot (05:00) -> part S2 list committed (05:04) -> its trades read and scored.
- **Variants:** 3 (k = 3), each with 5 sensitivities; parts T and S2 and the "all day" sensitivity were added after
  data had been read (logged). The 2-market exclusion is a post-hoc cut, shown as such.
- **The verdict rests on modelled rewards.** Rewards use today's pools and today's competition for all of November.
  The optimistic, "all day", part T and part S2 versions show how much this matters. None passes: the "all day"
  version that comes close depends on two markets read at the wrong moment; part T looks positive on 93
  market-days that had not reached their results; part S2, which includes the results, does not.
- **Maker rebates** were set to zero (today's rule for small makers). In Nov 1-20 small makers still got some, so the
  fit period is slightly pessimistic for real makers then (Part W: median rebate $0.11 a day).
- **Blinding:** memecoin, pump.fun and non-major crypto markets were dropped by script before titles were shown;
  the first filter missed two token-delisting markets (seen only as titles in the part T list, then dropped and
  logged). Model names in titles and slugs are replaced by "[model]". Nothing about the bot was opened. No exposure
  to log.

## Limits

- Two live snapshots 53 minutes apart, on one night (Dec 1, 04:07-04:09 and 05:00-05:02 UTC); competition can change by the
  minute and by time of day.
- Fills are trades printing through the price; a real order inside the spread would also attract trades that never
  happened, and a real bot would move its quotes. The trade feed shows one taker row per fill.
- The fixed set is long-running politics, geopolitics, economics, tech and culture markets (no game was old
  enough); part S covers games, part S2 daily weather, part T new markets. 40 markets, 30 days.
- Daily marks use the day's last trade; inventory at the end of the window is marked, not settled (no market in the
  set settled in November).
- The size-adjusted midpoint and the competing score are computed from the aggregated book (orders of several
  makers at one price cannot be separated).

## Sources

| Data | Where (public, no key) | Used for |
|---|---|---|
| Rewards program and formula | https://docs.polymarket.com/programs/liquidity-rewards.md | scoring formula, sampling, payouts |
| Maker rebates | https://docs.polymarket.com/programs/maker-rebates.md ; https://docs.polymarket.com/api-reference/rebates/get-maker-tiers-for-addresses.md | tiers, $200,000 threshold |
| Fees | https://docs.polymarket.com/trading/fees.md ; https://docs.polymarket.com/market-data/market-details.md | makers pay no fee |
| Reward listing | https://clob.polymarket.com/rewards/markets/multi | pools, min size, max spread |
| Order books | https://clob.polymarket.com/books (POST) | live competition |
| Market metadata | https://gamma-api.polymarket.com/markets | tick size, dates, tags, closed markets |
| Trades | https://data-api.polymarket.com/v2/trades (docs: https://docs.polymarket.com/api-reference/feeds/list-trades.md) | fills, reference price, marks |
| Wallet payouts | https://data-api.polymarket.com/v2/activity (docs: https://docs.polymarket.com/api-reference/feeds/list-account-activity.md) ; https://gamma-api.polymarket.com/v1/maker-tier/tiers | part W |
| T-bills | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates | 13-week rate by day |
| SPY | https://query1.finance.yahoo.com/v8/finance/chart/SPY (one request; stooq.com asked for a browser check and was not used) | comparison |
| BTC | https://data.binance.vision (daily klines) ; research/quant/round8/xvenue/RESULTS.md | comparison |

## Files and rerun commands

Folder `research/quant/round8/pmrewards/`: PLAN.md, RESULTS.md, TABLES.md; set.csv (the 40 frozen markets),
partT_set.csv, settle_set.csv, partS2_set.csv; live_1.json and live_2.json (snapshot summaries),
live_1_markets_used.json (competition of the markets used), compare.json; results_fit*.json, results_test*.json,
fit_choice.json, partT.json, settle.json, partS2.json, wallets.json, feasibility.json; scripts common.py,
list_rewards.py, snapshot.py, freeze.py, fetch_trades.py, backtest.py, partT.py, settle.py, partS2.py, compare.py,
wallets.py, feasibility.py, report.py.

    R=research/quant/round8/pmrewards; S=<empty scratch folder>; P=".venv/bin/python -I"
    $P $R/list_rewards.py --out $S/listing                       # ~15 min
    $P $R/freeze.py --frame $S/listing/frame.json --out $R/set.csv
    $P $R/snapshot.py books --frame $S/listing/frame.json --out $S/books1
    $P $R/snapshot.py metrics --frame $S/listing/frame.json --books $S/books1 --out $S/live_1.json
    $P $R/fetch_trades.py --set $R/set.csv --out $S/trades
    # T-bills: Treasury daily bill-rate CSV for 2026 into $S/treasury/bills_2026.csv
    $P $R/backtest.py --set $R/set.csv --trades $S/trades --live $R/live_1_markets_used.json \
        --tbill $S/treasury/bills_2026.csv --period fit --out $R/results_fit.json      # then --period test
    #   (with today's trades and the committed competition file, results_test.json reproduces byte for byte)
    #   sensitivities: --sens optimistic | cfgstart | queuefirst | allday
    $P $R/partT.py select --live $S/live_1_markets.json --frame $S/listing/frame.json --out $R/partT_set.csv
    $P $R/fetch_trades.py --set $R/partT_set.csv --out $S/tradesT --start 2026-11-16
    $P $R/partT.py score --set $R/partT_set.csv --trades $S/tradesT --live x --res $R/partT.json
    $P $R/settle.py list --out $S/closed --set $R/settle_set.csv
    $P $R/fetch_trades.py --set $R/settle_set.csv --out $S/tradesS --start 2026-10-01
    $P $R/settle.py score --set $R/settle_set.csv --trades $S/tradesS --variant V2 --res $R/settle.json
    $P $R/fetch_trades.py --set $R/set.csv --out $S/makers --makers
    $P $R/wallets.py --makers $S/makers --out $S/activity --res $R/wallets.json
    $P $R/feasibility.py --out $S/feas --res $R/feasibility.json
    $P $R/snapshot.py books --frame $S/listing/frame.json --out $S/books2      # second snapshot, later
    $P $R/snapshot.py metrics --frame $S/listing/frame.json --books $S/books2 --out $S/live_2.json
    $P $R/compare.py --a $S/live_1_markets.json --b $S/live_2_markets.json --sets $R/set.csv $R/partT_set.csv \
        --res $R/compare.json
    $P $R/partS2.py select --frame $S/listing/frame.json --live $S/live_1_markets.json --out $S/weather_events \
        --set $R/partS2_set.csv
    $P $R/fetch_trades.py --set $R/partS2_set.csv --out $S/tradesS2 --start 2026-11-20
    $P $R/partS2.py score --set $R/partS2_set.csv --trades $S/tradesS2 --res $R/partS2.json
    $P $R/report.py --dir $R

Raw downloads were kept in a scratch folder and deleted at the end. Rerunning later gives different numbers: pools,
books and markets change every day.
