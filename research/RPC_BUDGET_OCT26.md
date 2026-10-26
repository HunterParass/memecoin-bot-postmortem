# RPC and API budget (Oct 26, round 4)

Features added over the last weeks each make their own RPC calls. Nobody had added them up against what the RPC plan
allows. If the bot runs out of Helius credits mid-month, the reads that price open positions stop with everything else.
This note counts every outbound call, projects the month, and says which plan the bot needs. It also describes the
meter that now counts the real traffic.

Code: `memebot/utils/usage.py` (the meter), `research/rpc_budget_study.py` (the measurement), tests in
`tests/test_usage_oct26.py`. The two biggest users were cut later the same day without changing a decision (section 8,
`tests/test_rpc_throttle_oct26.py`); the numbers below are after that, with the earlier ones beside them.

**At a glance.** These are 30-day months on the default settings: paper, BOOST only, a Helius key, 24/7.

- **~70 triggers a day** (now): **0.30-0.38M credits a month**, 30-38% of Helius free's 1M (0.65-0.71M before
  section 8). Two seeds of 3 simulated days each. Average ~0.13 requests a second.
- **~300 triggers a day** (Oct 5-13's pace): **0.93M** (was 1.47M), 93% of the free plan. With the record-only
  throttles on it is 0.73M (was 1.27M).
- **Break-even:** the free plan runs out at roughly **300-350 triggers a day** (was 150-200), and past 400 once the
  record-only throttles start.
- **Biggest users:**
  1. Pricing coins held on the curve: ~44% (every 2 s, or every 10 s for a coin far below graduation).
  2. The insider watch: ~16%, and 22% at 300 triggers a day.
  3. The buyback monitor: ~12%.
  4. Re-reading watched coins that dropped off pump.fun's board: ~10% (once a minute while the board works).
- **Recommendation.** Stay on Helius free while triggers stay under ~250 a day, and watch `memebot doctor`'s new line.
  Move to **Developer ($49/month, 10M credits, 50 req/s)** when triggers stay above ~300 a day, or before real money:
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
  falls off the board once it is under `--board-floor` of the graduation market cap (0.40). The board's other rows,
  up to 150, are coins under the trigger level that no rule watches (section 8).

Limits of the method:

- The synthetic paths are simplified.
- The board's real depth is unknown (section 4, item 2).
- The funder traces assume half the top holders were traced before.
- The shadow book starts empty, so pump.fun's re-scoring backlog is missing.
- No request fails. Real 429s and timeouts add retries, and the meter counts those.
- The rate limiters are off. The 0.5 req/s cap of the recording client never binds below ~1,800 an hour.
- Live mode isn't simulated (section 5).

The meter's own numbers from the home PC replace all of this after a few days (section 7).

| Run | Triggers/day (realized) | Credits / 30 days | Before section 8 | Notes |
|---|---|---|---|---|
| A: seed 7, 3 days | 75 | 380k | 714k | |
| B: seed 11, 3 days | 67 | 299k | 651k | |
| E: seed 7, 2 days, board floor 0.15 | 80 | 279k | 514k | dead coins stay on the board: no off-board reads |
| R: as A, `exit_overrides.boost.dead_coin_pct: 50`, `dead_coin_hold_s: 300` | 75 | 363k | 529k | the slow dead-coin exit (README) |
| C: seed 7, 2 days | 302 | 931k | 1,467k | |
| T: as C, throttles on (over budget) | 302 | 732k | 1,267k | |
| D: public RPC, 2 days | 63 | 0 (no credits) | 0 | ~360 RPC requests an hour, ~0.1 a second (was ~775) |

## 3. Every outbound call site, default settings

Rates are the A/B average at ~70 triggers a day. Per-event counts come from the code and are measured in the
simulation. "Held" means a BOOST position. There are at most 2, mostly on the curve until graduation (median 2.5 min,
mean 9 min after the buy) or to the 2 h time stop for the 16% that never graduate, then ~30-306 s in the pool.

### Solana RPC (Helius credits; the public RPC has none)

| Feature (code) | Client | Method(s) | When, and how many | /hour | /month | Share |
|---|---|---|---|---|---|---|
| Pricing held coins on the curve (`fast_exits_once` → `_curve_price_jobs`) | rpc (8 req/s) | getMultipleAccounts | 1 every 2 s while ≥1 coin is held on the curve (all in one call); every 10 s while each is a BOOST coin under 50% of its graduation price (section 8) | 207 | 149k (was 328k) | 44% |
| Insider watch, record only (`insider_alarm_once`, `insider_watch_poll_s` 10) | rpc + rpc:insider (5 req/s) | getMultipleAccounts (+ getTokenLargestAccounts at the arm) | at each look: 2 to arm; then every 10 s while a watch is open: 1 curve read + 1 a watched coin | 73 | 53k | 16% |
| Buyback monitor (`buyback_watch_once`, 12 others an hour) | rpc:buyback (1 req/s) | getMultipleAccounts, getSignaturesForAddress (limit 1000), getTransaction ×2 | 10 min after each of the bot's graduations and 12 others an hour: 4 a boosted coin, 1 a Mayhem/other-quote one (half the others) | 57 | 41k | 12% |
| Watched coins off the board (`_boost_pending_onchain`) | rpc | getMultipleAccounts | while a watched trigger (waiting for 85%, up to 120 min) is missing from the board: 1 a minute; 1 every 10 s while the scan fails or one of them was last seen at 75%+ (section 8) | 46 | 33k (was 197k) | 10% |
| Pricing held coins in the pool (`fast_exits_once`) | rpc | getMultipleAccounts | 1 every 2 s while held after graduation; +1 to find the vaults (+ up to 6 retries 10 s apart); the paper fill's re-read at each sale | 43 | 31k | 9% |
| Holders at the trigger (`ShadowBook.holders_at_trigger`) | rpc:holders (2 req/s) | getTokenLargestAccounts, getMultipleAccounts, getAccountInfo | 3 a trigger | 9 | 6k | 2% |
| Holder clusters at the buy point (`ShadowBook.entities_at_buy`) | rpc:holders | the 3 above + getSignaturesForAddress (limit 1000) and getTransaction per new wallet | 3 + up to 24 a look (12 new funder traces); ~23 measured | 25 | 18k | 5% |
| Buy-point reads (`_scan_curves`, `_boost_order`, `_mint_problem`, `_opp_prices`, `_price_after_buy`, `_confirm_graduation`) | rpc | getMultipleAccounts | ~1 a new coin at 60%+; per look: curve 1 + paper fill re-read 1 + mint 1 + ledger 2; 1 after each buy; 1 per held graduation | 10 | 7.5k | 2% |
| PumpSwap switch / program slots (`boost_watch_once`, `program_watch_once`) | rpc | getAccountInfo; getMultipleAccounts ×2 | hourly | 3 | 2k | <1% |
| **Total** | | | | **~470** | **~340k** (was ~683k) | |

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

1. **Pricing coins held on the curve.** This was 330k a month at 70 triggers a day and 744k at 300; it is now 149k
   and 422k (section 8). The read prices open positions, but a BOOST coin on the curve has no price-based exit: no
   stop, no take-profit, no crash exit. The read is there to catch the graduation within 2 s for the g+30 hybrid
   and the 300 s sale. The 16% of buys that never graduate sit at ~15% of the graduation price for the full
   120-minute time stop. They took 3,600 reads each and were about half of this row. Under 50% of the graduation
   price they are now read every 10 s (~750 reads to the time stop). What's left is mostly the minutes between a
   buy and its graduation: one request prices every coin on the curve, so a coin far below rides along with one near
   graduation. The slow dead-coin exit the README describes (`dead_coin_pct: 50`, `dead_coin_hold_s: 300`) now saves
   only ~17k (run R, was 185k). It is an exit setting, so it starts a new certification test.
2. **Watched coins that dropped off the board.** A trigger is watched for up to 120 minutes for the 85% level. When
   it is missing from pump.fun's board, it is read on-chain, one call for all of them. A third of triggers never
   reach 85%. If they dump below the board's last row, at least one is missing almost all the time. The reads were
   every 10 s: ~270 an hour, 197k a month. While the board works, they only label those coins ("graduated before
   85%" or "never reached"): the board holds every coin near 85%. So since section 8 they come once a minute:
   ~46 an hour, 33k a month (45k at 300 triggers, was 258k). The 10 s read stays for all of them while the scan
   fails, and for a coin last seen at 75%+, whose look can hang on it when the board falls back to the old list.
   The real number still depends on how deep the 150-row board reaches. The meter will show it.
3. **The insider watch.** It is armed at every look, bought or not, and reads the watched holders every 10 s until the
   coin graduates, the insiders sell 10% past 120 s, or 2 h pass. That costs 53k at 70 triggers a day and 214k at 300.
   It is record-only and the one feature that grows into a fifth of the budget on its own, so it is throttled.
4. **The buyback monitor.** It is flat at ~40k a month at any trigger rate: 12 other graduations an hour plus the
   bot's own, as BOOST_MONITOR_OCT26.md says ("~60-80 requests an hour"; measured ~57). It is record-only and
   throttled.
5. **Requests per second.**
   - The average is ~0.13 req/s (~0.27 before section 8), against Helius free's 10.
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
- the off-board watch reads, which can change which coins are bought when the board fails. Section 8 reads them once
  a minute, but only while the board answers and none of them is near the buy level, and on any budget;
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
   - At today's ~70 triggers a day, Helius free covers paper with ~60-70% to spare (~30% before section 8).
   - It only just covers a return to early October's ~300 triggers a day (0.93M, or 0.73M with the throttles). It
     doesn't cover 400, or the curve feed or the selling insider alarm on top.
   - Move to Developer ($49/month, 10M credits, 50 req/s) when the doctor line says FIX for more than a day, when
     triggers stay above ~300 a day, or before live trading, whichever comes first.
   - There is no middle tier. Developer's extra credits are $5 per 1M, but they are not available on Free.
2. **Turning features down on the free plan,** cheapest first:
   - `strategies.boost.insider_alarm_watch: false`: −53k now, −214k at 300 triggers. It stops collecting the data
     that would decide the selling alarm, which is the owner's call.
   - `strategies.boost.buyback_watch_per_hour: 4`: −~25k. The monitor's alert gets slower; its calibration assumed 12.
   - The slow dead-coin exit (`dead_coin_pct: 50`, `dead_coin_hold_s: 300`): −17k since section 8 (−185k before). It
     changes exits, so it starts a new certification test. Worth it only if it's wanted for its own sake (README).
   - Don't raise `exits.fast_price_interval_s`. It slows every exit, and it's in the certification's fingerprint.
3. **Code follow-ups:** both built (section 8), with no change to a decision or the certification's fingerprint:
   - Off-board watched coins once a minute while the board works and none of them is near 85%: −164k a month at 70
     triggers a day (−213k at 300).
   - Held curve coins far below graduation every 10 s: −179k a month at 70 triggers a day (−322k at 300).
4. **Read the real numbers.** After a few days of 24/7 running, `memebot doctor` and the `usage` events give the
   measured month. The board's depth (item 2 of section 4) and the funder-trace cache rate are the two inputs the
   simulation could only guess. To list the month's biggest users:

   ```
   python -c "from memebot.portfolio.store import Store; import json; m = Store.reader('data/memebot.db').kv_get('usage_month'); print(json.dumps(m['by_credits'], indent=1))"
   ```

   Then re-run this note's table with the measured rates.

## 8. The two biggest users, read less often (Oct 26, later)

Section 7's two code follow-ups, built where the reads decide nothing. Both are constants in `memebot/engine.py`,
not settings, so the certification's fingerprint is unchanged (1eef0f8e on defaults before and after). Tests:
`tests/test_rpc_throttle_oct26.py` (11, fakes only). Each change is run against the old pace on the same scripted
market and must give the same decisions with fewer reads.

### Watched coins off the board (`_boost_pending_onchain`)

**What changed.** The read keeps its 10 s slots. A slot reads the chain only when one of these holds:

- the scan failed, backed off, or came back empty (the on-chain read then drives the looks and buys);
- a missing coin was last seen within 10 points of the buy level (75%+ with `buy_frac` 85%);
- a missing coin hasn't been seen since before the last slow read (that read failed, or skipped it).

Otherwise the coins are read once a minute (`PENDING_CHAIN_SLOW_S`).

**Why it changes no buy.** Since Oct 16 the scan reads pump.fun's graduating board: the ~150 curve coins nearest
graduation. While it answers, every coin near 85% is on it. A coin missing from it has dumped below its last row, and
the read only labels it. When the board fails, the scan falls back to the old recently-traded list. That list misses
a coin at 85% on about 1 scan in 5, and there the on-chain read does start looks and buys. Those coins are last seen
near the level, so they keep their reads on the same 10 s slots as before. The equivalence test runs 140 minutes of
that fallback list, missing each coin 1 scan in 5, with coins that climb and graduate, spike past 85% and die, dump,
wait for a slot, and graduate from 84% unseen. At the old and new pace, every decision, first sighting at 85%, buy
(time and price), wait for a slot and ledger entry (watch, look, decide, end) is identical. Reads fall ~18% even
there.

**What can differ:**

- A coin last seen 10+ points under 85% that crosses 85% unseen is first seen at 85% up to 50 s later than before.
  This can't happen while the board answers. On the fallback list, it needs a 10-point climb (~6 SOL of net buys)
  between two of the list's sightings.
- A coin last seen 10+ points under 85% that graduates is dropped up to 50 s later. Its label ("graduated before
  85%") and its watch's end in the ledger come that much later. The label is the same unless its 120-minute wait
  runs out in those seconds.

**The opportunity ledger and the certification classes.** They read the same strings as before, so
`decision_class` is untouched. A coin off the board is seen at least once a minute: the test measures at most 65 s
between sightings, against OPP_GAP_S's 120 s. A slow read that fails is retried at the next 10 s slot. So "wait ran
out unobserved" (class `unknown`) still means the chain couldn't be read for the coin's last two minutes. That now
takes 7 failed reads in a row (10 s apart, after a slow one), where before it took about 12. After a restart, the
restored watches have no sighting yet, so they are read at the first slot.

### Coins held on the curve far below graduation (`_curve_price_jobs`)

**What changed.** A BOOST coin on the curve whose last read was under 50% of the graduation price needs a read only
every 10 s (`CURVE_LOW_EVERY_S`), not every 2 s. One request still prices every coin on the curve. It is skipped only
while every one of them can wait. Otherwise the waiting ones ride along at no cost.

**Why no exit changes.** A coin waits only while `curve_price_free` (`memebot/portfolio/exits.py`) says that none of
its exits on the curve can act on a price. On BOOST's defaults:

- the stop is 100% and the crash exit is off: both need a zero price;
- the liquidity emergency is off;
- the creator-sale exit is off;
- there are no take-profits and no trailing stop;
- the dead-coin exit is off (`dead_coin_pct` 0).

Any of them switched on keeps the 2 s read (tested one by one). The clock exits keep their pass: from one pass before
the 2 h time stop or the 6 h max hold, the coin is read every pass again. The equivalence test holds a coin to its
time stop, through a recovery and graduation, and through a jump from 20% to graduation. At the old and new pace it
gets the same graduation time, exit time, reason and proceeds. A never-graduate makes 750 reads instead of 3,602.
The coin is read at every pass again from the first read that finds it at 50% or more.

Other readers checked:

- The paper fill (`_paper_requote`) and `_confirm_graduation` read the curve themselves, as before.
- The indexer fallback (`manage_positions_once`) starts only after 30 s without an on-chain read, so it never starts.
- The dashboard's chart and Insights get one tick every 10 s instead of every 2 s for such a coin, which sits flat
  near 15%.
- Equity marks such a coin with a price at most 10 s old.

**If PumpPortal's migration stream is down.** From 50% of the graduation price, a coin needs ~34 SOL of net buys to
graduate (~70 SOL from 15%). One that climbs first is read at 50%+ and goes back to every pass. A jump straight from
far below to graduation is caught by the next 10 s read (the test's jump is caught 7 s after it, against 1 s at the
old pace). When pump.fun's pool lookup answers, `_find_pool` then moves the sale clock back to the real graduation.
With the stream up, `_confirm_graduation` marks the graduation at the event's time, whatever the read pace (tested).

### The study's board

`research/rpc_budget_study.py`'s board used to list only the triggers' coins, so it was empty most of the time. The
real one never is. It now fills to 150 rows with coins between the board's floor and the trigger level, which no
rule watches. The old code counts the same with or without them (714,250 and 650,870 credits for A and B, both ways).
The new code needs them, because it treats an empty board as a failed scan.
