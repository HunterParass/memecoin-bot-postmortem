# Buy/sell round 2's red team (x-audit), Nov 21

What this is: the code of x-stop, x-hazard and x-entry, read for leaks and checked against the bar in
`research/quant/EXITS_ROUND2.md`. Each agent's best claim is re-run with my own code here. I never set
QLAB_FINAL_EXAM, never read `.env`, and never read the bot's results after Oct 17. F (`research/shadow_oct16.csv`,
Sep 25 - Oct 16) is the only live data any agent reads (x-hazard's xh_f.py), and it is allowed. The newest round is at
the end of this file. This summary is current.

The agents' worktrees (read-only to me), all under `/home/user/ClaudeBot/.claude/worktrees/`:
- x-stop: `agent-a46b01f7f515164b1/research/quant/round2/x-stop/`
- x-hazard: `agent-a565d1095120781fc/research/quant/round2/x-hazard/`
- x-entry: `agent-a9d28f4c6349c5055/research/quant/round2/x-entry/`

## Ranked findings

| # | agent | finding | inflates by | status |
|---|---|---|---|---|
| 1 | x-entry | the entry-timing universe is `eligible`, the shadow book's buys, which the book chooses AFTER the look. Its race cut and its no-entry drop remove the fast graduates a wait would miss (X1: xdata.py:86 `cdf["eligible"]` in build_day, originally line 53; then xscan.coin_table and xpol.load, xpol.py:34-59) | the whole gain: wait 40 s is +2.10 on eligible and +0.16 (-1.31 to +1.49, 4/8 folds) on the look's universe | sent to the lead ~17:45; fixed by x-entry (xdata.look_universe), RESULTS rewritten |
| 2 | x-entry | its best line on the look universe (F4 confirmation, +1.56) is a filter: timing part -0.15, skip part +1.57 against +0.65 for a random skip of the same count (X3) | the whole gain is the choice of coins | sent to the lead ~17:58; agreed in its RESULTS |
| 3 | x-stop | the reference is exitsim's flat g+300 sale, not today's agent-timed sale (S1, xpanel.py:100, xstop.py:281) | +0.30 a buy (lsm_ridge_small_clip1 +1.79 -> +1.49) | its RESULTS now quotes both |
| 4 | x-stop | its best LSM is a lone spec, and it moves a point with the agent-detection rule: -0.15 on my panel with the bot's own causal rule, +0.86 with exitsim's (S2) | the claim itself; no candidate claimed | x-stop calls it unlikely (its cross-fitted twin: +0.04) |
| 5 | x-entry, x-hazard | skip policies and 5-s "exits" on facts known at the buy change which coins are bought: x-entry's F2 level / F3 skip / sizing at 0, x-hazard's tree hazard models (X2, H-filter) | F2's +2.84 is a random skip (excess +0.01); hz_value_all_gbm's +1.94 lives on sales within 30 s | both agents label them filters |
| 6 | all three (exitsim, the shared reference) | pool data holes: 90 graduates have no swap until after g+30 and 130 have a 30 s+ hole in g..g+330; the reference holds them "late". Three of the top 25 reference jackpots are such coins (C2). Exitsim's first-swap fallback prices a decision inside a hole from minutes later (C1, exitsim.py:205-207) | small on a pairing; it colours the "right tail" and "without the top 1%" reads | open, shared; noted for the lead |
| 7 | x-hazard | only the better of two `ret_look` lines is quoted for BOCPD (+1.19 against its own look walk-forward's -0.29) (H2) | the recorder's forward target | open, reporting |
| 8 | x-entry | latent: an unpriced buy counts 0, not its loss (xpol.py:88, xlsm.py:128) | none today (0 unpriced scan rows) | open |
| 9 | x-entry | xsim.py's docstring says the exit is agent-timed, but `HYB = xs.P()` is the flat g+300 (xsim.py:23) | ~0 on an entry change (both sides share the exit) | cosmetic |
| - | x-hazard | a curve decision at T reads trades with ts <= T (whole-second stamps) (H1) | measured: +0.01 / +0.07 either way | closed |

## Verdicts (final, 18:55: all three agents committed their last work by 18:12)

| agent | its best claim | my re-run | verdict |
|---|---|---|---|
| x-stop | lsm_ridge_small_clip1, +1.79 (+0.50 to +3.13), 5/8 | the same algorithm on my data: -0.15 (bot's agent rule) to +0.86 (exitsim's); +1.49 on its own panel against the agent-timed sale | **not real.** Fails 6/8 and the top-1% test, and its value is set by noise. x-stop agrees: no candidate. Its finding that the pool is driftless during the buyback (out-of-sample R2 ~0) stands. |
| x-hazard | wf_bocpd, +0.66 (-0.26 to +1.61), 6/8 | +0.67 (-0.28 to +1.71), 6/8, fired 439 (theirs 441) | **reproduces, fails the bar** (under +1, interval spans 0, negative without the top 1% of differences, +0.18 on filter A's buys). Fine as a watch-mode recorder. |
| x-entry | wait 40 s, +2.12 on eligible; then F4 confirmation +1.56 on the look universe | eligible +2.10, look universe +0.16; F4 +1.42 with timing -0.15 and skip +1.57 | **the wait is an artifact of the universe (X1); F4 is a filter (X3).** No entry-timing change survives. x-entry agrees: no candidate. |

Nothing in this round clears EXITS_ROUND2.md's bar. Nothing found here is a hard leak of future prices into a
decision. Every inflation is a universe, a reference or a filter in disguise.

## My tools (this folder)

- `xa_load.py`: my own loader for the 2,835 eligible buys of the 48 days. It reads curve trades through qlab and pool
  swaps straight from the files, picked by their span (meta/coverage.json), with qlab's dust filter and swaps
  de-duplicated.
- `xa_sim.py`: today's hybrid written from the bot's code (portfolio/exits.py, boost._agent_buys_causal), not from
  exitsim. The judge at g+30 (first swap up to g+60, else held), sold under 1.1x G, held coins sold on the agent's
  first buy from g+294 (by g+306), the 2 h curve stop. Fills are 2 s after each decision; unpriced sales are counted.
- `xa_calib.py`: mine against `ret` and against exitsim on the same coins.
- `xa_bar.py`: the bar. Paired gain over the 8 fold weeks, the day-resampled 90% interval, folds up, and the gain
  without the top 1% (by the candidate's result, and by the paired difference).
- `xa_entry.py`: x-entry's fixed waits rebuilt, and their walk-forward.
- `xa_lookuni.py`: the look's universe (every daytime look-buy that passes the scanner's checks) and the waits on
  it.
- `xa_confirm.py`: x-entry's F4 confirmation entries on the look's universe, its gain split into timing and skip
  parts, and the skip part against random skips.
- `xa_lsm.py`: x-stop's Longstaff-Schwartz rebuilt (my panel, my fit). Run it with `bot` or `exitsim` for the agent
  rule, and `fill_first` for exitsim's fill fallback.
- `xa_bocpd.py`: x-hazard's BOCPD curve exit rebuilt.
- `xa_h1.py`: the one-second read-ahead stress on curve rules.

Run any of them with `/home/user/ClaudeBot/.venv/bin/python <file>` from this folder; `QLAB_HOLDOUT_FROM` is set
inside `xa_load.py`. The caches go to `cache/` (git-ignored). `python xa_load.py` rebuilds them in about 2 minutes.

### The reference, calibrated (all 48 days)

```
x-audit hybrid (agent sale): 2823 trades on 48 days, mean -2.97% (90% -5.32 to -0.78), median +1.43%, without the top 1% -7.15%, weeks up 2/9
baseline ret:                2835 trades on 48 days, mean -3.69% (90% -6.19 to -1.42), median +1.32%, without the top 1% -7.59%, weeks up 2/9
x-audit hybrid (flat g+300): 2823 trades, mean -3.16%
exitsim P() (flat g+300):    2835 trades, mean -3.12%   vs mine: mean -0.19, 92.0% within 5 points
exitsim agent sale 294-306:  2835 trades, mean -2.94%   vs mine: mean -0.01, 99.5% within 5 points
hybrid with the bar at 1.1x the ENTRY (round 1's trap): -2.18%
```

- **The gap to `ret` is +0.77 a buy on 48 days.** Round 1 found +0.09 on the first 29 days.
  - Aug 10 - Sep 13: +0.18 (78% within 5 points).
  - Sep 14 - Oct 6: +1.47. Almost all of it is held coins at g+306 (+13.2 on 90 buys). There `ret` reads "hybrid
    exit: 1.00x at 30s" (its candle replay saw the finished curve's ~1.0x), while the pool's own swaps show 1.1x+
    or none by g+60.
  - So `ret`'s conventions drift in the later weeks. Every agent's paired gain uses the same simulator on both
    sides, which is the right yardstick, but none of the references "reproduces `ret`" to round 1's +0.09 on the 48
    days. Each agent should say so.
- **The agent-timed sale is worth +0.18 a buy** (-2.94 against -3.12 on exitsim). A reference without it flatters
  any policy that times the sale itself.

## Round 1 (17:22-17:55)

### x-stop (optimal stopping in the pool)

Read: xload.py, xpanel.py, xstop.py, run1.py, diag.py; variants.jsonl.

**S1. The reference is the flat g+300 sale** (xpanel.py:100 `xs.simulate(lab, c, xs.P(), cost)` and xstop.py:281,
`rets(d, taus, key="ref")`). The panel already holds today's agent-timed sale as `refa` (xpanel.py:103,
`P(sale_agent=True, sale_s=306)`, from g+294). I re-scored its best line on its own code against `refa`:

```
lsm_ridge_small_clip1 vs ref (flat):  gain +1.79 (90% +0.50 to +3.13), folds+ 5/8, w/o top1% by diff -0.25
lsm_ridge_small_clip1 vs refa (today): gain +1.49 (90% +0.21 to +2.79), folds+ 5/8, w/o top1% by diff -0.48
```

**Fix:** score with `key="refa"`. It fails the bar either way (5 of 8 folds; negative without the top 1% of
differences).

Clean as read:
- Every state feature uses swaps with ts <= g+s (xpanel.py:27-86).
- The agent's buys are flagged causally (exitsim.agent_flags); its 17.58 SOL budget is a known constant.
- Fills are the last swap by g+s+2. The forced sale is at g+898, filled by g+900: nothing past the data.
- The LSM and DP fits use weeks before the fold only (xstop.py:263-278). The ridge's centring and scaling come from
  the training rows.
- A split sale is charged extra_sell_pct (xstop.py:294).
- A sale is decided on a 5 s grid, not on a swap, so a fill at the triggering swap's own price only happens when no
  swap landed in the 2 s. That is the pool's price then.
- Minor (C1): `fill` falls back to the first swap's price when none is known by t+2 (xpanel.py:41). The policy only
  sells on rows where a price is known, so this reaches only the training targets and the walk-forward best fixed
  time.

Variants so far: 10 in run1 (variants.jsonl), plus run2. Diagnostics are labelled in-sample and not counted.

### x-hazard (curve exits from hazard and changepoint models)

Read: xh_data.py, xh_panel.py, xh_eval.py, xh_rules.py, xh_run.py (partly), xh_f.py; out_*.txt.

Clean as read:
- Panel rows run every 5 s from the entry to min(g, entry + 2 h, curve end - 2 s). The features use curve trades
  with ts <= T (but see H1).
- A sale fills at the last curve trade by T+2, or in the pool if the curve completed first (exitsim.curve_fill).
- The labels (ng, crash60, value) are training targets only.
- The walk-forward chooses parameters and fits models on weeks before the fold (xh_run.py:55-70, wf_grid; xh_run.py:184-233, wf_hazard).
- A same-share random-sale null is reported for every line (xh_eval.py:118-154). That is the right control.
- The holder features (qlab.wallets, to the trigger + 1 h) use balances at the entry and sales up to T. They are NaN
  after the wallets' window, and that is known at T.

Minor:
- H1. The decision at T sees trades with ts <= T (xh_panel.py:67). A bot that reads finished seconds sees ts <= T-1.
  Exitsim's curve stops share this convention. A crash rule may gain a second here. I will stress it on its finalist.
- `early` (the first 20 buyers, xh_panel.py:166) is chosen from every buy in the window. That only matters when
  fewer than 20 wallets bought before T, which is rare at 85%.
- The base is exitsim's flat g+300 (xh_panel.py:235). For a curve exit only the graduates it sells see the
  difference: about 0.01 a buy.
- FEATS_STATIC (holders at the buy) is a filter's information. The agent says so in xh_rules.py:130-131. If a finalist
  sells at age 5 s on it, it is a filter that pays a round trip.

Results so far (fold weeks): dead_coin +0.18, wf_bocpd +0.66 (-0.26 to +1.61, 6/8), wf_cusum +0.33, insider rules
negative. Nothing near the bar.

### x-entry (entry timing and sizing)

Read: xdata.py, xsim.py, xscan.py, xpol.py, xlsm.py, xsize.py, xrun_entry.py, xstress.py; out/entry.txt,
out/stress.txt.

Clean as read:
- A scan at p sees trades with ts <= p - 1 (xsim.py:77-79) and fills at the curve 2 s later. A buy is missed if
  the curve completed first.
- The reference is the look's own fill (k = 0, ret_look's convention).
- The scan table starts at the look, never before it (xscan.py:28).
- `t_look`, `t85` and `x0` are known at the scan.
- The LSM's scaling comes from the training panel; folds use earlier weeks only (xlsm.py:133-149).
- The sizing study has a within-day shuffled-size null (xsize.py:104-118). That is the right control for "smaller
  stakes gain on a losing rule".

**X1 (serious). The universe is chosen with the future.** The table is `eligible & look == "bought"` (xpol.load via
coin_table). `eligible` is the shadow book's buys. The book enters on 1-minute candles, up to minutes after the
look, and drops:
- coins whose candle entry never fired;
- coins that graduated "before the candle after its close" (the race cut, 366 coins on 48 days, `ret` +9.1%).

Both are decided after the look, and the race cut removes exactly the fast graduates that a wait misses. I rebuilt
the look's universe (`xa_lookuni.py`): every daytime coin the 5-s look bought that passes the scanner's checks and
was first judged that day. That is 4,202 coins, 2,827 of them eligible. Then I re-ran the waits with my own engine
and exit:

| wait | eligible only (2,774) | not eligible (1,194) | the look's universe (3,968) |
|---|---|---|---|
| 5 s | +0.20 (-0.19 to +0.58) | -1.81 | -0.40 (-1.27 to +0.32), 4/8 |
| 20 s | +1.51 (+0.62 to +2.32) | -5.07 | -0.46 (-1.83 to +0.76), 4/8 |
| 40 s | **+2.10 (+0.97 to +3.26), 8/8** | -4.37 | **+0.16 (-1.31 to +1.49), 4/8** |
| 60 s | +1.68 (+0.28 to +3.08) | -4.26 | -0.10 (-1.75 to +1.43), 2/8 |
| 120 s | +2.13 (+0.46 to +3.73) | -2.91 | +0.62 (-1.27 to +2.39), 2/8 |

At 40 s, 687 of the 1,025 non-eligible fold-week coins are missed: they graduate within 40 s of the look. That is
where the eligible set's wait gain comes from.

- **The eligible-only result does reproduce:** my code gives wait 40 s +2.10 (theirs +2.12), wait 120 s +2.13
  (theirs +2.26). My walk-forward of their 9 waits gives +1.78 (90% +0.56 to +2.93), 8/8; theirs is +1.39, 7/8 (the
  pick flips between 40 s and 120 s on Sep 7 with the exit's details). So the code is right, and the universe is
  the problem.
- **Fix:** score every entry-timing rule on the look's universe (look == "bought", daytime, the scanner's checks,
  first judged that day), priced from the look's fill, as round 1's R3.3 did. Keep `eligible` only for exit rules,
  whose entry is fixed.
- **How much it inflates:** the whole gain. +2.1 becomes +0.2.

**X2. Skip policies are filters.** Several families buy only some of the coins:
- F2 level target ("skip"): bought 5-18%;
- F3 pullback ("skip"): bought 37-56%;
- "WF all": bought 21%.

Skipping a buy at random "gains" its loss on a losing rule: 3.6 points times the skipped share. The agent's own
`excess` column says so: F2's +2.84 is +0.01 over a random skip, and WF all's +3.64 is +0.58. **Fix:** report these
under the filter round's lift bar (FILTER_ROUND2.md, amended), or not at all. They change which coins are bought.

Variants: 97 in entry.txt alone, plus the LSM, sizing and stress families. At ~100 variants a P of 0.005 means
little.

## Round 2 (~17:45-18:00)

- **x-entry took up X1.** Its xdata.py now builds "x-audit's look universe" (`look_universe`, which "lookx"
  loads) and labels the eligible-only lines. Its `xnight.py` set (the book bought it, not eligible: mostly night)
  shows a wait gain, but that set has no race-cut coins (decision "bought" only), so it agrees with X1. Re-check
  its finalist on the look universe when it lands.
- **x-entry's sizing lines are filters** (size 0 = skip): "ng skip-flag size 0" (+4.56, mean size 0.70) and "gbm
  bottom 30% size 0". The ng flag is borrowed from the filter round. The within-day size-shuffle null (p 0.002) is
  the right control, but these belong under the filter round's lift bar, like X2.
- **x-stop's best line is a lone spec.** Its neighbours in variants.jsonl: clip 0.5 +0.99, clip 2 +0.48, lam 0.2
  +0.39, win 12 +0.09, step 3 +0.36, the cf5 versions about 0. Every one is negative without the top 1% of
  differences. 24 variants so far; +1.79 is the best of them, and +1.49 against today's agent-timed sale (S1).
- **x-hazard's hz_value_all_lin is part filter**: median sale age 8 s, 410 sales within 30 s of the buy, and those
  carry +0.68 of its +0.65. It uses FEATS_STATIC (who held the coin at the buy), so a sale at 5 s is a skip that
  pays a round trip. The agent prints "sales by 30 s"; any finalist should report its gain without them. Clean
  otherwise: each fold fits on the earlier 70% of the training days, picks the threshold on the last 30%, and
  refits on all the training weeks (xh_run.py:184-233).
- **x-stop's best re-run with my own code (`xa_lsm.py`).** It uses my loader, my pool panel, my own Longstaff-Schwartz
  (the same spec: ridge lam 0.05 x n, 6 grid times pooled, targets clipped at +-1, sell at the first negative
  forecast) and my agent-timed hybrid as the reference.
  - My LSM code on x-stop's own panel gives exactly its numbers: +1.79 against its flat reference, +1.49 against
    refa. So its algorithm is what it says.
  - On my panel the result moves with the agent rule:

    | panel | gain | 90% | folds up | w/o top 1% of differences |
    |---|---|---|---|---|
    | the bot's own causal agent rule (boost._agent_buys_causal) | **-0.15** | -1.77 to +1.59 | 4/8 | -2.18 |
    | exitsim's agent rule (median gap) | +0.86 | -0.71 to +2.38 | 5/8 | -1.13 |
    | the same with exitsim's first-swap fill | +0.86 | -0.71 to +2.38 | 5/8 | -1.13 |
    | x-stop's own panel, against refa | +1.49 | +0.21 to +2.79 | 5/8 | -0.48 |

  - One feature definition (which swaps count as the agent's) moves the result by a point, and small differences in
    the pool data move it another 0.6. The policy is set by noise, as x-stop's own RESULTS.md concludes (its
    cross-fitted twin reads +0.04). **Verdict on x-stop's best: not real.** x-stop agrees and claims nothing.
- **x-entry on the look universe** (its own out/entry_look.txt, after X1):
  - F1 fixed wait, walk-forward: -0.15 (my rebuild: about 0). The wait is dead.
  - F2 level target: +3.03, bought 23%. A filter.
  - F4 confirmation: +1.56 (+0.36 to +2.80), 6/8, bought 78%.
- **F4 re-run with my own code (`xa_confirm.py`, the look universe, 16 variants walked forward):** +1.42 (90% +0.08
  to +2.70), 6/8 folds. That reproduces it. Then I split the gain:
  - The timing part (its fill against the look's, on the coins it buys) is **-0.15** a buy. Buying on confirmation
    is no better than buying at the look.
  - The skip part (the coins it skips, which lose -2.87 on average at the look) is **+1.57**. Random skips of the
    same count a day give +0.65 (95th +1.49; P 0.035).
  - **So F4 is a filter**: "skip a coin whose 30 s after the look show no 3% rise (or 3 SOL of net buying)". Its
    skill over a random skip is about +0.8 to +0.9 a buy. Under the filter round's amended bar (lift +2, beating a
    random skip at p < 0.05 / variants) it fails. Under this round's rules it isn't an entry change.
  - Eligible coins +1.80, non-eligible +0.54.
- **x-hazard's newest lines (out_run.txt, 17:58):**
  - **hz_value_all_gbm +1.94 (-0.37 to +4.14, 5/8) is a filter.** Its median sale age is 5 s, and its 827 sales
    within 30 s of the buy carry +2.37 of the +1.94. A curve "exit" 5 s after the buy, on features of who held the
    coin at the buy, undoes the buy and pays a round trip. Its random-sale null (p 0.000) says the choice has
    skill. That is a filter, and the filter round's job; as a filter it would also save the ~3% round trip. Its
    folds rest on Sep 14 (+17.2). The rest of the hazard, landmark and rise families are about 0.
  - Its look-entry check exists for BOCPD (wf_bocpd_look -0.29: the +0.66 doesn't hold at the look's entries). Any
    finalist needs the same line: the book's entry comes before the look on 43% of buys, and a sale at entry+5 s
    can then act before the bot would have bought.
- **C2. Pool data holes in the reference's critical window** (my count, all 48 days). Of 2,345 graduates held into
  g:
  - 90 have no pool swap until after g+30, and 12 none before g+300;
  - 130 have a hole of more than 30 s in g..g+330.

  The holes fall inside the swap files' spans (meta/coverage.json), so they are missing swaps, not missing files. A
  pool that later has 14,716 swaps doesn't sit untraded for its first 91 s. The reference holds these coins when no
  price is known by g+60 (the bot's late rule). They average +19.4% and sum to +22.9 stakes. **Three of the top 25
  reference jackpots are such coins** (91ryaCo5 +279%: first swap g+53 at 1.32x; 41RgtUg6 +258%: nothing in the
  first 91 s; FBZqePqM +252%: first swap g+34 at 1.43x). `ret` sold all three at "1.00x at 30s". Both sides of a
  paired test see the same holes, so the pairing is fair. But:
  - "without the top 1%" and "the hybrid's profit is its right tail" (x-stop's RESULTS section 5) partly read
    data holes;
  - any rule that prices a decision inside a hole by exitsim's first-swap fallback (C1) gets a price from up to
    minutes later, e.g. a curve sale whose fill lands just after g;
  - **the holes explain almost half of the reference's gap to `ret`.** My hybrid is +21.7 stakes over `ret` on the
    48 days. Of that:
    - +9.7 is on 42 coins that `ret` sold at g+30 and my sim held because the pool has no swap until after g+30;
    - +10.3 is on coins both hold (`ret`'s candle scoring takes the lower of the fixed sale and the hybrid);
    - +1.3 is on 7 more.

    The first-30-s holes are a data question for the lead: the Slinky21 swap topic may miss a pool's first swaps.
- **x-entry's RESULTS.md (18:00) took up X1 and X2.** It claims no candidate. Its table splits each gain into
  timing, missed and skipped parts, and its numbers match mine:
  - wait 40 s on the look universe: +0.25 (mine +0.16);
  - the confirmation's timing part: -0.09 (mine -0.15);
  - the coins a wait misses make +11-12% at the look.

  It counts 139 rules. Its recorder list puts first the post-look price path for every look decision and a flag
  for why the book didn't trade a look-buy. Both are the right fixes for X1 going forward. Its night check is
  labelled as repeating the artifact.
- **x-hazard's best curve exit re-run with my own code (`xa_bocpd.py`)**: my loader, my own Adams-MacKay detector
  (the same settings: sd 3, prior sd 5, 120 run lengths, a change within 6 steps), my hybrid, no first-swap fill,
  and the 16 settings plus "off" walked forward:

  ```
  x-audit's rebuild of wf_bocpd: n 2434, gain +0.67 (90% -0.28 to +1.71), folds up 6/8, w/o top 1% of differences -0.09; fired 439 (310 never-graduates)
  x-hazard's own:                n 2446, gain +0.66 (90% -0.26 to +1.61), folds up 6/8; fired 441 (311 never-graduates)
  ```

  It reproduces. It fails the bar: the gain is under +1, the interval spans 0, and the gain is negative without the
  top 1% of differences. Every fold picks (lam 30, p 0.5, mu <= -4), the edge of its grid. A wider grid is one
  more counted family, not a free extension.
- **x-hazard's RESULTS.md (18:01): no candidate, 340 variants counted.** Its numbers match mine (BOCPD above,
  dead coin +0.18). It labels the tree hazard models as "a filter in disguise", and it scores every rule beside
  r2-nevergrad's filter A: BOCPD is +0.18 on the buys A keeps. One reporting point:
  - **H2. Only the better of two `ret_look` lines is quoted.** The bar table gives BOCPD "+1.19 (+0.24 to +2.11), 7
    of 8" on `ret_look` (out_final.txt: the ret-chosen sales re-priced from the look). Its own walk-forward on
    look entries (`xh_run.py --look`, out_run.txt: wf_bocpd_look) reads **-0.29 (-1.49 to +0.89), 5 of 8**: on 3
    folds it picks mu <= -0.5 and sells 353 buys within 30 s. Both are fair readings of "on ret_look's entries",
    and they disagree by 1.5 points. **Fix:** quote both. The watch-mode recorder's forward target should be
    "+0.66 on ret, between -0.29 and +1.19 on the look's entries", not "+0.66 / +1.19". It changes no verdict.
## Round 3 (~18:05-18:15)

- **x-hazard added two checks (xh_robust.py, xh_switch.py); RESULTS now counts 361 tries.**
  - **BOCPD's grid sensitivity supports "not real".** 72% of its first alarms last one 5-s step, so a 10-s grid
    gives +0.13 on the even steps and +0.67 on the odd steps. A rule whose value halves with the phase of its
    clock has no stable edge. A 7-s fill gives +0.70.
  - **The two-way detector** (sell on a selling regime, buy back on a buying regime or a recovery, every round trip
    charged: costs on each spell and the fixed cost per trip, xh_switch.py:47-77) reads as built. The buy-back fills
    at the curve 2 s after its decision, never in the pool. Every fold chose "no buy-back".
  - H2 (only the better `ret_look` line quoted) is still open in its RESULTS.
- **x-entry's size impact is light** (xsize.py:22, 0.2 points of round trip per 0.1 SOL over 0.07). The BRIEF's
  rule, about size / 60 SOL in % a side, gives ~0.33 points of round trip per extra 0.1 SOL: about 1.7x as much.
  Only the cap-3 Kelly lines size above 1 stake (+4.08, 4/8 weeks, no candidate). Minor; no verdict changes.
- **All three agents committed final work** (x-stop 23b5365, x-hazard 66ec638, x-entry 0b9afc9). No new files after
  18:12.
- **C2 linked to the calibration (above):** about 45% of the reference's +0.77 gap to `ret` sits on coins with
  no pool swap by g+30.
- **H1 measured: negligible.** On two plain crash rules (`xa_h1.py`, sell at the first 5-s grid time whose last
  visible trade is under 0.5x / 0.7x the entry), reading ts <= T-1 instead of ts <= T moves the gain by +0.01 and
  +0.07 (both ways, within noise). It drops from the open list.
