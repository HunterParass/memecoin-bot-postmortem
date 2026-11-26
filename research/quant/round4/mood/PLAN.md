# Does the market's "mood" persist from one block of hours to the next? The plan (round 4, mood; Nov 26 2026)

Written and committed before any mood number of this study was computed. Anything added later is marked "added
after", with the reason.

## The question

The stability study (`round4/stability/RESULTS.md`) found that the never-graduate score is really a "rug or moon"
score: its high-score coins either crash before graduating or pump hard after it. On the old days (Aug 10 - Oct 6) the
high-score buys lost (about -15% a buy); on Oct 7 - 16 they won (about +24% a buy). By day, the correlation between
A's score and a graduate's return swung from -0.31 to +0.30 inside the old days too. So the sign of "risky coins pay"
may flip often, not once.

- **Q1 (persistence):** does a block's mood predict the next block's mood?
- **Q2 (use), only if Q1 passes its rule below:** can a bot that knows the last block's mood do better by keeping the
  high-score coins in hot spells and skipping them in cold ones?
- **Q3, only if a Q2 rule clears its bar:** a frozen spec for a flag-only forward paper test. Spec only.

If Q1 fails, the study says so plainly and stops there (no Q2, no Q3).

## What was seen before this plan (so it can't be called a finding)

- Everything in the stability study's RESULTS.md (lifts, the cost split, the jackpots, the daily correlation range
  -0.31 to +0.30 for A on Sep 21 - Oct 6, every fresh day positive +0.20 to +0.67), the regime study's RESULTS.md
  (10 pre-stated + 79 search + 4 post-hoc = 93 scored variants, nothing cleared; H10's working part was the rule's own
  recent results; day-to-day correlation of the rule's result +0.21), SD300's registration, r2-nevergrad's results.
- The brief's figures: high-score buys about -15% a buy on the old days and +24% on the fresh days.
- While building the data (before this plan was committed): the build's own check lines (eligible buys per period and
  their known means, -3.69% / +9.36%; the walk-forward lifts st_wf.py reprints, all published). No block, hour or
  within-day number of returns was looked at. Counts and timings (how many buys a block holds, when outcomes become
  known) are mechanism and may be looked at; the rules below were fixed before them anyway.
- My expectation going in: a 3-hour block holds about 3 high-score buys, and one buy's return spreads by tens of
  points, so a block's mood may be mostly noise. I expect Q1 to fail at 3 h and 6 h and to be hard to read at 1 day
  (the regime study's lesson: 58 days hold few clear switches). The rules are fixed so this can be wrong.

## Data and blinding

- Trigger days Aug 10 - Oct 16 2026 only: 48 old days (Aug 10 - Oct 6) and 10 fresh days (Oct 7 - 16, spent research
  data). `QLAB_HOLDOUT_FROM=2099-12-31 QLAB_FINAL_EXAM=1` (the latter only to unlock the spent fresh days). Every
  script refuses a day on or after Oct 17. 10 calendar days are missing from the data (Aug 13, Sep 4 - 8, Sep 19 - 20,
  Oct 2 - 3).
- The data folder `/home/user/claudebot-data-combined`, mirrored under `cache/data/` (links only), where
  `qlab.build_outcomes` and `qlab.build_look_prices` write. Nothing is written into the shared folder.
- The buys, the features and the scores come from the stability study's own builders (`st_data.py outcomes`,
  `features`, `adopt`; `st_wf.py`), run unchanged against this folder's cache (`md_data.py`). Check: 2,835 old
  eligible buys at -3.69%, 681 fresh at +9.36%.
- Pool swaps on the chain clock wherever a pool is read (the farmers inside the builders: `qlab.pools(clock="chain")`).
- Nothing about coins triggered or graduated on or after Oct 17, no journal, no SD300 row, no live result. The only
  post-Oct 17 number that may appear is test T's logged base line (-5.0% a buy). If anything else crosses the screen
  it goes in `research/EXPOSURE_LOG.md` the same day.

## Definitions (fixed now)

- **Buys:** the certification's eligible buys of today's rule (qlab's `eligible`), D = the decision time keyed by
  (mint, day) (`score_fresh.decisions`). `ret` = the shadow book's net % at the audited costs; `ret_look` beside it
  (Q2 only).
- **The score: (e)**, the one the live bot computes on every buy today (SD300): the frozen model
  `round2/sd300_model.json`, cut at the 70th percentile of the previous 7 days' eligible buys' scores (rolling,
  causal). On the fresh days the registered run's own scores and flags (`st_data.py adopt`, as the stability study).
  **High-score** = (e) flags the buy (score above its cut); **low-score** = the rest. A buy with no cut yet (the very
  first buys) is in neither group and is always kept. On the old days the frozen model is in sample (fitted there,
  for sudden death, not for returns).
- **Reference lines (Q1 only, never in a gate or a rule):** A's frozen flag (`A_skip`; the registered run's on the
  fresh days), and the old walk-forward (e) flag (`e_wf_skip`, st_wf.py (i): out of sample, Aug 17 - Oct 5 only).
- **When an outcome is known:** at the shadow book's sale, `exit_ts`, plus 60 s (`known_ts`). A graduate is sold at
  g+30 s (under 1.1x) or at g+294-306 s; a never-graduate when it is sold on the curve (the 2 h time stop or earlier).
  The bot learns its own result at that sale.
- **Blocks** (daytime only; the night skip is on, so no buy is decided 00:00 - 06:00 UTC). Three lengths, fixed now:
  - **3 h**: 06-09, 09-12, 12-15, 15-18, 18-21, 21-24 UTC (6 a day);
  - **6 h**: 06-12, 12-18, 18-24 UTC (3 a day);
  - **1 day**: 06-24 UTC (the 18 daytime hours).
- **A block's mood K(b)** = the mean `ret` of the high-score buys whose outcome became known in the block's window,
  minus the mean `ret` of the low-score buys whose outcome became known in it. The window of block b runs from the
  end of the block before it (exclusive) to the end of block b (inclusive), and the first block of a day opens at
  00:00 UTC, so outcomes that become known in the night count in the next morning's first block. So every buy counts
  in exactly one block, and **K(b) uses only outcomes known before b's end**: it is known when b ends. A block's mood
  is defined when its window holds at least 2 high-score and 2 low-score outcomes; otherwise it is missing.
  An outcome known on a day missing from the data is dropped from K (its buy still counts in Q2).
- **Hot / cold:** K > 0 is hot (the risky coins paid better than the rest), K < 0 is cold.
- **Consecutive blocks:** b and the next block on the clock: the next block the same day, or for a day's last block
  the first block of the next calendar day, if that day is in the data. Pairs never cross a missing day or the
  Oct 6 -> Oct 7 switch from the old pack to the fresh one. Both moods must be defined.
- **A buy's state (Q2):** the mood of the last completed block before its decision: K(b-1) for a buy decided in
  block b (by D's UTC clock), b-1 being the block before b as defined just above. Undefined (missing mood, missing
  day, the first day) means no state.
- **The realised gap U(b)** (for the "usable link" line only): the same difference of means over the buys DECIDED in
  block b (their outcomes are hindsight). It is what a rule acting in block b gains or loses from the score.
- **Periods:** old = Aug 10 - Oct 6, fresh = Oct 7 - 16. **Weeks:** ISO weeks, the week of Oct 5 split by period.

## Q1: persistence (for each block length; each period apart and pooled)

The measures:
1. **Lag-1 Spearman** of K(b) with K(b+1) over consecutive pairs (the primary statistic; ranks, so one jackpot
   block can't carry it). **Pooled:** each block's mood is turned into its rank within its own period first, so the
   old-to-fresh level shift (the one big switch everyone already knows) cannot create "persistence".
2. **Lag-1 Pearson** (beside).
3. **Sign agreement:** the share of consecutive pairs with the same sign (hot-hot or cold-cold), against its value
   under the nulls.
4. **The usable link:** Spearman of K(b) with U(b+1) (the mood a bot knows, against the gap of the buys it then makes).
5. **Switches:** how many consecutive pairs change sign, the blocks defined, and the mean run length (blocks and
   hours), per period and in all.

The nulls (each keeps the blocks' own mood values and breaks their order; 10,000 draws, seed 7; one-sided, for
persistence, P = (1 + draws at or above the real value) / (1 + draws)):
- **N1, block-order permutation:** the moods shuffled among the period's defined blocks (pooled: within each period
  apart), the pair structure kept. For the usable link, K is shuffled and U kept in place. Sign agreement gets its P
  from the same draws.
- **N2, circular shift:** the period's defined moods in time order, each pair (i, i+1) replaced by (i, i+1+s) with s
  wrapping around, for shifts s from one day's blocks (6, 3, 1) to n - 1 - one day's blocks. A period alone uses
  every allowed shift; pooled draws a random shift for each period. This keeps any slow drift inside each series.

**The rule for Q1 (decides whether Q2 runs), at each block length:**
- persistence holds at a length if **all** of:
  - the pooled within-period lag-1 Spearman is above 0 with **N1 P < 0.05 / 3** (three lengths);
  - **N2 P < 0.05 / 3** (pooled);
  - the lag-1 Spearman is above 0 in the old period and in the fresh period, each alone (direction only).
- Q2 runs only for the lengths where it holds. If it holds at none, **Q1 fails and the study stops**.

**Diagnostics (reported, not part of the rule, not variants):**
- **Is there a mood at all (heterogeneity):** the spread (variance) of K across a period's blocks against the same
  with the buys' outcomes moved at random among the period's blocks (each keeps its flag and return; the number of
  high and low outcomes in each block kept). 2,000 draws. Beside it, the share of the spread beyond sampling noise:
  1 - mean(SE^2) / var(K), SE^2 = var_high / n_high + var_low / n_low inside each block.
- **Power (could this data see a real mood?):** the high-score buys' returns shuffled among the period's high-score
  buys, and the low-score buys' among the low-score ones (any real mood removed; the timing of each outcome kept), then
  a made-up mood added to the high-score buys by their decision block: an AR(1) series on the 3-hour grid (daytime
  blocks in order) with persistence 0.8 a block (a half-life of about 9 hours) and a spread (SD) of 5, 10 and 20 points;
  a 6-hour or day block's buys get their own 3-hour block's value. 200 made-up histories each, 500 N1 draws each: the
  share where the pooled N1 P is under 0.05 / 3.
- **Reference lines:** the same Q1 measures for A's flag and for the old walk-forward (e) flag.
- **The mood's level by period** (the mean K) is shown, because the old-to-fresh shift is the known big switch.

## Q2: the use (only at the lengths where Q1 holds; at most 2 rules each, scored once)

- **R1, cold -> skip the risky coins:** a buy whose state is cold (K(b-1) < 0) is skipped if it is high-score.
  Everything else is kept.
- **R2, hot -> only the risky coins:** a buy whose state is hot (K(b-1) > 0) is skipped if it is low-score.
  Everything else is kept.

Each rule, at each length where Q1 held, is scored once on all 58 days:
- **lift** = the kept buys' mean minus all buys' mean (points a buy), on `ret`; `ret_look` beside it;
- **the random-skip null:** the rule's skip flags permuted within each UTC day of D (the same share skipped each day),
  10,000 draws, seed 7: P = the share whose lift reaches the real one (SD300's read's way);
- **the timing null:** the block states (missing ones included) shuffled among the period's blocks that hold buys (each
  block's buys and flags kept), 10,000 draws: P = the share whose lift reaches the real one. This asks whether knowing the mood helps, beyond what the
  score alone does (on the old days, skipping high-score buys gains in sample regardless of mood);
- the 90% interval of the lift, resampling whole days (2,000, seed 7, ratio of sums); the lift without the top 1% of
  buys; weeks up (within-week lift); the kept share and the kept buys' own mean; the old and fresh periods apart;
  beside it the always-skip line ((e) itself, the same buys) for reference;
- **a walk-forward** over the variants scored (the rules, and the lengths if more than one passed): each ISO week from
  the second on uses the variant with the best lift on the weeks before it; the stitched lift with the random-skip
  null.

**The bar** (a rule clears only if all hold):
- **P < 0.05 / k** on the random-skip null **and** on the timing null, with k = every Q2 variant scored (rules x lengths)
  + 1 for the walk-forward;
- the lift without the top 1% above 0, the `ret_look` lift above 0, and the lift above 0 in the old and the fresh
  period each.
- Context, not the bar: the regime study tried 93 variants ("when to trade") and nothing cleared; P is also shown
  against 0.05 / (93 + k).

## Q3 (only if a rule clears)

A frozen spec for a flag-only forward paper test the live bot could run: what it computes live, from which journal
fields, when it reads. Spec only: no build, no change to the bot or to a registered test (the owner's call).

## Variants allowed

- Q1: 3 block lengths (its rule corrects for 3). The reference lines and diagnostics are descriptive.
- Q2: at most 2 rules x the lengths that pass (at most 6), + 1 walk-forward: at most 7.
- Nothing else is scored. Any extra look is added after, marked, and counted.

## Traps to check

- **The future in the state:** a buy's state uses only outcomes known before its block began (known_ts at or before
  the previous block's end), never its own or a later buy's.
- **The one big switch:** pooled numbers use within-period ranks and within-period nulls, so the old-to-fresh shift
  can't pose as persistence.
- **The score alone:** the timing null separates "the mood helps" from "skipping high-score buys helps" (in sample on
  the old days).
- **Jackpots:** ranks for Q1, the lift without the top 1% for Q2.
- **ret against ret_look** in Q2.
- **Missing days and data holes:** no pair across a missing day; blocks with too few outcomes are missing, not zero.
- **The blinding edge:** the fresh pack leaves out coins still trading in the 2 h before Oct 17 00:00, so Oct 16's
  last block is cut; kept as the earlier studies did, named as a limit.

## Files (planned)

- `md_common.py` (setup), `md_data.py` (the data through the stability builders), `md_q1.py` (Q1 and its
  diagnostics), `md_q2.py` (only if Q1 passes), `out/` tables, `RESULTS.md`.
