# The quant round's final exam: the plan, fixed before round 1 (Ideas #404)

Written before any holdout day was scored. The holdout is every trigger day from 2026-09-14 to the data's end
(Oct 6). Each finalist is scored on it once, by the lead session, with `QLAB_FINAL_EXAM=1`.

## The bar

- A finalist passes when, on the holdout:
  1. the day bootstrap's P(mean <= 0) is under **0.05 / 30 = 0.0017**; 30 is the most finalists the round can
     sit across both exam rounds, fixed now so a later round can't move an earlier verdict;
  2. its mean without the top 1% is above zero and above the baseline's;
  3. for a filter (its buys are the book's own): the same holds at the bot's own look fill (`ret_look`).
- The owner's goal is **+3% a trade or more**. The report says, for each finalist, whether the holdout mean
  reaches it, beside the pass rule above.
- Each finalist's CONSERVATIVE pricing, where it has one, is scored beside it and reported. It doesn't change the
  verdict, but a finalist that passes only in its optimistic pricing is reported as such.

## Round 1 (agents finished by Nov 15 ~06:00 UTC)

| Agent | Finalists sat |
|---|---|
| exits | dead_coin, dead_coin_pop_sale, dead_coin_sale_g30 |
| filter-tape | tape_quiet_5s (its own pick; tape_quiet_10s is the same idea and isn't sat) |
| filter-ml | ml_grad_skip10, rule_quiet_frenzy |
| strat-curve | late900 |
| strat-pool | late-curve-99 stop20 tp1.7 day, late-curve-99 stop20 tp1.5 all-hours |
| strat-wild | wild_knn_look, wild_look_gbm |
| auditor | late_poll99_tp17_day (built after seeing strat-pool's; counted as try 68) |

12 finalists. Round 2 sits whatever the agents still running freeze: late-curve, replicator, pool-lp,
filter-crowd, copy-trade, skipped-coins (at most 18 more).

## Amendment (Nov 15 ~06:45 UTC, after round 1 was scored)

Round 2 sits now the 8 finalists that were frozen and committed before round 1 was scored: late-curve (2),
replicator (1), pool-lp (2), skipped-coins (2) and strat-wild's wild_early_gbm (1). filter-crowd and copy-trade are
still working and haven't been told round 1's result; their finalists, if any, sit in a round 3. The bar is still
0.05/30, which covers at most 30 finalists in all (12 + 8 + at most 10).

## Known contamination

- Before the split was made, the whole-history buy-level comparison (#400) and the weekly results of today's rule
  were read. A finalist that is only a buy-level change can't be judged by this holdout.
- Ideas.txt #203 quotes October numbers from other data that overlap the holdout's last days. filter-tape read
  it, and its choices didn't use it.
- Nobody still running is told any holdout result before round 2 is scored.

## After the exam

- The holdout's outcome files are moved out of the data folder, so the agents still running can't read them.
- Whatever passes becomes a proposal to the owner for a fresh registered paper test (forward, after the blind).
  It is never live money directly.
