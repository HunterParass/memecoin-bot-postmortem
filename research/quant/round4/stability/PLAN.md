# Why did the never-graduate filters flip? The plan (round 4, stability; Nov 26 2026)

Written and committed before any number of this study was computed. Anything added later is marked "added after",
with the reason.

## The question

The filters A, B and (e) beat never-graduates on the old walk-forward (lift +4.8 / +6.5 / +4.3 points a buy) and
worked backwards on the fresh days, Oct 7 - 16 (-11.3 / -11.8 / -6.3; `round3/fresh-data/READ.md`). Before anyone
builds anything else on never-graduates, find out why. Four explanations, not exclusive:

- **Q1 the ranking collapsed:** the scores stopped telling never-graduates (and sudden deaths) from graduates.
- **Q2 the ranking held but the skip cost more:** the filters still found the dead coins, but the graduates they
  skipped were the good ones (the jackpots), and/or the base rate of never-graduates fell (17.6% to 13.7%).
- **Q3 noise:** 10 days of an ordinary filter can look like this.
- **Q4 a protocol or data change:** the inputs changed (a new data source from Oct 7, block-time pool stamps, the
  wallet record's holes for Oct 7 - 9, pump.fun's overflow buy from Oct 8 16:33), or the relation between the
  inputs and the outcome changed.

Then **Q5**: which explanation the numbers support, what it means for the never-graduate work, and whether SD300 (the
registered live test of (e)) is still worth running. No change to SD300 or any registered test is proposed here.

## What was seen before this plan (so it can't be called a finding)

- READ.md's numbers: the base +9.36% a buy on 681 buys, the three lifts, skip shares (A 44%, B 54%, (e) 35%), kept
  means, Oct 9 - 16 alone (511 buys; A -10.8, B -11.9, (e) -5.6).
- The fresh JSON's summary fields for A: never-graduates are 15.3% of A's skipped buys and 11.5% of its kept ones
  (Oct 9 - 16: 16.0% / 11.7%). From these and the means above I worked out in my head that A's skipped graduates must
  have made roughly +40% a buy and its kept graduates roughly +8%. So I go in expecting Q2 to matter. The tests
  below are fixed so that the expectation can be wrong.
- The weakest-link study: never-graduates 17.6% of buys on the old days and 13.7% on the fresh; graduates +13.6% and
  +20.0% each; A's skipped and kept graduates on the old walk-forward +12.3% and +12.8%.
- Nothing per buy, per feature or per day of the fresh days beyond these was looked at.

## Data and blinding

- Trigger days Aug 10 - Oct 16 2026 only: 48 old days (Aug 10 - Oct 6, the old pack) and 10 fresh days (Oct 7 - 16,
  the fresh pack, spent). `QLAB_HOLDOUT_FROM=2099-12-31 QLAB_FINAL_EXAM=1` (the latter only to unlock the spent fresh
  days). Every script refuses a day on or after Oct 17.
- The data folder: `/home/user/claudebot-data-combined`. The rule's outcomes aren't built in it, and building them
  writes files into the data folder that another agent may share. So the scripts mirror it under `cache/data/`
  (links to the same files, nothing copied) and build the outcomes and look prices there with `qlab.build_outcomes`
  and `qlab.build_look_prices`, as `score_fresh.py` did. Check: old 2,835 eligible buys at -3.69%, fresh 681 at
  +9.36%.
- Pool swaps on the chain clock (`qlab.pools(clock="chain")`) wherever a pool is read (B's farmers).
- Nothing about coins triggered or graduated on or after Oct 17, no journal, no SD300 row, no live result. The only
  post-Oct 17 number that may appear is test T's logged base line (-5.0% a buy). If anything else crosses the screen
  it goes in `research/EXPOSURE_LOG.md` the same day.
- The one outside download allowed (Q4 below): the source of the fresh pack, `streppy/solana-pump-open`, its Oct 5
  and Oct 6 curve trade events only (~1.3 GB, old already-read days, deleted after use). No other day of it is listed
  or opened.

## Definitions (fixed now)

- **Buys:** the certification's eligible buys of today's rule (qlab's `eligible`), D = the decision time from the
  look keyed by (mint, day) (`score_fresh.decisions`, the audit's A4 fix). Old 2,835, fresh 681.
- **Periods:** old = Aug 10 - Oct 6 (48 days); fresh = Oct 7 - 16 (10 days). Weeks are ISO weeks (Monday). The week
  of Oct 5 holds old days (Oct 5 - 6) and fresh days (Oct 7 - 11): split by period wherever a week is reported.
- **Never graduates** = the shadow book's `grad` is false (the fresh read's definition). **Sudden death** = never
  graduates and the curve price 300 s after D - 1 s is under half the price at D - 1 s (`ng_labels.py`'s px_300).
  **Slow death** = the other never-graduates. "AUC for sudden death" compares sudden deaths with graduates (slow
  deaths left out), as `ng_candidate.py` did. AUC = the chance that a random never-graduate (sudden death) scores
  above a random graduate; 0.50 = no information.
- **The frozen scores:** A = `candidate.json` applied to the w_ and x_ features of the audit's fixed registry, exactly
  as `score_fresh.py` computed them (its own functions are imported, not copied). B = A's skip or f_farm_held above
  the frozen 0.866 (farmers on block times). (e) = `sd300_model.json` with its rolling cut (70th percentile of the
  previous 7 days' eligible scores). Check: my scores equal the fresh JSON's `A_score`, `e_score`, `e_cut`,
  `B_skip` on the 681 fresh buys. On the old days these frozen scores are in sample (fitted there).
- **The walk-forward scores (out of sample on the old days):** each ISO week Aug 17 - Oct 5 scored by a model fitted
  on the weeks before it, exactly the research's procedures: A_wf (`ng_candidate.py`: ridge logistic C 0.05 for
  sudden death on all w_ and x_ features, every earlier standard-curve look that said "bought", skip above the
  training eligible buys' 70th percentile); (e)_wf (the same on (e)'s 29 x_ features, `sd300_fit.frame`'s table);
  B_wf = A_wf's skip or f_farm_held above the training eligible buys' 80th percentile (the audit's A12). Built twice:
  (i) on the research's own tables (`round2/sd300_inputs/`: feats_all, labels, x_e_fixed), which must reproduce the
  published +4.83 / +6.49 / +4.27-4.41; (ii) on this study's 58-day table (the fixed registry, chain-clock farmers),
  extended to the week of Oct 12 (trained on everything before it, fresh Oct 7 - 11 included). (i) is "the old
  walk-forward"; (ii) is what Q5 runs on.
- **Lift** = kept buys' mean minus all buys' mean, points a buy, on `ret` (and `ret_look` beside it).
- **Intervals:** 2,000 resamples of whole days (seed 7); for a lift, the ratio of resampled sums (the research's
  `ng_wf.score`); for an AUC, the AUC of the resampled days' buys.
- **Every table of a filter reports**, each period apart: buys, skip share, mean, median, mean without the top 1%,
  the day-resampled 90% interval, weeks up.

## Q1: did the ranking collapse?

Measures (eligible buys; per ISO week, per period, and Oct 7 / Oct 8 / Oct 9 - 16):
1. AUC for never-graduating and for sudden death of: A, (e) frozen; A_wf, (e)_wf (old weeks); B and B_wf as a
   binary flag (its AUC is the mean of its hit rates); f_farm_held; each of A's 87 single features (and (e)'s 29,
   which are A's x_ features from the 300-trade record).
2. The never-graduate and sudden-death shares among skipped and kept buys, for each filter.

**Decision rule.** For A and for (e): the ranking **held** if the frozen score's fresh AUC for never-graduating has a
90% interval whose lower end is above 0.50; it **collapsed** if that interval includes 0.50 or lies below it. Held
but **weakened** if the fresh AUC is below the lowest old walk-forward weekly AUC (version (i)). The same three
words for sudden death, reported beside.

## Q2: did the skip cost more?

Exact split of each filter's lift. With s = skip share, p = never-graduate share of all buys, s_n and s_g = the
shares of all buys that are skipped never-graduates and skipped graduates (s = s_n + s_g), L and R = the mean loss
(as a positive number) of all never-graduates and the mean return of all graduates, L_s and R_s = the same among
the skipped:

    lift = (1 / (1 - s)) x [ (s_n - s p) (L + R)        ranking: more dead coins skipped than a random skip would
                           + s_n (L_s - L)              depth: the dead coins skipped lose more (or less) than most
                           - s_g (R_s - R) ]            cost: the graduates skipped earn more (or less) than most

Measures, old (walk-forward flags (i), and the frozen in-sample flags beside) against fresh (frozen flags):
1. The three terms and their change. **Decision rule:** Q2 is supported for a filter if the change in the cost term
   is more than half of the drop in lift (old walk-forward lift minus fresh lift); the ranking term's change is
   the Q1 share.
2. The jackpots: graduates in the top 10% (and 5%) of their period's graduates by `ret`. The share of jackpots
   skipped against the share of all graduates skipped; skipped and kept graduates' mean and median; the Spearman
   correlation of the score with `ret` among graduates, per week and period.
3. The base rate: the fresh lift recomputed with never-graduates and graduates reweighted to the old shares
   (17.6% / 82.4%: weights p_old / p_fresh and (1 - p_old) / (1 - p_fresh)). The difference is the base rate's part.
4. The skip share: A and B skipped more than their design 30% / ~43% on the fresh days (A's threshold is fixed). The
   fresh lift of A's frozen score with a skip of the top 30% of each fresh day's buys (and of the whole period's),
   and B the same way (A's top 30% or the farmer flag). This is a diagnostic, not a candidate.

## Q3: noise?

1. **Windows:** every run of 10 consecutive data days in the old period. With the walk-forward flags (i) (Aug 17 -
   Oct 6, 42 data days, 33 windows) and, beside them, the frozen in-sample flags (48 days, 39 windows). The share of
   windows whose lift is at or below the fresh lift, for A, B and (e); their 5th percentile and minimum.
2. **Bootstrap:** 10,000 pseudo-periods of 10 old days: (a) 10 days drawn at random, (b) two blocks of 5
   consecutive data days. P(lift <= the fresh lift). The walk-forward flags; the frozen ones beside.
3. **What 681 buys should have shown:** keep the fresh buys' own outcomes and days; give each a synthetic score with
   a set AUC for never-graduating (binormal: never-graduates N(d, 1), graduates N(0, 1), d = sqrt(2) x
   Phi^-1(AUC)), unrelated to the return within each class (as on the old days, where A's skipped and kept graduates
   made the same); skip the top s (the filter's fresh skip share, and 30%). The AUC is drawn from the old
   walk-forward weekly AUCs (i) of that score. 10,000 draws: the 5-95% range of the lift and P(lift <= the fresh
   lift).

**Decision rule.** Noise is a sufficient explanation for a filter if P(lift <= fresh) is at least 0.05 in 3.1 or in
3.2(b) (walk-forward flags); if all are under 0.01 it is not.

## Q4: a protocol or data change?

1. **Drift in the inputs.** For each of A's 87 features, (e)'s 29 and f_farm_held: old and fresh medians, the
   median shift in old IQRs, the KS distance, the missing share; the same by day for the top 12 by |coefficient|
   (a step at Oct 7 or Oct 9 points to the source or the protocol; a slide points to the market). The frozen scores'
   distributions and their share over the frozen threshold, by day.
2. **The relation.** Each feature's AUC old against fresh (Q1): how many keep their side, how many flip. A refit of
   A's procedure on the fresh days alone (in sample; leave-one-day-out scores for its AUC) and the agreement of its
   coefficients' signs with the frozen ones (top 20 by |frozen coefficient|).
3. **Inputs or relation, one test.** Map every fresh feature to its old-period quantile (each feature's fresh
   distribution made the old one, ranks kept), then the frozen A score: its AUC and lift at the frozen threshold.
   If the lift recovers to >= 0, the flip lives in the inputs' levels; if not, in the relation.
4. **The sources, row by row** (already-read data present in both):
   - coins that triggered on Oct 5 or 6 (old pack) and again on Oct 7 or 8 (fresh pack): their wallet trades up to
     the old trigger + 1 h in both packs, matched on (slot, tx_index, wallet, side, SOL, tokens);
   - Oct 6 - 7 graduates' pool swaps, present in both packs (the old files run to Oct 8 03:30): matched rows, the
     clock offset, and B's farmer facts from each;
   - Oct 6 rebuilt from the fresh pack's source: download its Oct 5 and Oct 6 curve trade events, turn them into the
     wallets layout with the fresh pack's own steps (`fresh_data.adapt_trade` then `quant_pack.wallet_day`'s
     selection), compare with the old pack's Oct 6 wallets file row by row, and recompute A's w_ features at every
     Oct 6 eligible decision from each source (x_ held at the old values: the record can't be rebuilt from a source
     that starts Oct 5); report equal shares, the A-score gap and the flag agreement. If the source can't be reached
     the check is reported as not done.
5. **The splits.** Every Q1 and Q2 number for Oct 7 (new source, before the protocol change), Oct 8, Oct 9 - 16;
   by D before / after Oct 8 16:33; and by the record's state: Oct 7 - 10 (its 7 days have a hole: Oct 2 - 3 or 3
   missing), Oct 11 - 13 (complete, old and fresh sources), Oct 14 - 16 (complete, fresh source only). On the old days
   beside it, the same by the record's completeness (decisions whose 7 days miss a day: after Sep 4 - 8, Sep 19 - 20,
   Oct 2 - 3). Descriptive only: these cells are small.
6. **The clock** is not re-run: round 3's pool-holes measured A's paired gain on the old days at +4.92 on receive
   stamps and +5.15 on block times. Cited, not new.

**Decision rule.** A data change is supported if a check in 4 finds rows or features that differ on more than 1% of
rows (or A's flags differ on more than 1% of buys); a protocol change is supported if the flip is absent on Oct 7 and
present on Oct 9 - 16 (direction only: Oct 7 has ~90 buys). Inputs against relation by 3 (and 1-2 beside).

## Q5: what follows

The answer names the explanation(s) the decision rules support and how sure. Only if the ranking **held** (Q1, A
first; (e) if A's collapsed and (e)'s held) are these three uses scored, each ONCE, nothing else:

- **U1, extreme only.** The score refit each week as A_wf (or (e)_wf); skip only buys above the 90th percentile of
  the training weeks' eligible scores.
- **U2, spare the likely jackpots (an expected-value skip).** Fitted on earlier weeks: P(never graduates), a ridge
  logistic C 0.05 on the same features and population (target: never graduates); the graduates' return, a ridge
  regression (alpha 100) on the same scaled features, trained on earlier eligible graduates, target `ret` clipped at
  their 1st and 99th percentiles; L = earlier eligible never-graduates' mean `ret`. EV = (1 - P) x R + P x L. Skip the
  buys whose EV is under the training eligible buys' 30th percentile.
- **U3, a relative cut.** The score refit each week as in U1; the cut is the 70th percentile of the previous 7 days'
  eligible scores (rolling, causal, no outcome), so a shift in the score's level can't change the skip share.

Each on this study's 58-day table, week by week: the 9 ISO weeks Aug 17 - Oct 12 (Aug 10 trains only), every choice
on earlier weeks only (fresh Oct 7 - 11 trains the week of Oct 12). k = the number of uses scored (at most 3). A use
**passes** when all hold: the stitched lift on `ret` beats 10,000 same-share random skips (flags shuffled within each
day, seed 7) at P < 0.05 / k; the lift without the top 1% > 0; the `ret_look` lift has the same sign; the lift is
>= 0 on the old weeks AND on the fresh days (regime-robust); 6 of 9 weeks up. Reported beside: the kept buys' own
mean against the +3% goal, each period apart.

**SD300:** a plain statement of whether its read is still informative given Q1-Q4. Nothing about changing it.

## Variants and measures I allow myself

- Candidate filters scored: only U1-U3, and only if Q1 says held. k counts every one scored.
- Diagnostics (not candidates, listed so none is added silently): Q1 1-2; Q2 1-4; Q3 1-3; Q4 1-6. Version (ii)'s
  walk-forward of A, B, (e) on this study's table is a check against (i), not a candidate.
- Anything else is "added after" with its reason.

## Files (to come)

`st_data.py` (the mirror, outcomes, population, features, labels, frozen scores, the check against the fresh JSON),
`st_wf.py` (the walk-forwards), `st_q1.py` ... `st_q4.py`, `st_src.py` (the cross-source checks), `st_q5.py` (only if
run); tables in `out/`; caches in `cache/` (git-ignored).
