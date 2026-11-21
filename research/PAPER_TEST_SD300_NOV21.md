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

## How it runs (filled in by the build, before the start)

*(to be written by the build: where the code lives, the model file's SHA-256, the parity and density results.)*
