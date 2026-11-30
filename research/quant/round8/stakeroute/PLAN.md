# Plan: which way of staking SOL paid the most, and does rotating by recent yield beat holding JitoSOL? (round 8)

Written Nov 30 2026 ~22:00-22:15 UTC, before any LST value history or validator reward history was downloaded,
and before any yield or return was computed.

**What was seen before writing it** (so the reader can judge how blind the test is):
- **Not blind on one point.** Round 4's RESULTS.md (read for this brief) reports, from a rough trend fit, that over
  Nov 2024 - Nov 2026 JitoSOL earned 7.9% then 5.5% a year while mSOL, INF and jupSOL earned 8.5/10.5/9.2% then
  6.0/6.1/6.0%: JitoSOL was the lowest of those four in both years. Rounds 6 and 8 report JitoSOL turned 10 SOL into
  10.54 SOL over Dec 2025 - Nov 2026. So "does something beat holding JitoSOL" is not a blind question here. That is
  why every rule must also beat **random picks among the same LSTs** (section 6): if JitoSOL is simply the laggard,
  random picks that avoid it do just as well, and the rule fails. bnSOL's and every validator's yields were not seen.
- Probes (probe.py; shapes, keys and date ranges only, no yields): which keyless sources answer; DefiLlama's yield
  charts start Mar 26 2025 for the big LSTs (Feb 2026 for small ones); Jito's per-validator MEV history (kobe) answers
  for ~685 epochs; Jito's on-chain validator-history accounts exist for 3,718 validators with 512 epochs each
  (590-1101). For one validator (Figment) I decoded that account to check its layout: its stake, commission (7%),
  MEV commission and vote credits per epoch; the credits field stops being filled from epoch 1064 (value 2^32 - 2),
  and the vote account's own credit counter changed units around then (vote account v4). The public RPC's
  getInflationReward answers for old epochs (601) with at most 32 addresses a call (only the keys were printed).
- Sizes (DefiLlama protocol TVL, size.json), which fix the LST list below. No yield is in those files.
- A live sample of swap quotes between the big four LSTs (live.py, live_costs.json), which fixes the switching
  cost: 3 sweeps, 21:57-22:08 UTC; most big-4 pairs cost 0-7 bps at 10 SOL, anything out of bnSOL ~50 bps.
- While looking for an INF value history, one Kamino market listing turned out to hold memecoin lending reserves:
  only the token names were seen (no prices, no outcomes, nothing about the owner's bot); the file was deleted
  unread and that market is not used.

## 1. Question

Over Dec 2024 - Nov 2026 (and as far back as keyless data goes, from Jan 2024), which SOL staking route earned the
most SOL per SOL after all fees: the big liquid staking tokens (LSTs), or native staking with one of the 50 largest
validators (commission and MEV commission paid)? And does picking the LST (or validator) with the best recent yield,
switching when the gap beats the cost, beat simply holding JitoSOL on the two years not used to set the rule?

## 2. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source | Resolution | Role |
|---|---|---|---|
| JitoSOL value (SOL per token) | Jito's stats API, kobe.mainnet.jito.network/api/v1/stake_pool_stats (TVL / supply) | daily, from Nov 2022 | primary for JitoSOL |
| Other LSTs' value | Kamino main market's daily oracle history (api.kamino.finance/.../metrics/history): V_X = (X's oracle / JitoSOL's oracle) x V_JitoSOL (round 8's method; reliable from Jan 1 2024, round 8 amendment 1) | daily, 00:00 UTC | primary for 12 LSTs |
| INF value | Kamino's GM-Sanctum market (INF's oracle / that market's SOL oracle), only if it passes the checks below | daily | descriptive only |
| Second source per LST | DefiLlama yields API (yields.llama.fi/chart/<pool>): the APY it reports per day, averaged over the same dates and compared with the value-based yield; and Kamino's own JitoSOL oracle against Jito's value | daily, from Mar 26 2025 (big LSTs) | cross-check |
| Value now | each pool's on-chain state (SPL stake pools, Marinade's state, Sanctum Infinity's state) via the public RPC; and Sanctum's public value API (sol-value/current), to check how stale it is | now | end-point check |
| Validator history | Jito's on-chain validator-history account per validator (program HistoryJTGbKQD2mRgLZ3XhqHnN811Qpez8X9kCcGHoa): per epoch the activated stake, commission, MEV commission, vote credits, rank | epochs 590-1101 | primary |
| Validator inflation rewards | public RPC getInflationReward on each validator's vote account (the commission it was paid, and the commission rate) | per epoch | primary |
| Vote credits after epoch 1063 | each vote account's own epochCredits list (last 64 epochs) | per epoch | fills the gap above |
| MEV paid to stakers | Jito's kobe API, /api/v1/validators/<vote> (mev_rewards, mev_commission_bps, priority_fee_rewards, priority_fee_commission_bps per epoch); cross-checked with the validator-history account's mev_earned | per epoch | primary |
| Exact staker rewards, check | getInflationReward on real stake accounts delegated to at least 5 of the 50 validators, at sampled epochs | per epoch | cross-check of the native model |
| Epoch dates | getBlockTime of each epoch's first slot (epoch x 432,000) | per epoch | timing |
| Swap costs now | Jupiter lite-api.jup.ag/swap/v1/quote against on-chain values (live.py) | 3 sweeps | fixes the cost |
| SOL, BTC in dollars | Binance daily closes (data-api.binance.vision) | daily | comparison table only |

Not used: GeckoTerminal (excluded by the brief), validators.app (needs a key), stakewiz (keyless, but only the last
30 epochs of stake and no yield history).

**Value quality rule (fixed now, applied to every daily value series before anything is computed):** a stake pool's
value per token does not fall and rises ~0.01-0.03% a day. A day that differs from both neighbours by more than 10 bps
in the same direction while the two neighbours agree within 10 bps is an isolated bad print and is replaced by the
neighbours' mean. Counts are reported per LST. Nothing else is cleaned.

## 3. The lists (fixed now, from names and size only)

- **LSTs (13):** JitoSOL, mSOL, bnSOL, jupSOL, bSOL, INF, dSOL, hSOL, vSOL, JSOL, pSOL, bbSOL, dfdvSOL: every LST with
  a keyless value history (round 8's list). Each enters the tables from its first day with a value.
- **The big 4 (the rotation's universe):** the four largest LSTs by DefiLlama TVL on Dec 1 2024, the last day of the
  fit period (size.json): **JitoSOL ($3.49B), mSOL ($1.29B), bnSOL ($1.00B), jupSOL ($0.98B)**; next were bSOL ($0.36B)
  and INF ($0.23B). (Round 8 used bSOL instead of bnSOL; size decides here.) An LST joins the choice set on the first
  decision day on which it has a full trailing window of value history.
- **Validators (50):** the 50 largest by activated stake at the epoch containing Dec 1 2024 00:00 UTC, read from the
  validator-history accounts (stake only) and written to frozen.json before any reward is read. No judgement of
  "reputation" is added: size is the rule. A validator that stops voting or closes earns 0 while delegated.

## 4. Definitions and costs

- **Yield** is in SOL per SOL. For an LST: the growth of its value per token (the pool's own fee is already taken out
  of the value). For native staking, per epoch e and validator v, with S = its activated stake at e:
  - inflation: if its commission c > 0, the staker share = (A / c) x (1 - c) / S, where A = the commission reward its
    vote account got for e (getInflationReward, exact); if c = 0, the staker share = P_e x credits(v,e), where
    P_e = the reward per unit of stake and credit that epoch, the median of A / (c x S x credits) over the validators
    with c > 0 (vote credits from the validator-history account, or the vote account's own list after epoch 1063,
    whose units changed: if those credits turn out to scale with stake, P_e is fitted on credits / S instead,
    whichever form gives the smaller spread of P_e across validators: a mechanical check on reward data that looks at
    no strategy's return);
  - MEV: kobe's mev_rewards x (1 - MEV commission) x (1 - 3% TipRouter fee from Jan 30 2025) / S;
  - priority fees shared through Jito (where kobe reports any): priority_fee_rewards x (1 - its commission) x
    (1 - 1.5%) / S;
  - rewards for epoch e are credited at the first slot of e+1 (its block time).
  In-protocol block-revenue sharing (vote account v4) is not measured separately; the exact stake-account check shows
  whether it matters. If the model and the exact check differ by more than 0.10% a year for a validator, both are
  reported and the exact one is used where it exists.
- **Trailing yield at a decision**: from values known at that moment only: (V(t) / V(t - W))^(365/W) - 1 with W days
  (LSTs); the sum of the last 14 complete epochs' staker yields (validators).
- **Switching LSTs (the past)**: moving from A to B costs c(A,B) of the money moved = the larger of **10 bps** and the
  cheaper of (i) the live sample's median cost of the swap A to B at 10 SOL (fee, slippage and the gap between the
  two DEX prices and their values, all in one number: live_costs.json) and (ii) the slow route: A's delayed-unstake
  fee (withdraw a stake account, deactivate it) + 3 bps (one epoch without yield) + B's SOL-deposit fee (from the
  pools' accounts now; Marinade's own fees from its state). The DEX price is never
  assumed equal to the value. The live sample shows most big-4 pairs at 0-7 bps, but **anything out of bnSOL ~50 bps**
  (its sell side is thin), so c(bnSOL, B) comes from the slow route. The resulting 12 numbers are written to
  frozen.json before the score period is read and applied to the whole history (past costs may have differed; said
  in the report). Sensitivity: every c + 15 bps (reported only, decides nothing).
- **Re-delegating native stake**: deactivate at the decision epoch d (it still earns d), withdraw and delegate in
  d + 1 (earns nothing in d + 1: "the deactivation delay"), earning with the new validator from d + 2; plus 0.0002 SOL
  of network fees on 10 SOL (0.2 bps). The very first delegation also loses one epoch.
- **Start and end**: every strategy starts with 10 SOL in JitoSOL at value (JitoSOL's deposit fee is 0) on the first
  day of the period, or as SOL delegated at the first epoch boundary (native), and is marked at value at the end, with
  no exit, like the JitoSOL holder. One-off entry/exit fees of each route (deposit fee, delayed-unstake fee, from the
  pools' accounts now) are listed in their own column.

## 5. Variants (k = 5, all scored once on Dec 1 2024 - Nov 30 2026)

Decisions for the LST rules are taken weekly (each Monday, on that day's 00:00 UTC values). "Switch" means: from the
holding H to the best B by trailing yield when (y_B - y_H) x W / 365 > c + X.

1. **Rotate the big 4 by 30-day yield**: W = 30, X = 0.
2. **Rotate the big 4 by 90-day yield**: W = 90, X = 0.
3. **Rotate only when the gap beats the cost by a margin**: W and X chosen on the fit period from W in {30, 90} x
   X in {0.05%, 0.10%, 0.20%, 0.40%} (the largest fit-period gain over holding JitoSOL; ties go to the larger X, then
   the longer W), written to frozen.json and committed before the score period is read.
4. **Native staking with the top-yield validator among the 50 largest**: every 14 epochs (~1 month) move the stake to
   the validator with the highest staker yield over the last 14 epochs if that lead beats the cost of moving (one
   epoch of the new validator's yield + 0.2 bps); start with the best one at the first epoch boundary on or after
   Dec 1 2024.
5. **Equal split across the top 3, no switching (the safety baseline)**: on Dec 1 2024 put a third each into the 3 of
   the big 4 with the best trailing 90-day yield then (from those with 90 days of history), paying c on what leaves
   JitoSOL, and hold to the end.

Fit period (used only to choose variant 3's W and X, and reported): LSTs Jan 1 - Nov 30 2024 (Kamino's values are
unreliable before Jan 2024, so this is 11 months, of which ~8 have a 90-day window: short, and said so); validators
from epoch 590 (~Nov 2023) to Dec 1 2024 (descriptive). Nothing else is tried on the score period; anything computed
after the verdict is labelled "after the verdict".

## 6. Nulls

- **Holding JitoSOL** (the bar).
- **Random picks** (the uncentred position): for variants 1-3, 2,000 paths (seed 12345) with the same number of
  switches on random decision Mondays, each to a random other big-4 LST eligible that day, same costs; for variant 4,
  2,000 paths with the same number of re-delegations on random decision epochs, each to a random other validator of
  the 50, same delay and fees. Reported: the share of random paths that ended at least as well as the rule.
  Variant 5 has only 4 possible "3 of the big 4" splits, so the best it can do is tie the best of 4 random choices
  (25%): **it is a baseline and cannot pass** (stated now, so it is not a surprise later).
- Also shown (not tests): holding each LST, each validator, the stake-weighted average of the 50, plain SOL.

## 7. The bar

A variant passes only if, on Dec 1 2024 - Nov 30 2026: (a) it ends with more SOL than holding JitoSOL; (b) one-sided
**P < 0.05 / 5 = 0.01** from a stationary block bootstrap of its weekly excess log return over JitoSOL (mean block
4 weeks, 10,000 draws, seed 12345; P = share of re-centred bootstrap means at or above the observed mean); and (c) at
most 5% of the random-pick paths end at least as well. Anything that passes still needs a forward paper test (the
owner's yes) before any money moves.

## 8. What gets reported

Each route's yield by year in SOL (Jan-Nov 2024, Dec 2024 - Nov 2025, Dec 2025 - Nov 2026) and on 10 SOL; the spread
between the best and worst big LSTs; the 50 validators' spread (best, median, worst, stake-weighted); each variant's
extra SOL over JitoSOL, switches, P and random-pick share, per year; the cost sensitivity; the data checks (two
sources per LST, the native model against exact stake-account rewards, Sanctum's staleness); the risks of each route
(smart contract, depeg, slashing, unstake delay, a validator going offline); what it means for 10 SOL a year; holding
SOL, BTC and the memecoin rule (~-5% a trade) for comparison; and, only if something passes, a forward paper test
proposal.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30 2026 22:15 | **Epoch dates sampled.** Reading the block time of every epoch's first slot took ~10 s an epoch on the public RPC, so every 4th epoch is read (its first produced block, getBlocksWithLimit) and the epochs in between are interpolated (epochs last ~2.1 days; the error is minutes). | Yes: no reward was read. |
| Nov 30 2026 22:22 | **A date corrected.** The validator-history accounts' first epoch (590) began on Mar 18 2024, not ~Nov 2023 as written in section 5, so the native fit period (descriptive only) is Mar 18 - Dec 1 2024. Nothing else changes. Also: the 50 validators were fixed at epoch 705 (began Nov 30 2024 15:05 UTC), frozen.json. | Yes: only epoch start times and stakes had been read. |
| Nov 30 2026 22:22 | **Order of scoring, for the record.** The LST variants (1, 2, 3, 5) were scored at 22:12 (commit 771f055), after their choices were frozen (e3210c9) and before any validator reward was downloaded; variant 4 is scored after the native data are built. LST variants 1-3 passed their bar; nothing in variant 4's rule or bar was changed after that. | n/a |
| Nov 30 2026 22:53 | **Variant 4's random picks (amendment 4).** 21 of the 50 largest validators charged 100% commission at Dec 1 2024 (private validators, such as exchanges' own: an outside staker earns nothing there). The dry run of variant 4's code on the fit period (Jun - Dec 2024) showed that drawing them makes the random-pick null too easy to beat. New: the random paths draw only from the validators whose commission in the epoch before the decision was below 100% (29 at Dec 1 2024). The rule, the 50, the costs and the bar are unchanged; the yield tables show all 50 and the public ones separately. | Yes for the score period: no native yield after Dec 1 2024 had been looked at (only counts of how each epoch's reward was computed, and which validators stopped). |
