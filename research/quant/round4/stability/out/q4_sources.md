# Q4: the sources, row by row (already-read data in both packs)

## 1. Coins in both packs (triggered Oct 5 - 6 in the old, again Oct 7 - 8 in the fresh)

- 28 coins; their wallet trades from the later window start to the old trigger + 1 h: old pack 141 rows, fresh pack 141, matched on (slot, tx index, wallet, side, SOL, tokens) 141 (100.00% of the old, 100.00% of the fresh).
- (coin, old day, fresh day) pairs with every row matched: 30 of 30.

## 2. Pool swaps in both packs (old files to Oct 8 03:30, fresh files Oct 7 - 8)

- 1 graduates (Oct 6 - 7) have swaps in both. In g .. g + 900 s, up to the old files' end: old 831 swaps, fresh 832, matched on (slot, wallet, side, tokens) 831 (100.00% of the old, 99.88% of the fresh); same SOL on 100.00% of matched.
- The old pack's clock minus the block's (matched swaps): median +1.13 s, 90th percentile +1.52 s, largest +1.8 s.
- qlab.pools(clock='chain') over the combined folder: 841 rows for these coins; (slot, tx, wallet, side) keys held more than once: 0.
- B's farmer facts (wallet, coin) on these coins: old pack 164, fresh 166, in both 164.

## 3. Oct 6 rebuilt from the fresh pack's source (streppy's Oct 5 - 6 curve trade events)

- Oct 6's trigger coins, their trades from 13 h before the day to the trigger + 1 h (before Oct 7 00:00): old pack 1,009,878 rows, rebuilt from the fresh source 1,009,866, matched on (slot, tx index, wallet, side, SOL, tokens) 1,009,547 (99.967% of the old, 99.968% of the new); without the transaction index in the key 1,009,725 (99.985% of the old; the old source has 178 rows with no transaction index).
- On the rows matched one to one (1,009,547), the other fields equal: ts 100.000%, ord 100.000%, px 100.000%, k 100.000%, cfee 100.000%, done 100.000%.

- A's 51 w_ features at the 92 Oct 6 eligible decisions (D - 1 s before Oct 7 00:00), each source read in the same order: every column equal on at least 89 of 92 decisions (11 columns on all 92); decisions with any w_ feature different: 3. The least equal: w_n 89/92, w_holders 89/92, w_top1 89/92, w_top5 89/92, w_top10 89/92.
- The frozen A score (x_ and w_stale held at the stored values): old source vs fresh source largest gap 0.00807, skip flags agree on 92 of 92; the old source in this order vs the stored score (qlab's order within a transaction): largest gap 0.00674, flags agree on 92 of 92.

