# The regime study: hypotheses, written before any state was scored (Nov 22 2026, ~18:30 UTC)

The owner said "Study" (Nov 22). The question: today's rule made -3.69% a buy on Aug 10 - Oct 6, +9.36% on Oct 7 -
16 and about -5% since Oct 17 (test T). Is there something the bot can measure before a day, or at its decision,
that tells a good stretch from a bad one?

This file is committed before `rg_score.py` joins any state variable to an outcome. Every number below is a rule,
not a result. What was already known when it was written:
- the weekly means of the rule on the old 48 days (-1.5 / -2.4 / -2.4 / -5.2 / +7.2 / -14.9 / -12.2 / -1.7 / +7.3);
- the fresh days' +9.36% (Oct 7 - 16) and test T's -5.0% (Oct 17 - Nov 15);
- mechanism counts a day of the 58 days (coins crossing 60%, graduations, coins at 85%): no outcome;
- the earlier failures: filter-ml's market-state features (#404: nothing stable on Aug 10 - Sep 13), the night
  test, the slow-market skip P (#157), the weekend test W (#156), busy coins V, levels, slots.

So the regimes' dates are known. A variable that happens to line up with three regime switches will look good.
That is why the nulls below keep the series' own persistence.

## The data and the buys

- `QLAB_DATA=/home/user/claudebot-combined`, `QLAB_HOLDOUT_FROM=2099-12-31`, `QLAB_FINAL_EXAM=1` (only to unlock Oct 7 -
  16; the fresh test is spent). No row on or after 2026-10-17 is read; the scripts refuse it.
- The buys: today's rule, the certification's eligible buys (`coins()['eligible']`), `ret` and `ret_look`, 58 days.
- Folds: the ISO weeks of Aug 17, Aug 24, Aug 31, Sep 7, Sep 14, Sep 21, Sep 28, Oct 5 and Oct 12 (9 scored weeks).
  The week of Aug 10 is training only. Missing days: Aug 13, Sep 4-8, Sep 19-20, Oct 2-3.

## The state variables (each from data before the decision)

"Rule-like" coins: standard curves (k60 within tolerance) that reached 85% within 2 h of their first 60% and did
not complete within 15 s of it (the rule can only buy those). A graduate's facts count from the time they are known.

| name | what | known at |
|---|---|---|
| `trig` | coins crossing 60% that did not complete in the same second (organic triggers), a count | t60 + 1 s |
| `gs` | graduation share: rule-like coins whose 2 h after 85% has ended, the share that graduated in it | t85 + 2 h, or g |
| `hold` | median pool price at g+300 s over the graduation price, rule-like graduates (price: old data only) | g + 300 s |
| `own` | the rule's own result: mean `ret` of its eligible buys closed in the window | each buy's exit |
| `crowd` | median count a rule-like graduate of wallets that bought its curve at 80%+ of the graduation price in the 10 min before g and sold in its pool in g..g+294 s | g + 294 s |
| `alast` | median offset after g of the buyback agent's last pool buy (its PDA), rule-like graduates | g + 600 s |
| `farm` | share of standard graduations created less than 60 s before they completed (farmed) | g |
| `pbuy` | median SOL a rule-like graduate of pool buys by wallets other than the agent in g..g+294 s | g + 294 s |
| `wkend` | Saturday or Sunday (UTC) | always |

Search-only extras: `grads` (all standard graduations, a count), `speed` (median g - t85 of rule-like graduates),
`crowd_sol` (the crowd's pool sale SOL in g..g+294 s), `openx` (the first pool swap's price over the graduation price),
`insta` (share of standard graduations completing within 1 s of their first 60%).

Windows: `day` = the previous UTC day; `24h` and `6h` = the 24 or 6 hours before each buy's decision. A window counts
only loaded hours; under half loaded gives no value, and a buy with no value is kept (traded).

## The primary hypotheses (k = 10, one pre-stated rule each, day level)

Each is "trade only when": skip a day whose previous day is on the bad side of the cut. The cut is the bad-side
third of the variable over all earlier days (the expanding training window, before each fold's week). Nothing in
the cut uses an outcome.

| # | variable | good side | why |
|---|---|---|---|
| H1 | `gs` | high | non-graduates are the rule's big loss (-80% a buy) |
| H2 | `hold` | high | graduates holding up in the pool is the other half of the trade |
| H3 | `own` | high | the rule's own results persist (the regime is real and visible to the bot) |
| H4 | `trig` | high | a busy market brings buyers into the pools |
| H5 | `crowd` | low | the late-buyer crowd sells into the buyback ahead of the bot |
| H6 | `alast` | late | more agent buys left after the bot's 294-306 s sale |
| H7 | `farm` | low | farms soak up the buyback flow and crowd out organic coins |
| H8 | `pbuy` | high | outside demand in the pool's first five minutes |
| H9 | `wkend` | weekday | the live-window LEAD (weekends -6.7 points, Oct 2 - Nov 13: logged) |
| H10 | composite | high | the mean of H1-H8's z-scores (each on the training days, in its good direction) |

## The score (the amended bar's style)

- **Lift**: the kept buys' mean minus all buys' mean, points a buy, stitched over the 9 scored weeks; per fold too.
  On `ret` and on `ret_look`.
- Reported beside it: the 90% interval of the stitched lift (whole days resampled), the lift without the top 1%,
  the kept share, the kept buys' own mean.
- **Two nulls, each re-running the whole selection** (cuts from the permuted training states):
  - N1, day shuffle: every day's states replaced by another random day's (all variables together, hours kept),
    2,000 draws. This is the "same-share random day skip".
  - N2, circular shift: the states shifted against the outcomes by k calendar days (k = 7 .. L - 7, wrapping), so
    the state keeps its own persistence. About 55 shifts: its p can't go under ~0.018.
- **A hypothesis HOLDS** when: the stitched lift is +2 points or more; its 90% interval is above zero; N1's p < 0.05 /
  10; N2's p is its smallest possible value (no shift beats it); it is positive in 6+ of the 9 folds; 50%+ of buys are
  kept; the lift on `ret_look` is positive; the lift without the top 1% is positive.
- With 58 days and about three regime switches, even a holding hypothesis is a lead for a forward paper test, not
  proof.

## The small search (counted)

Every variable (9 + 5 extras = 14, `wkend` once) in every window (day, 24h, 6h) with two cut styles (absolute: the
expanding window's quantile; relative: the trailing 14 days' quantile), the direction and the skip share (1/4, 1/3,
1/2) chosen on the training folds by the training lift. 13 x 3 x 2 + 1 = 79 variants, plus the 10 primary: 89. The
search's best is judged against the best of the same 89 in every null draw (a family-wise null).

## Diagnostics (no verdict)

- Persistence: the correlation of a day's mean with the previous day's and the previous week's.
- The ceiling: the lift of a skip of the worst third of days known in advance (an oracle), and of the previous
  day's own mean (H3 at its simplest).
- Power: how often the walk-forward finds a real regime signal of that size, by simulation.

## After Oct 17 (mechanism only)

No outcome after Oct 16 is computed. For each candidate, what the bot's doctor (crowding watch D, the buyback's last
buy), the earlier mechanism studies (boosted graduations a day) and streppy/solana-pump-open's README counts (already
logged) say about the state since Oct 17, and what the candidate rule would have done there. `gs`, `hold` and `own`
are outcomes of the rule's coins after Oct 17: they stay blinded.
