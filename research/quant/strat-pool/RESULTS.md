# strat-pool: the graduation and the buyback agent (quant round, Nov 15)

Lane: the last seconds of the curve and the pool's first 15 minutes. Discovery only (29 days, Aug 10 - Sep 13 2026),
all through `qlab`; chosen on the earlier half (Aug 10-23, 13 days), checked on the later half (Aug 24 - Sep 13,
16 days). **67 variants tried and counted** (`cache/<data>/tried.json`; the R0 rebuild of today's rule is a check,
not counted).

## The answer in one paragraph

**Buy at 99% of the graduation price on the curve, not at 85%.** Then do two things.
- While waiting on the curve, sell if the price falls 20% under the fill (a coin stuck at 99% that starts falling is
  usually a rug).
- Once it graduates, sell into the pool's early spike at 1.5-1.7x the fill, else on the agent's buy from g+294 s.

On discovery that makes **+3.6 to +3.9% a trade** against the baseline's **-1.71%**, and **+2.3 to +2.4% without the
top 1%** (baseline -5.02%). It wins in 4-5 of 5 weeks.
- **The honest worst case** (unpriced trades at -100%, every unfilled 99% decision charged 0.15%; the exam's
  CONSERVATIVE): **+2.5 to +2.7%**, and +1.2% without the top 1%.
- **The halves:** the earlier half reads about +5.5% and the later half about +2%, so the edge is smaller in the
  later weeks. Everything else in the lane (pool buys at graduation, opening
filters, dips while the agent buys, combinations with today's rule) loses or is noise.

## The baseline and the check of this simulator

    BASELINE today's rule (eligible): 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
    R0 today's rule rebuilt: 1520 trades on 29 days, mean -1.82% (90% -4.46 to +1.02), median +1.97%, without the top 1% -5.39%, weeks up 1/5, -27.6 stakes; P(mean<=0) 0.855 vs 0.0007 for 67 tries -> not yet

R0 rebuilds today's buys at their own fills (`entry_ts`/`entry_px`) with this folder's exits on the trade-level pool:
- the 30 s hybrid, with the bar at 1.1x the graduation price (boost.py HYBRID_HOLD_X);
- the agent-timed sale (from 294 s);
- the 2 h curve stop.

It matches `ret` on the mean (paired difference +0.07 points, median 0.00). Single trades differ: the book prices
on 1-second candles, this folder on each swap. The audit (Nov 15) found that rounds 1-4 had the hybrid's bar at 1.1x
the *entry*. That credited about 1 point of extra edge to every variant on today's exit. It's fixed, everything was
re-run, and the entry-relative bar is kept as its own variant (R7, counted): -0.93%.

## What the data says about the mechanism (both halves agree)

- **The agent** is a fresh wallet per coin that only buys: 26-30 buys (median 28-29), 17.58 SOL in all, 11.7 s
  apart (p10-p90 11.0-13.5 s). Its buys run 0.35-1.4 SOL each (median 0.60). The first comes at g+6 s (median), the
  last at g+348-356 s. Such a wallet is on 99.7% of graduates; the rhythm rule here tags it on 99.0% / 95.5% (earlier / later half).
  This folder tags its buys by that rhythm, using only buys
  up to each decision. Live, its signer (the BOOST authority) tags them at once.
- **The pool** opens at 1.00x the graduation price (first swap ~2.5 s after g). Then:
  - its median slides: 1.00x at g+30, 0.96x at g+120, 0.85x at g+294, 0.67x at g+400 and 0.2x at g+898;
  - its mean stays ~1.04x until the agent stops, then falls (0.78x at g+898);
  - on the way, the median graduate's highest price before g+292 is **1.45x** the graduation price, and 49% reach
    1.46x+.

  The pool trades busily at that peak (a median 89 swaps in the 10 s after it), and even its sell swaps print at
  1.43x. So the early spike is real and can be sold into; it isn't one stray swap.
- **The curve's end:** 85% of the coins that reach 85% graduate. The share is 90.5% at 90%, 94.5% at 95%, 96.5% at
  97% and 98% at 99%. But the curve usually completes within seconds (median 3 s from 95%, 0 s from 99%: the trade
  that reaches 99% is usually the completing buy). So a buy at 99% fills only on the coins that linger there. Those
  fill at a median 0.974x and include more stragglers: 7% of them never graduate.
- **Never-graduates are what kill the 85% rule:** 238 of today's 1,547 buys lose -80% each (-190 stakes), against
  +165 stakes from 1,309 graduates. They don't fall at once. A 99% buy that never completes is at 0.96x its fill
  after 5 s, 0.90x after 15 s, 0.72x after 60 s and 0.39x after 120 s. That's why a curve stop works there.

## What was tried (67 variants) and what happened

All lines are `qlab.report` on discovery, with `tried` = 67. The full list is in the appendix.

| family | idea | variants | best result | verdict |
|---|---|---|---|---|
| A1-A4 | buy at 90/95/97/99% on the curve; today's exit, the agent sale, g+10, g+30; shorter curve stops; a fast or busy finish | 14 | A2 0.99 agent294 +2.34% (without top 1% -2.91%) | jackpots only |
| A5, A7 | the same with a **curve drop-stop** (10/20/30%), other pool exits (split, hybrid, trailing), 98%, at night | 16 | A5 0.99 stop20 agent294 +3.69% (without top 1% -1.55%) | the stop is worth ~1.4 points; still jackpots |
| A6 | which late buys stall: an out-of-fold classifier on the curve's last trades (AUC 0.55-0.61) | 2 | no lift that holds at 99% | dropped |
| **A7-A8** | **the take-profit**: 1.3/1.4/1.5/1.7/2.0x the fill, then the agent sale | 8 | **+2.8 to +3.9% at every level, +1.5 to +2.4% without the top 1%** (after the gap fix) | **the finding** |
| B1-B2 | buy the pool at graduation (g+2 s); sell at g+30, g+120, the agent, 3 buys left, g+898, take-profit | 8 | B2 tp1.5 -0.48% | loses: the edge is the curve's last %, not the pool |
| C1-C4 | buy the pool at g+2 / g+15 only if it opened under 0.95x / 1.05x, the agent seen, buyers ahead | 7 | C4 +0.86% (later half +0.01%) | no; a pool under 0.95x at g+15 keeps falling (-7%) |
| D1-D3 | buy dips while the agent still buys (20/35% under the high, 25% under the graduation price) | 5 | D3 +0.20% | no |
| R1-R7 | today's rule with other sales: 3 agent buys left; half held to g+898; a second stake at g; the curve stop; the take-profit; the entry-relative bar | 7 | R5 rule + tp1.5 -1.42% (R0 -1.82%) | the take-profit helps today's rule ~0.4 points, not enough |

In plain words:
- **Selling into the agent works; buying into it doesn't.** The pool's typical coin slides from the opening while the
  agent buys. Buying at graduation and holding loses, wherever the sale is timed: the sale timed to the agent's last
  buys (`left3`) was no better than the 294 s sale, and holding past the agent (g+898) loses 27% a trade.
- **The curve's last percent is where the money is**, as #313/#245 found for the pool. Buying at 99% skips 85-99% of
  the climb, but also most of the never-graduates.
- **The take-profit is what makes the typical trade positive.** About half the graduates spike to 1.45x the graduation
  price within the agent's first minutes and then slide. Selling the spike turns the median trade from -11% into
  +1 to +20% at the 1.3-1.7x levels (-5% at 2.0x), and the mean without the top 1% from -1.55% into +1.5 to +2.4%.

## The finalists (finalists.py)

Both are the same mechanism, so they're correlated. The second is there for its larger sample, not as an independent
bet.

**Re-frozen Nov 15 after the audit.** The auditor reproduced 1,724 of the 1,727 trades coin by coin, and found the
fills and the take-profit price fair. One bug inflated the result:
- **The bug:** when the pool had no price at the agent-timed sale (a data gap), the take-profit was still allowed to
  fire later. That kept 3 Sep 3 coins whose pool data starts at g+314 to g+558 only because they spiked after the gap
  (+0.12 of the mean).
- **The fix:** such a trade is now unpriced (dropped, as the baseline drops its no-pool coins); the trailing exit got
  the same rule. Nothing else changed.
- **The conservative line:** `CONSERVATIVE` in finalists.py (scored by the exam beside FINALISTS) counts those trades
  at -100%. It also charges 0.15% of a stake for every 99% decision that didn't fill (the curve completed first, the
  completing trade's own included; 0.000105 SOL, memebot/risk/costs.py:71 with boost.py:204's priority fee), spread
  over the day's trades. It reproduces the auditor's number exactly.

Through `exam.rows_of` and the exam's loader on discovery (no errors; at most 4 open):

    late-curve-99 stop20 tp1.7 day: 1724 trades on 29 days, mean +3.90% (90% +1.55 to +6.41), median +0.91%, without the top 1% +2.39%, weeks up 4/5, +67.2 stakes; P(mean<=0) 0.002 vs 0.0007 for 67 tries -> not yet
    late-curve-99 stop20 tp1.5 all-hours: 2229 trades on 29 days, mean +3.58% (90% +1.90 to +5.33), median +12.57%, without the top 1% +2.28%, weeks up 5/5, +79.8 stakes; P(mean<=0) 0.001 vs 0.0007 for 67 tries -> CANDIDATE
    CONSERVATIVE late-curve-99 stop20 tp1.7 day: 1737 trades on 29 days, mean +2.68% (90% +0.07 to +5.32), median -0.49%, without the top 1% +1.18%, weeks up 4/5, +46.6 stakes; P(mean<=0) 0.044 vs 0.0007 for 67 tries -> not yet
    CONSERVATIVE late-curve-99 stop20 tp1.5 all-hours: 2242 trades on 29 days, mean +2.54% (90% +0.53 to +4.55), median +11.40%, without the top 1% +1.24%, weeks up 3/5, +57.0 stakes; P(mean<=0) 0.021 vs 0.0007 for 67 tries -> not yet

The counts behind the conservative line:
- tp1.7 day: 13 unpriced buys. Of the 99% decisions that didn't fill, 982 saw the curve still open; on 4,085
  more, the 99% trade was the completing buy itself.
- tp1.5 all-hours: 13 unpriced, 1,267 + 5,301.
- Unpriced at -100% alone: +3.12% / +2.98%.
- Charging only the curve-open failures (the looser reading): +3.04% / +2.89% (+1.54% / +1.60% without the top 1%).

The numbers below in this section are from before the fix (they moved by about 0.1 point; the 3 gap coins).

### 1. `late-curve-99 stop20 tp1.7 day`

    (before the fix) A8 eoc 0.99 curve-drop0.20 tp1.7 agent294: 1727 trades on 29 days, mean +4.01% (90% +1.64 to +6.52), median +1.26%, without the top 1% +2.51%, weeks up 4/5, +69.2 stakes; P(mean<=0) 0.002 vs 0.0007 for 67 tries -> not yet

- **The rule:**
  - **Watch:** every coin the scanner sees for the bot's 2 h wait.
  - **Buy:** at the first curve trade at 99%+ (fill 2 s later; none if the curve completed).
  - **On the curve:** sell 2 s after any trade 20% under the fill (else the 2 h curve stop).
  - **In the pool:** sell at the first swap at 1.7x the fill, else on the agent's buy from g+294 s.
  - **Night:** no buys 00-05 UTC (as the certification).
- **Why 1.7:** it was the best take-profit on the earlier half (+6.13%; 1.5: +5.50, 2.0: +5.15, 1.4: +4.37,
  1.3: +4.05). The later half reads +1.92% (+0.70% without its top 1%).
- **Weeks:** +5.74, +6.46, +2.51, -0.52, +3.65.
- **Volume:** ~60 trades a day (1.12x the baseline's buys), held a median 5 minutes (p10 24 s), at most 4 open at once.
- **How trades end:**
  - 28% at the take-profit: +70% average;
  - 57% to the agent: -18%;
  - 7% stopped on a coin that never graduated: -44%;
  - 7% stopped on a coin that graduated later: -24% (the stop's cost).
- **Stress:**
  - one more second to react: +3.75% (fewer fills: more curves complete first);
  - held to 2 positions at once: +4.04% (CANDIDATE-level, P 0.001);
  - a fresh build from qlab gives the same trades as the cache.

### 2. `late-curve-99 stop20 tp1.5 all-hours`

    (before the fix) A8 eoc 0.99 curve-drop0.20 tp1.5 agent294 +night: 2234 trades on 29 days, mean +3.68% (90% +2.01 to +5.41), median +13.14%, without the top 1% +2.39%, weeks up 5/5, +82.3 stakes; P(mean<=0) 0.001 vs 0.0007 for 67 tries -> CANDIDATE

- **The rule:** the same, with the take-profit level that was fixed before the sweep (1.5x) and buys at all hours.
- **Halves:** earlier +5.57%, later +1.92% (+0.83% without its top 1%).
- **Weeks:** +3.74, +7.11, +1.03, +1.73, +4.91.
- **Stress:** one more second to react (day only): +3.85%.
- **Volume:** at most 4 open at once.

## Caveats (please read before believing it)

- **The later half is weaker** (about +2% against +5.5%, and only about +1% without its top 1%). The week of Aug 31 is
  near zero. The edge may be shrinking.
- **The timing matters.** It needs a per-trade feed of the watched coins' curves, deciding on the trade that reaches
  99% (the bot's 5 s scanner would miss most of these: the median coin completes 0-3 s after 99%).
- **pump.fun has changed since the data.** The data ends Oct 8, mostly before pump.fun's Oct 7-8 release. Since then
  the curve's finisher can buy straight into the pool at its opening (research/PUMP_CHANGES_NOV15.md): one more holder
  selling into the same spike. And since Nov 4 the agent buys every 11 s and ends ~20 s sooner.
- **The fills.** Pool fills are the last swap's price 2 s after the decision (the lab's convention for everyone).
  The take-profit's fills come right after a busy spike, where buy swaps print a little above the mid. The prices
  10 s later (sell swaps only, median 1.43x) say the level is real, but a point or so could be fill optimism.
- **Sample size.** At most 4 open at once at 0.07 SOL; capped at 2 it's the same. 1,700-2,200 trades on 29 days: the
  90% interval is wide (+1.6 to +6.5).

## Files

- `poolsim.py`: the loader (rows from qlab.day_coins, arrays cached under cache/), the causal agent, fills, pool
  exits (fixed, agent, buys left, hybrid, take-profit, trailing, split), the late-curve entry and the curve stop.
- `families.py`: every variant (the registry is the count); `run.py`: scores them; `explore.py`: the mechanism.
- `eoc_table.py`: the stall classifier's table (A6); `model.py`: a pool-state model, built but not run (the families
  showed no pool entry worth modelling).
- `finalists.py`: the two finalists, frozen (no fitted parameters; fixed numbers).

## Appendix: every variant scored (discovery, tried = 67; after both audit fixes)

The two stall classifiers (A6) were scored inside eoc_table's check, not here: no lift that held at 99%.

    R0 today's rule rebuilt: 1520 trades on 29 days, mean -1.82% (90% -4.46 to +1.02), median +1.97%, without the top 1% -5.39%, weeks up 1/5, -27.6 stakes; P(mean<=0) 0.855 vs 0.0007 for 67 tries -> not yet
    R7 rule, hybrid bar 1.1x the entry (rounds 1-4's bar, as a variant): 1520 trades on 29 days, mean -0.93% (90% -3.52 to +1.93), median -2.28%, without the top 1% -4.55%, weeks up 2/5, -14.2 stakes; P(mean<=0) 0.717 vs 0.0007 for 67 tries -> not yet
    A1 eoc 0.90 today-exit: 5102 trades on 29 days, mean -0.59% (90% -2.46 to +1.16), median -4.52%, without the top 1% -7.10%, weeks up 2/5, -30.1 stakes; P(mean<=0) 0.693 vs 0.0007 for 67 tries -> not yet
    A1 eoc 0.95 today-exit: 3727 trades on 29 days, mean -1.23% (90% -3.75 to +1.38), median -5.59%, without the top 1% -7.28%, weeks up 3/5, -46.0 stakes; P(mean<=0) 0.798 vs 0.0007 for 67 tries -> not yet
    A1 eoc 0.97 today-exit: 2954 trades on 29 days, mean +0.26% (90% -2.62 to +3.26), median -4.96%, without the top 1% -5.95%, weeks up 3/5, +7.8 stakes; P(mean<=0) 0.451 vs 0.0007 for 67 tries -> not yet
    A1 eoc 0.99 today-exit: 1686 trades on 29 days, mean -0.09% (90% -3.37 to +3.28), median -4.98%, without the top 1% -4.90%, weeks up 2/5, -1.4 stakes; P(mean<=0) 0.543 vs 0.0007 for 67 tries -> not yet
    A2 eoc 0.95 agent294: 3799 trades on 29 days, mean +0.68% (90% -2.13 to +3.63), median -12.07%, without the top 1% -5.79%, weeks up 4/5, +25.8 stakes; P(mean<=0) 0.365 vs 0.0007 for 67 tries -> not yet
    A2 eoc 0.95 g+10: 3661 trades on 29 days, mean -2.53% (90% -3.89 to -1.21), median +2.88%, without the top 1% -4.19%, weeks up 0/5, -92.5 stakes; P(mean<=0) 1.000 vs 0.0007 for 67 tries -> not yet
    A2 eoc 0.95 g+30: 3727 trades on 29 days, mean -1.22% (90% -2.70 to +0.25), median +2.18%, without the top 1% -3.51%, weeks up 2/5, -45.4 stakes; P(mean<=0) 0.913 vs 0.0007 for 67 tries -> not yet
    A2 eoc 0.99 agent294: 1724 trades on 29 days, mean +2.34% (90% -1.10 to +6.06), median -4.93%, without the top 1% -2.91%, weeks up 4/5, +40.3 stakes; P(mean<=0) 0.142 vs 0.0007 for 67 tries -> not yet
    A2 eoc 0.99 g+10: 1654 trades on 29 days, mean -0.14% (90% -1.91 to +1.66), median +2.64%, without the top 1% -1.86%, weeks up 2/5, -2.3 stakes; P(mean<=0) 0.556 vs 0.0007 for 67 tries -> not yet
    A2 eoc 0.99 g+30: 1686 trades on 29 days, mean +0.93% (90% -1.15 to +2.91), median +3.30%, without the top 1% -1.10%, weeks up 3/5, +15.6 stakes; P(mean<=0) 0.245 vs 0.0007 for 67 tries -> not yet
    A3 eoc 0.95 today-exit stop300: 3736 trades on 29 days, mean -0.94% (90% -3.32 to +1.59), median -6.71%, without the top 1% -6.97%, weeks up 3/5, -35.2 stakes; P(mean<=0) 0.740 vs 0.0007 for 67 tries -> not yet
    A3 eoc 0.95 today-exit stop1200: 3728 trades on 29 days, mean -1.23% (90% -3.73 to +1.39), median -6.04%, without the top 1% -7.28%, weeks up 3/5, -45.9 stakes; P(mean<=0) 0.792 vs 0.0007 for 67 tries -> not yet
    A4 eoc 0.95 fast120 today-exit: 3664 trades on 29 days, mean -1.17% (90% -3.70 to +1.49), median -5.72%, without the top 1% -7.23%, weeks up 3/5, -42.9 stakes; P(mean<=0) 0.777 vs 0.0007 for 67 tries -> not yet
    A4 eoc 0.95 buys60>=5 today-exit: 3691 trades on 29 days, mean -1.11% (90% -3.62 to +1.51), median -5.60%, without the top 1% -7.12%, weeks up 3/5, -40.8 stakes; P(mean<=0) 0.770 vs 0.0007 for 67 tries -> not yet
    B1 pool g+0 agent294: 6711 trades on 29 days, mean -1.97% (90% -4.20 to +0.09), median -16.70%, without the top 1% -7.43%, weeks up 1/5, -132.4 stakes; P(mean<=0) 0.943 vs 0.0007 for 67 tries -> not yet
    B1 pool g+0 g+30: 6711 trades on 29 days, mean -1.26% (90% -2.20 to -0.30), median -2.36%, without the top 1% -3.19%, weeks up 1/5, -84.7 stakes; P(mean<=0) 0.987 vs 0.0007 for 67 tries -> not yet
    B1 pool g+0 g+120: 6711 trades on 29 days, mean -2.80% (90% -4.69 to -1.02), median -6.58%, without the top 1% -6.36%, weeks up 1/5, -188.1 stakes; P(mean<=0) 0.997 vs 0.0007 for 67 tries -> not yet
    B1 pool g+0 left3: 6711 trades on 29 days, mean -2.76% (90% -5.28 to -0.35), median -19.68%, without the top 1% -8.86%, weeks up 1/5, -185.4 stakes; P(mean<=0) 0.968 vs 0.0007 for 67 tries -> not yet
    B1 pool g+0 hybrid1.1: 6711 trades on 29 days, mean -1.93% (90% -3.65 to -0.35), median -9.20%, without the top 1% -6.94%, weeks up 2/5, -129.4 stakes; P(mean<=0) 0.983 vs 0.0007 for 67 tries -> not yet
    B1 pool g+0 g+898: 6711 trades on 29 days, mean -27.34% (90% -30.57 to -23.94), median -79.60%, without the top 1% -38.57%, weeks up 0/5, -1835.1 stakes; P(mean<=0) 1.000 vs 0.0007 for 67 tries -> not yet
    C1 pool g+2 x<0.95 agent294: 410 trades on 28 days, mean -0.85% (90% -7.96 to +6.17), median -25.63%, without the top 1% -7.17%, weeks up 3/5, -3.5 stakes; P(mean<=0) 0.564 vs 0.0007 for 67 tries -> not yet
    C1 pool g+2 x<1.05 agent294: 6096 trades on 29 days, mean -1.89% (90% -4.25 to +0.27), median -16.82%, without the top 1% -7.40%, weeks up 1/5, -114.9 stakes; P(mean<=0) 0.926 vs 0.0007 for 67 tries -> not yet
    C1 pool g+15 x<0.95 agent294: 2578 trades on 29 days, mean -7.09% (90% -9.39 to -4.58), median -23.87%, without the top 1% -12.38%, weeks up 0/5, -182.7 stakes; P(mean<=0) 1.000 vs 0.0007 for 67 tries -> not yet
    C1 pool g+15 x<1.05 agent294: 4136 trades on 29 days, mean -4.39% (90% -6.36 to -2.26), median -16.79%, without the top 1% -9.14%, weeks up 1/5, -181.6 stakes; P(mean<=0) 0.999 vs 0.0007 for 67 tries -> not yet
    C2 pool g+15 agent seen & x<1.0 agent294: 94 trades on 22 days, mean -8.95% (90% -20.40 to +3.33), median -15.88%, without the top 1% -8.95%, weeks up 1/5, -8.4 stakes; P(mean<=0) 0.893 vs 0.0007 for 67 tries -> not yet
    C3 pool g+15 flow30>0 agent294: 3371 trades on 29 days, mean -1.39% (90% -3.82 to +0.97), median -11.49%, without the top 1% -6.18%, weeks up 2/5, -46.7 stakes; P(mean<=0) 0.830 vs 0.0007 for 67 tries -> not yet
    D1 dip 0.20 under high g+10..200 agent294: 6051 trades on 29 days, mean -2.88% (90% -4.87 to -0.88), median -13.73%, without the top 1% -7.54%, weeks up 1/5, -174.2 stakes; P(mean<=0) 0.988 vs 0.0007 for 67 tries -> not yet
    D1 dip 0.35 under high g+10..200 agent294: 4808 trades on 29 days, mean -1.39% (90% -3.55 to +0.84), median -15.24%, without the top 1% -6.47%, weeks up 2/5, -66.9 stakes; P(mean<=0) 0.857 vs 0.0007 for 67 tries -> not yet
    D2 dip 0.25 under grad g+10..200 agent294: 3895 trades on 29 days, mean -0.58% (90% -2.92 to +1.82), median -17.26%, without the top 1% -5.68%, weeks up 2/5, -22.7 stakes; P(mean<=0) 0.663 vs 0.0007 for 67 tries -> not yet
    R1 rule, sale at agent left3: 1520 trades on 29 days, mean -1.96% (90% -4.81 to +0.98), median +1.53%, without the top 1% -5.61%, weeks up 1/5, -29.8 stakes; P(mean<=0) 0.860 vs 0.0007 for 67 tries -> not yet
    R2 rule, half at agent, half g+898: 1520 trades on 29 days, mean -7.38% (90% -10.40 to -3.97), median -3.16%, without the top 1% -11.81%, weeks up 1/5, -112.2 stakes; P(mean<=0) 1.000 vs 0.0007 for 67 tries -> not yet
    R3 rule + add at g if pool x<1.0: 2016 trades on 29 days, mean -1.52% (90% -3.82 to +0.87), median -0.25%, without the top 1% -4.75%, weeks up 1/5, -30.6 stakes; P(mean<=0) 0.850 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.97 curve-drop0.10 agent294: 3019 trades on 29 days, mean +1.66% (90% -1.34 to +4.77), median -12.18%, without the top 1% -4.68%, weeks up 4/5, +50.1 stakes; P(mean<=0) 0.183 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.97 curve-drop0.10 g+30: 2974 trades on 29 days, mean -0.70% (90% -1.92 to +0.48), median -5.21%, without the top 1% -2.73%, weeks up 2/5, -20.8 stakes; P(mean<=0) 0.822 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.97 curve-drop0.20 agent294: 3018 trades on 29 days, mean +2.91% (90% -0.15 to +6.22), median -16.26%, without the top 1% -3.59%, weeks up 5/5, +87.8 stakes; P(mean<=0) 0.062 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.97 curve-drop0.20 g+30: 2966 trades on 29 days, mean -0.29% (90% -1.71 to +1.17), median -1.71%, without the top 1% -2.39%, weeks up 3/5, -8.6 stakes; P(mean<=0) 0.614 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.99 curve-drop0.10 agent294: 1724 trades on 29 days, mean +2.86% (90% -0.35 to +6.31), median -10.91%, without the top 1% -2.34%, weeks up 5/5, +49.4 stakes; P(mean<=0) 0.071 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.99 curve-drop0.10 g+30: 1694 trades on 29 days, mean +0.82% (90% -0.92 to +2.49), median -3.05%, without the top 1% -1.14%, weeks up 3/5, +14.0 stakes; P(mean<=0) 0.226 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.99 curve-drop0.20 agent294: 1724 trades on 29 days, mean +3.69% (90% +0.43 to +7.17), median -11.00%, without the top 1% -1.55%, weeks up 4/5, +63.5 stakes; P(mean<=0) 0.029 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.99 curve-drop0.20 g+30: 1691 trades on 29 days, mean +1.14% (90% -0.65 to +2.91), median +0.45%, without the top 1% -0.87%, weeks up 3/5, +19.2 stakes; P(mean<=0) 0.158 vs 0.0007 for 67 tries -> not yet
    A5 eoc 0.99 curve-drop0.10 stop300 agent294: 1724 trades on 29 days, mean +2.87% (90% -0.33 to +6.30), median -10.49%, without the top 1% -2.33%, weeks up 5/5, +49.5 stakes; P(mean<=0) 0.070 vs 0.0007 for 67 tries -> not yet
    R4 rule + curve-drop0.20: 1529 trades on 29 days, mean -2.24% (90% -3.94 to -0.35), median -7.63%, without the top 1% -5.68%, weeks up 1/5, -34.3 stakes; P(mean<=0) 0.970 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.30 agent294: 1724 trades on 29 days, mean +3.32% (90% +0.01 to +6.90), median -7.96%, without the top 1% -1.92%, weeks up 4/5, +57.2 stakes; P(mean<=0) 0.049 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.30 g+30: 1688 trades on 29 days, mean +1.27% (90% -0.60 to +3.08), median +1.80%, without the top 1% -0.75%, weeks up 3/5, +21.5 stakes; P(mean<=0) 0.132 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.20 split g+30/agent294: 1691 trades on 29 days, mean +2.32% (90% +0.13 to +4.64), median -4.72%, without the top 1% -0.91%, weeks up 4/5, +39.3 stakes; P(mean<=0) 0.040 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.20 hybrid1.0 agent294: 1691 trades on 29 days, mean +2.67% (90% -0.80 to +6.40), median -12.64%, without the top 1% -2.46%, weeks up 4/5, +45.1 stakes; P(mean<=0) 0.102 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.20 trail0.30 agent294: 1724 trades on 29 days, mean +1.01% (90% -0.99 to +3.11), median -10.82%, without the top 1% -1.93%, weeks up 2/5, +17.4 stakes; P(mean<=0) 0.212 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.20 tp1.5 agent294: 1724 trades on 29 days, mean +3.60% (90% +1.61 to +5.61), median +12.67%, without the top 1% +2.20%, weeks up 5/5, +62.1 stakes; P(mean<=0) 0.001 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.99 curve-drop0.20 agent294 +night: 2229 trades on 29 days, mean +4.03% (90% +1.23 to +6.95), median -11.39%, without the top 1% -1.32%, weeks up 5/5, +89.8 stakes; P(mean<=0) 0.006 vs 0.0007 for 67 tries -> not yet
    A7 eoc 0.98 curve-drop0.20 agent294: 2463 trades on 29 days, mean +3.24% (90% +0.19 to +6.30), median -12.61%, without the top 1% -1.81%, weeks up 5/5, +79.8 stakes; P(mean<=0) 0.036 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.99 curve-drop0.20 tp1.3 agent294: 1724 trades on 29 days, mean +2.81% (90% +1.08 to +4.45), median +18.58%, without the top 1% +1.53%, weeks up 4/5, +48.5 stakes; P(mean<=0) 0.003 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.99 curve-drop0.20 tp1.4 agent294: 1724 trades on 29 days, mean +2.99% (90% +1.04 to +4.93), median +19.26%, without the top 1% +1.64%, weeks up 4/5, +51.6 stakes; P(mean<=0) 0.006 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.99 curve-drop0.20 tp1.7 agent294: 1724 trades on 29 days, mean +3.90% (90% +1.55 to +6.41), median +0.91%, without the top 1% +2.39%, weeks up 4/5, +67.2 stakes; P(mean<=0) 0.002 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.99 curve-drop0.20 tp2.0 agent294: 1724 trades on 29 days, mean +3.83% (90% +1.42 to +6.21), median -4.80%, without the top 1% +2.10%, weeks up 5/5, +66.1 stakes; P(mean<=0) 0.003 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.97 curve-drop0.20 tp1.5 agent294: 3018 trades on 29 days, mean +1.91% (90% +0.28 to +3.53), median +6.16%, without the top 1% +0.37%, weeks up 4/5, +57.7 stakes; P(mean<=0) 0.028 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.99 curve-drop0.20 tp1.5 g+120: 1711 trades on 29 days, mean +1.49% (90% -0.32 to +3.41), median +2.82%, without the top 1% +0.12%, weeks up 3/5, +25.6 stakes; P(mean<=0) 0.093 vs 0.0007 for 67 tries -> not yet
    A8 eoc 0.99 curve-drop0.20 tp1.5 agent294 +night: 2229 trades on 29 days, mean +3.58% (90% +1.90 to +5.33), median +12.57%, without the top 1% +2.28%, weeks up 5/5, +79.8 stakes; P(mean<=0) 0.001 vs 0.0007 for 67 tries -> CANDIDATE
    B2 pool g+0 tp1.3 agent294: 6711 trades on 29 days, mean -0.99% (90% -1.97 to +0.01), median +17.02%, without the top 1% -2.08%, weeks up 1/5, -66.6 stakes; P(mean<=0) 0.948 vs 0.0007 for 67 tries -> not yet
    B2 pool g+0 tp1.5 agent294: 6711 trades on 29 days, mean -0.48% (90% -1.69 to +0.81), median +12.68%, without the top 1% -1.73%, weeks up 1/5, -32.0 stakes; P(mean<=0) 0.733 vs 0.0007 for 67 tries -> not yet
    R5 rule + tp1.5 in the pool: 1520 trades on 29 days, mean -1.42% (90% -3.73 to +1.03), median +6.34%, without the top 1% -2.72%, weeks up 1/5, -21.6 stakes; P(mean<=0) 0.828 vs 0.0007 for 67 tries -> not yet
    D3 dip 0.25 under grad g+10..200 tp1.3 agent294: 3895 trades on 29 days, mean -0.56% (90% -1.69 to +0.66), median +16.38%, without the top 1% -1.87%, weeks up 3/5, -21.9 stakes; P(mean<=0) 0.771 vs 0.0007 for 67 tries -> not yet
    D3 dip 0.35 under high g+10..200 tp1.3 agent294: 4808 trades on 29 days, mean +0.20% (90% -0.80 to +1.32), median +17.73%, without the top 1% -0.83%, weeks up 3/5, +9.5 stakes; P(mean<=0) 0.369 vs 0.0007 for 67 tries -> not yet
    C4 pool g+15 x<1.05 & flow30>0 tp1.5 agent294: 806 trades on 29 days, mean +0.86% (90% -1.81 to +3.61), median +7.73%, without the top 1% -0.23%, weeks up 4/5, +6.9 stakes; P(mean<=0) 0.304 vs 0.0007 for 67 tries -> not yet
    R6 rule + tp1.7 in the pool: 1520 trades on 29 days, mean -1.44% (90% -3.79 to +1.01), median +4.26%, without the top 1% -2.90%, weeks up 0/5, -21.9 stakes; P(mean<=0) 0.824 vs 0.0007 for 67 tries -> not yet
