# Mayhem mode's agent: a flow we can trade? (Nov 8)

## In plain English

1. **No.** pump.fun's Mayhem agent is real and predictable in *shape* (it starts seconds after launch, trades for 24 h,
   burns what is left), but every trade it makes is tiny: **0.023 SOL a trade (median), 0.08 SOL at the 90th
   percentile, 0.27 SOL at most** in 97 trades read from the chain. Its price impact is **0.3% a trade (median)**,
   against our 3-5% round-trip cost. Nothing to front-run, nothing to follow.
2. Its direction is random by design (47 buys, 50 sells in the sample) and it trades on coins that are already
   drained: 95% of its trades were on curves holding **under 0.5 SOL of real SOL** (median 0.12 SOL). You could not
   sell there even if you wanted to.
3. The one big predictable Mayhem event, the collapse right after graduation (median **0.12x** the graduation price
   after 1 minute, 0.075x at 5 minutes, 134 pre-Oct-17 Mayhem graduates), is *not* the agent: on the coin checked
   one wallet sold 45% of the supply 2 seconds after the migration. Buying that dump loses (medians -3% to -74% in
   every cell tested).
4. The 24 h burn (the agent burns what it has left, ~45% of the supply, at launch + 23.9-25.4 h) touches tokens that
   were never in the pool, so the price does not move; only 3 of 134 graduates even traded then. See section 5.
5. **What to do: keep `skip_mayhem` on and spend no more time on Mayhem.** Verdict: NO (mechanism, verified on-chain).

## 1. What Mayhem mode is (VERIFIED from pump.fun's public docs repo and the chain)

- A creator opts in at `create_v2` (`is_mayhem_mode`). The Mayhem program `MAyhSmzXzV1pTf7LsNkrNwkWKTo4ougAJ1PPg47MD4e`
  gets a `mayhem_state` PDA per coin and the extra 1B tokens land in the token account of its `sol-vault` PDA
  `BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s` (the address third-party guides call "the agent wallet"; it holds the
  tokens and pays the SOL). Mayhem coins pay their protocol fee to 8 *reserved* fee recipients, not the normal ones.
- **The signer** of every agent trade is `Gygj9QQby4j2jryqyqBHvLP7ctv2SaANgh4sCb69BUpA` ("BUpA"; 1,000 of 1,000 of
  its latest transactions, 100 of 100 decoded). It calls the program's `Buy`/`Sell` (which CPI into pump's `buy`/`sell`
  on the curve), `BuyPumpSwap`/`SellPumpSwap` after graduation, and `BurnTokens` at the end. Priority fee 25,000-27,000
  lamports a transaction. Across all coins it signs **~13 transactions a second** (1,000 in 78 s on Nov 8 05:14 UTC).
- The docs (pump.fun/docs/mayhem-mode is Cloudflare-blocked here; REPORTED through Cryptonomist, Cryptopolitan,
  Blofin and Axiom's guides): a "random walk of buys and sells with equal probability", hard caps on the SOL it may
  buy, the total it may sell and the trades per period (values not published), no protocol fees paid by the agent,
  funded from pump.fun's balance sheet, profits to an insurance fund, unsold tokens burned after 24 h. The program's
  `global-params` account holds 24 h (86,400 s) windows and SOL-denominated caps (20 SOL and 50,000 SOL fields read;
  which cap is which is not public). Mayhem coins can't be a quote mint, can't be multi-hop routed and get no
  synthetic migration. **Mayhem coins get no BOOST** (research/BOOST_MONITOR_OCT26.md: 0 of 48 funded).

## 2. What the agent does, read from the chain (mechanism, Nov 8 and Oct 16-17)

Sample: the signer's latest 1,000 transactions (Nov 8 05:13-05:15 UTC), 100 of them spaced out and decoded through
pump's `TradeEvent` log (research/mayhem_agent_study.py), 29 coins; plus the full `mayhem_state` history of three
coins launched Nov 8 and of 134 Mayhem coins that graduated Oct 2-16 (section 4).

| What | Measured | Note |
|---|---|---|
| SOL a trade | median **0.023**, quartiles 0.007 / 0.047, p90 0.080, max 0.273 (n 97) | buys 0.023, sells 0.020 |
| Direction | 47 buys, 50 sells; net +0.41 SOL over the sample | random, as the docs say |
| Impact of one trade | median **0.32%**, p90 1.8%; 6 of 97 over 3%, 1 over 5% (a 1 SOL curve) | our round trip: 3-5% |
| The curve at the trade | virtual SOL quartiles 1.0 / 7.1 / 17 / 30 / 41 | 73 of 97 under a fresh curve's 30 |
| Real SOL in the curve | median 0.12 SOL, max 0.76, 95% under 0.5 SOL | nobody could sell 0.05 SOL there |
| Vault stock | 785M-1,160M tokens a coin through the sample (of its 1B) | it never sells its stock down |
| First trade after launch | median 1 s, p90 5 s (134 Oct coins); 2-130 s on four Nov 8 coins | |
| Trades a coin | median 319 (p10-p90 189-549) over the 24 h; ~294 of them in the first hour, ~1 s apart, in bursts | |
| After graduation | keeps trading on PumpSwap, same sizes (0.02-0.03 SOL); 86% of graduates, median 32 | not the dump |
| The burn | `BurnTokens` of everything left (909M of 1B on the Oct 16 coin) at launch + 24.56 h (23.9-25.4) | see 5 |
| Failures | 3 of 100 transactions fail (program errors 6020/6022: caps or curve limits) | |

Mayhem curves are standard curves (initial virtual SOL 30.0 on 10 of 10 read) that the agent's net selling empties:
on Nov 8, 10 of 10 Mayhem curves the agent was trading held 0.000-0.016 SOL of real SOL with virtual SOL 0.15-42
(0.5%-140% of a fresh curve's price). The `mayhem_state` account tracks the curve's token outflow and a running SOL
total; its 24 h window (start, end) is exactly 86,400 s.

## 3. Front-run or follow it? (the answer from the numbers above)

- **Front-running** needs a trade big enough to move the price more than the round trip costs. The agent's median
  trade moves it 0.3%; even its 90th-percentile trade moves it 1.8%. Cost 3-5%. The arithmetic ends it.
- **Following** needs a direction. Buys and sells are equiprobable by design and in the sample (47/50); the agent
  buys more often when a curve is above its launch price and sells more often below it (20/4 vs 27/46 in the sample),
  which is the direction of the human flow, not information about it.
- **Liquidity**: 95% of its trades are on curves with under 0.5 SOL of real SOL. A 0.05 SOL stake could not be sold.
- Latency is irrelevant here (1-3 s would be fine for a 1 s rhythm); size and direction are what fail.

## 4. The graduation collapse (price data: coins graduated before Oct 17 only)

134 SOL-quoted Mayhem graduates from the Oct 2-16 migration sample (research/day_after_study.py's cache, A2 group),
GeckoTerminal 1-minute candles, price as a multiple of the pool's opening price:

| after graduation | 1 min | 2 min | 5 min | 10 min | 30 min | 1 h | 6 h | 23 h |
|---|---|---|---|---|---|---|---|---|
| median x | 0.121 | 0.094 | 0.075 | 0.062 | 0.043 | 0.033 | 0.020 | 0.016 |
| share at 1x+ | 20% | 16% | 12% | 10% | 5% | 4% | 2% | 2% |

First candle: low/open median 0.21, close/open 0.43. No trade after 1 h: 9%; after 6 h: 26%; after 23 h: 91%.

**Who dumps:** not the agent. On the Oct 3 graduate 9ajrmeRN (119 pool transactions in all) the first 18 successful
pool transactions after the migration were sniper buys of 0.03-1.5M tokens at +1-2 s, then at **+2 s one wallet
(Gcnrzd1s...) sold 896.5M tokens, 45% of the 2B supply**, in one transaction; the agent's vault was in none of them
(and on the Oct 16 coin FF9L its first post-graduation trade came 6 min later, a buy). The dump is the holder who
bought the curve up to graduation and knows no BOOST is coming.

**Buy the dump?** Entry at the close 2 / 5 / 10 / 30 min after graduation on coins trading then, hold 5 min to 6 h,
3.5% round trip, coin bootstraps (16 cells): medians -3% to -74%, 2-27% of trades positive; means are positive only
where one or two coins went 10x+ (e.g. +2 min hold 30 min: mean +902% [-46%, +2,662%], median -48%). No cell has an
interval above zero. NO, as research/BEYOND_BOOST.md found on Oct 4-5 (0.36x at 5 min then).

## 5. The 24 h burn as an event (price data before Oct 17 only)

The agent's full `mayhem_state` history on the 134 pre-Oct-17 Mayhem graduates (132 complete, 2 truncated at 1,000
signatures) says how the agent spends its 24 hours:

| per coin | median | p10 - p90 |
|---|---|---|
| agent trades from launch to the burn | 319 | 189 - 549 |
| first trade after launch | 1 s | up to 5 s |
| trades in the first hour | 294 | (most of the day's trading, ~1 s apart, in bursts) |
| graduation after launch | 8 min | 2 min - 43 h |
| trades after graduation (on PumpSwap) | 32 | 86% of coins have some |
| the burn (last transaction) at launch + | 24.56 h | 23.9 - 25.4 h |

So the burn is predictable to within about an hour, not to the minute, and it removes tokens that were never in
the pool: the pool price does not move mechanically, only the market cap that screens display. Could it still move
the price? On this data it can't be measured: the candles cover graduation to graduation + 24 h, most Mayhem
graduates graduate minutes after launch (median 8 min), so the burn lies past the candle window or on a dead coin.
**Only 3 of 134 coins traded in the 30 minutes before their burn**, and their price did not move in the 5 min, 30
min or 2 h after it (0.0%, 0.0%, 0.0%). Not a trade; not worth a forward test (there would be ~1 live coin a week).

Also checked: the agent's activity before graduation says nothing useful about the collapse after it (thirds by
agent trades: median 0.037x / 0.082x / 0.091x at 5 min; 14% / 16% / 17% still at 0.5x+). All Mayhem graduates
collapse, whatever the agent did.

## 6. What this changes for the bot

Nothing. `strategies.boost.skip_mayhem` stays on (Mayhem coins get no BOOST and collapse at graduation). The Mayhem
share of graduations (44-56% on Oct 25-26, research/BOOST_MONITOR_OCT26.md) only means fewer coins for us; the
buyback monitor already reads the pool's Mayhem flag. No forward test is proposed: there is no positive trade to
freeze.

## 7. Files, method, limits

- `research/mayhem_agent_study.py`: the decoders (pump `TradeEvent`, the curve's Mayhem fields, `mayhem_state`,
  one agent transaction, a coin's activity profile) and two read-only commands (`--sample N`, `--coin MINT`) at
  0.3 RPC requests a second. `tests/test_mayhem_agent_study.py`: 7 tests on synthetic data, no network.
- Chain reads: ~500 public-RPC requests in all at 0.3 a second (signature lists for 134 + 8 accounts, 131
  transactions, 25 accounts). No Helius, no pump.fun web API, no GeckoTerminal calls (the candles were the Oct 26
  cache of research/day_after_study.py).
- Limits: 100 decoded trades from one 78-second window (the agent trades ~40 coins at once, so the sample is many
  coins but one moment); the caps' values are not public; the Mayhem program has no on-chain IDL; the 24 h burn
  test has few coins because 91% of Mayhem graduates stop trading within 23 h.
- Blinding: Mayhem coins are never the BOOST rule's coins and the rule's outcomes were not read. Price data only for
  coins graduated Oct 2-16; everything after Oct 17 is mechanism (sizes, counts, timings, reserves). No exposure.
