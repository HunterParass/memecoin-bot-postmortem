# Where inside the buyback to sell (Nov 8-9, round 6: SALE_TIMING)

## In plain English

- **Verdict: selling a bit earlier costs nothing we can measure, and it buys safety.** On F's own coins, any sale
  from ~250 s up to the agent's last buy is the same within the noise (about +-2 to +-4 points a buy).
- **The key number:** opening the sale window at 282 s instead of 294 s: **+1.5 points a buy [-0.6, +3.7]**
  (114 F graduates, on-chain prices). Not a proven gain; no sign of a loss.
- **The risk today's rule runs:** if pump.fun speeds the agent up once more like Nov 4, ~39% of our sales land
  after the buyback ends (about -1.5 points a buy); twice more, ~93% (about -3.5 a buy, the whole planned edge).
- **Don't go earlier than ~240 s:** selling at 200-220 s leans -2 points a buy.
- **What to do (your decision, it restarts the certification):** best, a rule that counts the agent's money
  instead of the clock: "sell on the agent's buy that leaves 3.1 SOL or less in its vault" (about 5 buys still to
  come). It can't be broken by a speed-up. Cheapest, no new code: set the window to 282-294 s.
- Either way, apply it with the other held changes at one midnight (research/TEST_CALENDAR_OCT26.md), not alone.

## 1. What changed, and where the sale sits now (VERIFIED, research/LAUNCHPADS_NOV06.md)

- The bot sells on the buyback agent's first buy at or after g+294 s, by g+306 s at the latest (Ideas #263; config
  `boost_agent_from_s` 294, `boost_agent_deadline_s` 306). It sees the buy as a drop in the mint's supply between
  two 2 s pool reads; the sale lands ~2 s later.
- Before Nov 4 the agent bought every ~11.9 s, last at a median ~339 s (331-356). Since Nov 4 ~11.3 s and ~327 s
  (317-338); ~330 s on Nov 9 (REPORTED by the coordinator). Same 17.584505 SOL, ~29 buys, same signer.
- On F's coins today's rule sold on the agent's 4th- or 5th-from-last buy (97 of 112; section 3). With the faster
  agent the same clock rule sells on the 3rd- or 4th-from-last: the margin to the last buy went from ~34 s (median)
  to ~21 s.
- Copycats: 14% of their sale SOL now lands at 240-294 s (1-5% before Oct 17; research/BOOST_CROWDING_NOV06.md).
  Counts only. What that does to the price is a blinded question and is not asked here.

## 2. Fixed sale times on F's own book (VERIFIED: research/shadow_oct16.csv, 1,340 rule buys, 1,132 graduates)

The shadow book recorded the plain 300 s sale and the same trade sold at 180, 240 and 360 s. Paired differences,
after costs, 90% bootstrap intervals over coins (`python research/sale_timing_study.py fixed`):

| sale | vs 300 s, points a graduate | median | points a buy (84.5% graduate) |
|---|---|---|---|
| 180 s | -2.12 [-4.99, +0.44] | -0.50 | -1.79 [-4.21, +0.37] |
| 240 s | -0.86 [-3.13, +1.00] | -0.40 | -0.73 [-2.64, +0.84] |
| 360 s (after the agent's last buy) | **-4.45 [-6.39, -2.48]** | -0.45 | **-3.76 [-5.40, -2.10]** |

(The 300 s sale itself: +14.56% a graduate [+10.08, +19.23], median +7.13.)

A minute early costs about a point (inside the noise). About 20 s after the agent's last buy costs ~4.5 points a
graduate, and that interval excludes 0: this is the price of missing the buyback, used in section 4.

## 3. On-chain: selling on the agent's k-th-from-last buy (VERIFIED: public RPC, F coins only)

A random 116 of F's 1,132 rule-bought graduates (seed 1; 114 usable). For each: the boost vault's history and the
transactions of the agent's last 13 buys, which give the pool's exact price just before and after each buy and
the SOL left in the vault. Checked in the data: the pool's virtual SOL solves to 17.2-17.6 (17.585 assumed); an
agent buy lifts the price a median 1.39% (5-95%: 0.72-3.72); 29 buys a coin (26-34), ~11-12 s apart, last at a
median 342 s. Points of the stake against today's rule, 90% intervals, plain sale (no hybrid):

| sell on the agent's... | ~time on F | points a graduate | points a buy |
|---|---|---|---|
| last buy (k=1) | 342 s | +4.92 [-1.22, +11.02] | +4.16 [-1.03, +9.31] |
| k=2 | 330 s | +2.77 [-3.48, +9.25] | +2.34 [-2.94, +7.82] |
| k=3 | 318 s | +2.15 [-3.13, +7.56] | +1.82 [-2.64, +6.38] |
| k=4 | 306 s | -1.14 [-4.95, +2.10] | -0.96 [-4.18, +1.78] |
| k=5 | 294 s | +1.14 [-0.75, +3.09] | +0.97 [-0.63, +2.61] |
| k=6 | 282 s | +1.07 [-0.91, +3.16] | +0.91 [-0.77, +2.67] |
| k=7 | 270 s | +0.64 [-2.54, +3.96] | +0.54 [-2.15, +3.35] |
| k=8 | 256 s | +1.18 [-2.53, +5.21] | +1.00 [-2.14, +4.40] |
| k=9 | 244 s | +2.56 [-1.83, +7.20] | +2.16 [-1.55, +6.09] |
| k=10 | 232 s | -1.07 [-6.05, +4.03] | -0.90 [-5.11, +3.41] |
| k=11 | 220 s | -2.29 [-7.33, +2.89] | -1.93 [-6.19, +2.44] |

- **Every interval spans 0.** The path is flat: the pre-buy price drifts a median +0.09% a buy over 200-320 s.
  Later looks a little better on the mean (jackpots keep running), but k=1-3 are where a speed-up bites.
- **Under the hybrid** (51 of 113 coins held past 30 s; the others count 0): k=5 +0.23 a buy [-0.98, +1.35], k=6
  +0.78 [-0.43, +2.08], k=8 +0.64 [-1.73, +3.28]. Same picture.
- **Fixed times** (the 12 s cycle's mean price at T), a buy: 200 s -2.10 [-6.95, +2.87]; 220 s -1.97; 240 s -0.24
  [-3.84, +3.55]; 260 s +0.76; 280 s +0.08 [-2.03, +2.22]; 300 s -0.05 [-0.81, +0.61]. Agrees with section 2.
- **Today's rule with its window moved** (first agent buy at or after S, deadline S+12; config only), a buy:
  from 246 s +0.10 [-3.15, +3.57]; 258 s +0.64 [-2.42, +3.76]; 270 s -0.19 [-2.47, +2.10]; **282 s +1.50 [-0.64,
  +3.74]**; 306 s +1.35 [-1.36, +4.04].
- **By the vault's SOL left** (what the bot can read live), a buy: <= 2.5 SOL +0.90 [-2.01, +3.46] (picks k=3-5 on
  110 of 114); **<= 3.1 SOL +0.30 [-1.14, +1.71]** (k=4-6 on 108); <= 3.7 SOL +1.47 [-0.13, +3.15] (k=5-7 on 108).
- The share of an agent buy's lift our sale keeps doesn't matter for the comparison (k=4: -1.11 to -1.16 across
  0 to 100%): every rule here sells on an agent buy.

## 4. If pump.fun speeds the agent up again (F's 114 schedules, gaps rescaled; buy times only)

| median last buy | today's sale lands after the end | today's median margin | 4th-from-last buy's margin |
|---|---|---|---|
| 340 s (F) | 1% | 34 s | 33 s |
| 327 s (since Nov 4) | 1% | 21 s | 31 s |
| 308 s (one more step) | **39%** | 8 s | 30 s |
| 293 s (two more steps) | **93%** | -15 s | 28 s |

- A sale after the end costs about 4.45 points a graduate (section 2's 360 s line; a sale only a few seconds late
  probably costs less, a later one more). So one more step is roughly 0.39 x 4.45 x 0.845 = **-1.5 points a buy**,
  two steps roughly **-3.5**: the whole planned +3%.
- A rule that counts buys or vault SOL keeps the same margin whatever the pace (last column).
- The buyback monitor's fixed 312 s line (built Nov 6) warns after 5 of 20 coins end early. It warns; it doesn't
  move the sale. A step takes hours to days to notice; ~60 rule buys a day are exposed meanwhile.

## 5. The rule to propose (the owner's decision: it changes the certification's fingerprint)

1. **Preferred: sell by the vault.** "From 240 s, sell on the agent's buy that leaves 3.1 SOL or less in the boost
   vault (about 5 buys to come); 306 s stays as the last resort." On F that is where today's rule already sold,
   so nothing measured changes (+0.30 a buy [-1.14, +1.71]), and a speed-up can't push the sale past the end.
   Build: add the vault's address (`buyback_watch.boost_vault(pool)`) to the one `getMultipleAccounts` the pool
   watcher already makes (memebot/data/pool_price.py, `prices`), keep the amount on the position, and one more
   condition in memebot/portfolio/exits.py next to the agent-buy check. No extra requests. Not built: it needs a
   yes first.
2. **Cheapest: move the window.** `boost_agent_from_s` 282, `boost_agent_deadline_s` 294, `boost_sell_after_s`
   288. On F +1.5 a buy [-0.6, +3.7]; margin to the last buy today ~40 s instead of ~21 s. Still a clock rule: it
   survives one more step, not three.
3. **Do nothing** is defensible only while the last buy stays above ~320 s and someone watches the 312 s line.

Any of these starts a new certification test number. Hold it and apply it with the other pending verdicts at one
UTC midnight.

## 6. Method, limits, blinding

- Script: research/sale_timing_study.py (`download`, `analyze`, `fixed`, `risk`); tests:
  tests/test_sale_timing_study.py (9); tables: research/sale_timing_f.json. ~15 public-RPC requests a coin at 0.3
  a second; the raw download (data/sale_timing/, not in git) re-creates with `download --n 120`.
- Limits. F is in-sample for the 300 s sale, so "today's rule" has a small home advantage. 114 coins: one coin's
  sale price carries ~15-30 points of noise, so differences under ~2 points a buy can't be seen. Prices are the
  pool's at each agent buy, not 1-second tapes (those aren't on this machine); fixed times use the sawtooth
  between buys. Entry price: the recorded fill where F has it, else F's median 0.893x (only scales the points).
  The cost of a late sale is the 360 s line, a stand-in. F's price paths had the slower agent; whether the faster
  one or the copycats' earlier sales changed the path is blinded and can only come from the registered tests.
- **Blinding: no exposure.** Every price is from coins triggered and graduated before Oct 17 (all 1,132 of F's
  graduates; the script refuses later ones). After Oct 17 only the agent's timings from the Nov 6 docs were used.
