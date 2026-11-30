# Buying when a big exchange announces a listing: does a fast follower make money? (Nov 30, 2026)

## The answer

1. **On paper, yes, but only for a bot that buys within about 1 second of Binance's post.** When Binance announced a
   new listing, the coin jumped on Gate, where it already traded. Buying there 1 second after Binance's post and
   selling 5 minutes later made **+34% a trade** on average in Dec 2023 - Nov 2026 (half the trades made more than
   +12%; 16% lost; 68 listings). That passed the bar fixed in advance. 21 of the 252 versions passed, and **every one
   buys 1 second after the post.**
2. **Two seconds later most of it is gone, and the race keeps getting faster.** In 2025-26 half or more of the
   5-minute jump was done 2-3 seconds after Binance's post. A professional news feed only had it 2.6-3.6 s after. A bot
   exactly as fast as that feed made **+2.7% a trade without 2024's meme mania, and most of its trades lost** (median
   -1.5%); in 2026 it made +0.2% (median -4.9%, 13 listings). In 2021-23 the same feed-speed bot made +18%.
3. **Upbit and Coinbase: too fast to follow.** One second after a fast feed had Upbit's post (the feed is about
   1.4 s behind Upbit), **81% of the 5-minute move was done** (56% in 2021-23). Buying 5 s later: +1.2% a trade on
   average, but 60% of trades lost (median -2.0%); failed. Coinbase: -0.9% a trade. One odd pass: Upbit coins
   bought on Binance's perpetual futures 1 s after the feed, +5.7% a trade, but most trades lost (median -1.6%); it
   lives on a few 2025 jumps where the futures price lagged the spot price for a second.
4. **No leak to trade.** In the hour before the post, prices rose only +0.4% (Binance) to +0.7% (Upbit), against
   +0.05-0.2% at random times. Chances: about 7 a month (Upbit 4.5, Binance 1.9 with an earlier venue, Coinbase 0.8).
5. **Against our other options:** the memecoin rule loses about -5% a trade; staking SOL pays about 5% a year;
   holding BTC made +59% over the same three years. The listing money is real, but it goes to sub-second bots with
   exchange accounts and servers next to the exchange. A bot that hears the news from a feed, like ours would,
   arrives after the jump.

What it means for the owner: "Binance lists it, the coin pumps" is true, and bigger than Elon's posts (+37% in 5
minutes on Gate, on average). But the jump starts 1-2 seconds after the post. Whoever reads Binance's site first
and fires an order at another exchange within a second takes it; everyone else buys from them. The test passed
only for that first second, which a home bot reading a public feed can't reach, and in 2026 the winners' edge was
already shrinking (+10% at 1 s, about zero at 3 s).

Next action for you: none. (If you ever want to know how fast your own machine sees Binance's posts, a no-trade
recorder is sketched at the end; it would take a year or more to read.)

## How it was done

1. **Announcements, with times to the millisecond.**
   - **Upbit:** every Upbit notice that Tree of Alpha's public news feed caught since July 2020, with the
     millisecond it arrived (Upbit's own notice board answers 403 to this machine). Checked on 95 notices from
     2024-25 whose Upbit posting time is public: the feed was a median **1.4 s** behind Upbit (0.8-2.6 s; never
     ahead). Upbit re-stamps a notice when it is edited (one posted at 18:00:06 KST shows 21:55 after an edit), and
     some notices go up at exactly :00 seconds (scheduled), so the first sighting is used, never the edited time.
     So Upbit's "T" here is the moment a fast public feed had the post. 11 listings the feed missed in
     2024-26 came from a third-party table (its time + 1.4 s; it agreed with the feed to a median 1.3 s).
   - **Binance:** Binance's own article list ("New Cryptocurrency Listing", 2,306 articles) with each article's
     release time in ms. The feed saw the articles a median 0.4-4.4 s after that time (by year), never more than
     0.5 s before, so the release time is not backdated. The third-party table matches it to the second on 42 of 42.
   - **Coinbase:** the feed's Coinbase source ("launching on Coinbase Pro", 2020-21; "Roadmap: X Added", 2023-25).
     There's no way to check these times, and the source stops in June 2025. The prices say the feed was late
     here: in Dec 2023 - 2025 the coin was already up 3.8% in the minute before the feed's time.
2. **Which posts count.** A coin added to a market (Upbit: KRW, BTC or USDT; Binance: a spot listing, including
   Launchpool and HODLer Airdrops; Coinbase: a launch or roadmap addition). Stablecoins are left out. One event per
   exchange and coin per 7 days. If a second exchange names the same coin within an hour, that event is dropped.
3. **Prices.** Upbit and Coinbase coins: Binance's spot pair (1-second candles); if Binance had only the perpetual
   future, the perpetual (every trade). Binance's own listings: the coin's price on Gate (every trade), else Bybit.
   The coin had to be trading there 24 hours before T and in the 10 minutes before T. 480 of the 931 events were
   scored; 444 had no such venue or a stale price, and 7 were excluded by the blinding rule.
4. **The follower.** Buys at T + 1, 5, 15, 30, 60 or 300 s at the first trade after that moment. Sells 5, 15 or
   60 minutes later. Costs per side: a 0.10% fee (0.05% on perpetuals), plus slippage by the coin's daily volume:
   0.05% for $100 M+, 0.10% for $10-100 M, 0.20% for $1-10 M, 0.50% below. Slippage is tripled for a fill in the
   first minute after T and doubled up to 5 minutes. Example: a $5 M-a-day coin bought at T + 5 s and sold 5
   minutes later pays about 1.0% round trip.
5. **Nulls.** The same coin at 20 random times 3-24 hours before the post, traded the same way.
6. **The split and the bar (fixed in PLAN.md before any price was read).** Fit on Jan 2021 - Nov 2023 (178
   events), score Dec 2023 - Nov 2026 once (257 events). 252 versions: 3 exchanges and all together, times 18
   buy/sell timings, plus 5 filters (coin size, already pumped, Korean daytime, Korean-won market, perpetual vs
   spot) on both sides. A version passes only if, on the holdout: mean above zero with P < 0.05/252 (bootstrap over
   whole weeks), still above zero without its best 1% of trades, 20+ trades, beating random times; and a positive
   mean in 2021-23. 2020 is shown by year only.

## Results

### Events scored

| Exchange | 2020 | discovery | holdout | events a month, discovery | events a month, holdout |
|---|---|---|---|---|---|
| Upbit | 19 | 49 | 162 | 1.4 | 4.5 |
| Binance | 17 | 88 | 68 | 2.5 | 1.9 |
| Coinbase | 9 | 41 | 27 | 1.2 | 0.8 |
| All | 45 | 178 | 257 | 5.1 | 7.1 |

Dropped (of 931): no venue with the coin 305, a venue but not trading 24 h before T 129, a stale price 10, the
blinding rule 7. Events with both a Binance spot pair and a perpetual (F5): 57 in discovery, 129 in the holdout.

### The path: price vs just before the announcement (gross %, mean (90%), median; null A = random times)


discovery 2021 - Nov 2023

| From T | Upbit mean (90%) | median | null | Binance mean (90%) | median | null | Coinbase mean (90%) | median | null |
|---|---|---|---|---|---|---|---|---|---|
| -60 min | -1.01 (-1.64 to -0.47) | -0.49 | -0.10 | -2.19 (-3.04 to -1.34) | -1.31 | +0.31 | -3.92 (-6.46 to -1.56) | -2.02 | +0.01 |
| -10 min | -0.18 (-0.34 to -0.03) | -0.03 | -0.02 | -1.01 (-1.52 to -0.58) | -0.55 | +0.12 | -1.21 (-2.73 to -0.00) | -0.44 | -0.00 |
| -1 min | -0.01 (-0.08 to +0.05) | +0.00 | -0.01 | -0.13 (-0.27 to +0.00) | -0.00 | +0.01 | -0.20 (-0.48 to +0.02) | +0.00 | +0.02 |
| +1 s | +10.57 (+8.61 to +12.87) | +8.42 | +0.00 | +5.07 (+3.76 to +6.45) | +1.12 | +0.00 | +6.68 (+4.43 to +9.30) | +4.86 | +0.00 |
| +5 s | +12.85 (+10.10 to +16.11) | +9.47 | -0.00 | +16.16 (+13.23 to +19.28) | +12.40 | +0.01 | +8.13 (+5.84 to +10.68) | +5.99 | +0.00 |
| +15 s | +14.72 (+11.54 to +18.39) | +10.88 | -0.00 | +21.45 (+17.29 to +26.00) | +16.29 | +0.01 | +9.96 (+7.49 to +12.63) | +7.66 | -0.00 |
| +30 s | +16.72 (+12.61 to +21.38) | +10.08 | -0.00 | +26.73 (+21.42 to +32.80) | +20.00 | +0.01 | +11.50 (+8.58 to +14.62) | +8.54 | -0.00 |
| +60 s | +18.63 (+13.81 to +23.94) | +10.70 | -0.01 | +31.98 (+26.27 to +38.78) | +24.36 | +0.04 | +11.52 (+8.40 to +14.59) | +9.55 | -0.01 |
| +2 min | +18.17 (+13.62 to +22.97) | +11.58 | -0.00 | +35.72 (+28.76 to +44.08) | +26.69 | +0.06 | +12.57 (+8.45 to +16.51) | +10.70 | -0.01 |
| +5 min | +18.94 (+13.38 to +24.80) | +10.69 | +0.00 | +37.92 (+30.56 to +46.73) | +27.23 | +0.05 | +12.13 (+7.32 to +16.51) | +8.22 | -0.02 |
| +15 min | +19.28 (+13.00 to +25.81) | +9.36 | +0.02 | +31.17 (+26.32 to +36.57) | +22.63 | +0.04 | +12.96 (+8.07 to +17.40) | +9.59 | -0.07 |
| +60 min | +18.53 (+12.51 to +24.81) | +10.98 | +0.10 | +33.70 (+27.95 to +40.10) | +24.73 | -0.13 | +12.52 (+7.13 to +17.48) | +8.11 | -0.07 |

n: Upbit 49, Binance 88, Coinbase 41

holdout Dec 2023 - Nov 2026

| From T | Upbit mean (90%) | median | null | Binance mean (90%) | median | null | Coinbase mean (90%) | median | null |
|---|---|---|---|---|---|---|---|---|---|
| -60 min | -0.69 (-1.22 to -0.21) | +0.01 | -0.05 | -0.35 (-0.97 to +0.29) | -0.18 | -0.19 | -4.27 (-6.72 to -2.16) | -2.35 | +0.07 |
| -10 min | -0.19 (-0.37 to -0.04) | -0.11 | -0.01 | -0.03 (-0.30 to +0.25) | -0.06 | -0.02 | -3.42 (-6.04 to -1.48) | -0.98 | -0.02 |
| -1 min | -0.03 (-0.08 to +0.01) | -0.03 | -0.00 | -0.02 (-0.09 to +0.06) | +0.00 | -0.01 | -3.70 (-6.15 to -1.84) | -0.57 | -0.01 |
| +1 s | +19.76 (+17.19 to +22.54) | +15.47 | -0.00 | +0.96 (+0.32 to +1.75) | +0.14 | -0.00 | +3.49 (+0.51 to +6.31) | +1.38 | -0.00 |
| +5 s | +20.97 (+18.05 to +24.15) | +15.25 | +0.00 | +15.26 (+12.12 to +18.74) | +11.46 | -0.01 | +4.55 (+0.50 to +8.83) | +4.58 | -0.00 |
| +15 s | +20.45 (+17.41 to +23.82) | +13.60 | +0.00 | +19.86 (+15.07 to +25.38) | +11.34 | -0.00 | +3.54 (-0.70 to +8.21) | +1.38 | +0.00 |
| +30 s | +22.96 (+19.20 to +27.29) | +13.85 | +0.00 | +20.92 (+16.66 to +25.58) | +13.23 | -0.01 | +4.97 (-0.24 to +11.09) | +0.46 | -0.00 |
| +60 s | +24.80 (+20.19 to +30.10) | +13.70 | -0.01 | +28.57 (+20.53 to +37.44) | +15.32 | -0.01 | +5.04 (-1.00 to +11.65) | +0.60 | -0.01 |
| +2 min | +24.80 (+20.05 to +30.30) | +12.56 | -0.01 | +34.56 (+22.35 to +48.92) | +14.61 | -0.01 | +4.57 (-1.23 to +11.19) | +0.44 | -0.02 |
| +5 min | +24.49 (+19.58 to +30.33) | +13.57 | +0.01 | +37.12 (+21.35 to +58.33) | +13.44 | -0.00 | +4.32 (-0.91 to +10.00) | +1.01 | -0.05 |
| +15 min | +24.36 (+19.62 to +30.03) | +12.65 | +0.04 | +49.12 (+23.52 to +88.46) | +18.55 | +0.07 | +4.81 (-1.42 to +11.99) | +0.50 | +0.03 |
| +60 min | +23.31 (+19.09 to +28.32) | +13.83 | +0.13 | +52.00 (+25.74 to +92.10) | +17.78 | +0.30 | +5.67 (-1.48 to +14.18) | +0.23 | -0.01 |

n: Upbit 162, Binance 68, Coinbase 27

### How fast: the share of the 5-minute move done by each delay (ratio of means, 90%)

| Exchange | Period | n | 5-min move | by +1 s | by +5 s | by +15 s | by +30 s | by +60 s | clear jumps n | their 5-min move | half the move in (median s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Upbit | 2020 | 19 | +4.71 | 60% (45 to 95) | 66% (50 to 105) | 102% (72 to 174) | 111% (82 to 178) | 114% (83 to 177) | 16 | +5.70 | 0.0 |
| Upbit | discovery 2021 - Nov 2023 | 49 | +18.94 | 56% (40 to 80) | 68% (49 to 96) | 78% (59 to 105) | 88% (69 to 113) | 98% (80 to 121) | 49 | +18.94 | 0.0 |
| Upbit | holdout Dec 2023 - Nov 2026 | 162 | +24.49 | 81% (70 to 94) | 86% (75 to 99) | 84% (75 to 94) | 94% (86 to 103) | 101% (96 to 107) | 150 | +26.54 | 0.0 |
| Binance | 2020 | 17 | +21.32 | 63% (30 to 104) | 65% (33 to 105) | 67% (36 to 107) | 74% (40 to 114) | 76% (55 to 95) | 14 | +20.66 | 8.5 |
| Binance | discovery 2021 - Nov 2023 | 88 | +37.92 | 13% (9 to 19) | 43% (34 to 53) | 57% (47 to 68) | 70% (61 to 81) | 84% (76 to 93) | 88 | +37.92 | 5.0 |
| Binance | holdout Dec 2023 - Nov 2026 | 68 | +37.12 | 3% (1 to 6) | 41% (26 to 68) | 54% (35 to 86) | 56% (39 to 86) | 77% (56 to 110) | 60 | +42.36 | 3.0 |
| Coinbase | 2020 | 9 | +12.84 | 41% (21 to 74) | 42% (21 to 76) | 48% (27 to 79) | 65% (33 to 117) | 88% (62 to 133) | 9 | +12.84 | 17.0 |
| Coinbase | discovery 2021 - Nov 2023 | 41 | +12.13 | 55% (39 to 80) | 67% (49 to 99) | 82% (65 to 118) | 95% (79 to 128) | 95% (83 to 120) | 38 | +13.63 | 1.0 |
| Coinbase | holdout Dec 2023 - Nov 2026 | 27 | +4.32 | 81% (-87 to 268) | 105% (-78 to 284) | 82% (26 to 124) | 115% (22 to 181) | 117% (81 to 146) | 14 | +11.63 | 0.0 |
| All | 2020 | 45 | +12.61 | 58% (37 to 85) | 60% (39 to 87) | 69% (49 to 95) | 78% (57 to 104) | 84% (71 to 97) | 39 | +12.72 | 1.0 |
| All | discovery 2021 - Nov 2023 | 178 | +26.75 | 26% (21 to 33) | 50% (42 to 60) | 63% (55 to 73) | 76% (68 to 86) | 88% (81 to 96) | 175 | +27.33 | 4.0 |
| All | holdout Dec 2023 - Nov 2026 | 257 | +25.71 | 51% (40 to 64) | 69% (56 to 84) | 72% (59 to 87) | 80% (67 to 94) | 92% (80 to 105) | 224 | +29.85 | 0.0 |

Read it as: for Upbit, T is a fast feed's arrival, about 1.4 s after Upbit's own post, and 1 s after that 81% of
the 5-minute move was already in the price (56% in 2021-23). For Binance, T is Binance's own posting time: in the
holdout only 3% of the move came in the first second and 41% by 5 s (the post-hoc table below goes second by
second). Coinbase's T is late (the coin rose 3.8% in the minute before it), so its shares mean little.

### Over the years (net % a trade; follower sells 5 minutes after buying)

| Exchange | Year | n | 5-min move mean (median) | +1 s move | +5 s move | share by +5 s | share by +30 s | instant bot | buy +5 s | buy +30 s | insider (T-60 s) | run-up last hour |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Upbit | 2020 | 19 | +4.71 (+3.32) | +2.82 | +3.12 | 66% | 111% | +0.79 | +0.37 | -1.41 | +4.44 | +2.19 |
| Upbit | 2021 | 19 | +33.50 (+30.20) | +11.38 | +16.19 | 48% | 74% | +21.07 | +14.43 | +5.14 | +32.57 | +1.89 |
| Upbit | 2022 | 12 | +10.41 (+9.47) | +12.61 | +13.07 | 126% | 125% | -3.93 | -3.27 | -2.80 | +9.78 | +0.38 |
| Upbit | 2023 | 19 | +15.04 (+7.29) | +10.29 | +11.50 | 76% | 107% | +2.89 | +0.92 | -2.24 | +14.18 | +0.56 |
| Upbit | 2024 | 35 | +9.07 (+6.94) | +9.54 | +9.25 | 102% | 106% | -0.04 | -0.61 | +0.59 | +8.54 | +0.18 |
| Upbit | 2025 | 76 | +33.81 (+18.24) | +25.82 | +27.94 | 83% | 92% | +6.38 | +2.32 | +0.12 | +33.01 | +0.30 |
| Upbit | 2026 | 50 | +19.22 (+14.61) | +17.20 | +17.95 | 93% | 95% | +0.61 | +0.10 | -0.34 | +18.38 | +2.23 |
| Binance | 2020 | 17 | +21.32 (+13.11) | +13.42 | +13.80 | 65% | 74% | +7.53 | +6.07 | +4.47 | +19.31 | +0.39 |
| Binance | 2021 | 65 | +39.70 (+27.96) | +6.31 | +16.85 | 42% | 71% | +31.87 | +18.79 | +7.30 | +37.81 | +3.28 |
| Binance | 2022 | 13 | +22.58 (+19.08) | +2.74 | +13.89 | 62% | 89% | +18.27 | +6.94 | +2.52 | +21.19 | -0.18 |
| Binance | 2023 | 12 | +39.06 (+26.62) | +0.13 | +13.08 | 33% | 58% | +36.36 | +20.53 | +11.85 | +37.54 | +1.09 |
| Binance | 2024 | 21 | +74.37 (+16.91) | +2.18 | +14.05 | 19% | 37% | +70.44 | +43.55 | +26.16 | +71.93 | -0.03 |
| Binance | 2025 | 32 | +24.96 (+17.06) | +0.45 | +19.05 | 76% | 85% | +22.90 | +4.17 | +2.15 | +23.77 | +0.41 |
| Binance | 2026 | 13 | +12.12 (+5.68) | +0.32 | +9.41 | 78% | 93% | +9.98 | +0.87 | -0.86 | +10.94 | +0.78 |
| Coinbase | 2020 | 9 | +12.84 (+7.17) | +5.32 | +5.36 | 42% | 65% | +7.51 | +6.08 | +1.73 | +12.15 | +0.94 |
| Coinbase | 2021 | 35 | +13.41 (+12.06) | +6.77 | +8.28 | 62% | 92% | +7.09 | +4.12 | +0.57 | +13.08 | +5.18 |
| Coinbase | 2023 | 7 | +6.02 (+3.53) | +5.88 | +7.38 | 123% | 130% | -1.19 | -2.57 | -2.71 | +5.26 | +0.28 |
| Coinbase | 2024 | 11 | +12.42 (+9.32) | +8.38 | +11.99 | 97% | 108% | +3.65 | -0.07 | -0.51 | +12.54 | +3.00 |
| Coinbase | 2025 | 15 | -2.29 (-3.32) | -0.14 | -1.13 | 49% | 74% | -2.94 | -1.85 | -1.09 | +3.84 | +6.61 |
| All | 2020 | 45 | +12.61 (+8.00) | +7.32 | +7.60 | 60% | 78% | +4.68 | +3.66 | +1.44 | +11.60 | +1.26 |
| All | 2021 | 119 | +30.98 (+20.78) | +7.25 | +14.22 | 46% | 74% | +22.86 | +13.78 | +4.97 | +29.70 | +3.62 |
| All | 2022 | 25 | +16.74 (+12.29) | +7.48 | +13.50 | 81% | 99% | +7.62 | +2.04 | -0.03 | +15.71 | +0.09 |
| All | 2023 | 38 | +20.96 (+9.91) | +6.27 | +11.24 | 54% | 79% | +12.71 | +6.47 | +2.12 | +19.91 | +0.67 |
| All | 2024 | 67 | +30.09 (+11.17) | +7.04 | +11.21 | 37% | 53% | +22.66 | +13.32 | +8.42 | +29.06 | +0.58 |
| All | 2025 | 123 | +27.10 (+12.97) | +16.06 | +22.08 | 81% | 91% | +9.54 | +2.29 | +0.50 | +27.05 | +1.09 |
| All | 2026 | 63 | +17.76 (+13.58) | +13.71 | +16.19 | 91% | 94% | +2.55 | +0.26 | -0.44 | +16.84 | +1.93 |

### Before the announcement (run-up to T - 10 s, gross %, mean (90%); null A in brackets)

| Exchange | Period | from T - 24 h | from T - 60 min | from T - 10 min | from T - 1 min | insider net (buy T - 60 s, sell T + 5 min) |
|---|---|---|---|---|---|---|
| Upbit | discovery 2021 - Nov 2023 | +3.31 [-] | +1.02 [+0.10] | +0.18 [+0.02] | +0.01 [+0.01] | +18.14 (+12.57 to +24.02) |
| Upbit | holdout Dec 2023 - Nov 2026 | +2.14 [-] | +0.70 [+0.05] | +0.19 [+0.01] | +0.03 [+0.00] | +23.72 (+18.86 to +29.51) |
| Binance | discovery 2021 - Nov 2023 | +3.19 [-] | +2.23 [-0.31] | +1.02 [-0.12] | +0.13 [-0.01] | +36.11 (+28.91 to +44.71) |
| Binance | holdout Dec 2023 - Nov 2026 | +1.63 [-] | +0.35 [+0.19] | +0.03 [+0.02] | +0.02 [+0.01] | +35.57 (+20.10 to +56.36) |
| Coinbase | discovery 2021 - Nov 2023 | +3.96 [-] | +4.08 [-0.01] | +1.22 [+0.00] | +0.21 [-0.02] | +11.72 (+6.99 to +16.04) |
| Coinbase | holdout Dec 2023 - Nov 2026 | +2.63 [-] | +4.46 [-0.07] | +3.55 [+0.02] | +3.84 [+0.01] | +7.76 (+3.47 to +12.59) |
| All | discovery 2021 - Nov 2023 | +3.40 [-] | +2.31 [-0.13] | +0.84 [-0.06] | +0.12 [-0.01] | +25.55 (+21.07 to +30.32) |
| All | holdout Dec 2023 - Nov 2026 | +2.06 [-] | +0.99 [+0.08] | +0.49 [+0.01] | +0.42 [+0.01] | +25.18 (+20.64 to +29.85) |

### The follower by period (net % a trade after costs)

| Set | Buy -> sale | Disc. n | Disc. mean (90%) | median | lost | Hold. n | Hold. mean (90%) | median | w/o top 1% | lost | P(mean<=0) | lift over null | stress | 10x-depth n | its mean | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| upbit | 1s->5m | 49 | +6.78 (+1.59 to +12.27) | -0.18 | 53% | 162 | +2.31 (-0.15 to +5.19) | -2.21 | +1.14 | 61% | 0.0628 | +3.08 | +1.68 | 160 | +2.37 | no |
| upbit | 1s->15m | 49 | +7.13 (+1.07 to +13.59) | -0.67 | 55% | 162 | +2.34 (-0.29 to +5.33) | -2.58 | +0.98 | 65% | 0.0739 | +3.08 | +1.71 | 154 | +2.87 | no |
| upbit | 1s->60m | 49 | +6.54 (+0.66 to +12.89) | +0.37 | 49% | 162 | +1.64 (-0.89 to +4.33) | -3.19 | +0.15 | 62% | 0.1536 | +2.30 | +1.02 | 140 | +2.88 | no |
| upbit | 5s->5m | 49 | +4.39 (-0.30 to +9.35) | -1.27 | 59% | 162 | +1.22 (-0.92 to +3.72) | -2.00 | +0.19 | 60% | 0.1935 | +2.00 | +0.60 | 160 | +1.27 | no |
| upbit | 5s->15m | 49 | +4.94 (-0.85 to +11.19) | -1.24 | 59% | 162 | +1.31 (-1.02 to +3.95) | -2.33 | +0.07 | 64% | 0.2001 | +2.04 | +0.68 | 154 | +1.77 | no |
| upbit | 5s->60m | 49 | +4.52 (-1.13 to +10.71) | -1.27 | 61% | 162 | +0.74 (-1.64 to +3.27) | -2.91 | -0.70 | 67% | 0.3217 | +1.40 | +0.12 | 137 | +1.91 | no |
| upbit | 15s->5m | 49 | +1.89 (-1.61 to +5.51) | -0.88 | 53% | 162 | +1.91 (+0.06 to +3.97) | -0.97 | +0.97 | 60% | 0.0454 | +2.68 | +1.28 | 159 | +2.03 | no |
| upbit | 15s->15m | 49 | +2.80 (-2.01 to +7.96) | -1.01 | 59% | 162 | +1.73 (-0.20 to +3.83) | -1.35 | +0.65 | 60% | 0.0731 | +2.46 | +1.10 | 153 | +2.18 | no |
| upbit | 15s->60m | 49 | +2.57 (-2.25 to +7.86) | -1.13 | 59% | 162 | +1.19 (-0.95 to +3.38) | -1.44 | -0.21 | 58% | 0.1893 | +1.85 | +0.56 | 137 | +2.20 | no |
| upbit | 30s->5m | 49 | +0.37 (-2.69 to +3.53) | -1.62 | 63% | 162 | +0.10 (-1.29 to +1.57) | -1.72 | -0.76 | 66% | 0.4714 | +0.87 | -0.52 | 159 | +0.16 | no |
| upbit | 30s->15m | 49 | +1.50 (-3.00 to +6.41) | -1.92 | 63% | 162 | -0.08 (-1.62 to +1.49) | -1.95 | -1.00 | 68% | 0.5507 | +0.66 | -0.69 | 152 | +0.27 | no |
| upbit | 30s->60m | 49 | +1.11 (-3.60 to +6.26) | -2.66 | 61% | 162 | -0.46 (-2.35 to +1.46) | -2.11 | -1.70 | 66% | 0.6706 | +0.20 | -1.08 | 136 | +0.18 | no |
| upbit | 60s->5m | 49 | -0.89 (-3.65 to +1.79) | -1.73 | 67% | 162 | -0.86 (-1.87 to +0.20) | -1.43 | -1.52 | 67% | 0.9119 | -0.09 | -1.46 | 156 | -0.71 | no |
| upbit | 60s->15m | 49 | -0.08 (-3.88 to +3.95) | -2.02 | 65% | 162 | -1.21 (-2.36 to -0.10) | -1.74 | -1.88 | 67% | 0.9639 | -0.48 | -1.81 | 152 | -0.90 | no |
| upbit | 60s->60m | 49 | -0.37 (-4.49 to +4.01) | -2.68 | 59% | 162 | -1.47 (-3.12 to +0.25) | -2.23 | -2.47 | 66% | 0.9224 | -0.81 | -2.07 | 137 | -1.04 | no |
| upbit | 300s->5m | 49 | -0.56 (-2.40 to +1.84) | -1.11 | 76% | 162 | -0.54 (-1.34 to +0.31) | -0.66 | -1.01 | 63% | 0.8613 | +0.07 | -0.99 | 151 | -0.54 | no |
| upbit | 300s->15m | 49 | -0.54 (-2.28 to +1.40) | -1.79 | 69% | 162 | -0.91 (-1.78 to -0.08) | -1.39 | -1.44 | 62% | 0.9653 | -0.32 | -1.36 | 155 | -0.80 | no |
| upbit | 300s->60m | 49 | -0.93 (-3.38 to +1.61) | -1.47 | 69% | 162 | -1.16 (-2.64 to +0.32) | -1.57 | -1.90 | 67% | 0.9030 | -0.65 | -1.61 | 137 | -0.99 | no |
| binance | 1s->5m | 88 | +29.86 (+22.47 to +38.69) | +18.65 | 8% | 68 | +33.78 (+18.64 to +54.42) | +11.93 | +24.21 | 16% | <0.0001 | +35.11 | +32.15 | 55 | +38.96 | yes |
| binance | 1s->15m | 88 | +23.18 (+18.34 to +28.54) | +13.92 | 8% | 68 | +46.10 (+20.84 to +85.11) | +16.22 | +28.33 | 13% | <0.0001 | +47.35 | +44.26 | 46 | +60.48 | yes |
| binance | 1s->60m | 88 | +25.36 (+19.88 to +31.32) | +18.37 | 14% | 68 | +48.33 (+22.97 to +87.46) | +15.57 | +30.97 | 15% | <0.0001 | +49.36 | +46.46 | 35 | +74.16 | yes |
| binance | 5s->5m | 88 | +17.77 (+11.66 to +24.99) | +9.29 | 25% | 68 | +15.50 (+4.64 to +30.15) | +0.10 | +8.86 | 46% | 0.0003 | +16.81 | +14.13 | 53 | +19.62 | no |
| binance | 5s->15m | 88 | +11.56 (+7.12 to +16.56) | +6.27 | 30% | 68 | +26.33 (+6.62 to +56.43) | +1.91 | +12.76 | 44% | 0.0002 | +27.57 | +24.78 | 48 | +34.46 | no |
| binance | 5s->60m | 88 | +14.01 (+8.78 to +19.83) | +7.05 | 36% | 68 | +28.49 (+8.27 to +58.80) | +3.94 | +15.26 | 40% | <0.0001 | +29.51 | +26.92 | 34 | +45.56 | yes |
| binance | 15s->5m | 88 | +11.65 (+7.03 to +16.79) | +4.75 | 30% | 68 | +10.94 (+1.84 to +24.07) | +0.15 | +5.24 | 46% | 0.0075 | +12.27 | +9.64 | 53 | +14.43 | no |
| binance | 15s->15m | 88 | +7.62 (+2.95 to +12.77) | +2.64 | 45% | 68 | +21.08 (+4.45 to +46.90) | +1.88 | +9.82 | 43% | 0.0011 | +22.32 | +19.61 | 46 | +28.14 | no |
| binance | 15s->60m | 88 | +10.03 (+4.56 to +16.07) | +2.61 | 44% | 68 | +22.85 (+5.50 to +48.65) | +1.52 | +12.08 | 46% | 0.0006 | +23.87 | +21.36 | 36 | +32.56 | no |
| binance | 30s->5m | 88 | +7.44 (+3.46 to +12.16) | +2.38 | 43% | 68 | +8.84 (+1.08 to +19.53) | -0.44 | +4.52 | 53% | 0.0163 | +10.16 | +7.58 | 52 | +12.18 | no |
| binance | 30s->15m | 88 | +3.23 (-0.76 to +7.66) | -0.99 | 53% | 68 | +17.56 (+3.27 to +38.94) | +0.13 | +8.74 | 49% | 0.0033 | +18.80 | +16.16 | 45 | +23.91 | no |
| binance | 30s->60m | 88 | +5.76 (+0.79 to +11.15) | -1.98 | 53% | 68 | +19.20 (+4.38 to +40.60) | +0.16 | +10.78 | 50% | 0.0024 | +20.21 | +17.78 | 35 | +28.64 | no |
| binance | 60s->5m | 88 | +2.77 (-0.05 to +6.04) | +0.65 | 49% | 68 | +3.09 (-2.48 to +10.50) | -2.08 | +0.13 | 60% | 0.2516 | +4.41 | +1.93 | 48 | +4.86 | no |
| binance | 60s->15m | 88 | -1.15 (-4.51 to +2.35) | -2.86 | 58% | 68 | +9.90 (-0.03 to +23.89) | -1.03 | +4.43 | 56% | 0.0514 | +11.14 | +8.63 | 44 | +15.25 | no |
| binance | 60s->60m | 88 | +1.50 (-2.79 to +6.03) | -2.48 | 55% | 68 | +11.66 (+0.92 to +25.98) | -0.51 | +6.24 | 53% | 0.0293 | +12.68 | +10.37 | 36 | +16.59 | no |
| binance | 300s->5m | 88 | -4.06 (-6.04 to -2.28) | -1.76 | 62% | 68 | +2.19 (-0.70 to +5.74) | -0.93 | +0.67 | 60% | 0.1271 | +3.19 | +1.31 | 50 | +0.13 | no |
| binance | 300s->15m | 88 | -4.75 (-7.22 to -2.40) | -4.29 | 68% | 68 | +3.72 (+0.16 to +8.02) | +0.00 | +2.44 | 50% | 0.0399 | +4.66 | +2.84 | 48 | +4.66 | no |
| binance | 300s->60m | 88 | -2.06 (-5.38 to +1.34) | -2.80 | 62% | 68 | +5.13 (+0.84 to +9.87) | +1.51 | +4.07 | 46% | 0.0229 | +5.86 | +4.23 | 32 | +5.17 | no |
| coinbase | 1s->5m | 41 | +4.33 (+0.76 to +7.70) | +0.78 | 37% | 27 | +0.06 (-2.63 to +3.02) | -1.86 | -1.15 | 74% | 0.5144 | +0.69 | -0.36 | 26 | +0.09 | no |
| coinbase | 1s->15m | 41 | +5.30 (+1.33 to +9.01) | +2.58 | 39% | 27 | +0.48 (-2.91 to +4.66) | -1.49 | -1.60 | 70% | 0.4403 | +1.05 | +0.07 | 24 | +0.95 | no |
| coinbase | 1s->60m | 41 | +4.77 (+0.58 to +8.41) | +3.86 | 37% | 27 | +1.29 (-3.10 to +6.77) | -3.86 | -1.88 | 67% | 0.3606 | +1.90 | +0.88 | 18 | +4.14 | no |
| coinbase | 5s->5m | 41 | +2.94 (-0.68 to +6.29) | +0.80 | 46% | 27 | -0.85 (-2.59 to +0.87) | -2.44 | -1.80 | 67% | 0.8002 | -0.22 | -1.26 | 26 | -0.86 | no |
| coinbase | 5s->15m | 41 | +3.89 (-0.15 to +7.61) | +1.17 | 44% | 27 | -0.45 (-3.03 to +2.47) | -2.50 | -2.25 | 81% | 0.6590 | +0.11 | -0.86 | 22 | +0.24 | no |
| coinbase | 5s->60m | 41 | +3.43 (-0.87 to +7.16) | +3.24 | 46% | 27 | +0.18 (-3.30 to +4.01) | -2.41 | -2.51 | 67% | 0.5009 | +0.78 | -0.23 | 17 | +3.01 | no |
| coinbase | 15s->5m | 41 | +1.10 (-2.13 to +4.00) | -1.07 | 61% | 27 | +0.21 (-1.07 to +1.53) | -0.80 | -0.77 | 70% | 0.4229 | +0.84 | -0.21 | 25 | +0.28 | no |
| coinbase | 15s->15m | 41 | +2.01 (-1.63 to +5.28) | -0.63 | 51% | 27 | +0.53 (-1.60 to +3.03) | -1.44 | -1.37 | 78% | 0.3794 | +1.10 | +0.11 | 22 | +1.08 | no |
| coinbase | 15s->60m | 41 | +1.74 (-2.23 to +5.13) | +0.56 | 46% | 27 | +1.21 (-1.80 to +4.57) | -1.56 | -1.49 | 59% | 0.3112 | +1.81 | +0.79 | 17 | +3.82 | no |
| coinbase | 30s->5m | 41 | -0.02 (-2.69 to +2.38) | -1.34 | 59% | 27 | -0.76 (-1.35 to -0.21) | -1.55 | -1.81 | 74% | 0.9878 | -0.12 | -1.17 | 26 | -0.76 | no |
| coinbase | 30s->15m | 41 | +0.48 (-2.49 to +3.14) | -1.15 | 56% | 27 | -0.59 (-2.15 to +0.86) | -1.55 | -2.37 | 85% | 0.7641 | -0.02 | -1.00 | 23 | -0.36 | no |
| coinbase | 30s->60m | 41 | +0.34 (-3.11 to +3.23) | -1.24 | 54% | 27 | +0.17 (-2.33 to +2.66) | -1.11 | -2.49 | 63% | 0.4915 | +0.78 | -0.24 | 18 | +1.67 | no |
| coinbase | 60s->5m | 41 | +0.22 (-2.05 to +2.28) | -1.26 | 66% | 27 | -0.61 (-1.52 to +0.27) | -0.91 | -1.40 | 78% | 0.8571 | +0.04 | -1.02 | 26 | -0.60 | no |
| coinbase | 60s->15m | 41 | +0.39 (-2.25 to +2.75) | -1.28 | 59% | 27 | -0.23 (-1.74 to +1.31) | -1.21 | -1.90 | 74% | 0.6249 | +0.33 | -0.64 | 23 | -0.02 | no |
| coinbase | 60s->60m | 41 | +0.25 (-2.91 to +3.01) | -0.99 | 59% | 27 | +0.01 (-1.96 to +2.02) | -1.24 | -2.23 | 59% | 0.5259 | +0.61 | -0.41 | 18 | +1.10 | no |
| coinbase | 300s->5m | 41 | -0.33 (-1.01 to +0.36) | -0.80 | 68% | 27 | +0.33 (-0.58 to +1.13) | -0.17 | +0.04 | 52% | 0.2848 | +0.78 | +0.01 | 23 | +0.63 | no |
| coinbase | 300s->15m | 41 | +0.83 (-0.72 to +2.25) | -0.85 | 51% | 27 | -0.23 (-1.88 to +1.58) | -0.72 | -1.36 | 70% | 0.6254 | +0.20 | -0.54 | 22 | +0.02 | no |
| coinbase | 300s->60m | 41 | +0.40 (-1.60 to +2.10) | -0.35 | 51% | 27 | +0.30 (-2.14 to +2.63) | -0.50 | -1.35 | 52% | 0.4410 | +0.75 | -0.02 | 18 | +1.37 | no |
| all | 1s->5m | 178 | +17.63 (+13.14 to +22.42) | +9.47 | 27% | 257 | +10.40 (+5.89 to +15.38) | -0.25 | +6.65 | 51% | <0.0001 | +11.30 | +9.53 | 241 | +10.47 | yes |
| all | 1s->15m | 178 | +14.64 (+11.22 to +18.06) | +7.15 | 28% | 257 | +13.73 (+6.32 to +22.97) | -0.66 | +7.51 | 52% | <0.0001 | +14.58 | +12.80 | 224 | +14.50 | yes |
| all | 1s->60m | 178 | +15.44 (+11.83 to +19.04) | +8.06 | 29% | 257 | +13.96 (+6.28 to +23.69) | -0.32 | +7.63 | 50% | <0.0001 | +14.71 | +13.03 | 193 | +15.92 | yes |
| all | 5s->5m | 178 | +10.67 (+7.07 to +14.48) | +2.13 | 39% | 257 | +4.78 (+1.47 to +8.51) | -1.68 | +2.08 | 57% | 0.0030 | +5.69 | +3.98 | 239 | +5.11 | no |
| all | 5s->15m | 178 | +7.97 (+4.88 to +11.14) | +1.51 | 41% | 257 | +7.74 (+1.91 to +15.05) | -1.79 | +2.84 | 60% | 0.0018 | +8.59 | +6.90 | 224 | +8.63 | no |
| all | 5s->60m | 178 | +8.96 (+5.62 to +12.41) | +2.93 | 46% | 257 | +8.03 (+1.79 to +15.89) | -1.77 | +2.99 | 60% | 0.0022 | +8.77 | +7.17 | 188 | +9.91 | no |
| all | 15s->5m | 178 | +6.53 (+3.84 to +9.32) | +1.02 | 43% | 257 | +4.12 (+1.09 to +7.63) | -0.77 | +1.90 | 57% | 0.0044 | +5.02 | +3.33 | 237 | +4.62 | no |
| all | 15s->15m | 178 | +5.00 (+2.09 to +7.96) | -0.04 | 51% | 257 | +6.72 (+1.67 to +13.10) | -0.99 | +2.58 | 57% | 0.0015 | +7.58 | +5.89 | 221 | +7.47 | no |
| all | 15s->60m | 178 | +6.07 (+2.80 to +9.42) | +0.46 | 49% | 257 | +6.92 (+1.45 to +13.75) | -1.14 | +2.71 | 55% | 0.0038 | +7.67 | +6.09 | 190 | +8.10 | no |
| all | 30s->5m | 178 | +3.78 (+1.52 to +6.22) | -0.27 | 52% | 257 | +2.32 (-0.27 to +5.37) | -1.53 | +0.41 | 63% | 0.0846 | +3.23 | +1.56 | 237 | +2.69 | no |
| all | 30s->15m | 178 | +2.12 (-0.41 to +4.72) | -1.27 | 57% | 257 | +4.54 (+0.27 to +9.89) | -1.55 | +0.96 | 65% | 0.0328 | +5.39 | +3.73 | 220 | +5.04 | no |
| all | 30s->60m | 178 | +3.23 (+0.23 to +6.27) | -2.16 | 56% | 257 | +4.81 (+0.08 to +10.57) | -1.44 | +1.17 | 61% | 0.0447 | +5.55 | +4.00 | 189 | +5.59 | no |
| all | 60s->5m | 178 | +1.17 (-0.51 to +2.92) | -1.25 | 58% | 257 | +0.21 (-1.63 to +2.37) | -1.35 | -1.17 | 66% | 0.4872 | +1.11 | -0.52 | 230 | +0.47 | no |
| all | 60s->15m | 178 | -0.50 (-2.66 to +1.66) | -1.91 | 60% | 257 | +1.83 (-1.13 to +5.43) | -1.32 | -0.48 | 65% | 0.2400 | +2.68 | +1.07 | 219 | +2.44 | no |
| all | 60s->60m | 178 | +0.70 (-1.93 to +3.32) | -2.12 | 57% | 257 | +2.16 (-1.30 to +6.27) | -1.71 | -0.30 | 62% | 0.2265 | +2.91 | +1.39 | 191 | +2.48 | no |
| all | 300s->5m | 178 | -2.24 (-3.35 to -1.17) | -1.20 | 67% | 257 | +0.28 (-0.79 to +1.43) | -0.69 | -0.55 | 61% | 0.3809 | +0.97 | -0.28 | 224 | -0.27 | no |
| all | 300s->15m | 178 | -2.31 (-3.72 to -0.95) | -1.91 | 65% | 257 | +0.39 (-0.83 to +1.70) | -0.97 | -0.50 | 60% | 0.3465 | +1.05 | -0.16 | 225 | +0.44 | no |
| all | 300s->60m | 178 | -1.18 (-3.09 to +0.74) | -1.67 | 62% | 257 | +0.66 (-1.00 to +2.33) | -1.35 | -0.26 | 60% | 0.2894 | +1.22 | +0.10 | 187 | +0.29 | no |

### Filters (buy +5 s, sell 5 or 60 min later; buy +30 s, sell 5 min later; net %; all 18 timings in variants.csv)

| Set | Filter | Cell | Disc. n | Disc. mean | Hold. n | Hold. mean (90%) | P(mean<=0) | lift | passes |
|---|---|---|---|---|---|---|---|---|---|
| all | F1=big | 5s->5m | 89 | +4.21 | 185 | +0.99 (-0.74 to +2.83) | 0.1897 | +1.63 | no |
| all | F1=big | 5s->60m | 89 | +5.92 | 185 | +1.98 (-0.96 to +5.07) | 0.1614 | +2.41 | no |
| all | F1=big | 30s->5m | 89 | +0.59 | 185 | -0.21 (-1.67 to +1.40) | 0.6295 | +0.44 | no |
| all | F1=small | 5s->5m | 89 | +17.13 | 72 | +14.53 (+4.70 to +26.96) | 0.0011 | +16.10 | no |
| all | F1=small | 5s->60m | 89 | +12.01 | 72 | +23.57 (+6.38 to +47.55) | 0.0005 | +25.12 | no |
| all | F1=small | 30s->5m | 89 | +6.97 | 72 | +8.83 (+2.28 to +16.96) | 0.0052 | +10.39 | no |
| all | F2=pumped | 5s->5m | 72 | +9.29 | 67 | +0.85 (-2.07 to +4.50) | 0.3633 | +1.70 | no |
| all | F2=pumped | 5s->60m | 72 | +9.17 | 67 | +0.57 (-3.23 to +5.12) | 0.4378 | +1.46 | no |
| all | F2=pumped | 30s->5m | 72 | +3.14 | 67 | -0.52 (-2.32 to +1.65) | 0.6895 | +0.33 | no |
| all | F2=not_pumped | 5s->5m | 106 | +11.61 | 190 | +6.17 (+1.95 to +10.89) | 0.0018 | +7.09 | no |
| all | F2=not_pumped | 5s->60m | 106 | +8.82 | 190 | +10.65 (+2.60 to +20.92) | 0.0009 | +11.35 | no |
| all | F2=not_pumped | 30s->5m | 106 | +4.21 | 190 | +3.33 (-0.01 to +7.21) | 0.0513 | +4.25 | no |
| all | F3=kr_day | 5s->5m | 131 | +12.64 | 180 | +5.44 (+1.07 to +10.42) | 0.0084 | +6.33 | no |
| all | F3=kr_day | 5s->60m | 131 | +9.12 | 180 | +9.22 (+0.99 to +20.26) | 0.0120 | +9.99 | no |
| all | F3=kr_day | 30s->5m | 131 | +4.25 | 180 | +2.57 (-0.86 to +6.71) | 0.1695 | +3.45 | no |
| all | F3=other_hours | 5s->5m | 47 | +5.18 | 77 | +3.24 (-0.22 to +7.31) | 0.0644 | +4.19 | no |
| all | F3=other_hours | 5s->60m | 47 | +8.52 | 77 | +5.23 (+0.14 to +11.17) | 0.0442 | +5.93 | no |
| all | F3=other_hours | 30s->5m | 47 | +2.47 | 77 | +1.75 (-0.47 to +4.42) | 0.1075 | +2.71 | no |
| upbit | F4=krw | 5s->5m | 26 | +11.92 | 118 | +2.90 (+0.07 to +6.07) | 0.0459 | +3.66 | no |
| upbit | F4=krw | 5s->60m | 26 | +12.28 | 118 | +1.45 (-1.32 to +4.39) | 0.2103 | +2.06 | no |
| upbit | F4=krw | 30s->5m | 26 | +3.37 | 118 | +0.66 (-0.95 to +2.40) | 0.2756 | +1.41 | no |
| upbit | F4=btc_usdt_only | 5s->5m | 23 | -4.12 | 44 | -3.27 (-5.28 to -1.68) | 1.0000 | -2.46 | no |
| upbit | F4=btc_usdt_only | 5s->60m | 23 | -4.24 | 44 | -1.14 (-6.20 to +3.26) | 0.6882 | -0.36 | no |
| upbit | F4=btc_usdt_only | 30s->5m | 23 | -3.01 | 44 | -1.39 (-4.60 to +1.27) | 0.8054 | -0.57 | no |
| upbit+coinbase | F5=perp | 5s->5m | 57 | +4.52 | 129 | +1.45 (-0.59 to +3.76) | 0.1297 | +1.98 | no |
| upbit+coinbase | F5=perp | 5s->60m | 57 | +3.93 | 129 | +2.43 (+0.03 to +4.85) | 0.0478 | +2.97 | no |
| upbit+coinbase | F5=perp | 30s->5m | 57 | +0.24 | 129 | -1.12 (-2.40 to +0.09) | 0.9366 | -0.59 | no |
| upbit+coinbase | F5=spot_same_events | 5s->5m | 57 | +3.59 | 129 | +0.21 (-1.71 to +2.28) | 0.4524 | +1.07 | no |
| upbit+coinbase | F5=spot_same_events | 5s->60m | 57 | +2.95 | 129 | -0.06 (-2.53 to +2.36) | 0.5451 | +0.68 | no |
| upbit+coinbase | F5=spot_same_events | 30s->5m | 57 | +0.14 | 129 | -0.15 (-1.80 to +1.43) | 0.5843 | +0.71 | no |

Variants: 252; holdout mean > 0: 183; passing the bar: 21.

Lowest holdout P (n >= 20):

| Set | Filter | Cell | Hold. n | mean (90%) | median | w/o top 1% | P | lift | disc. mean |
|---|---|---|---|---|---|---|---|---|---|
| binance | - | 1s->5m | 68 | +33.78 (+18.64 to +54.42) | +11.93 | +24.21 | <0.0001 | +35.11 | +29.86 |
| binance | - | 1s->15m | 68 | +46.10 (+20.84 to +85.11) | +16.22 | +28.33 | <0.0001 | +47.35 | +23.18 |
| binance | - | 1s->60m | 68 | +48.33 (+22.97 to +87.46) | +15.57 | +30.97 | <0.0001 | +49.36 | +25.36 |
| binance | - | 5s->60m | 68 | +28.49 (+8.27 to +58.80) | +3.94 | +15.26 | <0.0001 | +29.51 | +14.01 |
| all | - | 1s->5m | 257 | +10.40 (+5.89 to +15.38) | -0.25 | +6.65 | <0.0001 | +11.30 | +17.63 |
| all | - | 1s->15m | 257 | +13.73 (+6.32 to +22.97) | -0.66 | +7.51 | <0.0001 | +14.58 | +14.64 |
| all | - | 1s->60m | 257 | +13.96 (+6.28 to +23.69) | -0.32 | +7.63 | <0.0001 | +14.71 | +15.44 |
| all | F1=small | 1s->5m | 72 | +27.83 (+14.08 to +45.66) | +5.45 | +18.71 | <0.0001 | +29.40 | +27.30 |

### Post-hoc (added after the holdout was scored; reported, not tested): how fast must a bot be?

Binance listings, the coin's price on Gate/Bybit second by second after Binance's release time (gross %, mean; the
share of the 5-minute move in brackets), and when the public news feed had the article:

| Period | n | +0 s | +1 s | +2 s | +3 s | +5 s | +10 s | 5 min | feed had it (median s after release) |
|---|---|---|---|---|---|---|---|---|---|
| 2021 - Nov 2023 | 88 | +3.0 (8%) | +5.1 (13%) | +5.5 (14%) | +7.9 (21%) | +16.2 (43%) | +19.6 (52%) | +37.9 | 3.1 |
| Dec 2023 - Nov 2026 | 68 | +0.1 (0%) | +1.0 (3%) | +8.9 (24%) | +14.1 (38%) | +15.3 (41%) | +19.9 (54%) | +37.1 | 2.8 |
| 2021 | 65 | +3.8 (10%) | +6.3 (16%) | +6.4 (16%) | +9.6 (24%) | +16.8 (42%) | +20.7 (52%) | +39.7 | 0.8 |
| 2022 | 13 | +1.3 (6%) | +2.7 (12%) | +2.0 (9%) | +3.5 (16%) | +13.9 (62%) | +13.0 (58%) | +22.6 | 4.5 |
| 2023 | 12 | +0.1 (0%) | +0.1 (0%) | +4.0 (10%) | +2.6 (7%) | +13.1 (33%) | +18.3 (47%) | +39.1 | 4.8 |
| 2024 | 21 | +0.2 (0%) | +2.2 (3%) | +4.1 (6%) | +15.8 (21%) | +14.1 (19%) | +20.3 (27%) | +74.4 | 2.7 |
| 2025 | 32 | +0.1 (1%) | +0.5 (2%) | +14.0 (56%) | +15.2 (61%) | +19.0 (76%) | +25.0 (100%) | +25.0 | 3.6 |
| 2026 | 13 | +0.1 (1%) | +0.3 (3%) | +4.4 (36%) | +9.9 (81%) | +9.4 (78%) | +8.8 (73%) | +12.1 | 2.7 |

| Period | n | buy +0 s | +1 s | +2 s | +3 s | +5 s | at the feed + 1 s (n) | at the feed + 5 s |
|---|---|---|---|---|---|---|---|---|
| 2021 - Nov 2023 | 88 | +32.2 (med +20.7) | +29.9 (med +18.6) | +29.7 (med +18.4) | +26.8 (med +17.0) | +17.8 (med +9.3) | +18.0 (med +9.9) (76) | +15.4 (med +7.3) |
| Dec 2023 - Nov 2026 | 68 | +35.3 (med +12.4) | +33.8 (med +11.9) | +25.5 (med +5.1) | +16.8 (med +2.0) | +15.5 (med +0.1) | +14.3 (med +0.1) (66) | +11.4 (med -0.2) |
| holdout without 2024 | 47 | +19.1 (med +8.5) | +18.4 (med +8.0) | +8.4 (med +3.2) | +4.9 (med +0.1) | +3.0 (med -1.7) | +2.7 (med -1.5) (47) | -0.0 (med -1.6) |
| 2024 | 21 | +71.7 (med +16.3) | +68.2 (med +15.9) | +63.8 (med +12.3) | +43.4 (med +9.5) | +43.6 (med +13.2) | +42.8 (med +10.9) (19) | +39.6 (med +10.5) |
| 2025 | 32 | +23.5 (med +15.9) | +22.8 (med +15.6) | +10.1 (med +4.4) | +7.4 (med +1.4) | +4.2 (med -1.5) | +4.2 (med -0.8) (32) | -0.1 (med -1.6) |
| 2026 | 13 | +10.7 (med +3.8) | +10.2 (med +3.2) | +5.9 (med +0.1) | +0.3 (med -4.4) | +0.9 (med -4.6) | +0.2 (med -4.9) (13) | +0.6 (med -1.5) |

Read it as: in 2025, 2 seconds after Binance's post the coin was already up +14% of its +25% five-minute move; the
public feed had the post at 3.6 s. A buyer at 1 s paid almost the old price (+0.5% gross); a buyer at the feed's
speed paid most of the jump. 2024 (memecoin season: ACT +697% in 5 minutes on Gate, PNUT +111%) carries the
holdout average; without it a feed-speed bot made +2.7% a trade with most trades losing.

Also checked after the fact:
- **Depth** (amendment 1, registered before the holdout was read): on only the events where 10x a $2,000 order
  traded in the minute after the buy and after the sale, Binance 1 s -> 5 min made +39% (55 events). Thin books
  don't explain the result. **Stress** (slippage doubled): +32%.
- **Perpetual vs spot on the same Upbit/Coinbase events** (1 s -> 15 min): perpetual +5.7%, spot +0.5%. The gap is
  a few 2025 jumps (CYBER, HYPER, TREE: spot already +65-79% at T + 1 s, the perpetual still near its old price for
  a second), probably because Binance's futures cap how far an order's price may be from the mark price, so the
  perpetual catches up in steps. The trades at the old price did happen, but they went to whoever was first.

### Compared with holding, staking and the memecoin rule

| Option | Result | Over |
|---|---|---|
| Binance listing, buy on Gate 1 s after the post, sell 5 min later | +34% a trade on average (median +12%), about 1.9 chances a month | Dec 2023 - Nov 2026, 68 listings |
| ... the same at the public feed's speed, without 2024 | +2.7% a trade (median -1.5%) | 47 listings |
| ... at the feed's speed, 2026 only | +0.2% a trade (median -4.9%) | 13 listings |
| Upbit listing, buy on Binance 5 s after the feed, sell 5 min later | +1.2% a trade (median -2.0%), 4.5 chances a month | 162 listings |
| Coinbase listing, same | -0.9% a trade (median -2.4%) | 27 listings |
| Holding BTC | +59% (+17% a year): $37,724 on Dec 1, 2023 -> $60,013 on Nov 29, 2026 | 3 years |
| Holding SOL | +20% (+6% a year): $59.30 -> $71.39 | 3 years |
| Staking SOL | about 5% a year, paid in SOL | - |
| The memecoin rule (our bot) | about -5% a trade | today's market |

**Dollars on $2,000 a trade** (mean net x $2,000; the median trade in brackets):

| Bot | a trade | a month |
|---|---|---|
| Binance listings, buys 1 s after the post (holdout) | +$676 (+$239) | about +$1,280 (1.9 a month) |
| the same, 2026 only | +$204 (+$64) | about +$240 (1.2 a month) |
| Binance listings, buys at the feed's speed + 1 s, holdout without 2024 | +$54 (-$30) | about +$105 (2 a month), most trades losing |
| Upbit listings, buys 5 s after the feed | +$24 (-$40) | about +$110 (4.5 a month), most trades losing |
| Coinbase listings, buys 5 s after the feed | -$17 (-$49) | - |

## What it would take in practice (no country assumed)

- **Accounts on centralized exchanges** (Gate, Bybit, Binance futures) with API trading, so identity checks and
  local rules apply; several of these exchanges are closed to some countries. This project uses no accounts or
  keys, and the owner's bot trades Solana memecoins on-chain, not on these exchanges.
- **Sub-second news.** The winners read Binance's own site within well under a second of a post. A public feed
  (even a professional one) is 2-4 s late; polling Binance's site hard enough to beat it risks being rate-limited
  or blocked.
- **A server near the exchanges** (Tokyo/Singapore) so an order reaches Gate or Bybit in tens of milliseconds.
- **Winning a crowded race.** The 1-second fills here assume our order lands before the other snipers'. One second
  late, the holdout's returns without 2024 fall from +18% (1 s) to +8% (2 s) and +5% (3 s), with half the trades
  losing at 3 s.

## A forward paper test (proposal only; nothing built)

Because the registered bar was passed, here is what a fair check would look like. It records; it never trades.
1. **Record** every Binance "Will List" article and Upbit listing notice: the moment our machine first sees it (ms),
   the exchange's own posting time, and the coin's best ask and trades on Gate, Bybit and Binance futures from that
   moment to 60 minutes later (public websocket streams, no keys).
2. **Score each event as a paper trade**: a $2,000 market buy at our own detection time + 200 ms, walking the
   recorded order book; a sale 5 and 60 minutes later at the bid; the costs above.
3. **How long:** until 30 Binance listings with a prior venue (about 1.2-1.9 a month: 16-25 months), or 30 Upbit
   listings (about 7 months) for the Upbit part.
4. **The bar:** mean paper net above zero with a week-bootstrap P < 0.05, the median trade above zero, and our
   detection time a median under 1 s after the exchange's posting time. If our detection is slower than 1 s, stop
   early: the results here say that bot loses.

Honest expectation: it fails on speed. Building it is the owner's call; I don't recommend it.

## Honesty

- **Variants:** 252 tested, all fixed in PLAN.md before any price was read. 21 passed, all buying 1 s after T:
  Binance 1 s -> 5/15/60 min and 5 s -> 60 min; "all exchanges" 1 s -> 5/15/60 min (carried by the Binance events),
  the same with the filters F1 small coins, F2 not already pumped, F3 either time of day; and Upbit+Coinbase on
  perpetuals 1 s -> 15/60 min. 183 of 252 had a holdout mean above zero, mostly because the Binance and Upbit
  events moved so much.
- **What "1 second after T" means differs by exchange,** and the plan didn't spell it out: for Binance, 1 s after
  Binance's own posting time (before any public feed has the article); for Upbit and Coinbase, 1 s after a fast
  public feed had it (Upbit: about 2.4 s after Upbit's posting time). The plan fixed both definitions of T in
  advance; what they mean for a real bot became clear only from the post-hoc timing table.
- **Seen when:** the plan was committed before any price was downloaded (commit 9ad85a4). Before it I had read a
  third-party README quoting median moves after listings for Nov 2024 - Nov 2026 (e.g. Upbit +17.9% at 5 minutes)
  and, by accident, two price-move fields of two 2021 Upbit deposit notices in the news feed (not listings). The
  discovery stage ran and was committed (a742208) before the holdout was scored; after reading the discovery
  tables I added one reported check (depth, amendment 1, commit 56d8dec), before the holdout was read. One fetch
  fix (a file-format change at Bybit) was made before scoring. Every later check is marked post-hoc.
- **Worth knowing, all as planned:** coins Binance trades only as futures were priced on the futures (most of
  them 2024-26 Upbit listings); the 45 events from 2020 are reported by year only.

## Limits

- **Fills.** A buy gets the first trade at or after the buy time; real orders compete with the snipers and get the
  ask, which in the first seconds can be far above the last trade. The slippage model (x3 in the first minute)
  can't capture a race: that is exactly where the 1-second result lives. Treat it as an upper bound.
- **Timing.** Binance's release time was checked against the feed (the feed never saw an article more than 0.5 s
  before its release time); the article may still become visible to anyone a little after that time. Upbit's T is the feed's time (1.4 s after Upbit,
  checked on 95 notices); Coinbase's T is unverified and visibly late.
- **Coverage.** The feed's Upbit coverage looks complete for 2020-23 (83-98% of all Upbit notice numbers seen) and
  missed some 2024-26 listings (11 filled from a third-party table; the table had 152 Upbit listings in its two
  years, and 137 of them are in my list). Coinbase stops in June 2025. Binance listings of brand-new tokens (most
  HODLer/Launchpool coins) have no earlier venue and drop out (93 of the 170 holdout Binance announcements).
- **Identity by ticker.** An Upbit/Coinbase coin is matched to Binance by ticker; the feed's own coin tags
  confirmed the Binance pair for 188 of the 294 Upbit events that had one; none of its tags pointed to a different
  coin with the same ticker.
- **Small samples per year:** 13 Binance listings in 2026, 21 in 2024. The 2024 average rests on a few memecoins
  that went up 100-700% in minutes.

## Exposure

No memecoin result of the owner's bot, no journal, nothing about the bot was opened. Announcements on or after
2026-10-17 were kept only if the coin's price venue had data before 2024 (pump.fun opened in January 2024); 7 were
excluded before any of their prices was downloaded (CT, BMT, NIL, PREDICT, HYPE, HAEDAL, KGEN); the other 4
(MPLX, AXIS, CARDS, FLR) had no Binance pair, so no price was fetched. No event on or after Oct 17 was scored.
The aggregate medians in the third-party README (Nov 2024 - Nov 2026, all exchanges) may include pump.fun coins listed after
Oct 17, 2026; they are pooled exchange-listing moves, not BOOST-rule outcomes. Nothing to log, in my view; the
parent session decides.

## Sources

- **Tree of Alpha news history** (keyless): https://news.treeofalpha.com/api/history?source=Upbit (also
  `source=Coinbase` and `source=Binance%20EN`; `before=<ms>`, `limit=1000`). The download script drops the feed's
  own after-post price fields before anything is saved.
- **Binance announcements:** https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48&pageNo=1&pageSize=50
- **Upbit's own posting times (for the check):** public copy of 96 notices,
  https://raw.githubusercontent.com/mmingyeomm/upbit_bot/master/api_research/trading_support_notices.json
- **Third-party listing table** (times and titles only): https://github.com/pianist161/crypto-exchange-listings
  (`listings.csv`, exported 2026-11-17).
- **Prices:** https://data.binance.vision (spot 1-second klines, daily; USD-M futures aggTrades, daily);
  https://download.gatedata.org/spot/deals/{YYYYMM}/{PAIR}-{YYYYMM}.csv.gz (Gate trades, monthly);
  https://public.bybit.com/spot/{SYMBOL}/ (Bybit spot trades, monthly).
- **Not reachable:** Upbit's notice API (api-manager.upbit.com: Cloudflare 403), the Wayback Machine (time-outs),
  Bybit's market API (403), GitHub archive downloads (403). No keys, logins or GeckoTerminal were used.
- **Earlier work:** round 5's news study (research/quant/round5/news/RESULTS.md): Elon's DOGE posts, 94% of the
  5-minute move done within 5 s since 2022.

## Files and rerun

- `PLAN.md`: the plan (committed before any price), with the Amendments table.
- `get.py`: polite downloader. `fetch_announcements.py`: the announcement lists. `events.py` -> `events.csv`
  (931 events: times, coins, titles). `universe.py` -> `universe.csv` (Binance symbol per event).
- `fetch_prices.py` -> a scratch store of 1-second series, `fetch_log.csv` (what was found per event).
- `score.py` -> `frozen.json` (discovery stage), `results.json`, `events_scored.csv` (one row an event: flags and
  returns). `report.py` -> the tables above and `variants.csv` (all 252 variants). `posthoc.py` -> `posthoc.json`.

Rerun (about 70 minutes, mostly downloads, ~1 GB fetched a file at a time, ~0.2 GB kept):

    S=<scratch>; P=/home/user/ClaudeBot/.venv/bin/python
    cd research/quant/round7/listings
    $P -I fetch_announcements.py --out $S/dl_toa --what toa
    $P -I fetch_announcements.py --out $S/dl_bcms --what bcms
    curl -L -o $S/dl_extra/listings.csv https://raw.githubusercontent.com/pianist161/crypto-exchange-listings/main/listings.csv
    $P -I events.py --toa $S/dl_toa --bcms $S/dl_bcms --extra $S/dl_extra/listings.csv --out events.csv
    $P -I universe.py --events events.csv --out universe.csv
    $P -I fetch_prices.py --events events.csv --universe universe.csv --work $S/work --store $S/store
    $P -I score.py --store $S/store --stage discovery      # writes frozen.json
    $P -I score.py --store $S/store --stage all
    $P -I report.py results.json variants.csv
    $P -I posthoc.py --store $S/store > posthoc.json
