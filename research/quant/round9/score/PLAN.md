# Round 9, score: a graded 0-100 buy score for BOOST (the plan, fixed before any outcome is read)

The owner (Dec 1): "All the coins we buy score 100 obviously but we should look into making that scoring more
harsh". Every BOOST buy carries `score=100.0` (memebot/engine.py, the `Signal(... strategy="boost" ...)` line)
because the rule is pass/fail. The question: can a graded score, built only from what the bot knows when it buys,
rank the buys well enough that skipping (or halving) the lowest-scored ones beats a random skip of the same size?

Written Dec 1 2026, before any outcome column of the data was read in this study. Up to this commit only mechanism
data was looked at: column names, row counts by day and decision class, which features are recorded (coverage) and
their value ranges. No result, graduation flag or post-buy column was opened.

## 1. Data (blinding)

- `research/shadow_oct16.csv` only: the shadow book's triggers Sept 25 - Oct 16 2026 (3,914 rows), already-read
  exploratory data. `research/shadow_oct2.csv` was opened for mints and times only: its 461 triggers are all in
  `shadow_oct16.csv` with the same columns, so it adds nothing and is not used.
- The loader refuses any row on or after 2026-10-17 00:00 UTC. Nothing else is read: no journal, no other shadow
  file, no farm or certification file.
- Oct 15 has no rows; Oct 16 is a part day. Before Sept 29 the bot did not record its own decision.

## 2. Populations, outcome, weeks

- **Rule buys (A):** `bought_by_rule` True, `closed` True, with a result: 1,340 rows (162 / 618 / 560 by week).
- **The bot's own buys (B), the PRIMARY population:** the subset of A whose recorded decision is class "bought" or
  "account" (the bot's look passed the rule; `memebot.strategy.boost.decision_class`): 642 rows (58 / 192 / 392).
  B is inside A (checked: all 642 are A rows).
- **Daytime:** trigger hour 06-23 UTC. The bot skips 00-06 UTC since Oct 14, so the score is judged on daytime
  buys: B daytime 42 / 150 / 343, A daytime 88 / 503 / 477.
- **Result of a buy:** `policy_ret_pct` (the bot's own exits: the 30 s hybrid and the ~300 s sale), else `ret_pct`
  (the fixed sale; 22 of 1,340), as `research/skip_rules_study.py` reads it. Points of a stake.
- **Labels:** never graduates = `graduated` False; jackpot = result at least +100%.
- **Weeks** (7-day blocks from the first day, matching the earlier studies' periods): W1 Sept 25 - Oct 1,
  W2 Oct 2-8, W3 Oct 9-16. **Walk-forward:** fit on W1, score W2; fit on W1+W2, score W3. W2 and W3 are the two
  out-of-sample weeks. Fitting uses every A row of the earlier weeks, day and night (more rows; the hour is not a
  feature). Scoring and the bar use the test week's B daytime buys. A daytime, and all hours, are reported beside.

## 3. Every feature known at the buy, and when (from memebot/strategy/boost.py and memebot/engine.py)

| Group | Columns | When the bot has it | Recorded on A (W1 / W2 / W3) |
|---|---|---|---|
| The scanner's view at the trigger | `frac` (first-seen share of graduation, 60%+), `age_min`, `below_peak_pct`, `ath_usd`, `hour` | the trigger (first seen at 60%+) | 100% |
| pump.fun's coin record | `replies`, `twitter`, `telegram`, `website`, `live`, `nsfw`, `holder_reward`, `creator_named` (`min_since_reply` never filled; `cashback`, `pf_verdict`, `image_host`, `tokenized_agent`, `scan_source` only from Oct 16) | the trigger | 91-100% |
| The market | `sol_1h_pct`, `launches_1h`, `grads_1h`, `launch_gap_1h_s` | the trigger | 0 / 0 / 4-23% (too thin) |
| Holders at the trigger (one RPC read) | `holders_top1_pct`, `holders_top10_pct`, `holders_creator_pct`, `holders_program_pct` | seconds after the trigger | 78 / 100 / 100% |
| The creator's record (the bot's store) | `creator_launches_seen`, `creator_graduated_seen`, `creator_rugged_seen` | the trigger | 91 / 100 / 100% |
| The curve tape (up to 300 trades BEFORE the trigger) | `tape_buyers`, `tape_buyers_5m`, `tape_n_trades`, `tape_avg_buy_sol`, `tape_big_buy_5m_sol`, `tape_vol_1m_sol`, `tape_vol_5m_sol`, `tape_net_5m_sol`, `tape_sell_share`, `tape_flipper_share`, `tape_top1_share`, `tape_top10_share`, `tape_churn_per_wallet`, `tape_buy_count_share_5m`, `tape_complete` (`tape_age_min`, `tape_creator_*`, `tape_launch_5s_share` 14-17% only) | fetched 20 s after the trigger (pump.fun, or the chain 120 s after); describes the time before the trigger | 97-98% |
| The bot's graduation model | `grad_p`, `grad_rank` | once the tape is in; refitted weekly on earlier trades only | 23 / 100 / 100% |
| The look (the buy decision) | `minutes_to_buy` (trigger to buy), `held_buy_level_s` (seconds at 85%+ before the buy) | the decision | 100% / 28-71% (B: 76-100%) |
| Read in parallel with the order | `crowd_buyers`, `crowd_known`, `farm_share` (wallets buying in the 180 s before the decision); `insider_watch_pct` (the largest holders' share when the watch is armed) | ~1 request after the decision (a skip would wait for it) | A 30-71%; B 79-100% |
| The climb 75% -> 85% | `climb_buyers`, `climb_avg_buy`, `climb_s`, `climb_top1_pct`, `climb_sell_pct`, `climb_bundle`, `climb_start_sol`, `climb_type` | one request at the first sight of 85% (awaited only while the small-buy skip was on) | A 15 / 46 / 68%; B 40 / 97 / 96% |
| NOT at the buy (never used) | `buy_decided_frac` and `buy_delay_s` (bought rows only), `buy_fill_frac`, `price_5s_after_buy_frac`, `waited_for_slot_s`, `off_high_pre_pct` / `off_high30_pct` (the replay's candles), `pool_virtual_sol`, `boost_mode_seen`, `alarm*`, `grad_after_buy_level_s`, every result, reason and variant column | after the decision or after the sale | - |

Fitted models use only the groups recorded on most of A in every week (section 4's list F). The look, crowd, climb
and insider columns are on 15-71% of A (the bot looked at only half the replay's coins, and little before Oct 2):
they are not fitted on, and the market columns are too thin for any use.

## 4. The five candidate scores (fixed here; no other candidate will be tried)

**List F (fitted models), 33 features:** `frac`, `minutes_to_buy`, `age_min`, `below_peak_pct`, `replies`, `ath_usd`,
`twitter`, `telegram`, `website`, `holder_reward`, `creator_named`, `holders_top1_pct`, `holders_top10_pct`,
`holders_creator_pct`, `holders_program_pct`, `creator_launches_seen`, `creator_graduated_seen`,
`creator_rugged_seen`, and the 14 numeric tape columns above plus `tape_complete`. Preparation, fitted on the training rows
only: log1p of the skewed counts and amounts (`minutes_to_buy`, `age_min`, `replies`, `ath_usd`, the creator counts,
`tape_buyers`, `tape_buyers_5m`, `tape_n_trades`, `tape_avg_buy_sol`, `tape_big_buy_5m_sol`, `tape_vol_1m_sol`,
`tape_vol_5m_sol`; `tape_net_5m_sol` by a signed log1p); clip at the training 1st / 99th percentiles; a missing
value takes the training median and one indicator per feature group (holders, creator, tape) says so; standardise.
`hour` is never a feature.

1. **C1 STABLE-SIGN SUM.** On the training rows, each feature's Spearman correlation with the result (clipped to
   -100 .. +300) in each training split: the training weeks (W1, W2 for the second fold), or W1's two halves by
   trigger time for the first. A feature is kept if its sign is the same in every split and |rho| >= 0.05 in each.
   Score = the sum of sign x the standardised value over the kept features. No feature kept: every buy scores the
   same (a skip is then random by construction).
2. **C2 NEVER-GRADUATES MODEL (the weakest link).** L2 logistic regression (C 0.1) of "never graduates" on list F.
   Score = the predicted chance to graduate.
3. **C3 JACKPOT VS DEATH.** Three-class L2 logistic regression (C 0.1) on list F: death (never graduates), jackpot
   (graduated, result +100% or more), the rest. Score = P(jackpot) - P(death).
4. **C4 MARGIN ABOVE TODAY'S CUTS** (fixed formula, nothing fitted). How far inside the scanner's three cuts the
   coin was at its trigger: m_peak = 1 - below_peak_pct / 15; m_age = 1 - ln(1 + age_min) / ln(1 + 720) (the 12 h cut
   on a log scale); m_first = (0.97 - frac) / 0.37 (the 97% first-sight cap). Each clipped to 0..1. Score = 100 x
   their mean.
5. **C5 HARSH HAND-MADE** (fixed, nothing fitted). Start at 100; take off 20 for each of: (a) the coin is over 60
   min old at the trigger; (b) 10% or more below its high; (c) the bot's own graduation model puts it in its bottom
   third (`grad_rank` < 0.33; no deduction when missing); (d) the top 10 holders hold 35% or more at the trigger
   (`holders_top10_pct`; no deduction when missing); (e) the creator has a rug on record (`creator_rugged_seen` >= 1).
   Score 0..100 in steps of 20.

Every fitted score is shown on 0-100 as its percentile among the training rows' scores (as `grad_rank` is).

**Honest labels before any number.** C4 and C5 are NOT clean out of sample on this data: research/SKIP_RULES_NOV08.md
already read on these same buys that the 1 h+ and 10-15%-below bands did worse. Part (d) comes from the old Aug-Sep
history (r2-nevergrad's sudden-death signature) and part (c) is the bot's own model (out of sample by its design).
C1-C3 fit on earlier weeks only, but the feature list was written by someone who has read the earlier studies of
this data (JACKPOT_PREDICTOR found its sign flips). A pass here is a reason for a held-out read, not a result.

## 5. The test and the bar

- **The skip:** in each out-of-sample week, the bottom 20% (and, separately, 30%) of that week's B daytime buys by
  score, rounded to the nearest buy; ties broken by a seeded random order.
- **Per-trigger points:** the week's summed results of the kept buys over all the week's buys (a skipped buy is 0).
  Halving: the bottom group at half size, the rest whole.
- **The null: a random skip of the same size, within each day.** The same number of buys skipped on each day as the
  score skipped there, chosen at random (20,000 draws). P = the share of random skips at least as good as the score's
  (plus one, over draws plus one). Pooled over W2 + W3 (one per-trigger number over both weeks' buys) and by week.
  The excess = the score's per-trigger points minus the random skips' mean. Halving's excess is exactly half the
  skip's and shares its P.
- **The bar (all of it, for a candidate to pass):** the pooled P < 0.05 / 5 = **0.01** for the 20% skip AND for the
  30% skip, AND the excess is above 0 in **both** W2 and W3 for both sizes. With both sizes required, five
  candidates at 0.01 keep the chance of any false pass at 5% or less.
- **Reported, never deciding:** AUCs (never graduates: low score; jackpot: high score; result above 0: high score)
  pooled over W2 + W3 and by week, with 95% intervals resampling whole days within each week (2,000 draws); lift by
  score decile (deciles within each week, pooled: buys, mean result, lift over the mean, graduation and jackpot
  shares); the week-by-week sign table; the same skip test on A daytime and on B all hours; W1 for the two unfitted
  scores (C4, C5) as a third week; the smallest excess the null would call significant (its 99th percentile).
- **Then:** a candidate that passes gets a read-once test on the held-out post-Oct-17 buys (PLAN_TEST.md, a frozen
  score, its hash and a read script that refuses to run without a REGISTERED flag file this study never creates). No
  pass: no test, and the answer says what data would be needed.

## 6. What this cannot do

- Two out-of-sample weeks, about 150 and 340 daytime buys: a skip whose skipped buys are a few points worse than
  average cannot be told from luck here. The study reports the smallest effect it could have seen.
- Nothing here changes trading. No memebot/ or tests/ edit; the certification's policy fingerprint stays 1eef0f8e.
  Certification test 3 runs to about Jan 29 2027, so no live rule change can happen before it reads.

## 7. Files (to come)

`scores.py` (the five frozen candidates: preparation, fit and score; reads no outcome), `walkforward.py` (the
loader, the folds, the null, the tables), `out/` (the tables), `RESULTS.md`. Seed 9. Python with `-I`, one core.
