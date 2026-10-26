# The test calendar (Oct 26): every registered test, when it reads, and how they get in each other's way

An audit of every pre-registered, read-once test as one portfolio, at 34d26cd. It covers each script against its own
registration, what one test's verdict does to the others, the chance of a false settings change, and the read dates
now that the home PC has been down since about Oct 22. Synthetic data only: no journal or export with data from
Oct 17 on was opened. The failing tests are in tests/test_registered_audit_oct26.py. The fixes below are proposals:
each changes a registered test, so the maintainer applies it with an entry in research/EXPOSURE_LOG.md.

**FIXED Oct 26 (the merge), all five, before any of their data was read** (research/EXPOSURE_LOG.md, Amendments): P's
coverage comes from each buy's own pace record and a discovery rerun hides P (bugs 1, 2), F2 keeps only the trades
closed by its read moment (3), the graduates test prints counts only until 400 (4), and the buy-level test's
population is frozen as registered (5). tests/test_registered_audit_oct26.py now passes. So P's hard read window
below no longer applies: read it from Nov 14 06:00 UTC, the sooner the better. The rest of this document is as the
audit wrote it.

## In plain English

- **Five problems in the test code, none of them in a verdict yet.** Every window is still unread.
  1. P's forward check would pass judgement on records the bot itself has deleted. The bot throws away launches
     older than 30 days, and P uses launches to tell whether the data feed was up. If P is read after Nov 16, the
     first days of its period look like outage days. That can lock in "NOT ENOUGH DAYS", which permanently keeps
     the slow-market skip off.
  2. Re-running the pace study to get the weekend test W (STATUS asks for that run, and Telegram's
     `/research paceweek` does it) prints P's slow-vs-rest results over P's own forward window before P has read.
  3. The reader for the stablecoin forward test F2 doesn't stop at its registered read date and keeps no record.
     Any run between Mar 1 and May 1, 2027 is a new "final" answer on more data.
  4. The graduates test prints how many give-ups graduated late, which is its main driver, on every
     not-enough-data run on the way to 400.
  5. The buy-level test (#347) takes its population from the night and slow-market skips as set on the day it is
     read. Switching the night skip off in mid-November would change which triggers it reads and the day its
     window closes, and it would do so back to Oct 28.
- **The biggest interaction risk is acting on verdicts one at a time.** Each settings change restarts the
  certification at a higher bar: 120 for the coming test 2, then 240, 400, 600. It also mixes regimes inside the
  windows of the tests still reading. Hold verdicts and apply them together at one UTC midnight. A third slot is
  the exception: it touches no registered test and isn't part of the certification's fingerprint.
- **Most tests don't notice a settings change inside their window.** Only the certification notices one, through
  its fingerprint. Some tests are immune to the skips: P freezes them, and the night test and T/M/E ignore them.
  None of them survives a change of `buy_frac` or of the costs unnoticed.
- **If no effect is real**, the chance that at least one BOOST test still produces a settings-changing verdict is
  about 11% (10-20% depending on the assumptions). Counting the shadow-only adoptions and the three non-BOOST
  forward tests, it is about 16-22%. No two settings-changing tests ask the same question of the same buys.
- **The outage moved most dates by about a week.** P reads from Nov 14 06:00 UTC (its Nov 16 limit was bug 1, fixed
  Oct 26). If the home PC isn't trading again by about Oct 30, P can only end "NOT ENOUGH DAYS".

## The calendar

Assumptions (move a date by a day for each day these slip):

- R = Oct 28 is the first full UTC day of the updated home PC with the scanner up 12 h or more. The update itself
  runs on Oct 27.
- B = 5 days banked before the outage (Oct 17-21). REVIEW_OCT15.md says the PC "stopped answering on Oct 20
  morning". If it stopped trading then, B = 3 and the night and P dates below move 2 days later.

| Test | What it asks | Window | Read (R = Oct 28, B = 5) | The one command | What each verdict changes |
|---|---|---|---|---|---|
| Night skip (#285), research/night_test.py | Do night buys (00-06 UTC) lose against the same day's rest, or pay on their own? | from Oct 17, until 20 qualifying nights (3+ buys each side) | from **Nov 12 06:00 UTC** (B = 6: Nov 11; B = 3: Nov 14) | `/research night` | PASS: keep the skip. **NIGHTS PAY: skip off** (`skip_hours_utc=[]`; certification restart). INCONCLUSIVE: skip stays |
| P forward (#157), research/pace_week_study.py --confirm | Do slow-market hours (G ≤ 40) lose, with the skip's own gain shown? | Oct 17 - Nov 13, fixed; needs 20 covered days and 10 with both groups | from **Nov 14 06:00 UTC** (the late-read limit was bug 1, fixed Oct 26). Needs R ≤ Oct 30 (B = 3: Oct 28) or the verdict can only be NOT ENOUGH DAYS | `/research paceconfirm` | **HOLDS: slow-market skip may go on** (`slow_market_max_grads=40`; certification restart). HOLDS, NO GAIN SHOWN / NO / NOT ENOUGH DAYS: off for good |
| T and M (#323, #327), research/nevergrad_entry_study.py --entities | A thin crowd on the tape (T1, T2) or the frozen model's riskiest fifth (M1) predicts never-graduating? | triggers after Oct 16 22:18, until 1,200 rule buys (all hours) | about **Nov 5-7** (~430 banked + ~85 a day) | `/research entities` | ADOPT AS A SHADOW SKIP: a shadow variant only (no trading change, no restart) |
| E (#320), same script | Wallet clusters at the buy predict never-graduating? | from the first snapshot of method 3 (the update), until 800 that count | about **Nov 20-30** (the counting share is unknown; NOT READ YET costs nothing) | `/research entities` | as T |
| Third slot (#344), research/slot_test.py | Does a 3rd BOOST slot add money over 2 on the same buys? | Oct 23 - Nov 19 (28 days), 20 days with 12 h+ uptime, runs on past Nov 19 until 20 | **Nov 20 06:00 UTC** (Oct 28 - Nov 19 gives 23 possible days; if R is after Oct 31, the morning after the 20th counting day) | `/research slots` | **THIRD SLOT: `max_positions=3`** (no restart, no registered test affected). KEEP TWO / INCONCLUSIVE: two |
| Buy level (#347), research/entry_level_test.py | Does 87.5% or 90% beat 85% on the same triggers? | from the midnight after the update's first stamped trigger (Oct 28); 28 counting days and 6,000 daytime triggers | about **Nov 28** (~31 days at F's 195 a day; later if the board shows fewer) | `/research levels` | **87.5% / 90% WINS: propose `buy_frac`** (certification restart). KEEP 85% / INCONCLUSIVE: nothing |
| Park the give-ups (#351), research/graduates_test.py | Would keeping a time-stopped coin 24 h beat selling it? | rule buys from Oct 28 (and the graduates table's first row), until 400 give-ups | **Nov 30 - Dec 11** (12.7 or 9.5 a day + 2 d 2 h; ~Dec 11 with the night skip on; later if the strict population thins them) | `python research/graduates_test.py` (needs the RPC) | PARK: build a shadow line (no trading change yet). SELL / INCONCLUSIVE: nothing |
| Certification (memebot/strategy/certify.py) | Has the bot an edge on its own buys (Ville, any number of looks)? | test 2 from Oct 28 (the midnight after the updated start), 90 days to Jan 25, 2027 | continuous: GO possible from about **Nov 21** (1,000 buys at ~42 a day, 20 active of the last 28 days); bar 120 | `memebot report` | GO is advisory: the checks of STATUS section 3 and the owner decide. Every fingerprint change starts the next test (bar 240, 400, 600) |
| Cost audit (#341), research/cost_audit.py | What do other wallets at our size really pay? | 14 days from the first midnight after FREEZE (not frozen yet) | FREEZE + 14 d 4 h (frozen Oct 29: Nov 13 04:00) | `python research/cost_audit.py` after the freeze commit; `--collect` daily | Sets the scorer's primary costs (research/EDGE_TEST.md). No bot setting changes |
| Reversal (#342), Ideas #342 | Does the 12% drop rule hold forward at Kraken's taker fee? | from Oct 23, 2026 (Binance 1 h candles, downloadable) | **Oct 23, 2027** or 60 trades, whichever is later | none yet: **the reader isn't built** | EDGE: still parked until an exchange account exists |
| F1, Coinbase premium | Does the frozen premium rule beat holding? | entries from Nov 2, 2026 | futility look Nov 1, 2027; read the later of Nov 1, 2028 and 400 trades | none yet: **the reader isn't built** | EDGE: a paper strategy outside BOOST |
| F2, Solana stablecoins | Does the minute watcher on USD1/USDG/PYUSD/USDT make money? | entries Nov 2, 2026 - May 1, 2027 (recorder on the home PC) | the later of **Mar 1, 2027** and 40 trades, or May 1, 2027 (bug 3) | `python research/beyond_recorder.py --stables --hours 24` daily, then `python research/stablecoin_reversion_study.py --forward data/beyond/stables_*.jsonl` once | EDGE: a paper strategy outside BOOST |

The F2 recorder stops after `--hours`, so it needs a daily restart loop. If it starts before Nov 2, F2 enters from
Nov 2. If it starts on Nov 2, the 150 hours of history it needs push the first entries to about Nov 9, as the doc
says. Either is fine, but the doc should say which.

## Interaction rules

1. **Batch settings changes.** Hold every settings-changing verdict and apply all of them at one UTC midnight:
   NIGHTS PAY (~Nov 12), P HOLDS (~Nov 15), a WINS on the buy level (~Nov 28). Two times work:
   - after the last BOOST test reading the rule's buys has read (graduates, ~Dec 11): test 2 stops at about day
     45 and one new test starts, bar 240;
   - at test 2's end (Jan 25).
   Applied one by one, the bar could reach 600 by December. Paper loses no money by waiting. THIRD SLOT is the
   exception: apply it any time after Nov 20.
2. **No change while a test that reads the rule's buys is mid-window**, unless the change's amendment says how that
   test treats it. Who reads a mixed regime:

   | Verdict (date) | Mid-window then | What it does to them | Do |
   |---|---|---|---|
   | NIGHTS PAY (Nov 11-14) | slot (to Nov 19), buy level, graduates; certification | slot and graduates (bot_would_buy follows the recorded decision) gain night buys from the switch; the buy level gains every night trigger **back to Oct 28** (bug 5); certification restarts | wait (rule 1), or amend first: freeze the buy level's and graduates' population to the registered hours |
   | P HOLDS (Nov 14-16) | slot, buy level, graduates; certification | slow-market coins become "rule" decisions: they leave slot and graduates from the switch (no look is made, so freezing can't bring them back) and leave the buy level retroactively | wait |
   | THIRD SLOT (Nov 20) | none | not in the fingerprint; the shadow tests ignore slots; bot_would_buy counts "slots full" | accept |
   | 87.5% / 90% WINS (~Nov 28) | graduates, E; certification | give-ups and E's snapshots at a new level from the switch | wait for graduates (and E), or split graduates at the change |
   | PARK (~Dec 11), E/T/M adoptions | none | shadow lines and variants only | accept |

   Not affected: P (its population is frozen), the night test (it reads every shadow trade), T and M (their
   population ignores the skips, and they read first).
3. **Detect, don't trust.** No test except the certification notices a settings change inside its window. The
   certification's lifetime file (`certify_tests.json`) already lists every test start with its fingerprint. A
   shared helper could print any start inside a window, and refuse a decisive verdict unless that test's amendment
   accepts it; the update's own start on Oct 28 is a scoring change, so whitelist it. Exact per-trade splits need
   a bot change: stamp each shadow trade with the trading fingerprint at record time.
4. **Costs stay put.** The night, slot, buy-level and graduates tests re-net at read time with today's cost model
   and `SideCosts.realistic`. A change to either, or to an execution setting, rewrites their statistic for the whole
   window. The cost audit's result goes to the scorer only, as its docstring says.
5. **One journal.** Every test reads "the home PC's journal" and keeps its read-once record, and the
   certification its alpha count, next to whichever journal it runs against. Never run `/research` or the scripts
   against the laptop's journal. Doing so makes a second "first read", and a laptop GO would spend its own 5%. The
   laptop's Oct 23-27 days count for no test unless an amendment, made before anyone reads them, says so. Don't run
   two bots on one Telegram token.
6. **Read on time, and only once.**
   - P: read from Nov 14 06:00 UTC (bug 1, fixed Oct 26: a later read gives the same answer).
   - No `/research paceweek` before P's forward check has read (bug 2).
   - The graduates test: only when about 400 give-ups are due (bug 4).
   - F2: once, at its moment (bug 3).
   - The cost audit: freeze it only once the home PC is stable, because its window is never extended. Run
     `--collect` at a fixed hour inside the night skip (04:00-06:00 UTC), so its 3,000-7,500 pump.fun requests a
     day don't cost the scanner daytime uptime (the 12 h counting days).
7. **If the PC returns after Oct 30**, P can only read NOT ENOUGH DAYS (decisive: no skip). If the question still
   matters, register a fresh P period before it starts. Don't stretch this one.

## Family-wise risk

These are the chances of each settings-changing verdict when nothing is real. The rates come from
research/power_study.py where it gives them; otherwise they are the registered interval's nominal one-sided rate.

| Test | The settings-changing verdict | Chance with no effect |
|---|---|---|
| Night | NIGHTS PAY (skip off) | ~1% at break-even (5% nominal) |
| P | HOLDS (skip on) | 2-3%; 9.5% if the slow hours are the same hours every day |
| Slot | THIRD SLOT | 2.5% nominal (a little more on 20-28 day blocks) |
| Buy level | 87.5% / 90% WINS | ≤ 2.5% (Bonferroni over two) |
| Graduates | PARK (a shadow line, later paper) | 2.5% |
| T/M, E | shadow skip only | ~4%, 1-2% |
| Certification | GO (advisory) | ≤ 0.83% for test 2, any number of looks |
| #342, F1, F2 | EDGE (nothing in BOOST) | ≤ 2.5% each as registered; F2's re-readable reader inflates it |

- **At least one BOOST settings change** (night, P, slot, level, PARK), independent: 1 − 0.99·0.97·0.975³ ≈
  **11%**. The power study's own family figure is 10-20%. The worst generators by the union bound give ~20%.
- **With the shadow-only adoptions:** ~16%.
- **With the non-BOOST forward tests:** ~22%.
- If the overall edge is real, a third slot, NIGHTS PAY and PARK all lean positive together. That is correct
  then, not a false positive.

**Same days, overlapping questions.**

- M's frozen model uses the trigger's hour, so M1 partly re-asks the night question on the night test's buys. M is
  shadow-only, so this is acceptable.
- T and M read the same buys and M uses T's features. This is registered and disclosed.
- W's discovery isn't read yet, and its window now covers P's forward days. Slow hours cluster on weekends, so W
  and P are correlated; W changes nothing until its own forward check.
- The certification, the slot test, the 85% side of the buy level and the graduates test read the same eligible
  buys for different questions.
- No two settings-changing tests ask the same question of the same buys. Night and P split the day by construction.

## The bugs

| # | Where | What | Test (all fail at 34d26cd) | Proposed fix (checked: the five tests pass with it) |
|---|---|---|---|---|
| 1 | research/pace_week_study.py:200-204, 210-222, 424, 528 | Coverage comes from the launches table. `reputation.prune` (memebot/analysis/reputation.py:203, daily at 00:00 UTC, `prune_days` 30) deletes every launch that didn't graduate or get labelled a rug, and with only BOOST on nothing is labelled. From the Nov 17 prune, P's first days read as uncovered and can lock NOT ENOUGH DAYS | `test_p_forward_check_isnt_decided_on_launches_the_bot_has_pruned` | In `load`, carry each buy's recorded pace (`pace_g`, `pace_launches`, `pace_gap_s` when `pace_v == PACE_VERSION`, filled by `ShadowBook.pace_once` from the same tables and never pruned). In `add_pace`, use it when present. Same definition (`Store.market_pace`). Until then: read by Nov 16 |
| 2 | research/pace_week_study.py:585-589 | A run without `--confirm` prints P's pace_test over all buys to date, inside P's forward window, while P_confirm is pending. The report hides these (`ShadowBook._pace_lines`) | `test_the_discovery_rerun_doesnt_print_ps_results_inside_its_forward_window` | In `_read`, skip P's lines when P holds a LEAD and P_confirm isn't kept: `blind = "P" in first and first["P"]["verdict"].startswith("LEAD") and "P_confirm" not in first` |
| 3 | research/stablecoin_reversion_study.py:279, 299-313 | F2 reads entries up to the run's `now`, with no read-once record, so each run after Mar 1 is a new verdict | `test_f2_is_read_once_at_its_registered_moment` | After `tr = run(False)`: `read_at = min(F2_LAST, max(F2_READ, close of the 40th trade))` (F2_LAST with fewer than 40). Once `now >= read_at`, keep only trades closed by `read_at`. Keep the verdict with research/registry.py next to the data |
| 4 | research/graduates_test.py:186-191, 375 | INSUFFICIENT runs print the late-graduation count, the curve-read split and the day-after lines | `test_graduates_test_shows_no_outcome_before_its_verdict` | In `h1`: `if len(rows) < H1_N: return "INSUFFICIENT", [give-ups so far, uncovered]` before the counts line. In `run_test`, add `described(...)` only to a decisive run. tests/test_graduates_prereg.py:126 and :211-227 then need the new wording, or a decisive run |
| 5 (interaction) | research/entry_level_test.py:220, 339, 356 | Population and stopping rule from `ShadowBook.rule_skips` at read time. The registration says "today's rule", so this is a design choice, but the window can move after it opened | `test_the_entry_level_window_doesnt_move_when_the_night_skip_is_switched_off` | In `load` after `load_config`, freeze as pace_week_study does: `b.skip_hours_utc, b.min_climb_avg_buy_sol, b.slow_market_max_grads = [0, 1, 2, 3, 4, 5], 0.0, 0` (amend before Oct 28) |

## Script by script: does the code do what it registers?

| Script | Verdict | Notes |
|---|---|---|
| night_test.py | Yes | Window, inclusion (the buy's hour; small-buy skip only if on), statistic, 90% day-block interval, PASS / NIGHTS PAY / INCONCLUSIVE, 5% unresolved gate (counts open buys by their trigger time) and the read-once record all match. It locks at the first run with 20 qualifying nights, as registered. Since Oct 16 it doesn't apply the slow-market skip, as registered. It doesn't detect settings changes |
| pace_week_study.py --confirm | Rules match | Fixed 28 days, `end < stop` gives NOT YET, the 30-buy / 10-SLOW / 20-day / 10-both gates, HOLDS with the 90% interval and the gain, the frozen population, refusal of a date or cut other than the record's. Bugs 1 and 2 |
| nevergrad_entry_study.py --entities | Yes | E/T/M windows, version and timing gates, 400/1,200/800 thresholds, Bonferroni bars and the read-once records match. No bug found |
| slot_test.py | Yes, after Oct 26's two amendments | Dormant: a left-out day's buys hold no slot into the next counting day; harmless while the night skip is on (every position ends before 06:00). Occupancy leaves out the bot's own buys the replay never made (B.1: 96 on F, 13 of 58 on W). They hold real slots, so the replay is biased against THIRD SLOT (conservative); a reason to note, not to amend |
| entry_level_test.py | Yes | Look rule, Bonferroni quantiles, stopping rule and unresolved gate match. Bug 5 |
| graduates_test.py | Yes (verdict logic) | Bug 4. Gap: an open shadow trade is dropped without a count (no unresolved gate in the prereg; 0 unresolved in the Oct 16 reads, so low) |
| certify.py (28-day GO) | Yes | 28 calendar days settled, 20 active, mean ≥ half the test's, capped at the test's end; waiting trades counted as total losses. No bug found. Detects settings changes by fingerprint; each spends the next alpha share |
| cost_audit.py | Not frozen | FREEZE/SALT gates, the never-extended window, deadline + 1 h and TOO FEW read correctly. Freeze it only with the PC stable |
| #342 forward, F1 | No code | Registered (Ideas #342; BEYOND_MEMECOINS_OCT26.md) without a reader. Build both with research/registry.py before their first look (F1's futility look Nov 1, 2027) |
| F2 | Bug 3 | `week_ci` resamples 7-day blocks from the epoch (Thursday to Wednesday), not calendar weeks. Trivial, and the same as its TEST |
