# r2-stack: the best combination of round 1's surviving filters (filter round 2, Ideas #405)

All 48 days (Aug 10 - Oct 6 2026) are research data here (`QLAB_HOLDOUT_FROM=2099-12-31`). Everything is scored by
the AMENDED BAR of `research/quant/FILTER_ROUND2.md`: the **lift** (kept buys' mean minus all eligible buys' mean,
points a buy), stitched over the 8 fold weeks (Aug 17 - Oct 5, 2,446 buys), each fold chosen on its earlier weeks
only. 82 variants were scored, so the null bar is p < 0.05 / 82 = 0.0006.

**Every variant here is "not feature-level out of sample".** All six components are round 1's survivors, and they
were picked as survivors on Sep 14 - Oct 6, which is folds 5-8 here.

## The answer in plain words

1. **Nothing clears the bar.** The closest is "QF|TQ": skip a buy when the last minute before the bot's look was
   quiet or a frenzy, or nobody sold in the last 5 s. It fails on F and it faded at the end of the data.
2. **By the walk-forward's numbers, QF|TQ almost passes:**
   - lift +4.84 points a buy on `ret` and +4.84 on `ret_look`, both intervals above zero;
   - positive in 7 of 8 folds;
   - keeps 52% of the buys;
   - beats the random-skip null at p ≈ 0.0006 against a bar of 0.0006, so right at the edge.
   - The kept buys still make only **+0.80% a buy** (+0.55% at the bot's look) and **-3.4% without the top 1%**. That is
     far from the +3% target.
3. **Why it still fails:**
   - **F says the opposite.** r2-live scored it on F's own live buys (Sep 25 - Oct 6): quiet/frenzy has a lift of
     -10 / -17 points (rule / look buys). That fails bar item 4.
   - **It faded in the data's own last 9 days.** Its lift is +7.6 before Sep 25 and **-0.6 from Sep 25 to Oct 6**
     (90% -5.6 to +3.5). The stitched +4.8 is mostly Aug 17 - Sep 24.
   - Its last fold (Oct 5-6) is -13.9.
4. **Which survivors carry the gain:**
   - **quiet/frenzy (QF) carries almost all of it.** Alone, with its cuts re-chosen each fold, it lifts +3.8.
   - **no-sell-in-5-s (TQ) adds about +1 point on top.** That's 153 more skipped buys at -8.6% each.
   - **The farmer crowd (CF) is the only one that skips a different set of coins.** Its overlap with the others is
     about 6% (Jaccard), and it is negatively correlated with them. Alone it is worth only about +1 point, but it is
     positive in 8 of 8 folds. **It is the only survivor that holds late** (+0.9, 90% +0.0 to +1.9, on Sep 25 - Oct 6)
     **and agrees with F.**
   - Adding the farmer to QF pushes the lift to +6.5 to +8.3, but keeps only 31-40% of the buys, under the 50% floor.
5. **Which add nothing once the others are in:**
   - **The copy-trade shares (KS, SS)** overlap QF and each other (Jaccard 0.4 and 0.64). QF|KS +3.80 is no better
     than QF alone (+3.84). Both go the wrong way on F.
   - **The graduation model (ML)** overlaps QF most (Jaccard 0.52). QF|ML +3.04 is worse than QF alone. The buys
     only ML skips made +34% a buy: it skips jackpots.
6. **Combining harder didn't help.** Votes, a greedy OR, a logistic and a joint cut search all land at +3 to +4.5. That
   is no better than QF|TQ, and every one leans on QF.
   - The joint search of QF + TQ + CF cuts (OR3_joint, +3.48) did worse than the plain OR. It changed its mind every
     fold.
7. **The one F-consistent combination near the bar is TQ|CF** (round 1's cuts):
   - lift +4.06 on `ret` and +3.56 on `ret_look`, positive in 7 of 8 folds, keeps 59%;
   - it fails the null on `ret_look` (p 0.0011 against 0.0006);
   - its late lift is +0.2;
   - TQ agrees with F on graduation only, not on returns.

**How likely is any of it to hold live? Low.** The QF-led gain decayed in the data's last 9 days and goes the wrong
way on the bot's own live buys. The farmer crowd holds, but it's worth about 1 point a buy, half the bar. **No
`candidate.json` is delivered.** `freeze.py` can freeze QF|TQ if the lead wants it on record.

## 1. The survivors, rebuilt from their agents' own code (`build.py`, `repro.py`)

Each survivor's features come from its agent's own code (filter-ml's `fml_feats`, filter-tape's `tape_features`,
filter-crowd's `features`, copy-trade's `ct` record), run unchanged on all 48 days. Each agent's frozen rule, scored
on Aug 10 - Sep 13, reproduces the agent's own discovery line exactly:

| survivor (code) | the agent's discovery line | rebuilt here |
|---|---|---|
| QF quiet/frenzy (filter-ml `rule_quiet_frenzy`) | 949 trades, +2.07% (`ret_look` 933, +1.60%) | 949, +2.07% (933, +1.60%) |
| ML graduation model (filter-ml `ml_grad_skip10`) | 1392, +1.41% (1373, +1.24%) | 1392, +1.41% (1373, +1.24%) |
| TQ no sell in 5 s (filter-tape `tape_quiet_5s`) | 1123, +0.79% (1106, +0.52%) | 1123, +0.79% (1106, +0.52%) |
| CF farmer crowd (filter-crowd `crowd-farmer`) | 1289, -0.45% (1270, -0.77%) | 1289, -0.45% (1270, -0.77%) |
| KS known share (copy-trade `known_share_q25`) | 1398, -0.27%; wallet days 722, +0.54% | 1398, -0.27%; 722, +0.54% |
| SS smart share (copy-trade `smart_share_q50`) | 1209, -0.82%; wallet days 533, -0.43% | 1209, -0.82%; 533, -0.43% |

Notes on the rebuild:
- **The wallet files.** Copy-trade had 18 of the 29 discovery days. It is reproduced on those 18. The 48-day build
  uses every day, with wallet addresses hashed to 64 bits to fit in memory; on the 18-day run the hashed build equals
  the raw one on 871 of 871 buys.
- **Faster pool reads.** `slab.pools` reads only the pool files whose time range can hold the coins' swaps. It equals
  `qlab.pools` row for row (40 random graduates, 55,120 rows).
- **An independent check.** r2-audit rebuilt the tape features on its own and gets the same numbers: nsell_5 on 2,798
  of 2,798 buys, QF +4.82, TQ +2.38.

The base on all 48 days is 2,835 eligible buys at -3.69% a buy; on the 8 folds it is 2,446 buys at -4.05%.

## 2. How the walk-forward chooses (`stack.py`)

- **The folds.** Each is one ISO week, Aug 17 .. Oct 5. Training is every earlier week, but only buys closed before
  the fold starts: the training data is purged.
- **Two modes.**
  - *Tuned* (the headline): every survivor's cut is re-chosen on each fold's training weeks. QF is a 3x3 grid of
    training quantiles; TQ is nsell_5 < 1, 2 or 3; KS, SS, CF and ML each skip 10, 20, 30 or 40%. The pick is the best
    training lift on `ret` clipped at +200%, keeping at least 60% of training buys. Inside combinations, the earlier
    weeks' flags come from their own folds' choices, so they too are out of sample.
  - *Fixed* (`@fixed`): round 1's own cuts, as frozen. QF 30 / 0.70 and TQ were fitted on Aug 10 - Sep 6, so folds 1-3
    are in sample for them. KS/SS use copy-trade's rolling 3-day quantile, CF the 80th percentile of the fold's
    training buys, and ML a refit each fold skipping 10%.
- **ML is refitted each fold** (5 seeds, filter-ml's parameters). Its flag on earlier weeks always comes from those
  weeks' own folds.
- **Combinations:** the 15 pairs (OR); the OR of all six; a greedy OR (add a survivor while the training lift rises
  by 0.25 or more); votes (2+, 3+, or k chosen on training); and a small L2 logistic (filter-ml's LogitModel) over
  the survivors' features and flags.
  - The logistic predicts graduation (or ridge on clipped `ret`) and skips 20, 30 or 40%.
  - The same with the F-consistent survivors only (QF, TQ, CF, plus ML where it says so).
  - A joint cut search of QF + TQ + CF (OR3_joint).
- **The null:** `ret`, `ret_look` and graduation are shuffled among the same day's buys, and the whole procedure
  (every cut, subset, weight and model) is re-run. A variant whose procedure reads no outcome (round 1's fixed cuts,
  CF's quantile) gets the exact within-day permutation, 100,000 times (`perm.py`).

## 3. Overlap (`stack.py overlap`; tuned flags on the 2,446 fold buys; `cache/overlap_*.txt`)

| survivor | skips | skipped buys' mean | skipped graduated | lift alone (ret / look) | skipped by it alone | their mean |
|---|---|---|---|---|---|---|
| QF | 42% | -9.4% | 78% | +3.84 / +3.90 | 3.4% | -2.6% |
| TQ | 27% | -10.6% | 75% | +2.38 / +2.19 | 2.9% | -10.6% |
| KS | 28% | -10.0% | 80% | +2.35 / +1.98 | 0.5% | -0.3% |
| SS | 39% | -9.4% | 79% | +3.38 / +2.90 | 4.3% | -2.1% |
| CF | 26% | -6.6% | 85% | +0.89 / +0.75 | 15.6% | -3.5% |
| ML | 33% | -8.5% | 79% | +2.20 / +2.89 | 2.1% | **+33.7%** |

The base on these weeks: -4.05% a buy, 82.4% graduated.

Correlation of the skip flags (phi), with the Jaccard overlap of the skip sets in brackets:

| | QF | TQ | KS | SS | CF | ML |
|---|---|---|---|---|---|---|
| QF | | 0.43 (0.43) | 0.40 (0.42) | 0.29 (0.40) | **-0.32 (0.06)** | 0.51 (0.52) |
| TQ | | | 0.07 (0.20) | 0.01 (0.19) | -0.21 (0.06) | 0.28 (0.33) |
| KS | | | | 0.70 (0.64) | -0.35 (0.01) | 0.36 (0.38) |
| SS | | | | | -0.24 (0.08) | 0.30 (0.38) |
| CF | | | | | | -0.21 (0.08) |

Lift of each pair's OR (`ret`), with the kept share in brackets; the diagonal is the survivor alone:

| | QF | TQ | KS | SS | CF | ML |
|---|---|---|---|---|---|---|
| QF | +3.84 [58%] | **+4.84 [52%]** | +3.80 [51%] | +3.95 [42%] | +6.48 [36%] | +3.04 [51%] |
| TQ | | +2.38 [73%] | +4.24 [54%] | +5.72 [45%] | +3.92 [50%] | +3.82 [55%] |
| KS | | | +2.35 [72%] | +3.45 [59%] | +5.00 [46%] | +2.11 [56%] |
| SS | | | | +3.38 [61%] | +5.97 [40%] | +1.82 [48%] |
| CF | | | | | +0.89 [74%] | +3.12 [45%] |
| ML | | | | | | +2.20 [67%] |

The OR of all six lifts +7.35 but keeps 18%. Each survivor's marginal there, i.e. how much less the OR lifts without
it: QF +0.96, TQ +1.94, KS +0.10, SS +1.04, CF **+3.20**, ML **-3.20**. By the number of flags firing, the mean `ret`
is: 0 flags +3.3%, 1 flag -1.2%, 2 flags -3.1%, 3 flags +0.4%, 4 flags -17.6%, 5 flags -22.5%.

## 4. Every variant through the walk-forward (82; `cache/wf.log`, `cache/wf_results.json`)

- "numbers w/o null" means bar items 1-2 except the null: lift >= 2 and interval above 0 on both returns, 6/8 folds
  on both, kept >= 50%.
- "F direction" is r2-live's check on F's own buys (section 7). A combination fails if any of its components goes
  the wrong way.
- "lift Sep 25 - Oct 6" is the data's last 9 days (872 buys), each fold's own choice (`late.py`).

### Singles, round 1's own cuts

| variant | kept | lift ret (90%) | lift ret_look (90%) | folds + (ret/look) | kept mean ret / look | lift by fold (ret), Aug 17 .. Oct 5 | lift Sep 25 - Oct 6 | numbers w/o null | F direction |
|---|---|---|---|---|---|---|---|---|---|
| QF | 53% | +4.82 (+2.16 to +7.68) | +4.80 (+1.98 to +7.78) | 7/6 | +0.77 / +0.51 | +3.3 +4.6 +0.2 +5.4 +13.9 +13.4 +2.9 -14.3 | -0.09 | yes | fails (QF) |
| TQ | 73% | +2.38 (+0.44 to +4.21) | +2.19 (+0.35 to +3.85) | 6/6 | -1.67 / -2.10 | +3.1 +3.1 +1.5 +5.5 +12.2 +2.0 -0.6 -4.2 | -1.33 | yes | partial (TQ) |
| KS | 78% | +3.19 (+1.31 to +5.17) | +3.05 (+1.22 to +4.93) | 6/5 | -0.85 / -1.24 | +3.8 +1.3 -3.6 +9.3 +8.1 +9.3 +0.1 -3.9 | -0.24 | no | fails (KS) |
| SS | 49% | +3.60 (+0.77 to +6.70) | +3.14 (+0.57 to +5.85) | 6/6 | -0.45 / -1.15 | +1.7 +3.4 +1.5 -2.2 +1.9 +16.1 +1.4 -9.7 | +1.02 | no | fails (SS) |
| CF | 84% | +1.04 (+0.24 to +1.85) | +0.85 (+0.03 to +1.70) | 8/7 | -3.01 / -3.44 | +0.1 +2.9 +1.6 +2.3 +0.3 +0.3 +0.7 +2.5 | +0.93 | no | agrees |
| ML | 89% | +1.18 (-0.57 to +3.00) | +1.03 (-0.71 to +2.87) | 5/5 | -2.87 / -3.26 | -0.9 +3.5 +0.1 +1.9 +8.1 +3.7 -1.0 -7.7 | -2.02 | no | partial (ML) |

### Singles, cuts re-chosen each fold

| variant | kept | lift ret (90%) | lift ret_look (90%) | folds + (ret/look) | kept mean ret / look | lift by fold (ret), Aug 17 .. Oct 5 | lift Sep 25 - Oct 6 | numbers w/o null | F direction |
|---|---|---|---|---|---|---|---|---|---|
| QF_tuned | 58% | +3.84 (+1.20 to +6.58) | +3.90 (+1.12 to +6.72) | 7/6 | -0.21 / -0.39 | +0.5 +3.1 +0.2 +6.8 +13.9 +12.8 +1.8 -12.8 | -0.61 | yes | fails (QF) |
| TQ_tuned | 73% | +2.38 (+0.44 to +4.21) | +2.19 (+0.35 to +3.85) | 6/6 | -1.67 / -2.10 | +3.1 +3.1 +1.5 +5.5 +12.2 +2.0 -0.6 -4.2 | -1.33 | yes | partial (TQ) |
| KS_tuned | 72% | +2.35 (+0.37 to +4.58) | +1.98 (-0.03 to +4.17) | 6/6 | -1.69 / -2.31 | +0.5 +2.2 -4.3 +0.3 +6.6 +11.1 +2.3 -8.0 | +0.46 | no | fails (KS) |
| SS_tuned | 61% | +3.38 (+1.04 to +6.22) | +2.90 (+0.61 to +5.54) | 6/6 | -0.66 / -1.39 | +1.0 +3.3 -4.7 +10.3 +5.3 +15.8 +0.6 -5.6 | +0.75 | yes | fails (SS) |
| CF_tuned | 74% | +0.89 (-0.32 to +2.02) | +0.75 (-0.57 to +1.92) | 7/6 | -3.15 / -3.54 | +0.1 +2.1 +0.6 +2.6 -4.3 +0.3 +0.5 +2.5 | +1.38 | no | agrees |
| ML_tuned | 67% | +2.20 (+0.03 to +4.70) | +2.89 (+0.56 to +5.58) | 5/5 | -1.85 / -1.41 | -0.9 +0.1 +0.7 -1.2 +8.9 +12.4 +0.5 -7.5 | +0.61 | no | partial (ML) |

### Combinations, cuts re-chosen each fold (the headline) and on round 1's cuts

Every one of the 82 rows, with its fold-by-fold choice, is in `cache/wf.log`; `tables.py` prints the four full
tables. The rows that matter:

| variant | kept | lift ret (90%) | lift ret_look (90%) | folds + (ret/look) | kept mean ret / look | lift by fold (ret), Aug 17 .. Oct 5 | lift Sep 25 - Oct 6 | numbers w/o null | F direction |
|---|---|---|---|---|---|---|---|---|---|
| **QF\|TQ** | 52% | **+4.84 (+2.08 to +7.69)** | **+4.84 (+2.02 to +7.74)** | 7/7 | +0.80 / +0.55 | +3.1 +4.8 +1.2 +7.2 +15.1 +11.5 +2.8 -13.9 | **-0.57** | yes | fails (QF) |
| vote_k_F (QF, TQ, CF, ML; k = 2 in every fold) | 61% | +4.47 (+2.01 to +7.19) | +4.57 (+2.08 to +7.41) | 7/7 | +0.43 / +0.28 | +1.1 +3.7 +0.5 +7.7 +11.7 +14.9 +0.6 -7.8 | +0.97 | yes | fails (QF) |
| OR_greedy_F | 58% | +4.24 (+1.90 to +6.88) | +4.36 (+1.98 to +6.98) | 7/6 | +0.19 / +0.07 | +0.5 +3.1 +0.2 +7.2 +15.1 +12.8 +1.8 -7.5 | +0.58 | yes | fails (QF) |
| vote_k (all six) | 50% | +4.88 (+2.01 to +8.04) | +4.89 (+1.96 to +8.06) | 6/6 | +0.83 / +0.60 | +2.4 +6.6 -3.0 +10.4 +12.6 +12.3 +1.9 -12.1 | -0.34 | yes | fails (KS,QF,SS) |
| OR_greedy (all six) | 53% | +4.01 (+1.79 to +6.54) | +4.52 (+2.14 to +7.21) | 6/6 | -0.04 / +0.22 | +1.4 +3.0 -2.6 +6.3 +12.6 +11.9 +1.8 -5.6 | +1.05 | yes | fails |
| logit_ret_skip30 (all six) | 58% | +3.96 (+1.50 to +6.71) | +3.51 (+1.10 to +6.19) | 6/6 | -0.09 / -0.78 | +1.2 +2.7 -3.3 +2.7 +10.0 +13.0 +4.6 -8.6 | +1.85 | yes | fails |
| logit_grad_F_skip30 | 63% | +3.18 (+0.50 to +5.93) | +3.66 (+0.89 to +6.49) | 5/6 | -0.86 / -0.63 | +1.9 -0.2 -0.6 +7.2 +16.3 +9.4 +1.0 -6.7 | -0.38 | no | fails (QF) |
| OR3_joint (QF + TQ + CF cuts searched together) | 57% | +3.48 (+0.97 to +6.03) | +3.44 (+0.84 to +6.12) | 6/5 | -0.57 / -0.85 | -1.1 +3.1 +0.2 +8.7 +8.9 +11.9 +3.3 -12.8 | +0.56 | no | fails (QF) |
| QF\|CF | 36% | +6.48 (+2.84 to +10.43) | +6.33 (+2.78 to +10.22) | 7/7 | +2.43 / +2.04 | +0.4 +8.8 +5.0 +11.1 +13.5 +16.6 +2.6 -11.1 | +1.21 | no (kept) | fails (QF) |
| QF\|TQ\|CF | 31% | +8.21 (+4.26 to +12.23) | +7.92 (+4.18 to +11.86) | 7/7 | +4.16 / +3.63 | +3.3 +12.6 +8.8 +12.0 +16.4 +15.3 +3.8 -11.4 | +1.71 | no (kept) | fails (QF) |
| TQ\|CF | 50% | +3.92 (+1.15 to +6.69) | +3.45 (+0.89 to +5.96) | 7/6 | -0.13 / -0.84 | +2.9 +7.6 +3.4 +9.3 +12.1 +3.0 +0.0 -1.1 | +0.23 | no (kept 49.8%) | partial (TQ) |
| **TQ\|CF@fixed** | 59% | +4.06 (+1.58 to +6.54) | +3.56 (+1.10 to +5.94) | 7/7 | +0.01 / -0.73 | +2.9 +7.7 +3.7 +8.8 +14.3 +2.2 +0.9 -1.1 | +0.20 | yes | partial (TQ) |
| QF\|TQ@fixed | 49% | +5.24 (+2.51 to +8.07) | +5.17 (+2.33 to +8.19) | 7/7 | +1.20 / +0.88 | +3.9 +6.1 +0.9 +5.7 +15.2 +12.1 +3.2 -14.7 | -0.26 | no (kept) | fails (QF) |
| KS\|CF@fixed | 62% | +5.28 (+3.09 to +7.57) | +4.87 (+2.76 to +7.18) | 6/6 | +1.24 / +0.58 | +6.1 +5.4 -1.7 +12.7 +9.2 +10.9 +0.9 -1.4 | +0.85 | yes | fails (KS) |
| QF\|TQ\|CF@fixed | 36% | +8.30 (+4.76 to +11.80) | +7.83 (+4.33 to +11.26) | 7/7 | +4.25 / +3.54 | +5.1 +11.8 +5.4 +9.7 +18.9 +12.6 +5.1 -12.0 | +1.83 | no (kept) | fails (QF) |

**Stability** (does each fold pick the same thing?):
- **QF_tuned** settles on n_1m < ~21 or bshare_1m > ~0.70 from fold 3 on. The first two folds and the last differ:
  - Aug 17: < 10 / 0.707;
  - Aug 24: < 30 / 0.753;
  - Oct 5: < 12 / 0.743.
- **TQ_tuned** picks nsell_5 < 1 in all 8 folds.
- **CF_tuned** wanders between a 10% and a 40% skip.
- **ML_tuned** wanders between 10% and 40%.
- **vote_k_F** picks k = 2 in all 8 folds.
- **OR_greedy_F** picks QF, then QF+TQ (Sep 7, Sep 14), QF again, and ML alone in the last fold.
- **OR3_joint** turns TQ on in 1 fold of 8 and CF in 4, and its QF cuts drift.
- **The logistic's** largest weights: since_sell, bshare_1m, n_1m and the farm share, whose weight grows over the folds (+0.21 in the first, +0.59 to +0.65 in the last three).

## 5. The null: same-share random skips (`stack.py null`, `perm.py`)

| variant | lift ret / ret_look | null mean (sd) | null max | p ret | p ret_look | shuffles |
|---|---|---|---|---|---|---|
| **QF\|TQ** (cuts re-chosen) | +4.84 / +4.84 | +0.57 (1.21) | +5.96 | **0.00058** | **0.00050** | 12,000 (3 seeds) |
| QF_tuned | +3.84 / +3.90 | +0.42 (1.01) | +3.73 | 0.0005 | 0.0005 | 2,000 (0 hits; the floor) |
| TQ_tuned | +2.38 / +2.19 | +0.45 (0.83) | +2.71 | 0.006 | 0.013 | 2,000 |
| QF (round 1's cuts; exact) | +4.82 / +4.80 | +0.48 (1.30) | +6.45 | 0.00045 | 0.00023 | 100,000 |
| QF\|TQ@fixed (exact) | +5.24 / +5.17 | +0.58 (1.42) | +7.26 | 0.00054 | 0.00031 | 100,000 (but keeps 49%) |
| **TQ\|CF@fixed** (exact) | +4.06 / +3.56 | +0.34 (1.12) | +5.03 | **0.00029** | **0.0011** | 100,000 |
| CF (exact) | +1.04 / +0.85 | -0.15 (0.57) | +1.95 | 0.014 | 0.031 | 100,000 |

The bar is 0.05 / 82 = 0.00061. QF|TQ is right at it, by the three seeds' counts:
- `ret`: 0 hits of 2,000, 2 of 6,000 and 4 of 4,000;
- `ret_look`: 1, 3 and 1.

The null's mean is above 0, at +0.3 to +0.6. A within-day shuffle keeps each day's level, and these flags skip more
on bad days.

## 6. The checks that decide it

**Late decay (`late.py`; `cache/late.csv`).** Each variant's lift before Sep 25 against Sep 25 - Oct 6 (872 buys, base
-0.92%), with each fold's own choice:

| variant | lift, folds before Sep 25 | lift Sep 25 - Oct 6 (90%) | the same on ret_look |
|---|---|---|---|
| QF\|TQ | +7.55 | -0.57 (-5.60 to +3.53) | -0.67 |
| QF_tuned | +6.13 | -0.61 (-5.13 to +3.05) | -0.74 |
| TQ_tuned | +4.46 | -1.33 (-4.62 to +1.37) | -1.26 |
| ML (skip 10%) | +2.95 | -2.02 (-5.58 to +0.67) | -2.21 |
| KS | +5.12 | -0.24 (-1.52 to +1.04) | -0.31 |
| vote_k_F | +6.39 | +0.97 (-2.88 to +4.74) | +0.96 |
| TQ\|CF@fixed | +6.32 | +0.20 (-3.85 to +3.75) | +0.05 |
| **CF** | +0.86 | **+0.93 (+0.02 to +1.85)** | +0.76 |
| **CF_tuned** | -0.15 | **+1.38 (+0.15 to +2.67)** | +1.41 |
| QF\|CF (36% kept) | +9.66 | +1.21 (-4.43 to +6.25) | +1.14 |
| QF\|TQ\|CF (31% kept) | +12.33 | +1.71 (-4.64 to +7.16) | +1.75 |
| SS\|CF (35% kept; SS fails F) | +7.00 | +4.35 (-0.81 to +10.33) | +4.20 |

The farmer crowd holds late, alone or leading. But alone it is worth about +1 point, under the +2 bar. The
farmer-led combinations that beat +2 late keep 35-41% of buys, and their intervals cross zero. This agrees with
r2-live (QF -0.09, TQ -1.33, KS -0.24, ML -0.92, CF +1.18 on the same 872 buys).

**QF|TQ's other checks (`checks.py`, `night.py`).**
- **By half:** folds 1-4 (round 1's discovery weeks) +3.86, folds 5-8 (round 1's holdout weeks) +5.27.
- **Without jackpots:** lift on `ret` clipped at +100%: +3.92; with the top 1% of buys dropped: +4.07.
- **Graduation:** the skipped buys graduated 79% of the time, the kept ones 86%.
- **What TQ adds:** QF|TQ skips 153 buys that QF alone keeps, at -8.6% a buy (80% graduated), worse in 5 of 8
  folds.
- **The night buys**, which nobody chose anything on: 654 bought-but-not-eligible night buys in the fold weeks, each
  fold's own cuts:
  - kept 55%;
  - lift +3.10 (90% -0.04 to +6.68), +2.93 on `ret_look`;
  - positive in 7 of 8 folds.

## 7. Bar items 3 and 4 (from r2-live, `research/quant/round2/live/RESULTS.md`)

**Item 3: live.** Nothing the bot records today is the last minute's trades at the look.
- **QF:** needs one 100-trade page at the look (about 10 credits). Its "quiet" half is exact on that page, and its
  frenzy half agrees on 96% of decisions. At about 556 looks a day that is ~0.17M credits a month.
- **TQ:** needs a read under ~2 s old. The CurveFeed's "no falling slot in 5 s" agrees on 96% (lift +2.24).
- **CF:** the bot's own `farm_share` uses a different definition (late buyers in its store; parity r 0.69).

**Item 4: direction on F.** r2-live scored my feature table on F's own buys of Sep 25 - Oct 6 (197 rule buys, 124
look buys):

| survivor | lift on F, rule / look buys | verdict |
|---|---|---|
| QF | -10.4 / -16.9 | **wrong way** |
| SS | -8.2 / -13.8 | **wrong way** |
| KS | -0.7 / -2.8 | wrong way, not significant; F's own crowd_known low 25% gives -4.0 / -5.5 |
| TQ | -5.0 / -9.3 on returns, +4.4 / +7.3 on graduation | **graduation only** |
| CF | +1.75 / +3.84 | **agrees**; F's farm_share top 20% gives +2.1 / +5.5 |
| ML | -8.3 / -11.4 on returns, +1.2 / +2.1 on graduation | neutral |

## 8. The bar, for the leading variants

| | QF\|TQ (cuts re-chosen) | TQ\|CF@fixed | CF alone |
|---|---|---|---|
| lift >= +2 on ret and ret_look | yes: +4.84 / +4.84 | yes: +4.06 / +3.56 | **no**: +1.04 / +0.85 |
| 90% interval above 0, both | yes: +2.08 / +2.02 | yes: +1.58 / +1.10 | yes: +0.24 / +0.03 |
| beats the random skip at p < 0.0006 | at the edge: 0.00058 / 0.00050 | **no** on ret_look: 0.00029 / 0.0011 | no: 0.014 |
| positive in 6+ of 8 folds, both | yes: 7 / 7 | yes: 7 / 7 | yes: 8 / 7 |
| kept >= 50% | yes: 52% | yes: 59% | yes: 84% |
| kept buys' own mean (ret / look) | +0.80% / +0.55% | +0.01% / -0.73% | -3.01% / -3.44% |
| live (item 3) | yes, with a new read at the look | yes, with a new read; CF's definition differs live | as before |
| F's direction (item 4) | **no** (QF the wrong way) | partial (TQ on graduation only) | **yes** |
| Sep 25 - Oct 6 | -0.57 | +0.20 | +0.93 |
| feature-level out of sample | no | no | no |
| **verdict** | **fails** | **fails** | **fails** (too small) |

## Variants, files, blinding

**Variants: 82.**
- 6 singles on round 1's cuts and 6 with cuts re-chosen each fold.
- 35 combinations, each in both modes (70). OR3_joint picks its own cuts, so its two runs are the same: 81 distinct.
- Not counted as variants, because they choose nothing: the reproduction checks, the overlap tables, the nulls, and
  the late, night and robustness reads.
- An early test run scored a subset of the same variants while the crowd and copy-trade features were still
  missing. Same variants, incomplete data.
- The F-only variants and OR3_joint were added after r2-live's note and after the overlap read. That was before
  their own scores were seen, but after the others'.

**Files (this folder):**
- `slab.py`: qlab on 48 days, plus the fast pools reader and its equality check;
- `build.py`: the survivors' features from their own code;
- `repro.py`: the discovery reproductions;
- `stack.py`: the table, the walk-forward, the 82 variants, the null and the overlap;
- `perm.py`: exact permutation nulls;
- `late.py`, `checks.py`, `night.py`: the reads in section 6;
- `tables.py`: the tables;
- `freeze.py`: freezes QF|TQ on all 48 days by the walk-forward's recipe (it chose n_1m < 12, bshare_1m > 0.75, nsell_5 < 1). Its candidate.json was deleted, since nothing cleared.
- `cache/` (ignored by git) holds the feature tables, `wf.log`, `wf_results.json`, `wf_keeps.parquet`, the null files,
  `late.csv` and `tables.md`.

**Blinding.**
- Every day scored is Aug 10 - Oct 6, before the blind.
- F's numbers above are r2-live's, from already-read F (`research/shadow_oct16.csv`, Sep 25 - Oct 16). This lane
  opened only that file's column names.
- No bot result after Oct 17 was read, and nothing goes in `research/EXPOSURE_LOG.md`.
- No `.env` or secret was read.
