# skipped-coins: the coins today's rule never buys

Discovery days only (29 trigger days before 2026-09-14). All numbers come from `qlab`. I tried **72 trading
variants** in all (counted below), so the bar is P(mean<=0) < 0.0007.

Baseline (the rule today):
`baseline: 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet`

## The short version

1. **The one lead is instant graduates in the pool.** These are coins bought from under 60% to graduation in a
   single go (created and graduated in the same second, usually with the creator buying 300-700 SOL into the new
   pool). The scanner never sees them, so only the pool can trade them. There are about 430 a day (12,463 on
   discovery), far more than the rule's buys.
2. **Taken all together, they lose:** -7.45% a trade bought at g+32 s and sold at g+302 s. The median trade is
   +1.2%, but rugs kill the mean.
3. **A frozen model that scores the pool's first 30 s, keeping the top ~22%, is positive out of sample:**
   +4.55% a trade on 948 walk-forward trades, 3/3 test weeks up. But it's thin: +0.75% without the top 1%, it
   doesn't pass the 72-tries bar, and **2 s more latency cuts it to +1.34%**.
4. **Every other group is a dead end** (details below): Mayhem curves crash, there are no high-fee coins, bad first
   looks are lottery tickets, stalled coins have no price data, and night buys are noise.
5. **A finding for the whole round: `qlab`'s pool fill (the last swap's `sol/tok`) is that swap's AVERAGE price.**
   After a big swap it can be wildly off. On instant graduates it made a fake +8.9% "CANDIDATE" (see "The fill
   trap"). Any pool-entry study near big swaps should use the post-swap price below.

## The groups: what happens after the scanner sees them

The census is from `qlab.coins()`: 38,730 trigger rows on 29 days. `grad|85` = graduation rate among the coins
that reached 85% within 2 h.

| group | rows | reach 85% in 2 h | graduate | grad\|85 | what happens |
|---|---|---|---|---|---|
| Mayhem / non-standard (`standard` false) | 8,937 | 65% | 6.4% | 6.6% | k60 is ~9x standard (median 9.0), so "85% of the standard grad price" is early on their curve. 10 min after the first look the median price is **12.5%** of the seen price. They collapse. Only 46 graduated with pool data: -12.9% mean bought at g+4, sold at g+302 (the agent doesn't buy them). |
| High creator fee (`cfee60` > 100 bp) | **0** | | | | `cfee60` is only ever 0 or 30 bp on discovery, so the group is empty. |
| Bad first look (standard): past 97% | 340 | | 91.8% | | Graduates within seconds. A buy at the first look fills on only 153 (the rest complete first). Hybrid exit: +23.8% mean, but median -11.7%. One 3,220% trade is most of it; without the top 1% it's +2.8%. A lottery ticket. |
| Bad first look (standard): >15% under its high | 481 | | 59.3% | | Seen at 61-76% after a 15-28% drop. Buy at the look: -1.5% (median -50.7%). Wait for 85% then the hybrid exit (the rule's own trade): -5.9%. |
| Bad first look, Mayhem | 5,636 | | 4-8% | | Same as Mayhem: they crash. |
| Instant graduates (`seen_ts` empty) | 15,307 | 83% | 82.3% | 98.3% | 89.5% standard; 12,463 standard graduates, all with pool data. In the pool: 30% never trade past the open, the median price barely moves, and 24% get a top-buyer dump of 20+ SOL by g+302 s (median at g+83 s; those trades average -29.6%). |
| Night buys (bought, not eligible) | 471 | | 87.7% | | The same trade as the rule, at 00-06 UTC: +1.87% (90% -2.73 to +6.58), median -1.09%, -0.88% without the top 1%. Hour means swing ±15% from noise in the daytime hours too. Not a pattern. |
| Stalled (seen at 60%+, never 85% in 2 h) | 7,021 | 0% | 4.7% | | **The data has no curve trades or bars for them** (the curve window hangs off the first 85%), and no pool data. They can't be traded or priced in the lab. All we know is that only 4.7% ever graduate. |

Reference: clean seen coins graduate 57% (84% given 85%).

## The fill trap (read this if you work on pool entries)

`qlab.pool_px_at` gives the last swap's price, `sol/tok`. For a single swap that's its average price, but a
constant-product pool's price after a buy of Δx into a SOL reserve x is the average price × (x+Δx)/x.
Instant graduates open with creator buys of 300-700 SOL into a ~85 SOL pool:

- 2jm794hy: 1 + 299 SOL bought in one transaction at an average of 4.6x G; the next trade prints at **20.2x G**.
- 9DuLqSCA: 699 SOL at an average of 9.4x G, then nothing trades for 108 s. A "fill" at g+4 s would buy at 9.4x
  when the pool stood near 80x.

With the raw fill, "instant graduates with ≤2 swaps by g+2, bought at g+4 and sold at g+32" read
`7070 trades on 29 days, mean +8.94% (90% +5.13 to +13.20) ... -> CANDIDATE`. That's fake.

**The fix (in `finalists.py: pool_prices`):** rebuild the pool's SOL reserve from the swaps (85 SOL at the open, plus
each buy's SOL, minus each sale's). The price after swap k is then `px_k × x_after / x_before`. Checked on 7.6 M
small swaps (< 0.3 SOL): the next one prints at a median **1.000x** this price (10-90%: 0.98-1.01x). That holds
after swaps of any size; after a 100+ SOL swap it's 0.994x, against **3.3x** for the raw px. I also tried rebuilding
the token reserve (x/y), but it drifts about 5% after 200 swaps (fees, missing router swaps), so I don't use it.
The opening reserve isn't critical: 70 or 100 SOL change the result by under 1.2 points (below).

## The strategy (finalists)

- **Universe:** each day's standard-curve coins with `seen_ts` empty that graduated, more than 2 pool swaps by g+30.
- **Decision at g+30 s**, from swaps with ts ≤ g+30 only. 46 features: counts, SOL bought/sold, wallets, the biggest
  swap, price level and range at 2/5/10/20/30 s, momentum, the hour, and the top buyer's SOL bought and sold by
  g+30, plus sellers and the biggest sale.
- **Model:** LightGBM regression on the net return (clipped to -100..200), 200 trees, 15 leaves, at least 100 a leaf.
  Saved in `model_t30.txt` with `model_meta.json`, trained on all discovery days, and never refitted.
- **Trade:** buy in the pool at the price after the last swap by g+32; sell at g+302 (the agent's window); one stake;
  `lab.net(..., 'amm')`.
- **Positions held at most:** 6 in the walk-forward (5 in-sample). Each lasts 270 s; ~59 trades a day.

### Walk-forward: the honest numbers

Each test week is scored by a model trained only on the earlier weeks; the threshold is the training scores' 80th
percentile. These come from the finalist's own code path (`train.py`).

- `WF instant_pool_top20 (fixed thr from train): 948 trades on 16 days, mean +4.55% (90% +1.63 to +8.12), median +4.52%, without the top 1% +0.75%, weeks up 3/3, +43.1 stakes; P(mean<=0) 0.001 vs 0.0007 for 72 tries -> not yet`
- `WF instant_pool_pos: 1168 trades on 16 days, mean +3.12% (90% +0.49 to +6.30), median +4.47%, without the top 1% -0.26%, weeks up 3/3, +36.5 stakes; P(mean<=0) 0.018 vs 0.0007 for 72 tries -> not yet`
- `WF all instant graduates (n30>2): 4215 trades on 16 days, mean -7.45% (90% -9.61 to -5.35), median +1.22%, without the top 1% -10.70%, weeks up 0/3, -313.9 stakes; P(mean<=0) 1.000 vs 0.0007 for 72 tries -> not yet`
- Week means (top20): Aug 24 +1.8%, Aug 31 +9.5%, Sep 7 +6.3%. 75% of trades win; the 5th percentile is -78.5%
  (rugs) and the top trades are +955%, +822% and +535%.
- **Stress (walk-forward):**
  - opening reserve 70 SOL: `835 trades, mean +4.08% (+0.56 to +8.34), without the top 1% -0.01%`
  - opening reserve 100 SOL: `1002 trades, mean +3.38% (+0.39 to +6.86), without the top 1% -0.30%`
  - **latency 4 s on both legs: `991 trades, mean +1.34% (-1.30 to +4.18), without the top 1% -1.09%, weeks up 2/3`**

### Discovery with the frozen model (IN-SAMPLE, so it's memorized and means nothing)

- `instant_pool_top20 (in-sample, frozen model): 1551 trades on 29 days, mean +30.49% (90% +27.18 to +34.13), median +6.75%, without the top 1% +24.57%, weeks up 5/5, +472.9 stakes; P(mean<=0) 0.000 vs 0.0007 for 72 tries -> CANDIDATE | max positions 5`
- `instant_pool_pos (in-sample, frozen model): 1715 trades on 29 days, mean +27.94% (90% +24.88 to +31.42), median +6.16%, without the top 1% +22.21%, weeks up 5/5, +479.1 stakes; P(mean<=0) 0.000 vs 0.0007 for 72 tries -> CANDIDATE | max positions 5`

The gap between +30% here and +4.5% in the walk-forward is the model fitting its own training coins. **Expect the
exam to look like the walk-forward, not this.**

## Why it might work, and why it might not

- **For:** there's a plain mechanism. pump.fun's buyback agent buys ~17.6 SOL over ~5 min into every new pool. The
  median instant-graduate pool sees 18.7 SOL of buying in g+30-300 s, and almost nobody else trades it. In a pool
  holding a few hundred SOL after the creator's buy, that lifts the price ~5-8% (median gross ~+7.5%). The model
  only has to dodge the creator dumping its bag. That dump is a single transaction, so a stop can't catch it: the
  top-buyer watch exit (sell on its first sale) was worse once combined with the model.
- **Against:**
  - The edge sits in the tail: +0.75% without the top 1%.
  - It's speed-sensitive: +1.34% at 4 s latency. The live bot would have to buy a pool within ~2 s of g+30, and it
    doesn't trade pools at all yet.
  - The fill is my reserve rebuild, not a real fill.
  - The pool-buy cost is modeled with the curve buy's 1.37% (probably conservative).
  - Only 3 walk-forward test weeks.
  - These are bundled/insider launches: rug behaviour can change the moment someone else farms the agent.

## What I tried (72 trading variants)

1. Curve entries on bad-look and Mayhem subsets: first look (A) and the first 85-97% cross (B), hybrid exit, on 4
   subsets: 8.
2. Instant pool: activity bins × decision times (2/10/30/60/120 s) × exits (30-900 s), read by eye. I counted about
   one variant per decision×exit (~25), under three fill models (raw px, max/min conservative, small-px-or-rebuilt): 25.
3. Splits by creator buy size, activity, level, wallets and buy-sell balance (read only, no rule taken): 5.
4. ML on activity features: 4 decision/exit pairs × (top 50/20/10/5% and score > 0), on two fill models, of which
   I count 20 distinct: 20.
5. Top-buyer dump exit: 1. ML with wallet features: 2 targets × 2 selections: 4. Final code-path walk-forward: 2.
   Stress: 3 (not used for choosing). Night buys: 1. Past-97% and under-high reports: 3.

The finalists were chosen before the stress tests. The 80th-percentile threshold was the first one I tried with the
wallet model; I didn't scan thresholds there.

## Files

- `finalists.py`: the two finalists (`instant_pool_top20`, `instant_pool_pos`); `qlab.day_coins` + `qlab.pools`
  only; loads `model_t30.txt` and `model_meta.json`.
- `train.py`: builds rows through `finalists.day_rows`, runs the walk-forward, fits and saves the model.
- `wf_stress.py`, `run_finalists.py`: the stress tests and the in-sample run.
- Exploration: `groups.py`, `census.py`, `poolpaths.py`, `poolstats.py`, `inst*.py`, `cache_swaps.py`,
  `reserves.py`, `walletfeat.py`, `dumpexit.py`, `curvegroups.py`, `sim.py` + `validate.py` (my hybrid-exit
  simulator; 0.89 correlation with the shadow book's `ret`, not an exact copy).
- `cache/` (git-ignored): coins, pool grids, swaps, rebuilt reserves, features, walk-forward predictions.
