# strat-curve: new entries on the bonding curve after the trigger (quant round, Ideas #404)

The lane: new ways to buy on the curve after the scanner's trigger, and the exits that belong to them. All numbers
come from discovery (trigger days before 2026-09-14: 29 days, Aug 10 - Sep 13). Nothing here read the holdout.

## The short version

1. **No new curve entry beat today's rule.** 164 variants, every one priced the same way, including entries before
   85% on every trigger once `wallets()` landed. The one
   finalist (`late900`) is the best of them on the whole of discovery. It **lost on the check weeks**, so treat it as
   a long shot.
2. **Why:** after a coin's first 85%, the curve is close to a fair bet after costs.
   - A dip is cheaper, but a coin that dips graduates less often, by about as much as the discount.
   - Waiting for confirmation (big buys, net buying, a fast pace to graduation) raises the odds, but you pay for them
     in the price.
   - Before 85% it is worse: -5% to -8% a trade, every week down. The coins that never reach 85% lose 41% each and
     sink every early buy.
3. **Two findings for other lanes** (see the end):
   - Buys made while the bot already holds 2 coins lost 4.3% each; the buys it took gained 0.3%. That one is for the
     filter agents.
   - A 20% curve stop helped today's rule by about 0.6 points in both halves. That one is for the exits agent.

## How it was tested

- **Engine:** `scurve_sim.py`, entries in `scurve_entries.py`, the runner `scurve_run.py`, the variant sets in
  `scurve_variants.py`.
- **The bot's clock:** a look every 5 s sees only trades whose second is over, and an order fills 2 s later at
  qlab's price. A pool swap counts as seen once its second is over (pool times are sub-second; curve times are whole
  seconds).
- **Every entry must:**
  - come at or after `seen_ts` (`qlab.check_entry` runs on each one);
  - be under 97% of the graduation price;
  - fall outside 00-06 UTC, as the rule does;
  - be decided by t60 + 2 h;
  - pass history_backtest's race cut.
- **Every entry needs the coin's first 85% to have happened already**, except the `early` set below, which runs on
  wallets(). curve() only holds coins that reached 85% within 2 h, so an earlier entry would see survivors only.
- **Coins:** the scanner's triggers, each coin judged once (`qlab.day_coins`, and not judged the day before). Each
  must be on a standard curve, have a creator fee of 1% or less, sit at most 97% and within 15% of its high at the
  first look, and be at most 12 h old.
- **Exits:**
  - a curve take-profit, stop, floor or time stop (2 h by default), each priced with `qlab.net(..., 'curve')`;
  - a coin that graduates while held gets the bot's hybrid: at g+30 it sells if under 1.1x the graduation price,
    else the sale at g+300, priced on `qlab.pools()` (to g+900 only).

  The 1.1x is the bot's own code (`boost_hybrid_hold_x` against the graduation price), not 1.1x the entry as
  BRIEF.md words it.
- **The engine checked against the paper system:**
  - `rule_bot` is the bot's own look (`coins()['look'] == 'bought'`) priced by this engine.
  - On the 1,522 coins it shares with the certification's buys, it averages **-1.90% against outcomes' -1.86%**.
    The average agrees, though single coins differ: the shadow book prices its entry from the candle rule, which
    can be minutes away from the look.
  - `rule_bot` also prices 504 daytime buys of the bot's look that have no outcome row at all (they average -8.3%
    here), and 125 race coins.
  - So `rule_bot` (-1.32%), not the qlab baseline (-1.71%), is the like-for-like reference for everything below.
- **Walk forward:** choices were made on the tuning weeks (to Aug 30, 3 weeks plus a day) and checked on Aug 31 -
  Sep 13 (2 weeks). Each line's "tune | check" shows both halves.
- **Counting tries (164 in all):**
  - 32 base variants;
  - 87 states in `statemap.py` and 15 in `firstsight.py`, both on the tuning weeks only;
  - 6 late-buy variants, 2 late-buy exits, 2 organic and 4 look waits;
  - 4 slot counts;
  - 12 entries before 85% (with `wallets()`).
- **Before 85% (the `early` set, once `wallets()` landed):** these entries run on every trigger. A coin that reached
  85% within 2 h uses its curve() trades; any other trigger uses its wallets() trades, which end at t60 + 1 h.
  - So every early entry is decided by t60 + 1 h less its hold (30 min) and a 10 s margin, the same for every coin.
    No coin's sale runs past its data.
  - They refuse to run without the wallets.

## The numbers (qlab.report, at 164 tries; then tune | check, the most open at once, the bot's 2 slots)

The reference lines:

    baseline (today's rule, qlab): 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
    rule_bot (the bot's look, this engine): 2152 trades on 29 days, mean -1.32% (90% -2.90 to +0.19), median +0.96%, without the top 1% -5.25%, weeks up 1/5, -28.5 stakes; P(mean<=0) 0.926 vs 0.0003 for 164 tries -> not yet
        tune 1706 -1.77% | check 446 +0.40% | max open 10, 2 slots: 1379 +0.34%

The finalist, scored the exam's way (`score_finalists.py`: exam.py's loader and `fn(qlab, day)` on every discovery
day, nothing cached):

    late900: 216 trades on 29 days, mean +2.58% (90% -3.82 to +8.30), median +1.68%, without the top 1% -0.24%, weeks up 2/5, +5.6 stakes; P(mean<=0) 0.255 vs 0.0003 for 164 tries -> not yet; at most 3 open at once
        tune 177 +4.42% (without the top 1% +2.16) | check 39 -5.78% | 2 slots: 210 +2.60% | 14% as many buys as the rule

The best of each family (every line is "not yet"; mean and median a trade; tune | check):

| family | variant | trades | mean | without top 1% | tune / check |
|---|---|---|---|---|---|
| dip buying (5-20% under the high after 85%) | dip0.05 | 4308 | -3.31% | -8.67% | -3.70 / -1.75 |
| dip + take-profit at 95% and floor at 60% (curve mean reversion) | dip0.15_mr | 2849 | -3.45% | -7.68% | -3.98 / -1.28 |
| momentum ignition (N buys of X SOL in T s, at 85-95%) | ignite5x1in20 | 3122 | -1.90% | -6.49% | -2.57 / +0.81 |
| breakout after a tight range | breakout60s0.03 | 260 | -5.57% | -7.08% | -6.73 / -1.27 |
| second wave (fell under 75%, back at 85%) | wave0.75 | 741 | -2.84% | -5.55% | -3.97 / +1.80 |
| ladder (rule + legs 10% and 20% under it) | ladder_all | 3626 | -3.19% | -6.91% | -3.63 / -1.51 |
| net-flow confirmed (20 s, 2 SOL net) | flow20s2 | 4442 | -1.89% | -6.36% | -2.57 / +0.80 |
| pace to graduation (done within 60 s at this pace) | eta30s60 | 4941 | -2.30% | -7.37% | -2.83 / -0.20 |
| buy the shock (a 3 SOL sell, -8%) | shock3x0.08 | 1407 | -4.20% | -7.95% | -5.13 / -0.38 |
| reclaim (dipped 15%, back within 5% of the high) | reclaim0.15b0.05 | 1205 | -2.94% | -6.14% | -3.82 / +0.31 |
| calm at the top (60 s within 2%) | calm60s0.02 | 169 | -0.18% | -1.53% | +0.63 / -3.37 |
| re-entry after a 20% curve stop | reentry_stop20 | 2339 | -0.74% | -4.47% | -1.32 / +1.53 |
| the late buy (15 min after the first 85%) | late900 | 216 | +2.58% | -0.24% | +4.42 / -5.78 |
| the late buy, 10 min | late600 | 306 | +2.03% | -0.59% | +2.99 / -2.99 |
| the rule plus the late buy | rule+late900 | 2368 | -0.97% | -4.80% | -1.19 / -0.10 |
| organic first sight (8-19 buys in 30 s, biggest 1-3 SOL) | organic | 308 | +1.35% | -1.13% | +3.14 / -6.34 |
| organic first sight, else the rule's look | organic_else_rule | 2263 | -0.62% | -4.54% | -0.87 / +0.36 |
| today's look with another wait (0/5/10/30 s; 15 s is today's) | look10s | 2449 | -1.50% | -5.35% | -2.34 / +1.79 |
| before 85%: buy at the trigger (60-84%), hold to 30 min, floor 50% | etrig_hold | 10549 | -5.38% | -11.35% | -5.42 / -5.26 |
| before 85%: net buying of 6 SOL in 60 s, take-profit 95% | eflow60s6_tp95 | 10352 | -5.21% | -11.00% | -5.32 / -4.76 |
| before 85%: a 10% dip at 60-75%, out at 80% (low mean reversion) | edip0.1_low_tp80 | 6563 | -5.37% | -8.54% | -5.25 / -5.83 |

Every line, with its exits and skips: `python summary.py` (from the saved trades).

## What worked and what didn't, in plain words

- **Dips don't pay.** After the first 85% (tuning weeks, `explore.py`), 80% of coins graduate. The share falls with
  each step of the dip:

  | dipped under the high | graduate |
  |---|---|
  | 5% | 74% |
  | 10% | 68% |
  | 20% | 54% |
  | 40% | 28% |

  Buying the dip trades a cheaper price for worse odds, and it comes out 2-3 points worse than the rule. That holds
  with a take-profit too (curve mean reversion), or a ladder.
- **Confirmation doesn't pay either.** Big buys, net buying, a fast pace to graduation, a breakout or a reclaim
  raise the odds a little. The fill is higher, though, and each ends at -1.9% to -5.6%.
- **Graduates are fast:** the median is 34 s from the first 85% to graduation, and a quarter take under 11 s.
  Today's 15 s second look is the best wait of 0, 5, 10, 15 and 30 s (first sight: -2.5%, because it buys the spikes
  that crash).
- **The state map** (`statemap.py`, tuning weeks only): a buy at the first 5-s look in each of 87 states after the
  first 85% lost money in every state but one:
  - the late buy, 10+ min after the first 85%: +3.0% to +4.4% at 85%+;
  - it then **lost on the check weeks** (-3% to -6%, about 40 trades).

  The organic first sight was the same story: +3.1% on tune, -6.3% on check. Both are what a tuning-week fluke
  looks like.
- **Before 85% loses, and shows why the survivorship rule matters.** Each of the 12 early variants:
  - loses in every one of the 5 weeks, -5.2% to -7.6% a trade;
  - loses in both halves (`cache/log_early.txt`), so none is a finalist.

  Buying at the trigger itself (`etrig_hold`, 10,549 trades) splits in two:

  | coins | trades | mean |
  |---|---|---|
  | reached 85% within 2 h (the only ones curve() holds) | 6,710 | +15.0% |
  | never reached 85% (only in wallets()) | 3,839 | -41.1% |

  Most of the never-85 coins sink to the 50% floor. Without the wallets the early buy would have looked like +15%.
- **Re-entry adds nothing.** With a 20% curve stop and one re-entry, the re-entries themselves lost (-1.6% on 187).
  Today's rule plus a 20% stop alone made -0.67% against -1.32%, better in both halves; that is the exits agent's
  question.

## The finalist

`finalists.py`: one finalist (no more: each one sat makes everyone's exam bar stricter, and none of mine passed
its own check). The early set added none: every variant lost in both halves.

- **`late900`, the late buy.** Watch a trigger coin from its first 85%. Fifteen minutes later, buy at the first 5-s
  look that finds it at 85-97% of the graduation price, still on its curve. The decision must come by t60 + 2 h and
  outside 00-06 UTC. It sells as today's rule does (the hybrid at graduation, else the 2 h curve time stop).
- At most 3 open at once, and 14% as many buys as the rule (about 7 a day).
- Nothing is fitted: the 900 s, 85% and 97% are fixed. It reads only `qlab.day_coins(day)` (and the day before's,
  to judge a coin once), that day's `curve()` and `pools()`. Every feature comes from trades over by the look.
- How likely it is to hold up: low. It came from a 3-week tuning search, lost on the 2 check weeks, and its
  discovery mean without the top 1% is below zero.

## For the other lanes

- **Filter: the bot's 2 slots act as a filter.** `rule_bot` with every buy averages -1.32%. With 2 slots the bot
  takes 1,379 buys at +0.34%. The 773 it skips while 2 coins are held lose 4.3% each, and they are worse in 3 of 5
  weeks. 80% of the positions holding the slots then are coins still on the curve that end at the 2 h stop. A cold
  market keeps the bot's slots full.

  | slots | trades | mean |
  |---|---|---|
  | 1 | 785 | +0.63% |
  | 2 | 1379 | +0.34% |
  | 3 | 1746 | -0.91% |
  | 4 | 1953 | -1.42% |

  The certification's "free account" counts all of them. A filter of the form "skip while the bot's last buys are
  still on the curve" may be worth testing; it uses nothing from the future.
- **Exits: a 20% curve stop** on today's look: -0.67% against -1.32%. By half: tune -1.20 against -1.77, check +1.40
  against +0.40. The fill is the last trade 2 s after a 5-s look sees -20%, so a crash through the stop fills where
  it lands.
- **The lead: 504 coins have no outcome row.** The bot's look buys them in the daytime, and the certification has no
  row for them (no shadow trade). Priced here they average -8.3%. If the shadow book drops them for a reason a live
  bot wouldn't share, the baseline is too kind by about 1.6 points: -3.3% with them instead of -1.7%. Worth a look.

## Files

- `scurve_sim.py`: the engine (data, the 5-s clock, features, exits, the hybrid).
- `scurve_entries.py`: the entries.
- `scurve_run.py`: the runner.
- `scurve_variants.py`: every set run, and TRIED.
- `explore.py`: the dip and graduation statistics (tuning weeks).
- `statemap.py`: the state map (tuning weeks).
- `firstsight.py`: the climb's shape at first sight (tuning weeks).
- `validate.py`: this engine against the outcomes.
- `summary.py`: every report line again.
- `score_finalists.py`: the finalist the exam's way.
- `finalists.py`: the frozen finalist.

The module names carry a `scurve_` prefix so the exam, which loads every agent's finalists in one process, can't mix
them up with another agent's `sim.py`.
