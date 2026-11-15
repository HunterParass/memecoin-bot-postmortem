# pool-lp: be the market instead of trading it (quant round, Ideas #404)

Lane: market making in the fresh PumpSwap pool while pump.fun's buyback agent buys it. Discovery days only
(Aug 10 - Sep 13, 29 days with data); nothing of the holdout read, nothing after the blind.

## In short

1. **Classic market making loses.** Every family I tried here loses on the old history:
   - providing liquidity (LP);
   - buying the dips between the agent's buys;
   - riding the agent to its end;
   - resting sells and ladders on the bot's own buys.

   The pool's fee is 1.25% a side, and only 0.02% of it (0.20% above 420 SOL of market cap) goes to the LPs. The
   price of the median pool also falls ~15% by g+300 and ~75% by g+900.
2. **One thing works: the drained-pool scalp.** The agent keeps buying ~0.62 SOL every ~11.8 s for its whole
   17.585 SOL budget, even once a coin has crashed. When the pool's effective SOL is down to ~21-23 (4-5 real SOL),
   each of its buys lifts the price ~5%, which is more than a round trip costs. So the scalp buys 1-3 s before the
   agent's next buy is due and sells into it 2 s after the buy lands.
   - The two finalists are +3.8% and +3.3% a trade.
   - Both pass the bar for 170 tries, are up in 5 of 5 weeks, and pass on the checking weeks.
   - The catch: the trades are few and small. 3-9 trades a day is 0.007-0.02 SOL a day at 0.07 SOL.
3. **It scales to ~0.25-0.5 SOL** if nobody trades against our own lift, which is what the pool model assumes. At
   1 SOL that assumption decides the answer.

## The pool model (poolmodel.py, mm.py)

- **The fee.** PumpSwap's constant product with pump.fun's fee tiers for canonical pools, from memebot/risk/costs.py
  and research/margin_study.py:
  - under 420 SOL of market cap: 1.25% (LP 0.02%, protocol 0.93%, creator 0.30%);
  - from 420 SOL: 1.20% (LP 0.20%);
  - and so on up the tiers.
  - Market cap = price x the mint's supply. The agent's tokens are burned.
- **The start state.** The canonical start is 84.990361 effective SOL (real SOL + the BOOST's 17.585 virtual SOL)
  against 206.9M tokens.
- **The rebuild.** Each pool is rebuilt swap by swap from qlab.pools():
  - the token reserve is exact;
  - k grows by the LP's share of each fee;
  - the fee tier follows the market cap.
- **Re-anchoring.** Where three swaps in a row aren't explained, the state re-anchors on the first of them, keeping
  the same k. The causes are a swap missing from the data, or swaps from before the data starts.
- **Check: each swap's reported SOL.** Over all 39.6M discovery swaps, against the rebuilt pool (check.py):
  - 99.53% within 0.4%, and 79.3% within 0.1%;
  - median error 0.014%;
  - 2 re-anchors a coin at the median (p90 13), and 7.9% of coins start late in the data;
  - 94.3% of coins explain 98%+ of their swaps, and 97.2% of coins have an agent.
- **Check: the rule's own sales.** Priced at the same moments (g+32 and g+302), the model's results against the
  outcomes' results:
  - correlation 0.93 / 0.98;
  - paired difference median +0.07 / +0.24 points (IQR about ±2).
- **The agent.** The coin's wallet with 8+ buys, no sales and ~17.585 SOL in all. 97% of coins have one at exactly
  17.5845 SOL. Where none does, every agent-like wallet counts: the agent sometimes changes wallets halfway, and
  copycat bots exist.
  - A live bot sees each agent buy land as the mint's supply falls.
- **Our trades.**
  - Fills: a decision at t fills at the state at t+2 s with our own impact.
  - Our trade's effect is replayed through the other swaps while we hold ("overlay"): their buys keep their SOL,
    their sales their tokens.
  - Costs: each pool trade pays the audited pool-sale cost (1.33%). The network fees are fixed in SOL, at the
    0.07-SOL figures, so they shrink with size. Everything goes through qlab.net.
  - Nothing is placed before g+2, and everything is closed by g+898.

## What I tried (170 looks in all, counted honestly)

The last two columns are my own split, walk forward: "choose" is Aug 10-30, "check" is Aug 31 - Sep 13.

| family | variants | best line (all discovery) | choose → check |
|---|---|---|---|
| LP, deposit t0 → withdraw t1 (t0 2/30/60, t1 60-898) | 14 + 3 screen | t30-300: -8.14% (90% -9.19 to -6.96) | all from g+30 negative; t2-x only by check-week jackpots |
| dip buys (drop d over 10 s while the agent buys, sell after m agent buys; d 0.15-0.5, m 1/2/4) | 15 + 4 screen + feature slices | d0.40 m4: -0.23% (90% -1.01 to +0.54) | -0.40 → +0.44 |
| ride the agent to its end in thin pools (x 35/45/60, 5-15 buys left) | 9 | x35 n15: +1.01%, median -12.8% | +3.00 → -10.74 |
| BOOST buys sold by market-making exits (hybrid, all at g+2, ladder into the first n agent buys, resting sells at 1.2-2x the entry) | 13 (+13 superseded, see below) | ladder n5: +0.23% vs today's hybrid -0.86% on the same pool | +0.94 → -2.41 |
| agent scalp, every pool depth (first version, lookahead: see the traps) | 10 + slices | x25: +1.09% (wrong) | n/a |
| agent scalp, no lookahead, no budget check | 12 | x23 e3: -1.12% | -0.59 → -2.08 |
| **agent scalp, the agent's budget left ≥ 0.6/1.0 SOL (x ≤ 21/23/25, 1/2/3 s early)** | 18 | see the finalists | positive in both halves for x ≤ 23 |

Baseline beside them: `BASELINE (today's rule): 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median
+1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes`.

On my pool pricing, today's hybrid on the same 1,547 buys scores -0.86%, with the audited fix applied. The 0.85-point
gap is pricing: the replay's candle interpolation against the rebuilt pool. So I compare the exits against -0.86%,
not -1.71%.

### Why each family failed, in plain words

- **LP.**
  - The LP's fee income from g+2 to g+300 is a median 0.2% of the pool's value (mean 0.6%). Most pools sit under
    420 SOL of market cap, where the LP gets 0.02% of each trade.
  - The IL of a pool that loses 15-75% of its price is many times that.
  - The LP also holds tokens on the BOOST's virtual SOL: the LP owns only the real reserves, so it is more exposed to
    the token than a plain 50/50 LP. Every window from g+30 loses 3-35%.
- **Dip buys.**
  - A sharp drop does bounce back while the agent buys, but by less than the 2.7% round trip. The deepest dips
    (40-50%) come nearest, at -0.2% to -0.5%.
  - The only pocket was dips in pools already drained of SOL, which led to the scalp.
- **Riding the agent to its end.** Other sellers outsell the agent's 17.6 SOL. The median trade loses 12-28%.
- **Market-making exits for the bot's own buys.**
  - A ladder of sales into the agent's first 3-5 buys beats today's hybrid by ~1.1 points on the same pool pricing,
    but only in the choosing weeks: in the checking weeks it loses to it (-2.41 vs +0.17).
  - Resting sells at 1.2-2x the entry trade the jackpots for a better "without the top 1%", and lose on the check.
  - Sizes:
    - At 1 SOL, today's hybrid falls to -3.37% (our own impact on an ~85 SOL pool).
    - The ladder holds up better, at -1.45% (scaling.py).
- **Agent scalp without the budget check.** Most of its trades come after the agent has spent its budget, and the
  buy it waits for never comes.

## The finalists (finalists.py)

Both are the same rule, the drained-pool scalp (strategies.agent_scalp), at 0.07 SOL:

- **The agent's rhythm.** After its 3rd buy, its next buy is due at its last buy + the median of its last gaps.
- **The decision.** The scalp acts when:
  - the pool's effective SOL is at most x_max;
  - the agent has 1+ SOL of its 17.585-SOL budget left (counted from its buys so far);
  - and the agent hasn't already bought again.
- **The buy** fills `early` seconds before the agent's buy is due.
- **The sale** is decided when the agent's next buy lands and fills 2 s later. If none comes within early + 6 s, the
  sale is decided then.
- One position a coin at a time.
- Nothing is fitted. The parameters were chosen on Aug 10-30 by the low end of the 90% interval, and checked on
  Aug 31 - Sep 13.

| finalist | discovery report line (tried = 170) | choose → check | most open |
|---|---|---|---|
| drained-pool scalp (x<=21, 1 s early) | 78 trades on 27 days, mean +3.82% (90% +2.56 to +5.11), median +1.88%, without the top 1% +3.82%, weeks up 5/5, +3.0 stakes; P(mean<=0) 0.000 vs 0.0003 for 170 tries -> CANDIDATE | +4.13 (61) → +2.71 (17) | 1 |
| drained-pool scalp (x<=23, 3 s early) | 269 trades on 29 days, mean +3.28% (90% +2.33 to +4.39), median +2.38%, without the top 1% +2.68%, weeks up 5/5, +8.8 stakes; P(mean<=0) 0.000 vs 0.0003 for 170 tries -> CANDIDATE | +3.34 (211) → +3.06 (58) | 1 |

- **How they spread.**
  - Week means: x<=21 runs 4.3 / 4.5 / 3.7 / 5.5 / 0.8, and x<=23 runs 5.0 / 2.6 / 2.8 / 1.1 / 7.7.
  - Days up: 21 of 27 and 25 of 29.
  - Coins: 66 and 172, at most 3-5 trades on one coin.
- **Positions.** At most 1 position open each, and 2 with both running. A trade lasts a median 3-5 s.

### Robustness (robust.py)

Each line is the x<=23 finalist; the x<=21 one moves the same way.

- **A fill 3 s after the decision** instead of 2: +3.05%.
- **Fills landing after their whole slot,** never in the middle of one: +3.22%.
- **Only coins whose rebuild explains 98%+ of swaps:** +3.07%.
- **Our impact charged twice,** with no overlay (pessimistic): +2.64% at 0.07 SOL.
- **Size.** Overlay on, mean % a trade and SOL a day; x<=21 moves the same way.

  | size (SOL) | x<=23 mean | x<=23 SOL a day |
  |---|---|---|
  | 0.07 | +3.28% | 0.021 |
  | 0.15 | +3.38% | 0.047 |
  | 0.25 | +3.36% | 0.078 |
  | 0.5 | +3.21% | 0.149 |
  | 1 | +2.86% | 0.27 |

  At 1 SOL with our impact charged twice, it loses -5.3%. A 1-SOL buy lifts a 23-SOL pool ~9%. If other bots sell
  into that lift before the agent's buy lands, the pool model's overlay is wrong. So I trust 0.07-0.25 SOL and call
  0.5-1 SOL unknown.

## Traps I hit (worth knowing for the other agents)

1. **"The agent will buy again" is lookahead.**
   - My first scalp only traded when a next agent buy existed in the tape. That made every pool depth look
     profitable.
   - With that removed, every variant lost (-1.1% to -2.1%), until the scalp counted what the agent has left of its
     fixed 17.585 SOL. The budget is known as the agent buys.
2. **Today's hybrid bar** (audit, Nov 15). The hybrid holds when the pool is at 1.1x the GRADUATION price G at g+30
   (memebot/strategy/boost.py HYBRID_AT_S, HYBRID_HOLD_X), not 1.1x the entry.
   - My first boost runs used 1.1x the entry judged at g+28, which flattered them (hybrid +0.35% vs -0.86% fixed).
   - All boost lines above are the fixed ones. The 13 superseded runs are counted in `tried`.
3. **Extreme pool states.** Some pools take 2,000-4,000 SOL of buys in their first minute and reach 500-2,000x the
   graduation price, fully explained by the constant product.
   - A plain "buy at g+2, sell at the last swap before t" reference scored +70% to +76% a trade, from 176 trades over
     +1,000%. The largest are coins of Sep 3-12.
   - Anyone pricing pool sales at "the last swap's state" should check whether such a sale could really fill, for
     example inside an atomic bundle. This is strat-pool's lane, so I only flag it.
4. **The pool's first swaps.** 7.9% of coins have no swaps in the data before their first, already-moved one. A
   pool is only known from that swap; mm.Coin.state returns None before it.

## Honest limits

- **The live signal.** The agent's buys are labelled from its wallet in the tape. A live bot would watch the mint's
  supply fall (its burn), which is a mechanism change to build, not a setting.
- **The constants.** The agent's budget (17.585 SOL) and the canonical start state are pump.fun's constants for
  Aug-Sep.
  - pump.fun changed BOOST after Sept 30 (negative virtual reserves) and on Oct 8 (fees kept in the pool).
  - Part of the holdout (Sep 14 - Oct 8) may run on different numbers. The exam will show it.
- **Competition.** Other bots may already scalp the agent. Their trades are in the tape, and the edge survived them in
  Aug-Sep.
- **The money.** At the bot's 0.07 SOL this makes about 0.01-0.02 SOL a day.

## Files

- `poolmodel.py`: the rebuild.
- `extract.py`: the cached pools() pulls.
- `mm.py`: fills, the overlay, costs and positions.
- `strategies.py`: the families.
- `grid.py`: the variants and their scores.
- `robust.py`, `scaling.py`, `check.py`: the checks above.
- `explore.py`: the first mechanism looks (price paths, the agent's sawtooth, sharp drops).
- `finalists.py`: the two finalists. On exam days it reads through qlab only, with no cache. A test on 2026-09-10
  gave the same trades through both paths.
- Caches are under `cache/` (ignored by git).
