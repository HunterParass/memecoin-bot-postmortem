# What changed on pump.fun and PumpSwap from August to mid-November 2026, and does our code handle it? (Nov 15)

V = VERIFIED (read from the chain today, a primary source such as pump.fun's docs repo, IDLs, npm packages or its
developer channel, or the pumpdata.fun Oct 15 ledger sample). R = REPORTED (a third party; not re-checked).
Blinding: mechanism only after Oct 17 (counts, amounts, slots, times, account fields). No price, return or BOOST-rule
outcome of any coin was read or computed. One search summary relayed a third-party price figure; it is logged in
research/EXPOSURE_LOG.md (the Nov 15 row; section 7 here).

## In plain English

The trade: buy late on the curve, sell ~300 s after graduation into pump.fun's buyback (BOOST: ~17.6 SOL, ~30 buys).

1. **The buyback itself is the same size, but it ends sooner.** 17.58 SOL a coin, ~30 buys, signed by the same wallet,
   switch on (V, today). Since Nov 4 the buys come every 11 s instead of 12 s, so the last one lands at **~316-333 s
   (median 327 s today)** after graduation instead of ~330-355 s. Our sale (first agent buy from 294 s) is still
   inside: today 1-4 agent buys came at or after 294 s (median 3). One more speed-up of the same size and many sales
   would miss it. The safety switch for that is built (the "vault-keyed sale", off). Section 5.
2. **The biggest rule change was Oct 8: "synthetic migration".** The buy that finishes a coin's curve can now keep
   buying past it, straight into the new pool, before the pool even exists. The wallet that finishes a curve can walk
   away holding pool tokens bought at the opening price, with the buyback under it: one more seller racing us for
   the buyback's SOL. It went from **about 1 boosted SOL coin in 3 on Oct 15 to 15 of 21 today**, but it is mostly
   crumbs (median 0.7 SOL on Oct 15, 0.2 SOL today); a big one (4+ SOL) was ~1 coin in 80 on Oct 15 (1 of 21 today,
   a farmed coin). Some farmers also migrate the coin themselves and take the pool's first buy in the same slot (4 of
   12 today). The timing fits "worse since early October", but nothing here shows it caused it.
3. **pump.fun quietly upgraded its bonding-curve program on Nov 13 at 20:12 UTC.** No post, no docs, no new SDK.
   We don't know what changed. Our bot's program watch should have messaged the owner. Nothing we read looks broken
   (fees, settings, layouts all as before), but treat the next few days of trades as "watch closely".
4. **Fewer coins the bot can trade.** Since Sep 9 a coin can be launched against 93 other assets (tokenized stocks,
   PUMP, BTC, ...): 21% of launches on Oct 15. About a third of SOL graduations are Mayhem coins, which get no
   buyback (342 of 972 on Oct 15). The bot skips both, correctly. The market is also quieter: ~480-500 boosted
   graduations a day now vs ~600-650 in late October.
5. **Our code mostly keeps up.** Prices, fees, the buyback's size and the agent's timing are all read correctly, and
   no layout our decoders use has moved. Five things are out of date (section 6); none makes a paper trade wrong
   today. The one that matters most: **the crowding watch can't see the wallet that finishes the curve** on most
   coins (it stops reading one second too early, and it ignores the synthetic pool part), so it is blind to exactly
   the seller the Oct 8 change created.

What to do: nothing urgent. Pick which of section 6's five fixes to build (item 1 first: ~15 lines). The two
measurements there answer "is the synthetic-migration buyer eating our exit?" without touching blinded results.

## 1. Timeline (UTC)

| Date | Change | Source | Bears on the BOOST trade | Our code |
|---|---|---|---|---|
| Jul 15 / Jul 21 | PumpSwap pools get `virtual_quote_reserves`; non-zero from Jul 21 = BOOST starts (17.58 SOL a SOL coin, ~29 buys over ~5 min, bought and burned) | V: dev channel #43-44, docs README | the trade itself | handled (pool_price.py:99-116, buyback_watch.py) |
| Aug (exact day unknown) | "Callout Rewards" and a trading-fee cut | R: Crypto Briefing, Aug 27 | none found: the fees the bot pays are unchanged today (V, section 3) | n/a |
| Aug 22, Sep 18, ~Oct 9 | Solana slot time 400 -> 350 -> 250 -> 200 ms (measured today: 0.215 s) | R: Anza/Solana Foundation; V: block times today | none on the agent (its rhythm is in seconds); blockhashes expire sooner (live) | live.py:57-62 knows; **chain_candles.py:40 still 0.4 s** |
| Sep 9 | Custom Pairs: coins quoted in 93 assets (xStocks, wBTC, wETH, metals; PUMP) | R: Bankless, FXStreet, The Defiant; V: Oct 15 launches by quote | fewer SOL coins (21% of launches non-SOL on Oct 15) | skipped correctly (boost.py:278-281, pool_price.py:187) |
| Sep 12 | Holder-rewards coins (creator fee paid to holders); **cashback deprecated** (no new cashback coins) | V: docs commit 4795463 | negligible | features only; chain rows don't carry the flags (section 6, item 4) |
| Sep 15 | Solana transaction v1 (~half of all transactions) | V: research/LANDING_OCT26.md; today a v1 curve transaction refused a version-0 read | readers must accept v1 | handled in memebot/ (solana_rpc.py:196-201, chain_candles.py:220, chain_tape.py:108); two old research scripts ask for 0 |
| Sep 30 | `virtual_quote_reserves` can be negative (fees kept in the pool) | V: docs cb188ce, dev channel #45 | prices must use the signed sum | handled (pool_price.py:99-116, 296-303) |
| Oct 2 15:47 | Mayhem program redeployed | V: program data slot 452655053 | none seen | n/a |
| **Oct 7-8** | **v3 curve / v2 pool trades (fees kept on the curve/pool), `multi_hop_swap` (first used Oct 8 16:49), pump coins as quote mints (depth 1), fee sweeps, synthetic migration (`PostCompleteBuyEvent`, first Oct 8 16:33)** | V: docs 8cda1fa, 2293f9a, dev channel #46; R: pumpdata.fun card for the first-use times | **a new class of seller into the buyback; pools open above the curve's last price** | prices OK (pool_price.py:71-96); **the pool part is invisible to chain_tape / crowd_watch** (section 6) |
| Oct 12 17:40 | Fee program redeployed | V: slot 456132171 | none | n/a |
| Oct 13 | Depth-2 quote coins (A -> B -> C) | V: docs 639b87f, dev channel #47 | fewer SOL coins | skipped correctly |
| Oct 14 | pump.fun: BOOST injected US$106M in ~3 months | R: ChainCatcher/Odaily | none | n/a |
| Oct 17 | 0.45% fee on trades in pump.fun's own web/mobile app (0.40% with a referral); perps in the app | R: TokenPost, TechFlow | retail app buyers pay more; terminals, bots and Jupiter don't | the bot doesn't pay it (costs.py unchanged, V section 3) |
| Oct 19 17:47 | Curve and PumpSwap programs redeployed; quotes with a Token-2022 transfer fee; `quote_transfer_fee` appended to trade events | V: slots 458921440/458921517, npm 4.2.0 IDL diff | none for SOL coins | offsets unaffected (fields appended after ours) |
| Oct 21 ~13:36 | Alpenglow consensus live (epoch 1064) | R: Solana Foundation, Chainstack | none seen on the agent | n/a |
| Oct 21-22 | Pump Bridge; developer API terms; pump-sdk 4.3 folds the PumpSwap SDK in (no IDL change) | R / V (npm) | none | n/a |
| ~Oct 30 | pump.fun's web APIs refuse the home connection (Cloudflare) | V: the bot's own doctor | the bot finds coins on-chain; no pool timestamp from swap-api | handled (curve_feed.py; GeckoTerminal/chain candles) |
| **Nov 4** | **BOOST retimed (unannounced): ~12 s -> ~11 s between buys, last buy ~339 s -> ~322-328 s** | V: research/LAUNCHPADS_NOV06.md, BOOST_FUTURE_NOV08.md | **less margin after our 294-306 s sale** | alarm at 312 s (buyback_watch.py:95); the vault-keyed sale built, off (exits.py:181-195) |
| Nov 6 | "Diamond" rewards: rewards long holds of called coins | R: TechFlow | small; if anything, fewer fast flippers | n/a |
| Nov 1-10 | Activity down: weekly fees ~$15.9M early Oct -> ~$9.9M first week of Nov; daily revenue ~$0.84M Nov 10 | R: TechFlow, DefiLlama | fewer graduations and buyers | n/a |
| Nov 11 | PUMP token unlock (6.875B) | R: DefiLlama via CMC | none | n/a |
| **Nov 13 20:12** | **Curve program redeployed, unannounced** (no docs commit since Oct 13, no dev-channel post since #47, no SDK since Oct 22) | V: program data slot 469055660 | unknown | the bot's program watch alerts (engine.py:2260-2289); see section 4 |

## 2. Each change: what it is, what it does to the trade, whether we handle it

### 2a. Synthetic migration and `PostCompleteBuyEvent` (Oct 8 16:33 UTC)

**What.** With the v3 buys (and a multi-hop curve hop), the buy that empties a curve has no size cap. It takes what
the curve has left at the curve price, completes the curve, then buys more "from the tokens that would have gone into
the PumpSwap pool, at that pool's price"; `migrate_v2` then opens the pool where that buy stopped
(docs/SYNTHETIC_MIGRATION.md, V). Three events: `TradeEvent` (the curve part only), `CompleteEvent`,
`PostCompleteBuyEvent` (the pool part: `base_out` u64 at byte 144, `quote_in` at 152, the reserves before and after).
The curve keeps `post_complete_base_out` / `post_complete_quote_in` (bytes 150 and 158). Mayhem coins don't get it.

**Effect on BOOST.**
- *More competition for the buyback's SOL.* Before Oct 8 the first pool buyers raced each other at the pool's
  creation; now the curve's finisher buys first, in the same instruction, at the opening price, with ~17.6 SOL of
  buyback under it. It is the July "migration arb" (research/BOOST_CROWDING_NOV06.md; onchaindivers, Jul 24, R) made
  one-step. The crowd study found the wallets selling into the buyback rose from a median 8 to 14 a coin after Oct 17
  (the one change whose interval excluded zero, V, 12 coins); the finisher is a plausible part of that.
- *The pool opens higher.* A pool part of q SOL on the ~85 SOL pool lifts the opening price about (1 + q/85)^2: 0.7 SOL
  ~+1.7%, 4.3 SOL ~+10%, 10 SOL ~+25% (constant product; arithmetic, no coin's price read). The hybrid exit judges
  "1.1x the graduation price at g+30" against the nominal price (exits.py:170-180; boost.py:674, 711, 727), so a
  finishing buy of ~4.3 SOL+ puts a coin over the line by itself and it is held.
- *How often (V, mechanism).* Oct 15 (pumpdata.fun ledger, F's period): of 630 boosted SOL coins, 219 had a pool
  part: median 0.73 SOL, p75 1.9, p90 3.1, 92 of 1 SOL+, **8 of 4.3 SOL+**, 2 of 10 SOL+. Today 15 of 21 (section 5).
- *Completion to migration.* Oct 15: the migration came 0 s after the completion at the median (3 slots), 1 s at p90,
  4 s at most (V). Today: section 5. So the bot's clock (started when it sees the curve complete, engine.py:2740-2745)
  and the replay's (the migration's block time) still agree to a second or two.

**Our code.**
- Prices: fine. The curve reads stop at the completion, the pool reads start at the pool (pool_price.py), so the jump
  is priced as the pool's opening.
- `chain_tape.trades_of` (chain_tape.py:63-81) and `chain_candles.curve_trades` (chain_candles.py:73-95) decode
  `TradeEvent` only, so the finisher's pool part never appears: harmless for candles (the pool's own candles start
  where it opened), but **crowd_watch ranks the late buyers by curve-part tokens** (crowd_watch.py:64-71 via
  chain_tape), and it reads the tape only up to the migration's second (crowd_watch.py:172, chain_tape.py:109,
  `blockTime < t0`), which today usually holds the completing buy too: the crowd watch under-counts exactly the new
  seller. Fix in section 6, item 1.
- history_v2.py: the Slinky21 data ends Oct 8 03:30, before the change. Its graduation = the completing trade
  (history_v2.py:256, 270) is within ~1 s of the migration (Oct 15 numbers above), so fine. If the dataset grows past
  Oct 8 16:33, a completing buy's `TradeEvent` is the curve part only; still fine for the curve's price.

### 2b. `multi_hop_swap` (Oct 8 16:49 UTC) and pump coins as quote mints (Oct 8, depth 2 from Oct 13)

**What.** One PumpSwap instruction routes SOL -> A -> B through curves and pools, fees once per route. Each hop emits
its own `BuyEvent` / `SellEvent` / `TradeEvent` "as if the user had traded there directly", each with only the fees
that hop charged (docs/instructions/MULTI_HOP_SWAP.md, V). Mayhem pools and curves can't be hops.

**Effect.** Small. Our SOL coins are touched only when another coin is quoted in them (their child coins' buyers then
also buy them through the route), or when a router uses the instruction for a plain one-hop trade. On Oct 15 the
re-export added 96,737 landed multi-hop rows to 21.8M (0.4%, R: pumpdata.fun card).

**Our code.** `pool_trades` (chain_candles.py:98-123) filters by the pool at byte 120 and reads the same fields, so hops
are decoded. A middle hop's `user_quote_amount_in` (byte 112) leaves out the LP and creator fees charged on the far
hop, so its `paid` price is ~0.2-0.3% light; negligible in a minute candle.

### 2c. Mayhem mode (~1 in 5 curves; program redeployed Oct 2)

**What.** An AI agent trades the coin for 24 h; the Mayhem program also moves the curve's virtual SOL between trades
(pumpdata.fun card, V), so a Mayhem curve isn't the standard one; Mayhem coins get **no** buyback
(research/MAYHEM_NOV08.md, V). On Oct 15, 342 of 972 SOL-quoted graduations (35%) were not boosted (V); since every
non-Mayhem SOL coin was boosted on Oct 25-26 (62 of 62, buyback_watch.py:86-88), those are the Mayhem ones
(inference: the sample doesn't flag Mayhem).

**Effect.** Fewer eligible coins if the share grows; a Mayhem graduate collapses (median 0.12x a minute after
graduation, pre-Oct 17, research/MAYHEM_NOV08.md).

**Our code.** Handled three ways: the flag (curve byte 81, pool_price.py:129, 181; pool byte 243,
buyback_watch.py:55), the standard-curve check (boost.py:263-271; pool_price.py:187; curve_feed.py:218-221 drops the
curve), and `skip_mayhem` (config.py:464-466, boost.py:743). history_backtest.py emulates it with k (lines 428-430)
only once the curve pass is rerun (ideas.md, Nov 15).

### 2d. Cashback (deprecated Sep 12) and holder-rewards coins (Sep 12)

**What.** Cashback coins (Feb-Sep 2026) paid the creator fee back to traders; `create_v2` now rejects new ones
(docs, V), though the curve Global still reads `is_cashback_enabled = 1` today (V; the program check, not the flag,
blocks it). Holder-rewards coins pay the creator fee to holders instead of the creator; trade instructions and fee
fields are unchanged (docs/HOLDER_REWARDS_README.md, V).

**Effect.** Negligible on the trade. Cashback coins had ~0.3 points cheaper trading for their traders; there are no
new ones. Holder rewards slightly reward holding.

**Our code.** Recorded as features only: `cashback` from the board (boost.py:324). Since the bot finds coins on-chain
(Oct 30), the chain rows (curve_feed.py:313-318) carry neither flag, so every chain trigger reads `cashback: False`
and no holder-rewards flag at all. A study splitting by them after Oct 30 would be wrong. Fix in section 6.

### 2e. Creator fees and custom fees

**What (V, today).** The curve's Global: `creator_fee_configurable` 1, `max_configurable_creator_fee_bps` **100**;
PumpSwap's GlobalConfig: the same flag, max **300**. The docs say SOL- and USDC-paired coins always use the standard
schedule; custom pairs set 0.05-1% (R: the Sep 9 reports). research/FEES_REBATES_NOV08.md (#380) wrote "max 300 bps"
for the curve's Global: 300 is PumpSwap's cap, the curve's is 100.

**Effect.** None on SOL coins.

**Our code.** `max_creator_fee_bps` 100 (config.py:386-388) skips curves whose own `creator_fee_bps` (curve byte 115,
pool_price.py:179) is above 1%; with today's cap no new curve can be, so the skip is a guard that never fires. The
pool's own `creator_fee_bps` (Pool byte 261, up to 3%) isn't checked, but only custom pairs can carry one.

### 2f. Quote mints other than SOL (USDC May 21; Custom Pairs Sep 9; pump-coin quotes Oct 8/13; transfer-fee quotes
Oct 19)

**What.** On Oct 15, 36,897 of 46,540 launches (79%) were SOL-quoted; the rest: xStocks and other custom pairs
(largest XsoC..., 2,230), PUMP (884), USDC (494), ... (V, pumpdata.fun launches table). Non-SOL graduates get the same
buyback in their own quote (research/QUOTE_COINS_BOOST_OCT26.md, V).

**Effect.** Fewer SOL coins for the rule. Not a reason to trade the others (Oct 26 verdict: NO).

**Our code.** Skipped correctly at every door: the board (boost.py:278-281, `sol_quoted`), the curve decoder
(pool_price.py:187), the chain feed (curve_feed.py:218-221), the buyback monitor (buyback_watch.py:123-132, read_pool).
history_v2.py has no quote filter of its own (history_v2.py:252-261): a curve quoted in a token whose base units are
worth far less than a lamport (PUMP) reads as far above 60% from its first trade. Today it is kept out only by the
emulated scanner (a coin first seen past 97% is out) and, after the rerun, by the k check. Fix in section 6.

### 2g. The app fee (Oct 17)

**What.** 0.45% (0.40% with a referral) on trades placed in pump.fun's own web and mobile app (R: TokenPost, TechFlow).

**Effect.** Retail buyers using pump.fun's app pay ~0.9 points more a round trip, so app flow into the last stretch
and the pool may thin. Bots, terminals and Jupiter routes don't pay it.

**Our code.** Nothing to change: the protocol fees are as in memebot/risk/costs.py (section 3, V).

### 2h. Solana's faster slots (Aug-Oct) and transaction v1 (Sep 15)

**What.** Slots are ~0.215 s now (V: 1,000,000 slots took 215,295 s up to slot 469,525,532). About half of all
transactions are version 1, which a version-0 read refuses (V).

**Effect.** None on the buyback's clock (its rhythm is in seconds: the Nov 4 change came weeks after the slot cuts).

**Our code.** `get_transaction` asks for version 1 (solana_rpc.py:196-201), as do chain_candles.py:220-221 and
chain_tape.py:108; `getBlock` with `transactionDetails: "signatures"` still accepts version 0 (V, today), so
chain_candles.py:252-253 is fine. **chain_candles.py:40 `SLOT_S = 0.4`** is stale: `slot_at` (chain_candles.py:231-246)
then closes only half its gap each step. From a recent reference (the migration, 660 s) it still lands within 3 s in
~7 reads instead of ~2; from the chain's tip over hours it can stop ~40-50 s past the target (always late, so the
paging stays correct, it just reads more). Cost only. research/review15_tape_check.py:97 and research/lp_study.py:445
still ask for version 0 and will fail on v1 transactions.

### 2i. Program upgrades without notice (Oct 2, Oct 12, Oct 19, Nov 13)

**What (V).** Last deployments: curve **Nov 13 20:12:28** (slot 469055660), PumpSwap Oct 19 17:47 (458921517), fees
Oct 12 17:40 (456132171), Mayhem Oct 2 15:47 (452655053). pump.fun's public docs repo's last commit is Oct 13; its
developer channel's last post is #47 (Oct 13); the npm SDKs' last release is pump-sdk 4.3.1 (Oct 22, no IDL change
since 4.2.0); the program's on-chain Anchor IDL is older still (no v3 trades, no `PostCompleteBuyEvent`), so nothing
public says what Nov 13 changed.

**What we can see.** The curve Global is 1,096 bytes, 8 more than the public IDL's 1,088: an unnamed u64 at byte 1088
holds 30 (V). Everything else we read matches: the curve parameters (30 SOL x 1.073B, 793.1M real tokens, 1B supply),
the 0.95% + 0.30% curve fee, the 15,000,001-lamport migration fee, `buyback_basis_points` 5,000, PumpSwap's fee tiers
(1.25% under 420 SOL of market cap, 1.20% to 1,470 SOL, ...), `boost_enabled` 1 and the boost authority HTVZ...
(section 3). Today's trade events and curve accounts: section 5.

**Our code.** engine.py:2260-2289 messages the owner when a program's slot moves (it fired Nov 13 if the PC was up). The
runbook's answer to that message is `memebot live-check --swap` before real money; paper is unaffected unless a layout
moved (section 5 says none did).

### 2j. BOOST's retiming (Nov 4) and the margin after our sale

**What (V).** Oct 25-26: 26-31 buys, a median gap of 12 s, the last at 328-357 s (buyback_watch.py:86-88). Nov 5-8:
gaps 11.0 s, the last at ~322 s, 2.1-2.4 SOL still unspent when our window opens at 294 s
(research/BOOST_FUTURE_NOV08.md). The owner's Nov 12 `/today`: last buy 328 s. Today: section 5.

**Effect.** Our sale (`boost_agent_from_s` 294, `boost_agent_deadline_s` 306, config.py:566-567; exits.py:181-195)
sells on the agent's first buy at or after 294 s. Today 1-4 agent buys came at or after 294 s (median 3), so the sale
rides the first and 0-3 follow it (median 2). One more Nov 4-sized speed-up (~12-15 s) would put a large share of
sales after the last buy (research/SALE_TIMING_NOV08.md: ~39% of sales, -4.45 points a graduate).

**Our code.** The 312 s alarm (buyback_watch.py:95, `floor=312.0`) and the "SOL left at 294 s" alarm (under 1 SOL,
buyback_watch.py:101-102) watch it; the vault-keyed sale (`boost_vault_sale_sol`, config.py:568-576, exits.py:187-194)
is the fix, built and off, planned for the next held-changes midnight (~Nov 22).

### 2k. Crowding: other bots selling into the buyback

**What (V, research/BOOST_CROWDING_NOV06.md, 36 coins Jul 21 - Nov 6).** 20-50 wallets buy each coin's last stretch;
a median of 8-14 sell half their bag by 6 min; 86-98% of their selling is done before 294 s; ~10-17 SOL a coin of
the agent's ~15 SOL by then goes to them. After Oct 17: wallets selling into the buyback 8 -> 14 (median), the SOL
they take before our sale 10 -> 13 (median; the interval includes zero). No public bot sells this exact trade (R,
N1/N10 studies; GitHub code search today found decoders and IDL copies, no strategy).

**Effect.** Each extra SOL others take before our sale costs ~2 points a buy (V, Nov 6). The synthetic finisher (2a)
is the one new mechanism since F that adds a seller by construction.

**Our code.** crowd_watch.py measures it (report and doctor, alert after ~4 weeks of baseline, ~Dec 8), but on most
coins it can't see the finisher at all (2a). Fix in section 6, item 1.

### 2l. Fewer coins and a quieter market

**What.** Boosted graduations ~650 / ~590 a day (Oct 24 / 25) -> ~500 (Nov 6-7) -> **~480 a day** (today: the boost
authority's 957 successful buys in 99 min, ~29 a coin; V). pump.fun's revenue roughly halved from early October to
Nov 10 (R). Of the boosted coins, 57-64% are farmed (created, bought out and migrated in a block), not the rule's kind
(research/BOOST_FUTURE_NOV08.md, V).

**Effect.** Fewer triggers a day; fewer organic buyers after graduation to sell to.

**Our code.** Nothing to change; the pace skip and test P measure the market's pace.

## 3. Settings read from the chain today (V, Nov 15 ~00:10 UTC)

| Account | Field | Today | The bot assumes |
|---|---|---|---|
| curve Global | initial virtual SOL / tokens, real tokens, supply | 30 SOL, 1.073B, 793.1M, 1B | constants.py:24-29: same |
| curve Global | fee_basis_points / creator_fee_basis_points | 95 / 5 (the FeeConfig below is what's charged) | costs.py: 1.25% |
| curve FeeConfig 8Wf5... | one tier: lp 0, protocol 95, creator 30 bps | 1.25% | same |
| PumpSwap FeeConfig 5PHi... | from 0: 2+93+30 = 1.25%; from 420 SOL: 20+5+95 = 1.20%; from 1,470: 1.15% ... (25 tiers) | as before | costs.py: same |
| curve Global | pool_migration_fee | 15,000,001 lamports | n/a |
| curve Global | buyback_basis_points | 5,000 | n/a |
| curve Global | mayhem / cashback / holder-rewards / create_v2 enabled | 1 / 1 / 1 / 1 | n/a |
| curve Global | max_configurable_creator_fee_bps; max_curve_depth | 100; 2 | config.py:388 skip above 100 |
| curve Global | **8 bytes past the public IDL** (byte 1088, u64) | **30** | unknown field |
| PumpSwap GlobalConfig | lp / protocol / creator bps; buyback_bps; boost_enabled; boost authority | 20 / 5 / 5; 5,000; 1; HTVZVEQ...iy2S5r | pumpswap_config.py; buyback_watch.py:58 REF_AUTHORITY: same |
| PumpSwap GlobalConfig | creator_fee_configurable; max_configurable_creator_fee_bps | 1; 300 | n/a |

## 4. What Nov 13's curve upgrade could be, and how we'd see it

No source says. What it is not (V): the curve's parameters, fees, the migration fee and the buyback share are
unchanged; PumpSwap (where the buyback runs) wasn't redeployed; today's curve accounts and trade events keep the
fields our decoders read at the same offsets (section 5). What would show it: a new instruction or event name in the
program's logs, a longer `TradeEvent` (fields after `ix_name`), a larger curve account than 166 bytes, or the unnamed
Global field starting to matter. The bot's buyback monitor (readable / boosted / authority / spent SOL) would catch a
change to the buyback within ~1 h.

## 5. Today's on-chain sample (V, mechanism only)

Public RPC, read-only, Nov 14 22:59 - Nov 15 00:58 UTC, 146 + 21 requests (scripts in the scratchpad, not committed).
The boost authority's newest 1,000 signatures: 957 successful buys in 99 min (~480 boosted graduations a day at ~29
a coin). From them, 25 distinct boosted coins (21 SOL-quoted, 4 quoted in pump coins: depth 1-2).

**The buyback (18 of the 21 SOL coins; 3 dropped because the public RPC's signature index for their vault was
incomplete: the first 95-250 s missing, or other wallets' transactions mixed in):**

| | today | Oct 25-26 (buyback_watch.py:86-88) | Nov 5-8 (BOOST_FUTURE_NOV08) |
|---|---|---|---|
| agent buys a coin | 25-31, median 30 (29-31 on 17 of 18) | 26-31 | 29 (median) |
| gap between buys | 11 s (52-53 slots) on every coin | 12 s | 11.0 s |
| first buy after the migration | 0-2 s (one at 12 s) | 0-7 s | |
| last buy after the migration | 297-333 s, median 327 (two groups: 316-318 and 325-333) | 328-357 s | ~322 s |
| agent buys at or after 294 s | 1-4, median 3 (0-3 more after the one our sale rides; median 2) | ~4-6 | 3-4 (2.1-2.4 SOL) |
| signer | HTVZ... on every buy | HTVZ... | HTVZ... |

**The completion and the migration:** the migration came 0-2 slots (0-1 s) after the completing buy on all 12 coins
timed, in the same second on 9 (Oct 15: median 0 s, at most 4 s). 8 of 12 were migrated by pump.fun's migration
wallet (9C4n...); **4 were migrated by another wallet in the same slot as the completing buy**, 2 of them buying on
PumpSwap (`BuyV2`) inside the migration transaction itself: complete, migrate and take the pool's first buy in one
bundle, before the agent's first buy. 3 of those 4 curves had 6-7 transactions in all (farmed coins).

**The synthetic pool part** (`post_complete_quote_in`, curve bytes 158-166), SOL-quoted boosted coins:

| | Oct 15 (pumpdata.fun ledger, 630 boosted SOL coins) | today (21 boosted SOL coins) |
|---|---|---|
| with a pool part | 219 (35%) | 15 (71%; 95% interval ~48-89%) |
| its size, median of those with one | 0.73 SOL | 0.19 SOL |
| 1 SOL or more | 92 (15%) | 2 (10%) |
| 4.3 SOL or more (opens the pool past the hybrid's 1.1x line by itself) | 8 (1.3%) | 1 (a 63.4 SOL buy on a farmed coin) |

So the pool part became the usual case (likely because an exact-SOL v3 buy that crosses the end spends its leftover
there, and more routers now use v3), but it is mostly crumbs; the big ones are rare and so far on farmed coins. The
completing instructions seen: `buy_exact_quote_in_v3` (TradeEvent `ix_name` "buy_exact_quote_in"), `buy_v3`
("buy"), legacy `buy` / `buy_exact_quote_in_v2`, and `multi_hop_swap` (with Jupiter's `MultiHopJupiterBuy`) on the
pump-coin-quoted ones.

**Layouts after Nov 13 (what our decoders read):** all 25 curve accounts are 166 bytes, as in the public IDL; the
completing `TradeEvent`s carry exactly 125 bytes after `ix_name`, which is the Oct 19 SDK IDL with an empty
`shareholders` list (113 fixed + 4 + `quote_transfer_fee` 8): nothing appended since; `PostCompleteBuyEvent` decodes
as documented. Flags: Mayhem 0 of 25 (as expected: Mayhem coins get no buyback), cashback 0 of 25, holder-rewards 5
of 25 (4 of the 21 SOL coins), creator-set fee 0 on every SOL coin (100, 300 and 30 bps on three pump-coin-quoted
ones).

**Who is eligible (Oct 15, V):** of 972 SOL-quoted graduations, 630 (65%) were boosted; the other 342 were Mayhem
coins (no buyback). Of 46,540 launches, 21% were quoted in something other than SOL.

## 6. Code that is now out of date, and what to do

| # | Where | What's wrong | Does it change a trade? | Fix or measurement |
|---|---|---|---|---|
| 1 | memebot/strategy/crowd_watch.py:171-174 (read_coin), :64-71 (late_buyers), chain_tape.py:109 | Two holes, both about the curve's finisher. (a) The tape is read with `blockTime < t0`, t0 = the migration's block time (the vault's first transaction): the completing buy now lands in the migration's own second on most coins (9 of 12 today, 7 of the 9 SOL ones; Oct 15 median lag 0 s), so the finisher's buy is cut from the late buyers and its bag is never followed. research/boost_crowding_study.py, whose numbers the watch is compared with (crowd_watch.py:60), paged the curve's signatures before the migration's signature, so it kept them: the watch's medians will read low against its references. (b) Its synthetic pool part (`PostCompleteBuyEvent.base_out`) is invisible, so a finisher is ranked by its curve part only | No (report/doctor only), but it blinds the crowding watch to the one seller the Oct 8 release created | (a) read the tape to the migration's slot inclusive (or `blockTime <= t0` and drop the migration transaction itself); (b) decode `PostCompleteBuyEvent` (sha256("event:PostCompleteBuyEvent")[:8]; user at 8, mint at 40, base_out u64 at 144, quote_in u64 at 152) in chain_tape and add base_out to that wallet's late-stretch tokens. ~15 lines + tests; bump crowd_watch VERSION so old and new rows aren't mixed |
| 2 | engine.py:2675-2678 (pool_open_x) | Records how high the pool opened, but not why: since Oct 8 a big finishing buy alone opens it above 1.1x (the hybrid's line, exits.py:170-180) | The hybrid may now hold coins whose g+30 level is the finisher's buy, not demand | MEASUREMENT: the engine already reads the curve account when it sees `complete` (engine.py:2740-2745, through decode_curve, pool_price.py:169-189); also return `post_complete_quote_in` (u64 at byte 158) and keep it on the position next to pool_open_x; the report splits the hybrid's calls and the agent-timed sale by it. Reported only, outside the fingerprint |
| 3 | memebot/data/chain_candles.py:40 | `SLOT_S = 0.4`; Solana is ~0.215 s a slot since October (live.py:62 already says 0.2) | No (extra getBlockTime reads; anchors land late, pages still complete) | Set 0.215, or measure it once per lookup from the reference slot's and the tip's block times |
| 4 | memebot/data/pool_price.py:169-189 (decode_curve), curve_feed.py:313-318 | Chain rows carry no cashback (curve byte 82) or holder-rewards (byte 124) flag, so every trigger since Oct 30 records `cashback: False` (boost.py:324) and no holder flag | No (features only) | Return both bytes from decode_curve and put them in the chain row (`is_cashback_enabled`, `is_holder_reward`) and trigger_features. Also record `creator_fee_bps` (byte 115) on the row, which decode_curve already reads |
| 5 | research/history_v2.py:252-261 | No quote-mint or standard-curve filter of its own: PUMP-quoted curves read as >60% at their first trade; Mayhem curves count until the k rerun | Backtest population only | Add `AND abs(k - 1) <= 0.02` (the standard curve) to the trigger definition in SQL, so non-SOL and Mayhem curves never become 'c' rows, and report how many were dropped. The rerun the owner already plans picks it up |
| - | research/FEES_REBATES_NOV08.md, item 8 | Says the curve's creator-fee cap is 300 bps; it's 100 (300 is PumpSwap's) | No | Correct the doc |
| - | research/review15_tape_check.py:97, research/lp_study.py:445 | Ask for transaction version 0; fail on v1 transactions | No (old research) | Change to 1 if they are ever rerun |

Two measurements that answer "is the synthetic finisher eating our exit?" without blinded results:
- **M1 (mechanism, any date):** for a sample of SOL graduations a day, the finisher's pool part (curve bytes 158-166)
  and whether that wallet's tokens leave before 294 s (its token account, as crowd_watch reads bags). Output: the share
  of graduations with a finisher pool part, its SOL, and the share of it sold before our sale, before and after Oct 8.
  ~3 requests a coin.
- **M2 (outcomes, F's period only, Oct 8 16:33 - Oct 16):** on F's buys, split the 300 s sale's result by the
  finisher's pool part (0 / under 1 SOL / 1+ SOL; read from each curve account, any date). F has ~8 days of it, so
  expect a lead at best. If the 1+ SOL coins did clearly worse, a skip or an earlier sale for them is a candidate rule
  for a later registered test, not something to switch on.

## 7. Sources

Primary: pump-fun/pump-public-docs (README, docs/SYNTHETIC_MIGRATION.md, docs/instructions/MULTI_HOP_SWAP.md,
TRADE_V3.md, PUMP_SWAP_TRADE_V2.md, SWEEP_FEES.md, HOLDER_REWARDS_README.md; idl/pump.json, pump_amm.json at 639b87f,
Oct 13); t.me/s/pump_tech_updates (posts #43-#47); npm @pump-fun/pump-sdk 4.2.0 and 4.3.1, @pump-fun/pump-swap-sdk;
Solana mainnet (public RPC, read-only: program data accounts, the curve Global, PumpSwap GlobalConfig, both FeeConfigs,
block times, the boost authority's signatures, curve and vault accounts and transactions); pumpdata.fun's
pump-fun-trades-sample on Hugging Face (Oct 15: graduations, events, launches tables; CC BY 4.0).

Reported: [Crypto Briefing, Aug 27](https://cryptobriefing.com/pump-fun-50m-monthly-revenue-surpasses-solana/);
[Bankless, Sep 10](https://www.bankless.com/read/news/pump-fun-launches-custom-pairs-for-tokenized-stocks);
[FXStreet](https://www.fxstreet.com/cryptocurrencies/news/pumpfun-launches-custom-pairs-for-tokenized-stocks-and-real-world-assets-on-solana-202609100558);
[The Defiant](https://thedefiant.io/news/defi/pump-fun-lets-creators-launch-coins-priced-in-tokenized-stocks);
[TechFlow, Diamond rewards](https://techflowpost.com/en-US/article/35305);
[Solana Foundation, Alpenglow](https://solana.com/upgrades/alpenglow);
[Chainstack, Alpenglow](https://docs.chainstack.com/docs/solana-alpenglow-consensus);
[KuCoin, BOOST explained, Jul 22](https://www.kucoin.com/blog/pump-fun-boost-mode-explained);
[onchaindivers, Jul 24](https://onchaindivers.substack.com/p/the-176-sol-ghost-reverse-engineering);
[TokenPost, Nov 9 launch share](https://www.tokenpost.com/news/investing/54556);
earlier studies in this folder (PUMPFUN_WATCH_OCT26, LAUNCHPADS_NOV06, BOOST_CROWDING_NOV06, BOOST_FUTURE_NOV08,
MAYHEM_NOV08, QUOTE_COINS_BOOST_OCT26, FEES_REBATES_NOV08, LANDING_OCT26, SALE_TIMING_NOV08).

Blinding: the on-chain sample read signatures, slots, block times, account flags, the finishing buy's SOL and the
vaults' transaction counts only; no pool reserve, price or return. One web-search summary relayed a third-party
24-hour price statistic for all pump.fun graduates (Sep 3 - Nov 7); the page wasn't opened and nothing here uses it:
logged in research/EXPOSURE_LOG.md.
