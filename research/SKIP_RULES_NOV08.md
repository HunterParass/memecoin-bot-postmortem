# Skip rules: which ones cost buys, and does each earn its keep? (round 6, Nov 8)

## In plain English

1. The gap between ~280 triggers and ~61 buys a day is NOT the skip rules. On Oct 2-16, 73% of the triggers
   were coins the bot's own look couldn't buy (never reached 85%, or graduated before or during the 15 s look);
   the skip rules refused 3%, and 10% were paper's own account (slots full, a sizing bug).
2. No skip rule is a candidate to drop. The one that cost volume while hurting the result, the small-buy climb
   skip (36% of the buys in its week, the skipped coins +21% a buy against -3% for the kept), is already off since
   Oct 8-13. The numbers here say that was right: keep it off.
3. The scanner's three cuts (15%+ below the high, older than 12 h, first seen past 97%) can't be counted from the
   data: a coin they refuse never becomes a row. The buys just inside the first two cuts did clearly worse than
   the rest (-14 and -16 points a buy), so loosening them looks wrong. Built: the bot now counts them, so in two
   weeks `memebot report` says how many coins each cut keeps out.
4. Creator fee, Mayhem, unsafe mint, blacklist: fired 0 times in 3,914 triggers. They cost nothing.
5. Night skip (17% of the rule's buys) and slow market: registered tests decide; not touched here.
6. Lead, not a rule: coins over an hour old at the trigger (12% of buys) lost -8% a buy in every period. A shadow
   variant "under 1 h old" would measure it forward without changing a setting. Your call.

## What was read

research/shadow_oct16.csv (Sept 25 - Oct 16, 3,914 triggers, already-read exploratory data). Nothing after Oct 16.
A buy's result is the bot's own exits (policy_ret_pct: the 30 s hybrid and the ~300 s sale; the fixed sale for the
22 of 1,340 without one). "The rule's buys" are bot_would_buy's population: decision class bought or account (642
coins). Periods: P0 Sept 25 - Oct 1, F1 Oct 2-8, F2 Oct 9-16. Every cut (0.3 SOL, 15%, 12 h, 97%) was chosen on
Jul-Sep history, so all three periods are out of sample for it. Intervals: 90% percentile bootstrap, 4,000 draws.
Script: `python research/skip_rules_study.py` (3 s). Tests: tests/test_skip_rules_nov08.py.

## 1. Every reason a trigger isn't bought (from memebot/strategy/boost.py and memebot/engine.py)

| Where | Reason (the recorded decision) | Class | Triggers, Sept 25 - Oct 16 |
|---|---|---|---|
| scanner (`BoostScanner.scan`) | first seen past 97% (`max_frac`) | no row | unknown until now |
| scanner | older than 12 h (`max_age_hours`) | no row | unknown until now |
| scanner | 15%+ below its high (`max_below_peak_pct`) | no row | unknown until now |
| scanner | not a plain SOL curve (quote, curve size, token program) | no row | by design |
| the look | never reached 85% in 120 min | look | 1,313 (34%) |
| the look | graduated before 85% | look | 619 (16%) |
| the look | graduated during the 15 s wait at 85% (`buy_check_s`) | look | 745 (19%) |
| the look | back under 85% / past 97% at the buy | look | 15 (0.4%) |
| rule (`_boost_order`) | Mayhem coin (`skip_mayhem`) | rule | 0 (2 flagged, 0 among the buys) |
| rule | creator fee too high (`max_creator_fee_bps` 100) | rule | 0 |
| rule | unsafe mint, blacklisted, no on-chain price, already holding it | rule | 0 |
| rule (`_boost_gate`) | small-buy climb (`min_climb_avg_buy_sol`, off since Oct 8-13) | rule | 115 (3%; Oct 1-8) |
| rule (`_boost_gate`) | skipped hour (`skip_hours_utc` 00-06, on since Oct 14) | rule | 0 here; registered test |
| rule (`_boost_gate`) | slow market (`slow_market_max_grads`, off) | rule | 0; registered test |
| account | slots full (`max_positions` 2) | account | 175 (4%; Ideas #344's test) |
| account | size too small (a cold-regime size floor, Oct 5-9, fixed) | account | 168 (4%) |
| account | kill switch (Sept 28-29), order failed | account | 43, 19 |
| - | no decision recorded (a watch a restart cut short, or still waiting) | unknown | 272 (7%) |

The funnel on F (Oct 2-16, 3,479 triggers): look 2,550 (73%), bought 407 (12%), account 358 (10%), rule 110 (3%),
unknown 54 (2%). VERIFIED (counted).

## 2. Each skip's value: the skipped coins against the kept (mean result a buy, 90% interval)

### The small-buy climb skip (#203; cut 0.3 SOL) - already off; the data agrees

Skipped: the bot's "small-buy climb" decisions (Oct 1-8, the skip on) plus, with the skip off, the rule's buys
whose measured climb averaged under 0.3 SOL (the shadow book still follows them). Kept: the other buys with a
measured climb.

| Period | Skipped (n, mean) | Kept (n, mean) | Skipped minus kept | Volume the skip costs |
|---|---|---|---|---|
| P0 Sept 25 - Oct 1 | 3, +9.3% | 18, +6.4% | +2.9 [-12.5, +18.0] | 14% (too few) |
| F1 Oct 2-8 | 93, +20.7% | 164, +0.3% | **+20.4 [+0.6, +37.9]** | 36% |
| F2 Oct 9-16 | 109, +21.8% | 239, -6.5% | **+28.3 [+15.7, +41.1]** | 31% |
| All | 205, +21.1% | 421, -3.3% | **+24.4 [+13.8, +34.8]** | 33% |

Without each side's best coin: +26.1 (all), +26.1 (F1), +26.6 (F2). Graduation share 85% both sides. The skip
would have thrown away a third of the buys AND the better third. Both halves agree. VERIFIED. Nothing to do:
it is off (`min_climb_avg_buy_sol` 0) and the report's "small-buy climbs" line keeps watching it.

### The scanner's cuts: 15% below the high, 12 h age (indirect: the band next to each cut)

The export has no rows for refused coins, so this reads the buys just inside each cut against the rest. A band
that already does worse says the coins beyond it are unlikely to do better; it does not count them.

| Cut | Band | Period | Band (n, mean) | Rest (n, mean) | Band minus rest |
|---|---|---|---|---|---|
| 15% below | 10-15% below | P0 | 7, -2.9% | 51, +28.8% | -31.7 [-93.6, +7.5] |
| | | F1 | 16, +8.3% | 176, +3.9% | +4.4 [-19.1, +28.8] |
| | | F2 | 33, -15.5% | 359, +5.0% | **-20.5 [-34.3, -6.1]** |
| | | all | 56, -7.1% | 586, +6.7% | **-13.8 [-26.2, -2.1]** (9% of buys) |
| 12 h age | 1 h+ old | P0 | 9, -3.7% | 49, +30.2% | -33.9 [-99.1, +6.8] |
| | | F1 | 25, -8.3% | 167, +6.2% | -14.5 [-35.4, +4.3] |
| | | F2 | 46, -9.2% | 346, +4.9% | **-14.1 [-23.1, -5.0]** |
| | | all | 80, -8.3% | 562, +7.5% | **-15.8 [-25.6, -6.8]** (12% of buys) |
| | 6-12 h old | all | 17, -6.4% | 625, +5.8% | -12.2 [-26.4, +2.0] (3% of buys) |

By bucket, all periods: 0% below +3.2% (172), 0-5% +12.4% (299), 5-10% -2.8% (115), 10-15% -7.1% (56); under 1 h
+7.5% (562), 1-3 h -7.5% (46), 3-6 h -12.5% (17), 6-12 h -6.4% (17). The two bands overlap on only 10 coins; each
holds without the other (1 h+ but under 10% below: -16.1 [-26.2, -6.4]; 10-15% below but under 1 h: -14.1
[-27.4, -0.5]). Without the best coin on each side the differences are -13.6 and -14.1. VERIFIED on the buys inside
the cuts; what the cuts refuse is NOT measured (see "Built").

Reading: loosening either cut would most likely add coins that lose. The age result is a lead the other way
(section 4). The 97% cap at the look: 8 triggers in three weeks; B.1 (research/entry_bias_study.py) found the
cap changes nothing on 1-second prices. Nothing to drop.

### The look's 15 s wait (not a skip rule, but the biggest volume sink)

745 triggers (19%) graduated during the wait. The replay scored 294 of them at about +5% (B.1), but those are
fills in the pool seconds after graduation that no bot could make; the research on shorter looks (Ideas #184,
#219, #336: +0 s to +30 s on W and O) found the extra coins net about nothing after fees. Not a candidate.

### The account's refusals (the rule passed; paper's own state said no)

- size too small: 168 triggers, all Oct 5-9: the cold-regime sizing floor, fixed (config.py's note). Gone.
- slots full: 175, mostly F2 (156): the slot count is Ideas #344's registered 2-vs-3 replay (window from Oct 23).
- kill switch 43 (Sept 28-29), order failed 19: paper's own events.

### Skips with registered tests: counts only

- Night (00-06 UTC): 110 of the 642 rule buys (17%) were made at 00-05 UTC. research/night_test.py decides.
- Slow market: the export carries the hour's graduation count on 13 buys only. P's forward check decides.

### Skips that never fired: creator fee, Mayhem, unsafe mint, blacklist, no on-chain price, already holding

0 decisions each in 3,914 triggers; 2 triggers flagged Mayhem, 0 among the buys. They cost no volume. Mayhem coins
have no buyback (the strategy's reason to exist), so that skip stays whatever the count.

## 3. Built: the scanner now counts its own cuts (counts only, no decision changes)

Until now a coin the scanner refused left no trace, so nobody could say how many buys the 15% / 12 h / 97% cuts
cost. Now:
- `BoostScanner.skips` counts each refusal by `SCANNER_SKIPS` key (memebot/strategy/boost.py).
- The engine folds the counts into the opportunity ledger's hourly "up" records (3 lines in memebot/engine.py).
- `memebot report`'s opportunity-ledger line ends with "never watched, the scanner's own cuts: 15%+ below its high
  N, older than 12 h N, first seen past 97% N" once there are any.
Certification fingerprint unchanged (1eef0f8e on defaults). Tests: tests/test_skip_rules_nov08.py (5 pass).
Caveat since Oct 30: the on-chain finder knows a coin's high only from when it first saw it (Ideas #373), so the
15% cut fires less than it would on pump.fun's true ATH; the count is what the bot does today.

## 4. Proposals (the owner decides)

1. Keep every skip as it is. Dropping one would add coins that lose (15%, 12 h) or add nothing (creator fee,
   Mayhem, 97%). The small-buy skip stays off.
2. In ~2 weeks, read the new counts in `memebot report`. If the 15% or 12 h cut refuses 10%+ of the would-be
   triggers, the next step is a record-only shadow line for those coins (the scanner hands them to the shadow
   book with a rule-class decision, so bot_would_buy and the certification ignore them), frozen before any of
   its results are read. It costs GeckoTerminal candles, so it needs the count first.
3. Lead, exploratory (chosen after looking, so it proves nothing by itself): a shadow variant "coin under 1 h old"
   (`ShadowVariant(feature_max={"age_min": 60})`, no extra requests, fingerprint unchanged). On F it would have
   skipped 12% of the buys and lifted the rest from +5.5% to +7.5% a buy. Adopt only if it leads for 28 days of
   triggers after it is added, judged the way #347's levels are.

## Blinding

Only research/shadow_oct16.csv (Sept 25 - Oct 16) was read. The tests use made-up rows. No exposure.
