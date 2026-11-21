# free-feed (round 3): can a free live trade stream feed A, B and E120?

Measured Nov 21 2026, 21:25-22:02 UTC (a Saturday evening), from this cloud session, mechanism only: message
counts, rates, bytes, lags, fields and transaction counts. No price, return, high or graduation result of any coin was
computed, printed or kept. No exposure to log. No key was used or looked for. Nothing sent named the owner or the
project.

V = measured here. R = reported by the provider's own pages, not checked.

## The answer

1. **Yes, all three could run free, on one stream.** PumpApi's free data stream (`wss://stream.pumpapi.io/`, no key,
   no account) sends every pump.fun curve trade and every PumpSwap trade. Each one carries the wallet, side, SOL,
   tokens, the curve's reserves after it, the signature and the slot. It arrives ~0.07 s after its own time stamp,
   and 3-5 s ahead of the public node's `confirmed` logs.
   - **A**: the full 7-day wallet record and each decision coin's whole tape. 0 credits (by RPC: ~2.5M a month).
   - **B**: the farmer facts from every graduate's whole g..g+330 s window, not just the bot's own 40-45 a day.
     0 credits (by RPC, own graduates only: 0.13-0.30M a month).
   - **E120**: every curve trade of every coin from its creation. 0 credits (by RPC: 1.0-1.4M a month).
2. **How sure: medium.**
   - It caught **99.5% of curve trades** (12 missed of 2,455 on 18 coin-windows) and **~99.9% of pool trades**.
     The chain was the reference. No outage in 14 minutes.
   - But it is one small provider, 16 minutes of measurement, one evening, through the cloud's proxy.
   - The home PC has not tried it. pump.fun's own APIs refuse that PC; this is a different host, but untested there.
3. **The cost is bandwidth, not credits.** The stream has no filter: it sends every Solana DEX event it parses.
   That is **~24-25 GB a day down (~0.75 TB a month)**, compressed. The bot's curve feed today is ~0.25-0.45 GB a
   day. CPU is small (~5-7% of one core). Disk is ~1-1.5 GB held.
4. **The 0.5% it drops can be found for free.** Each curve trade carries the curve's reserve after it. A missing
   trade breaks that chain at the exact spot. Two free public-RPC calls fetch it back.
   - Without repair, E120 decides differently on ~2% of its buy signals (old history, 0.5% of trades dropped at
     random: 12 of 6,026 decisions flip, 6 of 569 buys lost, 6 new).
   - A and B use wallet counts across many coins; 0.5% missing trades is noise there. Repair is optional.
5. **The other free streams don't do it alone.**
   - PumpPortal's trade streams are metered (0.01 SOL per 10,000 events, funded key): ~4.9 SOL a day for all
     curve trades.
   - The public Solana RPC's `logsSubscribe` is free but heavy and lossy here: 48-54 GB a day for pump.fun alone,
     11 drops in 10 minutes, 15-23% of trades missed, 3-5 s behind.
   - It is still the natural backup, and the free source for repairs.
6. **The build: ~5-7 working days**, then 7 days of recording before A's or B's record is whole (section 5).
   Before any build, one 10-minute run of `ff_probe.py` on the home PC answers reachability, bandwidth and CPU there.

## 1. The free streams, and what the bot uses today

| Stream | Free? | What it sends | Used by the bot |
|---|---|---|---|
| PumpPortal `subscribeNewToken`, `subscribeMigration` (`wss://pumpportal.fun/api/data`) | yes (R) | launches and migrations | yes: `memebot/data/pumpportal.py`; the curve feed names curves from its launches (`curve_feed.py`) |
| PumpPortal `subscribeTokenTrade`, `subscribeAccountTrade` | **no**: 0.01 SOL per 10,000 trades, a key and 0.02 SOL in its wallet (R: pumpportal.fun/data-api, /fees) | trades of listed coins or wallets only (no all-trades method) | off (`config.py`); never used |
| **PumpApi data stream** (`wss://stream.pumpapi.io/`) | **yes**: "Data Stream FREE" (R: pumpapi.io/fees); no key | **every event**: pump.fun, PumpSwap, Raydium (4 kinds), Meteora (4), Orca, token transfers; no server-side filter (R, V) | no |
| pumpdev.io (`wss://pumpdev.io/ws`) | yes, small (R) | trades of listed coins (curve and PumpSwap, follows migration); anonymous 5 live subscriptions, free account 25; 1 connection an IP | no; not tested. Big enough for B's few open windows only |
| Public RPC `logsSubscribe` (mentions a program) | yes; not for production (R: solana.com) | every transaction naming the program, failed ones too, with logs | no |
| Public RPC `programSubscribe` on curves | yes | curve account states, no wallets | yes: the curve feed |
| Helius standard websockets | 2 credits per 0.1 MB uncompressed, all plans (R: Helius billing docs) | as the public RPC | the curve feed, ~0.15M credits a month (RPC_CUT_NOV08.md) |
| Helius `transactionSubscribe`; LaserStream gRPC | Developer plan and up; Business and up (R) | | no |

PumpPortal's rules: one websocket connection at a time; many connections can be timed out; bans last an hour (R).
PumpApi's rules: "One connection only. Open a single WebSocket per client and reuse it"; reconnect yourself; the
service is "as is", may change or end at any time (R: pumpapi.io/stream, /legal). Its terms say nothing against
automated use or keeping the data. pumpdev's terms forbid redistribution and allow "internal development and
production use" (R).

The public RPC's limits (R: solana.com): 100 requests per 10 s an IP, 40 per method, 40 connections, 100 MB per 30 s.

## 2. What was measured (V)

Script: `ff_probe.py`. Runs: a 60 s and a 75 s trial, then 10 min (`out/probe_20261121T2150.json`) and 4 min
(`out/probe_20261121T2158.json`). About 16 minutes of streams in all, one connection per stream.

### PumpApi's free stream

| | 10-min run | 4-min run |
|---|---|---|
| Messages a second | 628 | 680 |
| Down, compressed (permessage-deflate) | 277 KB/s, **23.9 GB a day** | 294 KB/s, **25.4 GB a day** |
| Down, uncompressed | 1.05 MB/s (91 GB a day) | 1.13 MB/s (97 GB a day) |
| pump.fun curve trades | 56.8 a second, **4.9M a day** | 56.8 a second |
| PumpSwap trades | 151 a second, 13.0M a day | 177 a second, 15.3M a day |
| Launches | 41k a day | 43k a day |
| Share of messages about pump.fun or PumpSwap | 34% | |
| Biggest share of bytes | token transfers (32%), PumpSwap buys (20%) | |
| Lag: arrival after its own time stamp | p10 64 ms, p50 69 ms, p90 84 ms, p99 0.2 s | p50 76 ms, p99 0.11 s |
| The public RPC's `confirmed` logs of the same transactions arrive | a median 3.1 s later (p90 8.4 s) | 4.6 s later (p90 7.9 s) |
| Drops (not forced) | 0 | 0 |
| Forced reconnect | back in 1.76 s (with a 1 s wait) | |
| Produced blocks with no message at all | | **0 of 988** (a block carries 96-137 messages, p10-p50) |
| CPU of the whole probe (both streams, JSON) | 6.9% of one core | 7.2% |

The slot is now ~0.21 s (4.67 slots a second; the old history's Aug 10 day had 2.37, late September ~3.7).

**Fields of a trade message** (share present, 34k curve and 91k PumpSwap trades):

| Field | Curve | PumpSwap | Notes |
|---|---|---|---|
| `signature`, `block` (the slot), `timestamp` (ms, the provider's stamp) | 100% | 100% | the slot orders the trades; the transaction index is not sent |
| `txSigner`, `breakdown` (each leg: action, trader, tokenAmount, quoteAmount), `tradersInvolved` | 100% | 100% | the wallet is `txSigner` and each leg's `trader` |
| `action` (buy/sell), `tokenAmount`, `quoteAmount` (SOL when `quoteMint` is SOL) | 100% | 100% | 9.5% of curve and 6.5% of pool trades are quoted in another token |
| `vTokensInBondingCurve`, `vQuoteInBondingCurve` (the curve after the trade) | 100% | - | what E120's "price after it" and the gap check need |
| `poolId`, `tokensInPool`, `quoteInPool` | 100% | 100% | |
| `mayhemMode`, `creatorFeeAddress`, `cashbackEnabled`, mint and freeze authorities, token extensions | yes | yes | the scanner's own checks, for free |
| `preBalances`, `postBalances`, `priorityFee`, `addressLookupTables` | 100% | 100% | |
| price and market-cap fields | yes | yes | never read here |

A transaction with several traders is one message: 0.3% of curve messages (up to 12 legs), 8.7% of pool messages.
No message came twice. Launches (`create`), migrations (`migrate`), fee claims and pool creations come on the same
stream.

### Completeness against the chain

For each coin: every successful transaction that touches its bonding curve in the same slots
(`getSignaturesForAddress` on the public RPC), against what each stream sent. Coins were picked by how often they
traded, nothing else. Missed transactions were fetched (`getTransaction`) to see if they were trades. About 200
public-RPC calls in all, paced at 2 a second.

| | Curve, 10-min run (9 coins, 2,678 slots) | Curve, 4-min run (9 coins, 988 slots) |
|---|---|---|
| Successful transactions on chain | 1,594 | 872 |
| ... that were not trades (touch the account only) | 10 | 1 |
| **PumpApi: trades missed** | **7 (0.44%)** | **5 (0.57%)** |
| Public-RPC logs: transactions missed | 237 (15%) | 203 (23%) |
| Missed by both (non-trades are never sent) | 12: the 10 non-trades and 2 trades | 1: the non-trade |

- So the two free streams together missed 2 of 2,455 trades.
- PumpApi's misses are single trades in busy blocks, not holes. The 5 checked in the 4-min run were each in a block
  where PumpApi sent 20+ other messages. 4 were version-1 transactions; 3 called pump.fun directly, 2 through
  another program. The public-RPC logs had all 5.
- The logs' misses are its drops: 11 in 10 minutes and 6 in 4 ("1002 invalid status code"). A drop also loses
  the node's backlog, which runs 3-8 s.

| PumpSwap pools (4 typical pools a run) | 10-min run | 4-min run |
|---|---|---|
| Successful transactions | 1,813 | 830 |
| PumpApi missed: trades / not trades | 2 / 4 | 0 / 0 |

One very busy pool a run had 1,633 and 92 transactions PumpApi didn't send. All 16 sampled were not trades: bots
reading the pool without trading.

### The public RPC's streams

| | pump.fun program | PumpSwap program (60 s) | 5 PumpSwap pools, one subscription each (B's design) |
|---|---|---|---|
| Notifications a second | 517-531 | 327 | 12 |
| Failed transactions | 84-88% | 21% | |
| Down (no compression offered) | 560-627 KB/s, **48-54 GB a day** | 985 KB/s, 85 GB a day | 43 KB/s |
| Trade events in the logs | yes: the TradeEvent in "Program data:" (27,997 of 27,997 decoded with a valid side and time) | yes: BuyEvent / SellEvent | yes |
| Drops | 11 in 10 min, 6 in 4 min | 0 in 60 s | 9 in 10 min |
| Trades missed | 15-23% | | 18-19% |

### PumpPortal's free launches

In the same 10 minutes PumpPortal's `subscribeNewToken` sent **50 launches; PumpApi sent 285** (47 in both). The
chain's CreateEvent rate agrees with PumpApi (~0.4-0.5 a second). So PumpPortal's free launch stream now carries
under a fifth of launches. The curve feed names the rest with a lookup each (`curve_feed.py`). Worth a look by the
lead; it doesn't change this study.

## 3. What each filter needs, and whether the stream gives it

Old-history volumes (`ff_oldrates.py`, `out/oldrates.json`, Aug 10 - Oct 6, counts only):
- trigger coins: 1,360 a day; their curve trades to 1 h after the trigger: **834k a day** (344k-1.13M);
- (wallet, coin) rows: **250k a day, 12.0M over 48 days**; wallets: 85k a day;
- graduated trigger coins: 702 a day, each with 1,568 pool swaps and 277 (seller, coin) rows in its first 330 s;
- E120: 6,026 looks on 19 discovery days (~317 a day), 1,083 curve trades a look.

| | A: the 7-day registry and the coin's whole tape | B: whole-window farmer facts | E120: each coin's tape |
|---|---|---|---|
| Window needed | each coin's creation to its trigger + 1 h, every coin that crosses 60%; the decision coin from its first trade | each graduate's pool, g..g+330 s, the agent's wallet left out | 15 min before the coin's first trade at 60% to first sight + 120 s: for most coins, from creation |
| The stream gives it? | yes, from creation, if the recorder was running | yes, every graduate (~700 a day), so the full record F0, not only Fa' | yes, with the reserves after each trade |
| Fields | wallet, side, SOL, tokens, slot: all there. "Who held what" = net curve tokens, as the research built it | seller wallet, SOL: there | second, SOL, side, the curve after it: there |
| Outcome facts it needs | graduation and when it was public: the migration events, or the curve feed's completion | graduation time and pool: the migration events | the market's triggers and graduations: the feed and the stream |
| Not from the stream | | the top-19 holders at the look (already read) | BOOST's own last 10/30 closed trades (still late, as before) |
| Effect of the 0.5% missed | noise in wallet counts across coins; repair optional | ~0.1% on pools; noise | 12 of 6,026 decisions flip (6 of 569 buys lost, 6 new) at 0.5%; 23 at 1%, 45 at 2% (`ff_drop_e120.py`). Exact with repair |
| Stored rows | all curve trades rolling 6 h (~1.2M rows); coins that cross 60%: ~834k a day, 7 days ~5.8M; registry 250k a day, 1.75M for 7 days | ~194k seller rows a day (~1.1M swaps a day pass the filter), 1.4M for 7 days | from the same curve table; nothing extra |
| Disk | ~0.5 GB written a day, ~0.8 GB held, + the registry ~250 MB | ~150 MB held | 0 extra |
| Credits | 0; repair 0 on the public RPC | 0 | 0 on the public RPC; ~0.10-0.13M a month if repairs ran on Helius (~1,700-2,200 missing trades a day x 2 calls) |
| Warm-up | 7 days of recording before the registry is whole | 7 days | none: a coin's tape is whole if the recorder ran since its creation |

For all three: **~24-25 GB a day down** (one connection serves all three) and ~5% of a core. SQLite takes ~57 inserts
a second (4.9M curve trades a day before pruning), well within its reach.

## 4. Gaps: how to see them and fill them

1. **The connection drops.** Watch the clock: the stream sends ~130 messages a block, so 2 s of silence is a drop.
   Note the last slot before and the first after. A reconnect took 1.8 s, so a drop costs ~110 curve trades
   market-wide. Fill it only for coins that later matter (they cross 60%, or graduate).
2. **Single trades it doesn't send (~0.5%).** The reserve chain: the last trade's reserve, moved by this trade's
   tokens, must equal this trade's reserve. A break marks the exact gap, between two known signatures.
   - Repair: one `getSignaturesForAddress` on the curve bounded by those two signatures, then one `getTransaction`
     each. Then decode the TradeEvent from its logs (the decoder is in `ff_probe.py`).
   - On the public RPC that is free. E120's coins (~320-450 a day, ~1,000 trades each) would miss ~1,700-2,200
     trades a day: ~3,400-4,400 calls, 0.05 a second. Helius would charge 1 credit a call.
   - Not yet validated live: `ff_probe.py` counts the breaks (`reserve_chain`, `reserve_chain_breaks` per coin), and
     `--selftest` checks the counter offline. The home run is its first live test.
3. **A cross-check the bot already pays for.** The curve feed has every curve's state each slot from ~25%. The
   stream's last reserve for a coin must match the feed's. A mismatch at the trigger means repair before the
   decision. This costs 0 credits.
4. **Bot restarts.** A restart loses the stream for ~1 minute, and coins already alive lose their early tape. Run the
   recorder as its own process, so a bot update doesn't restart it. A coin with a hole too big to repair by calls is
   marked "tape incomplete": skip it, or read it once by Helius (~10 credits per 100 trades), as today.
5. **A whole-day outage, or the provider gone.** Fall back to the public-RPC logs (free, 15-23% lossy, needs the
   repair path on every coin), or the $49 Helius plan, as costed before. A and B's records then degrade for up to
   7 days.

## 5. The build it would take (not done here; the bot is unchanged)

| Step | Files | Days |
|---|---|---|
| The stream client: one connection, compression, reconnect 1 s to 60 s, the silence clock, hole records. A cheap pre-filter (skip messages without `"pool":"pump`) before parsing | `memebot/data/trade_stream.py` | 1 |
| The store: its own SQLite file (WAL), batched writes each second. Tables: curve trades (6 h rolling, kept to trigger + 1 h for 60% coins), graduates' pool sellers, the 7-day registry, holes, repairs. Hourly pruning | `memebot/data/trade_store.py` | 1 |
| Gap repair: the reserve chain, the feed cross-check, the public-RPC fill with a daily cap, Helius as a small fallback | `memebot/data/trade_repair.py` | 1 |
| A separate recorder process, so updates don't restart it; a counts-only doctor line (up share, messages a second, holes, breaks, repairs, GB today); a switch, off by default | `memebot/supervisor.py`, `memebot/cli.py`, `memebot/config.py` | 0.5 |
| Feature adapters, recording-only, each with a parity check on a replayed old-history day: E120 (`early_model.tape_features`), A (`x_`/`w_`, r2-nevergrad's code), B (F0) | `memebot/strategy/early_model.py`, a new A/B feature module, tests | 2-3 (A's parity is the risk) |

Total ~5-7 working days. A cheaper first step: build only the first three rows and record for 7 days. That measures
up share, bandwidth on the home line and the real miss rate before any feature work.

## 6. Risks

- **The provider.** PumpApi is small and little known (a few hobby projects on GitHub use the stream). It gives
  the stream away to sell its trading API (0.25% a trade). It may start charging, add a key, filter, or close, at any
  time and with no notice (its terms say so). Build the store so the source can be swapped.
- **Terms.** Nothing forbids automated use or keeping the data for our own use. Use exactly one connection: the
  home run of `ff_probe.py` must not overlap a recorder. Don't share the data.
- **Blocking.** One connection per client; a residential IP or a region could be refused. Untested from home.
- **Bandwidth.** ~0.75 TB a month down at a Saturday-evening load; busy weekdays may be more. Some home plans cap
  at ~1-1.2 TB. This is the main cost. The public-RPC alternative is about twice the bytes for pump.fun alone, and
  ~5x with PumpSwap.
- **Silent misses may grow.** 4 of the 5 misses checked were version-1 transactions (a newer format the bot's own
  readers only recently accepted). If those become common, the miss rate rises. The doctor line should show the
  break rate.
- **Data trust.** It is a third party's parse. The signatures are on chain, and the reserve chain plus the feed's own
  states check every curve trade the bot uses.
- **Short measurement.** 16 minutes, one evening, through the cloud's proxy. The home connection is direct, so its
  lag and throughput may differ.
- **Blinding.** The live registry holds coin outcomes (graduated or not, and when). Only the bot's features may read
  it. Research reads it only through a registered read, and the doctor line shows counts only.

## 7. Files

- `ff_probe.py`: the streams probe (also the home-PC check; no keys; prints and writes counts only).
  - Home PC, 10 minutes, at the PC: `.venv\Scripts\python research\quant\round3\free-feed\ff_probe.py --secs 600
    --check 10 --no-amm-logs`
  - Options: `--pumpportal`, `--pool-subs N`, `--reconnect-at S`, `--no-logs`, `--selftest`.
- `ff_oldrates.py`: the old history's rows a day (counts only).
- `ff_drop_e120.py`: E120's decisions on a lossy tape (old history; flips and counts only).
- `out/`: the two probe runs, the old-history counts, the drop study.
