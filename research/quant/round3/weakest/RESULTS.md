# The weakest link: where the BOOST rule loses, and what is left to win (Nov 26 2026)

The owner, Nov 26: "Let's just get back to research on our weakest feature." This study ranks every piece of today's
BOOST rule by the numbers, then goes deep on the piece with the most realistic room. Data: the 58 pre-blind days
(Aug 10 - Oct 16; the old pack plus the spent fresh pack). Nothing on or after Oct 17 was read. The only post-blind
number used is test T's base line, already logged on Nov 15.

## The answer

1. **The weakest link is the never-graduates.** 16.8% of buys never graduate and lose 79% each: **-13.4 points a
   buy**. The graduates earn +14.8% each (+12.3 a buy). The rule nets -1.0% a buy over the 58 days.
2. **It is also the most exhausted.** About 3,500 variants have tried to spot or escape them. Nothing holds: the
   filters flipped on the fresh days, and after the buy the price already says everything.
3. **No piece has more than about 1 point a buy of realistic room** with the data the bot has today.
4. **The most promising lever is the buy level 87.5% (instead of 85%).** On every daytime trigger of the 58 days it
   gains **+1.1 points a buy (90% +0.2 to +2.1)**, up in 8 of 10 weeks.
   - But it gains only while the rule loses: +1.6 on the old 48 days, **-1.0** on the fresh 10 (when the rule made
     money). It pays 1.3 points more for every coin it still buys.
   - Its real information is small: its buys beat a same-share random skip by +1.2 a buy, at p 0.026. Against 42
     tries that is not significant (the bar was 0.0012). The walk-forward lost.
   - **How sure: not sure.** Expect 0 to +1 a buy, and only in losing stretches.
5. **One practical finding for the running level test (#347).** It scores "points a trigger, no buy = 0". When the
   rule loses, any level that buys fewer coins scores a gain, informative or not. At T's logged -5% a buy, a
   *random* skip of 20-30% of buys reads a false "WINS" in about **1 window in 3** (32-36%; the test means 1.25%).
   Proposed below: read it beside a per-buy lift and a random-skip null (the owner's call, before it reads).

## The scoreboard (today's rule; points of a stake a buy)

| piece | points a buy now | oracle room (perfect knowledge) | realistic room (live, data the bot has) | confidence | already tested | why |
|---|---|---|---|---|---|---|
| **Never-graduates** | **-13.4** (16.8% x -79.3); old 48 days -13.9, fresh 10 -10.8; since Oct 17 -12.1 (T: 15% x -80.4) | +13.4 (skip them all); +13.9 (sell each 5 s after the buy, x-hazard) | **+0.2** (the dead-coin sale) | high | ~3,500 variants (quant round ~2,300, x-hazard 361, filter round 2 ~200, exits round 1 376, fresh test 7) | After the buy, the curve's price is all the signal (AUC 0.65-0.84 by age, nothing adds). At the buy, the "who holds it" filters worked on the old days and flipped on the fresh ones (A -11.3, (e) -6.3) |
| **Graduates and the hybrid sale** | **+12.3** (83.2% x +14.8); fresh 10: +17.3 | +67 (a seer sells each graduate at its best second: +95% a graduate, x-stop) | **0 to +0.3** (the agent-timed sale) | high | 30 (x-stop) + 376 (exits round 1) | The pool is driftless while the agent buys, then falls ~29%. Every honest sale rule earns the same on average |
| **Entry: level and look** | the 15 s look is worth +4.0 a buy over buying at first sight (this study) | +15.9 (each buy at its lowest price in the 2 min after the look; hindsight) | **0 to +1** (87.5%, only in losing stretches) | low | 40 settings here; x-entry's 139 post-look rules | Below |
| **Fees** | -3.1 (2.5 pump.fun, 0.44 network, ~0.14 our impact), inside the rows above | 0 | +0.26 (priority fees: #272 at the first live stage, the sale's 0.00005) | high | COSTS_CUT_NOV08 | At the floor |
| **Sale latency** | about -0.05 a buy (about -0.2 a held graduate at the path's estimated ~2-2.7 s) | +0.05 | ~0 (to +0.05 with a websocket and a pre-built sale) | medium | this study: 1,274 held graduates, chain clock | New here: the first 2-3 s after the agent's buy cost ~0.1 points a second (a held graduate); from 3 to 6 s ~0.5 a second. The cost audit's "1.2 a second" was too high for the first seconds |
| **Buy latency and failed buys** | ~0 (4.1% of look buys fail at a 2 s fill, 7.1% at 4 s) | ~0 | 0 | medium-high | this study: fills at 1-6 s | New here: the buys a slower fill loses are ordinary coins (-1.1% each at 2 s). A 4 s fill reads +0.06 a trigger (-0.02 to +0.13) |
| **Our price impact** | ~-0.14 | +0.14 | 0 | high | COSTS_CUT | Size only |
| **Slots / capacity** | 0 | small | 0 while the rule loses | medium | slot test (20 days: 3 minus 2 slots +0.07 stakes, -10.5 to +11.8); old history 1 slot +23 stakes vs 2 | More capacity buys more of a losing rule |
| **Night, weekend, regime** | 0 (the night skip is on) | +3.4 (a perfect weekly regime switch, regime study) | 0 | medium | 10 pre-stated rules + 79 variants | No usable signal; its one lead (H10) runs on outcomes |
| **Data and scoring health** | 0 in money; the measurement reads too low | - | the whole bias, once the fix runs | high | - | The certification counts an unscored look buy as a total loss. On Nov 24 the night test had 746 of 2,461 buys unresolved (30%): at that share a read sits ~28 points a buy too low. The fix is merged (d9cc04a), waiting on the owner's /update |

The two big rows add up: +12.3 - 13.4 = -1.0 a buy. Fees, latency and impact are inside them. "Points a buy now" is
this study's engine on the 58 days unless a row says otherwise.

### Notes on the rows

- **The engine** (this study): every daytime trigger the live scanner judges; the bot's own look (5-s scans, 15 s
  check); a 2 s fill; today's hybrid with the agent-timed sale; pool swaps on the chain clock (round 3's
  pool-holes); the audited costs. Today's rule on it: -2.72% a buy on the old 48 days (4,005 buys), +6.44% on the
  fresh 10 (919). The repo's eligible-buy numbers (-3.69% and +9.36%) use the shadow book's smaller set, which
  x-audit showed is picked after the look.
- **Since Oct 17** only test T's logged base line is used: 1,311 buys at -5.0%, never-graduates 15% at -80.4,
  graduates +8.1. The market swings the rule more than any setting: old -2.7, fresh +6.4, since Oct 17 -5.0.
- **Each 1% of never-graduates costs ~0.94 points a buy** (a never-graduate is ~94 points worse than a graduate).
  The fresh days' +9.2 points over the old days came from both rows: about +3.7 from fewer never-graduates (17.6%
  to 13.7%) and about +5.5 from better graduates (+13.6% to +20.0% each). Neither was foreseeable from mechanism
  data (the regime study).
- **Sale latency, measured here for the first time on all the data** (`out/costs.md` section 2): k seconds after
  the agent's buy, a held graduate's sale loses 0.06 (0.5 s), 0.12 (1 s), 0.27 (1.5 s), -0.15 (2 s, noise), 0.48
  (3 s), 1.08 (4 s), 1.32 (5 s), 1.86 (6 s) points. The live sale path was estimated at ~1.9-2.7 s after the agent's
  buy (SALE_LANDING_NOV08), never measured. Only if it ran past ~4 s would it matter (~-0.3 to -0.5 a buy).

## The deep study: the entry rule (buy level x the look's check delay)

### Why this piece

The never-graduates and the sale are exhausted. Fees are at the floor. Latency and failed buys turned out to be
worth ~0 (above). The entry rule was the one piece with a lead never tested properly:

- the old history's candle replay read 87.5% +2.8 and 90% +4.3 points a buy over 85% (Ideas #400);
- the 15 s look was chosen in September on samples of ~138 coins (Ideas #184, #219, #332), and on these 58 days as
  many coins graduate during that 15 s wait (5,003) as the look buys (5,164).

Both are settings the bot already has (`buy_frac`, `buy_check_s`): no build. The plan and the bar were committed
before any variant ran (`BAR.md`, dd65148).

### How

- **Universe:** every daytime trigger the live scanner judges, 21,629 on 58 days, 14,709 that reached 85% and could
  be priced (40 left out for pool-data holes). Not the look's buys and not the eligible buys: the rule under test
  decides which coins are bought.
- **Check:** today's rule reproduces the data's own look on 14,732 of 14,749 coins, and 5,137 of its 5,145 buys at
  the same scan. The fast look equals `history_backtest.look` on all 54,520 pairs compared.
- **Grid:** buy level 85 / 87.5 / 90 / 92.5 / 95% x check delay 0 / 5 / 10 / 15 / 20 / 30 / 45 / 60 s. A failed buy
  (the curve completed before the fill) costs 0.15 points.
- **Scores:** the gain a buy over today's (the per-trigger difference over today's buys), day-resampled 90%
  intervals, weeks up, without the top 1%, a 4 s fill, each period apart; **the lift a buy** (its mean a buy minus
  today's) against a **same-share random skip** of today's buys within each day (2,000 draws).
- **Walk-forward:** 10 ISO weeks; each week's setting chosen on the weeks before it (by points a trigger, or by the
  excess over a random skip); 9 out-of-sample weeks stitched.

### What it found (`out/grid.md`, `out/walkforward.md`, `out/decomp.md`, `out/lead.md`)

**1. Today's 15 s look is right.** Buying at first sight loses -4.0 a buy (90% -6.2 to -2.1). It buys the same
coins 2.6 points cheaper, but adds 4,676 spikes and fast coins at -7.0 each. A 5 s check -1.2; 10 s -0.2; 20-60 s
-0.6 to +0.3. Nothing beats 15 s.

**2. The higher levels mostly "gain" by buying less.** Selected lines (gain a buy over today's, 90%):

| level, check | buys | never-grad share | gain a buy | old 48 / fresh 10 | lift a buy, random-skip p |
|---|---|---|---|---|---|
| 85%, 15 s (today) | 4,924 | 16.8% | 0 | 0 / 0 | - |
| **87.5%, 15 s** | 3,720 (76%) | 14.7% | **+1.12 (+0.15 to +2.07)**, 8/10 weeks | +1.59 / **-0.96** | **+1.15, p 0.026** |
| 87.5%, 20-30 s | 2,872-3,354 | 15% | +0.95 to +1.00 | +0.9 to +1.3 / -0.5 to +1.3 | +0.9 to +1.0, p 0.13-0.15 |
| 90%, 15 s | 2,555 (52%) | 13.2% | +0.53 (-0.88 to +1.89) | +0.92 / -1.17 | +0.07, p 0.50 |
| 92.5%, 15 s | 1,465 (30%) | 12.0% | +0.59 (-0.87 to +2.14) | +1.39 / -2.88 | -0.41, p 0.67 |
| 95%, 15 s | 543 (11%) | 10.9% | +0.82 (-1.16 to +2.87) | +2.28 / -5.52 | -0.75, p 0.64 |

- Every higher level shows a gain on the old days, where the rule lost, and a loss on the fresh days, where it
  made money. That is the signature of buying less, not of buying better.
- A higher level does cut the never-graduates (16.8% to 11-15%), but it pays for every coin it still buys: at 90%
  the graduates make +10.6% instead of +14.8%.
- Only 87.5% shows a lift a buy above a random skip in both periods (+1.22 old, +0.80 fresh; `out/lead.md`). The
  coins it skips made -9.7% on the old days (today's mean -2.7) and +1.5% on the fresh (today's +6.4): it does skip
  worse coins. It also pays 1.32 points more on the 3,534 coins both buy. Net: +1.6 a buy while the rule loses,
  -1.0 while it wins.
- With the plain g+300 sale instead of the agent-timed one: 87.5% +1.27 (+0.31 to +2.21), 9 of 10 weeks, lift +1.19
  at p 0.021. Same picture.

**3. The walk-forward fails.** Chosen each week on the weeks before:

| walk-forward | gain a buy (90%) | weeks up | lift, p | kept | old / fresh |
|---|---|---|---|---|---|
| by points a trigger (it picks 95%: buy least) | -0.67 (-2.57 to +1.34) | 3 of 9 | -2.23, p 0.96 | 37% | +0.86 / -6.42 |
| by the excess over a random skip | -2.58 (-4.09 to -1.04) | 3 of 9 | (buys more) | 121% | -1.91 / -5.10 |

Nothing clears BAR.md's bar. The best fixed setting, 87.5% at 15 s, passes lines 1, 2, 4 and 5 in hindsight, and
fails line 3 (p 0.026 against 0.0012) and line 6 (the fresh 10 days are negative).

**4. The registered level test's measure favours buying less** (`out/volume.md`, `out/lead.md`). #347 scores each
level minus 85% in points a trigger, no buy = 0, and calls a WIN when the corrected interval clears 0. A level
that only skips buys at random, on this data:

| today's rule at | random skip keeping | mean gain a trigger | 28-day windows reading a false WIN |
|---|---|---|---|
| -2.7% a buy (the old 48 days) | 80% / 70% / 50% | +0.12 / +0.18 / +0.29 | 15% / 14% / 20% |
| -5.0% a buy (T's logged base line since Oct 17) | 80% / 75% / 70% / 50% | +0.22 / +0.27 / +0.33 / +0.55 | 32% / 32% / 36% / 57% |

The test was built to allow 1.25%. 87.5% keeps ~76% of buys here, so in today's market a "87.5% WINS" would be
mostly volume. It would still be real money saved while the rule loses, but not a better entry, and it would turn
into a cost the day the rule makes money again. (Indicative: the test's own universe and candle replay differ from
this engine, and the windows here overlap.)

### Variants

40 entry settings + 2 walk-forward procedures = 42 (the bar's p < 0.0012). Not variants: the latency and sale
stresses, today's rule at six fill delays, the sale-latency table, the hindsight ceilings.

### Traps checked

- Survivorship: no entry before the scanner's first look; the universe is every trigger, not the bought coins.
- The future in the columns: every decision uses trades up to its scan (minus the look's 1 s lag); g is used only
  to end the curve.
- Universe: the trigger universe, so a rule that buys different coins is scored on the same coins as today's.
- Fills and costs: 2 s fills (4 s stress), failed buys charged, the audited costs, chain-clock pools.
- Selection: the same-share random skip within each day; each period apart.
- `ret` vs `ret_look`: every price here is the simulated look's own fill (the `ret_look` kind); the book's candle
  entry isn't used.

## The next step (the owner decides)

1. **Nothing to change in the bot.** No entry setting clears. Keep 85% and the 15 s look.
2. **Proposal: amend #347's read before it reads** (it closes ~Dec 1; nothing of its window has been read). Beside
   the registered points-a-trigger number, print:
   - the lift a buy (each level's mean a buy minus 85%'s), with a same-share random skip of 85%'s buys within each
     day as its null (2,000 draws);
   - the per-trigger difference split into its volume part ((buys at the level - buys at 85%) x 85%'s mean a buy)
     and the rest.

   A "WINS" would then read as "a better entry" only if the lift also clears (p < 0.025 for two levels). Otherwise
   it reads "buying less of a losing rule". Cost: ~40 lines in `research/entry_level_test.py`, no new data.
   It would go in EXPOSURE_LOG's Amendments table, "before any of its data was read? yes".
3. **If #347 reads "87.5% WINS" anyway**, expect about +2 points a buy while the rule loses at -5% (most of it
   volume) and about -1 a buy in a stretch like Oct 7 - 16. The bigger question stays whether the rule should trade
   at all in a losing market; the level can't fix that.
4. **No live measurement is worth building for latency.** Sale latency matters only past ~4 s; the live path's clocks
   will show in the first live stage's journal (Ideas #348 B1 already covers timing the sale path).

## Blinding and exposure

Every day read is Aug 10 - Oct 16 (`wk_data.LAST_DAY` refuses later days; the fresh pack stops before Oct 17).
QLAB_FINAL_EXAM=1 was set only to unlock the spent Oct 7 - 16 days. The only post-blind number used is T's base line
(-5.0% a buy), logged in EXPOSURE_LOG on Nov 15. Nothing new to log.

## Files

- `BAR.md`: the plan and the bar, committed before any variant ran.
- `wk_data.py`: the universe, the chain-clock pools (one pass, wallets hashed), per-day caches (`cache/`, ignored).
- `wk_sim.py`: the look (a faster, checked copy of `history_backtest.look`), the fill, the sale.
- `wk_costs.py` -> `out/costs.md`: buy latency, the never-graduate split, sale latency, the timing ceiling.
- `wk_grid.py` -> `out/grid.md`, `out/walkforward.md`, `out/decomp.md`, `out/volume.md`.
- `wk_lead.py` -> `out/lead.md`: 87.5% and 90% by period and week, the plain-sale stress, the false-WIN rate at -5%.

To rerun: the data repo's `main` and `fresh-oct07-16` branches, combined with
`research/fresh_data.py combine`; then `QLAB_DATA=<combined> QLAB_HOLDOUT_FROM=2099-12-31 QLAB_FINAL_EXAM=1` and
`wk_data.py`, `wk_costs.py`, `wk_grid.py`, `wk_lead.py` in that order (~10 min on 3 cores, ~4 GB disk of cache).
