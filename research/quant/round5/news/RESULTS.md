# Trading on Elon Musk's coin posts: does a follower make money? (Nov 30, 2026)

## The answer

1. **No, not any more.** From 2022 to May 2025, buying DOGE 30 seconds after Elon named it and selling 5 minutes
   later lost **-0.7% a trade** (90%: -1.4 to -0.0; 73% of trades lost; 26 posts). Holding 15 or 60 minutes lost
   -1.1% to -1.3%. Over all the years, no buy/sale timing passed the bar fixed in advance.
2. **The move is gone in seconds.** Since 2022 the price was already up a mean **+2.4% five seconds after the post**:
   94% of the whole 5-minute move. By 30 seconds it was past where it stood at 5 minutes, so a follower bought the top.
   Even a bot buying at 5 seconds averaged -0.15% a trade. It used to be slower: in 2020-21 only a quarter of the move came
   in the first 5 seconds, and the same 30-second follower made **+2.1% a trade** (50 posts). The bots learned.
3. **Our filters don't fix it.** Of the 5 filters (first post in 7 days, flat hour before, the first 20 seconds' jump,
   US daytime, a post not a reply), 51 versions looked good in 2017-21. On 2022-25, 48 of them lost money. Two
   "passed" by the plan's letter (+0.06% a trade on 18 night posts; +0.22% on 3 posts), but both are a coin flip and
   lose with slightly worse fills. Not an edge.
4. **How sure:** fairly sure about "too fast to follow" (it shows in every year since 2022), less about exact sizes:
   only 32 coin posts since 2022, and he rarely names a coin now (3 DOGE posts in 2024, none in Jan-May 2025; "DOGE" now
   means his government office, and those posts moved the coin only ~0.1-0.2%). The post data ends May 8, 2025.
5. **Against our bot:** the memecoin rule loses about -5% a trade; following Elon loses less (about -0.5% to -1.3%,
   because DOGE trades cheaply on a big exchange) but still loses, and offers only a few chances a year. No paper test
   is proposed.

What it means for the owner: "when Elon posts, coins fly" was true in 2021 and still is for the first few seconds,
but those seconds belong to the fastest traders (almost surely bots that read his posts within a second). A person, or a bot
like ours that hears the news a few seconds late, buys from them at the top. Nobody bought ahead of Elon: the price
was flat in the minute before the post (up ~0.1% over the 10 minutes before), where the Telegram call channels' coins
had already risen a median +17% in the 5 minutes before their posts. Here the fast bots simply win the race.

## How it was done

1. **Posts.** A public Hugging Face dataset of 76,866 @elonmusk posts (2013-03-08 to 2025-05-08) with each post's
   link; each post's exact time (to the millisecond) is read from its id. His own posts and replies only (68,221; no
   reposts). Checked against a second public dataset (Zenodo): 97.7-99.7% of its 2014-2024 posts are in ours.
2. **Which posts count** (fixed in PLAN.md before any price was read): words, after links and @handles are removed:
   DOGE (any word with "doge"; from Aug 19, 2024 only "dogecoin"/"$doge", the rest is a placebo, GOVDOGE), BTC, ETH,
   SHIB. A later post about the same coin within 60 minutes folds into the first. 121 coin events (77 DOGE, 32 BTC,
   9 ETH, 3 SHIB) and 27 placebo events; one DOGE event (April 2020) had no recent trade and was dropped, so 120 coin
   events were scored. Image-only posts can't be read and are left out.
3. **Prices.** Binance spot 1-second candles (DOGEUSDT, BTCUSDT, ETHUSDT, SHIBUSDT) from data.binance.vision's
   public files: the 126 coin-months the events and their nulls need, read one at a time and deleted.
4. **The follower.** Buys at the post + 30 s, + 60 s or + 5 min at the last trade price; sells 5, 15 or 60 minutes
   later. Costs 0.15% a side (Binance's 0.10% taker fee + 0.05% slippage): 0.30% a round trip. Stress: 0.35% a side.
   Reference lines: a bot buying at + 5 s, and an "insider" buying 1 minute before the post.
5. **Nulls.** A: the same coin at the same time of week 1-4 weeks before and after (8 draws an event, none within 3 h
   of a post about the coin). B: random times in the same month with the same 10-minute move before (the move already
   under way). Lift = the event's return minus its null's.
6. **The split.** Discovery: posts before 2022 (88 coin events scored). Holdout: 2022 to May 8, 2025 (32). The bar:
   P < 0.05/126 (every variant counted).

## Results

### The path: price vs the price at the post (gross %, all years)

| Time from post | Pooled mean (90%) | median | null A | DOGE mean (90%) | median | null A | BTC mean (90%) | median | null A | GOVDOGE mean (90%) | median | null A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| -10 min | -0.11 (-0.21 to -0.01) | +0.00 | +0.02 | -0.11 (-0.26 to +0.03) | +0.00 | +0.01 | -0.12 (-0.24 to -0.02) | -0.08 | +0.02 | +0.05 (-0.07 to +0.20) | -0.02 | -0.01 |
| -5 min | -0.03 (-0.10 to +0.03) | -0.03 | -0.00 | -0.01 (-0.10 to +0.07) | +0.00 | +0.00 | -0.10 (-0.20 to -0.01) | -0.05 | -0.01 | -0.02 (-0.12 to +0.08) | -0.07 | -0.00 |
| -1 min | +0.00 (-0.03 to +0.04) | +0.00 | +0.00 | +0.02 (-0.03 to +0.07) | +0.00 | +0.01 | -0.03 (-0.07 to +0.01) | -0.02 | -0.01 | +0.01 (-0.02 to +0.05) | +0.02 | +0.01 |
| -10 s | -0.01 (-0.02 to +0.01) | +0.00 | -0.00 | -0.01 (-0.04 to +0.01) | -0.00 | -0.00 | +0.01 (-0.01 to +0.02) | +0.00 | +0.00 | +0.00 (-0.02 to +0.02) | +0.00 | -0.00 |
| +5 s | +0.93 (+0.72 to +1.17) | +0.32 | +0.00 | +1.46 (+1.15 to +1.78) | +0.92 | +0.00 | +0.00 (-0.01 to +0.01) | -0.00 | -0.00 | +0.08 (+0.02 to +0.14) | +0.01 | -0.00 |
| +10 s | +1.19 (+0.91 to +1.50) | +0.35 | +0.00 | +1.85 (+1.46 to +2.28) | +1.18 | +0.00 | +0.01 (-0.00 to +0.03) | +0.01 | +0.00 | +0.07 (+0.01 to +0.14) | +0.01 | -0.00 |
| +30 s | +1.45 (+1.12 to +1.83) | +0.71 | +0.01 | +2.23 (+1.75 to +2.74) | +1.47 | +0.01 | +0.05 (+0.01 to +0.08) | +0.03 | +0.01 | +0.07 (+0.00 to +0.14) | +0.03 | -0.01 |
| +1 min | +1.71 (+1.37 to +2.09) | +0.79 | +0.00 | +2.59 (+2.10 to +3.10) | +1.88 | +0.00 | +0.09 (+0.02 to +0.17) | +0.05 | +0.01 | +0.08 (+0.01 to +0.17) | +0.08 | -0.02 |
| +2 min | +2.12 (+1.67 to +2.60) | +0.77 | +0.01 | +3.08 (+2.46 to +3.74) | +2.03 | +0.01 | +0.16 (-0.04 to +0.37) | +0.03 | -0.01 | +0.14 (+0.06 to +0.22) | +0.12 | -0.02 |
| +5 min | +2.49 (+1.94 to +3.09) | +1.04 | -0.02 | +3.60 (+2.81 to +4.45) | +2.18 | -0.01 | +0.25 (-0.05 to +0.57) | +0.07 | -0.03 | +0.17 (+0.08 to +0.26) | +0.15 | -0.02 |
| +15 min | +2.76 (+2.14 to +3.42) | +0.90 | -0.01 | +3.96 (+3.07 to +4.89) | +2.29 | +0.00 | +0.34 (-0.08 to +0.76) | +0.22 | -0.02 | +0.29 (+0.15 to +0.46) | +0.26 | -0.04 |
| +60 min | +2.50 (+1.84 to +3.23) | +0.73 | +0.06 | +3.75 (+2.77 to +4.84) | +1.96 | +0.12 | +0.08 (-0.42 to +0.59) | +0.03 | -0.04 | -0.16 (-0.53 to +0.20) | +0.09 | -0.04 |

n: pooled 120 events on 97 days, DOGE 76 events on 70 days, BTC 32 events on 31 days, GOVDOGE 27 events on 25 days


Read it as: at +5 s DOGE was up a mean +1.46% (median +0.92%) on the price at the post, at +5 min +3.60%. Before
the post a minus sign means the price was lower then: it drifted up ~0.1% over the 10 minutes before and was flat in
the last minute. Random times (null A) show nothing. GOVDOGE, the placebo, moved +0.08% in 5 s and +0.17%
in 5 minutes: the word alone moves the coin a little (bots that read "DOGE"), far less than a post about the coin.

### How fast: share of the 5-minute move done by +5 s, +30 s, +60 s (ratio of means, 90%)

| Set | Events | n | 5-min move (mean) | by +5 s | by +30 s | by +60 s |
|---|---|---|---|---|---|---|
| pooled | all | 120 | +2.49 | 37% (29 to 48) | 58% (47 to 72) | 69% (59 to 81) |
| pooled | 5-min move up | 100 | +3.06 | 36% (28 to 46) | 57% (46 to 70) | 67% (58 to 79) |
| pooled | clear jumps | 80 | +3.79 | 34% (26 to 43) | 56% (45 to 69) | 67% (57 to 79) |
| DOGE | all | 76 | +3.60 | 41% (32 to 52) | 62% (50 to 77) | 72% (62 to 85) |
| DOGE | 5-min move up | 73 | +3.76 | 39% (31 to 51) | 61% (50 to 76) | 72% (61 to 84) |
| DOGE | clear jumps | 65 | +4.20 | 37% (29 to 48) | 60% (48 to 74) | 71% (61 to 83) |
| BTC | all | 32 | +0.25 | 1% (-10 to 13) | 19% (-45 to 76) | 37% (-46 to 119) |
| BTC | 5-min move up | 19 | +0.70 | 1% (-2 to 4) | 12% (10 to 17) | 29% (20 to 44) |
| BTC | clear jumps | 10 | +1.22 | 1% (-1 to 3) | 12% (10 to 15) | 29% (21 to 43) |

By period (all events): share of the 5-minute move done by +5 s / +30 s / +60 s

| Set | Period | n | +5 s move | +30 s move | 5-min move | by +5 s | by +30 s | by +60 s |
|---|---|---|---|---|---|---|---|---|
| pooled | discovery | 88 | +0.57 | +1.10 | +2.60 | 22% (16 to 29) | 42% (34 to 53) | 58% (50 to 70) |
| pooled | holdout | 32 | +1.95 | +2.42 | +2.18 | 89% (66 to 125) | 111% (84 to 140) | 103% (78 to 131) |
| DOGE | discovery | 50 | +0.99 | +1.88 | +4.16 | 24% (17 to 31) | 45% (36 to 57) | 61% (53 to 73) |
| DOGE | holdout | 26 | +2.36 | +2.89 | +2.51 | 94% (71 to 129) | 115% (90 to 141) | 106% (82 to 131) |
| BTC | discovery | 28 | -0.00 | +0.04 | +0.21 | -0% (-14 to 13) | 21% (-62 to 91) | 45% (-100 to 167) |
| BTC | holdout | 4 | +0.03 | +0.06 | +0.48 | 5% (2 to 8) | 13% (10 to 17) | 14% (-5 to 17) |

Clear jumps (all events, the placebo included): median seconds to reach half the 5-minute move 9; reached by 5 s on 37%, by 30 s on 57% (n 87)


### Over the years (buy 30 s -> sell 5 min)

| Set | Year | Events | 5-min move mean (median) | mean abs 5-min move | null A abs | +5 s move | share by +5 s | share by +30 s | Bot 5 s -> 5 min | Follower 30 s -> 5 min (90%) | Lift A | P(A) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pooled | 2017 | 1 | +0.16 (+0.16) | +0.16 | +0.30 | +0.00 | - | - | -0.27 | -0.30 (-0.30 to -0.30) | +0.09 | 0.4317 |
| pooled | 2018 | 4 | +0.12 (-0.02) | +0.18 | +0.20 | -0.01 | -7% | 13% | -0.18 | -0.20 (-0.32 to -0.08) | +0.12 | 0.1479 |
| pooled | 2019 | 3 | +0.22 (+0.01) | +0.24 | +0.11 | -0.00 | 0% | -2% | -0.08 | -0.04 (-0.29 to +0.08) | +0.22 | 0.0035 |
| pooled | 2020 | 11 | +0.94 (+0.12) | +1.01 | +0.20 | +0.01 | 1% | 7% | +0.62 | +0.68 (-0.32 to +1.53) | +1.00 | <0.0001 |
| pooled | 2021 | 69 | +3.15 (+1.17) | +3.32 | +0.33 | +0.72 | 23% | 44% | +2.06 | +1.54 (+0.84 to +2.34) | +1.86 | <0.0001 |
| pooled | 2022 | 16 | +2.82 (+1.28) | +2.93 | +0.18 | +2.15 | 76% | 111% | +0.38 | -0.61 (-1.99 to +0.61) | -0.33 | 1.0000 |
| pooled | 2023 | 12 | +1.56 (+1.34) | +1.56 | +0.13 | +1.92 | 123% | 119% | -0.65 | -0.58 (-1.00 to -0.10) | -0.26 | 1.0000 |
| pooled | 2024 | 3 | +1.94 (+1.86) | +1.94 | +0.28 | +1.64 | 85% | 94% | -0.05 | -0.33 (-1.35 to +0.69) | +0.07 | 0.4135 |
| pooled | 2025 | 1 | +0.14 (+0.14) | +0.14 | +0.11 | +0.00 | - | - | -0.16 | -0.14 (-0.14 to -0.14) | +0.23 | <0.0001 |
| DOGE | 2020 | 4 | +2.62 (+1.25) | +2.62 | +0.24 | +0.00 | 0% | 8% | +2.28 | +2.35 (-0.22 to +5.02) | +2.60 | <0.0001 |
| DOGE | 2021 | 46 | +4.29 (+2.40) | +4.33 | +0.39 | +1.07 | 25% | 47% | +2.82 | +2.08 (+1.15 to +3.12) | +2.41 | <0.0001 |
| DOGE | 2022 | 12 | +3.45 (+2.19) | +3.58 | +0.22 | +2.85 | 83% | 119% | +0.31 | -1.04 (-2.39 to +0.40) | -0.74 | 1.0000 |
| DOGE | 2023 | 11 | +1.64 (+1.43) | +1.64 | +0.14 | +2.02 | 123% | 112% | -0.67 | -0.49 (-0.93 to +0.03) | -0.16 | 0.9992 |
| DOGE | 2024 | 3 | +1.94 (+1.86) | +1.94 | +0.28 | +1.64 | 85% | 94% | -0.05 | -0.33 (-1.35 to +0.69) | +0.07 | 0.4135 |


- 2020-21: the move built over minutes (DOGE 2021: +1.07% by 5 s, +4.29% by 5 minutes), and a follower at 30 s
  made +2.1% a trade.
- 2022 on: the move was all there by 5 s (DOGE 2022: +2.85% by 5 s, +3.45% at 5 min; 2023: +2.02% by 5 s, +1.64%
  at 5 min, so it fell back after the first seconds). A follower at 30 s lost every year since.

### The follower by period (net %): discovery 2017-2021 vs holdout 2022 - May 2025

| Set | Buy -> sale | Disc. n | Disc. mean (90%) | median | w/o top 1% | lost | P(mean<=0) | Hold. n | Hold. mean (90%) | median | w/o top 1% | lost | P(mean<=0) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pooled | 5 s -> 5 min (ref) | 88 | +1.68 (+1.06 to +2.36) | +0.08 | +1.51 | 47% | 0.000 | 32 | -0.06 (-0.72 to +0.57) | -0.44 | -0.23 | 62% | 0.573 |
| pooled | 30 s -> 5 min | 88 | +1.28 (+0.71 to +1.90) | -0.12 | +1.11 | 57% | 0.000 | 32 | -0.56 (-1.26 to +0.10) | -0.67 | -0.77 | 69% | 0.921 |
| pooled | 30 s -> 15 min | 88 | +1.59 (+0.92 to +2.32) | -0.01 | +1.42 | 51% | 0.000 | 32 | -0.77 (-1.46 to -0.14) | -0.91 | -0.95 | 72% | 0.978 |
| pooled | 30 s -> 60 min | 88 | +1.34 (+0.54 to +2.24) | -0.16 | +1.01 | 57% | 0.000 | 32 | -0.87 (-1.58 to -0.25) | -0.55 | -1.05 | 69% | 0.990 |
| pooled | 60 s -> 5 min | 88 | +0.78 (+0.33 to +1.27) | -0.17 | +0.65 | 59% | 0.001 | 32 | -0.32 (-1.03 to +0.36) | -0.45 | -0.58 | 62% | 0.791 |
| pooled | 60 s -> 15 min | 88 | +1.17 (+0.55 to +1.83) | -0.13 | +1.00 | 59% | 0.000 | 32 | -0.61 (-1.22 to -0.05) | -0.55 | -0.78 | 69% | 0.962 |
| pooled | 60 s -> 60 min | 88 | +0.95 (+0.19 to +1.83) | -0.43 | +0.63 | 66% | 0.017 | 32 | -0.71 (-1.39 to -0.08) | -0.48 | -0.89 | 72% | 0.966 |
| pooled | 5 min -> 5 min | 88 | -0.02 (-0.33 to +0.31) | -0.30 | -0.12 | 72% | 0.558 | 32 | -0.49 (-0.80 to -0.21) | -0.28 | -0.55 | 78% | 0.999 |
| pooled | 5 min -> 15 min | 88 | +0.07 (-0.35 to +0.54) | -0.33 | -0.06 | 69% | 0.409 | 32 | -0.71 (-1.03 to -0.36) | -0.86 | -0.80 | 75% | 0.999 |
| pooled | 5 min -> 60 min | 88 | -0.01 (-0.60 to +0.67) | -0.63 | -0.25 | 77% | 0.542 | 32 | -0.73 (-1.13 to -0.29) | -0.89 | -0.88 | 78% | 0.996 |
| DOGE | 5 s -> 5 min (ref) | 50 | +2.77 (+1.83 to +3.82) | +1.07 | +2.48 | 28% | 0.000 | 26 | -0.15 (-0.84 to +0.59) | -0.63 | -0.36 | 65% | 0.641 |
| DOGE | 30 s -> 5 min | 50 | +2.10 (+1.23 to +3.06) | +0.16 | +1.82 | 42% | 0.000 | 26 | -0.72 (-1.42 to -0.01) | -0.76 | -0.99 | 73% | 0.954 |
| DOGE | 30 s -> 15 min | 50 | +2.66 (+1.58 to +3.82) | +1.25 | +2.37 | 36% | 0.000 | 26 | -1.07 (-1.76 to -0.39) | -1.02 | -1.31 | 81% | 0.995 |
| DOGE | 30 s -> 60 min | 50 | +2.57 (+1.23 to +4.10) | +0.46 | +2.02 | 44% | 0.000 | 26 | -1.29 (-1.98 to -0.65) | -0.87 | -1.46 | 77% | 1.000 |
| DOGE | 60 s -> 5 min | 50 | +1.27 (+0.62 to +1.99) | +0.16 | +1.05 | 44% | 0.000 | 26 | -0.48 (-1.20 to +0.32) | -0.73 | -0.81 | 65% | 0.847 |
| DOGE | 60 s -> 15 min | 50 | +2.03 (+1.02 to +3.14) | +0.29 | +1.74 | 46% | 0.000 | 26 | -0.90 (-1.51 to -0.29) | -0.65 | -1.12 | 77% | 0.991 |
| DOGE | 60 s -> 60 min | 50 | +1.99 (+0.67 to +3.48) | -0.51 | +1.43 | 56% | 0.002 | 26 | -1.11 (-1.78 to -0.44) | -0.73 | -1.31 | 81% | 0.997 |
| DOGE | 5 min -> 5 min | 50 | +0.16 (-0.39 to +0.75) | -0.34 | +0.00 | 58% | 0.324 | 26 | -0.59 (-0.95 to -0.25) | -0.29 | -0.66 | 81% | 0.999 |
| DOGE | 5 min -> 15 min | 50 | +0.43 (-0.32 to +1.22) | -0.48 | +0.21 | 56% | 0.186 | 26 | -0.89 (-1.21 to -0.58) | -0.89 | -0.97 | 81% | 1.000 |
| DOGE | 5 min -> 60 min | 50 | +0.55 (-0.46 to +1.69) | -0.71 | +0.13 | 70% | 0.206 | 26 | -1.02 (-1.40 to -0.64) | -0.93 | -1.13 | 85% | 1.000 |

Before the post, by period (gross %, mean (median); null A mean):

| Set | Period | 10 min before | null A | 60 min before | null A | insider 1 min before -> 5 min after (net) |
|---|---|---|---|---|---|---|
| pooled | discovery | +0.11 (+0.00) | -0.02 | +0.19 (+0.09) | +0.05 | +2.28 (+0.42) |
| pooled | holdout | +0.12 (+0.00) | -0.00 | +0.13 (+0.13) | +0.00 | +1.91 (+1.17) |
| DOGE | discovery | +0.13 (+0.02) | -0.01 | +0.33 (+0.13) | +0.06 | +3.80 (+1.97) |
| DOGE | holdout | +0.10 (-0.02) | -0.00 | +0.07 (+0.09) | -0.02 | +2.23 (+1.59) |

F3 fade (a short on the jump side), net % by period:

| Buy -> sale | Disc. n | mean | Hold. n | mean (90%) | median | P(mean<=0) |
|---|---|---|---|---|---|---|
| 30 s -> 5 min | 52 | -2.61 | 29 | -0.01 (-0.74 to +0.76) | +0.12 | 0.484 |
| 30 s -> 15 min | 52 | -2.98 | 29 | +0.27 (-0.43 to +1.05) | +0.41 | 0.261 |
| 30 s -> 60 min | 52 | -2.95 | 29 | +0.39 (-0.30 to +1.17) | +0.21 | 0.182 |
| 60 s -> 5 min | 52 | -1.96 | 29 | -0.26 (-1.03 to +0.53) | +0.05 | 0.675 |
| 60 s -> 15 min | 52 | -2.38 | 29 | +0.11 (-0.53 to +0.79) | -0.01 | 0.373 |
| 60 s -> 60 min | 52 | -2.44 | 29 | +0.22 (-0.49 to +0.99) | +0.07 | 0.295 |
| 5 min -> 5 min | 52 | -0.78 | 29 | -0.08 (-0.40 to +0.26) | -0.35 | 0.670 |
| 5 min -> 15 min | 52 | -0.90 | 29 | +0.21 (-0.15 to +0.54) | +0.30 | 0.161 |
| 5 min -> 60 min | 52 | -0.97 | 29 | +0.22 (-0.26 to +0.65) | +0.34 | 0.210 |


### The follower, pooled (all years; net %, costs 0.30% a round trip)

| Buy -> sale | n | Mean (90%) | Median | W/o top 1% | Lost | P(mean<=0) | Null A | Lift A (90%) | P(A) | Lift B | P(B) | Stress mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 s -> 5 min (ref) | 120 | +1.22 (+0.72 to +1.74) | -0.05 | +0.95 | 51% | 0.000 | -0.32 | +1.53 (+1.03 to +2.07) | <0.0001 | +1.52 | <0.0001 | +0.81 |
| 5 s -> 15 min (ref) | 120 | +1.50 (+0.91 to +2.13) | -0.03 | +1.21 | 52% | 0.000 | -0.31 | +1.81 (+1.21 to +2.45) | <0.0001 | +1.80 | <0.0001 | +1.10 |
| 5 s -> 60 min (ref) | 120 | +1.26 (+0.62 to +1.95) | -0.04 | +0.87 | 50% | 0.000 | -0.25 | +1.50 (+0.85 to +2.22) | <0.0001 | +1.56 | <0.0001 | +0.85 |
| 30 s -> 5 min | 120 | +0.79 (+0.32 to +1.27) | -0.16 | +0.55 | 60% | 0.002 | -0.32 | +1.11 (+0.64 to +1.59) | <0.0001 | +1.09 | <0.0001 | +0.39 |
| 30 s -> 15 min | 120 | +0.96 (+0.42 to +1.53) | -0.10 | +0.70 | 57% | 0.001 | -0.32 | +1.28 (+0.73 to +1.85) | <0.0001 | +1.27 | <0.0001 | +0.56 |
| 30 s -> 60 min | 120 | +0.75 (+0.13 to +1.42) | -0.28 | +0.35 | 60% | 0.021 | -0.24 | +0.99 (+0.36 to +1.69) | <0.0001 | +1.05 | <0.0001 | +0.34 |
| 60 s -> 5 min | 120 | +0.48 (+0.10 to +0.88) | -0.21 | +0.29 | 60% | 0.016 | -0.33 | +0.82 (+0.43 to +1.21) | <0.0001 | +0.79 | <0.0001 | +0.08 |
| 60 s -> 15 min | 120 | +0.69 (+0.21 to +1.21) | -0.27 | +0.47 | 62% | 0.008 | -0.31 | +1.01 (+0.51 to +1.53) | <0.0001 | +1.00 | <0.0001 | +0.29 |
| 60 s -> 60 min | 120 | +0.51 (-0.08 to +1.18) | -0.47 | +0.13 | 68% | 0.082 | -0.25 | +0.76 (+0.15 to +1.44) | 0.0011 | +0.81 | <0.0001 | +0.11 |
| 5 min -> 5 min | 120 | -0.15 (-0.39 to +0.10) | -0.30 | -0.28 | 73% | 0.837 | -0.31 | +0.16 (-0.09 to +0.41) | <0.0001 | +0.15 | 0.0030 | -0.55 |
| 5 min -> 15 min | 120 | -0.14 (-0.47 to +0.22) | -0.45 | -0.30 | 71% | 0.751 | -0.28 | +0.14 (-0.20 to +0.51) | 0.0797 | +0.16 | 0.0252 | -0.53 |
| 5 min -> 60 min | 120 | -0.20 (-0.65 to +0.31) | -0.65 | -0.50 | 78% | 0.766 | -0.21 | +0.01 (-0.47 to +0.55) | 0.3757 | +0.10 | 0.2600 | -0.60 |

Insider (buy 1 min before, sell 5 min after): mean +2.18 (+1.63 to +2.77), median +0.70, lift A +2.50, P(A) <0.0001

- discovery: 88 events; 5 s -> 5 min +1.68; 30 s -> 5 min mean +1.28 (+0.71 to +1.90), lift A +1.60, P(A) <0.0001; 5-min move from the post +2.60, +30 s +1.10
- holdout: 32 events; 5 s -> 5 min -0.06; 30 s -> 5 min mean -0.56 (-1.26 to +0.10), lift A -0.25, P(A) 1.0000; 5-min move from the post +2.18, +30 s +2.42


### The follower, DOGE (all years; net %, costs 0.30% a round trip)

| Buy -> sale | n | Mean (90%) | Median | W/o top 1% | Lost | P(mean<=0) | Null A | Lift A (90%) | P(A) | Lift B | P(B) | Stress mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 s -> 5 min (ref) | 76 | +1.77 (+1.07 to +2.55) | +0.49 | +1.57 | 41% | 0.000 | -0.31 | +2.09 (+1.38 to +2.86) | <0.0001 | +2.08 | <0.0001 | +1.37 |
| 5 s -> 15 min (ref) | 76 | +2.17 (+1.28 to +3.11) | +0.21 | +1.92 | 46% | 0.000 | -0.30 | +2.47 (+1.58 to +3.42) | <0.0001 | +2.48 | <0.0001 | +1.76 |
| 5 s -> 60 min (ref) | 76 | +1.98 (+1.01 to +3.07) | +0.56 | +1.63 | 43% | 0.000 | -0.18 | +2.17 (+1.17 to +3.29) | <0.0001 | +2.28 | <0.0001 | +1.58 |
| 30 s -> 5 min | 76 | +1.14 (+0.47 to +1.85) | -0.07 | +0.94 | 53% | 0.002 | -0.32 | +1.45 (+0.79 to +2.17) | <0.0001 | +1.44 | <0.0001 | +0.73 |
| 30 s -> 15 min | 76 | +1.38 (+0.58 to +2.25) | -0.07 | +1.18 | 51% | 0.002 | -0.31 | +1.69 (+0.87 to +2.57) | <0.0001 | +1.69 | <0.0001 | +0.98 |
| 30 s -> 60 min | 76 | +1.25 (+0.29 to +2.33) | -0.23 | +0.87 | 55% | 0.013 | -0.18 | +1.43 (+0.45 to +2.54) | <0.0001 | +1.55 | <0.0001 | +0.84 |
| 60 s -> 5 min | 76 | +0.67 (+0.14 to +1.24) | -0.07 | +0.52 | 51% | 0.016 | -0.34 | +1.01 (+0.48 to +1.58) | <0.0001 | +0.98 | <0.0001 | +0.27 |
| 60 s -> 15 min | 76 | +1.03 (+0.30 to +1.82) | -0.31 | +0.83 | 57% | 0.010 | -0.31 | +1.34 (+0.60 to +2.14) | <0.0001 | +1.33 | <0.0001 | +0.63 |
| 60 s -> 60 min | 76 | +0.93 (+0.01 to +1.99) | -0.61 | +0.55 | 64% | 0.048 | -0.18 | +1.10 (+0.16 to +2.19) | 0.0036 | +1.23 | <0.0001 | +0.52 |
| 5 min -> 5 min | 76 | -0.10 (-0.49 to +0.32) | -0.33 | -0.20 | 66% | 0.664 | -0.30 | +0.21 (-0.18 to +0.62) | 0.0002 | +0.20 | 0.0075 | -0.49 |
| 5 min -> 15 min | 76 | -0.02 (-0.54 to +0.53) | -0.77 | -0.17 | 64% | 0.544 | -0.26 | +0.24 (-0.30 to +0.82) | 0.0725 | +0.26 | 0.0204 | -0.42 |
| 5 min -> 60 min | 76 | +0.01 (-0.68 to +0.81) | -0.84 | -0.27 | 75% | 0.509 | -0.15 | +0.16 (-0.58 to +1.01) | 0.2117 | +0.31 | 0.0914 | -0.39 |

Insider (buy 1 min before, sell 5 min after): mean +3.27 (+2.49 to +4.11), median +1.77, lift A +3.58, P(A) <0.0001

- discovery: 50 events; 5 s -> 5 min +2.77; 30 s -> 5 min mean +2.10 (+1.23 to +3.06), lift A +2.42, P(A) <0.0001; 5-min move from the post +4.16, +30 s +1.88
- holdout: 26 events; 5 s -> 5 min -0.15; 30 s -> 5 min mean -0.72 (-1.42 to -0.01), lift A -0.40, P(A) 1.0000; 5-min move from the post +2.51, +30 s +2.89


### The follower, BTC (all years; net %, costs 0.30% a round trip)

| Buy -> sale | n | Mean (90%) | Median | W/o top 1% | Lost | P(mean<=0) | Null A | Lift A (90%) | P(A) | Lift B | P(B) | Stress mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 s -> 5 min (ref) | 32 | -0.05 (-0.36 to +0.28) | -0.27 | -0.18 | 66% | 0.611 | -0.33 | +0.27 (-0.04 to +0.60) | <0.0001 | +0.23 | <0.0001 | -0.45 |
| 5 s -> 15 min (ref) | 32 | +0.03 (-0.40 to +0.46) | -0.10 | -0.09 | 62% | 0.444 | -0.32 | +0.36 (-0.08 to +0.78) | <0.0001 | +0.32 | <0.0001 | -0.37 |
| 5 s -> 60 min (ref) | 32 | -0.22 (-0.73 to +0.28) | -0.29 | -0.38 | 69% | 0.768 | -0.35 | +0.13 (-0.36 to +0.61) | 0.1948 | +0.07 | 0.3419 | -0.62 |
| 30 s -> 5 min | 32 | -0.08 (-0.41 to +0.25) | -0.18 | -0.20 | 72% | 0.651 | -0.33 | +0.25 (-0.08 to +0.58) | <0.0001 | +0.21 | 0.0002 | -0.48 |
| 30 s -> 15 min | 32 | -0.00 (-0.43 to +0.42) | -0.10 | -0.13 | 66% | 0.499 | -0.33 | +0.32 (-0.11 to +0.74) | <0.0001 | +0.29 | <0.0001 | -0.40 |
| 30 s -> 60 min | 32 | -0.29 (-0.79 to +0.21) | -0.34 | -0.45 | 72% | 0.828 | -0.35 | +0.07 (-0.42 to +0.54) | 0.3323 | +0.01 | 0.4979 | -0.69 |
| 60 s -> 5 min | 32 | -0.09 (-0.40 to +0.23) | -0.22 | -0.21 | 78% | 0.687 | -0.33 | +0.24 (-0.07 to +0.56) | <0.0001 | +0.20 | 0.0003 | -0.49 |
| 60 s -> 15 min | 32 | -0.05 (-0.44 to +0.35) | -0.16 | -0.17 | 69% | 0.575 | -0.32 | +0.27 (-0.13 to +0.66) | 0.0005 | +0.24 | 0.0022 | -0.45 |
| 60 s -> 60 min | 32 | -0.32 (-0.81 to +0.16) | -0.33 | -0.49 | 78% | 0.863 | -0.36 | +0.04 (-0.43 to +0.50) | 0.4088 | -0.03 | 0.5780 | -0.72 |
| 5 min -> 5 min | 32 | -0.22 (-0.36 to -0.09) | -0.27 | -0.27 | 88% | 0.995 | -0.29 | +0.07 (-0.07 to +0.21) | 0.0456 | +0.07 | 0.0619 | -0.62 |
| 5 min -> 15 min | 32 | -0.19 (-0.40 to +0.03) | -0.26 | -0.27 | 81% | 0.923 | -0.30 | +0.10 (-0.12 to +0.34) | 0.1102 | +0.12 | 0.0811 | -0.59 |
| 5 min -> 60 min | 32 | -0.50 (-0.86 to -0.13) | -0.44 | -0.64 | 88% | 0.986 | -0.32 | -0.18 (-0.53 to +0.17) | 0.8744 | -0.19 | 0.8725 | -0.89 |

Insider (buy 1 min before, sell 5 min after): mean -0.02 (-0.33 to +0.30), median -0.25, lift A +0.29, P(A) <0.0001

- discovery: 28 events; 5 s -> 5 min -0.09; 30 s -> 5 min mean -0.13 (-0.50 to +0.25), lift A +0.20, P(A) 0.0002; 5-min move from the post +0.21, +30 s +0.04
- holdout: 4 events; 5 s -> 5 min +0.19; 30 s -> 5 min mean +0.27 (-0.21 to +0.74), lift A +0.56, P(A) <0.0001; 5-min move from the post +0.48, +30 s +0.06


BTC barely reacts (+0.05% by 30 s, +0.25% at 5 minutes on average; the follower -0.08%), as the earlier study
(Ante 2023) also found: some of his BTC posts were bad news ("Tesla & Bitcoin", May 12, 2021: -2.5% in 5 minutes).

### The follower, GOVDOGE (all years; net %, costs 0.30% a round trip)

| Buy -> sale | n | Mean (90%) | Median | W/o top 1% | Lost | P(mean<=0) | Null A | Lift A (90%) | P(A) | Lift B | P(B) | Stress mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 s -> 5 min (ref) | 27 | -0.21 (-0.30 to -0.12) | -0.23 | -0.22 | 78% | 1.000 | -0.33 | +0.12 (+0.03 to +0.21) | 0.0220 | +0.10 | 0.0526 | -0.61 |
| 5 s -> 15 min (ref) | 27 | -0.08 (-0.21 to +0.07) | -0.24 | -0.15 | 70% | 0.832 | -0.34 | +0.26 (+0.13 to +0.41) | 0.0050 | +0.22 | 0.0206 | -0.48 |
| 5 s -> 60 min (ref) | 27 | -0.55 (-0.91 to -0.20) | -0.47 | -0.61 | 70% | 0.996 | -0.34 | -0.20 (-0.64 to +0.23) | 0.8350 | -0.22 | 0.8495 | -0.95 |
| 30 s -> 5 min | 27 | -0.18 (-0.27 to -0.08) | -0.23 | -0.20 | 74% | 0.999 | -0.32 | +0.15 (+0.05 to +0.25) | 0.0037 | +0.13 | 0.0198 | -0.57 |
| 30 s -> 15 min | 27 | -0.07 (-0.24 to +0.15) | -0.20 | -0.17 | 74% | 0.735 | -0.33 | +0.27 (+0.09 to +0.47) | 0.0037 | +0.23 | 0.0172 | -0.47 |
| 30 s -> 60 min | 27 | -0.55 (-0.93 to -0.18) | -0.33 | -0.62 | 67% | 0.994 | -0.34 | -0.21 (-0.66 to +0.24) | 0.8430 | -0.23 | 0.8604 | -0.95 |
| 60 s -> 5 min | 27 | -0.18 (-0.28 to -0.09) | -0.26 | -0.21 | 85% | 0.999 | -0.31 | +0.13 (+0.04 to +0.22) | 0.0112 | +0.12 | 0.0232 | -0.58 |
| 60 s -> 15 min | 27 | -0.09 (-0.28 to +0.14) | -0.33 | -0.20 | 70% | 0.779 | -0.32 | +0.23 (+0.05 to +0.45) | 0.0083 | +0.21 | 0.0249 | -0.49 |
| 60 s -> 60 min | 27 | -0.60 (-0.99 to -0.22) | -0.29 | -0.67 | 67% | 0.996 | -0.35 | -0.25 (-0.70 to +0.21) | 0.8850 | -0.27 | 0.8999 | -0.99 |
| 5 min -> 5 min | 27 | -0.29 (-0.39 to -0.18) | -0.34 | -0.31 | 85% | 1.000 | -0.34 | +0.05 (-0.06 to +0.16) | 0.2191 | +0.01 | 0.4333 | -0.69 |
| 5 min -> 15 min | 27 | -0.22 (-0.40 to -0.02) | -0.24 | -0.27 | 78% | 0.962 | -0.32 | +0.10 (-0.09 to +0.29) | 0.1496 | +0.08 | 0.2192 | -0.62 |
| 5 min -> 60 min | 27 | -0.74 (-1.16 to -0.31) | -0.58 | -0.82 | 74% | 0.999 | -0.33 | -0.40 (-0.90 to +0.09) | 0.9796 | -0.41 | 0.9672 | -1.13 |

Insider (buy 1 min before, sell 5 min after): mean -0.14 (-0.24 to -0.05), median -0.16, lift A +0.19, P(A) 0.0007

- holdout: 27 events; 5 s -> 5 min -0.21; 30 s -> 5 min mean -0.18 (-0.27 to -0.08), lift A +0.15, P(A) 0.0037; 5-min move from the post +0.17, +30 s +0.07


ETH (9 events) and SHIB (3) are in results.json; too few to read.

### The move already under way (gross %)

| Set | 10 min before: events mean (median) | null A | null B | 60 min before: events mean (median) | null A |
|---|---|---|---|---|---|
| pooled | +0.11 (+0.00) | -0.01 | +0.11 | +0.18 (+0.09) | +0.04 |
| DOGE | +0.12 (+0.00) | -0.01 | +0.13 | +0.24 (+0.10) | +0.03 |
| BTC | +0.13 (+0.08) | -0.02 | +0.10 | +0.11 (+0.09) | +0.05 |
| GOVDOGE | -0.05 (+0.02) | +0.02 | -0.01 | -0.13 (-0.03) | -0.09 |


### Verdict on the follower (bar P < 0.0004)

| Set | Cell | n | Mean | P(mean<=0) | Lift A | P(A) | W/o top 1% | Passes |
|---|---|---|---|---|---|---|---|---|
| pooled | buy30s_sell5m | 120 | +0.79 | 0.002 | +1.11 | <0.0001 | +0.55 | no |
| pooled | buy30s_sell15m | 120 | +0.96 | 0.001 | +1.28 | <0.0001 | +0.70 | no |
| pooled | buy30s_sell60m | 120 | +0.75 | 0.021 | +0.99 | <0.0001 | +0.35 | no |
| pooled | buy60s_sell5m | 120 | +0.48 | 0.016 | +0.82 | <0.0001 | +0.29 | no |
| pooled | buy60s_sell15m | 120 | +0.69 | 0.008 | +1.01 | <0.0001 | +0.47 | no |
| pooled | buy60s_sell60m | 120 | +0.51 | 0.082 | +0.76 | 0.0011 | +0.13 | no |
| pooled | buy300s_sell5m | 120 | -0.15 | 0.837 | +0.16 | <0.0001 | -0.28 | no |
| pooled | buy300s_sell15m | 120 | -0.14 | 0.751 | +0.14 | 0.0797 | -0.30 | no |
| pooled | buy300s_sell60m | 120 | -0.20 | 0.766 | +0.01 | 0.3757 | -0.50 | no |
| DOGE | buy30s_sell5m | 76 | +1.14 | 0.002 | +1.45 | <0.0001 | +0.94 | no |
| DOGE | buy30s_sell15m | 76 | +1.38 | 0.002 | +1.69 | <0.0001 | +1.18 | no |
| DOGE | buy30s_sell60m | 76 | +1.25 | 0.013 | +1.43 | <0.0001 | +0.87 | no |
| DOGE | buy60s_sell5m | 76 | +0.67 | 0.016 | +1.01 | <0.0001 | +0.52 | no |
| DOGE | buy60s_sell15m | 76 | +1.03 | 0.010 | +1.34 | <0.0001 | +0.83 | no |
| DOGE | buy60s_sell60m | 76 | +0.93 | 0.048 | +1.10 | 0.0036 | +0.55 | no |
| DOGE | buy300s_sell5m | 76 | -0.10 | 0.664 | +0.21 | 0.0002 | -0.20 | no |
| DOGE | buy300s_sell15m | 76 | -0.02 | 0.544 | +0.24 | 0.0725 | -0.17 | no |
| DOGE | buy300s_sell60m | 76 | +0.01 | 0.509 | +0.16 | 0.2117 | -0.27 | no |
| BTC | buy30s_sell5m | 32 | -0.08 | 0.651 | +0.25 | <0.0001 | -0.20 | no |
| BTC | buy30s_sell15m | 32 | -0.00 | 0.499 | +0.32 | <0.0001 | -0.13 | no |
| BTC | buy30s_sell60m | 32 | -0.29 | 0.828 | +0.07 | 0.3323 | -0.45 | no |
| BTC | buy60s_sell5m | 32 | -0.09 | 0.687 | +0.24 | <0.0001 | -0.21 | no |
| BTC | buy60s_sell15m | 32 | -0.05 | 0.575 | +0.27 | 0.0005 | -0.17 | no |
| BTC | buy60s_sell60m | 32 | -0.32 | 0.863 | +0.04 | 0.4088 | -0.49 | no |
| BTC | buy300s_sell5m | 32 | -0.22 | 0.995 | +0.07 | 0.0456 | -0.27 | no |
| BTC | buy300s_sell15m | 32 | -0.19 | 0.923 | +0.10 | 0.1102 | -0.27 | no |
| BTC | buy300s_sell60m | 32 | -0.50 | 0.986 | -0.18 | 0.8744 | -0.64 | no |


### Filters (pooled coin events): buy 30 s -> sell 5 min

| Filter | Side | Discovery n | mean | lift A | P(A) | Holdout n | mean | lift A | P(A) | All n | mean | lift A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1_fresh | kept | 49 | +1.05 | +1.36 | <0.0001 | 27 | -0.45 | -0.14 | 0.9822 | 76 | +0.52 | +0.82 |
| F1_fresh | other | 39 | +1.57 | +1.91 | <0.0001 | 5 | -1.15 | -0.82 | 1.0000 | 44 | +1.26 | +1.60 |
| F2_flat | kept | 44 | +0.91 | +1.22 | <0.0001 | 14 | -0.42 | -0.11 | 0.8759 | 58 | +0.59 | +0.90 |
| F2_flat | other | 44 | +1.65 | +1.98 | <0.0001 | 18 | -0.67 | -0.36 | 1.0000 | 62 | +0.98 | +1.30 |
| F3_jump | kept | 52 | +2.00 | +2.32 | <0.0001 | 29 | -0.59 | -0.29 | 1.0000 | 81 | +1.07 | +1.39 |
| F3_jump | other | 36 | +0.24 | +0.56 | <0.0001 | 3 | -0.26 | +0.13 | 0.0822 | 39 | +0.20 | +0.52 |
| F4_usday | kept | 43 | +0.79 | +1.12 | <0.0001 | 14 | -0.78 | -0.43 | 1.0000 | 57 | +0.41 | +0.74 |
| F4_usday | other | 45 | +1.74 | +2.06 | <0.0001 | 18 | -0.38 | -0.10 | 0.9969 | 63 | +1.14 | +1.44 |
| F5_post | kept | 29 | +3.62 | +3.93 | <0.0001 | 8 | -2.04 | -1.74 | 1.0000 | 37 | +2.40 | +2.71 |
| F5_post | other | 59 | +0.13 | +0.45 | <0.0001 | 24 | -0.07 | +0.25 | <0.0001 | 83 | +0.07 | +0.40 |

F3 fade (short the jump), discovery / holdout / all, 30 s -> 5 min: -2.61 (P(A) 1.0000) / -0.01 (P(A) <0.0001) / -1.68 (P(A) 1.0000)

Qualifiers on discovery (P(A) < 0.00051, mean > 0, w/o top 1% > 0, 20+ events): 51; holdout mean > 0: 3; holds (holdout P(A) < 0.00098 and mean > 0): 2

| Filter | Side | Cell | Holdout n | Mean (90%) | Median | W/o top 1% | P(mean<=0) | Lift A (90%) | P(A) | Holds |
|---|---|---|---|---|---|---|---|---|---|---|
| F3_jump | other | buy30s_sell15m | 3 | +0.22 (-0.18 to +0.62) | +0.29 | -0.06 | 0.256 | +0.60 (+0.17 to +1.03) | <0.0001 | yes |
| F4_usday | other | buy60s_sell5m | 18 | +0.06 (-1.09 to +1.07) | -0.18 | -0.40 | 0.492 | +0.35 (-0.79 to +1.34) | <0.0001 | yes |
| F4_usday | other | buy60s_sell60m | 18 | +0.07 (-0.87 to +0.90) | -0.12 | -0.22 | 0.451 | +0.34 (-0.52 to +1.15) | 0.0314 | no |


Reading the filter table:
- In 2017-21 nearly every slice of posts beat random times, so 51 of the 99 filter variants qualified: that says the
  posts moved the price then, not that a filter picked better posts (the kept and the other side often both pass).
- In 2022-25, 29 of the 32 coin posts jumped in their first 20 s (59% in 2017-21), so "jump vs no jump" no longer
  splits anything. Shorting the jump (the fade, for information: spot can't short) about broke even (-0.01% at
  30 s -> 5 min; +0.27% and +0.39% at 15 and 60 min, P(mean <= 0) 0.26 and 0.18).
- The two that "held" are noise: +0.06% a trade on 18 night posts (median -0.18%, without its best trade -0.40%,
  P(mean <= 0) 0.49, -0.34% with the stress costs) and +0.22% on 3 posts without a jump (-0.18% with stress costs).
- The same weakness shows elsewhere: replies in 2022-25 lost -0.07% a trade yet "beat random times" at P < 0.0001
  (random times lose the 0.30% costs with almost no spread).

## Honesty

- **Variants:** 126 tested (the follower: 3 sets x 9 timings; the filters: 5 x 2 sides x 9 timings + the fade's 9).
  Reported but not tested: the 5 s bot, the insider, the stress costs, ETH, SHIB and the GOVDOGE placebo.
- **The filter test was too easy, and I only saw it after the run.** The plan's P for a filter compares the posts'
  returns with random times. Posts move the price far more than random times in both directions, so P was tiny for
  almost any slice of posts (often under 0.0001 while the day-resampled interval of the same lift ran from below zero
  to above it). That let 51 variants qualify and 2 "hold" on +0.06% and +0.22% a trade. The day-resampled P(mean <= 0)
  (0.49 and 0.26) is the honest read. The follower's own verdict used both and isn't affected. The registered result
  is reported as it came out; the answer above says why it isn't an edge.
- **Changes after the plan** (none changes a verdict). Added after the first full run: the per-year +5 s move,
  share and 5 s bot; the by-period tables (follower, before the post, fade); the filter table's list of holdout
  results. Not in the plan but coded before the first run: the half-move time and the "5-minute move up" speed rows.
  "Name vs hint" from the brief was replaced by "post vs reply" in the plan itself (the file can't show a hint). The holdout is 3.4 years, not "the latest year or two", fixed in the plan from counts
  alone. Null B wanted 2,000 random times a coin-month; DOGE in April 2020 had only 970 with a trade in every 2 minutes
  they need.
- **Survivorship:** posts deleted before the dataset was made (early 2025) are missing, and image-only posts (e.g. a
  photo post of Jan 28, 2021 with no words) can't be read. Deleted or picture posts that pumped would make 2021 look
  better still; they wouldn't change 2022-25, where the problem is speed, not choice.
- **Not out of sample in the strict sense:** the holdout was fixed before scoring, but everyone has known since 2021
  that his posts move DOGE; what this study adds is the timing.

## Limits

- **Fills.** The follower gets the last trade price at the moment it buys. In the first seconds after a post the
  order book thins and prices jump: real fills at 30 s would be worse, never better. Only a 0.05% slippage was
  allowed (0.25% in the stress line).
- **Who can trade it.** Binance's spot market is closed to some countries (its API answers HTTP 451 from this
  machine). On a smaller exchange the costs are higher.
- **The follower buys every post.** A reader who skipped bad-news posts (the BTC ones) would do a little better on
  BTC; DOGE posts were almost all friendly, so this changes little for DOGE.
- **Small samples.** 120 coin posts, 32 since 2022 (26 DOGE). The intervals are wide; the sign since 2022 is not in
  doubt for the 15 and 60 minute sales (P(mean <= 0) 0.99 and 1.00 for DOGE).
- **The post data ends May 8, 2025.** No public dataset with post text covers 2026, so the newest posts and the
  optional pump.fun part (coins launched minutes after a post and named after its words, Aug - Oct 2026) couldn't be
  studied. The Polymarket tweet-count archive covers 2026 but holds counts only.

## A paper test?

Not proposed: nothing holds once the noise is counted, and the chances are rare (3 DOGE posts in 2024, none in the
first months of 2025), so 30 trades would take years. If the owner still wants one, the cheap form is: a recorder that
notes each Elon post naming a coin, the moment our machine first sees it, and the Binance price at +5 s, +30 s, +60 s,
+5, +15 and +60 minutes (no trade, no account); registered first, read at 30 posts, the same 0.30% round trip, GO
only if the 60 s -> 5 min night posts' mean is above zero with a day-resampled P(mean <= 0) under 0.05. The hard part
is a live, keyless feed of his posts: there isn't an obvious one, and X's own API needs a key.

## Exposure

No memecoin data, no BOOST-rule result and nothing from the bot's journal was opened; the pump.fun part was skipped.
Nothing to log in research/EXPOSURE_LOG.md.

## Sources

- **Posts:** Hugging Face dataset `fdaudens/musk-tweets`, file `elonmusk_data_fixed - Sheet1.csv`
  (https://huggingface.co/datasets/fdaudens/musk-tweets; public, no login): 76,866 @elonmusk posts, 2013-03-08 to
  2025-05-08, each with its link. Times from the post id (X ids carry the creation time to the millisecond).
- **Cross-check of the posts:** Zenodo record 14836471 (https://zenodo.org/records/14836471), "The Complete
  Musk_comprehensive" CSV: 60,567 posts 2010-06 to 2025-01, times to the minute.
- **Prices:** Binance spot 1-second candles, https://data.binance.vision/data/spot/monthly/klines/{PAIR}/1s/
  (DOGEUSDT, BTCUSDT, ETHUSDT, SHIBUSDT). Binance's live API isn't needed (and answers HTTP 451 here).
- **Looked at, not used:** Kaggle's tweet datasets (a login is needed to download); the Polymarket tweet-count
  archive `dizpers/polymarket-elon-musk-tweet-markets` (https://huggingface.co/datasets/dizpers/polymarket-elon-musk-tweet-markets;
  2026 counts, no post text); other Hugging Face sets (small samples or not tweets); Zenodo 5336610 (crypto-word
  tweets of many accounts, 2021, pre-processed).
- **Earlier work:** Ante (2023), "How Elon Musk's Twitter activity moves cryptocurrency markets", Technological
  Forecasting and Social Change 186, https://doi.org/10.1016/j.techfore.2022.122112
  (https://ideas.repec.org/a/eee/tefoso/v186y2023ipas0040162522006333.html): 47 crypto events, significant
  abnormal returns on average only for DOGE posts; its working paper put "One word: Doge" at about +8% in 5 minutes
  (https://decrypt.co/56598/study-shows-elon-musk-influences-bitcoin-and-dogecoin-prices).


## Files

- `PLAN.md`: the plan, fixed before any return (committed first).
- `events.py`: posts -> `posts.csv` (every post naming a coin: id, time, coin, type, event flags; no text).
- `fetch_prices.py`: the 1-second candles for the months needed -> a compact store (scratch, then deleted).
- `score.py`: the path, the speed, the follower, the nulls, the filters, the years -> `events_scored.csv` (one row
  an event: flags and returns, no text) and `results.json` (every number above).
- `report.py`: `results.json` -> the tables above.

Rerun (about 40 minutes, mostly downloads; ~8 GB fetched one month at a time, ~0.5 GB kept):

    S=<scratch>; mkdir -p $S/dl_posts $S/work
    curl -L -o $S/dl_posts/musk.csv \
      "https://huggingface.co/datasets/fdaudens/musk-tweets/resolve/main/elonmusk_data_fixed%20-%20Sheet1.csv"
    cd research/quant/round5/news
    python -I events.py $S/dl_posts/musk.csv posts.csv
    python -I fetch_prices.py --posts posts.csv --work $S/work --store $S/store
    python -I score.py --posts posts.csv --store $S/store --out-events events_scored.csv --out-json results.json
    python -I report.py results.json
