# late-curve: stressing and improving the round's first candidate (quant round, Nov 15)

Lane: strat-pool's candidate (buy the end of the curve, sell into the pool's spike), made as real and as strong as
honest work allows. Discovery only (29 days, Aug 10 - Sep 13 2026), all through `qlab`. Every choice was made on
**Aug 10-30** (20 days) and checked on **Aug 31 - Sep 13** (9 days).

**Variants tried and counted: 136 here** (65 around the trade-stream rule, 2 more entry levels scored after that
choice was frozen, 69 around the 5-s look). The report lines use `tried` = **204**: these 136, strat-pool's 67 (the
rule was chosen among them) and the auditor's 1.

## The answer in one paragraph

- **strat-pool's candidate as scored is fragile.** It makes +3.90% on discovery but only **+0.62% on the check
  weeks**, and two fill stresses kill it: paying the highest price of the buy's 2 s (-1.71%) and selling at the
  worst price of the sale's 2 s (-0.71%). Its buys land on coins that dumped right after touching 99%.
- **The same rule on the bot's own 5-s scanner clock (the auditor's version) is much sturdier.** +7.71% a trade,
  +9.84% on the check weeks, positive on every phase of the 5-s grid, every latency to 8 s, every size to 1 SOL and
  every single fill stress. Only all the worst cases at once (3 s late, the dearest buy and the cheapest sale)
  bring it to zero (+0.48%).
- **One improvement held on the check weeks: a higher entry level.** 99.7% instead of 99% makes +10.54% (check
  weeks +12.52%), and it also held in the trade-stream rule. Tape filters, take-profit ladders, other stops and an
  earlier agent sale did not hold or did not help.
- **The price of it is volume:** 21 trades a day at 99%, 12 a day at 99.7% (strat-pool's: 59). The bot's 2 slots
  cost nothing (1 buy of 601 skipped).

## The finalists (finalists.py)

Both are one mechanism (the second's coins are a subset of the first's), not two bets.

    BASELINE today's rule (eligible): 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
    strat-pool's finalist 1 rebuilt (trade stream, 99%): 1724 trades on 29 days, mean +3.90% (90% +1.55 to +6.41), median +0.91%, without the top 1% +2.39%, weeks up 4/5, +67.2 stakes; P(mean<=0) 0.002 vs 0.0002 for 204 tries -> not yet
    look5-99.7 stop20 tp1.7 day: 354 trades on 29 days, mean +10.54% (90% +7.45 to +13.96), median +15.97%, without the top 1% +9.04%, weeks up 5/5, +37.3 stakes; P(mean<=0) 0.000 vs 0.0002 for 204 tries -> CANDIDATE
    look5-99 stop20 tp1.7 day: 601 trades on 29 days, mean +7.71% (90% +5.02 to +10.74), median +12.33%, without the top 1% +6.27%, weeks up 5/5, +46.3 stakes; P(mean<=0) 0.000 vs 0.0002 for 204 tries -> CANDIDATE

| | trades | Aug 10-30 | Aug 31 - Sep 13 | 3 s latency (all / check weeks) | all 5 grid phases pooled (all / check weeks) | conservative |
|---|---|---|---|---|---|---|
| strat-pool's finalist 1 (rebuilt) | 1724 | +4.81% | +0.62% | +3.45% / +0.60% | n/a | n/a |
| `look5-99 stop20 tp1.7 day` | 601 | +7.06% | +9.84% | +6.63% / +9.89% | +7.08% / +7.43% | +6.73% |
| `look5-99.7 stop20 tp1.7 day` | 354 | +9.87% | +12.52% | +9.65% / +11.15% | +10.23% / +8.79% | +8.92% |

"Conservative": the 5 graduated buys with no pool price in the data count as -100%, and every buy that found the
curve complete pays a failed transaction's fee.

**The rule** (both; `x` = 99% or 99.7%):
1. **Watch** every coin the scanner sees (60%+, standard curve, creator fee <= 1%, under 12 h old), from its first
   look to 2 h after its trigger.
2. **Buy** 0.07 SOL at the first 5-s look whose last visible curve trade (1 s or more before the look) is at `x` to
   101% of the graduation price, on a curve not yet complete. The fill is the curve's price 2 s after the look. If
   the curve completed by then there is no buy and no second try. No buys 00-05 UTC.
3. **On the curve:** sell 2 s after any trade 20% under the fill; else the 2 h curve stop.
4. **In the pool:** sell 2 s after the first swap at 1.7x the fill; else 2 s after the buyback agent's first buy
   from g+294 s (g+306 s at the latest).

**Read these numbers with care:**
- The finalists use grid phase 0 (looks at :00, :05...), as the auditor's did, so the lines reconcile. Phase 0
  was the luckiest phase on the check weeks (99%: +9.84% against +7.43% pooled). The pooled column is the fairer
  number.
- 354 and 601 trades on 29 days are small samples. The check weeks hold 89 and 139 trades.
- strat-pool's reported +4.01% included 3 trades (+64% to +72% each) on coins whose pool data starts minutes late:
  the agent sale couldn't be priced, so only a later take-profit was. Left out here, the rule reads +3.90%.

## 1. The stress: which stresses kill what

`stress.py`; the full tables are below (the 5-s look at 99%) and in `out/stress_*.md` (the others).

| stress | strat-pool's (stream 99%) | 5-s look 99% | 5-s look 99.7% |
|---|---|---|---|
| as scored | +3.90% | +7.71% | +10.54% |
| check weeks (Aug 31 - Sep 13) | **+0.62%** | +9.84% | +12.52% |
| latency 1 s | +4.24% | +7.73% | +11.39% |
| latency 3 s | +3.45% | +6.63% | +9.65% |
| latency 5 s | +3.12% | +8.06% | +9.10% |
| latency 8 s | +1.89% (P 0.15) | +8.79% | +8.56% |
| buy at the highest curve price of its 2 s | **-1.71%: killed** | +5.72% | +8.87% |
| sale at the swap after the crossing | +5.14% | +8.65% | +11.64% |
| sale at the first swap after crossing + 2 s | +3.80% | +7.51% | +10.26% |
| sale at the worst price of the next 2 s | **-0.71%: killed** | +3.98% | +6.85% |
| 3 s + the dearest buy + the worst sale | **-6.98%: killed** | **+0.48%: killed** | +4.01% (P 0.03) |
| size 0.2 SOL | +3.80% | +7.60% | +10.42% |
| size 0.5 SOL | +3.17% | +6.94% | +9.74% |
| size 1.0 SOL | +2.04% (P 0.08) | +5.78% | +8.54% |
| size 0.5 SOL + 3 s + the worst sale | **-2.42%: killed** | +1.62% (P 0.21) | +4.57% |
| without the top 1% | +2.39% | +6.27% | +9.04% |
| top 5 trades removed | +3.21% | +6.43% | +8.54% |
| top 5% of trades removed | **-1.16%** | +2.91% | +5.82% |
| best 3 days removed | +1.90% | +5.87% | +8.29% |
| worst week | -1.43% (Aug 31) | +3.05% (Aug 24) | +8.34% (Aug 24) |
| weeks up | 4/5 | 5/5 | 5/5 |
| at all hours | +3.63% | +7.23% | +9.28% |
| 2 positions at most | +3.92% | +7.68% | +10.54% |
| other grid phases (1-4 s later) | n/a | +6.12% to +7.85% | +8.97% to +11.13% |
| a look every 2 / 3 / 10 s | n/a | +6.60 / +7.54 / +9.07% | +12.04 / +11.33 / +9.82% |

In plain words:
- **Mayhem / non-standard curves** are already out of every line: the universe is the scanner's (standard curve,
  creator fee <= 1%). They are 34% of the trigger coins that reach 85% on the standard price scale, and only 6% of
  them graduate (84% of the standard ones do). They must stay out.
- **Latency** doesn't kill any version up to 5 s. A slower buy mostly means fewer buys (the curve completes first).
- **The fill is what kills the trade-stream rule.** Its buy is decided at a trade at 99%+ and filled 2 s later at a
  median 0.974 of the graduation price (a tenth of the fills are under 0.884): the money comes from coins that fell
  in those 2 s. If the buy pays the dearest price of the window instead, the edge is gone (-1.71%). Halfway between
  gives +1.07% (`out/buyfill.md`). The 5-s look doesn't lean on this: it fills at a median 0.993 and paying the
  dearest price costs it 2 points (+5.72%).
- **The worst swap price in the 2 s after a sale's trigger** is a harsh test (the lowest of the dozens of swaps in a
  spike). It kills the stream rule and leaves the look at +4.0%. The average price of those 2 s gives +4.16% for the
  stream rule and +7.65% for the look, about the same as scored.
- **Size:** each 0.1 SOL costs about 0.2 points of own impact. But this close to completion a bigger buy finishes
  the curve itself: at 0.5 SOL on 59% of the look's fills at 99% (71% at 99.7%). The data can't replay that (the
  bot would be the graduating buy). So the size numbers above 0.07 SOL are a guide only.
- **Our own 0.07 SOL** would complete the curve on 19% of the look's fills at 99% and 40% at 99.7%. Those fills make
  less than the others (+4.6% and +5.2%), so the result doesn't lean on them: without them the look makes +8.43% at
  99% and +14.14% at 99.7%. For scale, any graduate bought at exactly the graduation price at its completion makes
  +2.04% with the same pool exits (`out/generic_grad.txt`).
- **Hours:** no hour block is negative for the look (06-11 +7.6%, 12-17 +6.8%, 18-23 +8.7%, the skipped 00-05
  +5.8%). Single hours swing from -10% to +30% on 13 to 47 trades each: noise. The stream rule's 18-23 block lost
  4.5% on the check weeks.
- **Weeks:** the look at 99%: +10.2, +9.6, +3.1, +9.9, +9.8. At 99.7%: +10.9, +11.0, +8.3, +14.4, +9.8.

### Why the look is better (`mech_poll.py`)

The look buys 600 of the stream rule's 1,724 coins. Those 600 make +7.0% under the stream rule too. The other
1,124 make +2.3%: they fill at a median 0.955 and graduate a median 5 s later. The look is a confirmation: it buys
a coin that is still at 99%+ when the look comes, and skips the ones that were knocked down. The higher entry level
does the same job from another side, which is why it helps both clocks.

## 2. The improvements: what was tried, what held

Choosing score, fixed before each search ran: the average of the mean and the mean without the top 1%, at 2 s and at
3 s latency, on Aug 10-30. Around the look, each variant is scored on all 5 grid phases pooled. Full tables:
`out/choose.md` (65 around the stream rule) and `out/poll_choose.md` (69 around the look), copied below.

| family | on Aug 10-30 | on the check weeks | verdict |
|---|---|---|---|
| **entry level** 97 / 98 / 98.5 / 99 / 99.5 / 99.7% | better at every step up, in both clocks (look: +4.2, +5.4, +6.0, +7.0, +10.1, +10.7%) | look, pooled: 99% +7.43%, 99.5% +8.16%, 99.7% +8.79% (3 s: +6.92, +8.06, +7.90). Stream: +0.62, +4.19, +4.58% | **held, in 4 of 4 tests** |
| curve stops: none, 10/15/30%; a time stop at 30/60/120/300 s | none beats the 20% stop (30% and none are within 0.1) | not checked | no gain |
| take-profit 1.3 / 1.4 / 1.5 / 2.0 / 2.5, none | stream: 1.7 best. Look: 2.0 a little better (+7.85 against +6.96%) | look tp 2.0: +7.35% against +7.43% | didn't hold |
| ladders (8: half 1.4 / half 1.8, half 1.5 / half 2.0, thirds...) | none beats the single 1.7 in the stream; half 1.5 / half 2.0 +0.4 in the look | not checked (under the bar) | no gain |
| selling to the agent sooner (g+60 ... g+270) | worse the sooner (look: +4.1% at g+60, +6.9% at g+270) | not checked | no gain |
| a pool stop at 0.6 / 0.7 / 0.8x | worse | not checked | no gain |
| filter: no sell in the last 5 s (filter-tape's) | the wrong way here: +0.9% (stream), +2.2% (look); a sell in the last 5 s is the good side | not checked | doesn't carry over |
| filter: a busy tape (4+/8+ trades in 5 s, 20/40/80+ in 60 s, 20+ SOL of buys) | the best scores (look, 80+ trades: +13.9%) | stream 8+ trades: **-1.88%** against +0.62%. Look 80+ trades: +6.01% against +7.43% | **failed** |
| filter: 85% to the buy in 15 s or less | +6.6% (stream), +13.3% (look) | stream +0.20% against +0.62%; look +10.27% against +7.43% (53 trades a phase) | mixed: failed in one clock, held in the other, on few trades |
| filter: buy share in the last 60 s | no clear side | not checked | nothing |
| combinations (18) | up to +22% on 89 trades a phase | 99.7% + fast climb +8.96%, + 80 trades +9.34%, + tp 2.0 +9.90%, against 99.7% alone +8.79%, on 25 to 90 trades a phase | no gain worth the sample |
| the look's clock: every 2 / 3 / 10 s; seeing 0 / 2 / 3 s back | 10 s a little better, 2 s a little worse | kept as stresses (above) | the 5-s clock isn't special |
| night too; 1 or 2 positions | about the same | kept as stresses | nothing |

Two entry levels above 99.7% were scored after the stream choice was frozen (counted, not selectable): 99.8% +8.47%
and 99.9% +10.03% in the stream rule, check weeks +6.34% and +10.66%. The trend continues, but at 99.9% the bot's own
buy would complete the curve on 36% of fills, so the finalists stop at 99.7%.

How sure is the entry-level gain? In the stream rule, 99.7% minus 99% is +3.26 points a trade (90% +1.61 to +4.97)
on discovery and +3.96 (90% +0.43 to +7.00) on the check weeks (`out/mech.txt`). In the look it is +3.7 points
on Aug 10-30 and +1.4 points pooled on the check weeks: the direction held, the size there is inside the noise.

## 3. Capacity

| | trades a day (min - max) | held, median | most open at once | the 2-position limit skips | 1 position |
|---|---|---|---|---|---|
| strat-pool's (stream 99%) | 59 (24 - 81) | 302 s | 4 | 44 of 1,724 (2.6%): +3.92% | +4.92% on 1,386 |
| 5-s look 99% | 21 (5 - 35) | 307 s | 3 | 1 of 601: +7.68% | +8.12% on 542 |
| 5-s look 99.7% | 12 (4 - 27) | 309 s | 2 | 0 of 354: +10.54% | +9.68% on 334 |

At 0.07 SOL and 12 to 21 trades a day, +8% a trade is about 0.07 to 0.12 SOL a day. Size is what would make it
matter, and size is the part this data can't test (see above).

## Caveats (please read before believing it)

- **One mechanism, five weeks.** Everything here is the same trade: a coin sitting at 99%+ on a complete-any-second
  curve, then the pool's spike while the buyback agent buys. Five weeks up of five is still five weeks.
- **pump.fun has changed since the data** (it ends Oct 8): since the Oct 7-8 release the curve's finisher can buy
  straight into the pool's opening, and since Nov 4 the agent buys every 11 s and ends about 20 s sooner
  (`research/PUMP_CHANGES_NOV15.md`). Both touch this trade directly.
- **The fills are the open question.** Curve times in the data are whole seconds, so "2 s after the look" is 1 to 3
  real seconds. The rule holds at 3 s and 5 s, but nobody has checked that a real buy lands at the curve's price
  this close to completion, where other bots race to finish the curve.
- **175 to 360 buys find the curve complete** (a third of the decisions). Live those are failed transactions; the
  conservative line charges their fee.
- **The agent is found by its rhythm** (strat-pool's rule), not by its signer as live. A coin whose agent isn't
  found sells at g+306 s.

## Files

- `lc.py`: the simulator (the entry by trade stream or by look, features, fills and their stresses, the ladder,
  sizes). `data.py`: discovery, loaded once. `check_base.py`: lc's defaults are strat-pool's finalist 1, trade for
  trade (1,724 shared trades identical; its 3 extra are the late-pool-data ones).
- `stress.py`: the stress tables (`out/stress_*.md`). `buyfill.py`, `owncomplete.py`, `generic_grad.py`, `mayhem.py`.
- `search.py` + `stage2.py`: the 65 variants around the stream rule. `search_poll.py` + `stage2_poll.py`: the 69
  around the look. `explore.py`: features in buckets on Aug 10-30. `mech.py`, `mech_poll.py`: the mechanism.
- `finalists.py`: the two finalists and the reference. `score_finalists.py`: their lines, and a fresh build of two
  days from qlab that gives the same trades as the cache.

## Appendix A: the full stress table of the 5-s look at 99% (the centre)


| stress | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 | 90% interval | P(mean<=0) |
|---|---|---|---|---|---|---|---|---|
| as scored (2 s, last swap, 0.07 SOL) | 601 | +7.71 | +6.27 | +12.33 | +7.06 | +9.84 | +5.02 to +10.74 | 0.000 |
| CONSERVATIVE: 5 unpriced buys at -100%, 360 failed buys' fees charged | 606 | +6.73 | +5.30 | +11.53 | +6.06 | +8.96 | +3.80 to +9.92 | 0.001 |
| without the 112 fills our own 0.07 SOL would complete the curve on | 489 | +8.43 | +7.07 | +11.60 | +7.84 | +10.47 | +5.41 to +11.68 | 0.000 |
| the looks 1 s later (grid phase 1) | 596 | +7.85 | +6.08 | +11.54 | +8.43 | +6.18 | +3.88 to +12.14 | 0.001 |
| the looks 2 s later (grid phase 2) | 622 | +7.47 | +5.59 | +8.56 | +7.67 | +6.87 | +3.59 to +11.42 | 0.001 |
| the looks 3 s later (grid phase 3) | 626 | +6.32 | +4.84 | +7.75 | +5.52 | +8.75 | +3.05 to +9.45 | 0.001 |
| the looks 4 s later (grid phase 4) | 624 | +6.12 | +4.64 | +10.03 | +6.23 | +5.79 | +3.18 to +9.12 | 0.001 |
| all 5 phases pooled | 3069 | +7.08 | +5.43 | +10.49 | +6.96 | +7.43 | +4.14 to +10.14 | 0.000 |
| a look every 2 s | 840 | +6.60 | +4.94 | +8.09 | +6.84 | +5.85 | +3.20 to +10.19 | 0.001 |
| a look every 3 s | 733 | +7.54 | +5.84 | +10.45 | +6.53 | +10.75 | +4.02 to +11.13 | 0.000 |
| a look every 10 s | 444 | +9.07 | +7.58 | +12.45 | +8.94 | +9.51 | +5.65 to +12.59 | 0.000 |
| the look sees trades up to 0 s ago | 667 | +8.42 | +6.55 | +11.64 | +9.16 | +6.29 | +5.10 to +11.96 | 0.000 |
| the look sees trades up to 2 s ago | 563 | +5.76 | +4.44 | +8.51 | +6.36 | +3.86 | +3.03 to +8.53 | 0.001 |
| the look sees trades up to 3 s ago | 532 | +6.05 | +4.65 | +7.20 | +6.00 | +6.23 | +2.55 to +9.57 | 0.001 |
| no clock: decide at the trade's own second (strat-pool's) | 1724 | +3.90 | +2.39 | +0.91 | +4.81 | +0.62 | +1.55 to +6.41 | 0.002 |
| latency 1 s (buy and sales) | 669 | +7.73 | +6.53 | +12.33 | +7.37 | +8.89 | +4.88 to +10.66 | 0.000 |
| latency 3 s (buy and sales) | 547 | +6.63 | +5.07 | +10.33 | +5.65 | +9.89 | +3.00 to +10.50 | 0.003 |
| latency 5 s (buy and sales) | 470 | +8.06 | +6.51 | +12.67 | +6.77 | +12.35 | +4.18 to +12.10 | 0.001 |
| latency 8 s (buy and sales) | 402 | +8.79 | +7.05 | +11.20 | +7.55 | +12.68 | +4.92 to +12.84 | 0.000 |
| latency 3 s on the buy only | 547 | +6.80 | +5.44 | +11.48 | +5.78 | +10.17 | +3.16 to +10.66 | 0.002 |
| latency 3 s on the sales only | 601 | +7.71 | +6.06 | +10.68 | +7.11 | +9.68 | +5.08 to +10.67 | 0.000 |
| latency 5 s on the buy only | 470 | +8.09 | +6.80 | +13.72 | +7.17 | +11.15 | +4.42 to +11.92 | 0.001 |
| latency 5 s on the sales only | 601 | +7.97 | +6.15 | +11.23 | +7.23 | +10.43 | +5.31 to +10.91 | 0.000 |
| buy at the highest curve price in its 2 s | 601 | +5.72 | +4.33 | +7.94 | +4.93 | +8.35 | +2.72 to +8.95 | 0.001 |
| sales: the swap after the trigger | 601 | +8.65 | +7.19 | +11.85 | +8.00 | +10.82 | +5.85 to +11.75 | 0.000 |
| sales: the first swap after trigger + 2 s | 601 | +7.51 | +6.03 | +10.88 | +6.87 | +9.64 | +4.82 to +10.58 | 0.000 |
| sales: the average price of the next 2 s | 601 | +7.65 | +6.37 | +11.40 | +6.99 | +9.85 | +4.92 to +10.60 | 0.000 |
| sales: the lowest small sale (<1 SOL) in the next 2 s | 601 | +5.45 | +4.18 | +11.64 | +4.88 | +7.38 | +2.84 to +8.35 | 0.001 |
| sales: the worst price in the next 2 s | 601 | +3.98 | +3.18 | +10.12 | +3.24 | +6.46 | +1.49 to +6.60 | 0.004 |
| 3 s + sales at the average of the next 3 s | 547 | +6.60 | +5.27 | +11.22 | +5.57 | +9.98 | +2.96 to +10.38 | 0.003 |
| take-profit triggered by swaps of 0.1 SOL+ only | 601 | +7.79 | +6.36 | +12.33 | +7.23 | +9.65 | +5.03 to +10.83 | 0.000 |
| 3 s + worst buy + worst sale | 547 | +0.48 | -0.25 | +5.26 | -0.94 | +5.18 | -2.88 to +3.94 | 0.402 |
| size 0.2 SOL (own impact, both sides) | 601 | +7.60 | +6.17 | +12.22 | +6.96 | +9.72 | +4.92 to +10.62 | 0.000 |
| size 0.5 SOL (own impact, both sides) | 601 | +6.94 | +5.53 | +11.57 | +6.30 | +9.06 | +4.29 to +9.94 | 0.000 |
| size 1.0 SOL (own impact, both sides) | 601 | +5.78 | +4.39 | +10.41 | +5.14 | +7.89 | +3.16 to +8.74 | 0.001 |
| size 0.5 SOL + 3 s + worst sale | 547 | +1.62 | +0.91 | +7.37 | +0.43 | +5.55 | -1.67 to +5.12 | 0.205 |
| at all hours (night too) | 807 | +7.23 | +5.82 | +11.64 | +6.75 | +8.62 | +4.44 to +10.34 | 0.000 |
| 2 positions at most | 600 | +7.68 | +6.25 | +12.22 | +7.03 | +9.84 | +5.01 to +10.72 | 0.000 |
| 1 position at most | 542 | +8.12 | +6.71 | +12.78 | +7.46 | +10.25 | +5.36 to +11.24 | 0.000 |
| top 5 trades removed | 596 | +6.43 | +5.66 | +11.62 | +5.66 | +8.98 | +3.67 to +9.31 | 0.000 |
| top 5% of trades removed | 571 | +2.91 | +2.25 | +7.55 | +1.56 | +7.26 | +0.21 to +5.64 | 0.038 |
| best day removed (2026-08-12) | 576 | +7.07 | +5.73 | +11.44 | +6.19 | +9.84 | +4.27 to +9.99 | 0.000 |
| best 3 days removed | 518 | +5.87 | +4.36 | +7.62 | +4.41 | +9.84 | +3.17 to +8.73 | 0.000 |

By week (trigger week, Monday):

| week | trades | mean % | w/o top 1% | median |
|---|---|---|---|---|
| 2026-08-10 | 108 | +10.23 | +9.51 | +20.69 |
| 2026-08-17 | 165 | +9.60 | +7.72 | +15.41 |
| 2026-08-24 | 189 | +3.05 | +2.56 | +3.65 |
| 2026-08-31 | 81 | +9.89 | +9.89 | +14.45 |
| 2026-09-07 | 58 | +9.76 | +9.76 | +8.07 |

By hour of the buy (UTC):

| hour | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 |
|---|---|---|---|---|---|---|
| 00 | 26 | +2.01 | +2.01 | +9.88 | +2.93 | +0.28 |
| 01 | 30 | -9.96 | -9.96 | -23.19 | -7.47 | -18.13 |
| 02 | 23 | +19.52 | +19.52 | +26.63 | +14.66 | +27.10 |
| 03 | 42 | +11.15 | +11.15 | +33.29 | +13.54 | +8.27 |
| 04 | 43 | +10.22 | +10.22 | +11.97 | +6.62 | +17.69 |
| 05 | 42 | +2.16 | +2.16 | +2.78 | +6.36 | -18.87 |
| 06 | 37 | +15.15 | +15.15 | +27.78 | +15.71 | +13.10 |
| 07 | 30 | +8.21 | +8.21 | +7.26 | +9.96 | +5.19 |
| 08 | 28 | -2.59 | -2.59 | +3.01 | -4.32 | -0.60 |
| 09 | 13 | +30.15 | +30.15 | +57.84 | +28.64 | +38.47 |
| 10 | 27 | +3.87 | +3.87 | +13.76 | -2.50 | +31.89 |
| 11 | 24 | -0.96 | -0.96 | -14.69 | -3.64 | +9.22 |
| 12 | 40 | +1.11 | +1.11 | +3.06 | +1.51 | +0.18 |
| 13 | 32 | +13.70 | +13.70 | +18.12 | +1.94 | +43.75 |
| 14 | 36 | +3.68 | +3.68 | +8.39 | +9.36 | -24.73 |
| 15 | 35 | +11.45 | +11.45 | +21.50 | +8.48 | +25.79 |
| 16 | 46 | +4.71 | +4.71 | +11.94 | +1.99 | +12.42 |
| 17 | 33 | +8.20 | +8.20 | +7.35 | +7.55 | +11.86 |
| 18 | 45 | -0.43 | -0.43 | +7.68 | -0.46 | -0.32 |
| 19 | 35 | +7.22 | +7.22 | +6.06 | +8.37 | +1.67 |
| 20 | 47 | +13.42 | +13.42 | +19.28 | +14.46 | +9.07 |
| 21 | 31 | +9.36 | +9.36 | +19.25 | +12.68 | -2.01 |
| 22 | 30 | +8.68 | +8.68 | +16.00 | +6.56 | +13.63 |
| 23 | 32 | +15.79 | +15.79 | +35.60 | +13.66 | +30.76 |
| **06-11** | 159 | +7.59 | +5.63 | +8.20 | +6.70 | +9.92 |
| **12-17** | 222 | +6.77 | +5.77 | +10.26 | +5.19 | +12.21 |
| **18-23** | 220 | +8.73 | +7.73 | +16.00 | +9.15 | +7.11 |
| **00-05** | 206 | +5.83 | +4.52 | +11.10 | +5.74 | +6.03 |

How trades end:

| end | share | mean % |
|---|---|---|
| agent | 62.2% | -10.0 |
| tp | 27.0% | +67.6 |
| drop (never graduated) | 5.2% | -61.1 |
| drop | 4.5% | -24.4 |
| 2h (never graduated) | 1.2% | -3.5 |

Capacity: 21 trades a day (min 5, median 21, max 35); held a median 307 s (p90 389 s); at most 3 open at once; the 2-position limit skips 1 of 601 buys (0.2%).

Unpriced: 5 buys (graduated with no pool price in the data) are left out of the score; 360 more decisions found the curve complete by the fill (no buy; a failed transaction's fee live). Our own buy would complete the curve on 112 of 601 fills at 0.07 SOL (18.6%; those make +4.56%) and on 353 (58.7%) at 0.5 SOL.

Fill price / graduation price: median 0.993, p10 0.941, p90 1.000.

## Appendix B: the full stress table of the 5-s look at 99.7%


| stress | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 | 90% interval | P(mean<=0) |
|---|---|---|---|---|---|---|---|---|
| as scored (2 s, last swap, 0.07 SOL) | 354 | +10.54 | +9.04 | +15.97 | +9.87 | +12.52 | +7.45 to +13.96 | 0.000 |
| CONSERVATIVE: 5 unpriced buys at -100%, 175 failed buys' fees charged | 359 | +8.92 | +7.43 | +15.58 | +8.17 | +11.19 | +5.40 to +12.66 | 0.000 |
| without the 143 fills our own 0.07 SOL would complete the curve on | 211 | +14.14 | +12.11 | +18.61 | +14.48 | +13.02 | +9.88 to +18.68 | 0.000 |
| the looks 1 s later (grid phase 1) | 352 | +11.13 | +9.03 | +16.51 | +12.06 | +8.29 | +7.03 to +15.63 | 0.000 |
| the looks 2 s later (grid phase 2) | 359 | +10.54 | +8.45 | +14.25 | +11.98 | +6.28 | +6.23 to +15.31 | 0.000 |
| the looks 3 s later (grid phase 3) | 359 | +10.02 | +8.61 | +16.06 | +10.06 | +9.90 | +6.90 to +13.53 | 0.000 |
| the looks 4 s later (grid phase 4) | 364 | +8.97 | +7.60 | +14.54 | +9.63 | +6.86 | +6.16 to +12.17 | 0.000 |
| all 5 phases pooled | 1788 | +10.23 | +8.43 | +15.77 | +10.71 | +8.79 | +7.14 to +13.75 | 0.000 |
| a look every 2 s | 488 | +12.04 | +10.26 | +16.26 | +13.26 | +8.31 | +8.58 to +16.03 | 0.000 |
| a look every 3 s | 414 | +11.33 | +9.31 | +16.26 | +10.59 | +13.62 | +8.40 to +14.60 | 0.000 |
| a look every 10 s | 271 | +9.82 | +8.22 | +14.45 | +10.48 | +7.98 | +5.82 to +14.22 | 0.000 |
| the look sees trades up to 0 s ago | 387 | +11.59 | +9.43 | +16.59 | +12.89 | +7.48 | +8.05 to +15.35 | 0.000 |
| the look sees trades up to 2 s ago | 332 | +8.04 | +6.52 | +13.09 | +8.91 | +5.23 | +4.89 to +11.58 | 0.000 |
| the look sees trades up to 3 s ago | 307 | +7.51 | +5.85 | +12.81 | +8.20 | +5.55 | +4.01 to +11.30 | 0.000 |
| no clock: decide at the trade's own second (strat-pool's) | 998 | +7.16 | +5.61 | +7.55 | +7.93 | +4.58 | +3.90 to +10.64 | 0.000 |
| latency 1 s (buy and sales) | 386 | +11.39 | +10.04 | +18.03 | +10.66 | +13.56 | +8.17 to +14.73 | 0.000 |
| latency 3 s (buy and sales) | 325 | +9.65 | +7.81 | +14.45 | +9.14 | +11.15 | +5.61 to +13.96 | 0.000 |
| latency 5 s (buy and sales) | 288 | +9.10 | +7.32 | +12.85 | +8.49 | +10.87 | +4.87 to +13.82 | 0.000 |
| latency 8 s (buy and sales) | 244 | +8.56 | +6.60 | +12.45 | +8.50 | +8.75 | +4.47 to +13.86 | 0.000 |
| latency 3 s on the buy only | 325 | +9.65 | +8.09 | +15.76 | +9.12 | +11.19 | +5.63 to +13.81 | 0.000 |
| latency 3 s on the sales only | 354 | +10.58 | +8.79 | +15.11 | +9.88 | +12.65 | +7.37 to +14.11 | 0.000 |
| latency 5 s on the buy only | 288 | +8.83 | +7.40 | +13.78 | +8.41 | +10.03 | +4.88 to +13.24 | 0.000 |
| latency 5 s on the sales only | 354 | +10.88 | +8.91 | +14.93 | +10.10 | +13.19 | +7.69 to +14.58 | 0.000 |
| buy at the highest curve price in its 2 s | 354 | +8.87 | +7.45 | +14.89 | +8.06 | +11.29 | +5.69 to +12.47 | 0.000 |
| sales: the swap after the trigger | 354 | +11.64 | +10.05 | +15.35 | +10.50 | +15.03 | +8.27 to +15.26 | 0.000 |
| sales: the first swap after trigger + 2 s | 354 | +10.26 | +8.70 | +14.39 | +9.56 | +12.34 | +7.17 to +13.63 | 0.000 |
| sales: the average price of the next 2 s | 354 | +10.71 | +9.32 | +15.47 | +9.84 | +13.30 | +7.67 to +14.09 | 0.000 |
| sales: the lowest small sale (<1 SOL) in the next 2 s | 354 | +8.58 | +7.16 | +14.69 | +8.01 | +10.29 | +5.65 to +11.84 | 0.000 |
| sales: the worst price in the next 2 s | 354 | +6.85 | +6.12 | +14.21 | +5.88 | +9.74 | +4.28 to +9.46 | 0.000 |
| 3 s + sales at the average of the next 3 s | 325 | +9.61 | +8.08 | +15.00 | +9.00 | +11.39 | +5.72 to +13.62 | 0.000 |
| take-profit triggered by swaps of 0.1 SOL+ only | 354 | +10.56 | +9.06 | +15.97 | +9.94 | +12.42 | +7.44 to +14.03 | 0.000 |
| 3 s + worst buy + worst sale | 325 | +4.01 | +3.27 | +10.18 | +3.20 | +6.34 | +0.51 to +7.46 | 0.033 |
| size 0.2 SOL (own impact, both sides) | 354 | +10.42 | +8.92 | +15.85 | +9.75 | +12.39 | +7.34 to +13.83 | 0.000 |
| size 0.5 SOL (own impact, both sides) | 354 | +9.74 | +8.26 | +15.17 | +9.08 | +11.71 | +6.68 to +13.12 | 0.000 |
| size 1.0 SOL (own impact, both sides) | 354 | +8.54 | +7.09 | +13.96 | +7.88 | +10.49 | +5.53 to +11.88 | 0.000 |
| size 0.5 SOL + 3 s + worst sale | 325 | +4.57 | +3.84 | +10.21 | +3.71 | +7.07 | +1.30 to +7.85 | 0.010 |
| at all hours (night too) | 479 | +9.28 | +7.97 | +15.32 | +8.39 | +11.64 | +5.97 to +12.96 | 0.000 |
| 2 positions at most | 354 | +10.54 | +9.04 | +15.97 | +9.87 | +12.52 | +7.45 to +13.96 | 0.000 |
| 1 position at most | 334 | +9.68 | +8.08 | +15.49 | +8.96 | +11.89 | +6.41 to +13.31 | 0.000 |
| top 5 trades removed | 349 | +8.54 | +7.85 | +15.65 | +7.17 | +12.52 | +6.03 to +11.08 | 0.000 |
| top 5% of trades removed | 337 | +5.82 | +5.17 | +14.00 | +3.76 | +11.65 | +2.97 to +8.58 | 0.001 |
| best day removed (2026-08-18) | 346 | +9.44 | +8.52 | +15.71 | +8.37 | +12.52 | +6.73 to +12.11 | 0.000 |
| best 3 days removed | 304 | +8.29 | +7.28 | +13.70 | +6.54 | +12.52 | +5.44 to +10.91 | 0.000 |

By week (trigger week, Monday):

| week | trades | mean % | w/o top 1% | median |
|---|---|---|---|---|
| 2026-08-10 | 52 | +10.86 | +10.86 | +18.97 |
| 2026-08-17 | 103 | +11.01 | +8.00 | +15.33 |
| 2026-08-24 | 110 | +8.34 | +7.56 | +12.60 |
| 2026-08-31 | 53 | +14.36 | +14.36 | +20.52 |
| 2026-09-07 | 36 | +9.80 | +9.80 | +8.07 |

By hour of the buy (UTC):

| hour | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 |
|---|---|---|---|---|---|---|
| 00 | 12 | -18.91 | -18.91 | -23.90 | -33.49 | -4.32 |
| 01 | 18 | -19.58 | -19.58 | -36.25 | -24.22 | -7.50 |
| 02 | 15 | +25.51 | +25.51 | +56.26 | +24.85 | +26.83 |
| 03 | 26 | +23.47 | +23.47 | +43.50 | +24.63 | +22.31 |
| 04 | 24 | +10.56 | +10.56 | +16.34 | +9.92 | +11.86 |
| 05 | 30 | +1.56 | +1.56 | +7.59 | +3.69 | -9.05 |
| 06 | 22 | +9.01 | +9.01 | +8.97 | +7.85 | +14.23 |
| 07 | 16 | +15.90 | +15.90 | +21.63 | +17.94 | +9.77 |
| 08 | 17 | -1.81 | -1.81 | +8.20 | -15.74 | +10.57 |
| 09 | 9 | +17.12 | +17.12 | +57.84 | +19.65 | -3.17 |
| 10 | 17 | +5.66 | +5.66 | +15.91 | +3.62 | +20.95 |
| 11 | 14 | +2.80 | +2.80 | -19.70 | -1.16 | +26.59 |
| 12 | 27 | +8.34 | +8.34 | +5.23 | +14.96 | +0.07 |
| 13 | 25 | +19.34 | +19.34 | +42.37 | +8.10 | +43.23 |
| 14 | 19 | +6.98 | +6.98 | +10.18 | +11.20 | -8.86 |
| 15 | 21 | +21.55 | +21.55 | +42.60 | +16.96 | +36.23 |
| 16 | 26 | +7.94 | +7.94 | +14.58 | +0.39 | +24.95 |
| 17 | 17 | +8.12 | +8.12 | +14.37 | +11.00 | -13.42 |
| 18 | 25 | +4.56 | +4.56 | +11.64 | +12.11 | -14.85 |
| 19 | 27 | +15.11 | +15.11 | +18.61 | +15.32 | +13.90 |
| 20 | 25 | +5.88 | +5.88 | +18.24 | +8.25 | -3.60 |
| 21 | 15 | +9.00 | +9.00 | +20.52 | +3.86 | +23.14 |
| 22 | 15 | +9.04 | +9.04 | +16.03 | +9.43 | +8.45 |
| 23 | 17 | +25.91 | +25.91 | +36.14 | +23.44 | +44.44 |
| **06-11** | 95 | +7.49 | +7.49 | +8.20 | +5.87 | +12.87 |
| **12-17** | 135 | +12.14 | +11.23 | +15.76 | +10.14 | +17.06 |
| **18-23** | 124 | +11.13 | +10.36 | +19.90 | +12.65 | +5.92 |
| **00-05** | 125 | +5.71 | +5.07 | +12.28 | +3.66 | +9.77 |

How trades end:

| end | share | mean % |
|---|---|---|
| agent | 64.7% | -7.4 |
| tp | 27.4% | +67.8 |
| drop (never graduated) | 4.5% | -57.7 |
| drop | 2.5% | -24.4 |
| 2h (never graduated) | 0.8% | -3.8 |

Capacity: 12 trades a day (min 4, median 13, max 27); held a median 309 s (p90 429 s); at most 2 open at once; the 2-position limit skips 0 of 354 buys (0.0%).

Unpriced: 5 buys (graduated with no pool price in the data) are left out of the score; 175 more decisions found the curve complete by the fill (no buy; a failed transaction's fee live). Our own buy would complete the curve on 143 of 354 fills at 0.07 SOL (40.4%; those make +5.22%) and on 251 (70.9%) at 0.5 SOL.

Fill price / graduation price: median 0.998, p10 0.953, p90 1.000.

## Appendix C: the full stress table of strat-pool's finalist 1 (the trade stream at 99%)


| stress | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 | 90% interval | P(mean<=0) |
|---|---|---|---|---|---|---|---|---|
| as scored (2 s, last swap, 0.07 SOL) | 1724 | +3.90 | +2.39 | +0.91 | +4.81 | +0.62 | +1.55 to +6.41 | 0.002 |
| latency 1 s (buy and sales) | 2066 | +4.24 | +2.88 | +3.01 | +4.52 | +3.18 | +2.18 to +6.39 | 0.000 |
| latency 3 s (buy and sales) | 1527 | +3.45 | +1.91 | +1.72 | +4.25 | +0.60 | +0.90 to +5.90 | 0.011 |
| latency 5 s (buy and sales) | 1267 | +3.12 | +1.41 | -0.46 | +3.77 | +0.86 | +0.25 to +5.89 | 0.036 |
| latency 8 s (buy and sales) | 1045 | +1.89 | +0.36 | -3.18 | +2.19 | +0.92 | -1.18 to +4.89 | 0.147 |
| latency 3 s on the buy only | 1527 | +3.68 | +2.20 | +1.25 | +4.49 | +0.81 | +1.14 to +6.15 | 0.008 |
| latency 3 s on the sales only | 1724 | +3.77 | +2.17 | +1.64 | +4.75 | +0.27 | +1.43 to +6.24 | 0.002 |
| latency 5 s on the buy only | 1267 | +3.28 | +1.97 | -0.50 | +3.89 | +1.15 | +0.47 to +6.07 | 0.024 |
| latency 5 s on the sales only | 1724 | +3.70 | +1.98 | +1.27 | +4.64 | +0.29 | +1.29 to +6.17 | 0.004 |
| buy at the highest curve price in its 2 s | 1724 | -1.71 | -3.19 | -8.58 | -1.32 | -3.13 | -3.77 to +0.39 | 0.908 |
| sales: the swap after the trigger | 1724 | +5.14 | +3.87 | +2.37 | +5.79 | +2.80 | +2.72 to +7.66 | 0.000 |
| sales: the first swap after trigger + 2 s | 1724 | +3.80 | +2.27 | +0.98 | +4.73 | +0.46 | +1.47 to +6.30 | 0.002 |
| sales: the average price of the next 2 s | 1724 | +4.16 | +2.83 | +1.26 | +5.05 | +0.97 | +1.78 to +6.75 | 0.001 |
| sales: the lowest small sale (<1 SOL) in the next 2 s | 1724 | +0.96 | -0.30 | -0.04 | +1.72 | -1.76 | -1.30 to +3.41 | 0.243 |
| sales: the worst price in the next 2 s | 1724 | -0.71 | -1.60 | -0.66 | -0.13 | -2.79 | -2.83 to +1.54 | 0.703 |
| 3 s + sales at the average of the next 3 s | 1527 | +3.84 | +2.48 | +1.91 | +4.63 | +1.04 | +1.25 to +6.39 | 0.007 |
| take-profit triggered by swaps of 0.1 SOL+ only | 1724 | +3.75 | +2.24 | +0.43 | +4.70 | +0.32 | +1.31 to +6.29 | 0.004 |
| 3 s + worst buy + worst sale | 1527 | -6.98 | -7.87 | -13.24 | -6.84 | -7.49 | -9.09 to -4.91 | 1.000 |
| size 0.2 SOL (own impact, both sides) | 1724 | +3.80 | +2.30 | +0.84 | +4.70 | +0.54 | +1.46 to +6.30 | 0.002 |
| size 0.5 SOL (own impact, both sides) | 1724 | +3.17 | +1.68 | +0.28 | +4.06 | -0.06 | +0.84 to +5.64 | 0.013 |
| size 1.0 SOL (own impact, both sides) | 1724 | +2.04 | +0.58 | -0.73 | +2.92 | -1.12 | -0.25 to +4.48 | 0.081 |
| size 0.5 SOL + 3 s + worst sale | 1527 | -2.42 | -3.30 | -1.86 | -1.88 | -4.31 | -4.65 to -0.23 | 0.967 |
| at all hours (night too) | 2229 | +3.63 | +2.22 | -0.08 | +4.35 | +1.26 | +1.65 to +5.70 | 0.001 |
| 2 positions at most | 1680 | +3.92 | +2.46 | +1.37 | +4.58 | +1.57 | +1.50 to +6.38 | 0.001 |
| 1 position at most | 1386 | +4.92 | +3.40 | +2.90 | +5.18 | +4.01 | +2.22 to +7.73 | 0.001 |
| top 5 trades removed | 1719 | +3.21 | +2.10 | +0.43 | +4.06 | +0.13 | +0.93 to +5.59 | 0.007 |
| top 5% of trades removed | 1638 | -1.16 | -1.92 | -3.23 | -0.76 | -2.57 | -3.36 to +1.11 | 0.808 |
| best day removed (2026-08-15) | 1661 | +3.18 | +1.68 | -0.11 | +3.93 | +0.62 | +1.04 to +5.41 | 0.004 |
| best 3 days removed | 1518 | +1.90 | +0.47 | -2.21 | +2.31 | +0.62 | +0.02 to +3.88 | 0.046 |

By week (trigger week, Monday):

| week | trades | mean % | w/o top 1% | median |
|---|---|---|---|---|
| 2026-08-10 | 389 | +5.74 | +4.26 | +9.72 |
| 2026-08-17 | 467 | +6.46 | +4.92 | +6.83 |
| 2026-08-24 | 494 | +2.51 | +1.41 | -0.55 |
| 2026-08-31 | 223 | -1.43 | -2.85 | -9.88 |
| 2026-09-07 | 151 | +3.65 | +3.11 | +1.28 |

By hour of the buy (UTC):

| hour | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 |
|---|---|---|---|---|---|---|
| 00 | 87 | +6.35 | +6.35 | +10.14 | +6.51 | +5.88 |
| 01 | 86 | -13.28 | -13.28 | -21.62 | -10.01 | -22.80 |
| 02 | 73 | +6.33 | +6.33 | +10.07 | +3.92 | +10.67 |
| 03 | 104 | +8.11 | +7.33 | +6.53 | +4.82 | +13.82 |
| 04 | 86 | +8.53 | +8.53 | +5.76 | +6.87 | +13.06 |
| 05 | 69 | -1.07 | -1.07 | -3.93 | +4.23 | -23.90 |
| 06 | 71 | +8.09 | +8.09 | +5.25 | +9.52 | +3.18 |
| 07 | 72 | +5.52 | +5.52 | -3.91 | +7.30 | +1.74 |
| 08 | 66 | +0.31 | +0.31 | -7.24 | -2.36 | +6.47 |
| 09 | 53 | +17.95 | +17.95 | +17.43 | +13.36 | +40.35 |
| 10 | 69 | +2.28 | +2.28 | +0.42 | +0.58 | +7.90 |
| 11 | 68 | +7.17 | +7.17 | +6.48 | +6.53 | +11.39 |
| 12 | 93 | +3.35 | +3.35 | -0.24 | +2.22 | +6.42 |
| 13 | 97 | +12.47 | +12.47 | +14.60 | +13.79 | +7.98 |
| 14 | 104 | +4.28 | +3.10 | +2.65 | +9.35 | -12.61 |
| 15 | 115 | +1.74 | +0.89 | +3.44 | +2.37 | -1.69 |
| 16 | 113 | +4.87 | +3.51 | +4.61 | +6.12 | +0.90 |
| 17 | 118 | -2.34 | -4.10 | -8.11 | -3.26 | +1.09 |
| 18 | 120 | -2.84 | -3.67 | -6.07 | -3.88 | +1.33 |
| 19 | 122 | +5.91 | +4.97 | -1.63 | +6.90 | +0.20 |
| 20 | 124 | +1.42 | +0.38 | -3.82 | +4.22 | -6.02 |
| 21 | 121 | +3.32 | +2.51 | +6.26 | +6.71 | -9.70 |
| 22 | 95 | +2.36 | +2.36 | +11.60 | +4.57 | -4.55 |
| 23 | 103 | +4.94 | +3.63 | +1.57 | +7.21 | -7.41 |
| **06-11** | 399 | +6.49 | +5.13 | +4.84 | +5.81 | +8.73 |
| **12-17** | 640 | +3.81 | +2.06 | +0.52 | +4.78 | +0.39 |
| **18-23** | 685 | +2.47 | +1.45 | -0.60 | +4.27 | -4.53 |
| **00-05** | 505 | +2.72 | +1.77 | -3.01 | +2.65 | +2.92 |

How trades end:

| end | share | mean % |
|---|---|---|
| agent | 54.0% | -21.5 |
| tp | 31.2% | +65.6 |
| drop | 7.4% | -23.7 |
| drop (never graduated) | 6.8% | -46.6 |
| 2h (never graduated) | 0.5% | -4.7 |

Capacity: 59 trades a day (min 24, median 65, max 81); held a median 302 s (p90 344 s); at most 4 open at once; the 2-position limit skips 44 of 1724 buys (2.6%).

Unpriced: 13 buys graduated with no pool swaps in the data's first 300 s and are left out. A 0.5 SOL buy would itself complete the curve on 555 of 1724 fills (32.2%).

Fill price / graduation price: median 0.974, p10 0.884, p90 0.999.

## Appendix D: every variant around the 5-s look (Aug 10-30, 5 phases pooled; the check weeks where checked)

| # | variant | trades (Aug 10-30) | mean 2 s | w/o top 1% | mean 3 s | w/o top 1% | score | weeks (2 s) | check weeks: trades, mean 2 s / 3 s |
|---|---|---|---|---|---|---|---|---|---|
| 1 | POLL BASE 5-s look 99% stop20 tp1.7 agent294 | 461 | +6.96 | +5.41 | +6.68 | +4.99 | +6.01 | +10.5 / +8.5 / +3.8 | 153, +7.43 / +6.92 |
| 2 | entry 0.97 | 1014 | +4.19 | +2.87 | +3.63 | +2.20 | +3.23 | +6.3 / +5.3 / +1.4 |  |
| 3 | entry 0.98 | 732 | +5.35 | +3.95 | +5.13 | +3.72 | +4.54 | +8.1 / +6.7 / +2.2 |  |
| 4 | entry 0.985 | 599 | +5.98 | +4.55 | +5.85 | +4.34 | +5.18 | +7.6 / +8.4 / +2.7 |  |
| 5 | entry 0.995 | 323 | +10.07 | +8.21 | +9.30 | +7.45 | +8.76 | +16.8 / +11.2 / +6.2 | 110, +8.16 / +8.06 |
| 6 | entry 0.997 | 268 | +10.71 | +8.83 | +9.55 | +7.54 | +9.16 | +17.7 / +11.9 / +6.8 | 90, +8.79 / +7.90 |
| 7 | a look every 2 s | 644 | +5.86 | +4.20 | +5.55 | +4.02 | +4.91 | +10.4 / +6.2 / +2.8 |  |
| 8 | a look every 3 s | 561 | +6.21 | +4.63 | +6.01 | +4.35 | +5.30 | +10.2 / +6.7 / +3.5 |  |
| 9 | a look every 10 s | 338 | +8.24 | +6.42 | +8.45 | +6.50 | +7.40 | +11.0 / +11.3 / +4.2 |  |
| 10 | the look sees to 0 s ago | 516 | +7.64 | +5.96 | +6.83 | +5.17 | +6.40 | +11.5 / +9.3 / +4.1 |  |
| 11 | the look sees to 2 s ago | 423 | +6.87 | +5.29 | +6.47 | +4.98 | +5.90 | +9.8 / +8.8 / +3.7 |  |
| 12 | the look sees to 3 s ago | 390 | +6.64 | +5.25 | +6.53 | +5.01 | +5.86 | +9.3 / +8.7 / +3.5 |  |
| 13 | curve stop None | 461 | +6.82 | +5.28 | +6.58 | +4.90 | +5.90 | +10.9 / +8.1 / +3.6 |  |
| 14 | curve stop 0.1 | 461 | +5.99 | +4.43 | +5.85 | +4.16 | +5.10 | +7.7 / +7.8 / +3.5 |  |
| 15 | curve stop 0.15 | 461 | +6.38 | +4.82 | +6.23 | +4.53 | +5.49 | +8.8 / +7.5 / +4.1 |  |
| 16 | curve stop 0.3 | 461 | +6.98 | +5.43 | +6.62 | +4.93 | +5.99 | +11.2 / +8.3 / +3.6 |  |
| 17 | curve time stop 30 s | 462 | +4.83 | +3.77 | +4.64 | +3.53 | +4.19 | +7.4 / +6.2 / +2.3 |  |
| 18 | curve time stop 60 s | 462 | +5.15 | +4.08 | +4.72 | +3.60 | +4.39 | +6.9 / +5.9 / +3.5 |  |
| 19 | curve time stop 120 s | 461 | +6.74 | +5.19 | +6.48 | +4.79 | +5.80 | +8.8 / +9.1 / +3.6 |  |
| 20 | curve time stop 300 s | 461 | +6.87 | +5.31 | +6.60 | +4.91 | +5.92 | +10.2 / +7.9 / +4.2 |  |
| 21 | tp 1.3 | 461 | +5.12 | +3.63 | +4.86 | +3.26 | +4.22 | +4.9 / +8.7 / +2.1 |  |
| 22 | tp 1.4 | 461 | +6.19 | +4.70 | +5.73 | +4.12 | +5.19 | +7.5 / +8.9 / +3.1 |  |
| 23 | tp 1.5 | 461 | +7.08 | +5.56 | +6.75 | +5.09 | +6.12 | +10.1 / +9.8 / +3.1 |  |
| 24 | tp 2 | 461 | +7.85 | +6.17 | +7.87 | +6.07 | +6.99 | +15.1 / +8.1 / +3.7 | 153, +7.35 / +6.74 |
| 25 | tp 2.5 | 461 | +6.36 | +4.35 | +5.98 | +3.71 | +5.10 | +15.2 / +7.8 / +0.3 |  |
| 26 | no tp (agent only) | 461 | +5.61 | +2.07 | +5.33 | +1.58 | +3.65 | +11.2 / +8.6 / +0.0 |  |
| 27 | ladder half 1.4 / half 1.8 | 461 | +6.87 | +5.38 | +6.52 | +4.92 | +5.92 | +9.5 / +9.0 / +3.7 |  |
| 28 | ladder half 1.5 / half 2.0 | 461 | +7.40 | +5.86 | +7.25 | +5.58 | +6.52 | +12.5 / +8.9 / +3.4 |  |
| 29 | ladder half 1.3 / half 1.7 | 461 | +5.95 | +4.46 | +5.68 | +4.09 | +5.05 | +7.6 / +8.5 / +2.9 |  |
| 30 | ladder half 1.5 / half 2.5 | 461 | +6.66 | +4.98 | +6.30 | +4.43 | +5.59 | +12.6 / +8.8 / +1.6 |  |
| 31 | ladder half 1.7 / half 2.5 | 461 | +6.62 | +4.91 | +6.29 | +4.39 | +5.55 | +12.8 / +8.1 / +2.0 |  |
| 32 | ladder half 1.7 / half agent | 461 | +6.24 | +3.79 | +5.96 | +3.35 | +4.84 | +10.8 / +8.5 / +1.9 |  |
| 33 | ladder half 1.5 / half agent | 461 | +6.28 | +3.87 | +5.98 | +3.40 | +4.88 | +10.6 / +9.1 / +1.5 |  |
| 34 | ladder thirds 1.4 / 1.7 / 2.2 | 461 | +6.88 | +5.35 | +6.51 | +4.89 | +5.91 | +11.2 / +8.6 / +3.1 |  |
| 35 | agent sale from g+60 s | 458 | +4.10 | +2.54 | +3.73 | +2.10 | +3.12 | +4.9 / +7.2 / +0.9 |  |
| 36 | agent sale from g+120 s | 460 | +4.19 | +2.65 | +4.04 | +2.42 | +3.32 | +7.9 / +5.5 / +1.0 |  |
| 37 | agent sale from g+180 s | 461 | +5.09 | +3.56 | +5.13 | +3.52 | +4.33 | +9.0 / +6.3 / +1.9 |  |
| 38 | agent sale from g+240 s | 461 | +5.53 | +3.97 | +5.30 | +3.61 | +4.60 | +10.1 / +6.7 / +2.0 |  |
| 39 | agent sale from g+270 s | 461 | +6.90 | +5.35 | +6.75 | +5.07 | +6.02 | +11.1 / +7.7 / +3.9 |  |
| 40 | pool stop 0.6x | 461 | +6.33 | +4.78 | +6.02 | +4.39 | +5.38 | +11.3 / +7.9 / +2.3 |  |
| 41 | pool stop 0.7x | 461 | +5.42 | +3.85 | +5.22 | +3.59 | +4.52 | +11.1 / +7.6 / +0.5 |  |
| 42 | pool stop 0.8x | 461 | +4.05 | +2.49 | +3.86 | +2.23 | +3.15 | +6.8 / +6.5 / +0.5 |  |
| 43 | filter: no sell in the last 5 s | 148 | +2.15 | -0.03 | +2.16 | -0.30 | +0.99 | +4.2 / +3.0 / -0.0 |  |
| 44 | filter: a sell in the last 5 s | 313 | +9.24 | +8.05 | +8.88 | +7.90 | +8.52 | +13.6 / +11.4 / +5.3 |  |
| 45 | filter: 4+ trades in the last 5 s | 343 | +10.15 | +9.01 | +9.33 | +8.25 | +9.18 | +14.4 / +10.7 / +7.6 |  |
| 46 | filter: 8+ trades in the last 5 s | 253 | +10.62 | +9.52 | +9.67 | +8.58 | +9.60 | +14.5 / +12.9 / +6.6 |  |
| 47 | filter: 20+ trades in the last 60 s | 386 | +7.42 | +6.09 | +7.25 | +5.64 | +6.60 | +10.5 / +9.5 / +4.2 |  |
| 48 | filter: 40+ trades in the last 60 s | 293 | +8.79 | +7.26 | +8.99 | +7.28 | +8.08 | +9.9 / +11.1 / +6.5 |  |
| 49 | filter: 80+ trades in the last 60 s | 180 | +13.85 | +12.24 | +13.66 | +11.75 | +12.88 | +16.0 / +16.6 / +10.2 | 68, +6.01 / +5.15 |
| 50 | filter: buy share 60 s under 0.7 | 246 | +4.00 | +3.19 | +4.34 | +3.52 | +3.76 | +10.7 / +6.3 / -1.7 |  |
| 51 | filter: buy share 60 s 0.6+ | 334 | +7.85 | +5.98 | +7.14 | +5.25 | +6.56 | +8.9 / +9.2 / +6.0 |  |
| 52 | filter: buy share 60 s under 0.9 | 393 | +4.93 | +4.01 | +4.83 | +3.92 | +4.42 | +6.9 / +4.0 / +4.7 |  |
| 53 | filter: 85% to the look in 15 s or less | 188 | +13.26 | +11.58 | +12.91 | +10.99 | +12.18 | +9.1 / +18.6 / +10.0 | 53, +10.27 / +11.21 |
| 54 | filter: 85% to the look in 60 s or less | 366 | +8.01 | +6.34 | +7.71 | +5.87 | +6.98 | +7.9 / +10.5 / +6.1 |  |
| 55 | filter: 85% to the look in more than 5 s | 372 | +5.83 | +4.44 | +5.81 | +4.19 | +5.07 | +10.0 / +6.7 / +2.9 |  |
| 56 | filter: 85% to the look in more than 15 s | 273 | +2.64 | +1.76 | +2.57 | +1.66 | +2.16 | +11.3 / -0.1 / -0.1 |  |
| 57 | filter: not 15% under its high at first look | 457 | +6.94 | +5.37 | +6.69 | +4.98 | +5.99 | +10.2 / +8.5 / +3.9 |  |
| 58 | filter: 20+ SOL of buys in the last 60 s | 314 | +10.52 | +8.68 | +9.91 | +8.19 | +9.33 | +8.6 / +15.9 / +7.7 |  |
| 59 | night too | 599 | +7.00 | +5.46 | +6.79 | +5.24 | +6.12 | +8.7 / +9.6 / +3.8 |  |
| 60 | 1 position at most | 413 | +7.21 | +5.52 | +6.89 | +5.27 | +6.22 | +11.1 / +8.2 / +4.0 |  |
| 61 | 2 positions at most | 459 | +6.89 | +5.33 | +6.66 | +4.96 | +5.96 | +10.5 / +8.4 / +3.6 |  |
| 62 | entry 0.997 + 80+ trades 60 s | 97 | +16.70 | +15.45 | +15.30 | +15.22 | +15.67 | +22.0 / +23.6 / +8.7 | 33, +9.34 / +8.25 |
| 63 | entry 0.997 + climb <= 15 s | 89 | +22.11 | +22.08 | +22.02 | +22.00 | +22.05 | +16.7 / +29.2 / +17.7 | 25, +8.96 / +7.19 |
| 64 | entry 0.997 + tp 2 | 268 | +11.01 | +9.09 | +10.37 | +8.33 | +9.70 | +23.3 / +10.4 / +6.5 | 90, +9.90 / +7.80 |
| 65 | entry 0.995 + tp 2 | 323 | +10.93 | +8.94 | +10.73 | +8.83 | +9.86 | +23.2 / +10.2 / +6.3 |  |
| 66 | tp 2 + 80+ trades 60 s | 180 | +14.02 | +12.38 | +14.57 | +12.64 | +13.40 | +21.4 / +17.5 / +6.8 |  |
| 67 | entry 0.997 + a look every 10 s | 202 | +10.27 | +7.85 | +9.44 | +7.71 | +8.82 | +17.4 / +12.6 / +5.3 |  |
| 68 | entry 0.997 + 4+ trades 5 s | 180 | +12.40 | +11.32 | +10.46 | +9.51 | +10.92 | +17.7 / +14.7 / +8.4 |  |
| 69 | 80+ trades 60 s + climb <= 15 s | 91 | +15.74 | +15.81 | +15.78 | +15.78 | +15.78 | +17.8 / +16.6 / +13.5 |  |

## Appendix E: every variant around the trade-stream rule (Aug 10-30; the check weeks where checked)

| # | variant | trades (Aug 10-30) | mean 2 s | w/o top 1% | mean 3 s | w/o top 1% | score | weeks (2 s) | check weeks: trades, mean 2 s / 3 s |
|---|---|---|---|---|---|---|---|---|---|
| 1 | BASE 99% stop20 tp1.7 agent294 | 1350 | +4.81 | +3.28 | +4.25 | +2.74 | +3.77 | +5.7 / +6.5 / +2.5 | 374, +0.62 / +0.60 |
| 2 | entry 0.97 | 2415 | +2.33 | +0.66 | +1.68 | +0.22 | +1.22 | +3.5 / +2.8 / +0.8 |  |
| 3 | entry 0.98 | 1950 | +3.63 | +2.22 | +2.96 | +1.50 | +2.58 | +5.7 / +4.4 / +1.1 |  |
| 4 | entry 0.985 | 1687 | +4.33 | +2.90 | +3.91 | +2.46 | +3.40 | +6.8 / +5.0 / +1.6 |  |
| 5 | entry 0.995 | 951 | +6.08 | +4.44 | +5.73 | +4.01 | +5.06 | +9.0 / +7.4 / +3.2 | 285, +4.19 / +2.25 |
| 6 | entry 0.997 | 769 | +7.93 | +6.19 | +7.50 | +5.72 | +6.83 | +11.8 / +9.1 / +4.6 | 229, +4.58 / +4.41 |
| 7 | curve stop None | 1350 | +4.71 | +3.16 | +4.76 | +3.19 | +3.95 | +6.5 / +6.7 / +1.5 |  |
| 8 | curve stop 0.1 | 1350 | +3.79 | +2.25 | +3.61 | +2.09 | +2.93 | +3.2 / +6.5 / +1.7 |  |
| 9 | curve stop 0.15 | 1350 | +4.27 | +2.74 | +4.02 | +2.50 | +3.38 | +4.3 / +6.5 / +2.1 |  |
| 10 | curve stop 0.3 | 1350 | +4.78 | +3.23 | +4.45 | +2.88 | +3.83 | +5.8 / +6.5 / +2.3 |  |
| 11 | curve time stop 30 s | 1352 | +4.20 | +2.83 | +3.82 | +2.50 | +3.34 | +5.2 / +5.9 / +1.8 |  |
| 12 | curve time stop 60 s | 1351 | +4.27 | +2.90 | +3.83 | +2.50 | +3.38 | +4.7 / +5.7 / +2.6 |  |
| 13 | curve time stop 120 s | 1351 | +4.66 | +3.13 | +4.26 | +2.74 | +3.70 | +5.6 / +6.5 / +2.2 |  |
| 14 | curve time stop 300 s | 1350 | +4.81 | +3.28 | +4.23 | +2.72 | +3.76 | +5.5 / +6.3 / +2.9 |  |
| 15 | tp 1.3 | 1350 | +3.46 | +2.14 | +2.85 | +1.47 | +2.48 | +2.8 / +5.1 / +2.4 |  |
| 16 | tp 1.4 | 1350 | +3.56 | +2.15 | +2.99 | +1.58 | +2.57 | +2.9 / +5.6 / +2.2 |  |
| 17 | tp 1.5 | 1350 | +3.95 | +2.52 | +3.96 | +2.45 | +3.22 | +4.2 / +6.6 / +1.3 |  |
| 18 | tp 2 | 1350 | +4.55 | +2.81 | +4.12 | +2.39 | +3.47 | +5.7 / +4.7 / +3.5 |  |
| 19 | tp 2.5 | 1350 | +3.89 | +1.59 | +3.94 | +1.60 | +2.75 | +5.6 / +3.7 / +2.7 |  |
| 20 | no tp (agent only) | 1350 | +3.45 | -1.78 | +2.68 | -2.08 | +0.57 | +4.7 / +3.4 / +2.5 |  |
| 21 | ladder half 1.4 / half 1.8 | 1350 | +4.10 | +2.65 | +3.69 | +2.29 | +3.18 | +3.8 / +6.0 / +2.5 |  |
| 22 | ladder half 1.5 / half 2.0 | 1350 | +4.19 | +2.70 | +3.98 | +2.43 | +3.32 | +4.9 / +5.6 / +2.3 |  |
| 23 | ladder half 1.3 / half 1.7 | 1350 | +4.04 | +2.70 | +3.46 | +2.08 | +3.07 | +4.2 / +5.7 / +2.4 |  |
| 24 | ladder half 1.5 / half 2.5 | 1350 | +3.85 | +2.15 | +3.89 | +2.11 | +3.00 | +4.8 / +5.1 / +1.9 |  |
| 25 | ladder half 1.7 / half 2.5 | 1350 | +4.30 | +2.54 | +4.05 | +2.22 | +3.28 | +5.6 / +5.0 / +2.5 |  |
| 26 | ladder half 1.7 / half agent | 1350 | +4.08 | +0.91 | +3.42 | +0.49 | +2.22 | +5.2 / +4.9 / +2.4 |  |
| 27 | ladder half 1.5 / half agent | 1350 | +3.64 | +0.49 | +3.25 | +0.33 | +1.93 | +4.4 / +4.9 / +1.8 |  |
| 28 | ladder thirds 1.4 / 1.7 / 2.2 | 1350 | +4.34 | +2.84 | +3.89 | +2.36 | +3.36 | +5.0 / +5.5 / +2.8 |  |
| 29 | agent sale from g+60 s | 1335 | +1.68 | +0.12 | +1.75 | +0.22 | +0.94 | +2.5 / +4.1 / -1.3 |  |
| 30 | agent sale from g+120 s | 1339 | +2.42 | +0.86 | +2.37 | +0.85 | +1.63 | +4.7 / +4.4 / -1.3 |  |
| 31 | agent sale from g+180 s | 1346 | +3.41 | +1.87 | +3.19 | +1.68 | +2.54 | +5.8 / +5.0 / -0.1 |  |
| 32 | agent sale from g+240 s | 1349 | +4.35 | +2.82 | +3.96 | +2.44 | +3.39 | +5.6 / +6.4 / +1.4 |  |
| 33 | agent sale from g+270 s | 1350 | +4.82 | +3.29 | +4.34 | +2.82 | +3.82 | +6.1 / +6.4 / +2.4 |  |
| 34 | pool stop 0.6x | 1350 | +3.71 | +2.18 | +3.08 | +1.57 | +2.63 | +5.8 / +5.2 / +0.6 |  |
| 35 | pool stop 0.7x | 1350 | +3.32 | +1.79 | +2.99 | +1.48 | +2.40 | +5.8 / +5.5 / -0.7 |  |
| 36 | pool stop 0.8x | 1350 | +2.75 | +1.22 | +2.11 | +0.59 | +1.67 | +4.7 / +4.6 / -0.5 |  |
| 37 | filter: no sell in the last 5 s | 250 | +0.94 | -1.71 | -0.51 | -3.53 | -1.20 | -0.1 / +1.4 / +1.3 |  |
| 38 | filter: a sell in the last 5 s | 1100 | +5.69 | +4.51 | +5.37 | +4.25 | +4.95 | +7.0 / +7.6 / +2.8 |  |
| 39 | filter: 4+ trades in the last 5 s | 1193 | +5.93 | +4.56 | +5.33 | +3.96 | +4.94 | +7.3 / +7.4 / +3.4 |  |
| 40 | filter: 8+ trades in the last 5 s | 1016 | +6.36 | +5.09 | +5.90 | +4.79 | +5.54 | +5.2 / +10.2 / +3.5 | 283, -1.88 / -1.06 |
| 41 | filter: 20+ trades in the last 60 s | 1237 | +5.22 | +3.83 | +4.67 | +3.32 | +4.26 | +6.0 / +6.9 / +3.0 |  |
| 42 | filter: 40+ trades in the last 60 s | 1065 | +4.91 | +3.58 | +4.40 | +2.94 | +3.96 | +5.8 / +7.3 / +1.9 |  |
| 43 | filter: 80+ trades in the last 60 s | 808 | +6.07 | +4.63 | +5.70 | +4.31 | +5.17 | +7.3 / +9.3 / +1.8 |  |
| 44 | filter: buy share 60 s under 0.7 | 906 | +4.12 | +2.93 | +3.60 | +2.53 | +3.29 | +7.4 / +6.0 / -0.3 |  |
| 45 | filter: buy share 60 s 0.6+ | 889 | +4.65 | +2.96 | +4.92 | +3.19 | +3.93 | +3.1 / +6.1 / +4.5 |  |
| 46 | filter: buy share 60 s under 0.9 | 1234 | +3.56 | +2.41 | +3.45 | +2.30 | +2.93 | +4.8 / +4.5 / +1.6 |  |
| 47 | filter: 85% to 99% in 15 s or less | 918 | +6.57 | +4.81 | +6.18 | +4.47 | +5.51 | +5.3 / +9.9 / +4.2 | 220, +0.20 / +1.20 |
| 48 | filter: 85% to 99% in 60 s or less | 1238 | +5.07 | +3.49 | +4.65 | +3.10 | +4.08 | +5.2 / +7.3 / +2.9 |  |
| 49 | filter: 85% to 99% in more than 5 s | 717 | +3.19 | +1.80 | +2.86 | +1.48 | +2.33 | +5.1 / +4.7 / +0.6 |  |
| 50 | filter: 85% to 99% in more than 15 s | 432 | +1.07 | +0.23 | +0.44 | -0.33 | +0.35 | +6.6 / -1.9 / -0.8 |  |
| 51 | filter: not 15% under its high at first look | 1321 | +5.16 | +3.60 | +4.63 | +3.08 | +4.12 | +6.3 / +6.5 / +3.0 |  |
| 52 | filter: 20+ SOL of buys in the last 60 s | 1125 | +6.22 | +4.59 | +5.85 | +4.25 | +5.23 | +5.5 / +9.4 / +3.9 |  |
| 53 | night too | 1711 | +4.35 | +2.89 | +4.24 | +2.68 | +3.54 | +4.5 / +7.0 / +1.8 |  |
| 54 | 1 position at most | 1078 | +5.18 | +3.61 | +5.00 | +3.35 | +4.28 | +4.6 / +8.0 / +3.0 |  |
| 55 | 2 positions at most | 1314 | +4.58 | +3.03 | +4.13 | +2.58 | +3.58 | +5.2 / +5.8 / +2.9 |  |
| 56 | entry 0.995 + 8+ trades 5 s | 709 | +6.35 | +4.75 | +5.79 | +4.15 | +5.26 | +5.8 / +9.9 / +3.5 |  |
| 57 | entry 0.997 + 8+ trades 5 s | 560 | +9.12 | +7.49 | +8.83 | +7.24 | +8.17 | +9.1 / +12.4 / +5.9 |  |
| 58 | entry 0.997 + climb <= 15 s | 484 | +9.77 | +7.72 | +10.03 | +7.70 | +8.80 | +9.7 / +14.4 / +5.2 |  |
| 59 | entry 0.995 + climb <= 15 s | 614 | +7.53 | +5.52 | +7.16 | +5.06 | +6.32 | +8.1 / +11.6 / +3.4 |  |
| 60 | entry 0.99 + 8+ trades 5 s + climb <= 15 s | 816 | +7.11 | +5.80 | +6.81 | +5.73 | +6.36 | +3.3 / +11.2 / +5.8 |  |
| 61 | entry 0.997 + 20+ SOL buys 60 s | 625 | +9.46 | +7.51 | +8.94 | +6.93 | +8.21 | +10.1 / +13.5 / +5.6 | 171, +2.72 / +2.24 |
| 62 | entry 0.997 + no curve stop | 769 | +8.44 | +6.67 | +8.13 | +6.32 | +7.39 | +11.1 / +10.5 / +5.0 |  |
| 63 | entry 0.997 + 1 position | 666 | +8.13 | +6.28 | +7.63 | +5.77 | +6.95 | +12.6 / +9.0 / +4.6 |  |
| 64 | entry 0.997 + night too | 972 | +6.97 | +5.38 | +6.52 | +4.86 | +5.93 | +9.0 / +9.7 / +3.4 |  |
| 65 | entry 0.997 + 8+ trades 5 s + climb <= 15 s | 430 | +10.09 | +8.23 | +10.27 | +8.52 | +9.28 | +6.6 / +14.4 / +7.8 | 102, +0.91 / +2.05 |
