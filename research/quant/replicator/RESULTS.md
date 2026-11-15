# replicator: an independent build of strat-pool's late-curve rule

## The answer

**The claim replicates.** My own build from the plain-words description gave **+3.86% a trade** (1819 trades) before
I opened strat-pool's code. strat-pool's own code gives **+4.01%** (1727 trades). The gap is small and every trade
of it is explained:

- **My code with strat-pool's readings gives its 1727 trades exactly**: the same entry, exit and return on every
  trade (`decompose.py`).
- **strat-pool has one real bug, worth about +0.11 points.** When the pool data starts after the sale's deadline,
  it lets a take-profit fire as late as g+880 s. That kept 3 winners (+64 to +72%, all on Sep 3) and dropped the 10
  coins that didn't spike.
- **The other differences are readings of the wording**, each worth 0.03 points or less (section 3).
- **With the right reading on each point (the frozen finalist), the rule makes +3.86% a trade on 1724 trades.**

Two warnings carry over unchanged. strat-pool chose this rule from 67 variants: at that count the bar is
P < 0.0007, and P is 0.002 ("not yet"). And the later half of discovery is weak: +1.64% a trade, +0.40% without its
top 1%.

    replicator late_curve_replica (frozen finalist): 1724 trades on 29 days, mean +3.86% (90% +1.48 to +6.38),
    median +0.72%, without the top 1% +2.35%, weeks up 4/5, +66.5 stakes; P(mean<=0) 0.002 vs 0.0250 for 2 tries
    -> CANDIDATE   (at the 67 tries behind the rule: vs 0.0007 -> not yet)
    strat-pool late-curve-99 stop20 tp1.7 day:  1727 trades on 29 days, mean +4.01% (90% +1.64 to +6.52),
    median +1.26%, without the top 1% +2.51%, weeks up 4/5, +69.2 stakes; P(mean<=0) 0.002 (vs 0.0007 for 67 tries
    -> not yet)

## 1. My own number (written and committed before opening research/quant/strat-pool/, commit cd1f3c8)

Built from the claim's plain words with qlab only (`finalists.py`, `late_curve_replica`; `run.py` scores it):

    replicator late_curve_replica: 1819 trades on 29 days, mean +3.86% (90% +1.38 to +6.49), median +1.28%,
    without the top 1% +2.38%, weeks up 4/5, +70.3 stakes; P(mean<=0) 0.002 vs 0.0500 for 1 tries -> CANDIDATE

The claim: 1727 trades on 29 days, mean +4.01% (90% +1.64 to +6.52), median +1.26%, without the top 1% +2.51%,
weeks up 4/5.

Tries: 1. Nothing was tuned: every number in the rule is the claim's own, and each ambiguous point took one reading,
chosen before any result was seen (below).

How my trades end (discovery): agent sale 981 (mean -20.9%), take-profit at 1.7x 558 (+65.5%), curve stop 260
(-34.5%), agent not found -> deadline sale 9, 2 h curve time stop 10, stop that landed in the pool 1.
Week means: Aug 10 +5.73, Aug 17 +5.88, Aug 24 +2.70, Aug 31 -1.35, Sep 7 +4.20.

### The readings I took where the claim's words leave a choice

1. **Which coins are watched.** Every coins() row with `seen_ts` set and `standard` true; none of the bot's other
   trigger skips (past 97%, 15% under the high, creator fee, older than 12 h), since the claim names only standard
   curves. "Judged once": a mint's first trigger row only (10 fills sat on a mint's repeat row; the finalist skips a
   mint with a trigger row on any earlier day).
2. **The trigger.** The first curve trade with `ts` in [seen_ts, seen_ts + 2 h] whose price after the trade is at
   least 0.99 G. A coin already at 99%+ at seen_ts waits for its next such trade (58 fills were already at 99%+ at
   seen_ts).
3. **The fill.** `qlab.fill_curve` at the trigger trade's time: the curve's price 2 s later; no buy if `g` <= t + 2 s.
4. **Night.** Skipped by the hour of the trigger trade (00:00-05:59 UTC), as the engine skips by the hour of its buy
   decision. (By seen_ts's hour instead, 29 fills of 2358 change side.)
5. **The stop.** The first curve trade after the fill (ts > fill time, before g) at or under 0.8x the fill price;
   sold at the curve's price 2 s later (curve costs). If the curve completed within those 2 s, sold at the pool's
   price then (1 trade).
6. **No graduation.** The claim names no time stop; I took the bot's own 2 h curve time stop from the entry (10
   trades, -4.5% on average).
7. **The take-profit.** The first pool swap (from g, before the agent sale's decision) whose price (sol/tok) is at
   least 1.7x the fill; sold at the pool's price 2 s later (the last swap at or before then).
8. **The agent sale.** The agent's first buy at or after g + 294 s is the decision; filled 2 s later at the pool's
   price (the claim says "filled 2 s later" for the other legs; qlab's honesty rule fills every decision 2 s later).
   The agent: in the coin's pool swaps, a wallet that only buys, at least 10 buys, 12-25 SOL in all, a median 5-20 s
   between its buys, trading no other coin loaded that day; the one closest to 17.58 SOL if several (found on 2161
   of the 2197 graduated bought coins with pool data; it spends 17.58 SOL in ~29 buys ~11.9 s apart from ~g+5.6 s).
9. **The agent fallback.** No agent buy from g + 294 s in the data: the bot's deadline, a decision at g + 306 s,
   filled 2 s later (9 trades).
10. **Unpriceable.** A graduated coin with no pool swaps in the data is left out (5 coins).

## 2. The comparison, trade by trade (discovery)

strat-pool's finalist was run as the exam runs it (`theirs.py`: `exam.rows_of('strat-pool', qlab.days(), [])`).
It gives its claimed line exactly: 1727 trades, +4.01%.

**My blind build against it:** 1725 coins traded by both, 94 by me only, 2 by strat-pool only.
- **Entries:** every one of the 1725 shared trades has the same entry, to the second and the price. The 99% trigger,
  its 2 s fill and "no buy if the curve completed" are built the same way.
- **Exits:** 1653 of the 1725 exit at the same moment. 59 differ in return (46 by more than 1 point). Over the shared
  trades I am 0.08 points a trade lower (-1.43 stakes).

**The full reconciliation.** `finalists.py` keeps each reading as an option. With strat-pool's readings
(`STRATPOOL`), my code gives strat-pool's 1727 trades exactly: the same entry, exit and return on every one, and
none extra or missing. From there to the frozen finalist (`FINAL`), one reading at a time (`decompose.py`):

| step (cumulative) | trades | mean | without top 1% | stakes |
|---|---|---|---|---|
| strat-pool's readings (its code's number) | 1727 | +4.01% | +2.51% | +69.2 |
| no take-profit after the deadline when the deadline sale has no price (the bug) | 1724 | +3.90% | +2.39% | +67.2 |
| judged once (skip a mint with an earlier trigger row) | 1723 | +3.87% | +2.36% | +66.6 |
| the 2 h wait from seen_ts, not from t60 | 1724 | +3.85% | +2.35% | +66.4 |
| night by the trigger trade's hour, not the fill's | 1724 | +3.85% | +2.35% | +66.4 |
| my agent identification instead of strat-pool's rhythm rule | 1724 | **+3.86%** | **+2.35%** | +66.5 |
| = FINAL; then back to my blind build: no g+306 deadline | 1730 | +3.86% | +2.36% | +66.7 |
| the stop's sale lands in the pool when the curve completed in its 2 s | 1730 | +3.83% | +2.33% | +66.3 |
| the stop may fire past the 2 h time stop on a coin graduating later | 1730 | +3.83% | +2.33% | +66.3 |
| no 12 h age skip (= my blind build) | 1819 | +3.86% | +2.38% | +70.3 |

**The frozen finalist against strat-pool's rows:** 1723 shared coins, 1709 of them identical. Then:
- 14 differ by the agent's identity (+0.09 stakes to mine, net);
- 4 are strat-pool's only: the 3 late take-profits and the week-old repeat coin (+2.59 stakes);
- 1 is mine only: the 2 h wait (-0.23 stakes).

### Every big disagreement, from the raw trades

- **Pool data that starts after the deadline: strat-pool's late take-profit (the bug).** All three coins are on
  Sep 3, and each has a busy pool whose recorded swaps begin late. The rule sells by g+306 s at the latest, and there
  is no pool price then. strat-pool's `poolsim.pool_exit` ("tp") falls back to the take-profit window when the
  agent/deadline sale can't be priced, and that window runs to g+880 s:

  | coin | first recorded pool swap | first swap at 1.7x the fill | strat-pool | my blind build |
  |---|---|---|---|---|
  | Fa4xG765 (5855 swaps) | g+558 s | g+649 s | +64.6% | -13.5% (agent's buy at g+564 s, no deadline) |
  | 74it738Z (2802 swaps) | g+375 s | g+788 s | +64.0% | +10.0% (agent's buy at g+389 s, no deadline) |
  | 8b4sBUgf (1003 swaps) | g+314 s | g+522 s | +72.3% | left out, no price |

  These trades sell 216-482 s after the rule's own last moment. 13 bought coins had no pool price at their deadline
  sale. strat-pool kept the 3 whose late pool spiked and dropped the 10 that didn't: a selection on the outcome,
  +2.0 stakes. My blind build was also wrong on two of them: with no deadline, it waited for the agent's late buy.
  It did the same on 4 more such coins that strat-pool dropped (4EcX6GKL, B4MFYciX, ByzkppZq, GWoAbRyG: +0.01
  stakes). Fix (FINAL): no price at the sale means the trade is left out, all 13.
- **82o6JWZN (Aug 11): the stop fires, then the curve completes before the sale lands.** The 99% trigger trade came
  at t; 2 s later the curve had slid to 0.802 G, which was the fill. At t+7 s a sell printed 0.639 G (0.797x the
  fill), and the stop sale was due at t+9 s = g, the completing buy's second. My blind build sold it in the pool at
  its first swap (g+2.8 s, 1.23x the fill: +19.4%). strat-pool treats the curve sale as impossible and lets the
  position go on to the pool exit: the take-profit at g+183 s (+67.0%). **strat-pool is right.** A curve sale sent
  after the completing buy fails on-chain (the curve is closed), and the stop is a curve-only rule. FINAL takes this.
- **B5yQS3a4 (Sep 1): a week-old coin.** It has a trigger row on Aug 24 (seen at 0.647 G, never reached 85%) and
  another on Sep 1, when it graduated. strat-pool's 12 h age check passes it, because the Sep 1 row's `created` is
  Sep 1. The data's `created` isn't the coin's real creation for a coin that comes back. The bot judges a coin once,
  and it is 8 days old: **mine is right** to skip it (strat-pool: +58.6%).
- **ou14rSwT (Aug 26): the 2 h wait.** The scanner first saw it 1933 s after t60. Its 99% trade came after t60+2 h
  but before seen_ts+2 h. strat-pool ends the wait at min(t60, seen_ts)+2 h; I end it at seen_ts+2 h (-23.2%). The
  bot triggers at its look (seen_ts) and waits 2 h from there: **mine is right**, but it's one trade.
- **The g+306 s deadline (49 shared coins in the blind comparison).** The bot sells on the agent's first buy in
  [g+294, g+306] and otherwise at g+306 (`memebot/portfolio/exits.py`, `boost_agent_deadline_s`). My blind build had
  no deadline and waited for the agent's next buy, however late.
  - 7fq6czqk (Aug 20): the agent bought at g+291.7 and then, after a 24 s gap, at g+315.5, by which time the pool
    had dumped from 0.75x the fill (the last swap by g+308) to 0.58x (by g+317.5). Mine: -44.3%; strat-pool at
    g+306: -27.6%.
  - GEaPJ5FY (Sep 13) went the other way: +46.8% against +16.0%.

  Net +0.27 stakes to the blind build, but **strat-pool's reading is the bot's rule**, and FINAL takes it (+-0.00
  points).
- **The agent's identity (14 shared coins in FINAL; 19 in the blind comparison).** Neither side has the agent's
  signer, so both label its wallet from the coin's whole 15 minutes of swaps. That is fine for a label: live, the
  BOOST authority signs its buys. strat-pool's rule wants a median gap of 10-14 s and a first buy by g+120 s; mine
  wants 12-25 SOL in all and a median gap of 5-20 s. Each is wrong somewhere:
  - **21evp1Zz (Aug 18): strat-pool missed the agent.** Wallet 5tNy1Foh buys at g+7.6, 19.9 and 33.3 (the agent's
    12 s beat), pauses, catches up at ~5 s a buy from g+228, and returns to 12 s from g+312 to g+359.5. That is
    25 buys of 0.38-0.77 SOL, 14.29 SOL in all. Its buy at g+294.8 is where the bot sells (mine: +49.8%). strat-pool
    found no agent (median gap 5.25 s), so it waited to g+306 and took the take-profit at g+303 (+94.6%).
  - **97VSawsB (Aug 31): strat-pool missed it again.** Wallet uMnRV6rg spends exactly 17.5845 SOL (the agent's
    budget) in 30 buys from g+13; its median gap of 8.2 s fails strat-pool's rule. Mine: +28.4% at g+295.5;
    strat-pool at g+306: +20.5%.
  - **ADkm9aZw (Aug 26): mine took a copycat.** Wallet 529i7c6J has 30 buys and 18.68 SOL, but it starts at g+225
    with a 6.8 s gap. That is not the agent's budget or its start. Mine: -37.4% at g+296.6; strat-pool at g+306:
    -59.9%.

  Net effect: +0.09 stakes (+0.01 points). A wash, and I keep my own rule in FINAL so the two builds stay
  independent.
- **The 89 coins older than 12 h at seen_ts.** The claim's words say "standard curves, judged once"; strat-pool's
  code also applies the bot's 12 h age skip and its 1% creator-fee skip. The fee skip drops nothing: `cfee60` is at
  most 30 bps. These 89 coins traded at +4.5% a trade, so they change the mean by 0.02 points. The bot does skip
  them, and FINAL takes strat-pool's reading.

## 3. The verdict, point by point

| point | strat-pool's code | my blind build | right | the right reading's effect on the mean |
|---|---|---|---|---|
| fill timing (curve 2 s after the decision; pool: last swap 2 s after) | qlab.fill_curve / pool_px_at | same | both | 0 (1725 identical entries) |
| the 99% trigger | first trade >= 0.99 G from seen_ts | same | both | 0 |
| the 2 h wait | from min(t60, seen_ts) | from seen_ts | **mine** (the bot waits from its look) | 1 trade, -0.02 pts |
| which coins: 12 h age skip | yes | no | **strat-pool** (the bot's trigger skip) | 95 trades, -0.02 pts |
| which coins: judged once | no (relies on the age check) | yes | **mine** (`created` is wrong on a returning coin: B5yQS3a4) | 1 trade, -0.03 pts |
| night skip | by the fill's hour | by the trigger's hour | either (the engine uses its decision's hour) | 0 trades |
| the curve stop | first trade <= 0.8x the fill, sold 2 s later | same | both | 0 on 246 shared stops |
| the stop when the curve completes in its 2 s | no curve sale, go on to the pool exit | sold in the pool | **strat-pool** (82o6JWZN) | 1 trade, +0.03 pts |
| the take-profit fill | first swap >= 1.7x the fill, last swap 2 s later | same | both | 0 on 535 shared |
| take-profit after the deadline when the deadline has no price | allowed to g+880 s | (no deadline) | **neither: drop the trade** | 3 trades, -0.11 pts: **strat-pool's bug** |
| the agent fallback (deadline g+306 s) | yes, as the bot | no | **strat-pool** | 49 trades, +-0.00 pts |
| the agent's identity | rhythm (gap 10-14 s, first by g+120) | budget band 12-25 SOL, gap 5-20 s | neither fully (21evp1Zz, 97VSawsB vs ADkm9aZw) | 14 trades, mine +0.01 pts |

**Plainly:** strat-pool's implementation is wrong in one place. 74it738Z, Fa4xG765 and 8b4sBUgf (all Sep 3, pool
data starting at g+375, g+558 and g+314 s) are sold at take-profits 216-482 s after the rule's own deadline, only
because the deadline sale had no price. Its agent rule also misses a few real agents (21evp1Zz, 97VSawsB), which
nets out to nothing here. Corrected, its number is +3.86-3.90%, not +4.01%. Everything else in its code is right, or
a defensible reading of the words.

**What this does and doesn't settle.** Two builds now agree on the rule's discovery result to within 0.15 points a
trade. That says the number isn't a bug. It doesn't say the edge is real.
- The rule was chosen from 67 variants (at that count P = 0.002 is "not yet").
- The later half reads +1.64% (90% -0.92 to +4.26), and +0.40% without its top 1%.
- The take-profit's fills come right after a busy spike, which strat-pool's own caveat flags.

## 4. The frozen finalist (`finalists.py`: `late_curve_replica`)

My own implementation of the same rule, with the reading judged right on each point (`FINAL`; the docstring states
the rule in full). It runs through qlab alone: `qlab.day_coins(day)`, `qlab.curve`, `qlab.pools`, `qlab.fill_curve`,
`qlab.pool_px_at` and `qlab.net`. Judged once reads the earlier days' `day_coins` (cached for the process).
`exam_check.py` ran it as the exam does (`exam.rows_of('replicator', ...)`, pools through `qlab.pools`): the same
1724 trades, no day failed, at most 4 open at once.

    replicator late_curve_replica: 1724 trades on 29 days, mean +3.86% (90% +1.48 to +6.38), median +0.72%, without
    the top 1% +2.35%, weeks up 4/5, +66.5 stakes; P(mean<=0) 0.002 vs 0.0250 for 2 tries -> CANDIDATE
    earlier half (Aug 10-23): 856 trades, mean +6.11% (90% +2.24 to +10.14), without the top 1% +4.46%
    later half (Aug 24 - Sep 13): 868 trades, mean +1.64% (90% -0.92 to +4.26), without the top 1% +0.40%

- **Weeks:** +5.74, +6.41, +2.51, -1.65, +3.61.
- **How the trades end:**
  - take-profit 536 (+65.5%);
  - agent sale 871 (-20.9%);
  - deadline sale 62 (-26.8%);
  - curve stop 246 (-34.7%);
  - time stop 9 (-4.7%).
- **Tries:** 2 (the blind build and this one; the readings in the decomposition were diagnostics, not candidates).
  Against the 67 variants behind the rule the bar is 0.0007: "not yet".

Data-edge notes for the exam:
- The agent's wallet is labelled from the coin's whole 15 minutes of pool swaps (as in strat-pool's); its buys are
  used only from g+294 s.
- A coin with no pool price at its sale is left out, whatever the pool did later.

## Files

- `finalists.py`: the one finalist (`FINAL`), plus the `BLIND` and `STRATPOOL` readings as options.
- `run.py`: scores a reading on discovery (`--reading BLIND|STRATPOOL|FINAL`, `--live` for the exam's pool loading).
- `stage1.py` / `stage2.py`: the research caches (entries; the pool swaps of the bought graduates).
- `theirs.py`: strat-pool's finalists as the exam runs them.
- `diag_theirs.py`: their trades labelled through their own functions.
- `compare.py`, `compare2.py`: the trade-by-trade comparison of the blind build.
- `decompose.py`: the reconciliation table.
- `summary.py`: the final build against their rows.
- `inspect_coins.py`: the raw curve and pool trades quoted above.
- `exam_check.py`: the finalist through `exam.rows_of`.
