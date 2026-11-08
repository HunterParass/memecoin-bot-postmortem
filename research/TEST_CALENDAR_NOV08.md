# The test calendar at the chain era's rates (Nov 8, round 6)

## In plain English

- The tests were planned for ~70 board triggers a day. Since Oct 31 the bot sees ~280 a day on-chain and ~61 buys a
  day its look could make: about 1.8x what F had (the "61 vs 88" comparison of Nov 6 counted two different things).
  So most tests read SOONER: T/M ~Nov 11, night ~Nov 14, P Nov 14, slots Nov 20, certification GO possible ~Nov 30,
  buy level ~Nov 30, give-ups ~Dec 17.
- One thing can spoil several of them: ~5 shadow trades a day never get a score (GeckoTerminal never answers), and
  they stay open for good. That is up to ~6% of the rule's buys, at or over the 5% gate: the night test and P can end
  INSUFFICIENT with no way out, and the certification counts each such buy the look made as a total loss forever.
  Fix the scoring (candles from the chain) before Nov 14, or amend the gate; the owner decides.
- P (slow market) is on a knife-edge on days alone (21 covered days of 20 needed, if Oct 17-23 all count).
- The slot test can't see a third slot's gain: at +3% a buy it reads THIRD SLOT 8-9% of the time and KEEP TWO 29-32%.
  Propose 56 counting days (69% power at F's level) or treat it as report-only; decide before Nov 20.
- Do first: send `memebot doctor` (the unscored "look bought" count) and run `python research/test_calendar_check.py`
  (counts only, safe): it prints every test's progress and read date from the journal.

## 1. What changed since the Oct 26 calendar (counts, no outcomes)

| | F (board, Oct 2-16) | chain era (from Oct 31) | source |
|---|---|---|---|
| triggers a day | 260 (daytime 209) | 286 (daytime ~215 if F's 80% share holds) | F counted here; Nov 6 population table (REPORTED) |
| the replay's rule buys a day, all hours | 88 (day 76, night 15) | ~77 (61 + ~16 night) | F counted here; the night from F's share |
| buys a day the bot's LOOK could make (decision class bought/account) | **33.5** daytime | **61** | F counted here (VERIFIED); the table's "rule buys" column for the chain era is this class (`source_population_check.from_journal`, VERIFIED) |
| never-scored shadow trades | 0 of 336 in the Oct 26 cross-validation | 36 (Nov 6), 44 (Nov 7) open 7+ h: ~5 a day | doctor (REPORTED) |

The Nov 6 table's "rule buys a day: 88 vs 61" put F's replay buys (`bought_by_rule`) next to the chain era's
decision-class buys, so "fewer buys, mostly the night skip" was the wrong reading. Like for like, the bot's look can
buy ~1.8x as many coins a day as on F: the chain finder sees coins earlier (39% first seen under 62% vs 24%), so
the look is in range more often, where F lost half its daytime rule buys to "graduated during the wait / never
reached / back under" (the LOOK class). Every test that counts eligible buys fills up faster than planned, and the
stakes at risk a day roughly double (the plan's mean day at 61 offered buys is +0.40 stakes at the book's costs,
`below_plan.g(61)`; at 33 it is +0.03).

The never-scored trades: `GeckoShadowApi` gives a coin up after 40 lookups (~29 h), and nothing closes the trade
after that (`resolve_once` skips it; `done` stays False). Every reader counts it as unresolved: the night, slot,
entry-level and P readers through their 5% gates (which never clear, since the trade never resolves), T/M/E the same,
the graduates test drops it without a count, and the certification writes its day 48 h after it ends with the trade
at -1.0046 stakes, never rewritten (`certify.cohorts`, `settle`). Coverage was 100% on Oct's trades, so what fails now
is not characterised: coins the chain finder sees before GeckoTerminal indexes them, or rate limits. The doctor's
"N the bot's look bought" line (added Nov 7) is the number every projection below needs.

## 2. Test by test

Rates used: 61 eligible buys a day, 77 rule buys a day all hours, 215 daytime triggers a day, ~5 never-scored trades
a day (of which an unknown share the look bought), the night skip on, the scanner up 12 h+ every day from Oct 31.
"Settled" adds the reader's own wait (whole UTC days ending 6 h before the newest trigger, mostly).

| Test | Needs | Where it stands at the chain rates | Reads | Power there | Design under the chain population and GeckoTerminal | Flags |
|---|---|---|---|---|---|---|
| Night (#285) | 20 nights with 3+ night and 3+ day buys closed; <= 5% unresolved over the window from Oct 17 | ~16 night shadow buys a day: every chain-era day qualifies. Oct 17-23 gave <= 7; the 20th about Nov 12-13 | **~Nov 14 06:00 UTC**, the first morning 20 qualify | as registered (power_study: PASS 60% with the night loss as found; false NIGHTS PAY 17% if the day is at F's level with no night effect, 1% at break-even) | holds: both sides of a day share the source; the chain finder runs all night | the unresolved share: ~44 of ~1,130 today (3.9%), rising toward the chain era's ~6% of rule buys; read late and it is INSUFFICIENT for good. Read it the first morning 20 nights qualify |
| P forward (#157) | Oct 17 - Nov 13 fixed; 20 covered days, 10 with SLOW (G <= 40) and REST buys, 30+ covered and 10+ SLOW buys; <= 5% unresolved in the period | covered days: Oct 17-23 (7 at most; the PC traded through Oct 23) + Oct 31 - Nov 13 (14) = **21 of 20**: no slack. "Both" days depend on the migration feed's G around 40 | **Nov 14 06:00 UTC** | as registered: holds 48% with the discovery's effect, 3% with none | the population is frozen (night skip on); G and the launch gap come from each buy's pace record (PumpPortal's feeds, which the chain finder also needs, so they are up) | the unresolved share of the period: ~70 of ~1,300 (5.4%) at ~5 a day, which reads NOT ENOUGH DATA: not decisive, and it never clears, so P never reads and `/research paceweek` (W) stays blind. A single day without a covered buy reads NOT ENOUGH DAYS (decisive: no skip) |
| T, M (#323, #327) | 1,200 closed rule buys after Oct 16 22:18, <= 5% unresolved, tapes on ~90% since Oct 30 (the hold) | ~430 banked + 77 a day: 1,200 about **Nov 10-11**; the chain tape backfilled Nov 7 | when doctor shows the tapes at ~90% (`/research entities`) | as registered: T1 73%, T2 52%, M1 74% at 1,200 with the effect as found; ~1% each with none | T1's flag share doesn't move with the earlier first sight: the tape is the latest 300 trades at the trigger (F's triggers: median tape_buyers 133 when first seen under 62% vs 134 above; among F's rule buys T1 flags 38% vs 34%; VERIFIED on F's features). T2 flags fewer early coins (24% vs 36%): a share shift, not a bias | M scores 23% of triggers with an unknown age (F: 0%): "a missing feature goes the way the tree learned", a path F never exercised, so M1's flag rate on this population is unknown and its 74% power assumed F-like features. Unresolved ~4% at a prompt read, rising later |
| E (#320) | 800 counting snapshots (method 3, timed, traced), 400+ buys | at most 77 a day from Oct 31: >= Nov 11; at half counting ~Nov 21-25 | with T and M, once it has 800 | as registered (52% if as telling as T1) | snapshots need the private RPC: the Helius budget is near its limit (the throttle slows record-only reads first) | the counting share is unknown until a run prints it (NOT READ YET costs nothing) |
| C (#368) | starts the midnight after T and M read; 1,200 closed scored buys or 60 days (400 minimum) | F: 50% of rule buys carried all three features; with the chain tape and crowd reads ~40-50 scored a day: 1,200 in 25-30 days | the "first 1,200 all closed" read **never fires** if one of them is never scored; then the 60-day read, about **Jan 10-12** on the closed scored buys | 87% at half F's effect at 1,200; 72% at 800 | holds; open buys are left out and counted (no gate) | survivorship: the never-scored coins are left out; they are non-jackpots, so the groups they fall in read too many jackpots. Conservative if they are mostly low-crowd coins, not known |
| Slots (#344) | 20 counting days (12 h+ up) Oct 23 - Nov 19, running on past Nov 19 until 20; <= 5% unresolved | Oct 31 - Nov 19 = 20 days exactly (21 with Oct 30) | **Nov 20 06:00 UTC**, or the morning after the 20th counting day | **new (section 3): THIRD SLOT 8% / 9% at +3% a buy (20 / 28 days), 32% / 40% at F's level; false THIRD SLOT 3-5%; KEEP TWO 29-32% at +3%** | the third slot matters more now: at 61 buys a day 2 slots take 38.5 (63%), 3 take 49 (80%), +10.7 buys a day (F: 74% and 88%) | at the plan's edge the test reads INCONCLUSIVE ~60% and a wrong-way KEEP TWO ~30% of the time: it can't answer its question in 20-28 days. The unresolved share of eligible buys is unknown (doctor's count) |
| Buy level (#347) | 28 counting days and 6,000 daytime triggers from the first midnight after the first stamped trigger (Oct 31 or Nov 1); <= 5% of triggers without every level's result | ~215 daytime triggers a day: 6,000 and 28 days both land about Nov 28 | **~Nov 29-30 06:00 UTC** | the registered 77% (+3.3 points a buy) holds only at F's 35% buy share; at 28% 66%, at 21% 52% (section 3) | paired on the same triggers, the same candles for every level (GeckoTerminal's +0.7-point optimism cancels in the difference); the look rule has each level's entry_frac and to_grad_s since Oct 26 | never-scored coins are ~2-3% of daytime triggers: under the gate. The chain era's buy share per trigger isn't known here (the report's variant table gives the 85% count) |
| Give-ups (#351) | 400 give-ups among eligible buys from Oct 28 (and the graduates table's first row), 2 d 2 h settled, 90% scanner cover; <= 10% of late graduates without a follow-up, <= 10% of kept coins without a curve price | F's give-up share of eligible daytime buys 14.9%: ~9 a day, 400 about Dec 14 | **~Dec 16-17** (`python research/graduates_test.py`, needs the RPC: ~4,400 calls, ~4 h on the public node) | as the prereg (300-400 sims a cell on F's give-ups) | the graduates table reads PumpPortal's migrations (up, since the finder needs its launches); the curve at 24 h is read on-chain | a never-scored eligible buy is dropped WITHOUT a count. If those coins are dead (likely), they are give-ups with keep - sell ~0, and leaving them out pushes G up, toward PARK. Needs a count and a gate before the read |
| Certification (test 3, from Nov 2, bar 240) | score past 240, 14 active days, 1,000 buys, the last 28 days settled with 20 active and their mean >= half the test's, the last 14 days' mean > 0 | 1,000 buys at <= 61 a day: Nov 18-19; the 28-day window complete Nov 30 | **GO possible from ~Nov 30**, not January | at +3% audited the plan's day is -0.13% a buy at the book's costs (the ledger's): no GO expected; see the unscored bias | the ledger's day is written 48 h after the day; a coin given up at ~29 h is -1.0046 stakes in it for good | each never-scored eligible buy a day costs 0.2 (dead coins) to 1.0 (average coins) stakes a day of bias: 11-55% of a +3% day (section 3) |
| Below the plan (#369, report only) | the certification's written days from Nov 8; warns at 20 | 0 days yet | daily, in `memebot report` | at most 5% false alarm if the plan holds AND the days are scored fairly | G_TABLE covers N to 119 (61 inside it); the check ran at 30 and 44 buys a day, not 61 | the same bias: one never-scored average buy a day fires it on day 96 with the plan TRUE; two a day on day 49; one dead coin a day on day 462 (section 3) |
| Screen A1 (#372) | 9 Monday scans Nov 9 - Jan 4 from the cloud, read Jan 4 | nothing from the PC | **Jan 4** | n/a (a mechanism screen) | unaffected by the home PC's data source | check each Monday that `research/a1_screen/scan_<date>.json` landed (the first: Nov 9) |

Not re-examined: the cost audit (not frozen), F1/F2 and #342 (no reader, no BOOST data).

## 3. The numbers (research/test_calendar_power_nov08.py, F only; VERIFIED here)

**Unscored eligible buys, counted -1.0046 stakes for good.** The bias a day is k x (1.0046 + r), k the never-scored
eligible buys a day and r their true result. Deterministic days at the plan's mean:

| k a day | the coins | bias, stakes a day | share of a +3% day at 61 buys | below-the-plan fires, plan TRUE |
|---|---|---|---|---|
| 0.5 | dead (~-80%) | 0.10 | 6% | never in 720 days |
| 0.5 | average (~0%) | 0.50 | 27% | day 190 |
| 1 | dead | 0.20 | 11% | day 462 |
| 1 | average | 1.00 | 55% | day 96 |
| 2 | dead | 0.41 | 22% | day 232 |
| 2 | average | 2.01 | 110% | day 49 |

The certification's score carries the same stakes a day, so a GO gets harder by that share of the edge. Which row
applies depends on what GeckoTerminal fails on: dead coins (cheap) or ordinary coins it indexes late (expensive).
Nothing here tells; the stuck mints' curve states would (a mechanism check, no prices).

**The slot test at 61 eligible buys a day** (synthetic windows from F's 491 eligible daytime buys, each keeping its
time of day and hold; results shifted to a target mean; the test's own statistic; 300 windows):

| mean a buy (audited) | days | THIRD SLOT | KEEP TWO | INCONCLUSIVE |
|---|---|---|---|---|
| 0% (no edge) | 20 / 28 / 56 | 5% / 3% / 3% | 49% / 45% / 44% | 46% / 52% / 53% |
| +3% (the plan) | 20 / 28 / 56 | 8% / 9% / 15% | 32% / 29% / 13% | 60% / 62% / 72% |
| F's own +7.7% | 20 / 28 / 56 | 32% / 40% / 69% | 11% / 4% / 3% | 57% / 56% / 27% |

A day of 61 buys: 2 slots take 38.5, 3 take 49.1 (+10.7 a day). KEEP TWO is decisive ("two slots everywhere") and
comes up ~30% of the time when a third slot really pays +3% a buy.

**The entry-level test's 6,000 triggers** hold ~2,100 85%-buys at F's 35% buy share (power 77% for +3.3 points a
buy), ~1,680 at 28% (66%), ~1,260 at 21% (52%): the per-trigger SE and the gain a trigger both scale with the share.

## 4. What will read wrong or never read, and the proposed amendments (the owner decides; before each read)

1. **Never-scored trades (all tests; before Nov 14).** Preferred: score them from the chain (the curve's trades,
   proposed Nov 7) within 48 h of the day's end, so the ledger and every reader see a result. If not in time, an
   amendment for the readers with a 5% gate (night, P, slots, levels, T/M/E): a trade GeckoTerminal gave up on
   (40 lookups, > 48 h old) is "unscorable", counted and printed apart from "unresolved", and the gate applies to
   the unresolved alone; the verdict line names the unscorable count. That is a disclosed exclusion of probably-dead
   coins (a bias toward the rosier side in every test); the alternative is tests that never read. For the
   certification nothing can be amended after the fact (the ledger is never rewritten): the fix must come before
   the days are written.
2. **P (#157), before Nov 14 06:00.** With the period fixed and 21 covered days at best, read it exactly then. If it
   reads NOT ENOUGH DATA from the unresolved gate, amendment 1 is the only way it ever reads; if NOT ENOUGH DAYS,
   that is the registered answer (the skip stays off). Don't stretch the period.
3. **The slot test (#344), before Nov 20.** Either amend to 56 counting days (THIRD SLOT 69% at F's level, 15% at
   +3%; KEEP TWO 13% at +3%), or keep the date and read its verdict as near-uninformative: live keeps two on
   INCONCLUSIVE anyway, and a KEEP TWO should not close the question. A third slot costs no registered test and no
   certification restart, so the cheap path is to extend.
4. **The give-ups (#351), before ~Dec 16.** Count the eligible buys with no result as unresolved and apply the 5%
   gate the other readers use (one `if` in `give_ups`), so dead coins GeckoTerminal never indexed can't thin the
   give-ups toward PARK. research/test_calendar_check.py prints that count now.
5. **M (#327).** No change; note at its read that 23% of its buys have an unknown age, a feature path the frozen
   model never saw, and that its power figure assumed F-like features.
6. **C (#368).** Its "first 1,200 all closed" read can't fire while one of them is never scored; the 60-day read is
   the realistic one (~Jan 10). No change needed; if amendment 1 passes, make C's open-count line say how many are
   unscorable.
7. **The below-the-plan warning.** Report only: print the certification's unresolved count beside it (one line), so a
   warning can be read against the bias. If amendment 1's fix lands, nothing else.
8. **Batching (unchanged from Oct 26).** The realistic settings-changing verdicts are NIGHTS PAY (~Nov 14) and a WINS
   (~Nov 30); apply them together, after the give-ups read (~Dec 17) or at test 3's end (Jan 31, 2027).

## 5. Files

- research/test_calendar_check.py: every test's counts, shares and projected read date from the journal (counts
  only, writes nothing; run on the home PC).
- research/test_calendar_power_nov08.py: the three calculations of section 3 (F only).
- tests/test_test_calendar_nov08.py: the calendar on a made-up journal (it prints no result), the projections, the
  bias arithmetic, the slot window's reading.

## 6. Blinding

No outcome after 2026-10-16 was read. F (shadow_oct16.csv, Oct 2-16) gave counts, feature distributions and, for the
slot simulation, its returns (exploratory data, already read). The chain era's figures are counts from the Nov 6
population table and the Nov 6-7 doctor lines in ideas.md. No registered test's code or record was changed.
