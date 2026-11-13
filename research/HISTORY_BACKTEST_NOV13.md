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
