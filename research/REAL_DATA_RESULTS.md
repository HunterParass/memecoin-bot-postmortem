# Real-data check (Sept 2026)

The bot's rules held up against what really happened to **41,470 pump.fun graduations**
(Dec 2024 – Feb 2025, [MELT dataset](https://github.com/git-disl/MELT)) and **8,023 public
bonding-curve calls** (Jun – Sep 2026, [calls dataset](https://github.com/Smurfetc/solana-memecoin-calls-dataset)).
Reproduce with `python research/real_data_study.py --melt <MELT dir> --calls <calls.jsonl>`.

**What this is and isn't:** neither dataset has minute-by-minute prices, so this is not a full trade
replay. It tests the bot's filters, timing assumptions and take-profit ideas against real outcomes.
The full replay (every rule vs random entries on real candles) runs on your PC:
`memebot fetch-history --source new_pools --pages 10` then `memebot backtest --compare`.

## Short version
1. **Buying at the moment of graduation loses badly**: median **−68%**, and 87% of tokens fell 22%+
   within 20 minutes (a stop would have fired). The bot never buys at graduation; it waits and
   requires a recovery. This confirms that choice.
2. **Early strength is the strongest signal we found.** The 13% of graduations that never fell 22%
   in their first 20 minutes: median **+50%**, 73% ended up, 35% doubled. Tokens that fell 60%+:
   median −80%, only 5% ever got back above their graduation price.
   → **Changed:** the migration strategy now skips tokens that fell 60%+ below the first price it saw
   (`max_drop_from_first_pct`), and "lowest vs first price" is a new ML feature.
3. **Social links did NOT help after graduation.** Tokens with no X/website link did slightly *better*
   (median −57% vs −72% with a profile link). Tweet links were no worse than profile links.
   → **Changed:** social links now only count for bonding-curve tokens, and the tweet-riding warning
   only applies there (where the original 1.1% vs 9.5% graduation evidence came from).
4. **The "quiet hours" idea was backwards.** Graduations at 06:00–14:00 UTC did best (median −52%,
   28% ended up) vs 18:00–06:00 (−70% to −72%, 17–18% ended up). The 2026 calls agree: 06:00–10:00 UTC
   had the highest share reaching 2x (39% vs 33% at 14:00–18:00). → Keep `quiet_hours_edge_multiple` off.
5. **No sign of take-profit walls at round market caps**: tops just below a round number vs just above:
   1,193 vs 1,074 (ratio 1.11, about what you'd expect with no wall). → Keep `front_run_walls` off.
6. **Being the first of a narrative beats the copies**: first-in-wave graduations doubled 13.9% of the
   time vs 7.8% for later copies and 8.4% for everything else (small sample: 646 tokens).
7. **Manipulation is the big divider**: tokens MELT flags as manipulated: median −82%, 9% ended up.
   Not manipulated: median −30%, 38% ended up, 19% doubled. MELT also finds coordinated wallets hold
   **36.5% of supply on average**, which is what the new entity-linked holder check (#61) targets.
8. **Take-profit ladder**: of 2026 bonding-curve calls, 54% reached 1.5x, 36% reached 2x, 22% 3x,
   12% 5x (upper bounds: a stop may fire first). Median peak 1.59x. The 2x first take-profit is reachable
   often enough to matter; beyond 5x is rare.

## Results

### A. Buying the moment a token graduates (41,470 real graduations, Dec 2024 – Feb 2025)

- Median return from the graduation price: **-68.4%**; 20% ended above it; 8.5% doubled or better.
- Median lowest price in the first 20 minutes: **-88.7%** vs the graduation price.
  - fell 15%+ within 20 minutes (a 15% stop-loss would have fired): **90%**
  - fell 22%+ within 20 minutes (a 22% stop-loss would have fired): **87%**
  - fell 30%+ within 20 minutes (a 30% stop-loss would have fired): **84%**
  - fell 50%+ within 20 minutes (a 50% stop-loss would have fired): **77%**

**Tokens that held up early vs those that didn't** (return from the graduation price):

| group | tokens | median return | average (capped) | ended up | doubled |
|---|---|---|---|---|---|
| never fell 22% in the first 20 min | 5,233 | +49.5% | +139.4% | 73.2% | 35.2% |
| fell 22-60% | 5,984 | -5.3% | +54.4% | 46.8% | 18.3% |
| fell more than 60% | 30,253 | -80.0% | -63.0% | 5.1% | 1.9% |

### B. The bot's social-link rules (26,996 graduations with metadata)

| group | tokens | median return | average (capped) | ended up | doubled |
|---|---|---|---|---|---|
| 0 social links | 6,171 | -52.2% | -3.3% | 27.0% | 11.1% |
| 1 social links | 7,986 | -69.6% | -28.0% | 17.9% | 7.5% |
| 2 social links | 8,188 | -74.8% | -31.5% | 15.8% | 7.1% |
| 3 social links | 4,651 | -58.2% | -15.7% | 23.0% | 8.9% |
| X link: community | 60 | -65.7% | -25.8% | 23.3% | 8.3% |
| X link: no X link | 9,553 | -56.7% | -10.9% | 24.1% | 10.0% |
| X link: other | 761 | -61.7% | -8.1% | 23.4% | 10.8% |
| X link: profile | 12,910 | -71.6% | -26.9% | 18.1% | 7.5% |
| X link: tweet | 3,712 | -71.1% | -31.1% | 16.7% | 7.6% |
| has Telegram | 5,765 | -55.1% | -14.6% | 23.5% | 8.9% |
| has description | 19,583 | -62.2% | -16.3% | 22.1% | 9.0% |
| has website | 15,107 | -70.6% | -26.7% | 18.0% | 7.7% |
| no Telegram | 21,231 | -68.7% | -23.1% | 19.3% | 8.3% |
| no description | 7,413 | -73.8% | -34.3% | 15.3% | 7.1% |
| no website | 11,889 | -60.2% | -14.4% | 23.0% | 9.4% |

### C. Narratives: graduations that shared a name keyword within the same hour

| group | tokens | median return | average (capped) | ended up | doubled |
|---|---|---|---|---|---|
| first in a narrative wave | 646 | -69.1% | +27.5% | 24.1% | 13.9% |
| later in a wave | 2,838 | -72.9% | -30.3% | 16.0% | 7.8% |
| not part of a wave | 23,512 | -65.1% | -21.5% | 20.6% | 8.4% |

### D. Time of day (graduation time, UTC)

| group | tokens | median return | average (capped) | ended up | doubled |
|---|---|---|---|---|---|
| 00:00–06:00 | 10,981 | -70.2% | -24.8% | 18.2% | 7.9% |
| 06:00–10:00 | 4,115 | -52.3% | -3.1% | 27.6% | 11.9% |
| 10:00–14:00 | 4,058 | -52.9% | -3.2% | 27.7% | 11.0% |
| 14:00–18:00 | 7,711 | -70.2% | -21.2% | 18.9% | 8.2% |
| 18:00–24:00 | 14,605 | -72.3% | -26.6% | 16.8% | 7.3% |

### E. MELT's manipulation flag (their detector + manual review)

| group | tokens | median return | average (capped) | ended up | doubled |
|---|---|---|---|---|---|
| manipulated: yes | 23,584 | -82.4% | -54.9% | 9.3% | 3.2% |
| manipulated: no | 11,877 | -29.5% | +43.0% | 38.2% | 18.7% |
| manipulated: unknown | 6,009 | -56.4% | -10.9% | 23.9% | 8.9% |

### F. Take-profit levels on 8,023 real bonding-curve calls (Jun – Sep 2026)

Share of calls whose price reached each multiple at some point afterwards (an upper bound: a stop-loss may have fired first):

- reached 1.5x: **54.1%**
- reached 2x: **35.6%**
- reached 3x: **22.0%**
- reached 4x: **15.5%**
- reached 5x: **11.6%**
- reached 10x: **5.1%**
- median peak: 1.59x

### G. Do tops cluster just under round market caps? (the "sell before the crowd's wall" idea)

- tops in the 8% just **below** a round market cap: 1,193; in the 8% just **above**: 1,074 (ratio 1.11). With no wall effect the ratio would be about 1.0-1.1.

### H. Calls by time of day (UTC)

| hours | calls | reached 2x | reached 5x |
|---|---|---|---|
| 00:00–06:00 | 1,797 | 36.9% | 11.8% |
| 06:00–10:00 | 1,021 | 39.4% | 13.0% |
| 10:00–14:00 | 1,182 | 35.7% | 11.3% |
| 14:00–18:00 | 1,731 | 32.8% | 10.5% |
| 18:00–24:00 | 2,292 | 35.0% | 11.9% |
