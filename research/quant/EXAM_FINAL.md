# The quant round: the final read (Nov 15 2026, Ideas #404)

Fourteen agents worked from about 04:00 to 07:30 UTC, on the old history (Aug 10 - Oct 6, before the blind):

- seven local lanes, the first ones launched;
- a red-team auditor;
- late-curve, replicator and speed;
- pool-lp, run locally;
- copy-trade and skipped-coins, as cloud sessions.

They tried about 2,300 variants in all on the discovery days (before Sep 14). 25 frozen finalists sat the exam on
the holdout (Sep 14 - Oct 6, 19 days), in three rounds under one bar (`EXAM_PLAN.md`, fixed before round 1).

## The answer

- **No finalist passed. None reached the owner's goal of +3% a trade with any confidence.**
- **The holdout was a hard stretch.** Today's rule lost -6.08% a buy there (-1.71% on discovery).
- **Every big discovery number shrank to about zero on the hidden weeks:** +7.6% went to -0.6%, +9.1% to -1.7%,
  +3.9% to -1.5%. The same happened to rules that passed every stress test, reproduced in two or three independent
  builds and showed no leak under audit. Five weeks of history can't tell luck from skill at these sizes.

## The closest to a result

| Finalist | Discovery | Holdout | Holdout without its top 1% | Holdout weeks | Read |
|---|---|---|---|---|---|
| strat-wild **wild_early_gbm** (a model at 120 s after the scanner first sees a coin) | +5.53% (516) | **+3.40% (488)** | +0.04% | +2.1 / +2.1 / +7.2 / +2.6 | The only finalist up in all 4 hidden weeks. But a few jackpots carry its mean, and P(mean<=0) is 0.11. A lead, not a proof. |
| skipped-coins instant_pool_pos (instant graduates bought in the pool) | +27.9% in-sample, +4.55% walk-forward | +3.74% (1,012) | -3.08% | -0.8 / +14.8 / -1.8 / -13.4 | One good week. Jackpot-driven. |
| auditor late_poll99 (the 5-s look at 99%) | +7.62% (601) | -0.61% (330) | -1.87% | +3.1 / -14.0 / +8.6 / -1.0 | The most robust on discovery; break-even on the holdout. |
| pool-lp drained-pool scalp (x<=23) | +3.28% (269) | +0.87% (211) | +0.06% | -0.2 / +0.1 / +0.4 / +6.8 | Small and steady, but worth ~0.01 SOL a day. |

## The filters that held relative to today's rule

These are paired with today's rule on the same buys, so a gain here is real:

| Filter | Gain a buy on the holdout (90%) |
|---|---|
| filter-ml rule_quiet_frenzy (skip a buy whose last minute had under 30 trades or over 70% buys) | +5.91 (+1.84 to +10.45) |
| copy-trade smart_share_q50 / known_share_q25 | +5.58 (+1.99 to +9.73) / +4.50 (+1.57 to +8.08) |
| filter-crowd crowd-farmer (skip coins mostly held by recent buyback farmers) | +1.33 (+0.75 to +1.92) |
| exits dead_coin (sell a coin stuck 70% under the buy for 3 minutes) | +1.26 (+0.49 to +2.10) |

They cut losses. None turns today's rule positive: the best kept set is still -0.37% a buy on the holdout.

## Why the market may differ now

- **Fewer coins sit at 99%.** pump.fun's Oct 8 change lets a curve's finishing buyer buy straight into the new
  pool. In a 37-minute sample of today's chain, 3 of 11 curves stayed open after the slot that reached 99%, against
  46% in the data (the speed agent; mechanism only).
- **The buyback agent finishes about 20 s sooner since Nov 4.**

Every rule here is built on the old mechanics.

## What this round leaves behind

- **The tools:** a tested lab (`qlab.py`), an exam runner (`exam.py`), every agent's code and RESULTS.md, and the
  auditor's AUDIT.md. Any later idea can be checked the same way in minutes.
- **Two leads for a forward paper test.** That's the owner's decision; neither is a proven edge.
  - wild_early_gbm;
  - the 5-s late-curve rule. The speed agent says it runs on the bot's current feed and buy path.
- **Proven loss-cutters for today's rule:** quiet/frenzy, the farmer crowd, the copy-trade shares, dead_coin. They
  reduce losses; they don't make it pay.
- **Blinding:** every day scored is before Oct 17, and no exposure was logged. The holdout's outcome files were
  deleted from the data folder after the exam (they can be rebuilt with `QLAB_FINAL_EXAM=1`).
