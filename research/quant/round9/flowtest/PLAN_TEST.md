# Round 9, flowtest: six order-flow skips, frozen now, read once after certification test 3 (Dec 1 2026)

The owner shared a video summary of order-flow ideas for the bot (price-vs-flow divergence, buying-pressure
acceleration, buyer concentration, multi-window confirmation, failed recovery, flow exhaustion as an exit). Most of
this ground was mined on the pre-blind days, and it gave flukes and week-to-week sign flips (filter-tape's 1,030
variants, filter-crowd's 429, the weakest-link study's ~3,500, round 9 score's five scores). So nothing is mined again
here. Six candidate skips are fixed in this commit, before any buy since Oct 17 is read, and tested once on the bot's
own buys of Oct 17 2026 - Jan 28 2027, about 3 months of buys nobody has looked at.

Everything below is fixed with this file. read_test.py applies it; features.py holds the six formulas.

## 1. What the bot records at each buy (from memebot/, schema only)

D is the bot's decision: the first time the rule passed the coin at its look (`rule_passes[0]`, the "validated_at"
the decision paths are anchored on). "Kept" is how long the journal keeps it.

| Source in the journal | Fields | When the bot has it | Kept | Since Oct 17 |
|---|---|---|---|---|
| shadow trade, the trigger | `frac` (first-seen share of graduation, 60%+), `age_min`, `below_peak_pct`, `ath_usd`, pump.fun's coin record | the trigger | forever | recorded |
| holders at the trigger | `holders_top1_pct`, `holders_top10_pct`, `holders_creator_pct`, `holders_program_pct` | seconds after the trigger (RPC) | forever | recorded (RPC) |
| the creator's record | `creator_launches_seen`, `creator_graduated_seen`, `creator_rugged_seen` | the trigger | forever | recorded |
| the curve tape | `tape_*`: buyers, buyers in 5 min, trades, average and biggest buy, volume in 1 and 5 min, net SOL in 5 min, sell share, flippers, top-1 / top-10 net share, churn, buy count share; raw trades in `trigger_tapes` | 20 s (pump.fun) or 120 s (chain) after the trigger; holds only trades BEFORE the trigger (up to 300) | features forever, raw 120 days | pump.fun's list refused from ~Oct 30; the chain fills the rule's buys from Nov 6, back to Oct 30 |
| the graduation model | `grad_p`, `grad_rank` | once the tape is in (fitted on earlier trades) | forever | follows the tape |
| the look | `rule_passes`, `rule_check`, `scan_at`, `validated_at`, `held_buy_level_s`, `pace_live_*`, `decision_clocks`; bought: `buy_decided_at`, `buy_decided_frac`, `buy_submitted_at` | the decision | forever | recorded |
| the crowd at the buy | `crowd_buyers`, `crowd_known`, `farm_share`, `crowd_obs_at` (wallets in `late_buyers`); counts only, from the last 100 trades before D within 180 s | one request at the decision (trades before it) | forever | pump.fun to ~Oct 30, the chain from Nov 6: a gap between |
| the climb 75% -> 85% | `climb_buyers`, `climb_avg_buy`, `climb_top1_pct`, `climb_sell_pct`, `climb_bundle`, `climb_s`, `climb_type` | one request at the first sight of 85% | forever | **likely missing from ~Oct 30**: it reads pump.fun's swap-api, which refuses the home PC, and has no chain fallback |
| entities at the buy | `buy_top1_pct`, `buy_top10_pct`, `ent_*` | seconds after the decision (RPC) | forever | recorded |
| the decision path (`decision_paths`) | the "entry" window: each second's last price from D - 60 on, and the price standing at D - 60; later windows around the graduation / stop | read after the longest hold; the part before D is history | forever | pump.fun reads failed from ~Oct 30; the chain (v4) since Nov 21, older coins read again as the RPC budget allows |
| the raw trades (`decision_raw`) | every trade from 10 s before the bot's order to 60 s after (slot, side, SOL, wallet) | the same read | **120 days** | the same |
| NOT at the decision (never used) | fills, price 5 s after the buy, slot waits, `grad_after_buy_level_s`, the pool, `boost_mode_seen`, alarms, the recorders' rows (the curve after each look, fills), every result | after the decision | - | - |

## 2. Which ideas can be computed at the decision, without look-ahead

| Idea | Computable? | How, or why not |
|---|---|---|
| Price-vs-flow divergence | **Partly (frozen: DIV)** | Unique buyers: yes. The buyer rate in the 180 s before D (the crowd) against the 5 min before the trigger (the tape), while the price climbed from the trigger to the 85% look. Net SOL inflow at the decision: **no**: the crowd keeps counts, not amounts, and raw trades exist only for the last 10 s before the order. |
| Buying-pressure acceleration | At the trigger only (not frozen) | `tape_vol_1m_sol` against `tape_vol_5m_sol`, before the trigger. At the decision: no (10 s of raw trades). filter-tape screened acceleration on the old days: noise. |
| Buyer concentration | **Top-1 share: yes (frozen: CONC)** | `tape_top1_share` (the curve tape before the trigger). Top-5 share, Herfindahl and repeat buyers: only from the raw trigger tapes (pruned after 120 days, nothing pre-blind to set a threshold on). The climb's top buyer (`climb_top1_pct`) is likely unrecorded since ~Oct 30. At the decision: no (10 s). |
| Multi-window confirmation (5 s / 15 s / 30 s / 60 s / 3 min / 5 min) | **5-60 s of price: yes (frozen: MW)** | The decision path holds prices from D - 60. **3 min and 5 min: no** (nothing before D - 60 at the decision). Flow in these windows: no (counts for 180 s, raw trades for 10 s). |
| Failed recovery | Not frozen | Only over the 60 s before D (the decision path), or against the coin's high at the trigger (`below_peak_pct`, already in C5). A dip-and-fail over minutes before D: not recorded. |
| Flow exhaustion as an exit | **No** | An exit needs prices after the buy at any moment: the bot keeps them only around its own exits (and 60 s of raw trades after the order), so another sale time can't be priced; it is also outcome data, not a skip. x-hazard and exits round 2 found no flow sale that clears (best: a changepoint on net flow, +0.66). |
| C5, C1 (round 9 score) | **Yes (frozen)** | Trigger-time features and the graduation model. |
| filter-tape's "sellers gone quiet" | **Yes (frozen: QUIET5)** | Raw trades from 10 s before the order (pruned after 120 days). |

## 3. The six frozen candidates (features.py)

A buy whose candidate inputs weren't recorded is never skipped by it and is left out of that candidate's pool.

| # | Name | Exact rule: SKIP when | Threshold set how | Skip share |
|---|---|---|---|---|
| 1 | **C5** harsh score | round 9 score's `c5_harsh` (100 less 20 for each of: over 60 min old, 10%+ below its high, `grad_rank` < 0.33, top-10 holders 35%+, a creator rug on record; a missing reading takes nothing off) is **60 or less** | fixed by rule (two or more signs) | 13.5% pre-blind (72 of 535) |
| 2 | **C1** stable-sign sum | -z(`holders_top1_pct`) - z(`holders_top10_pct`) - z(log1p `creator_graduated_seen`) - z(`tape_top1_share`) is **-0.4505 or less** (z: round 9's W3-fold preparation, constants in features.py) | pre-blind: the 20th percentile of the bot's own daytime buys | 20% |
| 3 | **QUIET5** sellers gone quiet | **no sell trade with D - 6 < ts <= D - 1** (the 5 s the decision sees) | fixed by rule (filter-tape's `tape_quiet_5s`) | ~27% in Aug-Sep; unknown since |
| 4 | **DIV** price up, buyers thinning | `frac` < 0.85 (the price rose to the 85% look) AND R = (`crowd_buyers` / 180 s) / (`tape_buyers_5m` / 300 s) is **0.5435 or less** | pre-blind: flags 20% of the bot's own daytime buys with both counts | 20% (91 of 452) |
| 5 | **CONC** one big wallet | `tape_top1_share` is **0.1297 or more** | pre-blind: the 80th percentile | 20% (of 525) |
| 6 | **MW** multi-window | the **lowest 20% of each 7-day block** by (how many of the 5, 15, 30, 60 s windows the price D sees, before D - 1, is above the price standing at D - w; then the mean log change; then a seeded random order) | fixed by rule (rank: no pre-blind data holds decision paths) | 20% |

Notes:
- **The pre-blind thresholds** come from `research/shadow_oct16.csv` (the bot's own daytime closed rule buys,
  Sept 25 - Oct 16, round 9 score's population B; feature columns only, no result read). C1's constants are round 9
  score's own W3 fold: its kept features and signs from `round9/score/out/results.json` (no new fit), its
  preparation recomputed on the 780 W1 + W2 rule rows from features alone. selftest.py checks that features.py
  gives scores.py's C1 to 1e-9 on all 535 buys.
- **Inputs recorded at D, no look-ahead:** C5, C1, DIV and CONC read the trigger's features, the tape (trades before
  the trigger), the graduation model and the crowd (trades before D; its read must be stamped no later than D + 10 s).
  QUIET5 and MW read only trades and prices before D - 1, and only when the read reached its start (the decision
  path's opening price at D - 60; a pump.fun raw read's own "covered"). Never read: results, `graduated_at`, the
  decision path's other windows, anything after D - 1. selftest.py changes all of those and checks no reading moves.
- **Directions** come from the earlier studies, not from this data: harsher C5 and lower C1 did worse (round 9),
  quiet sellers graduated less (filter-tape), thinning buyers and one-wallet concentration are the video's warning
  signs, an unconfirmed climb is the video's skip.
- **What the earlier studies already say:** C5 +2.0 / +2.7 points a trigger over a random skip at 20% / 30% (P 0.08 /
  0.05, 493 buys); C1 +1.8 / +3.0; quiet sellers about +1.8 points a trigger (+2.5 a kept buy, Aug-Sep, 1,030
  variants); one-wallet climbs and "who is buying" flipped sign between periods. None passed its own bar.

## 4. The population

- **The bot's own daytime buys as the certification counts them:** `memebot/strategy/certify.eligible` (the rule's
  buys the bot's look would make with a free account, its rule check recorded "pass", the night skip applied).
- **Window:** entry day (`entry_ts`, else the trigger) from **2026-10-17 to 2027-01-28** (test 3's last day). Fixed
  here so the read date can't move it, and every buy in it is settled by the read.
- **Closed with a final score** (`certify.final_result`, points of a stake; not still waiting to be scored). Unscored
  ones are left out and counted.
- **The certification's void days** are left out: `certify.void_days` of test 3's ledger as written (Nov 21-26, plus
  the extension while days were written with unscored buys, never past Dec 3); if that ledger isn't in the journal,
  Nov 21 - Dec 3 whole.
- The certification's daily loss cap is not applied: it is a betting budget, not a property of a buy.
- **Each candidate's pool:** those buys with the candidate's inputs recorded. read_test.py prints its size.

## 5. The measure and the null

- **Points a trigger:** the kept buys' summed results over the pool's buys; a skipped buy counts 0.
- **The null: a random skip of the same size on the same days.** On each UTC day, as many of that day's pool buys as
  the candidate skipped, chosen at random; 20,000 draws, seed 2027.
- **Lift** = the candidate's points a trigger minus the null's mean (points a trigger). **P** = (1 + draws at least
  as good) / 20,001, one-sided.
- **Weekly sign:** 7-day blocks from Oct 17 (15 blocks; the last is 6 days). A block counts when it has 30+ pool buys
  and at least one skip. Its sign is the lift against the null's exact expectation (no draws).

## 6. The bar (all of it, per candidate)

1. **P < 0.05 / 6 = 0.00833** against the null.
2. **Holm-adjusted P < 0.05** over the six (implied by 1; printed beside it).
3. **The lift above 0 in at least 75% of the counted weeks**, with at least 6 weeks counted.
4. **A skip share of 5-50%** and a **pool of 500+ buys** (a threshold that no longer fits the new data is no test).

With no real effect a candidate passes less than 0.83% of the time; the six together less than 5%.

## 7. Power (power.py, from the pre-blind spread)

- The bot's own daytime buys of Sept 25 - Oct 16 (535): per-buy spread (SD) **107 points** (62 clipped to -100..+300):
  jackpots make it wide.
- Simulated: N buys over 92 days, results drawn from those 535, a skip of share q whose buys are L / q points worse
  (a true lift of L points a trigger); the threshold is the null's own 1-in-120 tail (40,000 no-effect skips; the
  skewed tail as it is); "pass" also needs 75% of the weeks.

| pool | skip share | lift a random skip reaches 1 in 120 | pass at a true +1.0 | +1.5 | **+2.0** | +2.5 | +3.0 |
|---|---|---|---|---|---|---|---|
| 1,000 | 20% | +2.79 | 6% | 12% | 20% | 36% | 49% |
| **2,000** | 13.5% (C5) | +1.68 | 18% | 37% | **62%** | 79% | 91% |
| **2,000** | 20% | +2.04 | 11% | 26% | **46%** | 62% | 78% |
| **2,000** | 27% (QUIET5) | +2.35 | 8% | 16% | **33%** | 51% | 68% |
| **3,000** | 13.5% | +1.40 | 24% | 53% | **73%** | 89% | 95% |
| **3,000** | 20% | +1.69 | 15% | 37% | **59%** | 75% | 86% |
| **3,000** | 27% | +1.94 | 10% | 25% | **44%** | 63% | 78% |

- **In words:** if a skip is truly as good as the old leads (+2 points a trigger), this read catches it about 1 time
  in 2 at 2,000-3,000 buys (33-73% by skip share). A real +1 is mostly missed. Leads usually shrink when tested again,
  so the realistic chance of a pass is lower. The weeks rule costs only 1-8 points of power.
- Pools will be smaller than the population where readings are missing (the crowd's Oct 30 - Nov 6 gap, decision
  paths not yet re-read): the read prints each pool, and a pool under 2,000 has less power than the table's middle.

## 8. Read date, and how

- **Not before 2027-01-30 00:00 UTC, and only once certification test 3's final verdict is in the lifetime record
  next to the journal** (`certify_tests.json`; the bot writes it when it renews the test after its last day settles,
  Jan 29 07:00 UTC at the earliest). read_test.py refuses before either.
- **Only with `research/quant/round9/flowtest/REGISTERED`** (created on the owner's yes; this study never creates it).
- **Best read by 2027-02-18:** the raw trades QUIET5 needs are pruned 120 days after their decision
  (`storage.raw_retain_days`), so later reads lose QUIET5's earliest buys (the other five are kept forever).
- `python research/quant/round9/flowtest/read_test.py --config config.yaml` on the home PC (or `/research flowtest`
  once wired: WIRING.md). It prints only the verdict lines: per candidate its pool, skip share, lift, P, Holm P, the
  weeks' signs and PASS/NO, then one verdict line. Never a mean result. The first verdict is kept in
  `flowtest_verdict.json` next to the journal; later runs repeat it.

## 9. What a pass or a fail means for the owner

- **Pass:** that skip beat a random skip of the same size clearly and steadily, so it earns a registered forward paper
  test before it could ever change a real buy.
- **Fail:** no order-flow skip beat a random skip, so every buy keeps its score of 100 and the bot stops mining order
  flow for skips.

## 10. Honesty: what was read, and when

- **Before this plan:** the memebot/ code and research scripts (schema and conventions); the studies the brief named;
  ideas.md sections 1 and 3, and section 2 searched for those studies' names only. Two of them quote test T's base
  line since Oct 17 (already logged Nov 15); the design doesn't use it (the bar is against a random skip, whatever the
  rule makes). Nothing new was seen.
- **research/shadow_oct16.csv (pre-blind):** feature columns of the bot's own daytime buys, to set four thresholds
  (a result was only checked for being there); power.py read the result values of the same buys for their spread,
  and no feature beside them. shadow_oct2.csv was not opened.
- **Not opened:** the journal, any other shadow file, farm or certification files, any outcome on or after Oct 17.
  Nothing to log in research/EXPOSURE_LOG.md.
- **Tests run on:** hand-made inputs, the pre-blind export's features, and a fake journal in a scratch folder
  (selftest.py, 59 checks). read_test.py has never run on real data.

## 11. Departures from the brief

- **C5's skip share is 13.5%, not 20/30%:** "60 or less" is the natural cut of a five-level score; round 9 reached
  20% / 30% by adding random ties, which only adds noise.
- **QUIET5's and MW's shares are fixed by rule** (no pre-blind field holds the raw trades or prices at the decision);
  MW is a rank rule within each week, so it can't be run live as written (its live cut would come from the test).
- **One skip share per candidate**, not both 20% and 30%: six tests, one bar.
- **The window ends on Jan 28 (test 3's last day), not at the read date,** and the certification's daily loss cap
  isn't applied (section 4).
- **Two guards added to the bar:** a pool of 500+ buys and a skip share of 5-50%.
- **power.py added** for section 7.
- **C1 is round 9's W3-fold fit**, not refitted on all three pre-blind weeks (refitting would read outcomes again).

## 12. Frozen files (SHA-256 of the files as committed, line endings "\n")

| file | SHA-256 |
|---|---|
| features.py | `680c0de940d8b376a26f06e8e82b9f9dea5908ce38d52cf6713d96eed86abd26` |
| read_test.py | `d350bf76ec68c664741cb35feca0b9cfc548104fe57a5dae90e46c031936ddeb` |
| selftest.py | `b70abc72cedaff9665a8fbb7fc6411dac5d01bf94718a75d61af66288700ba77` |
| power.py | `9c46806deb1bc2ff15299a7640fe3be6f62860452b4d99ea27cdc009a412f652` |

read_test.py refuses to read if features.py's hash differs (a Windows checkout's CRLF line endings are read as "\n").
Round 9 score's scores.py (sha256 `0995c083...bb0b`) is not imported at the read: C5 and C1 are copied into
features.py, and selftest.py checks the copies against it.
