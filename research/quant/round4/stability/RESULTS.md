# Why the never-graduate filters flipped (round 4, stability; Nov 26 2026)

The filters A, B and (e) beat never-graduates on the old walk-forward (+4.8 / +6.4 / +4.4 points a buy) and worked
backwards on the fresh days, Oct 7 - 16 (-11.3 / -11.8 / -6.3). This study asked why, with a plan committed before
any number (`PLAN.md`, e52d8c2). Data: the 58 pre-blind days, Aug 10 - Oct 16. Nothing on or after Oct 17 was read.

## The answer

1. **The filters still caught the sudden deaths. What changed is that the coins they threw away were the best
   graduates.** On Oct 7 - 16, A's skipped graduates made **+44% each** and its kept ones +7%. It skipped **72% of
   the top-tenth graduates** but only 43% of all graduates. On the old days the two groups made the same (+12.3% and
   +12.8%). This "cost" accounts for **82-88% of the drop** in A, B and (e). Catching dead coins accounts for 12-18%.
   For sudden deaths, the score's own target, the ranking held (AUC 0.71 old, 0.68 fresh). It looks "collapsed" by
   the plan's never-graduate yardstick (0.61 to 0.53) only because the slow deaths moved into the kept buys.
2. **It is not noise and not the data.** No 10-day stretch of the old days comes anywhere near (the worst is -0.8
   for A), and 0 of 10,000 resampled stretches do. Oct 6 rebuilt from the new data source matches the old source on
   99.985% of a million trades, and A's skip flags agree on 92 of 92 buys. The pool data show no step at the switch
   either.
3. **The market changed.** On Oct 7 - 16, who held a coin at the buy started to predict how much it made if it
   graduated: 67 of A's 87 inputs did, against 3 of 87 on the old days. Coins held mostly by wallets with no recent
   record, and by few farmers, pumped at graduation. Those are exactly the coins the sudden-death score flags. This
   shows from the first fresh day, Oct 7, a day before pump.fun's Oct 8 change. Two smaller parts: A's score level
   drifted up, so it skipped 44% of buys instead of 30% (about 5 of its 11 points), and there were fewer
   never-graduates (about 1.4 points).
4. **How sure:** very sure it is the cost of the skipped graduates; the split is exact and every fresh day-group
   agrees. Fairly sure it isn't the data. Not sure why graduates changed: it is 10 days, and it starts on the very day
   the data source changed. The inputs are proven equal across sources; the returns could only be cross-checked
   indirectly.
5. **What it means:** a never-graduate filter is only as good as the graduates it throws away, and that part can flip
   with the market. Judge anything built on never-graduates on the whole trade, in more than one kind of market,
   never on death-catching (AUC) alone. By the plan's rule no new use was tried. SD300 still tells us something if
   left to run as registered: it is free, changes no trade, and its read shows whether this flip outlived Oct 16.
   Expect NO GO. Running it is the owner's call; nothing about it is proposed here.

## How it was done

- **Buys:** the certification's eligible buys of today's rule: 2,835 on the 48 old days (-3.69% a buy), 681 on the
  10 fresh (+9.36%). The outcomes were rebuilt with `qlab.build_outcomes` in a mirror of the combined data folder
  (`cache/data`, links only), and they match the fresh read.
- **Features:** the registered fresh scorer's own functions (`round3/fresh-data/score_fresh.py`: the fixed
  registries, `ng_feats.wallet_feats`, `ng_x2.lookup`, farmers on block times), on all 8,720 decisions of the 58 days.
  Against the fresh read's JSON, the A and B flags agree on 681 of 681. (e) agrees on 673; its scores differ only
  through the known tie column `x_overlap_top5_dead` (audit A16). On the fresh days the registered run's own scores
  and flags are used (see "Changes after the plan").
- **The old walk-forward**, rebuilt from the research's own tables (`round2/sd300_inputs`): A +4.83 / +4.70 (7/8,
  70% kept, kept buys +0.78%), published +4.83 / +4.70; (e) +4.41 / +4.52 (6/8), sd300_fit's check +4.41 / +4.52;
  B +6.38 / +6.08 (8/8 and 7/8), published +6.49 / +6.20 (the farmers here are on block times). `out/wf_check.md`.

## Q1: did the ranking collapse? (`out/q1_scores.md`, `out/q1_features.md`, `out/q1_features.csv`)

AUC = the chance that a random never-graduate (or sudden death) scores above a random graduate; 0.50 = no information.
The 90% intervals resample whole days.

| score | old walk-forward, weekly AUCs | old walk-forward, pooled | fresh, frozen | verdict (never-graduates) | sudden death: old wf / fresh | verdict |
|---|---|---|---|---|---|---|
| A | 0.50 .. 0.68 | 0.607 (0.570-0.646) | 0.530 (0.469-0.592) | **collapsed** | 0.708 / 0.682 (0.608-0.750) | **held** |
| (e) | 0.47 .. 0.66 | 0.603 (0.559-0.643) | 0.547 (0.466-0.625) | **collapsed** | 0.642 / 0.674 (0.579-0.749) | **held** |

By week (never-graduates / sudden death). The walk-forward (out of sample) is used on the old weeks and the frozen
score on the fresh ones:

| week | buys | never-grad % | A | (e) | B (flag) |
|---|---|---|---|---|---|
| Aug 17 | 433 | 14.3 | 0.60 / 0.75 | 0.63 / 0.69 | 0.51 / 0.63 |
| Aug 24 | 396 | 15.9 | 0.62 / 0.69 | 0.60 / 0.61 | 0.59 / 0.67 |
| Aug 31 | 198 | 15.2 | 0.50 / 0.59 | 0.47 / 0.61 | 0.53 / 0.66 |
| Sep 7 | 131 | 18.3 | 0.68 / 0.74 | 0.59 / 0.54 | 0.71 / 0.81 |
| Sep 14 | 191 | 27.2 | 0.58 / 0.71 | 0.66 / 0.70 | 0.54 / 0.63 |
| Sep 21 | 448 | 25.0 | 0.64 / 0.75 | 0.59 / 0.66 | 0.57 / 0.63 |
| Sep 28 | 469 | 13.2 | 0.55 / 0.63 | 0.47 / 0.51 | 0.61 / 0.63 |
| Oct 5 - 6 (old) | 180 | 14.4 | 0.57 / 0.64 | 0.65 / 0.67 | 0.57 / 0.63 |
| Oct 7 - 11 (fresh) | 368 | 12.5 | 0.56 / 0.68 | 0.55 / 0.62 | 0.54 / 0.65 |
| Oct 12 - 16 (fresh) | 313 | 14.1 | 0.49 / 0.68 | 0.53 / 0.70 | 0.48 / 0.63 |
| Oct 7 alone | 91 | 12.1 | 0.63 / 0.75 | 0.56 / 0.65 | 0.57 / 0.63 |
| Oct 8 alone | 79 | 11.4 | 0.35 / 0.31 | 0.23 / 0.20 | 0.44 / 0.47 |
| Oct 9 - 16 | 511 | 13.7 | 0.54 / 0.71 | 0.58 / 0.72 | 0.51 / 0.66 |

Where the dead coins went (share of skipped / kept buys):

| filter | period | skipped | never-graduates | sudden deaths | slow deaths |
|---|---|---|---|---|---|
| A walk-forward | old | 30% | 27.3% / 13.5% | 18.0% / 5.5% | 9.3% / 8.0% |
| A frozen | fresh | 44% | 15.3% / 11.5% | 12.3% / 2.6% | **3.0% / 8.9%** |
| (e) walk-forward | old | 35% | 24.1% / 14.2% | 14.4% / 6.5% | 9.6% / 7.7% |
| (e) frozen | fresh | 35% | 15.7% / 11.9% | 11.4% / 4.5% | 4.2% / 7.4% |

- The sudden deaths were still found: 12.3% of A's skipped buys against 2.6% of its kept ones. But on the fresh days
  the slow deaths sat in the kept buys, and that pulls the never-graduate AUC down to 0.53.
- **Single features:** of A's 72 inputs with an old edge of 0.03 or more, 62 keep their side for never-graduating
  and none flips with a fresh interval on the other side of 0.50. Across features the old and fresh AUCs correlate
  +0.71 (never-graduates) and +0.71 (sudden death). (e)'s 29: 14 of 16 keep their side.
- **By the plan's rule:** A and (e) **collapsed** for never-graduating (held for sudden death, reported beside). So
  Q5's uses were not run.

## Q2: did the skip cost more? (`out/q2.md`)

**The lifts, each period apart** (lift = kept buys' mean minus all buys' mean; 90% intervals resample days):

| filter | period | buys | skipped | lift (90%) | w/o top 1% | ret_look | weeks up | all buys: mean / median / w/o top 1% | kept: mean / median / w/o top 1% (90%) |
|---|---|---|---|---|---|---|---|---|---|
| A walk-forward | old | 2,446 | 30% | +4.83 (+2.76 to +7.20) | +4.93 | +4.70 | 7/8 | -4.05 / +1.56 / -8.20 | +0.78 / +2.93 / -3.40 (-1.9 to +3.5) |
| A frozen | fresh | 681 | 44% | -11.34 (-16.71 to -5.36) | -9.86 | -11.43 | 0/2 | +9.36 / +5.18 / +7.24 | -1.98 / -1.60 / -3.64 (-6.6 to +2.6) |
| B walk-forward | old | 2,446 | 43% | +6.38 (+3.96 to +9.15) | +5.90 | +6.08 | 8/8 | -4.05 / +1.56 / -8.20 | +2.33 / +2.96 / -1.98 (-0.9 to +5.6) |
| B frozen | fresh | 681 | 54% | -11.77 (-17.30 to -6.35) | -10.44 | -12.10 | 0/2 | +9.36 / +5.18 / +7.24 | -2.41 / -0.61 / -4.46 (-8.5 to +3.3) |
| (e) walk-forward | old | 2,446 | 35% | +4.41 (+2.12 to +6.81) | +3.90 | +4.52 | 6/8 | -4.05 / +1.56 / -8.20 | +0.36 / +2.09 / -4.15 (-2.5 to +3.2) |
| (e) frozen | fresh | 681 | 35% | -6.32 (-9.82 to -2.16) | -4.74 | -6.51 | 0/2 | +9.36 / +5.18 / +7.24 | +3.04 / +1.68 / +1.21 (-1.3 to +8.0) |

(The frozen filters on the old days, in sample, and the walk-forward on this study's own table are in `out/q2.md`.)

**The lift split exactly into three terms.** *Ranking* = skipping more dead coins than a random skip would, times the
gap between a dead coin and a graduate. *Depth* = the skipped dead coins losing more than the average dead coin.
*Cost* = the skipped graduates earning more than the average graduate. All three are divided by the kept share.

| filter | period | ranking | depth | cost | = lift | skipped graduates' mean / all graduates' mean |
|---|---|---|---|---|---|---|
| A | old (walk-forward) | +3.93 | +0.77 | +0.12 | +4.83 | +12.3% / +12.7% |
| A | fresh | +1.73 | +1.09 | **-14.17** | -11.34 | **+44.4% / +23.1%** |
| B | old (walk-forward) | +3.90 | +1.17 | +1.31 | +6.38 | +10.4% / +12.7% |
| B | fresh | +0.70 | +1.31 | **-13.79** | -11.77 | +36.5% / +23.1% |
| (e) | old (walk-forward) | +3.27 | +0.78 | +0.36 | +4.41 | +11.8% / +12.7% |
| (e) | fresh | +1.95 | +0.69 | **-8.97** | -6.32 | +42.9% / +23.1% |

**The plan's rule** (Q2 is supported if the change in the cost term is more than half the drop in lift):

| filter | drop in lift | from ranking | from depth | from cost | cost share | Q2 supported? |
|---|---|---|---|---|---|---|
| A | 16.17 | +2.20 | -0.32 | +14.29 | 88% | **yes** |
| B | 18.15 | +3.19 | -0.14 | +15.10 | 83% | **yes** |
| (e) | 10.73 | +1.32 | +0.09 | +9.33 | 87% | **yes** |

Against the frozen flags on the old days (in sample) instead, the cost share is 77-80%.

**The jackpots** (graduates in the top 10% of their period; cut old +58%, fresh +90%):

| filter | period | graduates skipped | top-10% skipped | top-5% skipped | skipped graduates: mean / median | kept graduates: mean / median | Spearman(score, ret), graduates (90%) |
|---|---|---|---|---|---|---|---|
| A walk-forward | old | 26% | 34% | 34% | +12.3 / +6.5 | +12.8 / +6.6 | +0.02 (-0.04 to +0.07) |
| A frozen | fresh | 43% | **72%** | 67% | **+44.4 / +29.9** | +7.1 / +2.3 | **+0.42 (+0.35 to +0.49)** |
| (e) walk-forward | old | 32% | 38% | 35% | +11.8 / +7.5 | +13.1 / +6.3 | +0.03 (-0.02 to +0.09) |
| (e) frozen | fresh | 34% | 53% | 57% | +42.9 / +31.9 | +13.0 / +4.5 | +0.39 (+0.28 to +0.47) |

- By week on the old days, Spearman(A_wf, ret) among graduates ranged -0.19 (Sep 21) to +0.19 (Oct 5 - 6). On the
  fresh weeks the frozen score's was +0.38 and +0.50.
- **The base rate:** never-graduates were 17.3% of the old buys and 13.2% of the fresh. Reweighted to the old mix,
  the fresh lifts are A -9.97, B -10.58, (e) -6.34. So the base rate's part is only -1.4 / -1.2 / -0.9.
- **The skip share** (a diagnostic, not a candidate): A's fixed threshold skipped 44% of the fresh buys. Skipping the
  top 30% of each fresh day instead gives -6.34 (-9.46 to -2.40), and the top 30% of the whole period -8.25. So the
  level drift costs about 3-5 points, and the rest stays negative. B's farmer half alone was **+1.34** on the fresh
  days (-0.51 to +2.92): it did not flip, and B's flip is A's half.

## Q3: noise? (`out/q3.md`)

| filter | old 10-day windows (walk-forward flags) | at or below the fresh lift | windows: 5th pct / min / median | random 10 days: P | two 5-day blocks: P |
|---|---|---|---|---|---|
| A | 33 | 0 | +0.04 / -0.80 / +3.47 | 0 of 10,000 | 0 of 10,000 |
| B | 33 | 0 | +2.74 / +2.40 / +6.63 | 0 of 10,000 | 0 of 10,000 |
| (e) | 33 | 0 | -0.42 / -1.20 / +3.02 | 0 of 10,000 | 0 of 10,000 |

The same with the frozen in-sample flags on all 48 days: 0 of 39 windows each (minimum A -1.60, B +0.19,
(e) -2.78).

**What 681 buys should have shown.** I kept the fresh buys' own outcomes and gave each buy a made-up score. Its AUC
was drawn from the old weekly walk-forward AUCs, and it was unrelated to returns within each group (as on the old
days):

| filter | skip share | lift: 5% / median / 95% | P(lift <= fresh) |
|---|---|---|---|
| A | 44% | -1.55 / +2.90 / +7.23 | 0 of 10,000 |
| (e) | 35% | -2.34 / +2.30 / +5.92 | 0.0003 |
| B (a flag) | 54% | -1.73 / +3.71 / +11.68 | 0 of 10,000 |

Added after the plan: at the fresh days' own weak AUC (A 0.53, (e) 0.55), the ranking alone would still give about
+0.9 to +1.2 (5-95%: -2.6 to +4.3). The actual -11.3 / -6.3 needs the skipped graduates to be unusually good.
**By the plan's rule: not noise, for all three.**

## Q4: a protocol or data change? (`out/q4.md`, `out/q4_sources.md`, `out/extra.md`)

**The sources, row by row** (already-read data present in both packs):

| check | old source | new source | matched |
|---|---|---|---|
| Oct 6 rebuilt from the fresh pack's source (streppy's Oct 5 - 6 trade events, sha256-checked): the trigger coins' wallet trades | 1,009,878 | 1,009,866 | 99.967% on (slot, tx index, wallet, side, SOL, tokens); 99.985% without the tx index (the old source has 178 rows with none). On matched rows, time, order, price, curve state, fee and the completing flag are 100% equal |
| A's 51 w_ inputs at the 92 Oct 6 eligible decisions | | | every input equal on at least 89 of 92; 3 decisions differ by a trade or two out of ~2,000; A's score moves at most 0.008; **flags 92 of 92** |
| Coins that triggered Oct 5 - 6 (old) and again Oct 7 - 8 (fresh): their shared wallet trades | 141 | 141 | 100% (30 coin pairs) |
| A graduate whose pool is in both packs' files | 831 swaps | 832 | 100% of the old, same SOL on all; the old clock runs +1.13 s late (median); the farmer facts 164 of 164 |

- By the letter of the plan's rule ("features that differ on more than 1% of rows"), the Oct 6 check trips: 3 of 92
  decisions differ in some w_ input. The effect is a 0.008 score gap and no flag change, so it cannot carry a
  16-point flip.
- The pool side by day (mechanism counts only; `out/extra.md` section 4) runs on smoothly across the switch: swaps per
  graduate (Oct 6: 1,388; Oct 7: 1,431), buy share 0.59-0.61, the agent's 28 buys / 16.4 SOL, other sellers 312 /
  369. The one visible change is the first swap's time after g (1.0 s on the old receive clock, 0.0-0.6 s on block
  time), which is the known clock difference. Round 3's pool-holes measured that clock's effect on A's paired gain at
  +4.92 against +5.15.

**Drift in the inputs:**
- A's mean score rose from +0.45 to +0.67, so its fixed threshold skipped 44% instead of 30%. The biggest movers were
  the share held by wallets with a 7-day record (`x_known_held`, median 0.84 to 0.62; its mirror `x_new_held`) and
  smart buyers (`x_smart_b`). (e)'s score level hardly moved (+0.24 to +0.25), and its cut is rolling anyway.
- That record share swings by day on both packs (Oct 6, old pack: 0.58; Oct 10 - 11, fresh pack: 0.90; Oct 12 - 13:
  0.32 / 0.22). It tracks how many distinct wallets traded that day, which rose from ~75,000 (Aug - mid Sep) to
  100,000-135,000 (from late Sep). That is the crowd changing, not a step at the source (`out/q4_daily_counts.csv`).
- The farmers' share fell (median 0.62 to 0.37; over B's line 19.9% to 13.4%).

**Inputs or relation:**
- Mapping every fresh input onto the old distributions (the ranks kept) and applying the frozen A score gives a skip
  of 32% and a lift of -5.94 (-12.91 to -0.77). The level drift accounts for about half; the rest lives in the
  relation.
- A's procedure refit on the fresh days alone agrees with the frozen signs on 14 of the 20 heaviest inputs. Its
  coefficients correlate only +0.32 with the frozen ones, and its leave-one-day-out AUC for never-graduating is 0.51
  (0.66 for sudden death).

**The new relation** (added after the plan, `out/extra.md`): Spearman of each input with a graduate's return.

| input | frozen coef | rho old | rho fresh |
|---|---|---|---|
| x_smart_b (smart buyers' share) | -0.394 | -0.02 | **-0.39** |
| w_churn (tokens sold / bought) | -0.344 | -0.01 | **-0.39** |
| x_known_held (held by wallets with a record) | -0.275 | -0.04 | **-0.38** |
| x_new_held (held by wallets with none) | +0.275 | +0.04 | **+0.38** |
| f_farm_held (B's farmers) | (B) | -0.06 | **-0.38** |
| w_out_share (buyers already out) | +0.019 | -0.00 | -0.40 |

- 67 of A's 87 inputs had |rho| of 0.10 or more on the fresh days, against 3 on the old days. A coin held by
  unknown wallets with unsold bags is what the score calls a sudden death. On Oct 7 - 16 such a coin, when it
  graduated, pumped: **74% of A's skipped graduates were over 1.1x at g+30 and held to the agent's buys** (+58% each),
  against 28% of the kept graduates (old days: 40% / 29%).
- By day, Spearman(A score, graduate's return): the old days Sep 21 - Oct 6 range from -0.31 to +0.30 (Oct 5 - 6:
  +0.17 / +0.14). Every fresh day is positive, +0.20 to +0.67 (Oct 7: +0.55).

**The splits** (frozen flags; small cells, so descriptive only):

| split | buys | never-grad % | base | A: skip, AUC, lift (ranking, cost) | B lift | (e): AUC, lift |
|---|---|---|---|---|---|---|
| Oct 7 (new source, old protocol) | 91 | 12.1 | +5.51 | 33%, 0.63, **-10.28** (+3.9, -15.2) | -11.04 | 0.57, -9.11 |
| Oct 8 | 79 | 11.4 | +30.90 | 42%, 0.36, -16.43 (-4.8, -12.1) | -11.52 | 0.24, -5.63 |
| Oct 9 - 16 | 511 | 13.7 | +6.72 | 46%, 0.54, -10.84 (+2.0, -14.1) | -11.92 | 0.58, -5.62 |
| decision before Oct 8 16:33 | 124 | 10.5 | +13.15 | 35%, 0.62, -10.89 | -13.45 | 0.52, -8.69 |
| decision after Oct 8 16:33 | 557 | 13.8 | +8.52 | 46%, 0.51, -11.64 | -11.51 | 0.55, -5.78 |
| record with a hole: Oct 7 - 10 | 326 | 11.0 | +13.81 | 36%, 0.52, -11.08 | -10.63 | 0.49, -6.86 |
| record complete, both sources: Oct 11 - 13 | 195 | 19.0 | +4.16 | 52%, 0.53, -10.50 | -14.41 | 0.56, -7.15 |
| record complete, fresh source only: Oct 14 - 16 | 160 | 10.6 | +6.65 | 51%, 0.52, -15.83 | -14.85 | 0.60, -5.02 |

- The flip is already there on Oct 7, before the protocol change, and in every split. Neither the overflow buy nor
  the wallet record's holes is needed to explain it.
- Old days (walk-forward flags): A did better where the record had a hole (+7.82) than where it was complete
  (+2.31). That is confounded with the bad weeks (Sep 9 - 15 and Sep 21 - 27 follow the holes) and says nothing
  against the fresh pack.

**By the plan's rule:** the data-change line trips on a technicality (above) with no effect on any flag. The
protocol-change line is not supported, because the flip is present on Oct 7. Inputs against relation: about half
each for A's level (Q2's skip-share line), and the relation carries the sign.

## Q5: what follows

- **Which explanation:** Q2, clearly. The skip cost the jackpot graduates, through a new link between who holds a
  coin and what it makes in the pool. Q4's input drift adds to it (A's fixed threshold skipped too much). Q1 played a
  small part (the slow deaths moved; the ranking term is ~14% of the drop). Q3 (noise) is ruled out. A data artifact
  is ruled out for the inputs; for the returns it is unlikely, not excluded (Limits).
- **No use was scored.** The plan allowed three uses (extreme-only, an expected-value skip, a relative cut) only if
  the never-graduate ranking held. It collapsed by the pre-stated rule, so k = 0 (`out/q5.md`). Even a 30% rank skip
  per fresh day loses -6.3, and the extreme-only and relative-cut ideas don't touch the cost term. Only an
  expected-value idea could, and that would have to predict a regime the old days never showed.
- **For the never-graduate work:** stop treating "catches dead coins" as the goal. The same inputs that warn of a
  sudden death can mark the coins that pump at graduation, and which effect wins changed within days. A future
  attempt must model both sides at once, be scored on the whole trade, and be shown to hold in at least two kinds of
  market before any build.
- **SD300** (the registered live test of (e)): still informative, as registered. It is free on the RPC plan, changes
  no trade, and measures exactly what flipped: the lift on today's buys. A NO GO would confirm that the flip
  outlived Oct 16; a GO would mean the old relation came back. On this evidence expect NO GO (the fresh days gave
  (e) -6.3). Whether it keeps running is the owner's decision; no change to it or to any registered test is proposed.

## Honesty

**Variants.** No candidate filter was scored (Q5's gate closed), so k = 0 and there is no pass/fail claim. The
diagnostics run, all listed in the plan: Q1 (AUCs of 10 scores and 116 single inputs by period, week and split; the
dead-coin shares), Q2 (the lift table, the three-term split, the jackpots, the base-rate reweighting, the skip-share
line), Q3 (windows, two bootstraps, the simulation), Q4 (drift, the fresh refit, quantile mapping, three source
checks, the splits). The skip-share versions in Q2.4 and the farmer-flag-alone line are diagnostics on frozen flags,
not candidates.

**Seen before the plan** (stated in PLAN.md): READ.md's numbers, the fresh JSON's never-graduate shares for A, and
from them a rough guess that A's skipped graduates made ~+40%. The answer agrees with that guess. The tests were fixed
so that it could have been wrong: Q1, Q3 and Q4 each had their own rule, and Q3/Q4 could have explained the flip
first.

**Traps checked:**
- The future in the columns: every input uses trades at or before D - 1 s, and registry rows only once their outcome
  was public (the registered code).
- In-sample against out-of-sample: the old line is always the walk-forward (out of sample), with the frozen in-sample
  flags beside it.
- The eligible set and D are keyed by (mint, day) (audit A4).
- ret and ret_look are both reported.
- Means without the top 1% are reported (the fresh flip survives it: A -9.86).
- Pool swaps are on the chain clock.
- The registered fresh scores are reproduced; the one tie-sensitive column is named.

**Changes after the plan** (each added after, with its reason):
1. *The registered fresh values adopted* (`st_data.py adopt`). My recomputation of (e) differs on 8 of 681 fresh
   flags through the tie column `x_overlap_top5_dead`. That alone moves (e)'s fresh lift from -6.32 (registered) to
   -7.26 (mine). So every fresh number here uses the registered run's scores and flags; mine are kept as `*_mine`.
   A's and B's flags were identical either way. This sensitivity is itself a finding: one tie-broken input moves a
   10-day lift by ~1 point.
2. *Q3's extra simulation line* at the fresh days' own AUC, to read Q3 against Q1.
3. *`st_extra.py`*, run once Q2 was answered, to describe the mechanism (inputs against graduates' returns, the link
   by day, the hybrid exit's branch, the pool side's mechanism counts by day). Descriptive, never scored.
4. *The source check's wording* (`st_src.py`): a match without the transaction index and a count of the decisions
   that differ were added, after the first run showed ~330 unmatched rows.
5. *B's old walk-forward* uses block-time farmers (this study's f_farm_held): +6.38 against the published +6.49 on
   receive stamps. The plan said chain clock throughout; noted because it differs from the published number.

## Limits

- **10 days, one regime.** The new link between who holds a coin and what a graduate earns is seen on 10 days, all
  of them a good stretch for the rule (+9.4% a buy). Whether it is a feature of hot markets, of early October, or
  of something pump.fun changed (its Oct 7 - 8 releases also moved fees onto the curve and pool, per
  PUMP_CHANGES_NOV15) can't be told from here.
- **The switch day.** The link appears on Oct 7, the day the data source changed. The inputs are proven equal across
  sources (Oct 6, a million trades). The pool data match where both packs hold them, but that is only one graduate
  in this study. The laptop's CHECK matched 190,716 swaps of an Oct 6 slice, and the mechanism counts run on
  smoothly. A full cross-source check of the returns themselves would need Oct 6's PumpSwap events (~4 GB) and a
  rebuild of that day's replay: not done (disk and effort).
- **Small cells.** Oct 7 (91 buys) and Oct 8 (79) are single days; the Oct 8 AUCs (0.2-0.4) are noise-sized.
- **The old period's own record holes and the late-September crowd change** are mixed into the old weekly numbers.
- Nothing here says anything about Oct 17 on. Only SD300's read can.

## Files

- `PLAN.md`: the plan, committed before any number (e52d8c2).
- `st_common.py`: setup, the mirror, the lab, the registered scorer's import, statistics (lift, day-resampled
  intervals, AUC).
- `st_data.py`: `outcomes` (the mirror, the rule's outcomes), `features` (population, labels, features, frozen
  scores), `check` (against the fresh JSON), `adopt` (the registered fresh values).
- `st_wf.py`: the walk-forwards (i) and (ii) -> `out/wf_check.md`.
- `st_q1.py` -> `out/q1_scores.md`, `out/q1_features.md`, `out/q1_features.csv`.
- `st_q2.py` -> `out/q2.md`. `st_q3.py` -> `out/q3.md`. `st_q4.py` -> `out/q4.md`, `out/q4_drift.csv`,
  `out/q4_daily.csv`; `out/q4_daily_counts.csv` (record shares beside the wallet files' counts).
- `st_src.py` -> `out/q4_sources.md` (the row-by-row checks). `st_extra.py` -> `out/extra.md`,
  `out/extra_features_ret.csv`. `st_q5.py` -> `out/q5.md` (the gate; no use scored).
- `cache/` (git-ignored, ~10 MB plus the links): `pop.parquet` (every decision's features, labels and scores),
  `wf_*.parquet`, the verdict files.

## How to rerun

From this folder, with `/home/user/ClaudeBot/.venv/bin/python` (the scripts set `QLAB_DATA` to `cache/data`, a link
mirror of `/home/user/claudebot-data-combined`, plus `QLAB_HOLDOUT_FROM=2099-12-31` and `QLAB_FINAL_EXAM=1`, the
latter only for the spent Oct 7 - 16):

1. `st_data.py outcomes` (~6 min), then `st_data.py features` (~15 min, ~3 GB), then `st_data.py adopt`.
2. `st_wf.py`, `st_q1.py`, `st_q2.py`, `st_q3.py`, `st_q4.py`, `st_extra.py`, `st_q5.py` (a few minutes in all).
3. `st_src.py <folder>` needs streppy's `daily/dt=2026-10-05` and `dt=2026-10-06` `pumpfun/ev-trade_event.parquet` at
   revision aa5127447b33 (sha256s in the script), named `ev-trade_<day>.parquet` in their own folder. Run it with
   `python -I`. Delete the files after.

## Blinding and exposure

- Every day read is Aug 10 - Oct 16. The outside download was the fresh pack's own source for Oct 5 and Oct 6 only
  (already-read days, deleted after use). Its listing was asked for those two day folders only.
- The only post-Oct 17 number mentioned is test T's logged base line (-5.0% a buy), in PLAN.md's context only.
- No journal, no SD300 row, no live result was opened. Nothing to add to `research/EXPOSURE_LOG.md`.
