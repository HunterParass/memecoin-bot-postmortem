# Nov 30: is the certification read ready? (written Nov 26, 2026)

## The answer

- **On Nov 30 the certification will almost surely say "not yet".** It would have without the outage too (about 99%).
- **The outage can't make a false GO.** Unscored buys count as total losses. That only pushes toward "not yet". A GO,
  if one ever shows, is still real.
- **But it is unfair to the bot.** About 6 days (Nov 21-26) were, or may be, written with every one of the bot's look
  buys unscored. Each such day is frozen at 7 buys and about -7 stakes, whatever the coins did. Written days never
  change, even when the trades are scored later. That halves the chance of a GO by Jan 31 (11% to 6% at our October
  forecast). The warning is almost unaffected.
- **The fix is one small amendment, and you said yes (Nov 26):** count Nov 21-26 as void (no buys, no result) in test 3.
  No setting changes, nothing restarts. It brings the GO chance back to about 11%. Under no edge it still never says GO.
  Built; it takes effect at your next `/update`.
- **A bug, fixed here (not installed yet):** after the outage the chain rescue scored the oldest look buys first, even
  those whose days were already written and can't change. Now the look buys of days not yet written go first.

## Your steps

Now, before Nov 30 (Telegram only, about 10 minutes). You said **yes** to the amendment on Nov 26; it is built:
1. Send `/update` (with your authenticator code) when Claude says it's pushed. It installs the void and the rescue fix.
2. A few hours later send `/doctor`. Paste the output to Claude. Claude checks two things: the shadow book scores
   again, and the line `certification: test 3 ... 6 days voided (scoring outage: 2026-11-21 to 2026-11-26)`.

On Nov 30, after 13:00 UTC (Telegram only, 2 minutes):
1. Send `/today`.
2. Find the line `verdict: certification ___ (test 3), warning ___`. Look it up in the table below.
3. Send `/doctor`. Paste the output to Claude.
4. Nothing else. Don't open `/report`, `/scorecard`, `/status` or `memebot report`: they show results.

| /today says | What it means | What you do |
|---|---|---|
| `certification not yet`, `warning not fired` | **Can't tell yet.** Expected (99%+). Not "no edge" | Nothing. Paper keeps running |
| `certification GO` | **GO.** The bot's buys made money by more than luck allows (1 chance in 240), even with the outage days counted as losses | Change no setting. Tell Claude "certification GO". No real money yet: the live checklist comes first |
| `warning FIRED since <date>` | **NO.** The edge is probably under the plan's +3% a buy | No live money. Paper keeps running. Tell Claude "warning fired" |
| `certification STOPPED` | Its record can't be trusted (a gap or a copied file). Not caused by the outage | Send `/doctor` to Claude |
| no verdict line, or `warning not shown (other costs)` | The verdict job hasn't run or can't read | Try `/today` again in 6 hours. Still missing: `/doctor` to Claude |

`cert test 3: N days, 6 voided` on the same line: N should read 26 to 28 on Nov 30 (fewer means days are waiting: tell
Claude). "6 voided" is the outage's days (up to 13 if the outage ran on: see the extension below).

Your decisions on Nov 30 (from the playbook):
1. "Not yet": keep paper as it is. Nothing to decide.
2. The vault-keyed sale stays **off**. The buyback agent's last buy was 319-327 s on Nov 21-23, above the ~312 s line.
   The bot messages you by itself if it drops under 312 s. Then tell Claude (switching it on is a PC step).
3. Any test verdict that says "change a setting" is written down and held to Jan 31. Two slots stay.
4. If `/today` says a test is READY (levels, the weekend check), send its command. Right after the outage it may say
   INSUFFICIENT (too many unscored trades). That keeps nothing. Try again a few days later.

## The amendment: void Nov 21-26 in test 3 (the owner's yes, Nov 26; built, in force from the next /update)

**What it does.** When the certification reads its ledger, the days Nov 21 to Nov 26 count as days with no buys and
no result. The stored ledger stays exactly as written. Every other day counts as written.

**Rule of thumb for your yes/no:**
- Say **yes** if you want test 3 to judge the bot only on days it could actually score. It changes no trading
  setting, keeps test 3 (no restart, bar stays 240), and loses 6 of 90 days of evidence. Recommended.
- Say **no** if you want test 3 exactly as registered. Then a GO by Jan 31 is about half as likely.
- Either way Nov 30 almost surely says "not yet", and the warning works the same.

**Why it stays honest.** Which days are void was decided from the outage (counts of unscored trades), never from how
the coins did. A day left out counts as a factor of 1 in the score. So "1 chance in 240 with no edge" still holds. In
the simulation it never produced a GO at 0% or -2% a buy.

**If the outage runs on (the extension).** The draft said: Claude extends the window while `/doctor` still shows look
buys waiting 7+ hours. The build reads that rule at the moment each day is written, from the ledger's own record: from
Nov 27 on, each written day in a row whose buys went out still unscored (its row's "unresolved" count above 0) is void
too; the first day written with none ends the extension for good. **And a hard end: no day after Dec 3 is ever voided**
(7 days past Nov 26). A straggler or two still open at a write is ordinary (before the outage doctor showed a few at any
time), and it must not keep test 3 from counting days. If scoring is still broken after Dec 3, it is your decision
again. Why not the doctor's count itself: it also counts look buys the chain rescue gave up on, which stay open for 30
days, so it might never read 0; and a doctor is a snapshot, the write is the moment that matters. Counts only, no
result. No human step. At most 13 days can be void (Nov 21 to Dec 3).

**Logged first.** The row goes into research/EXPOSURE_LOG.md (Amendments) at merge, the same day, before any read:

> | Nov 26 (the owner's yes, before any Nov 30 verdict was seen; built in memebot/strategy/certify.py VOIDS) | Certification test 3 (j 3, from 2026-11-02, settings 5875f66c) and the below-the-plan warning, which reads its ledger (and, under W2, its archived copy) | The days 2026-11-21 to 2026-11-26, written while the shadow book scored nothing (swap-api gone, GeckoTerminal refusing, the chain rescue not firing: the Nov 22 and Nov 23 rows), are read as void: no buys, no result (a factor of 1 in the score; settled days without buys in the 28- and 14-day windows; a broken-bound count kept). The extension, as built: from 2026-11-27, each written day in a row whose ledger row has unscored buys (unresolved above 0) is void too; the first day written with none ends it for good, and in any case no day after 2026-12-03 is voided (past it, a still-broken scorer is the owner's decision again; the draft's doctor count also holds look buys the rescue gave up on, which stay open 30 days). The stored ledger is unchanged; no setting, fingerprint (1eef0f8e; the PC's 5875f66c) or test number changes. Doctor and /today show the count ("6 days voided (scoring outage: ...)"). Chosen from mechanism counts only (research/NOV30_READINESS.md) | Yes: no ledger day, score or result of test 3 has been read; only the verdict word "not yet", expected ~99% before the outage |

**The code** (memebot/strategy/certify.py): `VOIDS` (:99-102) names the test by number, start and settings, so no other
test or journal is touched, and holds the extension's start and hard end. `void_days` and `read_ledger` (:525-550) read
a written ledger, the running one or an archived copy, with the void days as days without buys; `ledger` (:557-560)
uses them, so the GO check, the report, the verdict line, the archive at the test's end and the warning all see the
same days. `settle` (:607-614) writes the rows
as stored plus the new ones, never the void reading. below_plan.carried reads an archived copy through `read_ledger`
too (below_plan.py:95). Doctor's line (ledger_check.py:124-127) and `/today` (today.py:453-454) show the count. Tests:
tests/test_certify_void_nov26.py. Not bumping CERT_RESULT_VERSION is deliberate: a bump changes the fingerprint and
starts test 4 at a bar of 400, which is exactly what the amendment avoids. That departs from "a scoring change starts a
new test" (certify.py:130-133), which is why it was the owner's call and goes in the log.

**Considered and not proposed:**
- *Wait for the backlog to clear.* It helps days not yet written. The written days stay as they are.
- *Rewrite the dark days from the late scores.* Fair too, but it breaks "a written day never changes", the rule that
  stops results being re-chosen. More code, more trust needed.
- *Start a new test.* Throws away 25+ days and raises the bar to 400 (playbook section 3.2). The worst option.
- *Optional, separate yes, later:* a day waits up to 48 h for its look buys' scores before it is written (one line in
  certify._until_scored: also wait for open eligible trades). Stops a short outage from freezing days again.

---

## Detail

### 1. What the certification reads on Nov 30

**There is no date rule in the code.** GO is checked on every read (certify.lines, memebot/strategy/certify.py:633-726).
Nov 30 is the playbook's date because the 28-day window first holds 28 whole days then (Nov 2-29). The code clips
that window to the test's start (certify.py:263-266), so a GO was possible from Nov 22, once 20 days with buys were
written. The playbook's "GO by Nov 30" odds already count those earlier days.

**Which days.** Test 3 (settings 5875f66c, bar 240, alpha 0.05/12) runs Nov 2 to Jan 31. (Correction, Nov 30: test 3 started Oct 31, not Nov 2, and runs to Jan 29, 2027; the void's key is fixed: research/EXPOSURE_LOG.md, Amendments.) Each UTC day is one cohort.
A buy counts on its replay's buy time, or its trigger while unscored (certify.py:457-461). On Nov 30 after the 07:00
write: Nov 2-29.

**Which trades.** `eligible` (certify.py:444-449): the rule's buys the bot's own look would make with a free account
(decision "bought" or "account", strict), not in the night skip, not "never bought". Results are the shadow book's
replay at the book's costs; a candle-scored hybrid counts the lower of the hybrid and the fixed sale
(certify.py:411-423).

**How unscored trades count.** A buy with no result 6 h after its day ends counts -1 reserve = -1.0046 stakes
(certify.py:435-441, 480-482). It also holds the day's 8-stake loss budget open until then (certify.py:473-482). So
after 7 unscored buys the rest of that day's buys are turned away. A fully dark day is written as 7 buys,
-7.03 stakes. The warning counts them 0 (amendment W1, below_plan.py:24-27, 70-84).

**What "days written" means.** The bot writes each day once, 7 h after it ends (LEDGER_AT_S, certify.py:61-62;
settle, certify.py:534-558; called every 30 s, engine.py:2632, 2635-2665, 4216). It holds a day only while a **closed**
trade of that day is still being re-scored, up to 48 h (certify.py:426-432). An **open** (unscored) trade does not
hold it: `scoring_pending` returns False for open trades (certify.py:398-399). Doctor's "N days written" and
`/today`'s "cert test 3: N days" are the ledger's length (ledger_check.py:124; today.py:444).

**Are written days final?** Yes. `settle` appends new days to the stored list and never touches the old ones
(certify.py:547-548). `ledger` returns them as stored (certify.py:511-516). A gap or repeat stops the test
(certify.py:487-508). The amendments of Nov 9 and Nov 22 say so (research/EXPOSURE_LOG.md:91, :100). A trade scored
after its day was written changes nothing in the certification. It still feeds the other tests (night, V, W, levels).

**The verdict.** GO needs the ledger as written to say GO as of its last day, and everything settled since (waiting
trades at their worst) to agree, no history problem and no overdue day (certify.py:663-670). The word alone is worked
out by `memebot verdicts` every 6 h (engine.py:2456-2494, 4230; today.py:354-374) and shown on `/today`
(today.py:377-381). A turn (GO, STOPPED, a withdrawn GO, the warning) also sends one message (today.py:384-401).

### 2. How much the outage biases the read

**Which days, from the doctor history (ideas.md section 2; counts only):**

| Day | Written (UTC) | State at the write |
|---|---|---|
| Nov 20 | Nov 21 07:00 | Probably normal. Nov 21's doctor: 7 trades older than a day unscored |
| Nov 21 | Nov 22 07:00 | Partly dark. On Nov 22 ~18:00, 88 trades older than a day waited: the stall began about Nov 21 mid-morning |
| Nov 22-25 | Nov 23-26 07:00 | Dark. Nothing scored: the night test's resolved count stuck at 1,715 from Nov 22 to Nov 24; 476 waiting (65 look buys) on Nov 23; d9cc04a not installed on Nov 26 02:30 |
| Nov 26 | Nov 27 07:00 | At risk: depends on the install time and on GeckoTerminal answering |
| Nov 27-29 | Nov 28-30 07:00 | Should be normal once the fix runs. Check: doctor's 7+ h line shows 0 look buys |

On Nov 30 that is 5-6 of the window's 28 days, and 5-6 of the last 14. The last 14 days' mean a buy must be above 0.
Six dark days put about -42 stakes on 42 buys into it. Dark days also count only 7 buys each toward the 1,000.

**What it does to the odds** (research/nov30_outage_sim.py: the playbook's own simulation on F only, with those days
written as the code writes them; 10,000 tests an edge; 61 buys a day):

| True edge a buy | as registered | dark Nov 21-25 | dark Nov 21-26 | void Nov 21-26 |
|---|---|---|---|---|
| GO by Nov 30, +10% | 8.4% | 0.5% | 0.5% | 2.7% |
| GO by Jan 31, +6% | 21% | 5% | 3% | 18% |
| GO by Jan 31, +8% | 59% | 28% | 23% | 54% |
| GO by Jan 31, +10% | 89% | 66% | 59% | 86% |
| GO by Jan 31, 0% or -2% | 0 | 0 | 0 | 0 |
| GO by Jan 31, October forecast | 11.5% | 6.4% | 5.6% | 10.7% |
| Warning by Jan 31, October forecast | 18.0% | 17.5% | 17.4% | 16.8% |
| Warning by Jan 31, +3% (a false alarm) | 1.5% | 1.6% | 1.6% | 1.4% |

At 44 buys a day: GO by Jan 31 at the forecast 7.2% / 3.1% / 2.5% / 6.6%. The playbook's own rows reproduce
(+8%: 59% here and there). Simulation noise is about 1-3 points.

**Why it can't make a false GO.** A total loss only lowers the score and the means. One subtle case: once the dark
days leave the 28-day window (about Dec 19-24), a lowered test mean makes "the recent mean at least half the test's"
easier. The simulation includes it: still 0 GOs at 0% and -2%.

**The warning.** W1 gives back the unscored buys. The buys the budget turned away stay "offered" with a 0 result, a
tiny push toward firing (about 1% of its score a dark day at most). It fires slightly less at 0% (29% by Jan 31 as
registered, 27% with the dark days): 5-6 days of evidence are gone.

**What the playbook says when data is broken.** No branch for a scoring outage. Its caveat: unscored trades count as
total losses, "a GO a little harder, never easier" (DECISION_PLAYBOOK_NOV15.md:402-403). STOPPED is only for a history
it can't trust (:25, :68, :209), not for unscored trades. There is no re-run: the ledger is never recomputed. The Nov 8
calendar said it plainly: "for the certification nothing can be amended after the fact ... the fix must come before
the days are written" (research/TEST_CALENDAR_NOV08.md, section 4, item 1). So the options are to accept it or to
amend (the owner's call: ideas.md section 1).

### 3. The bug: the rescue's order after an outage

`ChainRescue.queue` (memebot/data/shadow_rescue.py) read look buys first, then **oldest first**. After the outage that
means: about 180-200 look buys of days already written (65 on Nov 23, ~40 more a day), at about 90 coins a day (8,000
credits), before any look buy of the next day to be written. A look buy scored after its day was written counts nothing in the
certification. So the days written right after the install could still go out with unscored look buys while the
credits went to trades that can no longer count there.

**Fix:** among look buys, those whose day the ledger hasn't written yet come first (oldest of those first); then the
other look buys; then the rest. The ledger's first unwritten day is read from the journal at most once a minute
(shadow_rescue.py:264-302). Without a running test the order is as before. Failing test first:
tests/test_rescue_order_nov26.py (2 of 3 failed before the fix). Not a trading change: the rescue is outside the
fingerprint (`policy_fingerprint(Config(), boost.FILL_MODEL)` still 1eef0f8e). It changes only when trades are scored,
like the Nov 22 and Nov 23 rows, so it has its own row in research/EXPOSURE_LOG.md. It needs an `/update` (no risky
file: Telegram works).

Not bugs, but worth knowing:
- While swap-api's 1-second candles stay gone (410), every graduated trade scored from candles takes 3 failed tries of
  the 1-second re-score (2 a pass, every 30 s; boost.py:3193-3248) before its day can be written. After a big backlog
  closes, days may be written up to 48 h late. A delay, not a bias: they then count the candle score, as designed.
- After the install, over 1,000 old open trades (476 on Nov 23, ~230 more a day) want hourly GeckoTerminal lookups, far
  over its 8 a minute. New trades
  go first (fewest lookups first, boost.py:1625), so the old ones wait for the chain at about 90 a day, look buys first.
  The non-look backlog may take a week or more (and the month's RPC course can shrink the allowance,
  shadow_rescue.py:209-228). The night test can stay INSUFFICIENT for a while; that doesn't touch the certification.
- The brief's "23 days written on Nov 23" doesn't fit a Nov 2 start (21 at most on Nov 23). It fits a doctor of
  Nov 25 (Nov 2-24). Two earlier doctors fit Nov 2 (ideas.md section 2: 4 days on Nov 6, 10 days on Nov 12).

### 4. Blinding

Read: code, docs, research/EXPOSURE_LOG.md, ideas.md's doctor history (counts only) and F through the playbook's
simulation (tail_study's loader refuses anything on or after 2026-10-17). No journal, ledger, report or result from
Oct 17 on. The dark days' values (7 buys, -7.03 stakes) follow from the code, not from data. No new exposure to log.
