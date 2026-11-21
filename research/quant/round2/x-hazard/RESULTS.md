# x-hazard: when to sell a buy that is turning into a never-graduate (buy/sell round 2, Ideas #406)

The curve phase after the buy: from the buy at 85% until graduation or the 2 h time stop. All 48 days, Aug 10 -
Oct 6 2026 (`QLAB_HOLDOUT_FROM=2099-12-31`), today's rule's 2,835 eligible buys, 2,446 of them in the 8 folds
(ISO weeks Aug 17 - Oct 5). Scored by `EXITS_ROUND2.md`'s bar: a rolling walk-forward (each week's settings and
models from the weeks before it only), stitched, paired with today's rule (no curve stop, the hybrid exit) on the
same buys through round 1's simulator (`exits/exitsim.py`). Every decision uses trades up to that moment and fills
2 s later at the audited costs. Nothing after Oct 6 was read except F (`research/shadow_oct16.csv`, Sep 25 - Oct 16,
allowed and already read). No exposure to log.

## The short version

1. **Nothing clears the bar.** No curve rule gains +1 point a buy with its 90% interval above zero, on both `ret`
   and `ret_look`, in 6 of 8 weeks. There is no `candidate.json`.
2. **The best change detector is a Bayesian online changepoint detector (BOCPD) on the curve's net flow:** sell
   when a sudden selling regime starts (P(a change in the last 30 s) >= 0.5 and the new regime's mean <= -4 SOL
   per 5 s). The walk-forward chose this same setting in all 8 weeks. Paired gain **+0.66 a buy** (90% -0.26 to
   +1.61), 6 of 8 weeks, +1.12 without the top 1%; on `ret_look` +1.19 (+0.24 to +2.11), 7 of 8. It sells 311 of 409
   never-graduates (+22 points each) and 130 of 2,037 graduates (-40 points each). It fails on `ret` (the interval
   crosses zero, the gain is under +1), and on the buys r2-nevergrad's filter A keeps it is worth only +0.18. It is
   also fragile: its alarm usually lasts one 5-s step, so deciding every 10 s instead gives +0.13 or +0.67
   depending on which half of the steps is kept. Buying the coin back when a buying regime starts does not help
   (+0.47 to +0.57).
3. **The insider alarm (#179) loses.** As built (the top-10 holders at the buy sold 10% of their bags): -0.64 a
   buy; walk-forward over 90 settings: -0.42; on F, the bot's own live watch-mode records: **-5.5 a buy**
   (it fired on 173 of 1,046 graduates, in their dip before graduating). The biggest holders sell into the climb of
   good coins too (20% of graduates).
4. **The hazard models only work as a filter in disguise.** The strongest (boosted trees, "what holding is worth
   over selling now", with who held the coin at the buy): +1.94 a buy, but only 5 of 8 weeks, the interval crosses
   zero, it sells 44% of all buys **5 s after the buy**, and all of its gain is on the buys filter A would skip
   (+10.7 a buy there, **-1.8** on the buys A keeps). Using only what happens after the buy (the model's risk must
   have risen since the buy): about 0.
5. **Why:** on a bonding curve the price *is* the net flow, so anything seen after the buy is seen in the price,
   and by then the money is gone. Among the buys still on the curve at 30 s, 1, 2, 5 and 10 min, the price path
   alone tells never-graduates from graduates as well as everything else together (AUC 0.65, 0.70, 0.73, 0.81, 0.84;
   the flow, the holders' selling and who held the coin add 0.00-0.02). A never-graduate sold 5 s after the buy is
   worth +83 points; at 1 min +58, at 5 min +29. Half of them lose 82% in a single 5-s step. At every age and price level, the coins still on the curve
   are a mix whose sale is worth about what holding them is (the survival table, section 2). Selling a graduate
   costs -13 to -16 points right after the buy, and **-40 to -50** when a rule sells it in its dip (the dip plus its
   lost gain), not the ~+10-13 the brief expected.

What the bot should record for a later, registered study is in section 6 (no RPC credits needed).

## 1. The bar check

| rule (walk-forward unless fixed) | gain a buy, `ret` (90%) | weeks + | w/o top 1% | `ret_look` (90%) | weeks + | never-grads sold / gain each | graduates sold / cost each | clears? |
|---|---|---|---|---|---|---|---|---|
| dead-coin sale (round 1: 0.3x for 3 min), fixed | +0.18 (+0.06 to +0.29) | 6/8 | +0.18 | +0.17 (+0.06 to +0.29) | 6/8 | 370 / +1.9 | 9 / -29 | no (under +1) |
| insider alarm as built (#179), fixed | -0.64 (-2.41 to +1.10) | 3/8 | +0.93 | +0.01 | 4/8 | 343 / +35 | 421 / -32 | no |
| insider alarm, 90 settings | -0.42 (-1.38 to +0.55) | 3/8 | +0.37 | +0.03 | 4/8 | 311 / +20 | 168 / -44 | no |
| CUSUM on the net flow, 42 settings | +0.41 (-0.44 to +1.29) | 5/8 | +0.87 | +0.96 (+0.14 to +1.85) | 6/8 | 342 / +19 | 116 / -47 | no |
| **BOCPD on the net flow, 16 (28) settings** | **+0.66 (-0.26 to +1.61)** | **6/8** | **+1.12** | **+1.19 (+0.24 to +2.11)** | **7/8** | 311 / +22 | 130 / -40 | **no** (`ret` under +1, interval crosses 0) |
| BOCPD + the dead-coin sale | +0.68 (-0.24 to +1.61) | 6/8 | +1.13 | | | 379 / +19 | 135 / -40 | no |
| BOCPD both ways (buy back on a buying regime or a recovery), 21 | +0.66 (-0.26 to +1.61): every week chose no buy-back | 6/8 | +1.12 | | | | | no |
| time on the curve, price still at the entry (landmark), 48 | +0.07 (-0.91 to +1.21) | 3/8 | +0.71 | +0.24 | 3/8 | 82 / +80 | 406 / -16 | no |
| hazard, post-buy only: P(never graduates) risen since the buy | -0.13 (-1.57 to +1.12) | 2/8 | +0.68 | -0.08 | 2/8 | 107 / +50 | 170 / -33 | no |
| hazard, post-buy only: value of holding (linear) | +0.13 (-0.93 to +1.15) | 4/8 | +0.81 | +0.56 | 5/8 | 211 / +31 | 429 / -14 | no |
| hazard, all features: value of holding (trees) | +1.94 (-0.37 to +4.14) | 5/8 | +3.05 | +1.39 (-0.68 to +3.43) | 5/8 | 213 / +79 | 866 / -14 | no; a filter in disguise |
| hazard, all features: P(never graduates) (trees) | +1.09 (-0.78 to +3.10) | 2/8 | +1.98 | +0.61 | 2/8 | 230 / +62 | 866 / -13 | no; a filter in disguise |

Today's rule on the 8 folds (the simulator's hybrid): -3.35% a buy (`ret`: -4.05 on the same buys); graduates
+12.7, never-graduates -84.2. Over all 48 days the simulator gives -3.12 against `ret`'s -3.69, 81% of buys within
5 points; the never-graduates agree (-84.2 against -83.8), the gap is `ret`'s conventions on graduates (round 1,
section 1). Both sides of every pair use the simulator.
`ret_look` here: the same sales, priced from the bot's look; a sale decided before the look could have bought
moves to the first decision after it. Full lines: `out_final.txt`; every variant: `out_variants.csv`, `out_run.txt`.

Two more checks beside the bar:

- **A same-share random sale.** In each day, the rule's number of sales go to random buys of that day, each at one
  of the rule's sale ages. This is not a zero: a buy still on the curve 5 minutes after the buy is likely a
  never-graduate, so a random sale at a late age already gains. BOCPD: random +0.19 (95th percentile +0.98), p 0.16.
  CUSUM p 0.29, the dead-coin sale p 0.50 (its +0.18 is mostly "still on the curve after 3 minutes"). Only the
  "filter in disguise" hazard models beat it clearly (p 0.000), because their skill is the filter's.
- **Beside r2-nevergrad's filter A** (its out-of-sample skips, `nevergrad/cache/candidate_rows.parquet`): every rule's
  gain sits on the buys A skips. On the 1,714 buys A keeps: the dead-coin sale +0.18, BOCPD +0.18, CUSUM -0.10, the
  insider alarm -0.49, the trees -1.82. If the filter goes in, a curve exit is worth +0.2 at best.

## 2. What the curve after the buy looks like (hindsight, never a rule)

`out_explore.txt`, `out_oracle.txt`, `out_survival.txt`.

- **The never-graduates crash fast and in blocks.** Under half the buy price: a quarter within 75 s of the buy,
  half within 200 s. The median one's worst 5-s step takes it to 0.18x of the step before.
- **The top holders give little warning.** In 210 of 463 never-graduates the top-10 holders at the buy had sold 10%
  of their bags before the biggest fall (median 215 s ahead), but at the moment they reach 10% the price is already
  at a median 0.52x of the buy (over all never-graduates where it happens).
  In 486 of 2,372 graduates the top-10 sold 10% on the curve too (at a median 0.90x, their dip).
- **The value of a never-graduate sale decays fast.** Selling every never-graduate and nothing else:
  5 s after the buy +13.9 points a buy (+83 each), 30 s +11.6, 1 min +9.8, 2 min +7.9, 5 min +4.9, 10 min +3.2.
- **The survival table.** For the buys still on the curve at each age, by the price then: the share that never
  graduates rises with the age (17% at 5 s, 25% at 1 min, 49% at 5 min, 65% at 10 min), and selling all of them is
  worth between -1.1 and +0.8 points a buy in every cell. The death risk and the sale's value fall together.

  | age | still on the curve | never graduate | selling them all (a buy) | a never-grad sold | a graduate sold |
  |---|---|---|---|---|---|
  | 5 s | 2,437 | 17% | -0.79 | +78 | -17 |
  | 1 min | 1,647 | 25% | -0.52 | +59 | -20 |
  | 2 min | 1,273 | 32% | -0.13 | +47 | -23 |
  | 5 min | 838 | 49% | -0.15 | +29 | -29 |
  | 10 min | 633 | 65% | -0.18 | +19 | -37 |
  | 30 min | 499 | 82% | -0.87 | +6 | -51 |

- **The jackpots decide the weeks.** The top 1% of buys (25 buys, +226% to +1,209%) include slow coins: one stayed
  on the curve 95 minutes, dipped to 0.69x, and made +1,209%; another 56 minutes. Every rule that sells slow or
  dipping coins sells one of them sooner or later (the Oct 5 week is -7 to -13 for most hazard models because of
  that one coin). `out_jackpots.txt`.

## 3. What was tried

Every rule decides on a 5 s grid after the buy (`xh_panel.py`: 845,120 decision rows), from the trades up to then.

### The insider alarm (Ideas #179)

The largest holders at the buy (top 1, 3 or 10 by tokens held, from every curve trade since the coin's creation)
have sold a share (10-80%) of their bags since the buy, optionally only after 60/120 s and only under the entry
price: 90 settings. As built it is -0.64; the best walk-forward -0.42; the best single setting in hindsight +0.58.
On F the bot's own watch mode recorded when it would have fired (`alarm_at_s`, `alarm_px_frac`): selling there is
-5.5 a buy (-5.3 from 120 s), on 1,242 closed trades (`out_f.txt`). Keep it off.

### CUSUM and Bayesian online changepoint detection on the flow

- **CUSUM** of the net SOL sold on the curve per 5 s, less a drift k (0-6 SOL), alarm at h (5-40 SOL): 42 settings.
  The walk-forward picks a large drift (k 3-6): it reacts only to fast selling. +0.41.
- **BOCPD** (Adams and MacKay 2007): the run-length posterior of a Gaussian flow regime (known noise 3 SOL per 5 s,
  prior on the regime's mean N(0, 5^2), hazard 1/30 or 1/120 per step, run lengths to 10 min); alarm when P(run
  length under 30 s) passes 0.5 or 0.8 and the regime's posterior mean is under -0.5 to -12 SOL per 5 s: 28 settings.
  The walk-forward picked lambda 30, p 0.5, mean <= -4 in all 8 weeks. +0.66.
- On a bonding curve the net flow is the price, so both are fast price-drop detectors. They beat round 1's plain
  stops because they react to the speed of selling, not the level. They sell never-graduates at a median 0.29x of
  the buy (today's 2 h sale gets ~0.08x), and graduates in a median 0.75x dip.
- **BOCPD's robustness** (`xh_robust.py`, not new variants): a 7 s fill instead of 2 s: +0.70. But its alarm is
  transient (72% of first alarms last a single 5-s step), so the decision grid matters: every 10 s on the even
  steps +0.13, on the odd steps +0.67. A live, trade-by-trade version could land anywhere in that range.
- **Both ways** (`xh_switch.py`, 21 combinations added after the one-way results): sell on a selling regime
  (mean <= -1, -2 or -4 SOL per 5 s) and buy back on a buying regime (mean >= +1, +2, +4) or when the price is back
  to 0.8-1.0x the entry, at most 3 times a coin, every round trip charged. The buy-backs save a little on the
  graduates sold in a dip (-2.15 -> -1.86 points a buy) and lose more on the never-graduates' dead-cat bounces
  (+2.81 -> +2.24 to +2.57). Every week chose "no buy-back"; fixed buy-back settings: -0.02 to +0.57.

### Hazard models (discrete-time logistic hazard / landmarking)

Refitted at every fold on the weeks before it; the threshold chosen on the last 30% of those weeks' days with a
model fitted on the first 70%; the fold scored with a model refitted on all the earlier weeks. Rows: every 5 s for
the first 2 min after the buy, then every 30 s, to 1 h; each buy weighs the same.

- **Targets:** "never graduates" (P(death | still on the curve now), a landmark model; sell when it passes the
  break-even at the current price, `(R_grad - sale) / (R_grad - R_never)`, plus a margin), "the price halves in the
  next minute and the coin never graduates" (the hazard of the sudden death in the next minute), "what holding is
  worth over selling now" (a regression), and "risen since the buy" (the never-graduate model, alarming only when
  its P has risen 0.05-0.3 since the first decision: the post-buy information alone).
- **Features:** the price (x, the high and low since the buy, the drawdown, time under the entry, time at the level),
  the flow (net SOL over 30/60/120 s and since the buy, buys and sells in a minute, time since the last buy and trade,
  the biggest sale in a minute), the holders' selling since the buy (top 1/3/10 bags sold, in the last minute, all
  holders at the buy, how many of them sold in a minute) and, in the "all" set, who held the coin at the buy (the
  first 20 buyers' bags sold, the top-10 share, churn, number of holders).
- **Models:** ridge logistic / ridge regression and boosted trees (LightGBM, 120 trees of 15 leaves).
- **Read:** the models that work sell early on the information already there at the buy; that is the filter's job
  and the filter round has it (filter A). With post-buy information only, nothing is left. The 60-s crash hazard
  fires too late to save much (+0.1 to +0.4 at its best linear thresholds; the trees -0.23 to +0.41, 1-3 of 8
  weeks). The trees' "risen since the buy": -0.11 to +0.89, 2-3 of 8 weeks.
- **Why the post-buy features add nothing** (`xh_auc.py`, a diagnostic): among the buys still on the curve at a
  given age (all 48 days), leave-one-week-out AUC for never graduating:

  | age | buys on the curve | never graduate | price path only | + flow | + holders' selling | + who held at the buy |
  |---|---|---|---|---|---|---|
  | 30 s | 2,308 | 20% | 0.650 | 0.663 | 0.662 | 0.669 |
  | 1 min | 1,896 | 24% | 0.695 | 0.691 | 0.686 | 0.678 |
  | 2 min | 1,467 | 32% | 0.730 | 0.740 | 0.737 | 0.734 |
  | 5 min | 968 | 48% | 0.810 | 0.820 | 0.810 | 0.810 |
  | 10 min | 725 | 64% | 0.842 | 0.845 | 0.843 | 0.844 |

  (best of the ridge logistic and the trees; `out_auc.txt` has both.) The price is nearly a sufficient statistic,
  and the price is what round 1's stops already used.

### The time on the curve (landmark sale)

Sell a buy still on the curve at age A (30 s - 5 min) while its price is at least X times the entry (0.95-1.1),
checked once at A or from A on: 48 settings, added after reading the survival table. +0.07 walk-forward: each week
picks a different setting. The best single setting in hindsight (+1.31: checked at 3 min, at the entry or over)
leans on two bad weeks (Sep 7 +3.8, Sep 14 +6.1), and its neighbours swing from -5 to +7 a week.

## 4. Variants: 361, all counted

| family | settings | walk-forward procedures |
|---|---|---|
| fixed references (dead coin, #179 as built, #179 from 120 s) | 3 | - |
| insider alarm | 90 | 1 |
| CUSUM (24, widened to 42 after the first choice sat at the grid's edge) | 42 | 2 |
| BOCPD (16, widened to 28) | 28 | 2 |
| landmark sale | 48 | 1 |
| hazard, linear: never-graduate (15), value (15), next-minute crash (24: two threshold grids), risen (12), and a first never-graduate run whose thresholds were quantiles of training rows (6; it only fired on dead coins: replaced) | 72 | 16 |
| hazard, trees: never-graduate (15), value (15), crash (15), risen (12) | 57 | 12 |
| BOCPD both ways (buy-backs) | 21 | 1 |
| **total** | **361** | |

Each hazard threshold was also read held fixed over the 8 folds (in `out_variants.csv` as `name@threshold`; the
first tree runs logged only their walk-forward): they are inside the counts above. The AUC table and the
robustness checks are diagnostics, not rules. At 361 tries, even a rule that barely cleared +1 would mean little;
none did.

## 5. Live computability (for the record)

- BOCPD and CUSUM need the curve's net SOL flow every 5 s: the PumpPortal trade stream the bot already holds for
  its positions (each trade carries the SOL and the virtual reserves), or the curve account's reserves. No RPC
  credits. The decision on each trade, or every 5 s, then a sale 2 s later.
- The holders' selling needs every trade with its wallet since the coin's creation (the tape keeps the last 300), or
  the insider alarm's RPC snapshot of the largest accounts (built: one `getMultipleAccounts` per poll).
- The hazard models need both, plus who held the coin at the buy (the filter's data).

## 6. What the bot should RECORD (report-only; for a later registered study)

1. **The curve tape of every buy, from the buy to graduation or the time stop** (each trade's time, wallet, side,
   SOL, tokens and the reserves after it), in the journal, not only the last 300. And, if the stream allows, the
   same for every coin the look decided on (bought or not), to 30 min after the decision: it doubles the sample.
   Cost: no RPC credits (PumpPortal's websocket); about 100-1,500 rows a coin.
2. **The insider watch's whole series**, not only its first alarm: the largest accounts' combined balance at each
   poll since the buy (it already polls every 10 s in watch mode; transfers show there, which trade data misses).
3. **BOCPD's would-be sale, in watch mode** (like #179's watch): the run-length statistic and the regime mean each
   5 s and on each trade (its alarm lasts one step: the grid matters), and the time and price at which "lambda 30,
   P >= 0.5, mean <= -4 SOL per 5 s" would have sold. Read once,
   registered, at ~300 closed buys: the forward check of +0.66 / +1.19, which this data could not settle.
4. **The price 2 s after each would-be decision** (the fill), so a later study can price any curve sale exactly.

Worth watching, not building: BOCPD (3). Not worth more work: the insider alarm as a sale, the time-on-curve sale,
post-buy hazard models. The dead-coin sale (+0.18 here, +0.25 in round 1) stays the only small, steady curve gain.

## 7. How likely is it to hold live

BOCPD's direction (selling a sudden dump early beats holding to the 2 h stop) is probably real, but its size here
(+0.66, +0.18 after filter A, +0.13 to +0.67 with the decision grid shifted) is inside the noise of 361 tries and 8
weeks; I would expect +0 to +0.5 a buy live, and less once a never-graduate filter is in.

## Files

- `xh_data.py`: the cache (eligible buys, one scan of the pools, exitsim's coin dicts, wallets).
- `xh_panel.py`: the decision panel (features at each 5 s decision; the 2 s fill; today's result).
- `xh_eval.py`: the paired score, the day-resampled interval, the random-sale null.
- `xh_rules.py`: the insider alarm, CUSUM, BOCPD, the hazard models.
- `xh_run.py`: every walk-forward (`simple`, `simple2`, `landmark`, `hazard`, with `--look`).
- `xh_combine.py` (with the dead-coin sale, beside filter A), `xh_final.py` (the bar check: `out_final.txt`).
- `xh_switch.py`: BOCPD both ways (buy-backs). `xh_robust.py`: BOCPD's grid and fill checks.
- `xh_explore.py`, `xh_oracle.py`, `xh_survival.py`, `xh_auc.py`, `xh_jackpots.py`, `xh_f.py`, `xh_check.py`:
  reading only.
- `out_*.txt`, `out_variants.csv`: every line. `cache/` (git-ignored): rebuilt by `xh_data.py`, `xh_panel.py`
  (~10 min).
