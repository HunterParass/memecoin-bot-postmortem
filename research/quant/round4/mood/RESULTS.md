# Does the market's "mood" persist from one block of hours to the next? (round 4, mood; Nov 26 2026)

The stability study found that the never-graduate score is a "rug or moon" score: its high-score coins either crash
before graduating or pump hard after it, and which one wins flipped between the old days and Oct 7 - 16. This study
asked whether that flip has a rhythm a bot could follow: if the risky coins paid in the last few hours (a "hot" block),
do they keep paying in the next block? The plan was committed before any mood number (`PLAN.md`, 26886d2). Data: the
58 pre-blind days, Aug 10 - Oct 16. Nothing on or after Oct 17 was read.

## The answer

1. **Hour to hour: no.** A 3-hour or 6-hour block's mood (did the high-score coins beat the rest?) said nothing about
   the next block's (correlation +0.06 and +0.08; random reshuffles do as well 1 time in 5 or 6). The mood changed
   sign about as often as a coin flip: 72 switches in 165 block pairs at 3 h, 57 in 123 at 6 h. At that scale a
   block's mood is almost all noise: it holds about 3 high-score buys.
2. **Day to day: yes by the pre-stated rule, but not the kind a bot can use.** Yesterday's mood did predict today's
   (correlation +0.31, P 0.006; 17 switches in 52 day pairs). But it only shows with the score fitted on those same
   old days. With the week-by-week score (one that never saw the days it scores) it vanishes (-0.03). And what
   carries over is how many sudden deaths the score catches, not whether the risky coins' graduates moon (+0.05).
3. **Can a bot use it? No rule cleared the bar.** "After a cold day, skip the high-score coins" made +1.97 points a
   buy over buying everything, but handing it a random other day's mood worked almost as well (P 0.049, the bar was
   0.017). Its gain is the score itself plus the one big September-to-October switch, not knowing yesterday. "After
   a hot day, buy only the high-score coins" lost (-0.30).
4. **How sure:** fairly sure there's no usable hours-scale mood big enough to see here, and that the day-scale one
   isn't worth trading. Not sure about a small or slow mood: this data would catch a 10-point mood under 1 time in 10.
5. **What it means:** nothing to build, no paper-test spec, no change to the bot or SD300. The rug-or-moon flip looks
   like a slow change of market (one big switch), not a mood that flips by the hour that a bot could ride.

## How it was done

- **Buys:** the certification's eligible buys of today's rule on the 58 days: 2,835 old (Aug 10 - Oct 6) at -3.69% a
  buy and 681 fresh (Oct 7 - 16) at +9.36%. They were rebuilt with `qlab.build_outcomes` in a link mirror of the
  combined data folder (`cache/data`), using the stability study's own builders unchanged (`md_data.py` runs
  `st_data.py` and `st_wf.py` against this folder's cache).
- **The score: (e)**, the one the live bot computes on every buy today (SD300): the frozen model, cut at the 70th
  percentile of the previous 7 days' buys' scores. On the fresh days the registered run's own scores and flags. 30%
  of buys are high-score. On the old days the frozen model is in sample (it was fitted there, for sudden death).
  The walk-forward check reproduces the published old numbers exactly ((e) +4.41 / +4.52, A +4.83 / +4.70;
  `out/wf_check.md`).
- **The mood of a block** = the high-score buys' mean return minus the low-score buys' mean return, over the buys
  whose outcome became known in that block. An outcome is known at the bot's own sale plus 60 s: a graduate a median
  7 minutes after the decision, a never-graduate a median 2 hours after (the time stop). Outcomes that became known
  in the night count in the next morning's first block. Each buy counts once. A block needs at least 2 high-score and
  2 low-score outcomes, or its mood is missing.
- **Blocks:** daytime only (06:00 - 24:00 UTC; the night skip is on): 3 h (6 a day), 6 h (3 a day), 1 day.
- **Hot** = the mood is above 0 (the risky coins beat the rest); **cold** = below 0.
- **Persistence** = the correlation of a block's mood with the next block's, on ranks within each period, so the one
  known big switch (old days cold, fresh days hot) can't pose as persistence. Pairs never cross a missing day or the
  Oct 6 -> Oct 7 switch.

## Q1: does a block's mood predict the next block's? (`out/q1.md`, `out/q1_blocks_*.csv`, `out/q1_gate.json`)

The rule fixed in the plan: the pooled rank correlation above 0, with both nulls under P 0.05 / 3 = 0.0167 (N1
shuffles the blocks' order inside each period, 10,000 draws; N2 shifts each period's series by at least a day), and
positive in the old and the fresh period each.

| block | scope | blocks / with a mood | pairs | lag-1 rank r | N1 P | N2 P | same sign (shuffles) | switches | mean run | hot share | rule |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 h | old | 288 / 189 | 138 | +0.041 | 0.291 | 0.247 | 58% (52%) | 58 | 1.7 blocks | 39% | |
| 3 h | fresh | 60 / 39 | 27 | +0.153 | 0.184 | 0.143 | 48% (51%) | 14 | 1.5 | 62% | |
| 3 h | pooled | 348 / 228 | 165 | +0.060 | 0.187 | 0.157 | 56% (52%) | 72 | 1.7 (~5 h) | 43% | **fails** |
| 6 h | old | 144 / 125 | 104 | +0.111 | 0.114 | 0.175 | 56% (52%) | 46 | 1.9 | 38% | |
| 6 h | fresh | 30 / 24 | 19 | -0.114 | 0.614 | 0.579 | 42% (51%) | 11 | 1.5 | 62% | |
| 6 h | pooled | 174 / 149 | 123 | +0.075 | 0.161 | 0.213 | 54% (52%) | 57 | 1.8 (~11 h) | 42% | **fails** |
| 1 day | old | 48 / 48 | 43 | +0.316 | 0.017 | 0.021 | 67% (53%) | 14 | 2.5 days | 35% | |
| 1 day | fresh | 10 / 10 | 9 | +0.280 | 0.123 | 0.222 | 67% (53%) | 3 | 2.5 | 70% | |
| 1 day | pooled | 58 / 58 | 52 | **+0.308** | **0.0062** | **0.0066** | 67% (53%) | 17 | 2.5 days | 41% | **holds** |

- Pearson (on moods centred within each period) agrees: +0.06 / +0.04 / +0.29 pooled.
- **The usable link** (the mood a bot knows at a block's end against the gap of the buys it then makes): 3 h +0.13
  (P 0.049), 6 h +0.10 (0.14), 1 day +0.28 (0.025). Not part of the rule. The 3 h link is weaker than the bar
  (0.0167) and twice the block's own persistence (+0.06): too faint to lean on.
- **The switches the 58 days hold:** 72 sign changes at 3 h, 57 at 6 h, 17 at 1 day. So, unlike the regime study's
  one switch, there are many switches. But at 3 h and 6 h they come as often as a coin flip would make them.

**Is there a mood at all?** The spread of the block mood against the same buys' outcomes moved at random among the
period's blocks (2,000 draws):

| block | period | blocks | mean mood | SD of the mood | typical noise in one block's mood | share of the spread beyond noise | P |
|---|---|---|---|---|---|---|---|
| 3 h | old | 189 | -7.9 | 46.3 | 39.3 | -0.05 | 0.79 |
| 3 h | fresh | 39 | +16.8 | 43.8 | 34.9 | +0.13 | 0.25 |
| 6 h | old | 125 | -8.4 | 35.9 | 32.4 | -0.15 | 0.72 |
| 6 h | fresh | 24 | +12.8 | 40.3 | 31.6 | +0.02 | 0.16 |
| 1 day | old | 48 | -10.4 | 26.0 | 20.7 | +0.23 | 0.11 |
| 1 day | fresh | 10 | +10.5 | 32.8 | 17.6 | +0.70 | 0.004 |

- At 3 h and 6 h the block moods spread no more than chance would spread them. A block holds about 3 (3 h) or 6 (6 h)
  high-score outcomes, and one buy's return swings by tens of points.
- The level moved with the period, as known: the high-score buys trailed the rest by ~8-10 points a block on the old
  days and led by ~10-17 on the fresh ones.

**Power** (pre-stated; real mood removed by shuffling, then a made-up mood that persists 0.8 a 3-hour block added to
the high-score buys; 200 histories each; caught = the rule's pooled N1 line under 0.0167):

| made-up mood's SD | 3 h | 6 h | 1 day |
|---|---|---|---|
| 5 points | 1% | 2% | 3% |
| 10 points | 6% | 8% | 4% |
| 20 points | 33% | 34% | 10% |

So a "no" at 3 h and 6 h means "no mood big enough to see". A real hours-scale mood of 10 points (a big edge for a
filter) would be missed more than 9 times in 10. The made-up mood is an hours-scale one, so this table says little
about the 1-day line.

**Reference lines** (not in the rule):

| score | 3 h pooled r (P) | 6 h pooled r (P) | 1 day pooled r (N1 P, N2 P) |
|---|---|---|---|
| A, frozen (in sample on the old days) | +0.087 (0.10) | +0.052 (0.22) | +0.306 (0.0065, 0.0070) |
| (e) walk-forward, old days only (out of sample, Aug 17 - Oct 5) | +0.065 (0.24) | +0.009 (0.43) | **-0.034 (0.52, 0.54)** |

## Added after the plan: what carries the day-level persistence (`md_extra.py`, `out/extra.md`)

Added because the out-of-sample reference line disagreed with the in-sample score. Descriptive only; none of it is a
candidate.

**The days, or the flags?** (1-day blocks, old days)

| score | days | lag-1 rank r | N1 P | N2 P |
|---|---|---|---|---|
| (e) frozen | all 48 | +0.316 | 0.017 | 0.021 |
| (e) frozen | the walk-forward's 42 | +0.365 | 0.009 | 0.049 |
| **(e) walk-forward** | the same 42 | **-0.034** | 0.52 | 0.54 |
| A frozen | the same 42 | +0.325 | 0.013 | 0.073 |
| **A walk-forward** | the same 42 | **-0.058** | 0.57 | 0.61 |

- It is the flags, not the days. The frozen and walk-forward (e) flags agree on 84% of those 2,446 buys. The frozen
  one is sharper on these days, because it was fitted on them: sudden deaths are 17.4% of its flagged buys against
  6.0% of the rest (walk-forward: 14.4% / 6.5%).

**Which side of the mood persists?** (frozen (e), 1-day blocks, both periods, ranks within period)

| day-level gap, high-score minus low-score | lag-1 rank r | N1 P | old / fresh |
|---|---|---|---|
| the mood (mean return) | +0.308 | 0.006 | +0.32 / +0.28 |
| graduates only: mean return (the "moon" side) | +0.053 | 0.26 | +0.03 / +0.16 |
| never-graduate share | +0.177 | 0.057 | +0.25 / -0.14 |
| sudden-death share (the "rug" side) | **+0.360** | 0.0015 | +0.35 / +0.41 |

- What persists from day to day is how strongly the high-score buys are loaded with sudden deaths, not how much their
  graduates make. The idea was that the moon side flips and could be followed; it doesn't persist.

## Q2: can a bot use it? (only at 1 day, where Q1's rule held; `out/q2.md`, `out/q2.json`)

- **R1** (after a cold day, skip today's high-score buys).
- **R2** (after a hot day, skip today's low-score buys, i.e. buy only the risky coins).

Yesterday means the last completed day block. Its mood was known for 88% of buys and cold for 45%.

k = 3 (2 rules + the walk-forward), so the bar is P < 0.0167 on the random-skip null **and** on the timing null (each
day's mood handed to a random other day of the same period). Context: with the regime study's 93 "when to trade"
tries counted too, the line would be P < 0.0005.

| rule | skipped | lift (90%) | w/o top 1% | ret_look lift | P random skip | P timing | kept mean (all -1.16) | weeks up | old / fresh lift | clears? |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 cold -> skip risky | 13.7% | +1.97 (+0.80 to +3.36) | +2.15 | +2.10 | 0.0004 | **0.049** | +0.81% | 7 of 10 | +2.17 / +0.31 | **no** (timing) |
| R2 hot -> only risky | 30.3% | -0.30 (-1.59 to +1.03) | -1.09 | -0.23 | 0.099 | 0.295 | -1.46% | 5 of 8 | -0.33 / +3.47 | **no** |
| (e) always (reference) | 29.8% | +1.11 (-0.70 to +3.06) | +1.47 | +1.09 | 0.049 | - | -0.06% | 6 of 11 | +2.96 / -6.32 | - |

Each period apart:

| rule | period | buys | skipped | lift (90%) | ret_look | P random skip | all | kept |
|---|---|---|---|---|---|---|---|---|
| R1 | old | 2,835 | 15.2% | +2.17 (+0.85 to +3.70) | +2.34 | < 0.001 | -3.69 | -1.52 |
| R1 | fresh | 681 | 7.3% | +0.31 (-1.35 to +1.89) | +0.26 | 0.57 | +9.36 | +9.68 |
| R2 | old | 2,835 | 26.7% | -0.33 (-1.73 to +0.92) | -0.17 | 0.76 | -3.69 | -4.02 |
| R2 | fresh | 681 | 45.4% | +3.47 (-0.44 to +11.14) | +3.35 | 0.001 | +9.36 | +12.84 |
| (e) always | old | 2,835 | 28.5% | +2.96 (+1.24 to +4.82) | +3.01 | < 0.001 | -3.69 | -0.73 |
| (e) always | fresh | 681 | 35.2% | -6.32 (-9.82 to -2.16) | -6.51 | 0.9995 | +9.36 | +3.04 |

- **Why R1 looks good and still fails.** Random-mood days give R1 +1.08 on average (its real +1.97 is 0.9 above
  that). Two things carry it, and neither is "knowing yesterday": (1) on the old days, skipping high-score buys gains
  anyway, in sample (the always-filter line: +2.96); (2) the fresh days were mostly hot (70%), so R1 rarely skipped
  there and missed the filter's -6.32. That is the one big switch again, which the timing null keeps.
- **With out-of-sample flags** (added after; the old walk-forward's 42 days): R1 +3.03 (timing P 0.36) against the
  always-filter's +4.41. With honest flags, yesterday's mood made the filter worse, not better.
- **Walk-forward** (each week uses whichever rule did better on the weeks before; Aug 17 on): it picked R1 in 9 of 10
  weeks; lift +2.12 (+0.83 to +3.55), w/o top 1% +2.36, ret_look +2.31, random-skip P 0.003, old +2.27, fresh +0.31.
  That is R1's result again, so it adds nothing beyond R1's failed timing test.
- **Verdict:** nothing clears. **Q3 (a paper-test spec) is not written**, as the plan said.

## Honesty

**Variants.** Q1: 3 block lengths (its rule corrects for 3). Q2: 2 rules at 1 length + 1 walk-forward = k 3. Not
variants: the reference lines, the heterogeneity and power checks, and the added-after lines (5 Q1 lines, 2 R1 lines
on old days, 4 side lines). None of them is a candidate. Had the 2 added R1 lines been counted, k would be 5 and the
bar 0.01: R1 fails either way. Context: the regime study scored 93 "when to trade" variants (10 pre-stated + 79
search + 4 post-hoc) and nothing cleared. This study adds 3 scored variants to that family.

**Seen before the plan** (stated in PLAN.md): the stability and regime write-ups, the brief's figures, and the
build's check lines (eligible means, the published walk-forward). No block or within-day return. My stated
expectation was "fails at 3 h and 6 h, hard to read at 1 day". The 1-day line passing the rule was not expected. It
was then examined with checks added after (below), not re-ruled.

**Traps checked:**
- **The future in the state:** a buy's state uses only outcomes known at or before the previous block's end (the
  sale + 60 s), never its own or a later buy's. 85% of outcomes are known inside their decision's own 3-hour block.
- **The one big switch:** ranks and nulls within each period; the pooled line can't be made by the old-to-fresh
  level change. The timing null keeps each period's share of cold days, which is how it exposes R1.
- **The score alone:** the timing null separates "the mood helps" from "skipping high-score buys helps".
- **In sample:** the frozen (e) is fitted on the old days. This is the trap that carried the day-level line (the
  walk-forward reference, then the added check).
- **Jackpots:** ranks in Q1; without the top 1% in Q2 (R1 +2.15).
- **ret against ret_look:** both in Q2 (45 buys, 40 old and 5 fresh, have no look price; they are left out of the
  ret_look lines only).
- **Missing days:** no pair or state across the 10 missing days. 6 outcomes became known on a missing day and were
  dropped from the moods (their buys still count in Q2).
- Pool swaps on the chain clock inside the builders (farmers). The fresh days use the registered run's flags. My
  recomputation differed on 4 of 681 (e) flags, through the known tie column `x_overlap_top5_dead`.

**Changes after the plan** (each added after, with its reason):
1. *`md_extra.py`*, because the out-of-sample reference line disagreed with the in-sample score at 1 day.
   Descriptive only.
2. *ret_look with missing values:* the first Q2 run printed "nan" for ret_look. The fix leaves the 45 buys without a
   look price out of the ret_look lines only. It also gave each null its own random stream, so a change to one line
   can't move another's draws. First run: R1 random-skip P 0.0004, timing P 0.056; R2 0.098 / 0.297. After: 0.0004 /
   0.049; 0.099 / 0.295. No verdict changed.
3. *Pearson* is computed on moods centred within each period, for the same reason as the ranks (a clarification of
   "Pearson beside").
4. *2 decisions fell just before 06:00 UTC* (D is the earlier of the look and the priced entry less 2 s). They go to
   the day's first block, as the code's rule says. The plan said no buy is decided at night; these two are seconds
   early.
5. *1 buy has no (e) cut* (the very first). It is in neither group and is always kept, as planned.

## Limits

- **Small blocks.** A 3-hour block holds ~3 high-score outcomes and a 6-hour one ~6. The power check shows only a
  big mood (SD ~20 points) had a fair chance to be seen. "No" here means "not big enough to see in 58 days".
- **The day line rests on an in-sample score.** On the fresh days, where the frozen score is out of sample, the
  daily persistence is +0.28 on 9 pairs (P 0.12): consistent with either answer.
- **One big switch.** The old days were mostly cold and the fresh mostly hot. Every Q2 gain leans on that single
  change, which this data can't repeat.
- **The blinding edge:** Oct 16's last hours are cut by the fresh pack's edge (coins still trading in the 2 h before
  Oct 17 left out), as in the earlier studies.
- **The old pack's own data holes** sit inside some old days, so a few blocks are thin for reasons that have nothing
  to do with the market.
- Nothing here says anything about Oct 17 on.

## Files

- `PLAN.md`: the plan, committed before any mood number (26886d2).
- `md_common.py`: setup (the mirror, the lab, the paths), and how the stability builders are reused.
- `md_data.py`: `outcomes`, `features`, `adopt` (the stability study's `st_data.py`, unchanged), `wf` (`st_wf.py`,
  unchanged -> `out/wf_check.md`), `buys` (-> `cache/buys.parquet`: the eligible buys with D, the outcome's known
  time, the flags).
- `md_q1.py` -> `out/q1.md`, `out/q1_blocks_3h.csv`, `out/q1_blocks_6h.csv`, `out/q1_blocks_1d.csv` (every block's
  counts, means, mood K and realised gap U), `out/q1_gate.json` (every number, the rule's verdict).
- `md_q2.py` -> `out/q2.md`, `out/q2.json`.
- `md_extra.py` (added after) -> `out/extra.md`, `out/extra.json`.
- `cache/` (git-ignored, ~11 MB plus the links): `pop.parquet`, `wf_i.parquet`, `wf_ii.parquet`, `buys.parquet`, the
  logs, the mirror.

## How to rerun

From this folder, with `/home/user/ClaudeBot/.venv/bin/python`. The scripts set `QLAB_DATA` to `cache/data` (a link
mirror of `/home/user/claudebot-data-combined`), `QLAB_HOLDOUT_FROM=2099-12-31` and `QLAB_FINAL_EXAM=1` (the latter
only for the spent Oct 7 - 16).

1. `md_data.py outcomes` (~6 min), `md_data.py features` (~12 min, ~2-3 GB), `md_data.py adopt`, `md_data.py wf`
   (~2 min), `md_data.py buys`.
2. `md_q1.py` (~1.5 min with the power check; `--no-power` ~5 s), `md_q2.py` (~25 s), `md_extra.py` (~10 s).

## Blinding and exposure

- Every day read is Aug 10 - Oct 16. No outcome becomes known on or after Oct 17 00:00 (checked: 0 buys). The
  scripts refuse a later day.
- No journal, no SD300 row, no live result was opened. The only post-Oct 17 number mentioned is test T's logged
  base line (-5.0% a buy), in PLAN.md's context only.
- The assigned reading (the regime study's write-up) shows post-Oct 17 mechanism counts already on record. Logged in
  `research/EXPOSURE_LOG.md` (Nov 26 row): mechanism only, nothing used.
