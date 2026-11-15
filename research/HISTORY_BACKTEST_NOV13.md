# The old-history backtest (Nov 13, Ideas #400)

The owner asked why we wait weeks when we could backtest, then said yes to checking the cost and "go write that up".
`research/history_backtest.py` is built and tested on synthetic data. It needs a Dune API key to run.

## What it does

1. **Fetch.** For each day from Jul 21 (when pump.fun's BOOST buyback began) to Oct 16, one SQL query runs on Dune
   over `dex_solana.trades`, which holds pump.fun's curve and PumpSwap trades. The query returns:
   - every coin that first crossed 60% of the graduation price that day: its trigger time, its first 85%, its
     graduation, and its 5-minute tape volume;
   - 1-minute bars for the hold;
   - 1-second bars around the buy and the sale.

   Each day is saved gzipped under `research/history_backtest/raw/`. These files are large and not committed.
2. **Replay.** The paper system's own `ShadowBook` scores each trigger on a scratch journal, with today's default
   settings (85% buy with the 15 s look, 2 h curve sale, 30 s hybrid, sale at g+300). This is the same code that
   scores the shadow trades on the home PC. The data comes through `HistoryApi`, which answers the book's usual
   lookups from the bars.
3. **Read.** The rule's buys are counted as the certification counts them (`certify.eligible`: daytime only), at
   the audited costs, week by week: buys, mean, median, graduation share and jackpot share.

## What it can and can't say

- **Jul-Sep is not fresh for the rule.** The 85% level and the no-stop rule were chosen on downloaded Jul-Sep
  climbs (the Sept 28 sweep, `research/entry_rules_study.py`). So this run can't prove today's edge; only the
  certification can. What it adds:
  - every coin, not a downloaded sample;
  - today's full exits;
  - results week by week. That answers the owner's real question: **does the rule survive a cold month?**
  - a second look at V (its 100.6 SOL cut was chosen on F) and at the night skip, on weeks neither was chosen on.
    These are reported only and never replace their registered reads.
- **Calibration.** Sep 25 - Oct 15 overlaps F, which is already read. `calibrate` scores those days here and prints
  F's numbers for the same days. If the two disagree badly, the method is off and the Jul-Sep numbers mean little.
- **Not rebuilt:**
  - pump.fun's mayhem flag. Mayhem coins (about 1 in 5) get no buyback. Graduated mayhem coins are counted here,
    so results lean low. `discover` checks whether Dune has the decoded create call that carries the flag.
  - the creator-fee check, the holders read, the 2-slot limit, and real fills.
- **Prices.** Bars are built from each trade's own SOL/token amounts. The home PC uses the curve's reserves after
  each trade. The difference is small, and `calibrate` measures it.

## Blinding

- No query reaches 2026-10-17 00:00 UTC. `window()` refuses any day whose data would get there.
- The last triggers stop 6.25 h before the cutoff, so every hold ends before it. The tests check every timestamp in
  the SQL.
- Nothing here reads the bot's journal.

## Cost (checked Nov 13; see Ideas #400)

| Route | Cost |
|---|---|
| Dune trial (new account) | $0: 7 days, 2,500 credits, API included |
| Dune Analyst | about $65-75 a month (third-party figures; check dune.com/pricing) |
| Our own RPC | can't list coins that never graduated, and takes ~15 min a coin |

The result size drives the cost: about 10-20 credits per MB exported, plus compute.

- **Probe first.** `fetch --day 2026-08-01` prints one day's size and credits.
- **Then sample.** `--every 3` (every third day, evenly spread) probably fits the trial.
- **Full run.** All 88 days probably needs a month of Analyst.

## Steps once the owner has a key

1. **Owner:** make the Dune account (the trial starts then), and enter the key in the secure form Claude opens for
   `api.dune.com` (header `X-Dune-Api-Key`). Never paste it in chat.
2. `discover`: a few credits.
3. `fetch --day 2026-08-01`: the probe.
4. `fetch --every 3`, or all days.
5. `calibrate`, then `replay`.
6. Write the weeks into Ideas #400 and tell the owner.

## Nov 14: the free data (research/history_v2.py)

The owner found Slinky21/Pumpfun_v2_dataset on Hugging Face (CC BY 4.0; credit: "Data provided by [Slink21]. Pumpfun
Solana Dataset (2026)."). It holds:

- `trade`: pump.fun's trade events with the curve's virtual reserves. Prices are exactly the bot's.
- `swap`: every DEX swap, PumpSwap's included.
- `graduate`: the migrations.

It runs from Aug 9 to Oct 8, in ~12 h files, each stamped with its end time. `research/history_v2.py` turns it into
this backtest's day files, so no Dune account is needed for those weeks.

**What the footers say (Nov 14):**

| Files | Count | Span | Size | Holes over 2 min between files |
|---|---|---|---|---|
| trade | 123 | Aug 8 21:15 - Oct 8 03:30 | 36.3 GB | 6, the longest 12.8 h |
| swap | 121 | same | 277.5 GB | 4, the longest 18.4 h |
| graduate | 121 | same | small | many, the longest 28.7 h |

Because of the graduate holes, a coin's graduation is read from its own curve instead: the completing buy, when the
real token reserves reach 0. Days whose span crosses a trade or swap hole are skipped and listed. One 12 h trade file
checked in full had 1.58M trades and no 35 s without one.

**How it runs.** It runs on the owner's PC, because the cloud session reads ~8 MB/s and the home line is ~90 MB/s.
Each file is downloaded, read with DuckDB (2 cores), and deleted. Downloads are capped at 15 MB/s each (3 at once), so
the bot's feeds keep their room; `--rate 0` lifts the cap. It is resumable.

1. `files`: the footers.
2. `curve`: the triggers and their trades, a day at a time.
3. `pools`: PumpSwap swaps 0-15 min after each graduated trigger, read from the swap files.
4. `build`: the day files.

The whole pipeline is tested offline on synthetic files in the dataset's layout (`tests/test_history_v2_nov14.py`).

**The owner's commands (Command Prompt, after the update):**

```
cd %USERPROFILE%\ClaudeBot
.venv\Scripts\activate
python -m pip install duckdb
python research\history_v2.py all
python research\history_backtest.py calibrate
python research\history_backtest.py replay
```

`calibrate` scores Sep 25 - Oct 7 both ways (this data against F); `replay` prints every week from Aug 10. Both are
before the blind.

## Nov 16: the review before the next run (two real trade files, Oct 5 03:28 - Oct 6 03:28 UTC, against F)

**Why the populations differed.** Of 1,302 coins with a curve trade at 60%+ in 20.5 h:

| Coins | Share | What they are | F saw |
|---|---|---|---|
| 307 | 24% | not a standard curve (298 pay Mayhem's fee wallets; constant product 1.2x-66x off) | 0 |
| 399 | 31% | bought to graduation at once (295 by their first 60% trade, 104 within 5 s) | 2 |
| 594 | 46% | ordinary coins | 359 |

- A 5 s look at the curve finds 511 of the ordinary ones in range. F's scanner read pump.fun's old list of the 100
  most recently traded coins and found 361 (65%): a median 15 s after the first 60% trade, 10% of the coins that
  stayed at 60%+ under 5 s, 70-80% of those that stayed minutes. So ~1.4x more triggers and candle entries here than
  in F is expected.
- Graduated: 60% of triggers here (F 63%), 85% of candle entries (F 83%). The earlier 67% was the Mayhem curves:
  182 of them "reached 85%" on their bent prices and none graduated.
- Graduation here is pump.fun's own pool time within a second (227 of 227 coins: -1 to +3 s).

**What changed.**

1. The bot's own look at 85% is emulated (`history_backtest.look`, the engine's rules on 5 s scans). Before, every
   candle entry counted as the rule's buy; on F (Oct 9-14) the look refused 161 of 540 entries and those lost 20% a
   trade against +4% for the rest.
2. The scanner's first look is worked out in the curve pass from every trade, for every coin (before: only for
   coins at 85% within 4 minutes; the others were taken as seen).
3. A coin is judged once across days; a graduated coin with no pool trade in the data is left out and counted; a
   candle entry whose coin graduates within 10 s of the buy candle's start is left out as live mostly misses it
   (`RACE_S`; the read prints the result with them kept).
4. Every step is versioned and written whole: `all` after an update redoes what changed. The scratch journal's
   write-ahead log is cleared. Days are replayed one at a time (memory).

**Measured, not applied.** pump.fun's candles fit this data's minutes best with its clock one second ahead of
block time (90 of 91 entries in the same candle against 85 of 89).
