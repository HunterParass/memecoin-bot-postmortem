# Plan: LST discounts on Solana (round 8)

Written Nov 30 2026 ~18:35 UTC, before any LST price history was downloaded and before any return was computed.
What was looked at before writing it: which keyless sources answer and their date ranges (probe.py), 3-4 days of
Oct 2025 (fit period) to check that Kamino's oracle ratio equals Jito's own pool value (it does, to 6 decimals) and
how noisy DefiLlama's hourly LST/SOL ratio is (about +-50 bps hour to hour on JitoSOL), one Jupiter quote (to check
the API works), and each pool's fee schedule (fees.json). Nothing from Dec 2025 onwards was read.

## 1. Question

How often, how deep and for how long do Solana liquid staking tokens (LSTs) trade on DEXes below what the stake pool
pays out for them (its SOL per token), and could a holder of 10-20 SOL earn more than just holding JitoSOL by buying
the discounted LST and (a) waiting for a delayed unstake (about one epoch, 2-3 days) or (b) redeeming at once through
an instant-unstake route, after every cost?

## 2. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source | Resolution | Notes |
|---|---|---|---|
| Redemption value V (SOL per token), history | Kamino's main lending market: each LST reserve's `assetOraclePriceUSD` / the SOL reserve's, `api.kamino.finance/kamino-market/<market>/reserves/<reserve>/metrics/history` | daily (00:00 UTC), from Oct 13 2023 or the reserve's listing | Kamino's oracle prices LSTs at their pool value: on Oct 1-4 2025 the ratio matched Jito's pool value exactly. Linear interpolation between days (V moves ~1.5 bps a day). |
| JitoSOL value, cross-check | Jito's stats API (`kobe.mainnet.jito.network`, TVL / supply) | daily | must agree with Kamino within 1 bp |
| DEX price P (SOL per token), history | DefiLlama `coins.llama.fi/chart`: each LST's USD price / SOL's USD price at the same hour | hourly | the only keyless multi-year source found. It is an aggregate market price (not one pool, not a fillable 10-SOL quote) and it is noisy. Not used: GeckoTerminal (excluded by the brief), CoinGecko (keyless API keeps only 365 days), Pyth Benchmarks (now needs a key), Birdeye (key). |
| Live quotes now | Jupiter `lite-api.jup.ag/swap/v1/quote` | every 5 min for ~5 h | exact executable prices at 10 and 20 SOL, both directions, best route and instant-unstake routes only |
| Live value now | stake pool accounts (public RPC), Marinade's state, Sanctum Infinity's pool state + INF supply | each sweep | exact V and fees |
| Live DefiLlama price | `coins.llama.fi/prices/current` | each sweep | to measure how far DefiLlama's price is from a real quote (calibrates the history) |
| BTC, SOL in dollars | Binance daily closes (data.binance.vision) | daily | for the comparison table only |

LSTs: the majors JitoSOL, mSOL, jupSOL, bSOL (all tests); INF (live only: no value history); dSOL, hSOL, vSOL, bnSOL,
JSOL, pSOL, bbSOL, dfdvSOL (descriptive tables and the depeg-event study only).

If the history has no keyless DEX price good enough at the bps level (expected: DefiLlama's hourly ratio is noisy),
the report says so, uses the history only for what it can see (discounts well above its noise, i.e. depeg events),
uses the live sample for today's discounts and depth, and proposes a forward recorder. Nothing is faked.

## 3. Definitions

- **Discount** d = 1 - P / V. Positive = the token is cheaper on the DEX than its value.
- **Relative discount** of X while holding JitoSOL: d_X - d_J (what a JitoSOL holder captures by swapping into X).
- **Reading**: one hourly DefiLlama ratio. **Signal**: a condition true at two readings in a row (hours h and h+1).
  **Every action fills at the reading after the decision** (h+2 for entries, the next hour for exits), so a single
  noisy print can't be bought or sold at.
- **The money**: starts as 10 SOL held in JitoSOL; between trades it sits in JitoSOL. One position at a time.
  Everything is measured in JitoSOL units, so holding JitoSOL is exactly 0 by construction, and the result is the
  **extra SOL over holding JitoSOL**.
- **Time locked**: a delayed unstake locks the money for L = 2.5 days (an epoch is ~2-2.5 days; the wait is to the end
  of the current epoch plus claiming); during the lock it is assumed to earn nothing (conservative: in reality the
  stake account earns that epoch's reward).

## 4. Costs (fixed now)

| Cost | Value | Why |
|---|---|---|
| Swap fee + slippage at 10 SOL, a leg (LST to SOL or SOL to LST) | **5 bps** (sensitivity 25 bps, reported only) | Jupiter round trips at 10 SOL were under 1 bp for JitoSOL, mSOL, jupSOL, bSOL on Oct 26 2026 (research/BEYOND_MEMECOINS_OCT26.md); 5 bps leaves room for a worse moment. A JitoSOL to X swap counts 2 legs (10 bps). |
| Network (base + priority fees) | **0.001 SOL a round trip** (1 bp on 10 SOL) | ~5 transactions (swap, withdraw stake, deactivate, withdraw, deposit) at ~0.0001-0.0002 SOL; stake-account rent (0.00228 SOL) is refunded. |
| Delayed unstake fee (stake withdrawal) | from fees.json, read Nov 30 2026: **10 bps** for JitoSOL, jupSOL, bSOL, dSOL, hSOL, vSOL, bnSOL, pSOL, bbSOL, dfdvSOL; **20 bps** mSOL (Marinade's delayed unstake); **38 bps** JSOL | Applied to the whole history (past fees may have differed; said in the report). |
| Instant redemption | live quotes only (Jupiter restricted to Sanctum, Sanctum Reserve V2, Sanctum Infinity, VaultLiquidUnstake) | no public fee history was found |
| Re-depositing SOL into JitoSOL | 0 (fees.json: sol_deposit_fee 0) | |
| Epoch wait | L = 2.5 days, no reward during it (about 4 bps at 5.5% a year) | |

## 5. Variants (k = 5)

All on hourly readings; universe for 1-3: the majors (JitoSOL held; candidates mSOL, jupSOL, bSOL).

1. **Buy and delayed unstake.** Signal: d_X - d_J >= X for some candidate X (the largest if several). Swap JitoSOL to
   X at the next reading's prices (2 legs), withdraw stake (fee f_X), wait L, deposit the SOL back into JitoSOL at its
   value then. One threshold X fitted from {0.25%, 0.5%, 1%, 2%, 3%}.
2. **Buy and swap back.** Same entry. Exit: swap X back to JitoSOL (2 legs) at the reading after d_X - d_J first
   falls to <= X / 4, or after 30 days. One threshold X from the same grid.
3. **Rotate.** Always hold one of the four majors. Switch from the holding H to Y (2 legs) when d_Y - d_H >= X
   (signal on the same Y twice in a row), at the next reading. One threshold X from {0.1%, 0.25%, 0.5%, 1%, 2%}.
   Marked each week at redemption value less H's unstake fee (JitoSOL at value); at the end swapped back to JitoSOL.
4. **Depeg-event study.** Every LST with history (all 12 with a value). An event = a day whose median hourly
   discount is >= 2%; days within 7 days merge into one event. For each: peak discount, days at >= 1%, and what a
   patient buyer earned: decide on the first event day, buy at the next day's median price (2 legs from JitoSOL),
   redeem by delayed unstake (fee, L), against holding JitoSOL. Descriptive, both periods shown; counted in k.
5. **Instant unstake.** Live sample only: buy X with 10 SOL on Jupiter and sell it straight back through the
   instant-unstake venues; and the same through the best route. Positive after 1 bp network cost = an instant edge.
   Descriptive (a few hours can't make a year's test); counted in k.

Nothing else is tried on the score period. Extra cuts made after the verdict are labelled "after the verdict".

## 6. Nulls

- **Holding JitoSOL** (the bar): the strategy's extra JitoSOL units over just holding.
- **The same trades at random times**: for each scored variant, 1,000 runs that put the same number of trades with the
  same holding times at random hours of the score period (no overlap); the actual result's rank among them.
- Also shown: holding plain SOL (no staking), holding mSOL / jupSOL / bSOL passively.

## 7. Time split

- **Fit**: Oct 13 2023 (Kamino's value history starts) to Nov 30 2025 (jupSOL from its first day with both series).
  The threshold of variants 1-3 is chosen here (the one with the largest total extra SOL; ties go to the higher
  threshold), written to frozen.json and committed before the score period is read.
- **Score**: Dec 1 2025 to Nov 29 2026 (the last full day), read once.
- The live sample (Nov 30 - Dec 1 2026) is reported separately and is descriptive.

## 8. The bar

A variant passes only if, on the score period: extra SOL over holding JitoSOL > 0; one-sided **P < 0.05 / 5 = 0.01**
from a stationary block bootstrap of its weekly extra return (mean block 4 weeks, 10,000 draws, seed 12345,
P = share of re-centred bootstrap means >= the observed mean); trades in at least 4 different weeks; and it beats at
least 95% of the random-time runs. Because the history prices are an aggregate, not a 10-SOL fill, a pass would still
need the live sample or a forward recorder to show the discounts are fillable before anyone acts on it.

## 9. What gets reported

How often a discount above the cost line appears (share of hours, by LST and year), how deep (median, 95th
percentile, max) and how long (hours in a row); DefiLlama's error against real quotes (live) and its false-discount
rate on JitoSOL (history); today's discounts and depth at 10 and 20 SOL (live); each variant's trades, extra SOL a
year over JitoSOL, P, random-time rank; the depeg events; the risks (a token that never recovers, a pool bug or hack,
a widening depeg, the lock); dollars on $2,000; holding SOL, BTC and the memecoin rule (~-5% a trade) for comparison;
a forward recorder proposal if nothing passes or the history is too thin to decide.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30 2026 18:58 | **Value source.** Kamino's SOL reserve oracle and its LST oracles do not use the same SOL price before 2024Q4 (the LST/SOL ratio jumps up to 112 bps a day and falls on ~35% of days in 2023Q4-2024Q2; vcheck.py), so the plan's V = LST oracle / SOL oracle is wrong there. New: V_JitoSOL = Jito's own daily pool value (TVL / supply); V_X = (Kamino's X oracle / Kamino's JitoSOL oracle) x V_JitoSOL, which moves at most a few bps a day from Jan 2024 on. In Oct-Dec 2023 even that ratio jumps (up to 91 bps a day), so the **fit period starts Jan 1 2024** (not Oct 13 2023); for the depeg-event study only, V for Oct-Dec 2023 is carried back from Jan 1 2024 at JitoSOL's growth (error: the two yields' difference over at most 3 months, ~25 bps at most; marked as approximate). | Yes: only value series were read (no DEX price, no discount, no return). |
| Nov 30 2026 19:04 | **Data-quality filter (amendment 2).** The first fit (fit_results_unfiltered.json; its thresholds, frozen_unfiltered_not_used.json, were never used) showed "gains" of +9% to +16% over 23 months that come from bad prints: most signals were JitoSOL reading 3-6% ABOVE its value for hours (impossible: anyone can mint JitoSOL at value, fee 0), and DefiLlama's LST prices lag SOL's (the measured discount follows SOL's last-hour move, correlation +0.27 to +0.41; when SOL moved over 2% in the hour, 15-22% of readings were impossible premiums; noise_fit.json, inspect_fit.py). New rule for every reading used to decide or to fill, in all variants and tables: it counts only if SOL's USD price moved less than 0.5% since the previous hour and the LST reads no more than 30 bps above its value; other readings are treated as missing. Thresholds re-fitted on the fit period under this rule, then frozen. The variants, grid, costs, nulls and bar are unchanged (k stays 5). | Yes for the score period (Dec 2025 on): nothing there was read. The fit period was read with and without the rule. |
| Nov 30 2026 20:40 | **Live sample length (amendment 3).** The 5-hour sample was stopped by the tool's 2-hour limit on background jobs after 24 sweeps (18:39-20:37 UTC); a second run of ~1 hour (12 sweeps, from 20:41) was added instead of the remaining 3 hours, so the sample is ~3 hours, not ~5. Reason: the 2-hour limit; also every sweep so far gave nearly the same numbers (big LSTs within 1-2 bps), so 3 more hours would add little. | No: 14 of the first 24 sweeps had been summarised (live.py) before this was decided. The live sample is descriptive and decides nothing. |
