# The quant round (Nov 16, Ideas #404): the brief every research agent reads first

The owner chose A after the old-history read: use the old history to look for a rule that makes money, then prove
it. Seven agents work at once:

- three on **the filter** (which of today's buys to skip),
- three on **wild new strategies**,
- one on **exits** (stops, take-profits, trailing, partial sales).

Read `ideas.md` section 1 (the owner's standing rules) and this file before anything else.

## 1. What the bot does today (BOOST, the rule your work is scored against)

1. **Trigger.** The scanner looks at pump.fun's bonding curves every 5 s. A coin triggers at the first look that
   finds it at 60%+ of the graduation price. It is judged once. Skipped:
   - past 97%;
   - more than 15% under its high;
   - a non-standard curve (Mayhem);
   - a creator fee over 1%;
   - older than 12 h.
2. **Buy.** At 85% of the graduation price, after a 15 s look (not past 97%), within 2 h of the trigger.
   0.07 SOL a buy; at most 2 positions at once.
3. **Sell.** When the curve completes, the coin graduates into a PumpSwap pool. pump.fun's buyback agent then buys
   it for about 5 minutes (~30 buys about 11 s apart, ~17.6 SOL). The bot's hybrid exit:
   - at g+30 s (g = graduation), it sells if the coin is under 1.1x its entry;
   - otherwise it sells into the agent's buys at g+294-306 s.

   If the coin never graduates, a 2 h curve time stop sells it.
4. **Costs** (audited against real fills; `qlab.costs()`): about 3.0% a round trip at 0.07 SOL.
   - buy: 1.37%
   - pool sale: 1.33%
   - curve sale: 1.37%
   - fixed: 0.31%
   - one more sale: 0.15%

## 2. The data and the lab

`research/quant/qlab.py` is the only way in. It holds the loader, the costs, the fills, the score and the lock.

- **Where:** the data is in `/home/user/ClaudeBot-data` (`QLAB_DATA`). It covers Aug 9 - Oct 8 2026 (pump.fun's
  own trade events via Slinky21's dataset, CC BY 4.0), so it is all before the blind.
- **Tables:**
  - `coins()`: a row per trigger coin, with the rule's outcome where it bought. `ret` is the net % at audited costs
    under today's hybrid exit. `eligible` marks the certification's buys: daytime, the bot's look bought.
  - `curve()`: curve trades, from 15 min before the trigger to ~4 h after the first 85%.
  - `wallets()`: the same trades plus the wallet. Up to 1 h after the trigger. Only once `has_wallets()` is true;
    the owner's laptop pushes it later today.
  - `pools()`: PumpSwap swaps from the graduation to 15 min after it.
  - `bars()`: 1-minute and 1-second bars.
- **Score:** `evaluate()` and `report(name, rows, tried)` give one number set everyone shares. The 90% interval comes
  from resampling whole days, and the bar to pass gets stricter with every variant you tried.
- **Baseline:** `baseline()` is today's rule on discovery. Beat it.
- **Python:** `/home/user/ClaudeBot/.venv/bin/python` with numpy, scipy, scikit-learn, lightgbm, pandas, pyarrow and
  duckdb.
- **Shared machine:** 4 cores and 15 GB for seven agents. Use `qlab.con()` (2 threads), keep a process under ~2 GB,
  and run one heavy job at a time. Cache what you compute under your folder's `cache/` (ignored by git).

## 3. The split, which you may not cross

- **Discovery:** trigger days before **2026-09-14**. Everything you learn, tune and choose comes from these days.
- **Holdout (the final exam):** 2026-09-14 on. Every qlab loader refuses those days.
  - Never set `QLAB_FINAL_EXAM`.
  - Never read the data files around qlab for those days.
  - Never infer them from other notes. `Ideas.txt` #400 and `ideas.md` quote whole-history results, including a
    buy-level comparison: don't use them, and decide only from discovery numbers.
- **The exam:** the lead session scores your frozen finalists on the holdout, once. A rule tuned on what the exam
  holds would be worthless, and so would yours.

## 4. The traps (each one has fooled a backtest here before)

- **Survivorship.** Every coin in the data crossed 60%. An entry before the scanner first sees it (`seen_ts`) picks
  winners with hindsight, and `qlab.check_entry` raises on one. You can't buy coins before 60%: the data has no
  coins that never got there.
- **The future in the columns.** These are all known only later, so a feature at decision time may use none of them:
  - `g` (graduation time, and whether there is one), `t85`, `ret`, `bought`, `look`/`look_ts` at an earlier
    decision;
  - any trade after the decision time.

  Build each feature from trades with `ts <= the decision time`.
- **Fills.** A decision at t fills at the price `LATENCY_S` (2 s) later (`fill_curve`). On the curve that is the last
  trade's price; in the pool it is the last swap's.
- **Data edges.** The pool is known only to g+900 s, and `pool_px_at` raises past it. The curve is known only to
  ~4 h after the first 85%.
- **Size.** 0.07 SOL a trade. A bigger size moves the curve; the curve's impact is about size/60 SOL in %.
- **Positions.** The bot holds 2 at once. If your rule holds more, say how many at most; the exam reports it.
- **Fragility.** Report the share of buys kept. A filter that keeps 5% of buys at +20% is three lucky coins.
  `mean_wo_top1pct` shows whether a result is a few jackpots.
- **Counting.** Count every variant you tried, thresholds included, honestly, and pass it as `tried`. Twenty
  thresholds tried means one fluke expected.
- **Your own validation.** Inside discovery, choose on earlier weeks and check on later ones (walk forward). An
  idea that only works on one week isn't one.

## 5. What you deliver

Work in your own folder, `research/quant/<your name>/`, in your worktree. Commit there and never push.

1. **`RESULTS.md`:**
   - what you tried, and how many variants;
   - the `qlab.report` lines, the baseline's beside them;
   - what worked and what didn't, in plain words;
   - your finalists.
2. **`finalists.py`:** at most 3 finalists, as `FINALISTS = {"name": fn}`.
   - Each `fn(lab, day)` returns the day's trades: dicts with `mint`, `day`, `entry_ts`, `exit_ts`, `ret` (net %
     through `lab.net`, one stake each) and `size` (stakes, default 1).
   - **Frozen:** anything trained is saved in your folder and loaded, never fitted at exam time.
   - It may read `day` and earlier days only, and on `day` only what the decision time allows. It must run on any
     day through qlab alone: the exam runs it on the holdout days.
3. **The last message of your run:** your finalists' discovery `report` lines, and one honest sentence on how likely
   each is to hold up.

The rules from `ideas.md` section 1 apply. Never read or print `.env` or any secret. Never push. Nothing goes to
live trading: whatever survives the exam becomes a proposal for a fresh registered paper test, and that's the
owner's decision.

## Added Nov 21: the pool's clock (research/quant/round3/pool-holes/RESULTS.md)

- The old data's pool swaps are stamped with the collector's receive time, not the block's: a median 1.25 s late,
  and up to ~13 min in a backlog. Most of the "pool holes" were this clock.
- **New pool work uses block times:** `qlab.pools(clock="chain")` and `exitsim.load(..., clock="chain")`. The
  defaults stay the receive stamps, so every past number reproduces.
- 58 graduates have real gaps, from feed outages and a cut window. Flag them with
  `qlab.coins(..., with_pool_flags=True)`. Don't drop them: they are good coins.
- Paired gains barely move (filter A +4.92 to +5.15). Absolute levels move a little: today's hybrid goes from -2.97
  to -2.90 a buy, and its median from +1.43 to +0.78.
- exitsim's C1 fix is the one default change: a pool fill waits at most 5 s for its first swap.
- The fresh days (Oct 7 - 16) carry real block times. Compare them with the old days on block times.
