# Fees and rebates: what changes a BOOST round trip's cost (Nov 8)

**In plain English**
1. There is no rebate left to claim. The two things that give money back are already built and on: closing the
   token account after each sale (3.0 points of a 0.05 SOL stake, read on-chain today) and the fee-free Jupiter
   route (about 1.0 point). Together they are ~40% of what a round trip costs.
2. Cashback coins are dead: pump.fun stopped creating them on Sept 12. 0 of 60 coins that graduated in the last day
   were cashback coins. Nothing to claim, so no claiming code was built (Ideas #94 and #196 stand).
3. Holder rewards (the replacement) would pay us at most ~0.15 points on the ~1 coin in 5 that has them (7 of the 32
   non-Mayhem graduations), and probably nothing: pump.fun pays holders itself, reportedly only above $20 held, a few
   times an hour. Our stake is ~$8 for 5 min. Expected: ~0.03 points.
4. pump.fun's app rewards (0.45% app fee given back as referral rewards, 10% off with a code) are for people who
   trade in the app. The bot calls the programs directly, pays no app fee, and so has nothing to get back. PUMP
   token: no trader discount exists. Jupiter: no rebate exists.
5. The fee numbers in the cost model are right: the curve's 1.25% (0.30 creator + 0.95 protocol) and all 25 PumpSwap
   tiers match the fee program's on-chain config byte for byte (`python research/fees_rebates_check.py`).
6. Do nothing. One small idea for later: have the hourly watchdog read the fee tiers too, so a tier change alerts.

## What was checked, and how

Primary sources: pump.fun's public IDLs and docs (github.com/pump-fun/pump-public-docs at 639b87f, Oct 13 2026:
PUMP_CASHBACK_README, HOLDER_REWARDS_README, CLAIM_CASHBACK, FEE_PROGRAM_README, SWEEP_FEES, fees.png), the chain
through the public RPC (research/fees_rebates_check.py, 0.3 requests a second, mechanism data only: fee rates, flags,
rent; no price and no trade result), and the bot's own code (memebot/risk/costs.py, execution/live.py, config.py).
pump.fun's web docs (pump.fun/docs/fees, /docs/referral-rewards) answer 403 here, so the app-fee and referral terms
come from news coverage and are marked REPORTED.

Points below are per cent of a 0.05 SOL stake, the planned live size, for one round trip (buy on the curve at
85-97%, sell on PumpSwap ~300 s after graduation).

## The ranked list

| # | Fee or rebate | Points a round trip | Do we get it? | Status |
|---|---|---|---|---|
| 1 | Token-account rent back (close the empty account after the sale) | **+2.98** (0.001488 SOL, VERIFIED on-chain: getMinimumBalanceForRentExemption(165) = 1,488,440 lamports) | Yes: `execution.close_empty_accounts` is on by default; the live executor closes the account 3 s after the sale (live.py close_token_accounts). Paper books it. | Built, on. constants.TOKEN_ACCOUNT_RENT_SOL (0.00151384) is 1.7% high; 0.05 points, not worth touching. |
| 2 | Fee-free routing: Jupiter `/swap/v2/build` instead of `/order` (50 bps on tokens under 24 h) and PumpPortal (50 bps) | **+1.0** (0.5 a side) | Yes: `execution.router: build` is the default since Oct 5 (Ideas #218); `memebot swap-check` re-tests it. VERIFIED Sept 29 by the bot's own simulation (#86); Jupiter's fee page lists the 50 bps only for /order (REPORTED). | Built, on. |
| 3 | Cashback coins (the creator fee paid back to the trader) | 0 in practice; at most +0.6 on a legacy cashback coin (0.30% creator fee a side at our market caps) | No coin we can buy has it: `create_v2` rejects cashback since Sept 12 (docs, VERIFIED); 0 of 60 recent graduations (on-chain, VERIFIED). BOOST buys coins minutes to hours old. | NO. Nothing to prototype (below 0.2 points). |
| 4 | Holder rewards coins (the creator fee set aside for holders, paid by pump.fun) | at most ~+0.15 on such a coin; ~0.03 expected | pump.fun pays off-chain, no claim instruction (docs, VERIFIED). Reportedly only wallets holding over $20, a few times an hour (REPORTED). Our 0.05 SOL is ~$8 held ~5.5 min. 7 of 58 recent graduations have the flag, 7 of the 32 that aren't Mayhem (on-chain, VERIFIED). | NO. |
| 5 | pump.fun app fee and referral rewards (0.45% app fee from Oct 17, 0.40% with a referral code, paid back out as referral rewards; $50 deposit match) | 0 (we don't pay it); trading through the app would cost -0.8 to -0.9 | The on-chain FeeConfig carries no app fee (VERIFIED): it is the frontend's own charge. A bot calling the programs or Jupiter never pays it, so a "10% discount" on it is worth nothing. Referral commissions need referred human traders. (REPORTED: cryptobriefing Oct 16, airdropalert, trenchfees.) | NO. Keep direct calls. |
| 6 | PUMP token incentives | 0 | No fee discount, no staking for traders; pump.fun's revenue goes to PUMP buybacks and burns (REPORTED: tokenomist, DeFiLlama). | NO. |
| 7 | Jupiter rebates or volume programs | 0 | None exist; Jupiter's "referral" and "platform" fees are charges an integrator adds, not rebates (REPORTED: developers.jup.ag/docs/swap/fees). | NO. |
| 8 | Creator-set fees (a coin can carry up to 300 bps instead of 30) | 0 on SOL pairs | Global: creator_fee_configurable true, max 300 bps (on-chain, VERIFIED); the docs say SOL- and USDC-paired coins always use the standard schedule, custom pairs only differ. 0 of 60 recent pools carry one. The bot's `max_creator_fee_bps` 100 skip (Ideas #195) stays as a guard. | Built. |
| 9 | Priority fee 0.0001 SOL a transaction | -0.4 (two transactions) | A cost, not a rebate; the 0.00002 SOL buy test (#272) is registered for the first live fills. | No change. |

Net: nothing new to switch on. The fee side of a round trip stays: 1.25% curve + 1.20-1.25% PumpSwap (the pool's
market cap at 300 s straddles the 420 SOL tier line; Ideas #263 measured a 391 SOL median) + 0.4 network + ~0.02
for the close transaction = ~2.9 points of fees, as the cost audit (#268) has it.

## The fee numbers, verified on-chain (Nov 8)

`python research/fees_rebates_check.py --n 60` (output in the script's docstring order):

- **Curve FeeConfig** (fee program pfeeUx..., PDA ["fee_config", pump program]): one tier, protocol 95 + creator 30 bps
  = 1.25% flat. costs.py: MATCH. The "dynamic fee by market cap" pump.fun announced Sept 1 applies to the curve only
  through this config, and the config has a single tier.
- **PumpSwap FeeConfig** (PDA ["fee_config", pump_amm program]): 25 tiers, 0-420 SOL: lp 2 + protocol 93 + creator 30
  (1.25%); 420-1470: lp 20 + protocol 5 + creator 95 (1.20%); ... 98,240+: lp 20 + protocol 5 + creator 5 (0.30%).
  costs.py's PUMPSWAP_FEE_TIERS_SOL: MATCH on every bound and total. Non-pump pools (flat fees): lp 25 + protocol 5.
- **pump Global**: fee 95 bps, creator 5 bps (the fallback without a fee config), buyback 5000 bps (half the protocol
  fee goes to the 8 buyback recipients: of our 0.95% curve fee, 0.475% funds the buyback BOOST sells into),
  is_cashback_enabled true (the global switch; creation is refused in create_v2 all the same, per the docs),
  is_holder_reward_enabled true, creator_fee_configurable true, max 300 bps.
- **PumpSwap GlobalConfig**: lp 20, protocol 5, creator 5 bps (fallbacks), buyback 5000 bps, boost_enabled true.
- **Rent**: 1,488,440 lamports for a 165-byte token account = 0.001488 SOL = 2.98 points of 0.05 SOL.
- **60 recent graduations** (the migration wallet's newest transactions, ~28 h): the counts in the sample section
  below.

## How cashback works (for the record; from the IDL and docs, VERIFIED)

- A cashback coin (`BondingCurve.is_cashback_coin`, `Pool.is_cashback_coin`, the byte the buyback monitor reads at
  CASHBACK_AT 244) routes the creator fee of each trade to the trader instead of the creator: 0.30% of the trade on
  the curve, the tier's creator part on PumpSwap (0.30% under 420 SOL, 0.95% at 420-1470 SOL).
- Only if the trade appends the cashback remaining accounts: the curve sell needs the pump program's
  UserVolumeAccumulator PDA (["user_volume_accumulator", wallet]) as remaining account 0; PumpSwap buys and sells
  need the WSOL token account of the pump_amm program's UserVolumeAccumulator (and the accumulator itself on sells).
  Without them the fee goes to the creator as usual. Whether Jupiter's /build appends them is unknown (not checked:
  no coin to check it on).
- It accrues per wallet, not per coin: lamports in the pump UserVolumeAccumulator (above its rent) for curve trades,
  WSOL in the pump_amm accumulator's token account for pool trades. `claim_cashback_v2` (curve) / `claim_cashback`
  (PumpSwap) move it to the wallet; no arguments, permissionless (anyone can pay the fee; the user needn't sign the
  curve claim). `python research/fees_rebates_check.py --wallet <pubkey>` reads a wallet's unclaimed amount with no
  key.
- Deprecated Sept 12 2026: `create_v2` fails with `is_cashback_enabled = [true]`; existing cashback coins keep working
  and their cashback stays claimable. New coins get holder rewards instead: the creator fee is set aside for holders
  and pump.fun pays it out itself (no on-chain claim; `Pool.is_holder_reward` at byte 270).

## Holder rewards: the most it could be worth

Pool volume in our 5.5-minute hold is roughly 100-150 SOL (the agent's 17.6 SOL of buys plus ~0.3 SOL a second of
selling, Ideas #270). The creator part at the 0-420 SOL tier is 0.30%: 0.3-0.45 SOL set aside for all holders. Our
0.05 SOL stake is ~0.016% of the holder-held supply (a 0.05 SOL buy near a ~400 SOL market cap, ~79% of the supply
outside the pool): 0.00005-0.00007 SOL = 0.1-0.15 points, if the $20 threshold didn't exclude a ~$8 position and a
payout fell inside the hold. Times the share of such coins among the ones BOOST can buy (7 of 32 non-Mayhem
graduations, ~22%, 90% interval ~10-38%): ~0.03 points expected. A derived estimate, not a measurement; the bar for
building anything is 0.2 points.

## The sample of recent graduations (mechanism counts only)

Nov 8, ~05:20 UTC: the migration wallet's newest 994 transactions (27.6 h), every 16th one, 58 coins found and their
canonical pools read. "plain" = none of the flags.

| Kind | Count | Note |
|---|---|---|
| plain | 27 of 58 | the standard creator-fee coin |
| Mayhem | 26 of 58 | no buyback; BOOST skips them (Ideas #74) |
| holder rewards | 7 of 58 | 7 of the 32 non-Mayhem coins |
| cashback | 0 of 58 | deprecated Sept 12; a first run of 30 also found 0 of 28 |
| creator-set fee | 0 of 58 | SOL pairs always use the standard schedule |

Fees waiting in the pools (the v2 trades keep them until a sweep): median 0.0001 SOL, so nearly every trade on these
pools still uses the old per-trade fee instructions, and the pool's SOL side (which the bot prices from, with
`virtual_quote_reserves`) isn't distorted by waiting fees.

## What this doesn't change

The certification, the registered tests and the cost audit's numbers. No setting is proposed. The cost model's
tier table is static: if pump.fun changes the FeeConfig (it has an `upsert_fee_tiers` instruction), costs.py drifts
silently. The hourly watchdog (memebot/data/pumpswap_config.py) reads GlobalConfig only; adding the two FeeConfig
accounts (one getMultipleAccounts an hour) would catch that. Not built here: the owner's call, and the RPC budget is
tight.

## Blinding

Nothing read carries a BOOST outcome: fee rates, flags, rent and counts of coin kinds in the last day's
graduations. No price, return or graduation of a rule coin was computed or printed.

## Files

- research/FEES_REBATES_NOV08.md (this)
- research/fees_rebates_check.py (the on-chain check; `--wallet` reads unclaimed cashback for any pubkey)
- tests/test_fees_rebates_check.py (the decoders on synthetic accounts, 4 tests)
