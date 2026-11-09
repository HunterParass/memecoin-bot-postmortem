# The sale's lateness: what a second costs, who lands first, the cheapest cut (Nov 8, 2026)

## In plain English

- **Verdict: being late costs little. About 0.1 points a second, at most ~0.4** (-0.06 [-0.40, +0.23] from 0.5 to
  3 s after the agent's buy; 6 pools graduated Oct 16, 31 agent buys). Not the 1.2 the cost model charges.
- The agent's lift (~+2%) is mostly still there 3-5 s later.
- **Nobody races the agent.** 12 coins of Nov 7-8, 320 agent buys: the pool trades at the same pace before, in and
  after the agent's block. No tips, no bundles, nothing right behind it. Nothing to outbid.
- Sending ahead of the agent (it buys every 53 slots, +-1 slot 63% of the time) risks selling before the lift: no.
- Cheapest cuts: a websocket on the coin's mint (~1.0 s; prototype built, memebot/data/agent_watch.py) and a
  pre-built sale (~0.5-1 s; proposal). Together ~+0.3 points a sale (0 to ~+0.8). Small.
- **What to do: nothing now.** Keep the prototype for the first live stage; stop using 1.2 points a second here.

V = VERIFIED (measured here or read from a primary source), R = REPORTED. Everything is read-only from the public
RPC (research/sale_landing_probe.py, cached; tests/test_sale_landing_probe.py). Points are points of the 0.053 SOL
stake (1 point = 0.00053 SOL).

## Blinding

- Prices (section 4) come only from 6 pools of coins that graduated **Oct 16, 03:47-19:57 UTC** (before the Oct 17
  cutoff); the picker refuses a coin at or after `CUTOFF` and `path` asserts it again.
- Everything on the Nov 7-8 coins is mechanism: signature counts by slot, positions in blocks, fees, tips, programs,
  single sales' SOL amounts. No price, no return, no outcome of the rule.
- A slip caught before any data was read: the first version of the script had the cutoff epoch a day late (Oct 18),
  and the picker took three coins graduated Oct 17 as "pre-cutoff". Their vault signature lists (mechanism) were
  read; no pool transaction or price of theirs was read (the `path` stage had not run). They were dropped and the
  constant fixed (`calendar.timegm`). No exposure.

## 1. Today's path, step by step (from the code; V for the steps, R for the clocks)

| Step | Code | Time |
|---|---|---|
| The agent's buy lands | | t = 0 |
| The bot's next pool poll sees the supply fall | engine.fast_exits_once, every `exits.fast_price_interval_s` = 2 s, getMultipleAccounts | uniform 0-2 s after, mean 1.0 s, + one round trip (~0.03-0.05 s from a Toronto home, HOSTING_OCT26) |
| The exit decides to sell | portfolio/exits.py #263 | ~0 |
| Token balance read | live._sell, getTokenAccountBalance | 1 round trip |
| SOL balance + holdings reads alongside the Jupiter /build route | live._build_trade | max(1 round trip, Jupiter ~0.3-0.8 s) |
| Priority fee | live._priority_fee: no call while `dynamic_priority_fee` is off (default) | 0 |
| Simulation | rpc.simulateTransaction | 1 round trip + the node's run (~0.1-0.3 s) |
| Sign, send | wallet.sign, sendTransaction (skipPreflight, maxRetries 0) | 1 round trip |
| The node forwards it, the leader includes it | | 1-2 slots, ~0.2-0.5 s |

Decision -> landing ~0.8-1.6 s; with the poll, **~1.9-2.7 s after the agent's buy on average, up to ~3.7 s**. None
of the clocks has been measured on the home PC (paper never runs this path): research/LANDING_OCT26.md's
order_attempts table records them from the first live order on. The poll study (research/poll_speed_study.py) found
a faster poll alone worth ~0 because the path behind it kept the sale 1.5-2.5 s late; this doc measures the price path
the sale lands on, slot by slot.

## 2. The agent's rhythm, in slots (V; 12 coins, Nov 7-8, 344 gaps)

| | |
|---|---|
| Gap between buys | median **53 slots** (p10 51, p90 55; 53: 29%, 52: 21%, 54: 20%, 51: 12%, 55: 7%); 214 ms a slot, so 11.3 s |
| Predicting the next buy's slot from the median gap so far | median error 1 slot; **within 0 / 1 / 2 / 3 / 5 slots: 23% / 63% / 88% / 95% / 98%** |
| Where it lands in the leader's 4-slot turn (slot mod 4) | 0: 97, 1: 93, 2: 74, 3: 92: uniform, so the agent isn't leader-aware |
| Its position in the block | p25 80, p50 161 of ~200-340 transactions: mid-block, like any Jito-tipped transaction |
| What it pays (LANDING_OCT26, MEV_SNIPERS_NOV06) | 2,000 lamports priority + a 0.0001 SOL Jito tip, every buy |

A sale sent to land in the predicted slot would land before the agent in that block about half the time (its
position is random), that is before the lift: with the lift at ~+1.5-1.9% (#263; section 4 below), the expected
gain of "same block" over "the next block" is negative: half a ~2% lift lost against a fade of ~0 in the first
0.5 s (section 4). Aiming at the predicted slot + 1 lands in the agent's slot or before it ~37% of
the time (the error distribution above). **Prediction is not the lever**; seeing the buy fast is.

## 3. Who sells right after the agent, and how they land (V; mechanism, Nov 7-8 coins)

**Signatures only, every agent buy of 12 coins (320 buys covered, slots -10 to +15).** Successful pool transactions
a slot, by offset from the agent's buy: baseline (offsets -10..-3) 2.25; **+0: 2.33, +1: 2.11, +2: 2.33, +3: 2.37,
+4: 2.11, +5: 2.29**. In the agent's own slot 1.20 land before its position and 1.12 after. Coin by coin (each coin's
count against its own baseline, so one busy pool can't hide a reaction on quiet ones), the median ratio at +0..+5 is
1.08, 0.93, 1.03, 1.12, 0.93, 0.99. **There is no reaction.** The pools trade at their own pace and the agent's buy
doesn't change it within 3 s.

**Decoded blocks, 36 agent buys at 240-330 s (our sale's window), 3 a coin: the block 5 slots before (control), the
agent's block, the next block.**

| | control (S-5) | agent's block, before it | agent's block, after it | next block (S+1) |
|---|---|---|---|---|
| sales a block | 0.47 | 0.22 | 0.31 | 0.47 |
| buys with at least one sale | 33% | 19% | 22% | 33% |
| SOL sold a block (mean) | 0.05 | 0.12 | 0.22 | 0.62 |
| sellers | 17 (16 wallets) | 8 (8) | 11 (11) | 17 (17) |
| Jito tip / Helius tip / other relay | 0% / 12% / 0% | 0% / 12% / 0% | 0% / 0% / 0% | 0% / 0% / 0% |
| priority fee p50 / p90 (lamports); none | 0 / 18k; 65% | 0 / 142k; 62% | 0 / 142k; 64% | 0 / 225k; 53% |
| compute limit p50 | 500k | 400k | 500k | 500k |
| programs | pump_amm direct 12, Jupiter 2, 3 others | pump_amm 7, 1 other | pump_amm 10, Jupiter 1 | pump_amm 15, Jupiter 1, 1 other |
| sale size p50 (SOL) | 0.007 | 0.005 | 0.007 | 0.009 |
| sales landing right behind the agent (index + 1) | | | **0 of 36** | |

The sellers in the agent's block and the next are the pool's background: as many as in a block that has nothing to
do with the agent, tiny (0.005-0.009 SOL), direct pump_amm calls with a 400-500k compute limit and mostly no priority
fee, no tips, no bundle (nothing adjacent to the agent). Not one looks like a bot that saw the agent's transaction in
the leader's stream or predicted it. MEV_SNIPERS_NOV06's "27% same block" (48 buys, 4 pools, ~1.6 pool trades a
slot) was the same background read as a reaction.

So there is nothing to beat and nothing to pay for: the first sale into the lift is ours to take by being ~1 s
faster, not by outbidding anyone. A Jito bundle or a relay tip would buy a place in a block nobody is fighting over.

## 4. What a second of lateness costs (V; 6 pre-cutoff pools, Oct 16)

31 agent buys at 270-335 s on 6 pools (32 intervals read, one without a trade after the buy). Each pool's price
is rebuilt from PumpSwap's own events: every trade in the 14 slots (~3 s) after the buy, then the first trade at or
after 15, 20, 25, 30, 40 and 50 slots. "Points" compare selling our tokens at that moment against selling right
after the agent's buy; intervals are 95%, resampling coins.

| Seconds after the agent's buy | 0.5 | 1 | 1.5 | 2 | 2.5 | 3 | 4 | 5 | 6 | 8 |
|---|---|---|---|---|---|---|---|---|---|---|
| Points against selling at once (mean) | +0.10 | +0.03 | -0.26 | -0.34 | -0.20 | -0.05 | -0.04 | -0.01 | +0.18 | +0.17 |

| Slope | Points a second | Median coin |
|---|---|---|
| 1 -> 2 s | **-0.38 [-1.12, +0.18]** | +0.01 |
| 0.5 -> 3 s | **-0.06 [-0.40, +0.23]** | 0.00 |
| 1 -> 3 s | -0.04 [-0.48, +0.33] | +0.05 |
| 2 -> 4 s | +0.15 [+0.06, +0.25] | +0.08 |

- The buy's lift (price right after against right before): +2.57% [+1.13, +4.82] (a few big ones; #263 measured
  +1.87% on 55 tapes). Still there later, against the price before the buy: +2.20% at 1 s, +1.77% at 2 s, +1.95% at
  3 s, +1.59% at 5 s. **Most of the lift is still there 3-5 s later.**
- **So a second of lateness costs about 0.1 points, and no more than ~0.4** (the worst stretch, 1 -> 2 s, is -0.38
  with an interval that includes zero; the median coin loses nothing). The "1.2 points a second" in the cost model
  came from a sale on a fixed clock (300.0 s against 301 s, mostly a few dumping coins); it does not describe the
  agent-timed sale, and it should not be used to price speed-ups of it.
- Landing at ~0.5 s instead of ~2.5 s after the buy (changes A and B below): **+0.3 points a sale as the point
  estimate (+0.10 against -0.20), anywhere from 0 to ~+0.8 by the slopes' intervals.** At ~60 sales a day that is
  ~0.01 SOL a day at the 0.053 stake. Small, and not proven to be above zero.
- The 10 s column (-1.37) is the next agent buy's neighbourhood read on few intervals; ignore it.

## 5. The cheapest cuts, ranked (points a sale = seconds saved x the slope above)

| Change | How | Seconds saved | Points a sale | Cost / risk | Status |
|---|---|---|---|---|---|
| **A. Websocket on the mint account** | `accountSubscribe` (processed) on each held graduate's mint; the supply falls only when the agent burns; on the fall, mark `agent_buy_at` and run the exit at once | the poll's mean 1.0 s wait + its round trip: **~1.0 s** (the live websocket-against-poll test, `ws` mode, is built but was not run: the container restarted; the public RPC's websocket did stream slot notices, 58 in 12 s) | ~+0.1 (0 to +0.4) | one websocket connection, ~30 messages a coin; Helius bills websockets by the megabyte (82-byte accounts: nothing); the public RPC's websocket drops now and then (curve_feed: 22 drops in 20 min, Oct 26), so the poll stays as the fallback | **prototype built**: memebot/data/agent_watch.py, tests/test_agent_watch.py; engine hookup ~10 lines, proposed |
| **B. Pre-built sale** (#348 B2) | at ~285 s build the Jupiter route, assemble, simulate, sign; rebuild every 10 s (blockhash) or on a >5% pool move; at the buy only send | Jupiter build + simulate + two reads: **~0.5-1.0 s** | ~+0.1 (0 to +0.4) | the minimum-out of a pre-built route is set before the lift (fine: 10% slippage; the simulation's checks run on the pre-built one); more code on the signing path: an outside review before live | proposal; the live stage's clocks first (#348 B1) |
| C. Faster poll (0.5-1 s) | exits.fast_price_interval_s | ~0.5-0.75 s | ~+0.05 | 2-4x the pool reads (Helius credits) | poll_speed_study: no (the path behind it stays late); A gives more for fewer credits |
| D. Predict the slot and send ahead | the 53-slot rhythm | up to ~1 slot more than A+B | negative: lands before the lift ~half the time | wasted sales | **no** |
| E. Jito bundle / relay tip / higher priority fee | | 0 s: no one to outbid (section 3) | 0 minus the tip (0.07-1.9 points) | | **no** (LANDING_OCT26 stands) |
| F. Re-broadcast every 1 s instead of 2 s | live._confirm | only when a send is dropped | | free | LANDING_OCT26's rule: after the first 10 live sales |

A and B together take the sale from ~2-3 s after the buy to ~0.5-0.8 s: ~+0.3 points a sale (0 to ~+0.8), section 4.

### The engine hookup for A (proposed, ~10 lines, not applied)

- `Engine.__init__`: `self.agent_watch = AgentBuyWatch(ws_url(a.rpc_url, a.ws_rpc_url), self._on_agent_buy)`, and
  `asyncio.create_task(self.agent_watch.run())` next to the other loops (setting `exits.agent_watch: true`, off by
  default; not in certify.py's fingerprint).
- When a BOOST position's `migrated_at` is set: `self.agent_watch.watch(p.mint)`; on close: `unwatch`.
- `_on_agent_buy(mint, slot, supply, burned)`: find the open position; set `p.agent_buy_at = now`; call
  `self._manage_locked(p, last_snapshot, now)` through `_run_exit_jobs` so the sale goes out now. The 2 s poll keeps
  running: it is the fallback when the websocket is down, and it still records the supply for the report.
- Record on the position `agent_seen_by: "ws" | "poll"` so the first live stage's order_attempts show the saving.

## 6. Limits

- Six pre-cutoff pools, all from one day (Oct 16): the slope is the mechanism (how fast the lift fades), not the
  month's average; the same lift fade was seen on 55 tapes of Oct 4-6 (#263: +1.87%, lasting ~3 s).
- The Nov 7-8 mechanism reads cover 12 coins, 320 agent buys, 109 blocks. Reactions faster than a slot can't exist
  on-chain; a reaction one slot later would show at +1, and doesn't.
- The path's clocks (section 1) are from the code and typical round trips, not measured on the home PC.
- The websocket's own delay was not measured (the `ws` mode exists; run it on the home PC:
  `python research/sale_landing_probe.py ws --rpc <url>`). The ~1.0 s saving is the poll's arithmetic.

## Files

research/sale_landing_probe.py (pick, hist, blocks, path, ws, analyse; cached, 0.3 requests a second),
research/sale_landing/*.json (coins, hist, blocks, path, summary), tests/test_sale_landing_probe.py (6),
memebot/data/agent_watch.py (the prototype), tests/test_agent_watch.py (7).
