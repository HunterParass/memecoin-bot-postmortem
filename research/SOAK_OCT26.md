# Will the bot still be fast and small after six months? (soak test, Oct 26 2026, round 4)

**Short answer.** Mostly yes, after six small fixes; size is the real problem. At today's rates the journal is
**1.0 GB after 30 days, 2.2 GB after 90 and 3.6 GB after 180**, and it keeps growing by ~16 MB a day. Half of it is
one table nobody reads beyond a week: `migration_curves` (every graduation's price each minute for 2 h, never pruned,
1.9 GB at 180 days). With `storage.backup_keep: 7` the backups folder holds seven copies: ~25 GB at 180 days.

Before the fixes, these grew with the journal and ran on the bot's event loop (where a block delays every exit
check): the daily summary's after-graduation baseline (4.5 s at 180 days), the certification's daily settling pass
(1.5 s), the buyback watch's query (56 ms **every minute**), the parse of every closed position's record (0.4 s, daily
and at the review), the nightly review's reads, the daily prune and the equity reads. Fixed (numbers below, each with
the same results as before, tested). Still on the event loop and not fixed here: the baseline's fixed cost
(~2-3 s once a day, ~470,000 rows of the last 7 days), the weekly model refit (4.5 s at 180 days) and the nightly
review's context (~0.8 s). Nothing changes a trading decision; `certify.policy_fingerprint` on defaults is still
`c482bc9e`.

## How it was measured

`research/soak_journal.py make --days N --out <file>` writes a journal at today's rates through the bot's own code
(Store methods, ReputationDB, OutcomeTracker, Attempt, the migration-curve recorder's schema and insert), so every
table and JSON shape is the real one; `bench <file>` times each job in-process; `profile-sim <file>` runs `memebot
simulate` under cProfile on a copy. Rates a day:

| what | a day | from |
|---|---:|---|
| BOOST triggers (shadow trades: features sampled from research/shadow_oct16.csv, 18 variants, touch, policy score) | 70 | brief |
| ...with candles / curve tape / 1 s path / decision path + raw trades / late buyers | 70 / 63 / 20 / 11 / 8 | the code's own conditions |
| paper round trips (buy, 1-2 sales, an order attempt each; a price tick a second while held, 89% graduate) | 80 | brief, Oct 16 export |
| graduations (event, graduates row + 24 h summary, migration curve minutes 0-120, 92% found) | 600 | brief |
| buyback probes | 47 | 1,400 a month |
| opportunity ledger (watch, look, price, decide, end; "up" every 600 s) | ~400 | engine._opp |
| evaluations / observations (the watchlist strategies; BOOST-only defaults write none) | 3,000 / 540 | `memebot simulate`, 24 h |
| equity rows | 1,440 | one a minute |
| pump.fun launches (+ creators) | 24,000 | launches_1h in the Oct 16 export |

Each generated day ends as the bot's does: `Store.prune` (45 days), `prune_raw` (120), `ticks_prune` (7) and
`ReputationDB.prune` (30). Price ticks are written for the last 8 days only and evaluations for the last 46 (the rest
would be pruned anyway). The real export showed 200-430 triggers a day in early October; everything shadow-book shaped
scales linearly with that (multiply by ~3.5 at 250 a day: `make --scale`).

The machine (4 cores) was shared with 14 other agents; load averages ran from 1 to 37. The tables below are from runs
with the load under ~3, the before and after runs back to back; the fixes' own numbers are A/B runs that alternate the
old and new code on the same journal (medians of 5), so load hits both alike.

## Size

| days | journal (with -wal) | growth a day | without the watchlist tables | without them and migration_curves |
|---:|---:|---:|---:|---:|
| 30 | 1,015 MB | | | |
| 90 | 2,156 MB | 19 MB | | |
| 180 | 3,585 MB (+220 MB of new indexes after the fixes) | 16 MB | ~3.0 GB | ~1.1 GB |

`storage.warn_size_mb` (2,000) trips at about day 85. The -wal file is ~0 after a clean close (a few MB while running).

Biggest tables at 180 days (MB, table + its indexes):

| table | MB | rows | grows | kept |
|---|---:|---:|---:|---|
| migration_curves | 1,912 (+209 new index) | 12.0 M | 10.6 MB/day | forever |
| observations (watchlist only) | 406 | 97,200 | 2.2 MB/day | forever ("ML observations are kept") |
| evaluations (watchlist only) | 193 | 135,000 | | 45 days |
| trigger_tapes | 185 | 7,620 | | 120 days |
| launches + 3 indexes | 226 | 809,000 | | 30 days (graduated/rugged forever) |
| graduates | 118 | 108,000 | 0.65 MB/day | forever |
| shadow_candles | 110 | 12,600 | 0.61 MB/day | forever |
| price_ticks + index | 93 | 599,000 | | 7 days |
| creators + index | 82 | 570,000 | slowly | one-offs 30 days, the rest forever |
| shadow_trades | 52 | 12,600 | 0.29 MB/day | forever |
| price_paths / decision_raw | 35 / 30 | | | 120 days |
| decision_paths | 22 | 1,980 | 0.12 MB/day | forever |
| positions / order_attempts / equity / trades | 20 / 13 / 16 / 8 | | 0.3 MB/day together | forever |
| events (the ledger forever, other kinds 45 days) | 17 | 91,000 | | |

## Wall times (seconds unless ms; one run each, load < 3)

| job | where | 30 d | 90 d | 180 d | 180 d fixed |
|---|---|---:|---:|---:|---:|
| `memebot report` | owner | 4.7 | 7.0 | 10.8 | 7.4 |
| daily summary (`daily_report`) | **event loop**, daily | 3.1 | 4.5 | 6.0 | 4.1 |
| ...its after-graduation baseline | **event loop**, daily; report | 2.1 | 3.1 | 4.5 | 2.0-3.0 |
| certification settling pass (a day due) | **event loop**, daily | 0.22 | 0.52 | 1.5 | 0.06 |
| certification lines | report | 0.26 | 0.55 | 1.3 | 1.3 |
| whole shadow book (`all_trades`), each read | report x3, export, refit | 0.22 | 0.64 | 1.3 | 1.3 once, then 16 ms |
| graduation model refit | **event loop**, weekly | 2.1 | 2.5 | 4.5 | 4.5 (not fixed) |
| nightly review context (`build_context`) | **event loop**, daily | 0.31 | 0.61 | 1.7 | 0.8 |
| buyback_due | **event loop**, every 60 s | 10 ms | 27 ms | 56 ms | 1 ms |
| daily prune (events, evaluations) | **event loop**, daily | 58 ms | 68 ms | 97 ms | 2 ms |
| prune_raw / ticks / reputation | **event loop**, daily | 12 / 79 / 411 ms | 16 / 58 / 236 ms | 24 / 57 / 124 ms | same |
| restart (Engine, shadow book load, restore_state) | start | 0.21 | 0.29 | 0.46 | 0.31 |
| ledger reconciliation at restart | start | 20 ms | 66 ms | 131 ms | 132 ms |
| first start with this version (builds the indexes) | start, once | | | | 10.2 |
| per-scan reads (market_pace, graduates_due, ledger_end, policy/pace passes) | event loop | <= 2 ms | <= 2 ms | <= 2 ms | <= 2 ms |
| dashboard live (every 2 s) / summary (30 s) | dashboard process | 0.21 / 0.36 | 0.31 / 0.51 | 0.24 / 0.56 | 0.25 / 0.58 |
| dashboard trades / insights | dashboard process | 1.2 / 2.2 | 1.5 / 2.2 | 1.3 / 2.5 | 1.5 / 3.6 |
| export-shadow / export-graduates | owner | 0.5 / 1.7 | 1.3 / 7.1 | 2.3 / 14.1 | 2.7 / 10.1 |
| tax-export (paper included) / doctor | owner | 0.9 / 0.5 | 3.9 / 1.7 | 5.4 / 1.9 | 4.6 / 1.7 |
| nightly backup (`backup_to`, worker thread) | thread | 8.2 | 6.7 | 14.4 | 17.3 |

Single runs vary ±30% (the dashboard's trades and insights, export-graduates and the backup moved both ways with no
code change). `memebot simulate` under cProfile on a copy of the 90-day journal (180 simulated minutes, 12 s): the
per-scan journal reads cost 0.1 ms each (2,323 queries, 0.26 s); the time goes to commits (1.35 ms each, the WAL's
fsync: 3.5 s for 2,566) and to saving each held position at every pass (`upsert_position`, asdict + deepcopy). Neither
depends on the journal's size.

## The fixes (Oct 26, round 4), A/B on the 180-day journal

| # | what | before | after | same results |
|---|---|---:|---:|---|
| 1 | the baseline's 7 days through an index on `migration_curves(migrated_at)` (`ORDER BY +mint, minute`: the planner walked the whole primary key to skip a sort) | 4.30 s | 1.75 s | yes (rows and trades) |
| 2 | index `graduates(ts)` for `buyback_due` (every minute) | 49 ms | 0.3 ms | yes |
| 3 | the certification's settling pass reads triggers from 2 days before its first day due (`certify._trades_from`; a buy comes at most 6 h after its trigger), not the whole book | 1,677 ms | 43 ms | yes (ledger identical; the test fails with no lookback) |
| 4 | a reader's book (`boost_book` without an api: report, live-check, dashboard) keeps its parse of the store while the journal is unchanged (total_changes + data_version); the bot's own book doesn't | 3 reads: 4.0 s | 1.3 s + 2 x 16 ms | yes |
| 5 | `asleep_s` (whether a closed position was watched) answers "never asleep" without parsing the record when it says `"asleep_s":0.0,` once | 392 ms over 14,400 positions (x5 in the report, x1 daily, x1 review) | 61 ms | yes (every edge case in the test) |
| 6 | indexes `equity(ts)`, `evaluations(ts)`, `observations(kind, ts)`: the dashboard's newest equity row (every 2 s), the watched hours, the daily prune, the review's last day (`ORDER BY +id` keeps the journal's order, which decides ties and the list's cut) | 118 ms / 23 ms / 97 ms / review 1.7 s | 0.1 ms / 0.1 ms / 2 ms / 0.8 s | yes |

Tests: tests/test_soak_oct26.py (each old query or code path against the new one on the same journal, plus the plans).
Cost: ~220 MB of indexes at 180 days (209 MB is #1's) and one ~10 s index build at the first start with this version
(the bot's own start; a `memebot report` run meanwhile builds only the small ones, each under a second).

Not fixed, in order of what they cost the running bot:
- **The baseline's fixed ~2-3 s a day** on the event loop (0.1 s to find the rows, the rest is building and walking
  ~470,000 of them in Python). It runs at 00:00 UTC, inside the night skip, but positions bought before midnight can
  still be open. Fix: compute `baseline_line` in a worker thread from a `Store.reader` connection (as
  `weekly_research_from` does) and pass the line into `daily_report`; or record migration curves for fewer
  graduations.
- **The weekly graduation-model refit** (`ShadowBook.retrain`, 4.5 s at 180 days, all of it on the event loop, growing
  with the book). Fix: parse and fit in a worker thread on a copy of the trades.
- **The nightly review's context** (0.8 s): every closed position and every equity row, each night.
- **The dashboard's live read** still scans positions and trades (~90 ms every 2 s at 180 days, its own process).
- `memebot report` (7.4 s) still parses the book once (1.3 s at 180 days) and runs the 7-day baseline (2-3 s);
  export-graduates parses every graduate's summary (~10-14 s at 180 days). Owner-run; fine.

## Retention review

What prunes today (daily, at the day change): `Store.prune` deletes skip, order_failed, error, net, narrative,
boost_trigger and graduation events and every evaluation after `storage.retain_days` (45); `prune_raw` deletes
trigger_tapes, price_paths and decision_raw after `raw_retain_days` (120); price ticks go after 7 days; launches
(not graduated or rugged) and one-off creators after `reputation.prune_days` (30). Everything else is kept forever:
trades, positions, equity, kv, observations, the opportunity ledger and the other events, shadow_trades,
shadow_candles, decision_paths, late_buyers, graduates, buyback_probes, order_attempts, wallet_funders, the creators
with history, and **migration_curves**.

What the README and config promise: config.py says old events and evaluation snapshots are deleted "so the database
doesn't grow forever. Trades, positions, equity and ML observations are kept". The README says graduation prices are
"saved each minute for 20 minutes"; the default is now 120 minutes (`crowd.migration_curve_minutes`, for the Ideas
#160 baseline) and nothing ever deletes them. The README's backup line promises 7 nightly copies; at 180 days that is
~25 GB.

Must stay (research/STATUS.md section 2 and the certification):

| keep | who reads it |
|---|---|
| shadow_trades (all), kv | the certification (`all_trades`, its ledger and lifetime record), every registered test (#285 night, #344 slots, #347 levels, #351 give-ups, E/T/M) |
| the opportunity ledger (opp events, incl. "up") | slot_test (scanner uptime days), the entry-level test, ledger_check, the restart's reconciliation |
| graduates | #351 graduates_test (and export-graduates; "track the data in every way we can", Oct 22) |
| decision_paths | the scorer anchored at the bot's decision (research/EDGE_TEST.md) |
| launches and graduation events, 30 / 45 days as now | #157 pace test: P's forward check no longer depends on launches kept (it reads each buy's own pace record since the registered-tests audit's fix, Oct 26) |
| order_attempts, buyback_probes | the first live stage's pause rules; the buyback watch's baseline |
| late_buyers, wallet_funders, shadow_candles | E/T (entities), backtest-boost and the policy rescoring |

Recommendation (none of this is implemented; each is the owner's call):
1. **migration_curves: prune after 30 days** (a `storage.curve_retain_days`, 0 = forever, run with the daily prune),
   then one `VACUUM` with the bot stopped. No registered test or the certification reads it; the baseline needs 7 days
   and `memebot migration-curve` 20 minutes of a month's ~18,000 graduations is plenty. Saves ~10.6 MB a day (1.6 GB at
   180 days, plus the 209 MB index) and makes the journal grow ~5 MB a day instead of ~16. If the owner wants the raw
   curves kept, the alternative is fewer of them: the graduates table already keeps every graduation's 24 h at 15-min
   resolution (since Oct 22).
2. **Backups: `storage.backup_keep: 3`** (or 7 while the journal is under 1 GB). A SQLite backup copies free pages
   too, so a pruned journal needs the VACUUM before its copies shrink.
3. **`warn_size_mb`**: raise to 5,000 once (1) is in, or the daily summary nags from day ~85 on.
4. Keep observations (promised) but note they are the next biggest grower (2.2 MB a day) when the watchlist
   strategies are on.
5. Nothing else needs pruning at these rates: the bounded tables level off at ~0.9 GB together (tapes, paths, raw
   trades, launches, creators, ticks, evaluations), and the rest of what is kept forever grows ~2 MB a day.

The generated journals (1-3.8 GB each) were deleted after the measurements; `make` rebuilds one in ~2 min (30 days) to
~15-50 min (180 days, depending on load).
