# Providing liquidity with idle SOL vs staking it: the plan (fixed Nov 30 2026, before any return was computed)

**Question.** Does providing liquidity (LP) with idle SOL on Solana's big exchanges beat simply staking it (holding
JitoSOL), after impermanent loss, re-centering costs and risk? Measured in SOL (the owner's unit) and in US dollars.

Round 4 (research/quant/round4/beyond/RESULTS.md) set the bar: JitoSOL earned 6.7% a year over 2 years, 5.5% in the
last year, 4.8% now. Staking, lending and funding carry are not redone. research/quant/pool-lp/ (an unrelated
memecoin-pool study) is not opened.

**What was seen before this plan was written** (no return of any kind was computed):
- DefiLlama's pool list (names, TVL, ids, history lengths; no yield field printed). One listing of Raydium WSOL pools
  printed memecoin pool names and their TVL (no returns, nothing from the bot).
- The date range of 7 DefiLlama pool charts (first and last date only).
- Kamino's strategy list (addresses, tokens, status, TVL) and the shape of its history endpoints. One probe printed 2
  days (Nov 1-2 2025, inside the choice period) of one JitoSOL-SOL vault's daily fee rate, TVL and token amounts.
- Orca's and Meteora's API field names, and Meteora's SOL-USDC pool list (TVL, fee settings).

## 1. Periods

| Period | Dates (UTC) | Used for |
|---|---|---|
| **T, choice** | 2025-02-01 00:00 to 2025-12-01 00:00 (303 days) | every choice: which pool, which range width, which vault. Results frozen in `frozen_choices.json` and committed before S is computed |
| **S, scored** | 2025-12-01 00:00 to 2026-11-30 00:00 (364 days = 52 weeks) | computed once, after the freeze. The bar is applied here |

Why these: DefiLlama's history for the Raydium pools starts Jan 23 2025, so Feb 1 2025 is the first full month every
candidate has. Every family has 10 months of choice history (the brief's rule: 12 scored months if history allows,
else 6), so **S is the latest 12 months**. Nov 30 is today and incomplete, so S ends at Nov 30 00:00.

Each period starts with **10 SOL**.

## 2. Data (public, keyless, ~1 request a second, generic User-Agent)

| What | Source |
|---|---|
| Pool TVL, fee APY (apyBase), reward APY (apyReward), daily | DefiLlama `https://yields.llama.fi/chart/{pool_id}` |
| SOL price, 1-minute candles with volume | Binance `https://data.binance.vision/data/spot/monthly/klines/SOLUSDT/1m/` (+ daily files for Nov 2026). USDT taken as US$ |
| JitoSOL's value in SOL, daily | Jito `POST https://kobe.mainnet.jito.network/api/v1/stake_pool_stats` (round 4's source) |
| Kamino vault history, daily: share price (US$), TVL, token amounts and prices, fees collected | `https://api.kamino.finance/v2/strategies/{address}/history` and `/strategies/{address}/metrics/history` |
| Today's pool state (active liquidity, price, TVL, fee settings) | Orca `https://api.orca.so/v2/solana/pools`, Raydium `https://api-v3.raydium.io`, the chain via `https://api.mainnet-beta.solana.com` (getAccountInfo) |
| Meteora DLMM daily volume and fees | `https://dlmm.datapi.meteora.ag/pools/{address}/volume/history` |

Raw files stay in a scratch folder and are deleted at the end. Scripts and small result files are committed.

## 3. The positions (every variant; k_all is counted in section 6)

**A. SOL-USDC, managed by the owner (simulated).**

| ID | Pool | Range |
|---|---|---|
| A1-A4 | Orca Whirlpool SOL-USDC, the largest by TVL (DefiLlama a5c85bc8) | full range; +-25%; +-10%; +-5% |
| A5-A8 | Raydium CLMM SOL-USDC 0.04% (DefiLlama 709f121d) | the same four |
| A9 | Raydium standard AMM SOL-USDC 0.25% (DefiLlama 12edc6f3) | full range by construction (every LP there is full range, so no concentration guess is needed) |

**B. JitoSOL-SOL, managed by the owner (simulated).** The LST pair where impermanent loss is small.

| ID | Pool | Range |
|---|---|---|
| B1-B3 | Orca Whirlpool SOL-JitoSOL (DefiLlama 923d43c8) | full range; +-2%; +-0.5% |
| B4-B6 | Raydium CLMM JitoSOL-SOL 0.01% (DefiLlama ce89c76d) | the same three |

mSOL-SOL is not simulated: there is no free daily history of mSOL's value in SOL precise enough for a +-0.5% range
(round 4). It is covered by Kamino's mSOL-SOL vault (C3).

**C. Kamino liquidity vaults (realized, from Kamino's own daily share price; nothing simulated).**
Candidates: every Kamino strategy of the pair with status LIVE, SHADOW or DEPRECATED. Status IGNORED (1,762
SOL-USDC strategies alone) is left out: those aren't offered in Kamino's app. **The rule, fixed now:** the scored vault is the one with the **highest TVL on 2025-11-30** among those with
history for all of Sep-Nov 2025.
- C1: SOL-USDC. C2: JitoSOL-SOL. C3: mSOL-SOL.
- Every other candidate with TVL >= $100k on 2025-11-30 is reported too (C-other).
- If a scored vault's history ends inside S, the money is assumed withdrawn on its last day and held as the vault's
  two tokens to the end (reported).

**D. Described, not scored.**
- Meteora DLMM SOL-USDC and JitoSOL-SOL: Meteora publishes daily fees but no history of TVL or of liquidity near the
  price, so a position's fee share can't be estimated. Shown: daily fees, today's fees over TVL.
- Meteora dynamic vaults: single-token lending vaults (no range, no re-centering). Lending was round 4's subject. Named
  in the risks only.

## 4. How a simulated position is valued (A and B)

**Price path.**
- A: SOL/USD = Binance SOLUSDT 1-minute closes.
- B: SOL per JitoSOL = Jito's daily pool value, interpolated linearly to each hour (the pool's own small wobbles around
  value are not modelled; a limit).

**Position math (concentrated liquidity).** A range [Pa, Pb] around the price P0 at centering. Arithmetic widths:
+-10% means Pa = 0.9 P0, Pb = 1.1 P0. The value at price P (in the quote token) is
L (2 sqrt P - P / sqrt Pb - sqrt Pa) inside the range. Below the range it is all base token, above all quote token.
L is set at each centering from the money available. Full range: value = 2 L sqrt P.

**Re-center rule (one rule, fixed now).** Checked at each hour's close (a bot's hourly check). If the price is outside
the range, the position is closed, fees are folded in, enough is swapped to make it 50/50 by value, and a new range
of the same width is opened around that close. Full-range positions never re-center.

**Fees.** The pool's fees paid to LPs on day d: F_d = apyBase_d / 100 / 365 x TVL_d (DefiLlama's daily point, dated by
its UTC day). My share of the fees at a moment the price is inside my range:
L_mine / L_active, with L_active = C x TVL_d / (2 sqrt P).
- C, **the pool's concentration**, is the pool's liquidity at the current price divided by what its whole TVL would
  give if it were full range. It can't be seen historically.
- **C is measured today** (Nov 30 2026) from each pool's active liquidity, price and TVL (Orca's API; Raydium's pool
  account on chain): at least 3 reads at least 1 hour apart, the median, using DefiLlama's TVL of the same day. Written
  to `frozen_choices.json` before S is computed.
- A9 needs no C: every LP there is full range, so my share is my value over the TVL.
- Within a day, A's fees are spread over minutes by Binance's SOLUSDT minute volume. B's are spread evenly over hours.
- Rewards (apyReward) are shared the same way, valued at DefiLlama's market value on the day, and sold at a 1% cost.
- Fees and rewards earned are held half in each token and folded into the position at each re-center.

**Brackets (the fee share is the big unknown).**

| Bracket | Concentration C | Swap cost (SOL-USDC / JitoSOL-SOL) | Network cost per re-center |
|---|---|---|---|
| Optimistic | measured C / 2 | 3 / 0.5 bps | 0.0002 SOL |
| **Central (choices and the bar use this)** | **measured C** | **5 / 1 bps** | **0.0005 SOL** |
| Pessimistic | measured C x 2 | 15 / 3 bps | 0.002 SOL |

Also reported: the **break-even C**, the concentration at which the position would have tied JitoSOL (and, for A, the
50/50 hold).

**Entry and exit.** Every strategy starts as 10 SOL and is valued at the end as if swapped back to SOL: one swap of
the non-SOL part at each end (the bracket's swap cost), plus 0.0005 SOL of network cost at each end. Position rent
is refundable and ignored. Results are given in SOL and in dollars (the SOL value times the end price).

**Data rules, fixed now.** Missing DefiLlama days or null values: carried forward from the day before (counted).
Negative values: set to 0. An apyBase above 20 times the pool's trailing 30-day median is replaced by that median
(counted, and the result without the replacement shown too). Binance gaps: carried forward (counted).

## 5. Kamino vaults (C)

- The return is the change in Kamino's share price (in US$); in SOL, the share price divided by Kamino's SOL price of
  the same day.
- Entry and exit: swap the non-SOL half at each end (SOL-USDC 5 bps, LST pairs 1 bp) plus 0.0005 SOL.
- Kamino's fees are already inside the share price. Farm rewards paid outside the share price, if any, are reported
  separately and not added to the score.
- Checks before scoring: the share price against TVL / shares issued; the SOL price against Binance.

## 6. Benchmarks, the bar and the count

**Benchmarks** (the same entry and exit costs):
- Hold SOL (0% in SOL by definition).
- **Hold JitoSOL** (1 bp to swap in and out): Jito's daily value.
- 50/50 SOL/USDC held, never rebalanced (5 bps at each end).

**Contenders, k = 5:** A* (the best of A1-A9 on T), B* (the best of B1-B6 on T), C1, C2, C3.
- A* is chosen by the highest central return in SOL **minus the 50/50 hold's** on T. That measures what LP adds over
  holding the same half-dollar mix, so SOL's direction doesn't pick the winner.
- B* is chosen by the highest central return in SOL minus JitoSOL's on T.
- Ties: the wider range (fewer moving parts).

**The bar (applied once on S).** A contender passes if:
1. its SOL-terms return beats holding JitoSOL with a one-sided p < 0.05/5 = **0.01**; and
2. **for the SOL-USDC contenders (A*, C1) also**, it beats the 50/50 hold at p < 0.01. Half of a SOL-USDC position is
   dollars, so in a year SOL falls it "beats" staking in SOL terms just by holding dollars. That would be a bet on
   SOL's price, not a yield. (A stricter bar than the brief's; listed as a departure.)
3. For simulated contenders the bar uses the central bracket. A pass where the pessimistic bracket's point estimate
   does not beat JitoSOL is labelled **fragile**.

**The test.** Daily excess log return (strategy minus benchmark, in SOL) over S's 364 days, cut into 52 weeks. Weeks
are resampled with replacement (20,000 draws, fixed seed). p = the share of resampled yearly sums at or below 0.

**Every other variant** (A, B, C-other) gets the same numbers and p-values. It would need p < 0.05/k_all to count,
where k_all = 15 simulated + 3 + the C-others. None can pass in place of a contender.

## 7. What gets reported (S, and T for the choices)

For every variant and benchmark:
- yearly return in SOL and in dollars; excess over JitoSOL, holding SOL and the 50/50 hold;
- fees and rewards earned vs impermanent loss (the loss vs holding each segment's starting tokens, summed over
  re-centers) vs costs, each in % of the start;
- re-centers a month and their cost; the share of minutes (A) or hours (B) out of range;
- the worst calendar month (in SOL, and vs JitoSOL);
- dollars on 10 SOL: at S's start price and at today's price;
- for A and B, all three brackets and the break-even C.

Also: Meteora's daily fees (D); a plain-English risk list with real incidents and dates (exploits of Solana DEXes and
vaults, LST depegs); the tax point (each swap or re-center can be a taxable event in many places; no country assumed);
prior research (Loesch et al. 2021, "Impermanent Loss in Uniswap v3", and a Solana-specific study if one exists).

## 8. Order of work

1. Commit this plan.
2. Download everything; run the data checks; measure C today.
3. Run T only; write `frozen_choices.json` (A*, B*, C1-C3, the measured C) and commit it with T's table.
4. Run S once; write RESULTS.md; commit.

## Amendments

| # | When (UTC) | What changed and why | Before any of its data was read? |
|---|---|---|---|
| 1 | Nov 30 ~15:14 | **Fees: only the LPs' share.** Today's check against the exchanges' own figures shows DefiLlama's apyBase is the whole trading fee over TVL (Orca SOL-USDC: $32,635 of fees on $81.6M volume = 0.04%, and 65.1% a year on $18.3M; Raydium's own feeApr matches it the same way). Part of each fee goes to the exchange: Orca 13% (protocolFeeRate 1300 in the pool account), Raydium CLMM 16% (12% RAY buybacks, 4% treasury), Raydium standard AMM 12%. F_d is multiplied by the LPs' share: 0.87, 0.84, 0.88. Also: the counts of filled days and replaced spikes are reported for Feb 2025 - Nov 2026 only | Yes: after the data checks, before any return of any period was computed |
| 2 | Nov 30 ~15:17 | **DefiLlama's Orca history is frozen for most of T.** Both Orca pools repeat the same TVL and apyBase every day from 2025-03-25 to 2025-11-25 (246 days; shorter repeats in Feb-Mar 2025). Raydium's pools have no repeated day, and no pool has one in S. A trial run of T (with the first of the three concentration reads) had already used those frozen values. Rule added: a run of 3+ days with identical TVL and apyBase is stale. Orca's variants (A1-A4, B1-B3) can't be judged on T, so **A* is chosen from A5-A9 and B* from B4-B6**. The Orca variants are still computed on S (live data there) and reported like every other variant (k_all unchanged) | Yes for S (nothing of S read). For T: found after a trial run of T, before the choices were frozen; the trial's picks (A8, B4) came from Raydium pools anyway |
| 3 | Nov 30 ~15:19 | **Kamino's daily rows are end-of-day values.** The check of Kamino's SOL price against Binance (section 5) found the row dated D matches Binance at D+1 00:00 (median gap 0.12%) and not D 00:00 (2.5%). Every Kamino row is moved to D+1 00:00, so the vault and the benchmarks are valued at the same instants. The vault rule's "TVL on 2025-11-30" now reads Kamino's Nov 30 row (the end of that day) | Yes for S. Found by the plan's check on T data; a T trial of the three chosen vaults' returns had been printed (unshifted), and the choice rule uses TVL only |
| 4 | Nov 30 ~15:23 | **Two descriptive additions (no effect on the bar).** (a) For each SOL-USDC pool, month by month: the LP fees paid per dollar of liquidity working at the price (LP fees / (C x TVL)) next to what SOL's swings cost such liquidity (realized variance / 8, the standard "loss-versus-rebalancing" rate). It explains why narrow ranges win or lose. (b) Each Kamino vault's pool and current range, read from the chain (kamino_range.py): the SOL-USDC vaults sit on small 0.02% pools with wide ranges (~$35-104), the JitoSOL-SOL vaults on the B pools with 0.1-0.2% ranges | Yes for S. Added after the T trial runs |
| 5 | Nov 30 ~17:10 | **A closed Kamino vault.** In the one scoring run, one non-contender (C-other 2QHM5U, DEPRECATED, $0.24M on Nov 30 2025) showed +18,186x: it was emptied on 2026-10-10 and Kamino then reports a placeholder share price of 1.0 with no shares. Rows with no shares are now treated as the end of its history, so section 3's rule applies (held as its two tokens to the end; token order read from the vault's mints). Contenders and every other number unchanged (the run was repeated; the bootstrap seed is fixed) | **No**: found in S's results. It concerns a non-contender only |
