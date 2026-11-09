# Shadow-trade candles from the coin's own on-chain trades (Nov 8-9, 2026, round 6)

## In plain English

1. The problem: some shadow trades never get a price history (pump.fun blocked, GeckoTerminal silent), so they stay
   open and the certification counts each as a total loss forever. The home PC had 44 of them.
2. Fixed by reading the coin's own trades from the chain and building the 1-minute candles the replay needs.
3. Checked on 22 of F's coins (Oct 1-16): the chain and GeckoTerminal give **the same result (mean gap -0.2
   points, median 0.4; 20 of 22 within 5 points, the two outside are +180% and +290% jackpots 6 points apart;
   same exit reason 21/22, same sign 22/22)**. The graduation time agrees to the second on all 17 graduations. The
   minute closes agree to 0.00% on the typical minute.
4. Cost: about **60 Helius credits a graduate, 85 a never-graduate** (worst seen 270). Scoring the 44 stuck trades
   once is ~4,000 credits; the ongoing ~5 a day is ~15,000 a month (the free plan has 1,000,000).
5. Built and wired (your yes, Nov 9): when GeckoTerminal gives a coin up, the bot scores it from the chain, with
   the same exit rule and costs. Each such trade is stamped `candle_src: chain` so reports can split them. Off with
   `memebot set strategies.boost.shadow_chain_rescue=false`. The certification's fingerprint is unchanged (1eef0f8e).
6. Needs the pull and a restart; it works with the fallback setting on (`shadow_data_source: fallback` or `gecko`).
7. Merge note (Nov 9): the chain also takes a coin GeckoTerminal has been asked about 19 times (~7 h) without
   returning one candle (data/gecko_shadow.py RESCUE_AFTER_LOOKUPS), not only at its give-up (~29 h). The
   certification writes a day ~7 h after it ends and never rewrites it, so a rescue at ~29 h would still count the
   trade as a total loss there; the other tests read the book itself and get it either way.

VERIFIED = measured here (public RPC, GeckoTerminal) or read from the code. REPORTED = taken from a document.

## 1. The gap this fills

`ShadowBook.resolve_once` (strategy/boost.py) needs two lookups a trade: when the coin graduated and its 1-minute
candles in SOL a token; `replay_variant` then buys at the 85% close and sells 300 s after graduation, or at the 2 h curve
time stop. pump.fun's candles are Cloudflare-blocked since ~Oct 30; GeckoTerminal stands in (data/gecko_shadow.py)
but never answers for some coins and gives up after `MAX_LOOKUPS` (40). The trade then stays open, and
`certify.cohorts` counts a buy without a result as `-reserve` (-1.0046 stakes) for good ("unresolved"). The chain has
every trade of every coin: the bonding curve's `TradeEvent`s (pump.fun; the virtual reserves after each trade) until
the migration, and the PumpSwap pool's `BuyEvent`/`SellEvent`s after it.

## 2. What was built (VERIFIED by tests, fakes only)

**`memebot/data/chain_candles.py`**: `ChainCandles`, the same two lookups `GeckoShadowApi` offers, so it slots behind
the fallback.
- `graduated_at(mint)`: one `getAccountInfo` on the curve (`complete` flag; a coin on its curve costs one call), then
  the curve's newest successful transactions until the migration (`MigrateV2` + `CreatePool`; later `MigrateV2`s
  that log "already migrated" are skipped; fee sweeps and creator-fee payouts follow it, a dozen seen). Its block
  time is GeckoTerminal's `pool_created_at` (section 3: identical on 17/17).
- `candles(mint, created_ms, before_s)`: the curve's trades from the trigger (less a minute) to the graduation or
  `before_s`, then the pool's to g + 600 s, merged as swap-api and GeckoTerminal merge them (`merge_candles`).
  The price of a trade is what the trader paid or got, fees in (`paid`: the curve's `sol_amount / token_amount`,
  the pool's `user_quote_amount / base_amount`), which is what GeckoTerminal's candles record (section 3); the
  reserves' price after the trade is kept too (`price`).
- Two ways to read a window. **"edges"**: the first and the last trade of every minute (open and close exact; high
  and low only as far as those two trades reach). A successful transaction on the pool isn't always a trade: an MEV
  bot's probes name the pool, succeed and trade nothing, hundreds in a row in the buyback's busiest seconds, so an
  edge is probed at widening depths into the minute (`EDGE_DEPTHS`, Fibonacci: 15 reads reach 600 transactions deep)
  and the first trade found stands for it. **"full"**: every transaction (exact high and low). The bot's rule reads
  opens and closes only (no stop), so "edges" is enough for it; the stop variants read lows.
- Standard RPC methods only (`getAccountInfo`, `getSignaturesForAddress`, `getTransaction`, `getBlockTime`,
  `getBlock`): the public RPC and Helius both answer them, Helius at 1 credit each. With no time filter on
  `getSignaturesForAddress`, paging starts at an anchor near the window's end: a block found by `getBlockTime`
  from a reference (the migration's slot for the pool, the chain's tip otherwise), then `getBlock` (signatures only).
- A request budget for the shadow book (`scheduled=True`): a coin is asked at most `CHAIN_TRIES` (3) times,
  `CHAIN_RETRY_S` (6 h) apart, then given up; `NotDue` in between, which `resolve_once` already skips. The second
  call of a pass (the candles after the graduation) is free.
- `helius_credits(detail, full_txs)`: a lookup's cost as run, and the same window read in full through Helius's
  `getTransactionsForAddress` at 10 credits per 100 transactions (chain_tape.py).

**The wiring (Nov 9, the owner's yes)**, kept small:
- `ShadowDataFallback` (data/gecko_shadow.py) takes a `tertiary`: when GeckoTerminal raises `NotDue` for a coin in
  its `given_up` set, the chain answers instead and the trade is stamped `candle_src: chain` (the same stamp path as
  `gecko`; `resolve_once` is unchanged). The same `replay_variant`, the same costs, the same exits.
- `strategies.boost.shadow_chain_rescue: true` (config.py), outside the fingerprint (test); only active when the
  fallback is on. cli.py builds `ChainCandles` on an RPC client of its own (`rpc:candles` in the usage meter; 0.3
  requests a second on the public RPC, 2 on a private one).
- The report's recording line counts them: "from on-chain trades (GeckoTerminal gave up): N".

**`research/chain_candles_study.py`**: the cross-check below, every RPC and GeckoTerminal answer cached so a rerun
costs nothing. **`tests/test_chain_candles_nov08.py`** (12 tests): both decoders, the candles, the signature order,
the migration lookup (incl. the "already migrated" decoy and the one-call never-graduate), edges vs full, the
anchoring past a long tail, the Helius arithmetic, the schedule, the fallback hand-off and stamp, a shadow book
closing a given-up trade from the chain, the fingerprint.

## 3. Cross-check on F's coins (VERIFIED, Nov 8-9)

A seeded sample (`--seed 8`) of research/shadow_oct16.csv's rule buys triggered Oct 1-16 12:00 UTC: 15 graduates
with 0.5-8 min to graduation and 7 never-graduates ("time stop"/"6 h"); every window ends before the Oct 17 blind cut
and F is already-read exploratory data. Each coin's candles were read from the chain ("edges", public RPC at 0.3
requests a second, ~5 min a coin) and from GeckoTerminal (`GeckoShadowApi`, one call every 12 s), then compared
minute by minute, and the bot's rule (`replay_variant` under the book's exits: no stop, the 300 s sale, the 2 h curve
time stop, the buy on a candle closing at 85%) was replayed on both.

| | n | chain vs GeckoTerminal |
|---|---|---|
| Graduation time (the migration vs `pool_created_at`) | 17 (two never-graduates in the hold graduated days later) | median 0.0 s, range -1..0 s |
| Minute closes, trader's price (`paid`) | 497 common minutes | median diff 0.00%, median \|diff\| 0.00%, p90 1.2%; 432/497 within 1% |
| Minute opens | 497 | median 0.00%, median \|diff\| 0.53%, p90 3.2%; 312/497 within 1% |
| Highs / lows ("edges" reads two trades a minute) | 497 | highs read 1.5% low, lows 1.4% high on the median minute; p90 13% / 21% |
| Pool minutes' closes | 155 | median \|diff\| 0.20%, p90 3.0%; 0 of the 16 sale minutes read as a single trade (7 of the 155 pool minutes did) |
| Reserves' price (`price`) instead | 497 | closes median \|diff\| 0.32%, pool closes +1.2% high: GeckoTerminal records what the trader paid |
| **The rule's result, chain minus GeckoTerminal** | **22 scored on both (22/22)** | **mean -0.16 points (sd 2.1), median \|diff\| 0.36; 18 within 2 points, 20 within 5; same exit reason 21/22 (one "6 h"/"time stop" label), same sign 22/22, same graduated flag 22/22** |
| The rule's result, chain minus F's recorded (pump.fun's candles) | 22 | mean -0.17, median \|diff\| 0.86; 21 within 5 |

The two outside 5 points are the jackpots (OFF +179 vs +173, Freddy +285 vs +291): one minute moves tens of points
there and the sale minute's interpolation carries the two sources' trade order straight through, as the Oct 26
cross-check found between GeckoTerminal and pump.fun. What the study fixed on the way: in one coin's sale minute
(T-SOL) 97% of the pool's 1,658 successful transactions were an MEV bot's probes (program 2a47Lm8m..., which names
the pool and its vaults and trades nothing), so the first readings of that minute found one trade and read the sale
19 points high; the widening probes plus the dense sweep of the sale minute (section 2) brought it to +41.6 vs
GeckoTerminal's +40.7, at 252 credits for that coin. The pool's token vaults and the creator's fee vault see the same
probes (checked), so there is no cheaper address to read.

Reading it: **GeckoTerminal is a view of the same trades.** Where both score a trade they agree to the point on
the typical trade, exactly on the exit reason and the graduation time, and the residual is the one each candle
source already carries (the sale minute's interpolation). The mean gap, -0.2 points with a standard error of ~0.4,
is smaller than the GeckoTerminal-vs-pump.fun lean measured Oct 26 (+0.7; research/SHADOW_DATA_FALLBACK_OCT26.md):
a chain-scored trade reads like a GeckoTerminal-scored one.

**Coverage.** The chain scored 22 of 22; GeckoTerminal had all 22 here too, so this sample can't say how many of the
home PC's ~5 unscored trades a day the chain would catch, only that the chain has no "unknown coin" failure mode:
every coin's trades are on it, and the two things that can stop a lookup are the page cap (one pool here had 132,000
signatures in its first 11 minutes: 138 pages) and the RPC's availability. The home PC's 44 can be counted once the
pull runs: each closes with `candle_src: chain` or stays open with "given up" in the log.

## 4. What it costs (VERIFIED counts; Helius prices REPORTED from research/RPC_BUDGET_OCT26.md)

Per coin, the "edges" lookup as run (every call 1 credit on Helius), and the same window in full:

| | graduates (15) | never-graduates (7) |
|---|---|---|
| Successful transactions in the window (trigger to g+600 s / to the trigger + 6 h) | median 4,900, max 80,000 | median 3,000, max 6,500 |
| Signature pages (1,000 a page) | median 10, max 138 | median 5, max 9 |
| Transactions read ("edges", with the research's extra minutes; the sale minute's sweep included) | 30-230 | 30-150 |
| **Credits, "edges"** | **median 61, max 268** | **median 84, max 170** |
| Credits, "full" via getTransactionsForAddress | median 496, max 7,986 | median 311, max 658 |

The research read ~40 extra minutes a coin for the comparison; the bot's lookup reads the minutes that exist, which
for a graduate are the few curve minutes plus the pool's ten. ~5 given-up trades a day at ~80 credits is ~400 a day,
~12,000 a month, 1.2% of the free plan; the 44 stuck trades once are ~4,000. "Full" is unaffordable for busy pools
and unneeded: the rule reads opens and closes. On the public RPC a coin takes 3-10 minutes at 0.3 requests a second;
the schedule (3 tries, 6 h apart) keeps a coin that never closes from draining anything.

## 5. Limits

- "edges" highs and lows are inside the true range by ~1.5% on the median minute (13-21% at p90): the stop variants
  (-30%, -50%) fire slightly late on chain-scored trades; the bot's rule has no stop. "full" fixes it at 5-30x the cost.
- The curve's `paid` price is the trade's average, so a huge single trade's candle differs from the reserves' close by
  its own impact; GeckoTerminal does the same.
- An MEV bot's probes (successful, trade-less transactions naming the pool, up to 97% of a busy minute) can hide a
  minute's first or last trade: the widening probes reach 600 transactions deep and the sale's minutes are swept up
  to 80 reads further, but a minute can still come out as one trade (7 of 155 pool minutes here, none of them a sale
  minute; the candle then reads flat and a stop variant may miss a low).
- The page cap (200 pages, 200 credits worst case) can cut the earliest pool minutes of a monster pool; the trade then
  closes on what exists (resolve_once's replay reads the sale minute, which is read first, newest-first).
- Nothing here gives 1-second data (the hybrid's g+30 call stays a candle score, counted at the lower of the two by
  `certify.final_result`, as for GeckoTerminal-scored trades).

## Blinding

Only coins triggered Oct 1-16 12:00 UTC with windows ending before Oct 17 00:00 UTC were sampled, read or printed
(F's rows are already-read exploratory data). No trade after the cut was requested from the chain or GeckoTerminal;
the wiring's tests use synthetic data only. No exposure.
