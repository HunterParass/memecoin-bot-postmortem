# Cutting the BOOST round trip's cost (Nov 8, 2026, 05:00-05:55 UTC)

## In plain English

1. **Verdict: the fees are already at the floor. There is no cut worth 0.3 points left in the fee bill.** At the first live
   stage's 0.05 SOL stake a round trip costs ~3.1 points in fees (2.5 to pump.fun, 0.44 network, ~0.15 our own price
   impact) plus ~1.5 points of sale latency, ~4.6 in all.
2. **What can still be cut, measured:** the sale's priority fee 0.0001 -> 0.00005 SOL (**0.10 points**, lands 72% of the
   window's trades: research/LANDING_OCT26.md) and the buy's 0.0001 -> 0.00002 (**0.16 points**, Ideas #272's registered
   test); closing the token account inside the sale (**0.01 points** and one transaction fewer: built, simulated OK);
   PumpSwap charged **1.20%** on the one pool read here (0.05 points under the model's 1.25%), but that
   pool was a farmed coin's: real-climb coins pay 1.25% on the median, so no correction (section 6).
3. **Building pump.fun's own instructions instead of Jupiter's route saves NO money:** same fill to the lamport on both
   legs, 6% fewer compute units on the buy, 24% more on the sale. It saves Jupiter's API call (45-390 ms here, ~0.1-0.4
   points at ~1.2 points a second of sale lateness) and a third party on the sale's path. Prototype built and tested.
4. **What to do:** nothing before the first live stage. Then: the sale's fee to 0.00005 if its first 10 sales landed with
   no re-broadcast; let #272 decide the buy's fee; adopt the in-sale close (small, tidy). Keep Jupiter until the stage
   shows a landing or latency problem the direct path would fix.

VERIFIED = measured here (public RPC, read-only, nothing signed or sent) or read from a primary source (the program's
IDL, its SDK, live transactions). REPORTED = taken from a vendor or an earlier doc. Points are points of a 0.05 SOL
stake (1 point = 0.0005 SOL). Mechanism data only (fees, compute, accounts, timings, single trades' amounts); no
BOOST-rule outcome was computed or seen: nothing for research/EXPOSURE_LOG.md.

## 1. The round trip, piece by piece (0.05 SOL, today's defaults: `router: build`, 0.0001 SOL priority fees)

| Part | Points | Verified how | Can it be cut? |
|---|---|---|---|
| pump.fun curve fee on the buy | 1.25 | V: a live `sell_v2` paid 95 + 30 bps; the simulated buy took exactly the 1.25%-fee quote | No. The only fee-free trader is pump.fun's own whitelisted account (section 4) |
| PumpSwap fee on the sale | **1.20** (model: 1.25) | V: 10 of 10 sales on a boosted pool 283-293 s after creation paid 1.200% (lp 20 + protocol 5 + creator 95 bps; `user_quote / quote_amount` on 3) | The model's tier: at the sale the pool's market cap is above 420 SOL (the buyback's 17.6 SOL), second tier. +0.05 points on the realistic line, a correction |
| Jupiter's router fee | 0 | V: the direct build and Jupiter's route moved the same lamports and tokens | Already 0 since #86 |
| base fees, 2 trades + the close | 0.03 | V: 5,000 lamports a signature | The close merged into the sale: -0.01 (built) |
| priority fee, buy | 0.20 | setting | -> 0.00002 SOL: **-0.16** (#272's test decides) |
| priority fee, sale | 0.20 | setting | -> 0.00005 SOL: **-0.10**; 0.00005 still beats 72% of the sale window's landed trades (R: LANDING_OCT26) |
| token-account rent 0.00151384 SOL | 0 (refunded) | V Oct 26; the in-sale close returns it in the same transaction | - |
| wrapped-SOL account rent | 0 | V: created and closed inside both the Jupiter route and the direct sale | - |
| our price impact (curve ~0.08, pool ~0.06) | ~0.14 | model (cost model, pool ~100 SOL) | Size only |
| volume accumulator, first trade of the wallet | one-time 0.00135 SOL | V Oct 26 (fork) | one-time; `track_volume: false` untested |
| **fees in all** | **~3.1** | | **cuttable: ~0.27 (fees), 0.05 (model)** |
| sale latency (prices ~2 s late) | ~1.5 | R: cost audit #268, ~1.2 points a second | the poll (2 s, RPC budget), the route call (~0.1-0.4), the simulation (~0.05-0.1 here) |

The fixed network costs fall with size: 0.44 points at 0.05 SOL, 0.22 at 0.1 SOL (a sizing decision, not a saving).

## 2. On-chain, Nov 8 (public RPC, ~110 calls at 0.3 a second; scripts in the scratch folder, outputs in the fixture)

**The sale window.** Boosted pool `AAWhs6…` (coin `H52uyr…`, created 04:57:45 UTC): 4,254 transactions in its first 5
minutes (~14 a second). 20 landed transactions sampled at 283-293 s: 19 are bots' direct `buy_exact_quote_in` /
`sell` of 0.002-0.005 SOL, priority fee 0, compute limit 500k, 92-111k units used; one 0.055 SOL buy through a
trading app (`buy_v2`, 313k units, 0.0004 SOL priority fee, no tip). The pool held ~130 SOL (an "instant" coin: its
whole curve was bought in 2 blocks, 8 curve signatures in all). **All 4 boosted coins in a 20-minute window were
instant** (8-9 curve signatures each; the Nov 6 census had 54%). The organic coin for the curve side had to come from
pump.fun's Global account's latest trades.

**The curve.** Coin `DibJB8…` on its curve at 05:20 UTC: 53 trades in 120 s, 19 of the 20 sampled by one wallet
through a wrapper program, each with **fee 0 and creator fee 0** in its TradeEvent, 21,000 lamports of priority fee,
116-128k units; the one ordinary trade (an app's `sell_v2`) paid 95 + 30 bps, 4,000 lamports plus a 10,000-lamport
Helius tip, 104k units. The fee-free wallet is `BwWK17…` = pump.fun's `Global.whitelist_pda` (section 4).

**Jupiter's /build from here** (keyless): 8 calls on an old coin 65-332 ms (median 85), 6 on a coin graduated 25
minutes earlier 45-151 ms (median 50), both legs routed through PumpSwap; inside the probe, with a fresh connection
each time, 148-386 ms. Public RPC: getMultipleAccounts 117-250 ms, getLatestBlockhash 40-60, simulateTransaction
37-78. (Ashburn; the home PC's numbers are the order_attempts table's job.)

## 3. The prototype: pump.fun's own instructions (memebot/execution/pump_direct.py, research/direct_swap_probe.py)

Built from @pump-fun/pump-sdk 4.3.1 (unchanged since Oct 22) and its own builders' remaining accounts, checked against
live transactions, then simulated on live state as funded wallets that are not ours (sigVerify off; nothing signed or
sent; no key). Every message passes `route_build.check_route`, the same fail-closed guard the Jupiter routes pass.

| Leg (simulated as another wallet) | Direct | Jupiter's route | Same fill? |
|---|---|---|---|
| curve buy, 0.05 SOL, `buy_exact_sol_in` (native SOL, no wrapping) | OK, **86,281 CU**, 821 bytes, 20 accounts | OK, 91,558 CU, 705 bytes (lookup table), 21 accounts, 4 setup + 1 cleanup instruction | yes: -0.051619 SOL, +2,740,623,440,702 raw tokens, both |
| PumpSwap sale, a 0.05 SOL-sized slice, `sell` | OK, **87,991 CU**, 992 bytes, 25 accounts | OK, 71,086 CU, 734 bytes, 21 accounts | yes: +0.002393 SOL, -125,000,000,000 raw, both |
| PumpSwap sale of the whole balance + close of the token account in the same transaction | OK, 89,457 CU, 6 instructions | (Jupiter can't: a separate 5,440-lamport transaction, Ideas #273) | the rent came back inside the sale |

What the simulation taught (VERIFIED, all on Nov 8):
- The curve's `fee_recipient` must be `Global.reserved_fee_recipient` (`GesfTA…`, what pump.fun's app and the live
  wrapper name). The legacy `fee_recipient` field and the SDK's static `fee_recipients[7]` list are refused:
  `NotAuthorized` (6000, `fee_recipient.rs:19`). A builder must read Global, not hard-code the SDK's list.
- The trades carry remaining accounts the IDL doesn't list: the curve buy `bonding-curve-v2` + a buyback vault; the
  PumpSwap sale `pool-v2` (when the pool has a coin creator) + a buyback vault and its wSOL account. The eight buyback
  vaults are fee-program PDAs `["buyback-vault", i]` and equal `Global.buyback_fee_recipients`.
- The curve quote `tokens_for_sol` matches the program (the simulated fill: 1 part in 10^7).
- My curve math (`v_tok - k / (v_sol + net)`) is the IDL's; the pool quote in the probe uses the real vaults only and
  is far below the fill (the pool prices on its virtual SOL too): a floor for the simulation, not a quote for the bot,
  which has `PoolPriceWatcher` for that.

**Verdict on direct instructions: no money saved; a latency and dependency gain only.** Saves Jupiter's call (~0.1-0.4
points of sale lateness at ~1.2 points a second), Jupiter's keyless 0.5-requests-a-second limit and its outages;
costs the layout risk Jupiter absorbs today (four silent redeploys since Oct 2, and the fee-recipient rule above
already differs from the SDK's own default). Effort to put it on the live path: M (a quote from the bot's own pool and
curve reads, the attempt notes, a `router: direct` setting, the fixture tests re-recorded after each redeploy). Not
worth it before the first live stage shows where the sale's seconds go.

## 4. Side findings (mechanism)

- **pump.fun's whitelisted account trades fee-free.** `Global.whitelist_pda = BwWK17…`; its 19 trades on one curve in
  two minutes paid 0 fee (every other trade 95 + 30 bps). It is pump.fun's own (set by the program's authority), so
  it is volume on the curves that pays nobody and is not a trader. Nothing for us to use; worth knowing when reading
  curve volume.
- **A live curve with virtual SOL 19.2 while its `initial_virtual_quote` says 30 and it had sold only 4.5M tokens.**
  The bot's `decode_curve` skips it as non-standard (K ratio 0.64), so it can't trade it; the direct builder works on
  it anyway. One coin, cause unknown (`set_virtual_quote_reserves` exists in the IDL).
- **Priority fees in the sale window:** the bots that make 95% of the transactions pay 0; the one trade of our size paid
  0.0004 SOL. Our 0.0001 (0.0003 on an urgent sale) is unchanged from LANDING_OCT26's read.
- **Jupiter routes an older coin away from PumpSwap** (Hadron / Kipseli / Raydium CLMM / GoonFi / Meteora on PAID): for
  a coin 25 minutes after graduation it picked PumpSwap on all 6 calls. The guard and the simulation cover the odd
  route either way.

## 5. What was built

- `memebot/execution/pump_direct.py` (new, not on the live path): account decoders (Global's recipients and whitelist,
  GlobalConfig's recipients, BondingCurve, Pool), `curve_buy_ix` (`buy` / `buy_exact_sol_in`), `pool_sell_ix` (`sell`),
  `buy_transaction` / `sell_transaction` (budget, token accounts, the trade, the closes), each checked by `check_route`.
- `research/direct_swap_probe.py`: live-state simulation of both legs beside Jupiter's route, as a chosen funded wallet
  (several candidates allowed), with `--save-fixture`.
- `tests/test_pump_direct.py` (15 tests) on `tests/fixtures/pump_direct_nov08.json`: the derivations reproduce the live
  `buy` (16 IDL accounts + the vault) and the live `sell` (all 24 accounts, flags and data) exactly; the builders
  rebuild the simulated messages byte for byte; the guard refuses a close to another wallet and limits outside the
  order's; the recorded fee tier; the recorded direct-vs-Jupiter fills agree to the lamport.
- No change to memebot/engine.py, cli.py, config.py, the cost model or the fingerprint. The 1.20% tier and the in-sale
  close are proposals for the owner.

## 6. Limits

- One pool and one curve sampled, 20 transactions each, one evening; the fee tier read on 10 sales of one pool (and the
  cost audit's "5 + 95 + 20" pattern of Oct 8 agrees). Timings from a US server, not the home PC.
- The simulations ran as other wallets' funded accounts; a real wallet's first trade also pays the one-time volume
  accumulator. `buy` (tokens-out) and `track_volume: true` variants were not simulated (the budget went to the sale).
- The 1.20% tier is one pool's, and that pool was an "instant" farmed coin holding ~130 SOL (a higher market cap).
  research/PAPER_REALISM_NOV08.md read 41 sales of our size on 5 real-climb BOOST coins: median 1.250%, 5 of 41 at
  1.20% (mean 1.232%). For the coins the rule trades, the model's 1.25% is the right default; no correction (merge
  note, Nov 9).
- Nothing here measures landing: whether the sale's fee can drop is the first live stage's question (LANDING_OCT26).
