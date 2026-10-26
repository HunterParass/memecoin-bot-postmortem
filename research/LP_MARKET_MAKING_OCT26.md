# Providing liquidity on Solana DEXs, tested: no (Oct 26)

The question: can a Canadian retail account of 1-10 SOL (US$100-1,000 at today's ~$101 SOL) make money by providing
liquidity (passive market making) on Solana DEXs, automated, in any pool class: SOL-USDC, liquid-staking tokens (LSTs)
against SOL, large Solana tokens, or recently graduated memecoins on PumpSwap or Meteora?

**Verdict: no.** No pool class and no range rule earned more in fees than it lost to price moves after costs, out of
sample. Small accounts are not the problem. The ratio of fees to losses is a property of the pool, and in every class
with real fee income it is below 1. Code: research/lp_study.py (method, data and results in its docstring). Everything
can be recomputed from the saved data with `python research/lp_study.py report`.

## Short version

- **How an LP earns and loses.** Swap fees come in. Arbitrageurs trade against the pool whenever its price is stale,
  and that "loss-versus-rebalancing" (LVR) goes out. Both scale with how much liquidity sits at the current price, so
  every small LP in a pool gets the same ratio R = fees / LVR whatever range it picks. A narrow range multiplies both
  sides. A wide one shrinks both. The rebalance rule only decides how often you pay to re-center.
- **R measured on 125 pools (7 days) and 12 pools (25 weeks):** the four big SOL-USDC pools 0.63-0.95, large tokens
  vs SOL 0.3-1.1 (median ~0.5; BONK-SOL 1.4-1.6), Meteora memecoin pools ~0.5, PumpSwap memecoin pools 0.02 (their
  LPs get 0.02% of each trade: the other 1.23% goes to pump.fun and the coin's creator). LST and stablecoin pools have
  R > 1 but almost no fees: 0.001-0.008% of the pool's value a day.
- **The backtest** (135 range rules, frozen on May 4 - Aug 30, read once on Aug 31 - Oct 25): not one rule of any
  class had a positive average, in either period. The best SOL-USDC rule lost 0.15% a week. The best large-token rule
  lost 0.42% a week. The best LST rule earned about nothing, and it trailed simply holding JitoSOL.
- **The model is checked against real money.** Across 1,319 closed positions in Meteora's SOL-USDC pools, real fees
  came to 0.90x and 0.45x what the model predicts. The backtest is optimistic about fees, not pessimistic.
- **What real Meteora LPs got** (999 wallets still active today, so the survivors): about break-even per deposit, in
  SOL, before transaction fees. In memecoin pools, wallets putting 1-5 SOL into a pool lost 1.4% of it even after
  earning fees of 5.7%. Only wallets putting 30+ SOL into a pool came out ahead (+0.1 to +0.4%).
- **What the research says** agrees: on Uniswap, fees fall short of arbitrage losses in most large pools, about half of
  LPs do worse than holding, and retail "does not stand a chance" (sources below).
- **The closest thing to a lead** doesn't survive the bar: LP a pool only while its own R over the last 4 weeks is
  above 1. On the test weeks it made +0.64% a week, but 13 pool-weeks, 72% of it from 2 weeks, mostly one pool
  (BONK-SOL). It goes negative if the pool held twice the liquidity the model assumes, and the idea came after seeing
  the per-pool results. **No forward test is registered.**
- **The free alternative:** holding JitoSOL instead of SOL earned +0.087% a week in the test weeks (~4.6% a year) with
  no bot, no range and no LVR. Every LP option above is worse than that.

## The pool classes, ranked

Expected net per month, chosen rule on the 8 test weeks, realistic costs (0.0003 SOL of transactions per re-center,
pool fee + 0.02% on the rebalancing swap). "R" is fees / LVR at the pool level. VERIFIED = computed here.

| Rank | Class (pools tested) | R (fees/LVR) | Best frozen rule | Test, per week (95% CI) | Per month at 1 / 5 / 10 SOL | Worst week (SOL balance) |
|---|---|---|---|---|---|---|
| 1 | LST-SOL (JitoSOL-SOL Orca 0.01%; 7 LST pools in Part A) | 9-24, but fees ~0.001% of TVL a day | ±2%, re-center after 1 h out | -0.002% (-0.007 to +0.001) | -0.0002 / -0.0005 / -0.0008 SOL; and -0.06%/week behind just holding the LST | ~0 |
| 2 | SOL-USDC (Orca 0.04%, Raydium 0.04%, Meteora bin 4 and bin 10) | 0.63-0.95 | ±25%, re-center weekly | -0.145% (-0.235 to -0.079) | -0.007 / -0.032 / -0.062 SOL | -16.6% vs keeping SOL (SOL rally week) |
| 3 | Large tokens vs SOL (ETH, WBTC, JUP, BONK, TRUMP, RAY, PUMP) | 0.30-1.6, median ~0.5 | ±25%, re-center after 24 h out | -0.419% (-0.720 to -0.165) | -0.018 / -0.091 / -0.183 SOL | -7.0% (BONK alone -17.7%) |
| 4 | Meteora DLMM memecoin pools (5 pools in Part A; real LPs in Part C) | ~0.5 (fees 3.7% of TVL a day, price swings 45% a day) | not simulable (no liquidity history); real LPs at 1-5 SOL a pool | -1.4% of each deposit after selling the coin back (fees +5.7%) | about -0.014 / -0.07 / -0.14 SOL per round of deposits | open positions today -2.1% |
| 5 | PumpSwap memecoin pools (11 coins graduated Oct 1-15, first week) | 0.02 | full range only | median -84% of the LP's SOL in the first week (fees +1.4%) | a wipe-out | -93% |

The 1 / 5 / 10 SOL figures differ little in percentage terms: transactions are cheap (0.0003 SOL per re-center) next
to the LVR. The one real size effect is Meteora's refundable position rent (0.057 SOL), which leaves 6% of a 1 SOL
account idle. LVR, not costs, is what loses.

## Part A: fees vs LVR across 125 pools (VERIFIED)

For each pool: LP fees over the 7 days to Oct 26 03:20 UTC (protocol share removed; Meteora's hourly fees include its
dynamic fee), the depth at the current price read on chain or from the DEX's API, and the realized variance of its
5-minute closes (brief spikes that revert removed). R = fees / (variance/2 x depth).

| Class | Pools | R median | R pooled | Pools with R > 1 | Fees / TVL a day | Depth / TVL | Price swing a day |
|---|---|---|---|---|---|---|---|
| SOL-USD | 13 | 0.89 | 0.77 | 31% | 0.124% | 3.7 | 2.7% |
| LST-SOL | 7 | 17 | 0.87 | 86% | 0.001% | 412 | ~0.01% |
| stable-stable | 3 | 5.4 | 5.7 | 100% | 0.008% | 1,145 | ~0.01% |
| large tokens | 30 | 0.62 | 0.55 | 23% | 0.093% | 3.4 | 3.2% |
| memecoin (Meteora, pools created before Oct 17) | 5 | 0.51 | 0.62 | 20% | 3.7% | 0.9 | 45% |
| other (tokenized stocks, small tokens) | 45 | 0.66 | 0.51 | 29% | 0.48% | 4.4 | 4.2% |

- **The headline APRs are fees over TVL, the wrong number.** Memecoin DLMM pools pay 3.7% of TVL a day (1,350% a
  year), but their prices move 45% a day and LVR takes about twice the fees.
- **LST and stable pools are safe but pay nothing to a newcomer.** Their liquidity sits within ~0.1% of the price
  (depth/TVL 400-1,800), so a 5 SOL position, however narrow, gets a sliver of 0.01% fees. JitoSOL-SOL on Orca: about
  7.6 SOL of fees a week shared by ~57,000 SOL of liquidity.
- A few small, low-fee SOL-USD pools showed R of 1.6-3.4 in this one week (Meteora bin 1-2, Raydium SOL-USDT). One
  week of R is a weak guide: across the 11 volatile pools of Part B, a pool's R in the train weeks ranked its R in the
  test weeks with a rank correlation of only +0.39.
- PumpSwap's fees, read from the swap events on chain: **0.02% to the LP, 0.93% to pump.fun, 0.30% to the creator** on
  10 of 11 freshly graduated coins (one larger coin: 0.20 / 0.05 / 0.95%). This matches research/COSTS.md.
- Sampling check (3 days): SOL-USDC's realized swing a day is 3.28% at 1-minute sampling, 2.56% at 5, 2.02% at 60
  (prices partly mean-revert within the hour). Part B therefore also reports a once-a-week measure that this can't
  inflate (below).

## Part B: the backtest (VERIFIED)

**Setup.** 12 pools, 25 weeks of 5-minute candles (May 4 - Oct 25, 2026), real volume per bar, the pool's LP fee
rate (Meteora: the actual hourly rate). A Uniswap-v3-style position (uniform liquidity between P/(1+w) and P(1+w))
earns volume x fee x (the share of the bar's high-low range inside our range) x our depth / (pool depth + our depth).

**How the pool's in-range liquidity was estimated.** Depth at the current price was measured today: Orca's active
liquidity, Raydium's pool state on chain, Meteora's 7 bins around the active bin on chain. It was carried back in time
in proportion to the pool's daily TVL from DefiLlama (in the quote token). The two Meteora pools have no TVL history,
so their depth is held at today's (flagged). The fee check below tests exactly this assumption.

**Losses and costs.** Each bar books the position's hedged P&L: V(close) - V(prev) - x(prev) x (close - prev), i.e.
minus its LVR. For LSTs, the position follows the pool's price but is valued at the one-day median, because a JitoSOL
print of 1.20 between two 1.29s is a dumped trade that arbitrage reverses, not a market move. Re-centering pays the
rebalancing swap (pool fee + 0.02%) and 0.0003 SOL of transactions (stress: 0.002 SOL). Refundable rent is held aside
(0.006 SOL Orca/Raydium, 0.057 SOL Meteora). Each week starts with the position reset to the account size, so the 25
weeks are independent blocks for the confidence intervals.

**Variants: 45 per class, 135 in all.** 9 half-widths (±0.05% to ±25%) x 5 rules (re-center at the first close
outside, after 1 h, 6 h or 24 h outside, or only weekly). Each class's rule was picked on weeks 1-17 (to Aug 30) at 5
SOL, then read once on weeks 18-25 (Aug 31 - Oct 25). Afterwards, not part of the selection: 2 pool-picking variants
and the sensitivities below.

| Class | Rules with a positive mean, train / test | Chosen | Train, per week | Test, per week (95% CI) | Test split: fees / LVR / costs | Best 2 weeks' share of profit |
|---|---|---|---|---|---|---|
| SOL-USD | 0/45 / 0/45 | ±25%, weekly | -0.212% | -0.145% (-0.235 to -0.079) | +0.73% / -0.86% / -0.02% | none (no profit) |
| LST-SOL | 17/45 / 12/45, all ~0 | ±2%, 1 h | +0.001% | -0.002% (-0.007 to +0.001) | +0.000% / 0.000% / -0.003% | n/a |
| large tokens | 0/45 / 0/45 | ±25%, 24 h | -0.383% | -0.419% (-0.720 to -0.165) | +1.22% / -1.63% / -0.01% | none (no profit) |

- **Narrow ranges lose fastest.** They multiply the LVR and pay a re-center every few minutes: ±0.05% re-centered on
  exit loses 47% a week in SOL-USDC. In SOL-USD and large tokens the best rule is the widest range tested, i.e. the
  least liquidity provided.
- **Per pool, test weeks, chosen rule:** SOL-USDC Orca -0.16%, Raydium -0.14%, Meteora bin 4 -0.07%, bin 10 -0.22%;
  ETH -0.16%, WBTC -0.40%, JUP -0.22%, BONK +1.02%, TRUMP +0.31%, RAY -1.83%, PUMP -1.66% a week.
- **Sensitivity.** If pools held half the liquidity assumed (fees x2), SOL-USD would be +0.59% and large tokens +0.80%
  a week. With double, -0.51% and -1.03%. The verdict therefore rests on the depth estimate, which the fee check below
  tests. Valuing at the raw 5-minute closes (no spike removal, no one-day median for the LST) only makes things worse:
  -0.17% (SOL-USD), -0.58% (large) and -0.43% (LST) a week on test.
- **Measured once a week** (fees + impermanent loss vs holding each week's starting mix, all costs, which short-term
  mean reversion can't inflate): SOL-USD -0.59% train and +0.11% test (CI -0.21 to +0.42). Large tokens -0.39% and
  -0.50%. Noisier, and no better.
- **Unhedged, the SOL balance swings much more than any edge.** A SOL-USDC LP is half in dollars: in the week SOL
  rallied most it was 16.6% behind just keeping SOL.

### The one lead, and why it isn't one

The idea: only LP a pool while its own fee/LVR ratio over the previous 4 weeks is above 1 (±25% range, re-center after
24 h out). Walk-forward, using only past weeks:

| Threshold | Period | Pool-weeks picked | Portfolio, per week (95% CI) | Best 2 weeks' share | If pool depth were 2x |
|---|---|---|---|---|---|
| R > 1.0 | train (weeks 5-17) | 26 | +1.04% (+0.03 to +2.49) | 85% | +0.05% |
| R > 1.0 | test | 13 (BONK 6, SOL-USDC 5, TRUMP 2) | +0.64% (+0.21 to +1.31) | 72% | -0.14% |
| R > 1.2 | test | 7 | +0.26% (+0.07 to +0.49) | 69% | -0.21% |

It fails the bar on four counts. It was tried after seeing BONK-SOL win in both halves, so the test weeks aren't
clean. Most of the profit sits in 2 weeks. It flips negative if the pool's real liquidity is twice the estimate, and
the fee check found the model over-predicts fees, by 1.1x in one pool and 2.2x in the other. And it carries memecoin
risk: BONK-SOL's worst week was -17.7% of the SOL balance. At its test rate, 5 SOL would make ~0.14 SOL a month in the
good case. Not worth a bot, and not registered.

## Fee check: does the model earn what real positions earned? (VERIFIED from Meteora's records)

80 random owners per pool. Their closed positions in the two Meteora SOL-USDC pools between May 4 and Oct 25 (held
over 1 h, over $50), with their real ranges, deposits and claimed fees, were run through the same fee model:

| Pool | Positions | Deposits | Real fees | Model fees | Real / model |
|---|---|---|---|---|---|
| SOL-USDC bin 4 (0.04%) | 455 | $12.4M | $100,673 | $112,370 | 0.90 |
| SOL-USDC bin 10 (0.10%) | 864 | $2.3M | $18,560 | $41,514 | 0.45 |

Real positions earned less than the model gives them, never more. So the "half the liquidity" sensitivity above is
not the plausible case, and the backtest's fee income is an upper bound.

## Part C: what real Meteora LPs got (REPORTED by Meteora, aggregated here)

999 wallets holding an open DLMM position today in a seed pool (SOL-USDC, LSTs, large tokens, memecoin pools created
2+ weeks before Oct 17). The results cover every pool they used in the last 180 days, with closed and still-open
positions, in SOL, after the cost of selling the other token back (at the pool's base fee). Excluded: transaction and
priority fees, and non-refundable bin-array rent (0.07 SOL each). The sample is survivors: wallets that lost and quit
aren't in it, so the truth is worse than this.

| Class (SOL pairs) | Closed + open, P&L / deposits | Closed: fees / deposits | Closed: LP vs holding the deposited tokens |
|---|---|---|---|
| SOL-USD | -0.06% | 0.18% | +0.32% |
| large tokens | +0.38% | 0.14% | +0.24% |
| memecoins | +0.28% | 1.94% | +0.62% |

By size, memecoin pools, closed positions (SOL put into one pool by one wallet, P&L after unwind / deposits):

| Size | Wallet-pools | P&L / deposits | Fees / deposits | Share ahead |
|---|---|---|---|---|
| under 1 SOL | 15,188 | -1.43% | 7.3% | 60% |
| 1-5 SOL | 22,386 | -1.36% | 5.7% | 61% |
| 5-30 SOL | 27,104 | -0.24% | 4.5% | 64% |
| 30-300 SOL | 19,535 | +0.14% | 2.5% | 70% |
| 300+ SOL | 5,570 | +0.40% | 1.6% | 76% |

Memecoin positions still open today stand at -2.1% (42% of them out of range). Most small farmers win a little and
lose more when the coin dumps through their range. "Deposits" count every re-deposit, so these are returns per round,
not per month.

## What the research says (REPORTED)

- **LVR is the cost of being an LP**, and once price risk is hedged, LP P&L is fees minus LVR: Milionis, Moallemi,
  Roughgarden, Zhang, "Automated Market Making and Loss-Versus-Rebalancing"
  ([arXiv 2208.06046](https://arxiv.org/abs/2208.06046)). With trading fees and fast blocks, LVR is split between the
  arbitrageurs' profit and the fees they pay ([arXiv 2305.14604](https://arxiv.org/abs/2305.14604), read for this
  study). Faster chains like Solana move more of it into fees, but the LP still nets all fees minus LVR.
- **Uniswap v3 LPs as a whole lost to holding.** Fees of $199M against $260M of impermanent loss; 49.5% of LPs behind
  holding, May-Sep 2021, pools over $10M ([Loesch et al., arXiv 2111.09192](https://arxiv.org/abs/2111.09192)).
- **On volatile pools, LPs lose on average vs holding.** Stable pools earn a little (0-0.04% a day). Big returns need
  active management, and "retail traders do not stand a chance"
  ([Heimbach, Schertenleib, Wattenhofer, arXiv 2205.08904](https://arxiv.org/abs/2205.08904)).
- **Fees insufficiently compensate arbitrage losses across many of the largest Uniswap pools.** Less concentrated v2
  pools were more profitable than v3. 100 ms blocks would cut arbitrage losses 20-70%
  ([Fritsch and Canidio, arXiv 2404.05803](https://arxiv.org/abs/2404.05803)).
- **ETH/USDC v3 LPs traded at a significant loss on average.** An optimized range strategy did better out of sample in
  that one pool ([Cartea, Drissi, Monga, arXiv 2309.08431](https://arxiv.org/abs/2309.08431)).
- **Solana's SOL-USDC flow mostly goes elsewhere.** Prop AMMs (market makers' own quoting programs) did ~$1.12B a day
  against $292M on public AMMs, Sep 2025 - Aug 2026. 91% of the public AMMs' volume is "moving" (informed) flow, on
  which they lose; they earn only on the quiet 9%
  ([Active Liquidity On Chain, arXiv 2609.38056](https://arxiv.org/html/2609.38056v1)). Prop AMMs are over half of
  Solana spot volume
  ([Blockworks](https://app.blockworksresearch.com/unlocked/solana-dex-winners-all-about-order-flow)).
- **Meteora DLMM:** no independent study of LP profits found. The dynamic fee is designed to offset volatility losses
  ([Meteora docs](https://docs.meteora.ag/dlmm/dlmm-overview/what-is-dlmm)). Part C above is the first measurement we
  have.
- A 2026 preprint titled "Fee APR ranks liquidity pools backwards: realized loss-versus-rebalancing and passive returns
  on Uniswap v3" ([Research Square](https://www.researchsquare.com/article/rs-11118453/v1)): only the title could be
  read. It points the same way as the memecoin row above.

## Risks, if you did it anyway

- **Price exposure dwarfs the edge.** A SOL-USDC LP is half out of SOL (-16.6% vs keeping SOL in one week). A
  token-SOL LP is long the token (BONK-SOL -17.7% in a week). A memecoin LP ends up holding the coin as it dumps
  (PumpSwap median -84% in the first week).
- **Liquidity left behind.** Out-of-range positions earn nothing. Real LPs leave losers open (73% of the SOL-USD and
  42% of the memecoin positions open today are out of range).
- **Hidden rent.** A Meteora position locks 0.057 SOL. Opening a range over bins nobody has used creates bin arrays at
  0.07 SOL each, non-refundable; Orca and Raydium tick arrays are similar. One mistake costs a 1 SOL account 7%.
- **Contract and operational risk:** the DEX programs, a bot left running through a crash, failed transactions while
  out of range.
- **Canadian tax (REPORTED, not advice):** the CRA has treated a liquidity-pool deposit for receipt tokens, and its
  redemption, as dispositions (technical interpretation 2023-0973071I7, Mar 2024, per
  [secondary sources](https://koinly.io/blog/canada-defi-tax/)). Fees are income, and frequent activity can make it
  all business income. Every re-center is several taxable events to track (adjusted cost base). Re-buying the same
  token within 30 days can make a loss "superficial". Ask an accountant before building anything like this.

## Build effort

High for what it would earn. The DEXs' SDKs are TypeScript or Rust. A Python bot would build Orca, Meteora or
Raydium instructions from their IDLs (solders is in the venv) or drive a Node helper. It would need the whole position
lifecycle (open, add, claim, remove, close), tick and bin-array checks to avoid the rent traps, the re-center rule,
monitoring and per-transaction tax records. Roughly 1-2 weeks to build safely with a paper mode, plus upkeep. With an
expected result of -0.15% to -0.42% a week, it isn't worth starting.

## Forward test

**None registered.** Nothing survived the bar: no class rule was positive on train or test, and the one positive
variant is post-hoc and fragile. What would reopen it: a pool whose own R stays above ~1.2 for 8+ weeks running
(Part A/B can track this weekly from public data at no cost), confirmed by fees earned on a real position there, not
estimated ones. Until then the better use of idle SOL is the LST (Ideas #345 covers buying it below redemption).

## VERIFIED vs REPORTED

- **VERIFIED (computed here from raw data):** every R, every backtest number and interval, the fee check (Meteora's
  per-position records run through our model), the PumpSwap fee split (read from swap events on chain), the sampling
  check, the PumpSwap first-week outcomes, the classes and the blinding.
- **REPORTED:** the P&L inputs of Part C (Meteora's own valuation of deposits, withdrawals and fees; aggregated and
  classified here); DefiLlama's TVL histories; DEX API volumes (cross-checked: GeckoTerminal/API volume 0.95-1.02 for
  most pools, 0.80-1.13 at the extremes); the literature; the Canadian tax treatment.
- **Not modeled:** JIT liquidity bots and sandwiching of our own liquidity changes; Orca/Raydium "adaptive fee" pools
  (left out of Part B); liquidity-mining rewards (none on the main pools tested); Meteora DAMM v2 pools.
- **Blinding:** memecoin pools created on or after Oct 17, 2026, or holding a pump.fun coin that graduated then, are
  excluded everywhere (also unclassified tokens in pools created since then). The PumpSwap cohort graduated Oct 1-15.

## Reproduce

```
python research/lp_study.py snapshot   # Part A + PumpSwap cohort (~30 min; GeckoTerminal is 30 requests a minute)
python research/lp_study.py simdata    # Part B data (~30 min)
python research/lp_study.py lpdata     # Part C (~20 min)
python research/lp_study.py report     # all tables above, from data/lp/ (report a|b|c|d for one part)
```
