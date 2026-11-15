# Speed: can the bot buy at 99% and sell the pool's spike fast enough? (speed, quant round, Nov 15)

This note checks two versions of the late-curve rule.

- **A. The scan-clock version** (the round's auditor, Nov 15). It decides at the bot's own 5 s look:
  - **Buy:** at the first look that sees the coin's last trade at 0.99-1.01x the graduation price, on a curve not yet
    complete. It fills 2 s after the look, and graduation comes a median 16 s later.
  - **Sell:** at a pool swap crossing 1.7x the fill (filled 2 s later), else at g+302 s.
  - **Result:** +7.6% a trade on discovery, +7.8% / +8.1% with 3 s / 5 s fills.
- **B. The trade-stream version** (research/quant/strat-pool/RESULTS.md). It decides on the curve trade that first
  reaches 99%, filled 2 s later. It sells at 1.7x the fill, else into the buyback agent from g+294 s. Result: +3.9 to
  +4.0% a trade.

V = VERIFIED (measured here today, read from the repo's code, or from a primary source). R = REPORTED (a vendor or
a third party; not re-checked). E = my estimate, arithmetic shown. "Points" are % of the stake.

## The verdict

**Version A runs on what the bot already has. No faster feed, no server, no paid plan.**

1. **The scanner already sees what A needs.**
   - Every look reads the on-chain curve feed's last state of every curve. That state is ~0.5 s behind the chain
     (p90 ~0.7 s, measured).
   - This needs `scan_source` `fallback` or `chain`: pump.fun's web list refuses the home PC.
   - The looks are 5 s plus the scan's own run time apart.
2. **Today's buy path fits A's 2-5 s.**
   - Look to fill: ~1.0-1.3 s in paper.
   - Look to a landed live transaction: ~2.5-4 s (E), p90 ~5-6 s with one re-broadcast. Most of that is the build:
     ~2-3 s measured at home on Oct 26.
   - That is inside A's 2-5 s on most buys and at its edge on the slow ones. A holds at 5 s (+8.1%).
   - Paper fills *sooner* than the backtest's 2 s, so A should also be checked at a 1 s fill.
3. **The sale needs one setting and, ideally, one small websocket.**
   - The 2 s pool poll meets A's 2 s fill on average, as long as the rule isn't under BOOST's 10 s "quiet" pool reads
     (they apply only to strategy `boost`).
   - A poll can miss a crossing that lasts under 2 s. Polling costs up to ~0.3M Helius credits a month more; the free
     plan has 1M and the bot uses ~0.76M.
   - A pool websocket sees every slot for almost no credits.
4. **The g+302 fallback lands ~g+303-307 on the chain's clock.** That is ~20 s before the agent's last buy (median
   327 s today). Fine.
5. **Building A for paper is ~2-3 days of agent work:**
   - the rule's own entry path (BOOST's refuses coins past 97%);
   - the 1.7x take-profit;
   - the g+302 sale;
   - the pool websocket.
6. **One warning for both versions: fewer curves may linger at 99% today than in the data.**
   - In 37 minutes of today's chain, 3 of 11 organic curves were still open after the slot that reached 99%. On
     discovery it was 46%.
   - pump.fun's Oct 8 change predicts this. But 11 curves is only a lead (B4); paper will count it properly.

**Version B also works from the home PC with free pieces, but needs more building.**
- It needs a trigger on each feed message, a deliberate ~1 s wait and the pool websocket.
- Re-run at other speeds, B does best with the buy filled ~1-2 s after the 99% trade. Faster is *worse*: +2.2% at
  under 1 s, against +4.3% at ~1.5 s. So neither version needs a race.
- B's details are in Part B. Its re-run results, the race against the curve's completion, the send paths, pump.fun's
  changes, the backtest latency and the costs all apply to both versions.

## Part A: the scan-clock version

### A1. What the scanner sees every 5 s, and how stale it is (V, the code; the lag measured)

**Where the coins come from.** `scan_source` picks it. The default is `board`, pump.fun's web list (config.py:321;
config.example.yaml:69).
- pump.fun's web APIs refuse the home PC since ~Oct 30. In `board` mode a failed scan returns no coins
  (engine.py:1355-1372), so version A needs `fallback` or `chain`. Then each scan is `CurveFeed.coins()`
  (curve_feed.py:297-322, via `ScanSources.scan_coins`, :566-590).

**What a row is.**
- **One row a curve, the state after the last slot that traded on it.** It carries the market cap from the virtual
  reserves (`frac` of the graduation price), the complete flag, the peak and the feed's own clocks: `state_age_s`,
  `slot`, `writes` (curve_feed.py:282-295).
- A curve changes only when someone trades. So "the coin's last trade at 0.99-1.01x" and "not complete" are exactly
  this row's `market_cap` and `complete`.
- **Completed curves** stay in the scan for 10 minutes as `complete: True` rows (`DONE_KEEP_S`, curve_feed.py:52,
  :305-309).
- **A curve with no write for 60 s drops out** (`FRESH_S`, curve_feed.py:51, :310-311). The engine then reads the
  watched coins missing from the scan on-chain: at most every 10 s, every 60 s when none is near the buy level
  (engine.py:119-122, :1576-1598).
  - A coin that sits at 99% for a minute without a trade is therefore seen 10-60 s apart.
  - The "near" test is keyed to BOOST's 85% (engine.py:1600-1615); it must include 99% for this rule.
- **After a websocket drop** the curves it may have missed are left out until one batch read refreshes them
  (curve_feed.py:430-446, `_stale`). That read runs every 1 s once reconnected (`RESOLVE_EVERY_S`, curve_feed.py:59,
  :458-466), so a look right after a drop can miss a coin for a scan or two. The public RPC drops ~22 times in
  20 min (Oct 26), so Helius's websocket is better here.

**How stale.**
- The feed asks for `confirmed` (curve_feed.py:90). Measured today (section B1), the write arrives a median
  0.52 s after the node got the slot's first shred (p90 0.71 s). That is **~0.4-0.65 s after the trade** (E).
- At `processed` it would be ~0.2 s sooner. Version A doesn't need it.

**How often.**
- `boost_once` runs every `scan_interval_s` = 5 s (config.py:312; engine.py:4079-4080). `_loop` waits the 5 s after
  each scan finishes (engine.py:4005-4016), so looks are 5 s plus the scan's run time apart.
- A buy decided inside a scan delays the next look by its order: `_boost_pending_check` awaits `_boost_buy`
  (engine.py:1989).

**What today's BOOST rule would do with such a coin.** It wouldn't buy:
- a coin first seen past 97% is dropped (engine.py:1938-1939);
- a buy past 97% is refused (`max_buy_frac`, config.py:347; engine.py:2101-2102).

Version A needs its own entry path. It can reuse the scanner's rows as they are.

### A2. The buy path, from the look to a landed fill

| Step | Code | Time |
|---|---|---|
| The look sees the row | engine.py:1342-1380 | 0 (the row is ~0.4-0.65 s behind the chain) |
| The rule's checks: a fresh curve read (catches "graduated before the buy"), the mint check | `_boost_order`, engine.py:2041-2095 | 1-2 round trips: ~0.05-0.2 s from home (22-32 ms each, HOSTING_OCT26) |
| **Paper:** the order waits `paper.latency_ms` = 900 ms, then re-reads the curve and fills at that price, or refuses if the curve has completed | paper.py:70-90, config.py:756-757, engine.py:1628-1650 | **~1.0-1.3 s after the look** (E) |
| **Live:** wallet reads + Jupiter /build, the route check, the simulation, sign, send (`skipPreflight`) | live.py:638-890 | ~0.4-1.0 s by the code's clocks (SALE_LANDING_NOV08 section 1); **~2-3 s measured** on the home PC's Helius node, Oct 26 (research/LIVE_DRYRUN_NOV08.md:49-50) |
| **Live:** the leader includes it | | 1-5 slots, 0.2-1.1 s (Helius benchmark p50 5 slots, measured late) |
| **Live:** re-broadcast if not landed | live.py:891-940 (every 2 s; confirm poll 0.8 s, :152) | ~5% of sends (R: 93-94% land first time), +2 s |
| **Live total** | | **~2.5-4 s after the look, p90 ~5-6 s** (E) |

- **This is inside the backtest's 2-5 s,** at its upper end live. If it needs to be faster, build the route
  while the coin approaches 99% and refresh it, or use the direct build (B6 item 6): either takes ~1-2 s off.
- **The race against the completion is mild.** Graduation comes a median 16 s after the look. If the curve
  completes while the order is on its way, the buy fails with `BondingCurveComplete` and costs its network fee
  (B2). Paper already refuses that fill (engine.py:1640-1644).
- **What A's backtest should assume:**
  - paper: a 1-2 s fill;
  - live from home: p50 ~3 s, p90 ~5-6 s, with ~5% re-sent once (+2 s).
  - A rented server saves only the round trips, ~0.2-0.3 s of the ~2-3 s build (E: ~10 round trips at ~25 ms
    against ~2 ms). The build's own work (Jupiter, the simulation) stays.
- **One mismatch to check:** paper fills at ~1.0-1.3 s, sooner than the backtest's 2 s. Version B's buy got worse
  when it filled sooner (B5). Score version A at a 1 s fill too, or give this rule a ~2 s paper latency.
- **It is measured already, on the home PC.** Every BOOST decision journals its clocks: `scan_at`, `validated_at`,
  `submitted_at`, `outcome_at` (engine.py:2024-2040, as `decision_clocks` on the shadow trade). These are mechanism:
  they can be read without any outcome. Live adds send -> landing (order_attempts, LANDING_OCT26).

### A3. The sale: the 1.7x take-profit and the g+302 fallback

**The take-profit, decided on a swap crossing 1.7x, filled 2 s later.**
- **Today's feed is a 2 s poll.** `fast_exits_once` prices every held pool with one `getMultipleAccounts` every
  `fast_price_interval_s` = 2 s (engine.py:2677-2703; config.py:551). It runs the exit at once.
  - The take-profit itself exists: `exits.take_profits`, gain relative to the entry (portfolio/exits.py:211-225).
    BOOST's profile sets it empty (config.py:618, :634).
  - The decision comes 0-2 s after the crossing (mean ~1 s, E). The sale's path is ~1.0 s in paper and ~1-3 s live
    (live.py `_sell`; ~2-3 s measured for an order's build at home, LIVE_DRYRUN_NOV08).
  - So the sale lands **~2-4 s after the crossing swap in paper, ~2-5 s live** (E), against the backtest's 2 s.
  - Version B's re-run found its pool sale's result flat from 1 to 5 s (+3.95 / +3.89 / +3.89%, B5). The
    poll's lateness should cost little. Check that on A's own sale.
- **Two limits of the poll:**
  - **BOOST's quiet reads.** Between g+60 and g+284 a `boost` position's pool is read only every 10 s
    (`quiet_pool_reads`, config.py:497-504; engine.py:127-129, :2806-2824). Run A as its own strategy name and they
    don't apply.
  - **A poll sees the state every 2 s, not each swap.** A spike that crosses 1.7x and falls back inside 2 s is
    missed. The backtest counts it.
- **Credits (E).** One read every 2 s while any position is held. At ~60 trades a day held ~5 min each, that is up
  to ~9,600 reads a day, **~0.3M Helius credits a month**. Overlapping positions share a read, so it is less. Today
  the bot runs at ~0.76M of the free plan's 1M (RPC_CUT_NOV08).
- **The exact match is a websocket.** `accountSubscribe` at `processed` on the pool account and its two vaults
  (option B in B1). It gives the state after every slot with a swap, ~0.3 s late, and costs ~0.6 MB a coin
  in credits (~12). It is modelled on agent_watch.py (built, not wired). Build it if A goes forward.

**The g+302 fallback.**
- **The bot's g** is when it notices the completion (`_mark_graduated`, engine.py:671-676). It moves back to
  pump.fun's pool timestamp only when swap-api answers (engine.py:722-735), which it doesn't at home since ~Oct 30.
  At home, g is the feed's notice: ~0.5 s late. If the websocket was down, g is the held coin's curve backstop read
  (feed_prices.py: every 10 s).
- **The sale's timing.** It is decided on the first 2 s pass after g+302 and lands ~1-2 s later: **~g+303-306 on
  the bot's clock, ~0.5 s more on the chain's** (E). A fixed sale time already exists: `boost_sell_after_s`
  (config.py:560; portfolio/exits.py:196-199).
- **The margin.** The agent's last buy comes at a median 327 s today, in two groups at 316-318 s and 325-333 s; 1-4
  of its buys land after 294 s (PUMP_CHANGES_NOV15 section 5). So a g+303-306 sale still sells into the buyback on
  nearly every coin. The margin is ~10-25 s.
- **If the agent speeds up again** by another Nov 4 step (~12-15 s), the earlier group would end near g+302. The
  vault-keyed sale (built, off: config.py:568-576) would then be the fix.

### A4. What building version A takes

| # | Change | Files | Size |
|---|---|---|---|
| 1 | The rule: watch every coin triggered in the last 2 h. At the first look with `frac` 0.99-1.01 and not complete, buy (its own path: no 15 s look, no 97% cap). The curve stops, the 1.7x take-profit, the g+302 sale, own strategy name | new memebot/strategy/late_curve.py, engine.py (wiring in `boost_once`'s scan, capacity, journal), config.py (`strategies.late_curve`, off) | ~250-350 lines + tests |
| 2 | The "near the buy level" read for quiet watched coins includes 99% | engine.py:1600-1615 | ~5 lines |
| 3 | The pool websocket (or accept the 2 s poll and its credits) | new memebot/data/pool_watch.py, engine.py | ~150 lines + tests |
| 4 | Paper's latency for this rule set to the backtest's 2 s (or score the rule at 1 s) | paper.py / config | ~20 lines |

- **Effort (E):** ~2-3 days for paper. Live then needs only what any live trade needs (LANDING_OCT26), plus a v3
  curve buy if the stake grows past ~0.5 SOL (B2).
- **A new strategy is a new registered paper test:** the owner's decision (ideas.md section 1).

## The numbers in one place

| | Version A on today's path | Version B, home build (recommended for B) | Version B, rented server + gRPC |
|---|---|---|---|
| Trade -> the bot knows | ~0.5 s (confirmed websocket) | ~0.3 s (processed websocket) | ~0.1-0.2 s (R) |
| Knows -> decides | the next look: 0-5 s (that is the rule) | at once, then a deliberate ~1 s wait | at once |
| Build + check + sign | ~0.05-0.2 s of checks (paper); + ~2-3 s Jupiter /build and simulation (live, measured Oct 26) | inside the 1 s wait (needs the route built ahead or the direct build) | ~0.05 s |
| Send -> landed | paper: 0.9 s; live: ~0.3-1.5 s | the same, plus Sender's staked path | ~0.2-1.0 s |
| **Look or trade -> our fill** | **~1.0-1.3 s paper, ~2.5-4 s live (p90 ~5-6 s)** | **~1.3-2.3 s by design (p90 ~3 s with a retry)** | **p50 ~0.5 s, p90 ~1 s** |
| Pool sale after the 1.7x swap | ~2-4 s paper, ~2-5 s live (2 s poll); ~1 s less with the websocket | ~0.5-1.5 s (websocket) | ~0.5-1 s |
| Monthly cost | $0; up to ~0.3M more Helius credits without the websocket | $0 + ~0.03-0.15 SOL of failed-buy fees (live only) | US$105-215 (VPS + gRPC); $499+ on Helius |
| What its backtest says of that speed | A: +7.6% at 2 s, +7.8% at 3 s, +8.1% at 5 s (the auditor) | B: **+4.0 to +4.3%, ~1,700-2,100 trades** | B: worse if it fills under 1 s (+2.2%) |

The last row is discovery (29 days, pre-blind), not a forecast. A's figures are the auditor's; B's are B5's
re-run of strat-pool's tp1.7 daytime finalist.

## Part B: the trade-stream version, and what applies to both

The B verdict:
1. **B doesn't need a race either.** Re-run at other speeds on discovery (strat-pool's own code), it does best with
   the buy filled ~1-2 s after the 99% trade. It earns about the same at 3 s and still earns at 5 s, with fewer
   trades. A fill within the first second pays ~1 point more for the coin and adds trades that behave like a buy at
   graduation. The mean falls from +4.3% to +2.2%. The pool sale is as forgiving: 1-5 s all give the same.
2. **It needs reaction per trade, not every 5 s.**
   - Today's 5 s scan + Jupiter and simulation is ~3-10 s from the trade (BOOST's 15 s look comes on top for
     the BOOST rule).
   - A home build would react on each feed message and wait ~1 s for the checks. The route is built ahead as the
     coin nears 99%, since today's build takes ~2-3 s. Then it sends to the RPC and Helius Sender together. That
     fills ~1.3-2.3 s after the trade (E).
   - A server or gRPC feed is ~0.2-0.4 s faster, which B can't use.
3. **Lost races are cheap.** If the curve completes first, the buy fails with `BondingCurveComplete`. It costs its
   network fee: ~0.000025-0.000105 SOL, under 0.1 points a trade at 37-55 failures a day.
4. **Building B is about a week of agent work for paper,** plus the live fast path and its outside review (B6).

## B1. How the bot sees the curve today (both versions), and what would see every trade within 0.5-1 s

### What's wired today (V, the code)

- **The curve: a websocket on every bonding curve, already.** `CurveFeed` (memebot/data/curve_feed.py) keeps a
  `programSubscribe` on pump.fun's curve accounts.
  - The filters select curves by one byte of their virtual token reserves (curve_feed.py:85-90): "zone" ~25-99% and
    "top" (the last ~1% and the completion). Or narrow slices from 45% up (`feed_narrow`, off: config.py:503-505).
  - It asks for `confirmed` (curve_feed.py:90). A notification is the curve's state after each slot that changed it.
  - Since Oct 30 the scanner finds coins this way (`scan_source` "chain"/"fallback", config.py:312-321;
    research/ONCHAIN_DISCOVERY_OCT26.md).
- **For version B, the bottleneck is the loop that reads the feed, not the feed.** `boost_once` runs every
  `scan_interval_s` = 5 s (engine.py:4079-4080, config.py:312). It reads `feed.coins()` (curve_feed.py:297-322).
  Then comes the BOOST rule's 15 s look (engine.py:1342-1420). Nothing reacts to a single write.
- **PumpPortal** (memebot/data/pumpportal.py:209-217): the free `subscribeNewToken` and `subscribeMigration`
  streams. They name each curve's mint (curve_feed.py:186-199). The per-trade stream `subscribeTokenTrade` is off
  (config.py:49). It is metered at 0.01 SOL per 10,000 events and needs a funded key (R: pumpportal.fun).
- **The pool:** read with `getMultipleAccounts` (the two vaults plus the pool's virtual SOL, pool_price.py:1-21) every
  `fast_price_interval_s` = 2 s (config.py:551, engine.py:4058). Only **every 10 s between g+60 and g+284**
  (`quiet_pool_reads`, on: config.py:497-504; research/RPC_CUT_NOV08.md).
  - A websocket on the mint, to see the agent's buys, is built but not wired (memebot/data/agent_watch.py,
    `processed`).
- **The node:** Helius when `HELIUS_API_KEY` is set (config.py:1060-1062), else the public RPC. The budget default
  is Helius free's 1M credits a month (config.py:35-38); the bot uses ~0.76M (RPC_CUT_NOV08).
  - Since Apr 7 2026, Helius's standard websockets on every plan, Free included, run on its LaserStream backend:
    "up to 200 ms" faster, `processed` supported, 1,000 subscriptions a connection, 2 credits per 0.1 MB (R: Helius
    blog and billing docs).

### Measured today: how late a plain websocket is (V)

From this sandbox (a US cloud server behind a proxy), on the public RPC. Three probes of 20-210 s, 05:20-05:28 UTC
(scripts: probes/ws_lag.py). The node's own slot clock (`slotsUpdatesSubscribe`, millisecond timestamps) is the
reference: "first shred" is when the node began receiving the slot. Our clock agrees with the node's to ~20 ms (its
"completed" notices arrive a median 22 ms after their own timestamp). No curve data was decoded: only slots and
arrival times.

| Curve-write notification (programSubscribe, the bot's own filters) | p10 | p50 | p90 |
|---|---|---|---|
| `processed`: after the node's first shred of that slot | 0.27 s | **0.33 s** | **0.48 s** |
| `processed`: after the node froze the slot | 0.07 s | 0.12 s | 0.27 s |
| `confirmed` (what the bot asks for today): after the first shred | 0.45 s | **0.52 s** | **0.71 s** |
| `confirmed` minus `processed`, the same write | 0.11 s | 0.18 s | 0.31 s |
| PumpPortal's launch stream, after the first shred (7 launches) | 0.22 s | 0.33 s | 0.42 s |

- The slot is ~0.21 s from first shred to frozen. A trade sits anywhere in it, so **the bot hears of a trade ~0.2-0.45
  s after it happens on `processed`, ~0.4-0.65 s on `confirmed`** (E).
- All 611 `confirmed` writes had come on `processed` first.
- PumpPortal is no faster than a processed websocket. It also sent only 12 launches in ~6 minutes from here (7 of
  them timed), far under the chain's pace. Don't put it in the decision path.

### The options for "every curve trade and PumpSwap swap within ~0.5-1 s"

| Option | What it gives | Latency | Cost a month | Verdict |
|---|---|---|---|---|
| **A. The bot's own curve feed at `processed`, read on each message** | every slot's state of every curve from ~25% (or 45%) to completion | ~0.3 s (V) | $0; the top zone is ~8 writes in 3.5 min (V) | **yes** |
| **B. `accountSubscribe` (processed) on each held pool's account and two vaults** | the pool's price after every slot with a swap (the same reads `pool_price` makes) | ~0.3 s (E, as A) | $0: ~3 subscriptions a held coin, ~0.6 MB a coin (E) | **yes** |
| C. `logsSubscribe` mentioning one curve or pool | each trade's own event (amounts, reserves) | ~0.3 s | $0 on few accounts; the whole program's logs are ~380 KB/s (ONCHAIN_DISCOVERY_OCT26), too heavy for Helius credits | only if per-trade detail is needed |
| D. PumpPortal `subscribeTokenTrade` | each curve and PumpSwap trade of listed mints | about A (V, launches only) | 0.01 SOL per 10k events (R) | no: a third party in the path, no faster |
| E. Helius Enhanced websockets (`transactionSubscribe`) | whole transactions filtered by account | as A (same backend, R) | US$49 (Developer plan, R) | not needed |
| F. Yellowstone gRPC | accounts/transactions as the node processes them | ~50-200 ms before a websocket (R, vendors) | Chainstack US$49 add-on on a US$49 plan; Shyft US$199 (NY, Ashburn, Amsterdam, Frankfurt); Solana Tracker €200; Helius LaserStream US$499 (R) | not for this rule |
| G. Shreds, pre-execution streams | transactions before they execute | earliest | Helius raw shreds US$800-1,000/IP; "preprocessed" 0.1 credit a message on paid plans (R) | no |

**Home vs a server.**
- From the node to the bot is small:
  - Toronto home to an RPC node: ~22-32 ms round trip (research/HOSTING_OCT26.md, R/E);
  - a server in the node's city: 1-5 ms.
  - So a home line adds ~10-30 ms to each notification and each send. That's a few percent of the ~0.3 s the
    node's own pipeline takes.
- A server earns its keep only with gRPC or shreds near the validators, about 0.1-0.2 s (R). This rule can't use it
  (B5).

## B2. How fast a buy lands, and what a lost race costs

### Send paths (research/LANDING_OCT26.md has the full comparison; the new facts here)

- **Today's live path** (V, memebot/execution/live.py):
  - the route comes from Jupiter /build;
  - it is checked instruction by instruction (route_build.py) and simulated;
  - it is signed and sent to the bot's RPC with `skipPreflight`, `maxRetries` 0, re-broadcast every 2 s;
  - it is confirmed by polling every 0.8 s (live.py:152).
  - The clocks, from the code: the build and checks take ~0.4-1.0 s; the decision to landing ~0.8-1.6 s
    (research/SALE_LANDING_NOV08.md section 1).
  - Measured: the whole build-and-check path took ~2-3 s an order on the home PC's Helius node on Oct 26
    (research/LIVE_DRYRUN_NOV08.md:49-50; 20-23 s on the public RPC's rate limit). No landing has been measured: paper
    never sends.
- **Direct build**: memebot/execution/pump_direct.py builds pump.fun's own curve `buy` / `buy_exact_sol_in` and
  PumpSwap `sell`, with no Jupiter call. It is a prototype, not on the live path.
- **How fast plain sends land** (R):
  - Helius's public benchmark of plain `sendTransaction` (no tips, five providers, measured through a confirm poll,
    so a little late): **93-94% landed, a median of 5 slots (~1.1 s), p95 7-9 slots**.
  - Anza's study (via Chainflow, Feb 2026): staked sending reaches the leader in **0.29 slots from Amsterdam, 0.66
    from Utah**; ~2% sent but lost, ~0.3% never sent.
- **The faster paths** (LANDING_OCT26's verdict stands):
  - Helius Sender's staked "SWQoS-only" path: a 0.000005 SOL tip, ~0.01 points. Worth adding as a second send.
  - Jito bundles: the tip floor today is p50 0.00001 SOL, p75 0.000023, p95 0.00032 (V, bundles.jito.wtf, 05:32
    UTC). They land only when a Jito leader is up, so on average they are *slower*.
  - Sender Max, Nozomi, bloXroute: a 0.001 SOL minimum, ~1.4 points at 0.07 SOL. No.
- **Priority fees don't buy speed, only order inside a block** (R: Anza, Chorus One; V: LANDING_OCT26). 0.0001 SOL
  already outbids most curve trades (66% by lamports).

### Racing the curve's completion (V: pump.fun's IDL and docs/SYNTHETIC_MIGRATION.md)

**What the program does.** Once a curve is complete, every trade on it, buy or sell, fails with error 6005
`BondingCurveComplete` until the migration, and the migration follows within 0-2 slots.
- The transaction still lands. It pays the 5,000-lamport signature fee and its priority fee, and nothing else moves.
- A Jito bundle that fails isn't committed and pays nothing, except in rare uncled blocks (R: Jito docs).
- A simulation before sending sees the completion if the node has it, and then nothing is sent.

**How often (V, research/quant/speed/race.py).** From the discovery days (Aug 10 - Sep 13): every coin the scanner
saw, the first curve trade at 99-101% of the graduation price, within the 2 h wait. It is timed in slots, which are
exact (the data's timestamps are whole seconds).

| | |
|---|---|
| 99% signals | 8,809 on 29 days (**304 a day**); 98.3% graduated |
| The signal trade *was* the completing buy | **46.5%**: never buyable |
| Completed later in the same slot | 7.8% more: the bot sees "complete" in the same message, so it never sends |
| Curve still open after the signal's slot (the bot would try) | **45.7%** (139 a day) |
| ... still open 0.5 / 1 / 2 / 3 / 5 s later | 38.3% / 33.6% / 27.8% / 23.6% / 19.6% of signals |
| Time open after the signal, graduates | median 0 s; p75 2.2 s; p90 15 s |

So of the ~139 tries a day, **~74% fill at 1 s, ~61% at 2 s, ~43% at 5 s**. The rest fail on the completion: **~37 a
day at 1 s, ~55 at 2 s**.
- At 5,000 lamports plus a 0.00002-0.0001 SOL priority fee, that is ~0.001-0.006 SOL a day: **under 0.1 points a
  filled trade**.
- Slots were 0.32-0.42 s then and are ~0.215 s now. If the finishers' pace is set in slots rather than seconds, the
  open share at 2 s is 22.7% instead of 27.8%.

**Our own buy can be the one that completes the curve.** At 99% of the graduation price only **~0.58 SOL** is left
on the curve (0.29 SOL at 99.5%; E from the curve's constants). So a 0.5 SOL buy often completes it.
- With `buy_exact_quote_in_v3` (since Oct 8) the rest of the buy continues into the new pool at the pool's opening
  price (the synthetic pool part) instead of failing.
- With the legacy `buy` / `buy_exact_sol_in` that pump_direct.py builds today (pump_direct.py:48, :173), such a buy
  fails (`NotEnoughTokensToBuy`) or stops at what's left (`partial_fill`). At 0.07 SOL it doesn't matter.

## B3. The sale into the pool's spike

- **Speed: 1-5 s all do about the same** (V, B5's stress): the tp1.7 daytime rule makes +3.95 / +3.89 / +3.89%
  a trade with its pool sales 1 / 3 / 5 s after the deciding swap. The spike at 1.7x is not a one-swap blip:
  strat-pool counted a median 89 swaps in the 10 s after the peak, and sell swaps still print at 1.43x.
  - A sale in the first second would add ~0.6 points (+4.64%). It can't be had: the bot needs ~0.3 s just to hear of
    the swap, then ~0.3-1 s to land.
  - **What does matter: the 10 s pool reads** between g+60 and g+284 (`quiet_pool_reads`). For this rule the pool
    needs option B's websocket, or 2 s reads the whole time.
- **Depth and impact (E).** At open the pool holds ~85 SOL plus 17.6 SOL of virtual SOL. At 1.7x our fill it is
  ~130 SOL deep. A 0.07 SOL stake sells for ~0.12 SOL there: **~0.1% impact**. A 0.5 SOL stake sells for ~0.85 SOL:
  **~0.65%**.
- **Sandwiches (V, the repo's measurements).**
  - Sales of our size: 0 of 1,202 sales of 0.01-0.1 SOL, 0 of 897 of 0.3-3 SOL (research/COSTS.md, Oct 4-5); 0 of
    144 in the sale window read across blocks (research/MEV_SNIPERS_NOV06.md).
  - Why: PumpSwap charges ~1.2% a leg. A bot that sells ahead of us and buys back pays ~2.4% on its own ~2-3 SOL,
    ~0.05-0.07 SOL. Our 10% limit on 0.85 SOL leaves at most ~0.085 SOL to take, and a 0.12 SOL sale ~0.012 (E).
  - Not worth anyone's while at 0.07 SOL, and marginal at 0.5 SOL.
- **Slippage.**
  - Price the sale from the pool's own reserves at the decision (constant product, its virtual SOL and fee tier
    included, as pool_price.py does).
  - Send it with ~8-10% minimum-out room, the bot's existing sale limit. A take-profit that fails on slippage misses
    a +70% exit (28% of the rule's trades end there), which costs far more than the sandwich exposure.
  - If it fails, retry at the next swap still at 1.7x or more, else leave it to the agent sale.
  - At 0.5 SOL, consider 5-8%.

## B4. pump.fun's changes since the data (mechanism only; the data ends Oct 8 03:30 UTC)

| Change | What it does to the 99% buy | What it does to the pool sale |
|---|---|---|
| **Oct 8: the finishing buy continues into the pool** (`PostCompleteBuyEvent`, v3 buys) | A buyer no longer has to size the last buy exactly: one oversized v3 buy finishes the curve. Curves probably linger at 99% less, so **fewer fills** (not measured on the discovery data, which is earlier; today's count is below). Our buy should be `buy_exact_quote_in_v3`, so a buy that crosses the end fills in the pool instead of failing. | The finisher now holds pool tokens bought at the opening price: **one more seller into the same spike**, with 70% profit at our 1.7x. Mostly crumbs: median 0.19 SOL on Nov 15, 1 SOL+ on ~10% (research/PUMP_CHANGES_NOV15.md). A big one opens the pool higher: ~+1.7% at 0.7 SOL, ~+10% at 4.3 SOL. |
| **Nov 4: the agent buys every 11 s, last buy ~20 s sooner** (median 327 s) | none | The fallback sale (the agent's first buy from 294 s) still has 1-4 agent buys after 294 s (median 3), so less margin. The vault-keyed sale (built, off: config.py:568-576) applies here too. The same 17.58 SOL arrives ~8% faster, so the early spike may come a few seconds sooner; speed needs don't change. |
| **Nov 13 20:12: curve program redeployed, unannounced** | Unknown. Layouts and fees are unchanged (PUMP_CHANGES_NOV15 section 5). A **self-built** buy (pump_direct.py) breaks if a redeploy adds a required account. Jupiter-built routes follow by themselves. After each program-watch alert (engine.py:2260-2289), re-check the direct build against a live transaction. | none (PumpSwap last redeployed Oct 19) |
| Faster slots (0.4 s in August, 0.215 s now) | In seconds, nothing for human-paced buyers. If finishers race in slots, curves close ~20% sooner (B2's slot view) | none |

**Today's race, measured (V).** 37 minutes of the chain, 05:47-06:24 UTC, with probes/race_now.py. It reads
mechanism only: slots, the complete flag, and which curves were written in the 25-99% zone.
- **All curves.** 36 curves reached the top zone (~99%+). 33 of them (92%) were already complete in that first
  write. Most are farmed coins, bought out in one go.
- **The scanner's kind.** 11 curves were "organic": seen climbing through the 25-99% zone for 30 s or more first.
  - 8 of the 11 (73%) completed in the slot that reached ~99%, against 54% of the discovery signals.
  - 3 (27%) were still open after that slot, against 46%. They completed 0.6 s and 1.4 s later; one was still open
    at the end.
  - 1 in 11 was still open 5 s later. On discovery it was 20%.
- **What it suggests.** Today's slots are half as long, which should make an open slot *more* likely. So this points
  the way the Oct 8 change predicts: fewer curves linger at 99%, so both versions get fewer trades than their
  backtests.
- **How much to trust it.** 11 curves is a lead, not a measurement. The 95% interval for the open share is 10-57%.
  B6 item 5, or A's paper run, measures it properly: count, each day, the organic curves still open 1, 2 and 5 s
  after first reaching 99%.

## B5. The latency the backtest should use, and what each setup costs

### What the backtest says about speed (V, research/quant/speed/latency_stress.py, discovery only)

**First, how to read L.** The lab fills a decision LATENCY_S = 2 s later. Its clock is in whole seconds, so "L s
later" means between L and L+1 s in real time (~L+0.5 on average); L = 0.5 means "within the signal trade's own
second". strat-pool's 2 s is ~2.5 s real.

I re-ran strat-pool's two finalists with L changed: for both legs, then for one leg with the other at 2 s.

**These are stress lines, not new variants.** Nothing was chosen from them. The appendix has qlab's full lines.

| Buy and pool sales at L (real ~L+0.5 s) | 0.5 | 1 | **2 (the lab)** | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| tp1.7 daytime: trades | 2,703 | 2,069 | **1,727** | 1,529 | 1,384 | 1,268 |
| mean a trade | +3.33% | +4.34% | **+4.01%** | +3.52% | +3.44% | +3.17% |
| without the top 1% | +1.60% | +2.98% | **+2.51%** | +1.99% | +1.85% | +1.46% |
| tp1.5 all hours: mean (trades) | +3.40% (3,494) | +3.96% (2,687) | **+3.68% (2,234)** | +3.91% (1,975) | +3.79% (1,788) | +3.27% (1,634) |

| One leg at L, the other at 2 s (tp1.7 daytime) | 0.5 | 1 | 3 | 5 |
|---|---|---|---|---|
| the buy at L: mean (trades) | +2.22% (2,703) | +4.30% (2,069) | +3.66% (1,529) | +3.14% (1,268) |
| the pool sales at L: mean | +4.64% | +3.95% | +3.89% | +3.89% |

**Why a faster buy is worse (V, research/quant/speed/extra_fills.py).** On the same coins, an earlier fill pays more:
- **0.5 s against 1 s.** The 2,069 coins both buy fill at a median 0.991x the graduation price at L = 0.5, and
  0.981x at L = 1. Their mean is +2.47% against +4.30%.
- **1 s against 2 s.** The 1,727 coins both buy fill at 0.979x at L = 1 and 0.974x at L = 2. Their mean is +3.64%
  against +4.01%.
- **The extra fills.** The 634 that only L = 0.5 gets make +1.41%. These are curves that complete within the next
  second, and all of them graduate at once: they are buys at the graduation price, which loses in this lane
  (strat-pool's B family). The 342 that 1 s adds over 2 s make +7.6%.
- **Why.** The edge comes from the coins that touch 99%, then pause and dip. A buy ~1-2 s after the touch gets the
  dip.

**What the backtest should use.**
- **Keep L = 2 s (~2.5 s real) as the base**, and run **L = 1 s and L = 3 s as the stress**. Don't model a
  sub-second fill as an improvement.
- **Add a not-landed rate of ~5%** on the first try (Helius's benchmark: 93-94% land; E). A re-send lands ~1-2 s
  later, still inside the 1-3 s window on most coins.
- The live bot should **match the backtest's timing, not beat it**: decide at the 99% write, wait until ~1 s after
  it, and send only if the curve is still open. It then lands ~1.3-2.3 s after the trade (below).
- For the pool sale, anything from 1-5 s reproduces the backtest.
- **Version A reads the same way.** Its "filled 2 s after the look" is ~2.5 s real on this clock. Paper's ~1.0-1.3 s
  is earlier than that, hence A2's check at a 1 s fill.

### The latency budget, trade to our fill (E, from the measurements above)

| Step | Home build | Rented server + gRPC |
|---|---|---|
| the trade's slot -> the bot hears it | 0.2-0.45 s (processed websocket, V) | 0.1-0.3 s (R) |
| hears -> sends | the deliberate ~1 s wait (the checks, the simulation and the signing inside it; the route built ahead as the coin nears 99%, or the direct build: B6 items 6-7) | ~0.05 s (or the same wait) |
| sends -> lands (RPC + Sender) | p50 1-2 slots (0.2-0.45 s), p90 ~5-7 slots (1.1-1.5 s) (R) | p50 ~1 slot, p90 ~3-5 slots |
| **total** | **p50 ~1.5 s, p90 ~2.5 s; ~5% re-sent (+1-2 s)** | **p50 ~0.5 s, p90 ~1 s** (without the wait) |
| today's bot, for comparison | 0.4-0.65 s + 0-5 s scan + ~2-3 s build + 0.2-1.5 s land: **~3-10 s, p50 ~6 s** | |

### Monthly cost of each setup (R prices, Nov 15)

| Setup | Infrastructure | Trading costs it adds (live only) | Worth it? |
|---|---|---|---|
| **Home PC, Helius free plan (today's), the build below** | **$0** | Sender tip 0.000005 SOL a transaction; failed buys ~0.03-0.15 SOL a month (5,000 lamports + 0.00002-0.0001 SOL priority, 37-55 a day) | **yes** |
| Home PC + Helius Developer | US$49 | the same | only if the free plan's 10 requests a second or 1 send a second bind (LANDING_OCT26) |
| Rented server (1-2 vCPU, Toronto/NY/Frankfurt), free websockets | C$10-17 (HOSTING_OCT26) | the same | ~20-30 ms faster: no gain for this rule; it may come for 24/7 reasons later |
| Server + Yellowstone gRPC | US$105-215 (VPS + Chainstack US$98 or Shyft US$199) | the same | no: ~0.2 s that the rule can't use, against a backtest edge of ~0.17 SOL a day at 0.07 SOL (E: ~60 trades x 4% x 0.07) |
| Server + Helius LaserStream gRPC | US$499+ (Business plan) | the same | no |

## B6. What building version B takes in this repo

All of it is off by default and paper-first. A new strategy is a new registered paper test: that is the owner's
decision (ideas.md section 1).

| # | Change | Files | Size | Paper? |
|---|---|---|---|---|
| 1 | **The trigger on each feed message**: `CurveFeed.on_write` calls a hook (or puts the curve in a queue) when a watched curve's state crosses 99%, completes, or falls 20% under a held coin's fill. Optionally `processed` for the top zone (curve_feed.py:90) | memebot/data/curve_feed.py | ~40 lines + tests | yes |
| 2 | **The strategy**: watch every coin triggered in the last 2 h; on its first write at 99%+ (not complete, daytime), wait `react_s` (~1.0 s), check it's still open, then buy 0.07 SOL. Curve stop at -20% (sale 2 s later), the 2 h curve stop, and in the pool the take-profit at 1.7x the fill, else the agent's buy from 294 s. Positions capped (strat-pool: at most 4 at once) | new memebot/strategy/late_curve.py; engine.py (wiring, capacity, journal); config.py (`strategies.late_curve`, off) | ~300-400 lines + tests | yes |
| 3 | **The pool websocket**: `accountSubscribe` (processed) on the pool account and its two vaults; price each write like `pool_price` does; run the exit at once. Wire agent_watch.py for the agent's buys (its ~10-line hookup is in SALE_LANDING_NOV08 section 5) | new memebot/data/pool_watch.py (modelled on agent_watch.py), engine.py | ~150 lines + tests | yes |
| 4 | **Paper's latency for this strategy**: fill at the curve's state `react_s` + ~0.5 s after the signal (paper already re-reads the curve at the fill and refuses a fill on a completed curve: engine.py:1628-1644, paper.py:70-90). Keep the existing 4% not-landed draw (config.py:756-757). Record per order: the signal's slot, when the feed heard it, the decision, the fill | memebot/execution/paper.py, engine.py | ~60 lines | yes |
| 5 | **Measure today's race and feed lag in paper**: log each 99% signal's slot, the completion's slot and the feed's arrival times (mechanism only; no outcome is read), so the share still open at 1-2 s is known before live | engine.py / a small recorder | ~40 lines | yes |
| 6 | **The direct v3 buy**: `buy_exact_quote_in_v3` with today's accounts (the synthetic pool part needs the pool-side accounts), checked against live transactions after Nov 13's redeploy; pre-derived accounts per watched coin | memebot/execution/pump_direct.py, route_build.py (check_route), tests | ~150 lines + tests | build-only |
| 7 | **The live fast path**: build and simulate inside the wait, send to the RPC and Helius Sender SWQoS together, re-broadcast every 1 s (LANDING_OCT26's proposal, never built). Security-sensitive: the signing guard must allow exactly one tip | memebot/execution/live.py, data/sender.py | ~200 lines + tests + outside review | live only |

**Effort (E).** Items 1-5 (paper): ~3-5 working days of agent time, ~600-800 lines with tests. Items 6-7 (live):
~3-4 more days, plus an outside review before any real money.

**What paper can test.** The trigger, the timing (signal -> fill), the race (how many tries the completion beats),
the pool websocket's take-profit and the positions: all on today's chain, mechanism first, outcomes only under a
registered test.

**What only live can test.** Send -> landing, failed buys' fees, Sender's effect: LANDING_OCT26's order_attempts
records them from the first live order.

## The recommended setup

**For version A (first):**
1. **Home PC, wired, Helius free plan, as today.** No server, no gRPC, no PumpPortal trade stream.
2. **`scan_source` `fallback` or `chain`**, so the 5 s looks read the on-chain curve feed. Keep `confirmed`.
3. **The rule as its own strategy:**
   - its own entry path (no 15 s look, no 97% cap);
   - not under BOOST's 10 s quiet pool reads;
   - the "near" read covering 99%.
4. **Paper latency matched to the backtest's 2 s**, or the rule scored at a 1 s fill as well.
5. **The pool websocket** (A3), or the 2 s poll if the credits allow (~0.3M a month more).
6. **Read the decision clocks** the journal already keeps (`decision_clocks`) after a week of paper. They are
   mechanism only: they show the real look -> fill time at home.

**For version B:**
1. The same home PC.
2. An **event-driven trigger** on the existing curve feed (B6 item 1), with the top zone at `processed`.
3. **A deliberate ~1 s wait** after the 99% write, spent on the checks and the simulation. Then buy if the curve is
   still open.
4. The **pool websocket**.

**Live, either version, later:** RPC plus Helius Sender SWQoS-only, ~0.00002-0.0001 SOL priority, 8-10% sale
slippage. Add the direct v3 buy if the stake grows toward 0.5 SOL.

## Sources

- The repo (V): memebot/data/curve_feed.py, pumpportal.py, pool_price.py, agent_watch.py, feed_prices.py,
  memebot/engine.py, memebot/config.py, memebot/execution/live.py, paper.py, pump_direct.py, route_build.py;
  research/LANDING_OCT26.md, SALE_LANDING_NOV08.md, HOSTING_OCT26.md, RPC_CUT_NOV08.md, ONCHAIN_DISCOVERY_OCT26.md,
  COSTS.md, MEV_SNIPERS_NOV06.md, PUMP_CHANGES_NOV15.md; research/quant/strat-pool/ (RESULTS.md, poolsim.py,
  families.py, finalists.py).
- pump.fun (V): [pump-public-docs](https://github.com/pump-fun/pump-public-docs) `idl/pump.json` (errors 6005
  `BondingCurveComplete`, 6002/6003 slippage; `buy_exact_quote_in_v3(spendable_quote_in, min_tokens_out,
  partial_fill)`), `docs/SYNTHETIC_MIGRATION.md`.
- Helius (R): [pricing](https://www.helius.dev/pricing), [credits](https://www.helius.dev/docs/billing/credits),
  [LaserStream websockets](https://www.helius.dev/blog/laserstream-websockets),
  [preprocessed transactions](https://www.helius.dev/docs/preprocessed-transactions/preprocessed-subscribe),
  [send benchmark](https://www.helius.dev/benchmarks/sends) and its [methodology](https://www.helius.dev/benchmarks/methodology).
- Jito (R/V): [low-latency send](https://docs.jito.wtf/lowlatencytxnsend/), [tip floor](https://bundles.jito.wtf/api/v1/bundles/tip_floor)
  (read 05:32 UTC).
- gRPC providers (R): [Shyft](https://www.shyft.to/solana-yellowstone-grpc), [Chainstack Yellowstone](https://chainstack.com/products/yellowstone-grpc/),
  [Chainstack pricing](https://chainstack.com/pricing/), [rpcfast comparison](https://rpcfast.com/blog/best-solana-grpc-providers),
  [Corvus Labs comparison](https://docs.corvus-labs.io/platform/pricing-comparison).
- PumpPortal (R): [real-time data API](https://pumpportal.fun/data-api/real-time/).
- Landing (R): [Chainflow, lifetime of a Solana transaction (Anza's Feb 2026 study)](https://chainflow.io/lifetime-of-a-solana-transaction-from-sender-to-confirmation/).

## Files and how to rerun

- `research/quant/speed/race.py`: the race at the end of the curve, discovery days (slots and times only).
  `.venv/bin/python research/quant/speed/race.py` (~2 min; `summary` re-reads `cache/race.json`).
- `research/quant/speed/latency_stress.py [--split] [strat-pool cache dir]`: strat-pool's finalists at other
  latencies (~1 min each with strat-pool's day caches, else it builds them). `extra_fills.py <cache dir>`: which
  trades a faster buy adds or changes.
- `research/quant/speed/probes/ws_lag.py`, `ws_lag_an.py`: the websocket lag probe and its reader.
  `pp_lag.py`: PumpPortal's launch stream against the node's slot clock. `race_now.py` and `race_now_an.py`:
  today's end-of-curve race (the complete flag and slots only).

## Blinding

- Mechanism only after Oct 17:
  - today's probes read slots, arrival times, curve addresses, the complete flag, and which curves were written in
    the 25-99% zone (no data);
  - the websocket probes asked for no account data at all (`dataSlice` length 0);
  - PumpPortal's launch events were used only for their signatures.
- Prices and returns come from discovery days (Aug 10 - Sep 13) through qlab only.
- No outcome after the cutoff was read, so nothing goes in EXPOSURE_LOG.

## Appendix: the stress lines (qlab.report, discovery, tried = 1)

These lines are stress tests of strat-pool's frozen finalists, not new variants. qlab prints "CANDIDATE" against
`tried = 1`; it means nothing here. The round's count stays strat-pool's 67.

Both legs at L (latency_stress.py):

    late-curve-99 stop20 tp1.7 day @ L=0.5s: 2703 trades on 29 days, mean +3.33% (90% +1.14 to +5.63), median +0.44%, without the top 1% +1.60%, weeks up 5/5, +89.9 stakes; P(mean<=0) 0.003 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ L=1s: 2069 trades on 29 days, mean +4.34% (90% +2.23 to +6.46), median +3.23%, without the top 1% +2.98%, weeks up 5/5, +89.7 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ L=2s: 1727 trades on 29 days, mean +4.01% (90% +1.64 to +6.52), median +1.26%, without the top 1% +2.51%, weeks up 4/5, +69.2 stakes; P(mean<=0) 0.002 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ L=3s: 1529 trades on 29 days, mean +3.52% (90% +0.98 to +5.99), median +1.73%, without the top 1% +1.99%, weeks up 4/5, +53.8 stakes; P(mean<=0) 0.010 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ L=4s: 1384 trades on 29 days, mean +3.44% (90% +0.60 to +6.37), median +1.71%, without the top 1% +1.85%, weeks up 4/5, +47.6 stakes; P(mean<=0) 0.022 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ L=5s: 1268 trades on 29 days, mean +3.17% (90% +0.31 to +5.93), median -0.29%, without the top 1% +1.46%, weeks up 4/5, +40.1 stakes; P(mean<=0) 0.034 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ L=0.5s: 3494 trades on 29 days, mean +3.40% (90% +1.85 to +5.09), median +14.00%, without the top 1% +1.94%, weeks up 4/5, +118.8 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ L=1s: 2687 trades on 29 days, mean +3.96% (90% +2.49 to +5.50), median +14.21%, without the top 1% +2.79%, weeks up 5/5, +106.4 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ L=2s: 2234 trades on 29 days, mean +3.68% (90% +2.01 to +5.41), median +13.14%, without the top 1% +2.39%, weeks up 5/5, +82.3 stakes; P(mean<=0) 0.001 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ L=3s: 1975 trades on 29 days, mean +3.91% (90% +2.13 to +5.69), median +13.17%, without the top 1% +2.56%, weeks up 5/5, +77.2 stakes; P(mean<=0) 0.001 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ L=4s: 1788 trades on 29 days, mean +3.79% (90% +1.68 to +6.07), median +10.15%, without the top 1% +2.32%, weeks up 4/5, +67.7 stakes; P(mean<=0) 0.002 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ L=5s: 1634 trades on 29 days, mean +3.27% (90% +1.08 to +5.51), median +9.12%, without the top 1% +1.73%, weeks up 4/5, +53.4 stakes; P(mean<=0) 0.009 vs 0.0500 for 1 tries -> CANDIDATE

One leg at L, the other at 2 s (latency_stress.py --split):

    late-curve-99 stop20 tp1.7 day @ buy L=0.5s, pool sales L=2s: 2703 trades on 29 days, mean +2.22% (90% -0.02 to +4.56), median +0.13%, without the top 1% +0.48%, weeks up 4/5, +60.0 stakes; P(mean<=0) 0.052 vs 0.0500 for 1 tries -> not yet
    late-curve-99 stop20 tp1.7 day @ buy L=1s, pool sales L=2s: 2069 trades on 29 days, mean +4.30% (90% +2.23 to +6.37), median +3.02%, without the top 1% +2.84%, weeks up 5/5, +88.9 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ buy L=3s, pool sales L=2s: 1529 trades on 29 days, mean +3.66% (90% +1.11 to +6.17), median +1.47%, without the top 1% +2.19%, weeks up 4/5, +56.0 stakes; P(mean<=0) 0.008 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ buy L=5s, pool sales L=2s: 1268 trades on 29 days, mean +3.14% (90% +0.37 to +5.92), median -0.35%, without the top 1% +1.82%, weeks up 4/5, +39.8 stakes; P(mean<=0) 0.033 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ buy L=2s, pool sales L=0.5s: 1727 trades on 29 days, mean +4.64% (90% +2.20 to +7.21), median +1.73%, without the top 1% +3.32%, weeks up 4/5, +80.2 stakes; P(mean<=0) 0.001 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ buy L=2s, pool sales L=1s: 1727 trades on 29 days, mean +3.95% (90% +1.54 to +6.49), median +1.64%, without the top 1% +2.51%, weeks up 4/5, +68.3 stakes; P(mean<=0) 0.003 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ buy L=2s, pool sales L=3s: 1727 trades on 29 days, mean +3.89% (90% +1.53 to +6.32), median +1.29%, without the top 1% +2.29%, weeks up 4/5, +67.2 stakes; P(mean<=0) 0.002 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.7 day @ buy L=2s, pool sales L=5s: 1727 trades on 29 days, mean +3.89% (90% +1.51 to +6.32), median +1.12%, without the top 1% +2.18%, weeks up 4/5, +67.1 stakes; P(mean<=0) 0.002 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=0.5s, pool sales L=2s: 3494 trades on 29 days, mean +2.13% (90% +0.55 to +3.85), median +12.54%, without the top 1% +0.66%, weeks up 4/5, +74.3 stakes; P(mean<=0) 0.011 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=1s, pool sales L=2s: 2687 trades on 29 days, mean +3.62% (90% +2.08 to +5.28), median +14.35%, without the top 1% +2.39%, weeks up 5/5, +97.3 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=3s, pool sales L=2s: 1975 trades on 29 days, mean +3.95% (90% +2.21 to +5.72), median +13.81%, without the top 1% +2.65%, weeks up 5/5, +78.0 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=5s, pool sales L=2s: 1634 trades on 29 days, mean +2.88% (90% +0.84 to +4.99), median +10.04%, without the top 1% +1.66%, weeks up 4/5, +47.1 stakes; P(mean<=0) 0.011 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=2s, pool sales L=0.5s: 2234 trades on 29 days, mean +4.60% (90% +2.91 to +6.39), median +13.61%, without the top 1% +3.51%, weeks up 5/5, +102.8 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=2s, pool sales L=1s: 2234 trades on 29 days, mean +3.98% (90% +2.29 to +5.70), median +13.51%, without the top 1% +2.75%, weeks up 5/5, +89.0 stakes; P(mean<=0) 0.000 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=2s, pool sales L=3s: 2234 trades on 29 days, mean +3.55% (90% +1.81 to +5.32), median +11.62%, without the top 1% +2.19%, weeks up 5/5, +79.2 stakes; P(mean<=0) 0.001 vs 0.0500 for 1 tries -> CANDIDATE
    late-curve-99 stop20 tp1.5 all-hours @ buy L=2s, pool sales L=5s: 2234 trades on 29 days, mean +3.81% (90% +2.09 to +5.62), median +10.66%, without the top 1% +2.32%, weeks up 5/5, +85.2 stakes; P(mean<=0) 0.001 vs 0.0500 for 1 tries -> CANDIDATE
