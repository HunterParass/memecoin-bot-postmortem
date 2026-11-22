# The regime study: can the bot tell a good stretch of market from a bad one? (Nov 22 2026)

The owner said "Study" (Nov 22). Today's rule made -3.69% a buy on Aug 10 - Oct 6, +9.36% on Oct 7 - 16 and about
-5% since Oct 17 (test T). Is there something the bot can measure before a day, or at its decision, that tells the
good stretches from the bad ones?

Everything here is Aug 10 - Oct 16 (58 days, the spent fresh days included). Nothing after Oct 16 was computed. The
hypotheses were committed before any state was scored (`HYPOTHESES.md`, b9e3971).

## The answer

1. **No usable "when to trade" signal yet.** None of the 10 pre-stated rules passed the bar fixed before scoring.
2. **One lead: H10, a pre-stated mix of eight states of the previous day.** It skips a day when, on average, the
   previous day had a low graduation share, weak results of the rule itself, few triggers, more farms and crowding.
   - Over the 9 scored weeks it kept 49% of the buys, at **+4.20% a buy (90% +0.29 to +8.08)**. All buys made -1.13%.
     The skipped half made -6.28%.
   - The lift was **+5.32 points a buy (90% +2.56 to +8.25)**. None of 2,000 random day skips of the same share
     reached it (p 0.0005), by the day shuffle and by the block bootstrap alike. No shift of the calendar beat it.
   - It missed the bar twice. It kept 49% of buys (the line is 50%). It was up in only 4 of 9 weeks by the
     registered within-week measure (the line is 6). Measured as each week's share of the gain, it was up in 7 of 9.
3. **How sure: not very.** The lead rests on one switch. It skipped the quiet, farm-heavy September (Aug 31 - Sep 27)
   and traded the busier October. Nine weeks hold about one such switch.
   - Even a perfect weekly regime signal would lift only about +3.4 here. That is where random skips land about 1
     time in 200. This data can barely prove a real signal, let alone a weak one.
   - The 79-variant search looks like noise. Its mean lift is +0.10. 42 variants came out up and 37 down. The worst
     (-3.86) is as far out as the best (+3.71).
   - The part of H10 that works is the rule's own recent results and the graduation share. Those are outcomes. Its
     mechanism-only half (triggers, farms, crowd, agent, pool buyers) carries nothing (+1.32, not significant).
4. **Since Oct 17 (mechanism only), the market has been quieter than anything in the 58 days.**
   - Boosted SOL graduations ran ~430-660 a day, against ~590-980 a day in the 58 days.
   - Pool swaps were 14-21% fewer than Oct 7 - 16.
   - More farmed coins, more of the crowd selling into the buyback, and the agent finishing ~20 s sooner.
   - By the pre-stated directions every one of these points to a bad stretch. But the same mechanism half also
     called the good Oct 7 - 16 bad. So mechanism data alone can't say whether Oct 17 - Nov 21 was good or bad.
5. **Proposal: build nothing now.** A frozen spec for a flag-only forward paper test (R1) is at the end, if the
   owner wants one. Expect it to read INCONCLUSIVE for months.

## What was done

- **Buys.** Today's rule: the certification's eligible buys on the 58 days, 3,516 in all. The old days give 2,835 at
  -3.69%. The fresh days give 681 at +9.36%. Both reproduce the earlier reads. Results are `ret` and `ret_look`.
- **Folds.** 9 scored weeks, Aug 17 to Oct 12, 3,127 buys at -1.13%. The week of Aug 10 trains only. Each week's cut
  comes from the weeks before it.
- **States.** Every event is counted from the moment the bot could know it. Pool facts use block times
  (round 3's pool-holes).
  - A graduation share is known 2 h after the 85% (or at the graduation).
  - A graduate's pool facts are known at g + 294-600 s.
  - The rule's own result is known at its exit.
- **The agent.** Found by its PDA. It made 29 buys and 17.58 SOL a graduate, its last at a median 346 s (before Nov 4).
- **Nulls.** Each one re-runs the whole selection.
  - N1, the day shuffle: every day's states come from a random other day. 2,000 draws.
  - N2, the circular shift: the states shifted 7 to 61 days. 55 shifts, so p can't go under 0.018.
  - N3, a block bootstrap of the calendar (blocks of ~7 days). 2,000 draws. Added after the registration and
    reported beside: it keeps the states' persistence with finer p values than N2.

## The pre-stated rules (day level: skip a day whose previous day is in the bad third of all earlier days)

Lift = the kept buys' mean minus all buys' mean, points a buy. Weeks up: the registered within-week lift / each week's
share of the gain (reported beside). The bar: lift +2 or more, interval above 0, N1 p < 0.005, N2 at its floor, 6 of
9 weeks up, half the buys kept, `ret_look` and the lift without the top 1% above 0.

| # | state (good side) | lift (90%) | look | w/o top 1% | kept | kept mean | weeks up | p N1 | p N2 | p N3 | holds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | graduation share (high) | +2.99 (+0.55, +5.59) | +3.51 | +3.28 | 56% | +1.86% | 4 / 6 | 0.0095 | 0.018 | 0.018 | no |
| H2 | graduates holding up (high) | +1.33 (+0.02, +2.80) | +1.40 | +1.11 | 75% | +0.20% | 1 / 5 | 0.150 | 0.054 | 0.152 | no |
| H3 | the rule's own results (high) | +2.72 (+0.72, +4.84) | +3.23 | +3.34 | 65% | +1.59% | 4 / 6 | 0.017 | 0.018 | 0.027 | no |
| H4 | organic triggers (high) | +3.30 (+0.88, +5.76) | +3.85 | +3.63 | 58% | +2.17% | 5 / 6 | 0.0065 | 0.018 | 0.015 | no |
| H5 | late-buyer crowd (low) | -1.69 (-5.29, +1.51) | -1.85 | -0.96 | 44% | -2.81% | 4 / 4 | 0.90 | 0.79 | 0.87 | no |
| H6 | the agent's last buy (late) | -0.87 (-4.09, +2.08) | -1.01 | -0.78 | 47% | -2.00% | 2 / 4 | 0.80 | 0.86 | 0.74 | no |
| H7 | farmed share (low) | +2.16 (-0.82, +5.03) | +2.98 | +2.76 | 50% | +1.03% | 1 / 4 | 0.037 | 0.089 | 0.084 | no |
| H8 | outside pool buying (high) | -0.48 (-3.27, +2.15) | -0.65 | -1.95 | 54% | -1.60% | 3 / 5 | 0.66 | 0.59 | 0.66 | no |
| H9 | weekday (skip Sat, Sun) | -0.22 (-1.43, +0.81) | -0.41 | +0.03 | 80% | -1.35% | 2 / 3 | 0.60 | 0.61 | 0.57 | no |
| H10 | the mix of H1-H8 | **+5.32 (+2.56, +8.25)** | +5.85 | +5.19 | 49% | **+4.20%** | 4 / 7 | **0.0005** | 0.018 | **0.0005** | no |

- Random day skips of a third give a lift of about +2 one time in 20 and about +3 one time in 200 (N1). Under N3
  those lines are about +2.1 to +2.8 and +3.5 to +4.5.
- The crowd (H5), the agent (H6) and outside pool buying (H8) went the wrong way or nowhere.
- The weekend (H9) shows nothing on these 58 days. The live window's weekend LEAD (Oct 2 - Nov 13) doesn't appear here.

### H10 week by week

| week of | all buys | H10 kept | kept buys | skipped buys | right? |
|---|---|---|---|---|---|
| Aug 17 | -2.4% | 54% | +2.0% | -7.6% | yes |
| Aug 24 | -2.4% | 71% | -3.4% | +0.1% | no |
| Aug 31 | -5.2% | 0% | - | -5.2% | yes (skipped a bad week) |
| Sep 7 | +7.2% | 19% | -1.1% | +9.1% | no (skipped a good week) |
| Sep 14 | -14.9% | 0% | - | -14.9% | yes |
| Sep 21 | -12.2% | 31% | -7.9% | -14.2% | yes |
| Sep 28 | -1.7% | 25% | +5.2% | -4.0% | yes |
| Oct 5 | +9.7% | 92% | +11.5% | -11.5% | yes |
| Oct 12 | +7.5% | 74% | +7.1% | +8.9% | about even |

It kept 1,538 buys on 23 of the 52 scored days. Most of its gain is two calls: sit out Aug 31 - Sep 27 and trade
Oct 5 - 16.

## The search (79 variants, counted)

Every state in every window (the previous day, the 24 h or the 6 h before the decision) with two cuts (all earlier
days, or the trailing 14 days), the direction and the skip share (1/4, 1/3, 1/2) chosen on the earlier weeks.

- The best 8: organic triggers, day, absolute +3.71; graduations, 6 h, relative +3.30; the agent's last buy, day,
  relative +3.01; farmed share, 6 h, absolute +2.99; own results, day, relative +2.92; then +2.78, +2.59, +2.37.
- **Judged as a family** (the best of all 89 against the best of 89 in each null draw): N1 p 0.013, N3 p 0.061, N2
  p 0.25. Under N2 the best of 89 random alignments reaches +6.75 one time in 20.
- **The one with steady weeks is a fluke.** "Graduations in the last 6 h under the trailing 14 days' median" was up
  in 7 of 9 weeks, with the same direction chosen in every week. It isn't the hour of the day: it holds inside each
  hour block (+2.8, +3.6, +4.6; `rg_hours.py`). But its neighbours show nothing (24 h +0.58, the previous day -0.87,
  absolute -0.84). It also runs against #157's slow-market lead, where slow hours lost. After 89 tries its own p of
  0.002 means nothing.

## Post-hoc: what carries H10 (4 variants, counted; `rg_posthoc.py`)

| variant | lift (90%) | kept | kept mean | p N1 | p N3 |
|---|---|---|---|---|---|
| P1 the mechanism half (triggers, crowd, agent, farms, pool buying) | +1.32 (-2.40, +4.54) | 34% | +0.20% | 0.149 | 0.202 |
| P2 the outcome half (graduation share, holding up, own results) | +1.97 (-0.18, +4.08) | 62% | +0.85% | 0.064 | 0.079 |
| P3 the three the bot records for free (triggers, graduation share, own results) | +3.57 (+1.22, +6.10) | 58% | +2.45% | 0.0015 | 0.005 |
| P4 H10 cut on the trailing 14 days instead of all earlier days | +1.81 (-0.03, +3.73) | 67% | +0.69% | 0.072 | 0.095 |

- **The mechanism half alone fails.** It kept only 27% and 11% of the two good October weeks. It can't tell the
  good Oct 7 - 16 from the bad September.
- **H10 needs its absolute cut.** Against the trailing two weeks it is weak (P4). So it is a level signal: "the
  market is busier, and the rule has been doing better, than the summer's usual". Such a signal follows slow drifts,
  and three slow drifts are all this data has.

## How little this can prove

- **The regimes are real.** A week's mean spreads 8.1 points around the average. Noise alone would give 4.4. So the
  real week-to-week swing is about 7 points. Day to day, the correlation with the next day is only +0.21.
- **The ceiling is low.** Knowing each week's result in advance (one day left out) lifts by +3.44 at 59% kept.
  Knowing each week's worst third of days in advance lifts by +4.48.
- **Power** (`rg_power.py`, 1,000 synthetic states). A state that tracks the week's regime perfectly gets a median
  lift of +3.44. That barely clears random skips' 1-in-200 line (+3.33). At a correlation of 0.6 with the regime it
  clears it 12% of the time; at 0.4, 5%.
- **The bar I wrote can't be met by a weekly signal.** A perfect weekly signal is constant inside a week, so its
  within-week lift is zero. It fails the "6 of 9 weeks up" line 1,000 times in 1,000. So H10's "no" is partly the
  bar's design. Each week's share of the gain (up in 7 of 9 for H10) is the fair version, reported beside.
- **Even so, it is one switch.** The September-to-October turn decides most of every lead here.

## How this differs from the earlier tests

- **Night (#285), weekend (#156, H9 here), slots, levels, busy coins V:** fixed hours or days, or the coin's own
  tape. This study uses the market's measured state.
- **The slow-market skip P (#157):** graduations in the hour before, a fixed cut, on F only. Here: the previous day
  and the 24 h and 6 h windows, absolute and relative cuts, and 58 days with three stretches.
- **filter-ml's market features (#404):** a model per buy on Aug 10 - Sep 13 (4 test weeks), before the bad and the
  good stretches. Here: a day-level "trade only when", new mechanism states (crowd, agent, farms, pool buying,
  opening), all 58 days, and nulls that keep the states' persistence.

## After Oct 17: the mechanism picture (`rg_after.py`; no outcome after Oct 16 computed)

| what | Aug 10 - Oct 6 | Oct 7 - 16 | Oct 17 - Nov 21 | source |
|---|---|---|---|---|
| boosted SOL graduations a day | 590-980 (pack, median ~780) | 630-910 (pack); 620-690 on Oct 14-16 by the agent count | Oct 20 625, Oct 24 558, Oct 25 508, Oct 30 508, Nov 3 664, Nov 6-7 434, Nov 15 ~420 | agent buys / 29 x 86% SOL (FARMED_COINS_NOV08, BOOST_FUTURE_NOV08) |
| PumpSwap buys a day (median) | 10.3M (5 days) | 10.1M | 8.7M (-14%); Oct 26 - Nov 1 7.3M | streppy README |
| PumpSwap sales a day (median) | 12.0M | 11.7M | 9.2M (-21%) | streppy README |
| pump.fun curve trades a day (median) | 4.5M | 4.5M | 4.1M (-8%) | streppy README |
| farmed share of boosted coins | - | 41% (Oct 14-16 census) | 56% (Oct 17 - Nov 7), D 54% Nov 6, 76% Nov 15 | FARMED_COINS, doctor |
| wallets selling into the buyback | median 8 a coin | - | median 14 (12 coins) | BOOST_CROWDING_NOV06 |
| the agent's last buy | 348 s (pack) | 343 s (pack) | 322-327 s since Nov 4 | pack, BOOST_FUTURE, doctor |

- **Every sampled day since Oct 17 sits below the 58 days' bottom quarter of graduations** (702 a day). Oct 16's
  pack count (483) is cut short by the blind's edge and is left out of the ranges above. The pack's
  own count and the agent's count agree on Oct 14-15 (716 vs 688, 628 vs 621).
- The README's counts track ours only loosely. Its pool sales and our triggers correlate +0.60 on the 14 shared days;
  its curve trades and our triggers +0.18. Its counts cover every coin, ours only the trigger coins.
- The farmed-share and crowd figures come from other definitions than this study's. Only their direction is used.

**What the candidates would have done there:**
- **H10** can't be computed after Oct 17: 3 of its 8 parts are outcomes of the rule's coins (blinded). Its 5
  mechanism parts all moved to the bad side. On those alone it would have sat out most days. But that half also sat
  out most of the good Oct 5 - 16, so this says nothing.
- **H4** (organic triggers, cut ~508 a day from the 58 days) has no direct count after Oct 17. If organic triggers
  fell with graduations (-15% to -45% against the 58 days' median), it would have skipped most days.
- Test T's -5% since Oct 17 fits "a quiet market is a bad stretch". We knew it before writing the hypotheses, and it
  is one number. It is not evidence and nothing was tuned on it.

## R1: a frozen rule, if the owner wants a forward paper test (spec only; the owner decides)

**My advice: don't build it now.** The evidence is one switch. A forward test would need two or more new switches to
read. The rule loses anyway, so sitting out needs no rule.

If the owner wants it anyway:
- **What:** a flag on today's rule's buys, like SD300. Each UTC day is TRADE or SKIP. Nothing trades differently.
- **The state at 00:00 UTC, from the previous day** (P3's three parts; the bot already records each, no RPC):
  - `trig`: the scanner's triggers that day;
  - `gs`: of the rule's watched coins that reached 85% (judged once), the share that graduated within 2 h;
  - `own`: the mean result of the rule's buys closed that day (the shadow book; counted, never shown).
- **The rule:** each part z-scored, `trig`, `gs` and `own` high is good, averaged. Skip a day whose average is
  under the 1/3 quantile.
- **Frozen after a warm-up.** The bot's definitions differ from this study's, so the means, the SDs and the cut come
  from the first 28 days after the start. Then they are frozen and hashed. No day before the start is used.
- **The read:** once, at 120 days after the warm-up. GO when:
  - the lift (kept buys' mean minus all) is +2 points a buy or more;
  - it beats a same-share random day skip under a 7-day block bootstrap at p < 0.05;
  - the kept days' own mean is above 0.
  Otherwise NO GO, or INCONCLUSIVE under 1,500 counted buys.
- **Honest odds:** about 17 weeks. At Aug - Oct's pace that holds one or two regime switches. Expect INCONCLUSIVE
  unless the market swings.
- **Label:** P3 was picked after the read (post-hoc). Only the forward test can prove it.

## Variants counted

10 pre-stated + 79 search + 4 post-hoc = **93 scored variants**. Not variants: the two oracles, the power check, the
hour check and P0 (H10 reproduced exactly).

## Blinding and exposure

- No outcome after Oct 16 was computed. The scripts refuse any day on or after Oct 17. The pack has no such day.
- After Oct 17, only counts, amounts and timings were used. Their sources: the streppy README (re-read; logged
  again in research/EXPOSURE_LOG.md, Nov 22), the agent counts and the farmed census (on record), and the doctor's
  lines in ideas.md.
- Known before the hypotheses, as stated in them: the weekly means, the fresh +9.36% and T's -5%.

## Files

- `HYPOTHESES.md`: the pre-stated rules (committed before scoring).
- `rg_events.py`: the mechanism builder (no outcome). Its output: `cache/coins.parquet` and `cache/grads.parquet`
  (ignored by git, ~7 MB, ~6 min).
- `rg_score.py`: the states, the walk-forward, the three nulls, the search and the diagnostics (~9 min, 3
  processes). Output: `out/score.json`.
- `rg_posthoc.py` (`out/posthoc.json`), `rg_hours.py`, `rg_power.py` (`out/power.json`).
- `rg_after.py`: the post-Oct-17 mechanism picture. Outputs: `out/after.json` and `out/streppy_readme_counts.csv`.
- Run with `QLAB_DATA=/home/user/claudebot-combined QLAB_HOLDOUT_FROM=2099-12-31 QLAB_FINAL_EXAM=1`.
