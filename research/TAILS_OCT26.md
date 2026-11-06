# The tail is the strategy: judging, certifying and sizing a jackpot-driven edge (Oct 26)

research/tail_study.py, on F only (research/shadow_oct16.csv, triggers Oct 2-16, already read; nothing on or after
Oct 17 is opened, and the loader refuses it). Deterministic (seed 26), ~3 minutes. Every number below is from that
run unless marked otherwise.

## In plain English

BOOST makes its money from about one buy in thirteen. On F's 957 daytime buys (Oct 2-14, whole days, audited costs,
the fixed 300 s sale) the 75 jackpots (+100% or more) made +142 stakes and the other 882 buys lost 98; the typical buy
is a small loss. That shape decides everything else:

1. **The jackpots follow a Pareto tail with shape 0.5.** Above +100% the generalized Pareto fits with shape xi = 0.50
   (0.38-0.50 from the +75% to the +200% threshold, Hill's estimator 0.42-0.53, the same in every population, the
   exponential rejected). xi = 0.5 means a jackpot's average exists but its variance does not: the usual error bars
   sit at the edge of what they assume, and the average a buy settles slowly. Jackpots cluster by DAY (Oct 8 had 16
   of 98, Oct 4 and Oct 11 none; the daily counts are twice as dispersed as independent buys give, p 0.004-0.017)
   but not buy to buy (no autocorrelation in buy order; the gaps between jackpots are geometric). Nothing visible
   explains the clusters: the jackpot rate is flat across market pace and time of day, and a bad hour does not
   foretell the next (r -0.11 / +0.18, p 0.19 / 0.11).
2. **The mean a buy is known to about +-5 to +-7 points after two weeks.** F's +4.6% a buy (ALL, the 976-buy
   framing) has a 95% interval of roughly [-1, +10] however it is computed (t, buys resampled, whole days resampled,
   the fitted model); the look-only population's +11.5% (what the certification counts) is [+3, +21]. A +-2 point
   interval needs ~7,000-7,600 buys: 3 months at the replay's 74 a day, 5 months at the certification's 44. One
   buy's spread comes in three nearly equal parts: whether it is a jackpot (37%), how big (27%), the body (36%).
3. **A thin edge is a few jackpots a month.** In the fitted model zero edge is a jackpot rate of 5.4% instead of 7.8%
   (ALL) or 1.6% instead of 7.8% (look-only, whose body is nearly break-even): the difference between a strategy
   that pays and one that doesn't is one or two jackpots a week, which no two-week sample can see.
4. **Droughts are normal.** For the live bot (2 slots, ~31 buys a day), even at F's own level the longest stretch
   without a jackpot in 90 days is typically 92 buys (3 days; 1 run in 100 sees 170 buys), and the worst week loses
   8 stakes (18 in a bad run). At the planning edge of +3-4% a buy a losing month comes 11-17% of the time, the worst
   fortnight loses 18-21 stakes (33-35 in the worst tenth of runs), and the longest drought is 170-190 buys (5-6
   days; 1 run in 100 sees 11-12 days). At zero edge: 330 buys, 10 days (1 in 100: 21), a losing month every second
   month.
5. **The certification is valid under these tails but slow, and its "last 14 days positive" rule does not do its
   job.** Simulated through certify.cohorts' own admission and checked against certify.go_check: a zero-edge
   strategy reaches GO in 0.9 / 0.2 / 0.1% of 90-day tests (tests 1 / 2 / 3; the bound is 2.5 / 0.8 / 0.4%), a -1%
   one in 0.2 / 0 / 0%. At F's look-only level GO comes in ~100% of tests by a median day 34 (test 2); at F's level
   at the book's costs (what the certification scores today, +8.2%) 94% by day 47; at half of F's (+5.6%) 68%; at
   +4% 30%; at the sceptical plan of +3% 15%; at +2% 5%. (Resampling F's own 13 days, the earlier studies' method,
   gives about half of that at +4-6%: 12% and 41%. It counts the day-to-day spread twice; the truth is likely
   between.) The "last 14 days positive" rule passes a zero-edge fortnight 56% of the time and fails a real +3-4%
   one 15-20% of the time, so it neither catches an edge that vanished (a GO still stands on 37-40% of reads 15-45
   days after the edge went, in 74% of tests) nor keeps a real thin edge's GO (at +3-4% a GO is withdrawn at day 90
   in 27-33% of tests). tests/test_tails_oct26.py demonstrates both with certify's own functions and fails by
   design. A replacement is proposed below; the choice is the owner's (it changes the fingerprint).
6. **Size for the kill switch, not for growth.** The growth-best (Kelly) stake is large on paper (7% of the bankroll
   at F's ALL level, 4-6% at +3-4% a buy, 25% at the look-only level, which nobody should read as advice), but the
   25% kill switch makes anything above ~1% of the bankroll a coin flip: at +4% a buy and 5% stakes it trips in 73%
   of 30-day months (56% at a 30% threshold); at 2% in 37% (22%); at 1% in 11% (5%); at 0.5% in 1% (0%). So:
   **0.05 SOL fixed stakes on 5-10 SOL (0.5-1% a buy)** is the only setting whose month survives the kill switch at
   every edge F allows, and at zero edge it still trips in 35% of months on 5 SOL (7% on 10 SOL).
7. **The proposed first live stage will often end on its own loss rule even if the edge is real.** With 0.05 SOL
   stakes, one slot (~20 buys a day) and an end at 0.25 SOL lost or down from the peak (5 stakes), the stage ends on
   that rule in 35% of runs at F's level, 51% at +4%, 54% at +3%, 61% at zero, typically after ~50-55 round trips;
   it reaches 100 round trips in half the runs at +4%. That is fine for an execution check (50 landed trades measure
   landing times) but it is no signal about the edge either way, and the owner should expect it.

**What would change the picture fastest** (section 5): every +1 point a buy is 0.44 stakes a day, 0.65 SOL a month
at 0.05 SOL stakes (1.3 at 0.1), and moves the chance of a GO within 90 days (test 2) from 5% at +2% to 15% at +3%,
30% at +4%, 68% at +5.6%, 94% at +8%. One more jackpot per 100 buys is +1.8 points a buy. A third slot takes 38 of
the 44 look-only buys a day instead of 31: +1.2 stakes a day at F's level, +30%, for nothing (it doesn't touch the
certification). The audited costs are +3.4 points over the book's; a 0.1 SOL stake saves 0.2 points of fixed fees
over 0.05. A perfect never-graduate filter is worth +12 points; M's realistic +1.4. No recorded exit keeps more of
the tail at a profit: selling at g+360 catches 104 jackpots instead of 75 but the body's crash after the agent's last
buy eats it all (+0.1% a buy against the hybrid's +5.5%); the hybrid is the best exit F recorded.

**Recommendations.** Paper now: keep running; plan on +3% a buy and on no GO from test 2 before January (5-15%; a GO
within 90 days means the edge is probably +5% or better); turn the third BOOST slot on when Ideas #344's replay reads
(the one free lever); decide on the 14-day rule's replacement (section 3) before the next test number, since it
changes the fingerprint. The first live stage: 0.05 SOL, one slot, as proposed, but read it as an execution check
only; if it is meant to reach 100 round trips most of the time, its end-loss has to be ~0.5 SOL (10 stakes) rather
than 0.25. After the stage, on a GO: 0.05 SOL fixed stakes on 5-10 SOL, the kill switch at 25%, no compounding and
no money manager until 60+ live days are in; 0.1 SOL only on 10 SOL. Confidence: high on the shape of the tail and
on "size for the kill switch" (it holds at every edge F allows); moderate on the drought and drawdown figures (they
scale with the edge, which is uncertain by a factor of 3); low on the level of the edge itself (+3 to +11% a buy).

## The numbers to remember

| | |
|---|---|
| Jackpot tail | GPD shape 0.50, scale 47 above +100% (ALL); a jackpot averages +190%; one buy in 13 |
| Without the jackpots | -97.5 stakes on 957 buys (ALL); -15.6 on 566 (look-only) |
| Mean a buy, 95% | ALL +4.6 [-1.3, +9.8] (days resampled); look-only +11.5 [+2.7, +20.6]; the book's costs 3.4 points less |
| Buys for +-2 points | ~7,000-7,600 (3-5 months) |
| Zero edge is | a jackpot rate of 5.4% (ALL) or 1.6% (look-only) instead of 7.8% |
| Live bot (31 buys a day), +3-4% | longest drought 170-190 buys (5-6 days); worst fortnight -18 to -21 stakes; losing month 11-17% |
| GO within 90 days, test 2 | +11% 100%, +8% 94%, +5.6% 68%, +4% 30%, +3% 15%, +2% 5%, 0% 0.2%, -1% 0% (F's days resampled: +6% 41%, +4% 12%) |
| False GO | 0.9 / 0.2 / 0.1% (tests 1-3), under alpha; a streaky zero-mean world at +-11% a buy: 33-52% (outside the null by design) |
| The 14-day rule | passes a zero-edge fortnight 56%, a real +3% one 80%; a vanished edge stays GO in 74% of tests |
| Kill switch (25%) trips in a month, +4% | 5% stakes 73%, 2% 37%, 1% 11%, 0.5% 1% |
| First live stage ends on its loss rule | 35% (F), 51% (+4%), 54% (+3%), 61% (zero) |
| +1 point a buy | 0.44 stakes a day; 0.65 SOL a month at 0.05 SOL |

## 1. The tail

**Data.** F's 957 closed daytime rule buys on its 13 whole days (Oct 2-14; Oct 15-16 are scanner-outage days with 20
buys, left out; the owner's 976 are these plus Oct 16's 20 less one unresolved). ALL is every replay buy, LOOK the
566 the bot's own look could buy (the certification's population). FIXED is the 300 s sale, POLICY the bot's exits
(the hybrid where scored). All re-costed to the audited costs (3.0% a round trip at 0.07 SOL; the book's 6.0%).

| population | buys | a buy | median | sd | stakes | jackpots | jackpot stakes | without them | never graduated |
|---|---|---|---|---|---|---|---|---|---|
| ALL / FIXED | 957 | +4.64% | -0.6% | 89 | +44.4 | 75 (7.8%) | +141.8 | -97.5 | 15% at -84% |
| ALL / POLICY | 957 | +5.49% | +3.2% | 81 | +52.6 | 62 (6.5%) | +117.4 | -64.8 | 15% at -83% |
| LOOK / POLICY | 566 | +11.46% | +6.6% | 86 | +64.9 | 44 (7.8%) | +80.4 | -15.6 | 14% at -83% |

The best coin is +1,362% in all three; the best three make +20 to +25 stakes.

**The GPD fit** (maximum likelihood on the excesses over each threshold; KS p by parametric bootstrap; LR against the
exponential, xi = 0; ALL / FIXED):

| threshold | n over | xi | sigma | mean excess | model mean over | KS p | LR |
|---|---|---|---|---|---|---|---|
| 30% | 314 | +0.25 | 43 | 59 | 87 | 0.27 | 37 |
| 50% | 209 | +0.31 | 42 | 63 | 112 | 0.21 | 36 |
| 75% | 127 | +0.43 | 41 | 72 | 147 | 0.74 | 32 |
| **100%** | **75** | **+0.50** | **47** | **89** | **194** | **0.35** | **21** |
| 150% | 35 | +0.38 | 74 | 123 | 271 | 0.69 | 8 |
| 200% | 20 | +0.48 | 79 | 148 | 350 | 0.55 | 6 |

Hill's estimator: 0.42 (k 20), 0.53 (40), 0.49 (60), 0.48 (80), 0.51 (120). LOOK / POLICY at 100%: xi 0.50, sigma
40.5, KS p 0.61; ALL / POLICY 0.44, 49, p 0.39. Below +75% the POLICY results don't follow a GPD (the hybrid's g+30
sale puts a lump near 1.1x); from +75% up the fit is good everywhere. VERIFIED by computation: the shape is ~0.5 at
every threshold from +75% to +200%, in every population. At xi 0.5 the GPD's variance is infinite: the jackpots'
sample mean converges slower than 1/sqrt(n), and the model's own spread of the mean is ~15-20% wider on the upside
than the t-interval.

**Clustering** (jackpot indicator, ALL / FIXED unless noted):
- By day: 3/28, 2/49, 0/19, 9/111, 5/96, 10/100, 16/98, 3/98, 4/60, 0/55, 6/91, 9/82, 8/70. Dispersion 2.06 a degree
  of freedom (1.0 if independent), permutation p 0.017 (LOOK 2.25, p 0.004). As a beta-binomial the intra-day
  correlation is rho 0.015 (LOOK 0.029): a day's jackpot rate wanders by about +-3 points (LOOK +-5) around 7.8%.
- By hour (97 hours with 5+ buys): 1.42 a df, p 0.004 (LOOK 1.18, p 0.10).
- In buy order: lag-1 autocorrelation +0.002 (LOOK +0.09, p 0.02; nothing at lags 2-3); the gaps between jackpots
  have the geometric mean and spread (12.9 buys, sd 14.7, against 12.8 and 12.2); the longest gap on F was 66 buys.
- By market pace (F's triggers in the buy's hour, terciles): slow 6.8%, mid 9.2%, fast 7.2% (chi2 p 0.45; LOOK 6.0 /
  10.9 / 6.6%, p 0.16). By time of day: 8.4 / 7.8 / 7.7% (06-12 / 12-18 / 18-24 UTC).
- The day's mean a buy spreads 14.6 points across days against 11.6 for independent buys (p 0.11; LOOK 19.7 vs 15.3,
  p 0.08). Within a day, an hour's mean against the next hour's: r -0.11 (p 0.19; LOOK +0.18, p 0.11).
So: jackpots come in good and bad DAYS more than chance allows, not in bursts of consecutive buys, and nothing
measured (pace, hour, the previous hour) says which day.

**How uncertain is the mean?** (95%)

| | t-interval | buys resampled | whole days resampled | the fitted model at the same n |
|---|---|---|---|---|
| ALL / FIXED, +4.64 | [-1.0, +10.3] | [-0.6, +10.5] | [-1.3, +9.8], at or below 0 in 6% | [-0.6, +12.0] |
| ALL / POLICY, +5.49 | [+0.4, +10.6] | [+0.7, +10.9] | [+0.4, +10.0], 2% | [+0.6, +11.2] |
| LOOK / POLICY, +11.46 | [+4.4, +18.6] | [+4.8, +19.0] | [+2.7, +20.6], 0% | [+4.3, +18.7] |

The day-block interval is 1.26x the buy interval on LOOK (1.0x on ALL: 13 days are too few for the day bootstrap to
show the clustering). One buy's variance (sd 89 points) is 37% "is it a jackpot", 27% "how big", 36% the body. A +-2
point interval needs ~7,600 independent buys on ALL (~3 months), ~7,100 on LOOK (~5 months).

**The model.** A buy is a jackpot with probability p, worth +100% plus GPD(0.50, 47) (capped at +5000%, a 51x, once
in ~40,000 buys), else a body buy resampled from F's results under +100% with its hold. The edge is set through p:
ALL, body -11.1%, a jackpot +192%: F's +4.9% is p 7.8%, half of it 6.6%, zero 5.4%. LOOK, body -3.0%, a jackpot
+180%: F's +11.2% is 7.8%, half 4.7%, zero 1.6%. Each simulated day gets its own jackpot rate (rho as fitted) and its
own multiplier on every gross result (lognormal, sigma 0.10 for LOOK, 0 for ALL, where independent buys already
spread as much as F's days), calibrated so a simulated day's result spreads as F's days do (LOOK: sd 8.1 stakes on
F, 5.7 with independent buys, 9.2 calibrated). The day-wide multiplier is an assumption the day clustering allows but
F does not prove (the hour-to-hour test above): where it matters, the independent-buy version is shown beside it.

## 2. Droughts (4,000 runs of 90 days; "worst 7 / 14 / 30 days" are the worst calendar windows in a run)

| scenario | longest drought, buys (90% / 99%) | days (90% / 99%) | worst 7 / 14 / 30 days, median | 10% worst | losing month |
|---|---|---|---|---|---|
| ALL at 74 buys a day, F's edge +4.9% | 106 (139 / 184) | 1 (2 / 3) | -22.6 / -11.7 / +37.0 | -37.0 / -36.9 / -10.1 | 2% |
| ALL, half (+2.4%) | 123 (165 / 217) | 1 (2 / 3) | -32.5 / -32.9 / -12.6 | -47.1 / -56.7 / -56.0 | 13% |
| ALL, zero | 148 (200 / 266) | 2 (2 / 3) | -42.8 / -54.8 / -62.0 | -57.0 / -78.0 / -103.5 | 52% |
| ALL, F's edge, independent buys | 81 (103 / 130) | 1 (1 / 2) | -15.8 / -2.4 / +48.3 | -28.9 / -23.3 / +7.8 | 1% |
| ALL, F's days resampled | 137 (186 / 259) | 2 (3 / 5) | -34.3 / -24.7 / +20.8 | -53.2 / -56.1 / -34.5 | 4% |
| LOOK at 44 a day, F's edge +11.2% | 105 (143 / 192) | 2 (3 / 4) | -9.0 / +11.8 / +81.6 | -21.7 / -9.5 / +39.3 | 0% |
| LOOK, half (+5.6%) | 165 (229 / 304) | 3 (5 / 7) | -20.8 / -14.3 / +17.0 | -33.0 / -35.1 / -19.3 | 4% |
| LOOK, zero | 388 (573 / 776) | 8 (13 / 18) | -33.2 / -41.5 / -46.5 | -44.6 / -59.7 / -79.3 | 52% |
| the live bot, 31 a day, F's edge | 92 (127 / 169) | 3 (4 / 5) | -8.3 / +5.9 / +53.3 | -17.9 / -10.9 / +22.0 | 0% |
| live bot, +4% | 167 (239 / 330) | 5 (7 / 11) | -18.8 / -17.8 / -3.5 | -27.8 / -32.6 / -30.8 | 11% |
| live bot, +3% | 191 (272 / 371) | 6 (9 / 12) | -20.4 / -21.1 / -11.5 | -29.2 / -35.0 / -36.4 | 17% |
| live bot, zero | 330 (481 / 681) | 10 (15 / 21) | -24.8 / -31.1 / -34.5 | -33.5 / -44.6 / -58.6 | 52% |

Resampling F's buys independently gives droughts ~25% shorter than the calibrated model; resampling F's days gives
them 10-30% longer (two of its 13 days had no jackpot). The 90-day total for the live bot: F's edge +303 stakes
[+226, +388]; +4% +108 [+42, +180]; +3% +81 [+18, +148]; zero -2 [-58, +59] (10-90%).

## 3. The certification under these tails

Method: for each scenario 20,000 simulated days (the model's buys at F's hours with their holds) go through
certify.cohorts exactly as the bot's ledger does (entry order, the 8-stake loss budget, the reserve of 1.0046 stakes
a buy from the book's costs); 4,000 tests of 90 days draw their days from that library; the GO rule (score past
1/alpha_j, 14 active days, 1,000 buys, the last 14 calendar days settled and positive with 10 active, no broken bound)
is applied day by day, and checked against certify.first_go_day (certify.go_check on every prefix) on sampled tests.
The library's mean day result is known to +-0.05 stakes, which at +3% a buy moves the GO rate by about +-1.5 points
(a 6,000-day library moved it by +-3; the reference rows below use 6,000).

| scenario (LOOK, calibrated model) | a buy | jackpots | a day (sd) | capped a day | GO by 30 / 60 / 90 days (median day): test 1 | test 2 | test 3 |
|---|---|---|---|---|---|---|---|
| F's edge, audited | +11.2% | 7.8% | +4.99 (8.8) | 1.09 | 60 / 98 / 100% (28) | 38 / 96 / 99.8% (34) | 26 / 93 / 99.8% (37) |
| F at the book's costs | +8.2% | 6.1% | +3.62 (8.0) | 1.33 | 24 / 83 / 98% (40) | 11 / 71 / 94% (47) | 6 / 60 / 91% (53) |
| half of F's | +5.6% | 4.7% | +2.70 (7.5) | 1.66 | 7 / 51 / 81% (52) | 3 / 35 / 68% (59) | 2 / 25 / 59% (64) |
| +4% | +4.0% | 3.8% | +1.92 (6.9) | 1.88 | 2 / 22 / 46% (61) | 1 / 11 / 30% (67) | 0 / 7 / 23% (70) |
| +3% (the sceptical plan) | +3.0% | 3.3% | +1.53 (6.7) | 1.99 | 1 / 12 / 26% (63) | 0 / 5 / 15% (69) | 0 / 2 / 10% (73) |
| +2% | +2.0% | 2.7% | +1.09 (6.5) | 2.14 | 0 / 4 / 11% | 0 / 1 / 5% | 0 / 1 / 3% |
| zero edge | 0.0% | 1.6% | +0.33 (5.9) | 2.43 | 0 / 0 / 0.9% | 0 / 0 / 0.2% | 0 / 0 / 0.1% |
| -1% a buy | -1.0% | 1.1% | -0.08 (5.6) | 2.65 | 0 / 0 / 0.2% | 0 / 0 / 0% | 0 / 0 / 0% |
| F, independent buys | +11.2% | 7.8% | +4.85 (6.0) | 0.21 | 83 / 100 / 100% (26) | 56 / 100 / 100% (30) | 37 / 100 / 100% (33) |
| half of F by a location shift | +5.6% | 7.8% | +2.66 (8.4) | 2.37 | 8 / 42 / 69% | 2 / 25 / 53% | 1 / 19 / 45% |
| F's days resampled, audited | +11.5% | 7.8% | +4.94 (9.5) | 0.89 | 52 / 97 / 99.9% (30) | 29 / 91 / 99% (37) | 21 / 88 / 99% (40) |
| F's days resampled, book | +8.1% | 6.7% | +3.49 (9.0) | 1.26 | 19 / 67 / 90% (45) | 8 / 52 / 83% (53) | 4 / 41 / 76% (59) |
| ... shifted to +6% | +6.0% | | +2.54 (8.8) | 1.77 | 7 / 34 / 55% | 2 / 19 / 41% | 1 / 13 / 33% |
| ... shifted to +4% | +4.0% | | +1.69 (8.7) | 2.33 | 2 / 11 / 20% | 1 / 5 / 12% | 0 / 3 / 8% |

(a) **False GO.** At zero edge 0.9 / 0.2 / 0.1% (tests 1-3), at -1% a buy 0.2 / 0 / 0%: at or under the 2.5 / 0.8 /
0.4% Ville's inequality promises. The heavy tail does not break the test (a supermartingale needs no finite variance),
and the loss budget keeps every day's factor above 1/2 as designed (no violation in any simulated day). The zero-edge
day averages +0.33 stakes, not 0: the budget turns away 2.4 buys a day on bad days, and under the day-wide effect
those buys would have lost (the budget works as a stop-loss; (c)). The test's null is "no edge on any stretch": a
world whose edge comes and goes in multi-week stretches (days at +11% or -11% a buy, long-run mean 0, a stretch
staying with probability 0.8-0.95 a day) is certified GO in 45-52% / 33-43% of tests (tests 1 / 2); at +-4% a buy
2-5% / 1-2%. That is outside the null by design, and the 14-day rule does not stop it.

(b) **Time to GO.** At F's look-only level (+11.2% audited): ~100% by day 90, a median day 28 / 34 / 37. At the
level the certification scores today (the book's costs, +8.2%): 98 / 94 / 91%, median day 40 / 47 / 53. At half of
F's (+5.6%): 81 / 68 / 59%. At +4%: 46 / 30 / 23%; at +3%: 26 / 15 / 10%; at +2%: 11 / 5 / 3%. The earlier figures
(research/go_timing_study.py, edge_forecast_study.py: 86 / 76 / 70% at +8.1%, 32% at +6% and 7% at +4% for test 2)
come from resampling F's 13 days; this run reproduces them with that generator (90 / 83 / 76%, 41%, 12%). That
generator takes each observed day's sum as its truth and resamples the buys on top, so the day-to-day spread is
counted twice (sd 8.9-9.0 against F's 8.1); the calibrated model matches F's 8.1 and is ~2x more optimistic at
+4-6%. The truth is probably between: **at the sceptical plan of +3% a buy, a GO from test 2 within 90 days is
5-15%; at +4% 12-30%; at +6% 41-68%.** More buys a day help less than they should: at +4% a buy, 42 / 60 / 76 buys
a day give test 2 35 / 57 / 80%, while the loss budget (8 stakes with every open buy reserved at 1.0046) turns away
1.8 / 5.4 / 10.5 buys a day as the open never-graduates pile up.

(c) **The last-14-days rule and the loss budget.** The rule passes 99 / 97 / 92 / 85 / 80 / 72% of reads from day
14 at F's level / book / half / +4% / +3% / +2%, and 56% at zero edge, 45% at -1%. It rarely delays a GO (at F's
level 11% of GOs wait a median 4 days for it; at lower edges the score is the bottleneck). It withdraws real GOs: a
GO that was reached is still standing at day 90 in 99 / 96 / 86 / 73 / 67 / 57% of tests at those edges. And it does
not catch an edge that vanished: with F's edge for 45 days then none, from day 60 the score is past test 2's bar on
61% of reads, the rule still passes 55% of them, and GO shows on 40% of reads (37% from day 75), in 74% of tests.
The loss budget turns away 1.1 buys a day at F's level (9% of days), 2.4 at zero edge (18% of days); under the
day-wide effect those buys would have lost (-0.08 to -0.34 stakes a day), under independent buys they cost the
edge's expected value (about +0.05 to +0.1 stakes a day at F's level). Either way it is small: the budget behaves.

Alternatives for the 14-day rule (pass rate on reads from day 28 when the edge is real at F's level / half / +4% /
+3%; and when it vanished 15+ / 30+ days ago):

| rule | real | vanished |
|---|---|---|
| the last 14 days positive (today) | 99 / 92 / 85 / 80% | 55 / 55% |
| the last 14 days' own mixture score >= 1 | 98 / 85 / 75 / 68% | 41 / 41% |
| the last 14 days' own mixture score >= 2 | 78 / 39 / 25 / 18% | 5 / 5% |
| the last 28 days positive | 100 / 98 / 94 / 89% | 69 / 59% |
| the last 28 days' own mixture score >= 1 | 100 / 94 / 85 / 76% | 51 / 38% |
| the last 28 days' own mixture score >= 2 | 98 / 69 / 48 / 36% | 17 / 8% |
| **the last 28 days' mean a buy >= half the test's mean a buy** | **98 / 90 / 83 / 78%** | **22 / 13%** |

**The proposal (not implemented; the owner's decision, it changes the fingerprint and starts a new test number):**
replace "the last 14 calendar days positive" with "the last 28 calendar days settled, 20 of them active, and their
mean a buy at or above half the whole test's mean a buy" (the test's mean itself positive, which the score already
implies). It keeps a real edge's GO about as often as today's rule (83% vs 85% at +4%, 78% vs 80% at +3%) and
catches a vanished one four times better (13% vs 55% a month after). A window's own e-value (the last 28 days'
mixture score >= 2) is the principled version but costs too much power at a thin edge (48% at +4%). A streaky world
stays uncaught by any window rule; only a longer test, or a second test number that has to confirm, catches it.

The failing test (tests/test_tails_oct26.py; certify.go_check / first_go_day on synthetic heavy-tailed ledgers): an
edge that vanished at day 45 is still GO on day 75 in 36% of runs and on day 90 in 38% (the proposed rule: 2%); a
real +3% edge that reached GO has it withdrawn at day 90 in 21% of runs (33% in the calibrated model, whose days
swing more). Both assert the opposite and fail by design; quarantine them with xfail if the suite must stay green
until the decision.

## 4. Sizing

**Kelly.** The growth rate E[log(1 + f R)] on F's buys and on the model:

| | growth-best f | growth a buy at f* | half / quarter | at 1 / 2 / 5 / 10% |
|---|---|---|---|---|
| LOOK / POLICY at F's level (+11.5%) | 25% | 1.30% | 12.5 / 6.2% | +0.11 / +0.22 / +0.49 / +0.85% |
| ALL / FIXED at F's level (+4.6%) | 7.2% | 0.16% | 3.6 / 1.8% | +0.04 / +0.08 / +0.14 / +0.13% |
| the model at +4% (LOOK shape / ALL shape) | 10.2% / 6.0% | 0.18 / 0.11% | 5.1 / 3.0% | |
| the model at +3% | 8.2% / 4.5% | 0.12 / 0.06% | 4.1 / 2.2% | |
| the model at +2% | 6.0% / 3.0% | 0.06 / 0.03% | 3.0 / 1.5% | |
| the model at +1% | 2.5% / 1.0% | 0.01 / 0.00% | 1.2 / 0.5% | |

Parameter uncertainty: resampling F's days, each world's own optimum spans 14-30% (LOOK) or 1.5-13% (ALL, 7% of
worlds at 0), and the stake that maximises the growth averaged over the worlds is 25% / 7%: F's own days are too
few and too good to shrink it. With the edge drawn from the sceptical forecast instead (mean +2.8, sd 4.9 points,
~30% at or below 0; research/EDGE_TEST.md), the best average-growth stake is 7.0% (LOOK shape) / 4.5% (ALL shape),
with growth +0.09% / +0.07% a buy; at 1 / 2 / 5% it is +0.02 / +0.04 / +0.08% (LOOK). Kelly averaged over a prior is
known to be aggressive: the downside worlds cost little in log terms, the upside ones pay a lot. None of this
survives the next table.

**Drawdowns in a 30-day month** (the live bot's 31 buys a day, real money's rules on: the 8% daily loss limit and the
weekly pause; the kill switch shown as the chance a 25% / 30% drawdown from the peak occurs, where it would stop;
fixed stakes; 2,000 paths a cell):

| edge | bankroll | stake | a buy | dd >= 25% / 30% | ruin | below start | median end (10% worst) | limit days |
|---|---|---|---|---|---|---|---|---|
| F's (+11%) | 1 | 0.05 | 5.0% | 30% / 18% | 0% | 1% | 6.7x (3.9) | 1.6 |
| F's | 3 | 0.05 | 1.7% | 3% / 1% | 0% | 0% | 2.7x (2.0) | 0.7 |
| F's | 5 | 0.05 | 1.0% | 0% / 0% | 0% | 0% | 2.0x (1.5) | 0.2 |
| F's | 5 | 0.10 | 2.0% | 5% / 2% | 0% | 0% | 3.3x (2.3) | 0.9 |
| F's | 10 | 0.05 | 0.5% | 0% / 0% | 0% | 0% | 1.5x (1.3) | 0.0 |
| F's | 10 | 0.10 | 1.0% | 0% / 0% | 0% | 0% | 2.0x (1.6) | 0.1 |
| +4% | 1 | 0.05 | 5.0% | 73% / 56% | 0% | 10% | 2.6x (1.0) | 1.8 |
| +4% | 1 | 0.10 | 10% | 87% / 77% | 6% | 16% | 3.3x (0.5) | 1.4 |
| +4% | 3 | 0.05 | 1.7% | 31% / 18% | 0% | 8% | 1.6x (1.1) | 1.7 |
| +4% | 3 | 0.10 | 3.3% | 51% / 35% | 0% | 9% | 2.0x (1.0) | 2.0 |
| +4% | 5 | 0.05 | 1.0% | 11% / 5% | 0% | 11% | 1.4x (1.0) | 0.6 |
| +4% | 5 | 0.10 | 2.0% | 37% / 22% | 0% | 8% | 1.8x (1.1) | 1.8 |
| +4% | 10 | 0.05 | 0.5% | 1% / 0% | 0% | 11% | 1.2x (1.0) | 0.0 |
| +4% | 10 | 0.10 | 1.0% | 12% / 5% | 0% | 11% | 1.4x (1.0) | 0.6 |
| zero | 1 | 0.05 | 5.0% | 93% / 82% | 0% | 32% | 1.4x (0.5) | 1.0 |
| zero | 3 | 0.05 | 1.7% | 66% / 49% | 0% | 44% | 1.1x (0.7) | 1.9 |
| zero | 5 | 0.05 | 1.0% | 35% / 22% | 0% | 48% | 1.0x (0.7) | 1.0 |
| zero | 5 | 0.10 | 2.0% | 69% / 53% | 0% | 40% | 1.1x (0.7) | 2.0 |
| zero | 10 | 0.05 | 0.5% | 7% / 2% | 0% | 51% | 1.0x (0.8) | 0.0 |
| zero | 10 | 0.10 | 1.0% | 39% / 26% | 0% | 48% | 1.0x (0.7) | 1.2 |

(The "median end" above 1x at zero edge, and 1 SOL at 5% not ruined, come from the daily loss limit under the
day-wide effect: a day stopped after two losers is a bad day cut short. With independent buys the same cell reads
differently, next paragraph. The run's compounding columns, a fixed share of equity raised to the 0.05 SOL minimum,
double the drawdown chances at 3-5% a buy and, at 0.5-1% a buy, would skip a fifth to a half of the trades under
real money's minimum: the #298 freeze.)

**What the daily loss limit and the weekly pause do.** At 1 SOL and 0.05 SOL stakes (5% a buy) the 8% limit is 1.6
stakes: the day ends after two losers. With the day-wide effect (a bad start foretells a bad day) that is a gift: at
+4% the rules cut the 30% drawdown chance from 79% to 53% and at zero edge they turn a ruined month (median 0.35 SOL
left, rules off) into 1.42 SOL. With independent buys the same rules cost the edge: at +4%, 1 SOL, the median end
falls from 2.83 to 2.17 SOL and the drawdown chance barely moves (57% to 52%); at zero edge they neither help nor
hurt (0.92 vs 0.90). F cannot tell the two worlds apart (section 1), so the limit's value is unknown; at 0.5-1% a buy
it is 8-16 stakes and trips 0-0.6 days a month either way, the setting where the question doesn't matter. The money
manager (compounding to a target, Ideas #292) adds nothing at 1-10 SOL except compounding's extra drawdown; leave it
off until 60+ live days.

**The first live stage** (0.05 SOL, one slot, ~20 buys a day, 100 round trips or 14 days, the day paused at 0.10 SOL
lost, the stage ended at 0.25 SOL lost or down from the peak = 5 stakes):

| edge | ended by the loss rule | after a median | reached 100 round trips | ended in profit | median result (10-90%) |
|---|---|---|---|---|---|
| F's (+11%) | 35% | 55 trips | 65% | 80% | +0.49 SOL [-0.18, +1.27] |
| +4% | 51% | 52 | 49% | 61% | +0.14 [-0.25, +0.78] |
| +4%, independent buys | 45% | 55 | 56% | 62% | +0.12 [-0.23, +0.60] |
| +3% | 54% | 53 | 47% | 58% | +0.09 [-0.25, +0.70] |
| zero | 61% | 50 | 39% | 46% | -0.04 [-0.26, +0.49] |

Five stakes is about one bad day's spread (sd ~4 stakes at 20 buys). The stage is an execution check, and ~50
landed round trips measure landing times and failure rates well enough; but the owner should not read an early end
as evidence about the edge (it happens half the time when the edge is +4%), nor a profit as confirmation (46% of
zero-edge stages end in profit). If the stage is meant to reach 100 round trips most of the time, its end-loss has
to be ~0.5 SOL (10 stakes).

**Concrete settings.**
- Paper now: unchanged (paper ignores the pauses; the certification doesn't read the size).
- The first live stage: 0.05 SOL fixed, `risk.max_open_positions: 1`, the proposed limits, read as an execution
  check; end-loss 0.5 SOL if it must usually reach 100 round trips.
- CORRECTED Nov 6 (research/SIZING_FAT_TAILS_NOV06.md): those settings compute exactly 0.05 SOL, and live skips any buy under min_position_sol (only paper raises it), so the bot would stop after its first loss. For fixed 0.05 SOL stakes set `max_position_sol` 0.05 and `risk_per_trade_pct` 0.6: the size stays 0.05 down to 2.5 SOL.
- After it, on a GO: `risk.min_position_sol 0.05`, a bankroll of 5-10 SOL, `risk_per_trade_pct` 0.3 on 5 SOL or 0.15
  on 10 SOL (= 1% / 0.5% a buy at the 30% sizing stop), `max_drawdown_pct` 25, the daily limit and weekly pause as
  built, `money_manager.enabled: false`, no compounding; 0.1 SOL stakes only from 10 SOL (1% a buy). Expect, at +3-4%
  a buy and 31 buys a day: +1.3 to +1.9 stakes a day, 0.065-0.095 SOL a day at 0.05 SOL, a losing month one in six
  to nine, the worst fortnight -20 stakes (-1 SOL), the kill switch tripping in ~1 month in 10 at 1% a buy and about
  never at 0.5%.
- Confidence: the shape (xi 0.5, the day clustering, the drought lengths at a given edge) is well determined by F
  and the same across populations and generators; the edge's level is not (a factor of 3), and every drought,
  drawdown and GO figure moves with it. The sizing advice holds across the whole range because it is driven by the
  kill switch, which bites at every edge above ~1% a buy.

## 5. What would change the picture fastest

The unit: at 44 look-only buys a day, +1 point a buy = 0.44 stakes a day = 0.65 SOL a month at 0.05 SOL stakes (1.3
at 0.1). In the certification (test 2, GO within 90 days): +2% 5%, +3% 15%, +4% 30%, +5.6% 68%, +8% 94%: the second
and third points a buy are worth little, the fourth to sixth are worth everything.

| lever | value | how sure |
|---|---|---|
| **A third BOOST slot** (Ideas #344) | 38 of the 44 look-only buys a day instead of 31 (2 slots take 71%, 3 take 88%, 1 takes 46%): +1.2 stakes a day at F's level, +30% of the stakes; the mean a buy is unchanged (12.8% -> 13.5%); doesn't touch the certification | measured on F's own timeline; the registered replay decides ~Nov 20 |
| **Costs** | the audited costs are +3.4 points a buy over the book's (the fixed sale on LOOK: +7.5% -> +10.9%); only real fills settle it. Fixed fees: 1.10% at 0.02 SOL, 0.44% at 0.05, 0.22% at 0.1, 0.11% at 0.2: a 0.1 SOL stake is worth +0.2 points over 0.05 | the audit (Ideas #341) and the first live stage |
| **A never-graduate filter** | the look-only never-graduates (14% at -83%) cost 12.1 points a buy: a perfect skip is worth that and keeps every jackpot; M's forward estimate is +1.4 (+0.6 stakes a day) | M reads ~Nov 1 |
| **A jackpot predictor at the buy** | +1 jackpot per 100 buys = +1.83 points a buy. Skipping the worse half of buys pays only if the kept half holds ~89% of the jackpots (q 60% keeps +14 points a buy on the kept half but loses stakes a day); nothing recorded at the buy separates jackpots (Ideas #188, #248, the pace and hour tests here) | low: no lead |
| **An exit that keeps more of the tail** | none recorded does at a profit. Selling at g+360 keeps 104 jackpots (+193 stakes) but the body's crash after the agent's last buy makes it +0.1% a buy; g+240 +4.0%, g+180 +3.0%, the 30-min stop +2.5%, the -30% stop +2.7%, the -50% stop +4.4%, the fixed g+300 +4.6%, the hybrid +5.5% (62 jackpots, +117 stakes). The hybrid gives up 13 jackpots and 24 jackpot stakes for +37 stakes in the body | F's recorded variants; the spike exits (#281) aren't in the export |
| **More triggers a day** | +1 buy a day at the same edge is +0.04 stakes a day at +4%; in the certification 42 -> 60 buys a day moves test 2 from 35% to 57% at +4%, but the loss budget then turns away 5.4 buys a day (it reserves every open never-graduate) | the night (6 skipped hours) is the obvious source and lost 14 points a buy on F |
| **The entry level** (Ideas #347) | F can't tell 85% from 90% (90% keeps 35 of 75 jackpots on half the buys) | the registered test, ~Dec 1 |

So research pays, in order: the third slot (free, +30%), anything that raises the edge from +3% to +5% a buy (a
never-graduate skip, the real costs), and a longer test rather than a cleverer one. A jackpot predictor would be
worth the most and is the least likely to exist.

## Caveats

- F is two weeks, already read, and chose the look-only population (B.1). The look-only level (+11.5%) is the
  certification's population but the least trustworthy number here; the ALL level (+4.6%) and the sceptical +3% are
  the planning cases.
- The model's edge lever is the jackpot rate; a real change in edge may come through the body (never-graduates,
  costs) instead, which changes the day's spread less. The location-shift row shows the difference is modest.
- The day-wide multiplier is calibrated to F's day spread but its within-day persistence is assumed; the daily loss
  limit's value hinges on it, the certification's numbers barely do (the independent-buys rows).
- The certification scores the book's costs today; every "audited" row is ~3 points better than what the bot's test
  will see until the cost audit sets the scorer's costs.
- The stage and drawdown simulations use the bot's exits and holds as recorded on F; the real bot's fills, failures
  and landing times are not in them (that is what the first live stage measures).
- A 6,000-day library moved the +3% GO rate by +-3 points between runs; the main table uses 20,000 (+-1.5). The
  reference rows (other generators) still use 6,000.
