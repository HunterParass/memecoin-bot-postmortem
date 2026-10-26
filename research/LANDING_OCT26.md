# Landing the bot's transactions, late October 2026 (Oct 26, ~13:55-14:45 UTC)

V = VERIFIED (measured here, read-only, or read from the primary source); R = REPORTED (a vendor's or a third
party's claim I couldn't check). Nothing was signed or sent. Measurements: research/landing_probe.py (tests:
tests/test_landing_probe.py), from a cloud server in Ashburn, Virginia, on the public RPC. Points are points of the
0.053 SOL stake (1 point = 0.00053 SOL). SOL was US$100.87 / C$141.71 (CoinGecko, Oct 26 14:10 UTC).

## The recommendation, in plain English

1. **First live stage: keep today's path.** The bot sends the signed transaction to its own RPC (skipPreflight,
   maxRetries 0), re-broadcasts it every 2 s until it lands or its blockhash dies, pays no tip to anyone, and keeps
   the sale's fixed 0.0001 SOL priority fee (`dynamic_priority_fee` off: below, it would mostly mean 0.00005; buys:
   Ideas #272's coin-flip of 0.0001 / 0.00002 SOL). **Cost: about 0.0002 SOL a round trip in network fees (~0.33
   points on average; 0.41 with the 0.0001 buy fee, 0.26 with 0.00002), about 0.0126 SOL (~C$1.80) a day at ~70
   sales a day.** Why this and not a paid relay:
   - **Our sale already outbids most trades on its pool.** 0.0001 SOL at ~140k compute units beats 94% of the
     PumpSwap trades that landed in 80 blocks today by lamports (96.5% by price per compute unit), and 75% (89%) of
     the trades on 27 BOOST pools in our sale's own window, 280-320 s after each pool's first buyback. The ones that
     pay more get ahead of ours only inside the same 0.2 s block; a higher fee doesn't buy an earlier block.
   - **A non-staked sender is no longer second class in normal conditions.** Since Agave 4.x, stake-weighted QoS is a
     congestion-only backstop (R, Triton, May 2026: "at p50, staked and unstaked sending perform nearly the same").
     Blocks today were half full (median 26.7M of a 50M compute-unit limit; 1 block in 10 over 89%; V).
   - **A relay's 0.001 SOL tip costs ~1.9 points a transaction**, more than a full second of sale delay costs (~1.2
     points). It can only pay if it saves over 1.5 s a sale on average, i.e. if sales are being dropped. We have no
     evidence of drops yet, and the first live stage is exactly what measures them.
2. **The one cheap upgrade worth building: Helius Sender's SWQoS-only path as a second send** (the same signed
   transaction also goes to `sender.helius-rpc.com/fast?swqos_only=true`, which forwards it over Helius's staked
   connections). It needs a 0.000005 SOL tip inside the transaction: **~0.01 points a transaction, ~0.0007 SOL a
   day**, free, no key needed at our rate. It needs a small, security-sensitive change (the signing guard must allow
   exactly one tip to a hard-coded account), so it is proposed below, not built. Once built and reviewed, run it as
   a randomized arm from the stage's 11th round trip (pre-registered below).
3. **Don't buy now:** Jito bundles (a tip worth outbidding today is ~0.00004-0.000125 SOL, 0.07-0.24 points, and it
   only helps when a Jito/BAM validator leads, ~half the stake), Helius Sender's default "Sender Max", Nozomi,
   bloXroute, Jupiter's /submit (all 0.001 SOL minimum: ~1.9 points), or a paid plan *for landing* (Helius's US$49 a
   month is ~0.22 points a transaction at our volume; buy one only if the free plan's limits block the bot's polling
   or sends: 10 requests and 1 sendTransaction a second).
4. **What decides it (the new order_attempts table, `memebot report`'s "Order attempts" lines):** per sale, decision
   -> landing and send -> landing, and how many re-broadcasts each landed transaction needed (`rebroadcasts` in its
   data). **At the stage's review after 10 round trips: if no sale needed a re-broadcast, none expired and the p90 of
   send -> landing is under 2 s, landing isn't our bottleneck;** the Sender arm is then optional (run it if it's
   built: it costs ~0.01 points). If any sale needed a re-broadcast or expired, build the Sender arm and run the test
   from round trip 11, with re-broadcasts every 1 s in both arms. Also watch: `expired` and `unknown` outcomes (must
   stay 0), failures by reason (a compute-limit failure would mean the 1.3x margin is too tight), the priority fee
   each record shows, and cu_consumed against the limit sent.

## What changed in the network this month

| What | Value | Evidence |
|---|---|---|
| Slot time | **0.2126 s** mean over the last 386 minutes (p5 0.209, p95 0.216); 0.2145 s from block times over 2,000 slots | V: getRecentPerformanceSamples, getBlockTime. 200 ms target since Oct 9, epoch 1053 (SIMD-0525, four 50 ms steps from Aug 21; V: [solana.com/upgrades/reduced-slot-times](https://solana.com/upgrades/reduced-slot-times)) |
| Skipped slots | 0 of 2,001 | V: getBlocks |
| Consensus | **Alpenglow (Votor) since Oct 21** (epoch 1064, slot 459,653,000). Votes are no longer transactions: 12 vote transactions in 386 minutes | V: performance samples; [solana.com/upgrades/alpenglow](https://solana.com/upgrades/alpenglow). Finality target ~150 ms (R) |
| Commitment | `processed`, `confirmed` and `finalized` read the same slot (within 1); "`confirmed` is removed in a later release, so new code should use `finalized`" | V: getSlot / getBlockHeight at each level; the solana.com page above. The bot asks for `confirmed` in ~20 places: fine today, a future break |
| Blockhash life | **150 blocks: last valid height - current height = 149, ~32 s** | V: getLatestBlockhash. Unchanged in blocks, halved in seconds (V: solana.com) |
| Leader span | 4 slots, ~0.85 s | R: solana.com (unchanged by SIMD-0525) |
| Block limit | 50M compute units at 200 ms; blocks used median 26.7M, p90 44.6M, max 49.5M (40 blocks) | R: [Solana Compass](https://solanacompass.com/news/anza-ceo-brennan-watt-proposes-raising-solanas-block-compute-limit-from-50m-back-to-100m-cus) for 50M; V: the blocks' cost units (49.5M rules out the 30M some outlets report) |
| Transaction v1 | 50% of transactions in the sampled blocks (14,218 of 28,472); its priority fee is a flat amount in lamports in the message, not micro-lamports per unit | V: getBlock (and `maxSupportedTransactionVersion: 0` is now refused for blocks that hold one). Live since Sep 15, epoch 1035 (R: [xroot.dev](https://xroot.dev/blog/solana-transaction-v1)) |
| Stake-weighted QoS | Agave 4.0: unstaked QUIC slots 500 -> 2,000; stake-proportional allocation only above ~95% of a leader's capacity; a three-week test never hit it | R: [Triton, updated May 5 2026](https://blog.triton.one/evolution-of-solanas-stake-weighted-quality-of-service-from-the-agave-side/), [Triton on retiring Cascade](https://blog.triton.one/swqos-for-everyone-why-we-retired-cascade-marketplace/). The public RPC runs solana-core 4.3.2 (V) |
| Scheduler | rank = (priority fee + the leader's half of the base fee) x 10^6 / (cost + 1); cost counts the **requested** compute limit, 720 a signature, 300 a writable account, and 8 per 32 KiB of the requested loaded-data limit (16,384 when unset) | R: [xroot.dev](https://xroot.dev/blog/solana-transaction-priority-formula-compute-limit), citing Agave's transaction_priority.rs and cost_model.rs |

**The code's assumptions hold.** `SLOT_S = 0.2` (live.py) is 6% under the measured 0.213 s: it only sizes
`build_blockhash_slots`' freshness window, harmlessly. `EXPIRY_WAIT_S = 90` is a safe ceiling over the ~32 s life;
`HEIGHT_CHECK_S = 2` finds an expired sale within ~2 s; `BUILD_FRESH_S = 10` is a third of a blockhash's life. Under
Alpenglow a transaction seen `confirmed` is final, so the 0.8 s confirmation poll, not consensus, sets how soon the
bot knows (it doesn't delay the landing itself).

## The fee market, measured (Oct 26, 14:00-14:40 UTC)

80 recent blocks (every 17th and 23rd slot back from the tip), every transaction that touches pump.fun's curve or
PumpSwap. Most failed transactions are bots' spam (89% of curve transactions failed, most within ~1k compute units;
46% of PumpSwap ones), so what it takes to land a trade is read from the ones that succeeded:

| Landed and succeeded | n | no fee | priority fee, lamports: p25 / p50 / p75 / p90 / p95 | micro-lamports per requested unit: p50 / p90 | tipped a relay |
|---|---|---|---|---|---|
| curve trades | 1,640 | 3.9% | 2,507 / 20,002 / 120,000 / 259,624 / 1,000,000 | 143,749 / 1,540,208 | 19.9% (Helius 14.1, Jito 3.6, others 3.0) |
| PumpSwap trades | 8,755 | 19.2% | 30 / 1,201 / 10,000 / 30,387 / 140,124 | 10,000 / 213,374 | 9.9% (Jito 6.2, Helius 2.9, others 0.8) |
| trades on 27 BOOST pools 280-320 s after the first buyback (25 read a pool) | 548 | 27.9% | 0 / 2,401 / 89,620 / 200,000 / 336,083 | 40,000 / 805,809 | 10.6% (Helius 6.6, Jito 2.2, others 2.0) |
| the BOOST agent's buys in those windows | 30 | 0 | 2,000 at every percentile | 10,000 / 10,000 | 100%: Jito, 0.0001 SOL each |

Where our fees rank (the share of those trades they beat, by lamports / by price per requested unit):

| Our fee | curve trades | PumpSwap trades | sale-window pools |
|---|---|---|---|
| 0.0001 SOL at ~140k units (the sale; #272's dearer buy) | 66% / 81% | 94% / 96.5% | 75% / 89% |
| 0.00002 SOL at ~130k units (#272's cheaper buy) | 50% / 51% | 88% / 88% | 63% / 65% |

**The sale's window.** 30 BOOST pools watched from their first buyback (14:02-14:42 UTC), 27 whose history reached
280-320 s: 5,827 transactions in those 40 s (a median ~110 a pool, up to 699), 13.8% of them failed (a tenth of
the failed ones bid 0.001 SOL; why they failed wasn't read). The window's fee market is hotter than PumpSwap's at
large: a quarter of the trades that succeeded paid 0.00009 SOL or more, a tenth 0.0002 SOL. They go ahead of our
sale only when they land in the same block, which holds ~0.6 of the pool's trades at the median pool and ~4 at the
busiest. A fee that beats 94% of them (0.0003 SOL) would cost +0.38 points a sale for a place among a block's few
same-block sellers: not worth it unless the fills show our sales landing behind them. The buyback agent bids 2,000
lamports plus a 0.0001 SOL Jito tip on every buy (30 of 30, V).

**`execution.dynamic_priority_fee` would mostly lower the sale's fee.** It prices from getRecentPrioritizationFees on
the pool (the 75th percentile of each slot's *lowest* landed fee). Read at ~315 s, that was 0 in most slots on most
pools, so it would hit its 0.00005 SOL floor on 28 of 30 pools (0.00012 and 0.0002 SOL on the two busiest). 0.00005
SOL still beats 72% of the window's trades by lamports (68% by price per unit), so either setting lands; but it
measures the floor, not the competition. For the first stage leave it off, so the fee is one known number while the
landing is measured (research/LIVE_READINESS.md lists turning it on before live; that predates this read).

Other reads: getRecentPrioritizationFees (the lowest fee that landed per slot, the input to the bot's
`dynamic_priority_fee`) on the PumpSwap program id was 0 in 113 of 150 slots (p90 99,988, max 799,908 micro-lamports
per unit); with no accounts, 0 in all 150. **Jito's landed tips** (tip_floor, 13:55 UTC): p25 0.0000023, p50
0.0000385, p75 0.000125, p95 0.00049, p99 0.00087 SOL. Of the Helius tips on landed PumpSwap trades, 76% were
5,000-10,000 lamports (SWQoS-only) and 5% 0.001 SOL or more (Sender Max). Many recurring small payments go to
accounts I couldn't name (trading apps' fee wallets or other relays: `ste11...`, `AUdhJF...`): the "others" share is
a floor.

## The sending paths compared

Latency from home is not measured (this server is in Ashburn): run `python research/landing_probe.py latency` at
home. Typical round trips from Toronto/Montreal to New York or Newark are ~10-25 ms, from Vancouver to Salt Lake City
~25-35 ms, plus the home connection's own 5-20 ms; all are a small part of one 213 ms slot. "Cost" is per
transaction on top of the priority fee; a tip is an instruction, so a transaction that fails on-chain pays no tip.

| Path | How it reaches the leader | Landing evidence | Cost a transaction (points) | ~70 sales a day | Setup | Risks |
|---|---|---|---|---|---|---|
| **A. Own RPC (today)** | the provider's node forwards it (staked on paid plans) | R: unstaked ~ staked at p50 under Agave 4.x (Triton); old data (Chorus One, Nov 2024, before Agave 4.0) showed staked QoS mattered for slow senders | 0 | 0 | none | free plans: 1 send a second (Helius), so re-broadcasts and overlapping orders can hit 429; a congested leader pauses unstaked traffic |
| **B. A + Helius Sender, SWQoS-only** | the same transaction also over Helius's staked connections | R: Helius docs; none independent. Measured: 2.9% of landed PumpSwap trades and 14% of curve trades tip Helius | 0.000005 SOL (0.009) | 0.00035 SOL | small code change (a tip the guard allows) | Helius sees the transaction before it lands (as any RPC does); keyless limit 1 a second per IP and region (50 with a free key) |
| C. Helius Sender default ("Sender Max") | Helius + Jito + Harmonic + Rakurai at once | R: Helius docs | 0.001 SOL (1.9) | 0.07 SOL (~C$9.90) | same as B | cost; the transaction goes to block builders too (`mev-protect=true` limits this) |
| D. Jito block engine (sendTransaction / bundle) | Jito's auction, only when a Jito/BAM validator leads (BAM ~33% of stake in Q2, the Jito family ~54%; R) | measured: 6.2% of landed PumpSwap trades tip Jito, median 5,000 lamports; the BOOST agent itself tips 0.0001 SOL (V: 30 of 30 buys in the windows) | min 0.000001; landed p50 0.0000385 (0.07), p75 0.000125 (0.24) | 0.0027-0.0088 SOL | medium (tip, bundle statuses, 1 request a second per IP and region without a key; this server got 429s) | tip wasted on non-Jito leaders unless bundleOnly; "uncle bandit" leaks (R: Jito docs); regions NY and SLC, none in Canada |
| E. Nozomi (Temporal) | its own staked forwarders, Pittsburgh / Newark / Ashburn / LA | R: Temporal ("same-slot median"); one developer measured 99% of Nozomi-tipped transactions reverting (bots) | 0.001 SOL (1.9) | 0.07 SOL | sign-up key (5 requests a second) | cost; default keys aren't sandwich-protected |
| F. bloXroute Trader API | its relay network | R: bloXroute docs | 0.001 SOL (1.9) | 0.07 SOL | free-tier key | cost; tips require front-running protection off |
| G. Jupiter /submit (tx.jup.ag) | SWQoS via a high-stake Jupiter validator (+ Jito) | R: Jupiter docs ("tipping more does not improve landing") | 0.001 SOL flat (1.9) | 0.07 SOL | API key | cost |
| H. Paid RPC with staked forwarding (Helius Developer US$49/month; Triton includes SWQoS on every plan, pay-as-you-go) | A, staked | as A | ~0.00012 SOL a transaction at our volume (0.22) | ~0.49 SOL a month | a key | worth it for request limits, not for landing |
| I. Astralane | its relay | R: one third party's docs (thornode.io), not Astralane's own | 0.00001 SOL (0.019) | 0.0007 SOL | key | unverified; the cheapest tipped relay found after B |
| (Triton Cascade) | retired in 2026; all Triton sends now go through its Jet relay | R: Triton | - | - | - | - |

Sandwiches: at our size, 0 of 1,202 sales and 0 of 4,326 curve buys were sandwiched (research/COSTS.md); every path
here ends at the same leader, so the exposure is the leader's, not the path's. A relay that forwards to block
builders (C, D) adds parties who see the transaction first; B does not.

## Compute units

Today the limit is the simulation's units x 1.3 + 10,000 (~130-160k for the 93-125k the rehearsal's swaps used),
with the fee fixed in SOL, so a tighter limit is a higher price per unit (live audit, Oct 10). Helius recommends
x1.1, xroot.dev x1.05, and setting the loaded-data limit (unset, it is charged as 64 MiB: 16,384 units; a swap loads
far less) would take most of that off. Together that would raise the sale's rank by ~25-35% at the same fee.
**Not worth it now:** the sale already outbids 75-89% of its window's trades, a better rank only reorders it inside
its block, and a limit too tight fails the sale, which then costs a 10 s retry (~12 points). Check `cu_consumed`
against `sim_units` over the first 20 fills: if consumed never exceeds 1.1x the simulation, revisit. Version-1
transactions (a flat fee in lamports) change nothing for us either.

## Re-broadcasting and expiry: what's right, what to watch

- Right: maxRetries 0 and the bot's own re-broadcast of the *same signed* transaction until its last valid block
  height, a new build only once the old one can't land (never two live versions), the expiry checked every 2 s.
- The interval: a leader holds 4 slots (~0.85 s) and an RPC node forwards to the next couple of leaders, so a send
  covers ~1.5-2 s; every 2 s leaves short gaps. If any of the first 10 sales needed a re-broadcast, go to 1 s
  along with the Sender arm (a free plan's 1 send a second then binds: a paid key, or Sender as the second path).
- `build_blockhash_slots` (off) stays off: a 32 s blockhash life with expiry checks every 2 s is fine.
- Later, not now: move `confirmed` to `finalized` everywhere (same state under Alpenglow; `confirmed` will be removed).

## Proposal for the code (not built)

Config (off by default; none of these is in certify.py's fingerprint, so defaults keep it):

```yaml
execution:
  extra_sender: ""          # "helius_swqos": the same signed transaction also goes to Helius Sender
  extra_sender_url: "https://sender.helius-rpc.com/fast?swqos_only=true"   # never logged (a key may sit in it)
  extra_sender_tip_lamports: 5000   # the SWQoS-only minimum; the code caps any tip at 100,000
  extra_sender_share: 1.0   # the live stage's randomization: the share of orders (a salted hash) that use it
  rebroadcast_s: 2.0        # today's interval, made a setting
```

- **route_build.py:** `HELIUS_SENDER_TIPS` (the 10 published accounts) and `MAX_TIP_LAMPORTS = 100_000` as code
  constants. `assemble(..., tip=(account, lamports))` appends one System transfer from the payer as the last
  instruction. `check_route` accepts exactly one transfer to an account in that list, at most the cap, and nothing
  else changes (a tip in Jupiter's response is still refused). A config edit can't send SOL anywhere else.
- **live.py:** `_build_trade` picks the arm before assembling (both assemblies carry the same tip) and notes `arm`,
  `tip_lamports` on the attempt; `_judge_built` adds the tip to what a buy may spend and takes it off a sale's floor.
  `_send_and_measure` and `_confirm`'s re-broadcast send to the RPC and the Sender together (`asyncio.gather`, errors
  kept apart): only the RPC's error counts as a send failure; the Sender's is noted (`sender_error`). The fill is
  still read from the record (the tip is in the SOL change, so the trade's cost includes it).
- **data/sender.py:** a ~40-line client: `sendTransaction` (base64, skipPreflight, maxRetries 0) and `GET /ping`,
  pinged every 30 s while a position is open (Helius asks for a ping when sends are more than 5 s apart).
- **Recording:** the slot when the transaction was first sent (the first `getSignatureStatuses` answer's context slot,
  or a `getSlot` alongside the send), so slots-to-land = landed_slot - sent_slot, free of the 0.8 s poll's grain.
- **Tests:** the guard (one allow-listed tip at or under the cap passes; a second tip, another account, or over the
  cap refuses); the fan-out (both sends happen, a Sender failure never fails or delays the order, re-broadcasts go to
  both); the arm is stable for an order's retries and recorded; certify.py's fingerprint unchanged on defaults.

## The live-stage test (pre-registered; freeze before the first order)

- **Arms:** A, today's path (own RPC, no tip). B, A plus Helius Sender SWQoS-only (the same transaction, carrying a
  5,000-lamport tip, also sent to the Sender at the first send and every re-broadcast).
- **Unit and assignment:** each order (a buy or a sale, its retries included), 1:1 by a hash of its position id, side
  and a salt written into this file before the first order. Round trips 1-10 are all A (the stage's first review);
  B starts at round trip 11 if the code is built and reviewed by then, else the whole stage is A and this test moves to
  the next stage unchanged. #272's buy-fee coin-flip runs independently (a 2x2 on buys).
- **Primary outcome:** decision -> landing of each order's first try (decided -> confirmed, monotonic clock, from
  order_attempts), capped at 30 s; a try that never lands (expired, unknown) counts as 30 s. Analysis: the difference
  in means, B - A, sales and buys as strata, with a 90% bootstrap interval resampling orders within side.
- **Decision:** B becomes the default unless the interval shows it slower (its lower end above 0) or it caused an
  incident. B is A plus a second path for ~0.01 points a transaction, so the question is only whether it hurts;
  "no difference" keeps it as a free second path.
- **Secondary:** the share of landed tries that needed a re-broadcast; send -> landing; slots to land (if recorded);
  expired and unknown counts (any one is a pause under the stage's rules); fees paid; Sender errors.
- **Sample size:** the stage's ~100 round trips give ~90 buys and ~90 sales for the test, ~90 orders an arm. With a
  1.5 s standard deviation (a guess; the first 10 round trips measure it), the smallest difference this can see
  (80% power, 90% interval) is ~0.55 s pooled, ~0.8 s on sales alone; a drop-rate difference of 10% vs 2% is seen
  ~3 times in 4. Small gains (0.1-0.2 s) stay invisible: that's why the rule asks "does it hurt", not "does it
  help".
- **Stops:** the stage's own pause rules apply to both arms; any transaction we didn't expect, or a Sender problem
  that held up a send, ends arm B.

## Sources

- Slot times and expiry: [solana.com, reduced slot times](https://solana.com/upgrades/reduced-slot-times); Alpenglow:
  [solana.com/upgrades/alpenglow](https://solana.com/upgrades/alpenglow), [Helius on Agave 4.3](https://www.helius.dev/blog/agave-v4-3).
- SWQoS: [Triton, Agave 4.0/4.1](https://blog.triton.one/evolution-of-solanas-stake-weighted-quality-of-service-from-the-agave-side/),
  [Triton, retiring Cascade](https://blog.triton.one/swqos-for-everyone-why-we-retired-cascade-marketplace/),
  [Chorus One (Dec 2024)](https://chorus.one/reports-research/transaction-latency-on-solana-do-swqos-priority-fees-and-jito-tips-make-your-transactions-land-faster).
- Scheduler and v1: [xroot.dev, priority formula](https://xroot.dev/blog/solana-transaction-priority-formula-compute-limit),
  [xroot.dev, v1](https://xroot.dev/blog/solana-transaction-v1); [Helius, optimizing transactions](https://www.helius.dev/docs/sending-transactions/optimizing-transactions).
- Paths: [Helius Sender](https://www.helius.dev/docs/sending-transactions/sender), [Sender Max](https://www.helius.dev/docs/sending-transactions/sender-max),
  [Helius pricing](https://www.helius.dev/pricing); [Jito low-latency send](https://docs.jito.wtf/lowlatencytxnsend/), [tip floor](https://bundles.jito.wtf/api/v1/bundles/tip_floor);
  [Nozomi tipping](https://use.temporal.xyz/nozomi/tipping-and-faq), [endpoints](https://use.temporal.xyz/nozomi/endpoints), [FAQ](https://use.temporal.xyz/nozomi/faq);
  [bloXroute tips](https://docs.bloxroute.com/solana/trader-api/introduction/tip-and-tipping-addresses);
  [Jupiter /submit](https://developers.jup.ag/docs/transaction/submit); [Astralane via Bifrost](https://docs.thornode.io/api-reference/bifrost/astralane);
  BAM share: [Crypto Times, Aug 10](https://www.cryptotimes.io/2026/08/10/jito-revenue-falls-45-as-bam-expands-to-33-solana-stake/).
- The bot: research/COSTS.md, research/cost_audit_study.py (~1.2 points a second at the sale),
  research/poll_speed_study.py, research/STATUS.md (the first live stage), Ideas #86, #132-#134, #268-#272.
