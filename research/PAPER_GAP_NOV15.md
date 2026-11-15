# Why can the paper wallet fall while the shadow book looked good? (Nov 15, 2026)

## In plain English

The bot keeps two sets of books. The SHADOW book replays every coin afterwards from price history, as if the bot
bought one fixed-size ticket of each. The PAPER wallet is the pretend account: real-time decisions, 2 slots, real
sizes, a profit vault. This audit read both code paths line by line, without opening any result after Oct 16.

1. The number you watch is not the result. "Equity" leaves out the profit vault, and the vault only ever takes: half
   of every win is queued, losses are never netted off, and the queue is paid out whenever the wallet is above its
   start. Replayed on the bot's own already-read buys (Sept 25 - Oct 16, a winning stretch): a 10 SOL wallet at 5%
   stakes ends at 9.2 SOL "equity" with 9.0 SOL in the vault. The equity line fell 8% while the account made 82%.
   The true figure is equity + vault - money put in (8.09 + 1.53 = 9.6 SOL on the figures already logged Nov 13).
2. On the same coin, paper is NOT treated worse than the shadow book. Paper pays about 4 points of costs a round
   trip, the book charges 6. A scripted coin run through both paths comes out ~2 points better in paper every time.
   So the code does not explain a paper loss on coins the book won on.
3. One real bug found and fixed (paper only): if a coin's new pool appeared more than ~50 seconds after it
   graduated, the bot stopped looking for it for good, every sale failed, and 30 minutes later the coin was booked
   as a 100% loss, even a winner. Pools normally appear in about a second (10 of 10 coins checked), so this should
   be rare, but each hit cost a full stake. Fixed with a test; the certification fingerprint is unchanged (1eef0f8e).
4. Three things make the wallet differ from the book without being bugs: 2 slots take only ~75% of the coins the rule
   passes (on the old data, with no worse average); about 1 paper buy in 4 has no shadow twin at all; and since
   Oct 30 the shadow book scores from 1-minute candles, which flatters its 30-second sale by ~2 points a graduate.
5. Size of luck: one coin swings a stake by about +-59%. At 5% stakes a month of 400 trades moves the account by
   +-60% on luck alone; even with a true edge of +3% a buy, one month in ten ends 20% down. A month of paper cannot
   tell a broken bot from an unlucky one. The certification and the registered tests are what decide.

What to do next (owner's decisions, nothing changes until a yes):

1. Read "equity + vault" from now on. Proposed: show that total first in the status line.
2. Proposed: the vault banks half of NEW HIGHS only (profit beyond the account's best total so far), so losses
   count before anything is banked.
3. Proposed: paper does not write a coin off at zero just because the price feed was down.
4. Check your stake: the BUY message shows it ("PAPER BUY X [boost] 0.12 SOL"). Tell Claude the number.

## 1. Ranked findings

Sizes are from the already-read history F (research/shadow_oct16.csv, Sept 25 - Oct 16: 430 paper buys, 331 with a
shadow result, mean +5.7% a buy, median +2.7%, standard deviation 59%, 55% wins, at the book's costs) or from a
synthetic replay (made-up prices through the real code: section 4). "Points" are % of one stake.

### 1. The shown equity leaves the vault out, and the vault is a one-way ratchet (display, not a loss)

- Mechanism: half of each winning close is queued (`on_close`), a loss never reduces the queue, and the queue is
  swept to the vault whenever equity is above the start. Wins made while under water queue too, so after a dip
  everything above the start is banked until the queue is empty: the equity line cannot stay above its start.
- Where: portfolio/vault.py:43-64; engine.py:3039-3040 and 3092-3125; the status line, engine.py:4264-4274.
- Size: F's 331 buys in order, 10 SOL, 5% stakes, through the real vault class: equity 9.17, vault 9.03, another
  8.0 SOL queued; the highest equity ever shown 10.2, the lowest 7.0. At flat 0.12 SOL stakes: equity 9.83, vault
  2.42. The total is right in both; only the split misleads. In a resampled month with F's full edge the shown
  equity still ends down 9% (median) at 5% stakes. On the figures logged Nov 13, 1.53 SOL of the wallet's fall from
  its peak is money moved to the vault, not lost. (A shown peak of 12-13 SOL means the start the vault measures from
  is near that level, or the stakes are large: not checked here.)
- Fix (proposed, owner's call; not in the fingerprint): show equity + vault first; bank half of new highs only
  (the same replay: equity 14.3, vault 5.6, total 20.0). Queuing wins only while the wallet is above its start does
  not help (equity 9.4, vault 8.9): above the start half of each win still leaves and every loss stays.

### 2. Luck at this stake size

- Mechanism: the book reports an average per ticket; the wallet is a few hundred tickets of 59% standard deviation.
  Size = risk_per_trade_pct / sizing_stop_pct of equity: 5% on defaults, 6.7% on the `init --bankroll` profile,
  capped by max_position_sol.
- Where: risk/manager.py:218-256; engine.py:1030-1038; profiles.py:24-28.
- Size: a month of 400 trades at 5% stakes moves the account +-60%. Chance the account (equity + vault) ends 20%
  or more down: 1% at F's +5.7% edge, 10% at +3%, 38% at 0%. At flat 0.12 SOL on 10 SOL: 0%, under 1%, 7%.
- Fix: none in the code. Smaller stakes make a month readable (0.12 SOL on 10 SOL: +-14%).

### 3. A stake sized as a share of the wallet grows it slower than the book's average says

- Mechanism: the big losers cost more of a shrinking wallet than the winners add back (compounding).
- Where: risk/manager.py:233-236.
- Size: on F, 0.9 points a buy at 5% stakes, 1.2 at 6.7%, 0.2 at 1.2%.
- Fix: a fixed stake (already the plan for live: 0.05 SOL).

### 4. Since Oct 30 the shadow book scores from 1-minute candles only

- Mechanism: pump.fun's 1-second data is refused, so the hybrid's g+30 sale is read between a minute's open and its
  close, up to ~30 s ahead. Paper decides on the price it has at g+30.
- Where: strategy/boost.py:718-730 (hybrid_on_candles), 2304-2323, 2902-2957.
- Size: the code's own measurement on 364 graduates (boost.py:2905): +2.2 points a graduate too rosy, ~+1.9 a buy;
  GeckoTerminal candles another +0.7 (config.py:327). It cancels paper's cost advantage (finding 6).
- Fix (proposed): 1-second prices from the chain for g+20..g+40 of each buy; the tape reader already reads it.

### 5. Two slots

- Mechanism: a never-graduate holds its slot for 2 hours (no dead-coin exit: dead_coin_pct is 0).
- Where: config.py:362, 580, 614-631; risk/manager.py:210-216; engine.py:1941-1950.
- Size: on F outside the skipped hours, 2 slots take 400 of 532 passing coins (75%): +29.6 stakes against +42.6
  with no limit. The per-buy mean is the same within noise (+7.4% taken, +9.8% missed). The 14% of buys that never
  graduate hold 67% of the slot time.
- Fix: the registered slots test (#344) reads Nov 20.

### 6. Costs: paper charges LESS than the book

- Mechanism: paper pays the 1.25% fee, its impact and 0.2-0.8% random slippage a side; the book pays 1.25% plus a
  2% (buy) or 1% (sale) padding.
- Where: execution/paper.py:65-68, 138-140, 169-264; strategy/boost.py:409-422.
- Size: a round trip costs paper 4.1 / 4.0 / 4.0 / 4.8 points at 0.04 / 0.07 / 0.12 / 0.5 SOL; the book 6.0 at any
  size (it prices 0.07 SOL). Above ~1 SOL paper costs more than the book.
- Fix: none. Above 0.25 SOL paper's curve impact (size / 60) is ~1.8x the real one.

### 7. BUG, fixed: a pool that showed up late was never looked up again

- Mechanism: a pool whose accounts read empty 6 times (~50 s after the curve completed) was dropped for good. With
  no pool price the hybrid never judged the coin, every paper sale failed ("no pool price"), and after 30 minutes
  and 12 failures the position was written off at zero.
- Where: data/pool_price.py:234-242; engine.py:1646-1652, 3007-3011; portfolio/portfolio.py:139-146.
- Size: synthetic: a coin worth +168% booked -100% when its pool appeared 55 s or more late. How often is unknown:
  on the 10 already-read coins probed on-chain the migration landed 0-4 slots (~1 s) after the curve's last trade.
  That shows the usual case, not the tail: 0 of 10 over 50 s cannot rule out even 1 in 10. The journal can count it
  without reading results (closed BOOST positions whose exit reason starts "unsellable"). Each hit costs one stake
  plus the missed gain.
- Fix: done. After the first 6 tries the pool is looked up every 30 s for as long as the coin is held.

### 8. About 1 paper buy in 4 has no shadow twin

- Mechanism: the book enters only after a full minute closes at 85%+ before graduation. A coin paper bought that
  graduated within a minute or two reads "never reached the entry level" in the book.
- Where: strategy/boost.py:775-786 against engine.py:1917-1929; the report line, boost.py:3439-3459.
- Size: F: 99 of 430 paper buys, 88 of them graduated. The same share graduates (89% against 87%), so no known
  direction, but the "paper vs shadow" line and the certification never see them.
- Fix (proposed): a twin entered at the bot's own recorded decision time and fill for those coins.

### 9. The graduation clock can no longer be corrected

- Mechanism: `_find_pool` moves the sale clock back to the pool's birth time from pump.fun's API, refused since
  Oct 30. A graduation noticed late (a restart, a sleep, an RPC outage) keeps the late clock.
- Where: engine.py:671-687, 712-737.
- Size: synthetic: no cost up to ~20 s late (the agent-timed sale still finds a buy). At 30 s or more the 306 s
  deadline sale lands after the buyback's last buy and a kept coin loses most of its gain. Only after downtime at
  the moment of graduation.
- Fix (proposed): read the migration's block time from the chain (data/chain_candles.py graduated_at does it).

### 10. Paper writes a position off at zero when it can't read a price

- Mechanism: a paper sale "fails" whenever the price can't be read (an RPC outage with the internet up); after 12
  failed sales over 30 minutes the position closes at zero. Live would simply have sold.
- Where: engine.py:2937-2968, 3007-3011; execution/paper.py:221-224, 241-245.
- Size: at most the 2 held coins per outage, each -100% in place of its real result.
- Fix (proposed): paper keeps such a position, or books its last price, and says so.

### 11. The shadow book assumes a bot that is always on and never late

- Mechanism: paper carries every restart, sleep and stall. Positions held through one are marked `asleep_s` and
  left out of the report, but they stay in the wallet.
- Where: engine.py:449-456, 3695-3700.
- Size: not measurable without results; at most 2 coins per event.
- Fix: none; the uptime ledger already counts it.

### 12. Failed orders

- Mechanism: 4% of paper buys fail (the coin is dropped, not retried); 4% of sales fail (2% when urgent) and are
  tried again 10 s later.
- Where: execution/paper.py:187-188, 238-240; engine.py:110, 2866-2870.
- Size: synthetic, 200 seeds: 3% of buys missed at random, no change in the average. F: 15 "order failed", whose
  twins averaged +3.1%.
- Fix: none.

### 13. `sell_when_boost_done` is inactive

- Mechanism: selling at once when pump.fun says the buyback is finished or not coming reads pump.fun's API, refused
  since Oct 30. The book never had this exit.
- Where: portfolio/exits.py:149-154; engine.py:2339-2369.
- Size: none today. Before Oct 30 it could sell a kept coin at 60 s on a "NONE" answer.
- Fix: none.

## 2. The two paths, side by side

### Entry

- When. Paper: the scan (every 5 s) first sees 85%+, and a look 15 s later (then every 60 s) must find 85-97% on
  the list and on a fresh on-chain read (engine.py:1917-1929, 2093-2105). Book: the open of the candle after the
  first 1-minute candle that closes at 85%+ and ends before graduation (boost.py:775-790), with no upper limit: it
  can buy at 99%.
- Price. Paper: the curve's on-chain price 0.9 s after the decision, plus impact (size / 60 %) and 0.2-0.8%
  slippage (paper.py:169-216). Book: that candle's open, less 3.4% (fee 1.25, padding 2, impact 0.12).
- Refusals. Paper: the 4% lottery, a price that ran 8%+ in 0.9 s, a curve that completed before the fill, slots,
  a size under the floor. Book: none, every trigger that reaches the level is a trade.
- Size. Paper: a share of the wallet (5% default), floor min_position_sol (0.04 on a 0.8 SOL `init`), cap
  max_position_sol. Book: one ticket, costs computed at 0.07 SOL.
- Seen: both buy at ~87% on a steady synthetic climb; on a fast climb the book buys later and higher (95%+) or not
  at all. On F paper's fills averaged 89.6% of the graduation price, and the price 5 s later was 0.35% lower on
  average (median 0).

### Exits

- Hybrid at g+30. Paper: the first on-chain pool price from g+30 (to g+60, else the coin is kept), sold 0.9 s later
  (exits.py:157-180). Book: the price known at g+30 on a 1-second path, sold 2 s later (boost.py:662-681); without
  a path, inside a 1-minute candle (718-730).
- The sale. Paper: from 294 s, right after the buyback agent's next buy (a supply burn between two pool reads), at
  306 s at the latest (exits.py:181-199, engine.py:2680-2691). Book: the price at g+300 (+2 s on a path).
- Never graduates. Paper: held 2 h from the buy, sold on the curve (exits.py:236-241). Book: the same rule on
  candles (boost.py:491-495).
- A failed sale. Paper: tried again 10 s later, the fee paid. Book: none.
- Clock. Paper: when the bot noticed the completed curve (within 2 s; 10 s at worst for a quiet coin). Book: the
  migration's time from the data source.
- Price feed. Paper: the curve from the node's pushed writes with a chain read every 10 s at least; the pool every
  2 s, every 10 s between g+60 and g+284 where no exit reads a price (engine.py:2765-2785). Book: history.
- Checked and equal: the time stop, the 300 s window against the agent's last buy (~322-328 s), the quiet reads
  (the same pass decides each exit), the hybrid's 1.1x line, the agent-timed sale.

### Costs (each counted once, on its own side)

- Buy. Paper: 1.25% of the stake, impact size / 60 %, slippage 0.16-0.8%, network 0.000105 SOL, account
  0.00001 SOL. Book: 1.25 + 2.0 + 0.12 = 3.37%.
- Sale. Paper: 1.25% of the proceeds, impact size / (pool SOL + size), slippage 0.16-0.8%, network 0.000105 SOL.
  Book: 1.25 + 1.0 + 0.08 = 2.33%.
- Both. Paper: a failed order pays its network fee. Book: fixed 0.31% at 0.07 SOL.
- No fee is counted twice: the buy's fee reduces the tokens bought, the sale's the SOL received, `fees_sol` is a
  record only, and the profit is SOL received minus SOL paid (models.py:283-287). The SOL/USD rate cancels out.

### Portfolio

- Slots: finding 5. A coin that passed its look with both slots taken waits and is bought when one frees, if it
  still reads 85-97% (F: 22 such buys; their twins averaged +41%, so no sign of harm).
- Vault: finding 1. Sweeps use the SOL price of the moment; nothing is lost in the books, only moved.
- Top-ups: the start resets to the topped-up cash (engine.py:3840-3857); the queue is kept.
- Regime sizing: off for BOOST (config.py:367).

## 3. What changed in the worktree

- memebot/data/pool_price.py: `NULL_SLOW_RETRY_S` (30 s). An empty pool lookup is repeated after the first 6 tries.
- research/paper_gap_study.py: every F number above (twins, vault, luck, sizing, slots); it refuses rows from Oct 17.
- tests/test_exit_speed.py: the give-up test now expects the slow lookups and a pool found late.
- tests/test_paper_gap_nov15.py (6 tests): the same scripted coin through the paper path and the shadow replay
  (paper is 0.5-4% of the position better, never worse); a pool that appears 30 / 90 / 200 s late is priced and sold.
  The 90 s and 200 s cases fail on the old code.
- Fingerprint: `policy_fingerprint(Config(), boost.FILL_MODEL)` = 1eef0f8e, unchanged.

## 4. Method and limits

- F only, plus synthetic prices. No journal, export or result after Oct 16 was opened. The on-chain probe read
  timings only (slots between a curve's last trade and its migration) on already-read coins; the shared public node
  was slow, so 10 coins is all it gave (2 more could not be read).
- F has no paper results, so the per-coin gap between paper and its twins could not be measured, only bounded from
  the code and the synthetic replay.
- The synthetic replay drives Engine, PaperExecutor and the exits on a scripted coin (scan every 5 s, exits every
  2 s, 0.9 s latency) and replay_variant plus the hybrid scorers on the same prices. Its prices are invented: it
  shows the difference between the two code paths, not what coins do.

| Scripted coin (0.07 SOL) | Paper | Book, 1-second path | Book, 1-minute candles |
|---|---|---|---|
| Slides, sold by the hybrid at g+30 | +7.5% | +5.1% | +6.6% |
| Runs to 2.5x, sold at the 300 s sale | +162.9% | +158.5% | +158.5% |
| Never graduates, 2 h time stop | -83.5% | -84.0% | -84.0% |

- The stake on the home PC is unknown here. If it came from `init --bankroll 0.8` and was never changed, trades are
  capped at 0.12 SOL (profiles.py:24-28); on defaults they are 5% of the wallet. The luck figures differ about 5x
  between the two, which is why the stake matters (next step 4).
- The vault and luck numbers resample F's 331 scored buys; a different month has a different spread.
