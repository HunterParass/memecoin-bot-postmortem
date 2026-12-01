# Round 9, score: can a graded 0-100 score tell good BOOST buys from bad ones? (Dec 1 2026)

## The answer

1. **No, not on the data we can use.** Five scores were fixed before any result was read. None of them passed. On
   the bot's own daytime buys of Oct 2-16 (493 buys), skipping each score's lowest 20% or 30% never beat a random
   skip of the same size clearly enough. The best P was 0.046; the bar was 0.01.
2. **The two learned models flipped.** The "will it graduate" model and the "jackpot vs death" model pointed the
   wrong way in Oct 2-8 and the right way in Oct 9-16. Earlier studies found the same flip.
3. **Two simple scores pointed the right way in both weeks, but weakly.**
   - A hand-made "harsh" score: 100, minus 20 for each warning sign (over 1 h old, 10%+ below its high, the bot's
     graduation model's bottom third, top 10 holders own 35%+, the creator has a rug on record).
   - A sum of the few features whose direction held in the training weeks.
   - Their 20-30% skips beat a random skip by about +2 to +3 points a trigger. Against keeping every buy that is only
     about +0.5 to +1.3. This data can only see about +3 to +3.7. And some of the harsh score's signs were first
     spotted on these same weeks. So: not proven.
4. **At spotting coins that never graduate,** the harsh score gets an AUC of 0.60 (95%: 0.52 to 0.70). The other four
   get 0.49 to 0.54, where 0.5 is a coin flip.
5. **Answering it would take about 4x the buys:** ~2,000 of the bot's daytime buys, over 4+ separate weeks. Six weeks
   have passed since Oct 17, so the locked buys are likely about that size. They stay locked: nothing passed, so no
   test was registered.

**What it means for the owner:** every buy keeps its pass/fail score of 100. The harsh score could later be shown on
trade messages as information only (below). It is not good enough to skip or shrink buys. No rule can change before
certification test 3 reads anyway (~Jan 29, 2027).

**Next action for you: none.**

## How it was done

- **Data:** `research/shadow_oct16.csv` only (triggers Sept 25 - Oct 16; the loader refuses Oct 17 or later).
  `research/shadow_oct2.csv` is a subset of it (all 461 of its triggers are in it), so it was not used.
- **The buys judged (primary):** the bot's own look decisions that passed the rule (decision class "bought" or
  "account"), daytime (06-23 UTC, since the bot skips the night). The result of a buy is the bot's own exits as the
  shadow book scores them (`policy_ret_pct`, else the fixed sale).
- **Walk-forward by week:** W1 Sept 25 - Oct 1, W2 Oct 2-8, W3 Oct 9-16. Fit on W1, score W2; fit on W1 + W2, score
  W3. The fitted scores learn from every rule buy of the earlier weeks (162, then 780).
- **The test:** skip the bottom 20% (and 30%) of each test week's buys by score. Count "points a trigger": a
  skipped buy counts 0. Compare with 20,000 random skips of the same number of buys on each day. P = the share of
  random skips that did at least as well.
- **The bar (PLAN.md):** P < 0.01 (0.05 / 5 candidates) for the 20% AND the 30% skip, pooled over W2 + W3, AND
  better than random in both W2 and W3 at both sizes.
- **Features:** every feature known at the buy, and when the bot has it, is listed in PLAN.md section 3. The fitted
  scores use the 33 recorded on most buys in every week: the scanner's view at the trigger, pump.fun's coin record,
  the holders and the creator's record at the trigger, and the curve tape before the trigger. The look, crowd, climb
  and insider readings were left out: before Oct 9 they exist on too few buys to fit on.

## Results

### The bar (the bot's own daytime buys; W2 150 buys at +8.2 a buy, W3 343 at +4.1)

Excess = the score's skip minus a random skip of the same size, in points a trigger. "vs all" = against keeping every
buy. Halving the bottom group instead of skipping it gives exactly half the excess, with the same P.

| candidate | skip | W2 excess | W3 excess | pooled excess (P) | vs all | halve | pass |
|---|---|---|---|---|---|---|---|
| C1 stable-sign sum | 20% | +3.65 | +1.03 | +1.83 (0.112) | +0.45 | +0.91 | no |
| | 30% | +5.45 | +1.98 | +3.04 (0.036) | +0.94 | +1.52 | |
| C2 never-graduates model | 20% | **-1.10** | +1.78 | +0.90 (0.300) | -0.06 | +0.45 | no |
| | 30% | **-8.22** | +1.47 | -1.48 (0.775) | -3.05 | -0.74 | |
| C3 jackpot vs death | 20% | **-11.15** | +2.72 | -1.50 (0.815) | -2.32 | -0.75 | no |
| | 30% | **-8.80** | +2.50 | -0.94 (0.686) | -2.20 | -0.47 | |
| C4 margin above the cuts | 20% | **-0.10** | +1.85 | +1.26 (0.187) | +0.19 | +0.63 | no |
| | 30% | +0.64 | +2.32 | +1.81 (0.157) | -0.21 | +0.90 | |
| C5 harsh hand-made | 20% | +2.61 | +1.76 | +2.02 (0.083) | +1.02 | +1.01 | no |
| | 30% | +4.52 | +1.89 | +2.69 (0.046) | +1.31 | +1.35 | |

The excess a random skip reaches 1% of the time (what this data could detect): +2.8 to +3.1 at 20%, +3.5 to +3.7
at 30%.

### The week-by-week sign table (the bot's own daytime buys)

"+" = the skip beat a random skip that week. AUC = spotting the never-graduates (low score), that week.

| candidate | W1 (unfitted only) 20 / 30% | W2 20 / 30% | W3 20 / 30% | AUC W2 / W3 | sign holds? |
|---|---|---|---|---|---|
| C1 stable-sign sum | - | + / + | + / + | 0.59 / 0.51 | yes |
| C2 never-graduates model | - | **- / -** | + / + | 0.43 / 0.53 | **flips** |
| C3 jackpot vs death | - | **- / -** | + / + | 0.44 / 0.54 | **flips** |
| C4 margin above the cuts | + / **-** (-32, 42 buys) | **-** / + | + / + | 0.47 / 0.50 | **flips** |
| C5 harsh hand-made | + / + | + / + | + / + | 0.63 / 0.59 | yes |

### AUCs, W2 + W3 pooled (95% interval, whole days resampled within each week; 0.5 = guessing)

| candidate | never graduates (low score) | jackpot (high score) | result above 0 (high score) |
|---|---|---|---|
| C1 stable-sign sum | 0.538 [0.449, 0.635] | 0.573 [0.437, 0.736] | 0.589 [0.541, 0.640] |
| C2 never-graduates model | 0.502 [0.389, 0.635] | 0.529 [0.428, 0.610] | 0.535 [0.473, 0.592] |
| C3 jackpot vs death | 0.514 [0.439, 0.614] | 0.534 [0.404, 0.618] | 0.567 [0.513, 0.619] |
| C4 margin above the cuts | 0.489 [0.428, 0.554] | 0.614 [0.502, 0.716] | 0.560 [0.515, 0.608] |
| C5 harsh hand-made | 0.602 [0.517, 0.704] | 0.603 [0.543, 0.674] | 0.563 [0.531, 0.589] |

### Lift by score decile (mean result a buy, points; deciles within each week, ~49 buys each; all buys +5.4)

| decile (1 = lowest score) | C1 | C2 | C3 | C4 | C5 | C5 graduated % |
|---|---|---|---|---|---|---|
| 1 | -10.1 | -1.6 | +2.5 | -11.7 | -13.2 | 76 |
| 2 | +5.8 | +2.3 | +19.3 | +10.1 | +1.4 | 78 |
| 3 | -3.5 | +30.0 | +0.3 | +4.0 | -6.5 | 84 |
| 4 | -18.3 | -14.4 | +6.2 | +5.0 | -5.3 | 82 |
| 5 | +7.4 | +14.0 | +7.5 | +2.9 | +5.3 | 86 |
| 6 | +5.9 | +10.2 | -9.8 | -3.4 | +11.2 | 92 |
| 7 | +20.7 | +1.1 | +1.3 | +27.1 | +3.2 | 86 |
| 8 | +7.1 | +7.6 | -0.8 | +9.7 | +11.5 | 90 |
| 9 | +12.5 | +6.5 | +29.9 | +11.5 | +32.8 | 92 |
| 10 | +26.6 | -1.4 | -2.6 | -1.7 | +13.9 | 88 |

C5 has only five levels (40-100 in steps of 20), so its deciles split ties at random. C1 and C5 rise roughly from
bottom to top; C2, C3 and C4 do not. One ~49-buy decile moves by ±15 points on a single jackpot, so the shape is
loose. Graduation and jackpot shares by decile for every score are in `out/results.md`.

### C5's five parts, one by one (descriptive; the bot's own daytime buys)

| part | W1: flagged (n) vs rest | W2 | W3 |
|---|---|---|---|
| over 1 h old | -3.2 (5) vs +44.6 | -13.9 (16) vs +10.8 | -10.0 (39) vs +5.9 |
| 10%+ below its high | -4.2 (6) vs +46.1 | +16.8 (14) vs +7.3 | -13.3 (28) vs +5.7 |
| the graduation model's bottom third | +24.1 (6) vs +41.3 | +1.5 (66) vs +13.4 | -6.8 (124) vs +10.3 |
| top 10 holders own 35%+ | +1.6 (5) vs +43.9 | -15.5 (15) vs +10.8 | -0.7 (39) vs +4.7 |
| the creator has a rug on record | never fired | never fired | never fired |

- The most useful part is the bot's own graduation model, which the bot already scores on every trigger. Its
  bottom third did 12-17 points worse a buy in both test weeks. It flags 36-44% of buys, because its thirds are cut
  on its own training trades.
- "Over 1 h old" agrees in all three weeks. It is SKIP_RULES' lead, found on these same weeks.
- "10%+ below its high" flips (W2 +16.8).
- These parts were not chosen here and none is a new candidate. The bot already follows the graduation model's
  top third as a shadow variant, and its forward read belongs to the blinded data.

### Beside the bar (other populations; reported, never deciding)

| population | C1 20 / 30%: pooled excess (P), weeks | C5 20 / 30% | the others |
|---|---|---|---|
| Rule buys, daytime (A: also coins the bot's look could not buy; 980 buys) | +2.12 (0.006) / +2.87 (0.002), both weeks + | +0.96 (0.173) / +1.77 (0.051), W2 - | C2, C3 flip; C4 P 0.20 |
| The bot's own buys, day and night (584) | +2.29 (0.033) / +2.55 (0.043), both + | +2.81 (0.010) / +3.84 (0.004), both + | C2, C3 flip; C4 P 0.02 / 0.14 |

- C1 would clear the bar on population A, and C5 nearly does on day-and-night buys.
- These were not the pre-set test. Three populations times five scores give more chances for a fluke. Population A
  is not the bot's buys, and the night buys are ones the bot no longer makes.
- They are why C1 and C5 are called leads here, not results.

## Honesty: what was read when, and every candidate tried

- **Before the plan (commit b7a50e5):** column names, row counts by day and decision class, and which features are
  recorded, with their ranges. No result, graduation flag or post-buy column was read.
- **Already known going in:** the earlier studies of this same data (JACKPOT_PREDICTOR, SKIP_RULES and others) had
  been read. So the sign flips and the age / below-high bands were known. C4 and C5 are labelled "not clean out of
  sample" in PLAN.md for that reason.
- **Commit 38b8f1a:** froze `scores.py` (sha256 0995c08387fbcaf93e0914a057b234d12f5d1b97b8d771b6ad269caeb1a2bb0b)
  before any walk-forward run.
- **The first outcome read** was the first run of `walkforward.py`. It was run once more after adding C5's
  descriptive parts table and fixing line lengths. Every number came out the same (the run is deterministic).
- **Candidates tried:** C1-C5, each at 20% and 30%: ten tests, nothing else. Not candidates: the other populations,
  W1 for the unfitted scores, C5's parts.
- **Departures from the plan:**
  - C5's parts table was added after the first run (descriptive only).
  - The decile table is pooled over the two test weeks, as planned.
  - C1 kept 3 features for W2 (minutes_to_buy +, holders_creator_pct -, creator_graduated_seen -) and 4 for W3
    (holders_top1_pct -, holders_top10_pct -, creator_graduated_seen -, tape_top1_share -). Only one feature was
    kept in both folds.
- **Blinding:** nothing on or after Oct 17 was opened. No journal, no other shadow file, no farm or certification
  file. Nothing to log in EXPOSURE_LOG.md.

## Limits

- **Two test weeks, 150 and 343 buys.** If a score's true gain were +2 points a trigger, data this size would pass
  P 0.01 only about 1 time in 5 (see "What data would be needed").
- **Thin training for the first fold.** It fit on 162 rule buys with 16 never-graduates and 10 jackpots. W1 has only
  42 of the bot's own daytime buys. Oct 15 is missing and Oct 16 is a part day.
- **Features left out.** The fitted scores could not use the look, crowd, climb or insider readings: too few rule
  buys had them before Oct 9. The market's pace (graduations and launches in the last hour) is recorded on under a
  quarter of buys.
- **Replayed results.** A result is the shadow book's replay under the bot's exits at the book's costs, not a real
  fill. Costs move every buy alike, so the comparison with a random skip hardly changes.
- **The rule made money these weeks** (+4 to +8 a buy), so any skip costs money unless the skipped buys lose. In a
  losing stretch every skip looks better (round 3's lesson). The random-skip null is there for exactly that.

## What data would be needed

- **About 2,000 of the bot's own daytime buys,** over at least 4 separate weeks. At Oct 9-16's ~50 buys a day that
  is about 6 weeks. With that, a true +2 points a trigger (the size seen here) would pass P 0.01 about 80% of the
  time, and its sign could be checked week by week.
- **The at-buy readings on every buy:** seconds at 85%, the crowd, the climb, the holders at the buy. They have been
  recorded since early October.
- **That data exists:** the bot's buys since Oct 17, still locked. Opening it is a one-time use.
  - No read-once test was built or registered here: the brief allows one only for a candidate that passes.
  - If the owner wants to try C5 anyway, freeze `scores.py`'s `c5_harsh` exactly as committed and register the same
    bar: random skips within each day, both sizes, each week's sign. Read it after certification test 3
    (~Jan 29 2027).
  - It would be a long shot: C5 did not pass here.

## What the score would show on each trade message (information only, if added later)

Today the buy message's second line starts `score 100 | BOOST: 86% of graduation, ...`. With C5 as information
only, it would read:

    PAPER BUY ABC [boost] 0.050 SOL @ $0.0000312
    score 60 (info only) | marked down: over 1 h old, graduation model's bottom third | BOOST: 86% of graduation, ...

- **The number** is 100 minus 20 for each warning sign the bot could see at the buy:
  - the coin was over an hour old when first seen;
  - it was 10% or more below its high;
  - the bot's own graduation model put it in its bottom third;
  - the top 10 wallets held 35%+ of the coins;
  - the creator has a rug on record.
- **The reasons** name each sign that fired. A sign whose reading was missing at the buy takes nothing off and says
  so (e.g. "holders not read").
- **What it means:** a low score is not a reason to skip. It did not prove itself on Oct 2-16. It is a label to
  watch, so a later frozen test can count how the 40s and 60s did against the 80s and 100s.
- **What it would not change:** sizing reads a separate field (confidence, neutral for every BOOST buy), not the
  score. A display-only change would move no trade.
- **Not built here:** no memebot/ edit; the policy fingerprint stays 1eef0f8e. Any such change waits for the
  owner's yes and for test 3's read (~Jan 29, 2027).

## Files and rerun

- `PLAN.md`: the plan, the feature inventory (section 3) and the five candidates, committed before any outcome.
- `scores.py`: the five frozen candidates (reads no file, no outcome).
- `walkforward.py`: the loader (refuses Oct 17+), the folds, the random-skip null, the AUCs, the deciles, the tables.
- `out/results.md`, `out/results.json`: every table, generated.
- Rerun (~1 min, one core, deterministic, seed 9):
  `nice -n 10 .venv/bin/python -I research/quant/round9/score/walkforward.py`
