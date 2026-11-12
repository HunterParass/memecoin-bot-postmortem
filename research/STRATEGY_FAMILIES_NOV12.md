# Stock-market strategy families on the BOOST rule's buys (Nov 12)

The owner asked (Nov 12) to test the strategies from a TikTok ("Session open momentum" on the NASDAQ-100, 5-minute
bars; "XAUUSD 3x Speed" on gold, 1-hour; "UK100 3x Drop" on the FTSE 100, 1-hour; "NQBlade" on the NASDAQ-100,
3-minute) and SSRN's catalogue of trading strategies, on our coins. Script: research/strategy_families_nov12.py.

## In plain English

1. **The four named strategies aren't published anywhere** (searched Nov 12): they look like a course's own names.
   "Session open momentum" is a known family (the opening-range breakout: trade the direction of the first minutes
   after the market opens; Zarattini & Aziz, SSRN 4416622, 2023; independent replications report the edge goes to
   about zero after trading costs). "3x Speed" and "3x Drop" read as "a move three times faster than usual" and
   "buy after a big drop". NQBlade: nothing found.
2. **SSRN's thousands of strategies boil down to a dozen families** (momentum, reversal, time of day, day of week,
   volume, "lottery" coins...), and most don't survive out of sample even in stocks (McLean & Pontiff 2016: the
   average published anomaly loses about a third after publication). So we tested the families, not the papers.
3. **10 families, each chosen on Sept 25 - Oct 8 and scored once on Oct 9-16** (F, the bot's own look's buys, at
   the audited costs; a family had to beat p < 0.005 because 10 were tried):
   - **8 failed**: session open, US session hours, "3x speed", "3x drop", 3 losses in a row, intraday momentum,
     yesterday's momentum, weekends. Some looked great on the first half (US hours +32 points a buy) and vanished.
   - **2 held, and they are one finding: skip the busiest coins.** A coin whose last 5 minutes before the trigger
     traded 100+ SOL (the busiest third): skipping those raised the second half's mean from +6.4% to +16.3% a buy
     (kept minus all **+9.7 points a buy, p < 0.001**); the "one very big buy" version +8.5 (p 0.003).
4. **Why it may be real:** it held in both halves and at every cut from the busiest half to the busiest quarter;
   busy coins graduate as often (83-86% vs 85-89%) but their sale pays far less (graduates: +7% vs +33% in the
   second half). That is what crowding would do: more holders selling into the same buyback (crowding watch D).
5. **Why it may not be:** F has been searched many times; one more lucky feature is possible. **The honest next
   step is a forward test on data nobody has looked at** (the buys since Oct 17, blinded): proposed to the owner as
   test V. Nothing changes in the bot until it reads.

## The table (F, look buys; TRAIN Sept 25 - Oct 8: 345 buys, +15.2% a buy; TEST Oct 9-16: 392, +6.4%)

| family | its condition | TRAIN's pick | TEST: kept minus all, points a buy | p |
|---|---|---|---|---|
| session open | trigger 13:30-14:30 UTC | keep (22 buys) | +9.5 (33 kept) | 0.32 |
| US session | trigger 13:30-20:00 UTC | keep | +1.2 | 0.75 |
| 3x speed | last minute's volume >= 3x the 5-minute pace | keep | +1.6 | 0.24 |
| 3x drop | far under its peak (top third) | keep | -2.8 | 0.76 |
| 3 losses in a row | the bot's 3 latest known results all lost | keep | -3.0 | 0.31 |
| intraday momentum | afternoon buy after a good morning | skip | -3.7 | 0.45 |
| time-series momentum | yesterday averaged above 0 | keep | -4.4 | 0.86 |
| weekend | Saturday or Sunday | skip | +5.1 | 0.19 |
| **volume** | **5-minute volume >= 100.6 SOL (top third)** | **skip** | **+9.7** | **< 0.001** |
| lottery (MAX) | the biggest single buy in 5 minutes, top third | skip | +8.5 | 0.003 |

p: re-draws of the kept labels within each day (whole days for the day-level families), 4,000, seed 12.

The volume skip at other cuts (kept minus all, TRAIN / TEST): the busiest half +2.7 / +16.8, third +5.8 / +9.3,
quarter +8.1 / +3.1, tenth +2.9 / -1.0.

## Sources

- Zarattini, C. and Aziz, A. (2023), "Can Day Trading Really Be Profitable?", SSRN 4416622
  (https://papers.ssrn.com/abstract=4416622); a replication on five indices, "gross reproduced, net zero"
  (https://www.mql5.com/en/blogs/post/776235).
- Gao, Han, Li and Zhou (2018), "Market intraday momentum", Journal of Financial Economics 129(2).
- McLean, R. D. and Pontiff, J. (2016), "Does Academic Research Destroy Stock Return Predictability?", Journal of
  Finance.
- Bali, Cakici and Whitelaw (2011), "Maxing out", Journal of Financial Economics (the MAX / lottery effect).

Blinding: F only (triggers Sept 25 - Oct 16, already read); nothing from Oct 17 on.
