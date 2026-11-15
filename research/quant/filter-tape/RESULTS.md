# filter-tape: which of the rule's buys to skip, from the coin's own trading before the buy

The quant round (Ideas #404), discovery days only (Aug 10 - Sep 13 2026, 29 days, 1,547 eligible buys). Every number
here comes from qlab on discovery. I never read the holdout and never set `QLAB_FINAL_EXAM`.

## The short version

- **The one thing that holds:** a coin whose sellers have gone quiet just before the bot's look graduates less often.
  Example: no sell at all in the 10 s before the look. These buys graduated 75% of the time against 87% for the
  rest, and lost 9.6% a buy on average.
- **What skipping them is worth:** +1.8 to +2.5 points a buy against today's rule.
  - In all 5 discovery weeks.
  - Same direction on the night buys, which the screen never scored.
  - Jackpots are skipped at about the filter's own rate.
- **It is not enough on its own:** the rule's -1.7% a buy becomes about 0 to +0.8%. Neither finalist comes close
  to the bar with 1,030 variants tried.
- **The return screens found nothing beyond luck.** Everything else in my lane (path, speed, size mix, hour, the
  look's move, the 5-min tape) is at the level shuffled outcomes reach. The sell-quiet idea surfaced through
  graduation, which is far less noisy than returns.

## The decision time and the features (`tape_features.py`)

- **Decision time:** D = qlab's `decision_ts`, the earlier of the bot's look and the priced entry less 2 s.
  - I hit this before the lab fixed it. On 44% of the eligible buys the shadow book's priced entry comes 15 s or
    more before the look, so a feature read at the look could see the trade's own first seconds.
- **What a feature may read:** only curve trades with ts <= D - 1, the seconds a look at D sees. Plus the trigger
  columns (`created`, `t60`, `seen_*`, `tape_vol`, `tape_n`).
  - Never `g`, `t85`, `ret` or the exit. The first 85% is found again from the visible trades.
- **The 78 features (77 screened, plus `nsell_5` added for the second finalist):**
  - **timing:** hour, weekday, coin age, trigger to 85%, 60%→85% and 75%→85% climb seconds, how long at 85%+ before
    D, the look's wait and re-looks;
  - **path:** price and high at D, under its high at D, how far under its high at the scanner's look, the largest
    drop since 60% and since 85%, falls back under 85%, time share above 85%, how straight the climb was
    (path_eff_climb), moves over 15/60/300 s, volatility;
  - **flow, in the last 30/60/300 s:** trades, buys, sells, buy and sell SOL, buy share, net SOL, the largest buy's
    share, average buy, median trade, share of tiny trades (< 0.05 SOL);
  - **just before D:** sells in the last 5 and 10 s, sell SOL in the last 10 s, seconds since the last sell and the
    last trade, the largest sell, acceleration (trades in the last 60 s against the 4 minutes before);
  - **the climb:** trades, buy SOL, average buy (#198/#203's feature), top buyer's share, sell share, tiny trades,
    trade rate.

## What I tried: 1,030 variants, all counted in `tried`

All of these are in `study.py`, `null.py` and `out/`.

1. **Each feature's deciles against `ret`, clipped `ret` and graduation, by week** (`out/screen.txt`,
   `out/grad_auc.txt`).
2. **Walk-forward single-feature skips:** 76 features x 8 candidates (skip the top or bottom 5/10/20/30%) = 608.
   - On each week the rule is chosen on all earlier weeks, with thresholds as quantiles of those weeks. Test weeks
     are Aug 24, Aug 31 and Sep 7.
   - The training objective is the skipped buys' summed return, clipped at +200%.
3. **The same candidates, chosen on Aug 10-23 alone** and checked unchanged on Aug 24 - Sep 13
   (`out/split_screen.txt`).
4. **Two-feature rules:** 45 pairs of 10 shortlisted features x 8 forms (AND of halves or thirds, OR of narrow tails)
   = 360, walk-forward.
5. **About 60 hand-checked rules and small models:** the no-recent-sells family (13), spike-and-fade (8), price-level
   splits (6), graduation logits (32), the two finalists.
6. **Luck checks** (`null.py`): the same search on outcomes shuffled among the same day's buys.

## What the searches found

| search | real | shuffled outcomes | read |
|---|---|---|---|
| single-feature walk-forward, best of 76 (gain in mean, test weeks) | +3.44 (net_30) | mean +3.62, p95 +5.36; 53% of shuffles beat it | **nothing beyond luck** |
| same, top-5 average | +2.78 | 49% beat it | nothing |
| split screen: top-10 by Aug 10-23 gain, checked on Aug 24 - Sep 13 | +1.06 | mean +0.16, p95 +1.59; 18% beat it | weak, not significant |
| two-feature walk-forward, best of 45 | +5.42 (spike-and-fade) | mean +2.45, p95 +3.72; 1% beat it | beats its shuffles, but fails the night check (below) |
| graduation: best of 76 features, abs(AUC - 0.5) | 0.080 (seconds since the last sell, AUC 0.42) | p95 0.069, p99 0.077; 0.5% beat it | **real (in discovery)** |

The pair shuffle reuses a shortlist I chose on the real outcomes, so its 1% understates the luck.

**What worked: sell activity right before the look → graduation.**
- **Graduation AUC:** the more recently and the more often the coin was sold right before the look, the likelier it
  graduates.
  - Seconds since the last sell: AUC 0.42, under 0.5 in all 5 weeks (0.47 / 0.37 / 0.45 / 0.39 / 0.37).
  - Sells in the last 10, 30 and 60 s, and sell SOL in the last 10 s: AUC 0.57, above 0.5 in all 5 weeks.
- **Skip rules from that family help in every week:**
  - "no sell in 10 s", "since the last sell > 3/5/10/20 s" and "sell SOL in 10 s < 0.1/0.5" each gain in 5/5
    weeks (`out/sell_rules.txt`), +1.4 to +2.8 points a buy.
- **Night buys:** all of the family gain on the 471 bought-but-not-eligible night buys too, though smaller and
  inside the noise.
- **Not an artifact:**
  - Quiet buys are spread over every day (9-27% of a day's buys) and every hour.
  - Other trigger coins traded in the same 10 s for 99.3% of them, so it is not a gap in the source data.
  - The decision time is no more often the priced entry for them than for the rest (52% against 53%).
- **Where it is strongest:** where the decision time is the look itself (732 buys).
  - The quiet ones graduated 66% against 88%: +2.7 points a buy for the 10 s rule, +4.3 for "> 4 s since the last
    sell".
  - Where the priced entry comes before the look (815 buys), the effect is small: +0.9 and +0.3.
  - My reading: a coin that has stalled at 85%+ with no one selling into it, at the moment the bot decides, is one
    nobody is finishing.
- **Small models add nothing.** Logistic graduation scores on 2-3 features (since the last sell plus sells in 30 s,
  net flow, trades seen, under its high) do no better than the time since the last sell alone. Fitted on all of
  discovery, the second feature's weight goes to about zero.

**What didn't work:**
- **Returns from any single feature beyond luck:** net flow, acceleration, trade counts, buy share, the largest buy,
  tiny trades, the climb's speed or straightness, the drop after 85%, the look's 15 s move, the hour, the 5-min tape,
  how far under its high, re-looks.
  - Several look good in a decile table: low net SOL in 30 s, a busy 5-min tape, fast 75→85 climbs. Shuffled
    outcomes produce tables just as good.
- **Spike-and-fade** (a 75→85 climb under 50 s and a drop over 9.5% from the high after 85%):
  - It was the best pair (+5.4 walk-forward), but it was flat in Aug 10-23 (+0.5, -0.4) and only worked from
    Aug 24.
  - On the night buys it costs money: the skipped coins made +5.7% a buy, a -1.3 point gain. Rejected.
- **Quiet only under 88% of the price:** better by day, the other way at night. Rejected.
- **The climb's average buy (#198/#203):** a weak, inconsistent effect again (rank correlation +0.03; the small-buy
  decile is -8.3% but no worse than the noise).
- **Hour, the look's move, the 5-min tape:** confirm #197, #284 and #105. Nothing.

## The finalists (`finalists.py`)

Both are frozen and keep the rule's own trades and `ret`. They only drop buys, so they never hold more at once than
the rule's own outcomes do. On discovery the outcomes reach 8 open at once (the shadow book's count, not the bot's
2); the finalists reach 8 and 6.
Both are the same idea at two strictnesses. **`tape_quiet_5s` is the one I would sit first**; sitting both splits
the exam's bar for one idea.

- **`tape_quiet_10s`:** skip a buy with no sell trade in the 10 s before the decision. The 10 s window was round
  and fixed before the data.
- **`tape_quiet_5s`:** skip a buy with no sell in the 5 s before it (> 4 s since the last sell).
  - Walk-forward chose 4 s on Aug 10-23 alone, and again on every later expanding window (4, 4, 3 s).
- **Not skipped by either:** a coin with no visible trade at all, where the features are missing.

### Report lines (discovery; `python study.py final 1030`)

```
baseline: 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
baseline, check weeks (2026-08-24 on): 725 trades on 16 days, mean -1.42% (90% -4.87 to +2.54), median +3.06%, without the top 1% -5.62%, weeks up 1/3, -10.3 stakes; P(mean<=0) 0.737 vs 0.0500 for 1 tries -> not yet
tape_quiet_10s keeps 81.8% of the buys
tape_quiet_10s: 1266 trades on 29 days, mean +0.05% (90% -2.87 to +3.19), median +2.52%, without the top 1% -3.41%, weeks up 2/5, +0.7 stakes; P(mean<=0) 0.481 vs 0.0000 for 1030 tries -> not yet
tape_quiet_10s, check weeks (2026-08-24 on): 603 trades on 16 days, mean +0.47% (90% -3.82 to +5.36), median +3.43%, without the top 1% -4.15%, weeks up 1/3, +2.8 stakes; P(mean<=0) 0.450 vs 0.0000 for 1030 tries -> not yet
  tape_quiet_10s against the baseline, by day resampled: gain +1.76 points a buy (90% +0.71 to +2.87, P(gain<=0) 0.001); skipped 281 buys at -9.63% a buy; weeks the filter gained 5/5
tape_quiet_5s keeps 72.6% of the buys
tape_quiet_5s: 1123 trades on 29 days, mean +0.79% (90% -2.17 to +4.07), median +2.85%, without the top 1% -2.91%, weeks up 3/5, +8.9 stakes; P(mean<=0) 0.327 vs 0.0000 for 1030 tries -> not yet
tape_quiet_5s, check weeks (2026-08-24 on): 544 trades on 16 days, mean +1.72% (90% -2.86 to +6.96), median +3.79%, without the top 1% -2.87%, weeks up 2/3, +9.4 stakes; P(mean<=0) 0.281 vs 0.0000 for 1030 tries -> not yet
  tape_quiet_5s against the baseline, by day resampled: gain +2.50 points a buy (90% +1.20 to +3.92, P(gain<=0) 0.001); skipped 424 buys at -8.32% a buy; weeks the filter gained 5/5
```

The "check weeks" lines are Aug 24 - Sep 13. For `tape_quiet_5s` the threshold was chosen before those weeks. The
day-paired P(gain<=0) treats each rule as fixed, so it ignores the search that found the family.

### Priced at the bot's own look (`ret_look`, Nov 15)

The shadow book prices about 44% of the buys before the bot's look. `ret_look` is the same trade with the same
exit, bought 2 s after `look_ts`; it exists on 1,526 of the 1,547 eligible buys. Both finalists hold on it.

```
baseline, ret_look: 1526 trades on 29 days, mean -1.89% (90% -4.46 to +0.82), median +2.51%, without the top 1% -4.98%, weeks up 1/5, -28.9 stakes; P(mean<=0) 0.887 vs 0.0500 for 1 tries -> not yet
tape_quiet_10s, ret_look: 1249 trades on 29 days, mean -0.22% (90% -2.98 to +2.70), median +3.25%, without the top 1% -3.39%, weeks up 2/5, -2.8 stakes; P(mean<=0) 0.539 vs 0.0000 for 1030 tries -> not yet
  tape_quiet_10s against the baseline on ret_look: gain +1.67 points a buy (90% +0.71 to +2.73, P(gain<=0) 0.002); skipped 277 buys at -9.42% a buy; weeks the filter gained 5/5
tape_quiet_5s, ret_look: 1106 trades on 29 days, mean +0.52% (90% -2.18 to +3.46), median +3.48%, without the top 1% -2.86%, weeks up 2/5, +5.7 stakes; P(mean<=0) 0.374 vs 0.0000 for 1030 tries -> not yet
  tape_quiet_5s against the baseline on ret_look: gain +2.41 points a buy (90% +1.19 to +3.64, P(gain<=0) 0.001); skipped 420 buys at -8.24% a buy; weeks the filter gained 5/5
```

| gain, points a buy | Aug 10-23, ret | Aug 10-23, ret_look | Aug 24 - Sep 13, ret | Aug 24 - Sep 13, ret_look |
|---|---|---|---|---|
| tape_quiet_10s | +1.64 | +1.59 | +1.88 | +1.75 |
| tape_quiet_5s | +1.88 | +1.96 | +3.14 | +2.89 |

The rules don't depend on when the book priced the buy:
- They read sell counts, not timing.
- They skip buys priced before the look as often as the rest (52% against 53% of each group are priced before it).

The finalists' trades carry `ret_look` next to `ret`, so the exam can score both.

### Checks of each finalist

| | skips | skipped graduated | kept graduated | gain, points a buy (90%) | weekly gain, Aug 10 → Sep 7 | jackpots skipped |
|---|---|---|---|---|---|---|
| tape_quiet_10s, day | 18.2% | 75% | 87% | +1.76 (+0.71, +2.87) | +1.8 / +1.5 / +1.4 / +1.0 / +4.7 | 13 of 70 |
| tape_quiet_10s, night | 21.0% | 83% | 87% | +1.29 (-0.71, +3.38) | 4/5 weeks up | 2 of 29 |
| tape_quiet_5s, day | 27.4% | 78% | 87% | +2.50 (+1.20, +3.92) | +0.6 / +3.1 / +3.1 / +1.5 / +5.5 | 16 of 70 |
| tape_quiet_5s, night | 33.8% | 81% | 88% | +1.88 (-1.68, +5.34) | 4/5 weeks up | 6 of 29 |

"Night" is the 471 bought-but-not-eligible night buys, which were never screened.

## Plain words

- **What the filter catches:** coins sitting at 85%+ that nobody is selling into in the seconds before the bot looks.
  That is a stalled coin, often with few trades at all (median 8 trades in 30 s against 53). One in four of them
  never graduates and is held to the 2 h time stop at about -90%.
- **What it is worth:** skipping them adds about +2 points a buy, and it does so steadily (every week, day and
  night). It does not touch the jackpots more than its share.
- **What it can't do:** the rule's problem is bigger than +2 points. Filtered, it sits around 0 to +1% a buy, with
  a day-resampled interval of about ±3 points.
- **Live:** cheap to run. The bot already reads the coin's trades at the look (#198: one request), so counting the
  sells in the last 5-10 s is a one-line rule.

## Files

- `tape_features.py`: the features at the decision time (cached under `cache/`, ignored by git).
- `study.py`:
  - `screen`, `deciles F`, `wf`, `pairs ...`, `final N`;
  - `split_screen()`, `gain_ci()`.
- `null.py`: the luck checks (`singles N`, `split N`, `pairs N`).
- `finalists.py`: the frozen finalists; each day through `qlab.day_coins` and `qlab.curve` alone.
- `out/`: every table above, as run.
