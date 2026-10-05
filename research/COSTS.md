# What a BOOST trade costs, and what it should cost (Oct 3, Ideas #218)

**The biggest fixable issue in the bot is its trading costs.** The shadow book, the research and the live gate
charge every BOOST trade about **7.7-8.4% for the round trip** (buy on the curve, sell into the BOOST after
graduation). The average trade nets +10 to +15% *after* that, so costs take roughly 40% of the gross edge, and
they decide whether the typical trade is a small win or a small loss. Measured piece by piece, a realistic
round trip is **about 4.5-4.7%**.

## How we got here

Looking for "the biggest issue", the losses broke down like this (today's rule, 430 history trades, points of
the average trade):

| Trades | Count | Effect on the average |
|---|---|---|
| graduated and won | 197 | +37.2 |
| **graduated but still lost** | **188** | **-18.1** |
| never graduated | 45 | -9.1 |

Half of the coins that graduate still lose at the 300 s sale: the typical coin slides after graduation and the
doublers pay for everything (#214). Earlier research already ruled out selling them differently (#176, #177,
#181), and the dumpers that kill the never-graduates look like ordinary farmers at our buy (Oct 3 census: 253
crashes, a median 22 s after the touch of 85%, by a wallet that bought ~10 s before it; only 18 of 224 dumpers
repeat; a "fresh bag" at our buy is just as common on coins that graduate). What is left that improves every
trade for certain is what each trade pays.

## The 7.7% piece by piece (0.07 SOL, today's settings)

| Part | Cost | Real? |
|---|---|---|
| pump.fun bonding curve fee (buy) | 1.25% | yes: 0.30% creator + 0.95% protocol ([pump.fun/docs/fees](https://pump.fun/docs/fees)) |
| PumpSwap fee (sell, coins under 420 SOL market cap) | 1.25% | yes: 0.30% creator + 0.93% protocol + 0.02% LP (same page) |
| PumpPortal fee on curve buys (`router: auto`) | 0.5% | avoidable: Jupiter's /build route is fee-free (built, #86) |
| Jupiter fee on the sell (new tokens) | 0.5% | avoidable: same |
| slippage allowance on the buy | 2.0% | mostly padding (below) |
| slippage allowance on the sell | 1.0% | about right (below) |
| priority fees + network fees | ~1.0% (0.0002 buy + 0.0005 sell estimate) | 3-10x more than needed (below) |
| our own price impact | ~0.07% | yes, tiny at 0.05-0.1 SOL |

At the paper bot's real size (~0.04 SOL) the fixed fees weigh more: 8.4%.

## Measurements

**Buy slippage** (430 history buys, the price 1-7 s after the buy decision vs at it, median of the trades
within a second): mean -0.03% at +1 s, -0.18% at +2 s, -0.3% at +5-7 s, median 0. The price doesn't run away
from us; it's noise of +-2-6%, not a cost. Our own impact at 0.05-0.1 SOL on a curve with ~106 virtual SOL is
~0.05-0.1%. The research fill already takes a single trade's price 7 s later, +1% above the decision on average,
so the extra 2% is double counting. Realistic: ~0.5%.

**Sell slippage** (8 coins with every trade around the 300 s sale): 40-185 trades and 1-16 SOL of selling in the
20 s around 300 s (the BOOST farmers leaving). Selling 2 s late cost ~0.7%, 5 s late ~1.8% on average. The 1%
allowance is fair; selling a few seconds *before* the farmers may be slightly better (the report's "selling at
other times" line measures it on our own coins).

**Priority fees**: of the last 150 slots touching pump.fun's program, almost all had a transaction that paid
no priority fee at all; the highest per-slot minimum was ~343,000 micro-lamports per compute unit, 0.00003-
0.00007 SOL for a swap. Guides put 0.00002-0.00005 SOL as enough for normal transactions; only sniping launches
needs tips of dollars. BOOST doesn't race: it buys at a calm look and sells at a fixed time, and a second's delay
costs nothing on average. 0.0001 SOL a transaction is plenty.

**Slippage tolerance vs fills** (the price when a buy would land vs at the decision): a 5% limit would refuse
2.3% (landing in 1 s) to 4.2% (2 s) of buys, 8% refuses 0-1.2%, 10%+ none.

## The hidden real-money cost: sandwiches

Sandwich bots buy just before a victim's buy and sell right after it, taking up to the victim's slippage
tolerance. On Solana this is industrial: 28.0 million sandwich attacks and $383.4M in three years
([arXiv 2609.28115](https://arxiv.org/html/2609.28115v1)), at least 100 victims an hour, $370-500M over 16 months
by other counts ([DEV](https://dev.to/ohmygod/solana-mev-defense-in-2026-how-sandwich-bots-extracted-500m-and-the-6-protocol-level-defenses-16d9),
[Helius](https://www.helius.dev/blog/solana-mev-report)). Victims are concentrated in orders routed through trading
apps (Axiom 37-41% of victims); unattributed, directly submitted transactions are under-represented; and
"protections" like `jitodontfront` didn't reduce it. Bonding curves are easy targets: the next price is
deterministic, and high tolerance is what makes a sandwich pay.

The bot sent BOOST curve buys with `execution.curve_slippage_bps` = **15%**: a sandwich could take up to 15% of a
buy. Paper can't see this. **Changed (Oct 3):** BOOST buys now send `strategies.boost.buy_slippage_bps` = 8%,
which refuses almost no buys (above) and halves the most a sandwich can take. Paper is unaffected (its simulated
slippage never gets near 8%).

**Measured on BOOST coins (Oct 5, Ideas #235, research/sandwich_study.py).** pump.fun's trade history gives each
trade's slot and its place in the block, so sandwiches can be counted exactly. Across 74 graduated BOOST coins
(Oct 4-5), every trade in the 90 s before graduation (where our rule buys) and from 280 to 320 s after (where it
sells):

| trade size | curve buys | sandwiched | PumpSwap sales | sandwiched |
|---|---|---|---|---|
| under 0.01 SOL | 1,529 | 0 | 691 | 0 |
| 0.01-0.1 SOL (ours) | 4,326 | **0** | 1,202 | **0** |
| 0.1-0.3 SOL | 2,880 | 0.1% | 768 | 0 |
| 0.3-3 SOL | 3,136 | 0.3% (the bot took 3% median) | 897 | 0 |
| 3+ SOL | 226 | 0 | 54 | 0 |

The 3 "sandwiches" found were same-block flips (a bot bought at the top of a busy block and sold further down),
not tight MEV bundles. At our size the expected cost is zero (under 0.07% of buys, 95% upper bound): there's
nothing to take from a 0.04 SOL buy after fees. It only becomes a question if trades grow past ~0.3 SOL.
`memebot sandwich-check` checks our own fills once real money starts.

## What the edge looks like at each cost level

Same trades, re-scored (history: today's rule, H1 / H2 / F; live: your 169 shadow trades, Sept 25 - Oct 2):

| Costs | Round trip | History avg a trade | Live avg | Live typical | Live w/o best 3 |
|---|---|---|---|---|---|
| research / book model (0.07 SOL) | 8.2% | +6.7 / +9.9 / +38.4 | +14.4% | +0.2% | -0.4% |
| paper size 0.04 SOL, today's routes | 8.4% | +6.5 / +9.7 / +38.2 | +14.2% | -0.1% | -0.7% |
| + measured slippage (0.5% buy, 1% sell) | 6.9% | +8.2 / +11.4 / +40.4 | +16.0% | +1.5% | +0.9% |
| + fee-free routing | 5.2% | +10.1 / +13.4 / +42.7 | +18.0% | +3.3% | +2.7% |
| + 0.0001 SOL priority fee | 4.7% | +10.6 / +13.9 / +43.2 | +18.5% | +3.8% | +3.2% |
| + 0.1 SOL trades | 4.5% | +10.7 / +14.0 / +43.2 | +18.6% | +4.0% | +3.4% |

(research/costs_study.py reproduces this table; research/dumper_study.py the crash census.)

At realistic costs the typical trade is positive and the week no longer rests on its three best coins.

## What changed, and what to decide

Done (Oct 3):
- `memebot report` and the weekly email show "at realistic costs": the last week's shadow trades re-scored
  (`SideCosts.realistic`). The scorecard, the variant table and the live gate keep the conservative book model,
  so a lucky cost assumption can never turn on real money.
- BOOST buys send an 8% slippage limit instead of 15% (live protection against sandwiches).

**Switched on Oct 5:** the fee-free route (`execution.router: build`) and 0.0001 SOL priority fees
(`execution.priority_fee_sol`, `strategies.boost.priority_fee_sol`) are the defaults. At our ~0.053 SOL trades the
book's round trip falls from 8.0% to 6.1% (realistic: 4.6%). A config.yaml written before then keeps its old
values until `memebot set execution.router=build execution.priority_fee_sol=0.0001
strategies.boost.priority_fee_sol=0.0001` (start-up and `memebot doctor` remind you). Before real money,
`memebot live-check --swap` dry-runs the route on live coins.

What paper can't measure: sandwiches on our own fills (none expected at our size, above), failed transactions, and how real fills compare with
the price the bot saw. Only real trades show those, which is part of the go-live decision, not of paper testing.
