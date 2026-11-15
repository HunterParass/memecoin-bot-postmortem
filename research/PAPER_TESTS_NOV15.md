# Two registered paper tests from the quant round (owner's "A", Nov 15 2026)

The quant round (Ideas #404, `research/quant/EXAM_FINAL.md`) found no rule that passed its exam. Two leads are worth
a forward test on today's market. The owner chose A: test both in paper. Neither one touches BOOST's trading, its
paper wallet, its certification or its policy fingerprint (1eef0f8e). Each one keeps its own paper book.

This file fixes both tests **before they start**. Changing anything here after a test starts is an amendment. It is
logged in `research/EXPOSURE_LOG.md` the same day, and the owner decides it.

## Test L99: the late-curve rule on the bot's 5-s look

Frozen from `research/quant/auditor/finalists.py` (`late_poll99_tp17_day`; engine `aud_late.py`).

- **Universe.** Every pump.fun curve the scanner's feed shows:
  - standard (constant product within 2% of the standard one), SOL-quoted;
  - creator fee at most 1%, at most 12 h old;
  - each coin judged once.

  The rule doesn't use BOOST's 60%/97%/under-its-high trigger checks.
- **Buy.** At the first 5-s look whose latest curve state is at 0.99-1.01x the graduation price on a curve that hasn't
  completed. 0.07 SOL, paper. Filled at the curve's price when the buy path completes, about 1-2 s later. There is no
  buy if the curve completed first; that failed attempt is recorded with its network fee. No fills 00:00-05:59 UTC.
- **Sell**, whichever comes first:
  1. on the curve, a price 20% under the fill;
  2. in the pool, the first price at or above 1.7x the fill;
  3. otherwise at graduation + 302 s.

  Each sale is filled at the price when its path completes.
- **Costs.** The audited ones: `SideCosts.realistic`, about 3.0% a round trip at 0.07 SOL, plus failed buys' network
  fees.

## Test E120: the early model, 120 s after the scanner first sees a coin

Frozen from `research/quant/strat-wild/finalists.py` (`wild_early_gbm`). It uses the model fitted on all
discovery days (`models/early_look_gbm.txt` and its config).

- **Universe.** Every coin the scanner first sees at 60%+ of the graduation price, with the scanner's own checks
  (standard curve, creator fee, age), each judged once.
- **Buy.** At first sight + 120 s, the model scores the coin from the same features as the research code, computed
  from the bot's own live data. It buys when the forecast is a gain and the price is at most 97% of the graduation
  price. 0.07 SOL, paper, at most 2 positions open, filled at the curve's price when the buy path completes.
- **Sell.** Today's hybrid after graduation (at g+30 s, sell if under 1.1x the graduation price, else sell at
  g+302 s). On the curve, sell by 59 min after the trigger.
- **Costs.** As L99.

## The read (both tests, each read once through `research/registry.py`)

- **When.** At 150 closed trades, or 60 days after the test starts, whichever comes first. Under 30 closed trades at
  60 days reads INSUFFICIENT.
- **GO.** The day bootstrap's P(mean <= 0) is under 0.05, AND the mean without the top 1% is above zero. The read
  also says whether the mean reaches the owner's +3% a trade.
- **Before the read**, only mechanism shows: decisions, fills, failed fills, open positions, data gaps. No price,
  return or win count. That follows the blinding rule: no BOOST-family outcomes after Oct 17 until a registered
  read.
- **A GO is not real money.** It goes to the owner with the certification's own steps.

## Build requirements

- **Parity first.** Each rule's live code must reproduce the research code's decisions on the old history before
  it runs:
  - L99: the auditor's 601 discovery trades;
  - E120: strat-wild's 516.

  Both are fed through the live decision and feature code. A test proves it.
- **No new heavy dependency in the bot.** E120's LightGBM model is evaluated from its text dump in plain Python,
  checked against LightGBM's own predictions in a research test.
- **Separate books, no effect on BOOST.** Unchanged:
  - BOOST's trades;
  - the paper wallet;
  - the vault;
  - `max_positions`;
  - the certification;
  - the policy fingerprint 1eef0f8e.
- **The owner's machine.** It runs on the home PC (Windows), within the RPC budget, and switches off with one config
  flag each.
