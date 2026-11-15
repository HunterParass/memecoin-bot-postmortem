# copy-trade: follow (or fade) wallets. RESULTS (discovery only, Aug 10 - Sep 13 2026)

**Bottom line: no wallet rule here makes money.** Skilled wallets exist, and their skill persists. But the skill is in
buying before the scanner can see a coin. A follower who can only enter at 60%+ and 2 s late loses: every copy
entry I tried was worse than today's rule. As filters on today's buys, wallet-crowd features lift the mean by 1 to 3
points. That gain is noise-level (P(mean<=0) 0.4-0.7 against a bar of 0.0006). It is negative without the top 1%
of trades, and it comes mostly from one week. The two frozen finalists are those filters, sent to the exam as a
check, not as candidates.

## Data used

- `qlab.wallets()`: landed at 06:07 UTC with **18 of the 29 discovery days**. Missing days: Aug 11-14, 18-19, 25-27, 29,
  31, Sep 1. The upload looked partial; the holdout has 11 wallet days so far.
- `qlab.pools()` (pool wallets), `qlab.curve()`, `qlab.day_coins()`. Nothing from the holdout; no file read around qlab
  for holdout days.

## How the record avoids the leaks (ct.py)

- **An event** is one wallet's trading of one trigger coin: its curve trades in the wallets() window (to t60+1 h),
  plus its pool trades to g+900 if the coin graduated. Only wallets that bought on the curve make one.
- **Its result** is the wallet's own P&L ratio: sells, plus remaining tokens at the mark, over SOL paid.
- **When the result is known:**
  - the coin graduated within 2 h of the trigger: the mark is the pool price at g+900, known at g+900;
  - it didn't: the mark is the last curve price in the window, known at t60+2 h.

  A record at time T counts only events with known_ts < T. So earlier settled coins from the same day count, and
  nothing later does. Checked against a brute-force recount: 0 mismatches in 300.
- **Entries:** never before seen_ts (`qlab.check_entry`), filled at the curve price 2 s after the decision. Buyers are
  counted from curve buys with ts <= the decision.
- **Exit:** ct.Day.exit is the bot's hybrid exit priced from qlab. Pool price at g+30 s under 1.1x the graduation
  price: sell 2 s later; otherwise sell at g+302 s. No graduation: a curve sale at the stop. On the rule's own buys
  it gives -1.86% against the official -1.71% (1,517 of 1,547 priced), so copy entries are priced comparably.
- **Plumbing test:** synthetic wallets with 40 planted insiders were found only from their past (prep.py --synthetic).

## What I tried (86 variants, counted honestly; `tried=86` in the report lines)

1. **Pool-side smart wallets (pool data only, before the curve wallets landed; about 6 looks).** "Openers" are wallets
   buying a pool in its first 30 s, with records from earlier coins settled at g+900.
   - As an exit signal (hold past g+30 s or not): no separation by smart share. The crowd size of the open matters
     (busy opens dump harder), but that's the exits agent's lane.
   - As a pool entry (buy at g+20 s if smart openers are in by g+10 s): loses. The more smart openers, the worse:
     median at g+300 s is -38% with 6+ of them. They're snipers dumping on whoever follows. A fade can't be traded
     (no shorting) beyond not buying.
2. **Do curve wallets have persistent skill?** Yes. I split the events in time. The top fifth of wallets (10+ coins)
   in the first half kept a mean log P&L of +0.18 in the second half, and the bottom fifth -0.44 (rank correlation 0.53).
3. **Copy entries (explore2.py, 32 variants):**
   - the variants: record from all buys or post-trigger buys only, x 4 smart definitions, x k = 1, 2, 3, 5 smart buyers;
   - each entry at max(k-th smart buy, seen_ts), standard curves, at most 97%, within 30 min of the trigger, the bot's
     exit with a stop at t60+59 min;
   - **all lose:** means -3% to -19% a trade, medians around -20%;
   - the one positive mean is 30 trades with a median of -39%;
   - entries come at about 62% of the graduation price and only 57% graduate. The smart wallets bought earlier; by
     the time a follower may enter, their edge is gone;
   - positions: 3 to 40 open at once.
4. **Smart / dumb counts at the rule's own decision_ts (explore1.py, 4 definitions x 8 features, about 32 looks).**
   - Coins in the bottom quarter of smart count or known-wallet share were the worst: -6% to -10%.
   - **Fading dumb wallets fails.** Coins with more consistent losers among their buyers did *better*, not worse.
5. **Leak-free filters (explore3.py, 16 variants).** Skip a buy when a feature is under the q-quantile of the previous 3
   wallet-days' buys.
   - Means rose to about +2% against -1.4%, but every one was negative without the top 1%.
   - Week means were mostly negative. The lift came from the week of Sep 7.
   - Plain buyer count (`nbuy`) did about as well, so wallet identity adds little beyond activity.

## Report lines (discovery; finalists run day by day through exam.run, 0 errors)

```
baseline: 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
baseline (wallet days only): 871 trades on 18 days, mean -2.15% (90% -5.71 to +2.18), median +1.74%, without the top 1% -5.57%, weeks up 1/5, -18.8 stakes; P(mean<=0) 0.809 vs 0.0500 for 1 tries -> not yet
known_share_q25: 1398 trades on 29 days, mean -0.27% (90% -2.86 to +2.52), median +1.95%, without the top 1% -3.48%, weeks up 1/5, -3.7 stakes; P(mean<=0) 0.562 vs 0.0006 for 86 tries -> not yet
known_share_q25 (wallet days only): 722 trades on 18 days, mean +0.54% (90% -3.38 to +5.32), median +2.20%, without the top 1% -3.04%, weeks up 2/5, +3.9 stakes; P(mean<=0) 0.399 vs 0.0006 for 86 tries -> not yet
smart_share_q50: 1209 trades on 29 days, mean -0.82% (90% -3.11 to +1.44), median +2.02%, without the top 1% -3.58%, weeks up 2/5, -9.9 stakes; P(mean<=0) 0.706 vs 0.0006 for 86 tries -> not yet
smart_share_q50 (wallet days only): 533 trades on 18 days, mean -0.43% (90% -4.38 to +3.72), median +2.36%, without the top 1% -2.69%, weeks up 2/5, -2.3 stakes; P(mean<=0) 0.538 vs 0.0006 for 86 tries -> not yet
```

- Keep share on wallet days: known_share_q25 83%, smart_share_q50 61%.
- On days without wallet data, both keep every buy (the baseline).
- Most positions open at once: 8 for both. That's the rule's eligible buys themselves, which overlap up to 8; a
  filter only removes buys.

## Finalists (finalists.py; nothing fitted, frozen numbers)

- **known_share_q25:** skip a buy when the share of its buyers (by decision_ts) with 10+ settled coins on record is
  under the 25th percentile of the last 3 wallet-days' buys.
- **smart_share_q50:** skip a buy when the share of its buyers that are smart (10+ settled coins, mean log P&L ratio
  over 0.1) is under the median of the last 3 wallet-days' buys.

Both rebuild the wallet record on any day from qlab alone, every data day before it in order. Expect a few minutes
and ~1-2 GB over 50 days. On days without wallet files they return the rule's buys unchanged.

## Files

- `ct.py`: the exit, the record and the signals.
- `prep.py`: the day cache, and synthetic wallets with `--synthetic`.
- `run.py`: the copy rule and the position cap.
- `explore1-3.py`: the experiments above.
- `build_pool_cache.py`, `pool_openers.py`, `signal_openers.py`: the pool-side tests.
- `score.py`: the report lines above.
- Caches in `cache/` (git-ignored).
