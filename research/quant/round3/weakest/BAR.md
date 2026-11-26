# The weakest-link study: the deep study's plan and bar (written Nov 26, before any grid result)

Committed before `wk_grid.py` scores anything. Seen before this was written: only the repo's earlier numbers and,
from this study, the universe's counts (21,629 daytime triggers, 14,749 reached 85%, today's look bought 5,164 and
5,003 graduated during its 15 s wait). No variant other than today's rule has been run.

## Why the entry rule

The scoreboard (RESULTS.md) ranks the pieces by realistic room. The never-graduates are the biggest loss but ~3,500
variants failed and the filters flipped on the fresh days; the graduates' sale is driftless (x-stop); fees are at
the floor. The entry rule's two settings were never tested on trade-level data over every trigger:

- **the buy level** (`strategies.boost.buy_frac`, 85%): the old history's candle replay read 87.5% +2.8 and 90% +4.3
  points a buy over 85% (33 of 48 days ahead), F read 90% about -2 a buy; registered test #347 runs live;
- **the look's check delay** (`strategies.boost.buy_check_s`, 15 s): chosen in September on 138-coin samples
  (Ideas #184, #219, #332); on these 58 days as many coins graduate during the 15 s wait as the look buys.

Both are settings the bot already has: no build, no RPC.

## The universe and the engine

- Every daytime trigger the live scanner judges (`wk_data.universe`), Aug 10 - Oct 16, 58 days (the fresh 10 are
  spent: research data). Not the look universe and not the eligible buys: the rule under test decides which coins
  are bought.
- The bot's own look (`history_backtest.look`), its 5-s scans, a 2 s fill, a failed buy (curve completed first)
  costs 0.15 points, today's agent-timed hybrid sale, pool swaps on the chain clock, the audited costs
  (`wk_sim.py`). Today's rule must reproduce the data's own `look` column (checked first).

## The variants (counted: 40, plus 2 walk-forward procedures)

The buy level L in {85, 87.5, 90, 92.5, 95}% x the check delay C in {0, 5, 10, 15, 20, 30, 45, 60} s; the 97% cap,
the 2 h wait and the 60 s re-look stay. Stresses (not variants): a 4 s fill; the plain g+300 sale.

## The numbers reported for each

- points a trigger (no buy 0, a failed buy -0.15) and its paired difference with today's rule (85%, 15 s);
- buys, mean a filled buy, graduates' and never-graduates' share and mean;
- the paired difference split into three parts: the coins both buy (price and timing), the coins only today's rule
  buys (skipped), the coins only the variant buys (added);
- **the lift a buy** (the variant's mean a buy minus today's) against a **same-share random skip** of today's buys
  within each day (2,000 draws): a rule that buys fewer coins of a losing rule "gains" a trigger by itself, so the
  per-trigger difference alone can't tell information from volume;
- each period apart: the old 48 days (the rule lost there) and the fresh 10 (it made money).

## The walk-forward

The 10 ISO weeks (Aug 10 - Oct 12; the Oct 12 week has 5 days). From the week of Aug 17 on, each week's setting is
the best on all earlier weeks by (1) points a trigger, or (2) the excess over a same-share random skip (the
difference less the volume part, (n_variant - n_today) x today's mean a buy, per trigger). 9 out-of-sample weeks are
stitched.

## The bar (an entry-rule change clears only if all hold, on the stitched out-of-sample weeks)

1. A gain of at least +1 point a buy (the per-trigger difference over today's buys a trigger), its 90% day-resampled
   interval above zero.
2. Positive in at least 6 of the 9 weeks.
3. Its lift a buy beats a same-share random skip of today's buys at p < 0.05 / 42 (~0.0012) (only for a rule that
   buys fewer coins; one that buys more must clear 1-2 with no volume help).
4. It holds without the top 1% of trades and with a 4 s fill.
5. It keeps at least half of today's buys.
6. Its difference has the same sign in the old 48 days and the fresh 10.

What clears becomes a proposal for a registered forward paper test (the owner decides). What doesn't is reported as
it is.
