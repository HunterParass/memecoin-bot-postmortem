# Where everything stands (Oct 14)

One page: what the bot does now, what is waiting on the home PC's data and what decides each one, what must happen
before real money, and what was tested and dropped. Ideas.txt has every idea in full. Its "MY CALL" lines are as
written at the time, so an old "BUILD NEXT" can sit on something built weeks ago; this page is the current state.
The early research docs (RESEARCH.md, STRATEGY_RESEARCH.md, CROWD_RESEARCH.md) predate BOOST and now say so at the
top.

**The project's goal (the owner, Oct 21):** to find out whether we can trade at a profit, in trading as a whole, not
only memecoins. BOOST is the current attempt, not the whole aim. Any idea, in any market, is judged the same way: its
average result per trade after costs, the rare big losses included, on data that wasn't used to pick it. A win rate
alone says almost nothing. The first lead outside memecoins (Oct 22, Ideas #342, research/reversal_study.py): large
coins bounce back after a 12% drop. Held out on Jan 2024 - Sep 2026 it made +2.1% a trade after costs; it is
concentrated in crash weeks and weaker in 2025. On the Solana tokens the bot's own wallet can swap it shows no edge
(-0.04% a trade over 1,270), so it is parked until an exchange account is on the table.

## 1. What the bot does now (built-in defaults)

Only BOOST trades; every other strategy is off because it lost on real data (research/POSTMORTEM.md).

| Step | Setting | Why (Ideas #) |
|---|---|---|
| Find coins | pump.fun curve coins at 60%+ of the graduation market cap; Mayhem coins skipped (no buyback) | #74, #81 |
| Buy | a second look 15 s after a coin first reaches 85%, buy if it's at 85-97%; 8% slippage limit; 0.0001 SOL priority fee | #184, #218, #131 |
| Small-buy skip | **off** (default since Oct 13; four October checks found it skipped the better coins); still recorded | #203 |
| Night skip | **no buys 00:00-06:00 UTC** (default since Oct 14, your call before the 10-night rule was met; the night was worse in every set); night coins still recorded, the report says if it pays | #285 |
| On the curve | no stop-loss; a coin not graduated in 120 min is sold | #291, #306 |
| After graduation | **the hybrid**: at 30 s sell a coin under 1.1x its graduation price, hold the rest (default since Oct 13) | #265, #283 |
| The sale | 294-306 s after graduation, on the buyback agent's next buy (default since Oct 13); 10% slippage limit | #263, #310, #269 |
| Real money only | the shadow switch on the graduation share; a weekly pause after 3 loss-limit days; the kill switch | #222, #293, #199 |
| Safety | every transaction checked before signing (incl. Jupiter's route_v2 since Oct 13), graduation read on-chain, mint checked before a live buy, hourly watch on pump.fun's programs | #309, #311, #310 |

Your config.yaml can override any of these (`memebot set ...`; `memebot doctor` flags some outdated ones). Yours
already has the hybrid on and the small-buy skip off; the agent-timed sale turns on with `git pull` + restart.

**Oct 16, the scanner (Ideas #319):** pump.fun put its old coin list behind a browser check and the home PC saw no
BOOST triggers for 16 h. Fixed: the scanner reads pump.fun's "graduating" board and checks each candidate's curve
on-chain. Needs the pull. Triggers from then on record `scan_source: board`; the 16 h gap has no triggers.

## 2. Waiting on the home PC's data (read in this order)

**Nov 8 (research/TEST_CALENDAR_NOV08.md): the dates below move EARLIER (the look buys ~1.8x F's coins a day),
but ~5 trades a day that GeckoTerminal never scores stay open for good and push the night test and P past
their 5% unresolved gates. Fix the scoring before Nov 14 (your call). `python research/test_calendar_check.py`
prints every test's progress and date (counts only).**

Paper data since Oct 2. Every line below is already measured by the bot; the decision rule was fixed in advance.

**The calendar and how the tests interact: research/TEST_CALENDAR_OCT26.md** (Oct 26 audit; its five code bugs fixed
the same day, before any data was read). The rule that matters most: hold every settings-changing verdict (NIGHTS PAY,
P HOLDS, a buy-level WINS) and apply them together at one UTC midnight, after the graduates test reads (~Dec 11) or
at test 2's end (Jan 25): each change restarts the certification at a higher bar (120, 240, 400, 600) and mixes the
other tests' windows. A third slot is the exception (any time after Nov 20). Never run a test on the laptop's journal.

| # | What | Where | Decides |
|---|---|---|---|
| 212 | **The graduation share** of the rule's buys (break-even ~85-88%) | `memebot report` scorecard; `memebot live-check` | Real money at all (research/LIVE_READINESS.md) |
| 307 | Telling never-graduates apart at the buy, out of sample | `memebot export-shadow shadow_oct11.csv`, then `python research/nevergrad_entry_study.py --fresh ...` | An entry filter, if anything passes |
| 263, 265 | The agent-timed sale and the hybrid on our own coins | report: paper vs shadow by exit; "selling at other times" | Keeping them on (expect ~+1 and ~+10 points) |
| 283 | Judging the hybrid at 15 s instead of 30 s | "selling at other times" (15 s vs 30 s) | Switch only if 15 s leads for 2 weeks |
| 285 | The night skip, now on (**second look on the export, Oct 14**) | the export's hour column; the report's "skipped hours" line | Keep it, change the hours, or swap it for a stricter night rule (below) |
| 281 | Spike exits (5x take-profit; 3x then a 40% trail) | report: "spike exits" | Switch on if it gains for a week |
| 217, 216 | The dead-coin exit (sell a curve crash that doesn't bounce) | report: "dead coin" lines | Switch on if it gains and sells no graduates |
| 198, 208 | Coin types: one-buy launches, one-wallet climbs, small buys | report: "by how it climbed to 85%" | Skip a type that keeps losing for 2-3 weeks |
| 262, 274 | Steady vs choppy coins at the buy | report: steady/choppy line | Half size on choppy, only if it splits the same way |
| 152 | The shadow variant table (buy at 80/87.5/90/92.5%, model's top third, ...) | report: variants, with a noise band (87.5% and 90% as counts until #347's test reads) | Adopt by hand only a variant that keeps leading; the buy level only by #347's test (item 8 below) |
| 153 | The graduation model's live picks | `memebot graduation-model` | Gate trades only if its picks lead |
| 172, 107-109, 112, 290 | Holders, creator history, livestream, socials, SOL's 1-hour move (new) | `memebot feature-report` | Nothing passes until it holds in both halves |
| 179 | The insider alarm (sell when the biggest holders sell) | report: insider alarm line | Switch on if it beats holding |
| 210 | Selling at other times inside the buyback | report: 240-360 s line | Move the sale only if one time keeps winning |
| 188, 248 | What jackpot coins looked like at the buy; jackpots a month | report; feature-report | Sizing stays small unless they share something visible |

### When the home PC's export arrives (`memebot export-shadow`)

1. ~~**#307:**~~ **read Oct 16: NO.** No lead reached the bar; a big top holder (L3) and night buys (L4) are
   plausible and stay measured; V90 no, keep 85% (research/nevergrad_entry_study.py, RESULTS F).
   Since Oct 16 (outside review of the pre-registrations) its window, population and missing-outcome rules are
   fixed in the script's docstring ("ADDED OCT 16"): the hour is the buy's, the skip value is over all buys, V90 only
   compares triggers settled on both sides, and over 5% unresolved means "export again later", not a reading.
2. **#285, night trading (asked for Oct 14; the skip is on from the pull):** `python research/night_test.py` on the
   home PC (it reads the journal; no export needed). The Oct 10 rule, written out in full on Oct 16 after a second
   outside review (research/REVIEW_OCT15.md, "The pre-registration review": "night below day" didn't say mean or
   median, and the interval was for night minus day, not the night mean). Buys by the hour of the BUY, whole UTC days
   from Oct 17 (amended Oct 21, fifth review Part A: the Oct 16 read of F had seen the nights of Oct 10-16), at
   audited costs under the bot's exits. A qualifying night has 3+ buys each side; 20 needed (10 until the power
   study of Oct 20, research/power_study.py: at 10 a real night effect failed half the time), else INSUFFICIENT (run
   again later, nothing changes; about Nov 7). Until it has read them, the report shows the night coins and the
   slow-market coins as counts only, so nobody sees the tests' own numbers first. PASS needs all three: the night median below the same day's other
   hours' median on more than half the nights, the night mean below 0, and its day-block 90% interval below 0. PASS:
   keep the skip. Amended Oct 20 before any night of its window was read (fifth outside review, Part B): FAIL used
   to turn the skip off whenever PASS failed, which threw a real night loss away 40% of the time. Now NIGHTS PAY
   (the night mean's interval above 0) turns it off (`memebot set strategies.boost.skip_hours_utc=[]`), and anything
   else is INCONCLUSIVE: the skip stays, nothing is claimed. The first decisive run is
   written next to the journal and later runs repeat it. The report's skipped-hours line is a diagnostic only.
   Reported, never decided on: the other 4-hour blocks (six looks: a block counts only at p < 0.05 / 6 and then has
   to hold on a later stretch of data before the hours move) and a stricter night ("buy at 90%" on the night coins
   vs skipping them), which also needs a later stretch to be adopted.
3. **#263, #265:** the agent-timed sale and the hybrid on our own coins (paper vs shadow by exit).
4. ~~**#314:** the pump.fun app's share of the climb's buys~~: screened Oct 16 on S and W, **NO** (nothing to run on
   the export; research/LEAD_T_OCT14.md).
6. **ON HOLD (Nov 6): don't run `/research entities` yet.** T and M read the coin's trade tape (tape_buyers,
   tape_avg_buy_sol, the model's tape_ features), which comes from pump.fun's swap-api, refused since ~Oct 30. A buy
   without a tape still counts toward the 1,200 but is never flagged, so a read now would test a diluted rule. The
   owner chose to restore the tape (Nov 6): memebot/data/chain_tape.py reads it from the chain (Helius) for the
   coins the rule passed, and fills in the triggers since ~Oct 30 (logged as an amendment). Run `/research
   entities` only once `memebot doctor` shows the tapes recorded for the buys since Oct 30. E reads holder
   snapshots from the RPC and isn't affected.
   **#320 and #323, wallet clusters and a thin crowd at the buy:** from ~Nov 1, Telegram `/research entities` (or
   export, then `python research/nevergrad_entry_study.py --entities research/shadow_<date>.csv`). It reads E (the
   wallet clusters, recorded from the Oct 16 pull) and T (few buyers / big buys on the trigger's tape, cuts frozen
   Oct 19 from an exploratory scan of F: +3 points a buy on F, unproven). Since the power study (Oct 20, Ideas #330):
   T and M read only with 1,200 buys in their window (about Nov 1), E with 800 snapshots that count; earlier runs say
   NOT READ YET and keep nothing.

5. **#157, #156 (pre-registered Oct 15, #316):** `python research/pace_week_study.py` on the home PC. It reads the
   journal itself, so no export is needed. Do slow market hours lose (the bottom third of graduations in the hour
   before the buy)? Do weekends? Each is only a LEAD by the bar in the script's docstring, and a lead is measured
   for two more weeks before any rule (`--confirm-from DATE --cut G`; the numbers that decide it were fixed Oct 16).
   Run it in the first week home: the journal forgets launches after 30 days, so the oldest buys drop out.
   Third review (Oct 20, REVIEW_OCT15.md): `/research paceconfirm` now takes P's date and cut from its discovery
   record next to the journal (it refuses without one); the certification test restarts under its next number when the
   home PC pulls this (the scoring versions joined its fingerprint); every policy result is scored again.
   M (pre-registered Oct 20, Ideas #327): a model frozen on F, its riskiest fifth skipped; read with T on the same
   `/research entities` run, once, with 1,200 buys (about Nov 1).
   P's forward check (amended Oct 20, Ideas #330): 28 days, Oct 17 - Nov 13, and its day-block interval must be below
   0 too (as written it held a third of the time with no effect): `/research paceconfirm` from Nov 14.
   The fourth outside review (Oct 20, REVIEW_OCT15.md, last section): the certification test restarts under its next
   number when the home PC pulls it (1-second scoring version 3, candle hybrids count their fixed sale); E counts
   only snapshots of the new method (ent_v 3) and reads with 800 of them; M reads a feature group observed after the
   replay's buy as missing. A damaged verdict record now stops a reading instead of being skipped.
   E's window starts again at the first TIMED snapshot (the second review, Oct 19): it needs about a week after the
   home PC pulls that version. Running `/research entities` before then is harmless: it says NOT READ YET and
   records nothing; each of E and T keeps its own first verdict in entities_verdict.json next to the journal.
   P's skip is built and off (Oct 19, Ideas #157): if the forward check HOLDS, `/switch slowmarket on` on Telegram
   (or `memebot set strategies.boost.slow_market_max_grads=40`) turns it on. Amended Oct 20 (fifth review, Part
   B): only "HOLDS: a slow-hours skip may be proposed" turns it on, which also needs the SLOW buys' own mean below 0
   with its day-block interval (the skip's gain); "HOLDS, NO GAIN SHOWN" leaves it off. The trading plan: Ideas #325.
7. **#344, a third BOOST slot (registered Oct 22):** Telegram `/research slots` (or `python research/slot_test.py`)
   from about Nov 20. It replays the same rule buys through 2 and 3 slots over 28 days from Oct 23 (days with the
   scanner up 12 h+; it runs on until 20 such days) and reads once: THIRD SLOT, KEEP TWO or INCONCLUSIVE. Meanwhile
   `memebot report` shows how many coins 1, 2, 3 or unlimited slots would buy, and the third slot's extra coins
   from before the window with their results; the window's own stay a count until the test reads them.
8. **#347, the buy level (registered Oct 26; your "maybe 87.2%"):** Telegram `/research levels` (or `python
   research/entry_level_test.py`) from about Dec 1. From the pull the shadow book also replays 87.5% and 92.5% on
   every trigger (80% and 90% as before; no extra requests, the certification's fingerprint unchanged). The test
   compares the bot's 85% with 87.5% and 90% on the same triggers from the first midnight after the pull, counting
   only buys the bot's own look could make, and closes at 28 days with the scanner up 12 h+ and 6,000 triggers. It
   reads once: 87.5% WINS or 90% WINS (its interval above 0 after the correction for two levels: a proposal to change
   buy_frac, which starts a new certification test), KEEP 85% or INCONCLUSIVE (85% stays either way). F (Oct 2-16)
   had 85% at or near the top of 60-90%, 90% within its noise. Until it reads, the report's variant table shows the
   87.5% and 90% rows as counts only. Amended Nov 26 (your yes): the read also prints each level's per-buy lift
   against random skips. A WINS whose per-buy lift is "not better than random skips" is buying less, not buying
   better: treat it as no.
9. **#351, park the give-ups (registered Oct 26, research/GRADUATES_PREREG.md):** `python research/graduates_test.py`
   (needs the RPC in config.yaml) once 400 rule buys from Oct 28 have been given up at the 2 h time stop (~32-42
   days, about early December). On F, 6.8% of give-ups graduated within 24 h and got the buyback (worth 1.42 stakes
   against 0.53 at the time-stop sale); keeping every give-up 24 h instead of selling it gained +0.045 stakes a
   give-up [+0.003, +0.093], ~+0.7 points a rule buy, on only 13 late graduates. Reads once: PARK (build it as a
   shadow line, then paper), SELL (the time stop stays) or INCONCLUSIVE (nothing is built).

11. **#368, test C: does a broad crowd at the buy predict the jackpots? (registered Nov 7, research/crowd_test.py):**
    Telegram `/research crowd` (or `python research/crowd_test.py`). It starts the first UTC midnight after T and
    M are read (item 6), so no buy is in both, and reads once at 1,200 closed scored buys or 60 days (~8-9
    weeks). Before that a run shows counts only. CROWD PREDICTS: build a shadow sizing line, then decide;
    NOT SHOWN or INSUFFICIENT: nothing changes. Needs the chain tape working (doctor's curve trades above 0).
    Prior (Nov 8, Ideas #377): the crowd's direction flipped week to week before F (C's score AUC 0.19 in
    Sept 25 - Oct 1, 0.74 in Oct 9-14), so NOT SHOWN is the likelier read.

15. **#404, paper test L99: the late-curve rule on the bot's 5-s look (registered Nov 15,
    research/PAPER_TESTS_NOV15.md):** Telegram `/research l99` (or `memebot l99`). Nothing to switch on: it starts
    the first time the bot runs after the update (paper mode, the on-chain feed), with a paper book of its own
    (BOOST, the paper wallet, the vault, the certification and the fingerprint 1eef0f8e are untouched). Buys
    0.07 SOL on paper at the first look after a coin's first sight that finds a new trade at 99-101% of the
    graduation price, within 2 h of its trigger (the research rule exactly; no fills 00-06 UTC),
    sells 20% under the fill on the curve, at 1.7x in the pool, else at g+302 s. Reads once at 150 closed trades or
    60 days; before that a run shows counts and timings only. GO (P(mean <= 0) < 0.05 and the mean without the top
    1% above zero) goes to the owner with the certification's steps, never straight to real money; NO GO or
    INSUFFICIENT: the rule is dropped. Off with `memebot set paper_tests.l99=false`. Parity: the bot's own decision
    and exit code reproduces the auditor's 601 discovery trades exactly (research/l99_parity.py).

16. **#404, paper test E120: the early model at first sight + 120 s (registered Nov 15,
    research/PAPER_TESTS_NOV15.md): NOT RUNNING, the owner's decision.** Its rule is built in the bot's own code
    and reproduces strat-wild's 516 discovery trades exactly (research/e120_parity.py), but its features need every
    trade of every coin the scanner sees (~1,000 a coin), which costs ~1.0-1.4M Helius credits a month: over the
    free plan. Choices: a paid RPC plan (~$49 a month), an amendment (features from the feed's states), or drop it.

14. **#397, test V: does skipping the busiest coins pay? (registered Nov 12, research/busy_test.py):** Telegram
    `/research busy` (or `python research/busy_test.py`). Skips a buy whose coin traded 100.6+ SOL in the 5 minutes
    before the trigger. On the buys since Oct 17, which already exist on your PC: it may read the first time you run
    it (at 800 closed buys). SKIP BUSY PAYS: a shadow skip line, then your call; else nothing changes.

13. **#395, test FP: does riding a farmed BOOST coin pay? (registered Nov 11, research/farm_paper_test.py):**
    nothing for the home PC: a cloud scheduled task records each day from Nov 12 (paper only, farmed coins only,
    never the rule's) and reads once after 14 days with 80+ coins (~Nov 26; up to day 28). PASS would be a lead for
    a separate, real-fill test; NO closes the idea.

12. **#390, test W: does the last few days' jackpot pattern pay over the next two? (registered Nov 9, the owner's
    idea, research/week_pattern_test.py):** Telegram `/research pattern`. Two versions: learn on 3 days, use on
    the next 2; and the owner's, learn Mon-Wed, use Thu-Fri. On the buys since Oct 30 (recorded, never read),
    reads once at 2,000 closed use-day buys or day 75 (~early-mid December). PATTERN PAYS: build a shadow skip
    line, then decide; else nothing changes. On F (5 tries) the idea made nothing; its one full week +14 points.

10. **#372, screen A1, a second BOOST? (registered Nov 6, research/MECHANICAL_FLOWS_NOV06.md):** nothing for the home PC.
    A cloud scheduled task runs `python research/a1_screen.py record` every Monday 00:05 UTC from Nov 9 to
    Jan 4 and pushes each scan (research/a1_screen/). It reads once on Jan 4: FOUND (a regular, fixed-size buyer
    big next to its pool, seen twice: register a front-run test before reading any of its prices) or NONE (the
    topic closes). No price or return is read.

## 3. Before the first real trade

**The go/no-go is changing (Oct 15, outside review):** `memebot report` now shows a "real-money certification" score next to the old gate: a betting score on whole days that a lucky look can't fool (research/REVIEW_OCT15.md, memebot/strategy/certify.py). It starts at the first midnight after the pull. At the 0-2% a trade measured so far it won't reach GO; at +6% it would in ~6-9 weeks. Measured Oct 20 on F's own days (research/go_timing_study.py, fifth review Part B): at F's +2.3% a buy (book costs) GO within the 90-day test 8% / 4% / 2% of the time for test 1 / 2 / 3, without its best coin about never; at +6% a buy 84-94% (median day 40-53), at +8% always (median day 26-35). The test is fine; the edge is too thin to show. But Oct 21 (Ideas #336): counting only the coins the bot's own look could buy, F reads +8.1% a buy and GO within 90 days 70-86% (36-60% without the best coin): most of the gap is what the test counts. Oct 21, an honest forecast (Ideas #337, research/edge_forecast_study.py): on these coins GO needs a bigger edge than the replay-population table above says. There are ~42 a day, not ~65, so exactly +6% a buy gives GO in 90 days only ~30%, and +8% ~70-75%. Averaged over the uncertainty about the edge (a sceptical prior), a GO in the first 90 days is about 1 in 4, up to 1 in 2 if F's level is the truth; the edge being above 0 is about 9 in 10. Built Oct 21: it now counts only those (certify.eligible, boost.bot_would_buy: by explicit decision classes since the fifth review's Part A, so a coin the rule refuses after the look, or a decision nobody listed, doesn't count), in the same update as the pending one, so the home PC starts one new test number, not two. Switch the gate to it once it has run a while. Since Oct 16 it scores the whole test from a ledger the bot writes once per settled day (not the 30 days in memory), counts every rule buy the bot's look could make (since Oct 21) whatever the paper bot then did, starts a new test when a cost setting changes, and keeps its test count in `certify_tests.json` next to the journal, so `memebot new-journal` doesn't reset it (leave that file in place).

**The "below the plan" warning (Nov 7, your yes; memebot/strategy/below_plan.py):** `memebot report` shows a
second score under the certification's, report only. The certification can only say GO or "not yet"; this says
"the edge is probably under the +3% a buy we plan on" (expect no GO, rethink the plan) with at most a 5% false
alarm. From Nov 8 on the certification's written days. If the edge were 0% it would warn within ~6 months about
half the time; at -3% within ~3 months most of the time. It never trades or changes a setting. Nov 9 (your yes,
REVIEW15): it counts a trade the price data never scored as 0, not a total loss (so missing scores can't set it
off), says how many there were, and keeps its score across the 90-day certification tests.

**Crowding watch D (Nov 7, your yes; memebot/strategy/crowd_watch.py):** `memebot doctor` and `report` show who
else sells into the buyback before our sale, on ~10 of the bot's boosted coins a day: how much of the last
stretch's bags is out before 294 s, how many dump, how much lands around our sale, and the share of farmed
coins, beside the research's numbers. Tokens, counts and times only. It gets an alert once it has ~4 weeks of
its own baseline (about Dec 8).

**The sixth outside review (Oct 21, research/REVIEW_OCT15.md):** keep paper mode. The certification is advisory
and the old gate still decides. A GO, from either, must never turn real money on by itself: it is followed by the
checks below and your own decision. What changed:
- The certification counts a coin only when the bot's rule passed it in full, read fresh on-chain
  (`rule_check`). A candle-scored hybrid counts the lower of its two scores. GO needs the last 28 calendar days
  settled, 20 of them with buys, their average a buy at least half the test's own, and the last 14 days' average a
  buy above 0 (Oct 26, your call on the
  tail study, Ideas #353; it was "the last 14 days positive", which a jackpot-driven edge passes or fails by luck).
- An expired test waits for its last days, then hands on to the next.
- A damaged or lost `certify_tests.json` stops the test rather than starting over. The file now has a `.bak` beside
  it; keep both.
- These change the fingerprint (DECISION_CLASSES_VERSION 2, CERT_RESULT_VERSION 5): one new test number with this
  update, together with the pending one.
- Every coin the rule passed now gets its own decision path (prices at the decision, around the graduation or the
  time stop, and the buyback agent's buys), the input of the scorer the review asks for (research/EDGE_TEST.md).
- Plan on about +3% a buy forward, not F's +8.1%.

**The seventh outside review (Oct 21, at 6d6d14f; research/REVIEW_OCT15.md):** the sixth review's fixes were real but
"every finding fixed" said too much. What changed:
- A coin counts for the certification only when its rule check is recorded "pass": the mint check answered and,
  with the small-buy rule on, the climb was read. Paper still buys a mint it couldn't read; that buy doesn't count.
- Each decision keeps four times (the scan, the fresh read, the order, the outcome) and every time the rule passed.
- A restart restores each watch exactly: its next look at the same time, a slot wait without a look, one end per
  watch even after a crash.
- The certification fails closed: a history it can't trust shows STOPPED, not GO. GO waits until every one of the
  last 14 days is settled. A test's due days are written before it is renewed. An early stop is archived as
  invalid.
- Paper no longer fills a buy at the old price when the curve completed while the order was on its way.
- These change the fingerprint again (CERT_RESULT_VERSION 6, DECISION_CLASSES_VERSION 3), in the same pending
  update: one new test number. Keep `certify_tests.json` and its `.bak`.
- Research corrected: the non-SOL study is "not enough reason to add them", not "they lose" (#339). The board study
  saw no miss but proves nothing (#340). One disclosed look at an Oct 21 night is on research/EXPOSURE_LOG.md;
  that night stays in the test.

**The eighth outside review (Oct 22, at 0a611f3; research/REVIEW_OCT15.md):** still paper only. What changed:
- Every watch gets exactly one end, decided by the ledger itself: a failed write is retried, and a restart ends
  every watch left open, even ones older than the 30 days in memory. A restart now keeps the running loop's exact
  look schedule, slot waits included.
- A coin counts as a rule pass only after every refusal is known. The order's send time is stamped where it really
  goes out. Every decision keeps its clocks, even when something throws.
- The certification no longer renews an expired test at startup before writing its last days. A gap in its
  ledger stops GO. The first GO day is found inside a catch-up. An archive names the days it never settled.
- Every exit setting is now in the fingerprint. That changes it again in the same pending update: still one new
  test number. Keep `certify_tests.json` and its `.bak`.
- Paper no longer sells at an old price from a curve that just completed: the sale waits for the pool, as live.
- The cost audit (#341) is now a fixed, read-once protocol, and its result sets the scorer's primary costs.

**The ninth outside review (Oct 22, at aa4d6ae):** it found a bug the eighth round added (two failed ledger writes
in a row crashed every scan's retry, before the watched coins were checked), now fixed. Also: an unreadable ledger
no longer leads to a second watch end; a paused account no longer hides the night or slow-market skip; a GO now
needs the ledger as written and a test whose identity matches the lifetime record; decision paths follow the bot's
own buys and are collected again (version 3). The known-open list is at the end of REVIEW_OCT15.md.

**Before the update, a live paper run (Oct 22):** today's code ran live in paper here for 25 minutes over
three starts, and then upgraded a journal written by the Oct 18 version (the home PC's most likely one). No errors.
Two bugs were found and fixed: the scan re-read other launchpads' coins on-chain every minute, and a settings change
before a test's first day spent a test number. On the home PC the update starts one new test number, as planned;
the old test is kept, marked as stopped by the settings change. Details at the end of REVIEW_OCT15.md.

**The tenth outside review (Oct 22, narrow):** the report could say GO on a day it computed before the bot had
written it; GO is now the written ledger's alone. Paper now fails an order the way live would when the price moves
on the way (live's price floor before sending, the slippage limit on-chain), and a manual or alarm sale takes the
chain's price, not a lagging indexer's. A faster pool read around the hybrid's 30 s call was built, then
taken out by the eleventh review (on the whole exit it gains nothing).
Measured for the owner: with 2 BOOST slots the bot takes 68-74% of the rule's buys, with 3 about 85-88% (F,
Oct 2-16); the slot count is the owner's call (Ideas #344) and doesn't restart the certification.

**The eleventh outside review (Oct 22, narrow):** four findings, all fixed. A GO now needs the written ledger
and everything settled since; paper's order checks compare the same numbers live does (a test runs both on a grid);
the faster read at 30 s is gone again. A paired 2-vs-3-slot replay is registered (Ideas #344). No settings changed
this round: the pending update still starts one new test number.

**More data from the update on (Oct 22, Ideas #346):** every graduation (not only the bot's coins) is kept and
read again 24 h later: its price at 5 min to 24 h, the day's high and low, when it stopped trading. `memebot
export-graduates graduates.csv` writes it out for a study; `memebot doctor` counts it. The market's pace (launches,
graduations, SOL price) is kept every ~10 minutes. None of it changes how the bot trades or the certification.

**pump.fun's Oct 19 redeploy, checked Oct 26 (research/LIVE_PATH_OCT26.md):** the live path still works (only a field
appended to the trade events changed; layouts, instructions and ids didn't; buy and sale rehearsed on a mainnet fork
through the redeployed programs). tests/test_live_path_oct26.py locks the layouts in on recorded data. Before any live
trade, run that file's six home steps (net-check, the Oct 19 alert, live-check --swap, the three fork rehearsals). A
wallet's first trade on each program pays a one-time ~0.00135 SOL account (not in the cost model; negligible over
many trades).

Still to do before money, in this order (the seventh review's finding 12):
1. Freeze the cost audit's design (Ideas #341, now with a fixed sample) and the scorer's execution model. BUILT Oct
   26: research/cost_audit.py (FREEZE and SALT still None: set both in one commit to freeze it; then `python
   research/cost_audit.py --smoke <a recent day>` on the home PC first, and `--collect` once a day during its
   14 days; it needs a private RPC in config.yaml).
2. The decision-anchored scorer with a reference account (EDGE_TEST.md: the twelve steps and the eight-part table).
   Its clock starts only after its contract is timestamped. BUILT Oct 26 (round 4): research/scorer.py and
   memebot/strategy/scorer.py, the design and the freeze list in research/SCORER_OCT26.md; its six constants stay
   None until the audit is read (`python research/scorer.py --propose` prints them), and it refuses to run until
   then.
3. A measured landing time. The research assumes the fill ~7 s after the look and paper fills after 900 ms;
   neither is measured. The cost audit can't measure it either (it sees landed swaps only), so it comes from the
   first live stage below. Until then a GO is conditional on the frozen execution model.

The first live stage the review proposes, to freeze before the first order and start only with your approval. It
is an execution check, not a profitability test:
- **Size:** a fixed 0.05 SOL, one open position, no compounding or top-ups.
- **Length:** stop after 100 round trips or 14 days, with a manual review after the first 10.
- **Loss limits:** pause for the day at 0.10 SOL lost; end at 0.25 SOL lost or 0.25 SOL down from the peak. Every
  open stake counts as lost, and fees, failures and retries are included.
- **Pause on:** any unexplained balance or position mismatch, a duplicate or unexpected transaction, an unknown
  outcome, a program change, or a confirmed sandwich.
  (Nov 7, research/MEV_SNIPERS_NOV06.md: today's `memebot sandwich-check` can't confirm one: it looks inside one
  block, where 6% of sandwiches now are, and reads pump.fun's blocked trade list. Rebuild it from the chain,
  across 12 slots, before the first real trade; MEV costs us ~0.1 points a round trip, nothing to change.)
- **Timing:** no entry on a quote over 2 s old. Pause after a decision-to-landing delay over 20 s, or 2 over 10 s in
  the last 10.
- **Costs:** after 20 round trips, pause if execution drag is more than 2 points over the model.
- **Buy fee (Ideas #272):** each buy's priority fee 0.0001 or 0.00002 SOL at random; the sale's stays 0.0001.
  Count failures and landing delay by fee; keep 0.0001 unless the cheaper one is clearly no worse (100 trades can
  only show a large difference). Primary outcome (eleventh review): net value per assigned buy opportunity, missed
  and failed buys included; the cheaper fee wins only inside a non-inferiority margin frozen before the first order.
- **Timings (eleventh review):** every attempt records decision, quote, simulation, send, landing slot and confirmation
  separately, with the built quote, the minimum out, our price floor and what it paid, unsent refusals included.
  BUILT Oct 26: the journal's order_attempts table, one row a try (live, and paper marked simulated), and `memebot
  report`'s "Order attempts" lines (outcomes, decision -> landing median/p90/max with the over-20 s and 2-of-10 counts,
  the quote's age at the send, failures by reason). Not yet: a sale's decision has no monotonic stamp (the exit pass's
  time).
- **The rules, BUILT Oct 26 (round 4; memebot/risk/stage.py):** live refuses a buy whose quote is over 2 s old at the
  send (sales and sweeps exempt), and pauses new buys on a landing over 20 s, 2 over 10 s within 10, drag over +2
  points from 20 round trips (the model's estimate is now kept with each buy's attempt) or an unknown outcome, until
  `memebot reset-kill-switch`; paper only reports them. What's left to you, and the tail study's point that the stage
  ends on its loss rule about half the time whatever the edge: research/LIVE_READINESS.md, "The first live stage".
- **After any pause:** nothing loosens by itself, and it resumes only with a written diagnosis and your approval.

**Live-path audit (Oct 15, outside review):** ten findings on the real-money path, all checked and fixed: never
signing a third party's transaction unsimulated, every transaction journaled before it is sent (a stop mid-trade is
settled at the restart, a landed buy adopted), no write-off on one zero read or a failed look-up, a 50% slippage
ceiling (was 99%), no wallet-wide fill measurement, signed proceeds, failed-sale fees on the position, and paper no
longer filling at an old price (research/REVIEW_OCT15.md). The fork rehearsal's pool round trip passes on this code;
run its curve mode on the home PC (`python research/live_rehearsal.py curve`) before the first real trade.

**Before real money (outside review, round 5, Oct 16):** set `execution.verify_rpc_url` to a second RPC node from
another provider (a fill is booked only when both nodes agree); keep `execution.router: build` (a live start refuses
anything else). Profit sweeps now go through /build too.

research/LIVE_READINESS.md has the checklist and the go/no-go. New since Oct 12:
- **#311:** Jupiter's /build now returns `route_v2`, which the signing guard refused: every live trade would have
  failed as "unsafe route". Fixed and tested Oct 13. `memebot live-check --swap` must pass the week you go live.
- **#311:** the live path now has a full rehearsal on a mainnet fork (research/live_rehearsal.py): real Jupiter
  routes and pump.fun's real programs, a throwaway wallet, no money. Real costs there: 1.25% each way on the curve
  and on PumpSwap, ~0.0001 SOL a transaction, a one-time ~0.0027 SOL of pump.fun accounts per wallet: exactly what
  the cost model assumes.
- **#309:** the five security steps at the end of research/SECURITY.md (yours).
- **#294, #298:** size and bankroll: `risk.risk_per_trade_pct` (default 1.5 = 5% of equity a trade, which shrinks the
  bankroll at this edge; 0.3 at 10 SOL), from the graduation share you measure.
- **#132:** the dynamic priority fee's ceiling is 0.0005 SOL since Oct 13 (was 0.003, 6% of a trade).
- **#272, #288, #303:** on the first real fills: landing times, a lower buy priority fee, a shorter blockhash.

## 4. Tested and dropped (don't revisit without new data)

| Idea | Result | # |
|---|---|---|
| Averaging down by doubling, banking each small rebound (a "98.9% win rate" bot; any market) | a simulation, Oct 21 (7 doublings 2% apart, sold at +1% over the average, 0.1% fees, 20 years of made-up hourly prices): a 98.5-98.9% win rate in every market, but the average loss is ~85x the average win. It lost with fees in random, rising, falling and sideways markets alike. Never selling at a loss makes every closed trade a win but leaves a losing bag (up to 19 years open), and in a rising market buying and holding made far more. Doubling only reshapes the results; it adds no edge. Only a real tendency to bounce back could pay, traded at a fixed size with a stop | - |
| A stop-loss | crashes go through it in seconds; loses on every set | 291 |
| Trading on another platform (Nov 15: 20+ launchpads, 6 chains; research/PLATFORMS_NOV15.md) | none has a BOOST-like buyer of each graduate; four.meme, the one that promises one, had 1 graduation and no buy in ~17 h; pump.fun still ~77% of launchpad trading; porting another chain ~40-50% of the bot plus a new certification | 297, 370 |
| Holding winners longer | the runners crash with the rest first; -50 to -100 points a trade | 308 |
| Selling never-graduates early (after N min, or at +1%) | late graduates are the best trades; every rule lost | 306 |
| Telling never-graduates apart at the buy (8 leads, 26 numbers) | nothing passed on our own data (the export is the last test) | 307 |
| Order flow after graduation as a wipe-out warning | adds nothing to the price | 275 |
| Creator/group pumps, BOOST farmers, climb buyers' records | chance level | 83, 180, 205, 256 |
| Copy trading, KOL calls, paid promotion, socials | no edge; promotion is the promoters' exit | 70, 249, RESEARCH.md |
| Exits by market regime | no | 295 |
| Other strategies (migration, momentum, swing, base, flush, survivor) | no better than random entries after fees | POSTMORTEM, REAL_DATA_RESULTS |
| Other launchpads, other pump.fun plays | nothing else has a BOOST-like bid | 243, 297 |
| Sizing up on "likely pumps" | reversed out of sample | 247 |
| Timing the 30 s hybrid sale to the agent's buy | the wait costs more than the lift on sliding days (-2.8 a graduate Oct 4-6) | 312 |
| Buying graduates already at 1.1x+ at 30 s (no curve risk) | -2% a trade after costs (Oct 4-7, Oct 12), -17% (Oct 9-10) | 313 |
| Coins quoted in PUMP, USDC and other tokens (+13% coins) | not enough reason to add them: they sell off after graduating, -26% / -11% a buy vs +47% / +22% on SOL coins built the same way and +18% on SOL graduates of the same hours (Oct 4-5, graduates only; neither control is fair, so not proof they lose) | 339 |
| A better coin source than the graduating board | no miss seen: 45 of 45 of our kind, none of 7.8 buys lost, every poll at 85%+ listed the coin (Oct 21 night). Not proof the board is complete | 340 |

## 5. Later or optional

A server instead of the home PC (#95, docs/VPS.md); Telegram commands (`memebot telegram-setup --allow-update`); more
BOOST slots once the edge is shown (#253); Robinhood Chain / Pons (#37, #44); closing the token account inside the
sale (#273).
