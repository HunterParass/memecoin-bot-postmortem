# RPC and API budget (Oct 26, round 4)

Features added over the last weeks each make their own RPC calls. Nobody had added them up against what the RPC plan
allows. If the bot runs out of Helius credits mid-month, the reads that price open positions stop with everything else.
This note counts every outbound call, projects the month, and says which plan the bot needs. It also describes the
meter that now counts the real traffic.

Code: `memebot/utils/usage.py` (the meter), `research/rpc_budget_study.py` (the measurement), tests in
`tests/test_usage_oct26.py`.

**At a glance.** These are 30-day months on the default settings: paper, BOOST only, a Helius key, 24/7.

- **~70 triggers a day** (now): **0.65-0.71M credits a month**, 65-71% of Helius free's 1M. Two seeds of 3 simulated
  days each. Average ~0.27 requests a second.
- **~300 triggers a day** (Oct 5-13's pace): **1.47M**, 147% of the free plan. With the new throttles on it is 1.27M.
  That is still over, because the two biggest users can't be throttled.
- **Break-even:** the free plan runs out at roughly **150-200 triggers a day**.
- **Biggest users:**
  1. Pricing coins held on the curve every 2 s: ~48%.
  2. Re-reading watched coins that dropped off pump.fun's board, every 10 s: ~29%. It can be near 0, depending on the
     board's depth.
  3. The insider watch: ~8%, and 14% at 300 triggers a day.
  4. The buyback monitor: ~6%.
- **Recommendation.** Stay on Helius free while triggers stay under ~120 a day, and watch `memebot doctor`'s new line.
  Move to **Developer ($49/month, 10M credits, 50 req/s)** when triggers stay above ~150 a day, or before real money:
  live mode adds ~75k a month and must never be the request that gets refused. Details are in section 7.

## 1. The provider limits

| Provider | What | Limit | Status |
|---|---|---|---|
| Helius Free | credits / month, RPC req/s, sendTransaction/s, getProgramAccounts/s, DAS/s | 1M, 10, 1, 5, 2 | VERIFIED Oct 26 2026 (helius.dev/pricing, /docs/billing/rate-limits) |
| Helius Developer ($49) | same | 10M, 50, 5, 25, 10; extra credits $5 per 1M | VERIFIED Oct 26 2026 |
| Helius Business ($499) / Professional ($999) | credits | 100M / 200M, 200 / 500 req/s, autoscaling on by default | VERIFIED Oct 26 2026 |
| Helius credit costs | standard RPC call (getMultipleAccounts, getAccountInfo, getTokenLargestAccounts, getSignaturesForAddress, getTransaction, sendTransaction) | 1 credit | VERIFIED Oct 26 2026 (helius.dev/docs/billing/credits) |
| | getProgramAccounts, DAS, getTransactionsForAddress / getTransfersByAddress | 10 credits | VERIFIED Oct 26 2026 |
| | websockets (standard WSS, all plans) | 2 credits per 0.1 MB received | VERIFIED Oct 26 2026 |
| | Enhanced Transactions API (legacy) | 100 credits | VERIFIED Oct 26 2026 (the bot doesn't use it) |
| Helius Free | what happens at 0 credits | not stated in the docs. Users report requests are refused (HTTP 429) until the cycle resets. Autoscaling is documented only for Business/Professional | UNVERIFIED |
| Public RPC (api.mainnet-beta.solana.com) | per IP: 100 requests / 10 s, 40 / 10 s for one method, 40 connections, 100 MB / 30 s; no monthly cap | VERIFIED Oct 26 2026 (solana.com/docs/references/clusters, "subject to change"). It refuses getTokenLargestAccounts (the code's own note) |
| GeckoTerminal | free API | 30 calls/min | REPORTED (CoinGecko help center, Oct 2025) |
| DexScreener | token-profiles/latest | 60/min | VERIFIED Oct 26 2026 (docs.dexscreener.com) |
| DexScreener | tokens / pairs | 300/min | REPORTED (older docs; the page fetched Oct 26 doesn't state it) |
| Jupiter | keyless | ~0.5 req/s (the code's KEYLESS_RATE_PER_S) | REPORTED |
| Jupiter | free key | ~1 req/s | REPORTED |
| pump.fun frontend-api / swap-api | | undocumented. Cloudflare refuses cloud IPs (Oct 16, Oct 22) | — |
| PumpPortal data websocket | new tokens and migrations | free | REPORTED (pumpportal.fun) |

## 2. How it was measured

`research/rpc_budget_study.py` runs the paper BOOST engine for a few simulated days. It uses the real loops at their
real intervals (engine.run's list) and the real client classes, wired the way `memebot run` wires them. Every HTTP
request goes to one fake: an httpx.MockTransport that answers like the RPC node and the web APIs would. The meter
counts the requests exactly as it does in the running bot. Each request is also tagged with the feature that made it:
the loop, or the engine or shadow-book step inside it.

The market is synthetic, drawn from `research/shadow_oct16.csv`:

- 3,914 real triggers from Sep 25 to Oct 16. For each one: whether the rule could buy it (34%), whether it graduated
  (63%; 84% of the buyable), the minutes to the buy and to the graduation, and the insiders' 120 s alarm for coins the
  watch was armed on. Graduated coins had the alarm 20% of the time; never-graduated coins 98%, ~126 s after the buy.
- Triggers arrive as a Poisson process at `--triggers` a day. Graduations arrive at `--grads` a day (600). A dead coin
  falls off the board once it is under `--board-floor` of the graduation market cap (0.40).

Limits of the method:

- The synthetic paths are simplified.
- The board's real depth is unknown (section 4, item 2).
- The funder traces assume half the top holders were traced before.
- The shadow book starts empty, so pump.fun's re-scoring backlog is missing.
- No request fails. Real 429s and timeouts add retries, and the meter counts those.
- The rate limiters are off. The 0.5 req/s cap of the recording client never binds below ~1,800 an hour.
- Live mode isn't simulated (section 5).

The meter's own numbers from the home PC replace all of this after a few days (section 7).

| Run | Triggers/day (realized) | Credits / 30 days | Notes |
|---|---|---|---|
| A: seed 7, 3 days | 75 | 714k | |
| B: seed 11, 3 days | 67 | 651k | |
| E: seed 7, 2 days, board floor 0.15 | 80 | 514k | dead coins stay on the board: no off-board reads |
| R: as A, `exit_overrides.boost.dead_coin_pct: 50`, `dead_coin_hold_s: 300` | 75 | 529k | the slow dead-coin exit (README) |
| C: seed 7, 2 days | 302 | 1,467k | |
| T: as C, throttles on (over budget) | 302 | 1,267k | |
| D: public RPC, 2 days | 63 | 0 (no credits) | ~775 RPC requests an hour, ~0.2 a second |

## 3. Every outbound call site, default settings

Rates are the A/B average at ~70 triggers a day. Per-event counts come from the code and are measured in the
simulation. "Held" means a BOOST position. There are at most 2, mostly on the curve until graduation (median 2.5 min,
mean 9 min after the buy) or to the 2 h time stop for the 16% that never graduate, then ~30-306 s in the pool.

### Solana RPC (Helius credits; the public RPC has none)

| Feature (code) | Client | Method(s) | When, and how many | /hour | /month | Share |
|---|---|---|---|---|---|---|
| Pricing held coins on the curve (`fast_exits_once` → `_curve_price_jobs`) | rpc (8 req/s) | getMultipleAccounts | 1 every 2 s while ≥1 coin is held on the curve (all in one call) | 456 | 328k | 48% |
| Watched coins off the board (`_boost_pending_onchain`) | rpc | getMultipleAccounts | 1 every 10 s while a watched trigger (waiting for 85%, up to 120 min) is missing from the board | 274 | 197k | 29% |
| Insider watch, record only (`insider_alarm_once`, `insider_watch_poll_s` 10) | rpc + rpc:insider (5 req/s) | getMultipleAccounts (+ getTokenLargestAccounts at the arm) | at each look: 2 to arm; then every 10 s while a watch is open: 1 curve read + 1 a watched coin | 73 | 53k | 8% |
| Buyback monitor (`buyback_watch_once`, 12 others an hour) | rpc:buyback (1 req/s) | getMultipleAccounts, getSignaturesForAddress (limit 1000), getTransaction ×2 | 10 min after each of the bot's graduations and 12 others an hour: 4 a boosted coin, 1 a Mayhem/other-quote one (half the others) | 57 | 41k | 6% |
| Pricing held coins in the pool (`fast_exits_once`) | rpc | getMultipleAccounts | 1 every 2 s while held after graduation; +1 to find the vaults (+ up to 6 retries 10 s apart); the paper fill's re-read at each sale | 43 | 31k | 5% |
| Holders at the trigger (`ShadowBook.holders_at_trigger`) | rpc:holders (2 req/s) | getTokenLargestAccounts, getMultipleAccounts, getAccountInfo | 3 a trigger | 9 | 6k | 1% |
| Holder clusters at the buy point (`ShadowBook.entities_at_buy`) | rpc:holders | the 3 above + getSignaturesForAddress (limit 1000) and getTransaction per new wallet | 3 + up to 24 a look (12 new funder traces); ~23 measured | 25 | 18k | 3% |
| Buy-point reads (`_scan_curves`, `_boost_order`, `_mint_problem`, `_opp_prices`, `_price_after_buy`, `_confirm_graduation`) | rpc | getMultipleAccounts | ~1 a new coin at 60%+; per look: curve 1 + paper fill re-read 1 + mint 1 + ledger 2; 1 after each buy; 1 per held graduation | 10 | 7.5k | 1% |
| PumpSwap switch / program slots (`boost_watch_once`, `program_watch_once`) | rpc | getAccountInfo; getMultipleAccounts ×2 | hourly | 3 | 2k | <1% |
| **Total** | | | | **~950** | **~683k** | |

These are off by default, or need something to be turned on:

- **The on-chain curve feed** (`data/curve_feed.py`, `scan_source: fallback|chain`) holds a programSubscribe websocket
  at 3-5 KB/s (Oct 26, public RPC). At 2 credits per 0.1 MB that is **~0.2-0.26M credits a month**. Add ~3-5 requests
  per curve it has to resolve (getTokenAccountsByOwner ×2, getSignaturesForAddress ≤3 pages, getMultipleAccounts for
  the names). Turning it on with Helius free leaves little room. The meter counts its bytes.
- **The insider alarm that sells** (`insider_alarm: true`) polls every 2 s instead of 10 s: ~5× the insider row,
  ~0.25M a month at 70 triggers a day. It trades, so the throttle never touches it.
- **The watchlist strategies** (migration, momentum, curve, copytrade; all off) bring the safety checks, the reputation
  funder traces and DexScreener/Jupiter discovery.

### Web APIs and other services (no credits; rate limits only)

| Service | What | /hour | /month | Against its limit |
|---|---|---|---|---|
| pump.fun frontend-api | the graduating board, every 5 s (`boost_once`); a held coin's buyback status every 10 s after graduation (`boost_mode_once`) | 720 + 8 | 524k | 0.2 req/s; undocumented limit, behind Cloudflare |
| pump.fun swap-api (fast client, 4 req/s) | shadow resolver: pools and 1-minute candles (~1-2 a minute per open shadow trade); climb at the buy; pool lookup after a held graduation | 195 | 140k | fine |
| pump.fun swap-api (recording client, 0.5 req/s) | decision paths, tapes, second-level paths, follow-ups (2 candle reads a graduation 24 h later: ~1,200 a day steady), crowd, late exits, re-scoring | 200 (630 at 300 triggers) | 145k | its own cap is 1,800/h |
| DexScreener | the after-graduation price curves (`migration_curves`: every graduation's price each minute for 120 min, batched 30 at a time); fallback prices of held coins | 180 | 129k | 3/min vs ~300/min |
| Jupiter | SOL price (30 s cache) and its 24 h change (5 min) | 110 | 79k | 0.03 req/s vs 0.5 keyless |
| GeckoTerminal | pool trades of held graduated coins every 30 s | 3 | 2k | vs 30/min |
| PumpPortal | websocket (launches and migrations, ~600 graduations a day) | stream | — | free |
| Telegram (off by default) | getUpdates long-poll (25 s) and one sendMessage per alert | ~145 | ~100k | no practical limit |
| Email (SMTP) | instant alerts (capped 12/h), hourly digest, daily and weekly summaries | ≤13 | ≤1k | Gmail ~500/day (REPORTED) |
| healthchecks.io (if set) | heartbeat every 300 s | 12 | 8.6k | free plan |
| GitHub | `git fetch` at start and once a day | — | ~30 | |
| Anthropic | nightly review | — | 30 | |
| Coinbase, Bank of Canada | `memebot tax-export` only | — | — | |

## 4. The biggest users, and why

1. **Pricing coins held on the curve.** This is 330k a month at 70 triggers a day and 744k at 300. The 2 s read is
   what prices open positions, so it is never throttled. Much of it buys little, though. A BOOST coin on the curve
   has no price-based exit: no stop, no take-profit, no crash exit. The read is there to catch the graduation within
   2 s for the g+30 hybrid and the 300 s sale. The 16% of buys that never graduate sit at ~15% of the graduation
   price for the full 120-minute time stop, at 3,600 reads each. That is about half of this row. The slow
   dead-coin exit the README already describes (`dead_coin_pct: 50`, `dead_coin_hold_s: 300`, money-neutral on
   October's data) would cut the month by 185k (run R). It is an exit setting, so it starts a new certification test.
2. **Watched coins that dropped off the board.** A trigger is watched for up to 120 minutes for the 85% level. When
   it is missing from pump.fun's board, it is read on-chain every 10 s, one call for all of them. A third of triggers
   never reach 85%. If they dump below the board's last row, at least one is missing almost all the time: ~270 calls
   an hour. If they stay on the board, ~1. The real number depends on how deep the 150-row board reaches. The meter
   will show it. While the board works, these reads mostly label the coin ("graduated before 85%" or "never reached");
   a coin back near 85% is on the board again. They also feed the opportunity ledger and the buys when the board
   fails, so they weren't throttled (section 6).
3. **The insider watch.** It is armed at every look, bought or not, and reads the watched holders every 10 s until the
   coin graduates, the insiders sell 10% past 120 s, or 2 h pass. That costs 53k at 70 triggers a day and 214k at 300.
   It is record-only and the one feature that grows into a fifth of the budget on its own, so it is throttled.
4. **The buyback monitor.** It is flat at ~40k a month at any trigger rate: 12 other graduations an hour plus the
   bot's own, as BOOST_MONITOR_OCT26.md says ("~60-80 requests an hour"; measured ~57). It is record-only and
   throttled.
5. **Requests per second.**
   - The average is ~0.27 req/s, against Helius free's 10.
   - The clients' own caps add up to 16 req/s: rpc 8, insider 5, holders 2, buyback 1.
   - At a look, the curve read, the mint check, the ledger reads, the insider arm, the holder read and ~20 funder
     traces all start within a second or two. The simulation, which doesn't pace, saw up to ~35 in one second.
   - Paced by the caps, that is about 10-16 req/s for a second or two, so an occasional 429 is possible. The insider
     and holder clients don't retry, so a 429 costs a record, never a trade.
   - The meter records the peak per second in each hour's row, and `memebot doctor` shows the month's.

## 5. Live mode adds

| Item | Calls | /month |
|---|---|---|
| wallet balance (getBalance) | every minute while nothing trades | ~43k |
| reconciliation (getTokenAccountsByOwner ×2) | every 600 s | ~8.6k |
| an order: balance, mint, token balance, simulate, send (+ re-sends), status polls, block height every 2 s, the fill's getTransaction | ~15-30 per buy or sale | ~25k at ~15 buys a day |
| second-node verification (`execution.verify_rpc_url`) | 1-3 per order, **on another provider** | its own plan |

Real money adds ~75k a month, and sendTransaction is limited to 1 per second on Helius free. Running out of credits
with money in a coin is the failure this audit is about. Live mode should start on Developer, or on any plan with
headroom.

## 6. What was built

**The meter** (`memebot/utils/usage.py`):

- `HttpApi.request` reports every request it sends, retries included, under its client and method. That is one line
  in `utils/http.py`. Methods are the JSON-RPC method for the node and the verb + path for web APIs, with addresses
  and batches folded to `*`. Queries, keys and tokens never reach the counts.
- The RPC clients are tagged: `rpc`, `rpc:holders`, `rpc:insider`, `rpc:buyback`, `rpc:curve_feed`, `rpc:verify`; the
  pump.fun ones `pumpfun:scan` and `pumpswap-api:record`.
- Requests to `api.rpc_url`'s host are priced in Helius credits: 1, or 10 for the heavy methods.
- The curve feed's websocket bytes are priced at 2 credits per 0.1 MB.
- The public RPC isn't priced.

**Every hour** (`METER.run`, an engine runner, plus once more at the stop):

- one `events` row of kind `usage` with that hour's counts, credits and peak requests per second;
- the billing month's totals in kv `usage_month`: credits, requests, credits by client and method, metered hours, and
  the projection.

The projection runs at the last 24 h's rate, or the month's average under 3 metered hours, from now to the end of the
billing month, as if the bot keeps running.

**`memebot doctor`** gets a line like "RPC usage: 312k credits this month (190 h metered, peak 9 req/s), on course
for 710k of 1.00M". It is FIX when the projection is over the budget, with the top three users. On the public RPC it
is a note.

**Alerts:**

- One "status" message (instant email, Telegram) when the projection passes the budget, naming the top users.
- One "error" message if the month's credits run out.
- One message when the projection is back under 90%.

**Settings** (`api.*`, none in the certification's fingerprint; checked: `c482bc9e` before and after):

- `rpc_monthly_credits`: 1,000,000. 0 means no budget.
- `rpc_cycle_day`: 1, the day the credits reset.
- `rpc_throttle`: true.

**Throttles.** They apply only while the projection is over the budget, and only to record-only features:

- **The buyback monitor** reads only the bot's own graduations. The sample of others waits.
- **The insider watch in record-only mode** reads once a minute instead of every 10 s. The selling alarm keeps its
  2 s.

At 300 triggers a day they save ~200k a month (run T: insider 214k → 45k, buyback 52k → 22k).

Never throttled:

- the reads that price open positions;
- the buy checks (curve, mint);
- the sales;
- the off-board watch reads, which can change which coins are bought when the board fails;
- the holder records: 25k at 70 triggers a day, 100k at 300, and never budget-breaking alone.

The tests (`tests/test_usage_oct26.py`, fakes only) cover:

- counting, retries and pricing;
- path folding;
- the journal rows and the projection;
- the alert's once-only messages and the restart;
- the doctor line;
- each throttle, and the exits not slowing down;
- one simulated hour of the bot.

## 7. Recommendations

1. **Plan.**
   - At today's ~70 triggers a day, Helius free covers paper with ~30% to spare.
   - It does not cover a return to early October's 200-400 triggers a day (1.5M at 300), the curve feed, or the
     selling insider alarm.
   - Move to Developer ($49/month, 10M credits, 50 req/s) when the doctor line says FIX for more than a day, when
     triggers stay above ~150 a day, or before live trading, whichever comes first.
   - There is no middle tier. Developer's extra credits are $5 per 1M, but they are not available on Free.
2. **Turning features down on the free plan,** cheapest first:
   - `strategies.boost.insider_alarm_watch: false`: −53k now, −214k at 300 triggers. It stops collecting the data
     that would decide the selling alarm, which is the owner's call.
   - `strategies.boost.buyback_watch_per_hour: 4`: −~25k. The monitor's alert gets slower; its calibration assumed 12.
   - The slow dead-coin exit (`dead_coin_pct: 50`, `dead_coin_hold_s: 300`): −185k. It changes exits, so it starts a
     new certification test. Worth it only if it's wanted for its own sake (README).
   - Don't raise `exits.fast_price_interval_s`. It slows every exit, and it's in the certification's fingerprint.
3. **Code follow-ups,** not done here because they touch decisions or the certification:
   - Read off-board watched coins every 60 s instead of 10 s while the board scan works, and every 10 s when it
     fails. That saves up to ~165k a month. Check the opportunity ledger's "unobserved" rule (OPP_GAP_S 120 s) still
     holds.
   - Read held curve coins sitting far below graduation (under ~50%) every ~10 s. PumpPortal's migration event and
     `_confirm_graduation` still catch a graduation at once. That saves up to ~150k a month.
4. **Read the real numbers.** After a few days of 24/7 running, `memebot doctor` and the `usage` events give the
   measured month. The board's depth (item 2 of section 4) and the funder-trace cache rate are the two inputs the
   simulation could only guess. To list the month's biggest users:

   ```
   python -c "from memebot.portfolio.store import Store; import json; m = Store.reader('data/memebot.db').kv_get('usage_month'); print(json.dumps(m['by_credits'], indent=1))"
   ```

   Then re-run this note's table with the measured rates.
