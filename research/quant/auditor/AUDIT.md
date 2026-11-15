# The quant round's red team (auditor), Nov 15

What this is: every agent's code read for leaks, and each agent's most striking claim re-checked with my own code
(this folder), on discovery days only. QLAB_FINAL_EXAM was never set; no holdout day was read. The rounds ran from
04:41 to ~06:50; this file grew a section each round, and the newest is at the end. This summary is current.

## Ranked: how much each finding could inflate a reported result

| # | agent | finding | inflates by | status |
|---|---|---|---|---|
| 1 | strat-pool | its CANDIDATE (late-curve-99 stop20 tp1.7 day, +4.01%): failed buys free, unpriced graduates dropped, 3 gap coins kept by a later TP (R3.1) | +1.3 points: conservative +2.68% (P 0.044 for 67 tries), not a candidate | gap bug fixed; conservative line added |
| 2 | strat-pool, pool-lp | "today's exit" held at 1.1x the ENTRY; the bot holds at 1.1x the GRADUATION price | ~+1 point a trade on every TODAY-exit line (R0 -0.93% vs the book's -1.71%) | strat-pool fixed (R7 kept, counted); pool-lp fixed |
| 3 | all filters (qlab) | the book prices 44% of buys before the bot's look; timing features can keep the early-priced buys (C1) | up to +4 points a buy on the earliest tenth | qlab ret_look added; exam scores filters on both |
| 4 | exam.py | every finalists.py ran in one interpreter; same-named helpers (poolsim) clash | a finalist scored on another agent's module, or every day failing | fixed: a subprocess per agent |
| 5 | strat-wild | knn_look (+9.09%) and look_gbm (+6.17%): no leak, reproduced exactly; 2% and 20% of label shuffles reach them | the claims' significance; 29% of kNN trades at night | not a leak; likely luck |
| 6 | exits | finalists chosen on all discovery; the pop sale and the g+30 sale lose on the check weeks | pop sale +1.92 all discovery, -1.32 on the check weeks | reporting; dead_coin real but +0.22 |
| 7 | filter-tape, filter-crowd | finalists from wide screens scored with tried=1 (tape), walk-forward lines at tried=1 (crowd) | the bar only; filter-tape's effect re-checks (+2.0 points, random-skip p 0.002) | tape fixed (1,030 tries) |
| 8 | strat-pool, late-curve, replicator, pool-lp | the buyback agent's wallet picked from the whole 15-min window | small, unknown sign; live the signer or burn tags it | open, noted for the exam |
| 9 | strat-wild, exits | a missing pool price takes a later swap (up to 15 s / the first swap) | tiny (9 of 426 kNN graduates) | open |
| 10 | all pool pricers | qlab's pool px is a swap's average price, not the price after it (skipped-coins' finding) | ~1% a swap on ordinary pools; 3x after instant graduates' creator buys | the 5-s finalist re-checked: +7.22% |
| 11 | filter-ml | closed-trade features count a trade at exit_ts; its `ret` needs the g+300 price, up to ~60 s later | tiny | open |
| 12 | strat-curve | the race cut drops entries using g | deflates (raced trades average +15.9%) | open, conservative |

Nothing found is a hard leak that turns a loser into a winner. Every feature and label I rebuilt from qlab matched,
mostly to ~1e-8: strat-wild's events and look features, strat-pool's 10 trades by hand, filter-tape's quiet rule to
+0.3 points, exits' dead_coin to +0.03.

**The round's strongest line came out of the audit** (R5-R7): strat-pool's rule on the bot's own 5-s scanner clock,
frozen here as `late_poll99_tp17_day`. It makes +7.62% on 601 trades, conservative +6.64%, P 0.000 for 68 tries,
and it holds through every stress below. Its holdout is the exam's.

## Cross-cutting

**C1. The book's entry is often not the bot's look (affects every filter's `ret`).** qlab's `ret` is priced at the
shadow book's `entry_ts`, which is before `look_ts` on 44% of eligible buys. `research/quant/auditor/entry_gap.py` reprices each
buy at the look's own fill (the curve 2 s after look_ts, same exit):

| entry_ts - look_ts | buys | book ret | at the look's fill |
|---|---|---|---|
| < -60 s | 140 | +4.51% | +0.42% |
| -60..-15 s | 308 | -1.70% | -3.68% |
| -15..-2 s | 230 | +0.39% | +0.76% |
| -2..+2 s | 134 | -6.92% | -6.74% |
| +2..+15 s | 270 | +3.00% | +3.60% |
| +15..+60 s | 311 | -3.68% | -2.68% |
| > +60 s | 151 | -9.08% | -6.26% |
| all | 1,523 | -1.58% | -1.67% |

On average it washes out (-1.58 vs -1.67), so the baseline is fair. But a filter correlated with the gap (for example
look_wait_s, at85_to_D_s, relooks, wait85_s, or any "time since 85%" at decision_ts, which is entry_ts - 2 when the
entry came first) can keep the early-priced buys and gain up to ~4 points on the book that no live look could earn.
Fix: qlab could add `ret_look` (the same exit, entered at fill_curve(look_ts)), and every filter finalist could report
its gain on both. A timing feature is suspect until it does.

**C2. Positions and the night.** The baseline is daytime buys with the bot's 2 slots. strat-wild's finalist
(knn_look, finalists.py:119) buys at night and holds up to 5 at once. strat-pool's B/C/D families hold up to 18. The
exam prints the most open, but a mean at 5-18 positions is a different product. Each agent should report the 2-slot
line beside the line with no cap, the way strat-curve's run.py does.

## Per agent

### strat-pool (research/quant/strat-pool/)

1. **The hybrid bar is relative to the entry** (poolsim.py:299, `px / entry_px < spec.get("bar", 1.1)`; TODAY at
   families.py:19). The bot's hybrid holds a coin that is at 1.1x the graduation price at g+30
   (memebot/strategy/boost.py:170, HYBRID_HOLD_X x GRAD_PRICE_SOL; exits' exitsim.py and strat-curve's sim use G).
   With the rule's entries at ~0.89 G, the entry bar is ~0.98 G: more coins are held to the agent's sale. My reprice
   (`hybrid_bar.py`, 1,279 graduated eligible buys held into g): book +12.69%, the bot's bar +12.82%, strat-pool's
   +13.93%. So R0 "today's rule rebuilt" reads -0.93% against the book's -1.71%, and every "today-exit" variant
   (A1, A3, A4, R1-R3) carries a ~1-point exit gain it never counted. **Fix:** compare to `G`, re-run R0 until it
   matches the book, and if the entry bar is wanted, make it its own counted exit variant.
2. **The agent's wallet is chosen with the whole window** (poolsim.py:192-215, `_agent_full`): n >= 3, all buys,
   median size and gap, and the "most buys, most SOL" key (line 210) use every swap to g+900. `agent_index(coin, t)`
   only truncates that wallet's buys to t. So at t, "agent seen" (families.py:110 `n_a < 2`, model.py features
   agent_n/agent_sol/agent_first, the "left" exit) already knows which wallet will behave like the agent. Live,
   the signer would tag it, so this is mostly fine, but coins where no wallet qualifies over the full window (no
   buyback) are known to be agent-less from the start. **Fix:** exits' causal rule (exitsim.py:79-103, a buy counts
   once its wallet's trades so far qualify) or flag by signer when the data has it.
3. The universe needs `t85` (poolsim.py:59). That is fine for entries at 85%+ (eoc x >= 0.90), but the pool families
   (B, C, D) then miss graduates that took more than 2 h to reach 85%. Small, and it can push either way. Note it.
4. A graduated coin with no pool swaps is dropped (position_exit returns None, poolsim.py:364-365); R0 prices 1,520
   of 1,547. Report the dropped count beside each line.
5. Counting is good (tried.json, cumulative, 32).

### strat-wild (research/quant/strat-wild/)

1. **The striking claim, re-checked: knn25>0, 518 trades, +8.11% (wf.py:235).** `wild_knn.py` here:
   - A: 160 random events rebuilt from qlab (the decision time, x, the path points p1/p6/p24, the fill, and the
     hold-to-hybrid label with the bot's bar at 1.1x G): every one matches exactly (differences ~1e-8).
   - B: the kNN re-implemented reproduces n 518, +8.11%, median +1.87%, without the top 1% +1.78%. Week means +3.9 /
     +13.2 / -4.5 / +13.2.
   - Purge (library events count only if they closed 60 s before the query decides): unchanged, +8.11%. The
     day < d library is clean.
   - Null (the library's outcomes shuffled within each day, 200 times): the selected trades average +1.21%, p95
     +7.14%; 2.5% of shuffles reach +8.11%. Without the top 1%: 6.5% of shuffles reach +1.78%.
   - Verdict: no leak; one variant at ~1 in 40 among 20 counted (plus the uncounted space choices: the kNN
     features, their weights x10/x3, k, and "library = all events" chosen after "library = in-range" gave +2.75%).
     Expect the holdout to land near the replica (+1.28% on the same days, itself +1.4 points above the rule's own
     -0.15%: night buys and non-certified coins).
2. **Finalist without the bot's limits** (finalists.py:119): no `cap` (max open 5 in discovery) and no night skip.
   **Fix:** freeze the cap2 variant, or report both.
3. **A pool price from the future** (wild.py:104-106): with no swap by t, `px_at` takes the first swap up to 15 s
   later, for the g+30 judgement and the fill alike. Rare; it could flatter. **Fix:** None (unpriced), or hold.
4. Clean: decisions at q see trades with floor(ts) <= q-1 on an integer-second curve; the s85 universe starts at
   t85 + 1 s; the regime features use exits 60 s old (wild.py:281), which covers the g+300 sale; gbm_walk fits on
   days before d; shape_walk's library days < max(first oos, week).

### exits (research/quant/exits/)

1. **Finalists chosen on all of discovery** (finalists.py:27-31). The variants log (cache/variants.csv, 372
   variants, tried counted cumulatively: good) shows the pop sale's paired gain is +2.79 on the choose weeks and
   -1.32 on the check weeks; sale_g30 is +2.36 / -1.45. Only dead_coin (+0.17 / +0.52; 90% +0.15 to +0.35 all
   discovery) survives its own split. robust.py shows the pop sale's gain rests on a few coins (one coin at -868 points,
   three at +190 to +280). **Fix:** RESULTS should lead with the check-week numbers; the pop sale and sale_g30 are
   all-discovery picks.
2. pool_fill_px (exitsim.py:205-207): no swap by t takes the first swap's price (a look ahead); `min(t, g+900)`
   would clamp a late sale instead of refusing it (sale_s is capped at 898, so it never fires today). Tiny.
3. Clean: the agent is flagged causally (exitsim.py:79-103); curve rules decide on a trade and fill 2 s later; the
   sim's reference reproduces the book within 0.10 points (-1.61% vs -1.71%).

### filter-tape (research/quant/filter-tape/)

1. **The finalists re-checked** (`tape_quiet.py`: no sell trade in the 10 s / 5 s before decision_ts, my code):
   quiet10 keeps 80%, mean +0.34% (theirs +0.05%), a gain of +2.04 points. It is positive every week (+1.4 to +4.6),
   holds at the bot's own look_ts (+0.25%), and holds both for buys priced before the look (+1.96 points) and after
   (+2.21). Random skips of the same share on the same days reach +2.04 in 0.2% of 2,000 draws. quiet5: +1.13%.
   The effect is real in discovery, but small. Without the top 1% the kept buys still lose -3.20%, and the rule
   skips 14 of the 70 jackpots.
2. **The bar:** out/final_tried1.txt scored the finalists with tried=1, after a screen of 76 features x 8 shares
   (walk-forward), pairs, and 27 sell/spike/quiet rules. Their own null (out/null_singles.txt) finds the screen's
   best walk-forward gain is ordinary (53% of shuffles beat it). The graduation AUC is what is unusual (0.5% of
   shuffles). **Fix:** pass the full count to `report`.
3. Clean: features read ts <= decision_ts - 1 (tape_features.py:64); decision_ts is qlab's; cache v5 was rebuilt after
   the qlab fix.

### filter-crowd (research/quant/filter-crowd/)

1. **tried=1 on the walk-forward lines** (study.py:375, 381, 392): RESULTS.md says 135 variants, but the "->
   CANDIDATE / not yet" verdict on each walk-forward line uses 1. The finalist line does pass 135. **Fix:** pass
   the running count.
2. The frozen logit (study.py:319-333) is fitted on all of discovery with its threshold at the in-sample 80th
   percentile, so its discovery line (+0.55%) is in-sample. RESULTS says so. The honest read is the walk-forward
   (+1.42 to +2.29 points, most of it from Sep 7).
3. Clean: features at decision_ts - 1 (features.py:455); registry facts are dated when public, `known < cut - 1`
   (features.py:348), and never the coin itself. A non-graduation is known 4 h after the trigger, which is
   conservative.

### filter-ml (research/quant/filter-ml/)

1. The rule's closed trades as features (fml_feats.py:121-163): a trade counts once `exit_ts < dec`, but its
   `ret` is the lower of the fixed g+300 sale and the hybrid (certify.final_result), and exit_ts is g+241..300 (median
   g+274). So the result is known up to ~60 s after it is counted. Tiny. **Fix:** count it from max(exit_ts,
   g+302) when graduated, as strat-wild does with its 60 s margin.
2. Clean: purged folds (pipeline.py:165-178); thresholds from the training scores; the market counts use t60/g/t85
   as events in the past only; flows only from coins already at 85% (the survivorship note at fml_feats.py:9-12 is
   right); pools only after g+300+1. The second-round configs are labelled and counted. No finalist yet.

### strat-curve (research/quant/strat-curve/)

1. **The race cut uses g** (scurve_sim.py:390-392, applied to every entry at scurve_run.py:45): an entry is dropped
   when the coin graduates within 10 s of the start of the fill's minute. That knows the future. The cut was the
   1-minute replay's, and on this 5-s engine fill_curve already refuses a buy that the curve beats. The book's
   raced trades average +15.9%, so dropping them most likely deflates. **Fix:** drop the cut here, or report with and
   without it.
2. Clean: entries only after the coin's first 85% is visible (`armed`), on the 5-s grid with a 1 s look lag, at
   most at t60 + 2 h, at most 97%, never at night. Exits use the bot's 1.1 G bar. tried counted (152). The finalist
   (late900) is labelled as a loser on its check weeks.

### Cloud sessions

- quant/pool-lp (fetched 05:05): blocked, no data, nothing scored. To check once it runs: its own pool cost model
  ("the tier fee inside each fill", poolsim.py) replaces qlab's audited `sell_amm_pct`/`buy_pct` through a custom cost
  dict. Its numbers are then not on the shared costs unless that dict is qlab.costs().
- quant/copy-trade, quant/skipped-coins: no branch yet.

## Files here

- `hybrid_bar.py`: the rule's graduated buys repriced with the bot's bar and with strat-pool's.
- `wild_knn.py`: strat-wild's events rebuilt from qlab (A); the kNN re-implemented with a purge and a null (B).
- `tape_quiet.py`: filter-tape's quiet rule from scratch, by week, at look_ts, and against random skips.
- `entry_gap.py`: the book's entry against the bot's look (C1).
- `c0.py`-`c3.py`: the table's columns, when `ret` is known, the race decisions, the gap coins.
- `late_curve.py`, `late_audit.py`, `late_conservative.py`: strat-pool's candidate rebuilt and stressed (R3.1).
- `missing_buys.py`-`missing_buys4.py`: the look's buys the book doesn't hold (R3.3).
- `dead_coin.py`: exits' dead_coin rebuilt.

## Round 3 (~05:05-05:25): strat-pool's candidate, finalists.py of every agent, the baseline's missing buys

### R3.1 strat-pool's CANDIDATE: late-curve-99 stop20 tp1.7 day

The rule: buy at the first curve trade at 0.99-1.01 G, filled at the last curve trade 2 s later (no buy if the curve
completed). On the curve, sell 2 s after the first trade 20% under the fill. In the pool, sell 2 s after the first
swap at 1.7x the fill, else 2 s after the agent's first buy in g+294..306. No fill in 00-05 UTC.
Reported: 1,727 trades, +4.01%, without the top 1% +2.51%, P 0.002 for 67 tries.

My rebuild (`late_curve.py`, `late_audit.py`, `late_conservative.py`, all from qlab.curve/pools; the agent sale
approximated at g+302): +3.76% on 1,724 trades. 1,724 of their 1,727 trades match coin by coin, 66% within 0.5
points and 93% within 5. The mean gap is +0.13, all of it on the agent-timed sale.

Clean:
- Every price is a fill 2 s after its trigger. Entry: fill_curve(dec). Curve drop: curve_fill at the hit trade.
  TP: decided at the crossing swap, sold at the last swap <= crossing + 2 s (poolsim.py, the tp branch -> pool_fill).
- The TP fill is not a spike. On 541 TP hits:
  - the crossing swap is a median 1.721x the entry (78% buys, median 0.94 SOL, at g+77 s), with 25 swaps before the fill;
  - the fill is 1.680x; the next swap after the fill 1.676x; the median of the following 5 s 1.669x; 60 s later 1.611x;
  - selling at the next swap instead gives +3.77%, at the 5-s median +3.91%.
- The rule survives a slower look:
  - the TP decided once its swap's second is over: +3.52% (tp1.5);
  - 3 s latency +3.57%, 5 s +3.75% (tp1.5).
  - Only filling at the worst swap between the crossing and the fill breaks it (-0.49%, a deliberately harsh stress).
- Selection:
  - of 8,809 coins that touch 0.99 G, 6,567 complete within the 2 s and are not bought;
  - nothing uses g before it happens; the universe's t85.notna() is implied by touching 0.99 in the window.
- Scanner universe: standard curves (k60), creator fee <= 1%, <= 12 h old, seen_ts required, check_entry on every
  entry, no coin twice. It is not BOOST's judged-once scanner: it watches every seen coin for 2 h after its trigger,
  including the ones BOOST skips at its look (past 97%, 15% under the high). That is legitimate for a new rule.
- 10 random trades by hand: all reproduce. Graduation comes 3-14 s after the decision. The fill is often under the
  trigger: one coin touched 0.992 G, fell to 0.864 within 2 s, and graduated 14 s later.
- 2 slots: +3.82% on 1,681 trades (the cap barely binds: most open 3-4).

Inflating:
1. **Failed buys are free** (families.eoc, poolsim.eoc_entry). 5,067 daytime attempts fail because the curve
   completed first. A transaction that lands and fails pays its base and priority fee: 0.000105 SOL, 0.15% of a
   stake (lead, from memebot/risk/costs.py:71 and boost.py:204). Charged on their day: -0.55 points (+3.46%).
   A rejection at the RPC's preflight would cost nothing, but racing bots usually skip preflight.
2. **Gap coins kept only when they later spike** (poolsim.py, the tp branch: `then` is None, so the TP may fire to
   g+880). Three Sep 3 coins whose pool data starts at g+314, g+375 and g+558 should have been sold by g+306 and
   can't be priced. They are kept because they crossed 1.7x minutes later: +64%, +72% and +65%, worth +0.12
   points. The 10 other such coins (no swaps, or data starting at g+390 to g+798) that never crossed are dropped.
   **Fix:** if the `then` exit can't be priced, the trade is unpriced.
3. **Unpriced graduates dropped.** 13 graduates held into g have no pool price by g+308. Counted at -100%:
   +3.12%.
4. **CONSERVATIVE line (1 and 3 together):** 1,737 trades, +2.68% (90% +0.07 to +5.32), without the top 1% +1.18%,
   P(mean<=0) 0.044 against 0.0007 for 67 tries. **Not a candidate.** My rebuild reads +2.55% on the same line.
5. Fragile: the best 3 days carry 38 of 65 stakes. Without the best day +3.06%, without the best 3 +1.77%. The
   halves are +5.4% (earlier) and +1.7% (later, P 0.08). Without the TP (agent sale only) the mean is +3.42% but the
   median -11%. The entry carries the mean; the TP reshapes it.
6. Open for the speed agent: the edge is buying coins that sat at 99% for 2 s without completing, often filled under
   0.99 G. Whether a live bot sees the 0.99 trade and lands 2 s later is the question.

### R3.2 Every finalists.py read (frozen, nothing fitted at exam time, the day and earlier only)

| agent | finalists | frozen | reads | note |
|---|---|---|---|---|
| filter-tape | tape_quiet_10s, tape_quiet_5s | numbers in finalists.py | day_coins(day), curve(day) | tried now 1,030 |
| filter-crowd | crowd-curve-logit | frozen.json (quantiles, medians, weights) | day_coins, curve; wallets/registry only if its features need them | in-sample discovery line (said so) |
| filter-ml | ml_grad_skip10, rule_quiet_frenzy | model/ (LightGBM text, JSON) | day and the day before | the rule's closed trades as features (finding 9) |
| exits | dead_coin, dead_coin_pop_sale, dead_coin_sale_g30 | params in finalists.py | day_coins, curve, pools | pop sale and sale_g30 lose on the check weeks |
| strat-curve | late900 | partial() params | day_coins of the day and the day before | race cut uses g (deflates) |
| strat-pool | late-curve-99 tp1.7 day, tp1.5 all hours | spec dicts | day_coins, curve, pools | R3.1; agent wallet from the whole window |
| strat-wild | wild_knn_look (cap 2 now) | models/knn_lib.parquet (discovery events) | day and 2 days before | buys at night |

**The exam harness** (exam.py:27-36, fixed by the lead): every finalists.py was exec'd in one interpreter and adds
its folder to sys.path, so a second agent's `import poolsim` (strat-pool and pool-lp both have one) got the first's.
It now runs each agent in its own subprocess.

### R3.3 The baseline's missing buys (the lead's question, from strat-curve's 504)

`missing_buys*.py`. There are 1,481 daytime coins that the bot's 5-s look (coins()['look'] == 'bought') buys and that
are not eligible:

| group | coins | a live bot | at the look's fill |
|---|---|---|---|
| fail a scanner check (555 Mayhem, 142 > 12 h old, 101 past 97%, 88 > 15% under the high) | 730 | skips | -16.1% |
| pass every check, no outcome row: the shadow book's own 1-minute-candle entry never fired (t.no_entry, boost.py:1554), so build_outcomes drops them; their day files have minute, pool and second bars like the eligible buys' | 592 | buys | -8.37% on 504 priced (399 graduates +9.0%, 105 never-graduates -74.4%) |
| the replay's RACE cut ("graduated before the candle after its close"), a 1-minute replay artifact | 158 | buys | +29.6% on 143 priced |
| bought, not eligible | 1 | - | - |

Net: the 1,526 eligible buys at ret_look (-1.89%) plus these 647 make about -1.3% a buy on ~2,170 buys.
strat-curve's rule_bot (the bot's look, its own engine) gives -1.32% on 2,152. So the book's -1.71% is about 0.4
points too harsh, not 1.6 points too kind. The no-entry losers and the race winners offset each other. Filters
score the eligible set, so this does not change them. For new strategies, the live-bot yardstick is about -1.3% on
~40% more buys.

### R3.4 Updates on earlier findings

- strat-pool: the hybrid bar is fixed (ref "grad"); the entry-relative bar is kept as variant R7, counted.
- strat-wild: the finalist is now capped at 2 positions (finalist_config.json cap 2). It still buys at night.
- filter-tape: the final lines pass tried=1030.
- qlab gained ret_look (the lead's build_look_prices), and the exam scores filters on it too.
- exits' dead_coin re-checked with my own code (`dead_coin.py`): +0.22 points a buy (theirs +0.25), 90% +0.15 to
  +0.30, positive every week. It fires on 200 dying coins (-89.6% at the book's exit vs -87.8% at the dead-coin
  sale), and 2 of those later graduated. Real, and tiny.
- pool-lp (local worktree agent-afe3161a2fe6c2ec0): strategies.py:249 and :260 repeat strat-pool's old bar.
  `pa(28.0) < 1.1 * e_px` is 1.1x the ENTRY, judged at g+28, and is called "the hybrid as it runs" (:226). The bot
  uses 1.1x G. Its costs are fine: a pool buy pays sell_amm_pct, and everything goes through qlab.net. Lead told.
- copy-trade (origin/quant/copy-trade, 05:15): its point-in-time wallet record is careful. An event is known at g+900
  (graduated within 2 h) or at t60 + 2 h, and a record at T counts only events known before T. It waits for
  wallets(), which hasn't landed, so nothing is scored yet. One bias to note when it runs: every record is built
  only on coins that crossed 60%, so a wallet that buys everything early looks skilled.

## Round 4 (~05:25-05:35): strat-wild's two finalists (wild_knn_look, wild_look_gbm)

`wild_knn.py`, `wild_knn2.py`, `wild_gbm.py`: my own kNN, my own 2-slot simulation, my own LightGBM refit, on
features I rebuilt from qlab.

1. **Neighbours and training rows are from earlier days only.** The library and the training rows are day < d,
   never the same day. A purge that keeps a library look only if its trade closed 60 s before the query decides
   leaves knn25>0 and its cap-2 line unchanged (+8.11% / +9.09%). An evening coin still open past midnight doesn't
   matter here.
2. **Features at the look, the buy 2 s later.** The look is strat-wild's own: the first 5-s poll after the 85%
   trade's second is over and the scanner has seen the coin, plus 15 s. It is not look_ts or entry_ts, so the
   book's early-entry issue (C1) doesn't arise.
   - Rebuilt from qlab.curve/coins on 280 random looks, all matching to ~1e-8: the decision time, x, the path points
     (p1/p6/p24), flow (bv30, sv30, nb10, lr60), since_t85, and the market counts m_grad60/m_trig60.
   - The buy is fill_curve(q): the entry price matches on all 160 checked.
   - The rule's recent results (r_*) count its trades closed 60 s before the look, which covers the g+300 sale.
3. **The exit**: judged on swaps before g+30, sold at g+32 or g+302 (`pool_px_at`, never past g+900). One look-ahead:
   with no swap by t, wild.py:104-106 takes the first swap up to 15 s later. It touches 9 of the 426 graduates in
   the cap-2 trades (mean +7.2%; 7 sold at g+302, 2 at g+32). Small.
4. **No holdout in the frozen files.** models/knn_lib.parquet holds 5,834 events from Aug 10 to Sep 13; frozen_days
   is the 29 discovery days; look_gbm.txt is fitted on discovery.
5. **Reproduced exactly:** knn25>0 cap2, 490 trades, +9.09% (90% +2.53 to +15.65), without the top 1% +3.19%.
   - **Luck:** with the outcomes shuffled within each day (100 times), the same procedure averages +1.25% (p95
     +7.46%); 2% of shuffles reach +9.09%, and 4% reach +3.19% without the top 1%. Among 35 counted variants, a
     1-in-50 result is what chance alone delivers.
   - Concentration: the best 3 days carry 29.8 of its 44.6 stakes; without the best day it is +6.64%.
   - Comparability: 29% of its trades fill at night (+4.3%); by day it is +11.0% on 350 trades. On the same days,
     the replica (every look at 85-97%, 2 slots) is +2.20% (daytime +2.08%). The baseline it is compared with is the
     rule's -0.15% on those days.
   - **Verdict:** no leak. Most likely a lucky variant.
6. **wild_look_gbm reproduced exactly** with my own LightGBM walk-forward on the rebuilt features (its parameters):
   413 trades, +6.17% (90% +0.19 to +11.76), without the top 1% +2.68%.
   - Null: with the outcomes shuffled within each day, 2 of 10 refits beat it (null mean +0.82%, max +8.60%).
   - Verdict: no leak; indistinguishable from luck.

## Round 5 (~05:30-05:40): strat-pool's rule on the scanner's own 5-s clock

`late_poll.py`, `late_poll2.py`, `late_poll3.py`. strat-pool decides at the curve trade's own second, which needs a
trade stream. The bot's scanner looks every 5 s and sees the seconds that are over. The same rule on that clock:
buy at the first look whose last visible trade (ts <= look - 1) is at 0.99-1.01 G on a curve not yet complete,
filled at the curve 2 s after the look. Exits unchanged (agent sale at g+302), day only. This is my variant, built
after seeing theirs, so it counts as one more try.

| line (tp1.7, day) | trades | mean | without the top 1% | P(mean<=0) |
|---|---|---|---|---|
| as built | 601 | +7.62% | +6.19% | 0.000 |
| TP decided once its second is over | 601 | +7.84% | +6.25% | 0.000 |
| every fill 3 s / 5 s | 601 | +7.79% / +8.12% | +6.15% / +6.30% | 0.000 |
| TP filled at the worst swap from the crossing to the fill | 601 | +4.81% | +4.01% | 0.001 |
| CONSERVATIVE: 5 unpriced graduates at -100%, 360 failed buys charged | 606 | +6.64% | +5.21% | 0.001 |
| earlier half / later half | 273 / 328 | +9.82% / +5.79% | +8.22% / +4.88% | 0.001 / 0.000 |

- The best 3 days carry 15.9 of 45.8 stakes; without them +5.77%. Fills sit at a median 0.993 G, and graduation
  comes a median 16 s after the look.
- It picks a subset of the trade-stream version's trades (591 of its 592 coins). Its coins make +7.7% under either
  clock, and the 1,133 coins only the trade stream buys make +1.9%. The 5-s look is a confirmation: it skips the
  coins that dumped under 0.99 within seconds of touching it (the trade stream fills those as low as 0.84 G).
- By hand (8 trades): each look sees its last trade at >= 0.99 G, and each fill is the curve's last trade 2 s later.
- **No leak found.** It is the strongest line of the round on discovery, and it needs only the bot's own clock.
  The holdout decides. Before any live use: the 2-position cap (most open is low) and a check that a 5-s look
  plus a 2-s landing really fills at the curve's price this close to completion.

## Round 6 (~05:40-05:45): the auditor's frozen finalist (the lead's request)

`finalists.py` and `aud_late.py` (the engine, loaded under its own module name), checked by `check_finalists.py`
through `exam.rows_of('auditor', qlab.days(), [])`. FINALISTS = CONSERVATIVE = {"late_poll99_tp17_day"}.

- The rule, exactly as round 5 scored it:
  - The 5-s look: from the look after the first 0.99-1.01 G trade, the first look whose last visible trade
    (ts <= look - 1) is at 0.99-1.01 G on a curve not yet complete.
  - The universe: standard curves, creator fee <= 1%, <= 12 h old, from seen_ts (check_entry on every look).
  - The buy fills at fill_curve(look), with no buy if the curve completed. No fill in 00-05 UTC (the fill hour).
  - The curve stop: sold 2 s after the first trade at 0.8x the fill, else the 2 h stop.
  - The pool: sold 2 s after the first swap at 1.7x the fill if that swap comes before g+300, else at a fixed g+302.
  - Nothing is fitted. It reads lab.day_coins(day) and that day's lab.curve/lab.pools only.
- CONSERVATIVE: an unpriced graduate counts -100%, and every unfilled buy costs one failed transaction (0.15% of a
  stake), spread over the day's trades (a day with no trades drops its failed buys' cost).

```
late_poll99_tp17_day (discovery): 601 trades on 29 days, mean +7.62% (90% +4.92 to +10.63), median +12.35%, without the top 1% +6.19%, weeks up 5/5, +45.8 stakes; P(mean<=0) 0.000 vs 0.0007 for 68 tries -> CANDIDATE | errors: [] | most open 3
late_poll99_tp17_day CONSERVATIVE (discovery): 606 trades on 29 days, mean +6.64% (90% +3.77 to +9.78), median +11.16%, without the top 1% +5.21%, weeks up 5/5, +40.3 stakes; P(mean<=0) 0.001 vs 0.0007 for 68 tries -> CANDIDATE | most open 3
```

- **Tries: 68**, strat-pool's 67 variants plus this one. It was built after seeing their results, so it inherits
  their search. My own stress lines (latency, fills, the conservative pricing, the halves) are checks on this one
  rule, not new variants to choose from.
- **Coins BOOST's scanner skips:** 30 of the 601 trades are on coins BOOST skips at its first look (27 past 97%,
  3 more than 15% under the high). They average +2.03%, the rest +7.91%.
- Matches the research build (late_poll.py / late_poll2.py) exactly on both lines.
- **The late-curve agent's harshest stress** (on the trade-stream version, out/buyfill.md): filling the buy at the
  window's highest curve price takes 0.99 to -1.71% and 0.997 to +1.62%. Our own 0.07 SOL would complete the curve
  on 9-36% of fills (+11% to +13% on those). Both are rerun on this rule in round 7 (`late_poll4.py`).

## Round 7 (~05:45): those two stresses on the 5-s rule

| line | trades | mean | without the top 1% | P(mean<=0) |
|---|---|---|---|---|
| the buy at the highest curve price in [look-1, look+2] | 601 | +5.90% | +4.50% | 0.001 |
| the same, CONSERVATIVE | 606 | +4.93% | +3.54% | 0.003 |
| without the 111 fills (18%) our own 0.07 SOL would complete (fill >= 0.9988 G) | 490 | +8.26% | +6.90% | 0.000 |

The trade-stream version fails the worst-buy stress (-1.71%); the 5-s rule doesn't. Partial fills at the very top
(those 111 average +4.81%) don't carry it either.

Two more checks on the 5-s rule:
- **Pool sales at what sellers got** (`late_sellpx.py`). qlab prices a sale at the last swap, mostly a buy during the
  buyback, and a buy's reported SOL may include the pool fee while a sale's is net of it. Pricing every pool sale
  at the nearest sell swap instead, with qlab's sell cost still charged (pessimistic where the fee then counts
  twice): 601 trades, +6.36% (90% +3.61 to +9.42), without the top 1% +5.01%, P 0.000. TP sales go from +67.3% to
  +64.4%; g+302 sales from -10.7% to -11.4%.
- **The curve price is the marginal one.** history_v2.py:363 prices a curve trade at virtual SOL / virtual tokens
  from the event (the curve after the trade), so a fill at the last trade's price is the price the next buyer pays.
- Its trades: no coin twice; 5-35 a day (median 21); held a median 306 s (p90 389 s); at most 3 open.
- Independent agreement on discovery:
  - the late-curve agent's 5-s look (out/mech_poll.txt) finds the same 601 trades, +7.64% on the 600 it shares;
  - the replicator rebuilt strat-pool's trade-stream rule blind at +3.86% (mine +3.76%, theirs +4.01%).

## Round 8 (~05:45-06:00): the new lanes (skipped-coins, pool-lp's scalp, late-curve's finalists)

**skipped-coins** (origin/quant/skipped-coins, ce8056e; instant graduates traded in the pool):
- Clean: the decision at g+30 uses swaps with t <= 30 only; the buy is the pool's price after the last swap by g+32;
  the sale is at g+302.
- The universe needs the coin never seen on the curve (seen_ts empty), standard, graduated, and with more than 2
  swaps by g+30. All of that is known at g+30, and there is no survivorship: an instant graduate crosses 60% in its
  graduating trade.
- The frozen model is fitted on all discovery, so the exam's discovery rerun (+30%) is in-sample. Its RESULTS say so;
  the honest line is the weekly walk-forward (+4.55%, P 0.001 vs 0.0007 for 72 tries; +1.34% at 4 s latency).
- **Its finding matters to every pool study:** qlab's pool px is sol/tok, the swap's AVERAGE price. On a
  constant-product pool the price after the swap is the average x (SOL reserve after / before). After a 300-700 SOL
  creator buy, the raw px is 3.3x off. For ordinary graduates (~85-100 SOL pools, ~1 SOL swaps) the gap is ~1% a
  swap. Rerun on the 5-s finalist with the price after each swap (`late_postpx.py`, below).

**pool-lp's drained-pool scalp** (3a341df: buy 1-3 s before the agent's next buy is due when the pool's effective
SOL is at most 21-23, sell 2 s after that buy; +3.28% on 269 trades, 170 tries):
- Clean: "due" is the last agent buy plus the median of its earlier gaps (causal). Its own lookahead trap ("the
  agent will buy again") was found and removed. The budget left is the fixed 17.585 SOL less what's been seen. Fills
  use its rebuilt pool (state at t+2 s with our own impact), not the average px. At most 1 position open.
- Open: the agent's wallet is chosen as the one whose buys add up to 17.585 SOL over the whole window, a future
  total; live, the burn tags each agent buy as it lands. Worth +0.007-0.02 SOL a day, so it changes nothing that
  matters.
- Its pool-lp strategies.py:249/:260 1.1x-entry hybrid bar (round 3) is now listed in its own traps as fixed.

**late-curve's finalists** (the 5-s look at 99% and 99.7% via its lc.sim; and the trade-stream 99.7% / 99.5%):
- Clean: the TP fires only before the agent sale's decision, so strat-pool's gap bug can't happen
  (lc._pool_legs). Fills are 2 s after the trigger; the buy is refused if the curve completed.
- Open: the agent's sale times come from strat-pool's whole-window agent wallet (ps.agent_index); the signer would
  tag them live. Its 99.7% level was chosen on Aug 10-30 among 97-99.9% (counted in its 133 tries).

**Two last stresses on the 5-s finalist** (`late_postpx.py`, `late_phase.py`):

| line | trades | mean | without the top 1% | P(mean<=0) |
|---|---|---|---|---|
| pool prices after each swap, opening reserve 85 / 70 / 100 SOL | 601 | +7.22% / +7.24% / +7.19% | +5.76% / +5.79% / +5.74% | 0.000 |
| the 5-s grid shifted by +1 / +2 / +3 / +4 s | 596 / 622 / 626 / 624 | +7.71% / +7.28% / +6.43% / +6.08% | +5.94% / +5.41% / +4.95% / +4.60% | 0.001 |
| a 10-s grid | 444 | +9.23% | +7.74% | 0.000 |

It doesn't depend on where the grid falls, on the pool's average-vs-after price, or on a fast scanner.

The speed agent's ask (paper fills sooner than 2 s; `late_lat1.py`):

| line | trades | mean | without the top 1% | P(mean<=0) |
|---|---|---|---|---|
| every fill at 1 s | 669 | +7.81% | +6.61% | 0.000 |
| the buy at 1 s, sales at 2 s | 669 | +7.91% | +6.59% | 0.000 |

A faster fill buys more coins (fewer complete first) at the same edge.

**Wallets landed (~06:06, every day, holdout included).** qlab.wallets guards the holdout, as the other loaders
do. The lead's exam-prep files (outcomes_holdout.parquet, look_prices_holdout.parquet, 05:52) now sit in the data
folder. No agent code reads either around qlab: I grepped every worktree's research/quant for
QLAB_FINAL_EXAM, outcomes_holdout, look_prices_holdout and holdout dates, and found only docstrings.
strat-curve's new wallet-based early entries (scurve_entries.py:265-273) end every entry by t60 + 1 h less the hold,
so coins that never reached 85% (wallets only, to t60 + 1 h) and survivors are priced alike.

- **wallets() holds every trigger coin** (`wallet_cover.py`, 8 discovery days): 100% of the seen, standard
  coins, those that never reached 85% included. The early universes have no survivorship from missing coins.
- The early results look like an honest universe: strat-curve's early entries lose -5% to -8% (164 tries), and
  strat-wild's reference "every coin at 60%" loses -11.1%. strat-wild's early models are near noise: early_gbm>20
  cap2 +6.87% (P 0.061) and early_look_gbm_at120 cap2 +5.47% (P 0.049), both against 0.0013 for 40 tries. Its
  early labels all end by t60 + 59 min whatever the coin did, and its features use t85 only once it has happened
  (wild.py coin_features).
- strat-wild's third finalist **wild_early_gbm** (01186ea): its finalists.py loads a model fitted on the days before
  each discovery day and, after discovery, the one fitted on every discovery day (models/early_look_gbm*.txt).
  Nothing is fitted at exam time. It reads the day and the 2 before through lab.day_coins/curve/wallets/pools,
  buys at <= 97% at the 120-s event, and holds 2 slots. Clean as read. Its walk-forward line is the honest one:
  +5.47% (P 0.049 for 40 tries).
- filter-crowd's new wallet finalists **crowd-farmer** (skip when wallets that sold into an earlier closed coin's
  buyback in the last 7 days hold most of the coin) and **crowd-curve-or-farmer**:
  - The registry's farm facts are dated at each wallet's first sale into a buyback (features.py `_farm_facts`), and
    a lookup counts only facts older than the decision less 1 s, never the coin itself.
  - The agent is excluded as "the biggest buyer over g..g+330", which uses the window's future, but the agent never
    sells, so no farmer fact depends on it.
  - At the exam it rebuilds the 7-day registry through lab.wallets/pools (holdout days unlocked then).
  - Its threshold is the 80th percentile on Aug 17+ discovery, a fixed share of a hypothesis named before the
    wallets were read; 429 tries counted.
  - Clean as read. Its discovery lines are -0.45% and +1.95% (not candidates); ret_look reported too.
- **copy-trade** (origin/quant/copy-trade, e65f1cb): its two finalists are filters on the rule's buys.
  - known_share_q25 / smart_share_q50: skip when the share of the coin's buyers with a settled record (or a skilled
    one) is under a quantile of the last 3 wallet-days' feature values.
  - That cut is recomputed each day from earlier days' features, never from outcomes. It's causal, but not "frozen"
    in the BRIEF's letter.
  - The record counts a wallet's coin only once its result is known (g+900, or t60 + 2 h); it was checked against a
    brute-force recount.
  - **Its RESULTS were run on 18 of the 29 discovery wallet days** (the upload was partial at 06:07). All 29 are
    there now, so the exam's discovery rerun will not match its reported lines. Re-score before reading them side by
    side.
