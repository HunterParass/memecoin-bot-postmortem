# Ten research questions (Sept 26 2026)

All tests use real pump.fun data (pump.fun's own API), 0.07 SOL trades (the 0.8 SOL bankroll), real
fees (PumpSwap ~1.25% a side on small coins, curve ~1.25%, Jupiter 0.5% on new coins, network fees,
slippage), and a time split: patterns are found on the earlier period and checked on the later one.
The baseline to beat: the migration rule on 2,408 graduations loses **−7.2% a trade** with real fees
(−1.1% before any costs). Background: [REAL_DATA_RESULTS.md](REAL_DATA_RESULTS.md),
[PROFITABLE_BOTS.md](PROFITABLE_BOTS.md).

| # | Question | Answer |
|---|---|---|
| 1 | Do trench/safety filters (dev sold, bundles, top holders, flippers, buyers) predict post-graduation results? | They sort bad from worse (a few % a trade); nothing turns profitable |
| 2 | Does following Telegram calls make money? | **No: −10% to −16% a trade** |
| 3 | Are some call channels worth following? | Not testable: the dataset is one channel |
| 4 | Do serial launchers' coins do worse? | **Yes, by 5–10 points a trade**; even the best creators' coins lose |
| 5 | Do hot market days beat quiet ones? | Slightly the opposite; every bucket loses |
| 6 | Time of day / day of week? | 20:00–24:00 UTC was least bad in both periods; still not profitable |
| 7 | Buying on the bonding curve instead? | **No: −10% or worse** (same study as #2) |
| 8 | Better exits under real fees? | No combination is profitable; best −7.8% |
| 9 | Big buys (5+ SOL) right after graduation? | No signal; early sell pressure is a bad sign |
| 10 | Narratives (AI, animals, politics, hype)? | No theme stands out |
| 11 | Buy late on the bonding curve and sell into pump.fun's BOOST buyback? | **The one lead: +9% a trade in Sept, but −5% in the month before** |
| 12 | Does rising pump.fun activity (fees, DefiLlama) predict better trades? | No: the period matters, not the fee trend |
| 13 | Buy right after graduation and sell into the BOOST? | **No: −5% to −7% a trade**; same-block bots take the pop |
| 14 | Can something known a day ahead tell good BOOST days from bad? | No robust signal (SOL trend, activity, recent graduation share) |
| 15 | Are our fee assumptions right? | Yes, within ~0.1 point a side (pump.fun's published tiers) |

## 1. Trench / safety signals from the bonding-curve trades

`research/trap_signals_study.py` rebuilds, from every bonding-curve trade before graduation, the signals
trench traders filter on (and the bot partly checks): top-holder share, launch-bundle share (first 5
seconds), creator selling, flipper share, number of buyers, churn per wallet, the final rush, curve
length. 315 graduated coins with a complete curve so far (random sample of the 2,408), outcome = buy at
minute 7 after graduation with the bot's exits and real fees, split at 2026-08-13:

| signal | early | late |
|---|---|---|
| all coins | −11.7% | −12.9% |
| top wallet holds 3–5% of the curve buys | −9.8% (51) | −10.1% (51) |
| top wallet 5–8% | −16.0% (54) | −11.8% (66) |
| top wallet 8–12% | −20.6% (27) | −15.1% (18) |
| churn under 1 SOL per wallet (little wash-like trading) | −3.4% (26) | −8.8% (43) |
| churn 1–2 SOL per wallet | −14.4% (107) | −13.6% (99) |
| creator sold half+ before graduation | −12.3% (125) | −12.1% (100) |
| creator held | −9.8% (32) | −13.2% (58) |

Concentrated holders and heavy churn (wash trading) are consistently worse, which backs the bot's
holder-concentration and organic-volume checks. (Update with 460 coins: the churn gap narrowed in the
later period, −12.5% vs −10.7%, and the top-holder pattern held only partly. Treat both as weak.) Launch bundles, creator selling, flippers, buyer count
and the final rush were inconsistent between periods. The best buckets still lose 3–10% a trade, and
combining the two good filters leaves too few coins (11) to judge. **Filters sort bad from worse; they
don't find winners.**

## 4. Creator track record

`research/creator_study.py`: the creator of each graduated coin (the opening buyer on its curve, from
the trap study) and their other launches from pump.fun. 251 coins with a known creator history, outcome
= buy at minute 7 after graduation, split in time:

| creator before this coin | early | late |
|---|---|---|
| first coin | −11.6% (106) | −4.5% (85) |
| 20+ earlier launches (serial) | −17.7% (6) | −15.6% (25) |
| earlier coins, none graduated | −18.7% (13) | −15.0% (28) |
| an earlier coin graduated | −7.8% (6) | −6.8% (13) |

Serial launchers and creators whose earlier coins all died are 5–10 points worse in both periods, which
supports the bot's reputation check (serial launchers, previous dumps). It filters out the worst; the
best group still loses.

**What changed in the bot:** before buying a graduated coin, the bot now asks pump.fun for the creator's
whole launch history (one cached request per creator; a failed lookup never blocks a trade) and rejects
creators with 20+ earlier launches, or 5+ earlier launches of which none graduated
(`reputation.creator_history`, `max_creator_launches`, `max_launches_without_graduation`). Before this
it only knew launches it had seen itself while running.

## 2 and 7. Following Telegram calls (and buying on the curve)

`research/calls_study.py`: all 8,023 calls of [SmugCalls](https://t.me/SmugCalls), an automated
channel that posts when its filters fire (Jun – Sep 2026, every call kept, failures included). Buy 1 or
5 minutes after the call on the bonding curve (~1.25% fee + ~2% slippage a side), sell at a stop or
target or after 6 hours:

| entry | stop / target | trades | avg | median | win rate |
|---|---|---|---|---|---|
| 1 min after the call | −30% / +100% | 8,013 | −9.6% | −35.9% | 19% |
| 1 min after | −30% / +50% | 8,013 | −10.0% | −35.9% | 30% |
| 1 min after | −50% / +100% | 8,013 | −13.6% | −54.6% | 24% |
| 1 min after | −90% / +1000% (moonshot) | 8,013 | −32.4% | −72.3% | 5% |
| 5 min after | −30% / +100% | 7,971 | −12.1% | −35.9% | 14% |
| a random minute instead of the call | −30% / +100% | 2,754 | −15.7% | −17.9% | 8% |

Every market-cap band at the call loses 9–15%. The calls carry a little information (a random minute
does worse), but nowhere near enough to cover curve costs. The channel advertises peak multiples
(the dataset's "peak" reaches thousands of x); a peak you could only sell at the exact top is not what a
follower gets.

## 5 and 6. Market heat, hour, weekday

Migration trades on 2,408 graduations (1,120 trades), split at 2026-08-13:

| hour of graduation (UTC) | early | late |
|---|---|---|
| 00–04 | −10.6% (115) | −6.0% (67) |
| 04–08 | −12.6% (107) | −2.1% (66) |
| 08–12 | −13.8% (114) | −3.7% (71) |
| 12–16 | −9.9% (133) | −4.8% (63) |
| 16–20 | −9.4% (103) | −2.8% (88) |
| **20–24** | **−3.4%** (119) | **+2.9%** (74) |

20:00–24:00 UTC (US afternoon/evening) was the least bad window in both periods; with ~100 trades a
bucket this could still be luck. Weekdays were inconsistent (Friday −16.8% early, +6.7% late).
Market heat (called graduations per day over the previous 3 days): quiet days −7.5% / −1.2%, busy days
−11.4% / −2.1%. No bucket is profitable.

## 8. Exits under real fees

Stops 15–45% x first targets +20% to +100% (sell all or half), on 2,344 graduations: best in the early
period −7.8% (15% stop, +30% target), −7.2% in the later one; the current exits −9.9% / −2.7%.
Nothing is profitable, and the ranking flips between periods.

## 9. Big buys right after graduation

132 coins with trades in their first hour after graduation (from the copy-trading data): a 5+ SOL buy
in the first 5 minutes changed nothing (median move from minute 7 to minute 37: −49.9% with one,
−40.1% without). When sellers made up most of the first 5 minutes' volume, 0 of 16 coins went up,
which supports the bot's existing "buys must beat sells" check.

## 10. Narratives

By ticker theme (1,120 migration trades): AI/tech −11.4% / −1.4%, animals −9.0% / −1.4%,
politics/celebrities −7.9% / −9.0%, money/hype −15.9% / +4.9%, everything else −9.9% / −2.8%.
No theme holds up (small samples). Same-name copycats vs originals after graduation: no consistent
difference either.

## 11. Buy late on the curve, sell into the BOOST (the one lead)

Since 2026-07-21 pump.fun buys back 17.6 SOL of each graduated coin over its first 5 minutes (BOOST).
Test on the called tokens (graduated or not): buy when the price reaches a share of the graduation
price (411 SOL market cap) while still on the curve; sell a few minutes into the BOOST if it graduates,
or at a stop, or after 6 hours. Curve buy ~1.25% fee + 2% slippage, PumpSwap sell ~1.25% + Jupiter 0.5%
+ 1% slippage, network fees.

| entry, stop, exit | before BOOST existed | Jul 21 – Aug 21 | Aug 21 – Sep 25 |
|---|---|---|---|
| 60% of the graduation price, −30% stop, sell 3 min into BOOST | −5.8% (603) | −5.1% (1,052) | **+9.1%** (963) |
| 40% / 50% / 70% / 80% of the graduation price | | −5.6 / −5.7 / −6.7 / −2.8% | +4.8 / +6.9 / +9.2 / +3.4% |
| 60%, sell right at graduation / +1 / +2 / +4 / +5 min | | −4.7 / −4.9 / −4.9 / −4.5 / −5.1% | +2.8 / +5.0 / +7.2 / +10.1 / +11.5% |

By half-month (60%, −30%, +3 min): late July −4.1%, early Aug −4.5%, late Aug +2.9%, early Sept
+8.8%, late Sept +9.9% (roughly 30% of entries graduate and pay +60–100%; the rest hit the stop).

- **BOOST helps this trade** (about 7 points better than before BOOST existed), and later exits inside
  the BOOST window beat selling at the moment of graduation.
- **It only worked in the last five weeks** as the memecoin market heated up (SOL $76 → $118). It lost
  in the month before, so it depends on the market, like everything else we tested.
- The tokens were picked by a call channel's filters; tokens the bot finds itself may graduate less often.

**Forward test on every new coin (Sept 25–26, 5,411 coins, none picked):** 1.3% reach 60% on the curve,
44% of those graduate; the trade made +8.7% on 63 closed trades (+11.9% on the 55 near their high), good
early in the evening and losing late at night. The call-channel selection wasn't what made it work.
Details in [POSTMORTEM.md](POSTMORTEM.md).

**Realistic stop fills (Sept 26, night):** all of the above filled stops at the stop price. Coins often
crash through it within a second; with fills matched to second-by-second replays the history is
**−6.0% a trade** (Aug 21 – Sep 25: +0.4%; with the switch −2.1%) and the forward test −4.8%. See
POSTMORTEM.md, "Realistic stop fills".

What changed in the bot: this trade is now its own strategy, `strategies.boost` (on by default, paper
mode). It records every trigger as a shadow trade and only buys while those shadow trades were
profitable over the last 24 hours. The full breakdown (who graduates, what the stop does, the switch)
is in [POSTMORTEM.md](POSTMORTEM.md) and `research/boost_study.py`.

## 12. pump.fun activity as an on/off switch

pump.fun's daily fees ([DefiLlama](https://defillama.com/protocol/pump)) went from ~$1.7M in mid-July to
~$4–7M in August–September, the same months our trades improved. But "activity rising" (7-day average
over 30-day average, using only the previous day's data) didn't separate good trades from bad:

| fees, 7-day / 30-day | migration early | migration late | BOOST trade early | BOOST trade late |
|---|---|---|---|---|
| flat (0.9–1.1) | −10.3% (173) | −2.0% (131) | −3.9% (213) | +6.8% (476) |
| rising (≥ 1.1) | −10.5% (453) | −2.9% (298) | −5.4% (839) | +11.4% (487) |

The later period is better in every row regardless of the fee trend. Whatever changed in late August
isn't captured by this simple switch, so it isn't a usable filter yet.

## 13. Buy right after graduation, sell into BOOST

If the BOOST lifts the price, why not buy the moment a coin graduates? On 2,344 graduations, buying at
the first full minute after graduation (0.98x the graduation price on average) and selling 2, 3 or 4
minutes after it was flat before costs in every period (−0.6% to +1.9%), so **−5% to −7% a trade after
fees**. Bots that buy in the graduation block already capture the pop. The BOOST trade's profit comes
from holding through graduation: the last 40% of the curve plus the pop, which is only available to
coins bought *before* they graduate.

## 14. Knowing good BOOST days in advance

The BOOST trade lost 5% a trade in its first month and made 9% after. Candidates measured before
each day (no look-ahead): SOL's 7-day trend, the call channel's activity, the number of BOOST triggers
the day before, and the share of recent triggers that graduated. Split at the median, some looked good
in both periods: a low recent graduation share was +1.1% vs −11.0% and +10.8% vs −2.5%. Measured
trade by trade with 24–120 hour windows, the buckets jumped around and flipped direction between
windows. **No usable day-ahead signal.** The shadow switch (the bot's own recent results) remains the
on/off rule.

## 15. Fees, Cashback Coins, Mayhem Mode (pump.fun docs and news)

- [Fees](https://pump.fun/docs/fees): bonding curve 1.25% a side (0.30% creator + 0.95% protocol);
  PumpSwap 1.25% up to 420 SOL market cap, then 1.20% to 1,470 SOL, falling in 24 tiers to 0.30% above
  98,240 SOL. The bot's cost model now uses this exact table. The old approximation was within
  ~0.1 point a side, so no earlier result changes. Also fixed: paper-mode sells of graduated
  coins had been charged 0.25% instead of the PumpSwap tier, flattering paper results by ~1 point
  a trade.
- [Cashback Coins](https://www.dextools.io/news/pump-fun-cashback-coins-solana-memecoin) (Feb 2026):
  a creator can send the 0.3% creator share to traders instead, claimable in pump.fun's app. At most
  0.6 points a round trip, on some coins, and not automatic for a bot. Not pursued.
- [Mayhem Mode](https://pump.fun/docs/mayhem-mode): pump.fun's AI agent gets an extra 1B tokens and
  trades them randomly for 24 hours. These coins use a different curve, and BOOST normally doesn't
  apply to them ([KuCoin](https://www.kucoin.com/blog/pump-fun-boost-mode-explained)). The scanner
  already skips non-standard curves.
- BOOST raised pump.fun's graduation rate from ~0.8% of launches in June to 4.7–6.7% in late July
  ([The Block](https://www.theblock.co/post/409815/pump-fun-token-graduation-rate-jumps-boost-changes-launch-incentives)):
  other traders buy late on the curve for the same reason we do.

## Bottom line

Twelve questions, one lead, and one change to the bot (the creator-history check). Price, volume, holder, creator-behaviour, timing, narrative, call-following
and copy-trading signals all lose money after pump.fun's fees on fresh coins; safety-style filters sort
bad from worse. The exception is buying late on the curve and selling into BOOST, which made +9% a
trade over the last five weeks and lost before that. Worth paper-testing, not worth real money until
the paper results agree.
