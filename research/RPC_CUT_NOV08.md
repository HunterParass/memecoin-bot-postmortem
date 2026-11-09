# The RPC cut (Nov 8, round 6)

**In plain English.** The bot was on course to use ~1.0-1.2M Helius credits a month against a free plan of 1M. Most
of that was the bot asking the node every 2 s for things the node had just pushed to it: with coins found on-chain,
the node already sends every trade on every curve the bot cares about, and a bonding curve only changes when someone
trades on it. Two changes, on by default, none touching a decision: (1) a held coin's curve price, a quiet watched
coin and the insider watch's curve read take the feed's last write instead of a read (a backstop read every 10 s for
a held coin, every 5 min for a watched one); (2) a graduated coin's pool is read every 10 s between the hybrid's
verdict (g+60) and the buyback window (g+284), 2 s elsewhere. **Measured on the budget model at 280 triggers a day:
1.22M -> 0.76M credits a month (-38%; the second seed 1.06M -> 0.67M, -37%).** Every buy, sale, hybrid verdict and
graduation lands on the same pass as before (16 tests, plus the 164 existing ones on these paths). A third change is built but OFF: the websocket subscribing
to writes from 45% up only (`feed_narrow`) cuts its bytes ~85% while up, but the public node dropped the connection
every ~40 s with it (never with the two broad subscriptions); try it on Helius only with the doctor watching the
feed's drops. Nothing to do: `memebot update` carries it; each part can be switched (`strategies.boost.feed_reads`,
`quiet_pool_reads`, `feed_narrow`). The certification's fingerprint is unchanged (1eef0f8e).

Code: `memebot/data/feed_prices.py` (new), `memebot/data/curve_feed.py` (the narrow subscriptions), small edits in
`memebot/engine.py`, `memebot/config.py`, `memebot/cli.py`; the model `research/rpc_budget_study.py` (`--chain`);
the probe `research/rpc_cut_ws_probe.py` (+ `.json` results); tests `tests/test_rpc_cut_nov08.py`.

## 1. Where the credits went (the model at 280 triggers a day, before)

`research/rpc_budget_study.py --chain --triggers 280 --days 2` is the Oct 26 model with the home PC's situation since
Oct 30 added: pump.fun's web APIs answer 403, the scanner reads the curve feed on a fake websocket that pushes each
coin's curve writes (lognormal gaps by level, calibrated on the probe below), half the coins' launches come from
PumpPortal and the rest are looked up, the tape and the crowd come from `getTransactionsForAddress`, crowding watch D
runs. The websocket's own bytes are the measured stream (2.91 KB/s, section 3), not the sim's few coins.

Before the cut (feed_reads, quiet_pool_reads and feed_narrow off), credits a 30-day month, seed 7 / seed 11
(555 / 520 triggers in 2 days, 88 / 88 positions closed):

| Feature | Seed 7 | Seed 11 | Share (seed 7) |
|---|---|---|---|
| **Total** | **1,216k** | **1,064k** | |
| Pricing held coins on the curve every 2 s (`_curve_price_jobs`) | 396k | 263k | 33% |
| The insider watch: its curve read every 10 s + the holders' read per coin (`rpc:insider`) | 192k | 182k | 16% |
| Websocket (the curve feed's two subscriptions; measured) | 155k | 155k | 13% |
| Watched coins the feed shows quiet, read every 10 s near the buy level (`_boost_pending_onchain`) | 116k | 116k | 10% |
| The chain tape and the crowd at the buy (`rpc:tape`, 10 credits per 100 transactions) | 96k | 90k | 8% |
| Holders at the trigger and the buy point (`rpc:holders`) | 86k | 81k | 7% |
| Pricing held coins in the pool every 2 s (`fast_exits`) | 76k | 77k | 6% |
| The buyback monitor (`rpc:buyback`) | 51k | 52k | 4% |
| Crowding watch D (`rpc:crowd`), the feed's lookups (`rpc:curve_feed`), the buy's reads, the ledger's prices | ~40k | ~35k | 3% |

(The doctor on Nov 7 said 1.22M at the last day's rate, `getMultipleAccounts` 48%, the websocket 23%, the tape 9%: the
model's 1.22M, 54%, 13% and 8% are the same picture; its websocket share is lower because its stream is the public
node's measured 2.91 KB/s where the Oct 26 note had 3-5.)

## 2. What was built

### 2a. Curve prices from the feed's writes (`feed_reads`, `data/feed_prices.py`)

The scanner's feed (`data/curve_feed.py`) holds a `programSubscribe` on pump.fun's program: the node pushes every write
to every bonding curve between ~25% and ~99% of the graduation market cap, and the completion. A bonding curve
changes only when someone trades on it. So a curve the feed last saw N seconds ago, on a connection that has been up
since, reads exactly that on-chain. `FeedCurvePrices` wraps `PoolPriceWatcher`: `curve_prices_fed(mints, chain_every_s)`
answers from the feed where its state is trusted and reads the chain for the rest, in one request, pushing what it
read back into the feed (so the next call needn't ask again).

Trusted means all of: the feed is live (a write on the program within 60 s; it gets 2-9 a second); this curve's last
write arrived on the connection that is still up (a connection that dropped may have missed a trade; the first read
after a reconnect refreshes the state, which is then trusted again); the curve isn't marked stale; and the state is
younger than the caller's backstop. A completed curve is final and trusted at any time.

Who takes the feed's word, and the backstop read on-chain (`Engine._curve_read`):

| Read | Before | Now | Why the backstop |
|---|---|---|---|
| A held coin on the curve (`_curve_price_jobs`) | every 2 s | the feed; the chain every `CURVE_LOW_EVERY_S` (10 s) while the coin is quiet | a graduation the websocket somehow didn't deliver, with PumpPortal's event down too, is seen within 10 s (`_confirm_graduation` still reads the chain itself on PumpPortal's event: unchanged) |
| A watched coin missing from the scan's rows (`_boost_pending_onchain`) | every 10 s if last seen within 10 points of 85%, else 60 s | the feed on the same slots; the chain every `PENDING_FEED_BACKSTOP_S` (300 s) | a coin is missing from the rows because it had no write for 60 s: its curve can't have moved; the 5 min read is in case the node dropped a notification |
| The insider watch's curve read (`insider_alarm_once`) | every 10 s while a watch is open | the feed, no backstop (record only) | it drops graduated watches and records a price |
| The paper fill's quote, the buy's read, the mint check, the graduation check, the ledger's two prices | the chain | the chain (unchanged) | trading reads stay on-chain |

The 25% floor: a held coin that dumps under ~25% writes outside the subscriptions, so the feed's state can be stale
there. For a held coin the 10 s backstop covers it (and under 50% of the graduation price the Oct 26 slow read already
read it every 10 s; the two compose: tested); for a watched coin, a stale level under the buy level labels it, it
doesn't buy it.

### 2b. Pool reads every 10 s where no exit can act (`quiet_pool_reads`, `Engine._pool_quiet`)

A graduated BOOST coin's exits on the defaults: the hybrid at g+30 (judged once, on a pool price, until g+60), the
sale on the buyback agent's next buy from g+294 (the agent's buy is seen as a supply burn between two reads), the
fixed-time sale at g+300, the buyback status by the clock, the time stop. No stop, take-profit, trail or emergency
(`curve_price_free`). So between g+60 and g+284 a pool read decides nothing: the coin is priced every
`POOL_QUIET_EVERY_S` (10 s) there, 2 s elsewhere, and the 2 s reads resume `POOL_QUIET_MARGIN_S` (10 s) before the
window so the agent's buy is judged against a read 2 s old, as before. Any price exit switched on, a hybrid sale being
retried, or a buyback verdict (`boost_mode` COMPLETED / NONE) keeps every pass. One request prices every pool coin:
skipped only while all of them can wait. The indexer fallback (`manage_positions_once`) leaves a coin on a deliberately
slow read alone (it steps in after 30 s without a read, as for curve coins).

### 2c. The websocket subscribes to writes from 45% up only (`feed_narrow`, OFF; `curve_feed.slice_requests`)

The feed wanted writes from its lookup level (45%, where it starts looking a curve's mint up) and the scanner from 60%;
the two subscriptions delivered everything from ~25%. `memcmp` matches exact bytes, so "45% and up" is one
subscription per value of byte 5 of the virtual token reserves within the 25-99% zone: 124 of them (the boundary lands
at ~44.9%), plus the top zone; each write matches exactly one. A connection opens the two broad zones first (nothing
missed), adds the slices one every `SUB_PACE_S` (0.3 s: a burst of 125 had the public node close the connection, its
40-per-10 s limit on one method; Helius free allows 10 requests a second), and unsubscribes the broad 25-99% zone once
every slice is acknowledged (~40 s after connecting). A node that refuses a slice gets the two broad ones only, from
the next connection on, with a warning in the log (`feed.narrow_refused`): the feed never goes dark over it.

What the feed loses: writes between 25% and 45%, which it used for nothing (its `peak_frac` since first seen is the
same for any coin that reaches 60%: tested in `test_the_narrow_subscriptions_cover_...`). Why it is off: section 3.

## 3. The websocket, measured on-chain (VERIFIED, the public RPC, Nov 8 05:20-05:35 UTC)

`research/rpc_cut_ws_probe.py --minutes 15` held the feed's two subscriptions for 15 minutes (no drops) and counted
each notification by the curve's level (mechanism data: no coin named):

| | Value |
|---|---|
| Stream | 2.91 KB/s, 5.1 notifications a second, 584 bytes each: **155k Helius credits a month** (2 per 0.1 MB) |
| Bytes from curves **under 45%** | **52.8%** |
| Curves quoted in something other than SOL (pump.fun's USDC and other quotes; the scanner skips them) | 15.5% |
| 45-60% (the feed's lookups) | 11.1% |
| Another curve constant (not the standard curve; skipped) | 9.2% |
| 60-85% (the watched range) | 8.4% |
| 85%+ (the buy level) | 1.6% |
| Completions and migrations | 1.4% |
| Distinct curves in 15 min: under 45% 28, 45-60% 12, 60-85% 4, 85%+ 2, completed 24 | |
| Gaps between two writes to one curve, 60-85%: median 0.6 s, p90 5.9 s, none over 60 s (n=381); 85%+: median 0.3 s, p90 1.0 s (n=74) | |

So the writes the rule can use are ~22% of the stream; the narrow subscriptions drop the 53% under 45% (the non-SOL
quotes and the other constants can't be filtered by bytes: a quote is one of several mints, a constant is a product).

The narrow set itself (`--from-frac 0.45`, paced), on the same node and IP:

| Run | Drops | Stream | Notifications | Acknowledged |
|---|---|---|---|---|
| Narrow, 4 min (05:46) | 6 (one every ~40 s) | 0.40 KB/s while up: ~21k credits a month | 0.51 a second; 60-85% median gap 0.0 s (writes delivered twice) | 125 of 125 per connection, 600 acks, none refused |
| Broad control, 2.5 min (05:51), side by side | 0 | 2.1 KB/s | 3.7 a second | 2 |
| Narrow control, 2.5 min (05:51), side by side | 3 | 0.14 KB/s | 0.07 a second: a tenth of what its levels carry on the broad stream | 300 acks, none refused |
| Second pair, 3 min (Nov 9 15:46), side by side: broad | 0 | 4.5 KB/s (a busier moment) | 7.8 a second | 2 |
| Second pair: narrow | 4 (one every ~40 s) | 0.31 KB/s | 0.37 a second: a quarter of what its levels carry on the broad stream (1.3) | 400 acks, none refused |

VERDICT on the narrow set: the node accepts 125 subscriptions and the bytes fall ~85-95% while they are up, but the
connection drops every 40-50 s with them and never with two, and between the drops the node delivers far fewer of the
watched-range writes than the broad stream carries at those levels (0.07-0.5 a second against ~1.1 expected). A feed
that drops every 40 s re-reads its stale curves after each drop and spends its time in the 37 s ramp, so the
saving is not there in practice on this node. Helius may behave differently (untested: no key here). `feed_narrow`
stays OFF; it is safe to try (a refusal or a drop falls back to the two broad zones, nothing goes dark) with
`memebot doctor`'s feed drops as the check.

The gaps say a coin near the buy level trades every second or so: the held coin's feed state is fresh nearly always,
so its 10 s backstop rarely fires; the model's remaining `_curve_price_jobs` credits (section 4) are mostly the buys
that never graduate, read every 10 s under 25% as since Oct 26.

## 4. Before vs after (the model, 280 triggers a day, 2 simulated days, two seeds)

| Credits a 30-day month | Seed 7 before | Seed 7 after | Seed 11 before | Seed 11 after |
|---|---|---|---|---|
| **RPC requests + websocket at 2.91 KB/s** | **1,216k** | **757k (-38%)** | **1,064k** | **672k (-37%)** |
| ...if the narrow websocket held up on Helius (section 3; not counted) | | ~675k | | ~590k |
| Held coins on the curve (`_curve_price_jobs`) | 396k | 140k | 263k | 118k |
| The insider watch (curve read + holders) | 192k | 125k | 182k | 88k |
| Watched coins shown quiet (`_boost_pending_onchain`) | 116k | 26k | 116k | 22k |
| Held coins in the pool (`fast_exits`) | 76k | 41k | 77k | 39k |
| Websocket (the two broad subscriptions, measured) | 155k | 155k | 155k | 155k |
| Unchanged: tape 90-96k, holders 81-86k, buyback 51k, crowd 12k, feed lookups 12-13k, the buy's reads ~10k | | | | |

Decisions in the model: 88 / 88 positions closed before, 83 / 84 after. The counts differ because the paper fills and
the fake market are drawn with the same seed but the engine's request order changes the random stream; the equivalence
is shown pass by pass in the tests, not by the model (section 5). The model is deterministic (two identical runs,
identical counts). Curve prices served in the after runs: 70k from the feed, 17k from the chain (seed 7); what the
chain still answers is mostly the buys that never graduate (under the feed's 25% floor, read every 10 s as since
Oct 26) and the 10 s backstop of a held coin in a quiet spell.

Limits: the synthetic market's write gaps (lognormal, medians 1.5-3 s) are coarser than the probe's; the share of
launches PumpPortal reports (50% assumed) sets the feed's lookups; the tape's and crowd's counts depend on the fake
chain answering 300 transactions a coin; nothing fails or retries. The doctor's real numbers after a few days are the
measure: expect `rpc getMultipleAccounts` to fall from ~48% to ~25% of a smaller total.

## 5. Equivalence (tests/test_rpc_cut_nov08.py, 16 tests, fakes only)

- The reader: a write on the live connection is served without a read; a state older than the backstop is read
  on-chain and the read refreshes the feed (the next call is free); a state from before a reconnect, a stale curve or a
  dead feed goes to the chain; a completed curve is final; an unknown mint goes to the chain uncached; the plain
  `curve_prices` and a zero backstop always read the chain.
- Held coins: a coin climbing to graduation with a trade every 3 s graduates on the same pass through the feed as
  through 2 s reads, with no chain read at all; a quiet coin keeps a chain read every 10 s and a graduation the
  websocket never delivers is seen 1 s after the next one (PumpPortal's event, as before, the moment it says); a buy
  that never graduates (15%, under the feed's floor) gets the Oct 26 slow read and the same time stop, exit and
  proceeds, within 3 reads of 724.
- Watched coins: a quiet coin 7 points under the buy level is read on-chain at 305 s and 605 s instead of every 10 s,
  stays watched and "seen" each slot; a trade to 86% reaches it through the scan's rows with no read.
- The pool: the hybrid (hold at 1.5x; sell at 1.02x) and the agent-timed sale land on the same pass with the same
  reason and proceeds, with 59 pool reads instead of 148 (the hybrid sale at g+30: the same 15); the quiet reads run
  10 s apart only between g+60 and g+284, the indexer is never asked; a stop, take-profit, trail, crash exit, hybrid
  retry or buyback verdict keeps every pass.
- The websocket: the slices cover every write from the level up exactly once and nothing under it (checked against the
  node's `memcmp` on real curve bytes at ten levels); they are added one by one behind the broad zones, which are
  then let go; a refusal falls back to the two broad ones; the setting is off by default.
- The three settings are outside the certification's fingerprint (1eef0f8e with them on or off).

Also run: `tests/test_rpc_throttle_oct26.py`, `test_onchain_discovery_oct26.py`, `test_usage_oct26.py`,
`test_boost.py`, `test_chain_tape_nov06.py` (all pass). One existing test was amended: `test_usage_oct26.py`'s
simulated hour assumed every RPC call costs 1 credit; the model now wires the Nov 6 chain tape (10 credits per 100
transactions), so it checks that only `getTransactionsForAddress` is billed above the call.

## 6. What this does not change, and the risks

- No trading decision: the buy's reads, the paper fill's quote, the graduation check and the ledger's prices still
  read the chain; the hybrid and the agent-timed sale are judged on the same passes (section 5).
- The one new dependence: a held coin's graduation is normally seen through the websocket (or PumpPortal) instead of
  a 2 s read. If the node silently drops a notification on a live connection, the chain read 10 s later catches it;
  the sale clock would start up to 10 s late in that double failure (today: PumpPortal down and the read failing).
  `feed_reads: false` restores the 2 s reads (~+300k a month).
- `feed_narrow` is off: the public node took the 125 subscriptions but dropped the connection every ~40 s with them
  and delivered fewer writes than expected (section 3). On, a refusal or a drop falls back to the two broad zones, so
  the worst case is today's bytes plus a stale re-read per drop.
- The watched coins' 5 min backstop means a coin whose write the node dropped is seen at most 5 min late; it only
  decides a buy if the dropped write was the one taking it to 85%: rare twice over.

## 7. What's left, cheapest first (not built)

1. The insider watch's holders' reads (`rpc:insider`, ~115-130k a month, record only): poll the holders every 10 s
   for the first 150 s after the buy (the alarm's 120 s mark is what T and M read) and every 30 s after: about -60k.
   It changes the recorded alarm time's resolution after 150 s, so it's the owner's call.
2. The tape (~90k) is what T and M need: leave it.
3. Holders at the trigger and the buy (~85k): the funder traces could be capped at 6 new wallets a look instead of 12
   (-25k), a recording change.
4. The narrow websocket on Helius (section 3): worth one try there, ~-80k if it holds.
5. Developer ($49, 10M credits) is still the answer before real money: live mode adds ~75k and must never be refused.
