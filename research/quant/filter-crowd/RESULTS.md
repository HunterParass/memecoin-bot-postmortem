# filter-crowd: skip some of today's buys from who is trading the coin (quant round, Ideas #404)

Discovery only: trigger days Aug 10 - Sep 13 (29 days), 1,547 eligible buys after qlab's Nov 15 fixes.

- **No future trades.** Every feature is built from trades at or before `decision_ts - 1 s` (qlab's decision time; a
  look sees only the seconds that are over).
- **No other coin before it closes.** A cross-coin wallet fact from coin Y is used only once Y's outcome is known:
  g + 330 s if it graduated, 4 h after its trigger if not. A coin is in this data because it crossed 60%, so
  counting a wallet's trade in Y before then would use the future.
- **Walk forward:** the rule, threshold or model comes from the earlier weeks and is scored on the next week.
- **Both returns:** every gain is reported on `ret` (the shadow book's price) and on `ret_look` (bought at the bot's
  own look).

## Baseline

    baseline: 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
    baseline [ret_look]: 1526 trades, mean -1.89%

The never-graduates are the obvious lever: 15.8% of the buys (245), -79% each, which costs 12.5 points a buy. The
graduates make +12.6%.

## What I tried: 429 variants, all counted

**Features at the decision** (features.py):
- **The curve's microstructure (20, `cf_*`):**
  - the last 5 minutes' trades, buy share, sell SOL share, pace, slots, trades a slot;
  - average, median and top buy;
  - same-slot buying (2+ and 3+ buys a slot, the biggest slot);
  - round sizes, read net of the fees (a typed 0.1 SOL shows as 0.1/1.0125 or 0.1/1.02273);
  - small and big buys' shares, slots with both buys and sells.
- **The coin's own wallets (31, `wf_*`):**
  - buyers and sellers, in all and in the last 5 minutes, and new buyers;
  - top-1 and top-10 holders' shares, holders;
  - the creator (the first trade's wallet): held, sold, out;
  - the launch-slot bundle and snipers (first 10 slots): their count, share held and share sold;
  - same-slot cohorts (3+ wallets in a slot) and their share held;
  - flippers and quick flippers, round sizes, trades a wallet;
  - the last stretch's (80%+) buyers, the top one's share and their share held.
- **Cross-coin wallets (15, `xf_*`), from a registry of the last 7 days' trigger coins:**
  - wallets seen on 3+ or 10+ earlier coins, and new wallets;
  - farmers: wallets that sold into an earlier coin's buyback (the pools' wallets, g to g + 330 s, the agent
    excluded);
  - serial snipers and serial last-stretch buyers;
  - the token-weighted graduation record of the holders' earlier coins.

| what | variants | best out-of-sample read (kept minus all, points) |
|---|---|---|
| in-sample scan: each of 66 features, skip its top or bottom 10/20/30% | 396 | exploratory only |
| walk forward, the best single rule on earlier weeks (3 criteria), curve only and then all | 6 | -1.2 to +1.9, the pick changes every week |
| walk forward, logistic and boosted trees (not graduating / loss), curve only and then all | 8 | curve logistic +2.3; all-feature logistic -1.0; all-feature trees +2.5 |
| the curve logistic with 4 test weeks, skipping 10/20/30%; without the flow features | 4 | +0.7 / +1.3 / +1.7; +1.2 |
| 11 hypotheses named from earlier studies before their data was read (side fixed, skip 20%) | 11 | farmer crowd +2.1; the rest -2.7 to +0.7 |
| the buyback's farm crowd lately (market-wide, 6 h) | 2 | +0.2 / -0.1 |
| the farmer rule at a fixed threshold; the curve logistic OR the farmer rule | 2 | +1.5; +3.8 |

## What worked and what didn't, in plain words

- **Almost nothing in the crowd marks the losers reliably.** No single number ranks the never-graduates much better
  than chance (the best AUCs are 0.40-0.42, for more buyers and trades meaning fewer never-graduates). Picking "the
  best rule" on earlier weeks picks a different rule every week, and that doesn't hold.
- **The ideas from earlier studies mostly failed or reversed here.** A thin wallet crowd (#323 T) -0.6 points. Top
  holders heavy -1.3. One wallet doing the climb (#198) -1.1. Churn -1.0. Snipers still holding -0.1. A big creator
  bag (#107) went the other way: those coins did better, and skipping them cost 2.7 points.
- **One crowd effect holds in every test week: the farmers.** Wallets that sold into an earlier coin's buyback in the
  last 7 days hold most of a typical coin at the buy (median ~75% of the held tokens). When they hold the most (the
  top fifth, over ~91%), the coin's graduates make less (+5.8% a graduate skipped vs +14.0% kept). The never-graduate
  share doesn't change (14% vs 16%). It fits the mechanism the crowding studies described (#367): the farmers sell
  into the agent's buys before our sale.
  - Walked forward, the threshold from the earlier weeks: +2.10 points (90% +0.46 to +3.82), positive in 4 of 4 test
    weeks; on `ret_look` +1.93 (90% +0.25 to +3.68), 4 of 4.
  - It was one of the hypotheses named before the wallets were read. #180 had found no signal and #205 a weak one in
    this direction, on other data.
- **The curve logistic** (20 microstructure numbers, for "will it fail to graduate") adds +1.3 to +2.3 points out of
  sample, also on `ret_look`. Half of that comes from the trade count and flow numbers that overlap filter-tape's
  lane; on sizes, slots and round sizes alone it is +1.2.
- **Both together** (skip when either fires) is the strongest:
  - walked forward, +3.82 points (90% +0.15 to +7.41) on `ret` and +3.40 (90% -0.08 to +6.80) on `ret_look`;
  - it keeps 57% of the buys and loses in one of 4 test weeks.
- **None of it is a CANDIDATE.** With 429 variants counted, the bar is P < 0.0001. The kept buys make at best +2% a
  buy in discovery, and much of the gain sits in the small late weeks.
- **Timing trap: checked, not used.** The farmer and curve skips don't lean on early-priced buys (priced 60 s+ before
  the look: 9.7% of the farmer rule's skipped buys vs 8.6% of its kept ones; 6% vs 9% for the curve logistic), and the
  gains hold on `ret_look`.

## Finalists (finalists.py, frozen in frozen.json; run through qlab.day_coins only)

The discovery lines below are in-sample: thresholds and weights were fixed on all of discovery. The walk-forward
reads above are the honest ones.

1. **crowd-farmer**: skip the buy when wallets that sold into an earlier closed coin's buyback (in the last 7 days)
   hold more than 90.7% of the coin's held tokens at the decision. That cut is the 80th percentile of Aug 17+, the
   weeks with a full 7-day registry. Discovery, in-sample threshold:

        crowd-farmer: 1289 trades on 29 days, mean -0.45% (90% -3.21 to +2.49), median +1.74%, without the top 1% -3.77%, weeks up 2/5, -5.8 stakes; P(mean<=0) 0.605 vs 0.0001 for 429 tries -> not yet
        crowd-farmer [ret_look]: 1270 trades on 29 days, mean -0.77% (90% -3.65 to +2.14), median +2.55%, without the top 1% -3.77%, weeks up 1/5, -9.7 stakes; P(mean<=0) 0.686 vs 0.0001 for 429 tries -> not yet
          kept 83% of buys; kept minus all +1.25 points (90% +0.13 to +2.39) on ret, +1.13 (90% -0.01 to +2.28) on ret_look
          walk forward (threshold from the earlier weeks; 4 test weeks): +2.10 points (90% +0.46 to +3.82) on ret, +1.93 (+0.25 to +3.68) on ret_look, 4/4 weeks up on both

2. **crowd-curve-logit**: skip the buy when the frozen logistic's chance of not graduating (20 curve microstructure
   numbers) is over its discovery 80th percentile. finalists.py scores it from stored numbers. Its scores match
   scikit-learn's to 1e-16, and its kept buys match the study's exactly.

        crowd-curve-logit: 1237 trades on 29 days, mean +0.55% (90% -2.22 to +3.62), median +1.74%, without the top 1% -3.00%, weeks up 3/5, +6.7 stakes; P(mean<=0) 0.378 vs 0.0001 for 429 tries -> not yet
        crowd-curve-logit [ret_look]: 1219 trades on 29 days, mean +0.18% (90% -2.46 to +3.01), median +2.91%, without the top 1% -3.04%, weeks up 2/5, +2.2 stakes; P(mean<=0) 0.454 vs 0.0001 for 429 tries -> not yet
          kept 80% of buys; kept minus all +2.25 points (90% +0.85 to +3.68) on ret, +2.07 (+0.70 to +3.44) on ret_look
          walk forward (3 test weeks): +2.29 points (90% +0.09 to +4.94) on ret, +2.19 (+0.15 to +4.61) on ret_look; with 4 test weeks +1.34 / +1.15

3. **crowd-curve-or-farmer**: skip when either of the two would.

        crowd-curve-or-farmer: 1005 trades on 29 days, mean +1.95% (90% -1.35 to +5.74), median +1.53%, without the top 1% -1.80%, weeks up 2/5, +19.6 stakes; P(mean<=0) 0.175 vs 0.0001 for 429 tries -> not yet
        crowd-curve-or-farmer [ret_look]: 989 trades on 29 days, mean +1.39% (90% -1.73 to +4.80), median +2.79%, without the top 1% -1.69%, weeks up 2/5, +13.8 stakes; P(mean<=0) 0.239 vs 0.0001 for 429 tries -> not yet
          kept 65% of buys; kept minus all +3.66 points (90% +1.49 to +5.81) on ret, +3.29 (+1.10 to +5.39) on ret_look; skips 15 of the 70 jackpots
          walk forward (4 test weeks): +3.82 points (90% +0.15 to +7.41) on ret, +3.40 (-0.08 to +6.80) on ret_look; kept 57%; weeks -1.2 / +6.5 / +1.3 / +9.2

The baseline beside them:

    baseline: 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 -> not yet
    baseline [ret_look]: 1526 trades on 29 days, mean -1.89% (90% -4.46 to +0.82), median +2.51%, without the top 1% -4.98%, weeks up 1/5, -28.9 stakes; P(mean<=0) 0.887 -> not yet

How likely each is to hold up on the holdout:
- **crowd-farmer:** the likeliest of the three. It is one number, named before its data was read, with a mechanism,
  and positive in every walk-forward week. But its gain is about 1-2 points, and the farm share depends on how many
  of the last 7 days the data holds, so the threshold may sit wrong on the holdout.
- **crowd-curve-logit:** a coin flip. The gain is small, the test AUC is 0.53-0.59, and it is mostly one week.
- **crowd-curve-or-farmer:** the biggest discovery gain but the most fragile. It skips about 40% of the buys, and two
  weak signals stacked can fail together.

## Notes for the lead

- I picked up qlab's Nov 15 fixes (one trade a trigger row, `decision_ts`, `day_coins`, `ret_look`, pools'
  DISTINCT). Features built before them were rebuilt.
- At the exam, crowd-farmer and crowd-curve-or-farmer read the day's wallets and rebuild the registry of the 7 days
  before it from `qlab.wallets()` and `qlab.pools()`. That takes ~15 s a day (~7 min for discovery, all three
  finalists in one process), and memory peaks at ~2.5 GB on the heaviest days (above the brief's ~2 GB: run them one
  at a time). Each finalist's trades also carry `ret_look`. check_finalists.py reruns the discovery lines.
- A buy with a missing feature is kept (the filter skips only on evidence). About 4% of decisions fall past the
  wallets table's 1 h after the trigger, so their wallet features come from a stale window.
- A skipped buy frees a position that the bot might have used on a coin it skipped for being full. These numbers
  ignore that: they score the kept buys of today's rule only.
- 27 of the 1,547 buys have wallet rows but no buy before the decision's cut (their wallet features are missing, so
  they are kept).
