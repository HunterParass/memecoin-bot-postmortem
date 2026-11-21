# x-stop: the sale after graduation as an optimal stopping problem (round 2, Ideas #406, Nov 21)

## In plain English

**Nothing clears the bar. The hybrid's sale is already as good as any sale I could find, and the reason is simple.**

1. **While the buyback agent is buying (g+30 to about g+320), the pool's price is a coin flip with no drift.** The
   average graduate is worth +13.4% sold at g+30, +14.4% at g+180 and +13.9% at g+300. A model given everything the
   bot could know (price, momentum, the agent's buys and budget left, buy and sell flow) forecasts the next 30 to
   180 seconds no better than "no change" (out-of-sample R2 between -0.02 and 0.00).
2. **When the price is a coin flip, every selling rule earns the same on average.** That is the mathematics
   (optional stopping), and the data agrees: Longstaff-Schwartz, dynamic programming and the fitted boundaries all
   land within noise of today's hybrid. 30 variants: the honest ones read **-0.3 to +0.4 points a buy**, the bar is
   +1.
3. **The one sure thing is the cliff.** Once the agent's ~17.6 SOL is spent the price falls about 30% in the next
   five minutes, on every kind of coin. No state at g+330 picks coins that go on rising (the best tenth by forecast
   still loses 16-23% on average). The hybrid already sells before the cliff.
4. **"Only small wins" is a shape, not money left on the table.** The hybrid sells 64% of graduates at g+30 for
   about +0, and holds the strong 36% to g+300. Its whole profit is the right tail it keeps: the top 1% of its
   trades bring +102 stakes on a book that ends at -81.
   - Holding *everything* to g+300 gives the same average (+0.27 a buy, 90% -1.2 to +1.7) with wins of +50% or more
     on 17% of buys instead of 10%, and a win rate of 48% instead of 52%.
   - Selling everything at g+30 gives the same average too (-0.17), with wins of +50% on 5%.
   - So the owner can choose the shape for free, bigger wins and bigger losses or the opposite, but not a better
     average. A perfect seer would make +95% a graduate; none of it is forecastable from what the bot sees.
5. **The typical trade can be made ~2 points better, at the price of the jackpots.** Every fitted policy sells
   early pops and beats the hybrid on 42-45% of buys (worse on 34-35%), and with both 1% tails removed it reads +2.
   But it then sells the handful of coins that go 5-10x during the buyback (the hybrid held them: +1,209%, +986%,
   +732%, +675%), and those few trades cancel the rest. Round 1 found the same trade-off.
6. **Partial sales can't help the average.** The payoff is linear in the share sold, so a split sale is the average
   of two plain sales less 0.15 points for the extra sale. Half at g+30 and half at g+300: -0.07. A quarter kept
   as a "runner" to g+898: -3.12, worse in 8 of 8 weeks.

**The bar check, the best variant (`lsm_ridge_small_clip1`, the best of 30):**

| the bar | read | pass |
|---|---|---|
| stitched gain of +1 a buy | +1.79 | yes |
| 90% interval above zero | +0.50 to +3.13 | yes, before the variant count |
| positive in 6 of 8 folds | 5 of 8 | **no** |
| holds without the top 1% | +1.27 by its own best trades; **-0.25** without its top 1% of differences | **no** |
| honest against 30 variants | its cross-fitted twin reads +0.04, its five neighbours +0.09 to +0.99 | **no** |

No `candidate.json`: nothing clears. How likely the best one is to hold live: unlikely, about one in five, because
its edge disappears when the same method is fitted without looking at its own training paths.

## 1. The set-up

- **The buys:** today's rule's 2,835 eligible buys on all 48 days (Aug 10 - Oct 6), unchanged. 2,345 graduate into
  a pool with data and are sold there; 490 are sold on the curve (the 2 h stop) and are identical on both sides.
- **The reference:** today's hybrid on `exits/exitsim.py` (`xs.P()`): -3.12% a buy on all 48 days (`ret`: -3.69),
  -3.35% on the 8 fold weeks.
- **The decision grid:** every 5 s from g+5 to g+895, and a forced sale at g+898 (the pool is known to g+900).
- **The state at each moment** (`xpanel.py`, only swaps with `ts <= t`): seconds since g; price vs G, vs the entry,
  vs the pool's first price; the fall from the pool's high; the moves of the last 10/30/60 s; the agent's flagged
  buys so far, its spend, its budget left (17.58 SOL less the spend), seconds since its last buy; buy and sell SOL
  of the last 10/30/60 s without the agent; net flow since g; swaps and volatility of the last 30 s; big sells;
  the wait from the entry to g.
- **Pool depth** is not a separate state: a PumpSwap pool is a constant-product pool seeded the same way at every
  graduation, so its depth is a function of its price.
- **Fills:** the pool price 2 s after the decision, priced as `exitsim.pool_fill_px` does, at `qlab.net`'s costs.
  The panel's own copy of the hybrid matches the simulator's on 98.5% of trades exactly (mean gap +0.014).
- **Walk-forward:** the 8 ISO weeks from Aug 17 to Oct 5. Each week's models are fitted on earlier weeks only (the
  week of Aug 10 only trains). 2,446 buys are scored.
- **The mathematics.** The net return is linear in the fill price and waiting costs nothing by itself, so the
  entry drops out: sell now iff `E[fill now | state] > E[fill at the best later stop | state]`. The regressions fit
  `y = (continuation fill - fill now) / price now` and sell at the first time with a negative forecast.

## 2. What the paths offer (nothing fitted, `out_describe.txt`)

| sell every graduate at | mean net % | median | against the hybrid |
|---|---|---|---|
| g+5 | +11.8 | +10.6 | -1.5 |
| g+30 | +13.4 | +11.3 | +0.0 |
| g+60 | +13.0 | +11.2 | -0.3 |
| g+120 | +13.5 | +11.6 | +0.2 |
| g+180 | +14.4 | +11.7 | +1.1 |
| g+240 | +14.5 | +11.5 | +1.1 |
| g+300 | +13.9 | +10.4 | +0.6 |
| g+330 | +13.1 | +10.4 | -0.2 |
| g+360 | +7.1 | +3.9 | -6.2 |
| g+450 | -3.3 | -15.4 | -16.6 |
| g+600 | -12.1 | -39.6 | -25.5 |
| g+898 | -25.7 | -72.1 | -39.1 |

- **The seer.** Selling each coin at its best 5-second fill: +95.3% a graduate. The best moment is spread evenly
  over the 15 minutes (18% in the first 30 s, 19% after g+600), which is what a driftless random path looks like.
- **The hybrid's two groups.** From g+30 to g+300 the price ratio averages 1.007 on the coins it sells and 1.002 on
  the coins it holds: neither call costs or earns anything on average.

## 3. The methods and their lines (30 variants, all counted)

Format: stitched paired gain a buy (90% by day resampling), folds positive, the 8 weekly gains, without the top 1%
(by the policy's own return / by the paired difference / by either side's return).

**Batch 1, pre-specified (10):**

```
lsm_ridge_small:        gain +1.07 (-0.38 to +2.54), folds+ 5/8 [+3.3 +2.2 -3.1 -1.0 +3.7 -1.3 +1.1 +2.5], w/o top1% +0.83 / -0.77 / +2.93
lsm_ridge_small_clip1:  gain +1.79 (+0.50 to +3.13), folds+ 5/8 [+2.4 +3.5 -3.8 -0.9 +4.7 -0.4 +3.2 +3.1], w/o top1% +1.27 / -0.25 / +3.08
lsm_ridge_tiny:         gain -1.25 (-2.81 to +0.32), folds+ 3/8
lsm_gbm:                gain -2.12 (-4.07 to -0.19), folds+ 1/8
lsm_gbm_clip1:          gain -6.71 (-9.09 to -4.30), folds+ 0/8
dp_price:               gain +0.09 (-1.66 to +1.88), folds+ 6/8 [+3.2 +0.6 -5.7 +2.0 +0.7 -6.1 +3.6 +2.2], w/o top1% -0.21 / -1.73 / +0.62
dp_price_agent:         gain +0.03 (-1.60 to +1.68), folds+ 5/8
dp_price_agent_mom:     gain +0.20 (-1.59 to +1.97), folds+ 5/8
wf_best_fixed_time:     gain -0.74 (-2.16 to +0.64), folds+ 3/8   (picks among 180 times each fold)
wf_best_hybrid(72):     gain -0.14 (-1.30 to +0.98), folds+ 3/8   (picks among 72 judge/bar/sale settings each fold)
```

- `lsm_ridge_*`: Longstaff-Schwartz, backward over the 180 times, a ridge regression at each time on 14 terms of
  the state (`small`) or 4 (`tiny`); `clip1` caps the targets at +-100% of the price.
- `lsm_gbm*`: the same sweep with boosted trees on the whole state, a decision every 15 s.
- `dp_*`: fitted value iteration on a grid (time x 14 price buckets, optionally x "the agent bought in the last
  25 s" x "up over the last 30 s"), a Markov chain estimated on the training weeks and solved exactly.

**Batch 2, the follow-ups (14):**

```
lsm_ridge_clip1_cf5:        gain +0.04 (-1.38 to +1.32), folds+ 4/8
lsm_ridge_raw_cf5:          gain +0.26 (-1.24 to +1.70), folds+ 4/8
lsm_gbm_cf5:                gain +0.12 (-1.25 to +1.43), folds+ 5/8
lsm_gbm_clip1_cf5:          gain +0.15 (-1.27 to +1.50), folds+ 5/8
lsm_ridge_clip1_end330:     gain +0.40 (-1.01 to +1.81), folds+ 6/8, w/o top1% +0.33 / -1.28 / +2.32
lsm_ridge_clip1_cf5_end330: gain -0.06 (-1.62 to +1.40), folds+ 4/8
lsm_gbm_cf5_end330:         gain -0.27 (-1.69 to +1.09), folds+ 4/8
lsm_ridge_clip0.5:          gain +0.99 (-0.58 to +2.53), folds+ 5/8
lsm_ridge_clip2:            gain +0.48 (-1.16 to +2.06), folds+ 5/8
lsm_ridge_clip1_lam0.2:     gain +0.39 (-1.10 to +1.88), folds+ 4/8
lsm_ridge_clip1_win12:      gain +0.09 (-1.69 to +1.84), folds+ 4/8
lsm_ridge_clip1_step3:      gain +0.36 (-1.20 to +1.88), folds+ 4/8
lsm_ridge_clip1_held_only:  gain +0.72 (-0.48 to +1.91), folds+ 6/8, w/o top1% +0.66 / -1.04 / +2.15
lsm_ridge_clip1_weak_only:  gain +1.02 (-0.07 to +2.12), folds+ 5/8, w/o top1% +0.74 / -0.39 / +0.74
```

- `cf5`: **cross-fitting.** Plain Longstaff-Schwartz decides each training path's exercise with a regression
  fitted on that same path, so its continuation values come out too rosy (foresight bias), worse the more flexible
  the model. With `cf5` each path's exercise uses a model fitted on other days.
- `end330`: the forced sale at g+330 (the agent's budget is spent), not at the data's end.
- `held_only` / `weak_only`: the model times only the coins the hybrid holds / only the coins it sells at g+30.

**The shapes, fixed rules with nothing fitted (6, `out_tail.txt`):**

| rule | gain a buy (90%) | folds + | median | wins | wins of +50% or more | sd |
|---|---|---|---|---|---|---|
| today's hybrid | 0 | - | +1.5 | 52% | 9.8% | 72 |
| sell all at g+30 | -0.17 (-1.52 to +1.21) | 4/8 | +7.0 | 61% | 5.4% | 50 |
| hold all to g+300 | +0.27 (-1.18 to +1.72) | 4/8 | -2.9 | 48% | 17.4% | 81 |
| hold all to g+240 | +1.12 (-0.29 to +2.59) | 4/8 | -0.8 | 50% | 16.8% | 74 |
| sell 1.2x+ at g+30, the rest at g+300 | +0.18 (-1.61 to +1.89) | 4/8 | +3.1 | 52% | 16.8% | 67 |
| half at g+30, half at g+300 | -0.07 (-1.00 to +0.85) | 4/8 | +2.2 | 52% | 9.5% | 59 |
| hybrid, a quarter of each held coin to g+898 | -3.12 (-3.78 to -2.48) | 0/8 | -1.1 | 49% | 7.6% | 73 |

In-sample ceilings (fitted and scored on the same weeks; an optimist's bound, not counted, `out_diag.txt`):
`dp_price` +2.78, `dp_price_agent_mom` +3.26, `lsm_ridge_small` +4.41, `lsm_gbm` +15.49, the best of the 72 hybrids
+1.48 a graduate. The trees "find" +15 in sample and -2 out of it: the pool's paths are noise to them.

## 4. The shape of the learned policies, in plain words

- **The value map (`out_boundary.txt`, the DP fitted on all 48 days).** What waiting is worth over selling now, in %
  of the price now:

  | time | under 0.8x G | 0.9-1.1x | 1.2-1.5x | 2x and more |
  |---|---|---|---|---|
  | g+35 | +9 to +13 | +4 | +1 | +3 to +6 (7 coins) |
  | g+125 | +3 to +5 | +3 to +4 | +1 | +2 to +11 |
  | g+215 | +2 to +3 | +2 | -0.7 to +1 (sell) | -1 (sell) |
  | g+275 | 0 to +2 | +0.7 | 0 (sell) | mixed |
  | g+320 | -0.5 (sell) | -0.4 (sell) | 0 | mixed |
  | g+335 | -5 to -8 (sell) | -3 (sell) | -0.4 (sell) | -1 (sell) |

  In words: **hold almost everything through the buyback, sell the strong coins first (from ~g+215) and everything
  by g+320; after g+335 selling at once is right in every cell.** This is the opposite of the hybrid's g+30 call
  (it sells the weak and holds the strong). But the map's "+4%" is in-sample, and out of sample it is worth +0.09.
- **Plain Longstaff-Schwartz (ridge)** agrees with the map: its median sale is at g+225; it sells early pops that
  are still rising (price 1.1-1.25x G, up 9-12% in 30 s), holds coins under G, and loses 18 points a trade on the
  quarter of coins it is still holding at g+280-340.
- **Cross-fitted Longstaff-Schwartz says the opposite: sell at once.** Median sale g+30; half the coins are sold in
  the first 30 s. Take away the foresight and the regression sees no value in waiting.
- **Two honest fits, two opposite policies, the same result.** That is the signature of a driftless price: the
  policy is set by noise because nothing separates the choices.
- **Where the differences come from (`out_anatomy.txt`, `out_anatomy_cf.txt`).** The median paired difference is
  0.00. The policy is better on 42-45% of buys and worse on 34-35%; with both 1% tails removed it reads +2.0 to
  +2.3. The 24 worst differences sum to -62 to -85 stakes, the 24 best to +38 to +50. The worst are always the
  hybrid's jackpots, sold by the policy between g+5 and g+60.

## 5. The right tail: is it missed?

- **During the buyback: no.** At g+30 a model's forecast of the move to g+300 doesn't sort the coins (by forecast
  tenth, low to high: -3 +3 +1 +1 +5 -2 -2 -5 -4 +5%).
- **After the buyback: no.** From g+330 to g+630 the price falls 28.7% on average. Sorted by a model's forecast,
  the best tenth still falls 16% (31% of them rise; 1% double). To g+898 the best tenth falls 23%.
- **What the hybrid already does:** it keeps the buyback's own tail on the strong coins. That tail is the book: +102
  stakes from the top 1% of trades.
- **What this data can't say:** whether the rare coin that is still at 3x+ when the agent stops keeps running past
  g+900. The pool data ends there. See the recorder list.

## 6. The Hawkes model of the buy flow (optional part, `out_hawkes.txt`)

- A graduate gets 670 non-agent buys and 480 sells in its first 330 s on average (median 474 buys).
- **The spike is at the start.** Buys a second: 2.8 in g+0-5, 3.3 in g+5-15, 2.5 in g+30-60, 1.7 by g+240-330. A
  coin's busiest 10 s starts by g+23 on half the coins. By the hybrid's g+30 call the peak has usually passed.
- **The fit:** baseline 0.13-0.22 buys a second, **branching ratio ~1.0** (every buy sets off about one more),
  half-life 2-4 s. Part of that 1.0 is coins differing from each other, which a pooled fit reads as self-excitation.
- **It forecasts flow, not price.** Its forecast of the next 30 s of buys has an out-of-sample R2 of 0.64, no better
  than counting the last 30 s (0.64). Its correlation with the price's next 30 s move is 0.000, with the next 120 s
  -0.017. The flow is persistent and the price has already moved with it.

## 7. What the bot should record (report-only, for a later registered read)

Nothing here needs a paper test. These recorders would let the same study be read once on live coins, where the
agent now buys every 11 s and stops ~20 s sooner than in this data:

1. **The pool's path after our sale.** For every graduate the rule bought, the pool price every 15 s from g to
   g+600, also after the bot has sold. It gives the "shape menu" of section 3 live (sell all at g+30, hold all,
   the hybrid) and where the cliff is now. Cost: one `getMultipleAccounts` on the pool's two vaults a look, ~40
   looks a graduate; at ~38 graduates a day about 45k RPC credits a month (my estimate; the plan has ~140k spare).
2. **The cliff's clock.** The time of the agent's last buy, its total spend, and the pool price at that buy and
   15/30/60 s after. In this data the price holds to g+330 and is 6 points lower by g+360. If the agent now stops
   near g+305-324, the hybrid's g+294-306 sale sits right at the edge. No extra RPC if read from the tape the bot
   already takes for its agent-timed sale.
3. **The jackpots' afterlife.** For any bought coin at 2x G or more at the agent's last buy, the pool price every
   60 s to g+3600. It is the one right-tail question this data can't answer, and it is about 1 coin in 50.
4. **Three shadow sales a graduate, on paper:** all at g+30, all at the agent-timed sale, and the hybrid. Derived
   from recorder 1, no extra cost. A later registered read checks "same average, different shape" on live fills.
5. **The fill against the model.** The bot's real pool fill next to the pool price 2 s after its decision, for
   sales into the agent's buys. Everything here assumes they match.

## 8. Notes for the lead

- **Variant count: 30** (10 + 14 fitted, 6 fixed shapes). Two of them pick each fold among 180 fixed times and 72
  hybrid settings. The in-sample ceilings and the forecasting tests are diagnostics, not variants.
- **`ret_look`:** the entry doesn't move, so it doesn't apply. **F:** no candidate, so not checked.
- **Blinding:** nothing after Oct 6 was read; no exposure to log.
- **A caution for anyone reusing Longstaff-Schwartz here:** without cross-fitting it reports a gain that the
  cross-fitted version doesn't confirm (ridge: +1.79 against +0.04), and with trees it reads +15 in sample.
- **Files:** `xload.py` (loader over exitsim's), `xpanel.py` (the decision panel), `xstop.py` (the methods, the
  score), `run1.py` / `run2.py` (the variants, logged in `variants.jsonl`), `describe.py`, `diag.py`, `anatomy.py`,
  `tail_test.py`, `hawkes.py`, and their `out_*.txt`.
- **Against the agent-timed hybrid** (the sale on the agent's buy at g+294-306, `xs.P(sale_agent=True,
  sale_s=306)`, -3.05 a buy on the fold weeks): the best variant reads +1.49 (+0.21 to +2.79), 5 of 8 folds; its
  cross-fitted twin -0.26.
