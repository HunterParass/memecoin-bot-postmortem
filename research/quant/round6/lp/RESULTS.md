# Providing liquidity with idle SOL vs staking it (round 6, Nov 30 2026)

## The answer

1. **No. Providing liquidity did not beat staking.** Over the last 12 months (Dec 1 2025 - Nov 29 2026), holding
   JitoSOL turned 10 SOL into **10.54 SOL (+5.4%)**. None of the 5 set-ups picked in advance beat it in a way that
   counts (every p-value 0.19 or worse; the bar was 0.01).
2. **SOL-USDC only "won" because SOL halved ($134 to $71).** Half the money sat in dollars. Against the fair yardstick,
   just holding half SOL and half dollars (+43.5% in SOL), Kamino's managed vault lost 2 points and a tight +-5% range
   lost 52 points: 10 SOL became **8.57 SOL** (-$726 on $1,337). The pools paid 3-6% a year per working dollar; SOL's
   swings cost about 6%.
3. **JitoSOL-SOL pools pay about half of staking, or less:** +1.4% to +2.6% a year; Kamino's JitoSOL-SOL vault +1.8%,
   its mSOL-SOL vault +4.9%. Fees there are tiny (about 1% a year), and the pool keeps selling your JitoSOL for SOL
   as JitoSOL grows.
4. **Doing your own ranges is a lottery, not a yield.** The same +-5% range comes out anywhere from **-66% to +342%**
   depending on how crowded the pool is, which nobody can see in advance. The one bright spot (Raydium's old
   full-range pool, +20 points over holding half and half) came almost all from a 2-month fee surge (Aug-Sep 2026).
5. **It adds real risks:** exchange hacks (Raydium 2022 and Jun 2026, Crema 2022), LST crashes (mSOL -15% for a
   moment, Dec 2023), and a tax event at every re-center (a +-5% range needed about 11 a month).

**What it means for the owner:** keep idle SOL in JitoSOL (about +0.5 SOL a year on 10 SOL at today's rate). Providing
liquidity adds work, contract risk and tax paperwork, for no reliable gain. Wanting some dollars instead of SOL is a
separate choice (selling some SOL), not a liquidity strategy.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed (cb99d18) before any return was computed. Every choice (which pool, which
  range, which vault) was made on **T = Feb 1 - Nov 30 2025**, frozen in `frozen_choices.json` and committed
  (532d063). Then **S = Dec 1 2025 - Nov 29 2026 (364 days)** was scored once.
- **The money:** 10 SOL at the start. At the end it is valued as if swapped back to SOL, with every swap and network
  fee counted. Results are in SOL (your unit) and in dollars (the SOL value times SOL's price).
- **Your own positions (simulated, A and B):**
  - SOL's price every minute from Binance.
  - Each pool's daily fees and size from DefiLlama, keeping only the LPs' share of each fee (Orca 87%, Raydium 84%,
    Raydium's standard pool 88%).
  - The position's value follows the exact concentrated-liquidity formula.
  - A bot checks every hour. When the price has left the range, it closes, swaps back to 50/50 (paying the swap cost
    and a network fee) and reopens around the price.
- **The big unknown is your slice of the fees.** It is your liquidity divided by all the liquidity working at the
  price, and history doesn't show that. It was measured today from each pool's on-chain state (3 reads, an hour
  apart) as **C**: how many times more concentrated than "full range" the pool's money is (Orca SOL-USDC 14.0,
  Raydium SOL-USDC 8.3, the JitoSOL-SOL pools 1,800 and 2,800). Every result is shown with C halved (optimistic) and
  doubled (pessimistic), and with the **break-even C** at which it would have tied.
  - A check that C is sensible: today both SOL-USDC pools pay the same 4.0-4.4% a year per working dollar. Money
    moves between pools until that evens out.
- **Kamino vaults (real, C):** Kamino's own daily share price. Nothing simulated.
- **The test:** daily returns minus JitoSOL's (and, for SOL-USDC, minus the 50/50 hold's), resampled by whole weeks
  20,000 times. A contender needed p < 0.05/5 = **0.01**. Every other variant needed p < 0.05/22.

## Results (S: Dec 1 2025 - Nov 29 2026)

SOL: $133.72 to $71.39 (-46.6%).

### The benchmarks

| Benchmark | In SOL | In US$ | Worst month (SOL) | Dollars on 10 SOL ($1,337 at the start) |
|---|---|---|---|---|
| **Hold JitoSOL** | **+5.4%** | -43.7% | +0.4% (never lost) | -$585 |
| Hold SOL | 0.0% | -46.6% | 0.0% | -$623 |
| 50/50 SOL/USDC held | +43.5% | -23.4% | -19.0% (Aug 2026) | -$312 |

### The 5 contenders vs the bar

| Contender (chosen on T) | In SOL | In US$ | vs JitoSOL (log points) | p | vs 50/50 | p | Passes? |
|---|---|---|---|---|---|---|---|
| A8* Raydium CLMM SOL-USDC, +-5% range (your own, hourly bot) | **-14.3%** | -54.3% | -20.7 | 0.72 | -51.6 | 0.99 | no |
| B4* Raydium JitoSOL-SOL, full range (your own) | +2.6% | -45.2% | -2.6 | 1.00 | - | - | no |
| C1 Kamino SOL-USDC vault (CEz5ke) | +40.6% | -25.0% | +28.8 | 0.19 | -2.1 | 0.58 | no |
| C2 Kamino JitoSOL-SOL vault (HCntzq, the biggest) | +1.8% | -45.6% | -3.4 | 0.65 | - | - | no |
| C3 Kamino mSOL-SOL vault (2dczcM) | +4.9% | -44.0% | -0.5 | 0.71 | - | - | no |

None passes. The Kamino SOL-USDC vault's +40.6% in SOL is SOL's fall, not a yield: holding the same half-dollar mix
did slightly better (+43.5%).

### Every simulated variant (central; optimistic / pessimistic beside it)

| ID | Position | In SOL | Optimistic / pessimistic | In US$ | vs JitoSOL (p) | vs 50/50 (p) | Fees earned | Loss to price moves (IL) | Re-centers a month | Out of range | Break-even C (measured) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | Orca SOL-USDC, full range | +42.3% | +47.8% / +39.4% | -24.0% | +30.0 (0.16) | -0.9 (0.56) | 0.48 SOL | 0.68 SOL | 0 | 0% | any (14.0) |
| A2 | Orca SOL-USDC, +-25% | +35.0% | +85.7% / +13.8% | -27.9% | +24.8 (0.20) | -6.1 (0.67) | 4.02 SOL | 5.35 SOL | 0.4 | 0.0% | 52.9 (14.0) |
| A3 | Orca SOL-USDC, +-10% | +2.0% | +123.5% / -33.5% | -45.6% | -3.3 (0.52) | -34.2 (0.97) | 8.24 SOL | 12.37 SOL | 3.1 | 0.3% | 13.5 (14.0) |
| A4 | Orca SOL-USDC, +-5% | -23.0% | +259.9% / -68.0% | -58.9% | -31.4 (0.83) | -62.3 (1.00) | 13.40 SOL | 19.05 SOL | 10.9 | 0.9% | 11.7 (14.0) |
| A5 | Raydium SOL-USDC, full range | +42.7% | +48.6% / +39.6% | -23.8% | +30.3 (0.15) | -0.6 (0.54) | 0.51 SOL | 0.68 SOL | 0 | 0% | any (8.3) |
| A6 | Raydium SOL-USDC, +-25% | +38.4% | +94.9% / +15.2% | -26.1% | +27.3 (0.18) | -3.7 (0.60) | 4.29 SOL | 5.34 SOL | 0.4 | 0.0% | 33.6 (8.3) |
| A7 | Raydium SOL-USDC, +-10% | +7.7% | +147.7% / -31.6% | -42.5% | +2.2 (0.45) | -28.8 (0.93) | 8.51 SOL | 12.14 SOL | 3.1 | 0.3% | 8.5 (8.3) |
| **A8*** | Raydium SOL-USDC, +-5% | **-14.3%** | +342.2% / -66.3% | -54.3% | -20.7 (0.72) | -51.6 (0.99) | 13.49 SOL | 18.35 SOL | 10.9 | 0.9% | 7.4 (8.3) |
| A9 | Raydium standard pool SOL-USDC (0.25% fee, everyone full range) | +74.7% | (no C needed) | -6.7% | +50.6 (0.047) | +19.6 (0.0046) | 3.30 SOL | 0.68 SOL | 0 | 0% | - |
| B1 | Orca JitoSOL-SOL, full range | +2.6% | +2.7% / +2.6% | -45.2% | -2.6 (1.00) | - | 0.00 SOL | 0.00 SOL | 0 | 0% | 0.3 (1,802) |
| B2 | Orca JitoSOL-SOL, +-2% | +1.4% | +1.5% / +1.4% | -45.8% | -3.8 (1.00) | - | 0.01 SOL | 0.12 SOL | 0.2 | 0.0% | 23.6 (1,802) |
| B3 | Orca JitoSOL-SOL, +-0.5% | +1.4% | +1.7% / +1.1% | -45.8% | -3.8 (1.00) | - | 0.02 SOL | 0.13 SOL | 0.8 | 0.1% | 90.6 (1,802) |
| **B4*** | Raydium JitoSOL-SOL, full range | +2.6% | +2.7% / +2.6% | -45.2% | -2.6 (1.00) | - | 0.00 SOL | 0.00 SOL | 0 | 0% | 0.4 (2,827) |
| B5 | Raydium JitoSOL-SOL, +-2% | +1.4% | +1.5% / +1.3% | -45.8% | -3.8 (1.00) | - | 0.00 SOL | 0.12 SOL | 0.2 | 0.0% | 31.1 (2,827) |
| B6 | Raydium JitoSOL-SOL, +-0.5% | +1.4% | +1.6% / +1.1% | -45.9% | -3.8 (1.00) | - | 0.02 SOL | 0.13 SOL | 0.8 | 0.1% | 119.2 (2,827) |

How to read it:
- **Fees vs impermanent loss.** "Loss to price moves" is what each range lost against simply holding the tokens it
  started with, summed over re-centers. For every concentrated SOL-USDC range, the loss beat the fees (e.g. A8: 13.5
  SOL of fees, 18.4 SOL of loss on a position that started at 10 SOL).
- **Re-centers and their cost.** A +-5% range was re-centered 130 times (10.9 a month), about 0.0026 SOL each (0.34
  SOL in all). +-10%: 37 times (3.1 a month). +-25%: 5 times. Out of range: under 1% of minutes with an hourly bot.
- **Worst month:** Aug 2026 for every SOL-USDC position (SOL rose about 40%, from $73 to $103): -12% to -20% in SOL.
  JitoSOL-SOL positions never had a losing month (worst +0.1%); they just earn less.
- **Break-even C:** the pool's concentration at which the range would have tied JitoSOL. The tight Raydium ranges
  needed 7.4 (+-5%) and 8.5 (+-10%) against 8.3 measured, so their result against JitoSOL is a coin flip on an
  unmeasurable number. Against the fair 50/50 yardstick they needed 6.2-6.3: the pool would have had to be about 25%
  less crowded than measured.
- **JitoSOL-SOL** never comes close: to tie staking, a +-0.5% range would need the pool to be 20-24 times less
  crowded than it is.

### Why narrow SOL-USDC ranges lose: fees per working dollar vs the cost of SOL's swings

A range pays arbitrage traders about (SOL's variance / 8) per working dollar a year, the "loss-versus-rebalancing"
rate. Fees must beat it. Month by month (% a year; fees use the measured C):

| Month | Orca fees | Raydium fees | Raydium standard pool fees (C = 1) | Cost of SOL's swings |
|---|---|---|---|---|
| Dec 2025 | 3.4 | 3.3 | 8.3 | 5.7 |
| Jan 2026 | 3.5 | 3.4 | 13.9 | 5.6 |
| Feb 2026 | 6.3 | 3.1 | 19.4 | 13.0 |
| Mar 2026 | 4.4 | 3.9 | 11.8 | 6.5 |
| Apr 2026 | 3.5 | 3.2 | 11.0 | 3.3 |
| May 2026 | 2.8 | 3.1 | 14.3 | 2.9 |
| Jun 2026 | 4.8 | 5.8 | 40.5 | 8.4 |
| Jul 2026 | 2.9 | 3.6 | 20.0 | 2.9 |
| Aug 2026 | 4.3 | 5.0 | 53.3 | 4.9 |
| Sep 2026 | 4.7 | 6.2 | 104.5 | 4.4 |
| Oct 2026 | 3.3 | 4.8 | 14.7 | 3.9 |
| Nov 2026 | 4.0 | 5.3 | 15.3 | 6.8 |

The concentrated pools paid less than the swings cost in most months, so the tighter the range, the faster it lost.
Raydium's old standard pool (0.25% fee, everyone full range) paid more. That is why A9 looks good, **but**:
- of its +19.6 points over the 50/50 hold, **+18.8 came from Jun-Sep 2026**, when that pool's fees jumped to 46-119%
  a year (its TVL also tripled in Sep). Without those 4 months: +0.8 points.
- p = 0.0046 against the 50/50 hold and 0.047 against JitoSOL: short of the 0.05/22 = 0.0023 a non-contender needed.
- In the choice period it also beat the 50/50 hold (+14.5 points, Feb-Nov 2025), but it was not the frozen pick: the
  rule picked A8. Worth a look in a future round (section "Honesty"), not money.

### Kamino vaults (real history)

| Vault | Pair, pool, current range | TVL Dec 2025 -> Nov 2026 | In SOL | In US$ | vs JitoSOL (p) | Fees collected | Holding its starting tokens | Vault | Loss to price moves, re-centering and Kamino's cut |
|---|---|---|---|---|---|---|---|---|---|
| **C1** CEz5ke | SOL-USDC, Raydium 0.02% pool, ~$35-104 | $0.99M -> $0.23M | +40.6% | -25.0% | +28.8 (0.19) | +13.4% | -16.6% | -26.0% | 22.7% |
| C-other 5EfeGn | SOL-USDC, Orca 0.02% pool, ~$35-104 | $0.10M -> $0.08M | +33.4% | -28.8% | +23.6 (0.25) | +10.9% | -17.1% | -29.7% | 23.5% |
| **C2** HCntzq | JitoSOL-SOL, Orca (pool of B1-B3), 0.2% range | $17.1M -> $3.9M | +1.8% | -45.6% | -3.4 (0.65) | +0.5% | -47.4% | -46.4% | -0.5% |
| C-other 4Zuhh9 | JitoSOL-SOL | $6.7M -> $0.7M | +2.0% | -45.6% | -3.3 (0.68) | +0.5% | -47.1% | -46.3% | -0.3% |
| C-other 5QgwaB | JitoSOL-SOL, Raydium (pool of B4-B6), 0.1% range | $3.5M -> $1.0M | +3.1% | -45.0% | -2.2 (0.997) | +0.8% | -47.4% | -45.7% | -0.8% |
| C-other 2QHM5U | JitoSOL-SOL (deprecated, emptied Oct 9 2026) | $0.24M -> 0 | +1.2% | -46.0% | -4.1 (1.00) | +0.2% | - | - | - |
| **C3** 2dczcM | mSOL-SOL, Raydium, 0.2% range | $4.9M -> $0.5M | +4.9% | -44.0% | -0.5 (0.71) | +1.0% | -45.6% | -44.8% | 0.2% |

Fees, holding and loss are in US$, as a share of the start (from Kamino's own fee counters). Ranges are today's, read
from the chain. Most of these vaults shrank 3-10 times in a year.
- The SOL-USDC vault earned 13.4% in fees and lost 22.7% to price moves: it ended 9 points behind just holding its
  tokens, in dollars.
- The JitoSOL-SOL vault began S holding 99.9% SOL: JitoSOL's value had grown past its narrow range, so that part of the
  money earned no staking. That is the LST pair's built-in problem: the pool sells the token that grows.

### Dollars and SOL on 10 SOL (S)

| Strategy | SOL after the year | Gain in SOL | Gain in US$ (start $1,337) | The SOL gain at today's $71 |
|---|---|---|---|---|
| **Hold JitoSOL** | 10.54 | **+0.54** | -$585 | +$38 |
| Hold SOL | 10.00 | 0 | -$623 | $0 |
| 50/50 SOL/USDC held | 14.35 | +4.35 | -$312 | +$311 |
| A8 your own +-5% SOL-USDC range | 8.57 | **-1.43** | -$726 | -$102 |
| B4 your own JitoSOL-SOL, full range | 10.27 | +0.27 | -$604 | +$19 |
| C1 Kamino SOL-USDC vault | 14.06 | +4.06 | -$334 | +$290 |
| C2 Kamino JitoSOL-SOL vault | 10.18 | +0.18 | -$610 | +$13 |
| C3 Kamino mSOL-SOL vault | 10.49 | +0.49 | -$588 | +$35 |

### Month by month in SOL (%)

| Month | JitoSOL | 50/50 held | A8 (+-5%) | B4 | C1 Kamino SOL-USDC | C2 Kamino JitoSOL-SOL | C3 Kamino mSOL-SOL |
|---|---|---|---|---|---|---|---|
| Dec 2025 | +0.45 | +3.61 | -5.96 | +0.22 | +6.51 | +0.13 | +0.22 |
| Jan 2026 | +0.51 | +9.35 | +5.11 | +0.25 | +10.37 | +0.27 | +0.39 |
| Feb 2026 | +0.43 | +14.06 | -11.28 | +0.22 | +11.09 | +0.11 | +0.43 |
| Mar 2026 | +0.49 | +0.85 | -3.53 | +0.25 | +1.77 | +0.17 | +0.46 |
| Apr 2026 | +0.45 | +0.08 | -1.60 | +0.23 | +0.85 | +0.17 | +0.57 |
| May 2026 | +0.48 | +0.49 | -0.64 | +0.24 | +1.14 | +0.25 | +0.59 |
| Jun 2026 | +0.43 | +7.36 | -2.99 | +0.22 | +8.69 | +0.16 | +0.45 |
| Jul 2026 | +0.44 | +0.71 | +4.04 | +0.22 | +1.31 | +0.06 | +0.39 |
| Aug 2026 | +0.42 | -18.96 | -13.04 | +0.21 | -19.97 | +0.12 | +0.45 |
| Sep 2026 | +0.38 | -7.20 | -1.95 | +0.19 | -9.05 | +0.05 | +0.31 |
| Oct 2026 | +0.40 | +12.55 | +16.46 | +0.20 | +14.20 | +0.23 | +0.43 |
| Nov 2026 | +0.36 | +19.68 | +3.36 | +0.18 | +13.28 | +0.07 | +0.11 |

### The choice period (T, Feb-Nov 2025, 303 days), for comparison

SOL fell from $232 to $133. JitoSOL +6.0% in SOL, 50/50 hold +36.6%.

| Variant (central) | In SOL | vs JitoSOL | vs 50/50 | Then on S |
|---|---|---|---|---|
| A5 Raydium full range | +42.5% | +29.6 | +4.2 | -0.6 vs 50/50 |
| A6 Raydium +-25% | +59.1% | +40.6 | +15.2 | -3.7 |
| A7 Raydium +-10% | +57.8% | +39.8 | +14.4 | -28.8 |
| **A8 Raydium +-5% (picked)** | **+101.2%** | +64.1 | **+38.7** | **-51.6** |
| A9 Raydium standard pool | +58.0% | +39.9 | +14.5 | +19.6 |
| B4 Raydium JitoSOL-SOL full (picked) | +2.9% | -2.9 | - | -2.6 vs JitoSOL |
| B5, B6 (+-2%, +-0.5%) | +1.6%, +1.8% | -4.3, -4.1 | - | -3.8, -3.8 |

The tight range that looked best on T was among the worst on S. Its T result also hung on C (pessimistic -63% on T).
Orca's variants could not be judged on T: DefiLlama's Orca history was frozen for 8 months (Amendment 2).

### Meteora DLMM (described, not scored)

Meteora publishes daily fees but no history of pool size or of the liquidity near the price, so a position can't be
estimated. Its history starts in Jul 2025.
- **SOL-USDC (bin step 4, $3.0M today):** $1.3-1.4M of fees a quarter in H2 2025, $0.5-1.2M a quarter in 2026; today
  72.5% a year on TVL before the protocol's 5%. A high fee rate per dollar, with the same swing cost (and LPs there
  move bins by hand or by bot).
- **JitoSOL-SOL (bin step 1, $0.76M):** fees fell from $26k a quarter (Q4 2025) to $1.3k (Oct-Nov 2026): 0.4% a year
  on TVL today.
- **Meteora's "dynamic vaults"** are single-token lending vaults, not ranges: lending was round 4's subject (Kamino SOL
  lending 5.4% a year over 2 years, below staking).

## Compared with staking, holding SOL and the memecoin rule

| | A year on 10 SOL, in SOL | Risk |
|---|---|---|
| **Staking (JitoSOL)** | **+0.54 SOL** (5.4%; 4.8% at today's rate) | low: the stake pool's contract |
| Holding SOL | 0 | none beyond SOL's price |
| Best LST liquidity (Kamino mSOL-SOL vault) | +0.49 SOL | staking's risks plus the vault's and the exchange's |
| Kamino JitoSOL-SOL vault, or your own JitoSOL-SOL range | +0.14 to +0.27 SOL | the same, plus depegs |
| SOL-USDC, managed vault | +4.06 SOL this year, but -$334; it would lose SOL in a year SOL rises | half your SOL becomes dollars; hacks |
| SOL-USDC, your own +-5% range | -1.43 SOL (-14%) | all the above, plus a bot and a hot wallet |
| The memecoin rule (paper) | about -5% a trade, every trade | high |

The worst LP set-up lost about 14% in a year; the memecoin rule loses about that in three trades. Both lose to doing
nothing clever with the SOL.

## What it would take in practice (described, nothing done)

- **A Kamino vault:** connect a wallet to Kamino's app, pick the vault, deposit SOL (it can swap half for you), and
  later withdraw. About 10 minutes, two transactions, then nothing to do. Your SOL is exposed to Kamino's contracts
  and the exchange the vault uses.
- **Your own range on Orca or Raydium:** swap half the SOL for USDC (or JitoSOL), open a position with a price range,
  deposit both. When the price leaves the range, close the position, collect the fees, swap back to 50/50 and open a
  new one: about 4 transactions each time. At +-5% that was ~11 times a month in the scored year (15 in 2025), so in
  practice a bot, which means
  a hot wallet holding the money and a key on a server: a new security risk on top.
- **JitoSOL instead:** one swap on Jupiter, then nothing (round 4).

## Risks in plain words (with real incidents)

**1. The exchange's or vault's code, or its admin keys.** Your deposit sits in a program. If it is broken or its keys
are stolen, LPs lose.
- **Raydium, Dec 16 2022:** an attacker stole the pool owner key (malware) and drained 8 pools of about $4.4M of LP
  funds ([The Block](https://www.theblock.co/post/195712/solana-based-exchange-raydium-suffers-2-million-exploit),
  [CertiK](https://www.certik.com/blog/raydium-protocol-exploit-incident-analysis)).
- **Raydium, Jun 10 2026:** five old, retired pools drained of $1.34M through a bug in the legacy AMM program;
  Raydium's treasury covered it, current pools were not affected
  ([BeInCrypto](https://beincrypto.com/raydium-exploit-legacy-pools-drained/),
  [CoinPaprika](https://coinpaprika.com/news/raydium-loses-134m-exploit-deprecated-solana/)).
- **Crema Finance, Jul 2 2022:** a Solana concentrated-liquidity exchange (the same design as Orca's and Raydium's)
  lost about $8.8M: a fake price-tick account plus a flash loan let the attacker claim huge "fees"; most was returned
  for a $1.68M bounty ([CoinDesk](https://www.coindesk.com/tech/2022/07/04/solana-defi-protocol-crema-loses-88m-in-exploit),
  [Halborn](https://halborn.com/explained-the-crema-finance-hack-july-2022/)).
- **Drift, Apr 1 2026** (a perp exchange, round 4): admin keys taken, ~$285M of deposits frozen and lost. Any vault
  that parks money on another protocol carries that protocol's risk too.
- **DefiTuna, Jul 2026:** a leveraged-LP protocol built on Orca was left with $580k of bad debt
  ([SigintZero](https://sigintzero.com/blog/defituna-580k-lending-exploit)).
- **Kamino's liquidity vaults:** no exploit found. Kamino reports no bad debt and no depositor loss through 2026's
  incidents (its own claim, [Blockworks Q2 2026](https://blockworks.com/api/investor-report/kamino-token-holder-report-q2-2026/pdf)).
  The vaults are shrinking: the biggest JitoSOL-SOL vault went from ~$48M (Feb 2025) to ~$4M today.

**2. LST depegs (for JitoSOL-SOL or mSOL-SOL pools).** In a panic, holders dump the LST into these pools. The pool
buys it from them, so the LP ends up holding the falling token.
- **mSOL, Dec 2023:** one wallet sold ~68,500 mSOL (~$8M) in minutes; mSOL traded ~15% under its value on DEXes for
  a short time, causing liquidations
  ([Solana Compass / Lightspeed](https://solanacompass.com/learn/Lightspeed/the-marginfi-vs-solend-debate-lessons-from-msols-depeg)).
- The discount closes as arbitrageurs redeem, but an LP who must exit during it sells at the bottom.

**3. The price itself (SOL-USDC).** Half the money is in dollars. In SOL terms you win when SOL falls and lose when it
rises. A concentrated range is also a bet that SOL stays calm: big moves turn into realized losses at each re-center.

**4. Who you trade against.** Most SOL-USDC trading on Solana now goes to "prop AMMs" (HumidiFi, SolFi, BisonFi...),
private market makers outside LPs can't join: one report puts them at ~71% of Solana DEX volume in Feb 2026, HumidiFi
alone at 64% of SOL/USDC volume on Oct 28 2025
([Messari](https://messari.io/report/solana-dex-winners-all-about-order-flow),
[Blockworks](https://blockworks.com/news/solanas-proprietary-amms)). Public pools keep a large share of the
arbitrage flow, which is what costs LPs money.

**5. Running it.** A missed re-center, a failed transaction in a fast market, or a bot bug leaves the range idle.

**Tax (no country assumed).** In many places every swap is a disposal: swapping SOL for USDC or JitoSOL to enter,
every re-center (close, swap, reopen), every reward token sold, and the exit. A +-5% range re-centered 130 times in
the scored year: 130 taxable swaps on top of the fee income, which may itself be income when earned. Ask a tax
professional where you live before trying any of this; a staked LST is usually one swap in and one out.

## Prior research

- **Loesch, Hindman, Richardson and Welch (2021), "Impermanent Loss in Uniswap v3"** ([arXiv 2111.09192](https://arxiv.org/abs/2111.09192)):
  on 17 Uniswap v3 pools (Ethereum; 43% of its TVL), May 5 - Sep 20 2021, LPs earned $199.3M of fees but lost $260.1M
  to impermanent loss: $60.8M worse off than just holding, and about half of LPs (49.5%) lost money that way.
- **Loss-versus-rebalancing:** Milionis, Moallemi, Roughgarden and Zhang ([arXiv 2208.06046](https://arxiv.org/abs/2208.06046))
  show an LP pays arbitrageurs about variance / 8 of its money per unit time (more for narrow ranges); fees must beat
  that. The "fee vs swings" table above uses it.
- **Solana-specific:** no peer-reviewed study of LP returns on Orca, Raydium or Meteora was found. The closest:
  Bitquery's 4-week study of tokenized-stock pools on Solana (Orca +24% a year, Raydium CLMM +11%, Meteora DLMM -37%
  net for LPs) ([Bitquery](https://bitquery.io/investigations/tokenized-stocks-liquidity-pools-lp-returns)); a
  different pair and a short window. This study's Kamino rows are the longest real record of managed SOL LP found.

## Honesty: what was tried, and what was seen when

- **Variants:** 15 simulated (A1-A9, B1-B6), each in 3 brackets; 7 Kamino vaults (3 contenders, 4 others); k = 5
  contenders, k_all = 22. Every one is reported above.
- **Order of work (UTC, Nov 30):** probing the sources' names, sizes and date ranges (no yields printed; one probe
  showed 2 days of one vault's Nov 2025 fee rate, inside T); the plan committed at 15:04; downloads; the data checks;
  Amendments 1-4 (15:14-15:23) before anything of S was read; trial runs of T while waiting for the hourly reads of C
  (15:05, 16:07, 17:08); the choices frozen and committed at 17:08; S scored once; Amendment 5 after S, for one
  non-contender's broken data.
- **Amendments** (PLAN.md has the full table):
  1. Only the LPs' share of each fee is counted (DefiLlama's fee yields include the exchanges' cut).
  2. DefiLlama's Orca history is frozen (the same numbers every day) from Mar 25 to Nov 25 2025, so Orca's variants
     were left out of the choice; on S Orca's data is live and they are reported.
  3. Kamino's daily rows are end-of-day values (its SOL price matched Binance's a day later), so they were shifted.
  4. Two descriptive additions: the fee-vs-swings table and the vaults' pools and ranges.
  5. After scoring: a deprecated vault (not a contender) was emptied in Oct 2026 and Kamino then reported a fake share
     price (+18,186x); it is now treated as closed. Nothing else changed.
- **The choice rule picked the most leveraged range** (A8, +-5%) because it looked best on T, where its result rested
  on the measured C. The one variant that needs no guess about C (A9) beat the 50/50 hold in both periods. It was
  reported, not promoted: picking it now would be choosing after seeing S.
- **Not opened:** research/quant/pool-lp/, the bot's data, journals, research/shadow*. Two things touched memecoins
  in passing: one pool listing printed the names and TVL of memecoin pools on Raydium (no returns, nothing from the
  bot), and ideas.md (read first, as CLAUDE.md requires) holds notes on earlier memecoin studies. No BOOST-rule
  outcome after Oct 17 was seen and nothing here uses either. Nothing for research/EXPOSURE_LOG.md.

## Limits

- **The fee share (C) is a snapshot from today** applied to two years. Today it checks out (both SOL-USDC pools pay the
  same per working dollar), but C changes as LPs come and go. The brackets (C halved or doubled) and the break-even
  column are the honest range: for tight SOL-USDC ranges it spans a loss to a large gain.
- **Pool data is DefiLlama's daily snapshot** of each pool's trailing-24-hour fees. It was frozen for Orca for most of
  2025, and it shows a fee surge in Raydium's standard pool in Jun-Sep 2026 that couldn't be checked against a second
  source.
- **Binance's SOL price stands in for the pool's price.** The pools follow it within seconds through arbitrage.
- **JitoSOL-SOL's price is JitoSOL's smooth daily value.** The pool's small wobbles around it were not modelled. They
  would add a little fee income and a few more re-centers.
- **The bot is perfect:** every hourly check happens, every transaction lands. Real ones miss and pay priority fees
  in busy markets.
- **One year, one market:** SOL fell 47%. In a year SOL rises, every SOL-USDC row loses SOL instead.
- **Not modelled:** taxes, the owner's time, the rent deposit for position accounts (refundable), Kamino farm rewards
  (none were paid outside the share price), mSOL as a simulated pair (no precise daily value history; the Kamino
  mSOL-SOL vault covers it), Meteora's pools (no size history).

## Sources

**Data (all public, no key):**
- DefiLlama yields: `https://yields.llama.fi/pools`, `https://yields.llama.fi/chart/{pool}` (Orca a5c85bc8,
  923d43c8; Raydium 709f121d, 12edc6f3, ce89c76d).
- Binance SOLUSDT 1-minute candles: `https://data.binance.vision/data/spot/monthly/klines/SOLUSDT/1m/` (and daily).
- Jito: `POST https://kobe.mainnet.jito.network/api/v1/stake_pool_stats`.
- Kamino: `https://api.kamino.finance/strategies`, `/v2/strategies/{address}/history`,
  `/strategies/{address}/metrics/history`.
- Orca: `https://api.orca.so/v2/solana/pools`. Raydium: `https://api-v3.raydium.io/pools/info/mint`.
- Meteora: `https://dlmm.datapi.meteora.ag/pools`, `/pools/{address}/volume/history`.
- The chain (pool and vault accounts): `https://api.mainnet-beta.solana.com`.

**Fee splits:** [Raydium protocol fees](https://docs.raydium.io/raydium/protocol/the-ray-token/protocol-fees) (84% to
LPs on concentrated pools, 88% on the standard AMM); Orca's 13% read from the pool account (protocolFeeRate 1300).
Raydium's own docs use the same break-even rule as here: ~80% volatility needs ~8% fees a year
([Raydium, impermanent loss](https://docs.raydium.io/algorithms/impermanent-loss)).

**Research and incidents:** linked in the sections above (arXiv 2111.09192, arXiv 2208.06046, Bitquery, Messari,
Blockworks, The Block, CertiK, CoinDesk, Halborn, BeInCrypto, CoinPaprika, SigintZero, Solana Compass). Round 4's
staking and lending numbers: research/quant/round4/beyond/RESULTS.md.

## Files and how to rerun

| File | What it holds |
|---|---|
| PLAN.md | the plan, committed before any return, with its Amendments table |
| fetch.py | downloads every public source into a scratch folder (~500 requests at ~1 a second; snapshots with `snap`) |
| kamino_range.py | reads each Kamino vault's pool and current range from the chain |
| lp.py | loaders, the position simulator, Kamino vaults, benchmarks, the bootstrap; `measure`, `train`, `score` |
| selftest.py | checks the simulator against hand-worked formulas on made-up prices |
| report.py | prints the tables in this file from results.json |
| measure.json | data checks and the concentration reads |
| train_results.json, frozen_choices.json | period T: every variant, the Kamino candidates, the frozen choices |
| results.json | period S: every number in this file |
| probe_*.py | the listings used before the plan (no yields printed) |

```
RAW=/path/to/scratch/r6lp
PY=/home/user/ClaudeBot/.venv/bin/python
$PY -I research/quant/round6/lp/fetch.py --raw $RAW llama binance jito kamino meteora
$PY -I research/quant/round6/lp/fetch.py --raw $RAW snap            # 3 times, an hour apart
$PY -I research/quant/round6/lp/fetch.py --raw $RAW --kamino-metrics <vault,...>
$PY -I research/quant/round6/lp/kamino_range.py --raw $RAW <vault> ...
$PY -I research/quant/round6/lp/selftest.py
$PY -I research/quant/round6/lp/lp.py --raw $RAW measure
$PY -I research/quant/round6/lp/lp.py --raw $RAW train
$PY -I research/quant/round6/lp/lp.py --raw $RAW score
$PY -I research/quant/round6/lp/report.py --raw $RAW
```
