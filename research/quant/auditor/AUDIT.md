# The quant round's red team (auditor), Nov 15

What this is: every agent's code read for leaks, and each agent's most striking claim re-checked with my own code
(this folder), on discovery days only. QLAB_FINAL_EXAM was never set; no holdout day was read. Rounds: 04:41, 05:15
(this file is updated each round; the newest round's notes are at the end).

## Ranked: how much each finding could inflate a reported result

| # | agent | finding | inflates by | status |
|---|---|---|---|---|
| 0 | strat-pool | the CANDIDATE (late-curve-99 stop20 tp1.7 day, +4.01%): failed buy attempts free, unpriced graduates dropped, 3 gap coins kept by a later TP | +1.3 points: conservative line +2.68% (P 0.044 for 67 tries), not a candidate | lead told; details below (round 3) |
| 1 | strat-pool | "today's exit" holds at 1.1x the ENTRY, the bot at 1.1x the GRADUATION price | ~+1 point a trade on every TODAY-exit variant (R0 rebuilt -0.93% vs the book's -1.71%) | fixed (R7 kept as its own variant) |
| 2 | all filters | the book prices 44% of the buys before the bot's look; a filter that tracks entry timing earns a book artifact | up to +4 points a buy on the earliest-priced tenth, -3 on the latest | open (cross-cutting) |
| 3 | strat-wild | knn25>0 (+8.11%) is not a leak but is about a 1-in-40 result with 20 variants counted; finalist has no 2-slot cap and no night skip | the claim's significance (P 0.016 reads as 0.025 under a null; 0.065 without the top 1%) | not a leak |
| 4 | exits | finalists chosen on all of discovery; the pop sale's later weeks lose | pop sale +1.92 all discovery, -1.32 on the check weeks | reporting |
| 5 | filter-tape | finalists picked from a 76-feature screen; the final report line ran with tried=1 | the bar (P threshold) only; the effect itself re-checks | reporting |
| 6 | filter-crowd | walk-forward lines scored with tried=1; frozen logit's discovery line is in-sample (said so) | the bar only | reporting |
| 7 | strat-pool | the agent's wallet is picked from the whole 15-min window (future swaps) | small, unknown sign | open |
| 8 | strat-wild, exits | a missing pool price falls back to a later swap (up to 15 s ahead / the first swap) | tiny | open |
| 9 | filter-ml | the rule's closed-trade features (rule_mean_6h...) count a trade at exit_ts; its `ret` needs the g+300 price, up to ~60 s later | tiny | open |
| 10 | strat-curve | the race cut drops entries using g (the future) | deflates (the book's raced trades average +15.9%) | open, conservative |

Nothing found so far is a hard leak that turns a loser into a winner. Every finalist's features or labels that I
rebuilt from qlab matched to the last digit (strat-wild's events; filter-tape's quiet rule to +0.3 points).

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

## Round 3 (05:10-05:25): strat-pool's candidate, finalists.py of every agent, the baseline's missing buys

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

## Round 4 (05:25-05:45): strat-wild's two finalists (wild_knn_look, wild_look_gbm)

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

## Round 5 (05:40-05:50): strat-pool's rule on the scanner's own 5-s clock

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
