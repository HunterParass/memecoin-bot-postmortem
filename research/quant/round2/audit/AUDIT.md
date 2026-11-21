# Filter round 2's red team (r2-audit), Nov 21

What this is: the three round-2 agents' code (r2-stack, r2-nevergrad, r2-live) read for leaks, their claims re-run with
my own code (this folder), and the bar re-checked. All 48 days are research data here (QLAB_HOLDOUT_FROM=2099-12-31);
nothing after Oct 6 is in the data and nothing of the bot's after Oct 17 was read. F (research/shadow_oct16.csv) runs
Sep 25 21:40 - Oct 16 22:18 (its time column only, checked). The newest section is at the end; the ranked table is
current.

## Verdicts (the amended bar, FILTER_ROUND2.md)

| candidate | my re-run (lift ret / ret_look, folds, kept, kept mean) | shuffle null | verdict |
|---|---|---|---|
| r2-nevergrad **A** (sudden-death logistic, w_ + x_, skip top 30%) | +4.80 / +4.68, 7/8, 70%, +0.75% (on my fixed registry +5.46 / +5.28); look universe +4.16 | theirs 0 of 4,000 (p 0.00025); mine 0 of 200, z ~4.2; look universe z 3.9 | **Clears the walk-forward lines**, independently reproduced, no leak that carries it. Item 3 only on a paid RPC plan (full wallet record), item 4 the right sign on F but n.s. Thin where it counts: before Sep 14 +2.41 (90% -0.02 to +4.55; null p ~0.04), most of the lift from the two worst weeks; kept buys +0.78%, far from +3%. A forward paper test is the proof; expect +1 to +3. |
| r2-nevergrad **B** (A or farmer-held top fifth) | +6.47 / +6.19, 8/8, 57%, +2.43%; look universe +5.76 | theirs 0 of 4,000; mine not finished (stopped for CPU) | **Clears the numbers, but not feature-level out of sample** (the farmer half is round 1's survivor: the bar's item 4 label), so only the forward test decides it. Its farmer facts are clean (rebuilt from raw pools). |
| r2-nevergrad **(e)** (x_ only, the registry from each look's last 300 trades: the free plan) | theirs table +4.04 / +4.16, 6/8, 66%, ~0%; with both fixes (A4, A15) +4.27 / +4.32, 6/8; look universe +4.28 | theirs p 0.00050 / 0.00067 against 0.000495 for 101 variants; mine 0 of 500, z 3.46 / 3.52; fixed 0 of 400, z 3.87 / 3.97 | **Misses by a hair, so can't tell.** The empirical null p is on the line and the folds are exactly 6/8 (Aug 31 -5, Sep 28 -1); the kept buys make ~0%. The fixes don't hurt it. A reasonable forward-test version of A, not a pass. |
| r2-stack **QF\|TQ** (tuned cuts) | +4.84 / +4.84, 7/8, 51.9%, +0.80% | mine 10,000: p 0.0005 / 0.0004 against 0.0006 for 82 variants | **Doesn't clear**: r2-live finds it goes the wrong way on F (item 4); not feature-level out of sample; faded after Sep 25; kept share on the bot's look-time features 49.6%. r2-stack agrees. |

## Ranked findings (how much each could inflate a claim)

| # | finding | where | inflates by | status |
|---|---|---|---|---|
| 1 | The first bar (paired gain, skip = 0) was cleared by a coin flip: the base loses -3.69% a buy, so any skip "gains"; 14-28% of random skips cleared it (A1) | FILTER_ROUND2.md:41-44 (first version) | ~half of any paired gain (+1.9 points at 50% kept) | **fixed** by the lead before any candidate (the amended bar: lift with a same-share shuffle null) |
| 2 | The wallet registry puts rows on record before the wallet traded the coin: rows from a later trigger day take the FIRST trigger's R; 28,943 rows on 583 coins, a median 2.7 days early; 84% of eligible decisions touched (A15) | ng_registry.py:46-49, ng_reg2.py:55-60, ng_tape.py:63-76 | measured: none (fixed, A is 0.13 points higher and (e) 0.23 higher) | open: fix R per day file (fix_reg.py shows how) |
| 3 | Round 1's survivors were chosen on all 8 folds (fitted on Aug 10 - Sep 6, kept for Sep 14 - Oct 6): quiet/frenzy alone "clears" the lift lines (+4.82) without any round-2 work (A2) | every survivor-based candidate (r2-stack all; B's farmer half) | up to the whole lift of a survivor; A without its survivor-like features loses nothing (+4.90 to +5.01) | labelled by the amended bar's item 4 |
| 4 | The eligible set is chosen by the book after the look; on the bot's own look universe A loses 0.6 points, and on the non-eligible look-buys alone it is +2.5, n.s. (A13) | qlab coins()['eligible'] | ~0.6 points on A, ~0.7 on B | reported beside the eligible numbers |
| 5 | Forking paths: r2-nevergrad's target, v2 features and B came after looks at all 48 days (ng_uni.py, the fast/slow univariate screen, the ng_mech.py hindsight study); the null can't see those choices. A sits at the 92nd percentile of its 83-variant family (median +3.65) | nevergrad | ~+1 point over the family | caveat, stated by the agent itself |
| 6 | Concentration: A's lift is +2.41 before Sep 14 (null p ~0.04) and +6.96 after; without the Sep 14 and Sep 21 weeks +2.39. QF\|TQ the same (+2.01) | both | the headline is mostly two bad weeks | caveat |
| 7 | Fragility: one tie-sensitive feature (x_overlap_top5_dead) moves A from +4.80 to +5.33 and one fold by 10 points (A16) | ng_feats.py / ng_x2.py lookup | +-0.5 stitched, +-10 a fold | caveat |
| 8 | r2-stack's fixed round-1 cuts are in sample for folds 1-3 (QF: +1.1 points) (A6, A9) | stack.py:214-223 | +1.1 on QF | fixed: the tuned mode is the headline |
| 9 | qlab's look is keyed by the mint across days: 3 eligible buys carry a later trigger's look; 127 of (e)'s 6,964 registry coins take a later look's time and verdict (A4, A14) | qlab.py:257-263 | tiny | open: key looks by (mint, day) |
| 10 | w_stale encodes the wallets table's 1-h edge: a data artifact, not live; 3.6% of buys (A11) | ng_feats.py:351 | none (A without it +4.75) | caveat for the live build |
| 11 | A wide screen finds +2.2 to +2.7 by chance (my one-feature screen on 134 features: null p95 +2.24, max +2.71): +2 points alone is near chance (A7) | the bar | - | informational |
| 12 | r2-stack's 2,000-shuffle null can't resolve p at 0.0006; 10,000 give 0.0005 / 0.0004 (A10) | stack.py null | - | informational |
| 13 | No purge at the fold edge in r2-nevergrad's walk-forward (a Sunday-night label lands inside the test week) | ng_wf.py:37-48 | tiny (their 6 h purge +4.72; mine purged) | minor |

Nothing found turns a loser into a winner. Every feature I rebuilt from qlab matched exactly: tape (4 features on
2,798 of 2,798 buys), wallets (5 on 25 of 25), cross-coin (3 on 24 of 24, and 34 of 35 columns on every row from my
own registry), farmers (20 of 20; 4 coins' facts from raw pools), the (e) tape registry (10 of 11).

## Round 1 (16:07-16:20): the bar itself, before any candidate

### A1. The first bar could be cleared by a coin flip (FILTER_ROUND2.md:41-44, the first version)

The base loses -3.69% a buy over the 48 days (-4.05% on the 8 folds), so a skipped buy that counts 0 "gains" its loss
whatever chose it. `random_skip.py`: keep each eligible buy with probability p, at random, and score it exactly as the
first bar says (paired, skip = 0, ret and ret_look, 8 folds, days resampled), 200 draws a p:

| keep p | mean paired gain | 5-95% of draws | clears on ret | clears on ret and ret_look |
|---|---|---|---|---|
| 0.50 | +1.92 | +0.83 to +3.14 | 18% | 14% |
| 0.52 | +1.87 | +0.83 to +3.11 | 30% | 28% |
| 0.55 | +1.74 | +0.58 to +2.95 | 30% | 24% |
| 0.60 | +1.58 | +0.51 to +2.82 | 25% | 23% |
| 0.70 | +1.17 | +0.09 to +2.22 | 10% | 8% |

Six of the 8 folds have a losing base, so "positive in 6 of 8" also comes from the base. **Inflation:** about half of
any paired gain (+1.9 points at 50% kept). Sent to the lead at once; **fixed** before any candidate: the AMENDED BAR
(f841d62) scores the lift (kept mean minus all buys' mean) with a same-share shuffle null re-running the selection.
`nulls.py` has both views: `excess()` (the paired gain less a same-share random skip, within each day) and `lift()`
(the amended bar, with a fixed-keep within-day shuffle p as a lower bound on the selection null's p).

### A2. Round 1's survivors already "clear" the 8 folds (feature choice made on all 8 weeks)

Round 1's frozen rules on the 8 folds, my own features (`feats.py`: curve trades with ts <= decision_ts - 1), no
refit (`nulls.py`, cache/round1_nulls.txt):

| rule (round 1's frozen cuts) | kept | lift ret (90%) | folds + | lift ret_look | paired gain (old bar) | of which a random skip |
|---|---|---|---|---|---|---|
| quiet/frenzy (n60 < 30 or buy share > 0.70: skip) | 52.7% | +4.82 (+2.16 to +7.68) | 7/8 | +4.80, 6/8 | +4.45 | +2.21 |
| tape_quiet_5s (no sell in 5 s: skip) | 73.2% | +2.38 (+0.44 to +4.21) | 6/8 | +2.19, 6/8 | +2.83 | +1.40 |
| tape_quiet_10s | 83.4% | +1.45 (-0.16 to +2.89) | 6/8 | +1.30 | +1.88 | +0.88 |

quiet/frenzy's cuts were fitted on Aug 10 - Sep 6 (folds 1-3 in sample) and it was kept as a survivor for its Sep 14 -
Oct 6 holdout (folds 5-8). So it passes the amended bar's numbers on its own, without any round-2 work, and none of
it is out of sample at the feature level. **Inflation:** a round-2 candidate whose features include quiet/frenzy
inherits up to ~+4.8 points of lift picked on the folds it is scored on. **Fix (adopted by the lead):** such a
candidate is labelled "not feature-level out of sample"; it is judged on what it adds over quiet/frenzy alone and by
the forward paper test.

Its last fold (Oct 5-6, 2 days, 180 buys) goes the other way: -14.3 points.

### A3. What a plain screen finds by chance (`screen.py`)

A reference selection procedure: per fold, every feature x both directions x skip 10-50% at the training quantile,
the best training lift picked, applied to the week. On my 8 tape features: stitched lift +1.09 (ret_look +0.46),
kept 56.6%. With ret and ret_look shuffled within each day and the screen re-run (40 shuffles): null mean +0.02,
p95 +1.48, max +2.92; 27.5% of shuffles reach +1.09. A one-feature screen on 8 features finds up to ~+3 points by
chance; a wider screen finds more.

### A4. qlab: the bot's look is keyed by the mint across days (qlab.py:257-263)

`looks[r["mint"]] = r["look"]` over every day file, so a coin that triggered on several days carries its LAST
trigger's look. 3 eligible buys have a look_ts 2-13 days after their entry (CGyTRP... Aug 17, CFyLWG... Aug 27,
EbALE... Oct 4), and 6 eligible buys carry a look that says "never reached 85%" or "graduated during the wait".
decision_ts takes the earlier entry - 2 s, so no feature sees the future through it; their ret_look is priced at
the wrong look (within 0.5 points of ret). **Inflation:** none measurable. **Fix:** key looks by (mint, day). A
feature built from `look` itself (the verdict) would be a leak: it is known only at the end of the wait.

### A5. Data facts every check below uses

- 2,835 eligible buys on 48 days, no duplicated (mint, day) or mint; 2,446 in the 8 folds (Aug 10-16 is training only).
- ret_look is missing on 40 buys (all weeks): dropped from both sides of a ret_look line.
- Fold sizes: 433 / 396 / 198 (4 days) / 131 (5 days) / 191 / 448 / 469 / 180 (2 days). Base mean a fold: -2.4,
  -2.4, -5.2, +7.2, -14.9, -12.2, -1.7, +7.3.

## Round 2 (16:20-16:30): the agents' code as first written

### A6. quiet/frenzy's fixed cuts against cuts re-chosen each fold (`qf_refit.py`)

My grid (n60 cut 10-60, buy share cut 0.60-0.80, best training lift with at most 50% skipped, the weeks before
each fold only) picks (30, 0.70) in 6 of 8 folds, (10, 0.70) for Aug 17 and (30, 0.65) for Sep 14:

| quiet/frenzy | kept | lift ret (90%) | folds + | lift ret_look | folds 1-4 (round 1's discovery) | folds 5-8 (round 1's holdout) |
|---|---|---|---|---|---|---|
| round 1's fixed cuts | 52.7% | +4.82 (+2.16 to +7.68) | 7/8 | +4.80 | +3.45 | +5.71 |
| cuts re-fit each fold | 53.4% | +3.71 (+1.14 to +6.36) | 7/8 | +3.89 | +2.33 | +4.53 |

**Inflation of the fixed cuts:** +1.1 points of lift (the Aug 17 and Sep 14 folds). The rule's form (two conditions
on these two features) still comes from round 1, so even the re-fit line is not feature-level out of sample (A2).

### A7. The screen null on r2-nevergrad's 134 features (`screen.py`, cache/screen_ng.txt)

The same one-feature screen on their feature table (t_, w_, x_ columns, eligible buys): stitched lift +2.48
(ret_look +2.09), kept 46.2%. With ret/ret_look shuffled within days and the screen re-run 40 times: null mean
+0.08, p95 +2.24, max +2.71; 5% of shuffles reach +2.48. **A plain screen of ~130 features reaches the +2 bar about
1 time in 10 by chance**: the shuffle null re-running the whole selection is the test that matters, the +2 points
alone is not.

### A8. r2-nevergrad's code as read (ng_registry.py, ng_feats.py, ng_wf.py, ng_models.py, ng_batch1.py)

- Tape features: trades with ts <= D - 1 (ng_feats.py:39), D = qlab's decision_ts for every eligible buy (checked:
  equal on 2,835 of 2,835). t_n_60, t_bshare_60, t_nsell_5, t_nsell_10 equal mine on every buy.
- The registry (ng_registry.py:46-49): a wallet's row on coin Y counts from R = g (graduated) or t60 + 4 h, strictly
  before D - 1, within 7 days, never the coin itself (ng_feats.py:125). Rebuilt (`ng_xcheck.py`): 3 coins' rows
  match raw qlab.wallets exactly; x_known_b, x_heavy_b, x_dead_b match my own lookup on 24 of 24 random buys. The
  pnl marks a holding at G at graduation and 0 for a non-graduate: known at R. Clean.
- The walk-forward (ng_wf.py:37-48) trains on all rows of earlier weeks; the score (ng_wf.py:59-84) is the amended
  bar's lift, its day bootstrap the ratio of resampled sums (same as mine); the null (ng_wf.py:95-123) shuffles
  ret, ret_look and the never-graduated label within each day and re-runs the procedure, p = (hits + 1)/(n + 1).
  As written it matches the protocol.
- **Watch item:** ng_uni.py ranks every feature by its never-graduate AUC on ALL 48 days (out_univariate.csv) and
  rank_proc takes "signs fixed beforehand" (ng_models.py:71). A feature list or sign taken from that file into a
  walk-forward is chosen on all 8 folds. auto_rank_proc (ng_models.py:92) does the same choice inside the fold:
  clean.
- Minor: no purge at the fold edge (a Sunday-night buy's label lands on Monday, inside the test week). Tiny.

### A9. r2-stack's code as read (slab.py, build.py, stack.py)

- Features come from each round-1 agent's own code run on all 48 days (build.py); tape features equal mine
  (nsell_5 / nsell_10 on 2,798 of 2,798).
- slab.pools reads the pool files whose ts range meets [g - 1 h, g + 900 s + 1 h] of the asked coins, from g:
  a file choice only, the rows are qlab's (checked equal by their check_pools). Not a leak.
- The walk-forward: train = earlier weeks whose trades closed before the fold starts (stack.py:117-119, purged);
  ML refit per fold (stack.py:236-262), its flag on earlier weeks from their own folds (nested, out of sample);
  CF's cut the 80th percentile of training buys (no outcome); KS/SS copy-trade's causal rolling cut.
- **Finding:** QF and TQ use round 1's fixed cuts in every fold (stack.py:214-223), and the OR / vote / greedy /
  logit variants all build on those flags (stack.py:285-292, 436-437). QF's cuts were fitted on Aug 10 - Sep 6, so
  folds 1-3 are in sample for them (A6: +1.1 points). The `*_tuned` variants re-choose them per fold. stack's null
  (stack.py:549-587) re-runs the procedure on shuffled outcomes, but a fixed flag has no outcome in it to shuffle,
  so for a QF-based variant the null tests only the parts chosen in round 2; round 1's choice of QF (and its cuts)
  stays outside it. **Fix:** score the tuned forms (cuts re-fit per fold) as the headline, and report every variant
  as "not feature-level out of sample" (the amended bar's item 4).

## Round 3 (16:30-17:25): the candidates re-run

### A10. r2-stack's QF|TQ (tuned), re-run (`stack_rerun.py`, cache/stack_rerun*.txt)

My code on my features (n60, buy60, nsell5 at decision_ts; equal to theirs on every buy): QF's two cuts from a
3x3 grid of training quantiles and TQ's k from {1, 2, 3}, each picked alone by the training lift on ret clipped at
+200% with 60%+ kept, on earlier weeks closed before the fold starts; then OR-ed. Same cuts as theirs in every fold.

| | kept | lift (90%) | folds + | kept mean |
|---|---|---|---|---|
| ret | 51.9% | **+4.84** (+2.08 to +7.69) | 7/8 | +0.80% |
| ret_look | 51.6% | **+4.84** (+2.02 to +7.74) | 7/8 | +0.55% |

- Shuffle null, the whole tuned procedure re-run on outcomes shuffled within each day, **10,000 shuffles**: mean
  +0.54 (sd 1.20, p99.9 +4.35, max +5.62); empirical p 0.0005 on ret, 0.0004 on ret_look, 0.0003 for both at once,
  against 0.05/82 = 0.0006. Their 2,000-shuffle p (0.0005 / 0.0010) can't resolve the bar; with 10,000 it passes
  on both columns, by a hair. One more variant of the same family (0.05/124 = 0.0004) and it fails.
- Robustness: without the top 1% +4.07; ret clipped at +100% +3.92; folds 1-4 +3.86 (61% kept), folds 5-8 +5.27
  (**43% kept**); without the Sep 14 and Sep 21 weeks +2.01; with the features read at the bot's own look_ts (not
  decision_ts) and scored on ret_look +4.72 but **49.6% kept** (under the 50% floor).
- Not feature-level out of sample (A2), and r2-live finds it goes the wrong way on F (stack's RESULTS item 3):
  **does not clear** (item 4), as r2-stack itself concludes.

### A11. r2-nevergrad's candidate A (sudden-death logistic, skip top 30%), re-run (`ng_logit.py`, `ng_fast.py`)

Code read (the lead's questions):
1. **Refit per fold on earlier weeks only, the cut there too:** yes. ng_candidate.py:21-29 fits the medians, IQRs
   and the logistic on the weeks before the fold and sets the cut at the 70th percentile of those weeks' eligible
   scores; ng_null.py:39-62 refits all of it on every shuffle. The 30% share was picked among 20/30% (batch 3),
   counted.
2. **Features at or before decision_ts:** wallet and tape features read ts <= D - 1 (ng_feats.py:39, :197); my
   rebuild of w_buyers / w_holders / w_top1 / w_top10 / w_whale_n from raw qlab.wallets matches on 25 of 25
   random buys; x_known_b / x_heavy_b / x_dead_b on 24 of 24 (`ng_xcheck.py`); farm facts count from g + 330 s
   and f_farm_held matches on 20 of 20 (`ng_farmcheck.py`). **The data edge:** the wallets window starts at the
   coin's creation (0 s on every buy checked) and ends at t60 + 1 h. `w_stale` (ng_feats.py:351) is exactly the
   time past that end: not a future leak (D and t60 are known), but a train/live mismatch (live data isn't
   truncated). It touches 3.6% of buys (A keeps 95% of them); A without w_stale: +4.75 / +4.63. No other feature
   sees the edge.
3. **The future only as the target:** px_300 / fast come from labels.parquet and only w_/x_ columns enter the
   model (ng_wf.feature_cols). My own px_300 equals theirs on 7,032 of 7,032 rows. Training rows are not purged at
   the fold edge; their 6 h purge gives +4.72, mine (outcome known before the fold starts) the line below.

My re-run (my labels, purged training, my Newton logistic checked against sklearn: 100% equal skip flags), training
on the standard-curve looks as theirs (ng_models.py:17):

| A, re-run | kept | lift (90%) | folds + | kept mean |
|---|---|---|---|---|
| ret | 70.3% | **+4.80** (+2.77 to +7.18) | 7/8 | +0.75% |
| ret_look | 70.3% | **+4.68** (+2.67 to +6.90) | 7/8 | +0.39% |
| without x_smart_* (round 1's smart share), ret / look | 70.3% | +5.01 / +4.87 | 7/8 | |
| without all 11 record-share features (smart, known, heavy, logn and top-10 versions) | 70.2% | +4.90 / +4.70 | 7/8 | |
| without w_stale | 70.1% | +4.75 / +4.63 | 7/8 | |
| scored on folds 1-4 only (before Sep 14) | 74.7% | +2.41 (-0.02 to +4.55) / +2.22 (-0.12 to +4.38) | 3/4 | |
| folds 5-8 only | 66.3% | +6.96 (+3.86 to +11.01) | 4/4 | |
| without the Sep 14 and Sep 21 weeks | 75.5% | +2.39 (+0.69 to +4.01) | 5/6 | |

(Training on all 7,123 looks, Mayhem curves included, gives +4.29 / +4.13, 8/8: the population choice moves it by
half a point.) Their lines: +4.83 / +4.70, 7/8, 70%, kept mean +0.78. **Reproduced.**

### A12. r2-nevergrad's candidate B (A or farmer-held top fifth)

My A OR f_farm_held above the 80th percentile of each fold's training buys: **+6.47** (+4.06 to +9.20) / +6.19
(+3.92 to +8.72), 8/8 folds, 56.9% kept, kept mean +2.43% / +1.90%. Theirs +6.49 / +6.20 / 57% / +2.44. The farmer
rule alone: +0.73 (-0.28 to +1.71). **Reproduced.** The farmer half is round 1's crowd-farmer survivor: not
feature-level out of sample.

### A11b. A's shuffle nulls in my code (cache/ng_cand_null*.txt; the machine was at load 15-22, so they were cut short)

- 8 folds, the whole fit re-run on outcomes shuffled within day x kind: after 200 shuffles, mean +0.42, p95
  +2.15, none reach +4.80 (sd about 1.05, z about 4.2). Consistent with their 4,000 (0 reach it; max +3.97).
- Folds 1-4 alone (before Sep 14), the same refit: after 550 shuffles, mean +0.02, p95 +2.19. A's +2.41 there sits
  at about p 0.04: **before round 1's holdout weeks, A is not distinguishable from chance at the variant-adjusted
  level.**
- The family: their 83 batch variants have a median lift of +3.65 (p75 +4.08, max +5.28); A is at the 92nd
  percentile. "Some filter on who holds the coin helps" is the robust finding; A's own +4.8 carries about +1 point
  of selection on top of the family.

### A13. A and B on the bot's own look universe (the lead's request after x-audit; `lookuni_A.py`)

The eligible set is chosen by the shadow book after the look (its candle entry must fire; the race cut drops fast
graduates). x-audit's look universe (every daytime look-buy passing the scanner's checks, priced at the look's own
fill with x-audit's hybrid exit; read only): 4,202 coins, 3,968 priced, 3,420 in the 8 folds. The same A fit, the
fold week's look-universe coins as test rows:

| | kept | lift (90%) | folds + | kept mean (all) |
|---|---|---|---|---|
| A, look universe | 69.6% | **+4.16** (+2.46 to +6.21) | 7/8 | +1.28% (-2.87%) |
| A, its eligible part (same pricing) | 70.1% | +4.85 (+2.69 to +7.22) | 7/8 | |
| A, the 1,025 non-eligible look-buys | 68.4% | +2.53 (-0.54 to +5.62) | 5/8 | |
| B, look universe | 54.8% | **+5.76** (+3.44 to +8.17) | 8/8 | +2.89% |
| B, the non-eligible look-buys | 50.5% | +3.67 (-0.96 to +8.23) | 7/8 | |

**Inflation of the eligible-set choice:** about 0.6 points on A; on the coins the book dropped, A is half as strong.

### A14. r2-nevergrad's free-plan version (e) (x_ only; the registry from the last 300 trades before each look)

- Code (ng_tape.py:41-59): the registry rows hold only trades with ts <= look_ts - 1 of coins whose look said
  "bought" (the verdict is known at the look, before the row's R), the coin's own list only trades <= D - 1.
  **But** qlab's look is keyed by the mint across days (A4): 127 of its 6,964 registry coins take their look_ts and
  verdict from a LATER trigger (median 4.6 days later), so their rows hold more than the bot had and the coin is
  in the registry because of a later look; and A15 applies.
- My spot check (`e_check.py`): x_known_b / x_heavy_b rebuilt from raw wallets equal theirs on 10 of 11 buys (one
  differs by 3 of 119 buyers: a multi-day coin).
- My re-run on their (e) table (`e_rerun.py`, my labels, purged training): **+4.04** (+1.93 to +6.31) on ret,
  **+4.16** (+1.84 to +6.59) on ret_look, 6/8 folds (Aug 31 -5.2, Sep 28 -0.7), 65.9% kept, kept mean -0.00% /
  -0.13%. Theirs +4.14 / +4.26. On the look universe: +4.01 (+2.02 to +6.24), 7/8, kept mean +1.14%.
- Null (500 shuffles, refit): 0 reach it on any of the three; mean +0.49, sd 1.03; z 3.46 / 3.52 / 3.75. The
  normal-tail p (~0.0003) is under 0.05/101 = 0.000495; their empirical 6,000 gives 0.00050 / 0.00067 (2 and 3
  hits; the null's tail is heavier than normal, max +4.69). **Right on the line.**

### A15. A look-ahead in the wallet registry: rows on record before the wallet traded the coin (SERIOUS)

ng_registry.py:46-49 (and ng_reg2.py:55-60, ng_tape.py:63-76) read one wallets file per trigger day and keep one
(wallet, coin) row: the first day's. But a wallet seen only in a LATER trigger day's file still gets a row, and
every row takes R (when the outcome is public: g, or t60 + 4 h) from the coin's FIRST trigger row. So a wallet that
first trades the coin days later is on record from the first trigger's R on. `mt_leak.py`, from raw qlab.wallets:
- 1,085 trigger coins have more than one trigger day; **28,943 (wallet, coin) rows on 583 coins** are on record a
  median **2.7 days before the wallet's first trade** on that coin;
- at the decisions, **2,394 of 2,835 eligible buys (84%)** have a buyer whose record holds such a row not yet real
  at D - 1: 3.5% of the buyer-coin pairs. Most are "dead" rows (the coin had not graduated by its first trigger),
  so they push n, x_known / x_heavy and x_dead_* of wallets that will be active later.
- **Fix:** each row takes R from the trigger whose day file it came from (or R = max(R, the wallet's first trade
  on the coin)). `fix_reg.py` rebuilds the registry both ways and re-runs A's x_ features with their own lookup;
  the effect on A is in A16.

### A16. A on the fixed registry (`fix_reg.py`)

My registry built from raw wallets two ways: as-is (R from the first trigger; 11,994,427 rows, their count; 28,947
rows on record before the wallet's first trade) and fixed (R from each row's own trigger day; 4 such rows). Both fed
to their own lookup (ng_x2.lookup). My as-is x_ features equal their feats_all on 34 of 35 columns exactly;
x_overlap_top5_dead on 85% of rows (a tie in its argsort of coins by count).

| A (my code, standard looks, fast target, skip 30%) | lift ret (90%) | lift ret_look | folds | kept mean |
|---|---|---|---|---|
| their x_ table (feats_all) | +4.80 (+2.77 to +7.18) | +4.68 | 7/8 | +0.75% |
| my as-is registry | +5.33 (+3.45 to +7.66) | +5.15 | 7/8 | +1.28% |
| **my fixed registry** | **+5.46** (+3.53 to +7.81) | **+5.28** | 7/8 | +1.41% |

- **The look-ahead does not carry A** (+0.13 after the fix). It must still be fixed: it is a real future fact in
  84% of the decisions' records.
- **Fragility:** one tie-sensitive feature alone moves A from +4.80 to +5.33, and the Sep 7 fold (131 buys) from
  +2.7 to +13.3. Single-fold lifts swing by ~10 points on tiny changes; the stitched lift by ~+-0.5.
- A on the look universe, null (300 shuffles, refit): mean +0.35, sd 0.97, max +2.99; none reach +4.16 (p 0.0033,
  z 3.9).

### A17. (e) with both fixes (`fix_tape.py`)

The look keyed by (mint, day) from each day file and each row's R from its own trigger day: 941,209 rows on 7,060
looked-at coins. My features differ from theirs on 9-93% of rows by column, with nearly equal means (x_known_b 0.5419
vs 0.5416). (e) in my code on it: **+4.27** (+2.02 to +6.67) on ret, **+4.32** (+1.90 to +6.96) on ret_look, 6/8
folds (Aug 31 -4.8, Sep 28 -1.5), 65.3% kept, kept mean +0.22% / +0.02%; look universe +4.28 (+2.14 to +6.59),
7/8. The fixes don't hurt it. Its null (400 shuffles, the fit re-run): 0 reach it on ret, ret_look or the look
universe; mean +0.41, sd 1.00, max +3.26; z 3.87 / 3.97 / 4.18. That is a normal-tail p of ~0.00005, but 400
shuffles resolve only 0.0025, and their 6,000 on their table found a heavier tail (max +4.69, 2-3 hits). Settling
it needs ~10,000 refits (hours on this machine).

## Files here

- `bar.py` (the bar from the protocol's words), `nulls.py` (excess over a same-share random skip; the amended
  lift with a fixed-keep shuffle), `random_skip.py` (A1), `feats.py` (my tape features), `screen.py` (A3/A7).
- `qf_refit.py` (A6), `stack_rerun.py` (A10: QF|TQ and its 10,000-shuffle null).
- `ng_xcheck.py`, `ng_rerun.py` (registry rows, x_ and w_ features rebuilt), `ng_fast.py` (my own sudden-death
  labels), `ng_logit.py` (A re-run, its nulls, --exclude / --folds / --or-farm / --xtable), `ng_farmcheck.py` (B).
- `lookuni_A.py` (A13: the look universe, x-audit's pricing read only), `e_rerun.py`, `e_check.py` (A14),
  `mt_leak.py` (A15), `fix_reg.py` (A16), `fix_tape.py` (A17). Outputs in `cache/` (git-ignored).
