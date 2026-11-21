# Ten fresh days, Oct 7 - 16, for a one-shot test (round 3, Nov 21 2026)

## The answer

- **Yes, we can get Oct 7 - 16 in the same detail, free.** The source is `streppy/solana-pump-open` on Hugging Face.
  It is MIT-licensed, public, and needs no account or key.
- **It is the same data as the old set.** On Oct 6 its curve trades equal Slinky21's row for row. Its pool swaps
  match too.
- **Cost: $0 and no Helius credits.** The laptop downloads about 51 GB. It keeps a 1.3 GB pack.
- **Effort.** The script is written and tested: `research/fresh_data.py`. The owner types 3 commands. The laptop
  then runs alone for about 1 - 3 hours.
- **Then one scoring run, once.** It tests A, B and (e) against today's rule on days that nobody has used to fit or
  score them. Those days also come after pump.fun's Oct 8 change.

## Why this source

The old data ends Oct 8 03:30. Its maker, Slinky21, last uploaded on Oct 10 and has released nothing newer. So the old
source covers only Oct 7 of the ten days.

`streppy/solana-pump-open` has one folder per UTC day from Oct 5 to Nov 19. Each folder holds pump.fun's and
PumpSwap's own on-chain events. That includes every curve trade, with its wallet, side, SOL, tokens and the curve's
state. It also includes every pool buy and sale.

**Checked on Oct 6.** Oct 6 is old research data that has already been read, so the check is safe.

- I took a 90-minute slice of curve trades, 45,549 rows.
- 45,538 of them were identical in both sources: price, tokens, curve state, creator fee, wallet and second. The
  other 11 are rows that Slinky21 stored without a transaction index.
- No row was extra.
- In the pools, streppy had every one of Slinky21's 190,716 swaps but 7.
- Slinky21's SOL figure is the user's side of each pool event. The script uses the same field.

**Then the whole pipeline ran on that slice.** It went through the real adapters and history_v2's own curve and pools
steps:

- the 14 old triggers came back with every field equal;
- graduation times matched (10 of 10);
- curve rows matched (2,957 vs 2,957);
- every old pool swap came back with the same SOL.

The test used about 80 MB of downloads, all of it Oct 6. No fresh day was opened: for Oct 7 - 16 I read only file
names, sizes, row counts and time ranges.

**Known differences.** None of these changes the format.

- **Pool swap times.** The fresh swaps carry the block's time in whole seconds. The old swaps carried Slinky21's own
  clock, a median 1.1 s later.
- **The overflow buy.** From Oct 8 16:33, pump.fun's overflow buy is each new pool's first swap. This is a real
  chain trade that didn't exist before Oct 8.
- **Oct 7.** streppy doesn't list Oct 7 among its complete days, but its own checklist covers the whole day. Its trade
  count also matches Slinky21's (4.49M). The script refuses any day with a hole of 2 minutes or more.
- **The first days' wallet record.** The 7-day wallet record for Oct 7 - 9 leans on the old days. Those lack
  Oct 2 - 3, as in the old research.

## The sources

| Source | Oct 7 - 16 at this detail? | Cost | Account or key | 10 days | Verdict |
|---|---|---|---|---|---|
| **streppy/solana-pump-open** (Hugging Face) | **Yes**: curve trades with wallet, side, SOL, tokens and reserves; PumpSwap buys and sales; migrations; every day Oct 5 - Nov 19 | **$0** | **None** (MIT) | ~46 GB download, 1.3 GB pack | **Use it** |
| Slinky21/Pumpfun_v2_dataset (the old source) | No: it ends Oct 8 03:30, with no newer release | $0 | None | - | Cross-check only |
| pumpdata.fun | Its free sample is Oct 15 only, with landed and failed trades. Its full archive has every day | $250 for 30 days, priced by the day (~$83 for 10 days) | An order with contact details; card or USDC | ~10 - 15 GB | Backup if the check fails |
| Dune | Yes (decoded pump.fun and PumpSwap tables) | Free plan is view-only now; a 7-day trial, or ~$65 a month | Account and API key | - | Not needed (stopped there) |
| Google BigQuery (crypto_solana_mainnet_us) | Raw instructions only, to decode ourselves; known multi-day lags | Free 1 TB of queries a month, likely too little | Google account | - | Not needed (stopped there) |
| Bitquery | Yes, with history | Archive is $70+ a month on top of a plan; the trial is real-time only | Account and key | - | Not needed (stopped there) |
| Flipside, Allium | Solana tables; terms unclear (Flipside) or enterprise (Allium) | ? | Account | - | Not needed (stopped there) |
| Helius (the owner's key) | Possible: `getTransactionsForAddress`, but finding the losers needs every pump.fun trade (~45M) | ~4.5M credits; the free plan has 1M a month and the bot uses ~0.6M. So one month of Developer ($49), plus a new decoder | Have it | - | No |
| Old Faithful (the public ledger archive) | Yes, the whole ledger | $0 | None | 9 epochs of 640 - 800 GB each (~6.5 TB) | Too big |
| Other Hugging Face sets (evnisv, loopholetape, Obliviongt, a Bitquery sample) | No. evnisv needs the owner's approval to open, and by its file names keeps a few minutes a coin; the others are one row a coin, or summaries | - | - | - | No |

## The owner's steps (laptop, Command Prompt)

1. **Update the code.** Once Claude says it's merged, update the laptop's copy as usual (`git pull` in the
   ClaudeBot folder). You need about 20 GB of free disk.
2. **Run it.** `python research\fresh_data.py all --rate 0 --threads 6`

   It downloads, checks each file's sha256, builds Oct 7 - 16, and checks Oct 6 against the old data. It takes about
   1 - 3 hours. If it stops, run the same line again: it resumes.
3. **Send Claude the CHECK lines.** These are the lines at the end. They show agreement rates only, never results.
4. **Push.** `python research\fresh_data.py push`

   This sends the 1.3 GB pack to the data repo's own branch, `fresh-oct07-16`. It never goes to main, so the
   agents never see it.

## How it would be used: one pre-registered test, scored once

**Before anyone opens a fresh day.** The lead writes `TEST.md` here and commits it. It holds:

- the hash of each frozen candidate:
  - A and B: `round2/nevergrad/candidate.json`, fitted on all 48 old days, with its threshold and B's farmer rule;
  - (e): SD300's frozen model, `round2/sd300_model.json`, with its rolling 7-day 70th-percentile skip;
- the commit of the feature code;
- the fresh pack's MANIFEST sha256.

Making the data doesn't touch any of these. qlab already locks the fresh days (`qlab.FRESH_FROM`): every loader
refuses them unless `QLAB_FINAL_EXAM=1`.

**The one run (the lead session).**

1. `python research/fresh_data.py combine --old <old pack> --fresh <fresh pack> --out <folder>`
2. Set `QLAB_DATA` to that folder, `QLAB_HOLDOUT_FROM=2026-10-07` and `QLAB_FINAL_EXAM=1`.
3. Build the rule's outcomes the usual way: `build_outcomes`, then the look prices. This is the paper system's own
   replay at the audited costs.
4. Apply each frozen candidate to the fresh days' eligible buys.
5. Score it once.

**The base: today's rule.** Its mean a buy on the 10 days, with a 90% interval. It has no pass line: it shows whether
the rule still loses.

**Each candidate (A, B, (e)).** It gets the same read as SD300:

- the lift: the kept buys' mean minus all buys' mean, on `ret` and on `ret_look`;
- P: the share of 10,000 same-share random skips, shuffled within each day (seed 7), that reach the lift;
- a 90% interval, resampling whole days (2,000 times, seed 7);
- the lift without the top 1%;
- the kept buys' own mean;
- the skip share.

**A candidate "holds" when all three are true:**

1. P < 0.05 / 3 on `ret`, because three candidates are tested;
2. the lift without the top 1% is above zero;
3. the lift has the same sign on `ret_look`.

**Reported beside it, not judged:** Oct 9 - 16 alone (after pump.fun's Oct 8 change), and the kept buys' mean against
the +3% goal.

**How much it can tell.** Early October had ~90 eligible buys a day, so 10 days give ~900 buys. The lift's standard
error is then ~1.5 - 2 points a buy.

- It can confirm a lift of the size the research found (+4 to +5).
- It can't prove a small one (+2). A miss there means "not shown", not "false".

**One look only.** If a bug turns up after the read, the fix and the rerun go in `research/EXPOSURE_LOG.md` as an
amendment. The first number stays on record.

**What it decides.** The owner decides.

- If A holds, the case for its paid plan ($49 a month) gets stronger.
- If none holds, the 48-day lifts were mostly fitting.
- SD300 runs on either way: it is registered.
