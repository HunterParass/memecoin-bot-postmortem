# Edge or a slower loss? What 10,000 simulated outcomes can and cannot tell us (Nov 6)

## In plain English

The owner asked (Nov 6): "I heard Claude can simulate 10,000 outcomes on a trade; do a ton of tests to see if we
have an edge or just a slower loss." I ran them: research/edge_vs_luck_sim.py, 10,000 simulated paths per world,
on F only (research/shadow_oct16.csv, Oct 2-16, already read). Nothing from Oct 17 on was opened, and the owner's own
loss numbers were not used. Where a generic "-10% over 5 days" appears below, it is an illustration and is labelled
as one.

1. **A simulation can't tell us whether we have an edge.** "Simulating 10,000 outcomes" means describing how one buy
   can turn out (here, the jackpot model fitted on F in research/TAILS_OCT26.md), having the computer draw buys from
   that description over and over, and looking at the spread. That shows how far luck moves the results *if the
   description is right*. It can't check the description: put +3% a buy in and the simulated average comes out
   +3%; put 0% in and it comes out 0%. Evidence for an edge only comes from new trades nobody has looked at.
   What simulation can do is say how many such trades we need, and what a bad week means. So I ran four worlds,
   with a true edge of -3%, 0% (the "slower loss" worlds), +3% (the plan) and F's +4.6% a buy, at ~30 buys a day,
   and asked what each would look like.

2. **A bad week tells us almost nothing.** Take a 5-day stretch (~150 buys) that loses 10 stakes or more. That is
   10% of a bankroll if each buy stakes 1% of it (an illustration). It happens in 17% of 5-day stretches at zero
   edge, 9% at +3% and 30% at -3%. Seeing one changes the odds of "+3%" against "0%" by a factor of about 0.6: an
   even 50/50 becomes about 39/61. Even five losing days out of five changes them by about 0.5 (50/50 becomes
   33/67). At a real +3%, a 5-day stretch at -10 stakes or worse turns up in 98% of 3-month runs, and 5 losing days
   in a row turn up in 70% of them. A week of mostly losing days is what a +3% edge looks like a good part of the
   time.

3. **Telling +3% from a slower loss takes months, not weeks.** The simplest honest rule is "is the average a buy
   above +1.5%?" At ~30 buys a day it calls +3% versus 0% correctly 80% of the time after ~100 days (~3,000 buys),
   90% after ~225 days (~6,750) and 95% after about a year (~11,000). Telling +3% from -3% is quicker: 90% after
   ~2 months. No test free of assumptions does much better. The limit is how much information 30 buys a day
   contain about a 3-point difference when one buy's result swings by ~90 points. It isn't a flaw in any test.

4. **Running many tests on the same data finds false edges.** Try 10 strategies that have no edge, each on two weeks
   of data like F, and keep the best: it reaches F's +4.6% a buy 58% of the time (the best of 20: 82%). The deflated
   Sharpe ratio, the standard correction for this, agrees: F's result is about a coin flip once 10 tries are
   counted, and 7% once the 355 ideas in Ideas.txt are counted. F was not a clean test either: some of the rule's
   settings, and the population the certification counts, were chosen on it. Looking at an ordinary significance
   test every day has the same problem. Over 90 days it "finds" an edge at zero edge 20% of the time instead of 5%.
   This is why the real-money decision rests on a forward test that is safe to look at every day.

5. **The certification is honest but slow, and it can only say yes.** Its score is a betting score (an "e-value"):
   however often we look, a no-edge strategy reaches its bar with at most the chance it promises (Ville's
   inequality). In the simulation, a zero edge reached GO at most 0.2% of the time in 90 days. At +3% it says GO
   within test 2's 90 days only ~4% of the time at 30 buys a day, ~14% at the 44 look-only buys a day it counted on
   F. If one test ran a whole year, that would be 56-89%. Bets tuned to +3% help over a year (71-94%), not within
   90 days. Its extra GO rules (the 28- and 14-day windows) cost almost nothing. But it never says "this edge isn't
   there". It says "not yet", for as long as we let it.

6. **What would answer faster, and its price.**
   - A test built on the model (Wald's SPRT on the number of jackpots a day) answers in ~2 months (median day 57 at
     +3%, 5% errors each way). But it only looks at jackpots. When the edge changes through the rest (costs, more
     coins that never graduate), it is blind: in that world it called a real +3% edge "no edge" 95% of the time. It
     can be a warning light, never a decision.
   - The missing half of the certification is a "no" answer. A second betting score on whole days, against
     "+3% or more", would say "below the plan". It caps each day at +20 stakes and assumes days richer than that
     are no more common than F's tail says. It would fire within ~2 months if the truth is -3% (76% by day 90) and
     within ~6 months if it is 0% (48% by day 180, 82% by a year). At a real +3% it fires by mistake 2-3% of the
     time over 18 months. Of the honest tests, it gives the fastest answer to "edge or slower loss?". It is fast
     only when the loss is real.
   - The same bets placed buy by buy instead of day by day look faster. But when a day's buys share a common swing
     (F allows this but can't prove it), their false alarms rise to 12-15% instead of 5%. Bet on whole days, as the
     certification does.

**Recommendation.** Don't read paper's daily or weekly results as evidence either way. A losing week is normal for
every edge we're planning on. First check what needs no results: since Oct 30 the bot finds its coins on-chain, a
population F never measured. research/source_population_check.py (counts and shares only) says whether they are
the same kind of coins. If they aren't, these numbers don't apply, and the fix is the coin source, not a test.
Keep the certification as it is (no change to certify.py); expect no GO from test 2 at +3%. Proposed (your call,
not built): register the whole-day "below the plan" betting score as a reported-only line beside the certification,
frozen before its first day (section 9). It is the honest way to get a "slow loss" answer, with a known false-alarm
rate. Don't hunt for the answer with more looks at F or at the same paper days: each extra look raises the chance
of a false answer. Expect: if the edge is really -3%, that line would likely say so about two months after it
starts; at 0%, about six; at +3%, the certification needs most of a year. Confidence: high that a week means little
and that the answer takes months (the spread drives both, the same in every version of the model); moderate on the
exact days (the model's days swing ~20% more than F's; with independent buys they come ~10% sooner); low on the
edge itself (F allows anything from -1% to +10% a buy).

## 1. The ideas, for a beginner

**Simulating from a distribution versus testing on fresh data.** We estimated from F what one buy looks like: about
1 in 13 is a jackpot (+100% or more, averaging +190%), the rest lose a little on average. A Monte Carlo simulation
draws thousands of buys from that estimate. It answers "if this estimate is right, how lucky or unlucky can a week,
a month, a year be?" It cannot answer "is the estimate right?": the estimate goes in, so it comes out. Two weeks of
F gave +4.6% a buy with a 95% range of roughly -1% to +10% (TAILS_OCT26.md), so the simulation is run at several
edges inside that range rather than at F's value alone. Testing on fresh data means scoring the rule on trades
taken after the rule was fixed, which nobody has looked at. That is the certification's job, and the registered
tests'.

**Why many tests on the same data find false edges (multiple testing).** Each test has some chance of a lucky pass.
Run enough of them, or try enough variants and keep the best, and some pass by luck alone. The tools that correct
for it:
- *The deflated Sharpe ratio* (Bailey and Lopez de Prado, 2014). The Sharpe ratio is the average result divided by
  its spread. The deflated version asks whether ours beats the Sharpe ratio the best of N no-edge tries would show
  by luck, allowing for skew and fat tails.
- *The probability of backtest overfitting* (Bailey, Borwein, Lopez de Prado and Zhu, CSCV). Split the days into
  two halves in every possible way, pick the best variant on one half, and see where it ranks on the other. If the
  in-sample winner often lands in the bottom half, the choice was mostly luck.
- *Permutation and bootstrap tests.* Shuffle or resample the data so that any real effect is destroyed (or kept
  only as luck), and see how good the result looks then. Shuffling suits comparisons, such as night against day on
  the same coins (the power study did this). For "is the mean above zero" with a heavy right tail there is nothing
  to shuffle (flipping signs assumes a symmetric distribution), so resampling whole days is used instead.
- *White's reality check and Hansen's SPA.* When the best of many strategies is picked, compare it with what the
  best of many gets by luck, not with what one gets. The bootstrap re-runs the whole contest on resampled data.
  Hansen's version measures each strategy in its own noise units and keeps clearly bad ones from inflating the bar,
  so it has more power.

**Sequential tests, e-values and Ville's inequality.** Checking an ordinary test every day is multiple testing in
time: each look is another chance of a lucky "yes". Two tools are built for looking as often as we like:
- *Wald's sequential probability ratio test (SPRT).* After each day, it asks how much more likely the data are if the
  edge is +3% than if it is 0%. It stops when the ratio passes about 19 ("edge") or drops below about 1/19 ("no
  edge"). Among tests with the same error rates it needs the fewest days on average, *if both hypotheses describe
  the world exactly*.
- *E-values (betting scores).* Start with 1 unit of play money and each day bet a small, fixed share of it on "there
  is an edge". With no edge, the play money can't be expected to grow. So the chance it ever reaches 1/alpha (say
  120) is at most alpha (1/120), however often we look: that is Ville's inequality. The certification
  (memebot/strategy/certify.py) is this. A mixture of 7 bet sizes (1/16 to 1/1024 of the score per stake of the day's
  result) on whole UTC days, a day's loss capped at 8 stakes so a bet can't wipe the score out, and alpha_j = 0.05 /
  (j (j + 1)) for test j (40 / 120 / 240 for tests 1 / 2 / 3). That last part also handles multiple testing
  *across* tests: all the tests the bot ever runs share one 5% budget. GO (version 8) also needs 14 active days,
  1,000 buys, the last 28 calendar days settled with 20 active and their mean a buy positive and at least half the
  test's, the last 14 days' mean a buy positive, and no broken bound.

## 2. The runs

research/edge_vs_luck_sim.py reuses research/tail_study.py's own loader (which refuses any row on or after Oct 17),
GPD fit, clustering estimate, calibration and model (TailModel), and its certification library (certify.cohorts on
simulated days). Seed 1106, 193 s.

- **The model.** A buy is a jackpot with probability p (+100% plus a generalized Pareto excess: shape 0.50, scale
  47, capped at 51x), otherwise a body buy resampled from F's results under +100%. Each day has its own jackpot rate
  (beta-binomial, rho 0.0146 as fitted). The true edge is set through p: zero edge is 5.4% jackpots, +3% is 6.9%,
  F's +4.6% is 7.7%, -3% is 4.0%. This is the **ALL shape** (F's 957 daytime buys at the fixed 300 s sale and
  audited costs: the +4.6% framing), the primary one. The **LOOK shape** (the 566 buys the bot's look could make,
  its exits) is the sensitivity check: a body of -3.0%, zero edge at 1.6% jackpots, and a day multiplier (sd 0.10)
  as calibrated in the tail study.
- **The bot.** ~30 buys a day (two slots), with F's day-to-day spread of the count. Paths of 540 days (10,000 a
  world) for the main worlds and 365 days (4,000) for the checks.
- **The checks.** "The edge through the body": the zero-edge jackpot rate with every result moved by +3 or -3
  points, as costs or the never-graduate share would move it. "Independent buys": no day clustering. The LOOK shape.
- **Units.** A stake is one buy's size: 10 stakes is 0.5 SOL at 0.05 SOL a buy, 1 SOL at 0.1. "-X% of the bankroll"
  equals -X stakes when each buy stakes 1% of it, -2X at 0.5%, -X/2 at 2%.

## 3. After N buys: how often luck fools us

ALL shape, 10,000 paths (each row the same paths' first N buys). "Looks profitable" = the mean a buy above 0;
"naive edge / loss" = a one-sided t-test on the buys at p < 0.05, the way a spreadsheet would test it.

| N buys (days) | 0%: looks profitable | 0%: naive "edge" | 0%: naive "loss" | -3%: looks profitable | +3%: looks like a loss | +3%: naive "edge" | F +4.6%: looks like a loss | +3%: the mean, 5-95% |
|---|---|---|---|---|---|---|---|---|
| 50 (1.7) | 45% | 3.4% | 10.8% | 36% | 45% | 6% | 41% | -16 to +26 |
| 100 (3.3) | 46% | 3.5% | 10.3% | 32% | 40% | 8% | 34% | -11 to +19 |
| 200 (6.7) | 46% | 3.8% | 10.2% | 28% | 36% | 10% | 27% | -7 to +15 |
| 300 (10) | 47% | 3.9% | 10.2% | 24% | 31% | 12% | 22% | -5 to +13 |
| 500 (17) | 47% | 3.8% | 9.5% | 20% | 25% | 16% | 15% | -4 to +11 |
| 750 (25) | 47% | 3.8% | 9.1% | 15% | 20% | 22% | 10% | -3 to +9 |
| 1,000 (33) | 48% | 4.2% | 9.5% | 13% | 17% | 26% | 7% | -2 to +8 |
| 1,500 (50) | 49% | 4.3% | 8.7% | 9% | 12% | 35% | 3% | -1 to +7 |
| 2,000 (67) | 49% | 4.4% | 8.9% | 6% | 8% | 43% | 2% | -0 to +7 |

- A zero-edge strategy looks profitable about half the time **at any length**. A bit less with few buys, because
  jackpots are rare and the typical short stretch has fewer than its share.
- The naive t-test calls a zero edge a *loss* about twice as often as it promises (9-11% for a 5% test). A heavy
  right tail makes ordinary tests over-react to losing stretches. In the LOOK shape, where a day's buys share a
  swing, it is wrong both ways: "edge" 10.5-12.8%, "loss" 13-17% at zero edge.
- At +3% it takes ~2,000 buys (two months) before a losing record becomes unusual (8%).

## 4. How long until the data separate an edge from a slower loss

The rule: at day d, is the average a buy so far above the midpoint between the two edges? Shown is the first day it
is right at least 80 / 90 / 95% of the time under *both* (so the false alarms each way are at most 20 / 10 / 5%).

| question | 80% | 90% | 95% |
|---|---|---|---|
| **+3% or 0%?** (midpoint +1.5%) | day 101 (3,030 buys) | day 225 (6,750) | day 368 (11,040) |
| ... independent buys | day 92 | day 195 | day 323 |
| ... the LOOK shape | day 101 | day 231 | day 359 |
| F's +4.6% or 0%? | day 48 | day 107 | day 172 |
| +3% or -3%? | day 25 | day 59 | day 94 |
| F's +4.6% or +3%? | day 386 | over 540 | over 540 |

"In profit so far" (the running mean above 0) at day 5 / 14 / 30 / 90 / 180 / 365: at 0% 46 / 47 / 48 / 48 / 49 /
49%; at +3% 63 / 72 / 82 / 95 / 99 / 100%; at -3% 29 / 21 / 14 / 4 / 1 / 0%; at F's +4.6% 70 / 82 / 92 / 99 / 100 /
100%. So after 3 months, a -3% strategy is still in profit 4% of the time, and a +3% one is in the red 5% of the
time.

## 5. Losing stretches, and what one tells us

Non-overlapping stretches of 5, 10 and 20 days from the 10,000 paths (ALL shape; the LOOK shape gives the same to
within a few points). "LR" is the likelihood ratio P(this | +3%) / P(this | 0%): below 1 favours "0%", and from even
odds the chance it is +3% is LR / (1 + LR). "Tail" counts everything as bad or worse; "exact" counts stretches that
ended within 2 stakes of the result, which is the right one when the result itself is known.

| stretch | -3% | 0% | +3% | F +4.6% | LR (tail) | LR (exact) | from 50/50, +3% is |
|---|---|---|---|---|---|---|---|
| 5 days, lost anything | 71% | 54% | 38% | 30% | 0.70 | | 41% |
| 5 days, lost 5+ stakes | 51% | 34% | 21% | 15% | 0.61 | 0.77 | 38-43% |
| **5 days, lost 10+ stakes** | **30%** | **17%** | **9%** | **6%** | **0.53** | **0.63** | **35-39%** |
| 5 days, lost 20+ stakes | 4.7% | 2.0% | 0.8% | 0.5% | 0.40 | 0.45 | 28-31% |
| 5 days, every day lost | 9.8% | 5.0% | 2.4% | 1.6% | 0.49 | | 33% |
| 5 days, 4+ of 5 lost | 39% | 26% | 16% | 12% | 0.62 | | 38% |
| 10 days, lost anything | 76% | 53% | 31% | 22% | 0.59 | | 37% |
| 10 days, lost 10+ stakes | 50% | 27% | 12% | 7% | 0.44 | 0.59 | 31-37% |
| 10 days, lost 20+ stakes | 22% | 8.6% | 2.8% | 1.4% | 0.33 | 0.40 | 25-28% |
| 10 days, 8+ of 10 lost | 22% | 9.9% | 4.0% | 2.3% | 0.40 | | 29% |
| 20 days, lost anything | 82% | 53% | 23% | 13% | 0.44 | | 31% |
| 20 days, lost 10+ stakes | 67% | 34% | 11% | 5% | 0.33 | 0.51 | 25-34% |
| 20 days, lost 20+ stakes | 48% | 18% | 4.5% | 1.8% | 0.25 | 0.35 | 20-26% |
| 20 days, lost 30+ stakes | 28% | 7.8% | 1.4% | 0.5% | 0.18 | 0.24 | 15-19% |
| 20 days, 16+ of 20 lost | 8.3% | 1.9% | 0.3% | 0.1% | 0.17 | | 15% |

**Illustration only, not the owner's data:** a generic "-10% over 5 days" is the bold row (-10 stakes) when each buy
stakes 1% of the bankroll. At 0.5% it is -20 stakes (LR 0.45, from 50/50 to 31%); at 2% it is -5 (LR 0.77, 43%).

Starting from the sceptical forecast instead (research/EDGE_TEST.md: +2.8 points, sd 4.9, spread over the four
simulated edges as 15 / 26 / 30 / 28% for -3 / 0 / +3 / +4.6%, which puts 41% at or below 0 and the mean at +1.8%,
since its mass above +4.6% is left out):

| a stretch ending at about | LR (+3 : 0) | at or below 0 afterwards | the mean edge afterwards |
|---|---|---|---|
| 5 days, -5 stakes | 0.77 | 51% | +1.2% |
| 5 days, -10 stakes | 0.63 | 59% | +0.7% |
| 5 days, -20 stakes | 0.45 | 73% | -0.2% |
| 10 days, -10 stakes | 0.59 | 60% | +0.7% |
| 10 days, -20 stakes | 0.40 | 75% | -0.3% |
| 20 days, -20 stakes | 0.35 | 76% | -0.2% |
| 20 days, -30 stakes | 0.24 | 86% | -1.0% |

A bad week moves belief, but not far: by itself it doesn't turn "probably +3%" into "probably a loss". A bad month
(20 days at -30 stakes) does move it a long way. That is a real signal, though one bad month is still 1.4% likely
at +3%.

## 6. What is normal

The first 30 or 90 days of each path, on daily closes (ALL shape; the LOOK shape within a few points).

| | -3% | 0% | +3% | F +4.6% |
|---|---|---|---|---|
| a day loses | 63% | 55% | 48% | 44% |
| 5+ losing days in a row, within 30 / 90 days | 72 / 98% | 50 / 90% | 32 / 70% | 23 / 56% |
| 7+ in a row within 90 days | 75% | 46% | 22% | 14% |
| 10+ in a row within 90 days | 27% | 9% | 2% | 1% |
| a 10+ stake drawdown within 5 / 14 / 30 days | 42 / 89 / 100% | 29 / 75 / 96% | 19 / 57 / 85% | 15 / 47 / 77% |
| a 20+ stake drawdown within 5 / 14 / 30 days | 6 / 54 / 90% | 3 / 30 / 65% | 1 / 13 / 35% | 1 / 8 / 23% |
| a 30+ stake drawdown within 14 / 30 days | 22 / 69% | 8 / 35% | 2 / 11% | 1 / 5% |
| the worst 5 days of 90, median | -24.5 stakes | -21.3 | -18.0 | -16.3 |
| ... at -10 or worse / -20 or worse | 100 / 87% | 100 / 62% | 98 / 34% | 93 / 23% |

At +3% a day loses about half the time, a 10-stake drawdown inside the first fortnight is more likely than not,
and some week of every quarter is down ~18 stakes. None of this separates +3% from 0% quickly: the columns overlap
everywhere except the far tails (10+ losing days in a row, 30+ stakes down within a month).

## 7. The certification and other sequential tests

Each test ran on the same simulated days (ALL shape, 30 buys a day). The certification ran through certify.cohorts
on 20,000 simulated days a world (the 8-stake day budget, the book's reserve 1.0046), with 10,000 tests drawn from
them and today's GO rule (version 8). The vectorised rule matched certify.first_go_day on 42 sampled tests.

| test | at +3%: says "edge" by day 90 / 180 / 365 | median day | at 0%: false "edge" | at 0%: says "not +3%" by day 90 / 180 / 365 | at -3%: by day 90 | keeps its error rate? |
|---|---|---|---|---|---|---|
| **the certification, test 2** (1/120) | **3.9% in its 90 days** (test 3: 1.9%); a 365-day test 2 56% | - | 0.1% (365 days) | never says it | - | yes |
| its score with bets tuned to +3% (1/54, 1/27) | 1.8 / 22 / 71% | - | 0.2% | - | - | yes |
| SPRT on the jackpot count, 5% / 5% | 72 / 92 / 96% | 57 | 4.0% | 70 / 92 / 96% | 100% | only if the edge moves through the jackpot rate: at +3% through the body it says "no edge" 95% |
| the same, alpha 1/120 | 42 / 82 / 95% | 97 | 0.6% | 70 / 93 / 99% | 100% | as above |
| SPRT on the day's result (normal) | 31 / 63 / 87% | 127 | 6.1% (LOOK 17%) | 29 / 65 / 89% | 88% | no |
| per-buy e-process vs "no edge" (1/alpha 20) | 27 / 56 / 87% | 153 | 3.7% (LOOK 12.6% by day 365) | - | - | no, if a day's buys share a swing |
| per-buy e-process vs "+3% or more" (buys capped at 11x) | - | - | at +3%: 5.1% (LOOK 14.8%) | 32 / 62 / 91% | 91% | no, same reason |
| **whole-day e-process vs "+3% or more"** (days capped at +20 stakes) | - | - | **at +3%: 2.6% by day 540** (LOOK 1.8%, the edge through the body 2.1%) | **16 / 48 / 82%** (median day 180) | **76%** (median day 67) | yes, if days above +20 stakes are no richer than the model |
| whole-day e-process vs "no edge" without the loss budget (1/alpha 20) | 0.8 / 20 / 76% | 260 | 1.2% | - | - | yes, but slow: it may bet only 1/46 of its score a stake |
| a naive t-test looked at every day, days 7-90 | 71% by day 90 | - | **20%** by day 90 (one look: 4%) | "loss" at 0%: 37% | 85% "loss" | no |

The certification in other worlds (GO within test 2's 90 days; a test 2 that ran 365 days; the tuned bets by day
90 / 365; the score past 20, as if it were one test at 5%, by day 90 / 365):

| world | -3% | 0% | +3% | F +4.6% |
|---|---|---|---|---|
| ALL, 30 a day: test 2 in 90 days / 365 | 0 / 0% | 0.1 / 0.1% | 3.9 / 56% | 14.6 / 94% |
| ... tuned bets, day 90 / 365 | 0 / 0% | 0.0 / 0.2% | 1.8 / 71% | 8.8 / 98% |
| ... score past 20, day 90 / 365 | 0 / 0% | 0.5 / 1.1% | 15 / 79% | 39 / 99% |
| LOOK, 30 a day: test 2 in 90 days / 365 | 0 / 0% | 0.0 / 0.5% | 4.4 / 62% | 17.2 / 97% |
| ... tuned bets, day 90 / 365 | 0 / 0% | 0.0 / 1.4% | 4.7 / 77% | 18.3 / 99% |
| LOOK, 44 a day (what F's look-only buys came to): test 2 / 365 | 0 / 0% | 0.2 / 1.1% | 13.6 / 89% | 41.5 / 99.9% |
| ... tuned bets, day 90 / 365 | 0 / 0% | 0.3 / 2.7% | 17.6 / 94% | 48.9 / 100% |

What this says about the certification:
- **It is valid under these tails.** At zero edge, GO in 90 days at most 0.2%, and over a whole year at most 1.1%.
  The zero-edge world reads slightly positive in its accounting, because the day's loss budget turns away buys on
  bad days and acts like a stop-loss (the tail study saw the same).
- **It is slow at +3% because the edge is thin and its bar is strict, not because the design is wrong.** Its score
  alone and its GO are within a point of each other: the window rules cost almost nothing. At 44 a day it gives
  13.6%, close to the tail study's 15% (which used the older 14-day rule).
- **A differently tuned bet wouldn't answer in time.** Bets tuned to +3% help over a year (56% to 71%, 89% to 94%)
  and hurt or barely help within 90 days (3.9% to 1.8% on the ALL shape, 13.6% to 17.6% at 44 a day). That isn't
  worth a new test number on its own.
- **Counting the bot's own buys instead of the replay's would make it slower, not faster.** There are fewer of them
  (~30 a day against ~44), and the information is the buys.
- **Per-buy e-processes are a trap.** On the ALL shape they look ~2x faster than whole-day bets and keep their
  error rate. As soon as a day's buys share a swing (the LOOK shape's day multiplier, which F allows but can't
  prove), their false alarms reach 12-15%. Ville's inequality needs each bet to be fair given everything before it,
  and a buy is not fair given the earlier buys of its own day. Whole days are, which is why the certification bets
  on them.
- **The SPRT on jackpot counts is the fastest**, as the theory promises (the jackpot count is all the information
  in that model). Its speed is the model's, though, and the model is F's. In a world where the same +3% comes
  from a better body instead of more jackpots, it says "no edge" 95% of the time.

## 8. Multiple testing on F itself

- **The best of M no-edge strategies.** M strategies with no edge, each on a sample like F (13 days at F's rate,
  ~957 buys), independent (the worst case; real variants share coins and are correlated). How often does the best
  reach F's +4.6% a buy: M 1 8%, 5 35%, 10 58%, 20 82%, 50 99%. The best's median: -0.1%, +3.7%, +5.0%, +6.3%,
  +8.0%.
- **The deflated Sharpe ratio** of F's ALL / FIXED buys: a Sharpe ratio of 0.052 a buy, skew 4.9, kurtosis 64.
  Without deflation (PSR) 97% that it beats zero; deflated for 10 / 50 / 100 / 355 trials, 52 / 23 / 15 / 7%. The
  formula assumes a finite fourth moment, which a tail of shape 0.5 doesn't have. The Monte Carlo version just above
  makes no such assumption and says the same.
- **F's eight recorded exits** (the 300 s sale, the hybrid, sales at g+180 / 240 / 360, the 30-minute stop, -30% and
  -50% stops; the same 957 buys). The probability of backtest overfitting (CSCV, all 1,716 splits of the 13 days
  into 6 and 7) is 24%: the in-sample best usually stays in the top half, because the exits share coins and differ
  less than they vary. White's reality check for the best (the hybrid, +5.5%) against not trading: p 0.04;
  Hansen's SPA: p 0.02; the same exit as if it were the only one tried: p 0.01. With 13 days, resampling days is
  too coarse for any of these to be more than an illustration. And the exits were 8 of hundreds of ideas tried on
  overlapping data, so the reality check above prices only a small part of the search.

## 9. Proposals (not built; the owner's decision)

1. **A "below the plan" line beside the certification** (reported only, never a GO and never a trade). It is a
   betting score on the certification's own settled days against "the edge is +3% a buy or more". Each day it
   multiplies by 1 + lam (g(N_d) - min(S_d, 20)): S_d is the day's result in stakes, N_d its buys, and g(N) the
   model's average day, capped at +20 stakes, at the threshold with that many buys. It uses a mixture of lam = 1/24,
   1/48 and 1/96 and fires at 20 (5%). Simulated: it fires within ~2 months at -3% and ~6 months at 0%, and wrongly
   at +3% 2-3% of the time in 18 months, in every world tried (the day swing, the edge through the body,
   independent buys). Its one assumption: days above +20 stakes are no richer than F's fitted tail says. Before its
   first day, freeze: the threshold in the ledger's own cost terms (today's ledger scores the book's costs, ~3.4
   points under the audited ones, so the plan's +3% audited is about -0.4% there), the cap, the g(N) table, the
   bets and the start midnight. Register it in research/EXPOSURE_LOG.md's table before any of its days is read. A
   "fire" means "the edge is probably below the plan": no GO should be expected, and the trading plan needs
   rethinking. It does not prove a loss. A second line against "0% or more" would say "a loss", about as slowly at
   -3% as this one is at 0% (the same 3-point gap; not simulated here).
2. **The jackpot-rate SPRT as a warning light only:** "jackpots are rarer than F's" within ~2 months, if the model
   holds. Its hypotheses (5.4% against 6.9% jackpots on the ALL shape, 1.6% against 3.3% on the LOOK shape) come
   from F's board-found coins, and the population changed on Oct 30. It must never decide anything: it can't see a
   change in the body.
3. **No change to the certification now.** Its tuned-bet variant only pays over a longer test. If test lengths are
   ever revisited, a one-year test 2 with bets tuned to +3% would raise GO at +3% from 56% to 71% (ALL, 30 a day).
   That would be one fingerprint change, best batched with the pending ones.
4. **No more looks for an answer.** Every extra test on F, or extra reading of the same paper days, spends error
   rate. The alpha spending across certification tests already handles honest repeats. Ad-hoc peeks are what it
   can't handle.

## Caveats

- Everything here is "if the coins behave like F's model at this edge". F is two weeks of board-found coins. Since
  Oct 30 the bot finds coins on-chain, and if they differ, the speeds and stretch probabilities move with them. The
  certification and the whole-day e-processes stay valid whatever the population; the SPRT and these timings don't.
- The ALL shape's days swing ~20% more than F's own days (9.7 against 8.1 stakes at F's 74 buys a day; tail_study's
  calibration). With independent buys, closer to F, the separation comes ~10% sooner (day 195 instead of 225 for
  90%). The LOOK shape gives the same days.
- The edge is moved through the jackpot rate. When it moves through the body instead, how a stretch looks barely
  changes (section 7's check), but the model-based SPRT breaks.
- The likelihood ratios compare +3% with 0% only. Against -3%, a bad stretch weighs more (the -3% column).
- The certification rows use the book's costs as the ledger does. "+3%" there is +3% in the ledger's own terms, not
  audited costs.
- Section 8's reality check and PBO rest on 13 days, which is too few. They illustrate the methods; they don't
  settle anything about F.
- Blinding: only F was read, through tail_study's loader, which refuses rows from Oct 17 on. The owner's reported
  losses were not used. No new exposure to log.
