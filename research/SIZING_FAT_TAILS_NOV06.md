# Sizing a lottery-like edge: Kelly, drawdowns, fixed stakes and when to stop (Nov 6)

## In plain English

BOOST is a lottery-ticket business: most buys lose a little and about one in thirteen pays big. The textbook ways to
size bets (Kelly, volatility targeting, drawdown control) were built for returns that look roughly like a bell curve,
and for this shape three of them do the wrong thing. The question that decides sizing here is not "how big can each
bet be" but **"how much am I willing to lose to find out whether the edge is real, and how quickly do I stop if it
isn't?"** The answer this study gives is: keep stakes small and fixed, and put the effort into the stop rule.

**The recommendation**

| | First live stage (an execution check) | After a GO: the first 60+ live days | Later, once the live edge is confirmed |
|---|---|---|---|
| Stake a buy | **0.05 SOL, fixed**; 1 slot | **0.05 SOL, fixed**; 2 slots (3 if the slot test says so) | **0.10 SOL, fixed** |
| In the bot's wallet | 1.5 SOL | 5 SOL (the rest in cold storage) | 10 SOL |
| Stop rule | end the stage at **0.5 SOL lost** (not 0.25 SOL from the peak); the day paused at 0.10 SOL lost, as proposed | today's kill switch at 25% (= 25 stakes, 1.25 SOL); **better, with the code proposed below: the learned-edge gate plus a 25-stake loss budget counted from the start (its floor rising by half of each new high)** | the same in stakes (25 stakes = 2.5 SOL) |
| Growing the stake | none | none: no compounding, money manager off, profits moved out | only on evidence about the edge (60+ live days, the learned edge at or above +3%), never because the balance grew |
| If the true edge is +3% a buy | +0.15 to +0.2 SOL; 100 round trips reached in 95-97% of runs | +3.5 to +4.0 SOL in 90 days (kill switch); +3.9 (gate) | twice that |
| If the edge is gone (-3% a buy) | -0.06 to -0.14 SOL on average, -0.52 in the worst 5%; 100 round trips in 85% | -0.9 to -1.1 SOL in 90 days (kill switch); **-0.4 (gate)** | twice that |
| **Never** | | Kelly-sized or %-of-equity stakes; volatility targeting; drawdown-constrained (Grossman-Zhou, CPPI) sizing; doubling after losses | |

**The numbers behind it** (0.05 SOL fixed on 5 SOL = 1% a buy, ~31 buys a day with 2 slots, 90 days, real money's daily
rules on; each cell "the tail study's model / independent buys", the two worlds that bracket F: in the first, whole days
are good or bad, as F's day clustering allows; in the second, every buy is on its own)

| true edge a buy | -3% (the edge is gone) | 0% | +3% (the plan) | +4.6% (F) |
|---|---|---|---|---|
| P&L in 90 days, no stop | -2.5 / -3.5 SOL | +0.3 / 0.0 | +4.3 / +4.2 | +6.5 / +6.5 |
| growth a day (median) | -0.9 / -1.4% | 0.0% | +0.68 / +0.66% | +0.92% |
| a 10% drawdown within 30 days | 100 / 100% | 95 / 89% | **83 / 59%** | 76 / 39% |
| a 25% drawdown (the kill switch) within 30 / 90 days | 78 / 77%, 99 / 100% | 40 / 22%, 79 / 61% | 15 / 2%, 32 / 5% | 8 / 1%, 14 / 1% |
| a 50% drawdown within 30 / 90 days | 16 / 11%, 84 / 93% | 2 / 0%, 24 / 12% | 0%, 2 / 0% | 0% |
| ruin (too little left to trade) | 0% by day 90; without a stop, in ~4-5 months | 0% | 0% | 0% |
| days to win back a 10% / 25% drawdown (median) | never | 16-35 / 58-174 | **8-10 / 22-26** | 6-7 / 16-18 |
| with today's kill switch (25%): P&L, share stopped by day 90 | -0.9 / -1.1 SOL, 99 / 100% | +0.1 / 0.0, 79 / 61% | +3.5 / +4.0, 32 / 5% | +5.9 / +6.4, 14 / 1% |
| with the learned-edge gate: P&L, share of buys sent to paper | **-0.4 / -0.4 SOL**, 84 / 90% | +0.45* / 0.0, 50 / 65% | +3.9 / +3.9, 14 / 8% | +6.3 / +6.4, 6 / 1% |

\* The tail study's model rewards any rule that pauses after a bad start (a bad start foretells a bad day there, by
assumption); with independent buys the same cell is 0.00. Read the day-world gains of pausing rules with that in mind.

**What the study found**

1. **Kelly is the wrong guide here.** The growth-best stake is 4-12% of the bankroll a buy at +3 to +4.6% (8% at the
   plan). But Kelly *estimated* from two weeks of data (566 buys, F's size) ranges from 0% to 17% when the truth is
   +3%, and betting that estimate earns only 38% of the growth the true Kelly share would; half of the estimate
   earns 65%. And every share above ~1% runs into the kill switch: a quarter of Kelly (2% a buy) has a 25% drawdown
   within 90 days in 82-95% of runs *at the planning edge*. Fixed 1% is about an eighth of Kelly and gives up three
   quarters of the theoretical growth (+0.85% a day instead of +3.5%), which is the price of being wrong by a factor
   of three about the edge, as we may well be.
2. **Infinite variance is not the bankroll risk; droughts are.** A buy can lose at most its stake; the heavy tail is
   on the winning side. The literature calls this shape the "dual risk model" (steady losses, rare large gains: R&D,
   venture firms, lotteries), and in it ruin comes by creeping down through a drought, at an exponential rate. Here
   the chance of ever losing 25 / 50 stakes at +3% is about 17 / 3% (independent buys 2.5 / 0.1%); for a 1% chance
   you need ~66 stakes of room. Textbook fractional-Kelly safety formulas, which assume a bell curve, understate the
   drawdown risk tenfold (1.3% against the simulated 12% for a 25% fall at 1% a buy). And at zero or negative edge
   ruin is certain: the real risk is the level of the edge, not the shape of the tail.
3. **Fixed stakes beat every sizing rule tested except one that learns the edge.** Compounding (% of equity) adds
   drawdown for a gain that is mostly a few lucky paths. *The bot's own minimum-size rule freezes a %-of-equity bot
   whose stake sits at the minimum*: the tail study's concrete settings (`risk_per_trade_pct` 0.3 on 5 SOL or 0.15 on
   10 SOL) compute exactly 0.05 SOL, so live skips every buy after the first loss (90-100% of runs stop trading, at
   every edge). Volatility targeting raises the stake in droughts (when the recent spread is low) and cuts it after
   jackpots: the wrong way round for a lottery, with deeper drawdowns for the same profit per SOL staked.
   Drawdown-constrained sizing (Grossman-Zhou, CPPI) keeps the drawdown under its floor by construction, but at the
   floor it stops or crawls: from 25% down it never recovers (Grossman-Zhou) or takes 50-100 days (CPPI) where fixed
   stakes take 22-26. It is a kill switch with extra steps. The one rule that beats fixed stakes is a Bayesian
   shrunk Kelly that learns the edge from its light-tailed parts (point 5): at +4.6% it makes 40-55% more, at -3% it
   loses 0.2-0.4 SOL in 90 days instead of 5-7 SOL (no stop) or 1.7-2.2 SOL (with the kill switch).
4. **When to stop.** A stop-loss on a strategy only adds value when the edge can switch off (Kaminski and Lo); here
   it can, so a stop is worth having. But today's kill switch, measured from the *peak*, is the wrong shape for a
   lottery: it counts each jackpot's profit as money at risk, so it trips in 32% of 90-day runs at a real +3% edge in
   the tail study's model (5% with independent buys). A loss budget counted from the *start* gives about the same
   protection when the edge is gone (-1.2 SOL against -0.9 to -1.1) and trips a real +3% edge a third as often (11%).
   Whatever the sizing rule, the loss when the edge is gone is about the stop's distance in SOL (1.25 SOL on 5 SOL,
   2.5 on 10): **the stop rule, not the sizing rule, decides how much "finding out" costs.**
5. **The best stop measures the edge, not the P&L.** No test on P&L alone can show quickly that a lottery's edge is
   gone, because the next jackpot is unbounded; but the edge's parts can be tested: the jackpot rate is a count, and
   the body (the buys under +100%) is bounded. A **learned-edge gate** (estimate the edge from the shadow book's
   jackpot rate and body mean, shrunk towards the plan, the jackpot's size held at F's; send live buys to paper while
   the estimate is under +1.5% a buy, and back when it recovers) loses 0.4 SOL in 90 days when the edge is -3% (the
   kill switch: 0.9-2.3 SOL), and costs about 0.3 SOL of a +4.2 SOL quarter when the edge is real. It needs code (a new
   mode of the shadow switch, #222, which already gates live on a light-tailed part: the graduation share).
6. **The drawdowns the owner sees on paper are what this edge looks like.** At 1% stakes a 10% drawdown inside a
   month happens in 59-83% of months *at the planning edge* and 39-76% at F's; winning it back takes a median 8-10
   days at +3%. A drawdown is not evidence either way at that size. (This study does not look at the paper results
   since Oct 17: they are blinded. It says what is normal at each edge, not what the owner's numbers mean.)
7. **The first live stage should end at 0.5 SOL lost, not 0.25 from the peak.** As proposed it reaches its 100 round
   trips in only 26-57% of runs whatever the edge; with 0.5 SOL counted from the start, 85-98%. The expected cost when
   the edge is gone barely changes (0.09 against 0.14 SOL with independent buys: the stage is short); the worst 5%
   does (-0.52 against -0.27 SOL). With today's code (no from-start budget yet), 0.5 SOL from the peak reaches 77-96%.

Confidence: high on the direction of every finding (each holds in all four worlds simulated: the tail study's model,
jackpot clustering only, independent buys, and the ALL shape); moderate on the drawdown and stop percentages (they move
by a factor of 2-6 between the worlds, because F cannot say how much a day's results move together); low on the edge
itself (+3 to +11% a buy, unchanged from the tail study).

## The method in one paragraph

research/sizing_sim.py, on F only (research/shadow_oct16.csv, triggers Oct 2-16, already read, through
tail_study.load(), which refuses anything on or after Oct 17). It rebuilds research/tail_study.py's model with that
study's own functions: LOOK/POLICY (what the bot's look buys, its exits, the audited costs), a jackpot (+100% or more)
with probability p and a size from the fitted Pareto tail (xi 0.50, sigma 40.5; +180% on average), else one of F's 522
body buys; the edge set through p (0% = 1.64%, +3% = 3.28%, +4.6% = 4.16%) and, below zero, the zero-edge jackpot rate
with every buy 3 points worse; 31.1 buys a day (2 slots, F's own timeline). Four worlds: **day**, the tail study's
calibrated model (each day its own jackpot rate, rho 0.029, and a gross multiplier on every result, tau 0.10, which
together match F's day-to-day spread); **jack**, the jackpot rate's day clustering only (F shows it, p 0.004-0.017);
**iid**, independent buys; **ALL**, the 957-buy population's shape (a body of -11%, a jackpot rate of 5.4% at zero
edge). 3,000 paths of 90 days a cell, the same buys for every rule (common random numbers), real money's 8% daily loss
limit and weekly pause on, results booked at the buy. Deterministic (seed 106), 264 s.

## 1. What the literature and practice say, and what it means here

**Kelly and fractional Kelly.** Kelly (1956) and Breiman (1961): betting the share f* that maximizes E[log(1 + fR)]
grows a bankroll fastest in the long run. Thorp (2006) and MacLean, Thorp and Ziemba (2011) collect its bad side: for
a bell-shaped (Brownian) bankroll, betting a fraction c of Kelly, the chance of ever falling to x of the start is
x^(2/c - 1): full Kelly halves the bankroll at some point with probability 1/2, half Kelly 1/8, while keeping 3/4 of
the growth. The growth curve is lopsided: twice Kelly grows nothing, so with any doubt about the edge one bets less.
Practitioners (Thorp's own funds, professional bettors) use a quarter to a half of Kelly. *Here:* f* is 8.0% of the
bankroll at +3% (LOOK shape; 4.0% with the ALL shape) and 11.8% at +4.6%; at 2x Kelly the ALL shape grows nothing, as
the theory says. Our fixed 1% is 1/8 of Kelly at the plan, 0.5% is 1/16.

**Kelly with estimation error, Bayesian and shrunk Kelly.** Browne and Whitt (1996) bet the Kelly share of the
posterior (the Bayesian Kelly); Baker and McHale (2013) shrink the estimated bet by a factor that grows with the
estimate's precision (about mu^2 / (mu^2 + se^2) for small edges); Michaud (1989) showed in portfolio terms that
optimizing on estimates maximizes the estimation error. Ralph Vince's "optimal f" (1990, 1992) is in-sample Kelly with
the largest loss as the unit, and inherits all of it: on F's look-only buys it is 25% of the bankroll (the tail study),
a number set by F's three best coins. *Here:* section 2 measures it directly.

**Heavy tails.** Kelly's log is kind to a heavy right tail (log(1 + fR) has every moment when R's mean exists, as at
xi 0.5) and our left tail is capped at one stake, so Kelly is well defined; the trouble is that the edge depends on the
jackpot rate, which two weeks pin down only to about +-50%, and that a sample mean of a xi-0.5 tail settles slowly
(Taleb 2020 on "preasymptotics"; the tail study's +-5-7 points after two weeks).

**Ruin under infinite variance.** Classical ruin theory (Lundberg 1903, Cramér 1930) gives an exponential ruin
probability e^(-Ru) when the *losses* have light tails, and only a slowly decaying one when losses are heavy-tailed
(Embrechts, Klüppelberg and Mikosch 1997). Ours is the mirror case, the "dual risk model" (Cramér 1955; Avanzi, Gerber
and Shiu 2007), written for firms with steady expenses and occasional random gains (pharmaceutical R&D, oil
exploration, venture-type businesses): ruin happens only by creeping down, and its probability is e^(-rho u), rho
solving E[exp(-rho S)] = 1, however heavy the gains' tail. Infinite variance is therefore not what ruins a lottery
player; the length of the droughts and the level of the edge are.

**Drawdown-constrained sizing.** Grossman and Zhou (1993): never to fall below a share alpha of the running peak, bet
the Kelly share of the cushion (wealth - alpha x peak); Cvitanić and Karatzas (1995) extend it; in their
continuous-time model the long-run growth falls to (1 - alpha) of Kelly's. CPPI (Perold 1986, Black and Jones 1987,
Black and Perold 1992) does the same with a fixed floor and a multiplier, with "gap risk" when one loss exceeds the
cushion. With a minimum stake and lumpy results, both crawl or stop at the floor.

**Volatility targeting** (Moreira and Muir 2017; Harvey et al. 2018) scales exposure by the inverse of recent
volatility. It helps where volatility clusters and comes with losses (equities, credit); it does little elsewhere. For
a lottery the measured volatility *is* the jackpots, which come one buy at a time without autocorrelation (the tail
study), so the rule cuts the stake after a jackpot and raises it through droughts.

**Practice with power-law payoffs.**
- *Option buyers and tail-risk funds* (the same shape as ours: a steady bleed, rare large gains) size by a premium
  budget, a small fixed slice each period, not by Kelly, and are judged over full cycles; Spitznagel (2021) describes
  keeping the hedge a few percent of the portfolio and accepting losing years. *Option sellers* (the mirror shape:
  steady small wins, rare large losses) size by the stress loss; their famous blow-ups (Niederhoffer 1997, LTCM 1998)
  came from sizing on normal months. Our stress is the drought, not a single loss.
- *Venture capital* (Horsley Bridge's data, via Evans 2016: ~6% of invested dollars made ~60% of returns; Correlation
  Ventures: ~65% of deals return less than the money in) spreads equal-ish first cheques over 20-40 companies, invests a
  fixed fund over years without compounding inside it, puts follow-on money only into companies that show evidence of
  their own (not because the fund's marks rose), and is judged at the end; early years show losses by design (the
  "J-curve"). That is the template here: equal fixed stakes, many tickets, a fixed bankroll for a fixed period, sizing
  up only on evidence about the edge, judged on the period, not on interim marks.
- *Multi-manager "pod" funds* cut a trader's capital at a soft drawdown (often ~5%) and stop at a hard one (~7-10%):
  sensible for steady, high-Sharpe books, and exactly what kills a lottery strategy in a normal drought.

**When to stop a strategy.** Kaminski and Lo (2014): a stop-loss rule raises the expected return only if returns have
momentum or switch between regimes; on independent returns it lowers it. Bailey and López de Prado (2014): time under
water after a drawdown is typically several times the time it took to fall ("triple penance"), so recovery must be
budgeted for. Change detection: Wald's (1945) sequential test, Page's (1954) CUSUM, Lorden's (1971) optimality. Betting
scores and Ville's inequality (the certification's method) bound the chance of a false "the edge exists"; with losses
bounded and gains unbounded they can prove an edge exists, but **no test on P&L alone can prove it has gone** (the
next jackpot is unbounded), so a stop must test the edge's parts (the jackpot rate, the body) under an assumed jackpot
size. The behavioural risk in lottery-like strategies is quitting at the bottom of a normal drought, or doubling up to
win it back; the defence is a stop rule and its numbers written down before the money goes in.

## 2. Kelly (the growth a buy, E[log(1 + f R)])

| share of the bankroll a buy | -3% | 0% | +3% | +4.6% | a day at +3% (31 buys) |
|---|---|---|---|---|---|
| 0.5% | -0.015% | 0.000% | +0.014% | +0.022% | +0.44% |
| 1% | -0.031% | 0.000% | +0.027% | +0.042% | +0.85% |
| 2% (a quarter of Kelly) | -0.066% | -0.004% | +0.050% | +0.080% | +1.56% |
| 4.1% (half) | -0.144% | -0.021% | +0.085% | +0.143% | +2.64% |
| 8.2% (Kelly at +3%) | -0.350% | -0.096% | +0.112% | +0.227% | +3.47% |
| the growth-best share | 0 | 0 | 8.0% | 11.8% | |
| the same, the ALL shape | 0 | 0 | 4.0% (8.2% grows nothing) | 6.8% | |

**Kelly estimated from 566 buys at a true +3%** (400 samples of F's look-only size from the model): the estimate's
10 / 50 / 90% are 0% / 8.5% / 17% (0 in 12% of samples). The true growth of betting it: the full estimate +0.043% a
buy (38% of the +0.112% attainable), half of it +0.073% (65%), a quarter +0.050%, an eighth +0.029%; Baker-McHale's
shrunk estimate +0.049% (median shrink 0.63); a fixed 1% +0.027%, 0.5% +0.014%. So on growth alone, half the
estimated Kelly would be the choice; the drawdown tables below are why it is not.

**The tail's shape barely matters for Kelly; the jackpot rate does.** At the plan's jackpot rate (3.3%), xi 0.38 /
0.50 / 0.62 give an edge of +2.3 / +3.1 / +3.7% and a growth-best share of 7.0 / 8.2 / 9.2%. The jackpot rate, between
zero edge's 1.6% and F's look-only 7.8% (both inside what two weeks allow), spans 11 points of edge.

## 3. Ruin and the room needed (fixed stakes)

| | rho a stake (day effects / independent) | ever losing 25 / 50 / 100 stakes | stakes for a 5% / 1% chance |
|---|---|---|---|
| +3% | 0.070 / 0.147 | 17.5 / 3.1 / 0.1% (independent 2.5 / 0.1 / 0.0%) | 43 / 66 (20 / 31) |
| +4.6% | 0.108 / 0.234 | 6.8 / 0.5 / 0.0% (0.3 / 0.0 / 0.0%) | 28 / 43 (13 / 20) |

Checked over a year of simulated buys (day effects, no daily rules): ever 25 / 50 stakes below the start 14.1 / 2.6%
at +3% (rho's estimate 17.5 / 3.1%), 5.8 / 0.3% at +4.6% (6.8 / 0.5%). Compounding 1% of the bankroll (0.12 of Kelly at
+3%): ever 25% / 50% below the start 12.3% / 0.93%, where Thorp's bell-curve formula says 1.3% / 0.003%; at +4.6% 4.4%
against 0.2%. **A 0.05 SOL stake on 5 SOL has 100 stakes of room; the 25% kill switch uses 25 of them, which at +3% is
shallow enough to be hit in about one year in seven (14%) even if the edge is real.**

## 4. Sizing rules compared (90 days, no stop rule: the drawdown columns are where a 25% / 50% kill switch would trip)

Each cell "day / iid" (the tail study's model / independent buys); the jack world sits between them and the ALL shape
next to the day world. avg = the average stake.

| rule | edge | P&L SOL | 25% dd in 90 d | 50% dd in 90 d | stalled | avg stake |
|---|---|---|---|---|---|---|
| fixed 0.05 on 5 SOL (1%) | -3% | -2.5 / -3.5 | 99 / 100% | 84 / 93% | 0% | 0.05 |
| | 0% | +0.3 / 0.0 | 79 / 61% | 24 / 12% | 0% | |
| | +3% | +4.3 / +4.2 | 32 / 5% | 2 / 0% | 0% | |
| | +4.6% | +6.5 / +6.5 | 14 / 1% | 0% | 0% | |
| fixed 0.05 on 10 SOL (0.5%) | -3% | -4.1 / -4.2 | 93 / 94% | 48 / 39% | 0% | 0.05 |
| | 0% | 0.0 / 0.0 | 39 / 14% | 3 / 0% | | |
| | +3% | +4.2 / +4.2 | 5 / 0% | 0% | | |
| fixed 0.10 on 10 SOL (1%) | +3% | +8.5 / +8.3 | 32 / 5% | 2 / 0% | 0% | 0.10 |
| | -3% | -5.1 / -6.9 | 99 / 100% | 84 / 93% | | |
| 1% of equity on 5 SOL, real money's minimum (`risk_per_trade_pct` 0.3, the tail study's setting) | any | -0.02 to +1.9 | 0-3% | 0% | **90-100%** | 0.2-3 buys a day |
| 1% of equity on 10 SOL, real money's minimum | +3% | +15.4 / +13.1 | 54 / 11% | 1 / 0% | 0% | 0.17 / 0.16 |
| | -3% | -4.3 / -4.8 | 100 / 100% | 81 / 86% | 42 / 40% | |
| 2% of equity on 5 SOL (a quarter of Kelly) | +3% | +37 / +19 (median end 5.2x / 3.7x) | **95 / 82%** | 14 / 4% | 0% | 0.36 / 0.25 |
| | -3% | -2.2 / -3.8 (median end 0.45x / 0.20x) | 100% | 91 / 99% | | |
| 8% of equity on 5 SOL (Kelly) | +3% | median end 40x / 2.9x | 100% | **82 / 95%** | | |
| | -3% | median end 0.64x / 0.08x; ruin 2 / 23% | 100% | 100% | | |
| Grossman-Zhou, 4% of the cushion over 75% of the peak, 10 SOL | +3% | +10.7 / +9.9 | 0% (by design) | 0% | 9 / 0% | 0.11 / 0.12 |
| | -3% | -1.7 / -2.1 | 0% | 0% | **89 / 91%** (stopped at the floor) | |
| CPPI, 1/30 of the cushion over 70% of the start, 10 SOL | +3% | +15.1 / +14.1 | 54 / 18% | 2 / 0% | 2 / 0% | 0.17 |
| | -3% | -2.7 / -2.9 | 100% | 6 / 1% | 71 / 77% | |
| volatility-targeted, 0.10 x F's sd / the recent sd, 10 SOL | +3% | +11.4 / +11.6 | 52 / 19% | 5 / 1% | 0% | 0.14 |
| | 0% | +1.9 / +0.1 | 92 / 85% | 37 / 34% | | 0.15 |
| | -3% | -4.8 / -7.6 | 100% | 88 / 98% | | 0.15 |
| Bayesian shrunk Kelly, 0.10 x learned edge / 3%, 0-0.20, 10 SOL | +3% | +11.1 / +8.2 | 16 / 1% | 0% | 5 / 3% | 0.13 / 0.11 |
| | +4.6% | +20.1 / +18.5 | 10 / 1% | 0% | 1 / 0% | 0.16 / 0.15 |
| | 0% | +1.5* / 0.0 | 16 / 0% | 0% | 46 / 76% (paper) | |
| | -3% | **-0.2 / -0.4** | 6 / 0% | 0% | 94 / 100% (paper) | |

How to read it:
- **Fixed stakes** are linear: 0.10 on 10 SOL is exactly twice 0.05 on 5 SOL, with the same percentages. What the
  bankroll changes is only where the kill switch sits in stakes (25 stakes on 5 SOL, 50 on 10).
- **The compounding rows' big means are a few lucky paths** (the median end of Kelly at -3% is 0.64x / 0.08x). At a
  quarter of Kelly a 25% drawdown inside 90 days is near certain at the planning edge, so with a kill switch the bot
  stops in 82-95% of quarters (section 7).
- **The %-of-equity freeze is a real bug in the advice, not a model artefact**: live `size_position` skips any buy
  under `min_position_sol` (`floor_to_min` is paper's only, memebot/risk/manager.py and engine.py:228), so a stake set
  to exactly the minimum stops at the first loss.
- **Volatility targeting** averages 0.14 SOL a buy (40% over its base), mostly in droughts; per SOL staked it earns no
  more than fixed stakes and its drawdowns are deeper (at 0%: a 50% drawdown in 34-37% of quarters against 12-24% for
  fixed 0.10).
- **Grossman-Zhou** never breaches 25%, but at -3% 89-91% of its paths are parked at the floor by day 60, and from
  there it cannot recover (section 5): it is the kill switch, reached more slowly and with smaller stakes on the way.
- **The Bayesian rule** learns the jackpot rate and the body's mean from every buy the shadow book scores (traded or
  not), shrunk to the plan's values with a prior worth 200 buys each, the jackpot's size held at F's +180%, and stakes
  0.10 x (learned edge / 3%), 0 under half the plan, at most 0.20. With independent buys it matches fixed 0.10 at +3%
  (+8.2 against +8.3 SOL), beats it at +4.6% (+18.5 against +13.0) and loses 0.4 SOL instead of 6.9 at -3%.
  \* Its +1.5 at zero edge in the day world is the pausing artefact noted above.

The ALL shape (more jackpots, a worse body) is close to the day world for fixed stakes (25% drawdown in 90 days at +3%:
38%; at 0%: 85%), and the jack world close to iid (9% and 66%): how much a day's results move together, which F cannot
pin down, is what moves the drawdown percentages, by up to six times.

## 5. Time to win back a drawdown (paths that start 10% or 25% below their peak; 180 days; day / iid)

| rule | edge | from 10% down: median days (back within 90 d) | from 25% down |
|---|---|---|---|
| fixed 1% (0.05 on 5 SOL) | +3% | 8 / 10 (99 / 100%) | 22 / 26 (96 / 97%) |
| | +4.6% | 6 / 7 | 16 / 18 |
| | 0% | 16 / 35 (81 / 67%) | 58 / 174 (61 / 36%) |
| fixed 0.5% (0.05 on 10 SOL) | +3% | 17 / 20 | 47 / 53 (84 / 87%) |
| | 0% | 49 / 114 | >180 (26 / 10% within 90 d) |
| 1% of equity on 10 SOL | +3% | 9 / 11 | 28 / 32 |
| Grossman-Zhou | +3% | 12 / 16 | **never** (stopped at the floor) |
| CPPI | +3% | 11 / 14 | 98 / 50 (50 / 72%) |
| volatility-targeted | +3% | 7 / 8 | 16 / 19 |
| Bayesian shrunk Kelly | +3% | 9 / 15 | 20 / 34 |

A rule of thumb that fits every fixed-stake row: **days to win back a drawdown ~ the drawdown in stakes / (31 x the
edge)**, about one day per stake lost at +3%, 0.7 at +4.6%. At zero edge a drawdown is won back only by luck (from
25 stakes down, in half to three quarters of runs within six months). Rules that shrink the stake as the account
falls (Grossman-Zhou, CPPI, %-of-equity) recover slowest, because the drawdown is exactly when they bet least.

## 6. Stop rules for the strategy (fixed 0.05 SOL stakes, 90 days)

Mean P&L in SOL at day 90; for permanent stops, the share stopped by day 90; for the gates, the share of buys sent to
paper. "vanish@30" = +3% for 30 days, then -3%. "0% by costs" = the planned jackpot rate with every buy 3 points worse
(an edge lost through costs, which a jackpot count cannot see). Day / iid.

On 5 SOL:

| stop rule | -3% | 0% | +3% | +4.6% | vanish@30 | 0% by costs |
|---|---|---|---|---|---|---|
| none | -2.53 / -3.45 | +0.31 / +0.01 | +4.26 / +4.16 | +6.51 / +6.48 | -0.83 / -1.31 | +0.43 / +0.08 |
| kill switch 25% from the peak (today's) | -0.88 / -1.07 (99 / 100%) | +0.12 / 0.00 (79 / 61%) | +3.45 / +4.04 (**32 / 5%**) | +5.93 / +6.44 (14 / 1%) | +0.41 / +0.12 | +0.14 / +0.06 |
| kill switch 50% from the peak | -2.02 / -2.32 | +0.22 / +0.01 | +4.24 / +4.16 (2 / 0%) | +6.50 / +6.48 | -0.57 / -0.99 | +0.30 / +0.08 |
| loss budget 25% below the start | -1.19 / -1.26 (95 / 99%) | +0.13 / +0.02 (51 / 40%) | +3.93 / +4.13 (**11 / 1%**) | +6.29 / +6.46 (5 / 0%) | -0.37 / -0.71 | +0.17 / +0.06 |
| the same, its floor rising by half of each new high | -0.99 / -1.14 | +0.12 / +0.01 | +3.72 / +4.09 (19 / 3%) | +6.15 / +6.46 | +0.07 / -0.23 | +0.15 / +0.05 |
| CUSUM monitor (jackpot rate + body) | -1.91 / -1.03 (90 / 100%) | +0.23 / -0.01 | +4.18 / +3.99 (9 / 11%) | +6.41 / +6.43 | -0.27 / +0.52 | +0.25 / +0.05 |
| learned-edge gate (under +1.5%, prior 200 buys) | **-0.19 / -0.20** (89 / 95%) | +0.49* / +0.01 | +3.77 / +3.56 (20 / 14%) | +6.15 / +6.24 | +0.40 / +0.45 | +0.55* / +0.03 |
| **learned-edge gate (under +1.5%, prior 600 buys)** | **-0.39 / -0.40** (84 / 90%) | +0.45* / 0.00 | **+3.93 / +3.85** (14 / 8%) | +6.29 / +6.40 (6 / 1%) | +0.32 / +0.42 | +0.52* / +0.03 |
| learned-edge gate (under 0%, prior 200) | -0.62 / -0.53 | +0.47* / +0.01 | +4.15 / +4.07 (7 / 2%) | +6.42 / +6.44 | -0.19 / -0.33 | +0.58* / +0.04 |
| gate (1.5%, 200) + the half-ratcheted loss budget | -0.19 / -0.20 | +0.48* / +0.01 | +3.74 / +3.53 | +6.13 / +6.22 | +0.42 / +0.45 | +0.53* / +0.03 |

On 10 SOL (0.5% a buy) the from-peak and from-start rules sit 50 stakes away: today's kill switch loses -2.02 / -2.27
SOL at -3% and stops a real +3% edge in 5 / 0% of runs; the loss budget -2.27 / -2.43 and 2 / 0%; the gates are the same
as on 5 SOL (they count stakes, not SOL). The gate with a prior worth 600 buys was not run with the budget
behind it; the budget fires in 0-3% of the gated runs it was run with, so the two read the same.

What it says:
- **The from-peak kill switch is the wrong shape for a lottery.** After a jackpot the account drifts down (the body
  loses), and a rule measured from the peak counts that give-back as a loss: at +3% it stops 32% of real-edge quarters
  in the day world. Counting from the start stops 11%, for 0.3 SOL more lost when the edge is gone. The half-ratchet
  sits between (and handles an edge that vanishes after a good month better).
- **The CUSUM monitor is fast with independent buys (it stops a zero edge by day 22) and slow in the day world** (day
  46 at -3%): with jackpots clustered by day, the information is in days, not buys, so its threshold must be high
  (7.7 against 4.9) to keep false stops at 10%. A permanent stop also cannot come back.
- **The learned-edge gate wins in every world**: it pauses rather than stops, keeps learning on paper, and comes back
  when the estimate recovers. Its prior's weight trades the two errors: worth 200 buys it loses least when the edge is
  gone (-0.2 SOL) but sends 14-20% of real-edge buys to paper; worth 600 buys (about three weeks of the bot's buys),
  -0.4 SOL and 8-14%; a 0% threshold keeps nearly all of a real edge's profit but loses -0.5 to -0.6 SOL when it's
  gone and handles a vanishing edge worse. **Recommended: the +1.5% threshold with a prior worth 600 buys.**
- Its blind spot: it holds the jackpot's size at F's (the part it cannot learn quickly). A world where jackpots stay
  as frequent but shrink would pass it; a loss budget behind it covers that (it hardly ever fires otherwise: 0-3% of
  runs).

## 7. Which sizing rule loses least while we find out

Every sizing rule with today's 25% kill switch (day / iid), mean P&L at day 90:

| rule | -3% | 0% | +3% | +4.6% | stopped at +3% |
|---|---|---|---|---|---|
| fixed 0.05 on 5 SOL | -0.88 / -1.07 | +0.12 / 0.00 | +3.45 / +4.04 | +5.93 / +6.44 | 32 / 5% |
| fixed 0.05 on 10 SOL | -2.02 / -2.27 | +0.01 / +0.01 | +4.10 / +4.16 | +6.44 / +6.48 | 5 / 0% |
| fixed 0.10 on 10 SOL | -1.75 / -2.15 | +0.23 / +0.01 | +6.90 / +8.07 | +11.86 / +12.89 | 32 / 5% |
| 1% of equity on 10 SOL | -1.69 / -2.14 | +0.63 / -0.01 | +11.95 / +12.60 | +26.4 / +26.4 | 54 / 11% |
| 2% of equity on 5 SOL | -0.42 / -0.93 | +1.10 / -0.01 | +11.8 / +9.8 | +38 / +37 | **95 / 82%** |
| Grossman-Zhou, 10 SOL | -1.69 / -2.13 | +0.95 / +0.02 | +10.74 / +9.94 | +19.2 / +19.1 | 0% |
| CPPI, 10 SOL | -1.57 / -2.14 | +1.04 / +0.03 | +11.00 / +12.97 | +20.0 / +23.0 | 54 / 18% |
| volatility-targeted, 10 SOL | -1.58 / -2.06 | +0.42 / +0.03 | +7.56 / +10.18 | +13.3 / +16.8 | 52 / 19% |
| **Bayesian shrunk Kelly, 10 SOL** | **-0.22 / -0.38** | +1.39* / +0.01 | +10.38 / +8.11 | +19.3 / +18.3 | 16 / 1% |

**When the edge is gone, every rule that sizes by the balance loses about what its stop allows** (1.25 SOL on 5 SOL,
2.5 SOL on 10, whatever the stake) and loses it in 2-6 weeks; the sizing rule only changes how fast. The rules that
lose least are the ones that measure the edge: the Bayesian rule (-0.2 to -0.4 SOL) and, on fixed stakes, the
learned-edge gate (-0.2 to -0.4). Among balance-based rules, the smallest kill switch in SOL loses least (fixed 0.05
on 5 SOL: -0.9 to -1.1) and pays for it with the most false stops (32% in the day world). With the gate and the
ratcheted loss budget added, fixed 0.05 SOL gives -0.22 / -0.22 at -3%, +3.77 / +3.59 at +3% and +6.16 / +6.25 at +4.6%
on 5 or 10 SOL alike.

## 8. The first live stage (0.05 SOL, one slot ~20 buys a day, 100 round trips or 14 days, the day paused at 0.10 SOL)

Reached 100 round trips (day / jack / iid), 6,000 paths a cell:

| end rule | -3% | 0% | +3% | +4.6% | mean result at -3% (5% worst) |
|---|---|---|---|---|---|
| 0.25 SOL lost or down from the peak (proposed) | 26 / 25 / 26% | 39 / 41 / 42% | 47 / 51 / 53% | 51 / 57 / 57% | -0.03 to -0.09 SOL (-0.27) |
| 0.5 SOL lost or down from the peak | 77 / 78 / 79% | 88 / 90 / 91% | 92 / 94 / 95% | 93 / 96 / 96% | -0.06 to -0.14 (-0.51) |
| 0.25 SOL below the start only | 50 / 48 / 48% | 65 / 66 / 67% | 75 / 77 / 78% | 78 / 82 / 83% | -0.05 to -0.11 (-0.29) |
| **0.5 SOL below the start only** | **85 / 85 / 86%** | **92 / 94 / 95%** | **95 / 97 / 97%** | **96 / 98 / 98%** | -0.06 to -0.14 (-0.52) |

The stage is too short for the end rule to change the average much (100 round trips at -3% cost 0.15 SOL); it changes
whether the measurement finishes, and the worst case. At 0.25 SOL from the peak the stage is a coin flip for its own
purpose; at 0.5 SOL it finishes nearly always, for a worst case of about half a SOL. (The day world's slightly better
means come from the 0.10 SOL daily pause under its day effect; jack and iid show the honest figure.)

## 9. Concrete settings, and code to propose (the owner's decisions; nothing here is built)

**With today's code (config only).**
- *True fixed stakes.* Set the stake as the maximum and make the computed size stay above it down to well below the
  kill switch, so the minimum-size rule never freezes the bot: `risk.min_position_sol 0.05`, `risk.max_position_sol
  0.05`, `risk.risk_per_trade_pct 0.6` on 5 SOL (the formula gives 0.10 SOL at 5 SOL, capped to 0.05, and stays at or
  above 0.05 down to 2.5 SOL). On 10 SOL at 0.10: `max_position_sol 0.10`, `risk_per_trade_pct 0.6` (at or above 0.10
  down to 5 SOL). Not 0.3 / 0.15 as the tail study wrote: those freeze at the first loss (LIVE_READINESS.md's
  #294/#298 row already warns that "a bankroll of exactly minimum / size freezes after its first losses").
- *After a GO:* 5 SOL in the bot's wallet, `risk.max_drawdown_pct 25`, the 8% daily limit and weekly pause as built,
  `money_manager.enabled false`, profits moved out (cold sweep with `keep_sol 5` once its address is pinned). Note that
  the cold sweep lowers the peak by what it moves (`RiskManager.on_withdrawal`), so the kill switch then measures 1.25
  SOL down from the running high: still from the peak, not from the start.
- *The first live stage:* 1.5 SOL, `risk.max_open_positions 1`, min/max position 0.05, `risk_per_trade_pct 2.0`
  (0.05 down to 0.75 SOL), `risk.max_drawdown_pct 33` (~0.5 SOL from the peak) and `risk.daily_loss_limit_pct 7`
  (~0.10 SOL). Decide the end in writing before the first order, as LIVE_READINESS.md asks.

**Code to propose (in order of value).**
1. **The learned-edge gate**, as a new `strategies.boost.shadow_gate_mode: edge` beside today's `graduation` (#222):
   from the shadow book's closed rule trades since the live start (the certification's population,
   certify.eligible, which is what the LOOK model describes), the jackpot rate (results at +100% or more) and the
   body's mean (the rest), each shrunk to the plan's values (3.3% and -3.0%, the LOOK model at +3%) with a prior worth
   600 buys, the jackpot's size held at F's +180%; live buys pause while (1 - p) x body + p x 180 is under +1.5% and
   resume above it; paper reports only. The prior's centre is the plan, not paper's own estimate (a GO comes after a
   lucky stretch: centring on it would be the winner's curse). It must not change the certification's fingerprint
   (it is live-only, like the stage rules).
2. **A loss budget counted from the start** (`risk.loss_budget_sol`, with an optional `risk.loss_budget_ratchet`,
   0.5 recommended): stop new buys when equity <= start - budget + ratchet x (peak - start), deposits and withdrawals
   moving the start as `on_withdrawal` already moves the peak; beside or instead of `max_drawdown_pct`.
3. **A doctor / live-start check for the freeze**: refuse or warn when `risk_per_trade_pct / sizing_stop` x
   (1 - max_drawdown_pct) x bankroll is under `min_position_sol`.
4. **Stake ladder, by hand only:** 0.05 -> 0.10 SOL after 60+ live days with the gate's learned edge at or above +3%
   and 10 SOL in the wallet; back to 0.05 if it falls under +3%. Never %-of-equity sizing in live.

## Caveats

- Everything rests on the tail study's model fitted on F (two weeks, already read). The edge's level is unknown by a
  factor of three; this study only asks what each rule does *if* the edge is -3, 0, +3 or +4.6%.
- How much a day's results move together is not pinned down by F (the day world and the iid world bracket it), and
  it moves every drawdown and false-stop percentage by up to six times. Rules that pause within a day look better
  than they are in the day world; the iid column is the honest one for them.
- The gate and the Bayesian rule learn from the model's own structure (a fixed jackpot-size distribution). If the
  real change is in the jackpot sizes, they will not see it; the loss budget is the backstop for that.
- Buys are simulated one after another with each result booked at the buy (as in the tail study); two open slots, the
  hold times and failed or missed orders are not modelled. Since Oct 30 the bot finds coins on-chain, a possibly
  different trigger population (ideas.md); if it differs, F's numbers may not apply at all, which is one more reason
  the first live stage is only an execution check.
- The literature section summarises published results from memory; the references below are to be checked before
  any of it is quoted outside this project.

## Sources

Kelly, J. L. (1956), A new interpretation of information rate, Bell System Technical Journal 35. Breiman, L. (1961),
Optimal gambling systems for favorable games, Fourth Berkeley Symposium. Thorp, E. O. (2006), The Kelly criterion in
blackjack, sports betting and the stock market, Handbook of Asset and Liability Management. MacLean, L. C., Thorp,
E. O. and Ziemba, W. T. (2011), Good and bad properties of the Kelly criterion, in The Kelly Capital Growth Investment
Criterion, World Scientific. MacLean, L. C., Ziemba, W. T. and Blazenko, G. (1992), Growth versus security in dynamic
investment analysis, Management Science 38. Browne, S. and Whitt, W. (1996), Portfolio choice and the Bayesian Kelly
criterion, Advances in Applied Probability 28. Baker, R. D. and McHale, I. G. (2013), Optimal betting under parameter
uncertainty: improving the Kelly criterion, Decision Analysis 10. Michaud, R. O. (1989), The Markowitz optimization
enigma: is "optimized" optimal?, Financial Analysts Journal 45. Vince, R. (1990), Portfolio Management Formulas; (1992)
The Mathematics of Money Management, Wiley. Taleb, N. N. (2020), Statistical Consequences of Fat Tails, STEM Academic
Press. Embrechts, P., Klüppelberg, C. and Mikosch, T. (1997), Modelling Extremal Events, Springer. Avanzi, B., Gerber,
H. U. and Shiu, E. S. W. (2007), Optimal dividends in the dual model, Insurance: Mathematics and Economics 41.
Grossman, S. J. and Zhou, Z. (1993), Optimal investment strategies for controlling drawdowns, Mathematical Finance 3.
Cvitanić, J. and Karatzas, I. (1995), On portfolio optimization under "drawdown" constraints, IMA Volumes in
Mathematics and its Applications 65. Perold, A. F. (1986), Constant proportion portfolio insurance, Harvard Business
School working paper. Black, F. and Jones, R. (1987), Simplifying portfolio insurance, Journal of Portfolio Management
14. Black, F. and Perold, A. F. (1992), Theory of constant proportion portfolio insurance, Journal of Economic Dynamics
and Control 16. Moreira, A. and Muir, T. (2017), Volatility-managed portfolios, Journal of Finance 72. Harvey, C. R.,
Hoyle, E., Korgaonkar, R., Rattray, S., Sargaison, M. and Van Hemert, O. (2018), The impact of volatility targeting,
Journal of Portfolio Management 45. Kaminski, K. M. and Lo, A. W. (2014), When do stop-loss rules stop losses?,
Journal of Financial Markets 18. Bailey, D. H. and López de Prado, M. (2014), Stop-outs under serial correlation and
"the triple penance rule", Journal of Risk 18. Wald, A. (1945), Sequential tests of statistical hypotheses, Annals of
Mathematical Statistics 16. Page, E. S. (1954), Continuous inspection schemes, Biometrika 41. Lorden, G. (1971),
Procedures for reacting to a change in distribution, Annals of Mathematical Statistics 42. Spitznagel, M. (2021), Safe
Haven, Wiley. Evans, B. (2016), In praise of failure (Horsley Bridge's venture returns), ben-evans.com.
