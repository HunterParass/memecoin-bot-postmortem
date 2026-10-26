# Exposure and amendment log

Who saw which outcomes inside a pre-registered test's window, and every change to a test's rules, in time order. A
test's verdict means what it claims only if its rules were fixed before anyone who sets or amends tests (Claude,
the outside reviewer) saw outcomes from its window. When that slips, this log keeps the slip on record. The exposed
block is neither dropped nor renamed "untouched". Started Oct 21 after the seventh outside review (finding 11), and
backfilled from the commit history and the studies' own notes.

The tests and their windows:

| Test | Reads | Window | Rules frozen |
|---|---|---|---|
| Night test (research/night_test.py) | the bot's journal, buys 00:00-05:59 UTC against the same day's rest | from Oct 17 00:00 UTC (amended Oct 21), 20 qualifying nights, about Nov 7 | Oct 16; window amended Oct 21 01:57 UTC (193259b) |
| P, slow market (research/pace_week_study.py, `/research paceconfirm`) | the bot's journal | Oct 17 - Nov 13 | Oct 16; day requirement Oct 21 (b0503d7) |
| Certification (memebot/strategy/certify.py) | the bot's own ledger of settled days | from each test's start midnight | each test's settings fingerprint |
| Entry level (research/entry_level_test.py, Ideas #347) | the bot's journal: 85% against the 87.5% and 90% shadow variants on the same triggers | from the first UTC midnight after the home PC records the new levels (not before Oct 27); closes at 28 counting days and 6,000 triggers | Oct 26 |
| Park the give-ups (research/graduates_test.py, Ideas #351) | the bot's journal: rule buys given up at the 2 h time stop, their graduations within 24 h (the graduates table) and the curve's price at 24 h | rule buys from Oct 28 00:00 UTC (and the graduates table's first row), 400 give-ups | Oct 26 |
| Edge test (research/EDGE_TEST.md) | the bot's journal | not started: its clock starts at the first eligible midnight after its contract is frozen (eighth review: this row said "from Oct 21"; EDGE_TEST.md says its clock hasn't started) | not frozen yet (the scorer isn't built) |

## Log

| When (UTC) | Who | What was seen | Overlaps | What was done |
|---|---|---|---|---|
| Oct 16 | Claude | F, the home PC's shadow export through Oct 16 22:18 (shadow_oct16.csv), including its night buys (lead L4: 22% never graduated vs 15%, skip +3.6) and the B.1 study's journal totals for Oct 2-16 | the night test's original window (from Oct 10) | Fifth review, Part A, finding 2: the window moved to Oct 17 00:00, after F's last trigger, before any later night was read (amended Oct 21 01:57, 193259b). F stays exploratory data. |
| Oct 21, between 07:04 (the end of the data printed) and 09:11 | Claude (printed in this session; the numbers later went into research/quote_coin_study.py's docstring, which the outside reviewer read at 6d6d14f) | The non-SOL quote study's live set printed the rule's results on the SOL coins of the research watch, Oct 21 03:08-07:04: 28 coins, 2.8 buys, -24% / -8% a buy (300 s sale / hybrid), median 0.79x at g+300. Replayed from pump.fun's 1-second candles, not the bot's journal, but the same kind of coins in the same hours. | Night test: the Oct 21 night, 03:08-05:59, and its comparison hours 06:00-07:04. P: all of it (P reads every hour from Oct 17). The certification's days. Not the edge test, whose clock hasn't started; its start must come after this. | Hidden from then on (4f50706, 09:11): the live set's SOL results aren't printed. Disclosed in the study's BLINDING note. No test's rules changed because of it; all were frozen before (the night window at 01:57 the same day). The Oct 21 night stays in the night test as registered. |
| Oct 21, 03:08-09:00 | Claude | The board capture study printed counts on SOL graduates of that night: 45 of our kind, the rule would buy 7.8, all on the board. Counts of buys only, no returns. | The same hours as above | Counts only; nothing changed. Logged because a count is still information about the window. |
| Oct 21, at 6d6d14f | the outside reviewer | The repository, including the disclosed numbers above. Read-only by its own statement: no data files or exports opened. | As above | None. |
| Oct 21 (seventh review) | Claude | The quote study rerun after its fixes. The live set's SOL results stay hidden. The non-SOL coins and Oct 4-5 (set H, set O) are outside every test's window. | None | The statements that "no one who sets or amends a test has read a night result after Oct 16" (research/night_test.py, research/REVIEW_OCT15.md) now name this exception. |
| Oct 22, 02:44 | Claude | A live paper smoke run in the cloud container (its own journal, not the home PC's). While stopping it, I tailed its log and saw three results: one closed BOOST buy (sold at about -70%, the 30 s exit then the buyback sale), one other buy that graduated while held, and the run's end equity (4.647 SOL from 5.000, about 24 minutes, night skip off). The coins traded 02:33-02:44 UTC. | Night test and P: the same kind of coins in the Oct 22 night hours. The home PC was off or just back that night, so these coins are probably not in its journal, but that isn't verified. The certification's Oct 22 day, if the home PC traded these coins. Not the edge test (not started). | None of these reads changed a rule. Since then, smoke runs are read only through the mechanics checker (counts, orderings, the certification record) and a warnings/errors grep, never the raw log. |
| Oct 26, ~02:00 | Claude (the pump.fun watch, research/PUMPFUN_WATCH_OCT26.md) | A web-search summary relayed a qualitative third-party claim of Oct 22, with no numbers, that PumpSwap graduations get a price pop after migration. Public, not our data; no outcome of ours was computed (the buyback's buy counts, sizes and timing only). | None of our journals. In spirit, any test about the price after graduation | Not used. |
| Oct 26 | Claude | F again (shadow_oct16.csv, triggers Oct 2-16 only; the script refuses later rows): the replay at 60/70/80/85/90%, to pick the entry-level test's alternatives and its minimum sample (research/entry_level_test.py, RESULTS F). Nothing from the journal after Oct 16. | None: F ends before every window | The entry-level test registered before any trigger of its window exists. |
| Oct 26 | Claude (the day-after study, research/day_after_study.py) | Only coins that graduated before Oct 17 were priced. Newest-first signature lists of F's never-graduates' curves returned later block times (discarded unprinted), and one fact showed: 4 bought give-ups and 9 other never-graduates of F have completed curves without a migration found before the cut (so they likely graduated after Oct 17). No price or result of them was read | None of the windows' trades (F's triggers are before Oct 17); H1's exploratory estimate counts the 4 as non-graduates (if any graduated within 24 h of its buy, the estimate is low) | Registered H1 before any trade of its window exists |
| Oct 26 | Claude (the live-path check, research/LIVE_PATH_OCT26.md) | Structure of a few transactions and accounts of coins that graduated on Oct 26 (a migration, a buyback buy, a curve trade, a Jupiter-routed buy): layouts, sizes, instructions. Their reserves sit inside the raw fixtures (tests/fixtures/*_oct26.json) and were neither printed nor read for prices; no buy-and-sell result of any coin was computed | None in practice: single trades, no rule outcome | Fixtures kept for the layout tests only |

## Amendments to tests (rules, windows, thresholds)

| When (UTC) | Test | Change | Before any outcome in the new window was read? |
|---|---|---|---|
| Oct 20 16:34 (dbdab92) | Night test | 20 qualifying nights needed, was 10 (the power study, research/power_study.py) | Before any night of today's window (from Oct 17) was read. But it came after the Oct 16 read of F's nights of Oct 10-16, then inside the window; that's why the window was moved (below). |
| Oct 20 20:29 (82b2ed9) | Night test | Three outcomes: PASS, NIGHTS PAY (turns the skip off only when nights are shown to pay), INCONCLUSIVE (was PASS / FAIL) | As above: before today's window, after F's Oct 10-16 nights were read. It makes turning the skip off harder, not easier. |
| Oct 21 01:57 (193259b) | Night test | Window from Oct 17 00:00 (was Oct 10) | Yes. The exposure above came about 4.5 h later and touched one night inside the window. |
| Oct 21 13:51 (b0503d7) | P | 20 covered days, and 10 days with both groups, needed (the sixth review's finding 3) | No. It came about 5 h after the Oct 21 exposure above. It came from the review's finding (one day of buys could pass every condition), a structural fix that reads no outcomes, and it can only make P harder to pass. P's own journal outcomes from Oct 17 haven't been read. |
| Oct 26 (the code audit) | Slot test (#344) | No verdict before the window's 28 days have ended (20 counting days could lock one early); a buy without a result is now counted (an open buy has no entry time, so the count was always 0) | Yes: no journal of its window has been opened (the home PC is down) |
| Oct 26 (the code audit) | Certification (the report's GO) | GO is checked with each trade still waiting for its final score counted as a total loss, where its day was left out (and with one such trade a day, a GO the ledger wrote never showed); the 14-day window stops at the test's last day. The ledger is unchanged | Yes: the ledger is written by the bot; nobody reads it before it is written |
| Oct 26 (the twelfth review) | Slot test (#344) | A buy holds its slot until the bot frees it: a never-graduate to the 2 h time stop (the shadow book's exit time ends one whose coin stopped trading at its last candle), a graduate the hybrid sold to its g+30 sale | Yes: no journal of its window has been opened |
| Oct 26, ~12:30 (the owner's call on the tail study) | Certification (GO) | GO needs the last 28 calendar days settled, 20 with buys, their mean a buy at least half the test's (was: the last 14 days positive, 10 with buys); CERT_RESULT_VERSION 7, so a new test number from the next start | Yes: a new test; the rule was chosen on F (Oct 2-16) and synthetic ledgers only |
| Oct 26 (the thirteenth review) | Certification (GO) | Also the last 14 days' mean a buy above 0, with the 28-day share rule (CERT_RESULT_VERSION 8) | Yes: no test has started under 7 or 8 (the PC is down) |
| Oct 26 (the thirteenth review) | Park the give-ups (#351) | Its reported-only lines (the rule's graduates' holding shares) print only with the verdict, not on every run | Yes: its window starts Oct 28 |
| each settings change | Certification | A new test number and fingerprint (CERT_RESULT_VERSION 6 and DECISION_CLASSES_VERSION 3 from the seventh review, in one update) | The ledger is written by the bot; nobody reads it before it is written |

## The rule going forward

- Any printout of a SOL coin's result from inside a registered window goes on this log the same day: who saw it,
  what, and which tests it overlaps.
- An exposed block stays in its test as registered. If independent confirmation is needed, register a separate
  later block before it starts.
- The check that settles "who saw what" is the run and access history: the commits, the session transcripts and the
  verdict records (research/registry.py). Another look at the outcomes doesn't settle it.
