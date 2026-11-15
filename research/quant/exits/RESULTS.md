# exits: the sale for today's buys (quant round, Ideas #404, Nov 15)

The entries stay fixed: the rule's 1,547 eligible buys on discovery (Aug 10 - Sep 13), at `entry_ts` / `entry_px`.
Only the sale changes. Every sale fills 2 s after its decision (`qlab.fill_curve` on the curve, `qlab.pool_px_at` in
the pool) at the audited costs (`qlab.net`). A stop decided on a trade fills at the price 2 s later, never at the
stop level. The pool is known to g+900 s only.

Files:
- `exitsim.py`: the simulator (rules, tranches for split sales, the agent's buys found causally);
- `calib.py`: the check against `ret`;
- `explore.py`: the sweep, every variant logged in `cache/variants.csv`;
- `describe.py`: the paths;
- `robust.py`: neighbours and a 5 s fill;
- `finalists.py`: the frozen finalists.

## 1. Calibration: the simulator against `ret` (today's hybrid)

Today's exit re-simulated on all 1,547 buys: **mean gap +0.09 points a trade, 80.7% within 5 points**, 42% within 1,
median gap 0.00. The simulated hybrid scores -1.61% a trade against the baseline's -1.71%.

| trades | n | mean gap | within 5 points |
|---|---|---|---|
| graduates | 1,210 | -0.29 | 80.1% |
| graduates, priced from the replay's tick entry | 1,208 | +0.37 | 90.3% |
| slow graduates (over 1 h after the trigger, candle-scored in `ret`) | 99 | +6.06 | 45.5% |
| never-graduates (the 2 h curve sale) | 238 | -0.42 | 98.7% |

The gaps are `ret`'s own conventions, not the fills:
- **The fills match.** The pool prices at g+32 and g+302 match the replay's 1-second bars to the third digit (e.g.
  0.946 and 0.354 on both).
- **A different entry.** `ret` is priced from the tick replay's entry (the median price within 1 s of entry_ts+2),
  not `entry_px` (the candle open). Re-pricing from that entry lifts graduates from 80% to 90% within 5 points.
- **The lower of two sales.** On graduates scored on 1-minute candles, `ret` counts min(fixed sale, hybrid)
  (`certify.final_result`). One coin sold by the hybrid at +7% counts the fixed sale's -61%.

The finalists are compared with today's hybrid on this same simulator (`REFERENCE` in finalists.py), so both sides
share the same fills.

## 2. What the paths look like (discovery, no tuning)

- **The pool price** (net % of a sale filled at g+s, all 1,309 graduates):
  - g+2: +9.5
  - g+32: +14.4
  - g+180: +13.9
  - g+302: +14.0
  - g+450: +3.8
  - g+600: -5.7
  - g+900: -18.9 (median -57.8)

  It is flat through the buyback and collapses once the agent's ~17.6 SOL (25-30 buys, 11.5 s apart, last one
  ~g+330-350) is spent.
- **The never-graduates** (238, 15% of buys) lose -80.8% a trade at the 2 h sale (median -92%). They cost about 12
  points a trade over all buys, the biggest lever. But they crash fast: the median one is at 0.47x the entry 5
  minutes after the buy, and often in one block. A stop at 0.8x fills at 0.115x on the bottom quarter of them.
- **Graduates dip too before graduating:** 21% go 20% under the entry and 4.7% go 50% under. 79% graduate
  within 5 minutes and 95% within 20.
- **The hybrid's g+30 call on this data.** Holding to g+302 instead of selling at g+32:
  - under 1.1x at g+30 (sold today): +0.7 to +4 points;
  - 1.1-1.2x: +1.9;
  - 1.2-1.3x: -15.9 (median -13.3).

  The early pops slide back while the agent buys, and the slow coins ride it. The buckets flip sign between the
  halves, though (section 4).

## 3. What was tried: 376 variants, all counted

| family | variants | what | the read |
|---|---|---|---|
| curve stops | 35 | X% under the entry, held 0-300 s | a plain stop's gain on never-graduates is cancelled on graduates that dip and recover. 20%: +85 stakes on never-graduates, -92 on graduates |
| deep stops, armed stops, dump sales | 53 | 30-70% under for 60-600 s, armed after 2-10 min, a 3-10 SOL curve sale | **deep and held stops: small and steady** |
| time stops | 7 | 10-150 min instead of 2 h | shorter is worse (10 min: -0.65); 2 h is right |
| no progress | 20 | at 5-60 min, under 0.9-1.05x the entry | about 0 (best +0.24, unstable) |
| curve trailing stop | 15 | 10-40% off the high, armed 0-10% | worse in every form (-0.0 to -2.6) |
| curve take-profit | 8 | 0.93-0.99x the graduation price, all or half | worse in every form (-0.75 to -2.7): it caps the graduates at +11-16% |
| hybrid retuned | 99 | judged at g+15/30/60, 0.9-1.4x the graduation price (or the entry), held coins sold at g+180-898, plain sales g+5-898 | in-sample +1 to +1.5, then the test weeks reverse it; rolling walk-forward -2.45 |
| agent timing | 10 | the agent's buy from g+240-294; its spend reaching 10-17 SOL | the live rule (its buy at 294-306 s) +0.08; waiting for its last buys loses (-0.8 to -1.4) |
| pool rules | 43 | take-profit 1.3-5x, trailing 10-40%, stops, fast drops, split sales | train +, test -; rolling walk-forward -0.61 |
| reverse hybrid | 72 | sell the pops, hold the slow coins to g+180/300 | in-sample +2.7, but the best of train (+4.5) reads -3.7 on the test weeks |
| combinations | 10 | dead coin + pop sale, + plain g+30, + the agent's timing | below |
| neighbours | 4 | the pop sale at g+20/45, 1.15x/1.3x | judge-time sensitive (g+20: -0.01) |

Walk forward: choose on Aug 10-30, check on Aug 31 - Sep 13. A rolling version picks on the weeks before and
reads the next, from the third week.

### Simply holding

Simply holding is the worst thing we can do:
- hold to g+900: **-28.4% a trade** (-26.8 points against today's exit);
- today's call with the held coins kept to g+900: -12.7%;
- half sold at g+30 and the rest held to g+900: -14.5%.

The buyback is the only buyer; once it is done the coins fall.

## 4. The report lines (discovery; finalists at 376 tries)

```
baseline (ret): 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
today_hybrid_sim: 1547 trades on 29 days, mean -1.61% (90% -4.09 to +1.04), median +2.33%, without the top 1% -5.00%, weeks up 1/5, -25.0 stakes; P(mean<=0) 0.842 vs 0.0500 for 1 tries -> not yet
dead_coin: 1547 trades on 29 days, mean -1.37% (90% -3.84 to +1.31), median +2.33%, without the top 1% -4.75%, weeks up 1/5, -21.1 stakes; P(mean<=0) 0.805 vs 0.0001 for 376 tries -> not yet
dead_coin_pop_sale: 1547 trades on 29 days, mean +0.30% (90% -1.97 to +2.67), median +5.46%, without the top 1% -2.27%, weeks up 3/5, +4.7 stakes; P(mean<=0) 0.402 vs 0.0001 for 376 tries -> not yet
dead_coin_sale_g30: 1547 trades on 29 days, mean -0.06% (90% -2.41 to +2.51), median +7.84%, without the top 1% -2.23%, weeks up 3/5, -1.0 stakes; P(mean<=0) 0.515 vs 0.0001 for 376 tries -> not yet
```

Paired against today's hybrid on the same simulator, by day bootstrap:

| finalist | difference a trade (90%) | Aug 10 | Aug 17 | Aug 24 | Aug 31 | Sep 7 | train / test | most open |
|---|---|---|---|---|---|---|---|---|
| dead_coin | **+0.25 (+0.15 to +0.35)** | +0.24 | +0.07 | +0.23 | +0.53 | +0.49 | +0.17 / +0.52 | 5 (today: 8) |
| dead_coin_pop_sale | +1.92 (+0.30 to +3.42) | +3.15 | +1.66 | +3.69 | +2.17 | -6.59 | +2.79 / -1.32 | 5 |
| dead_coin_sale_g30 | +1.55 (-0.22 to +3.25) | +1.22 | +2.72 | +3.09 | +1.51 | -5.92 | +2.36 / -1.45 | 5 |

None can pass the exam's bar: the buys themselves lose money, so every sale stays under zero without the top 1%. An
exit can only make a loss smaller. The difference against `REFERENCE` is the number to read. Positions: the
eligible set ignores the bot's 2 slots, as the baseline does. Under that same convention the finalists hold at most
5 at once, against today's 8, because the dead-coin sale frees a never-graduate's slot.

## 5. What worked, in plain words

### Stop-losses: only a dead-coin sale

Not a normal one. Coins that fail mostly crash within minutes and often in one trade, so a stop sells near the
bottom anyway. A tight stop also throws out the 21% of good coins that dip before graduating.

What works is a **dead-coin sale**: once the curve has stayed 70%+ under our buy for 3 minutes, sell.
- It touched 191 of 238 never-graduates and 1 of 1,309 graduates.
- It sells them at ~0.3x instead of ~0.08x two hours later: +0.25 a trade.
- It was better in every week, at 2 s and 5 s fills, and its neighbours (60-70% for 2-10 minutes) all give +0.2
  to +0.3.
- It frees the slot ~2 hours sooner, which with the bot's 2 slots means more buys, not counted here.

### Take-profits: no

On the curve, a take-profit caps a good coin at +11-16% and costs 0.75-2.7 points a trade. In the pool, take-profits
and trailing stops look good on the first three weeks and lose on the last two.

### Holding longer: no

Past the buyback it is a disaster: -28% a trade at g+900.

### The g+30 call

This is where the money moves, but it depends on the jackpots. On ordinary coins today's call is backwards on this
data: coins already up 1.2x+ at g+30 tend to slide back, and slow coins ride the buyback. Selling the pops at g+30
is worth +2 to +3 points a trade on 4 of 5 weeks. In the 5th week one held coin went to ~10x, and selling it at
g+30 cost 868 points on that one coin (-6.6 a trade that week). Over all discovery it still nets +1.9, but that
is one jackpot in 1,547 buys. More jackpots in the exam would flip it. Today's hybrid exists to keep those
(#265).

### The agent's timing

Selling on the agent's buy at 294-306 s (what the bot does live) is +0.08 against a flat g+300, so it is noise
here. Waiting for its last buys loses: the price turns before the agent stops.

## 6. The finalists

1. **dead_coin**: today's exit plus the dead-coin sale (curve 70%+ under the buy for 180 s). Small (+0.25) and
   the steadiest result here.
2. **dead_coin_pop_sale**: dead_coin, and a coin already at 1.2x+ the graduation price at g+30 is sold then (today
   holds it to g+300). +1.92 in sample; it bets that jackpots stay as rare as discovery's.
3. **dead_coin_sale_g30**: dead_coin, and every graduate sold at g+30 (no threshold to tune). +1.55; the same bet,
   stated with no fitted number.

How likely each is to hold up:
- **dead_coin:** likely. It is a mechanical gain on coins that are already dead, steady in 5 of 5 weeks, and it
  never touches a graduate.
- **dead_coin_pop_sale:** a coin flip. Its edge is real on ordinary coins, but one jackpot erases a week of it,
  and the judge time matters (g+20 reads -0.01).
- **dead_coin_sale_g30:** a coin flip too, for the same reason, with the most jackpot exposure.

## 7. Data notes for the lead

- `qlab.pools()` returned every swap twice (overlapping source files). This is fixed in qlab since Nov 15, and my
  loader de-duplicates anyway.
- 7 mints carried one trade on two trigger rows. This is fixed in qlab (1,547 eligible).
- Pool timestamps carry sub-second fractions; curve timestamps are whole seconds.
- Nothing here reads past 2026-09-13: no exposure to log.
