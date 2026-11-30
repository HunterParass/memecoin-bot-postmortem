# Chasing the best lending rate each week (USDC and SOL): does it beat staying put?

Round 8, Nov 30, 2026. Plan: PLAN.md (committed before any rate was read; changes in its Amendments table).
All generated tables: TABLES.md. Numbers: results.json, fit_results.json, frozen.json, checks.json.

## The answer

(written after scoring)

## How it was done

- **The idea tested.** Every Monday, look at each big lender's average interest rate over the last 7 days and move
  the money to the one that paid the most. Then keep it there for the week. Compare with doing nothing (staying in
  the biggest lender), with US T-bills (for dollars) and with JitoSOL staking (for SOL).
- **Lenders.** Solana USDC: Kamino (stay-put), Save (ex-Solend), Jupiter Lend (from Feb 2026), MarginFi (from Jan
  2026). Solana SOL: the same four. Ethereum USDC: Aave v3 (stay-put), Compound v3, SparkLend, Spark Savings (from
  Dec 2025) and 10 large Morpho USDC vaults (one from May 2024, the rest from Dec 2025 on). A lender counts only in a
  week when it had at least **$5M (Solana) / $20M (Ethereum) of unlent cash** on average over the past 7 days.
  **Drift is not in the test**: no public daily rate history could be reached (it is used as a stress case).
- **Rates.** DefiLlama's daily `apyBase` (interest only, no reward tokens). Rewards (sold at half price) are a
  side check. The rate used to decide is the last 7 days' average; the money then earns the next 7 days' actual
  daily rates. No number from the week being earned is used to decide.
- **Costs.** Solana: 0.001 SOL a switch (~$0.15-0.25). Ethereum: 450,000 gas a switch at that week's real gas price
  (base fee + median tip, sampled daily at a busy hour, 12:35-16:00 UTC) and ETH price; 250,000 gas to start,
  200,000 to finish (charged to every Ethereum strategy, stay-put included). JitoSOL: 0.05% in and 0.05% out.
- **Five versions, fixed in advance (k = 5):** V1 USDC on Solana, weekly rotation. V2 USDC on Ethereum, weekly
  rotation. V3 = V2, but switch only if the new lender pays more than X points above the current one (X tuned on
  the fit years). V4 SOL on Solana, weekly rotation (in SOL). V5 the safety baseline: USDC split equally across
  Ethereum's 3 largest lenders at the start, never moved.
- **Time split.** Fit years: from early 2023 (Ethereum) or early 2024 (Solana; data starts Nov 2023) to Dec 1,
  2024. Scored once: the 104 weeks **Dec 2, 2024 - Nov 29, 2026**, with fresh money.
- **The bar.** Beat both the stay-put lender **and** T-bills (JitoSOL for V4) in yearly yield after costs, each with
  P < 0.01 (0.05 split across 5 tries) by a block bootstrap over weeks (4-week blocks, 10,000 resamples).
