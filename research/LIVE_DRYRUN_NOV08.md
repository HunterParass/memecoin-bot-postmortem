# The real-money path, dry-run on today's chain (Nov 8-9, 2026)

## In plain English

1. The live path still works after pump.fun's Nov 4 buyback change: the bot's own code built BOOST buys and sales
   for coins on today's chain, and the node's simulation ran them to the end. Nothing was signed with a funded
   key, nothing was sent.
2. Score (after the fix in point 3): 11 of 18 passes reached the point of sending; 5 of the 7 others failed because
   the real wallet we simulated as traded while the check ran (a test artifact), 1 because our reference price was
   minutes old (same), and 1 sale simulation paid 0.0005 SOL (0.9%) less than its floor, unexplained. Buys 8 of
   11 (6 on PumpSwap pools, 2 on curves), sales 3 of 7 (2 on PumpSwap, one of them mid-buyback, 1 on a curve). No
   program error, no layout error, no refused route.
3. One real bug found and fixed: a spam-token airdrop (very common on Solana) would have made the bot refuse EVERY
   trade, buys and sales, until someone noticed. Fixed in the guard, with tests.
4. One tool broken since Oct 30 fixed: `memebot live-check --swap` (a required box before real money) needed
   pump.fun's web API to pick coins and wallets; it now reads them from the chain.
5. pump.fun's programs: no redeploy since Oct 19 (same slots, same upgrade authority), PumpSwap's config unchanged
   (boost on, 17.58 SOL a pool, the same agent). The Nov 4 change was the agent's timing only.
6. What to do: `memebot update` to this code, then run `memebot live-check --swap` at home once (fast RPC). Keep the
   rest of research/LIVE_PATH_OCT26.md's go-live steps as they are.

Everything below is VERIFIED on the public RPC and Jupiter's /build between Nov 8 05:10 and Nov 9 ~16:20 UTC unless
marked REPORTED. Script: research/live_dryrun.py (results in research/live_dryrun_nov08.json); tests:
tests/test_live_dryrun_nov08.py.

## What was run

- **The bot's own executor, stopped at the send.** `DryRunExecutor` is `LiveExecutor` with `_send_and_measure`
  replaced by a record. Everything before it ran as in a real trade: the balance checks, Jupiter's fee-free `/build`
  (the bot's `router: build`), `assemble` + `check_route` (the instruction guard), the price floor against our own
  on-chain price (the curve's or the pool's, read by the bot's decoders), `_check_built`'s `simulateTransaction`
  (sigVerify off, replaceRecentBlockhash on, our wallet and token accounts watched), `_judge_built` and `token_guard`,
  the stale-route rebuild and `compute_limit`. Orders as the engine sends them: a 0.05 SOL BOOST buy with 8%
  slippage and a 0.0001 SOL priority fee; the BOOST sale with 10% slippage on PumpSwap, 15% on the curve.
- **Whose wallet.** An empty throwaway key can't pass the executor's balance check, and the node refuses to simulate
  a fee payer that doesn't exist (`AccountNotFound`), so each "watch" pass simulates as a real wallet that just traded
  the coin (sigVerify off lets the node run it as if that wallet signed). The wallet is never asked for anything and
  nothing is signed. A wallet that trades while the order runs garbles the simulation's baseline; the script reads the
  wallet's SOL and token balances before and after each order and marks such a pass "the taker moved".
- **A throwaway key too.** One buy a venue was built for a fresh, empty keypair, SIGNED with it
  (`Wallet.sign_message`) and simulated with signatures verified: the node answered `AccountNotFound` (the empty
  payer) and, with one byte of the signature flipped, `SignatureFailure`. So the bot's signing produces a signature
  the node accepts; the only thing missing was SOL. 3 of 3.
- **Coins from the chain only** (pump.fun's web APIs are blocked here): PumpSwap pools from the boost authority's
  latest buys (pools in their first minutes; one had 0.99 SOL left in its boost vault, one 5.2 SOL, i.e. ~310 s and
  ~230 s after migration; another 14.4 SOL, ~60 s), curves from the bot's own `CurveFeed` websocket the moment one
  was written to at 85-97% (271 curves seen over the runs' ~75 min of listening; 3 crossed the band while a round was
  free, 1 of them graduated before its round began). Four runs: Nov 8 05:25 and 05:38, Nov 9 15:48 and 16:10 UTC.
- **Rate:** the public RPC at 0.3 requests a second (shared), Jupiter keyless at 0.5. Each order took ~20-23 s here,
  almost all of it the RPC's rate limit; at home (Helius) the same path took ~2-3 s on Oct 26.

## Results

| Venue | Leg | Passes | Reached the send | Failed, the simulated wallet traded meanwhile | Failed, other |
|---|---|---|---|---|---|
| PumpSwap pool (6 coins, 3 of them with the buyback still running) | buy | 9 | 6 | 2 | 1: our reference price was ~2 min old on a moving pool, so the floor refused the route unsent (the executor doing its job on a stale input; at home the price is seconds old) |
| PumpSwap pool | sale | 4 | 2 (one with 14.4 SOL left in the boost vault, i.e. inside the buyback) | 1 (ExceededSlippage 6001: the holder had sold out) + 1 (the holder's balances changed between reads) | 1: paid +0.04703 SOL against a floor of 0.04744 (min out 0.04764 less fees), 0.0005 SOL short, unexplained (below) |
| Curve, 85-97% (2 coins) | buy | 2 | 2 | 0 | 0 |
| Curve | sale | 2 | 1 | 1 (the holder sold out before the executor's balance read: "no token balance") | 0 |
| Throwaway key, signed, sigVerify on | buy | 5 | - | - | 5 x `AccountNotFound` (the empty payer), 5 x `SignatureFailure` with a flipped byte: the signatures verify |

Before the guard fix (the smoke run): 2 passes, 2 refused on the spam-airdrop bug below.

- **Compute units** (the simulation's `unitsConsumed`): PumpSwap buy 77.7k-94.4k (94k when the buy also creates the
  token account), PumpSwap sale 72.4k-80.1k, curve buy 84.5k-86.8k, curve sale 76.9k. The bot then asks for units
  x 1.3 + 10k (110k-133k), under the configured 300k. Oct 26's fork numbers were 93-102k a buy, 66-101k a sale: the
  same range.
- **Instructions seen** (the simulation's logs): Jupiter `RouteV2` calling PumpSwap `BuyExactQuoteInV2` / `SellV2`
  (pools) and the curve program's `BuyExactQuoteInV3` / `SellV3` (curves), plus a `TransferChecked` (the fee) and, on
  a first buy, the token account's creation (`GetAccountDataSize`, `InitializeImmutableOwner`, `InitializeAccount3`).
  Programs: ComputeBudget, ATA, Token, Token-2022, System, Jupiter v6, PumpSwap `pAMM…`, the curve `6EF8…`. The route
  guard accepted every route; `assemble` found no unexpected program. These are the instruction versions the Oct 26
  check said pump.fun's own app uses (v3 on the curve, v2 on PumpSwap); Jupiter calls them from inside its program, so
  the guard sees `route_v2` and the simulation sees the rest, as designed.
- **One curve-stage buy went through PumpSwap, not the curve.** Of the two coins taken at 85-97%, MARS (87.9% at
  the read, its curve not complete) was routed by Jupiter to a PumpSwap pool of the same mint (a user-made pool: the
  canonical one can't exist before migration); the other (9Rri, 85.9%) ran the curve program. MARS's simulation
  delivered 8.7% more tokens than the route's minimum and 28% more than our curve price said; the guard allows
  PumpSwap trades of the order's own coin, so the bot would have taken it. Not a bug, a thing to know: a live buy on
  "the curve" may fill in a side pool, at whatever that pool's depth is; the price floor (our curve price, less
  slippage and 10%) and the simulation still bound it.
- **The stale-route rebuild ran on every pass that reached the send** (`builds: 2`): at 0.3 requests a second the
  checks take ~20 s and a route older than 10 s is built again before signing, as designed. At home it is one build.
- **Account layouts** on 13 coins: BondingCurve 166 bytes (owner `6EF8…`), Pool 301 bytes (owner `pAMM…`), boost vault
  165 (a wrapped-SOL token account), mints 384-411 bytes (Token-2022 with metadata), GlobalConfig 949. All as the Oct
  26 tests assume; the decoders priced every pool and curve.
- **BOOST on the pools:** virtual quote + kept fees = 17.5845 SOL on 10 of 11 pools (fresh ones 17.0-17.58 virtual
  with 0.0-0.6 SOL of fees kept). One pool read 29.85 SOL (27.79 virtual + 2.06 kept fees): more than one BOOST's
  worth. One coin, mechanism only; the buyback monitor's `boost_sol` band would flag it if it spread.

## Failures, every one

| Run, coin | Leg | What the executor said | Why |
|---|---|---|---|
| smoke, 9Nkh | buy, sale | "the transaction gives someone else a hold on our token account … (owner/delegate/close)" | the spam-airdrop bug (fixed; bug 1) |
| 1, 5cxh | sale | "simulated sell pays -0.00165 SOL, the route promised at least 0.00211" | the holder sold 84% of its bag between my read and the executor's; its SOL moved too (balance change seen: in_raw 2.1B vs 13.0B read) |
| 1, 4Z2U | buy | "takes 4,348,968,568 tokens from our account 6nBY… (the order allows 0)" | the buyer's OTHER coin's balance fell between `_held()` and the simulation: it traded meanwhile |
| 2, DKb2 (1st) | buy | "closes our token account DUZ5… holding 3,926,102,560 tokens (the order allows 50,000,000)" | the buyer held 3.9 wrapped SOL; the route's cleanup unwraps all of it (bug 3). Also moved. Retried with another wallet: reached the send |
| 2, MARS | sale | "no token balance" | the holder sold out between the taker search and the order |
| 3, 4Cz | buy | "jupiter build: minimum out 100,006,765,254 under our own price floor 110,508,141,019 (the route's quote 108,703,005,710)" | the reference price was read ~2 min earlier on a pool 230 s after migration; the route's price was ~24% above it. The floor (price less slippage less 10%) refused the buy unsent, as it should on a stale price. The script now re-reads the price just before each order |
| 3, 4Cz | sale | "simulated sell pays +0.04703 SOL, the route promised at least 0.04764" | 108.7M tokens sold; the simulation delivered less to the wallet than the route's minimum less fees by ~0.0005 SOL (0.9%). The wallet's balances were the same before and after, the on-chain minimum must have held (no error), and the route had no fee or tip. Not reproduced: the three other PumpSwap sales paid their floor. Unexplained; see "what to watch" |
| 3, 5pD3 | sale | "simulated transaction fails: InstructionError [3, Custom 6001]" | PumpSwap's slippage error: the holder (taken without the quiet check) had sold while the order ran |

The seconds a pass took here (17-23 s) are the public RPC's rate limit, not the path.

## Bugs found in the live path

1. **FIXED. A spam airdrop blocks every trade.** `token_guard` required every other token account of ours to have no
   delegate and no close authority after the simulated transaction. Spam airdrops (frozen tokens sent to active
   wallets by the thousand) arrive with the spammer's close authority already set (seen on the first wallet tried:
   `Fqx6…`'s airdrop, frozen, 1,000,000 tokens). One such account in the live wallet and the guard would have refused
   every buy and every sale ("gives someone else a hold on our token account"), fail-closed: a held coin's BOOST sale
   would retry every 10 s and never go out. The fork rehearsal (Oct 26) used a fresh wallet, so it never saw one. Fix
   (memebot/execution/accounts.py, live.py, route_build.py): `_held()` records each account's (delegate, close
   authority) as read before the order; the guard refuses a CHANGE to them (or to the owner), not what was already
   there. Tests: tests/test_live_dryrun_nov08.py (the airdrop passes, a new delegate / changed close authority / changed
   owner / taken tokens still refuse). Before the fix the dry run's first two watch passes failed on exactly this.
2. **FIXED. `memebot live-check --swap` (and `swap-check`) can't run at home since Oct 30.** It picked its coins from
   pump.fun's board and its wallets from swap-api's trades; both are Cloudflare-blocked at home, so it printed "no
   coins" and, with `--mint`, "no wallet to simulate it with" for the buy. The go-live checklist's required box could
   never tick. Fix: memebot/data/chain_takers.py (coins from the boost authority's latest buys and the pump.fun
   program's latest trades, wallets from the venue's latest landed transactions, in swap-api's row shape) and two
   small fallbacks in cli.py. Unit-tested; not run end to end here (it needs `Secrets.from_env`, and this container has
   no .env).
3. **DESCRIBED, not fixed. Wrapped SOL in the wallet blocks buys.** A wallet holding wrapped SOL (a wSOL token
   account with a balance) fails every /build buy: Jupiter's cleanup closes the wSOL account, returning all of it to
   the wallet, and the guard reads the close as the order taking more than its amount ("closes our token account …
   holding 3,926,102,560 tokens (the order allows 50,000,000)"). Seen once, on a trader's wallet. The bot's wallet
   never holds wSOL (its routes wrap and unwrap in one transaction), so only a deposit of wSOL would trigger it.
   Proposed fix: the guard may let the order's own wSOL accounts close whatever they held, because `check_route`
   already requires every CloseAccount destination to be our wallet and bounds the swap's input; not changed here
   because nothing forces it yet. Workaround if it ever happens: unwrap (close the wSOL account) by hand.
4. **Not a bug: a route that is checked slowly is rebuilt.** With the public RPC at 0.3 requests a second every
   pass hit the 10 s freshness limit and rebuilt once. The home PC's RPC is ~10x faster; the Oct 26 rehearsal built
   once.
5. **To watch, not understood: one PumpSwap sale simulation paid 0.9% under its floor** (4Cz above). If a real sale
   hits this, the executor refuses it unsent and the BOOST sale retries 10 s later (~1.2 points of the stake a second
   late, Ideas #268). The home `swap-check` on a fresh pool will show whether it recurs; if it does, the judge's sale
   margin (`min_out - fee - 0.0001 SOL`) is the line to look at, with the simulation's logs.

## pump.fun's programs and configs (Nov 8 05:12 UTC, slot 466,793,590; again Nov 9 ~15:48)

| What | Read | Oct 26 | Verdict |
|---|---|---|---|
| Curve `6EF8…F6P`: ProgramData `B5Mv…2BQu`, last deploy slot | 458,921,440, upgrade authority `7gZu…jFr8` | same | no redeploy |
| PumpSwap `pAMM…XEA`: ProgramData `6naE…ynVJc` | 458,921,517, authority `7gZu…jFr8` | same | no redeploy |
| Fees `pfee…jVZ`: ProgramData `75Uu…QLRw` | 456,132,171, authority `7gZu…jFr8` | same | no redeploy |
| `read_program_slots` (the bot's hourly watch) | the three slots above | same | the watch reads the right bytes |
| PumpSwap GlobalConfig `ADyA…JKqw` | 949 bytes; lp 20 / protocol 5 / creator 5 bps; buyback 5,000 bps; boost_enabled 1; boost authority `HTVZ…2S5r`; admin `FFWt…rrhF`; disable_flags 0 | same | unchanged |
| Curve Global `4wTV…xnjf` | 1,088 bytes; initial 1.073B tokens x 30 SOL, 793.1M real, supply 1B, fee 95 bps; authority `FFWt…rrhF` | same | unchanged |
| SDKs on npm (REPORTED from the registry's version list) | @pump-fun/pump-sdk latest 4.3.1 (Oct 22), pump-swap-sdk 2.2.0 (Oct 19); nothing newer | checked to 4.3.1 / 2.2.0 | no new IDL |

So the Nov 4 buyback change (the agent's buys every ~11.3 s, last ~327 s) was a change in the agent's behaviour, not
in the programs the bot trades through.

## What the owner should run at home (in this order, ~10 min)

1. `memebot update` to this code; `python -m pytest -q -p no:cacheprovider tests/test_live_dryrun_nov08.py
   tests/test_live_path_oct26.py`.
2. `memebot live-check --swap` (or `memebot swap-check`): with the fallback it picks a curve coin and a fresh pool from
   the chain and finds wallets from their latest trades. Both legs must say "would land".
3. Nothing else changes: the Oct 26 doc's steps 5-6 (the fork rehearsals, then LIVE_READINESS) stand.

## Blinding

Mechanism data only: account sizes, instruction names, compute units, a single 0.05 SOL trade's price impact, boost
amounts, timings. No coin's buy-and-sell result was computed; coins were not followed after the simulation. One coin
(9Rri) happened to be taken on its curve (run 3) and again in its pool ~10 minutes later (run 4); the two quotes were
not compared, and the quote amounts are stripped from research/live_dryrun_nov08.json (it keeps the verdicts,
errors, units, instructions, programs, price impact and the wallets simulated as). Two price moves noticed in
passing (a fresh pool's quote changing between two attempts) are not reported as numbers.

## What I'd build next

- The fork `lifecycle` rehearsal at home (buy at 85-97%, hold through graduation, sell into the buyback at 294-306 s),
  which no container can run: it is the one leg this dry run couldn't cover end to end (the sale 5 minutes after a
  buy, by the same wallet).
- A daily `swap-check` on the home PC (Ideas #236 built it as `live-check --swap`; with the chain fallback it works
  again), logged, so a silent redeploy that breaks the route shows the same day.
- The wSOL exemption in the guard (bug 3), with a test, before the first live week.
