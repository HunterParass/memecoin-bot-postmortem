# The shadow book without pump.fun's web APIs (Oct 26, 2026, round 4)

Why: every pump.fun web host answers this cloud server with Cloudflare's browser check (HTTP 403, "Just a moment...";
research/PUMPFUN_WATCH_OCT26.md), and whether the home PC stays allowed is unknown. Discovery has its on-chain fallback
(research/ONCHAIN_DISCOVERY_OCT26.md), but the shadow book's results still came from swap-api alone: with it refused,
no shadow trade closes, and the scorecard, the certification (strategy/certify.py) and the readiness gate stall.

**Answer: GeckoTerminal reproduces the book's results.** It indexes both the bonding curve and the PumpSwap pool of
every pump.fun coin, with 1-minute candles in SOL, and its pool record carries the graduation time to within a second.
The bot's own replay on its candles gave the Sept 25-Oct 16 shadow trades the same results as pump.fun's candles
(section 3). It is built as `strategies.boost.shadow_data_source: fallback`, used only while swap-api fails, and
every trade records which source scored it. **Merged OFF (`pumpfun`, Oct 26):** whether results scored on
GeckoTerminal count for the certification and the registered tests (the graduates test's 24 h follow-up reads through
it too) is the owner's decision; they read ~0.7 points a trade higher. `memebot set
strategies.boost.shadow_data_source=fallback` turns it on (not a new certification test).

V = measured from this server on Oct 26 (04:00-06:00 UTC). R = reported, not checked.

## 1. What the shadow book and the certification read from pump.fun's web APIs

| Input | Endpoint (swap-api) | Read by | Used for | Without it |
|---|---|---|---|---|
| **Graduation time** | `/v1/pools/pump-pool?base=` (the pool's `timestamp`) | `ShadowBook.resolve_once`, `paths_once` | The sale clock (g+300 s), the hybrid's g+30 s call, the time stop (only before g), whether the trade "graduated" | **Open trades never close.** The gate's graduation share, the scorecard, the certification's cohorts and the readiness gate stop moving |
| **1-minute candles** | `/v2/coins/{mint}/candles?interval=1m` (the curve and the pool in one series) | `resolve_once` | The fixed sale, the entry at 85% (`entry_on_close`), the variants, `off_high_pre_pct`; saved for `backtest-boost` and the hybrid's candle score | Same |
| 1-second candles | the same, `interval=1s` | `hybrid_seconds_once`, `runners_once` | The hybrid's g+30 call on seconds (policy_src `seconds`): the certification's preferred score | The hybrid stays on 1-minute candles (policy_src `candles`); `certify.final_result` then counts the lower of the hybrid and the fixed sale |
| Trades (tapes, paths) | `/v2/coins/{mint}/trades` | `tapes_once`, `paths_once`, `late_exits_once`, `decision_paths_once`, `climb_at_buy`, `crowd_at_buy` | 1-second paths (`tick_ret_pct`, the entry rules, the hybrid on a path), the tape features, the 2 h curve sale on the curve's own trades | Research features missing; `tick_ret_pct` None (the book then uses the candle result, as it does for the ~58% of trades that had no path anyway) |
| 24 h follow-up candles | `/candles` 1m, two 900-minute windows | `followup.followups_once` | The graduates table (every graduation the stream reports) | Missing, retried for a week |

Everything else the certification needs is in the journal already: the triggers, the decisions, the rule checks, the
features, the ledger.

## 2. Sources reachable without pump.fun (V)

| Source | What it has | Measured here | Request cost at ~70 triggers a day | Verdict |
|---|---|---|---|---|
| **GeckoTerminal** (`api.geckoterminal.com`, no key, ~30 a minute) | Both pools of a pump.fun coin: dex `pump-fun` (the bonding curve; its address is `bonding_curve_address(mint)`) and dex `pumpswap` (the canonical pool, `canonical_pool(mint)`), each with minute/hour/day OHLCV, `currency=token` giving SOL a token, and `pool_created_at` on the pool record | Reachable. The curve's minute candles answered in 1-12 s (slow), the pool's in ~1 s. A 404 on the pool record means "not graduated". 429 came often with two readers at 2 s gaps (the limit looks shared across this proxy's users); the client backs off 20/40/60 s | 2 requests a lookup before graduation (pool record 404, curve candles), 3 after; lookups every 10 min in the first hour, then every 20: **~7 a graduate, ~28 a never-graduate, ~900 a day**. The 24 h follow-up adds 5 a graduation, ~3,000 a day for every graduation the stream reports | **Chosen.** No seconds |
| DexScreener (`api.dexscreener.com`) | Pair records, 5m/1h/6h/24h aggregates | Reachable; `[]` for a dead coin (an F graduate of Sept 25) | - | No candles, no history |
| Birdeye (`public-api.birdeye.so`) | OHLCV | HTTP 401 without a key; the free key (R) has a daily quota and 1 request a second | - | Not without a key; not tested |
| On-chain, the curve feed (`data/curve_feed.py`) | Every write to a curve between 25% and 99%: a price a slot, and the completion | Built for discovery, off by default | Free (the subscription) | The price path before graduation and the graduation time, only for coins the feed saw. Nothing after graduation: plan 6.1 of the discovery note |
| On-chain, the pool's reserves (`PoolPriceWatcher.prices`) | The pool price now | Built for held coins | ≤43k calls a day at one batched read every 2 s | Only from the moment the bot starts reading: no history, so it can't score a trade the bot missed; a second source for the minutes after graduation |
| On-chain, signatures + transactions | Every trade with wallet, amounts, reserves (the decoders in research/margin_study.py and cost_audit_study.py) | One F graduate: 1,702 curve transactions in the 3 minutes before graduation, **3,424 pool transactions in g-60..g+310 s** (most failed), 4,811 in g..g+900 s; 5 signature pages a window | A `getTransaction` each: thousands a coin, ~250k a day. The free public RPC refuses that; Helius's free tier (~1M credits a month, R) lasts days | Not for the paths. `getSignaturesForAddress` alone (cheap) gives the pool's creation time: a second source for g |

## 3. Cross-validation on the exploratory shadow trades (F)

research/shadow_oct16.csv holds every shadow trade of Sept 25-Oct 16 with the book's own results (pump.fun's candles).
A stratified sample of its closed trades whose whole 7 h window ends before the Oct 17 blind cut (seeded; up to 200
"sold into BOOST", 70 "6 h", 66 "time stop") was replayed with the book's own `replay_variant` under today's exits
(no stop, the 300 s sale, the 2 h curve time stop, the buy at a candle closing at 85%) on GeckoTerminal's candles
(curve + pool, merged as swap-api merges them) with GeckoTerminal's graduation time, and compared trade by trade.
The pool candles came from the day-after study's cache (the same endpoint) where it had them, else freshly.

Coverage: GeckoTerminal knew the curve pool of all 336 and had candles for every one; it had the pool of all 202 F
graduates (and of 18 coins that graduated after F's time stop, as F's flag says), with candles for 217 of 220.

| Trades (by F's exit) | n | scored on GT | never bought on GT | net %, F | net %, GT | GT - F, points a trade (sd) | median \|diff\| | p90 | within 2 / 5 points | same reason | same graduated | same sign |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all (stratified) | 336 | 323 | 13 | -25.09 | -24.40 | **+0.70** (3.04) | 0.71 | 3.00 | 82% / 97% | 291/323 (see below) | 321/323 | 322/323 |
| sold into BOOST | 200 | 195 | 5 | +10.77 | +11.63 | +0.86 (3.87) | 0.99 | 3.79 | 71% / 94% | 195/195 | 195/195 | 194/195 |
| 6 h | 70 | 65 | 5 | -90.49 | -90.07 | +0.41 (0.46) | 0.29 | 0.84 | 98% / 100% | 33/65 (the label) | 65/65 | 65/65 |
| time stop | 66 | 63 | 3 | -68.63 | -68.14 | +0.49 (0.69) | 0.68 | 1.32 | 97% / 100% | 63/63 | 61/63 | 63/63 |

- **Graduation clock:** GeckoTerminal's `pool_created_at` minus swap-api's pool timestamp on 202 graduates: median
  +0.6 s, p10 0.0, p90 +1.2, range -0.2 to +2.0 s. Replaying with F's own clock instead: +0.69 points, the same.
- **The hybrid on candles** against F's recorded policy result: -0.02 points a trade on all 320 (median |diff| 0.89);
  +1.05 (median 0.79) on the 174 whose F score was itself on candles. The rest of the gap is the known
  candle-vs-seconds difference (Oct 19: ~2 points a graduate), not the data source.

Reading it:
- **The result agrees to about a point, with a small lean up.** +0.7 points a trade on the mean, a median absolute
  difference of 0.7, 97% within 5 points; the exit reason, the graduated flag and the sign agree on all but one or
  two (one sign flip: +2.0% read as -3.2%). The residual is each minute's open and close as each indexer ordered the
  minute's trades, which the "sold into BOOST" interpolation inside the sale candle carries straight through: the
  biggest differences are the jackpots (a +211% trade read as +253%, a +70% as +57%), where one minute moves tens of
  points. Never-graduates agree to half a point. In F's own mix of exits (84% sold into BOOST, 11% "6 h", 5% time
  stop) the candle lean is **+0.8 points a buy**.
- **The one systematic disagreement is the entry.** 13 of the 336 (3.9%) trades F bought are "never reached the entry
  level" on GeckoTerminal: the coin's 85% minute closed a hair under in its candles (hallowinu, Oct 8: 0.849 of
  graduation) where pump.fun's closed at 0.85+. Those trades drop out of a fallback-scored book instead of counting
  their result. Their sign isn't fixed: the 8 dropped never-graduates lost 77-81% (the stratum's average), the 5
  dropped graduates averaged +38% (one jackpot among them; with 12 downloaded the dropped set averaged -60%, with 13
  it was -34%). In F's mix the dropouts are ~2.7% of buys and move the mean a buy by -0.7 on this sample, so the
  **net lean of a fallback-scored stretch is within about a point a buy either way** (candles +0.8, dropouts -0.7
  here, +0.5 one trade earlier). The same kind of gap exists today between pump.fun's candles and the bot's own look
  (B.1 in research/entry_bias_study.py).
- **"6 h" and "time stop" are one exit** (the curve sale at the 2 h mark; the label depends on whether a candle exists
  after it). GeckoTerminal often has that candle where pump.fun didn't, so 32 labels moved between the two with the
  result unchanged to half a point.
- A fallback-scored trade can only ever have the candle score of the hybrid (no seconds).

## 4. What was built

- **`memebot/data/gecko_shadow.py`.**
  - `GeckoShadowApi`: the book's two lookups from GeckoTerminal. `graduated_at` reads the canonical pool's record
    (404: not graduated; found once, kept); `candles` reads the curve's minute candles and, once graduated, the pool's,
    in SOL, and merges them as swap-api does (`merge_candles`: in the graduation minute the curve's open, the pool's
    close, the high and low of both).
  - **The request budget:** a coin's lookups run on a schedule (every 10 min in its first hour, then every 20, then
    hourly; `LOOKUP_EVERY`) and raise `NotDue` in between, which `resolve_once` already skips; a lookup's second
    request within `GRACE_S` is free. A coin GeckoTerminal never answers for is given up after `MAX_LOOKUPS` (40; the
    trade stays open, as it would today). No stale answer is ever replayed: the replay closes a trade on its last candle
    once the hold runs out, so candles are only served fresh (within the grace).
  - `ShadowDataFallback`: swap-api first; GeckoTerminal once swap-api has failed for `shadow_fallback_after_s` (120 s:
    one timeout isn't a block), asked again every 300 s; both switches logged. Everything else (`trades_between`,
    `get`, `trades_before`, `pool`) passes through to swap-api unchanged, so tapes, paths and the 1-second rescoring
    behave as before (they fail while swap-api is refused, and `hybrid_seconds_once` gives up after its 3 tries, so a
    day's trades still settle). Mode `pumpfun` is the old behaviour; `gecko` reads GeckoTerminal only.
- **`ShadowBook.resolve_once`** stamps `features["candle_src"]` (`pumpfun` or `gecko`) on each trade when its result is
  set (3 lines in strategy/boost.py). `memebot export-shadow` shows it as a column.
- **`data/geckoterminal.py`:** `pool(address)` and a `currency` parameter on `ohlcv`.
- **`cli.py`:** the book's `api` and `record_api` are wrapped when the setting isn't `pumpfun`; one GeckoTerminal
  client at 0.4 requests a second (24 a minute), 30 s timeout. The engine's own pool lookup for held coins
  (`_find_pool`) is unchanged.
- **The 24 h follow-up** gets the fallback for free (it reads `record_api.candles`): five requests a graduation.
- **`research/shadow_fallback_xval.py`:** the cross-check as a tool, on an `export-shadow` CSV or the journal, with the
  bot's own client (section 5).
- **Tests:** `tests/test_shadow_data_fallback_oct26.py` (8, fakes only): the merge, the schedule and the grace, the
  give-up, the switch over and back, the modes, a book resolving on the fallback with the stamp (and `pumpfun` on
  swap-api), the follow-up, and the setting's place outside the fingerprint. The full suite passes.

## 5. Turn it on, check it at home

1. It is off until you decide (`pumpfun`, the merge's default). `memebot set
   strategies.boost.shadow_data_source=fallback` turns it on, `=pumpfun` off again. The log says when the book switches ("results from GeckoTerminal's candles until it answers again")
   and back.
2. While swap-api still answers at home, compare the two on the journal's trades:
   `python research/shadow_fallback_xval.py --journal data/memebot.db --days 30`. It reads only trades whose
   windows ended before Oct 17 00:00 UTC (the registered tests' results stay unread; the merge made that cut the
   script's limit), and prints the same agreement numbers as section 3 (about 300 requests, ~15 minutes). `memebot export-shadow`'s `candle_src` column says which
   source scored each trade once the fallback has run.
3. GeckoTerminal's limit is per IP: other readers on the same connection (the crowd's pool trades, the swing strategy)
   share it. The shadow book needs ~1 request a minute; with the follow-up ~3.

## 6. The certification: may a fallback-scored trade count?

Proposed: yes, with no change to the fingerprint (the certification is the owner's call; this is the case for it).
- **What a trade makes is the same number to about a point.** The replay is the same function with the same settings;
  only the candles' source differs, and section 3 puts that at +0.7 points a trade on the mean, 0.7 on the median
  trade, with the exit reason, the graduated flag and the sign agreeing on all but one or two. A scoring version bump
  would start a new 90-day test at home over a difference smaller than the ones the test already carries (the candle
  fill model, the forming candle a resolver may read, the hybrid's candle score), and mixing sources inside a test
  (swap-api answering some hours, refused others) is the expected state, not an accident: a fingerprint can't name a
  per-trade source. So the setting is deliberately **not** in `policy_fingerprint` (test: the fingerprint is the same
  under `pumpfun`, `fallback` and `gecko`).
- **The lean is known and small: within about a point a buy** on a fallback-scored stretch (section 3: +0.8 from the
  candles, the 2.7% of buys that drop out as "never reached" swinging it either way by up to ~0.7). Against it, a
  fallback-scored trade's hybrid is on candles, and `certify.final_result` counts such a trade at the lower of its
  hybrid and its fixed sale (the sixth review, finding 2: ~2 points a graduate the other way), so a fallback-scored
  trade is not optimistic by construction, but it isn't conservative by construction either. If the owner wants the
  candle lean removed, the place is `final_result`: a 0.8-point haircut on trades whose `candle_src` is `gecko` (a
  CERT_RESULT_VERSION bump, i.e. a new test). Not built: it is a certification change.
- **Nothing stalls.** `scoring_pending` releases a fallback-scored trade after `hybrid_seconds_once`'s 3 failed tries,
  within the 48 h a day waits; a day's ledger entry is written as before.
- **It can be told apart afterwards.** `candle_src` on every trade (the export, the recording line) lets any report
  or audit score the two populations separately or drop one.

## 7. Residual risks

- GeckoTerminal is one free service: it can rate-limit harder, index late or go away. The on-chain plan (the curve
  feed's writes before graduation, the pool's reserves after; discovery note, plan 6.1) stays the next step.
- Its curve candles answered slowly here (up to 12 s): a resolver pass with several due lookups takes a minute or two.
  The schedule keeps the number of lookups small; the gate's switch moves up to ~10 minutes later than with swap-api.
- The first lookup of a coin that graduates within minutes of its trigger may find the pool before GeckoTerminal has
  its candles (indexing lag); the trade then closes at the next lookup.
- No 1-second data: the hybrid, the entry rules, the tapes and the decision paths stay unmeasured while swap-api is
  refused. Rebuilding them on-chain costs thousands of transactions a coin (section 2); a `logsSubscribe` per watched
  coin from the trigger on (discovery note, plan 6.2) is the affordable way, not built.
- The follow-up's 3,000 requests a day are the biggest GeckoTerminal user; if 429s pile up, the shadow book's lookups
  queue behind them on the same client. Turn the follow-up down before the book.
- The known lean (section 3): +0.8 points a buy from the candles, and 3.9% of the buys dropping out at the 85% line
  with no fixed sign. Section 6 says where a haircut would go if the owner wants one.

## Blinding

Only trades triggered before 2026-10-16 17:00 UTC, with a 7 h window ending before Oct 17 00:00 UTC and no graduation
at or after it, were replayed or compared. The end-to-end check of the built client ran on four of them. Nothing
after the cut was requested.
