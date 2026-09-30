# Why the bot loses: a post-mortem (Sept 25 2026)

The question: why does the bot lose money, and what is worth fixing? To answer it, the migration
strategy's average trade was split into parts, switching one thing on at a time. The migration
strategy was the bot's main strategy, and momentum is already off. The data is 2,344 unbiased pump.fun
graduations from Jun to Sep 2026, giving 1,120 migration trades at 0.07 SOL with real fees. Scripts:
`research/pnl_attribution.py` and `research/boost_study.py`.

## The short answer

| step | avg trade | what it tells us |
|---|---|---|
| hold the coins we buy for 6 h (no exits, no fees) | **−51.2%** (median −87%) | the coins themselves collapse |
| same, random entries in the same 7–90 min window | −29.9% | we pick coins that fall *harder* than average |
| add the bot's exits (still no fees) | **−1.1%** | the exits rescue 50 points, and that's all the edge we have |
| random entries with the same exits | −3.9% | our selection is worth only **+2.8 points** |
| add real fees | **−7.1%** | fees cost 6 points a trade |

**The bot has no edge to begin with, and fees turn "roughly even" into a steady loss.** The coins
graduated on pump.fun lose half their value within hours on average. Buying the ones that are pumping
makes it worse: buying a pump means buying from whoever pumped it. The stop-loss is the only thing
between us and that decline. Our picks beat random picks by under 3 points, and a round trip costs 6.

## Where the 6 points of fees go (0.07 SOL trade)

| cost | points per round trip | avoidable? |
|---|---|---|
| pump.fun venue fee (0.95% to the coin's creator + ~0.3% pool/protocol, each side) | 2.4 | no, as long as we trade coins under $300k market cap on PumpSwap |
| network fees (priority fee + base fee, 2 transactions) | 1.5 | partly: lower priority fees for trades that aren't a race |
| Jupiter's 0.5% fee on coins under 24 h old | 1.0 | yes, with direct pump.fun/PumpSwap swaps (engineering work) |
| slippage beyond price impact | 1.0 | a little |
| price impact | 0.2 | no (already small at this size) |

Even with every avoidable cost removed, the migration strategy would still lose about 4% a trade. **No
cost fix alone rescues it.**

## The shape of the losses

- **Win rate 29%.** At our average win (+39.6%) and loss (−26.4%), break-even needs **40%**.
- **70% of trades hit the 22% stop** and lose −26.8% on average (gaps past the stop, plus fees).
- **All the profit is in the best 10% of trades** (+88% on average). Without them, the average trade is −17.6%.
  One big winner can make a good day, but over hundreds of trades the math loses.
- **Latency hurts but isn't the problem:** entering 1 / 2 / 5 minutes later costs 0.4 / 1.2 / 2.3 points.
- **Size:** 0.03 SOL −8.9%, 0.07 −7.1%, 0.25 −6.4%, 1.0 −7.8%. Bigger trades dilute network fees, until
  the pool gets too thin.

## Why this happens (the market, not the code)

Fresh memecoins are a negative-sum game for traders:

1. **The house takes a cut.** pump.fun, the coin's creator, the pool and Jupiter take about 4.5% of every round trip, plus
   network fees.
2. **The average coin goes down.** Supply keeps growing (~20,000 launches a day), so money leaves the older coins. Most
   graduated coins are sold off by their early holders within hours.
3. **The people who profit are ahead of us in the queue:** insiders who launch and bundle their own coins,
   snipers in the same block, and a small set of traders with private information. A home PC reacting in
   1–5 seconds to public data is behind all of them (see [PROFITABLE_BOTS.md](PROFITABLE_BOTS.md)).

Every signal we tested sorts bad trades from worse ones but doesn't create an edge. That covers
price, volume, holders, creator history, timing, narratives, Telegram calls and copy trading
([DEEP_RESEARCH.md](DEEP_RESEARCH.md)).

## The one structural edge: pump.fun's BOOST buyback

Since 2026-07-21, pump.fun buys 17.6 SOL of every coin in the 5 minutes after it graduates. That is a
known buyer with a known schedule, and the only positive flow we have found. The trade: buy on the
bonding curve when the price reaches 60% of the graduation price, sell 3 minutes after graduation
(into the buyback), stop at −30%. On 2,015 called coins since BOOST began:

| outcome | share | avg |
|---|---|---|
| graduated, sold into BOOST | 30% | **+89.8%** |
| graduated, but the stop sold first (half before graduation, half in the dump right after) | 35% | −35.6% |
| never graduated, stopped out | 35% | −35.6% |
| **all** | | **+1.7%** (−5.2% Jul 21–Aug 20, **+8.7%** Aug 21–Sep 25) |

- The payoff is two-sided and capped: about +90% or about −36%. Unlike the migration strategy, it doesn't depend on
  rare moonshots, so the average is more reliable.
- **The stop matters:** without it, coins that never graduate lose 88%. −20% to −40% stops all work;
  −30% is in the middle.
- **Entering near the coin's high is better.** Entries within 15% of the coin's peak did −4.0% / +11.5% in the two
  periods, vs −13.5% / −3.1% for coins that had already been rejected 15–30% below a higher
  wick. It held in both periods.
- **It runs hot and cold.** The daily average swings from −32% to +68%, and good days tend to follow good
  days (lag-1 correlation 0.17). So the bot can watch its own shadow trades. It records every
  trade it *would* have made, resolves each from pump.fun's candles, and only trades while the last
  24 hours of those shadow trades are in profit. On the history, that does:

  | switch | trades | avg | total (points) |
  |---|---|---|---|
  | always on | 2,015 | +1.7% | +3,394 |
  | last 24 h of shadow trades > 0 | 971 | +5.5% | +5,319 |
  | last 72 h > 0 | 1,083 | +6.4% | +6,895 |
  | last 20 shadow trades > 0 | 943 | +8.1% | +7,597 |
  | last 30 shadow trades > 0 | 1,002 | +4.6% | +4,626 |

  Most versions beat random subsets of the same size (95th percentile ≈ +4.5%), but not all. The
  switch is modest evidence of an edge. It is a strong safety device: when the trade stops working, the
  bot stops trading it on its own.

**Caveats:** these coins were picked by a call channel. A forward test on *every* new pump.fun coin is
running (`research/boost_forward_test.py`). The trade also lost money for its first month, and the last
few days (Sep 21–25) were −3.9% on 46 trades.

## The rebuild plan, ranked by impact

| # | change | worth (points per trade) | status |
|---|---|---|---|
| 1 | **Stop trading the migration strategy.** It has no edge after fees | +7 on every trade not taken | done: off by default (a `config.yaml` copied earlier still says `enabled: true`) |
| 2 | **BOOST strategy** with its own scanner, the research's exact rules, and the shadow-trade on/off switch | +2 to +8 on history (unproven on unselected coins) | built (`strategies.boost`), paper only |
| 3 | Only buy BOOST coins near their high (within 15% of the peak) | +2 to +3 | built into #2 |
| 4 | Cheaper execution for BOOST: it is not a race, so the buy pays a lower priority fee (0.0002 instead of 0.0005 SOL; sells keep the normal fee) | ~+0.5 | done |
| 5 | Direct pump.fun / PumpSwap swaps instead of PumpPortal/Jupiter (no 0.5% fee a side) | ~+1 | later: needs on-chain testing |
| 6 | Bigger trades (0.15 SOL) once paper results are positive | ~+0.7 | only after proof |

**What won't help:** more indicators, more filters on the migration strategy, tighter or looser exits,
copy trading from home, and following Telegram calls. All of these were tested, and all lose after fees.

## How the BOOST strategy works in the bot

1. **Scanner** (every 5 s): pump.fun's list of the bonding-curve coins traded in the last few seconds.
   It keeps coins on the standard curve that are under 12 hours old. The first time one is at 60–80%
   of the graduation market cap and within 15% of its all-time high, that is a trigger. Each coin
   is judged once.
2. **Shadow book**: every trigger is recorded, whether it's bought or not. From 90 seconds on, the bot
   asks pump.fun whether the coin graduated and replays the trade on its 1-minute candles with the
   same stop, the same BOOST exit, and the bot's own fee model. Checked against the research on 120
   real trades: same outcome on all 120, and the average is 1.2 points lower because the bot also
   counts PumpPortal's 0.5% buy fee.
   One limit: when a coin crashes within a single minute, the candles only show that the stop was
   hit, not how far past it the price fell. The replay then fills at the stop, and the real sell comes
   in lower. In the first paper run, a coin that went from 7% to 67% and back to 23% of the graduation
   price in two minutes lost 37% in the shadow book and 50% in the paper trade. Shadow results
   therefore run a little better than real ones.
3. **Switch**: a real (paper) buy only happens once 20+ shadow trades have closed in the last 24 hours
   and they average above 0%. A fresh bot therefore watches for a while before it trades. That warm-up
   takes hours, and more when the market is slow.
4. **Position**: priced from the curve account on-chain every 2 s. The same read shows the moment the
   curve completes, which starts the 3-minute BOOST clock. After graduation the bot looks up the new
   PumpSwap pool and prices it on-chain too. Exits: −30% stop, everything sold 180 s after graduation,
   a second try at 300 s if that sell failed. A coin still on the curve after 30 minutes is sold.
   99% of trades resolve sooner, but stuck coins blocked a slot in the paper run.

**Exit variants tested on the history (all within noise of the current exits, so none adopted):**

| exits | Jul 21 – Aug 20 | Aug 21 – Sep 25 |
|---|---|---|
| current: −30% stop, sell 180 s after graduation | −5.2% | +8.7% |
| stop only before graduation | −6.1% | +7.4% |
| −30% before graduation, −20% after | −4.5% | +8.6% |
| half at graduation, half at 180 s | −5.0% | +5.8% |
| trailing stop 25% below the post-graduation high | −9.7% | −1.8% |
| stop only before graduation, sell at 270 s | −4.6% | +8.7% |

Price-chart features at the trigger (recent % change, volume, volatility, entry level, time of day,
minutes since the call) don't predict which trades end in a BOOST sale either. Models trained on one
period and ranked on the other didn't rank the same way twice. Only "close to its high" held up in
both periods, and that is already a rule.

**First live paper runs (Sept 25, 35 minutes, switch forced on):** COLONY was bought at 72% of the
graduation price. It graduated 4 minutes later and was sold 182 s after that for +85%, matching its
shadow trade (+85%). TRADE was a one-minute pump-and-dump and was stopped at −50%. Also found and fixed:
- Mixing a lagging indexer price with the on-chain one faked a stop and a "crash".
- After graduation, the curve account reads as zeros, so graduations went unnoticed.
- A restart judged a coin a second time.

**First look at all coins, not just called ones** (forward test, 2,228 launches between 18:00 and
21:00 UTC Sept 25): 36 coins (1.6%) reached 60% of the graduation price on the curve, and 56% of those
graduated. Of 31 trades closed: 10 sold into BOOST and 21 were stopped, for an average of **+23%** (median −36%,
26% winners). Coins near their high (29 closed) averaged +27%. That's the right direction, but it is one
evening of about 12 triggers an hour, in the same hot stretch the history liked. The full test runs overnight.

## How strict the shadow switch should be (Sept 26)

Replaying the Jul–Sep trades (2 slots, 0.8 SOL, 5% a trade): trade only while the shadow trades that
closed in the last 12, 24 or 48 hours averaged above a threshold.

| last 24 h above | trades | avg a trade | worst drawdown | Jul–Aug avg | Sep avg |
|---|---|---|---|---|---|
| 0% (old default) | 922 | +5.1% | 78% | −6.5% | +11.5% |
| +2.5% | 831 | +6.5% | 70% | −4.9% | +11.8% |
| **+5% (new default)** | 731 | **+7.2%** | **50%** | −4.0% | +11.6% |
| +7.5% | 631 | +7.4% | 50% | −3.6% | +11.3% |
| +10% | 538 | +4.7% | 62% | −5.5% | +8.2% |

The 12 h and 48 h windows show the same pattern: a margin of +2.5% to +7.5% beats 0%. The bad
month still loses under every setting. The switch limits the damage; it can't avoid it. Scaling the
size to the recent edge instead of on/off helped less (worst drawdown 62–66%).

## BOOST and the bot's risk rules

The bot's risk rules were written for strategies that win more often than they lose. BOOST wins ~30%
of trades (about +90%) and loses the rest (about −36%). Replaying its Jul–Sep trades through the rules
(2 slots, 0.8 SOL, ~6% of the balance a trade):

| risk rules | always on | with the shadow switch |
|---|---|---|
| all current rules | **auto-paused for good after 25 trades** | **auto-paused for good after 43 trades** |
| no strategy auto-pause | 1,100 trades, 0.8 → 4.6 SOL | 718 trades, 0.8 → 8.0 SOL |
| also no loss-streak cooldown | 1,201 trades, 0.8 → 15.7 SOL | 825 trades, 0.8 → 13.3 SOL |

So BOOST is exempt from both. The shadow switch turns it off and back on instead. The daily loss
limit and the 25% kill switch still apply. The balances assume the history repeats and fills never get
worse at larger sizes; the useful part is the comparison between rows.

**How volatile it is:** even with the switch, the replay dropped 49% (at 4% of the balance a trade) to
74% (at 6%) below its peak along the way, and fell 25% within its first one to two weeks. In paper mode
the kill switch will probably fire at some point. That's the safety net working, not a bug: look at
`memebot report`, then `memebot reset-kill-switch` to carry on paper testing. With real money, a
strategy this volatile needs a bankroll you can afford to see halved.

**Overnight forward test (Sept 25, 18:00–23:30 UTC, 4,216 new coins, all of them, none picked):** 59 coins
(1.4%) reached 60% of the graduation price on the curve, and 46% of those graduated. Of 50 closed trades,
14 were sold into BOOST (averaging +151%, 12 of them profitable) and 36 were stopped: **+15.8% a trade**
(median −37%, 24% winners). Coins near their high did +19.3% on 45 trades, the rest −15.4% on 5. By
hour of entry: +47%, −33%, +59%, +4%, +38%. The bot's own shadow book, on different coins between
21:40 and 23:30, came out at −10.2% on 22. Combined, that's about +6% on 72 trades: encouraging, still
far from proof. Entry level (60–80%) and coin age showed no consistent pattern.

**The whole night (Sept 25 18:00 – Sept 26 01:30 UTC, 5,411 new coins, read Sept 26 02:00):** 68 coins
(1.3%) reached 60% on the curve, 44% of them graduated. Of 63 closed trades, 16 were sold into BOOST, 43
stopped and 4 ran to 6 hours: **+8.7% a trade** (median −37%, 22% winners). Near the high: **+11.9% on
55**; the 15 BOOST sales among them averaged +138% (12 profitable). The good hours came first (18:00–21:00:
+42%, −31%, +59%, +7%) and the late evening lost (22:00–01:00: 11 trades, 1 winner), the same stretch in
which the bot's own shadow book showed −10% on 22. The shadow switch (+5% over 24 h, 20 trades, no
look-ahead) would have turned on at 19:44 and traded 34 of the 55: **+14.9% a trade**. So far: positive,
shrinking as the night went on (+23% on 31, +16% on 50, +12% on 55), and moody by the hour, which is
what the switch is for. Combined with the bot's own 22: about +6% a trade on 77.

## Realistic stop fills: most of the BOOST edge was a candle artifact (Sept 26, night)

Every BOOST number above came from 1-minute candles, and the candle replays filled a stop at the stop
price. Replaying the forward test's trades trade by trade (pump.fun's trade history, our reaction 2 s
after the price goes through the stop, filling at the median price of the trades within a second)
showed coins often crash straight through the stop: one wallet dumps its bag and the price is 50–95%
lower a second later. On 21 forward trades: **−4.8% a trade second by second, +9.5% on candles.**
The 15 stops filled at −50% on average, not −37%.

A candle rule that matches those fills: the stop fills halfway between the stop price and the candle's
low (−52% on the same 15 stops). Replaying the whole Jul–Sep history (2,015 trades) with it:

| | stop fills at the stop price | realistic stop fills |
|---|---|---|
| all | +1.7% | **−6.0%** |
| Jul 21 – Aug 21 | −5.2% | −12.3% |
| Aug 21 – Sep 25 | +8.7% | **+0.4%** |
| with the shadow switch (+5%, 24 h, 20 trades) | +7.3% | **−2.1%** |

With realistic fills nothing tested is positive in both halves: entry at 50–90% of the graduation price,
stops from −15% to −40% or none, giving up after 5–20 minutes on the curve, selling 60–240 s after
graduation, only coins near their high. The best late-period results (+2% to +4%) come with −5% to
−13% in the earlier month. The calibration rests on 15 stops and was 2 points harsher than the real
fills on them, so the truth may be a little better than the table, but not +9%.

The full second-by-second replay of the forward test (50 of 63 trades; the busiest winners kept
failing to download, so this sample leans to losers) confirms the gap: **11.8 points a trade worse
than the candle replay** (±7.3). Stops filled at −48.5% instead of −36.6%, BOOST sales at +135%
instead of +149%. Applied to all 63 forward trades, that makes the night about −3% a trade.

**Who crashes the stops?** In the 16 trades that fell far through (−45% or worse), the biggest seller in
the seconds around the crash was never the creator. In 13 of them it had bought within two minutes
before our entry, and most crashes came 0.1–1.5 minutes after it. Twice a single wallet sold 57–59% of
everything bought on the curve (about 68 SOL) seconds after our entry. The 60% trigger often fires at
the top of a quick pump-and-dump. Neither obvious counter helps on the history with realistic fills:
waiting 1–3 minutes and buying only if the price held (−14% to −16% early, −5% to +2% late), or skipping
coins that just spiked (−6% to −13% in one half or the other).

**What changed in the bot:** the candle replay (shadow book, switch, variants, `backtest-boost`) now
fills stops halfway to the candle's low (`STOP_FILL` in memebot/strategy/boost.py), and closed shadow
trades from the last 14 days are re-scored automatically. The second-by-second replay (#136) keeps
checking the rule on our own trades. Expect the shadow switch to stay off most of the time: that is the
switch telling the truth.

**What it means:** as specified, BOOST has no reliable edge after realistic fills, like every other
strategy tested. The remaining hope is selection: not buying the coins that get dumped on. The dumpers
are recent large buyers, not creators, so the test is whether a few wallets holding a big share of the
supply at the trigger (top-1 / top-10 holders, recorded with a private RPC, #107/#108) predicts the
crashes. That can't be tested on the history (no holder snapshots); it needs a few weeks of shadow
trades with the holder data.

## Mass tests with realistic fills (Sept 28)

**BOOST, 1,800 rules** (`research/boost_sweep.py`): entry at 40–90% of the graduation price, near-the-high
filter, stops from −15% to none, giving up after 5 minutes to never on the curve, selling 60–420 s after
graduation, break-even stops, trailing stops, take-profits, coin age. Three periods: H1 (called coins,
Jul 21 – Aug 21), H2 (Aug 21 – Sep 25), F (the forward test on every new coin). Stops fill halfway to the
candle's low; the BOOST sale is priced inside the minute it happens (the next candle's open was up to a
minute late, while the buyback still lifts the price, and flattered every sale).

- No rule is clearly profitable. 10 of 897 in the refined grid are positive in all three periods, about
  what luck gives.
- The best region: **enter at 80–85% of the graduation price, no stop, sell ~300 s after graduation**:
  about +0.7% / +6.5% / +11% (H1 / H2 / F; standard errors 4, 7 and 40). At 80%, 87% of coins go on to
  graduate (+13% to +22% each) and the rest lose ~88%. That is far better than the current rules in the
  cold month (−11.9% ± 2.5) and no worse elsewhere, but not proven positive.
- Stops, trailing stops and take-profits all hurt once fills are realistic. Selling at 270–300 s beats
  180 s by 0–4 points (within noise).
- Candle features at the entry (speed from 60% to 80%, recent change, distance from the high, volatility,
  hour, coin age) don't separate winners from losers consistently. The one repeat: coins taking 3+
  minutes from 60% to 80% graduate less often (82% / 81% vs 88–92%).

How solid is it? On the history (called coins, Jul 21 – Sep 25), resampling whole days (trades on the
same day move together):

| rules | avg a trade | chance the true average is above 0 | 0.8 SOL at 5% a trade, always on |
|---|---|---|---|
| old: 60%, −30% stop, sell 180 s | −5.2% | 1% | goes to zero |
| enter 80%, no stop, sell 300 s | +1.7% | 71% | 0.75 SOL, 68% worst drop |
| enter 85%, no stop, sell 300 s | +3.2% | 83% | 1.10 SOL, 57% worst drop |

By half-month the 85% rule went +0.3%, +0.2%, +14.0%, +3.1%, −12.5%. Losers lose ~88% (no stop), so
even a positive average swings the bankroll hard, and at 8% a trade the swings eat the edge.

**What changed in the bot (Sept 28):** BOOST now triggers at 85% of the graduation market cap (chase limit
95%), has no stop and no one-update crash exit, gives up after 2 hours on the curve, and sells 300 s after
graduation (the sell window was capped at 270 s and now runs past it; fallback at 360 s). Positions are
sized as if the stop were 30% away, so they stay ~5% of equity. The shadow variants are re-centred on
these rules. It is still a paper strategy: better than the old rules, not proven profitable.

**Forward check with the full forward sample (8,121 new coins, Sept 25–28, realistic fills):** the old
rules −4.8% a trade (98 trades), the new rules **+8.6% ± 26.9** (43 trades). Same direction as the
history, still far too few trades to call it an edge.

Refreshed with 9,286 coins (Sept 25–28; the snapshots have a gap from Sept 26 04:00 to Sept 28 00:00):

| rules (forward sample, every new coin) | trades | avg a trade | median | graduated |
|---|---|---|---|---|
| old: 60%, −30% stop, sell 180 s | 109 | −7.9% ± 9.6 | −39.8% | 54% |
| 80%, no stop, sell 300 s | 62 | +4.3% ± 19.1 | −13.1% | 74% |
| **85%, no stop, sell 300 s (the bot now)** | 48 | **+9.3% ± 24.1** | −9.1% | 75% |
| 90%, no stop, sell 300 s | 32 | −16.1% ± 11.0 | −12.4% | 75% |
| 85%, sell 240 s / 360 s | 48 | +6.4% / +11.4% | | 75% |
| 85%, coin 2+ min old | 34 | +19.3% ± 33.0 | −2.5% | 88% |

The median trade still loses: a few large BOOST sales carry the average, so the error bars are as wide
as the average. Only four days are covered, too few for a day-by-day resample to mean anything. 90%
doing worse than 85% (fewer coins, and the ones that still get there late sell off harder) is a hint
that 85% is not just the luckiest point on the grid, but it is one sample.

The coin-age filter flips between samples: on the forward coins "2+ min old" lifted the 85% rule from
+9.3% to +19.3%, but on our own 174 triggers (`memebot backtest-boost --min age_min=2`) it made it worse,
−12.5% on 31 trades vs −0.2% on 37, beyond the noise. It stays a shadow variant, not a rule. Buying at
80% on our triggers: +6.4% on 44 vs −0.2% (within the noise); on the forward coins 80% trailed 85%.

**Where the 85% trade's money comes from.** 84% of the (non-Mayhem) forward coins bought at 85% graduated,
yet the median trade lost 11%: the price 300 s after graduation is often below the entry despite the
buyback. The average is positive only because of a few large BOOST sales. Two ways to change that shape
were tested on all three periods and both lost:

| exit (entry 85%, no stop) | H1 | H2 | F |
|---|---|---|---|
| hold, sell 300 s after graduation (the bot now) | +0.7% | +6.4% | +9.3% |
| sell all on the curve at 95% of the graduation price | −8.9% | −7.3% | −10.2% |
| sell all at 99% | −9.2% | −7.9% | −7.9% |
| sell half at 97%, the rest at 300 s | −5.0% | −1.3% | −0.4% |
| sell 360 s after graduation | −3.2% | +9.0% | +11.4% |
| sell 600 s after graduation | −21.0% | −4.7% | +30.9% (one outlier) |
| sell 900 s after graduation | −29.7% | −10.9% | −13.9% |

Selling on the curve makes the median positive (+1% to +5.5%) but caps the winners that pay for the ~20%
of coins that never graduate (−88% each). Holding past ~6 minutes gives the buyback's gains back.

**After graduation, 918 rules** (`research/migration_sweep.py`, 2,286 graduations, three date periods):
buying at 0–180 minutes after graduation, on dips of 40–80% from the high, or on pumps, with every
stop / take-profit / trailing / time-limit combination. **Not one rule is positive in any period**; the
best lose 7–8% a trade (fees on a quiet coin). Trading after graduation is closed.

**Riding the curve, 225 rules** (the forward coins, every new launch, split into two halves by launch
time): buying at 10–50% of the graduation price and selling at +30% to +200%, at −20% / −40% stops or
none, or after 10–120 minutes. **0 of 225 are positive in both halves**; most lose 12–30% a trade. Profit
targets on the curve cut off the few coins that go on to graduate; the least-bad rules hold into
graduation, which is the BOOST trade again.

## Trade-by-trade studies (Sept 28, evening)

> **Superseded in part (Sept 29, evening):** the first-sight results, the wait comparison and the three-version
> table below left out most coins that spike to 85% and crash (their downloads missed the spike). See
> [Correction: the spike-and-crash coins](#correction-the-spike-and-crash-coins-sept-29-evening).

pump.fun's trade API gives every trade with its wallet. With it (research/full_trades_download.py,
research/fast_grads_download.py) the BOOST trade was replayed trade by trade instead of on candles.

**Who loses at 85%.** Only ~10% of the coins the rule buys never graduate (corrected: 23-37% at first sight),
but each loses ~88%. They
come in two kinds. *Instant rugs*: the launch wallets own everything sold so far and dump within seconds
of our buy; nothing after the buy saves those. *Slow bleeds*: the coin stalls near graduation and its
biggest holders sell over minutes.

**Insider alarm** (research/insider_exit_study.py): sell when the largest holders at the buy have sold
10% of their bag. On the forward coins it caught 6 of 7 losers, saving ~30 points each, but it also fired
on 5-10 of 36 winners during their dip before graduating, costing 3-9 points per winner. At real loser
rates (11-16%) that is about break-even. Built into the bot; it only records by default (watch mode), so
our own coins decide whether it should sell.

**Selling earlier or later after graduation** (research/boost_postgrad_study.py): "sell at once if the price
is below the entry 30-120 s after graduation" looked better in every period on candles, but that came from
the candle interpolation peeking at the minute's close. Deciding on candle closes it was noise; second by
second on our own journal it lost 4-9 points. Keeping 2-3x winners past 300 s with a trailing stop was
mixed. Buying graduations whose first minute is strong lost in two of three periods. Selling at 300 s stays.

**When to buy at 85%** *(superseded, see the correction)* (research/realtime_entry_study.py, research/fast_grads_download.py). Every candle
study bought at the open of the minute after a candle *closed* at 85%, so it only saw coins still on the
curve some 30 s after reaching 85%. The live bot buys at first sight. Of 206 forward coins that touched
85%, the candle rule saw 46; 91 more were created and graduated in the same second (never buyable).
Replayed head to head on complete climbs (buy 7 s after first sight, or wait at 85% and buy at the first
trade in range after the wait), with the coins that never graduated weighted to their real share:

| wait at 85% vs first sight (points a coin) | F | H1 | H2 |
|---|---|---|---|
| 15 s | +0.5 | −1.0 | −10.3 |
| 30 s | +2.2 | −0.7 | −16.6 |
| 45 s | −15.7 | −4.0 | −24.8 |
| 60 s | −13.6 | −6.2 | −30.6 |

Waiting saves ~47 points on each coin that spikes to 85% and collapses, but pays more for, or skips, the
fast winners, which made a median +6% (H1) and +19% (H2) at first sight. The bot buys at first sight
(`buy_confirm_s: 0`). An earlier cut said the opposite (+2 / +5 / +7 for 30 s): its one-page downloads had
left out the busiest winners, whose crossing came before the page. The candle studies and the shadow book
never see the fast graduators, so they measure a slightly different trade than the bot makes.

**What the wait would show** (research/wait_features_study.py): trades, buyers, selling, the biggest sell
and time below 85% during those 30 s don't separate good coins from bad consistently once the busy winners
are in; only the price slipping back from its high points the same way in every period, weakly.

**What the bot's own rule makes** *(superseded, see the correction)* (research/first_sight_study.py): buy at first sight of 85% (7 s reaction,
not past 97%), sell 300 s after graduation or after 2 hours on the curve, replayed on the trades around every
buyable coin's climb, the coins that never graduated at their real share (Sept 29, with 1,396 of the 2,373
climbs downloaded; each class of coin is weighted to its real count, but the figures still move by a few
points as the rest come in):

| period | per trade | 95% range | graduate |
|---|---|---|---|
| H1 (Jul 21 - Aug 21, called coins) | −2.4% | −10 to +5 | 89% |
| H2 (Aug 21 - Sep 25, called coins) | +19.5% | +3 to +39 | 84% |
| F (Sep 25-28, every new coin) | +1.1% | −27 to +41 | 78% |

About the same picture as the candle rule (+0.7 / +6.4 / +9.3): positive on average, not proven. Reacting in
1, 2 or 5 s instead of 7 changes little (only 12 s is clearly worse), so a faster trigger isn't worth building.

**Position size** (the same replayed trades, 300 trades from 0.8 SOL, 4,000 paths): if the +6.8% average of all
periods holds, 5% of equity a trade ends at a median 1.48 SOL (24% of paths below 0.8, 42% halve from a high at
some point); 10% ends at 1.43 but 97% of paths halve on the way; 20% ends at a median 0.32. If every month is like
H1 (−2.4%), 2% a trade ends at 0.67 SOL and 5% at 0.47. Paper trading at ~5% is fine; real money, if ever, 2-3%
until our own results prove the edge.

**Trade size** (the same replay with the costs of bigger trades): H1 / H2 / F per trade at 0.05 SOL −2.9 / +18.6
/ +0.5%, at 0.1 SOL −2.1 / +19.0 / +1.4%, at 0.25 SOL −2.0 / +19.2 / +1.6%, at 0.5 SOL −2.1 / +18.6 / +1.0%, at 1 SOL
−3.7 / +16.9 / −0.4%. Network fees shrink as a share of bigger trades while our own price impact grows: flat
from 0.1 to 0.5 SOL, worse from about 1 SOL (and other bots compete for the same 17.6 SOL buyback per coin).

**The three versions of the bot on the same coins** *(superseded, see the correction)* (0.05 SOL a trade, fees included; the first bot's
migration strategy and the first BOOST rules on 1-minute candles with realistic stop fills, today's rule
trade by trade as above), profit per 100 trades:

| | H1 | H2 | F |
|---|---|---|---|
| first bot (buy after graduation) | −0.45 SOL (474 trades) | −0.18 SOL (327) | no data |
| first BOOST rules (60%, −30% stop, sell at 180 s) | −0.62 SOL (844) | +0.06 SOL (818) | −0.42 SOL (109) |
| today (85% at first sight, no stop, sell at 300 s) | −0.15 SOL (570) | +0.95 SOL (442) | +0.03 SOL (69) |

Every trade taken at 0.05 SOL, that is −2.74 SOL over both months for the first bot, −5.17 SOL (with F) for
the first BOOST rules and +3.38 SOL for today's rule, nearly all of it from H2.

**Other checks.** Mayhem coins (pump.fun's AI-agent coins) don't get the BOOST buyback and are now skipped.
Short curve time stops (2-10 minutes) at the 85% entry were mixed across periods.

## Correction: the spike-and-crash coins (Sept 29, evening)

**What was wrong.** For a coin that never graduated, the downloader fetched one page of 100 trades ending a
minute after the coin first touched 85%. On a busy spike, 100 trades cover less than that minute, so the
page began after the crossing; the replay then saw no trade at 85% and dropped the coin as "never reached
85%". 306 of the 346 never-graduated coins were affected, and they are exactly the coins that spike to 85% on
bundled buys for a few seconds and crash: a buyer at first sight fills in the crash (median 82% of the
graduation price) and loses ~90%. They were re-fetched back to before the touch (up to 12 pages each), and
the studies now count a coin whose download misses its crossing as not downloaded (weighted up) instead of
dropping it (research/first_sight_study.py, research/realtime_entry_study.py, research/entry_rules_study.py).

**Entry rules, corrected** (superseded by "Final numbers" below; research/entry_rules_study.py; per buyable coin, a coin a rule skips counts 0;
never-graduated coins at their real share; graduated coins half downloaded and weighted up):

| rule | H1 (Jul 21 - Aug 21) | H2 (Aug 21 - Sep 25) | F (Sep 25-28) | coins bought |
|---|---|---|---|---|
| first sight (the bot until today) | −14.0% | +2.3% | −12.7% | 100% |
| second look at +2 s, skip below 85% | −3.3% | +6.2% | +2.5% | 52-62% |
| wait 30 s, then the first scan in range | −3.6% | −3.2% | +8.9% | 33% |
| minute close (the candle rule) | −1.1% | +4.8% | +7.3% | 25-34% |
| **look at +15 s, then each minute** | **−0.9%** | **+5.4%** | **+6.7%** | **35-40%** |

Per trade, the look at +15 s made −2.6% / +14.2% / +16.9%. It beats first sight in every period (by 13, 3 and
19 points a coin) and is now the bot's rule (`strategies.boost.buy_check_s: 15`); the shadow book scores it on
candle closes. Its crash guard cousin (sell if the price is far below the fill 20-60 s after the buy) adds
little on top of it.

**Where its money comes from.** H2's +14.0% a trade is +0.5% without its single best coin (+1,309% at 300 s
after graduation); F's +16.9% is −18.5% without its best (+1,053%); H1 had no such coin and loses (−2.7%).
Most trades lose a few percent; the rule is ahead only when it holds one of the rare coins that 10x within
minutes of graduating. That can be an edge if those coins keep coming often enough, but ~100 trades a period
can't tell. The report now counts them ("jackpots (3x or more) per 100").

**The versions of the bot, corrected** (superseded by "Final numbers" below; same coins, 0.05 SOL a trade, fees included):

| | H1 | H2 | F | whole period |
|---|---|---|---|---|
| first bot (buy after graduation) | −0.45 SOL / 100 trades (474) | −0.18 (327) | no data | −2.74 SOL |
| first BOOST rules (60%, −30% stop) | −0.62 (844) | +0.06 (818) | −0.42 (109) | −5.17 SOL |
| BOOST at 85%, first sight | −0.72 (629) | +0.10 (505) | −0.66 (76) | −4.53 SOL |
| **BOOST at 85%, look at +15 s** | **−0.16 (219)** | **+0.68 (190)** | **+0.82 (30)** | **+1.19 SOL** |

(Trade counts scaled to all buyable coins; the earlier "+3.38 SOL" for first sight was the missing-loser
artifact.)

**Size** (the look at +15 s, 300 trades from 0.8 SOL, 4,000 paths): if the three periods' mix holds (+5.7% a
trade), 2% a trade ends at a median 1.02 SOL (26% of paths below 0.8), 5% at 1.19 (32% below 0.8, half of the
paths halve on the way); if every month is like H1, 2% ends at 0.65 and 5% at 0.44.

**What it means.** BOOST at 85% is not the edge the Sept 28 numbers suggested. Looking again before buying
removes most of the damage from the spikes, and the result is roughly break-even plus rare jackpots. Paper
trading measures it on our own coins (paper now buys through the shadow switch, which can't foresee jackpots);
real money stays a no-go (research/LIVE_READINESS.md).

## Final numbers: the complete download (Sept 30)

All 2,373 coins that touched 85% are downloaded now (the tables above had half the graduated coins and
weighted them up; that estimate flattered H2 and was too hard on H1). Same method, same coins for every
version, 0.05 SOL a trade, fees included:

| Version | Jul–Aug | Aug–Sep | Sep 25–28 | Whole period |
|---|---|---|---|---|
| first bot (buy after graduation) | −0.45 SOL / 100 trades (474) | −0.18 (327) | no data | −2.74 SOL |
| first BOOST (60%, −30% stop) | −0.62 (844) | +0.06 (818) | −0.42 (109) | −5.18 SOL |
| BOOST 85%, first sight | −0.54 (635) | −0.16 (542) | −0.66 (76) | −4.81 SOL |
| BOOST 85%, look again at +15 s | +0.24 (212) | +0.38 (199) | +0.82 (30) | +1.51 SOL |
| **+ skip small-buy climbs (today's bot)** | **+0.33 (195)** | **+0.73 (183)** | **+1.13 (27)** | **+2.29 SOL** |

Per trade: first sight −10.8% / −3.3% / −13.3%; the look +4.8% / +7.7% / +16.4%; with the small-buy skip
+6.7% / +14.6% / +22.6%. Without each period's single best coin, today's rule makes +4.7% / +7.5% / −16.7%
a trade: in the two long periods it no longer rests on one 10x coin; the 4-day forward test still does.
Per buyable coin (a skip counts 0; research/entry_rules_study.py): first sight −10.3 / −2.7 / −12.7%, the
look +1.8 / +3.0 / +6.7%, the minute close +0.7 / +1.0 / +7.3%.

The small-buy skip (Ideas #203) on the complete data: among the look's buys whose climb was measured (428
of 441, including 53 of the 56 that never graduated), climbs averaging under 0.3 SOL a buy graduated 56% /
40% / 49% of the time and averaged −17.5% / −59.0% / −52.6% a trade, the rest 92% / 90% / 78% and +5.7% /
+14.8% / +34.7%. Every cut from 0.2 to 0.5 SOL helps each period. The 0.3 cut was chosen on this data, so the
paper runs are its real test.

**Size** (today's rule, 300 trades from 0.8 SOL, 4,000 paths, the three periods' mix, +11.3% a trade): 2% a
trade ends at a median 1.43 SOL (5% of paths below 0.8, none halve on the way); 5% at 2.74 (7% below 0.8,
20% halve on the way); if every month is like Jul–Aug (+6.7%), 2% ends at 1.14 and 5% at 1.70. A 25% kill
switch trips in 14% of runs at 2% a trade and 95% at 5%.

**What it means.** On the complete history, looking again before buying plus skipping small-buy climbs is
positive in all three periods, and in the two long ones not only because of a single coin. That is the best
result any version of the bot has had, and still a replay of history: the skip's cut was picked on it, the
forward test is 27 trades, and one trade swings ±117% (Ideas #202). Paper decides; real money stays a no-go
until the paper runs agree (research/LIVE_READINESS.md).

## Loose ends (Sept 29)

**Big holders at the buy** (research/entry_flags_study.py, #172). On the full trade histories of 43 forward
coins, at the 85% buy: when the top wallet held 8%+ of everything bought on the curve, 71% graduated and the
trade averaged −33%. Under 4.4%, 100% graduated at +3%. Launch-30 s wallets holding 52%+ went with −27% vs
+74%. But that is 14 coins a third, in one period, and the top-10 share pointed the other way. It can't be
checked on the history: full histories for every older coin would take ~20 hours of requests. The bot
records the holders at every trigger (`holders_*`, needs HELIUS_API_KEY), so `memebot feature-report`
gives the real answer after 2–3 weeks.

**SOL crashes** (research/sol_shock_study.py, #127). SOL fell 3%+ in the hour before only 2 of ~500
buyable coins, so a pause would almost never act. After milder drops the coins did better in H1 and H2 and
worse in F (5 coins). No signal.

**Buy slippage** (#131). Letting a buy fill at most 10% above the price it was decided at made −2.4 / +24.2
/ −4.6% a trade (H1 / H2 / F) against −3.4 / +25.6 / +0.6% at 15%, and 5–8% was worse still. The coins that
run away between the decision and the fill are the fast graduators, the ones that pay. It stays at 15%.

**The live gate** now scores shadow trades second by second where they were replayed, and needs the
average above 0 by more than one standard error. The go/no-go checklist is in research/LIVE_READINESS.md
(today: no-go).

## Coin types, jackpots and the kill switch (Sept 30)

**Our bot's first paper week.** The paper report (7 days, 71 shadow trades) averaged +16.5% a trade, 49%
winners, 89% of the coins graduated; the last 24 h +52.8% on 25 trades. That is in line with the good
history months (Aug–Sep +14% a trade), and like them it comes mostly from a few big coins.

**The kill switch** had blocked 24 of those triggers (their shadow twins summed +1,275%). Replaying the
check rule's real trade mix over 300 trades from 0.8 SOL: at 5% a trade a 25% drawdown kill switch trips in
97–100% of runs, good months included (in an Aug–Sep-like month the median result falls from 2.96 to
0.98 SOL); at 2% a trade it trips in 45% of runs (21% in good months, 67% in bad), and a 40% switch in 7%.
BOOST's drawdowns are normal, not a malfunction. Paper now keeps trading through the kill switch, the daily
loss limit and the loss-streak cooldown and reports when real money would have stopped
(`risk.paper_ignores_pauses`); real money obeys them. Size and kill threshold must be chosen together
before any real money.

**Coin types at the buy** (research/coin_types_study.py, Ideas #198). On the ~280 coins the check rule buys,
13 features of the trades before the buy, in thirds per period:

| Feature (low third vs high third) | Jul–Aug | Aug–Sep | Sep 25–28 |
|---|---|---|---|
| climb's average buy: small vs big | −16% vs +8% | −25% vs +4% | −34% vs +25% |
| graduated | 79% vs 94% | 70% vs 95% | 77% vs 89% |
| biggest wallet's share of the climb: small vs big | 0% vs −14% | +9% vs −2% | +108% vs −28% |

Skipping small-buy climbs (average under 0.5 SOL) as a fixed rule: +3.6 / +5.3 / +4.9 points a coin;
skipping one-wallet pushes (over 40%): +4.0 / +1.9 / +10.1. Consistent, but each inside its own noise, with
1–2 of 13 features expected to look consistent by luck, and the cut picked after seeing the thirds. A
logistic model of all features looked strong until a study bug was fixed (the first price at 85% taken from
the wrong trade when several share a second); after the fix, shuffled outcomes matched it 8% of the time.
So: not proven. The bot now records the climb at every buy and `memebot report` shows returns and
graduation by type.

Graduation settles it better than returns (yes/no, far less noise; the coins that never graduate lose ~88%
each). The climb's average buy predicts graduation in every period (AUC 0.68 / 0.71 / 0.60, about three
standard errors in each of the two big periods), and any skip cut from 0.2 to 0.5 SOL helped every period
by +2 to +7.5 points a coin. The bot now skips climbs averaging under 0.3 SOL a buy (5–13% of buys, a
quarter to a third of the non-graduates; `strategies.boost.min_climb_avg_buy_sol`, Ideas #203). The shadow
book keeps scoring the skipped coins, so our own data shows whether it pays.

**How long until we know** (Ideas #202). One trade swings about ±117% around a few %; the typical trade
loses ~9%. Proving +4% a trade needs ~3,200 trades. The readiness gate at 200 trades says GO 11% of the
time with zero edge and 31% of the time with a real +5% edge (table in research/LIVE_READINESS.md).

**Jackpots** (research/jackpot_study.py, #201). Of 728 graduations a bot could buy, 2.9 per 100 (Jul–Aug)
and 5.0 per 100 (Aug–Sep) were 2.5x+ five minutes after graduating. Hour of day, age at graduation and time
at 85%+ show no pattern that holds in both periods (the paper report's "18–24 UTC +96%" and "0–5 min old
+63%" are 16 and 26 trades). At the buy, the jackpots look like a lottery.

## What success looks like

The BOOST strategy trades in paper mode, and the bot logs every shadow trade. `memebot report` and the
daily summary show the shadow average and whether BOOST trading is on. Go live only if **two weeks of paper trades** and the
**forward test on all coins** both come out positive after fees. If they don't, the honest conclusion
is that there is no retail edge in this market, and the bot should stay in paper mode.
