# Finding BOOST's coins on-chain (Oct 26, 2026)

Why: every pump.fun web host answers this cloud server with Cloudflare's 403 "Just a moment..."
(research/PUMPFUN_WATCH_OCT26.md). Whether home connections will be refused too is unknown. If the
board stops answering at home, BOOST finds no triggers. pump.fun's official API (api.pump.fun/v1) has
no market data.

**Answer: the RPC node can push the coins.** One `programSubscribe` on the pump.fun program, filtered
on one byte of the curve account, sends every write to a curve between ~25% and ~99% of the
graduation market cap. Measured here on the free public RPC: 5.7 writes/s and 3.3 KB/s (~0.3 GB a
day). It is built as an optional source, off by default: `strategies.boost.scan_source`.

V = measured from this server on Oct 26, 02:50-03:40 UTC (a quiet hour). R = reported, not checked.

## 1. What depends on pump.fun's web APIs

Ranked by what a block stops.

| Rank | Bot function | Endpoint (host) | If blocked | Alternative already there |
|---|---|---|---|---|
| **1. Stops trading** | Discovery: `Engine.boost_once`, then `PumpFunApi.scan_coins` | `/coins/boards/graduating`, then the legacy `/coins` (frontend-api-v3) | No triggers, so no buys and no shadow trades | **New:** the curve feed (`scan_source`) |
| 2. Stops going live | Shadow book results: `ShadowBook.resolve_once` | `/v1/pools/pump-pool` (graduation time) and `/v2/coins/{mint}/candles` (swap-api) | Shadow trades never close. The scorecard, certification and readiness stall, and the switch freezes at its last value. Paper still buys (`paper_ignores_switch`) and paper P&L is priced on-chain | None (plan 6.1) |
| 3. Slightly worse exits | Buyback status: `boost_mode_once` (for `sell_when_boost_done`) | `/coins-v2/{mint}` (frontend) | The early sale on NONE/COMPLETED is lost. The 300 s sale and the agent-buy timing still run on-chain | Agent buys are seen on-chain (supply burns) |
| 3. Slightly worse exits | Held coin's pool and true graduation time: `_find_pool` | `/v1/pools/pump-pool` (swap-api) | The pool still comes from `canonical_pool` (derived). The sale clock starts when the bot saw the completion (curve read, PumpPortal migration), seconds late | Yes, mostly |
| 4. Research only | Tapes before the trigger (`tapes_once`); climb read (`climb_at_buy`, informational: `min_climb_avg_buy_sol` = 0); BOOST-farmer crowd (`crowd_at_buy`); 1-second paths (`paths_once`, `hybrid_seconds_once`, `runners_once`); decision raw windows (`decision_paths_once`); late exits | `/v2/coins/{mint}/trades` (swap-api) | Those features are missing (`climb_read: failed`, ...). No buy depends on them by default | None (plan 6.2) |
| 4. Research only | 24 h graduation follow-up (`followups_once`) | candles (swap-api) | Missing; it retries for a week | None (plan 6.4) |
| 4. Research only | CLI tools: `backtest-boost`, `find-insiders`, scans | frontend, swap-api | Offline tools fail | None |
| None for BOOST | Creator history (`SafetyInspector`, watchlist strategies only) | `/coins-v2/user-created-coins` | Falls back to the bot's reputation database | Yes |

Already independent of pump.fun's web APIs:
- the 15 s look and the buy: watched coins missing from a scan are read on-chain every 10 s (`_boost_pending_onchain`), and the order re-reads the curve;
- the mint check, the creator fee and the Mayhem flag;
- holders, entities and the insider alarm (RPC);
- held-coin prices (curve and pool reads);
- graduation detection (curve `complete` and PumpPortal migrations);
- the BOOST switch and the pool's BOOST (`pumpswap_config`);
- the market pace (PumpPortal).

## 2. Options for the trigger (a coin at 60-97% of graduation)

pump.fun traffic in the sample: 1,000 program signatures in 3 s, 73% of them failed transactions. That is about 61 trade events a second (~5.3M a day), against ~600 graduations and ~17-25k launches a day.

| Option | What it gives | Measured (V) | Cost a day | Verdict |
|---|---|---|---|---|
| **A. PumpPortal trade stream** | Each trade carries `vSolInBondingCurve`, `vTokensInBondingCurve` and `marketCapSol`, so it has the curve state | Reachable here with no key: connected in 0.35 s, 12 launches in 60 s. A launch event carries `bondingCurveKey` and the curve at creation | `subscribeTokenTrade` needs each mint listed and is metered at 0.01 SOL per 10k events (R, PumpPortal's terms in pumpportal.py), with a funded key. All coins: ~5.3M events, **~5.3 SOL a day**. Only coins past 25%: ~0.5-1 SOL a day, and something else must pick them | **Not enough alone.** Its free launch events are used to name each curve's mint |
| B. `logsSubscribe` (mentions the pump program) | Every transaction's logs, with the TradeEvent (reserves, wallet, amounts) | 213 notifications/s (68% failed transactions), 382 KB/s, 1.8 KB each | **~33 GB a day** down; free on the public RPC; the same bytes through Helius | Too heavy for a home line (~1 TB a month) |
| **C. `programSubscribe` + memcmp (built)** | Every write to a curve in the window (one per slot), with the reserves; 166-byte accounts | 20 min: **5.7 writes/s, 3.3 KB/s**, 587 B each, 161 curves; 7 crossed 60% (~500 a day at that pace) and 6 were already in the window. `dataSlice` is ignored on subscriptions | ~0.3-0.45 GB a day, plus a few writes a graduation on the second subscription (estimated ~2k a day). Free on the public RPC. HTTP lookups: about 1 call per curve launched before the bot started, 1-3 for its age, 1 refresh read per dropped connection: hundreds to ~2k standard calls a day. Without PumpPortal's launches, every curve passing 45% is looked up: a few thousand a day | **Chosen** |
| D. `getProgramAccounts` + memcmp (same filters, polled) | The window's curves at one moment | 15.3 s and 268 KB a call (with a 16-byte `dataSlice`); 1,058 curves at 25-99%, of which 1,024 at 25-60%, 31 at 60-85%, 3 at 85-97% | Every 10 s: 8,640 calls and ~2.3 GB a day. Helius charges gPA more than a normal call (R: ~10 credits, so ~86k a day against a free tier of ~1M a month). 15 s stale on the public RPC | Too slow and costly to poll. Fine as a one-off snapshot (not built) |
| E. Helius-specific (R, unchecked) | Enhanced WebSockets (`transactionSubscribe`), LaserStream (gRPC), webhooks on the program, `getProgramAccountsV2` with `changedSinceSlot` | Not tested: no key used | Paid plans; webhooks would be billed per event (~5M a day) | Not needed. If Helius meters websocket bytes on your plan, keep the feed on the public node (§5) |
| F. Poll `getMultipleAccounts` over every new launch | Each coin's curve | Not run | ~2,000 live coins every 5 s: ~350k calls a day | No |

The filter: the curve account holds `virtual_token_reserves` as a u64 at byte 8. Its 7th byte (account byte 14) is 1 exactly when the reserves are 2^48 to 2^49 raw units, that is ~24.7% to ~98.9% of the graduation market cap (market cap ∝ 1/v_tokens²). A second subscription on byte 0 catches:
- the last ~1%,
- the completion,
- the migration's zeroed reserves.

Both subscriptions also filter on Anchor's `BondingCurve` discriminator at byte 0.

## 3. What was built

- **`memebot/data/curve_feed.py`.**
  - `CurveFeed` keeps both subscriptions open: it reconnects with a backoff and drops a connection silent for 60 s.
  - It decodes each write with `pool_price.decode_curve`, so only the standard SOL curve counts.
  - It tracks each curve's first sighting, its high, when it first reached the entry level, and completion.
  - A curve account doesn't hold its mint, so the feed names it two ways:
    - from PumpPortal's launch events, through a new `PumpPortalStream.taps` hook (the curve is derived from the mint, never taken from the event);
    - else from one `getTokenAccountsByOwner` on the curve. Each mint returned is checked by deriving its curve, because anyone can open a token account for a curve.
  - The age comes from `getSignaturesForAddress` (≤3 pages): exact when the pages reach the first signature, "too old" when they're already past 12 h, unknown otherwise.
  - Symbol, name and link come from the Token-2022 metadata.
  - After a dropped connection, the curves it may have missed are left out until one `getMultipleAccounts` reads them again.
  - A drop counts as the feed being down only after 10 s (a reconnect takes ~1 s).
  - `coins()` returns board-shaped rows (the scanner's fields, plus reserves, so `_scan_curves` makes no extra read), marked `scan_source: "chain"`.
- **`ScanSources`** is the switch, behind `engine.boost_api`:
  - `chain`: the feed only.
  - `fallback`: the board, and the feed's rows once the board has failed for `chain_fallback_after_s` (300 s). While on the feed, it asks the board again every 60 s, and it logs both switches.
  - "NetHealth says blocked" doesn't work as the signal: a Cloudflare 403 is an HTTP answer, which NetHealth counts as a working connection. The board's own failures are the signal.
  - **`engine.py` is unchanged:** the existing `scan_source` stamp records `chain` or `board` per trigger.
- **Every trigger** records `scan_source` and, for any coin the feed knew (board triggers in fallback mode too), `features.chain`:
  - `first_at`/`first_frac`, `entry_at`/`entry_frac`;
  - `peak_frac`, `writes`, `slot`, `state_age_s`;
  - `mint_src` (`launch` or `rpc`) and `created_src`.

  So the two sources can be compared trigger by trigger.
- **The scanner** (`BoostScanner.scan`) takes the feed's own high for the 15% below-peak check when a row has no pump.fun ATH.
- **`memebot chain-scan`** (`memebot/utils/chainscan.py`) runs the feed beside the board and prints:
  - each chain trigger (the bot's own rule);
  - a status line a minute;
  - a summary: writes/s, KB/s, drops, triggers per hour, which coins each source saw reach the entry level, and the chain's lead.
- **`memebot net-check`** now reports Cloudflare's browser check as BLOCKED. Before, it showed as "reachable (HTTP 403, often an API key)". It then points to `chain-scan`.
- **Tests:** `tests/test_onchain_discovery_oct26.py` (17, fakes only, no network). They cover:
  - the filter bytes and websocket URLs;
  - rows and staleness;
  - the scanner rule (peak, age);
  - the lookups (a spoofed token account, a failed age lookup, retries, and a key kept out of errors);
  - acks and refusals;
  - the reconnect and refresh;
  - fallback timing and chain mode;
  - an engine trigger recorded as `chain`;
  - the taps;
  - chain-scan;
  - net-check.

  The full suite passes.
- **Defaults unchanged:** `scan_source: board`. The policy fingerprint of the default config is **212d7ad3** before and after.
  - `fallback` or `chain` enter the fingerprint (`fallback` gives 390cf6a7), so the certification starts a new test at the next UTC midnight: they change which coins trigger whenever the board is down. `chain_fallback_after_s` doesn't enter it.

### What will differ from the board (for the comparison)

- **First sight comes earlier.** The feed sees the write that crosses 60%. The board's first sight is a 5 s poll of a 150-row list.
  - So expect more chain triggers near 60.0-61%, and fewer coins first seen past 97%.
  - Expect coins the board missed, too.
- **Peak.** The feed only knows the high since it saw the coin pass ~25%. A coin whose high came before the bot started reads 0% below its peak.
- **Age.** It is exact from launch events. Active coins launched before the start often have over 3,000 signatures in their first half hour (failed transactions count), so the age stays unknown and the check passes, as for a board row without `created_timestamp`.
- **pump.fun's social fields** (Twitter, replies, picture, moderation verdict) read as unknown (None).
- **A coin with no trades** appears at its next trade. It can't reach 85% without one.
- **Dropped connections.** Here, the public RPC websocket dropped 22 times in 20 minutes, ~1 s each. The refresh read covers the gap. Home connections may differ, and chain-scan counts the drops.

## 4. Results of `memebot chain-scan` here (6 min)

Run with the default settings (public RPC, no key), from a cold start, 03:33-03:39 UTC:
- **Feed:** 844 writes (2.3/s), 2.7 KB/s (~0.24 GB a day), 3 connections, 2 drops.
- **Lookups:** 42, because a cold start has no launch history. They fall to almost none once PumpPortal's launches are tapped.
- **Curves:** 52 in the window.
- **Triggers by the bot's own rule:** 3 (~29 an hour at that hour). One was 0 min old, one of unknown age, one 61 min old.
- **The board:** 0 of 51 scans answered (HTTP 403 on the board and on the legacy list).

So on this server, the chain was the only working source.

## 5. Turn it on and test it at home

1. Test it with one command: `memebot chain-scan`. It runs for 10 min (`--minutes N` to change that). It exits 0 when the feed works, and shows whether the board answers.
2. Turn it on: `memebot set strategies.boost.scan_source=fallback`, then restart.
   - Optional: `strategies.boost.chain_fallback_after_s=300`.
   - `scan_source=chain` ignores the board for discovery.
   - Back to the old behaviour: `scan_source=board`.
3. With `HELIUS_API_KEY` set, the feed uses Helius's websocket (the RPC URL with `wss://`). To keep it on the free public node, run `memebot set api.ws_rpc_url=wss://api.mainnet-beta.solana.com`. Lookups still use `api.rpc_url`.
4. Compare the sources in `memebot export-shadow`:
   - the `scan_source` column;
   - the `chain` column, a dict whose `entry_at` is when the feed saw the coin reach 60%, against the trigger's `time_utc`.

   With `fallback` on and the board working, board triggers carry it too.

## 6. What still needs pump.fun's web APIs, with a plan for each

1. **Shadow book results** (candles and graduation time; rank 2). **Built the same day, another way** (round 4,
   research/SHADOW_DATA_FALLBACK_OCT26.md): GeckoTerminal's 1-minute candles of the curve and of the pool, and its
   pool record for the graduation time, cross-validated against the Sept 25-Oct 16 shadow trades;
   `strategies.boost.shadow_data_source`, on by default. The on-chain plan below stays as the next step if that
   source goes too.
   - Before graduation: record each triggered coin's curve price from the feed's writes (every slot, free).
   - The graduation time: the completion write's slot.
   - For the 6 minutes after graduation: the canonical pool's reserves, with `PoolPriceWatcher.prices`, the call held coins already use. Either one batched call every 2 s (≤43k calls a day) or `accountSubscribe` on the two vaults and the pool (free).
   - Then build 1-minute candles and give `ShadowBook` an API with the same `graduated_at`/`candles` methods.
   - GeckoTerminal's OHLCV for the canonical pool is a second source after graduation.
   - It changes how results are scored, so bump `POLICY_SCORING_VERSION` (a new test). Run it beside the board's candles first and compare.
2. **Trade tapes with wallets:**
   - From the trigger on: one `logsSubscribe` per watched coin's curve, decoding pump.fun's TradeEvent (wallet, SOL, tokens, side, reserves). A few KB/s.
   - The 300 trades before the trigger need history: `getSignaturesForAddress` + `getTransaction`, ~300 calls a coin, too much for free tiers. Alternatives:
     - start the per-coin logs at the lookup level (45%), so the tape exists from the chain itself;
     - Helius's parsed-history API (paid credits, R).
3. **Buyback status:** infer COMPLETED/NONE on-chain from the agent's buys, which `fast_exits_once` already sees as supply burns: no agent buy by g+30 s, or 17.58 SOL bought. Check it against earlier `boost_mode_seen` records before relying on it. Until then, the 300 s sale stands.
4. **24 h follow-up:** GeckoTerminal OHLCV on the canonical pool (free tier ~30 a minute; ~1,200 requests a day for ~600 graduations).
5. **Pool timestamp:** use the feed's completion time (the slot's block time) in `_find_pool` when swap-api fails.
6. **CLI research tools:** no plan. They run where pump.fun answers.

## Blinding

No trading outcome was computed. The work only counted curve writes, crossings of the entry level and lookups, and decoded curve states; no price after any coin's trigger was used.
