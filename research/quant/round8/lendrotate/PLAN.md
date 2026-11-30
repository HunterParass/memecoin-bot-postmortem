# Chasing the best lending rate each week (USDC and SOL): the plan, fixed before any return was computed

Round 8, written Nov 30, 2026 (~21:15-21:50 UTC). Changes after the commit of this file go in the Amendments table at
the end, with the time and whether they were decided before any of their data was read.

**Question.** For idle dollars (USDC) and idle SOL: does moving the money each week to whichever big, established
lender paid the most over the last 7 days beat (a) simply staying in the largest lender, (b) US T-bills (for USDC),
(c) holding JitoSOL (for SOL), after the costs of moving, on weeks not used to choose the rule?

## 0. What was seen before this plan (honesty)

- **Looked at before writing this:** DefiLlama's pool list (names, chains, ids, row counts, current TVL; no rate
  column printed); each candidate pool's first and last date and its `tvlUsd` on 9 dates (`inspect_tvl.py`, sizes
  only); Kamino's own API for the main market's unlent cash and deposits (sizes only, to confirm which DefiLlama pool
  is Kamino's main market: they match); DefiLlama's public hacks list (dates, names, descriptions); three web searches
  about lender losses (Drift's Apr 2026 hack and recovery plan; Morpho vaults in the Nov 2025 Stream Finance/Elixir
  crisis; Compound's Nov 2025 withdrawal pause; Solana lenders' 2025-26 stress). One search summary quoted one rate in
  passing: "Kamino's Main Market yield reached 10.2%" during an April liquidity squeeze (year not given), with Jupiter
  Lend USDC at 99% of its cash lent out. No other rate was seen.
- **Known beforehand from earlier rounds (aggregates only):** round 4 (research/quant/round4/beyond) found Kamino USDC
  lending 5.2% a year (6.5%, then 4.0%; Nov 2024 - Nov 2026), Kamino SOL lending 5.4% a year, JitoSOL 6.7% a year;
  round 8's carry study found USDC lending (Aave) ~4.5% a year vs T-bills 4.7% in Dec 2022 - Nov 2026. So the level
  of the stay-put benchmarks in the scored years is roughly known. No week-by-week comparison between lenders has been
  seen, and no rotation result exists anywhere in this repository.
- Nothing about pump.fun, memecoins or the owner's bot is read or used.

## 1. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source |
|---|---|
| Daily supply rate and size per lender pool | DefiLlama `yields.llama.fi/chart/<pool>`: `apyBase` (interest paid to lenders, % a year, compounded), `apyReward` (token rewards, % a year), `tvlUsd`, and `pricePerShare` where given. For lending pools `tvlUsd` is the money deposited and **not lent out** (checked for Kamino: it equals Kamino's own "available liquidity"), i.e. what could be withdrawn that day. |
| Cross-check of rates | Kamino's public API (`api.kamino.finance/kamino-market/<main>/reserves/<reserve>/metrics/history`, the main market's USDC and SOL reserves, daily): its `supplyInterestAPY` and its `exchangeRate` (the realized growth of a deposit). For pools with `pricePerShare` (Morpho vaults, Spark Savings), the realized growth of the share price vs the average `apyBase`. |
| T-bills | US Treasury daily bill rates CSV (home.treasury.gov, `daily_treasury_bill_rates`), "13 WEEKS COUPON EQUIVALENT", 2022-2026. |
| JitoSOL (the SOL benchmark) | Jito's public pool API (`kobe.mainnet.jito.network/api/v1/stake_pool_stats`): SOL per JitoSOL each day = pool `tvl` lamports / token `supply`, as round 4 used. Cross-check: DefiLlama pool `0e7d0722-...` (from Mar 2025). |
| Ethereum gas | `eth_feeHistory` from a public RPC (rpc.flashbots.net), one call a day for the 1,024 blocks (~3.4 h) ending near **16:00 UTC** (a busy hour: conservative): mean base fee + mean median tip. Block numbers from DefiLlama's `coins.llama.fi/block/ethereum/<ts>` (1st of each month, interpolated). Etherscan's chart CSV refuses this machine. If a day is missing, the week's mean of the days present is used; a week with none uses the previous week's. |
| Prices | DefiLlama `coins.llama.fi/chart/coingecko:{ethereum,solana,bitcoin}`, daily (gas and Solana fees into dollars; BTC and SOL for the comparison table). |
| Losses | DefiLlama's hacks list (`api.llama.fi/hacks`) plus public reports (section 6). |

Raw files go to the scratch folder (one folder per source), never into the repository, and are deleted at the end.

**Data rules (fixed now).** A pool's daily value is its last DefiLlama row on that UTC date. `apyBase` values above
200% or below -50% are treated as data errors and set to missing (counted and reported). Gaps of up to 3 days are
filled with the last value for the trailing averages; a lender held through a longer gap earns its last known rate
(reported). Missing `apyBase` but present `apy` with zero rewards: `apy` is used.

## 2. The lenders and the size floor (fixed from names and sizes, before any rate was read)

Only lenders the brief names, and only pools with daily history on DefiLlama. The **size floor** is on DefiLlama's
`tvlUsd` (unlent cash), averaged over the 7 days before each decision: **$5 million on Solana, $20 million on
Ethereum** (about a third of the largest lender's unlent cash in late 2024 on each chain, and far above what a $2,000
or 10-SOL deposit needs to get out). A lender below its floor cannot be chosen that week.

| Group | Lender (DefiLlama pool id) | Daily history from | Role |
|---|---|---|---|
| USDC, Solana | **Kamino main market USDC** (`d2141a59-c199-4be7-8d4b-c8223954836b`) | 2023-11-18 | **stay-put** (largest Solana lender by deposits) |
| | Save (ex-Solend) Main Pool USDC (`dde4c16c-504d-470b-9404-006287ce0906`) | 2022-05-13 | |
| | Jupiter Lend Earn USDC (`d783c8df-e2ed-44b4-8317-161ccc1b5f06`) | 2026-02-27 | |
| | MarginFi / Project 0 USDC (`696684da-0982-4270-b7b7-bd9cd9c65687`, the longest-listed of its USDC pools) | 2026-01-21 | |
| | Drift: **no daily history reachable** (DefiLlama lists no Drift lending pool; Drift's data API refused this machine) | - | not simulated; stress case only (section 6) |
| SOL, Solana | **Kamino main market SOL** (`525b2dab-ea6a-4cbc-a07f-84ce561d1f83`) | 2023-11-18 | **stay-put** |
| | Save Main Pool SOL (`1170b465-309b-4026-b10d-abdf7b1ac369`) | 2022-05-13 | |
| | Jupiter Lend Earn WSOL (`19721758-74e1-4a0c-acf8-6903257b80e5`) | 2026-02-27 | |
| | MarginFi / Project 0 SOL (`e50fcaac-4200-476b-873c-aa3bcba0b35b`) | 2026-01-21 | |
| USDC, Ethereum | **Aave v3 Core market USDC** (`aa70268e-4b52-42bf-a116-608b370f9501`) | 2023-02-06 | **stay-put** (largest Ethereum lender) |
| | Compound v3 cUSDCv3 (`7da72d09-56ca-4ec5-a45f-59114353e487`) | 2022-10-06 | |
| | SparkLend USDC (`65ce8276-b4d9-41ba-9f6f-21fc374cf9bc`) | 2023-08-11 | (below the floor on every date checked) |
| | Spark Savings sUSDC (`c5c74dd1-995c-4445-9d84-3e710bad7d52`) | 2025-12-22 | |
| | Morpho's large USDC vaults: every Ethereum `morpho-blue` vault whose underlying is USDC and whose `tvlUsd` was over $20M on Nov 30, 2026: STEAKUSDC (`931ea9be-...`, `b55f43a8-...`), GTUSDCP (`71b34441-...`), ARMUSDCS (`d2a99602-...`), BBQUSDC (`f8d7740c-...`), ROXUSDCY (`caa9ffc0-...`), PENDLEUSDC (`d73fcfed-...`), GTUSDCF (`ff113246-...`), KPK-USDC-YIELD (`4c1b8c3d-...`), KPK-USDC-PRIME (`052e3f85-...`) (full ids in `fetch.py`) | 2024-05-28 (one), Dec 2025 - Aug 2026 (the rest) | |

Not included: Aave's "Umbrella" staked USDC (an insurance stake that can be cut, not lending), Aave's Prime
instance, Fluid and Euler (not on the brief's list), a Morpho vault whose underlying is not USDC (syrupUSDC).
**Survivorship:** DefiLlama's list holds only pools alive today; Morpho vaults that shrank or closed before Nov 2026,
and MarginFi's pre-2026 pools, are missing. MarginFi's 2023-25 history and Drift's are therefore not in the test.
The stay-put lenders are fixed by name (the largest lending protocol on each chain by deposits in Nov 2024).

## 3. Definitions (fixed now)

- **Weeks.** A decision is made at each Monday 00:00 UTC using DefiLlama rows dated up to the Sunday before. The money
  then earns from Monday to Sunday. Day d earns the rate in that pool's row dated d: daily growth
  (1 + apyBase/100)^(1/365). No row used for a decision is dated on or after the week it is applied to.
- **The rate known at decision time** = the mean of the pool's daily `apyBase` over the 7 days Monday-Sunday before
  the decision (at least 5 of the 7 days present after filling, else not eligible).
- **Main test: base APY only** (`apyBase`, the interest lenders are paid; no token rewards). **Sensitivity,
  reported, no verdict:** `apyBase + 0.5 x apyReward` (rewards sold at a 50% haircut) for both the decision and the
  earnings.
- **Rotation rule.** Each Monday: the candidates are the eligible pools (enough data and above the floor). The pick is
  the candidate with the highest trailing 7-day rate. If the money is in an eligible pool, it moves only when the
  pick's trailing rate exceeds the held pool's by more than X percentage points (X = 0 unless the variant says
  otherwise; ties stay). If the held pool is below the floor or has no data, the money moves to the pick. The first
  decision is an entry into the pick.
- **Costs, fixed now.**
  - **Solana** (USDC or SOL): 0.001 SOL per switch (a withdrawal and a deposit with priority fees; the top of the
    brief's 0.0001-0.001 range), 0.0005 SOL to enter and 0.0005 SOL to exit; in dollars at that day's SOL price for
    USDC. Opening an account at each lender needs a refundable rent deposit (~0.02-0.03 SOL), not counted as a cost.
  - **Ethereum:** gas x (that week's mean daily base fee + median tip, in the 12:35-16:00 UTC windows) x that day's
    ETH price. Gas units: **450,000 a switch** (withdraw ~200k, approve ~50k, deposit ~200k; Morpho vault and Aave
    calls are among the heavier ones), 250,000 to enter (approve + deposit), 200,000 to exit. Every Ethereum
    strategy, stay-put included, pays its entry and exit.
  - No deposit or withdrawal fees at these lenders (none known; Morpho vaults' and Spark's fees are already inside
    their quoted APY, an assumption checked with `pricePerShare` where given). JitoSOL: 0.05% to enter and 0.05% to
    exit (a swap). T-bills: no cost.
- **Money:** $2,000 for USDC (also reported, no verdict: $700 and $10,000, since gas is a fixed dollar cost); 10 SOL
  for SOL, results in SOL.
- **T-bills:** the last published 13-week coupon-equivalent yield before each day, y/365 a day.
- **JitoSOL:** daily growth of SOL per JitoSOL from Jito's pool API.

## 4. The variants (k = 5, all frozen before scoring)

| # | Rule | Benchmarks for the bar | Tuned on the fit period |
|---|---|---|---|
| V1 | **USDC on Solana, weekly rotation** among the Solana USDC lenders (X = 0). | stay in Kamino USDC; T-bills | nothing |
| V2 | **USDC on Ethereum, weekly rotation** among the Ethereum USDC lenders (X = 0), gas charged. | stay in Aave v3 USDC; T-bills | nothing |
| V3 | **USDC on Ethereum, switch only if the gap exceeds X points** (V2 with X > 0). Ethereum because that is where moving costs real money (gas), and it has the longest history with 3 lenders before Dec 2024. | stay in Aave v3 USDC; T-bills | X in {0.25, 0.5, 1, 2} points; default 1 |
| V4 | **SOL on Solana, weekly rotation** among the SOL lenders (X = 0), in SOL. | stay in Kamino SOL; **JitoSOL** | nothing |
| V5 | **Safety baseline: equal thirds in the 3 largest Ethereum USDC lenders, no switching.** The 3 eligible pools with the largest mean `tvlUsd` over the 30 days to the period's start; split equally at the start, never rebalanced or switched (3 entries and 3 exits of gas). Ethereum because Solana had only 2 lenders with history at Dec 2024. If a third's pool stops reporting, that third moves to Aave (gas charged). | stay in Aave v3 USDC; T-bills | nothing |

**V3's fit:** the X with the highest net yearly yield on $2,000 over the fit period; if the default (1 point) is within
0.05 points a year of the best, 1 is kept. `fit.py` uses only weeks ending by Dec 1, 2024 and writes `frozen.json`,
committed before any scored week is computed.

## 5. Time split, nulls and the bar

- **Fit period:** from the first Monday on which the group's stay-put lender is eligible (data and floor) to the week
  ending **Sunday Dec 1, 2024**. History is short: Solana from about early 2024 (Kamino's data starts Nov 18, 2023),
  Ethereum from Feb 2023. Only V3 is tuned on it; the others' fit-period numbers are shown as in-sample context.
- **Scored period, once:** the 104 weeks **Monday Dec 2, 2024 - Sunday Nov 29, 2026**, fresh money at the start, entry
  costs in the first week and exit costs in the last. Jupiter Lend and MarginFi enter the Solana groups only in 2026,
  when their history starts; Spark Savings and most Morpho vaults only from Dec 2025.
- **Nulls.** (1) Stay in the largest lender (named above) the whole period. (2) T-bills (USDC) or JitoSOL (SOL).
  (3) **Random weekly picks** among the same eligible lenders, same costs and same switching rule as the variant
  (1,000 runs, seed 20261130): the variant's percentile is reported; it is not part of the bar.
- **Statistic.** Weekly net log returns (costs in the week they are paid). For each benchmark, the mean weekly
  difference (variant minus benchmark). Paired circular block bootstrap over weeks (blocks of 4 weeks, 10,000
  resamples, seed 20261130), one-sided and centred: P = (1 + #{d* - d >= d}) / 10,001.
- **The bar (k = 5, level 0.05/5 = 0.01).** A variant **passes** only if, on the scored period, its net yearly yield is
  above **both** of its benchmarks (stay-put **and** T-bills; for V4 stay-put **and** JitoSOL) **and** both P values
  are below 0.01, with hack and bad-debt losses applied (section 6). Otherwise "no evidence". The rewards sensitivity,
  the other deposit sizes and the fit-period numbers get no verdict.

## 6. Losses from hacks and bad debt (rule fixed now)

A strategy holding a lender on the day of a reported loss to that lender's **suppliers** loses the reported share of
its deposit that day. Events found before this plan, from DefiLlama's hacks list and public reports:
- **Drift, Apr 1, 2026** (~$285-295M taken from Drift's vaults; users' verified losses ~$295M; a recovery plan pays
  claims over time from revenue): Drift is not in the simulation (no rate history), so this is shown as a **stress
  case**: what a rotation that had been in Drift that week would have lost (the whole deposit at the time, claims
  repaid slowly later).
- **Aave v3, Mar 10-12, 2026** (oracle misconfiguration, ~$0.86M): borrowers were liquidated and refunded; lenders lost
  nothing. **Compound v3 USDC, Nov 4-6, 2025**: withdrawals paused for about two days during the Elixir deUSD crisis;
  no supplier loss found. **Morpho, Nov 2025**: only MEV Capital's vaults (not in this list) took bad debt; Steakhouse
  and Gauntlet vaults reported none (briefly illiquid). **Solana lenders in the list**: no supplier loss found
  2024-2026 (withdrawal queues during liquidity squeezes). These are recorded as "stuck" events, not losses.
- Any one-day drop of over 0.5% in a pool's `pricePerShare` is reported and, if held, charged as a loss.
- USDC's own peg (it fell to ~$0.87 on Mar 11, 2023) hits every USDC strategy alike and is not modelled.

## 7. What gets reported

For each variant and benchmark, fit and scored periods: net yearly yield, dollars on $2,000 (SOL on 10 SOL), switches
a year and their cost a year, share of weeks in each lender, the P values and the random-pick percentile.
**"Chasing a spike":** for each switch, the chosen lender's trailing rate at the decision vs its rate over the next
week (the drop), and the share of switches after which the lender left behind paid more the next week (a "wrong"
switch). Gas: the mean, median and worst cost of a switch in dollars and as a share of $2,000, by year. Cross-checks
(Kamino's own API; `pricePerShare`; JitoSOL from DefiLlama). Calendar-year yields from one continuous run (years
before Dec 2024 are in-sample). The comparison with holding SOL, JitoSOL, BTC and the memecoin rule (~-5% a trade)
uses prices only. If something passes: a forward paper-test sketch and a plain-English risk note (propose only).

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30 21:29 | The plan was committed at 21:29 (the header's "~21:15-21:50" was written before). | - |
| Nov 30 21:34 | **Random null, made precise:** each week a uniformly random pick among the eligible lenders; the money moves whenever the pick differs from where it is (no gap filter, for every variant). The plan's "same switching rule as the variant" was ambiguous. | Yes: no rate or return computed yet. |
| Nov 30 21:34 | **Gas tips:** some of the public RPC's nodes refuse the tip percentiles for some blocks ("invalid block range"). After two refusals the day's window is fetched with base fees only, and its tip is set to that month's median tip from the other days (else the overall median). The count of such days is reported. | Yes: only file counts of the gas download seen. |
| Nov 30 22:31 | **Post-hoc checks added (`posthoc.py`), no verdicts:** V1 and V4 rerun with Kamino's own daily supply rate in place of DefiLlama's (the cross-check showed DefiLlama's Kamino USDC rate ~0.2-0.3 points a year lower); Ethereum in 2026 alone (fresh money Jan 5, 2026). | No: written after the scored results were seen. |
| Nov 30 22:32 | Spike table: a move forced because the held lender had no recent data has no "gap at decision"; it is now left out of the gap averages (it was making them blank). Reporting only; `score.py` rerun, verdicts and yields identical. | No: after scoring (reporting fix). |
