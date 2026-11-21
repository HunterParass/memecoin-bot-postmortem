# Filter round 2 (Nov 21 2026, Ideas #405): improve the filter on all the old history

The owner chose this on Nov 21: "lets continue researching to improve our filter, back test it with all the data
we have at our disposal... don't stop until you're onto something." Every agent reads this first, then
`research/quant/BRIEF.md` (the traps, which still apply) and `research/quant/qlab.py`.

## What changed since round 1

- **The holdout is spent.** It was scored once (`EXAM_FINAL.md`). Round 2 uses all 48 days, Aug 10 - Oct 6, as
  research data. Set `QLAB_HOLDOUT_FROM=2099-12-31` before importing qlab: every loader then serves every day, and
  `coins()` carries the rule's outcome for all of them (`outcomes_discovery.parquet` now covers the 48 days).
- **There is no clean exam left in the old data.** So the bar below is a walk-forward over the 48 days. The final
  proof is a forward paper test on live data: registered, read once, like L99.
- **The blinding rule is unchanged.** Never read the bot's own results after Oct 17. The only other data allowed is
  `research/shadow_oct16.csv` (F, Sep 25 - Oct 16, already read): the bot's own live-recorded features at its
  decisions. Use it to check that a feature built from the old data matches what the bot recorded live.

## The filters that survived round 1's exam

These are paired with today's rule on the same buys, holdout Sep 14 - Oct 6:

| Filter (folder) | Gain a buy (90%) |
|---|---|
| quiet/frenzy: skip if the last minute had under 30 trades or over 70% buys (`filter-ml`, `rule_quiet_frenzy`) | +5.91 (+1.84 to +10.45) |
| smart / known wallets' share (`copy-trade`, `smart_share_q50` / `known_share_q25`) | +5.58 / +4.50 |
| no sell in the last 5 s (`filter-tape`, `tape_quiet_5s`) | +2.88 (-0.18 to +6.13) |
| graduation model, bottom 10% (`filter-ml`, `ml_grad_skip10`) | +2.70 (-0.38 to +5.94) |
| farmer crowd (`filter-crowd`, `crowd-farmer`) | +1.33 (+0.75 to +1.92) |

None made the rule positive alone, but several held on weeks nobody had tuned on. Round 2 starts from them.

## The bar: "onto something"

Fixed before any agent runs:

1. **Rolling walk-forward.**
   - Folds: the ISO weeks Aug 17 - Oct 5 (8 weeks).
   - For each week, choose everything (features, thresholds, weights) on the weeks before it only, then score that
     week.
   - Stitch the out-of-sample weeks together.
2. **Scored paired with today's rule on the same buys** (a skipped buy counts 0), on both `ret` and `ret_look`.
   - The stitched gain must be at least +2 points a buy, with its day-resampled 90% interval above zero.
   - It must be positive in at least 6 of the 8 folds.
   - It must keep at least 50% of the buys.
3. **It must be computable live.** Every feature must come from data the bot has at its decision, or can record
   cheaply. Say which, and the RPC credits a month.
4. **It must agree with F where F holds the feature.** The direction must be the same on F's buys.

A filter that clears 1-4 goes to the owner as a proposal: a registered forward paper test, frozen and read once.
That test is the only proof. A walk-forward over 8 folds can still be luck. Every agent counts its variants.
