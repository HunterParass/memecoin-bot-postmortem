# Pool holes in the old data (round 3, Nov 21 2026)

The question came from the buy/sell round's red team (round2/x-audit/AUDIT.md, finding C2). Of 2,345 graduates the
rule held into graduation, 90 had no pool swap until after g+30 s, 12 had none before g+300 s, and 130 had a gap of
30 s or more in g..g+330 s. Are those swaps missing, or were the pools quiet? And how much do they move our numbers?

All 48 days, Aug 10 - Oct 6, `QLAB_HOLDOUT_FROM=2099-12-31`. Nothing dated Oct 7 or later was read (see Blinding).

## The answer

1. **Most "holes" are a clock problem, not missing swaps.** The old data's pool swaps are stamped with the
   collector's own receive time, not the block's. The median stamp is 1.25 s late, but in a backlog it runs tens
   of seconds to 13 minutes late. Put each swap at its block's time and the counts drop:

   | | receive stamps (as every study so far) | block times |
   |---|---|---|
   | no pool swap until after g+30 | 90 | **10** |
   | none before g+300 | 12 | **0** |
   | a 30 s+ gap in g..g+330 | 130 | **66** |

2. **Of the 66 real gaps, 58 are missing data and 8 are quiet pools.**
   - 52 fall where the whole swap feed went dark: no coin in the files has a swap then. These are collector
     outages. The public RPC checked 21 of them. **All 21 had real swaps the data lacks: about 4,600 swaps of
     0.001 SOL or more and about 1,600 SOL, roughly 220 swaps and 77 SOL a hole.**
   - 6 more are cut off: the files keep 15 minutes on the receive clock, so a coin stamped 10+ minutes late loses
     the rest of its window. The swaps exist in the source.
   - 8 are quiet pools while the feed was alive. The RPC checked all 8: 7 had no swap at all (4 had no pool yet),
     and 1 had 3 small swaps (1.7 SOL).
3. **The effect on the numbers is small.** On block times, today's hybrid makes **-2.90% a buy** against -2.97%
   on the receive stamps: **+0.05 (90% -0.48 to +0.64)** on the same buys. Without the top 1%: -7.24% against
   -7.15%. The right tail is real and slightly fatter (the top 1% average +432% against +414%). Paired gains
   don't move: filter A's lift +4.92 becomes +5.15, and dead_coin +0.183 becomes +0.182.
4. **But one buy in five moves 5+ points between the clocks.** The g+30 call flips on 180 buys. And the median
   buy drops from +1.43% to +0.78%: on the receive stamps every fill landed ~1.2 s earlier on the chain's clock
   than its stated 2 s, and the coins sold at g+30 are falling then.
5. **The fix is built**: qlab can put the swaps on the chain's clock and flag a coin whose pool data has a hole,
   telling an outage from a quiet pool. exitsim can load either clock and no longer prices a fill from a swap
   that comes long after it. Every default is unchanged except that last bug fix (C1).

## 1. Missing data or real quiet?

### The clock

The swap topic of Slinky21's dataset calls its time column `block_time`, but it is the collector's receive clock:
fractional seconds, and late. The proof is three-way:
- the curve trades carry pump.fun's own event time (whole seconds, the chain's clock, as `g` does). Their slots
  give each slot a block time. That matches the public RPC's `getBlockTime` to the second on the slots checked.
- On Oct 5 - 6, streppy/solana-pump-open has PumpSwap's own events with the real block time. Matched swap by swap
  (slot and transaction index), the old stamps run **+1.25 s late at the median, +8.4 s at the 95th percentile and
  +52 s at the 99th** (242,798 swaps). The slot-map estimate on the same coins gives the same median.
- The same swap can come twice in the files, once a minute later. qlab and exitsim keep the earliest copy, so
  these are harmless.

How late, over the 48 days (the swaps of every held graduate in g..g+330):
- 404 of 2,345 held graduates (17%) have a swap stamped 10+ s late; 183 have one 30+ s late; 17 have one 300+ s
  late (up to ~13 min, on Aug 26 and Oct 1).
- The lag clusters by day. The share of swaps 10+ s late is under 3.5% on most days before Sep 14 (not Aug 26:
  11%, Sep 3: 19%, Sep 9: 37%). From Sep 14 it is 4-42% on most days: 25% on Sep 15, 42% on Sep 16, 14-18% on
  Sep 21, 26, 27 and 29, 20% on Oct 1.

In a backlog the stamps pile up late. A swap from g+5 can carry the stamp g+40. That made 64 of the 130 holes and
80 of the 90 late starts.

### The real gaps (block times)

66 held graduates still have a 30 s+ gap in g..g+330. qlab now classifies each one by the swap feed's pulse: the
share of the gap's slots in which the files hold any coin's swap, against the 10 minutes before.

| kind | coins | RPC-checked | real swaps on the chain the data lacks |
|---|---|---|---|
| dark feed (pulse under 30%: an outage) | 52 | 21 | **21 of 21**: ~4,625 swaps, ~1,616 SOL |
| cut by the files' 15-min receive window | 6 | 1 | 1 of 1: ~330 swaps, ~60 SOL |
| live feed, quiet pool | 8 | 8 | 1 of 8: 3 swaps, 1.7 SOL (the other 7: none) |

The RPC counts are estimates: every successful transaction on the pool in the gap was listed, and up to 30 a gap
were read in full for their SOL (scaled up). A "swap" moved 0.001 SOL or more through a vault that existed before
it.

### Outside the gaps the data is complete

- On the 4 receive-clock-only holes and 4 control windows the RPC read, the data holds **111 of 111** sampled chain
  swaps (same slot, SOL within 5%).
- On Oct 5 - 6, against streppy, for all 154 held graduates: **99.8% of streppy's 243,293 swaps** of 0.001 SOL+ in
  g..g+330 are in the old data. Only 55 of 82,462 SOL is missing (0.07%). The two receive-clock holes there (64 s
  and 40 s) hold 1,810 of 1,810 and 1,604 of 1,605 of streppy's swaps: late stamps, nothing missing. No real gap
  falls on Oct 5 - 6.

### Do the missing swaps cluster?

- **By day: yes, the later weeks.** 37 of the 52 dark holes fall on Sep 14 - Oct 1. Sep 18 alone has 12.
  Over the 48 days the files hold no swap of any coin for 30 s or more 371 times while a trigger graduate was in
  its first 330 s: 12.5 hours in all, the longest 49 min. 131 of those are on Sep 18.
- **By hour: afternoons and evenings UTC.** 39 of the 52 coins graduated between 15:00 and 22:59 UTC.
- **Not the first seconds after migration.** A dark gap starts a median 112 s after g (only 2 at g itself), and
  lasts a median 102 s (the longest 251 s). It sits across the buyback window.
- **Not specific pools.** An outage is feed-wide, so any pool trading then loses swaps, big or small. 91ryaCo5, a
  top-25 jackpot with ~4,000 swaps in 15 min, lost ~450 swaps (~138 SOL) in g+112..g+216.
- **The 10 late starts on block times are mostly real.** 6 are quiet pools: the RPC found no swap in any of them.
  4 of those had no successful transaction at all (no pool yet; one had 77 failed tries to trade it), and 2 only
  their creation. The other 4 are outages (2 checked: 98i1hN9C lost ~194 swaps, 9ydSkZgm ~69).

## 2. How big is the effect?

Today's hybrid on the 2,835 eligible buys, two independent builds: x-audit's `xa_sim.hybrid` and exitsim's
agent-timed variant (`P(sale_agent=True, agent_from_s=294, sale_s=306)`). The second column of numbers is exitsim.

| | mean a buy (90%) | without the top 1% | top 1%'s mean | median | exitsim mean |
|---|---|---|---|---|---|
| `ret`, the paper system's replay (for scale) | -3.69 (-6.19 to -1.42) | -7.59 | +388 | +1.32 | |
| **(a) as now**, receive stamps | **-2.97** (-5.32 to -0.78) | -7.15 | +414 | +1.43 | -2.98 |
| (b) receive stamps, the 130 hole coins out | -3.95 (-6.62 to -1.57) | -8.20 | +418 | +0.56 | -3.97 |
| **(c) block times** | **-2.90** (-5.39 to -0.56) | -7.24 | +432 | +0.78 | -2.90 |
| (c2) block times + the RPC's swaps in the 30 gaps it read | -2.88 (-5.38 to -0.53) | -7.22 | +432 | +0.78 | -2.88 |
| (d) block times, the 59 coins with data known missing out | -3.42 (-6.05 to -0.92) | -7.72 | +435 | +0.47 | -3.43 |
| (f) block times, a fill on a swap 30 s+ old unpriced | | | | | -2.96 |

- **(c) minus (a) on the same buys: +0.05 (90% -0.48 to +0.64)** for x-audit, +0.07 for exitsim.
- **(b) and (d) are not corrections.** The hole coins are all graduates the rule held, and they made +19% to +28% a
  buy. Leaving them out drops good coins, not bad data. The honest numbers are (c) and (c2).
- **The receive-clock hole coins (118 priced) gain +2.6 a buy on block times** (+19.4% to +20.1% a buy). The holes
  didn't flatter them.
- **The three hole jackpots in the top 25 stay jackpots**: 91ryaCo5 +279% to +285%, FBZqePqM +252% to +299%,
  41RgtUg6 +258% to +475% (on the receive stamps its first 91 s looked empty and it was held "late"; on block
  times it trades from g and the agent's buy times the sale).
- **Per buy the clock matters.** Half the buys move by 1+ point between the clocks, 20% by 5+ points. The g+30
  call flips on 180 buys. The two directions cancel in the mean.
- **The median.** The sold coins fall right after g+30, so the median is sensitive to the fill's moment. On block
  times with a 0.8 s fill the median is +1.48% and the mean -2.98%: the receive clock's numbers. So every study's
  "2 s fill" landed about 0.8 s after its decision on the chain's clock (the stamps ran ~1.2 s late).

### Paired gains: unchanged

| | receive stamps | block times |
|---|---|---|
| r2-nevergrad's filter A, lift on the 8 fold weeks (its own out-of-sample skips), x-audit hybrid | +4.92 (+2.64 to +7.48), 7/8 | +5.15 (+2.89 to +7.65), 7/8 |
| the same, exitsim agent-timed | +4.91 (+2.64 to +7.46) | +5.15 (+2.89 to +7.64) |
| (A on `ret`, for scale) | +4.83 (+2.71 to +7.24) | |
| round 1's dead_coin against exitsim's P(), 48 days | +0.183 (+0.087 to +0.283) | +0.182 (+0.087 to +0.281) |

### Which earlier headline numbers move

| number | was | on block times | read |
|---|---|---|---|
| buy/sell round's reference (x-audit hybrid, 48 days) | -2.97 | -2.90 | +0.07, noise |
| exitsim agent-timed reference | -2.94 | -2.90 (-2.98 on receive stamps after the C1 fix) | +0.04 |
| exitsim flat g+300 (P()) | -3.12 | -3.15 (-3.16 on receive stamps after the C1 fix) | -0.03 |
| the reference without the top 1% | -7.15 | -7.24 | -0.09 |
| the reference's median | +1.43 | +0.78 | -0.65 (the fill's moment, above) |
| the reference's gap to `ret` (x-audit: "about 45% is the holes") | +0.77 | +0.79 | **unchanged: the holes explain none of it** |
| Sep 14 - Oct 6 (round 1's holdout weeks), the reference | -4.69 | -4.86 | -0.17 (most lag and outages are there) |
| round 2's filter lifts (A shown; B and (e) by the same logic) | +4.8 to +4.9 | +5.15 | +0.2 to +0.3, inside A's +-2.4 |
| round 1's dead_coin (and every curve-only exit) | +0.18 | +0.18 | none: it sells on the curve |
| "the hybrid's profit is its right tail" (x-stop) | top 1% +414 | +432 | holds; the tail is real |

Not re-run here, and the ones to re-run on block times if they come back:
- `ret` itself. The paper system's replay prices the pool from bars built from the same receive stamps. The
  simulators say its mean would move by about +0.05, with the same per-buy noise. Fixing it means rebuilding the
  day files from block-timed swaps.
- Rules that trade in the pool at set moments: skipped-coins' instant_pool_pos (buys at the pool's open), pool-lp's
  scalps, x-stop's 5-s panel, x-hazard's pool rules, x-entry's pool exits. The clock adds about 18 points of noise
  a trade (the standard deviation of the paired change). That is about +-1 point on a few hundred trades, with no
  sign of a bias in the mean.

## 3. The fix (built, tested)

### qlab (research/quant/qlab.py)

- `pools(mints, clock="recv")`: **the default is unchanged.** `clock="chain"` returns each swap at its block's
  time (`ts`), keeps one row per chain swap (its earliest receive stamp in `ts_recv`) and orders by slot.
- `slot_clock()`, `chain_time(slots)`: the chain's clock, from the curve trades of the unlocked days (the same lock
  as `curve()`), interpolated between their slots and extended at their pace outside them.
- `pool_flags(df)`: one row a graduated coin. `pool_first_s`, `pool_hole_s`, `pool_hole_from_s`, `pool_lag_s`,
  and `pool_hole` (a gap over 30 s in g..g+330, on block times). Then `pool_hole_pulse` and `pool_hole_dark` (the
  feed was down in the gap: missing data), and `pool_cut` (the coin's data ends early because its stamps ran past
  the files' window). It takes ~100 s on the 48 days' 2,835 buys.
- `coins(split, with_pool_flags=False)`, `day_coins(day, with_pool_flags=False)`: the flags merged in on request.
  Off by default (it reads the pool files).

On the 48 days the flag finds the census's 66 gaps exactly (2,345 of 2,345 agree). On the RPC sample, all 21
gaps it calls dark had real swaps missing; of the 8 it calls live, 7 had no swap and 1 had 3 small ones; the 1 cut
gap it checked had swaps.

### exitsim (research/quant/exits/exitsim.py)

- `load_day(..., clock="recv")`, `load(..., clock="recv")`: `clock="chain"` loads the pool on block times (its own
  cache file). Through qlab this reproduces the rescore above exactly (agent-timed -2.90).
- **The one default change, a bug fix (x-audit's C1).** A pool fill with no swap yet used to take the first swap's
  price however late it came: up to minutes after the decision. Now it waits at most `FIRST_SWAP_WAIT_S` = 5 s;
  later than that the fill is unpriced (the pool's reserves don't move without a trade, so a swap a few seconds
  later is the price; one a minute later is not). On the 48 days this unprices 12 of 2,835 buys on the receive
  stamps (the 12 with no swap before g+300, all late stamps) and none on block times. The receive-clock
  agent-timed reference moves -2.94 to -2.98.
- `P(max_stale_s=None)`: opt-in. A pool fill whose last swap is older than that is unpriced: a decision inside a
  hole. At 30 s it unprices 5 buys on block times (-2.96).
- `describe.py` (round 1) now skips an unpriced fill instead of failing on it.

### Tests

`tests/test_pool_holes_nov21.py` (5 tests, a synthetic data folder): the default clock is unchanged; block times
from slots; duplicates collapse; the lock holds; the flag finds a quiet gap and a dark one and tells them apart;
`with_pool_flags` is off by default; the fill rule and `max_stale_s`; exitsim loads either clock. The existing qlab,
fresh-data, quant-pack, history-v2 and e120 tests pass (35 passed, 1 skipped).

### What I'd do next (the lead's call)

1. **New pool work: block times.** `qlab.pools(mints, clock="chain")` or `exitsim.load(lab, days, clock="chain")`,
   with `coins(..., with_pool_flags=True)`. Report the dark and cut coins apart, and never price a decision inside
   a dark gap (`max_stale_s=30`).
2. **Make block times the default later**, in one step with its own note. It moves the reference by about +0.05 a
   buy, the median by -0.65 points, and no paired result beyond noise. But it changes quoted numbers.
3. **The fresh days (Oct 7 - 16) come with real block times** (streppy). Paired lifts are fair either way. But an
   absolute number on the fresh days should be compared with the old days on block times.
4. **The 6 cut coins** come back if the pack's 15-min window is taken on block times (history_v2's pools step
   filters on the receive stamp). It's a laptop job and not urgent.

## How it was checked

- `ph_data.py`: the eligible buys (x-audit's loader) with their swaps re-read with slots; both clocks.
- `ph_census.py`: the hole census on both clocks, the anchors for the RPC, the receive lag. Out: `out/census.csv`.
- `ph_rpc.py`: the public RPC check (`https://api.mainnet-beta.solana.com`, no key). 38 windows (30 real gaps, 4
  receive-only, 4 controls), 1,013 requests over ~25 min, one at a time, at most 2.5 a second; the requests carry
  only the JSON-RPC call. getBlock (signatures only) for an anchor, getSignaturesForAddress on the pool back past
  the window, getTransaction for the SOL. Everything is cached, so a rerun sends nothing. Out:
  `out/rpc_windows.csv`, `out/rpc_swaps.json`, `out/rpc_summary.txt`.
- `ph_streppy.py`: Oct 5 - 6 against streppy/solana-pump-open, remote reads of the needed columns only (about
  0.4 GB at most). Out: `out/streppy.txt`.
- `ph_flags.py`: qlab's new flag on the 48 days, against the census and the RPC. Out: `out/flags.txt`,
  `out/flags.csv`.
- `ph_rescore.py`: the rescore, the right tail, and the paired checks. `out/a_skips.csv` is filter A's
  out-of-sample skips, copied from r2-nevergrad's own run (its cache's candidate_rows.parquet). Out:
  `out/rescore.txt`.

Run them in that order with the repo's `.venv` python, from a scratch folder (DuckDB spills into `.tmp` in the
current directory). The caches go to `cache/` (git-ignored, ~1.2 GB).

## Blinding

- Data read: the old pack's Aug 10 - Oct 6 days only. The RPC windows are all before Oct 7, and the signature lists
  are read backwards from them. streppy: only `dt=2026-10-05` and `dt=2026-10-06` (asserted in the code), and only
  windows ending before Oct 7 00:00 UTC.
- No Oct 7 - 16 row and nothing from Oct 17 on was read. streppy's README (per-day event counts through Nov 19) was
  in the scratchpad from the fresh-data agent; it is the card already logged in EXPOSURE_LOG (Nov 21, ~17:00 -
  19:00). It holds mechanism counts only, and nothing here uses it. No new exposure.
- No `.env`, no key.
