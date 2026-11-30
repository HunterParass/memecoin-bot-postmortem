# Decision playbook: Nov 30 and the weeks after (written Nov 15, 2026)

**Next action (Claude, on your yes, ~1-2 h, before Nov 30): a "verdict only" line for the certification and the
warning** in `/today`, plus one Telegram message the day either turns. Today only `memebot report` shows GO or the
warning, and it also shows results. You must not open it, so nobody can read Nov 30's answer yet.

**Your next action: nothing new.** Keep the bot running. Run the tests the reminders name. Send doctor.

**Are we any good at trading?** Not proven, either way.
1. F (Sept 25 - Oct 16) looked good. But F was searched many times; counting that, it's close to a coin flip.
2. Your paper wallet's fall is logged. It isn't good news, but it isn't a test either.
3. Before the hidden data, our honest odds were: above zero 7 in 10, at the plan (+3% a buy) or better 1 in 2.
4. The gate is strict. In the time we have, it says GO only if the edge is about double the plan (+6% or more).
5. Most likely (7 in 10), on Jan 31 we still won't know. A clear "no" comes first if the edge is below zero.

```
NOW to Nov 29   Tests read. Most will say "nothing changes".
                A "change a setting" verdict -> write it down, DON'T apply it yet (held to Jan 31).
                THIRD SLOT -> apply in paper any time (it restarts nothing).
Nov 22          The planned vault-sale switch-on -> DON'T, unless the 312 s buyback alarm fires.
Nov 30          First day the certification CAN say GO.
  |-- "not yet", no warning (about 99%) -> normal. Keep paper. Nothing to decide.
  |-- GO (about 1%)                     -> freeze all settings. Start live PREP. No money yet.
  |-- BELOW THE PLAN (about 0.2%)       -> no live BOOST. Paper keeps running. Pick the next research.
  '-- STOPPED                           -> send Claude the doctor. No GO from this test.
Dec 1 - Jan 30  The same 3 branches, any day. If the edge is below zero, the warning most likely comes now.
December        Freeze the cost audit (your yes, 14 days). Any live money needs it.
Jan 31          Test 3 ends; test 4 starts by itself (a stricter bar).
  |-- GO by now (about 11%)             -> live prep, then the first live stage (rules below).
  |-- BELOW THE PLAN (about 18%)        -> BOOST isn't worth real money. Stop it as the main project.
  '-- neither (about 71%)               -> apply the held changes that midnight; run test 4 to ~May 1.
                                           Still neither then -> stop BOOST, or rebuild the gate (2027).
```

**If real money is ever on the table:** only after a GO and every box in docs/RUNBOOK.md section 6.
- First stage: 1.5 SOL in the wallet, 0.05 SOL a buy, 1 slot. It ends at 0.5 SOL below the start.
- After it: 5 SOL in the wallet, 0.05 SOL a buy. It stops for good at 1.25 SOL below the start.
- The most these rules can lose: about 1.8 SOL in all. The warning or a buyback alarm stops it too.

---

The rest is the reasoning. Numbers come from F only (research/shadow_oct16.csv, through research/tail_study.py's
loader, which refuses anything on or after Oct 17) and from the existing simulators. The script is
research/decision_playbook_nov15.py. Nothing from the bot's journal after Oct 16 was read (section 7).

## 1. What each outcome means

### 1.1 The certification (memebot/strategy/certify.py, test 3)

Test 3 started Nov 2. It runs 90 days, to Jan 31, 2027. Its bar is a score of 240. (Correction, Nov 30: test 3 started Oct 31, not Nov 2, and runs to Jan 29, 2027; the void's key is fixed: research/EXPOSURE_LOG.md, Amendments.)

GO needs all of these (certify.go_check):
- the score past 240 (a bet that grows when the bot makes money; with no edge, luck gets it there at most 1 time in
  240, however often we look);
- 14 days with buys and 1,000 buys;
- the last 28 calendar days settled, 20 of them with buys, their mean a buy positive and at least half the test's;
- the last 14 days' mean a buy above 0;
- no broken loss bound, and a history it trusts.

So Nov 30 is the first day a GO is possible (28 days from Nov 2). It is not the day we expect one.

What each answer means:

| It says | In plain words | What it doesn't mean |
|---|---|---|
| **not yet** | Not enough evidence of an edge, yet | Not "no edge". At the plan's +3% it says "not yet" nearly always |
| **GO** | The bot's own buys made money by more than luck can explain (1 chance in 240 if there were no edge) | Not "+X% a buy". A GO comes after a lucky stretch, so plan on +3%, not on what the GO stretch showed |
| **STOPPED** | Its history can't be trusted (a copied file, a gap in the ledger) | Nothing about the edge. Tell Claude |
| (after a settings change) | The test stops at its written days; the next test starts at the next midnight, at a higher bar (400, then 600) | Not free: the 28-day clock starts again |

**Why GO needs about double the plan.** The ledger scores each buy at the book's costs, about 3 points a round trip
worse than the audited costs the plan uses (research/below_plan_design.py: +3% audited is -0.1% at the book's
costs). That keeps a GO honest about costs. It also means the plan's own edge reads as about zero there.

### 1.2 The "below the plan" warning (memebot/strategy/below_plan.py)

A second bet, report only. It started Nov 8. It bets against "the edge is +3% a buy or better". It fires at 20.
If the plan is true it fires wrongly at most 1 time in 20, however long it runs. It carries on into test 4 if no
setting changes (amendment W2). A settings change restarts it. Unscored buys count 0 here, not a total loss (W1).

| It says | In plain words |
|---|---|
| **not fired** | Nothing yet. It's slow: months, not weeks |
| **BELOW THE PLAN since <date>** | The edge is probably under +3% a buy. Expect no GO. The plan needs rethinking. It does not prove a loss |

### 1.3 How often each happens, by date (research/decision_playbook_nov15.py `cert`)

At the chain era's ~61 buys a day the bot's look could make (research/TEST_CALENDAR_NOV08.md, counts only). Each
cell: the chance it has happened by that date if the true edge (audited costs) is the column's. 10,000 simulated
tests a cell.

| True edge a buy | -3% | -2% | 0% | +1% | +3% (plan) | +6% | +8% | +10% |
|---|---|---|---|---|---|---|---|---|
| GO by Nov 30 | 0 | 0 | 0 | 0 | 0 | 0.5% | 2% | 9% |
| GO by Dec 15 | 0 | 0 | 0 | 0 | 0.1% | 3% | 13% | 35% |
| GO by Jan 1 | 0 | 0 | 0 | 0 | 0.3% | 8% | 30% | 65% |
| GO by Jan 31 (test 3's end) | 0 | 0 | 0 | 0 | 0.6% | 20% | 59% | 90% |
| Warning by Nov 30 | 2% | 1% | 0.2% | 0.1% | 0 | 0 | 0 | 0 |
| Warning by Dec 31 | 53% | 44% | 12% | 5% | 0.7% | 0 | 0 | 0 |
| Warning by Jan 31 | 82% | 76% | 26% | 12% | 1.3% | 0 | 0 | 0 |
| Warning by Apr 1 (no setting change) | 98% | 96% | 46% | 22% | 1.8% | 0 | 0 | 0 |

GO and the warning never both fired in any simulated test. At a slower 44 buys a day everything takes longer:
GO by Jan 31 at +8% is 34%, the warning by Jan 31 at -2% is 68%.

### 1.4 What each answer says about the edge

Starting from the sceptical forecast written in October, before any hidden day (research/EDGE_TEST.md: about +2.8%
a buy, spread 4.9 points). Nothing from inside the hidden window went into it.

| What you see | How likely | Edge +3% or better | Edge 0% or worse | Average edge |
|---|---|---|---|---|
| (before anything) | | 51% | 29% | +2.7% |
| Nov 30: not yet, no warning | 99% | 50% | 29% | +2.7% |
| Nov 30: GO | 0.9% | almost sure | 0% | about +10% |
| Nov 30: warning | 0.2% | 0% | 97% | about -2% |
| Jan 31: GO (any day so far) | 11% | almost sure | 0% | about +9% |
| Jan 31: warning (any day so far) | 18% | 1% | 90% | about -1.4% |
| Jan 31: neither | 71% | 55% | 18% | +2.8% |

So "not yet" on Nov 30 tells us nothing. "Neither" on Jan 31 tells us almost nothing either: the edge is somewhere
between about 0% and +6%, which is where the plan lives.

### 1.5 Your paper wallet

The wallet is not the test. Paper takes only 2 slots (about 6 in 10 of the coins the test counts), sizes by its
own settings, and sweeps half of each win to the vault (the status line leaves the vault out: EXPOSURE_LOG, Nov 13).
A month-long fall is more likely at 0% or below than at +3% (research/EDGE_VS_LUCK_NOV06.md section 5), so it isn't
good news. But it can't decide anything, and nothing here was set from it.

## 2. The registered tests that read before or around Nov 30

Dates assume the PC runs every day; each day off moves a test later. Sources: docs/RUNBOOK.md section 3,
research/STATUS.md section 2, research/EXPOSURE_LOG.md's tests table, ideas.md section 2, research/TEST_CALENDAR_*.

| Test | Reads | The one command | Verdicts | Changes trading? | Restarts the certification? |
|---|---|---|---|---|---|
| P, slow market (#157) | now (from Nov 14) | `/research paceconfirm` | HOLDS / HOLDS, NO GAIN SHOWN / NO / NOT ENOUGH DAYS / NOT ENOUGH DATA | HOLDS only: the slow-market skip on | yes |
| V, skip the busiest coins (#397) | now (at 800 closed buys) | `/research busy` | SKIP BUSY PAYS / NOT SHOWN / INSUFFICIENT | no: a shadow line first, then your call | no (yes if later traded) |
| T, M, E, entry filters (#320, #323, #327) | once doctor shows the tapes since Oct 30 | `/research entities` | ADOPT AS A SHADOW SKIP / no / NOT READ YET | no: a shadow variant | no |
| Night (#285) | ~Nov 18 (16 of 20 nights on Nov 13) | `/research night` | PASS / NIGHTS PAY / INCONCLUSIVE / INSUFFICIENT | NIGHTS PAY only: the night skip off | yes |
| Third slot (#344) | Nov 20 | `/research slots` | THIRD SLOT / KEEP TWO / INCONCLUSIVE | THIRD SLOT: 3 slots | **no** (not in the fingerprint) |
| FP, farmed coins (#395) | Nov 26 - Dec 10 (a cloud task) | none | PASS / NO / INSUFFICIENT | no (a separate idea) | no |
| Buy level (#347) | ~Nov 28-30 | `/research levels` | 87.5% WINS / 90% WINS / KEEP 85% / INCONCLUSIVE | a WINS: the buy level | yes |
| Weekend (#156), its forward check | ~Dec 1 (the weeks of Nov 16 and 23) | `/research paceconfirm` | HOLDS / NO | HOLDS: a weekend skip could be built | yes, if traded |
| W, the weekly pattern (#390) | early-mid Dec | `/research pattern` | PATTERN PAYS / NOT SHOWN / INSUFFICIENT | no: a shadow line first | no |
| Park the give-ups (#351) | ~Dec 14-17 | `python research/graduates_test.py` | PARK / SELL / INCONCLUSIVE | PARK: a shadow line, then paper | later, yes |
| Screen A1, a second BOOST (#372) | Jan 4 (a cloud task) | none | FOUND / NONE | no | no |
| C, a crowd at the buy (#368) | ~60 days after T and M read | `/research crowd` | CROWD PREDICTS / NOT SHOWN / INSUFFICIENT | no: a shadow sizing line | no |
| Cost audit (#341) | 14 days after it is frozen (not frozen yet) | `python research/cost_audit.py` | its costs | no: it sets the scorer's costs | no |

What this means in practice:
1. **Most verdicts change nothing.** If no effect is real, the chance that at least one BOOST test says "change a
   setting" anyway is about 1 in 9 (research/TEST_CALENDAR_OCT26.md, family-wise risk).
2. **Only four verdicts touch trading before mid-December:** NIGHTS PAY, P HOLDS, a level WINS, a weekend HOLDS.
   Each one changes the settings, which stops test 3 and restarts the warning (section 3.2).
3. **The third slot is free.** It isn't in the certification's fingerprint and no registered test reads it. But the
   slot test is weak: at the plan's edge it says THIRD SLOT only ~9% of the time and a wrong KEEP TWO ~30%
   (research/TEST_CALENDAR_NOV08.md). KEEP TWO or INCONCLUSIVE doesn't close the question.
4. **No verdict can make a GO come sooner.** A change restarts the 28-day clock. A real improvement pays off only in
   the next test.
5. **No verdict can rescue a below-the-plan edge** on its own. If the warning fires, a switch is a new idea to test,
   not a fix.

## 3. Each situation: the options, their cost, and the default

### 3.1 The five options

| Option | What it costs | Its risk |
|---|---|---|
| **A. Keep paper as is** | No money. The PC's power, the free Helius plan (~0.76M of 1M credits a month), ~2 minutes a day of yours | Time. Nothing else |
| **B. Adopt a test's switch** | Test 3 stops; the next test starts at a higher bar (400); the warning starts again (table 3.2) | A false switch: ~1-5% a verdict |
| **C. Change the rule some other way** (because results look bad or good) | The same restart, plus no evidence it helps | High: picking changes after seeing results is the classic way to fool yourself. Never, except through a verdict |
| **D. Stop BOOST, research something else** | Nothing in money. Keep the bot in paper anyway (free): the tests still read | Dropping a real edge: only on the warning, or on "neither" twice |
| **E. Go live small** (the first stage) | At most ~0.5 SOL by its end rule; on average -0.1 to +0.2 SOL (table 4.3); Helius Developer $49 a month; the setup in section 4.5 | Real money, bugs, a hacked PC. A profit in the stage proves nothing |

### 3.2 What a settings change costs (research/decision_playbook_nov15.py `restart`)

A change at midnight starts test 4 (bar 400) and restarts the warning. "Nov 23" is the planned held-changes date,
"Dec 18" the day after the last BOOST test reads (the give-ups).

| True edge | -2% | 0% | +1% | +3% | +6% | +8% | +10% |
|---|---|---|---|---|---|---|---|
| GO by Jan 31: no change / change Nov 23 / change Dec 18 | 0 | 0 | 0 | 0.6 / 0.2 / 0.1% | 18 / 8 / 6% | 59 / 34 / 24% | 89 / 70 / 57% |
| GO by Mar 1: the same | 0 | 0 | 0 | 0.6 / 0.4 / 0.3% | 18 / 15 / 12% | 60 / 54 / 48% | 90 / 87 / 84% |
| Warning by Jan 31: the same | 77 / 63 / 47% | 27 / 21 / 13% | 13 / 9 / 6% | 1.5 / 1.1 / 0.9% | 0 | 0 | 0 |

A change in November or December throws away a fifth to a half of the chance of an answer by Jan 31, whichever
way the truth lies. Jan 31 is the one free moment: test 3 ends then anyway, and the next test starts at 400
whatever we do (only the warning restarts).

**The Nov 22 question.** ideas.md plans to switch on the vault-keyed sale (Ideas #393) with the held changes around
Nov 22. That is a settings change (it enters the fingerprint when on: certify.policy_fingerprint). Recommended:
don't. Switch it on only if the doctor's buyback line shows the agent's last buy under ~312 s (it was ~328 s on
Nov 12). One more speed-up by pump.fun would cost ~1.5 points a buy, two ~3.5 (the whole plan), so protecting the
edge then beats the clock. Otherwise switch it on at Jan 31's midnight with the rest. Your call.

### 3.3 Each situation and the default

| Situation | What it means | Default | Why |
|---|---|---|---|
| 1. Nov 30: not yet, no warning; the tests say "nothing changes" | The expected case (~99%) | **A** | Nothing was learned. Nothing to decide |
| 2. ...and a "change a setting" verdict came (NIGHTS PAY, P HOLDS, a level WINS, a weekend HOLDS) | A possible improvement, 1-5% likely false | **A now; B at Jan 31's midnight**, all held changes together | Table 3.2: an earlier change costs a fifth to a half of the answer |
| 3. ...and a shadow-line verdict came (V, T/M, W, PARK, C) | A lead, not a rule | Build the shadow line (no restart). Decide at Jan 31 whether to trade it | Shadow lines cost nothing; trading one is a settings change |
| 4. THIRD SLOT | The bot can take more coins | Apply in paper at once (`memebot set strategies.boost.max_positions=3`) | It restarts nothing. Live keeps 1 slot in the first stage |
| 5. GO (any day) | An edge, probably well above the plan | Freeze every setting (apply no held change). Start live prep (4.5). Log it: a verdict is information | Live must run the settings that were certified |
| 6. The warning fires (any day) | The edge is probably under +3% | **D**: no live BOOST. Keep paper running for the tests. Don't change the rule to chase it | A below-plan edge isn't worth live risk at our size |
| 7. GO and the warning both | Never happened in 10,000 tests a cell | Nothing live. Claude checks the ledger | Something is wrong |
| 8. STOPPED | A record problem | Send doctor. Claude finds the cause; the next test starts clean | No GO can come from a history it can't trust |
| 9. The buyback alarm fires (any day) | pump.fun changed BOOST | Last buy under ~312 s: vault sale on at once. SOL a coin down a quarter or more, or fewer coins boosted: hold everything, tell Claude. BOOST off on-chain: nothing (it pauses itself) | BOOST itself is the edge |
| 10. Jan 31: neither | The edge is somewhere between ~0% and +6% | Apply the held changes that midnight; test 4 runs on. Then decide 3.4 | The free moment |

### 3.4 The Jan 31 "neither" decision (the likeliest one)

The certification as built can't say GO at the plan's edge, even over a full year: a one-year test at +3% says GO
only ~4-6% of the time; at +6% ~95% (research/decision_playbook_nov15.py `year`). Three ways forward:
1. **Run test 4 to ~May 1.** It finds only edges of +6% or more. Meanwhile the warning keeps learning if nothing
   changed (at 0% it fires by Apr 1 about half the time).
2. **Stop BOOST as the main project (D).** At +3% and 0.05 SOL stakes, BOOST would make ~0.05 SOL a day (31-38
   buys), before the $49 a month RPC plan live needs. That is small next to the work.
3. **Rebuild the gate so it can see a +3% edge.** It needs real costs (the cost audit, frozen and read), a new
   registered test at those costs, an outside review, and most of 2027. The cost audit's own rule only ever makes
   costs stricter (research/cost_audit.py, "the larger of the book's and the audit's"), so this is a real change
   of design, your call.

Default: 1, then 2 if test 4 ends with neither too. Freeze the cost audit in December either way (4.5): it is on the
path for a GO and for option 3.

## 4. If going live is ever on the table

### 4.1 Bankroll and stake

From research/SIZING_FAT_TAILS_NOV06.md, re-run here at four edges (research/decision_playbook_nov15.py `ruin`).
- **0.05 SOL a buy, fixed.** Never a share of the wallet, never Kelly, no compounding, money manager off.
- **First stage: 1.5 SOL** in the wallet, 1 slot. **After it: 5 SOL** in the wallet (the rest in cold storage).
- **0.10 SOL a buy only on 10 SOL**, after 60+ live days with the edge still at +3% or more.

Settings (research/SIZING_FAT_TAILS_NOV06.md section 9; with today's code):
- Stage: `risk.max_open_positions=1`, min and max position 0.05, `risk.risk_per_trade_pct=2.0`,
  `risk.max_drawdown_pct=33` (~0.5 SOL), `risk.daily_loss_limit_pct=7` (~0.10 SOL).
- After it: `risk.min_position_sol=0.05 risk.max_position_sol=0.05 risk.risk_per_trade_pct=0.6
  risk.max_drawdown_pct=25 money_manager.enabled=false`. Not 0.3: that freezes the bot after its first loss.

### 4.2 What luck does to 5 SOL at 0.05 SOL a buy

~31 buys a day (2 slots), the daily loss limit and weekly pause on, 3,000 runs a cell (2,000 for 180 days). Each
range: buys independent ... whole days good or bad together (F can't tell which; the true answer is in between).

| True edge a buy | +3% (plan) | +1% | 0% | -2% |
|---|---|---|---|---|
| Average result in 90 days, no stop | +4.2 SOL | +1.4 to +1.6 | 0 to +0.3 | -1.8 to -2.5 |
| 1 run in 10 ends worse than | +1.2 to +1.9 | -0.7 to -1.3 | -2.0 to -2.3 | -3.6 to -4.0 |
| Ends below where it started (90 days) | 1-4% | 20-26% | 47-50% | 86-96% |
| Half the wallet gone at some point: 90 / 180 days | 0-1% / 0-1% | 1-8% / 5-13% | 9-16% / 24-32% | 54-66% / 83-95% |
| Wallet emptied by day 180, no stop | 0% | 0% | 0% | 4-24% |
| Ever 1.25 SOL (25 stakes) below the start, in the long run | 2-16% | 25-56% | certain | certain |
| **Stop at 1.25 SOL below the start: stopped by day 90** | 2-11% (a false stop) | 17-34% | 40-53% | 87-92% (around day 24-28) |
| ...the average result then | +3.9 to +4.1 | +1.2 | 0 to +0.1 | -1.0 to -1.2 |
| Today's kill switch (25% from the peak): stopped by day 90 | 5-32% | 34-64% | 62-80% | 97-98% |
| ...the average result then | +3.4 to +4.1 | +1.0 to +1.1 | 0 to +0.1 | -0.7 to -1.0 |

(At 0% the "whole days" world shows +0.3 SOL: there the daily loss limit happens to skip the rest of bad days. With
independent buys it is 0. Read 0% as 0.)

Other wallets, no stop:
- **2 SOL** (40 stakes): half gone within 90 days 4-5% / 15-21% / 24-41% / 54-87%; emptied by day 180 0% / 1-5% /
  3-19% / 17-76% (at +3 / +1 / 0 / -2%). Too thin.
- **10 SOL at 0.05**: half gone within 90 days 0% / 0% / 0-2% / 9-22%; never emptied. Its 25% kill switch sits 2.5
  SOL away: it stops a real +3% edge only 0-5% of the time, but loses 1.7-1.9 SOL when the edge is -2%.
- **5 SOL at 0.10 (double)**: half gone within 90 days 2-3% / 13-15% / 22-34% / 56-87%. Double the swings.
- **Your simulator** (research/boost_simulator.html; 5 SOL, 0.05 SOL, 45 a day, no daily limit): runs out within
  90 days 24% / 43% / 53% / 73%; 10 SOL 3% / 10% / 17% / 35%. It is the harshest world: it re-draws one real day of
  12-77 buys 45 times, so its days swing ~40% more than F's real days (13.3 stakes against 9.5). Treat it as the
  worst case.

The ruin exponent (research/sizing_sim.py's method): the chance of EVER losing 25 / 50 / 100 stakes is 2-16% /
0-3% / 0% at +3%, and 25-56% / 6-31% / 0-10% at +1%. At 0% or below, losing any amount is certain in the end; only
a stop limits it.

**What it says:** the stake and the wallet decide how bumpy it is; the stop decides what finding out costs. With
the stop at 1.25 SOL from the start, the most you can lose is ~1.3 SOL, and a real +3% edge is stopped by mistake
only 2-11% of the time.

### 4.3 The first live stage (an execution check, not a profit test)

0.05 SOL, 1 slot (~20 buys a day), 100 round trips or 14 days, the day paused at 0.10 SOL lost, the end at 0.5 SOL
below the start. 6,000 runs a cell.

| True edge | +3% | +1% | 0% | -2% |
|---|---|---|---|---|
| Finishes its 100 round trips | 95-97% | 94-96% | 92-95% | 88-90% |
| Average result | +0.15 to +0.22 SOL | +0.05 to +0.12 | 0 to +0.07 | -0.10 to -0.02 |
| Worst 1 in 20 | -0.35 to -0.46 | -0.44 to -0.50 | -0.50 to -0.51 | -0.52 |
| Ends in profit | 67-69% | 55-60% | 48-55% | 34-45% |

A stage in profit says nothing about the edge: at -2% a buy, a third or more end in profit. It measures landings,
failures and costs. With 0.25 SOL from the peak (the other choice in docs/RUNBOOK.md) it finishes only a quarter to
a half of the time, whatever the edge (research/SIZING_FAT_TAILS_NOV06.md section 8). Recommended: 0.5 SOL from the
start.

### 4.4 Kill rules (written Nov 15, when nothing was at stake)

Each is "if this, then that". No exceptions. Copy them into a commit before the first real order; its date proves
they came first.

Stop:
1. **The stage ends** when the wallet is 0.5 SOL below what it started with (open buys counted as lost). Review with
   Claude. No second stage without a written reason.
2. **The day pauses** at 0.10 SOL lost in the stage (the bot does it).
3. **After the stage, trading stops for good** when the 5 SOL wallet is 1.25 SOL (25 stakes) below its start. Until
   that rule is built (proposed: a loss budget counted from the start), the 25% kill switch does it.
4. **The warning fires: live buying stops that day**, back to paper, whatever the wallet shows.
5. **A buyback alarm or "pump.fun redeployed": `/pause` within the hour.** Resume only when Claude agrees in writing.

Pause, and never:
1. **Any pause rule of the stage** (memebot/risk/stage.py: a balance or position mismatch, a duplicate or unknown
   transaction, a sandwich, a landing over 20 s or 2 of 10 over 10 s, costs 2+ points over the model after 20 round
   trips): paused. Resume only with a written diagnosis and your yes.
2. **Never:** add money after a loss, raise the stake after a win or a loss, switch to a share of the wallet, turn
   the money manager on, reset the kill switch "for one more week".
3. **A stop is final for that money.** Starting again needs a new GO from a later test and a new written plan.

Arguments that don't count in the moment: "a jackpot is due", "it was just a bad week", "the test was unlucky",
"I'll make it back". At +3%, five losing days in a row happen in 3 of 10 months anyway; the rules already allow for
that (research/EDGE_VS_LUCK_NOV06.md section 6).

### 4.5 The checklist (docs/RUNBOOK.md section 6, with where each stands on Nov 15)

The evidence:
- [ ] The certification says GO. **Not yet;** first possible Nov 30, expected later or never (section 1).
- [ ] `memebot live-check` says GO. It prints results: run it only after the tests have read.
- [ ] The cost audit frozen, collected for 14 days and read; the scorer's costs set from it. **Not started:**
      FREEZE and SALT are still None in research/cost_audit.py. It needs your commit, a private RPC and 14 daily
      `--collect` runs after 04:00 UTC. Check the RPC budget first.
- [ ] The tests in docs/RUNBOOK.md section 3 have read. The last BOOST ones read ~mid-December.

Running it from home:
- [ ] 7 days in a row under `memebot supervise` with no unplanned stop.
- [ ] From your phone: `/status`, `/pause` and `/sellall yes` all answer.

You:
- [ ] Only money you can afford to lose completely. If you're under 18, a parent or guardian is in on it.

The home steps, the week you go live (docs/RUNBOOK.md section 6, 9 steps): install the version and run its live-path
test; `memebot net-check`; the Oct 19 alert found; `memebot live-check --swap`; the three fork rehearsals; a fresh
wallet holding only the stake; a second RPC for checks, `execution.router: build`, Telegram updates off; a fresh
journal; `mode: live` with the stage's settings.

Added by this playbook (open items from research/STATUS.md and ideas.md):
- [ ] The kill rules above in a commit.
- [ ] Helius Developer ($49 a month) before live (research/RPC_BUDGET_OCT26.md).
- [ ] The sandwich check rebuilt from the chain (research/MEV_SNIPERS_NOV06.md).
- [ ] The wSOL-in-the-wallet buy failure checked (research/LIVE_DRYRUN_NOV08.md).
- [ ] The loss budget counted from the start built (research/SIZING_FAT_TAILS_NOV06.md section 9, proposal 2).

If the cost audit isn't done by then, the earliest first live order is about 3 weeks after a GO (14 days plus its
read). That's why section 3.4 says freeze it in December. Waiting costs nothing; the bot keeps recording.

## 5. What evidence would change the plan, and when it arrives

| When | Evidence | What it changes |
|---|---|---|
| Nov 15-30 | P, V, T/M/E, night, slots, levels (section 2) | Most likely nothing. A "change" verdict is held to Jan 31 |
| Any day | A buyback alarm; BOOST switched off on-chain | Situation 9. BOOST is the edge; if it goes, so does the plan |
| Nov 30 - Jan 31 | GO | Live prep (4.5). Nothing else changes |
| Mostly Dec 15 - Apr 1 | The warning | No live BOOST (situation 6). The likeliest clear answer if the edge is 0% or below |
| ~Dec 1 | The weekend test's forward check | HOLDS: a weekend skip, held to Jan 31 |
| ~Dec 8 | The crowding watch (memebot/strategy/crowd_watch.py) gets its alert | Others selling 1-1.5 SOL a coin more into the buyback would cancel the edge (research/BOOST_CROWDING_NOV06.md) |
| early-mid Dec | W (the weekly pattern) | A shadow line at most |
| ~Dec 14-17 | The give-ups test | A shadow line at most; the last BOOST test reading the rule's buys |
| December, if frozen | The cost audit | Costs above the plan's ~3% shrink the plan's edge point for point |
| When the laptop reruns it | The old-history backtest (#400, Aug 10 - Oct 6) once its coins match F's | A cold month that lost would say the edge comes and goes: a smaller, shorter live plan. It can't replace a test |
| Jan 4 | Screen A1 | FOUND: a second BOOST-like flow to register and test |
| Jan 31 | Test 3 ends | Section 3.4 |
| ~May 1 | Test 4 ends | Neither again: stop BOOST as the main project |
| 2027 | F2 (Mar 1), F1 and the reversal rule (Oct-Nov) | Other markets; not BOOST |

What would NOT change the plan: a bad or good day, week or month in the paper wallet; a big win; the status line;
the daily email's numbers; other people's results or opinions. None of them is a test, and acting on them is how
tests get spoiled (docs/RUNBOOK.md section 3).

## 6. Method

- **The certification and the warning (section 1.3, 1.4, 3.2, 3.4):** research/tail_study.py's LOOK model of the
  bot's own look-buys (a jackpot rate, F's Pareto tail, day clustering as fitted on F), through
  research/below_plan_design.py's admission (the certification's 8-stake day budget and reserve) and its conversion to
  the book's costs. Libraries of 60,000 simulated days an edge, 10,000 tests of 150 days drawn from them. GO by
  research/edge_vs_luck_sim.go_now (version 8), checked against certify.first_go_day; the warning vectorised and
  checked against below_plan.path on 20 paths each. Test 3's day 0 is Nov 2; the warning from Nov 8. 61 offered buys
  a day (44 as a check). The edge is set through the jackpot rate, below zero-edge's rate by moving every buy.
- **Money (section 4):** research/sizing_sim.py's own scenario() and simulate(), at +3 / +1 / 0 / -2% (that study
  ran -3 / 0 / +3 / +4.6%), 31.1 buys a day (2 slots on F) and 38.5 (the chain era's) as a check, its "day" and
  "iid" worlds. The first stage is that study's loop with the end counted from the start.
- **The simulator check:** research/boost_simulator.html's own generator, in Python, on the F days it embeds.
- Reproduce: `python research/decision_playbook_nov15.py cert` (~3 min), `restart`, `year`, `ruin` (~2 min),
  `simulator`. Seeds fixed. Simulation noise is about 1-3 points on the percentages.

Caveats:
- Everything assumes the chain era's coins behave like F's at a given edge. Since Oct 30 the bot finds coins
  on-chain; no mechanism check found a difference that matters, but F's numbers may still not carry over.
- How much a day's results move together isn't known; the two worlds in section 4 bracket it.
- Unscored trades count as total losses in the certification's written days (before the chain rescue of Nov 9 there
  were more). That makes a GO a little harder, never easier. The warning counts them as 0.
- The odds in 1.4 depend on the October forecast. A different starting belief moves the "how likely" column, not
  what each answer means.
- The PC must run every day. Each day off pushes every date here later.

## 7. Blinding

- Read: code, docs, research/EXPOSURE_LOG.md, F (research/shadow_oct16.csv, through tail_study's loader, which
  refuses anything on or after 2026-10-17 00:00 UTC) and the F days embedded in research/boost_simulator.html (Sept
  28 to Oct 16). No journal, report, export or result from Oct 17 on.
- research/EXPOSURE_LOG.md already holds two kinds of exposure from inside the windows: the owner's words about the
  paper wallet (Nov 6-13) and the weekend discovery run's printout (Nov 13). This playbook uses neither: every
  branch is keyed to a registered verdict, and the starting odds are October's.
- When a verdict-only GO or warning is read later, log it in research/EXPOSURE_LOG.md the same day: a verdict is
  information about the window's level.
- No new exposure to log from this work.
