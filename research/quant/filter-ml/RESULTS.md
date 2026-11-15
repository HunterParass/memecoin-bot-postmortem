# filter-ml: one model over the rule's buys, with the market's state (quant round, Ideas #404)

**The short version.** No filter I found makes the rule pay on discovery.
- The best ones, judged on weeks they were not fitted on, lift the mean by about +1 to +1.7 points a buy, on `ret`
  and on `ret_look` alike. That leaves the mean below zero, inside the noise, and below the bar for the 82 variants
  I tried.
- The market's state (pace, the rule's own recent results, how recent graduates held up, the hour, SOL through the
  curves) predicts nothing stable.
- The little that works comes from predicting graduation from the coin's own last minute at the bot's look.
- Two finalists go to the exam. Neither is likely to pass.

## 1. What I built

- **Features** (`fml_feats.py`): one row per eligible buy, built only from data before the decision.
  - Decision time: `qlab.decision_ts`, the earlier of the bot's look and the priced entry less 2 s.
  - The coin's own trades: up to 1 s before the decision (a look sees the seconds that are over).
  - Market events: only those before the decision.
  - Reads `day` and the day before only, through `qlab.day_coins`, `curve` and `pools`.
  - Research and exam go through the same function, so the frozen model sees at the exam what it was trained on.
- **The market's state (20 features):**
  - triggers and graduations of all coins in the last 1/3/6 h, and their ratio;
  - the rule's own results: its eligible buys closed before the decision, over the last 6 h and 24 h (count, mean,
    win share) and its last 10;
  - recent graduates that held up: the share of standard graduates of the last 6 h whose pool price at g+300 s
    (already in the past) was at the curve's completion price or more, their median, and their count;
  - the hour and the weekday;
  - SOL through the curves in the last 15 min and 1 h. This counts only coins that had reached 85% before the
    decision, because the data holds curve trades only of coins that reach 85%. Counting the others would know their
    future. It also sums the trigger tapes of the last hour.
  - A window that reaches into a day missing from the data (Aug 13, Sep 4-8) gives NaN, not a short count.
- **The coin (16 features, plus 4 in round 2):**
  - time from creation to the trigger and to its first 85%, the climb time, and the wait since 85%;
  - trades and buy share (by count and by SOL) in the last 1 and 5 min, the 5-min volume and net flow, the average
    buy;
  - how far under its high, and the price as a share of the graduation price;
  - the trigger's tape.
  - Round 2 added the distance and pace to graduation: the SOL still needed (on a constant-product curve
    `115 x (1 - sqrt(f))`), the net flow of the last minute, and the minutes to graduate at the pace of the last 1
    and 5 min.
- **Models** (`fml_model.py`):
  - LightGBM: 4 leaves, depth 2, at least 60 buys a leaf, L2 10, 150 rounds at 0.03, 70% of the features and 80% of
    the rows a round, 5 seeds averaged;
  - an L2 logistic (C 0.05) on median-imputed features, scaled by the IQR and clipped at +-3;
  - both saved as plain files.
- **Validation** (`pipeline.py`): purged walk-forward by week.
  - Test on each week from Aug 17 on, and train on every week before it. Aug 10-16 has 6 days, since Aug 13 is
    missing.
  - Training buys still open at the test week's start are purged.
  - Four test weeks: Aug 17, Aug 24, Aug 31 (4 days) and Sep 7 (5 days). 1,158 test buys.
  - Threshold: a skip share q skips a buy whose score is under the q-quantile of the training buys' own scores. That
    is a fixed number, frozen with the model.
  - The OOS kept share stayed near nominal (skip 10%: kept 90-95% by fold).
  - "Nested q" chooses q from the earlier test weeks only.
- **Baseline:** `1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%,
  weeks up 1/5, -26.4 stakes`.
  - On the four test weeks alone: `1158 trades on 23 days, mean -1.79% (90% -4.54 to +1.32), median +2.54%, without
    the top 1% -5.41%, weeks up 1/4, -20.7 stakes`.
  - Of the 1,547 buys, 238 (15%) never graduated, at -80% a buy. The 1,309 that graduated made +12.6%. Most of what
    a filter can win is in skipping non-graduates.

## 2. What I tried (82 variants, counted honestly)

| | variants |
|---|---|
| round 1: 8 models x 5 skip shares (10-50%), walk-forward | 40 |
| round 1: nested skip share, one a model | 8 |
| round 1: 2-condition rules searched inside the walk-forward (4 feature pools) | 4 |
| round 2 (chosen after round 1): 3 graduation models x 5 skip shares, nested q | 15 + 3 |
| round 2: rule search on the pace features, and with a 70% keep floor | 3 |
| the rule pieces checked on all of discovery (in-sample) | 6 |
| the two finalists' choice | 1 |
| the rule search chosen on `ret_look` (after the lead's ret_look note), and the finalists rescored on it | 2 |
| **total** | **82** |

The walk-forward, out of sample. Lift is the kept buys' mean minus all buys' mean, in points, on the 1,158 test
buys. The AUC is for ret > 0, by fold.

| model (target, features) | AUC by fold | lift at skip 10 / 20 / 30 / 40 / 50% | best kept mean (P lift <= 0) | nested q lift |
|---|---|---|---|---|
| lgb_pos_all (ret > 0, all 36) | 0.54 0.50 0.64 0.59 | -1.3 / -1.9 / -1.4 / -0.3 / +0.1 | -1.70 at 50% (0.48) | -3.78 |
| lgb_pos_small (ret > 0, 17) | 0.54 0.50 0.59 0.54 | -2.3 / -2.1 / -1.4 / -0.8 / +0.4 | -1.43 at 50% (0.45) | -3.82 |
| lgb_ret_small (ret winsorized -60..150, Huber, 17) | 0.54 0.49 0.56 0.59 | -0.3 / -2.9 / -1.8 / -1.4 / -0.8 | -2.10 at 10% (0.64) | -1.32 |
| lgb_held_small (graduated and held past 30 s, 17) | 0.51 0.47 0.53 0.46 | -0.7 / -1.2 / -1.0 / -0.3 / +0.0 | -1.79 at 50% (0.47) | +0.00 |
| lgb_grad_small (graduated, 17) | 0.48 0.53 0.56 0.61 | +0.7 / +0.2 / +1.1 / +1.0 / +0.9 | -0.65 at 30% (0.20) | +1.24 |
| logit_pos_small (ret > 0, 17) | 0.49 0.49 0.57 0.56 | -0.2 / +0.8 / -0.3 / -1.7 / -1.3 | -1.03 at 20% (0.20) | +0.25 |
| lgb_pos_market (ret > 0, the market's 9 alone) | 0.49 0.46 0.58 0.49 | -0.3 / +0.6 / +1.4 / +1.6 / +0.1 | -0.14 at 40% (0.17) | -0.43 |
| lgb_pos_coin (ret > 0, the coin's 8 alone) | 0.54 0.53 0.57 0.54 | -0.3 / -1.3 / -1.2 / -1.1 / -0.8 | -2.13 at 10% (0.71) | -3.55 |
| **lgb_grad_eta** (graduated, 17 + 4 pace) | 0.48 0.52 0.52 0.61 | **+1.1** / +0.6 / +0.9 / +1.4 / +1.5 | -0.34 at 50% (0.22); -0.72 at 10% (0.049) | -0.11 |
| logit_grad_eta (graduated, 21) | 0.49 0.50 0.47 0.56 | +0.9 / +1.4 / +0.2 / +0.3 / +1.1 | -0.39 at 20% (0.11) | -0.22 |
| lgb_grad_coin (graduated, the coin's 8 + 4 pace) | 0.49 0.54 0.47 0.56 | +0.5 / +0.4 / +1.0 / +0.9 / +0.6 | -0.75 at 30% (0.21) | -0.76 |

The 2-condition rules searched inside the walk-forward. Each fold's rule is chosen on its training weeks: the
largest winsorized loss avoided, 1-2 conditions, cuts at the training deciles, keeping 50-90% of the buys.

| rule pool | OOS kept | OOS mean | lift (90%) | by week |
|---|---|---|---|---|
| each fold's model's top 5 features | 58% | -1.95 | -0.16 (-2.99..+2.74) | -8.1 +4.6 +0.2 +4.5 |
| the market's 9 | 54% | -2.80 | -1.01 (-3.97..+1.93) | -1.9 -2.1 -6.5 +2.9 |
| **the coin's 8** | 59% | **-0.11** | **+1.68 (-0.77..+4.09)** | -1.7 +4.6 +0.2 +4.5 |
| all 17 | 58% | -1.01 | +0.78 (-1.76..+3.17) | -1.7 +4.6 +0.2 -1.2 |
| the coin's 8 + 4 pace | 58% | -1.01 | +0.78 (-1.76..+3.17) | -1.7 +4.6 +0.2 -1.2 |
| the coin's 8, keep 70%+ | 72% | -1.78 | +0.01 (-2.09..+1.96) | +0.7 +2.7 -1.8 -7.4 |
| the coin's 8 + 4 pace, keep 70%+ | 71% | -1.72 | +0.07 (-2.27..+2.21) | +0.7 +2.7 -1.8 -6.6 |

The coin's pool chose "bshare_1m > 0.70 OR n_1m < 30-33" in 3 of its 4 folds (Aug 24, Aug 31, Sep 7). The Aug 17
fold chose bshare_1m > 0.71 OR under_high > 0.063.

## 3. What worked and what didn't, in plain words

- **Predicting "the buy makes money" backfires.** Every P(ret > 0) model skipped buys that did better than the ones
  it kept. Its least likely winners are the long shots that sometimes jackpot (skip 10%: the skipped buys made
  +14% to +21%). Predicting ret itself, even winsorized, did no better, and "graduated and held" was noise
  (AUC 0.46-0.53).
- **Predicting graduation is the only target with a lift.** A buy that never graduates loses ~80%, and those are
  what's worth skipping. Out of sample, P(graduated) scored about AUC 0.5 in three of the four test weeks and
  ~0.6 in the last. The lift was +0.5 to +1.5 points at every skip share, not significant.
- **Skipping the lowest 10%** (lgb_grad_eta) skipped 81 test buys. They graduated 77% of the time against 85% for
  the kept ones, and made -16.0% a buy. That gives a lift of +1.07 points (90% +0.02 to +2.22), by week -0.5 / +3.2
  / +0.1 / +1.3.
- **The market's state predicts nothing stable.**
  - Every market feature's Spearman with ret, week by week, is within +-0.18, and the sign flips between weeks
    (`pipeline.py uni`).
  - The market-only model reaches a lift of +1.6 at best (P 0.17). Its nested choice loses -0.43.
  - In the combined models the market features hold 18-31% of the importance, by fold, with no stable order.
  - Pace of triggers and graduations, the rule's own last 6 h, 24 h and last 10 trades, how recent graduates held
    up in the pool, the hour, the weekday, the SOL through the curves: none of them holds from one week to the next.
  - This agrees with the earlier reads: #98 (day-ahead good-day predictor: failed), #197 (hour of day: no), #92,
    #115, #156.
- **What carries the little signal there is: the coin's last minute at the look.**
  - Quiet coins (under 30 curve trades in the last minute) graduated 80% of the time, against 85% overall.
  - So did frenzied ones (over 70% of the last minute's trades were buys, by count), at 81%.
  - On all of discovery each group made about -7% a buy.
  - The buy-share result runs against the old hint in #80/#81, where a high 5-min buy share was good. Here a
    lopsided last minute is bad.
- **Stability.**
  - The importance order of the finalist model agrees only moderately between folds (mean rank correlation 0.49;
    0.39-0.74 across the models).
  - The 10% threshold moves little (0.768-0.786 by fold; frozen 0.786).
  - Each fold's kept share is near nominal (90-95%).
  - The rule search's choice is not stable: refitted on all of discovery it picks "age85_min < 6.4 OR n_1m < 21"
    instead (`model/rule_coin_small.json`, not a finalist).
- **Simpler did about as well as the model.** The 2-condition rule from the coin's pool lifted +1.68 out of sample,
  against +1.07 for the model, but it keeps only 59-66% of the buys.

## 4. The finalists (`finalists.py`)

Both are frozen in `model/` and fitted on discovery; nothing is fitted at the exam. Both only skip the rule's
eligible buys, and each row carries `ret` and `ret_look`.

1. **ml_grad_skip10**: lgb_grad_eta, the graduation model over everything: 17 + 4 features, the market's state
   included (33% of its importance). It is fitted on all 1,547 discovery buys and skips a buy scored under 0.7857,
   the 10th percentile of the discovery buys' own scores.
   - Out of sample (the walk-forward, the same procedure): `1077 trades on 23 days, mean -0.72% (90% -3.85 to +2.67),
     median +3.01%, without the top 1% -4.37%, weeks up 2/4, -7.8 stakes; P(mean<=0) 0.650 vs 0.0006 for 82 tries
     -> not yet`
   - The same, priced at the bot's look (`ret_look`): `1065 trades on 23 days, mean -1.00% (90% -3.96 to +2.18),
     median +3.29%, without the top 1% -4.27%, weeks up 1/4, -10.6 stakes; P(mean<=0) 0.706 vs 0.0006 for 82 tries
     -> not yet`. The lift is +0.96 (90% -0.05 to +2.06) against the baseline's -1.95% on those weeks.
   - On discovery as the exam will rerun it (in-sample: fitted on these days; checked through exam.py's own loader
     and loop, at most 6 open at once): `1392 trades on 29 days, mean +1.41% (90% -1.39 to +4.48), median +2.89%,
     without the top 1% -1.90%, weeks up 3/5, +19.6 stakes; P(mean<=0) 0.211 vs 0.0006 for 82 tries -> not yet`
   - The same on `ret_look`: `1373 trades on 29 days, mean +1.24% (90% -1.47 to +4.11), median +3.73%, without the
     top 1% -1.80%, weeks up 3/5, +17.1 stakes; P(mean<=0) 0.238 vs 0.0006 for 82 tries -> not yet`
2. **rule_quiet_frenzy**: skip a buy whose last minute before the decision had fewer than 30 curve trades, or more
   than 70% buys by count. This is the walk-forward's modal rule, its cuts rounded.
   - Out of sample (the rule search re-run each fold, the procedure that found it): `689 trades on 23 days, mean
     -0.11% (90% -3.46 to +3.88), median +3.51%, without the top 1% -4.16%, weeks up 2/4, -0.7 stakes; P(mean<=0)
     0.521 vs 0.0006 for 82 tries -> not yet`
   - The same procedure scored on `ret_look`: `681 trades on 23 days, mean -0.99% (90% -3.86 to +2.37), median
     +3.46%, without the top 1% -4.42%, weeks up 2/4, -6.8 stakes; P(mean<=0) 0.700 vs 0.0006 for 82 tries -> not
     yet`. The lift is +0.96 (90% -1.37 to +3.18), against +1.68 on `ret`.
   - With the rule search choosing on `ret_look` instead, it picks the same rule in 2 of its 4 folds (lift on
     `ret_look` +1.52, 90% -0.98 to +3.86).
   - On discovery as the exam will rerun it (cuts chosen on data through Sep 6, so mostly in-sample; at most 4 open
     at once): `949 trades on 29 days, mean +2.07% (90% -0.84 to +5.30), median +2.93%, without the top 1% -1.78%,
     weeks up 4/5, +19.6 stakes; P(mean<=0) 0.126 vs 0.0006 for 82 tries -> not yet`
   - The same on `ret_look`: `933 trades on 29 days, mean +1.60% (90% -1.08 to +4.51), median +3.51%, without the
     top 1% -1.86%, weeks up 4/5, +14.9 stakes; P(mean<=0) 0.163 vs 0.0006 for 82 tries -> not yet`
   - It keeps 59-67% of the buys each week.

**The shuffle test** (`pipeline.py null 40`). Each buy's outcome (ret, graduated, held, exit) is shuffled among the
buys of its own day, and each finalist's whole procedure is run again (the same walk-forward). That measures how much
lift each procedure finds in noise, on its own, with the other 80 variants left out.
- The graduation model's skip-10% lift in noise: mean +0.14, sd 0.53, 95th percentile +0.91. The real +1.07 was
  beaten by 1 shuffle in 40 (p ~ 0.03 for this one procedure; against 82 variants, nothing).
- The rule search's lift in noise: mean +0.07, sd 1.67, 95th percentile +2.47. The real +1.68 was beaten by 6 in 40
  (p ~ 0.15). The search finds a lift this big in pure noise one time in seven.

**The book's timing artifact** (the auditor's note: the shadow book prices 44% of the buys before the look).
- Features measured to the decision carry the entry's timing a little. On the buys priced more than 60 s before the
  look, age85_min and climb_s are NaN 16% of the time against 6%, and frac_now and need_sol correlate with the
  entry-look gap (Spearman +-0.19).
- The model's target, graduation, doesn't depend on the entry's price, and both finalists keep nearly all their
  lift on `ret_look`:
  - the model, out of sample: +0.96 against +1.07;
  - the rule's procedure, out of sample: +0.96 against +1.68;
  - in-sample: +3.14 against +3.11, and +3.49 against +3.78.
- Some of the rule's walk-forward lift on `ret` was the artifact.

**Positions.** Both finalists only skip eligible buys. The eligible set itself overlaps up to 8 positions at once on
discovery (it ignores the bot's 2 slots). The model's kept buys reach 6 at once and the rule's 4.

**How likely they are to hold up.**
- ml_grad_skip10: unlikely to pass. Out of sample it added about one point a buy (+1.07 on ret, +0.96 on ret_look),
  which leaves the rule losing (-0.7% / -1.0% a buy, -4.3% without the top 1%). Only its own shuffle test
  (p ~ 0.03) separates it from noise, and that ignores the other 81 variants. The exam requires a positive mean
  without the top 1%, which it is ~4 points short of.
- rule_quiet_frenzy: unlikely too. Its out-of-sample lift (+1.7 on ret, +1.0 on ret_look) is what its own search
  finds in noise one time in seven. It skips about a third of the buys, and the search changed its mind when the
  last week was added.

## 5. Notes for the lead

- Two traps found and fixed in qlab on Nov 15:
  - the priced entry is before the bot's look on 44% of the buys; qlab now gives `decision_ts`;
  - qlab copied a trade onto every trigger row of its coin (7 copies; baseline was 1,554 rows, now 1,547).
- The exam's cost: the features of a day read the day before too. `pools()` takes ~30 s a day, so ~25 min for the
  discovery and holdout days together. Both finalists share one feature pass, kept in memory.
- Each finalist's rows carry `ret_look` next to `ret` (None where qlab has no look price).
- A window that reaches into a day missing from the data gives NaN on any day, exam days included, as on
  discovery. A graduate without pool swaps simply doesn't count in held_6h.
- No outcome of a blinded coin was read: all of it is Aug 10 - Sep 13, discovery only. Nothing to log in
  research/EXPOSURE_LOG.md.

Files:
- `fml_feats.py`: the features;
- `fml_model.py`: the models;
- `pipeline.py`: build, uni, wf, distill, null, final;
- `finalists.py`;
- `model/`: the frozen model and rules.

`cache/` (ignored by git) holds the feature table, the walk-forward's OOS scores and the logs.
