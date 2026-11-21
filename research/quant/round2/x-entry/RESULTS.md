# x-entry: when to buy, and how much, for the coins today's rule buys (buy/sell round 2, Ideas #406)

All 48 old-history days (Aug 10 - Oct 6 2026, `QLAB_HOLDOUT_FROM=2099-12-31`), scored by `EXITS_ROUND2.md`'s bar:
the 8 ISO weeks Aug 17 - Oct 5 as rolling walk-forward folds (each week's choice from the weeks before it only),
paired with today's buy on the same coins, through the calibrated exit simulator. Nothing after Oct 6 was read except
F (`research/shadow_oct16.csv`, allowed, already read). No exposure to log.

## The short version

1. **No change to WHEN the bot buys clears the bar honestly. No candidate (no `candidate.json`).** Buying at the
   look, as today, is as good as any timing rule tested, which is what round 1 found too.
2. **My first lead was an artifact, found by x-audit.** On the `eligible` buys, waiting 20-40 s after the look and
   then buying at market looked like +1.6 to +2.1 points a buy in every week. But the eligible set is chosen by the
   shadow book AFTER the look: it drops the coins that graduate within seconds (the race cut, and candle entries that
   never fired). Those are exactly the coins a wait misses. On every daytime coin the bot's look buys (the "look
   universe", 3,981 coins), the same waits make -0.4 to +0.8, in 2-4 of 8 weeks.
3. **The trade-off, measured.** After the look, the price of a coin still on its curve drifts down: about 1% in 20 s
   for coins that will graduate, 13% for coins that won't (look universe). F's live fills show the same drift (5 s
   after the bot's buy: -1.6% on coins still on the curve). So a later buy is cheaper. But on the look universe 22%
   of the coins graduate within 20 s of the look, at +12% a buy if bought at the look, and a wait loses all of that.
   The two cancel.
4. **Every gain that survives on the look universe is a filter, not a timing change.** Two rules beat today on the
   look universe, and both make their money from the coins they skip:
   - **"momentum confirmation"**: watch 30 s after the look, buy at the first scan whose price is 3%+ above its
     level 30 s earlier, else skip. +1.80 a buy (90% +0.77 to +2.86), 6 of 8 weeks. The coins it buys lose 0.1
     point to the 5-s delay; all of its gain comes from the 19% it doesn't buy (they made -9.9% at the look). A
     same-share random skip is beaten at p 0.015 only, against 0.05 / 139 variants.
   - **"wait for 96%"**: buy at the first scan within 60 s at 96%+, else skip. +3.51 a buy, 7 of 8 weeks, but it
     buys only 25% of the coins. The higher price costs those coins 5 points against buying them at the look. This
     is late-curve's mechanism (buy near completion), which broke even on round 1's holdout.

   Both belong to the filter round, judged by its amended bar (lift +2, half the buys kept). Neither clears it.
5. **Scaled entries (85 / 92 / 97%) add nothing.** They gain only by investing less in a losing rule. Against the
   same average stake spread at random they make -0.4 to +0.4 points, in 4-5 of 8 weeks. Splitting the stake over
   time (look, +20 s, +40 s) loses on the look universe.
6. **Sizing by edge is filtering by another name, and the filter wins.** The rule loses money on average, so Kelly
   sizes most buys at 0. Every size rule that helped did so by shrinking the flagged buys. Setting them to 0 always
   beat setting them to half. The best is r2-nevergrad's sudden-death score:
   - skipping its flagged 30% takes the 8 weeks' wallet from -47% (log-growth -0.64) to +16% (+0.15);
   - it cuts the worst drawdown from 56% to 16% of the wallet.

   That is the filter round's candidate A, not live-computable yet. Kelly by forecast bucket swings from week to week
   (4 of 8 weeks). The conformal "size down where unsure" rule gains +1.4 at half size, in 5 of 8 weeks only.

## 1. The engine and the reference

- **Engine** (`xsim.py`): a buy decided at a 5-s scan p sees the curve trades with ts <= p - 1 s, as the bot's look
  does (`history_backtest.LOOK_LAG_S`). It fills at the curve's last price 2 s later (`qlab.fill_curve`); if the
  curve completes first, the buy is missed. The coin is then sold by today's hybrid, exactly as
  `exits/exitsim.py` does it.
  - The hybrid's pool exit doesn't depend on the entry (its 1.1x is against the graduation price), so it is
    computed once a coin.
  - Checked against `exitsim.simulate` on 2,787 buys: **max gap 0.000**.
  - Against `ret_look`: mean gap -0.36 points, 77% within 5 points. That gap is `ret`'s own conventions: candle-scored
    slow graduates, and the lower of two sales.
- **Reference: today's buy, at the look's own fill** (k = 0, the `ret_look` entry), through the same engine.
  - Every rule is paired with it coin by coin; a missed or skipped buy counts 0.
  - Intervals resample whole days; folds are the 8 ISO weeks; "without the top 1%" drops the coins in the top 1% of
    either side.
  - The book's own entry (`ret`'s entry, before the look on ~44% of buys) is shown as a second reference where it
    matters (`out/stress.txt`).
- **No entry before the look.** The universe is the coins the look bought, so an earlier entry would know the look's
  verdict in advance.

### The two universes (x-audit's finding, reproduced here)

| universe | coins priced at the look | 8 OOS weeks | today's buy, OOS mean |
|---|---|---|---|
| `eligible` (the certification's buys) | 2,786 | 2,407 | -3.58% |
| **look universe**: every daytime look-buy passing the scanner's checks (`xdata.look_universe`, x-audit's definition) | **3,981** | **3,434** | **-3.15%** |
| its non-eligible part | 1,197 | 1,028 | -2.16% |

The shadow book picks `eligible` after the look. It drops a coin whose 1-minute candle entry never fired, or that
graduated "before the candle after its close" (the race cut). Of the look universe's coins that graduate within
20 s of the look, most are in the non-eligible part (`out/decomp.txt`: a 20-s wait misses 50% of that part,
against 11% of the eligible). So **a timing study on `eligible` alone has a universe chosen with the future.** Every
timing rule below is scored on both universes; the look universe is the one that counts.

## 2. Entry timing: what was tried (105 rules, `xrun_entry.py`; 8 more by LSM)

All rules act after the look, on the bot's 5-s clock, up to 10 min after it.

| family | rules | what |
|---|---|---|
| F1 fixed wait | 9 | buy k scans after the look (5 s ... 2 min), at market, if still on the curve |
| F2 level target | 40 | buy at the first scan at 90 / 93 / 96 / 98 / 99%+, within 20 s ... 5 min; at the deadline buy anyway, or skip |
| F3 pullback | 32 | buy at the first scan 2 / 4 / 7 / 10% under the look's level, within 20 s ... 2 min; at the deadline buy or skip |
| F4 confirmation | 16 | buy at the first scan with 30-s net buying of 1 / 3 SOL+ or a 30-s rise of 1 / 3%+, within 30 s / 2 min; else buy or skip |
| F5 state-dependent wait | 8 | buy at the look if the coin looks fast (SOL left / last minute's net buying under 30 / 60 / 120 / 300 s), else wait 20 / 40 s and buy |
| LSM optimal stopping | 8 | least-squares Monte Carlo (Longstaff-Schwartz): backwards from the deadline, regress the realized value of waiting minus buying now on 23 tape features at each decision scan; ridge or a small GBM; deadline 1 / 2 min; forced buy or skip |

### Where the gain comes from (`out/decomp.txt`, 8 OOS weeks, points a buy)

The paired gain is split into three parts:
- **timing**: the bought coins' own fill against the look's fill;
- **missed**: coins whose curve completes before the rule buys;
- **skipped**: coins the rule chooses not to buy.

A pure timing change has only the first two.

| rule | eligible: gain | look universe: gain | timing | missed | skipped | bought / missed / skipped |
|---|---|---|---|---|---|---|
| wait 5 s | +0.21 | -0.37 | +0.38 | -0.75 | 0 | 93 / 7 / 0% |
| wait 10 s | +0.61 | -0.41 | +1.08 | -1.49 | 0 | 87 / 13 / 0% |
| wait 20 s | +1.56 | -0.34 | +2.37 | -2.71 | 0 | 78 / 22 / 0% |
| wait 40 s | +2.12 | +0.25 | +4.07 | -3.82 | 0 | 65 / 35 / 0% |
| wait 2 min | +2.26 | +0.80 | +7.42 | -6.61 | 0 | 44 / 56 / 0% |
| 98% within 2 min, else buy | +2.06 | +0.81 | +6.12 | -5.31 | 0 | 56 / 44 / 0% |
| pullback 4% within 1 min, else buy | +2.48 | +0.38 | +3.98 | -3.60 | 0 | 68 / 32 / 0% |
| fast now, else wait 40 s (ETA 30 s) | +1.25 | +0.87 | | | | 87% bought |
| 30-s rise 3%+ within 30 s, else skip | +2.46 | +1.80 | -0.09 | -0.84 | **+2.74** | 81 / 8 / 11% |
| 96%+ within 60 s, else skip | +3.03 | +3.51 | -1.25 | -2.94 | **+7.70** | 25 / 27 / 48% |
| 99%+ within 20 s, else skip | +3.63 | +3.35 | -0.11 | -2.49 | **+5.95** | 3 / 19 / 78% |

On the look universe, the coins a wait misses made **+11 to +12% a buy** at the look, every wait length (they
are the fast graduates). On `eligible` they made +4 to +10%, and there were half as many. That is the whole
difference between the two universes.

A lesson for later studies: on `eligible`, the 20-40 s wait held every fill stress I put to it. It held with the
buy 3, 5 or 8 s late, at the dearest trade of the fill window, against the book's own entry, and with the
near-complete fills zeroed: +1.0 to +2.5, 5-8 of 8 weeks (`out/stress.txt`). Fill stresses can't catch a universe
chosen with the future. My look universe holds 3,981 coins priced at the look; x-audit's holds 3,968 (its own
engine). The same wait reads +2.11 on the look universe's eligible part and -4.12 on the rest.

### The walk-forward lines (stitched over the 8 OOS weeks)

Each family's pick each week is the best of the family on the weeks before. It is chosen by the mean paired gain,
or by the excess over a same-share random skip: a skipped losing buy "gains" its loss by itself, and the excess
takes that out.

| walk-forward | eligible | look universe | look: bought | look: excess over a random skip |
|---|---|---|---|---|
| F1 fixed wait (by mean) | +1.39 (+0.18 to +2.61), 7/8 | **-0.15 (-1.95 to +1.65), 2/8** | 60% | -0.77 |
| F1 fixed wait (by excess) | +1.83 (+0.73 to +2.93), 8/8 | **-1.21 (-2.15 to -0.34), 2/8** | 87% | -1.48 |
| F2 level target (by excess) | +3.50 (+1.50 to +5.49), 7/8 | +3.51 (+1.63 to +5.45), 7/8 | 25% | +1.07 |
| F3 pullback (by excess) | +3.05 (+1.70 to +4.44), 7/8 | +0.79 (-0.74 to +2.20), 4/8 | 62% | -0.50 |
| F4 confirmation (by mean) | +2.50 (+0.73 to +4.35), 7/8 | +1.56 (+0.36 to +2.80), 6/8 | 78% | +0.85 |
| F4 confirmation (by excess) | +2.41 (+1.24 to +3.65), 7/8 | +1.80 (+0.77 to +2.86), 6/8 | 81% | +1.11 |
| F5 state-dependent wait | +1.25 (+0.61 to +1.96), 6/8 | +0.65 (+0.06 to +1.24), 5/8 | 89% | +0.27 |
| all of F1-F5 (by excess) | +2.56 (+1.19 to +3.95), 8/8 | +3.51 (+1.63 to +5.45), 7/8 | 25% | +1.07 |

The LSM optimal-stopping entry (`out/lsm.txt`, `out/lsm_look.txt`):

| LSM, walk-forward | eligible | look universe |
|---|---|---|
| ridge, deadline 1 min, forced buy | +2.09 (+1.11 to +3.01), 8/8 | +0.27 (-1.21 to +1.73), 3/8 |
| GBM, deadline 1 min, forced buy | +2.50 (+1.32 to +3.68), 8/8 | +0.06 (-1.40 to +1.51), 4/8 |
| ridge, deadline 2 min, forced buy | +2.88 (+1.52 to +4.34), 6/8 | +0.75 (-0.88 to +2.47), 4/8 |
| GBM, deadline 2 min, forced buy | +2.43 (+0.89 to +4.00), 6/8 | +0.96 (-0.85 to +2.81), 3/8 |
| the four with a skip at the deadline | +3.5 to +4.7, 6-7/8, buys 26-47% | +2.9 to +3.9, 6-7/8, buys 24-36%, excess +0.6 to +1.5 |

On `eligible` the fitted stopping rule learned "never buy at the look; buy at 45-60 s": it bought at the look on 54
of 2,407 coins. On the look universe the same machinery, refitted, finds nothing as a timing rule. Its skip versions
are filters.

### The surviving lead, taken apart (`out/lead.txt`)

The momentum confirmation, on the look universe:
- **When it buys.** 92% of its buys come 5 s after the look (2,659 of 2,898 decisions). At that scan the 30-s window
  still holds the climb into the look.
- **What it skips.** The 661 coins it skips made -9.86% at the look (77% graduated); the 2,773 it buys made -1.56% at
  the look and -1.67% its way.
- **Stresses.** The gain holds with the buy filled 3 s or 5 s after the decision (+1.73, +1.84) and at the dearest
  trade of the fill window (+2.18).
- **It is a filter that needs 5 s of the post-look path.** At the look itself, the same 3% test keeps 86% with a lift
  of only +1.34 (90% +0.15 to +2.50; `out/momfilter.txt`).
- **On the non-eligible part**: +0.26 (-2.24 to +2.55).

For the filter round, a lead to record, not a rule.

### The optimal-entry surfaces (`out/surface_look.txt`, all 48 days, reported only)

The share that graduate, and the mean net % of a buy decided there, by the level the bot sees and the time since
the look. Coins still on their curve; each cell counts scan rows, not coins:

| time since the look | 85-90% | 90-95% | 95-98% | 98%+ |
|---|---|---|---|---|
| 0 s (today) | 81% / -3.8 | 86% / -2.7 | 91% / +2.8 | |
| 5-10 s | 80% / -4.2 | 87% / -1.8 | 91% / +3.1 | 98% / +0.3 |
| 15-30 s | 80% / -3.4 | 86% / -4.3 | 92% / +0.2 | 97% / +2.0 |
| 35-60 s | 78% / -3.4 | 84% / -3.9 | 88% / -5.4 | 94% / -0.1 |
| 2-5 min | 69% / -9.5 | 73% / -8.7 | 80% / -9.0 | 87% / +0.8 |

- **The hazard.** The odds of graduating fall with every minute a coin sits under 98%.
- **The level.** A higher level raises the odds, but the price takes most of it back: the coins that reach 96%
  within 60 s make +6.4% if bought at the look and +1.4% bought at 96%.
- **The answer.** The stopping problem's solution, fitted walk-forward, is to buy at the first chance (the look),
  unless the bot is allowed to skip.

## 3. Scaled entries (`xscale.py`, 8 rules)

Each extra buy pays one more network fee (0.15% of the stake). A leg whose level never comes is never bought.

| split | look universe gain | mean stake | per stake | excess over the same stake at random | folds |
|---|---|---|---|---|---|
| 1/3 at 85 (the look), 1/3 at 92, 1/3 at 97% | +1.31 (+0.39 to +2.26) | 0.68 | -2.72% | +0.22 | 5/8 |
| 1/2 at the look, 1/2 at 92% | +0.89 (+0.26 to +1.56) | 0.86 | -2.63% | +0.41 | 5/8 |
| 1/4, 1/4, 1/2 | +1.55 (+0.42 to +2.70) | 0.59 | -2.75% | +0.14 | 4/8 |
| 1/3 at the look, +20 s, +40 s | -0.23 (-1.11 to +0.61) | 0.81 | -4.19% | -0.77 | 4/8 |
| walk-forward over the 8 | +1.55 (+0.42 to +2.70) | 0.59 | | | 4/8 |

The "gain" is the smaller stake on a losing rule. Per stake, a split at 85 / 92% is 0.5 points better than today
(its stake gain is up in 5 of 8 weeks): not a rule. On `eligible` the level splits are worse per stake than today
(-3.6 to -4.0%).

## 4. Sizing by edge: growth and drawdown (`xsizerun.py`, 17 rules)

- **The setup.** Today's buys at the look, sized by a per-buy forecast made walk-forward. A size is in stakes of
  0.07 SOL.
  - Capped at 1, the bot's limit; or at 3, with the impact charged: about 0.14 points of round trip per extra
    0.07 SOL (late-curve's size stress: 1 SOL costs ~2 points).
- **The wallet.** 10 SOL at the start, the paper wallet. Each buy stakes size x 0.7% of the wallet at its entry, and
  its P&L lands at its exit.
  - Positions overlap as they happened; the 2-slot limit is ignored, as the baseline does.
  - Log-growth and the drawdown are over the stitched 8 weeks.
- **The forecasts:**
  - **ng**: r2-nevergrad's sudden-death score, out of sample in every fold, from that agent's cache.
  - **gbm**: a small LightGBM on what the bot sees at the look: 23 tape features (level, high, momentum, flows, trade
    counts, the biggest sell, ETA, age).
  - **cqr**: LightGBM 25% / 75% quantiles, conformalized on the latest training week. It sizes down where the
    interval is widest ("unsure"), or where the lower bound is lowest.
- **Out-of-sample rank correlation with the buy's net %:**
  - ng: 0.00. It finds sudden deaths, not returns.
  - gbm: 0.09.
  - cqr lower bound: 0.08; minus its width: 0.08.

On `eligible` (2,407 buys, 8 OOS weeks; s = 1 is today: -86.1 stakes, worst drawdown 114 stakes, log-growth -0.64
= 10 SOL to 5.3 SOL, wallet drawdown 56%):

| sizing | mean size | gain a buy (90%) | folds | per stake | log-growth | wallet drawdown | random-size p |
|---|---|---|---|---|---|---|---|
| ng flagged 30% at 0 (= r2-nevergrad's filter A) | 0.70 | +4.56 (+2.63 to +6.71) | 6/8 | +1.40% | **+0.15** | **15.9%** | 0.002 |
| ng flagged at 0.25 | 0.78 | +3.42 (+1.97 to +5.03) | 6/8 | -0.21% | -0.05 | 26.9% | 0.002 |
| ng flagged at 0.5 | 0.85 | +2.28 (+1.32 to +3.35) | 6/8 | -1.53% | -0.24 | 37.1% | 0.002 |
| ng Kelly by tercile (x0.25 or x0.5, cap 1) | 0.34 | +2.74 (+0.28 to +5.20) | 4/8 | -2.48% | -0.15 | 14.0% | 1.000 |
| gbm Kelly by tercile, x0.5, cap 3 (impact charged) | 0.73 | +4.08 (+0.97 to +7.29) | 4/8 | +0.69% | +0.06 | 13.1% | 0.002 |
| gbm Kelly, cap 1 | 0.40 | +3.66 (+1.05 to +6.31) | 4/8 | +0.21% | +0.01 | 13.1% | 0.002 |
| gbm bottom 30% at 0 | 0.67 | +3.79 (+2.08 to +5.72) | 5/8 | +0.33% | +0.02 | 19.3% | 0.002 |
| gbm bottom 30% at 0.5 | 0.83 | +1.90 (+1.04 to +2.86) | 5/8 | -2.01% | -0.31 | 40.4% | 0.002 |
| cqr widest 30% at 0 | 0.74 | +2.73 (+0.84 to +4.79) | 5/8 | -1.16% | -0.16 | 23.8% | 0.012 |
| cqr widest 30% at 0.5 ("size down where unsure") | 0.87 | +1.36 (+0.42 to +2.39) | 5/8 | -2.55% | -0.40 | 42.1% | 0.012 |
| cqr lowest lower bound 30% at 0.5 | 0.87 | +1.17 (+0.24 to +2.15) | 5/8 | -2.77% | -0.43 | 43.6% | 0.018 |

"Random-size p": the same sizes shuffled within each day (500 shuffles, so 0.002 is the floor).

What it says:
- **Kelly says don't bet.** Every forecast bucket but the best has a negative mean, so fractional Kelly sizes it
  at 0. Then the sizing is a filter that picks one tercile, and which tercile wins swings from week to week
  (4 of 8).
  - With the ng score the tercile Kelly is worse than random: its middle tercile is not its best.
  - Full Kelly on the positive terciles would stake 0.2-4.8% of the wallet (median 3.6%, about 5 stakes); quarter
    Kelly is 1.2-1.7 stakes, and the bot's 0.07 SOL cap holds it at 1.
- **A bigger size costs little in impact** (0.14 points a stake), but no forecast here earns it. Only the cap-3
  Kelly lines go above 1 stake, and they are up in 4 of 8 weeks.
- **Half size never beats zero here.** On a losing rule a flagged buy is better skipped than halved. Growth and
  drawdown both say so: ng at 0 gives +0.15 and 16%; at 0.5, -0.24 and 37%.
- **The conformal "unsure" signal is real but weak**: p 0.012 against a random size on `eligible`, 0.058 on the
  look universe, 5 of 8 weeks.

The same on the **look universe** (3,434 buys; s = 1: -108.3 stakes, log-growth -0.82, wallet drawdown 64%). The ng
score exists only for the eligible coins, so the others keep size 1 under the ng rules (`out/size_look.txt`):

| sizing | mean size | gain a buy (90%) | folds | per stake | log-growth | wallet drawdown | random-size p |
|---|---|---|---|---|---|---|---|
| ng flagged 30% at 0 | 0.79 | +3.19 (+1.85 to +4.72) | 6/8 | +0.05% | -0.03 | 31.8% | 0.002 |
| ng flagged at 0.5 | 0.89 | +1.60 (+0.93 to +2.36) | 6/8 | -1.74% | -0.42 | 48.2% | 0.002 |
| gbm Kelly x0.25, cap 1 | 0.40 | +2.89 (+1.03 to +4.94) | 5/8 | -0.66% | -0.08 | 13.9% | 0.026 |
| gbm bottom 30% at 0 | 0.68 | +2.43 (+0.73 to +4.31) | 5/8 | -1.06% | -0.20 | 22.3% | 0.008 |
| gbm bottom 30% at 0.5 | 0.84 | +1.21 (+0.36 to +2.15) | 5/8 | -2.31% | -0.50 | 46.4% | 0.008 |
| cqr widest 30% at 0.5 | 0.87 | +0.95 (+0.16 to +1.77) | 5/8 | -2.54% | -0.57 | 49.3% | 0.058 |

On the honest universe my own forecasts barely beat a random size of the same sizes (p 0.008 to 0.29). None
reaches 6 of 8 weeks.

## 5. The variant count

- 105 entry rules (F1-F5) and 8 LSM rules, each scored on both universes; the two parts of the look universe are
  reporting only.
- 8 scaled entries, on both universes.
- 17 sizing rules, on both universes (ng only on `eligible`, where its score exists).
- 1 filter lead at the look (`out/momfilter.txt`).
- The night/other check (`out/night.txt`, reported only).

**139 distinct rules, ~275 scorings.** The bar is read against 139: a one-sided p of 0.05 / 139 = 0.0004.

## 6. The bar, line by line, for the best of each kind

| line of the bar | wait 40 s | momentum confirmation | wait for 96% | ng sizing at 0.5 |
|---|---|---|---|---|
| universe | look | look | look | eligible |
| rolling walk-forward | F1: -0.15 / -1.21 | F4: +1.80 | F2: +3.51 | its own walk-forward |
| stitched gain >= +1, 90% above 0 | **no** | yes (+0.77 to +2.86) | yes (+1.63 to +5.45) | yes (+1.32 to +3.35) |
| positive in 6 of 8 folds | **no** (2/8) | yes (6/8) | yes (7/8) | yes (6/8) |
| holds without the top 1% | +0.52 to +2.33 | +2.66 | +6.80 | +2.97 |
| holds on `ret_look`'s entry and the book's | it is the look's entry | yes | yes | yes |
| against 139 variants | | **no**: random-skip p 0.015 | **no**: random-skip p 0.030 | p <= 0.002 (floor) |
| an entry change, not a choice of coins | yes | **no**: all its gain is the skip | **no**: its timing costs 5 points | **no**: the filter's signal |
| executable live | yes | yes, free (the scanner's own prices) | yes, free | not yet (needs the wallet registry) |

**Nothing clears.** The two rules that pass the arithmetic choose coins rather than times. They don't beat a random
skip of the same share at the variant count, and they fail the filter round's amended bar: the confirmation's lift
is about +1.6 on 81% kept, and the 96% rule keeps 25%. So there is no `candidate.json`.

## 7. What the bot should RECORD (report-only, for a later registered study)

Everything below is mechanism data, free or nearly free, from what the bot already sees.

1. **The price path after every look decision, for 2 minutes.** The curve price (fraction of the graduation price)
   the scanner sees at each 5-s scan from the look to +120 s, and the second the curve completes. Record it for
   every look decision, bought or not, traded by the shadow book or not.
   - F records only `price_5s_after_buy_frac`.
   - This is what any timing rule needs, and what this study had to rebuild.
   - Cost: none (the scanner's own looks).
2. **Why the shadow book didn't trade a look-buy** (race cut, no candle entry), with a flag. Without it, every later
   study on the certification's buys inherits the post-look selection that made the wait look good.
3. **The curve tape for 2 minutes after the look**: trades with side and SOL, so the 30-s momentum, net buying,
   trade counts and the biggest sell can be rebuilt as the bot saw them. The chain tape already fetches rule-passed
   coins' trades (~70k credits a month); this needs them in time order from the look, a few calls more a buy.
4. **The momentum confirmation's own inputs**: the price at the look, at +5 s and 30 s before each, for the filter
   round.
5. **For sizing, if it is ever wanted:** the sudden-death score's inputs, once r2-live's registry exists. And the
   fill's quality: the decided price, the fill, and the dearest and cheapest trade inside the fill's 2 s.

## 8. F, the bot's own live-recorded buys (Sep 25 - Oct 16; direction only)

On F's 430 bot buys, `price_5s_after_buy_frac / buy_fill_frac`:
- coins still on the curve 5 s later: **mean 0.984** (90% by day 0.977 to 0.989), median 0.994;
- graduates 0.990, never-graduates 0.943.

Here, 5 s after the look (look universe): 0.994, with graduates 1.000 and never-graduates 0.968. Same direction,
stronger live. F
can't show the other half of the trade-off (how many fast graduates a wait misses): F only holds the 5-s price.
That is why item 1 above is the one to record.

For the momentum lead, F's direction is mixed. Its buys whose price fell 3%+ in the 5 s after the fill made -4.1% a
buy (89 buys, 80% graduated). The others made +1.5% to +13.4% (graduated 86-94%). But rising-or-flat against falling
overall is only +6.3% against +5.3% (F's `policy_ret_pct`, else `ret_pct`; 331 of the 430 scored). Not
monotone, and a small sample.

## Files

- `xdata.py`: the data (eligible; the look universe, x-audit's definition).
- `xsim.py`: the engine.
- `xscan.py` / `xlookbuild.py`: the scan tables.
- `xpol.py`: policies, pairing, walk-forward, the excess over a random skip.
- `xrun_entry.py`: F1-F5.
- `xlsm.py` / `xrun_lsm.py`: least-squares Monte Carlo.
- `xscale.py`: scaled entries.
- `xsize.py` / `xsizerun.py`: sizing, the wallet, Kelly, CQR.
- `xstress.py`: the fill stresses (eligible).
- `xlook_lead.py`: the two leads on the look universe.
- `xdecomp.py`: the gain split.
- `xsurface.py`: the surfaces.
- `xmomfilter.py`: the lead for the filter round.
- `xnight.py`: the night check.
- `xlsm_look.py`: what the LSM does.
- `out/`: every printed table.
- `cache/`: ignored.

The night check (`out/night.txt`): the coins the look bought at night and the shadow book traded. A wait made +1
to +2 there, in 4-8 of 9 weeks. It is NOT independent: the same shadow-book selection applies (it traded them), so
it repeats the artifact. Reported only.
