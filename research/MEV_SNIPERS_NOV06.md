# Snipers, sandwich bots and the buyback's company on BOOST coins (Nov 6-7, 2026)

## In plain English

1. **Sandwich bots live on pump.fun now, and they changed shape.** 96% of all Solana sandwiches hit pump.fun's curve
   or PumpSwap, about 52,000 a day in September, 15 times late 2025's rate (REPORTED, Bitquery). Almost all are now
   "wide": the bot's buy and sell land in different blocks, a few tenths of a second apart. **Our Oct 5 check (0 of
   4,326 buys at our size) looked only inside one block, so it couldn't see them, and neither can `memebot
   sandwich-check`.**
2. **At our size and settings they still cost almost nothing.** Read across blocks on 4 real-climb BOOST coins (Nov 6,
   19:45-23:20 UTC): 22 of 345 curve buys of our size (0.05-0.5 SOL, 6.4%) sat inside a sandwich-shaped round trip,
   which had moved their price by ~1%: **about 0.06 points a buy** on average. Sales of our size in the sale window: 0
   of 144 caught. Why so little: pump.fun charges 1.25% on every leg, so a bot needs ~1.3 SOL of victims between its
   legs to profit; a 0.05-0.5 SOL trade is at most one passenger in someone else's sandwich, and our 8% limit is
   tighter than most traders' (the median curve trade allows ~25%).
3. **The real cost of fast bots is at the sale, and the model already has it.** After each buyback purchase (~0.6
   SOL), other wallets sell into it at once: a quarter of the time in the purchase's own 0.2 s block, ~1.4 SOL within
   1 s and ~2.6 SOL within 2 s on average, two to four times the purchase. Our sale lands 1-3 s after the purchase, so
   its push is gone by then. That is the "~1.2 points a second" the cost model already charges (prices taken 2 s
   late). A faster bot wouldn't win this race: the fastest sellers land in the same block as the agent.
4. **New: more than half of the boosted graduations are farmed.** 21 of 39 boosted SOL pools (54%) were "instant":
   someone created the coin and bought the whole curve (~86 SOL) within a block or two, migrated it at once and holds
   it for the buyback. Our bot never sees these (they never sit at 85%), so they don't touch our trades. But it is the
   kind of loophole pump.fun closes, and closing it could change BOOST for everyone; the buyback monitor
   (research/BOOST_MONITOR_OCT26.md) is what would tell us.
5. **Snipers hit every new pool in its first blocks** (the first trade lands in the migration's own block or the
   next, the agent's first purchase ~1 s later). That happens while we hold, but it was already in the history the
   edge was measured on.
6. **What to do:** nothing costly. Keep the 8% buy and 10% sale limits and the own-RPC sending path (direct senders are
   victims half as often as the average trade; trading apps 5-19 times as often, REPORTED). Before real money, rebuild
   `memebot sandwich-check` to read the chain across blocks: the first live stage pauses on "a confirmed sandwich", and
   today's check can't confirm one. If the Helius Sender second path gets built, add `mev-protect=true` to its URL
   (free). Don't buy Jito bundles or relays for MEV, don't split orders, don't randomize timing.
7. **Effect on the numbers: none worth changing.** MEV adds ~0.1 points a round trip (range 0.02-0.3), well inside the
   book's 3 points of slippage padding and ~3% of the planned ~+3% a buy. The edge, the cost model and GO timing stay
   as they are.

**How to read this.** VERIFIED = measured here, read-only, on the public RPC (research/mev_probe.py), or read from a
primary source; REPORTED = a third party's claim I couldn't check. Points are points of the stake (1 point = 1% of the
trade's SOL). Mechanism data only (who traded, sizes, slots, places in the block, fees, single trades' price moves):
nothing here prices a buy against a later sale, so no BOOST-rule outcome was computed or seen (blinding, ideas.md
section 1; nothing to log in research/EXPOSURE_LOG.md).

## 1. Sandwiching on Solana now (REPORTED unless marked)

**How it works now.** A sandwich bot buys just before a victim's buy and sells just after it, so the victim pays the
price the bot pushed up. Solana has had no public mempool since Jito closed its own in March 2024; the bots now get
transactions from validators that share them privately, or from RPC providers and trading apps that leak them. The
attack has gone **wide**: the bot's two legs land in different slots of the same leader's turn or the next ones, so a
same-slot detector misses it.

| Source | Period | What it found |
|---|---|---|
| [Bitquery](https://bitquery.io/investigations/solana-sandwich-attacks) (Oct 2026) | Oct 30 2025 - Oct 7 2026 | 6.85M sandwiches by 2,545 bot wallets, 40.6M victim trades (~6 a sandwich), 309k SOL (~US$29.7M) gross; median take US$2.33, 1 in 10 over US$12. **96% on pump.fun: 62% PumpSwap, 34% the bonding curve.** ~3,400 a day in Nov-Dec 2025, **51,900 a day in Sep 2026** (15x; pump.fun's swaps tripled, so ~6x per swap). Legs apart: same slot 6%, 1-3 slots 44%, 4-7 37%, 8-11 13%. Victims lose 1.2x (curve) to 1.3x (PumpSwap) what the bot takes. 37% of victim trades are other bots'. |
| Bitquery, by slippage setting | same | Sandwiched per 10,000 Jupiter swaps of pump.fun coins: under 0.5% 27, 0.5-1% 17, **1-3% 8, 3-10% 44, 10-20% 87**, 20-50% 148 (the mix of coins explains part of it) |
| [arXiv 2609.28115](https://arxiv.org/html/2609.28115v1) "No Place to Hide" | Jul 2023 - Jun 2026 | 28.0M Solana sandwiches by 8,631 bots, US$383M gross; ~20-46k a day by era. Same-block "tight" sandwiches fell from 54% to 1% of attacks; **96% now span blocks**. Victims by sender (victim share / swap share): Axiom 18.9x, Photon 11.1, BullX 10.7, GMGN 10.6, Trojan 5.6, Jupiter Ultra 0.7, **unattributed (direct) 0.5**. Jito's `jitodontfront` flag was on 98.5% of Axiom's sandwiched victims; only 16.5% of those sandwiches tipped Jito: the attack comes another way |
| [Ghost](https://threadreaderapp.com/thread/1978555200802885699) (Oct 15 2025) | 2024-25 | Wide sandwiches 93% of all; legs typically 3 slots apart; 23 validators with 6%+ of their leader slots holding wide sandwiches (cluster mean 1%, median 0.4%). Jito banned 15 more from JitoSOL stake (Oct 22 2025, [Cryptopolitan](https://www.cryptopolitan.com/jito-bans-15-additional-validators-after-data-emerges-of-widespread-sandwich-attacks/)) |
| [Helius MEV Protect](https://www.helius.dev/docs/sending-transactions/mev-protect.md) | docs, Nov 2026 | `mev-protect=true` on sendTransaction or Sender skips leaders statistically tied to sandwiches, ~3-4M SOL of stake at a time; "negligible" added latency for most flows; no price stated |
| [xroot.dev](https://xroot.dev/blog/solana-sandwich-detection-block-index) | Sep 2026 | ~8,700 SOL a day extracted mid-September; ~74,000 victim wallets in a day. `getSignaturesForAddress` returns each transaction's place in its block since Jan 23 2026 (VERIFIED: it and getTransaction both return `transactionIndex` on the public RPC; research/mev_probe.py uses it) |

**Who leads the blocks.** Jito's BAM (transactions kept encrypted in hardware enclaves until scheduled) held ~33% of
stake in Q2 2026 (REPORTED, Blockworks via [Crypto Times](https://www.cryptotimes.io/2026/08/10/jito-revenue-falls-45-as-bam-expands-to-33-solana-stake/));
Harmonic ~17% (Feb 2026, REPORTED). Anza's multi-proposer design (Constellation) is a 2027 proposal (REPORTED). Jito's
landed tips now (VERIFIED, bundles.jito.wtf, Nov 6 23:16 UTC): p50 0.00001 SOL, p95 0.0001, p99 0.00015.

**Why small trades on pump.fun are rarely worth sandwiching alone (VERIFIED arithmetic).** Each leg pays pump.fun's
1.25% (curve and PumpSwap under 420 SOL of market cap, memebot/risk/costs.py). A bot that opens with x SOL earns about
x times the victims' own push (~2w/V for w SOL of victims on V SOL of depth) and pays ~2.5% of x, so it profits only if
the victims between its legs trade more than ~1.25% of the depth: **~1.3-1.4 SOL in all near graduation** (V ~105-115
virtual SOL on the curve, ~100 SOL in a new pool with the buyback's 17.6). A 0.05-0.5 SOL trade gets sandwiched only as
one of several victims, the wide multi-victim pattern above. The same arithmetic protects the buyback agent: its ~0.6
SOL purchases push the price ~1.6% (VERIFIED below), less than a sandwich's 2.5% in fees.

## 2. Measured on BOOST coins (VERIFIED, Nov 6, 19:45-23:20 UTC)

**What was read** (research/mev_probe.py, public RPC, ~1.3 requests a second, nothing sent). Boosted SOL pools picked
evenly from the buyback agent's purchases; for each, every pool transaction from its creation to ~380 s (each
successful one read in full in: its first 3 s; 2 slots before to 10 after each agent purchase at 0-40 s and 240-360 s;
everything at 280-320 s, our sale's window) and every successful curve transaction in the 120 s before the migration
(where our buy lands). Each transaction's slot and place in its block come from the RPC (`transactionIndex`); trades
from pump.fun's and PumpSwap's own events. Run as `python research/mev_probe.py collect --out <dir> --pools 10 --start
1793994300 --end 1794007200` (stopped after 4 organic pools; with 2 instant ones read whole, ~6,000 transactions),
`census --pools 60` on the same window, then `analyse --out <dir>`; the data stayed in the session's scratch folder.

**The sandwich rule** (tests/test_mev_probe.py): a wallet's trade, then its next trade on the same coin the other way
for the same tokens (within 10%) **within 12 slots (~2.6 s, three leader turns)**, with another wallet's same-way trade
in between at a worse price. **"Core"** adds what a sandwich bot leaves behind (the two big studies' pattern): the round
trip made money, opened with 0.01 SOL or more, and sold back within 1% of what it bought. The rule can't read intent: a
scalper who bought before others and sold into them looks the same, so these counts are an upper bound on real
sandwiches. **The cost of being caught** = the opening leg's own move of the price, what a trade right behind it pays
extra (at most its slippage limit; ours: 8% buying, 10% selling).

### 2a. More than half of the boosted graduations are farmed

| Boosted SOL pools, Nov 6 19:45-23:20 UTC (picked evenly from the agent's purchases) | n |
|---|---|
| checked | 39 |
| **"instant": the coin's whole curve history is a few transactions in 2-4 blocks** (median 12 signatures) | **21 (54%; 95% interval ~38-69%)** |
| organic: a real climb (1,000+ curve signatures, the last ones minutes to days before) | 18 |

One instant coin read in full (HzzzFNih..., Nov 6 11:27 UTC), all inside one 0.2 s block: the creator made the coin and
bought 0.05 SOL (transaction 199 of the block); two transactions bought ~86 SOL of curve for six wallets (200, 201); the
creator migrated it (202: MigrateV2, CreatePool, InitBoost: the buyback's 17.58 SOL is funded); and the very next
transaction (203, with a 0.0001 SOL Jito tip) bought 58 SOL of the new pool. Both instant pools read in full had ~60 SOL
bought in their first 2 s and nothing sold; the agent's ~29 purchases then buy into a pool a few wallets hold.

**What it means for us:** nothing direct. These coins never sit at 85% of the graduation price, so the scanner never
triggers on them, and each pool has its own 17.58 SOL, so the organic coins' buyback isn't shared. But pump.fun is
paying a buyback into farmed coins more often than not: the kind of thing it closes, and a change aimed at farmers can
change BOOST for every coin. The buyback monitor (research/BOOST_MONITOR_OCT26.md) watches the amounts, purchases and
rhythm and would show a change within ~1 h; a farmed-share line next to it would show the pressure building (section
5).

### 2b. Our buy's window: the curve's last 120 s (4 organic coins, 1,367 trades)

| Buy size (SOL) | buys | inside any round trip | inside a core one | expected cost a buy, points | opening leg's move, median |
|---|---|---|---|---|---|
| under 0.01 | 94 | 0 | 0 | 0 | - |
| 0.01-0.05 | 123 | 9 | 8 | 0.06 | 1.1% |
| **0.05-0.1** | 116 | 14 | 12 | **0.07** | 1.1% |
| **0.1-0.2** | 105 | 3 | 3 | **0.04** | 1.4% |
| **0.2-0.5** | 124 | 7 | 7 | **0.08** | 1.1% |
| 0.5-1 | 141 | 9 | 7 | 0.04 | 0.3% |
| 1-3 | 72 | 11 | 9 | 0.09 | 1.1% |
| **ours, 0.05-0.5** | **345** | **24 (7.0%)** | **22 (6.4%, 95% ~4.2-9.5%)** | **0.06** | ~1.1% |

- The seven core round trips: opening legs 0.05-1.24 SOL (median 0.49), closing 2-12 slots later (0.4-2.6 s; none in the
  same block or the same leader's turn, none with a Jito tip), each wrapping 1-17 other buys, each making 0.0003-0.27
  SOL. Four went through trading apps' programs: these look more like scalpers riding the last climb than mempool
  sandwich bots, and three wrap the same burst of buys on one coin. Counted as sandwiches anyway, they cost a buy of
  our size ~0.06 points on average: the price move a buy right behind a ~0.5 SOL opening leg pays.
- Bitquery's rate for our setting is far lower (44 per 10,000 at 3-10% slippage, REPORTED): its rule needs the bot to
  sell back 99-101% within ~5 s and to be a repeat sandwicher; ours counts every such round trip, so it is the upper
  end.
- Other traders allow far more slippage than we do: the median curve trade could have filled **25%** worse before its
  own limit refused it (p90: unlimited); ours is 8%. Curve trades go through trading apps' programs mostly (FLASHX..
  28%, term9Y.. 15%, 6Vo324.. 15%, GMGN 6%, Jupiter 2%; 23% direct), tip Helius Sender 23% and Jito 6% of the time,
  and pay a median 0.000048 SOL priority fee (p90 0.00065).

### 2c. Our sale's window: the pool at 280-320 s (4 organic pools)

| Sale size (SOL) | sales | inside any round trip | inside a core one |
|---|---|---|---|
| under 0.05 | 117 | 0 | 0 |
| **0.05-0.5 (ours)** | **144** | **0** | **0 (95% upper bound ~2.1%)** |
| 0.5+ | 41 | 0 | 0 |

No sale of any size was caught. The round trips in that window were buy-side (4 of 114 buys of 0.05-0.5 SOL inside a
core one, ~0.6% opening moves), timed on the agent's purchases (next section). The median pool trade allows 20%
slippage; ours is 10%.

### 2d. Around the agent's purchases (48 purchases in the read windows, 4 organic pools)

| | |
|---|---|
| The purchase | median 0.60 SOL, moving the price ~1.6%; **every one tips Jito 0.0001 SOL** with a 2,000-lamport priority fee and lands mid-block (median transaction 193) |
| The agent's own limit | its minimum out is set **5% under its quote** (median; 0.2% at the tightest): sandwichable in principle, but its 1.6% push is less than a sandwich's 2.5% in fees |
| Front-runs (a wallet buys in the 2 slots before and sells in the 10 after) | **1 of 48** (a 0.02 SOL round trip that lost money); one core pool round trip had the agent among its victims |
| The first sale by another wallet | **same block: 13 of 48 (27%)**; next slot 10; 2 slots 7: **63% within ~0.4 s**; no sale within 2 s: 6 |
| Other wallets' sales after it, mean SOL | same block 0.20; within 1 slot 0.45; 2 slots 0.67; **5 slots (~1 s) 1.43; 10 slots (~2 s) 2.57** (and buys 0.13 / 0.50 / 1.33 / 2.18) |
| Sales above the purchase itself | within 1 s in 44% of purchases, within 2 s in 54% |
| Near our sale (purchases at 240-360 s, 32) | sales after it 0.11 SOL same block, 0.24 within 2 slots, 0.74 within ~1 s, 1.48 within ~2 s |
| Who | 48 different wallets sold in a purchase's block or the next one, none after more than one of the 48 purchases: a crowd, not one bot that owns the buyback |

**For our sale:** the bot polls the pool every 2 s, sees the purchase and sends; the sale lands ~1-3 s after it, behind
~1-1.5 SOL of other wallets' sales (near 300 s). A quarter of the time someone sells in the purchase's own block, which
means they predicted the purchase (it comes every ~12 s) or saw it in the leader's stream: no polling speed beats that.
This is the latency cost the cost model already charges (prices taken 2 s late, ~1.2 points a second, research/
cost_audit_study.py), not an extra one.

### 2e. The pool's first seconds (snipers)

| 4 organic pools (and the 2 instant ones) | |
|---|---|
| The first trade | in the migration's own block in 2 of 4, one block later in the other 2 (one of them a 3 SOL sale); 2 of 2 instant in the migration's block |
| The agent's first purchase | 4-5 slots (~1 s) after the migration, in all 6 |
| The first 10 slots (~2 s) | 16-46 buys (4-22 SOL) by 15-43 wallets, and 4-27 sales (1-18 SOL) |
| Failed transactions in the first 3 s | 42-95 (snipers' spam), against 34-154 that succeeded |
| Tipped Jito | 2-22% of the first trades |

We hold through the migration (bought at 85-97% on the curve), so the snipers' buying and the curve holders' dumping in
the first seconds are part of the price path our exits meet. They were already in the history the edge was measured
on; nothing here says they changed.

### 2f. Leaders

The 24 openings (any round trip, both venues) landed on 16 leaders. One leader (9UM8wQ8F...) had 5 of them while
leading slots that held 0.6% of the trades read: a hint of a sandwiching validator, but on one coin's burst and too few
to name anyone (a weak signal, not a finding). Leader-level routing (Helius `mev-protect`) exists for exactly this.

## 3. Defenses for a small bot: what's worth it

| Defense | What it does | Cost at our size | Verdict |
|---|---|---|---|
| **Buy limit 8%** (`strategies.boost.buy_slippage_bps: 800`) | caps what a sandwich can take; a push past it makes our buy fail (one ~0.0001 SOL fee, ~0.2 points, and a missed buy) instead of filling badly. Most curve traders allow far more (median allowance ~25% here, VERIFIED), so a bot sizing its front leg to the crowd's limits fails our buy first | 0-1.2% of buys refused (research/COSTS.md) | **keep** |
| A tighter buy limit, 3-5% | Bitquery: 8 sandwiched per 10,000 at 1-3% against 44 at 3-10% (REPORTED) | 5% refuses 2.3-4.2% of buys (COSTS.md); each refused buy gives up the ~+3% a buy expected: ~0.07-0.13 points a buy lost to save ~0.02 | no |
| **Sale limit 10%** | the same cap; no sale of our size was caught here | at 3%, 13-26% of sales failed and the retry cost ~1.2 points (Ideas #268) | **keep** |
| **Own RPC, no trading app** (today's path) | direct senders are half as likely as the average trade to be a victim; Axiom 18.9x, Photon 11.1x, GMGN 10.6x (REPORTED, arXiv) | 0 | **keep** |
| Helius `mev-protect=true` | skips leaders statistically tied to sandwiches (~3-4M SOL of stake) | 0 (one URL parameter); "negligible" latency (REPORTED) | add it to the Helius Sender second path if that gets built (research/LANDING_OCT26.md, item 2), inside that path's A/B test |
| Jito bundles, `jitodontfront` | only stops a front-run inside a Jito bundle; most attacks on flagged victims came another way (REPORTED) | tip ~0.00001 SOL now (0.02 points) plus build work | no |
| Paid relays (Sender Max, Nozomi, bloXroute, Jupiter /submit) | landing, not protection; some forward to block builders (more parties see the transaction first) | 0.001 SOL, ~1.9 points a transaction | no |
| Splitting an order | a sandwich pays on the victims' total flow, not our share of it | ~0.000105 SOL a transaction, ~0.2 points each at 0.05 SOL | no |
| Random timing, avoiding patterns | nobody targets a 0.05 SOL wallet; the sale's timing (on the agent's purchase) is everyone's timing | missed-sale risk | no |
| A sub-second sale poll | the fastest sellers land in the agent's own block; we can't beat them (research/poll_speed_study.py said no too) | RPC budget (research/RPC_BUDGET_OCT26.md) | no |
| **A sandwich check that works** | today's `memebot sandwich-check` reads pump.fun's trades API (Cloudflare-blocked from the home PC since Oct 30) and looks only inside one block (6% of attacks now, Bitquery), so it would report nothing; the first live stage pauses on "a confirmed sandwich" and needs one | ~20-60 RPC reads a fill | **build before real money** (section 5) |

## 4. What MEV and sniping cost a buy (points of the stake)

| Piece | How often | Cost when it happens | Expected a round trip | Range | In the cost model? |
|---|---|---|---|---|---|
| Our curve buy caught (0.05-0.5 SOL, 8% limit) | 22 of 345 by our loose rule (6.4%); Bitquery 0.44% at 3-10% slippage (REPORTED) | the opening leg's move, median ~1.1%; at most 8% | **~0.06** | 0.02-0.25 | not as a line: the book's 2% buy padding covers it many times; the realistic costs (no padding) leave it out |
| Our sale caught (10% limit) | 0 of 144 (upper bound ~2.1%); Bitquery 0.87% at 10-20% (REPORTED) | ~0.6% (sale-window opening legs); at most 10% | **~0.01** | 0-0.1 | same; the book's 1% sale padding |
| A bot's push fails our buy | at most the caught rate | ~0.2 points of fee, plus a missed buy (an opportunity, not a loss) | ~0.01 | 0-0.05 | partly (the 0-1.2% refusals measured in COSTS.md) |
| Our sale behind the agent's back-runners | every sale | ~1.2 points a second of lateness | already priced | - | **yes**: prices taken 2 s late (strategy/boost.py `TICK_DELAY_S`), the cost audit's ~1.2 points a second |
| Snipers at migration, farmers, the end-of-curve crowd | every coin | in the prices the edge was measured on | 0 extra | - | yes (it's in the data) |
| **MEV beyond the model** | | | **~0.1** | **0.02-0.3** | |

Against the cost model: the book's round trip is ~6.1% at 0.053 SOL and the realistic one ~4.6% (research/COSTS.md);
MEV adds ~0.1 points, about 2% of the realistic costs and ~3% of the planned ~+3% a buy. Nothing to change in
memebot/risk/costs.py or `SideCosts`. **At 0.5 SOL stakes** the rates per trade are about the same (the 0.2-0.5 SOL
buys: 7 of 124 caught, 0.08 points; 0.5-1 SOL: 7 of 141, 0.04): still ~0.05-0.1 points. **Above ~1 SOL** a trade can
fund a sandwich by itself (it is the ~1.3 SOL of victim flow a bot needs): measure again before sizing past ~1 SOL.

## 5. Proposals (not built; memebot/ changes are the owner's call)

1. **`memebot sandwich-check` from the chain, across blocks.** For each live fill: `getTransaction` (its slot s and
   `transactionIndex`; record both in `order_attempts` at the fill, free since the confirmation already reads the
   record); a few minutes later `getSignaturesForAddress` on the coin's curve or pool from the newest back past slot
   s-12; `getTransaction` for the successful ones in s-12..s+12 (~10-60); then research/mev_probe.py's `find_wide`
   and `is_core` (tested) on those trades. Report each caught fill with the bot, its legs and the opening leg's move;
   a core sandwich of ours is the stage's "confirmed sandwich". ~20-60 reads a fill, ~1-4k a day at ~70 sales: inside
   the free plan (research/RPC_BUDGET_OCT26.md). Keep pump.fun's API out of it.
2. **`mev-protect=true`** in the Helius Sender proposal's `extra_sender_url` default (research/LANDING_OCT26.md).
3. **A weekly market check, reported only:** `python research/mev_probe.py collect --pools 6` then `analyse` (the last
   ~4 h only: see the limits), and the census's farmed share next to the buyback monitor's weekly line. A rise in
   sandwiches at our size, or pump.fun changing BOOST for farmed coins, shows there first.
4. No cost-model change.

## 6. Limits

- **A small sample.** 4 organic pools read in full (1,367 curve trades in the buy window, 302 sales in the sale
  window, 48 agent purchases) and a 39-pool census, all on one evening (Nov 6, 19:45-23:20 UTC). The rates' intervals
  are wide, wider than the ones shown because trades cluster by coin (three of the seven curve round trips are one
  coin's burst); the conclusion rests on the costs being small even at the top of those intervals, and on the two large
  studies agreeing on the mechanism.
- **Intent isn't visible.** The rule counts round trips that wrapped other traders; some are scalpers, not sandwich
  bots. Counting all of them makes the costs above upper bounds.
- **What wasn't read:** agent purchases between 40 s and 240 s (only those near our windows), failed transactions
  (counted, not decoded), pools busier than 40,000 transactions in ~7 minutes (one skipped in a first pass), and trades
  routed through programs that emit no pump.fun or PumpSwap event (none expected).
- **The public RPC's history.** Older than its local ledger (~5 h), `getSignaturesForAddress` stopped at the migration
  for the coin's curve and mint, so the window was kept inside the last ~5 h (VERIFIED: `minimumLedgerSlot`); the two
  earlier pools read whole are kept for the pool side only.
- **Our own fills are different:** we send directly, with a 0.0001 SOL fee and Jupiter's route showing slippage_bps 800
  on-chain. Only the live stage measures our own rate (proposal 1).
- **Blinding:** mechanism only, as planned; no exposure.

## Sources

- Bitquery, [Solana sandwich bots took $29.7M from memecoin buyers](https://bitquery.io/investigations/solana-sandwich-attacks) (Oct 2026).
- [No Place to Hide: An Analysis on Protected Order Flow Sandwich Attacks](https://arxiv.org/html/2609.28115v1) (arXiv 2609.28115).
- Ghost, [wide sandwiches thread](https://threadreaderapp.com/thread/1978555200802885699) (Oct 15 2025); Jito's ban:
  [Cryptopolitan](https://www.cryptopolitan.com/jito-bans-15-additional-validators-after-data-emerges-of-widespread-sandwich-attacks/).
- Helius, [MEV Protect](https://www.helius.dev/docs/sending-transactions/mev-protect.md); xroot.dev,
  [sandwich detection from the block index](https://xroot.dev/blog/solana-sandwich-detection-block-index).
- BAM's stake: [Crypto Times](https://www.cryptotimes.io/2026/08/10/jito-revenue-falls-45-as-bam-expands-to-33-solana-stake/);
  Jito's [tip floor](https://bundles.jito.wtf/api/v1/bundles/tip_floor).
- BOOST described by a third party: [KuCoin, Pump.fun BOOST mode explained](https://www.kucoin.com/blog/pump-fun-boost-mode-explained)
  (Jul 22 2026: "bots can easily strategize around this window"). Snipers' latency claims (vendor, REPORTED):
  [RPC Fast](https://rpcfast.com/blog/how-to-launches-snipe-pump).
- The bot: research/COSTS.md (Oct 5 same-slot study), research/LANDING_OCT26.md, research/BOOST_MONITOR_OCT26.md,
  research/LIVE_READINESS.md, memebot/execution/sandwich.py, memebot/cli.py (`sandwich_check_lines`).
