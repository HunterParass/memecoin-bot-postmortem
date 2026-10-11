# Research round 3: the replay correction, three days of October, scale, platform risk (Oct 6, 2026)

Eleven research agents worked in parallel (and a fix agent in its own worktree). Every number below was re-run
from the saved data by the main session before it went in. Scripts are in research/, data in data/ (gitignored).

## Short version

1. **Our October replay was too optimistic, and the fix changes the picture.** The shared replay
   (`holdout_check.rule_coins` and its copies) measured "85%" against the last curve price before graduation
   instead of the real graduation price, and never checked the price at the +15 s look. Coins that sat at 7% and
   graduated in one giant buy were "bought" at 7%: both 18-20x "jackpots" of Oct 5-6 and Oct 6 were impossible
   trades. Replaying the bot's full rule (research/longwin_study.py) takes the October trade from +31.8% to
   +12.6-17.3% before costs (graduates only). rule_coins is fixed (it now matches the full replay).
2. **On the corrected replay, October is about break-even after costs.** Before costs (graduates):
   +25.1% / +9.2% / -0.1% / +16.8% a trade on four sets from Oct 4 to Oct 6 evening (297 coins pooled: +17.1%,
   median +5.7%). Oct 6 morning (32 coins, quiet hours) looked like a decline; the fourth set (Oct 6 afternoon
   and evening, 53 coins) came back to normal, so it was a dip, not a trend.
3. **The coins that never graduate decide everything, and October is near the bar.** Measured live on Oct 6
   (research/nongrad_study.py, two watches, 154 min): the rule bought 20 coins, 17 graduated: 85% (95% CI
   64-95%); the 3 that didn't lost 71% on average. At 85% the rule is about -2% a trade after book costs
   (-1% realistic); break-even needs ~88-90%. The late-September paper week had 90.5%.
4. **Real money stays off.** With ~90 trades a day, betting 6.7% a trade trips the kill switch within ~2 days in
   every simulated month, and on the corrected data no size/kill-switch setting makes money in the median month.
5. **The 24/7 bot makes many more trades than we planned for** (~90 a day with 2 slots, not ~24), and that load
   exposed 8 bugs, all fixed (385 tests).
6. **Nothing on the platform side is about to break the trade:** BOOST unchanged since July 21, funded from each
   coin's own liquidity; one pump.fun change (negative virtual reserves, Sept 30) is fixed; our on-chain decoder
   reads the Oct 2 program upgrade fine. The farm that feeds us coins makes ~+75 SOL a coin, so it isn't going away.

## 1. The replay correction (research/longwin_study.py)

617 climbed BOOST coins of the three sets, 1-second candles from 30 minutes before graduation (or creation) to
+310 s, replayed step by step (graduates only, before costs, pooled):

| version | trades | mean | median | without best 2% |
|---|---|---|---|---|
| V0 the old replay | 417 | +31.8% | +12.9% | +16.6% |
| V0n old replay at the nominal level | 343 | +20.3% | +11.6% | +13.1% |
| V0Ln + the look check (= the fixed rule_coins) | 244 | +17.2% | +5.0% | +9.4% |
| V4 the bot's full rule, 1-s sight | 272 | +12.6% | +5.3% | +4.5% |
| V5 the bot's full rule, 5-s scans (closest to the bot) | 252 | +17.3% | +8.0% | +9.8% |

- What it costs, step by step: the nominal level -11.4 points (CI -23.4 to -1.7), the look check -9.6 (-14.7 to
  -4.5), the trigger filters and limits -1.2; the 90-second window itself makes no material difference (-3.3,
  CI -7.2 to +0.5): 145 of the bot's 272 buys see 85% earlier (median 3.7 min) and do the same (+14.4 -> +14.8%).
- The two fake jackpots: LAZARUS (8TdYWNy5) and DOT (1UdViPT8) sat at 0.069x and 0.073x of the graduation price
  and graduated in one buy; the bot never sees them at 85%.
- Every study since Oct 4 that used rule_coins or a copy is affected: holdout_check, crash_vs_pump (#247),
  promotion (#250), day_compare, bankroll_sim, the cliff study's "our rule's coins" section and the "+39.9% a
  trade" of the Oct 5 top list. Their "no signal" conclusions stand; their levels were too high. holdout_check,
  day_compare and bankroll_sim are re-run below; the cliff timing, market map, sandwich and agent studies don't
  use the rule's trades and are unaffected.
- The bot itself was never affected: it uses the nominal level and the look. Its paper week (late Sept, real
  prices) had a genuine 16.9x coin.

## 2. Three days of October on the corrected replay (research/day_compare_study.py)

| | Oct 4-5 | Oct 5-6 | Oct 6 (01:32-14:01) |
|---|---|---|---|
| graduations an hour / share with the buyback | 44.0 / 84% | 52.1 / 82% | 43.0 / 78% |
| climbed BOOST coins an hour | 15.3 | 15.0 | 9.3 |
| rule coins an hour (share of climbed) | 6.3 (41%) | 6.7 (45%) | 2.6 (28%) |
| mean trade [90% CI] | +25.1% [+12.4, +38.9] | +9.2% [-2.3, +20.9] | -0.1% [-17.9, +20.0] |
| median / without best 2% | +7.5% / +16.6% | +7.2% / +3.3% | -15.0% / -6.3% |
| 2x+ / 3x+ / 10x+ | 13.5 / 5.0 / 0% | 5.6 / 1.4 / 0% | 9.4 / 0 / 0% |
| after costs (6.1%, 90% graduate) | +7.7%, break-even at 83% graduating | -6.6%, at 97% | -15.0%, none |

- Oct 6 minus Oct 4-5: mean -25.2 points (CI -48.2 to -1.5), median -22.5 (-38.7 to -2.1). Nine intervals were
  tested and Oct 6 is 32 coins, mostly in 00-14 UTC, the weakest hours pooled (00-06 UTC: n=55, median -15.6%;
  12-18 UTC: n=69, mean +34.8%); Oct 6 is still worse than Oct 5 in all three same-hour comparisons (8-14 coins
  each).
- The buyback itself is unchanged: the price holds ~0.9-1.0x of graduation to 300 s; the cliff comes at a median
  357 / 422 / 395 s, before 300 s on 1-4% of coins.
- Fewer coins on Oct 6: fewer climbed BOOST coins (one-buy launches and Mayhem took a bigger share), and fewer of
  them pass the look (more back under 85% at the look, more graduating before the fill).
- #249 (let winners run): +8.7 / -2.4 / -2.2 points. Dead.
- #247 (buy under 90% of the graduation price): on medians, under 90% wins on all three days (+13.1 vs +5.7,
  +12.7 vs +3.9, -0.4 vs -16.7%); pooled rank correlation -0.17 (n=244). Among graduates this is mostly arithmetic
  (the sale is tied to the graduation price, so a cheaper buy gains more). Whether it survives the never-graduates
  is what the report's entry-level line (with each bucket's graduation share) will show on our own trades.

## 3. Trades a day, the slots, and the bankroll

- **Trades a day.** The rule finds ~60-170 coins a day in October; with 2 BOOST slots and never-graduates holding
  a slot until the 120-minute time stop, the bot takes ~88 a day (53-103 on the real timelines; 3 slots ~113).
  Our part-time laptop week made ~24 a day. Blocked coins are random (no selection effect). A coin turned away
  by full slots used to be dropped for good; it now waits for a slot while it still passes the look (fixed).
- **Edge per trade** (corrected, 10% never-graduates at -88%): +0.4% at the book's 6.1% costs, +2.0% at the
  realistic 4.6%; without the 3 best coins -3.8% / -2.3%. By day +7.1 / -6.3 / -14.3%.
- **30 days from 0.8 SOL at today's sizing (6.7% a trade), book costs:** traded through, median 0.43 SOL (70% of
  months below the start); with the kill switch and daily limit obeyed, 0.70 SOL. The kill switch trips in every
  month around day 2. Smaller sizes do worse (the fixed ~0.00022 SOL fee a round trip is 2.8% of a 0.008 SOL
  trade). No size and kill-switch setting has a median month above the start.
- **The never-graduate share decides it:** median month 4.8 SOL at 5%, 0.15 SOL at 15%; break-even ~10-12%.
- **How fast paper can tell:** a trade's spread is ~81%; at ~88 trades a day a +10% edge shows in ~3 days (95%
  sure in ~1 week), a +5% edge in ~2 weeks (~3 weeks).
- **Capacity:** price impact ~0.1% at 0.05 SOL, ~2% a round trip at 1 SOL; moot until there is an edge.
- **Loss streaks:** after a loss the next trade wins as often as after a win (56% vs 57%, 50% vs 49%); the
  60-minute pause after 4 losses only costs trades.
- Before (wrong) numbers from this round, for the record: "+12.8% a trade, a median month of 16 SOL" came from the
  old replay and its two fake jackpots.

## 4. Who else does our trade, and who profits (research/wallet_roles_study.py)

Every trade from 120 s before graduation to 450 s after, on 42 of the corrected rule's 74 Oct 5-6 coins:

- **Copycats are few, small and lose:** ~2 a coin, 1.2 SOL a coin (2.4% of the last-90 s buying); 121 wallets,
  5 repeat. With real fills they lost -38.5% of their SOL, mostly by selling early (median 274 s). Those who sold
  at 280-320 s: -5.8% (median -0.4%) vs our candle +0.7% (median +2.9%): real fills roughly match the candles.
  Every 25 s bucket from 200 to 300 s did worse than 300 s; sellers after 300 s were crushed (-57% to -85%).
- **No wallet worth following** (walk-forward: picked copycats made 3 trades on the second half).
- **Crowding at 300 s is real but tiny:** 1.56 sales a coin-second at 295-305 s vs 1.41 before, price -0.5%
  (noise); mostly "buy at graduation, sell at 300 s" timers. Copycat SOL doesn't predict our result.
- **The farm:** the wallets holding 120 s before graduation make ~+75 SOL a coin (42 of 42 in profit); the buyers
  after graduation are the counterparty (-71 SOL a coin, 0 of 42). The agent's 17.6 SOL is the curve buyers' own
  liquidity recycled: zero-sum before fees. The big dumpers use fresh wallets per coin and sell a median 2 s after
  the agent's last buy. A farm this profitable keeps supplying BOOST coins.
- The agent's 1,195 buys were never sandwiched; its last buy came at 290-355 s (once before our sale).

## 5. Platform risk (web, sources in the agent notes below)

- **BOOST:** live since Jul 21, 2026, the default for every SOL migration; ~17.6 SOL per coin (~$2,516 for USDC
  pairs) as a ~5-minute TWAP, tokens burned; funded by holding back ~20% of each coin's own migration liquidity
  (Bitget CN, Jul 22; The Block, Jul 29), so it doesn't depend on pump.fun's revenue. No announced change, end
  date or anti-farming rule since August (pump-public-docs, latest Sep 29). Live on Oct 6: 166 of 166 BOOST pools
  carried 17.58-17.585 SOL.
- **Negative virtual reserves since Sep 30** (pump-public-docs NEGATIVE_VIRTUAL_QUOTE_RESERVES.md): our pool price
  clamped them to 0, which would price such a pool too high. Fixed (4eff075); on Oct 6 only dust (4 of 34 no-BOOST
  pools, > -0.0003 SOL).
- **Program upgrade ~Oct 2** (pump, pump_amm, pump_fees, a V3 router): checked live on 36 new curves: every
  standard SOL non-Mayhem curve decodes (141- and 151-byte layouts, product exactly 1.000); the 13 rejects are all
  Mayhem or non-SOL quote coins, which the bot skips anyway.
- **Crowding:** the play is public ("The 17.6 SOL Ghost", KuCoin and Bitget explainers in July), but no tool sells
  it. **Lawsuit:** RICO claims against Baton Corp continue (Aug 31); no injunction. **Volume:** pump.fun fees
  $46M in Sept, 64% of launchpad revenue. **Solana:** slots 250 ms since Sep 18 (blockhashes last ~37 s; our
  confirm logic uses block heights), Alpenglow not on mainnet.
- **Top risks (agent's estimates):** farmers dumping earlier (~40% in 3 months; watch the cliff share before
  300 s, now 1-4%), pump.fun changing or ending BOOST (~10% in a month, 25-30% in 3; the pool watchdog sees it), a
  breaking upgrade (~50% in 3 months; the simulate-before-send check and the price-source fields now recorded
  show it).

## 6. Supply of buyable coins (web)

Dune (adam_tehc/pumpfun): graduations a day 552 before BOOST, ~1,043-1,321 since (Oct 1-5: 1,321 from 50,200
launches, 2.6%); launches jumped to ~50k a day from ~Sep 30 without graduations following. Oct 4-5 were busy days
for pump.fun (fees $2.40M and $2.59M). No public data splits graduations by mode or speed; no public evidence that
farmers moved to one-buy graduations. The Oct 6 dip is partly the hours sampled; two weeks of per-day numbers are
needed to call a trend.

## 7. Niche strategies and spotting group pumps (web)

- Nothing new for us to trade: the "17.6 SOL Ghost" completion arb needs 19-85 SOL and speed (real +4-6% on
  68-73 SOL); "second wave" rebound buyers won 86.5% of trades and still lost (exit slippage 30-80%); fee-claim and
  CTO plays are unmeasured.
- Group-pump flags: GMGN's bundler % is supply bought in the creation block (its own check: the flag fired on 2 of
  10 rugs); Bubblemaps links transfers among the top 250 holders. MELT/MemeTrans (41,470 graduates, Dec 2024-Mar
  2025) is the best measured: merging linked wallets raised top-10 concentration 24 points on coins that crashed
  vs 6 on the rest; the model cut losses from 60.7% to 26.6% (AUPRC 0.57). Meme Coin Factories: coins with 500+
  same-transaction buy+sell trades graduated 10.8% of the time vs 1.1%. All pre-BOOST; nothing public separates
  "dumps after the buyback" from "dumps at graduation" — only our own tapes can.
- **On our own coins (research/group_pump_study.py; full curve tapes from creation for 119 coins, 71 bought by the
  corrected rule, funding traced on 21):** every climbed BOOST coin is group-run. The creator buys ~1 SOL at
  launch (100%), has sold some by our buy on 66% and is the top holder on only 10%; 2+ other wallets buy in the
  creation slot or the 2 after it on 94% (median 9 wallets, 41% of the curve, down to 5% by our buy); on 6 of 21
  traced coins 3-11 holders were funded in the same minute, 4-40 minutes before creation (bundler tooling). Of
  12 markers fixed at Oct 4-5's medians, 4 pointed the same way on both later days for the mean and 4 for the
  median; shuffling the outcomes gives that many 11% of the time: chance. The groups sell when we do: the launch
  crowd sells 65% of its bag 0-300 s after graduation and 12% in the 30 s after the buyback ends; the farmers
  69% and 19%. Nothing to build.

## 8. The 24/7 audit and fixes (merged, 385 tests)

At ~90 trades a day a read-only audit found, and a fix agent fixed (each reviewed before merging):
1. a coin whose look found the slots full was dropped for good; it now waits while it still passes the look;
2. RPC load ~4-5k calls an hour (over Helius's free ~1M a month): the insider watch now polls every 10 s
   (`strategies.boost.insider_watch_poll_s`), and every BOOST fill and sale records its price feed;
3. a failed or slow small-buy check bought without a trace; now recorded and counted in the scorecard;
4. the shadow resolver stopped settling closed trades once 20+ were open; 5 lookups a pass are now kept for them,
   and slow open trades are looked up every 10 minutes;
5. watched coins got no look while pump.fun refused scans; they now get it from on-chain prices;
6. the weekly research email never arrived (a SQLite thread error); fixed;
7. the report hid the BOOST decision lines without a graduation baseline; fixed;
8. the nightly backup froze the bot for seconds on a big journal; it now copies in steps from a worker thread.
Not changed (your call): slot counts, trade size, kill switch, the 120-minute hold of never-graduates.

## 9. Before real money, in Canada (web; general information, not tax advice)

- The CRA judges business income vs capital gains from the facts (frequency, holding time, knowledge, time spent);
  a bot making dozens of 7-minute trades a day looks like business income (100% taxable, T2125). Every swap is a
  disposition, valued in CAD at the time; records kept 6 years. No minimum: small profits are still reportable.
  The capital-gains inclusion rate stays at 50%; Canada's crypto reporting rules (CARF) start Jan 1, 2027.
- Registered platforms that let you withdraw SOL: Kraken, Coinbase, Wealthsimple, Newton, Bitbuy, NDAX (not
  Shakepay). Age of majority applies (18 or 19 by province).
- A bot-only wallet with only the bankroll; never share the key; known 2025-26 scams target Solana bot users (fake
  pump.fun bot repos, 25 malicious `pumpfun-sdk` npm look-alikes stealing id.json/.env, fake Telegram bots).
- The journal lacks what a tax export needs: CAD values (no SOL/USD or USD/CAD stored), block times, fees split
  from refundable rent, the wallet address. A `memebot tax-export` is listed as an idea.

## 10. The fourth set and the live graduation share (Oct 7, after the agents)

- **Fourth set** (data/cliff_oct7b: 382 graduates, Oct 6 14:01-21:34 UTC): 7.0 rule coins an hour (45% of climbed
  BOOST coins, back to normal), mean +16.8% [+1.7, +33.6], median +7.0%, 3x+ 3.8%, no 10x+; after book costs at 90%
  graduating +0.2% (break-even at 90%). Against Oct 6 morning: median +22.0 points [+6.3, +35.3]. Four sets
  pooled: 297 coins, +17.1% [+9.4, +25.3], median +5.7%.
- **Graduation share, live** (research/nongrad_study.py: the bot's scan every 5 s for 154 minutes, every coin
  seen at 80%+ followed to graduation or 4 hours, the bot's full rule replayed on 1-second candles at the
  nominal level): 20 buys, 17 graduated (85.0%, Wilson 95% 64.0-94.8%). Non-graduates -71% at the 120-minute
  time stop (-83% 30 minutes after the buy). The scan saw 18 of 18 rule graduates (100%). The graduates in the
  watch made +30.6% (median +8.8%; one +394%). Oct 7: a third watch (03:51-03:19 UTC, cut short when the cloud
  machine paused background jobs) added one buy, which never graduated (-63% at the time stop): 17 of 21 buys
  graduated, 81.0% [Wilson 95% 60.0-92.3%]; never-graduates -69% on average; every buy +11.6% before costs
  (median -1.2%). The small-buy skip still dropped 6 buys, all graduates.
- **The small-buy skip (#203) looks different in October:** it dropped 6 of the 20 buys, all 6 graduates; on the
  group-pump study's coins it would drop 11 of 26 and 11 of 25 graduates, which did no worse than the rest. On
  Jul-Sep history it removed 5-13% of buys and a quarter to a third of the never-graduates. Too few coins to act on;
  the report's "small-buy climbs skipped" line on our own trades decides it.

## 11. Exits, walk-forward (Oct 7, research/exit_edge_study.py)

390 exit rules in 13 families (fixed sale times 10-330 s; sell early if the price at g+15-120 s is under or over a
level against our fill, the graduation price or the post-graduation high; activity; partial sales; stops), each
fitted on sets 1+2 and tested on 3+4 and the reverse, with a fill penalty measured from real trades: nothing beats
the 300 s sale out of sample (one family passed, as chance would; shuffled data gives 1.66 passes on average).
Real fills: sales of 0.5 SOL or less got 0.985-0.989 of the replayed price at every second from g+0 to g+320
(the pool fee, already in costs); the flippers' ~15% loss is the price falling under them, which the replay's
3 s delay already charges.

The trade-off worth knowing: a sale 30 s after graduation (297 graduates) averages +15.6% vs +17.1%, but the median
is ~9 points higher, losers fall from 44% to 28%, the spread from 0.82 to 0.31 and 2x+ coins from 10% to under 1%.
Same average, a third of the gamble: with 10% never-graduates, 2% a trade and a 30% kill switch, the kill switch
trips in ~45% of simulated months instead of ~99%. The report now shows 15 and 30 s on our own coins (#261).

## 12. Entries, walk-forward (Oct 7, research/entry_edge_study.py)

21 features known at the bot's look (and again at the fill), 4 outcomes, the bot's full rule on 319 graduates of
the four sets (longwin candles for sets 1-3, set 4's own), cuts fixed on two sets and tested on the other two both
ways, against 1,000 shuffles: at the look 11 of 84 tests pass strictly (shuffled mean 4.2, p 0.05); at the fill
9 (4.0, p 0.10). Nothing predicts the 2x+ pops. What held is one correlated family: coins that came in steady
(within ~1.5% of their 30-minute high, a small drawdown while waiting, few dips under 85%, a quiet last minute)
beat choppy ones: +15.5% vs -5.8% (test sets 3+4) and +22.0% vs +9.2% (test sets 1+2), before costs. It holds
against the graduation price too, so it isn't only the cheaper-buy arithmetic. Live (20 buys, nothing fitted):
steady +40.6% vs choppy -22.5% (one-sided p ~0.03), but steady held 2 of the 3 never-graduates. After costs the
steady half is about break-even at 85% graduating; skipping choppy coins moves the strategy from losing to about
break-even, no more. The report now splits our own buys steady/choppy with graduation shares (#262).

## 13. Margins (Oct 7, research/margin_study.py)

Pools rebuilt trade by trade on 55 complete tapes (every trade's SOL within 0.006% of the rebuilt pool after fees;
30 on-chain sales near 300 s within 0.015%):
- **The agent's buys move the price:** +1.87% [1.61, 2.15] each (0.60 SOL, every ~11.8 s), fading in ~3 s (~3 pool
  trades a second). A sale timed to the first agent buy after 294 s (seen as a drop in the mint's supply, since
  the agent's tokens are burned, in the bot's existing 2 s pool reads) gains about +0.4 to +0.8 points a trade
  against today's fixed 300 s, depending on reaction time; positive in both time halves (#263, not built).
- **Fee tiers:** at 300 s the median market cap is 391 SOL (the agent's burns lower the supply); 33 of 55 coins pay
  1.25%, 22 pay 1.20%; timing to the cheaper tier saves ~0.003%. The creator fee is fixed for SOL coins (pump.fun
  docs, Sep 12; 0 of 55 curves carry a creator-set fee).
- **Landing:** 0.0001 SOL over our ~300k compute-unit limit is ~333k micro-lamports a unit, above 94-100% of recent
  slots' landing price on PumpSwap; halving it would save ~0.2 points a round trip.
- **The wipe-outs:** 8-12% of the rule's graduates are under 0.3x the graduation price at 300 s on the four sets
  (#264), falling a median ~1.5 minutes after graduation (section 16 corrects "at graduation"). With ~15% never graduating, about a quarter of
  buys are near-total losses.

## 14. Risk vs reward (Oct 7, research/risk_reward_study.py)

- **Pops show early:** of the 3x+ coins at the 300 s sale (10 of 297; ±25-30 points), ~70-80% were at 1.1x the
  graduation price at g+30 (only ~50-70% by g+15); on 689 climbed graduates, 78% of 3x+ coins by g+30.
- **Policies** (30 pre-registered: 300 s, 30 s, partial sales, "sell at g+15/30 unless X x graduation", each with and
  without the steady filter): 0 of 6 families pass walk-forward; the g+30 hybrid beats 300 s by +6.6 bp a trade
  of growth at a 5% bet (90% CI -10.8 to +23.5): noise-level. The whole-trade spread (never-graduates included) is
  78% at 300 s, 41% at 30 s, 65-68% for the hybrids: the never-graduates carry half the risk whatever the exit.
- **The jackpot rate decides** (net a trade at a 5% bet, book costs; 10x+ per 100 trades 0 / 0.1 / 0.36 / 0.7):
  85% graduating at 300 s -2.5 / -1.3 / +1.9 / +6.0%; 88% at 300 s 0 / +1.2 / +4.4 / +8.5%; 88% with the g+30 hybrid
  +1.0 / +2.0 / +4.5 / +7.8%; a plain 30 s sale is negative at every rate (it keeps ~12% of a jackpot's value, the
  hybrid ~82%). October: 0 jackpots in ~349 trades; with Jul-Sep history ~0.26 per 100.
- **30 days at 1%, 30% kill switch, 10% daily limit** (median SOL, kill switch trips), at 88% graduating, book
  costs, jackpots 0 / 0.1 / 0.36 / 0.7 per 100: 300 s 0.61 / 0.63 / 0.82 / 1.48 SOL (99 / 98 / 85 / 57% of months);
  g+30 hybrid 0.62 / 0.65 / 0.95 / 1.66 (95 / 89 / 63 / 33%); at 3-5% bets the kill switch trips in 74-100% of
  months in every case. The kill switch is a bet on the jackpot rate: it protects at 0.1, costs at 0.36.
- **Sweet spot**, only if paper shows 88%+ graduating: 1% a trade, kill switch 30%, daily limit 10%, the 300 s sale
  or the g+30 hybrid; 2% (or a 40% kill switch) once paper shows 0.36+ jackpots per 100. The report now shows the
  g+30 hybrid on our own coins (Ideas #265).

## 15. Losses on the curve (Oct 8, research/curve_loss_study.py)

288 graduates held under the bot's full rule (sets 1-3 + 18 live) and the 4 live buys that never graduated; 31
rules counted, 9 added after seeing results.
- **October broke the dead-coin line:** 25 of 288 graduates (8.7%) went 30%+ under our fill before graduating (Jul-Sep
  0 of 385). They are the coins that wait at 85% (20 of 143 that waited 90 s+, 1 of 127 that didn't); the dip lasts
  0.5-6 minutes, then one big buy graduates them. Live AM: 32-39% under the fill for 6 minutes, then +394%.
- **Money rules fail:** the #217 exit (30% for 5 s) sells 23 graduates (8.0%) and makes +3.0 points a trade at 81%
  graduating in sample, 0 at 90%; walk-forward (fit on sets 1-2, test on set 3 + live) every family's pick fails
  (dead coin +2.1 -> -1.9, crash guard +2.1 -> -3.4, 30-minute time stop +0.5 -> -2.8). A random half of the
  graduates looks +1.5 points better in sample by chance: the size of every in-sample gain.
- **Slots:** a never-graduate holds a slot for the 120-minute time stop (27 slot-minutes a trade). 50% under the fill
  for 5 minutes sold 2 of 288 graduates (both revived ~95 minutes later), is money-neutral (-0.6, CI -3.6 to +2.4)
  and cuts slot time to 8 minutes (~65 -> ~96 trades a day at 108 rule coins). Measured in the report, not on.
- The benefit side rests on 4 live never-graduates; the script picks up new watches automatically.

## 16. The wipe-outs (Oct 8, research/grad_dump_study.py)

- **32 of 297 graduates (10.8%)** are under 0.3x the graduation price at 300 s: -83% each, -8.9 points a trade.
- **Timing (corrects #264):** first close under 0.5x a median 88 s after graduation (IQR 64-147; 1 of 32 within 10 s;
  96 s on all 736 climbed graduates). A cascade: 0.8x -> 0.3x in a median 24 s; ~120 sells from ~117 wallets, the
  biggest 12% of the drop. Weak from the start (0.94x vs 1.04x at g+15).
- **Who sells:** everyone but the agent sold 61% of the curve's tokens into the pool by 300 s (5% on normal coins);
  the excess comes from wallets that held before g-120 (+60% vs +23%) and late curve buyers (+23% vs +7%). The agent
  makes its usual 28-30 buys (17.58 SOL) through the crash; all 32 are boost_mode COMPLETED.
- **At the buy:** 5 of 20 features pass strictly (chance 1.0, p 0.018), all the choppy family (#262); one score of all
  20 has out-of-sample AUC 0.74 / 0.71. The riskier half holds 29 of 37 wipe-outs but pops more (+27% vs +23%
  without them): skipping it costs ~0.7 points a trade after costs. Group markers: 5 of 12 vs 2.9 (p 0.17).
- **After graduation:** 167 escape rules, 9 families, walk-forward both ways, fills 2-3 s after 2 s reads: 2 families
  pass, chance 2.0 (58% of shuffles do as well). A 0.5x stop fills at 0.42x on a wipe-out (+22 each) but 49 of 265
  others dip there and recover (-20 each). Real tape fills (reweighted to 10.8%): stops at 0.3x / 0.5x / 0.7x
  -1.49 / -1.74 / -0.18 points a trade; first 2 SOL+ sale -1.16; g+30 hybrid -0.06; perfect foresight +8.74.
- **Emergency exits (off for BOOST, rightly):** a 45% one-read crash never fires on the first pool read and fires at
  the bottom later (+0.01); a 50% liquidity drop is really a 0.39-0.44x price stop (-0.81 a trade).
- **Lead:** SOL share sold in the pool's first 25-50 trades: 60% vs 45% (AUC 0.81, in sample, 11 wipe-outs). Not tested
  out of sample (Ideas #275).

## 17. The cost audit (Oct 8, research/cost_audit_study.py)

196 curve tapes, 55 pools rebuilt trade by trade, our 0.053 SOL round trip replayed at 0.5-3 s latency, 50 on-chain
reads.
- **Buys:** our buy pays +0.05% drift by landing (1.5 s): ~1.34% all in (fee 1.25). Real buyers at our size pay +2.15%
  (they pile into rising seconds). The book charges 3.34%.
- **Sales:** -3.19 points [-4.6, -1.9] against the price seen at 1.5 s latency (fee 1.29, impact 0.07, the rest the
  dump: pool selling jumps from ~0.3 to ~0.8 SOL a second at 300 s); ~0.7-1.2 points per second of latency.
- **The book vs real, same trades:** shadow book -3.89 points a trade [-5.0, -2.9] (too pessimistic: its 2 s-late
  prices already carry the drift, the 2% / 1% padding charges it again); without the padding -0.72; the old
  realistic line -2.31; paper's own fills +0.71 (no sale latency).
- **Sale slippage:** at 3% the sale fails on 13-26% of trades and the retry 10 s later costs -1.16 [-4.0, +0.7]; at 10%
  ~3% fail (-0.07). 0 of 1,202 sales at our size sandwiched. Buy limit: keep 8%.
- **Priority:** the median slot's minimum to land is 0; 0.00002 SOL beats 87-100% of slots (+0.15 points a trade).
- **Rent:** a pump coin's token account now costs 0.00151384 SOL (Solana's rent cut; checked on-chain). Live P&L
  booked it into the buy and never got the refund back into the trade: -2.9 points a trade, reading only.
- **Nothing else:** no Token-2022 transfer fees (0 of 194 mints), no cashback or Mayhem curves, curve fees exactly
  95 + 30 bp, fee-tier timing 0.003%.
- **What it means:** on the prices our replays use, a round trip costs ~3% (not 6.1% book / 4.6% "realistic").
  October's graduates (+17.1% before costs) make ~+14% after, and break-even is ~85% graduating instead of ~88%
  (live so far 18 of 22, 82%). CORRECTED in section 18: ~+12%, ~86-90%, and 12 of 16 (75%) for the rule as
  configured. Built: the 10% sale limit, faster sales, rent booked as refundable, the audited
  cost line in the report (Ideas #268-#271).

## 18. The independent audits (Oct 8, evening)

Two read-only audit agents checked this round's research and the bot's code changes since Oct 5; their scripts
are in /tmp only (not kept). Everything below was re-checked by the main session before it went in.

**Research audit (numbers and methods).** Confirmed: the +17.1% (and per set), the 32 of 297 wipe-outs, the cost
audit's -3.89 on the shadow book, the grad-dump escape result (2 of 9 families, chance 2.0), and CIs robust to
hour-blocked bootstraps. Corrected:
- The live graduation share quoted (18 of 22, 82%) is the rule *without* the small-buy skip; the bot runs with it:
  12 of 16 = 75% [Wilson 50-90%]. The 6 skipped coins all graduated (re-run: nongrad_study analyse).
- The ~3% real cost was measured on prices taken 2 s late (the shadow book's sale at g+302); the research replays
  sell at the g+300 close, which is 1.42 points higher on the 297 coins (re-run here). On the replays' prices the
  real cost is ~4.5-5 points: graduates ~+12% after costs, not ~+14%.
- +17.1% is the simplified replay (holdout_check.rule_coins, which finds the first 85% in the last 90 s before a
  known graduation time); the bot's full rule at 1-s sight is +12.6%, at 5-s scans +17.3%.
- Never-graduates: -69% rests on 4 coins; 13 coins left on the curve average -81%; Jul-Sep -85 to -88%.
- Jackpots: 0 at 10x+ in 319 observed buys (best 6.1x); the earlier "0.26 per 100" double-counted Oct 4-5; ~0.33.
- Curve-loss rules: inconclusive rather than "no rule makes money" (the one pre-set split fails on one coin, AM;
  at a 75% share the dead-coin exit is +5.0 [-0.7, +10.5] in sample).
- Exit comparisons filled early sales 2-3 s late but the 300 s baseline at the exact g+300 close: ~1.5 points in
  the baseline's favour on the coins sold early (the tape comparisons were symmetric).
The audit's estimate for the rule as configured, at real costs: about -5% a trade (90% range -21% to +9%, ~28%
chance above zero); about -2% without the skip. Break-even ~88% (85-91% across reasonable inputs).

**Code audit.** Six confirmed defects, all fixed with regression tests (e47ba69, tests/test_audit_oct8.py): an
exit_overrides.<strategy> setting replaced the built-in exit dict (BOOST lost its 300 s sale and got a 25% stop:
the commands in the docs would have done this); a landed sale of unknown outcome was written off as a total loss
when the retry found no tokens; past-due sales ran one after another; the hybrid exit's decision was lost on a
restart; the journal migration swallowed a locked database; the steady/choppy line measured a 3-minute high. Also
the static break-even (80%) used by live-check and the alert email is now 87%.

## 19. Order flow in the pool's first seconds (Oct 8, research/flow_study.py)

The last lead for the wipe-outs (#275): on 55 tapes, the share of SOL sold in a pool's first 25-50 trades had AUC
0.81 for a wipe-out. Tested on 982 graduations with the design committed before the test sets were read (DEV Oct
4-6, TEST Oct 6, HOLDOUT Oct 7 06:00 to Oct 8 00:45, a set no study had touched).
- The signal is real but shrinks to AUC ~0.65-0.70 on new coins, and the price at the same moment does as well:
  price + flow vs price alone, +0.005 [-0.019, +0.030] (TEST) and +0.002 [-0.021, +0.025] (HOLDOUT) at g+10.
- The DEV-chosen exit made +2.1 / +2.8 points a trade on the new sets, no better than selling random coins at the same
  time (permutation p = 0.22; price only p = 0.27). Selling everything at g+15 made +9.2 on Oct 6 and -2.1 on Oct 7:
  the day, not the coin.
- pump.fun's trade feed shows a pool's trades within ~2 s, so a flow exit was feasible; it has nothing to add.
- Verdict: no order-flow exit; #275 closed. Perfect foresight is still worth ~+7 points a trade, so the wipe-outs
  remain the biggest prize nobody can see coming.

## 20. The live watches (Oct 6-8, research/nongrad_study.py)

Twenty watches: four on Oct 6-7, nine overnight Oct 8 (watch8-16, 00:43-05:14 UTC) and eight in the daytime
(watch17-24, 09:16-13:17 UTC), each coin followed up to 4.1 hours after it was first seen. 144 coins first reached
85% of the nominal graduation price inside a watch (two coins seen in two watches are counted once, at their
earliest crossing; until Oct 8 afternoon SKY was counted twice). Replayed on 1-second candles:
- **The rule as configured (small-buy skip on): 41 buys, 32 graduated, 78.0% [Wilson 95% 63-88%].** Before costs
  +0.7% a trade (median -8.5%); after costs -5.4% at book costs, -3.9% at 4.6% (watch-block 90% range of the
  before-cost mean -22% to +21%).
- **Without the skip: 54 buys, 45 graduated, 83.3% [71-91%];** +11.9% a trade before costs (median -2.5%), +7.3% at
  4.6% costs (90% range of the before-cost mean -12% to +34%).
- **The small-buy skip dropped 13 coins and all 13 graduated,** +47% a trade on average (median +17%; +34% without
  the best one). If skipped coins graduated like the kept ones (78%), 13 of 13 would happen 4% of the time; four
  of the 13 came from one half hour (watch24), so the coins are not fully independent. This is the opposite of
  Jul-Sep, where the same coins graduated 40-56% of the time and lost 18-59% a trade (research/POSTMORTEM.md,
  428 coins). Either October's small-buy climbs are different or this is a run of luck; the home PC's
  "small-buy climbs skipped" line (the bot follows every skipped coin) is the third opinion.
- The bot's decisions replayed from its own 5-second scans instead (no trigger filters): 49 buys, 44 graduated,
  90% [78-96%]; the two replays share 39 of their buys.
- The 9 coins that never graduated lost 67% on average at the time stop (median -82%); two of them graduated just
  after the 120-minute stop (cummies, SHARKCAT).
- The scan saw every graduate the rule buys (47 of 47) at 80%+.

## 21. The small-buy skip on October's graduates (Oct 8 evening, research/skip_oct_study.py)

The watches (20) found all 13 skipped coins graduating. The other half, checked on more coins: the 272 October
graduates the bot's full rule buys (longwin V4, three sets, 1-s candles), each coin's climb read the way the bot
reads it before buying (its curve trades up to its first sight at 85%; 256 readable). Fixed before the download:
the 0.3 SOL cut, the difference of the two groups' mean sale / buy at g+300, a bootstrap 90% interval.
- **Small-buy climbs (the skip drops them): 90 coins, +20.8% a trade, median +14.7%.** The rest (bought): 166
  coins, +5.8%, median -9.2%. Difference **+14.9% a trade [90% +0.7%, +28.4%]**.
- Same direction at every cut (0.2: +17.7% [+4%, +31%]; 0.5: +25.1% [+9%, +41%]) and in two of the three sets
  (the third, Oct 7, a tie: -5.6% vs -5.8%).
- The small-buy climbs are crowds of small buyers (median 66 buyers on the climb vs 12): October's BOOST farms
  push coins with many small buys, and those coins both graduate (13 of 13 live) and do better after graduation.
- **A correction to the break-even math:** October's +12.6% a trade for the graduates (used in 15-20 and in
  research/nongrad_study.py) is the rule *without* the skip (all 272 buys). With the skip on the bot's October
  graduates made +8.6% (182 buys, median -3.2%), so the rule as configured needs ~94-95% graduating, not ~87%.
- Verdict: in October the skip removes the better coins on both counts. Jul-Sep (428 coins) said the opposite,
  so this is a change in who makes small-buy climbs, not a fluke of one sample. Turning it off is the user's
  call (Ideas #203); the scorecard keeps following these coins either way.

## 22. The home PC's first two weeks (report of Oct 9, code e622b8c, before the Oct 6-8 updates)

- Shadow book, last 7 days, the rule as configured (skip on): 519 trades, -5.2% a trade (typical -13.3%) at book
  costs, -2.1% at audited costs; 83% graduated (+-2%). The old report's "~80% needed" bar is the pre-audit one.
- **The small-buy skip, third check, same answer:** the 92 skipped coins averaged +19% a trade; by climb type,
  small buys (under 0.5 SOL) +16% with 89% graduating against -13% / 83% for "the rest". All 611 trades together
  (the skip off): -1.6% at book costs, about +1.5% at audited costs. Latest days: Oct 7 -0.2%, Oct 8 +1.0%.
- Paper journal: 84 trades, +0.51 SOL, all from one +1,220% coin (without it -0.21 SOL, -5.4% a trade). No paper
  trades are stamped with the Oct 5 code, and 132 triggers were skipped as "size too small": to check with
  `memebot status` (paper balance after an 82.5% drawdown?).
- Uptime: the bot watched 130 of 168 h; 11 trades left open while the computer slept lost 0.27 SOL net.
- Selling at 285 s beat 300 s by +2.6 points (+-1.4) on 274 of our coins' paths; on October's 270 graduates with
  1-s candles it was +0.4 (+-2.1), and every time 240-310 s was within noise. Not a lead: 300 s stays.
- By hour (UTC): 00-06 -24% (110 trades), the others -0% to +12%: one bucket of four, watch it.
- 10x+ coins: 2 in 682 shadow trades (0.3 per 100); every held coin had the full 17.585 SOL BOOST.

## 23. Two weeks on the home PC (report of Oct 10; the skip off and the paper bankroll refilled on Oct 9)

- Shadow book, 14 days: +1.6% a trade (the real-money gate's low end -1.9%: NO). Last 7 days, 684 trades:
  -1.2% (book costs), 85% graduated (+-1%) against ~86% needed on these trades' own winners and losers; last 3
  days +4.3%. The first day on the new code: 105 shadow trades, +6.7%, 93% graduated; 69 paper trades, +20.6%.
- The skip, off: 112 small-buy coins bought, 90% graduated, +24% a trade (typical +23%).
- **The exit.** On 317 of our coins' price paths, against the 300 s sale: 15 s +17.3 points (+-7.8), 30 s +14.6
  (+-7.0), the g+30 hybrid (sell at 30 s unless 1.1x+ the graduation price) +10.1 (+-5.7). October's 1-s candles
  (270 coins sold at g+300): the hybrid +3.8 / +5.8 / +5.8 by set (+4.6 +-5.3 pooled), a plain 15 s sale -1.0 /
  +11.8 / +12.0. The coins slide more after graduation than early in October: the price at g+300 fell from 0.99x
  (Oct 1-5) to 0.95x, 0.80x (Oct 6-7) and 0.87x on our coins; 2x+ at g+300 from 9% to 1-3%. The 1-minute
  candle variants (180 / 240 s: -1.3 / -0.8) can't see the first 30 s, where the difference is. The hybrid is
  ahead in every sample and keeps the coins that pop: recommended for paper (Ideas #265).
- Hours: 00-06 UTC -21% a trade (118 trades) against +2% to +3%; on October's graduates the same quarter was the
  worst (mean +1%, median -13%, against +6% to +26%). Added as a measured shadow variant ("skip 00-06 UTC").
- Steady vs choppy at the buy (#262, 14 days): steady 56 trades +16.8% (95% graduated), choppy 31 -11.2% (84%);
  the October replay had the same order. Too few yet for #274 (half size on choppy coins).
- Spike exits (#281): sold 1 of 317 (+0.1 points): no 5x spikes in two weeks. Let winners run (#249): -1.2.
- Paper vs shadow by exit: the 300 s sales 108 trades, -2.3 points (paper realistic); uptime 137 of 168 h.

## 24. Five-agent round (Oct 10 evening)

- **Hybrid exit audit** (tests/test_hybrid_audit.py): two bugs fixed (a failed sale was judged again on the retry;
  an indexer's curve quote read ~1.0x); the level, price source and timing match the research. Ideas #282.
- **Hybrid parameters** (research/hybrid_exit_study.py): (30 s, 1.1x) +4.4 points a trade vs the 300 s sale on
  October's 1-s candles, ahead in every set, within noise of the best cell out of sample; 15-20 s or 1.2-1.3x lean
  ~+2. The slide: price at g+120 / g+300, median 1.01 / 0.99 (Oct 1-5), 0.90 / 0.95 (Oct 6), 0.80 / 0.80 (Oct 7).
  Ideas #283.
- **Steady vs choppy** (research/entry_quality_study.py): lookahead (the feature read the price up to a minute after
  the buy); without it no difference. Fixed. Ideas #284.
- **Hours** (research/hours_study.py): 00-06 UTC worse in every set, mechanism a deeper slide and fewer buyers, the
  buyback unchanged; too few nights for a rule. Ideas #285.
- **Web** (verified against pump-fun/pump-public-docs): synthetic migration lets the completing buy keep buying
  at the pool price (#286); 200 ms slots scheduled for Oct 9 (#287, #288); coins quoted in pump coins (#289).

## 25. Would a -50% stop stop the -90% losses? (Oct 10, research/stop_loss_study.py)

No, on every set. Live watches (54 buys, 9 never graduated): a -50% stop -6.8 points a trade (+-7.0), -30% -13.2,
-70% -2.2; October's 272 graduates: -50% -2.5 (+-1.9); the home PC's variant table: -0.2 (+-0.5). Most big losses
drop from -50% to -80% within seconds (11 of 17 big October losses, and tig, clankr, SP live), so the stop fills
near the bottom; the slow bleeds a stop would catch look like the dips that recover (7 watch graduates were 50%+
under the buy and finished +6%). Ideas #291.

## 26. A second market? (Oct 10 web round, Ideas #297)

No other launchpad has a fixed-size, fixed-time bid on every graduate. Checked with primary sources where they exist
(platform docs, pump.fun/pump-token, pump.fun/docs/fees updated Oct 8, t.me/s/pump_tech_updates, Dune adam_tehc
memecoin-wars and pumpfun dashboards, The Block 2026-09-06 and 07-29, Pine Analytics Raydium Q3 report, the Argus
README on GitHub): bonk.fun / LaunchLab (LP burned or locked, fees buy BONK), Bags, Moonshot, Believe, Heaven, Boop,
Jupiter Studio, StonkFun (fees buy the platform's top-10 coins), Argus on Arc (creator-set tax into buy-and-burn, no
schedule), Zora, Clanker, four.meme, flap. Inside pump.fun only USDC pairs (BOOST ~$2,516, but they slide to 0.59x
by 300 s, #237) and custom pairs (eligibility unknown) are left. BOOST: no change announced; funded from each coin's
migration reserve.

## 27. The smallest real-money bankroll (Oct 11, research/bankroll_floor_study.py, Ideas #298)

A live round trip pays ~0.000215 SOL whatever its size (two 0.0001 SOL priority fees, base fees, the token account's
close; its rent comes back). In #293's two-month simulation with real money's rule (a trade under 0.05 SOL is
skipped), the smallest setup that grows in the median is ~10 SOL at 1% a trade at 85% graduating (1.10x, worst 10%
0.63x), ~5 SOL at 2% at 88% (3.9x / 1.6x), and none at 82%. 0.8 SOL at today's 5% never trades live (0.04 SOL).

## 28. The live path at 200 ms slots (Oct 11, tests/test_live_audit_oct10.py, Ideas #299)

A blockhash now lives ~30 s. Fixed: expiry checked every 2 s (a dropped sale known dead ~15 s sooner), a build that
went stale during a slow simulation rebuilt instead of sent, fees booked on a sale that lands and fails, the dynamic
priority fee priced on the coin's pool accounts (it asked about a program id nobody write-locks), the compute limit
set from the simulation (x1.3 + 10k instead of 300k), each coin's exit run as its own task. Paper is unaffected.

## 29. Exits judged by growth (Oct 11, research/exit_growth_study.py, Ideas #302)

Pre-registered walk-forward on 315 coins our rule bought (test: the later 210) and 1,094 graduations: ranked by the
bankroll's growth at 1/2/5% a trade, the exits fall in the same order as by the mean. Splitting the sale cuts the
swing a little and gives up 3-5 points a trade. Nothing beats the g+30 / 1.1x hybrid beyond noise.

## 30. Outside changes, Sept 28 - Oct 11 (web round, Ideas #303)

BOOST unchanged (pump.fun's tech channel, pump-public-docs commit 2293f9a of Oct 8, the PumpSwap program description
identical before and after Oct 8). Every non-Mayhem graduate gets the buyback, custom pairs included (68 of 68 in
pump.fun's Oct 9-10 graduation list). Mayhem's share of SOL graduations rose to 31% on Oct 9-10 (16-21% on Oct 4-8):
fewer coins for our bot. Solana's 200 ms slots active from epoch 1053 (Oct 9 14:41 UTC), ~217 ms measured, 0.02%
skip rate; Alpenglow not on mainnet. Jupiter /build unchanged; blockhashSlotsToExpiry shortens a build's blockhash
life (built as execution.build_blockhash_slots, off).

## 31. Report audit (Oct 11, tests/test_report_audit_oct11.py, Ideas #301)

Nine confirmed errors in the numbers the go/no-go decision rests on, all fixed; the worst two could open the
real-money gate early (it counted the small-buy climbs the rule skips; its 14 days could start at one old trade).

## 32. Watches on Oct 11 (two partial runs)

The cloud container is reclaimed soon after the session goes idle, which killed the 30-minute watches twice
(04:41-05:00 and 09:42-09:57 UTC kept; data/nongrad/watch25_partial, watch25). They added 11 coins and one buy
(graduated). All watches together, each coin once: the rule with the small-buy skip off (as the home PC runs) 55
buys, 46 graduated (83.6%, Wilson 95% 72-91%); with the skip 41 / 32 (78%); the bot's own scans 50 / 45 (90%). Future
watches need a session that stays active for their ~4.5 h (watch + resolve), or the home PC's paper journal instead.

## Still open

- The bot's own October paper data, from the home PC (`memebot share`): its graduation share, the small-buy skip
  line and the entry-level line decide whether there is an edge.
- More live graduation-share watches (41 buys as configured is still a wide interval: 63-88%).
- The slot rule's and the audited cost line's verdict on our own coins (2-3 weeks of the report).
