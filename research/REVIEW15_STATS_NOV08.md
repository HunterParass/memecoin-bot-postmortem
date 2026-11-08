# The fifteenth outside review (Nov 8): the rules frozen Nov 6-7, checked by simulation

## In plain English

1. **Test C (the crowd predicts jackpots) has a hole: busy days.** Its trend test treats 1,200 buys as independent. On
   F, 8.7% of the crowd score's variation is day-to-day, and jackpots also cluster by day. With that much day effect
   and NO real effect, the registered test says "CROWD PREDICTS" ~40% of the time, not 5%. **Fix before C starts
   (it hasn't): get the trend test's p by shuffling scores within each day.** That holds 5% in every case tried and
   costs almost no power (87% instead of 88% at 1,200 buys). F's own lead survives the fix (p 0.001).
2. **The "below the plan" warning will cry wolf because of unscored trades.** A trade GeckoTerminal never scores
   counts as a total loss (-1.0046 stakes) in the ledger. With the plan TRUE and 2% of buys unscored, the warning fires
   wrongly 27% of the time by 6 months, 54% by a year and 71% by 18 months (5% of buys: 94% by 6 months). The home
   PC had 44
   unscored trades in ~9 days. **Fix today, before its first day is written (Nov 9 ~07:00 UTC): for the warning
   only, count an unscored buy as 0 and drop it from the day's count.**
3. **The warning also restarts every 90 days** (each new certification test), which the design never simulated. It
   keeps its 5% promise but loses most of its reach: at a true 0% edge it fires by a year 45-64% of the time, not
   84-88%. **Fix: carry its score across certification tests while the settings are unchanged.**
4. The rest holds up: the frozen g(N) table is fair (VERIFIED), the cost conversion error is negligible (+0.011 stakes
   a day), a fatter tail costs 2-3 points of false alarms, the chain tape gives the list's exact tape_buyers on the
   one F coin rebuilt from the chain (221 = 221). A1 needs a net-buyer rule and a retry; T/M a split by tape source.
5. Everything here is from F (already-read data) and simulation. No outcome after Oct 16 was read.

The decisions are the owner's: amend C and the warning today (both before their first data), the small A1 and T/M
items before Nov 9 and before T/M's read.

## What was reviewed, and how

Code read: research/crowd_test.py, memebot/strategy/below_plan.py, research/below_plan_design.py,
memebot/strategy/certify.py (cohorts, ledger, eligible), research/a1_screen.py, research/mechanical_flows_probe.py,
memebot/data/chain_tape.py, memebot/analysis/tape.py, research/EXPOSURE_LOG.md (Amendments). Re-simulated where
cheap: research/review15_stats_sim.py (the warning and test C, seed 1108, the design's own LOOK model from F through
research/tail_study.py's loader, which refuses any row from Oct 17 on); research/review15_f_check.py (the crowd
score's day clustering on F); research/review15_tape_check.py (the chain tape against pump.fun's list on F's coins,
public RPC). Tests: tests/test_review15_nov08.py (5, pass).

VERIFIED = measured here or read from the code. REPORTED = taken from the designs' own docstrings.

## 1. The "below the plan" warning (memebot/strategy/below_plan.py)

### 1.1 Is the betting score a valid test of "+3% a buy or better"? Mostly, with one named assumption

The score multiplies by 1 + lam (g(N) - min(S, 20)) each day. It is a fair bet (mean factor 1) exactly when g(N) equals
the plan world's mean capped day with N offered buys. Under any world where the capped day's mean is at least g(N) it
is a supermartingale and Ville's inequality gives the 5% (VERIFIED by reading the math; the mixture of three lams is a
mean of three such processes, so it inherits the bound). So the null it really tests is "a world whose capped days are
at least as good as F's model at +3%", not "+3% a buy" in general. Two ways a true +3% world fails that:

- A tail fatter than F's fit (more of the mean sits above the 20-stake cap, where the bet can't see it). W5: xi 0.7
  instead of 0.50, the jackpot rate reset so a buy still makes +3% audited: false alarms 1 / 2 / 4 / 5% by day
  90 / 180 / 365 / 540 as designed (the design's own world: 0 / 1 / 1 / 2%). Mild. (VERIFIED, 300 runs.)
- The plan through the body instead of the jackpot rate: 1 / 2 / 3 / 3%. Fine. (VERIFIED.)

### 1.2 The frozen g(N) table: fair (VERIFIED)

Fresh plan days (4,000 a cell, seed 1108) against G_TABLE:

| N offered | table | fresh mean of min(S, 20) | se | bet's mean |
|---|---|---|---|---|
| 10 | -0.012 | +0.021 | 0.036 | -0.033 |
| 20 | -0.037 | -0.110 | 0.056 | +0.073 |
| 30 | +0.012 | -0.080 | 0.071 | +0.092 |
| 44 | +0.109 | +0.243 | 0.094 | -0.134 |
| 60 | +0.377 | +0.443 | 0.113 | -0.066 |
| 90 | +1.012 | +0.933 | 0.138 | +0.079 |

Every gap is within 1.5 se and the signs alternate: no bias. Indexing by offered buys (n + capped) is right: the
admitted count depends on the day's results. g(N) beyond 120 uses g(120), which only shrinks the bet. Days above the
cap are rare at the real pace (0.7% at 44 a day, 2% at 60), so the cap costs little power.

### 1.3 The cost conversion (renet with amm=True for every buy): negligible (VERIFIED)

On F's 566 LOOK buys (85.5% graduated), the design's conversion against the book's own number (policy_book): mean
error +0.025 points a buy (graduates +0.000, never-graduates +0.170, sold on the curve where the book's sale cost is
1 point higher). At 44 buys a day that is +0.011 stakes a day of drift against the plan, under 2% of the smallest
effect that matters below. Leave it.

### 1.4 The unscored trades: the big one (VERIFIED by simulation; the share on the home PC is not known here)

certify.cohorts counts an eligible buy with no result 6 h after its day ends as -reserve = -1.0046 stakes, forever
(the ledger is never rewritten). For the certification that is the right pessimism. For a warning that bets AGAINST
the plan it is a thumb on the scale: every unscored buy adds ~1 stake to the day's bet. The design didn't simulate it.

With the plan TRUE, a share u of each day's buys unscored (W4, 300 runs, fires by day 90 / 180 / 365 / 540):

| offered a day | u | as designed (one run) | as deployed (90-day restarts) | bet drift a day |
|---|---|---|---|---|
| 44 | 0 | 0 / 1 / 1 / 2% | 0 / 1 / 2 / 4% | -0.02 stakes |
| 44 | 1% | 4 / 8 / 13 / 20% | 4 / 6 / 12 / 20% | +0.38 |
| 44 | 2% | 14 / 27 / 54 / 71% | 14 / 22 / 35 / 46% | +0.74 |
| 44 | 5% | 57 / 94 / 99 / 100% | 57 / 84 / 97 / 100% | +1.76 |
| 30 | 2% | 7 / 25 / 46 / 63% | 7 / 13 / 25 / 36% | +0.57 |

Rule of thumb: a steady drift d stakes a day reaches 20 in ln 20 / ln(1 + d / 24) days: 0.25 -> 289, 0.5 -> 145,
1 -> 73, 2 -> 37. The doctor's 44 unscored trades in ~9 days are ~5 a day among ~280 triggers; how many of them the
bot's look bought (the ones that count) is what the Nov 8 doctor line now shows. If it is even 1 a day of ~44, that
is u ~2%: the warning would fire wrongly about one time in four within 6 months with the plan true. The owner should
read the doctor's number; the fix below removes the question.

**Amendment W1 (before the first day is written, Nov 9 ~07:00 UTC): for the warning only, count an unscored buy as
0 and drop it from the day's offered count:** S' = S + unresolved x reserve, N' = n + capped - unresolved. The
certification keeps its -reserve. Under the plan this is fair if the unscorable coins are typical, and conservative
(fewer alarms) if they are mostly dead coins, as the doctor's note says ("a dead coin's replay would sell at the 30%
stop"). It can't be anti-conservative unless GeckoTerminal fails more often on winners, which nothing suggests. Add a
report line with the unscored count so the bias stays visible. The real fix (candles from the chain for those coins)
is the data owner's call and helps the certification too.

### 1.5 Restarts with each certification test (VERIFIED by reading the code and by simulation)

below_plan.lines reads certify.ledger(store, test), which holds only the current test's days, and starts the score at
1 from max(START, the test's start). certify.TEST_DAYS = 90 retires a test and starts the next, so the warning restarts
every ~90 days even when nothing changed. The design's check (CHECK_LINE) simulated one unbroken 540-day run. As
deployed (W3, 300 runs, fires by day 90 / 180 / 365 / 540):

| offered a day | truth (audited) | as designed | as deployed |
|---|---|---|---|
| 30 | +3% | 1 / 2 / 3 / 3% | 1 / 1 / 3 / 3% |
| 30 | 0% | 16 / 48 / 87 / 97% | 16 / 27 / 45 / 58% |
| 30 | -3% | 66 / 98 / 100 / 100% | 66 / 90 / 100 / 100% |
| 44 | +3% | 0 / 1 / 1 / 2% | 0 / 1 / 2 / 4% |
| 44 | 0% | 21 / 53 / 87 / 97% | 21 / 39 / 64 / 78% |
| 44 | -3% | 80 / 99 / 100 / 100% | 80 / 97 / 100 / 100% |

The "as designed" column reproduces the design's own numbers (REPORTED: 14-25% / 48-56% / 84-88% / 97-99% at 0%).
The deployed warning keeps its 5% (each test gets a fresh 5%, but the real per-test rate is ~1%, so six tests reach
3-4%) and still catches -3% within 6 months. What it loses is the 0% case, the one the owner most needs: "within ~6
months about half the time" becomes 27-39%, and "84-88% by a year" becomes 45-64%.

**Amendment W2: carry the score across certification tests.** Keep the warning's own state in the journal (the
three cumulative log scores and the last day counted), add each newly written ledger day once, and reset only when
the fingerprint or the costs change (costs_match already hides it under other costs). With W1 and W2 the design's
numbers hold again.

### 1.6 Smaller points

- The day cap of 20 and the three lams: fine (1.1-1.2). The fire level 20 = 1/0.05: fine.
- The ledger's own pessimism beyond the unscored (the lower of a candle-scored hybrid and its fixed sale; a trade
  that closes after 6 h counted at -reserve) also leans toward alarms. Not simulated here; the first is probably a
  few hundredths of a stake a day. Worth a reported line, not an amendment.
- The warning's START (Nov 8) lands inside a running certification test: fine, the days before it are skipped.

## 2. Test C (research/crowd_test.py)

### 2.1 The false-alarm rate under day clustering: the registered test is not robust (VERIFIED)

The primary is a one-sided Cochran-Armitage trend z > 1.645 AND the 3-of-3 minus 0-of-3 gap's within-group bootstrap
interval above 0. Both treat the 1,200 buys as independent. retail_crowd_screen.py --power checked the null that way
and found 3.2-3.6% (REPORTED; reproduced here: 3.6%). But buys share days, and on F:

- the crowd score's intraclass correlation by day is 0.087 (8.7% of its variance is between days; 13 days, 486 buys);
- the jackpot flag's is 0.016 (the LOOK model's fitted rho is 0.029);
- across F's 13 days, corr(the day's mean score, the day's jackpot rate) = +0.47 (a real effect also makes this
  positive, so it is not proof of a confound; it shows the between-day channel is open).

Simulation C1 (1,000 runs, 60 days x 20 scored buys, NO within-day effect): each day's jackpot rate beta-distributed
with correlation rho, and its score distribution shifted by c times the same day factor (c 0.3 is an ICC of ~8%, F's
level; c 0.6 ~26%):

| day rho | c | registered test passes | with the trend p from within-day permutations |
|---|---|---|---|
| independent | - | 3.6% | 3.2% |
| 0.03 | 0 | 4.0% | 2.5% |
| 0.03 | 0.3 | **39.5%** | 3.5% |
| 0.03 | 0.6 | 79.7% | 4.0% |
| 0.03 | 1.0 | 95.8% | 4.0% |
| 0.10 | 0 | 4.1% | 3.4% |
| 0.10 | 0.3 | 76.2% | 4.2% |
| 0.10 | 0.6 | 99.0% | 3.1% |
| 0.10 | 1.0 | 100% | 4.2% |

The mechanism is ordinary: a busy day has bigger crowds (the score) and, if it also has more jackpots for any other
reason (a market mood, a pump.fun promotion, SOL moving), the trend test reads the between-day link as a within-buy
one. The docstring's note that the farm_share drift "lowers the power, not the false-alarm rate" is wrong for the same
reason: a trend in the score over the 60 days plus any trend in the jackpot rate is exactly this confound.

**Amendment C1 (before C starts; it hasn't, T and M aren't read): take the trend test's p from permutations of the
scores within each UTC day** (4,000 shuffles, seed 7; the registered Z_CUT becomes p < 0.05), and keep the AND with
the gap interval, which then only tightens. Measured cost (C2, 1,000 runs, half of F's effect, independent buys):
power 87% instead of 88% at 1,200 buys, 75% instead of 78% at 900, 58% instead of 60% at 600. With day clustering
(rho 0.03, c 0.3) the registered test's "power" of 97-100% is the false alarm leaking in; the permutation version's
89% / 80% / 63% is the honest figure. F's own lead passes it (within-day permutation p 0.0013 against the normal
0.0001; the gap's interval over days +0.069 to +0.189 against +0.072 to +0.185). Better still, the gap interval could
resample days too; it isn't needed for the 5%.

### 2.2 Power at a lower jackpot rate (VERIFIED)

The power claims used F's scored jackpot rate (8.2%). The chain-era population may be poorer in jackpots. At 5% with
the same relative effect: 67% / 62% (registered / permutation) at 1,200 buys, 56% / 51% at 900, 40% / 35% at 600.
If the recorder answers on ~15 buys a day instead of ~20, the 60-day cap reads C on ~900 buys. Raising MAX_DAYS to 90
(still one read, at 1,200 or day 90) is the cheap way to keep the power; the owner's call, before C starts.

### 2.3 Look-ahead, START, multiplicity: fine

- The score uses tape_buyers from trades before the trigger (the chain tape filters blockTime < trigger) and
  crowd_buyers / farm_share recorded live at crowd_obs_at, required no later than 10 s after the buy. No look-ahead.
  farm_share's history grows, which is a drift, not a leak (and C1 above makes the test robust to it).
- START = the first UTC midnight after the newest trigger T and M were read on (entities_verdict.json's window, a
  "%Y-%m-%d %H:%M:%S" string: start_after parses it correctly). No buy is in both tests.
- One read, at the first 1,200 closed scored buys in trigger order or on day 61: no optional stopping. The verdict
  is kept by research/registry.py.
- Multiplicity across the programme: C is one of ~9 registered tests at 5% each, so a false "CROWD PREDICTS" somewhere
  in the programme is likelier than 5%. C's verdict only builds a shadow line, so this is acceptable.
- Wording: the docstring says "day and night alike" but certify.eligible applies rule_skips, which includes the night
  skip (00-05 UTC): C's population is the rule's daytime buys. Fix the text, not the code.

## 3. Screen A1 (research/a1_screen.py), first scan Nov 9

A mechanism screen with a yes/no verdict and no error rate to protect; what matters is that "FOUND" means a
front-runnable agent. Read from the code (VERIFIED):

- **Buys only.** mechanical_flows_probe counts a wallet's buys (kind == buy among prints over US$100); its sells are
  never looked at. A two-sided market maker with clock-like buys passes every candidate rule and isn't a BOOST (its
  buys are offset by sells; nothing to front-run). **Amendment A1-1, before Nov 9: record each regular wallet's sells
  in the window (count and USD) in the scan, and require sells under 25% of buys for a candidate.** The data must be
  saved from the first scan or the rule can't be applied later.
- **A failed scan saves nothing** (GeckoTerminal answered nothing: exit 1, "run it again within the hour"). The
  scheduled task runs once; whether it retries isn't visible from the repository. **Amendment A1-2: `record` retries
  itself up to 3 times, 10 minutes apart, inside the hour.**
- **The Jan 4 read.** `read` writes the verdict on any run on or after Jan 4, even before that day's scan is recorded
  or with several weeks missing. **Amendment A1-3: the verdict needs the Jan 4 scan file (or at least 7 of 9); else
  "not read yet", and the decision moves to the next Monday.**
- The candidate rule is otherwise sound: 10+ buys with CV of gaps < 0.5 (a Poisson arrival has CV 1) and of sizes
  < 0.25, 0.25% of the reserve a buy, 2% in the window, the same wallet and pool in 2+ weekly scans. The DCA match is
  judged by hand, as registered. The known blind spot (300 prints span 0.3-24 h, so a slow agent in a busy pool is
  missed) is in the design.

## 4. The chain-tape amendment to T and M (EXPOSURE_LOG.md, Nov 6)

"Same rows, same features, same cuts" rests on the chain tape giving the same numbers as pump.fun's list did. By
code (VERIFIED): both feed the same curve_tape_features with trades before the trigger; the chain version takes the
latest 300 trades with blockTime < trigger from the curve's transactions (succeeded only), parsing pump.fun's
TradeEvent, and pump.fun's list gave its latest 300 before the trigger. Differences that could move tape_buyers: a
transaction with two trades, trades the list filtered that the chain keeps (or the reverse), the wallet field (the
TradeEvent's user against the list's). The direct check (research/review15_tape_check.py): one F coin's tape rebuilt
from the public RPC (3D9khFne…pump, trigger Sept 25 21:40:50 UTC, the 300 curve trades before it, 1,200 s at the
shared RPC's pace; a second, graduated coin was started and stopped for time). The chain gives **tape_buyers 221
against the list's 221, n_trades 300 / 300, buyers_5m 221 / 221**; sell_share 0.3192 against 0.3139, top10_share
0.2634 against 0.2577, flipper_share 0.0509 against 0.0497, avg_buy_sol 0.0912 against 0.0935: the same wallets and
trades, SOL amounts a few percent apart (fees or the trigger second's boundary). T1's feature is identical on this
coin (VERIFIED, n = 1); the amounts-based features drift by ~2%, which matters to none of T's or M's cuts on
tape_buyers.

Two structural points stand whatever that check shows:

- **The window now has two regimes:** list tapes on board-found triggers (Oct 17-30) and chain tapes on chain-found
  triggers (Oct 30 on). T1's cut (tape_buyers <= 123) was set on the first kind. **Amendment TM-1 (before the read):
  T and M's single read also prints the result split by tape source and by trigger source, reported only.** No cut
  changes.
- The backfill is by decision class (bought / account), not by outcome, and reads only transactions before the
  trigger: no look-ahead. Fine.

## 5. What to do, in order (the owner decides)

1. Today, before Nov 9 07:00 UTC: amend the warning (W1 unscored as 0, W2 carry across tests), log both in
   EXPOSURE_LOG's Amendments with "before any day was written: yes".
2. Before Nov 9 00:00 UTC: A1-1 (sells recorded, net-buyer rule), A1-2 (retry), A1-3 (the Jan 4 read needs its scan).
3. Before T and M are read: TM-1 (the split, reported only). Before C starts: C1 (within-day permutation p), the
   "day and night" wording, and the MAX_DAYS 90 choice.
4. Read the doctor's "the bot's look bought" count among the unscored trades: that is the warning's bias today.

## Blinding

Only F (research/shadow_oct16.csv, triggers before Oct 17) through tail_study's and retail_crowd_screen's loaders,
which refuse later rows, plus simulation. The tape check reads two F coins' curve trades before their Sept 25 triggers
(mechanism data on already-read coins). No journal, no outcome from Oct 17 on, nothing to log.
