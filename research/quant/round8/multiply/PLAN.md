# Plan: does a leveraged staking loop (Kamino "Multiply") earn more SOL than plain JitoSOL? (round 8)

Written Dec 1 2026 ~00:15-00:40 UTC, before any borrow-rate history was downloaded and before any loop return was
computed.

**What was seen before writing it** (so the reader can judge how blind the test is):
- **Not blind on the levels.** Earlier rounds report, as yearly aggregates: JitoSOL's staking yield (stakeroute:
  7.91% Jan-Nov 2024, 7.67% Dec 2024 - Nov 2025, 5.42% Dec 2025 - Nov 2026; jupSOL 8.94% / 5.86%; mSOL 8.37% / 5.77%)
  and what *lenders* earned on Kamino's main-market SOL (lendrotate: 5.32% a year on Dec 2024 - Nov 2026; 4.71%,
  5.25%, 4.77% in calendar 2024, 2025, 2026; round 4: 5.4%). A borrower pays more than a lender earns (the lender's
  rate is the borrow rate times the share lent out, less Kamino's cut), so the SOL borrow rate was probably in the
  6-7% range and the staking-minus-borrow spread thin, possibly negative in places. No borrow-rate number, no spread
  and no loop result has been seen. Because the levels are roughly known, the switch rule must also beat **random
  on/off timing** with the same time levered (section 6).
- **Kamino's risk settings and oracle wiring today** (probe_config.py, onchain.py, onchain_config.json; read Dec 1
  2026 00:12 UTC, slot 475,959,308; decoded from the chain and matching Kamino's own API): in the **main market**
  (7u3HeH...), the SOL/LST "elevation group" 2 (JitoSOL, mSOL, jupSOL, bSOL, bnSOL against SOL debt) allows a **max
  LTV of 87%** and **liquidates at 92%** (max leverage 7.7x), liquidation bonus 1% (the LST reserves' minimum) up to
  5% (the group's cap), at most 10% of the debt per liquidation unless LTV passes 95%; SOL borrow fee 0, flash-loan
  fee 0.001%. Kamino's **Jito market** (H6rHXm..., JitoSOL/SOL only): max LTV 92%, liquidation at 95%. **Marinade
  market** (GVDUXF..., mSOL/SOL): 90% / 95%. The SOL borrow-rate curve today: 1.2% a year at 0% use, 3.6% at 70%,
  4.9% at 90%, 7.2% at 93%, 17.9% at 95%, 35.9% at 100%. Only today's elevation-group settings are known (no keyless
  history of them was found); each reserve's own LTV, threshold, fees and curve are in Kamino's daily history.
- **Oracle (today):** each LST reserve prices the LST with a two-link Scope chain: link 1 reads the LST's **own stake
  pool account** (JitoSOL: Jito's stake pool, Scope type 5 "SplStake"; jupSOL: its stake pool; mSOL: Marinade's
  state, type 8 "MsolStake"), link 2 is SOL/USD (Scope index 3). The SOL reserve uses the same index 3. So in a
  LST/SOL loop the SOL/USD price cancels and **the LTV uses the pool value, not the DEX price**: a market depeg does
  not move it; a real loss in the pool (hack, slashing) does. Kamino's docs say the same (kamino.com/docs/security/
  oracles/lst-oracles; the page refuses scripted fetches, content as indexed by a search engine). Round 8's lst study
  found Kamino's recorded LST/SOL oracle ratio jittering by up to ~1% a day before 2024Q4 (daily snapshots), so
  history may not have been as clean as today's wiring: section 4 uses Kamino's recorded ratio as well.
- **Live swap costs** (live.py, live_costs.json; 3 sweeps, Dec 1 00:15-00:22 UTC; Jupiter quotes at 10, 20, 40 and
  100 SOL against each pool's on-chain value): buying JitoSOL, jupSOL or mSOL with SOL got **7.4-8.6 bps more value
  than paid** (the DEX price sits under the value); selling them for SOL cost **8.1-8.3 bps (JitoSOL), 10.4-10.5
  (jupSOL), 9.4-9.6 (mSOL)**, the same at 100 SOL as at 10.
- **Kamino Multiply is not a pooled vault:** each user's loop is a separate on-chain position (an "obligation").
  Kamino's public API (its OpenAPI list of endpoints was read: paths only) offers per-wallet profit histories and
  today's aggregate leverage, but **no share-price history** of a Multiply product. So the brief's fifth variant
  (Kamino's own Multiply share price) cannot be tested as such; it is replaced by always-on 5x (section 5), and real
  positions are used only as a descriptive check of the accounting, if they can be listed keylessly (section 8).
- Kamino lists 52 markets; only those whose names match staking words were printed (6), and only LST/SOL multiply
  pairs were kept (9 of 99): no other token's name was read. Nothing about pump.fun, memecoins or the owner's bot is
  opened. GeckoTerminal is not used.

## 1. Question

Over Dec 2023 - Nov 2026, would a JitoSOL/SOL (and jupSOL/SOL, mSOL/SOL) loop on Kamino at 2x, 3x or 5x have ended
with more SOL than plain JitoSOL, after the SOL borrow cost (daily, from Kamino's own borrow index), the swaps into and
out of the LST, Kamino's fees, network fees and any liquidation? And does "stay levered only while the trailing
staking yield beats the borrow rate by more than X" beat both plain JitoSOL and the always-on loop, on the two years
not used to pick X?

## 2. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source | Role |
|---|---|---|
| SOL borrow cost, daily | Kamino main market SOL reserve (d4A2pr...): `api.kamino.finance/kamino-market/<market>/reserves/<reserve>/metrics/history` (frequency=day): **cumulativeBorrowRate** (the debt index: a debt grows exactly by its ratio), borrowInterestAPY, utilizationRatio, borrowCurve, borrowFeePercentage, flashLoanFeePercentage | primary (debt growth = index ratio) |
| Borrow cost, check | the same history's mean borrowInterestAPY; Kamino's `/reserves/<LST reserve>/borrow-and-staking-apys/history` (hourly means); DefiLlama `yields.llama.fi/chartLendBorrow/525b2dab-...` (apyBaseBorrow) | cross-checks |
| LST value (SOL per token), daily 00:00 UTC | research/quant/round8/stakeroute/lst_daily.csv (committed): JitoSOL from Jito's own pool stats (Dec 2023 on); mSOL (Jan 2024 on) and jupSOL (May 28 2024 on) from Kamino's oracle ratio x Jito's value, checked there against the pools' on-chain state and DefiLlama | primary |
| LST value, check | Kamino's daily LST oracle / SOL oracle (the same metrics history of the LST reserves) and Kamino's stakingApy (borrow-and-staking-apys) | cross-checks; Kamino's recorded ratio also feeds the LTV check (section 4) |
| Risk settings history | the same reserve histories: loanToValuePct, liquidationThreshold, min/maxLiquidationBonus, per day; today's elevation groups from the chain (onchain_config.json) | liquidation |
| mSOL depeg, Dec 2023 | hourly Kamino metrics (mSOL, JitoSOL, SOL reserves, Dec 10-16 2023): did Kamino's mSOL price move with the DEX? Round 8 lst's DefiLlama hourly figures for the DEX side | stress, descriptive |
| Other markets | Kamino Jito market SOL and JitoSOL reserves; Marinade market SOL and mSOL reserves (same endpoint) | descriptive only |
| SOL, BTC in dollars | stakeroute's figures for the same two years (SOL $237.60 to $71.39) and Binance daily closes if needed | comparison table |

**Data rules (fixed now):** a missing day of the borrow index is filled from the day's mean borrowInterestAPY
(index x (1 + APY)^(1/365)), and if both are missing, by the previous day's rate; counts reported. A day whose index
falls, or implies over 1,000% a year, is treated as missing (counted). The LST value files are used as committed.
Kamino's daily rows are means of snapshots within the UTC day; the half-day offset from the 00:00 LST values is
ignored (it shifts nothing over weeks).

## 3. The loop's accounting (daily, in SOL at pool value)

Everything starts with **10 SOL worth of JitoSOL at value** (the owner's position) on the period's first day.

- **Open at leverage L** (what Multiply does in one transaction): deposit the 10 SOL of JitoSOL, flash-borrow
  (L-1) x 10 SOL, swap it into the LST (buy cost b), deposit, borrow (L-1) x 10 SOL to repay the flash loan (flash fee
  0.001%, plus the reserve's borrow fee that day, if any). Collateral tokens N = (10 + (L-1) x 10 x (1 - b)) / V_0;
  debt D_0 = (L-1) x 10 x (1 + flash fee + borrow fee). For jupSOL and mSOL, the 10 SOL of JitoSOL is first swapped
  into the LST (cost s = 10 bps, stakeroute's LST-to-LST figure).
- **Each day t:** collateral value = N x V_t (the LST's value grows with staking; the pool's fee is already in V);
  debt D_t = D_0 x I_t / I_0 (Kamino's borrow index). Equity = N x V_t - D_t. No rebalancing (Multiply positions
  are not rebalanced; leverage drifts with the spread).
- **LTV and liquidation:** LTV_t = D_t / (N x V_t), and also D_t / (N x R_t) with R_t = Kamino's recorded LST oracle
  / SOL oracle that day. If **either** exceeds the liquidation threshold LT (today's elevation group 2: 92%, used for
  the whole history because its past values are unknown; the highest LTV reached is reported so any lower past
  threshold can be judged against it), the whole position is counted as
  liquidated that day: the debt is repaid with collateral worth D_t x (1 + 5%) (the group's maximum bonus;
  Kamino's real liquidations take 10% slices at a 1-5% bonus, so this is the worst case). What is left is plain LST.
  An always-on variant re-opens at its target leverage the next day (paying the opening costs again).
- **Close (end of the period, or a deleverage):** flash-borrow D_t SOL, repay, withdraw, sell enough LST to repay
  the flash loan: tokens sold = D_t x (1 + flash fee) / (V_t x (1 - c)), c = the sell cost. Equity left = the rest
  of the LST, **marked at pool value** like the JitoSOL holder (no further swap; an LST other than JitoSOL is not
  swapped back).
- **Network fees:** 0.001 SOL per open, close or adjustment (priority fees included; generous). Account rent
  (~0.03 SOL) is refunded on closing and is ignored. Reward tokens (Kamino points/KMNO, Jito points) are ignored.
- **The bar's yardstick:** plain JitoSOL = 10 x V_T / V_0 (no costs).

## 4. Costs (fixed now; from the live sample, rounded up)

| Cost | Value | Why |
|---|---|---|
| Buy leg (SOL to LST) | **5 bps** of the SOL swapped | live: buying earned 7-9 bps over value at 10-100 SOL; a floor of 5 bps cost is charged anyway (past markets may have been thinner) |
| Sell leg (LST to SOL) | **12 bps** of the value sold (all three LSTs) | live: 8.1-10.5 bps at 10-100 SOL; rounded up |
| LST to LST (jupSOL, mSOL start) | **10 bps** | stakeroute's live figure |
| Flash loan | 0.001% of the SOL flash-borrowed | main market SOL reserve today (onchain_config.json) |
| Borrow (origination) fee | the SOL reserve's recorded borrowFeePercentage that day (0 today) | Kamino history |
| Network | 0.001 SOL per action | generous for 1-2 transactions with priority fees |
| Sensitivity (reported only, decides nothing) | every swap leg + 20 bps | |

## 5. Variants (k = 5; all scored once on Dec 1 2024 - Nov 30 2026; main market, its SOL reserve)

1. **JitoSOL, always-on 2x.**
2. **JitoSOL, always-on 3x.**
3. **JitoSOL, the X-switch rule at 3x.** Every Monday 00:00 UTC: spread = trailing W-day staking yield
   ((V_t / V_t-W)^(365/W) - 1, from the LST values up to that Monday 00:00) minus trailing W-day borrow rate
   ((I_t / I_t-W)^(365/W) - 1). If spread > X: be levered at 3x (open if not open); else be plain JitoSOL (close if
   open). W and X are chosen on the fit period from **W in {7, 28} days x X in {0, 1, 2, 4} points a year** (the
   largest fit-period SOL gain over plain JitoSOL; ties go to the larger X, then the longer W), written to
   frozen.json and committed before the score period is read. Between Mondays the position is not changed, except by
   a liquidation (then it stays plain until the next Monday's decision).
4. **jupSOL, always-on 3x** (start: swap the JitoSOL into jupSOL, 10 bps; equity left in jupSOL at value).
5. **JitoSOL, always-on 5x** (replaces "Kamino's own Multiply share price": none is public, see the top).

Fit period (only to choose variant 3's W and X; also reported): the first Monday with 28 days of borrow history
(about Dec 18 2023) to Nov 30 2024, about 11.5 months: short, and said so. Score period: Dec 1 2024 00:00 UTC (always-
on variants open then; variant 3's first decision is Monday Dec 2 2024) to Nov 30 2026 00:00 UTC, read once.

Descriptive only (not tests, computed after the five tests are scored): mSOL at 2x/3x/5x and jupSOL at 2x/5x in the
main market; JitoSOL in Kamino's Jito market (its own SOL reserve) and mSOL in the Marinade market; the fit-period
results of every variant; the cost sensitivity.

## 6. Nulls

- **Plain JitoSOL** (the bar), and plain jupSOL for variant 4's context.
- **Random on/off timing** for variant 3: 2,000 paths (seed 12345), each with the rule's own number of levered
  spells and their lengths in weeks, placed at random Mondays in the score period without overlap and with at least
  one unlevered week between spells, same costs and accounting. Reported: the share of random paths ending with at
  least as much SOL as the rule (the uncentred position). If the rule is levered all the time (or never), random
  timing is identical (or it equals plain JitoSOL), and **it cannot pass** (stated now).
- For the always-on variants (whose result is close to path-independent): the share of block-bootstrap paths of the
  weekly excess return, **not re-centred**, that end at or below plain JitoSOL (how often the loop loses if the
  weeks came in another order).

## 7. The bar

A variant passes only if, on Dec 1 2024 - Nov 30 2026, after every cost and with any liquidation counted in full:
(a) it ends with more SOL than plain JitoSOL; (b) one-sided **P < 0.05 / 5 = 0.01** from a stationary block bootstrap
of its weekly excess log return over plain JitoSOL (mean block 4 weeks, 10,000 draws, seed 12345; P = share of
re-centred bootstrap means at or above the observed mean); and, for variant 3, (c) at most 5% of the random-timing
paths end at least as well. Weeks run Monday to Monday (Dec 2 2024 - Nov 30 2026: 104 weeks; Dec 1 is folded into
the first week, the closing costs into the last). Anything that passes still needs a forward paper test (the owner's
yes) before any money.

## 8. What gets reported

The staking-minus-borrow spread by month (staking yield, borrow rate, spread; the share of days, weeks and months
with a negative spread), with the borrow rate's level, its spikes and the utilisation behind them; each variant's
SOL on 10 SOL (score, by year, and fit), extra SOL over plain JitoSOL, P, the uncentred figures, liquidations,
switches; the closest call to liquidation (highest LTV reached at 2x, 3x, 5x, and how far below 92% that was);
what a 2023-style mSOL depeg would have done (with Kamino's pool-value oracle, and with a market-price oracle as a
counterfactual: the depeg that would liquidate 2x, 3x, 5x), and a borrow-rate spike (the worst observed weeks, and
how many days a sustained 50%, 100% or 300% borrow rate takes to liquidate each leverage); the risks in plain words
(smart contracts, oracle, liquidation, Kamino itself, the LST); the comparison with holding SOL, JitoSOL, jupSOL, BTC
and the memecoin rule (~-5% a trade); what it would take with 10-20 SOL. Checks: the borrow index against the mean
APY and DefiLlama; Kamino's recorded oracle ratio against the pool values; Kamino's stakingApy against the values'
growth. Descriptive check of the accounting, only if real JitoSOL/SOL Multiply positions can be listed keylessly:
their recorded value growth over stretches with no deposits or withdrawals against the model's (anonymised
aggregates; no wallet is named). A forward paper test is sketched only if something passes.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1 2026 00:27 | **Two cross-check sources replaced (amendment 1).** DefiLlama's lend/borrow chart now answers HTTP 402 (paid), so the borrow-rate cross-check uses DefiLlama's keyless lenders' chart (apyBase) against Kamino's stated borrow APY x utilisation x (1 - take rate). Kamino's borrow-and-staking endpoint returns the LST reserve's own borrow APY (borrowing JitoSOL), not SOL's, so only its stakingApy is used. | Yes: only HTTP status codes and field names were read. |
| Dec 1 2026 00:31 | **The debt index (amendment 2).** Kamino's history carries the borrow index (cumulativeBorrowRate), utilisation and fees only from Oct 12 2023 to Jun 3 2024 (the API's schema changed then). On those 234 days (all in the fit period) the stated daily-mean borrow APY grew a debt **0.48% less** than Kamino's own index (0.5-1.4 points a year less, every month; index_check.json), so using it would flatter the loop. A debt index built from what lenders really received (the deposits' exchange rate, present on every day) divided by utilisation x (1 - take rate) matched Kamino's index to **0.03%** over the 234 days (weekly median gap 0.008 points a year). New: the debt grows by that lenders-based index on every day (the stated APY on a day it is missing or odd: 0 such days in the main market); it also gives the switch rule's trailing borrow rate. The stated-APY version is reported as a sensitivity only. Also: the borrow fee was 0 on all 234 recorded days and is 0 today, so 0 is used throughout; the flash-loan fee stays 0.001% as planned. | Yes for the score period: the method was chosen on Oct 2023 - Jun 2024 rows only; for later days only counts of fallback days were printed. |
| Dec 1 2026 00:31 | **Fit start and one check (amendment 3).** The committed value file starts Dec 1 2023, so the first Monday with 28 days of trailing value is **Jan 1 2024**, not ~Dec 18 2023: the fit period is Jan 1 - Nov 30 2024 (11 months). The oracle-ratio check is independent only for JitoSOL (Jito's own value); mSOL's and jupSOL's values come from the same Kamino oracles, so their check is circular and not counted. Kamino's recorded JitoSOL/SOL oracle ratio sat within -79 / +65 bps of Jito's value in Dec 2023 - Jun 2024 (5 days beyond 50 bps) and within -3 / +12 bps from Jul 2024 on (checks.json). | Yes: dates and oracle-ratio gaps only (no rate, spread or return). |
