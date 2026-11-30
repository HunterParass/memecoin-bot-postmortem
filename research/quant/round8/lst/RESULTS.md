# Results: buying liquid staking tokens below their value (round 8)

## The answer

1. **No. Buying LSTs below their value does not beat just holding JitoSOL.** Every big LST trades a hair under what
   its pool pays out for it, about **0.04-0.10%**. Collecting that gap costs more: about 0.1% in swap fees, the pool's
   0.1-0.2% unstake fee, and 2-3 days of waiting.
2. **Today (live quotes for 10 and 20 SOL, 37 checks over 3 hours on Nov 30):** buying any of 13 LSTs and
   redeeming it **lost 0.05% to 0.18%** every time. The instant routes lost 0.03% to 0.7%. **0 of 1,813 checks
   showed a gain.**
3. **Last 12 months (Dec 2025 - Nov 2026), scored once with rules fixed in advance:** against holding JitoSOL (which
   itself grew 10 SOL to **10.54 SOL**), the three rules came out **-0.35 SOL, -0.54 SOL and +0.01 SOL** on 10 SOL. None
   passed (P = 1.00, 0.95, 0.22; the bar was 0.01).
4. **Big discounts are rare, short and mostly in small LSTs.** In the free price history, the big four (JitoSOL, mSOL,
   jupSOL, bSOL) almost never sat 1% or more under value (0.02-0.05% of hours in the last year). The deeper "depegs"
   (2-5%) were in small LSTs, lasted hours, and were mostly gone by the next day: a patient buyer got **-0.3% to
   +0.25%**.
   That free history is itself off by 0.2-0.5% often (more in fast markets), so some of these dips may not be real.
5. **The risks sit on the wrong side.** Each trade locks your SOL for 2-3 days and adds two more contracts (the other
   pool and the router). The only time a discount is big is when people fear something is wrong with that pool.

**What it means for the owner.** Keep idle SOL in JitoSOL (or any big LST) and leave it there. The gap between price
and value is real but tiny, and arbitrage bots and Sanctum's routers already close it at a size and speed you can't
match. On $2,000 the best rule would have added about **$1.50 in a year**; the other two lost **$37 and $58**.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed (4d019d2, 18:38 UTC) before any price history was downloaded. Two
  amendments, both before any score-year price was read, are in its Amendments table: the value source (18:58) and a
  data-quality filter (19:04). The thresholds were chosen on Jan 2024 - Nov 2025 and committed in frozen.json
  (21690df, 19:04:23 UTC). The score year was then read once (334e069, 19:04:57 UTC).
- **Value (what the pool pays out per token).** JitoSOL: Jito's own daily pool value (TVL / supply). Other LSTs:
  Kamino's oracle price of the LST divided by its oracle price of JitoSOL, times Jito's value. Checked against the
  pools' own accounts today: within 1.4 bps (one day of staking growth); and Kamino's JitoSOL against Jito's own:
  median 1.4 bps apart.
- **DEX price, history.** No keyless source has real DEX prices for LSTs over years: GeckoTerminal is excluded by the
  brief, CoinGecko's keyless API keeps only 365 days, Pyth's history now needs a key, Birdeye needs a key, Sanctum's
  public value API is months stale. The only one left is DefiLlama's hourly USD prices (LST price / SOL price). It is
  an aggregate, not a 10-SOL fill, and it lags in fast markets: its "discount" follows SOL's last-hour move
  (correlation +0.27 to +0.41). In the fit period 14% of JitoSOL's hourly readings showed a "discount" over 0.3% and 6%
  a premium over 0.3%, and at times JitoSOL read 3-6% ABOVE its value for hours, which is impossible (anyone can mint
  JitoSOL at value). So readings taken while SOL moved 0.5%+ in the hour, or reading 0.3%+ above value, were dropped
  (29-49% of hours). Against today's real quotes, DefiLlama was off by up to -0.7% / +0.5% at a given moment.
- **DEX price, today.** A live sample every 5 minutes: Jupiter's public quote API buying each LST with 10 and 20 SOL,
  selling it straight back (best route, and instant-unstake venues only), and swapping ~10 SOL of JitoSOL into it;
  each pool's value and fees read from its on-chain account (public RPC) in the same sweep.
- **The money.** 10 SOL held as JitoSOL. A trade swaps JitoSOL into the cheap LST (2 legs at 0.05% each), then either
  unstakes it (the pool's fee, 2.5 days locked earning nothing) and deposits the SOL back into JitoSOL, or swaps back.
  Network fees 0.001 SOL a round trip. Everything is counted in JitoSOL, so "holding JitoSOL" is exactly zero.
- **Variants (k = 5):** (1) buy when its discount beyond JitoSOL's is >= X, unstake; (2) the same, swap back when
  the gap closes to X/4 (or after 30 days); (3) rotate: always hold whichever of the big four is cheapest relative
  to its value, switching when the gap is >= X; (4) the depeg-event study; (5) instant unstake (live only, no public
  fee history exists).
- **Bar:** beat holding JitoSOL with P < 0.01 (block bootstrap over weeks), trades in 4+ weeks, and beat 95% of the
  same trades placed at random times.

## Results

### Score year (Dec 1 2025 - Nov 29 2026), thresholds frozen on Jan 2024 - Nov 2025

| variant | threshold | trades | weeks | mean a trade | losing trades | extra over JitoSOL | extra SOL on 10 SOL | P | random-time runs as good | at 0.25% a swap leg (after the verdict) | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 buy + unstake | 0.25% | 21 | 18 | -0.16% | 18 | -3.28% | **-0.345** | 1.000 | 0% | -11.1% | no |
| 2 buy + swap back | 0.25% | 28 | 17 | -0.19% | 19 | -5.12% | **-0.539** | 0.947 | 18% | -24.2% | no |
| 3 rotate | 0.50% | 1 | 1 | - | 0 | +0.13% | **+0.014** | 0.219 | 3% | -0.7% | no |

- Rules 1 and 2 bought mSOL 47 times out of 49. mSOL normally sits further under its value than JitoSOL (median
  0.17% against 0.08% in the score year; Marinade's unstake fee is 0.2%, twice the others'), and at the fills the gap
  was a median 0.20% (rule 1). The 0.25% trigger is below the ~0.35% it costs to collect it (two swap legs 0.1%,
  mSOL's fee 0.2%, network and the lock ~0.05%). The same trades at random times did even worse (median -5.4% and
  -5.7%): the signal finds real gaps, they are just smaller than the cost.
- Rule 3 switched once (into mSOL at a 0.46% gap, Oct 4 2026) and held it: +0.13%, one trade, nothing to test.
- The fit period had looked mildly positive for the chosen settings (+1.1%, +1.6% and +2.3% over 23 months, on 7,
  9 and 3 trades; fit_results.json). It did not carry over.

### How often, how deep, how long (hourly readings that pass the filter)

#### Fit period (Jan 2024 - Nov 2025)

| LST | hours | cost line (bps) | share of hours above it, 2 readings in a row | at 1%+ | at 2%+ | median (bps) | 95th pct | max | longest run above (h) | unfiltered share above |
|---|---|---|---|---|---|---|---|---|---|---|
| JitoSOL | 8,707 | 20 | 3.2% | 0.29% | 0.05% | +8.9 | +42 | +804 | 5 | 8.3% |
| mSOL | 8,930 | 30 | 0.5% | 0.12% | 0.02% | +9.3 | +34 | +585 | 3 | 2.5% |
| jupSOL | 7,123 | 20 | 3.1% | 0.14% | 0.03% | +7.2 | +32 | +729 | 7 | 6.7% |
| bSOL | 7,217 | 20 | 4.8% | 0.37% | 0.04% | +9.6 | +45 | +690 | 6 | 10.8% |
| dSOL | 3,108 | 20 | 8.5% | 2.48% | 1.19% | +13.2 | +53 | +993 | 7 | 13.0% |
| hSOL | 2,690 | 20 | 1.3% | 1.82% | 0.93% | +7.2 | +52 | +1217 | 4 | 4.0% |
| vSOL | 2,665 | 20 | 3.9% | 2.89% | 1.84% | +10.0 | +61 | +1298 | 4 | 8.3% |
| bnSOL | 4,901 | 20 | 6.4% | 0.22% | 0.02% | +10.5 | +40 | +229 | 7 | 12.7% |
| JSOL | 425 | 48 | 0.2% | 1.65% | 0.24% | +40.9 | +84 | +453 | 2 | 0.5% |
| pSOL | 1,979 | 20 | 2.0% | 0.05% | 0.00% | +10.6 | +28 | +112 | 4 | 4.9% |
| bbSOL | 5,301 | 20 | 1.0% | 0.09% | 0.04% | +4.1 | +24 | +559 | 3 | 2.5% |
| dfdvSOL | 153 | 20 | 16.3% | 20.26% | 18.95% | +13.2 | +530 | +735 | 5 | 20.9% |

#### Score year (Dec 2025 - Nov 2026)

| LST | hours | cost line (bps) | share of hours above it, 2 readings in a row | at 1%+ | at 2%+ | median (bps) | 95th pct | max | longest run above (h) | unfiltered share above |
|---|---|---|---|---|---|---|---|---|---|---|
| JitoSOL | 6,190 | 20 | 1.0% | 0.02% | 0.00% | +8.3 | +22 | +106 | 4 | 2.1% |
| mSOL | 6,180 | 30 | 1.6% | 0.02% | 0.00% | +16.8 | +36 | +131 | 9 | 3.4% |
| jupSOL | 6,145 | 20 | 1.1% | 0.02% | 0.00% | +6.6 | +25 | +110 | 4 | 2.9% |
| bSOL | 5,811 | 20 | 1.1% | 0.05% | 0.02% | +6.0 | +25 | +690 | 4 | 2.8% |
| dSOL | 5,740 | 20 | 5.4% | 1.79% | 0.82% | +9.4 | +48 | +1435 | 8 | 8.9% |
| hSOL | 5,409 | 20 | 5.5% | 2.14% | 1.13% | +8.7 | +51 | +4054 | 12 | 8.4% |
| vSOL | 5,565 | 20 | 2.5% | 1.06% | 0.50% | +5.1 | +35 | +4054 | 5 | 5.2% |
| bnSOL | 6,174 | 20 | 5.8% | 0.03% | 0.00% | +10.1 | +32 | +107 | 20 | 10.5% |
| JSOL | 5,696 | 48 | 4.8% | 2.39% | 0.32% | +35.4 | +71 | +561 | 12 | 7.0% |
| pSOL | 5,929 | 20 | 3.4% | 1.16% | 0.44% | +9.3 | +36 | +1088 | 7 | 6.2% |
| bbSOL | 6,134 | 20 | 11.1% | 0.05% | 0.00% | +8.9 | +39 | +159 | 23 | 15.0% |
| dfdvSOL | 571 | 20 | 4.7% | 0.18% | 0.18% | +4.8 | +47 | +498 | 5 | 7.4% |

The "cost line" is what a SOL holder pays to buy and unstake (one swap leg, the pool's fee, network, the lock). For the
big four, readings 1%+ under value were 0.02-0.05% of hours in the score year (about 1-3 hours in a year), and runs
above the cost line lasted at most 4-9 hours. Small LSTs (dSOL, hSOL, vSOL, pSOL, JSOL) show more and deeper dips, but
their DefiLlama prices are the least reliable (thin trading): the single worst readings (40% for hSOL and vSOL, in the
same hour) are bad prints, and JSOL's own unstake fee is 0.38%. DefiLlama also reads mSOL about 0.1% lower than the
live quotes do (score-year median 0.17% under value; live 0.07%), so even the medians are only roughly right.

### The depeg-event study (variant 4: days whose median discount was 2%+)

| period | LST | days | peak daily median (bps) | peak hour (bps) | hours at 2%+ | next day's median (bps) | buyer vs SOL (bps) | buyer vs JitoSOL (bps) |
|---|---|---|---|---|---|---|---|---|
| fit, filtered | dSOL | 2025-10-01 - 2025-10-02 | +480 | +500 | 17 | 479.6 | 483.1 | 478.8 |
| fit, filtered | dfdvSOL | 2025-09-29 - 2025-10-01 | +508 | +735 | 28 | -18.8 | -38.5 | -50.9 |
| fit, unfiltered | dSOL | 2025-10-02 - 2025-10-02 | +468 | +523 | 14 | 7.2 | -12.6 | -19.4 |
| fit, unfiltered | hSOL | 2025-01-18 - 2025-01-22 | +721 | +1120 | 42 | 720.8 | 755.8 | 708.7 |
| fit, unfiltered | hSOL | 2025-10-01 - 2025-10-01 | +292 | +384 | 7 | 322.9 | 313.4 | 308.7 |
| fit, unfiltered | vSOL | 2024-12-10 - 2024-12-15 | +246 | +515 | 11 | 97.3 | 78.3 | 66.9 |
| fit, unfiltered | vSOL | 2025-01-04 - 2025-01-04 | +266 | +297 | 5 | 8.3 | -11.5 | -30.1 |
| fit, unfiltered | vSOL | 2025-01-19 - 2025-01-22 | +756 | +1152 | 40 | 135.3 | 117.2 | 81.9 |
| fit, unfiltered | vSOL | 2025-02-04 - 2025-02-04 | +244 | +371 | 5 | 10.1 | -9.7 | -29.5 |
| fit, unfiltered | vSOL | 2025-10-01 - 2025-10-01 | +314 | +563 | 7 | 338.5 | 330.0 | 325.3 |
| fit, unfiltered | dfdvSOL | 2025-09-29 - 2025-10-02 | +485 | +735 | 46 | -120.8 | -139.0 | -151.0 |
| score, filtered | dSOL | 2026-02-20 - 2026-02-20 | +310 | +429 | 14 | 44.5 | 24.9 | 13.4 |
| score, filtered | hSOL | 2026-02-20 - 2026-02-20 | +224 | +354 | 13 | 4.3 | -15.4 | -26.8 |
| score, filtered | hSOL | 2026-08-02 - 2026-08-02 | +276 | +370 | 12 | 3.6 | -16.1 | -26.1 |
| score, unfiltered | hSOL | 2026-08-02 - 2026-08-02 | +268 | +370 | 14 | -2.2 | -21.9 | -32.2 |

- **Dec 2023, mSOL:** in this data the dip shows as a few hours (raw peak 7.5% at Dec 12 18:00 UTC, 14 hours at 1%+,
  daily medians up to 0.75%), before our clean value series starts (value carried back, approximate). After the
  filter: peak 1.2%, no day at 2%. A patient buyer at the next day's price earned roughly nothing after costs.
- **Drift hack (Apr 1 2026), dSOL (Drift's LST):** no depeg in the data: daily medians 0.02-0.14%, worst hour 0.5%
  (filtered) or 1.6% (raw).
- **Jan 18-22 2025 (a very busy Solana weekend):** hSOL and vSOL read 7-11% under value for a few hours; JitoSOL and
  jupSOL even read 7-10% under value in the same hour (Jan 19 23:00 - Jan 20 00:00 UTC), which is almost certainly
  a bad print across the board. The buyer's figures for that weekend (+7.6%) come from one day's median of a
  handful of readings and can't be trusted.
- **Sep 29 - Oct 2 2025:** dSOL, hSOL, vSOL and dfdvSOL all read 3-7% under value on the same days, while JitoSOL and
  jupSOL stayed within 0.5%; dfdvSOL read 1.2% ABOVE value on one of those days (impossible). Most likely a data
  fault for these small LSTs, not a market.
- In the score year the only candidates were dSOL and hSOL (Feb 20 2026) and hSOL (Aug 2 2026): by the next day
  they were back to 0.04-0.45%; a patient buyer got -0.27% to +0.25% (against SOL or JitoSOL).

### Live sample (variant 5 and today's discounts)

| LST | unstake fee | discount buying 10 SOL | at 20 SOL | buy + delayed unstake, from SOL | from JitoSOL | buy + instant unstake | buy + sell back (best route) | sweeps with a gain (delayed / instant) | DefiLlama's error (median [min, max]) |
|---|---|---|---|---|---|---|---|---|---|
| JitoSOL | 10 | +7.4 [+7.6] | +7.4 [+7.6] | -7.4 [-7.2] | - | -4.6 [-4.4] | -1.5 [-1.5] | 0% / 0% | +2 [-43, +32] |
| mSOL | 20 | +6.9 [+7.3] | +6.9 [+7.2] | -17.8 [-17.5] | -25.9 [-25.4] | -69.0 [-68.7] | -2.8 [-2.6] | 0% / 0% | -8 [-73, +47] |
| jupSOL | 10 | +8.1 [+8.9] | +8.1 [+8.9] | -6.7 [-5.9] | -14.6 [-13.8] | -3.9 [-3.1] | -2.5 [-1.5] | 0% / 0% | -6 [-69, +48] |
| bSOL | 10 | +8.3 [+8.5] | +8.2 [+8.4] | -6.5 [-6.3] | -14.4 [-14.2] | -3.8 [-3.5] | -3.0 [-3.0] | 0% / 0% | -7 [-71, +49] |
| INF | - | +20.1 [+20.8] | +20.0 [+20.8] | - | - | -6.7 [-5.9] | -4.5 [-3.5] | - / 0% | +1 [-63, +54] |
| dSOL | 10 | -0.0 [+0.1] | -0.0 [+0.1] | -14.8 [-14.7] | -22.7 [-22.6] | -22.0 [-21.9] | -22.0 [-21.9] | 0% / 0% | +136 [-113, +170] |
| hSOL | 10 | +7.6 [+9.3] | +7.6 [+9.3] | -7.1 [-5.4] | -15.1 [-13.7] | -4.4 [-3.8] | -3.1 [-2.3] | 0% / 0% | -9 [-72, +46] |
| vSOL | 10 | +9.8 [+9.8] | +8.9 [+8.9] | -5.0 [-5.0] | -13.0 [-12.9] | -31.8 [-31.7] | -4.9 [-4.6] | 0% / 0% | -9 [-73, +48] |
| bnSOL | 10 | +3.8 [+3.9] | +3.8 [+3.9] | -10.9 [-10.8] | -18.9 [-18.8] | -37.7 [-37.7] | -37.7 [-37.7] | 0% / 0% | +12 [-10, +44] |
| JSOL | 38 | +35.0 [+35.0] | +35.0 [+35.0] | -7.8 [-7.8] | -15.6 [-15.6] | -17.7 [-17.7] | -13.5 [-13.5] | 0% / 0% | +9 [-72, +49] |
| pSOL | 10 | +9.5 [+9.6] | +9.5 [+9.6] | -5.3 [-5.2] | -13.2 [-13.1] | -39.3 [-2.6] | -3.0 [-2.6] | 0% / 0% | -4 [-68, +50] |
| bbSOL | 10 | +3.8 [+3.9] | +3.8 [+3.9] | -11.0 [-10.8] | -18.9 [-18.8] | -8.2 [-8.1] | -8.2 [-8.1] | 0% / 0% | -10 [-38, +16] |
| dfdvSOL | 10 | -0.0 [-0.0] | -0.0 [-0.0] | -14.8 [-14.8] | -22.7 [-22.6] | -12.0 [-12.0] | -12.0 [-12.0] | 0% / 0% | +10 [-62, +72] |

- **The big four sit 0.07-0.08% under value, at 20 SOL the same as at 10 SOL** (depth is not the limit), inside
  their 0.1% unstake fee (mSOL 0.07% against Marinade's 0.2%). That is the band router arbitrage keeps them in.
- **Buying and unstaking lost 0.05% to 0.18% in every sweep** (from SOL), and 0.13% to 0.26% when paid for with
  JitoSOL. The instant routes (pool reserves, Sanctum Infinity, Sanctum's unstake pools) lost 0.03% to 0.69% a round
  trip. Swapping a big LST in and straight back out by the best route costs only 0.015-0.03% at 10 SOL: cheap to
  move between LSTs, nothing to earn.
- dSOL and dfdvSOL were bought at value (the pool's own deposit was the best route); bnSOL and bbSOL 0.04% under.
  JSOL sat 0.35% under, inside its 0.38% unstake fee. INF read 0.20% under the value computed from Sanctum
  Infinity's pool state (updated lazily), but its way out is a swap, and a round trip lost 0.05%.
- **0 of 1,813 checks** (37 sweeps x every LST x delayed from SOL, delayed from JitoSOL, instant, best route) showed a
  gain. DefiLlama's price against these real quotes: median error near zero for most LSTs but anywhere from -0.7% to
  +0.5% at a given moment (dSOL +1.4% at the median).
- The history's values agree with the pools' own accounts: Kamino-based values were 1.4 bps under today's on-chain
  values (one day of staking growth), Jito's 0.0.

## Comparison (the score year, Dec 1 2025 - Nov 29 2026)

| What | On 10 SOL (in SOL) | $2,000 on Nov 30 2025 became |
|---|---|---|
| Holding JitoSOL | 10.54 SOL (+5.4%) | **$1,127** |
| Holding plain SOL | 10.00 SOL | $1,070 |
| Rule 1 (buy + unstake) | 10.20 SOL | $1,091 (-$37 vs JitoSOL) |
| Rule 2 (buy + swap back) | 10.00 SOL | $1,070 (-$58) |
| Rule 3 (rotate) | 10.55 SOL | $1,129 (+$1.50) |
| Holding mSOL / jupSOL / bSOL instead of JitoSOL | +0.1% / +0.3% / -0.4% vs JitoSOL | $1,128 / $1,131 / $1,123 |
| Holding BTC | - | $1,328 (BTC fell 34%, SOL 47%) |
| The memecoin rule (~-5% a trade) | - | at -5% a trade on the whole stake, 14 trades halve it |

Everything held in SOL lost dollars this year because SOL fell from $133 to $71; staking only softened it. The
difference between all the LST rules is a few dollars on $2,000.

## What it would take in practice (10-20 SOL)

- A wallet holding JitoSOL, Jupiter to swap, and a stake-pool app (Sanctum, or the pool's own site) to withdraw a stake
  account, deactivate it, wait for the epoch to end (up to 2-3 days) and withdraw the SOL, then deposit it into
  JitoSOL again: 5 transactions a trade, about 10-20 minutes of clicking, plus watching quotes for the gap.
- Depth is not the problem: 20 SOL got the same price as 10 SOL in the live sample for the big LSTs. The gap is.
- Expected gain at today's gaps: negative on every trade (live sample). To break even, an LST must sit at least
  ~0.25% (0.35% for mSOL) further under value than JitoSOL, for long enough to act. In the last year rule 1 found
  such moments 21 times, and still lost on 18 of them: the gaps were mostly a bit too small, and partly noise.

## Risks

- **An LST that never recovers.** A deep discount can be the market pricing a real loss (a pool bug, a hack,
  slashing). Then the value itself drops when the pool updates, and "cheap" was the loss. The delayed unstake only
  pays out what the pool really holds.
- **A stake pool bug or hack.** Each trade adds another pool's contract and a router to the chain of things that must
  work. Many small LSTs share one Sanctum program, so they share its bugs. (The Drift hack of Apr 1 2026 hit Drift's
  exchange; its LST, dSOL, did not depeg in this data. A hack of the pool program itself would be different.)
- **A depeg that widens.** Buy 2% under value and it can be 10% under the next day. If the pool is sound, the delayed
  unstake still pays full value; but rule 2 (swap back) would lock in the loss, and you can't get out early.
- **The lock.** 2-3 days per trade with no way out at full value.

## Honesty

- **Variants:** 5 registered (3 scored on history, 1 descriptive event study, 1 live). Fit period read twice: 15
  settings without the data filter (fit_results_unfiltered.json; thresholds never used), then 15 with it. Score year
  read once with the 3 frozen thresholds. Nothing was re-run on the score year after the verdict except the
  0.25%-a-leg cost check and descriptive tables. Two of the three amendments came from what the fit period showed
  (both logged before the score year was read); the third (live sample length) was made after 14 live sweeps had
  been seen.
- **What was seen when (UTC, Nov 30 2026):** 18:28-18:37 probes of which sources answer (one Jupiter quote; 3 days of
  Oct 2025 Kamino/Jito/DefiLlama data; fee schedules). 18:38 plan committed. 18:39 live sample started. 18:41-18:56
  history downloaded; value series checked (no prices): amendment 1. 19:01 first fit (unfiltered) showed +9% to +16%
  "gains" from bad prints: amendment 2, refit, frozen 19:04:23. 19:04:57 score read once. After that (deciding
  nothing): events_detail.py, the 0.25%-a-leg sensitivity, the unfiltered tables. 19:06 and 19:51 the first 5 and
  14 live sweeps summarised; 20:37 the live sample was stopped by a 2-hour tool limit after 24 sweeps, and one more
  hour was run (amendment 3: ~3 hours in all instead of ~5).
- **After the verdict:** the depeg-episode details, the cost sensitivity, the comparison table and the live sample's
  summary.
- **Earlier work agrees:** research/BEYOND_MEMECOINS_OCT26.md (Oct 26, 22 sweeps): every LST sat inside
  [value x (1 - fee), value]; JitoSOL's pool candles sat 2-11 bps under value; the candle "edge" could not be filled
  at 10 SOL.

## Limits

- The history's prices are an aggregate with lags, not what a 10-SOL order would have paid; history can't show depth.
  It can rule out frequent 1%+ gaps in the big LSTs, not measure the 0.05-0.2% band (the live sample does that).
- Fees are today's (fees.json) applied to the whole history; past fees may have differed.
- Values for Oct-Dec 2023 are carried back (approximate), so the Dec 2023 mSOL episode is approximate.
- The live sample covers 3 hours of one calm evening (37 sweeps, 18:39-21:40 UTC). A stress day could show wider
  gaps; that is what the forward recorder below would catch.
- INF's value comes from Sanctum Infinity's pool state (total SOL value / INF supply), which is updated lazily; INF has
  no delayed unstake, so only its round trips are shown.

## A forward recorder (proposal only; nothing built)

History is too coarse to see the 0.05-0.3% band, so the only way to settle it fully is to record it:

- **What:** sample.py's sweep (Jupiter quotes for 10 and 20 SOL buying each big LST, selling back by the best route
  and by instant-unstake venues only, ~10 SOL of JitoSOL into each; each pool's value and fees on chain).
- **How often, how long:** every 5 minutes (about 0.2 requests a second on average) for 13 weeks, extended until it
  has seen at least one stress day (SOL moving 10%+ in a day).
- **The paper rule:** buy from JitoSOL when the quoted buy-and-unstake gain is >= +0.10% after every cost, paper-
  redeem, one position at a time.
- **The bar:** extra SOL over holding JitoSOL > 0 with P < 0.05 (weekly block bootstrap), trades in 4+ weeks, and at
  least +0.1 SOL a year on 10 SOL (less is not worth the clicks).
- **My view:** not worth running now. Every source here points the same way, and even a perfect hit on the rare
  stress-day gap would add about a dollar a month at most on 10-20 SOL.

## Sources

- Jupiter quote API (keyless): https://lite-api.jup.ag/swap/v1/quote ; venue labels:
  https://lite-api.jup.ag/swap/v1/program-id-to-label
- Solana public RPC (stake pool, Marinade and Sanctum Infinity accounts): https://api.mainnet-beta.solana.com
- Jito pool stats: https://kobe.mainnet.jito.network/api/v1/stake_pool_stats
- Kamino reserve history (main market):
  https://api.kamino.finance/kamino-market/7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF/reserves/{reserve}/metrics/history
- DefiLlama prices: https://coins.llama.fi/chart/{coins} and https://coins.llama.fi/prices/current/{coins}
- Binance daily closes: https://data-api.binance.vision/api/v3/klines
- Tried and not usable: https://api.coingecko.com (keyless: last 365 days only), https://benchmarks.pyth.network
  (now 401), https://extra-api.sanctum.so/v1/sol-value/current (values months stale), Birdeye (key). GeckoTerminal was
  not used (excluded by the brief).

## Files and rerun

| File | What |
|---|---|
| PLAN.md | the plan, committed first, with its Amendments table |
| common.py | sources, LST list (mints, pools, Kamino reserves), the stake-pool parser |
| probe.py, fees.py, fees.json | the source probes; each pool's fees read on chain (Nov 30 2026) |
| fetch.py, build.py, vcheck.py, value_checks.json | download history; build the hourly table; value checks |
| sim.py, selftest.py | the rules, nulls and bootstrap; checks on made-up data |
| noise_fit.py, noise_fit.json, inspect_fit.py | the fit-period look at DefiLlama's errors (amendment 2) |
| stage.py, fit_results.json, fit_results_unfiltered.json, frozen.json, frozen_unfiltered_not_used.json, score_results.json | fit, freeze, score |
| events_detail.py, events_detail.json | the depeg episodes and monthly worst hours |
| sample.py, live.py, live_results.json | the live sample and its summary |
| report.py | prints this file's tables from the result files |

```
S=/path/to/scratch/r8lst   # raw downloads, not committed
P=/home/user/ClaudeBot/.venv/bin/python
$P -I research/quant/round8/lst/fees.py --out research/quant/round8/lst/fees.json
$P -I research/quant/round8/lst/fetch.py --raw $S/hist                       # ~20 min, ~27 MB
$P -I research/quant/round8/lst/build.py --raw $S/hist --out $S/table/hourly.npz
$P -I research/quant/round8/lst/selftest.py
$P -I research/quant/round8/lst/stage.py --table $S/table/hourly.npz --stage fit
$P -I research/quant/round8/lst/stage.py --table $S/table/hourly.npz --stage score --raw $S/hist
$P -I research/quant/round8/lst/events_detail.py --table $S/table/hourly.npz
$P -I research/quant/round8/lst/sample.py --raw $S/live --hours 2 --every 300        # live quotes (repeat)
$P -I research/quant/round8/lst/live.py --jsonl $S/live/live_*.jsonl --table $S/table/hourly.npz
$P -I research/quant/round8/lst/report.py
```
