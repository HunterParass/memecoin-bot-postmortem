# Two registered paper tests from the quant round (owner's "A", Nov 15 2026)

The quant round (Ideas #404, `research/quant/EXAM_FINAL.md`) found no rule that passed its exam. Two leads are worth
a forward test on today's market. The owner chose A: test both in paper. Neither one touches BOOST's trading, its
paper wallet, its certification or its policy fingerprint (1eef0f8e). Each one keeps its own paper book.

This file fixes both tests **before they start**. Changing anything here after a test starts is an amendment. It is
logged in `research/EXPOSURE_LOG.md` the same day, and the owner decides it.

## Test L99: the late-curve rule on the bot's 5-s look

Frozen from `research/quant/auditor/finalists.py` (`late_poll99_tp17_day`; engine `aud_late.py`).

*Corrected Nov 15, before L99 started (EXPOSURE_LOG, amendments): the universe and buy lines were first written wider
than the rule the exam scored. They now say the research rule's own (the auditor's 601 discovery trades), and the
build's readings are written in.*

- **Universe.** The research rule's: a pump.fun coin the 5-s look has first seen at 60%+ of the graduation price on
  a curve that hasn't completed (its first sight):
  - standard (constant product within 2% of the standard one), SOL-quoted;
  - creator fee at most 1%, at most 12 h old at first sight;
  - watched until 2 h after its first trade at 60%;
  - each coin judged once.

  The rule doesn't use BOOST's 97%/under-its-high trigger checks.
- **Buy.** At the first 5-s look after first sight whose latest curve state is at 0.99-1.01x the graduation price, on
  a curve that hasn't completed, where that state came after first sight (a trade at 99% the first-sight look hadn't
  seen: the look that first sees a coin never buys it). 0.07 SOL, paper. Filled at the curve's price 2 s after the
  decision (the research's fill). There is no buy if the curve completed first; that failed attempt is recorded
  with its network fee. No fills 00:00-05:59 UTC.
- **Sell**, whichever comes first:
  1. on the curve, a price 20% under the fill;
  2. on the curve, 2 h after the look, if the coin hasn't graduated (the research code's stop);
  3. in the pool, the first price at or above 1.7x the fill, before g+300 s;
  4. otherwise at graduation + 302 s.

  Each sale is filled at the price 2 s after its decision.
- **Readings the build fixes** (before any of its data): "150 closed trades" is the first 150 closed in buy order,
  once no earlier buy is still open; a graduate with no pool price ("unpriced") and a paper trade the bot wasn't
  watching ("unwatched") are counted but not scored; it runs in paper mode only.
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

## How it runs (the build, Nov 15; nothing above is changed by it)

### L99

- **Where.** `memebot/strategy/late_curve.py` (the rule and its live driver), `memebot/strategy/paper_tests.py` (the
  book, the costs, the score), `research/paper_test_read.py` (the read, through `research/registry.py`).
- **On.** `paper_tests.l99` in config.yaml, on by default (`memebot set paper_tests.l99=false` switches it off). It
  runs in paper mode on the on-chain curve feed (`strategies.boost.scan_source` fallback or chain, as the home PC
  runs). Its start is recorded the first time it runs (journal kv `paper_test_l99`).
- **The owner's commands.** `memebot l99`, or Telegram `/research l99`. Before the read is due they print counts
  and timings only. Once it is due they print the verdict, once: it is kept in `l99_test_verdict.json` next to the
  journal and later runs repeat it. `/today` lists the test (closed trades, the day) and says READY when it is due.
- **The book.** One row a judged coin in the journal's `paper_tests` table: the look (its time, the state's age and
  slot), the decision, the fill or the failed fill with its fee, the graduation, the sale with its reason, and
  every step's time. No position, order, wallet or vault row is written; the driver holds no executor.
- **The look.** Every `scan_interval_s` (5 s), in a loop of its own beside BOOST's scan. It reads the feed's curve
  states themselves, so a curve quiet for a minute is still judged; a state older than 60 s, or from before a
  reconnect, is read on-chain first (one request a look, a coin at most once a minute).
- **The fills.** Each decision fills 2 s later at the price read on-chain then (the research's fill; the spec's
  "about 1-2 s"). A buy whose curve has completed by then is a failed buy: 0.15% of a stake, in the score.
- **The exits.** Held coins are followed write by write on the feed (the 20% drop), with an on-chain read a minute
  as a backstop; from the graduation to g+300 s the pool is read every 2 s (the 1.7x take-profit), one request for
  all held pools, on a client of its own so BOOST's 10 s quiet reads don't apply; the sale at g+302 is decided at
  g+300. As in the research code, a coin not graduated 2 h after its look is sold on the curve.
- **Data gaps, counted and left out of the score.** A graduate with no pool price by g+302 s + 60 s is "unpriced"
  (the finalist left these out too; the read adds one reported-only line with them at -100%). A paper trade open while the bot was off, asleep or stalled for 30 s+ is
  "unwatched".
- **The read, as built.** "150 closed trades": the first 150 closed trades in buy order, once no earlier buy is
  still open (so a slow trade can't be skipped). At day 60: the trades bought before then that have closed. The
  score is `qlab.evaluate`'s (2,000 day resamples, seed 7), with each day's failed buys' fees spread over that
  day's trades, as the auditor's conservative book does.
- **Parity.** `research/l99_parity.py` feeds the old history's curve and pool trades through the bot's own `judge`
  and `Held`: 601 of the auditor's 601 discovery trades, every entry, exit and return identical (largest gap 0).
  `tests/test_l99_paper_nov15.py` runs it when `QLAB_DATA` is set, and the same check on 1,500 synthetic coins
  always.
- **The universe live.** The driver keeps each coin's first sight (the first look that finds its curve at 60%+),
  the curve's reserves then, and the time of its first write at 60% (its own count from the feed's writes, fixed at
  0.60 whatever BOOST's settings say). It buys only on a state whose reserves have moved since first sight (a real
  trade: the feed's own re-reads after a reconnect don't count), inside the 2 h window (`late_curve.window_end`,
  which the parity replay uses too).
- **After a restart.** A coin is sighted afresh. A curve already at 60%+ when the bot started (first seen there in
  its first 5 minutes) has no known 60% time: if it later qualifies it is skipped and counted ("skipped: t60
  unknown"; every row records `t60_known`). Any row left open or mid-buy, however old, is closed as "unwatched".
- **The RPC budget.** While the month's projection is over the budget (utils/usage.py), L99 makes no new paper buy:
  a coin that qualifies then is counted as "skipped: rpc budget" (a data gap). Open paper trades are still watched
  and sold. After an HTTP 429 its client asks nothing for 10 s. `memebot doctor` shows its credits of the last
  24 h.
- **What is shown before the read.** Counts and timings only. Not the sales' reasons: how many trades took profit
  or were stopped is a win count, so it is printed with the verdict only (and the log says "paper sale", no more).
- **The latency, audited later.** Each row records the slot of the state the look judged, of the fill's read, of
  the state or read that decided the sale and of the sale's read, and where the graduation's time came from (the
  feed, the backstop or a sale's read). The look and the fast pass run on the test's own 5 s and 2 s.
- **For comparison only:** the spec's first wording (a buy at the first-sight look, no 2 h window) would have made
  664 buys on discovery against the rule's 601 (583 the same, 18 at an earlier look, 63 new):
  `python research/l99_parity.py --spec`, counts only. It is not what runs.
- **Cost on the home PC.** About 2 on-chain reads a buy (the fill, a sale) and one pool read every 2 s for the
  ~300 s a graduated trade is held: ~150-160 requests a trade, ~3,000-3,500 Helius credits a day at the research's
  ~21 trades a day (~0.1M a month; the feed it listens to is the one the bot already pays for). Memory: one small
  record a held coin and the mints judged in the last 26 h.

### E120: the rule is built and checked, but it is NOT RUNNING (the owner decides)

- **What is built.**
  - `memebot/strategy/gbm_text.py`: the LightGBM model evaluated from its text dump in plain Python (no lightgbm in
    the bot). Against LightGBM's own predictions: largest gap 0 on every discovery look, 1e-9 at most on 3,000
    random rows a model.
  - `memebot/strategy/early_model.py`: the features (`tape_features`, `Market`, `Regime`), the decision and the
    exits, in plain Python (no numpy). Nothing in the engine imports it.
  - `research/e120_parity.py`: the old history through that code reproduces strat-wild's 516 discovery trades:
    516 of 516, every entry, exit and return identical, and every one of the 131 features of every look equal to
    the research's as a 32-bit float. `tests/test_e120_rule_nov15.py` runs it when `QLAB_DATA` is set, and checks
    the features against `wild.py` on synthetic tapes always.
- **Why it isn't running: the bot has no live source for the features within the RPC budget.**
  - The features need every curve trade of the coin (its second, its SOL, buy or sell, the price after it) from
    15 min before its first trade at 60% to first sight + 120 s. On discovery that is ~990 trades a coin (median
    ~760), ~610 of them before first sight, for ~450 coins a day.
  - The curve feed gives one state a slot, from ~25% of the graduation price up: no trades, sides, sizes or counts,
    and nothing under 25% (half the coins go from their first trade to 60% in under ~100 s).
  - Reading the trades from the chain (the bot's tape reader, Helius history) costs 10 credits per 100
    transactions: ~100 credits a coin, ~45k a day, ~1.0-1.4M a month. The free plan is 1M a month and the bot
    already uses ~0.76M. A log subscription from first sight would see only the last 120 s (~0.25M a month by
    itself), and the model leans on the 5-minute flows (the average buy over 300 s is its second most used
    feature).
- **Two smaller gaps the owner should know of**, whatever is decided:
  1. Six features are BOOST's own last 10 and 30 closed trades, known a minute after each sale in the research.
     Live, the shadow book scores a trade minutes to hours later, so the bot would see them late.
  2. Seven features count the market's triggers and graduations by each coin's first trade at 60%; the bot learns
     of a coin a few seconds later, at first sight.
- **Two things the research's book did that the parity replay copies** (a live book couldn't): each day's two
  slots start empty, and a buy whose sale can't be priced is left out without taking a slot.
- **The owner's choices.**
  1. A paid RPC plan (Helius Developer, about $49 a month, 10M credits): then build the recorder (one history
     read and a log subscription a coin) and the live driver, about 2-3 days, and E120 starts.
  2. An amendment: features from the feed's states instead of trades. That changes the registered rule and needs
     its own check of how far the model's decisions move first.
  3. Leave E120 unbuilt and run L99 alone.
