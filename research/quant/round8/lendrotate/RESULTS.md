# Chasing the best lending rate each week (USDC and SOL): does it beat staying put?

Round 8, Nov 30, 2026. Plan: PLAN.md (committed before any rate was read; changes in its Amendments table).
All generated tables: TABLES.md. Numbers: results.json, fit_results.json, frozen.json, checks.json, posthoc.json.

## The answer

1. **No. Nothing passed.** Moving money every week to the lender that paid the most did not reliably beat simply
   staying in the biggest lender. Scored on Dec 2024 - Nov 2026, with years not used to pick the rule.
2. **Dollars on Solana: a tiny, shaky edge.** Chasing earned **4.98% a year**, staying in Kamino **4.68%**, T-bills
   **4.10%**. On $2,000 that is **$2,204 vs $2,191 vs $2,167** after 2 years: about **$6 a year** more than staying
   put, for 12 moves a year. That could be luck (about 1 chance in 40; the bar was 1 in 100). Using Kamino's own
   rate numbers, the edge shrinks to $4 a year (1 chance in 18).
3. **Dollars on Ethereum: fees ate it.** A move cost about **$30 in 2023-24** (1.5% of $2,000), $5 in 2025 and $1 in
   2026. Chasing every week turned $2,000 into **$1,961 (-1.0% a year)**. Moving only when the gap was over 1 point:
   **$2,017 (+0.4%)**. Staying in Aave: **$2,141 (3.5%)**. Splitting across the 3 biggest: $2,092 (2.3%).
4. **SOL: chasing changed nothing, and staking won.** The rule stayed in Kamino 98 of 104 weeks: **5.27% vs 5.29%**
   for staying. JitoSOL staking earned **6.50%**: 10 SOL became **11.34 SOL vs 11.08**.
5. **Top rates often faded.** After about half of all moves, more than half of the rate gap that triggered the move
   was gone a week later. After 1 move in 4 (Solana) to 1 in 3 (Ethereum), the lender just left paid more. No
   tested lender lost lenders' money. But Drift (no rate data, so not tested) was hacked on Apr 1, 2026: anyone
   lending there lost the deposit. One such loss wipes out hundreds of years of a $6-a-year edge.

**What it means for the owner:** for idle dollars, pick one big lender (or T-bills) and leave it. Weekly chasing adds
a few dollars a year at most, plus more contracts that can fail. For idle SOL, stake it (JitoSOL); lending SOL paid
less. This is one more test where the simple choice wins after costs.

**Next action for you: none.**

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
- **Costs.** Solana: 0.001 SOL a switch (~$0.07-0.30). Ethereum: 450,000 gas a switch at that week's real gas price
  (base fee + median tip, sampled daily at a busy hour, 12:35-16:00 UTC) and that day's ETH price; 250,000 gas to
  start and 200,000 to finish (charged to every Ethereum strategy, stay-put included). JitoSOL: 0.05% in, 0.05% out.
- **Five versions, fixed in advance (k = 5):** V1 USDC on Solana, weekly rotation. V2 USDC on Ethereum, weekly
  rotation. V3 = V2, but switch only if the new lender pays more than X points above the current one (X tuned on the
  fit years: **1 point**). V4 SOL on Solana, weekly rotation (in SOL). V5 the safety baseline: USDC split equally
  across Ethereum's 3 largest lenders at the start (Aave v3, Morpho Steakhouse, Compound v3), never moved.
- **Time split.** Fit years: from Mar 2023 (Ethereum) or Dec 2023 - Jan 2024 (Solana; Kamino's data starts Nov 18,
  2023) to Dec 1, 2024. Scored once: the 104 weeks **Dec 2, 2024 - Nov 29, 2026**, with fresh money.
- **The bar.** Beat both the stay-put lender **and** T-bills (JitoSOL for V4) in yearly yield after costs, each with
  P < 0.01 (0.05 split across 5 tries) by a paired block bootstrap over weeks (4-week blocks, 10,000 resamples).
  Also reported: 1,000 runs of random weekly picks among the same lenders.

## Results (scored: Dec 2, 2024 - Nov 29, 2026)

| # | What | Net yield a year | $2,000 (10 SOL) became | Moves a year | Costs a year | Stay-put | T-bills / JitoSOL | Passes? |
|---|---|---|---|---|---|---|---|---|
| V1 | USDC, Solana, weekly | **4.98%** | $2,203.58 | 12.5 | $1.87 | 4.68% (P = 0.023) | 4.10% (P = 0.009) | no (P vs stay-put above 0.01) |
| V2 | USDC, Ethereum, weekly | **-0.99%** | $1,960.58 | 21.6 | $116.25 | 3.48% (P = 0.95) | 4.10% (P = 0.96) | no |
| V3 | USDC, Ethereum, gap > 1 point | **0.42%** | $2,016.68 | 10.0 | $87.29 | 3.48% (P = 0.89) | 4.10% (P = 0.92) | no |
| V4 | SOL, Solana, weekly | **5.27%** | 11.078 SOL | 2.5 | 0.003 SOL | 5.29% (P = 0.94) | 6.50% (P = 1.00) | no |
| V5 | USDC, Ethereum, top-3 split, never moved | **2.27%** | $2,091.59 | 0 | $37.58 | 3.48% (P = 0.74) | 4.10% (P = 0.83) | no |

Benchmarks: staying in Kamino USDC $2,190.89; staying in Aave v3 USDC $2,141.31 (it paid $25 of gas to get in and
out); T-bills $2,166.89; staying in Kamino SOL 11.083 SOL; JitoSOL 11.338 SOL.

**Where the money sat (weeks of 104).** V1: Kamino 58, Save 29, Jupiter Lend 16, MarginFi 1. V2: Morpho vaults 64,
Compound 20, Aave 11, Spark Savings 9. V3: Morpho vaults 77, Compound 19, Aave 6, Spark Savings 2. V4: Kamino 98,
Jupiter Lend 6.

**Each lender's average rate in the scored years** (DefiLlama `apyBase`, % a year; descriptive): Solana USDC: Kamino
4.71, Save 4.35, Jupiter Lend 3.89 (from Feb 2026), MarginFi 5.77 (tiny; mostly below the floor). Solana SOL: Kamino
5.32, Save 2.29, Jupiter Lend 4.10. Ethereum USDC: Aave 4.17, Compound 4.25, the large Morpho vaults 3.8-6.2, Spark
Savings 3.74 (from Dec 2025). The best lender changed often, but no lender stayed well ahead for long.

**Chasing spikes.** For each move: the rate gap that triggered it, and what happened the next week.

| # | Moves | Gap that triggered a move (avg, points) | New lender's rate drop next week (avg, points) | More than half the gap gone next week | Old lender paid more next week | All moves' next-week gain after costs |
|---|---|---|---|---|---|---|
| V1 | 25 | 0.32 | 0.10 | 54% | 24% | +$0.32 |
| V2 | 43 | 0.85 | 0.58 | 51% | 33% | **-$201** |
| V3 | 20 | 1.69 | 1.38 | 65% | 35% | **-$147** |
| V4 | 5 | 0.27 | -0.06 | 20% | 40% | -0.003 SOL |

The biggest gaps faded the most (V3 waits for a gap over 1 point, and 82% of that gap was gone the next week on
average). On Solana, V1's whole 2-year edge over Kamino was +$12.69, made slowly over the weeks after each move.

**Random weekly picks** (1,000 runs each): V1, V3 and V4 beat every random run; V2 beat 99.6% of them. Picking the
top rate beats picking at random (random picks often land in a worse lender: median 4.3% a year on Solana USDC,
-4.0% on Ethereum after gas), but it does not beat simply staying in the biggest lender.

**Ethereum gas: what one move (450,000 gas) cost** (daily samples at 12:35-16:00 UTC, base fee + median tip):

| Year | Avg gas price (gwei) | Avg $ a move | Median $ | Worst week $ | Avg share of $2,000 |
|---|---|---|---|---|---|
| 2023 | 34.8 | $28.77 | $24.62 | $91.76 | 1.44% |
| 2024 | 22.0 | $30.39 | $25.53 | $113.89 | 1.52% |
| 2025 | 3.7 | $4.93 | $3.54 | $29.51 | 0.25% |
| 2026 | 0.96 | $0.96 | $0.66 | $3.55 | 0.05% |

V2 paid **$116 a year** in gas on $2,000 (5.8% of the money a year); V3 $87 (4.4%). About 90% of V2's moving costs
were paid from Dec 2024 to Sep 2025, while gas was still high (3 moves in Dec 2024 alone cost $95). At $700 every Ethereum version lost money (V2 -13.7% a year, V3 -8.8%, V5
-1.5%; Aave 2.3%). At $10,000: V3 4.14%, Aave 4.01%, T-bills 4.10% (no verdict; about even).

**Calendar years** (one continuous run per group; years before Dec 2024 are in the fit period; first and last years
carry the entry and exit costs):

| Run | 2023 | 2024 | 2025 | 2026 (to Nov 29) |
|---|---|---|---|---|
| V1 USDC Solana, weekly | - | 10.77% (from Jan 15) | 5.03% | 3.84% |
| Stay in Kamino USDC | - | 10.78% | 4.77% | 3.47% |
| V2 USDC Ethereum, weekly | -12.95% (from Mar 13) | -26.02% | -2.88% | 3.33% |
| V3 USDC Ethereum, gap > 1 | 1.57% | -4.01% | 2.35% | 3.96% |
| Stay in Aave v3 USDC | 2.42% | 7.12% | 4.12% | 3.12% |
| T-bills | 4.38% | 5.25% (5.03% from Jan 15) | 4.25% | 3.55% |
| V4 SOL, weekly (in SOL) | - | 4.70% | 5.25% | 4.73% |
| Stay in Kamino SOL | - | 4.71% | 5.25% | 4.77% |
| JitoSOL (in SOL) | - | 8.02% | 7.39% | 4.87% |

**Rewards (reward tokens sold at half price; no verdict):** V1 5.01% vs Kamino 4.68%; V3 0.93%; V4 5.27%; nothing
changes.

## Losses from hacks and bad debt

- **No lender in the test lost lenders' money in Dec 2024 - Nov 2026** that I could find (DefiLlama's hacks list,
  news reports). So no loss was charged. Morpho Steakhouse's share price never fell more than 0.5% in a day (data from
  Apr 29, 2026 only).
- **Close calls the rotation would have lived through:** V2 sat in Compound v3 USDC in the week of Nov 3, 2025, when
  Compound paused withdrawals for about 2 days during the Elixir/Stream Finance crisis (no loss). V3 sat in Morpho
  Steakhouse USDC then: briefly hard to withdraw, no loss. One Morpho vault outside this list (MEV Capital's) cut its
  depositors by 3.5%. Aave's Mar 2026 oracle error hurt borrowers (refunded), not lenders. Solana lenders had
  withdrawal queues in liquidity squeezes (Jupiter Lend USDC near 99% lent out), no losses.
- **Drift (stress case, not simulated):** on Apr 1, 2026 attackers took control of Drift and drained about **$285-295M**
  of user funds in minutes. Users got "recovery tokens" ($1 per $1 lost) paid back over time from a pool of about $151M
  at most ($3.8M start, up to $127.5M from Tether, up to $20M from partners), i.e. about half the losses, with no end
  date. A rotation that held Drift that week would have lost the whole $2,000 at once, getting maybe half back slowly.
  V1's edge over staying in Kamino was about $6 a year: one such loss equals 150-330 years of it (with or without
  the half paid back). Drift's
  USDC rate was often among the highest on Solana, so a rotation that included it would likely have sat there at
  times; this cannot be checked without its rate history.

## Comparison with other things the owner could do (Dec 1, 2024 - Nov 29, 2026)

| What | In its own money | $2,000 (or 10 SOL) became |
|---|---|---|
| USDC in Kamino (stay) | +4.7% a year | $2,191 |
| USDC weekly chasing on Solana (V1) | +5.0% a year | $2,204 |
| T-bills | +4.1% a year | $2,167 |
| JitoSOL | +6.5% a year in SOL | 11.34 SOL; in dollars 10 SOL ($2,371) became **$799** (SOL fell 70%) |
| Holding SOL | 0% in SOL | $2,371 became **$705** |
| Holding BTC | -38.5% | $2,000 became **$1,230** |
| The memecoin bot's rule | about -5% a trade | 20 trades turn $2,000 into about $717 |

Yields in dollars and yields in SOL answer different questions: SOL's price swing (here -70%) is far bigger than any
yield. Choosing dollars or SOL is a separate decision; within each, the simple choice (one big USDC lender or
T-bills; JitoSOL for SOL) was as good as anything tested.

## What it would take in practice ($700-$2,000, or 10 SOL)

- **Solana USDC chasing:** accounts at 3-4 lenders (a small refundable rent deposit each, ~0.02-0.03 SOL), a check
  every Monday (~5 minutes, ~4 hours a year) and about 12 moves a year at well under $1 each. For about $6 a year on
  $2,000 (about $2 on $700): roughly **$1.50 an hour of your time**, with 3-4 contracts' risk instead of 1.
- **Ethereum USDC chasing:** also needs USDC on Ethereum (bridging or an exchange withdrawal, a few dollars each way)
  and ETH for gas. At $700-$2,000 it lost money whenever gas was not near today's ~1 gwei.
- **SOL:** staking once in JitoSOL (~10 minutes) beat lending SOL anywhere tested.

## Post-hoc checks (written after the scored results were seen; no verdicts)

- **Kamino's own numbers.** DefiLlama's Kamino USDC rate ran a little below Kamino's own API in the scored years
  (compounded 4.68% vs 4.96% from Kamino's own deposit exchange rate; daily correlation 0.86, typical gap 0.21 points).
  Rerun with Kamino's own daily supply rate: V1 5.10% vs staying in Kamino 4.89% (P = 0.056) vs T-bills 4.10%
  (P = 0.005). The edge over staying put shrinks from 0.30 to 0.21 points a year and is further from the bar.
  For SOL the two sources agree (5.29-5.32%), and V4 stays equal to staying in Kamino.
- **Ethereum in 2026 alone** (gas ~1 gwei; fresh money on Jan 5, 2026): weekly chasing earned 4.27% (V2) and 4.34%
  (V3) on $2,000 vs Aave 3.41% and T-bills 3.91% (P vs T-bills 0.13-0.18); on $10,000, 4.9-5.1% (P vs T-bills
  about 0.001). The extra came from sitting in Morpho vaults, which pay more because they lend against riskier
  collateral (one Morpho vault took a 3.5% loss in Nov 2025). This is 11 months, picked after seeing the yearly table:
  a possible idea for a new pre-registered test (cheap gas, larger sums), not a result.

## Honesty

- **Variants:** exactly the 5 in the plan, each scored once on the scored weeks (k = 5, level 0.01). V3's gap was
  chosen on the fit years from {0.25, 0.5, 1, 2} points; 1 and 2 tied (all fit-year moves had gaps above 2 points or
  were forced by the size floor), and the default 1 was kept. In the fit years, weekly chasing on Ethereum lost 20% a
  year on $2,000 (gas); on Solana it matched staying in Kamino (10.97% vs 10.97%).
- **What was seen when:** before the plan (21:29 UTC), only pool names, sizes, date ranges, Kamino's own size figures,
  hack lists and news about losses (one news summary mentioned a Kamino rate of 10.2% during an April squeeze). Then
  the scripts and a self-test (21:35), the fit and frozen choices (21:55), the data checks with complete gas data
  (22:25), and one scoring run (22:26-22:31). The post-hoc checks followed (22:31). `score.py` was then run a second time
  (22:32) only to fix the spike table's handling of one move with no trailing rate; verdicts and yields were identical.
- **Known before:** earlier rounds had reported Kamino USDC ~5.2% and Kamino SOL ~5.4% a year (round 4) and Aave USDC
  ~4.5% vs T-bills ~4.7% (round 8 carry), so the stay-put levels were roughly known. No rotation result was.
- **Blinding:** nothing about pump.fun, memecoins or the owner's bot was opened. No secrets were touched.

## Limits

- **Missing lenders:** Drift (no reachable history) and MarginFi before Jan 2026 (DefiLlama's old MarginFi pools are
  gone from its free list). Both often paid high USDC rates, so a rotation with them might have earned a bit more,
  and with Drift it would have risked the Apr 2026 loss.
- **Survivorship:** only pools DefiLlama lists today; Morpho vaults that shrank or closed are missing.
- **Daily snapshots:** each rate is one snapshot a day, not the exact interest paid; Kamino's own exchange rate shows
  this is close (within ~0.3 points a year).
- **Short history:** the fit years are 11-21 months with only 2-3 lenders; the scored years are 2 years.
- **Size floor uses unlent cash** (what DefiLlama calls TVL for lending pools), not total deposits.
- **Gas:** one 3.4-hour window a day at a busy hour (conservative); on 311 of 1,429 days the tip was estimated from the
  month's median. Gas units per move are a fixed estimate (450,000); a Morpho vault move can use more.
- **USDC's own risk** (it fell to $0.87 for a weekend in Mar 2023) hits every USDC strategy alike and is not modelled;
  taxes are not modelled.

## Sources

- DefiLlama yields API: https://yields.llama.fi/pools and https://yields.llama.fi/chart/{pool} (pool ids in fetch.py)
- Kamino public API (main market 7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF):
  https://api.kamino.finance/kamino-market/{market}/reserves/{reserve}/metrics/history
- US Treasury daily bill rates:
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_bill_rates&field_tdr_date_value={year}&page&_format=csv
- Jito pool stats: https://kobe.mainnet.jito.network/api/v1/stake_pool_stats
- Ethereum gas: `eth_feeHistory` at https://rpc.flashbots.net; block numbers https://coins.llama.fi/block/ethereum/{ts}
- Prices: https://coins.llama.fi/chart/coingecko:{solana,ethereum,bitcoin}
- Hacks list: https://api.llama.fi/hacks
- Drift hack and recovery: https://www.theblock.co/post/397735/drift-127-million-tether-recovery-pivots-circle-usdc-usdt-280-million-exploit ;
  https://decrypt.co/366897/how-solana-exchange-drift-repay-users-295-million-crypto-hack
- Stream Finance / Morpho, Nov 2025: https://www.theblock.co/news/defi/2025-11-04-analysts-map-285m-in-potential-exposure-across-defi-after-stream-finances-93m-loss-377491 ;
  https://chorus.one/reports-research/defi-curators-in-2025-navigating-chaos-building-resilience
- Compound withdrawal pause, Nov 2025: https://thedefiant.io/news/defi/compound-resumes-withdrawals-from-usdc-usds-markets-after-gauntlet-proposal
- Solana lenders' liquidity squeezes: https://solanacompass.com/news/jupiter-lend-withdrawals-queue-in-liquidity-crunch-as-kamino-pauses-solbtc-borrowing-after-binance-hack

## Files and how to rerun

From the repository root (raw data goes to the scratch folder named in fetch.py; it is not committed):

```
.venv/bin/python -I research/quant/round8/lendrotate/fetch.py pools llama hacks treasury prices gasblocks kamino jito
.venv/bin/python -I research/quant/round8/lendrotate/fetch.py gas        # ~1 hour, one request a second
.venv/bin/python -I research/quant/round8/lendrotate/selftest.py
.venv/bin/python -I research/quant/round8/lendrotate/checks.py
nice -n 10 .venv/bin/python -I research/quant/round8/lendrotate/fit.py
nice -n 10 .venv/bin/python -I research/quant/round8/lendrotate/score.py  # ~5 minutes
nice -n 10 .venv/bin/python -I research/quant/round8/lendrotate/posthoc.py
```

PLAN.md (the plan and amendments), fetch.py (downloads, pool ids), inspect_tvl.py (sizes only, before the plan),
common.py (loaders, the weekly simulation, the bootstrap), selftest.py, checks.py/checks.json, fit.py/frozen.json/
fit_results.json, score.py/results.json/TABLES.md, posthoc.py/posthoc.json.
