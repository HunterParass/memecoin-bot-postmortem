# Real-data check (Sept 2026)

The bot's rules held up against what really happened to **41,470 pump.fun graduations**
(Dec 2024 – Feb 2025, [MELT dataset](https://github.com/git-disl/MELT)) and **8,023 public
bonding-curve calls** (Jun – Sep 2026, [calls dataset](https://github.com/Smurfetc/solana-memecoin-calls-dataset)).
Reproduce with `python research/real_data_study.py --melt <MELT dir> --calls <calls.jsonl>`.

**What this is and isn't:** neither dataset has minute-by-minute prices, so the first part is not a
trade replay. It tests the bot's filters, timing assumptions and take-profit ideas against real outcomes.
The candle replays are full replays: every entry rule against random entries on real 1-minute candles,
costs included. **Start with [the correction](#correction-the-unbiased-replay-2408-graduations-sept-25-2026):
the first replay's sample was biased and its main result did not hold on unbiased data.**

## Correction: the unbiased replay (2,408 graduations, Sept 25 2026)

**The 462-pool replay below was biased, and its main conclusion does not hold.** Those pools were
picked with `fetch_call_pools.py --min-peak-mcap 55000`: tokens that *later* reached a $55k market cap.
With SOL at $67–118 that is 1.2–2x the graduation market cap, so the sample leaned toward tokens that
went up after graduation, and anything that "buys cheap" looked good on it. Re-downloaded from pump.fun
without that filter (`research/fetch_pump_graduations.py --calls calls.jsonl`: every called token that
graduated, 2,408 pools), all the same rules, 0.07 SOL trades, costs included:

| rule | trades | avg per trade | random entry, same pools | edge |
|---|---|---|---|---|
| migration (wait 7 min) | 1,125 | −5.4% | −6.2% | +0.9% |
| migration (wait 4 min) | 1,186 | −6.0% | −6.2% | +0.2% |
| survivor (#62) | 138 | −4.3% | −6.2% | +1.9% |
| macd | 586 | −5.8% | −5.5% | −0.3% |
| momentum | 2,970 | −6.4% | −5.5% | −0.9% |
| flush | 670 | −6.7% | −6.0% | −0.7% |
| base | 507 | −8.1% | −6.0% | −2.1% |

On the same 206 tokens, GeckoTerminal's and pump.fun's candles give the same answers (e.g. −2.5% vs
−4.2% for migration), so the difference is the selection, not the data.

**Fee correction (Sept 26):** the replay charged a generic 0.25% pool fee. PumpSwap actually charges
~1.25% a side on coins under $300k market cap (0.95% of it goes to the coin's creator), so every
replay number above was ~2% a trade too kind. With the real fee tiers (now in the backtester),
migration (wait 7 min) is **−7.2%** a trade (random −8.1%) and every rule is between −6% and −10%.
Before any costs at all, migration averages **−1.1%** (random −1.9%): the trades lose money even for
free, and bigger trades don't help (−7.3% at 0.5 SOL: the pool fee scales with size).
Who does make money, and why we can't copy them: [PROFITABLE_BOTS.md](PROFITABLE_BOTS.md).

What the unbiased data says (June–July learned, August–September checked, same pools never both):
1. **No candle-based entry after graduation made money.** Every entry time from 5 to 90 minutes after
   the pool opened, and every bucket of price vs graduation, drawdown, early dip, volume, trend, candle
   colour and volatility averaged −4% to −11% a trade in both periods
   (`research/entry_features_study.py`). A model trained on June–July picked better August–September
   entries, but its top 10% still averaged −4.2%.
2. **"Buy near the graduation price" (idea #67) failed.** +11% a trade on the biased 462, −8.5% on 863
   called tokens that weren't in it. The switch exists (`max_mcap_vs_graduation`) but stays off.
3. **No stop and take-profit combination rescues it.** Stops 15–45% × first targets +20% to +100%
   (sell all or half): the best on June–July was −4.6% a trade. Tokens do spike (the typical one
   near the graduation price reaches +35–60% at some point) but hit the stop first too often.
4. **Bonding-curve behaviour didn't help either** (how long it took to fill, trading continuity,
   volume, the last-10-minute rush, first-minute bundling, drawdowns;
   `research/curve_features_study.py`): nothing held in both periods with enough trades.
5. **Neither did SOL's trend.** Migration trades averaged −4% to −7% whether SOL was up or down over
   the previous 7 or 14 days. By month: July −8.3%, August −3.3%, September −2.3%.
6. **The price path after graduation is brutal:** from minute 7, the median token near the graduation
   price is −66% half an hour later and −88% after 8 hours; only 5–24% are higher.

What this means: on price and volume alone, buying pump.fun graduations loses about 5% a trade after
costs, whatever the timing or exits. What the replay can't test is everything else the live bot checks
before a buy (mint/freeze authority, holder concentration and wallets funded by one source, the
creator's history, RugCheck, organic score, the ML model). Whether those filters pick tokens that do
better than this average is exactly what the paper-trading run measures. Earlier conclusions that were
only "better than random" on the biased set (the migration edge, #64) should be treated as unproven.

## Candle replay (462 graduated pools, Jun – Sep 2026) — biased sample, see the correction above

Real 1-minute candles from the moment each PumpSwap pool opened, for 462 graduated tokens sampled
from the 2026 calls dataset (mostly after BOOST started in July). Costs included, 22% stop, the bot's
normal exits. Reproduce: `python research/fetch_call_pools.py --calls calls.jsonl --out data/calls
--n 500 --min-peak-mcap 55000 --graduated-only`, then `memebot backtest --compare --dir
data/calls/graduated` and `python research/candle_replay_study.py --dir data/calls/graduated`.

| rule | trades | avg return | random entry, same pools | edge |
|---|---|---|---|---|
| migration (wait 7 min) | 319 | −3.2% | −8.3% | **+5.1%** |
| migration (wait 4 min) | 352 | −4.5% | −8.3% | +3.8% |
| flush | 116 | −9.6% | −10.4% | +0.8% |
| momentum | 236 | −8.1% | −8.3% | +0.1% |
| base | 81 | −12.7% | −10.4% | −2.3% |
| survivor (#62) | 34 | −13.3% | −8.3% | −5.0% |

1. **The migration rule has a real edge, but it doesn't make money yet.** It beats random entries by
   +5.1% a trade (90% range +0.6 to +9.6; above zero in all 10 half-splits of the pools), yet still
   averages −3.2% a trade (90% range −7.1 to +0.5). At the 0.8 SOL bankroll's ~0.07 SOL positions:
   −2.1%. Two-thirds of trades hit the stop within about 3 minutes (median trade −26%); the best 10%
   of trades make 68% of all gains. **Waiting 7 minutes beats 4** (+5.1 vs +3.8), as expected from BOOST.
2. **The current exits are already about the best.** No variant (stop 15/30/40, earlier or later
   trailing, wider or tighter trail, half off at +50%, 15-minute time stop) beat them on both halves.
   → **No exit changes.**
3. **The survivor rule (#62) fails.** Pools that held above −22% for 20 minutes then fell: median −50%
   30 minutes after the entry, −83% after an hour; only 15% were higher after 2 hours. The MELT result
   below measured from the graduation price, so the gain was already in the price by minute 20.
   → **#62 dropped.**
4. **The "fell 60%+" filter was wrong for this strategy.** Tokens that fell 60%+ in their first 7
   minutes and then recovered enough to pass the migration rule were its *best* trades: 48 trades,
   avg +11% (+3.3% without the best 3), 46% win rate, positive in all 10 half-splits, vs −5.7% for the
   rest. Most tokens that fall 60% die (dataset study, point 2), but the migration rule only buys the
   ones that come back. → **Changed:** `max_drop_from_first_pct` is now off (0). Idea #64 explores it.
5. **Time of day didn't repeat.** 18:00–24:00 UTC was best here (+0.4%), 06:00–14:00 worst (−5.6%),
   the opposite of MELT; 59–110 trades per bucket is within noise. → Keep quiet hours off; don't trade
   on hour of day.

6. **Stops and targets scaled to each token's volatility did worse than the fixed 22% stop.** Fresh
   graduates are all wild (median 1-minute range 28% at entry; 10% of them over 53%). Stops set to 0.75x–3x
   that range (12–40%, with smaller trades when the stop is wider) lost 0.67–0.91 SOL over the 319 trades
   at the 0.8 SOL bankroll's size, vs 0.48 SOL for the fixed stop. Targets scaled to volatility were mixed
   (better on one half of the pools, worse on the other). Wild tokens did best with the 22% stop, not a
   wider one: when a memecoin breaks down it usually keeps falling, so a wider stop just loses more.
   → **No change**; the existing volatility-scaled *trailing* stop (`trailing_vol_mult`) stays off too.

7. **The momentum strategy has no edge.** With its own exits (15% stop) and its live 2-hour minimum age,
   it averaged −5.1% a trade over 221 trades vs −4.4% for random entries. Its first live paper day agreed
   (3 of 3 closed trades stopped out). → **Changed:** momentum is now off by default; migration is the
   only strategy on.

Caveat: these are tokens someone called in a public channel, not every graduation, and 1-minute
candles assume the worst order inside each minute (low before high), so stops look slightly worse
than a bot re-checking every 2 seconds would get.

### The viral "86% win rate" MACD strategy (tested Sept 2026)

The rules, from the [video](https://www.youtube.com/watch?v=rf_EQvubKlk): buy when the MACD line
(12/26) crosses above its signal line (9) while both are below zero, only with price above the 200-period
moving average; stop below the average, target 1.5x the risk. The video shows a handful of hand-picked
trades; [an independent test](https://letters.statsedgetrading.com/p/i-tested-a-viral-86-win-rate-macd)
of thousands of trades on Ethereum got a 21% win rate and −40%. On our 462 graduations (1-minute candles,
costs included), `memebot backtest --rule macd`:

| version | exits | trades | win rate | avg per trade |
|---|---|---|---|---|
| as in the video | bot exits (22% stop, TP ladder) | 52 | 21% | −12.1% |
| as in the video | 10% stop, 15% target (1.5:1) | 58 | 38% | −5.3% |
| as in the video | 20% stop, 30% target (1.5:1) | 52 | 35% | −6.3% |
| no 200 average | bot exits | 506 | 32% | −7.3% |
| any crossover | bot exits | 654 | 33% | −5.7% |

No version won more than 38% of trades, and every one lost money, more than the migration rule (−3.2%).
A win rate means little on its own: a strategy with a tight target and a wide stop can win 86% of trades
and still lose money, because the few losses are bigger than all the small wins. → **Not added to the
live bot.** The rule stays in the backtester so the claim can be re-checked (idea #65).

### Textbook chart signals: RSI, support, candlestick patterns, scalping (tested Sept 2026)

Common memecoin advice says to time entries with RSI, support levels and candlestick patterns, or to
scalp small moves. Same 462 graduations, bot exits, 0.8 SOL bankroll trade size (0.07 SOL),
`python research/indicator_study.py --dir data/calls/graduated`:

| entry signal | trades | win rate | avg per trade |
|---|---|---|---|
| RSI oversold bounce (under 30, then back up) | 277 | 30% | −7.0% |
| RSI crosses above 50 | 743 | 27% | −8.2% |
| bounce off support (60-minute low) | 221 | 30% | −8.6% |
| bullish engulfing candle | 1,094 | 27% | −8.5% |
| hammer candle | 685 | 28% | −8.9% |
| the bot's migration rule (wait 7 min) | 319 | 34% | −2.1% |

All lose 7–9% a trade; none comes close to the migration rule. **Scalping can't work at this size:** a
buy plus a sell costs about 4% of a 0.07 SOL trade (fees, Jupiter, network, price impact), so a +3%
target is a loss even when it's hit (0% of ±3% scalps made money), and ±5% or ±10% scalps lost 6–8% a
trade. → **Nothing added to the live bot.**

## Dataset study (MELT + calls): short version
1. **Buying at the moment of graduation loses badly**: median **−68%**, and 87% of tokens fell 22%+
   within 20 minutes (a stop would have fired). The bot never buys at graduation; it waits and
   requires a recovery. This confirms that choice.
2. **Early strength is the strongest signal we found.** The 13% of graduations that never fell 22%
   in their first 20 minutes: median **+50%**, 73% ended up, 35% doubled. Tokens that fell 60%+:
   median −80%, only 5% ever got back above their graduation price.
   → "Lowest vs first price" is a new ML feature. A filter skipping tokens that fell 60%+
   (`max_drop_from_first_pct`) was added, then **turned off** after the candle replay: the ones that
   recovered were the migration rule's best trades (Candle replay, point 4). Early strength is also
   not a strategy on its own: buying survivors at minute 20 lost (point 3).
3. **Social links did NOT help after graduation.** Tokens with no X/website link did slightly *better*
   (median −57% vs −72% with a profile link). Tweet links were no worse than profile links.
   → **Changed:** social links now only count for bonding-curve tokens, and the tweet-riding warning
   only applies there (where the original 1.1% vs 9.5% graduation evidence came from).
4. **The "quiet hours" idea was backwards.** Graduations at 06:00–14:00 UTC did best (median −52%,
   28% ended up) vs 18:00–06:00 (−70% to −72%, 17–18% ended up). The 2026 calls agree: 06:00–10:00 UTC
   had the highest share reaching 2x (39% vs 33% at 14:00–18:00). → Keep `quiet_hours_edge_multiple` off.
   (The candle replay found the opposite order, so hour of day looks like noise: Candle replay, point 5.)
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
