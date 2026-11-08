# A jackpot predictor at the buy: the walk-forward test (Nov 8)

research/jackpot_predictor_study.py, on research/shadow_oct16.csv only (triggers Sept 25 - Oct 16, already read;
nothing on or after Oct 17 exists here and the loader refuses it). Deterministic (seed 8), ~20 s. Every number below
is from that run. Tests: tests/test_jackpot_predictor_nov08.py.

## In plain English

1. **NO.** Nothing the bot records at the buy predicts a jackpot (+100% or more) once it is chosen on one week and
   tested on the next. Chosen on Sept 25 - Oct 1 and tested on Oct 2-16 (1,178 buys, 83 jackpots): 0 of 33 features
   survive; the 8 that looked best in the choosing week point the right way on 3 (a coin flip). A model of all 34
   well-recorded features scores AUC 0.47 [0.42, 0.53] out of sample (0.5 = guessing), and its "best third" made
   -12% a buy against +10% for its "worst third": it was pointing backwards.
2. **Why: the sign of "who is buying" flips from week to week.** In Sept 25 - Oct 1 the coins with FEW buyers and
   BIG buys jackpotted more (tape_buyers over 140: 6.7% vs 13.3% below). In Oct 2-8 it was flat (+2 points). In
   Oct 9-14 it was the other way, strongly (10.7% vs 2.7%). That is the same flip the small-buy skip went through in
   September vs October (Ideas #203, #180).
3. The one out-of-sample positive: a model fitted on Oct 2-8 scored AUC 0.63 [0.54, 0.72] on Oct 9-14 (within-day
   p 0.008; its better half kept 71% of the jackpots, +9.9% vs -10.6% a buy). Fitted on Sept 25 - Oct 8 instead it
   fell to 0.59 [0.51, 0.68] (p 0.06). It is one week, 34 jackpots, and it rides the same "broad crowd" signal that
   test C already tests, whose direction reversed the week before F. Not a new lead; nothing to register.
4. **What to do: nothing new.** Keep the bets flat and small (TAILS). Let test C read as registered; when it does,
   read it knowing the signal pointed the other way in late September, so a NOT SHOWN is the likelier answer and a
   CROWD PREDICTS needs the following weeks to agree before any sizing line.

## 1. Setup

| | Buys | Jackpots | Mean a buy (audited costs, fixed 300 s sale) | Graduated |
|---|---|---|---|---|
| TRAIN, Sept 25 - Oct 1 (the shadow_oct2.csv part) | 162 | 18 (11.1%) | +19.0% | 90% |
| TEST, Oct 2-16 (F) | 1,178 | 83 (7.0%) | +0.1% | 84% |
| H1, Oct 2-8 | 618 | 49 (7.9%) | +1.4% | 84% |
| H2, Oct 9-14 | 540 | 34 (6.3%) | -0.3% | 83% |

Day and night buys alike (TAILS' daytime-only population is +4.6% on 957 of these; the night costs ~14 points a buy,
#285). Every feature is measured at or before the buy: the trigger's price fraction and the wait to the buy, age,
distance below the high, the curve tape (buyers, buyers in 5 min, trades, average and biggest buy, volumes, net flow,
selling and flipper shares, top-1 and top-10 shares, churn, and ratios), the holders snapshot, the creator's record,
socials and flags, hour, a copycat flag; where recorded, the climb, the time held at the buy level, the insider watch
and the graduation model. 33 screened on TRAIN -> TEST (45 on the H1 -> H2 walk-forward, where the climb and holders
are better covered). The crowd score of test C is a control only.

How a feature is judged: its cut is the choosing period's median and its "good side" the side with the higher jackpot
rate there. Out of sample: the good side's jackpot rate minus the bad side's, a 90% bootstrap interval, a one-sided
permutation p in the chosen direction, and a BH q over every feature screened. It SURVIVES only if the choosing period
picked it (p < 0.10 there) AND the interval is above 0 AND q < 0.10 out of sample. Models: a sign count of the choosing
period's top three, and an L2 logistic regression (C 0.3, standardised, missing at the train median plus an indicator)
on the features recorded on 90%+ of both periods' buys. For a model: AUC with a bootstrap interval and a one-sided p
from shuffling the jackpot labels WITHIN each day (jackpots cluster by day, TAILS; a model that only knows which days
were busy must score nothing here), jackpots and the mean a buy by predicted tercile, and the share of jackpots the
better half keeps (TAILS' bar for skipping the worse half: ~89%).

## 2. Walk-forward 1: chosen on Sept 25 - Oct 1, read on Oct 2-16 (VERIFIED, this run)

**Survivors: none** (0 of 33). TRAIN picked 8 features at p < 0.10 (age_per_tape_buyer, age_min, minutes_to_buy,
tape_avg_buy_sol, tape_vol_5m_per_buyer, tape_vol_5m_sol, tape_churn_per_wallet, tape_buyers); 3 point the same way on
TEST. The best out-of-sample p's belong to features TRAIN did NOT pick, and none passes BH (smallest q 0.20):

| Feature, good side (TRAIN's) | TRAIN gap, p | TEST good% vs bad% | gap [90%] | p | q | H1 / H2 gap |
|---|---|---|---|---|---|---|
| holders_program_pct <= 26.7 | +4.5, 0.31 | 8.8 vs 5.2 | +3.6 [+1.1, +6.1] | 0.012 | 0.20 | +3.2 / +4.1 |
| tape_top1_share <= 0.083 | +6.3, 0.15 | 8.8 vs 5.4 | +3.3 [+0.9, +5.9] | 0.022 | 0.20 | +1.0 / +5.9 |
| tape_sell_share <= 0.39 | +1.3, 0.50 | 8.6 vs 5.4 | +3.2 [+0.6, +5.7] | 0.026 | 0.20 | +0.8 / +5.9 |
| age_per_tape_buyer <= 0.048 (picked) | +8.9, 0.059 | 8.3 vs 5.3 | +3.0 [+0.7, +5.5] | 0.030 | 0.20 | -0.7 / +7.2 |
| age_min <= 6.3 (picked) | +9.9, 0.031 | 8.2 vs 5.4 | +2.8 [+0.4, +5.2] | 0.043 | 0.20 | -0.8 / +6.8 |
| minutes_to_buy <= 2.4 (picked) | +9.6, 0.042 | 8.3 vs 5.8 | +2.5 [+0.1, +5.0] | 0.056 | 0.21 | +1.4 / +3.8 |
| tape_avg_buy_sol > 0.42 (picked) | +11.4, 0.019 | 6.8 vs 7.3 | -0.5 [-3.0, +2.0] | 0.67 | 1.0 | +1.0 / -2.4 |
| tape_buyers <= 131.5 (picked) | +8.9, 0.058 | 5.6 vs 8.2 | -2.7 [-5.1, -0.2] | 0.97 | 1.0 | +0.4 / -6.2 |
| tape_buyers_5m <= 124 | +3.8, 0.31 | 4.6 vs 9.1 | -4.5 [-6.9, -2.0] | 1.00 | 1.0 | -1.7 / -7.9 |

The full table (33 rows) is in the script's output. Stability: 13 of 33 features point TRAIN's way in both halves of
F (chance ~8, binomial p 0.05, but the tape features are one dimension and count several times); the ones that do are
small (+1 to +4 points): frac, minutes_to_buy, tape_sell_share, tape_top1_share, the holders' concentration, net flow.

**Models frozen on TRAIN** (mean a buy at the audited costs):

| Model | Read on | AUC [95%] | within-day p | worst third | middle | best third | better half keeps |
|---|---|---|---|---|---|---|---|
| sign count (tape_avg_buy, vol a buyer, churn) | TEST | 0.47 [0.41, 0.54] | 0.81 | 8.4% jackpots, +15.4% | 5.4%, -4.7% | 7.4%, -10.3% | 49% |
| logistic, 34 features (in-sample AUC 0.85) | TEST | 0.47 [0.42, 0.53] | 0.78 | 7.9%, +9.6% | 7.7%, +3.0% | 5.6%, -12.2% | 42% |
| logistic | H1 | 0.50 [0.42, 0.57] | 0.42 | 6.8%, +4.3% | 10.2%, +8.8% | 6.8%, -8.9% | 49% |
| logistic | H2 | 0.42 [0.34, 0.51] | 0.92 | 7.8%, +14.8% | 7.2%, +2.1% | 3.9%, -18.0% | 32% |

A model that fit its own week at 0.85 is at chance, or backwards, the next two weeks. Its biggest coefficients
(tape_top1_share -, tape_buyers -, website +, tape_buyers_5m -, minutes_to_buy -) are the September picture: few,
large, concentrated buyers = a jackpot. October's picture is the opposite.

## 3. Walk-forward 2 and 3: chosen on Oct 2-8 (and on Sept 25 - Oct 8), read on Oct 9-14 (VERIFIED)

**Survivors: none** in either. H1 picked one feature at p < 0.10 (held_buy_level_s > 20.7 s): on H2 +3.5 points
[-1.2, +8.6], p 0.16. TRAIN+H1 picked six (holders_program_pct, held_buy_level_s, frac, grad_p, minutes_to_buy,
tape_vol_5m_per_buyer): 5 of 6 point the same way on H2, none with an interval above 0 after BH (holders_program_pct
<= 26.6: +4.3 [+1.0, +7.6], p 0.033, q 0.17).

Eight features are strong on H2 but were NOT picked on H1 (H1 gaps +0.6 to +2.0 points, p 0.23-0.55): a walk-forward
could not have chosen them. All are the tape's breadth: tape_trades_per_buyer <= 2.0 (+8.4 [+4.9, +12.2]), tape_buyers
> 136 (+7.1), tape_buyers_5m > 133 (+6.9), tape_buy_count_share_5m, tape_top1_share, tape_sell_share, tape_big_buy_5m,
no website. These are the features test C's score is built from (and the retail screen of Nov 6 found "mostly in the
second half" too).

**Models** (mean a buy at the audited costs, read on H2: 540 buys, 34 jackpots):

| Model | AUC [95%] | within-day p | worst third | middle | best third | better half keeps |
|---|---|---|---|---|---|---|
| H1's sign count (held_buy_level_s, climb_bundle, holders_program_pct) | 0.61 [0.52, 0.70] | 0.035 | 3.3%, -5.9% | 8.3%, +6.0% | 7.2%, -1.1% | 68% |
| H1's logistic, 39 features (in-sample 0.71) | 0.63 [0.54, 0.72] | 0.008 | 2.8%, -13.7% | 7.2%, +2.1% | 8.9%, +10.6% | 71% |
| TRAIN+H1's logistic, 38 features (in-sample 0.69) | 0.59 [0.51, 0.68] | 0.064 | 3.3%, -14.2% | 8.3%, +8.8% | 7.2%, +4.3% | 68% |

So a model fitted on the week before does carry something into Oct 9-14 (the H1 logistic's biggest coefficients:
frac +, creator_launches_seen -, tape_big_buy_5m +, tape_vol_1m -, tape_buyers_5m +, holders_program_pct +), and the
same kind of model fitted on Sept 25 - Oct 1 carried the opposite into the same week (AUC 0.42). Adding September to
the training set weakens it (0.63 -> 0.59). Even the best keeps 71% of the jackpots in its better half, under TAILS'
89% bar: skipping its worse half would have cost money even in the week it worked.

## 4. The flip, measured (VERIFIED): the tape's breadth by week at fixed cuts

| Feature (cut) | Sept 25 - Oct 1: above vs below | Oct 2-8 | Oct 9-14 |
|---|---|---|---|
| tape_buyers (140, test C's cut) | 6.7% vs 13.3%, -6.6 [-14.0, +1.2] | 9.2% vs 7.1%, +2.1 [-1.6, +5.8] | 10.7% vs 2.7%, +8.0 [+4.4, +11.7] |
| tape_buyers_5m (124) | 8.9% vs 12.7%, -3.8 [-11.4, +3.8] | 8.8% vs 7.1%, +1.7 [-1.8, +5.1] | 9.9% vs 2.0%, +7.9 [+4.7, +11.0] |
| tape_avg_buy_sol (0.42 SOL) | 14.3% vs 7.4%, +6.9 [-0.8, +15.7] | 8.5% vs 7.5%, +1.0 [-2.6, +4.6] | 5.1% vs 7.5%, -2.3 [-5.8, +1.1] |
| tape_trades_per_buyer (2.1) | 12.0% vs 9.3%, +2.7 [-5.0, +11.2] | 7.2% vs 8.7%, -1.5 [-5.1, +2.2] | 1.6% vs 10.4%, -8.8 [-12.1, -5.6] |

Test C's score as a control (chosen on F, so in sample on F): AUC 0.19 [0.00, 0.48] on TRAIN (47 scored buys: the 14
"3 of 3" buys had no jackpot, the 3 "0 of 3" had two), 0.60 [0.46, 0.73] on Oct 2-8, 0.74 [0.64, 0.83] on Oct 9-14.
C's strength is one week's. Its registered design is untouched by this (the owner's decision; C reads on data after
Nov 7 only); this is prior information for reading it.

## 5. What it means

- A predictor chosen honestly on one period and frozen does not survive the next: 0 survivors in three walk-forwards
  over 33-45 features and two models each. The jackpots look like a lottery at the buy, as Ideas #201, #219, #249 and
  TAILS found; this is the first time it was tested walk-forward on the bot's own buys rather than in sample.
- The crowd's direction is not fixed. Late September favoured concentrated, bot-like tapes; mid-October favoured broad
  ones. The two regimes cancel in a pooled model. If a crowd signal is ever used, it would have to be re-estimated
  on a rolling window, which the certification's frozen-policy design does not allow, and which 34 jackpots a week
  cannot estimate (a +-5 point jackpot-rate gap needs ~500 buys a side).
- Sizing stays flat (TAILS): no predicted group is reliably better, and the "better" group was the worse one in two
  of three out-of-sample reads.

## 6. Caveats

- The choosing week (Sept 25 - Oct 1) has 162 buys and 18 jackpots: any screen on it is weak, which is the honest
  size of what the bot had before F. Walk-forwards 2 and 3 (618 and 780 buys to choose on) answer that and still
  pick nothing that survives.
- F has been read many times; the H2-strong features are the ones earlier screens noticed. Only the pre-fixed
  survival criterion is clean here; the model tables are descriptive.
- One export, one bot, three weeks. Day clustering is handled by the within-day permutation for the models, not for
  the single-feature intervals (buys resampled), which are therefore a little too narrow.
- The night buys are in (the bot skips them since Oct 14); they are 20% of the buys and 48% of the choosing week's.
  Daytime only, the flip table reads the same way, if anything more so: tape_buyers > 140 in Sept 25 - Oct 1 (85
  buys) 4.9% vs 15.9% (-11.0 [-22.4, -1.4]), Oct 2-8 +1.2 [-3.0, +5.6], Oct 9-14 +7.7 [+3.9, +11.6].

## 7. Blinding

Only research/shadow_oct16.csv (triggers to Oct 16) was read, as allowed; no journal, export, verdict file or data on
or after Oct 17 was opened; no registered test's data or verdict was computed. Nothing to log in EXPOSURE_LOG.md.
