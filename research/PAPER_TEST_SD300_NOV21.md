# Registered paper test SD300: the free-plan sudden-death filter (owner's "1", Nov 21 2026)

Filter round 2 (Ideas #405, `research/quant/round2/audit/AUDIT.md`) left one filter that fits the free RPC plan:
r2-nevergrad's (e). It is a sudden-death score built from a 7-day wallet record that the bot assembles from its own
looks. The record uses the last 300 curve trades before each look. The audit found that (e) meets the lift lines
but misses the variant-adjusted shuffle line by a hair:

- lift +4.27 on `ret` and +4.32 on `ret_look`, with both fixes;
- positive in exactly 6 of 8 folds;
- the kept buys make about 0%.

On Nov 21 the owner chose to test it forward in paper ("1, paper test the free version").

This file fixes the test **before it starts**. Changing anything here after it starts is an amendment. An amendment
is logged in `research/EXPOSURE_LOG.md` the same day, and the owner decides it.

## What it is, and what it isn't

- **A flag, not a trade.** The bot keeps buying exactly as today. SD300 only records, at each of today's rule's
  buys, whether the filter would have skipped it. None of these change:
  - BOOST's trades;
  - the paper wallet;
  - the vault;
  - `max_positions`;
  - the certification;
  - every other registered test;
  - the policy fingerprint (1eef0f8e).
- **The question it answers.** Do the buys the filter would keep do better than all of today's buys, on today's
  market?

## The rule (frozen)

- **Universe.** Every buy decision of today's BOOST rule at its look (the look's verdict "bought"). These are the
  same coins whose closed trades test T's read scores. Each coin-and-look is judged once.
- **The decision moment D.** The look's own decision time.
- **Data at the decision.** The coin's last 300 curve trades with block time at or before D - 1 s:
  - each trade's wallet, side, SOL and tokens;
  - read from the chain with Helius `getTransactionsForAddress`, at `confirmed` commitment;
  - failed transactions dropped.

  The same list serves twice: as this coin's own buyers, and as this coin's rows in the record that later coins
  are looked up against.
- **The record (the registry).** One row a (wallet, looked-at coin) pair, summed over that coin's 300-trade list:
  - trades;
  - SOL bought and sold;
  - tokens bought and sold.

  It is keyed by the coin and that look, never by the mint alone (the audit's A4). The row's outcome becomes public
  at R:
  - R is the coin's graduation time if it graduated;
  - otherwise R is that look's own 60% trigger time + 4 h;
  - R is taken from that row's own look, never an earlier look of the same mint (the audit's A15).

  A wallet's graduated holding is marked at the graduation price, and a non-graduate's at 0, as in `ng_tape.py`.
  A lookup at D uses only rows with R < D - 1 s from the last 7 days, and never the coin being judged.
- **The features.** (e)'s `x_` set exactly, computed as `ng_x2.lookup` does. The creator features are left out,
  as `ng_tape.py` does, because a list of the last trades has no creator. They are weighted by each buyer's
  unsold tokens in the coin's own list.
- **The score.** A ridge logistic for "sudden death": the coin never graduates, and its curve price 5 min after D
  is under half the price at D.
  - Fitted once, on all 48 old-history days (Aug 10 - Oct 6), on the standard-curve looks that said "bought".
  - It uses the registry built the audit's fixed way (`round2/audit/fix_tape.py`).
  - The fit and the scaling are `ng_candidate.py`'s: x = clip((feature - median) / IQR, -3, 3), a missing feature
    takes its median, and ridge C = 0.05.
  - The coefficients, medians and IQRs are written to `research/quant/round2/sd300_model.json` before the start.
    Its SHA-256 goes into this file (below) and is never refitted.
- **The skip.** Skip if the score is above the 70th percentile of the scores of today's rule's buys over the
  previous 7 days. The threshold is rolling and causal, and uses only scores, no outcome. The research set its cut
  the same way, from the weeks before.
- **Warm-up.** The record fills from the start. Buys in the first 7 days are scored, but not counted in the read,
  because their record is incomplete.

## The read (once, through `research/registry.py`)

- **When.**
  - The trigger is 1,500 counted closed rule buys: the first 1,500 closed in buy order, once no earlier counted buy
    is still open. Or 45 days after counting starts, whichever comes first.
  - Under 300 counted closed buys at 45 days reads INSUFFICIENT.
- **The score.** The rule buys' net % a buy as the shadow book scores them, at the book's costs: the same rows and
  numbers test T's read uses.
  - lift = the kept buys' mean minus all counted buys' mean.
  - Buys whose data read failed are counted and left out.
- **GO.** Both must hold:
  - P < 0.05, one-sided. P is the share of 10,000 same-share random skips whose lift reaches the real one. Each
    shuffle permutes the skip flags within each day, with seed 7.
  - The lift without the top 1% of counted buys (by net %) is above zero.
- **Reported beside the verdict:**
  - the lift's 90% interval, resampling whole days (2,000 resamples, seed 7);
  - the kept buys' own mean a buy (the owner's goal is positive, +3% the target);
  - the skip share;
  - the never-graduate share among skipped and kept buys;
  - the data gaps.
- **Before the read, only mechanism shows:**
  - buys scored;
  - the share flagged (not an outcome);
  - fetch failures and their reasons;
  - the record's size;
  - fetch latency;
  - credits.

  No price, return, win count, or graduation count of the flagged or kept buys. That is the blinding rule.
- **A GO is not real money.** It goes to the owner with the certification's own steps. A GO is also what would
  justify trying the full-record version (A, the $49 plan).

## Build requirements

- **Parity first.** The bot's own feature and score code, fed the old history's wallets table the research way,
  must reproduce:
  - the research's `x_` features: equal on at least 99% of rows a column, the audit's tie-sensitive
    `x_overlap_top5_dead` aside, with that exception stated;
  - the frozen model's scores: largest gap under 1e-9.

  A test proves it.
- **A density check before the start** (old data, so no exposure). Live, the bot looks at about 58 coins a day.
  The research record held about 145. So, before the start:
  1. Apply the frozen model to features from a record built from a random 40% of the looks (3 seeds).
  2. Report its lift and skip share on the 8 folds.

  This doesn't change the rule. If the lift there falls under +2, the lead session tells the owner before the
  start.
- **No new heavy dependency in the bot.** The score is a dot product in plain Python.
- **The RPC budget.** About 3 pages (30 credits) a rule buy. At ~45-60 buys a day that is ~40-55k credits a month.
  - While the month's projection is over its budget, no fetch is made. The buy is counted as "skipped: rpc
    budget", a data gap.
  - `memebot doctor` shows SD300's credits over the last 24 h.
- **The fetch doesn't delay any buy.** It runs beside the look and filters by block time. It records its latency,
  so a later live build knows whether a real filter could await it.
- **Switch.** `paper_tests.sd300` in config.yaml: on by default, off with one setting. It runs in paper mode on the
  home PC (Windows).

## How it runs (the build, Nov 21; nothing above is changed by it)

### Where

- **The rule and the live driver.** `memebot/strategy/sd300.py`: the record (`Record`), the features (`features`,
  `lookup`), the frozen score (`Model`), the rolling cut (`quantile`, `cut_of`), the driver (`SD300`), and the read's
  statistics (`window`, `verdict`). Plain Python, no numpy.
- **The chain reads.** `memebot/data/chain_tape.py`: `ChainTape.last_trades` (the list), `curve_complete` and
  `completion_ts` (a quiet look's outcome, reading 3).
- **The bot around it.** `memebot/engine.py` tells it of each look (`_boost_order`, beside the order) and runs its
  minute pass (`sd300_once`). `memebot/cli.py` builds it on a Helius client of its own (meter tag `rpc:sd300`), adds
  its doctor line and `memebot sd300`.
- **The journal.** One row a decision in `paper_tests` (test `sd300`, keyed by the look: `mint@D`). The record in a
  table of its own, `sd300_record`: one row a look, with its wallets' sums and R once public. Pruned after 8 days.
- **The read.** `research/sd300_read.py`, through `research/registry.py`, verdict file `sd300_test_verdict.json`
  next to the journal.
- **The model.** `research/quant/round2/sd300_model.json`, written by `research/quant/round2/sd300_fit.py`.
- **The checks.** `research/sd300_parity.py` (parity and density), `tests/test_sd300_nov21.py`.
- **The research inputs.** `research/quant/round2/sd300_inputs/`: byte copies of `x_e_fixed.parquet`,
  `feats_all.parquet` and `labels.parquet` (9.2 MB), so the fit and the parity don't depend on other agents'
  folders. Their SHA-256s are the ones in the model file.

### The model file

- **SHA-256: `8b3dd3dac80f952175f964b543cb43b6ac6ec5e1b241712fd8d67ed6546773dd`.** The bot checks it at load. A
  changed file leaves SD300 off (the bot runs on), so the model can't be refitted by accident.
  - The hash is taken with Windows line ends ("\r\n") turned into "\n", so a checkout that converted them still
    passes. `.gitattributes` also keeps the file exactly as committed (`-text`).
  - When the check fails, `memebot doctor` prints FIX with the reason and how to restore the file, instead of
    "not started".
- 29 `x_` features (the creator ones left out). Fitted on 5,794 standard-curve looks, 490 of them sudden deaths.
- Inputs: the audit's `x_e_fixed.parquet` (fix_tape.py's output) and r2-nevergrad's `feats_all.parquet` and
  `labels.parquet`. Their SHA-256s and the code's are in the file.
- The in-sample 70th percentile is 0.557, for reference only. Live, the cut is the rolling one.
- The fit pins one BLAS thread, so a rerun gives the same file byte for byte (with more threads the coefficients
  move by ~1e-16). From the repository's own copies:
  `python research/quant/round2/sd300_fit.py --ng-cache research/quant/round2/sd300_inputs --audit-cache
  research/quant/round2/sd300_inputs --out check.json` gives the same SHA-256 (checked). The script's defaults
  still name the agents' folders: changing it would change its own hash, which the model file records.
- Its walk-forward, as a check that the right table was fitted: +4.41 on `ret`, +4.52 on `ret_look`, 6 of 8 weeks,
  65% kept. The audit's own code (purged training) had +4.27 / +4.32.

### On and off

- `paper_tests.sd300` in config.yaml, on by default. `memebot set paper_tests.sd300=false` switches it off.
- It runs in paper mode with a Helius RPC (getTransactionsForAddress is Helius's). Otherwise it says it is idle.
- Its start is recorded the first time it runs (journal kv `paper_test_sd300`). The warm-up is the 7 days after that.
- The owner's commands: `memebot sd300`, or Telegram `/research sd300`. `/today` lists it once started.
  `memebot doctor` has one line with its counts and its credits over the last 24 h.

### At each look

1. The engine tells SD300 of each look whose verdict is "bought", then goes on to the order. The call only starts a
   task: no read, no journal write, no wait.
2. The task reads the coin's last 300 curve trades with block time at or before D - 1 s. It pages 100 transactions
   at a time, newest first, until 300 trades or the history's start, at most 6 pages. A failed read is tried once
   more 2 s later (the block-time cut makes the answer the same).
3. The list's sums by wallet go into the record as this look's rows, R unknown.
4. Looks whose outcome is now known are made public (reading 3). Then the coin's features are computed at D - 1 s,
   scored, and the cut taken from the previous 7 days' scores.
5. One row is written: the status (scored, failed and why, or skipped for the RPC budget), the score, the cut and
   how many scores made it, the flag, the features, the read's latency from D, its duration, pages, transactions,
   trades, credits, the record's size, and the newest trade's block time with its age at the cut (D - 1 s minus
   it). That age shows an index that lags at confirmed; it changes nothing in the rule.

The minute pass makes outcomes public and prunes the record hourly. A restart reloads the record and the scores;
a row left mid-read is a failed read.

Not built: a doctor line for the PC clock's offset against the chain. Nothing the bot already reads carries a block
time at a known PC time, so it would need a request of its own. The newest trade's age at the cut is in each row.

### Readings the build fixes (before any of its data)

1. **The universe.** "The look's verdict 'bought'" is a look where the rule passed: the decision class "bought" or
   "account" (the paper account's own refusals, slots, size, pauses, a simulated order failure: the rule had
   passed). A coin back after waiting for a slot was judged at its first look. Rule refusals (night hours, a slow
   market, Mayhem, creator fee, an unsafe mint, back under 85%, past 97%) are not today's buys.
   - Looks whose rule check is "unchecked" are counted too. On those the bot's fresh curve read failed and paper
     bought on the list's price; live would have refused them. Each row records "pass" or "unchecked", and this is
     accepted: the spec's universe is the look's verdict.
2. **D** is the look's decision time: the rule's checks done (`validated_at`, the shadow trade's `decided_at`).
3. **R live.** The graduation time comes from what the bot already learns: the curve feed's completion when it
   runs, else the stream's graduations (the journal's `graduates`), else the shadow book's lookups (its own
   graduation record and each trade's `graduated_at`).
   - A graduation within the trigger + 4 h: R is that time, a graduate.
   - A graduation after the trigger + 4 h counts as none: R is the trigger + 4 h, a non-graduate. The research's
     record marked those graduated at their late g: 42 of the old data's 7,160 looks.
   - Nothing heard by the trigger + 4 h + 120 s: the bot may have been off, so silence never makes a
     non-graduate. The chain is asked: one getAccountInfo on the curve (its `complete` flag, 1 credit).
     - Not complete: a non-graduate, R the trigger + 4 h.
     - Complete: it graduated. The time comes from the bot's sources if one knows it now, else from the chain: the
       curve's last trade, which is the completing buy (every later trade fails), ~10 credits. Then the two rules
       above.
     - A read that fails, a complete curve whose last trade isn't found, or the RPC budget: the look stays pending
       and is asked again at the next minute pass. A pending look's rows are never looked up.
   - So R is never earlier than the true graduation; a later R (heard late) is safe.
   - The trigger is the shadow trade's (the scanner's first sight at 60%+), a few seconds after the research's
     first trade at 60%.
4. **One row a wallet and coin.** As fix_tape.py keeps the first trigger day's row, a wallet's row on a coin comes
   from the earliest look holding it. A later look of the same coin adds rows only for new wallets. (After the
   8-day prune a very late second look would add them all; the research has no such case to copy.)
5. **Number formats.** The record's pnl, its log and the sold share are 32-bit floats, as the research's arrays hold
   them. The log is the correctly rounded one; numpy's float32 log can differ from it by one float32 step (~1e-7).
6. **Ties.** The 10 biggest bags use a stable sort (an exact tie in bag size at the 10th place is rare: one decision
   in the last two days of the parity). `x_overlap_top5_dead` breaks ties among equally shared coins by mint order.
   numpy's order there depends on the research's coin codes and its sort (the audit's A16), so it can't be copied.
7. **Edge cases.** A read that returns no trades is a failed read ("empty answer"), not a score. A coin whose list
   holds nothing unsold has no features and scores 0 (every feature at its median), as in the research. Failed
   transactions are left out twice: by the server's filter, and by skipping any transaction whose `meta.err` is set.
   A transaction without a block time has each trade cut by its own event time.
8. **The cut.** numpy's linear 70th percentile of the scores of the rule's buys with D in [D - 7 d, D) that were
   scored before this one. A buy with no earlier score has no cut and no flag; that happens in the warm-up only.
   A list stopped by the 6-page cap is scored and marked "capped".
9. **The read's rows.** A decision's outcome is its shadow trade: the same mint and trigger, to the second.
   - A shadow trade closed with a `ret_pct` is a closed rule buy: test T's rows and numbers.
   - One the book's replay never bought (`no_entry`) is not a rule buy.
   - One not resolved yet is open.
   - A decision with no matching shadow trade is a gap.
   - The journal keeps one shadow trade a coin. If the coin triggers again later, the new trade replaces the
     decision's. Such a decision is a gap named "re-triggered", not a silent drop.
   - Never graduated = the shadow trade's `graduated_at` is empty (T's own `graduated`: while the rule held it).
10. **Counted and when.** Counted means D at or after the start + 7 days.
    - "1,500 counted closed rule buys": the first 1,500 in D order, once no earlier counted buy is still open.
    - "45 days after counting starts" is the start + 52 days: the counted rule buys with D before then that
      closed. That read is due once none of them is still open, or a day later, whichever comes first, so it
      doesn't depend on the hour it is run. A buy still open after that day is left out and counted.
    - Buys whose read failed (or were skipped for the budget) are among the counted ones and left out of the score.
    - INSUFFICIENT: under 300 counted closed rule buys at the 45 days. With 300 or more, the read is GO or NO GO,
      however many days the bot missed: a long outage that still leaves 300 reads NO GO on low power, not
      INSUFFICIENT. That is the frozen spec.
    - The read's first line counts every counted decision in its window by kind: closed rule buys (and how many
      are read), still open, not a rule buy, no shadow trade, re-triggered. The next line adds the read failures.
11. **The score set** is the counted closed rule buys scored with a cut. lift = their kept mean minus their mean.
    - P = hits / 10,000: the share of the shuffles whose lift is at or above the real one. The flags are shuffled
      within each UTC day of D, by Python's `random.Random(7)`.
    - "Without the top 1%": the n // 100 highest net % left out, as `paper_tests.evaluate` does.
    - The interval: 2,000 whole-day resamples (seed 7), the ratio of sums, the 5th and 95th of the sorted lifts.
12. **Before the read** no count is split by the flag, and the counted closed rule buys show as one number.

### Parity (old history, all 48 days)

`research/sd300_parity.py parity`: every (mint, day) look that said "bought" adds its last 300 trades at or before
look_ts - 1 to the bot's own `Record`, R from that day's trigger. Each of r2-nevergrad's 7,123 decisions takes its
own last 300 trades at or before D - 1 and goes through the bot's `lookup`. "Equal" means within 1e-6 (relative
above 1), or both missing.

- **The features against the audit's table** (`x_e_fixed.parquet`, the one the model was fitted on): 28 columns
  equal on 99.63-100% of rows. `x_overlap_top5_dead`, the stated exception, is equal on 83.2%.
- **Why the other columns aren't 100%.** In the old data, a bundle transaction's trades (several wallets in one
  transaction) share one order number. When such a bundle sits at the 300th trade, which of its trades are "the last
  300" is DuckDB's arbitrary choice: 44 decisions' own lists and 41 looks' lists have one. Given the bot's exact
  300-trade lists, the research's own numpy lookup (ng_x2.lookup on fix_tape's registry construction) and the bot
  agree on 100.000% of rows in all 28 columns. `x_overlap_top5_dead` is still 82.9%: numpy's tie order.
- **The scores.** The bot's scorer on the research's features against numpy's: largest gap 8.9e-16 (under 1e-9).
  End to end (the bot's features through the bot's scorer) the largest gap is 0.35 and the flags at the in-sample cut
  agree on 99.28%. With `x_overlap_top5_dead` taken as the research's, they agree on 99.99%.
- The parity test runs it when `QLAB_DATA` is set (~2 min), from the repository's own copies of the inputs. It also
  checks the features against ng_x2.lookup on synthetic records every time.

### The density check (old data; it changes nothing in the rule)

`research/sd300_parity.py density`. The frozen model (not refitted) was applied to features from a record built from
a random 40% of the looks (2,864 of 7,160). The skip was the live rule's: above the 70th percentile of the previous
7 days' eligible buys' scores. It was scored on the 8 walk-forward weeks' 2,446 eligible buys (Aug 17 - Oct 5).

| record | lift `ret` (90%) | weeks + | lift `ret_look` | weeks + | skip share | kept mean |
|---|---|---|---|---|---|---|
| all 7,160 looks | +3.43 (+1.63 to +5.60) | 6/8 | +3.56 | 6/8 | 28.4% | -0.62% |
| 40% of looks, seed 1 | +3.24 (+1.37 to +5.22) | 6/8 | +3.27 | 6/8 | 28.9% | -0.81% |
| 40% of looks, seed 2 | +2.35 (+0.53 to +4.27) | 5/8 | +2.82 | 6/8 | 28.9% | -1.70% |
| 40% of looks, seed 3 | +3.71 (+1.80 to +5.82) | 7/8 | +3.90 | 7/8 | 29.2% | -0.33% |

- At the live density the lift falls by about a tenth (the seeds' mean is +3.10 against +3.43). No seed is under +2,
  so the spec's warning to the owner isn't needed.
- With the rolling cut the full record gives +3.43, under the walk-forward's +4.41. The rolling cut is the live
  rule's; the walk-forward cut came from the training weeks.

The model is in sample on these days, so only the comparison between the lines means anything.

### Cost and size

- **Credits.** A look needs 2.6 pages on the old data (30% of the coins have under 300 trades by their look; a
  transaction holds ~1.01 trades). That is ~26 credits a look. Outcomes add 1 credit for each look nothing was heard
  of (mostly the non-graduates, ~a third of looks), plus ~10 for a graduation the bot missed: about 1 credit a look
  on average.
  - Live there are ~35-60 rule buys a day: T's base line counted 1,311 rule buys in ~29 days, night hours included;
    r2-live counted ~58 looks a day; the night skip is on.
  - So ~27-47k credits a month, retries aside: at or under the spec's ~40-55k. The free plan's headroom is ~0.27M.
- **While the month's projection is over budget**, no read is made. The decision is recorded "skipped: rpc budget",
  a data gap. After a failed read it is tried once more; the client asks nothing more than that.
- **The record** holds ~130 wallet rows a look: ~60k rows for 8 days of ~58 looks, a few MB in the journal.
- **Latency.** Each row keeps the read's latency from D and its duration. A later live build can see whether a real
  filter could wait for it.
