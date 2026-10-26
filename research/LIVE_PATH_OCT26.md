# The real-money path after pump.fun's Oct 19 redeploy (checked Oct 26, 2026, 02:55-03:50 UTC)

**Verdict: the live path still works.** The Oct 19 redeploy of the curve and PumpSwap programs (slots 458921440 and
458921517, no announcement; research/PUMPFUN_WATCH_OCT26.md) changed no account layout, no instruction and no program
id the bot relies on. The only change the SDKs carry is one field, `quote_transfer_fee` (u64), appended to the trade
events, which the bot doesn't decode and the research decoders read past. Every assumption below was checked against
today's chain, today's Jupiter routes and a rehearsal on a mainnet fork. Nothing in the bot's code needed a fix;
the checks are now a test on recorded real data (tests/test_live_path_oct26.py, fixtures under tests/fixtures/
*_oct26.json). What the owner must run at home before any live trade is at the end.

## How it was checked

- **IDLs:** @pump-fun/pump-sdk 4.1.0 (Oct 13) vs 4.2.0 (Oct 19) vs 4.3.1 (Oct 22), @pump-fun/pump-swap-sdk 2.1.0 vs
  2.2.0 (Oct 19), from registry.npmjs.org. 4.1.0 -> 4.2.0: `TradeEvent` (curve) and `BuyEvent`, `SellEvent`,
  `DepositEvent`, `WithdrawEvent` (PumpSwap) gain a trailing `quote_transfer_fee: u64`; one error code each; every
  account, instruction and discriminator identical. 4.2.0 -> 4.3.1: no IDL change. The fee program's IDL: no change.
- **On-chain (public RPC, read-only, under 2 requests a second):** the three program accounts and their ProgramData
  headers; PumpSwap's GlobalConfig; the curve's Global; six curves created in the last minutes and their mints; the
  canonical pools of a coin graduated Sep 15 (PAID) and of coins graduated today; two migration transactions, three
  buyback buys by the boost authority, three curve trades, three Jupiter-routed trades, all after Oct 19.
- **Jupiter:** `/swap/v2/build` (keyless) on Oct 26 for a curve coin and for PAID, buy and sell, through
  `route_build.assemble` (the signing guard).
- **Rehearsal:** research/live_rehearsal.py's `pool` and `curve` round trips on the fork (research/fork_rpc.py:
  LiteSVM running the real deployed programs on accounts copied from mainnet, a throwaway wallet funded only in the
  fork, nothing sent to mainnet). pump.fun's web APIs answer 403 from this container, so the coin was passed in
  instead of picked from pump.fun's list; `lifecycle` (hours, needs those APIs) is for the home PC.

## Inventory: what the bot assumes about pump.fun's programs, and whether it holds today

| # | Assumption | Where | Verdict | Evidence (Oct 26) |
|---|---|---|---|---|
| 1 | Program ids: curve `6EF8…F6P`, PumpSwap `pAMM…XEA`, fees `pfee…jVZ` | constants.py, data/pumpswap_config.py | HOLDS | Upgrade authority `7gZu…jFr8` on all three; ProgramData slots 458921440 / 458921517 / 456132171, nothing newer at slot 461,503,579 |
| 2 | Program-slot watch: ProgramData tag 3, the slot at byte 4 | pumpswap_config.read_program_slots, engine.program_watch_once | HOLDS | Reads exactly the Oct 19 (and Oct 12) slots. Whether the home PC alerted on Oct 19: UNVERIFIABLE from here |
| 3 | PumpSwap GlobalConfig: 949 bytes, lp 40, protocol 48, creator 313, buyback 899, boost_enabled 939 | pumpswap_config.decode_config | HOLDS | IDL 2.2.0 identical; live: 20 / 5 / 5 bps, buyback 5,000 bps, boost on; boost_authority at 907 = `HTVZ…S5r` |
| 4 | BondingCurve: reserves at 8-48, complete 48, creator 49, Mayhem flag 81, quote mint 83, creator fee 115 | pool_price.decode_curve, live_rehearsal.curve_state | HOLDS | IDL 166 bytes, unchanged since 4.1.0 (fields after 115: can_edit 123, holder_reward 124, creator_fee 125, protocol_fees 133, depth 141, initial_virtual_quote 142, post_complete_* 150/158); 6/6 live curves are 166 bytes; standard ones decode (K ratio 1.000); a PUMP-quoted and a Mayhem curve return None, as designed |
| 5 | The standard curve: 30 SOL x 1.073B tokens, 793.1M real; 1.25% = 95 + 30 bps | constants, strategy/boost.standard_curve, risk/costs | HOLDS | The Global account's initial reserves; TradeEvents of today's trades: fee 95 bps, creator 30 bps |
| 6 | Graduation = `complete`; the reserves then read zero | engine._confirm_graduation, PoolPriceWatcher.curve_prices | HOLDS | PAID and today's graduates: complete, v_sol 0 |
| 7 | The canonical pool: index 0 by the pool-authority PDA, SOL quote | pool_price.canonical_pool | HOLDS | 2/2 migrations (`migrate`, account 9), today's new pools; 2/3 buyback pools, the third is USDC-quoted (BOOST runs on USDC and PUMP coins too; the bot trades SOL-quoted coins only) |
| 8 | Pool: virtual_quote_reserves (i128) at 245, protocol/creator fees at 271/279 | pool_price.pool_virtual_quote_sol, pool_kept_fees_sol | HOLDS | IDL 287 bytes, identical. Live pools are **301 bytes** (287 plus 14 zero bytes, `extend_account`); both readers check `len >=`. PAID: virtual + kept fees = 17.588 SOL |
| 9 | The pool's vaults are its associated token accounts (coin: Token-2022 or SPL; SOL: SPL) | PoolPriceWatcher._discover | HOLDS | The pool's vault fields equal `derive_ata`; the watcher priced PAID and today's graduates |
| 10 | POOL_BOOST_SOL 17.585 a pool | pool_price, engine (the "pools stop carrying it" note) | HOLDS (SOL coins) | PAID 17.588; the watch doc: 17.5845 on today's coins. A Mayhem coin that graduated today carried no BOOST and no buyback buy in its first 40 transactions: the bot skips Mayhem (`skip_mayhem: true`) |
| 11 | The agent's buy: the supply falls and the pool's tokens fall by at least half of it | engine (#263), the 294-306 s sale | HOLDS | `boost_buy_and_burn` by `HTVZ…`: wrapped SOL into the pool's quote vault, a Token-2022 Burn straight out of the pool's base vault (supply and pool fall by the same amount). 59 of 60 recent buys landed; one failed with 6004 ExceededSlippage |
| 12 | Mints: Token-2022, only metadataPointer + tokenMetadata, authorities revoked, 6 decimals | pool_price.mint_problem, live._sell's decimals check | HOLDS | 8/8 mints read |
| 13 | Token-account rent 0.00151384 SOL (170 bytes), refunded at the close | constants.TOKEN_ACCOUNT_RENT_SOL, live.fill_from_tx | HOLDS | getMinimumBalanceForRentExemption(170) = 1,513,840 lamports; the fork's buy paid it and the close returned it |
| 14 | A first buy may cost up to 0.006 SOL in new accounts (token account + volume accumulator) | live._judge_built | HOLDS | UserVolumeAccumulator 106 bytes: the fork's first PumpSwap buy paid 0.00135 SOL for it plus 0.00151 for the token account (0.0029 < 0.006). It is one-time per wallet and program, and the book counts it as a fee of that buy |
| 15 | Jupiter /build: route_v2 / shared_accounts_route_v2 (amounts at byte 8 / 9, u16 slippage and fee, no positive slippage), the authority/source/destination positions | route_build.JUP_* | HOLDS | 4/4 routes of Oct 26 pass the guard; the on-chain limits are read (max_in - 1 is refused); fixture jupiter_build_oct26.json |
| 16 | Pool trades a route may call directly: buy / sell / buy_exact_sol_in / buy_exact_quote_in, their argument order | route_build.POOL_TRADES, POOL_BUYS, _check_swap | HOLDS (fail-closed) | Argument order matches the IDL. pump.fun's v2/v3 instructions (buy_v3, buy_exact_quote_in_v2/v3, sell_v3; PumpSwap buy_v2, sell_v2) exist since Oct 8 and are what today's curve trades use; Jupiter calls pump.fun from inside its own program, so the guard never sees them, and a route carrying one directly is refused, never misread |
| 17 | A fill is read from the landed record: version 0/1, accountKeys + loadedAddresses, token balances by owner and mint | live.fill_from_tx, _complete | HOLDS | A Jupiter-routed buy of a coin graduated today: tokens in, SOL out, decimals 6, the fee; version-1 records come back |
| 18 | simulateTransaction with sigVerify off and replaceRecentBlockhash, watched accounts | data/solana_rpc, live._check_built | HOLDS | The fork answers the same surface; both legs simulated and landed |
| 19 | Research event decoders (TradeEvent fields to 258 + ix_name, mayhem/cashback after; SellEvent 344 / 360 / 376 / 392 / 409) | research/cost_audit_study.py, margin_study.py | HOLDS | Append-only change; today's events decode; the trailing quote_transfer_fee is 0 on SOL coins |
| 20 | Token-2022 transfer fees on quote mints | - | HOLDS by construction | The bot trades SOL-quoted coins only (sol_quoted, decode_curve, canonical_pool); SOL has no transfer fee; a coin mint with transferFeeConfig is refused by mint_problem |
| 21 | PumpPortal's transaction builder and feed | data/pumpportal.py, live._pumpportal_trade | N/A | `router: auto` is refused for real money (UNCHECKED_ROUTER); not checked against today's feed |
| 22 | pump.fun's web APIs: the graduating board, `/coins-v2/{mint}` boost_mode, swap-api trades and candles | data/pumpfun.py, engine.boost_mode_once, the scanner | UNVERIFIABLE here | 403 (Cloudflare) from this container; `memebot net-check` at home decides |
| 23 | The buyback's rhythm (first buy 2-7 s after the boost starts, one every ~12 s, 28-30 buys) | strategy timing (unchanged) | HOLDS per the watch doc | Not re-measured here (today's new pools trade at ~60 transactions a second, paging to their creation costs too many public-RPC calls) |
| 24 | - | informational | - | A graduation now lands as `migrate_v2` then `migrate` in the same slot; the pool exists the moment the curve completes. `PoolPriceWatcher`'s null retry covers a node that lags |

## Rehearsal on the fork (research/live_rehearsal.py, router `build`, 0.05 SOL)

- **pool, PAID (graduated Sep 15):** buy OK (101,611 CU, 0.000105 SOL fee), sale OK (100,931 CU), token account
  closed, 0 tokens left. The wallet paid the stake, the fee, the token account's rent (returned at the close) and
  0.00135 SOL for the wallet's PumpSwap volume accumulator (one-time). Both legs ran PumpSwap's redeployed program
  (`pAMM…` loaded from its Oct 19 ProgramData). Round trip -5.4% of the stake, of which 2.5% venue fees and 2.7% that
  one-time account; the cost model's 4.06% doesn't count the latter.
- **pool, an older coin (BTC, graduated Sep 13):** Jupiter routed it through Meteora DLMM, not PumpSwap; the guard,
  the simulation and the landing all fine (-1.0% round trip): the live path handles whatever pool Jupiter picks.
- **curve (a standard SOL curve mid-way, not graduated):** buy OK (93,305 CU, 0.000105 SOL fee), sale OK (66,427
  CU), token account closed, 0 tokens left, both legs on the curve program's Oct 19 code (`6EF8…` loaded from its
  ProgramData). The same one-time 0.00135 SOL volume accumulator on the first buy. Round trip -5.6% of the stake
  (venue 2.5%, that account 2.7%, impact and fees the rest) against the cost model's 5.11%, which allows 2% slippage.
- **lifecycle:** not run here (needs pump.fun's web API to find a coin at 85-97%, then hours). For the home PC.

## What changed on Oct 19, and what did not

Changed: the trade events carry one more trailing field; the SDKs handle transfer fees on Token-2022 *quote* mints
(USDC-style quote coins). Not changed: the account layouts (BondingCurve, Global, Pool, GlobalConfig, FeeConfig), the
instruction set and discriminators (the v2/v3 trades date from Oct 8), the program ids, the fee rates, the BOOST
amount, the buyback's mechanics. Since Oct 8 pump.fun's own app trades through `buy_exact_quote_in_v3` and
PumpSwap's `buy_v2`; the bot never builds those instructions itself (Jupiter's route does), and its guard refuses
them if a route ever carries one directly.

## What was fixed

Nothing in memebot/ needed a change. Added: tests/test_live_path_oct26.py (9 tests) with the recorded real data in
tests/fixtures/pump_accounts_oct26.json (program, ProgramData, GlobalConfig, Global, curve, pool and mint accounts),
pump_txs_oct26.json (a migration, a buyback buy, a curve trade with its TradeEvent, a Jupiter-routed buy) and
jupiter_build_oct26.json (today's four /build routes). They lock in the layouts and routes above; the next silent
redeploy that changes one makes them fail. No strategy, exit, sizing or certify.py input was touched.

## What the owner must run at home before any live trade (in this order)

1. Install this version and run its test: in the ClaudeBot folder, `git pull` (or the `/update <hash>` flow of
   research/SECURITY.md), then `python -m pytest -q -p no:cacheprovider tests/test_live_path_oct26.py`.
2. `memebot net-check`: pump.fun's frontend-api-v3 and swap-api must answer from home. The scanner, the boost_mode
   reads and the rehearsal's coin picking need them; from this cloud container they are behind Cloudflare.
3. Confirm the Oct 19 alert landed: the "pump.fun redeployed pump.fun curve (slot … -> 458921440), PumpSwap …" email
   or event of Oct 19 ~17:47 UTC. If it isn't there, the hourly program watch wasn't running: check
   `memebot status` and the supervisor before anything else.
4. `memebot live-check --swap` (or `memebot swap-check --mint <a curve coin> --mint <a graduated coin>`): a buy and a
   sell built and simulated on live coins without sending. Both must pass.
5. The fork rehearsal, all three modes: `python research/live_rehearsal.py pool --size 0.05`,
   `python research/live_rehearsal.py curve --size 0.05`, then `python research/live_rehearsal.py lifecycle --n 3
   --size 0.05` (buys at 85-97%, holds through the real graduation, sells into the real buyback on the fork). A
   HELIUS_API_KEY in .env spares the public RPC's rate limits (the fork copies pump.fun's 10 MB program data).
6. Only then the go-live steps of research/LIVE_READINESS.md ("How to go live"), with its first-week settings
   (`risk.max_open_positions: 1`, the smallest size), and only if `memebot report` says the readiness gate is GO.

## Residual risks

- **More silent redeploys.** Four since Oct 2 (Mayhem, fees, curve, PumpSwap). One that changes a trade's accounts
  makes Jupiter's routes fail or the guard refuse them (fail-closed): no money lost, but a held coin's BOOST sale
  could miss its window while the sale retries. The hourly slot watch is the only early sign; re-run step 5 after
  every alert.
- **The guard can't see inside Jupiter.** Which pump.fun instruction Jupiter's program calls is checked only by the
  simulation (known: research/SECURITY.md).
- **pump.fun's web APIs** are behind Cloudflare for scripts from at least one network; if home is blocked too, no
  BOOST triggers and no boost_mode reads (the watch doc's risk 1).
- **The first trade of a wallet on each program pays a one-time ~0.0013-0.0014 SOL volume-accumulator rent** (2.7% of
  a 0.05 SOL trade), booked as that trade's fee. Expected, not refundable.
- **BOOST now also runs on USDC- and PUMP-quoted coins**, which the bot doesn't trade; and a Mayhem graduate got none.
  Informational: the share of SOL-quoted, non-Mayhem graduations is what the paper data measures.
- **The buyback's last buys land at 333-355 s** (watch doc) while the bot sells at 294-306 s; the agent's buys can
  fail (1 of 60, ExceededSlippage), so the agent-timed sale may fall back to its deadline. Strategy, out of scope.
- **PumpPortal** is untested against today's feed; it stays off the real-money path.

## Outcome-data disclosure

No trading outcome (price, return) was computed for any coin that graduated on or after Oct 17. The fork round trips
used PAID (graduated Sep 15), BTC (Sep 13) and a curve coin that hasn't graduated. Today's graduates were read for
structure only (account sizes, instruction and event layouts, vault addresses, whether the pool priced); their reserves
and prices were neither printed nor kept, except inside the raw transaction fixtures, which the tests read for
structure only. The GeckoTerminal and Jupiter listings used to find coins were not read for prices.
