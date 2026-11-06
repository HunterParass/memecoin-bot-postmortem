# Outside strategies: what is predictable, and does momentum touch our bot? (Oct 3, Ideas #221-#222)

## Short version

- **Predictable edges in crypto are real but owned.** The documented ones fall into three groups. The
  first is speed, inside knowledge and infrastructure (snipers, insiders, sandwich bots; see PROFITABLE_BOTS.md).
  The second is slow, liquid, capital-heavy strategies on large coins (trend following, funding carry).
  The third is events (unlocks, listings), where the obvious version is now mostly priced in.
- **Momentum is real in crypto, on the right clock and the right coins.** Large, liquid coins keep going
  over days to weeks (time-series momentum). Ranking coins against each other is weak after costs, and
  small, illiquid coins *reverse* over a day or a week instead. Fresh memecoins reverse hardest: in one
  study 92% of pump.fun tokens show a significant dump.
- **Our bot is already a momentum trade, on a minutes clock with a mechanical tailwind.** It buys coins
  that buying has carried to 85% of graduation, and only if they are still there 15 s later, then sells into
  pump.fun's BOOST buyback. Market momentum around it (SOL over 24 h / 7 d / 30 d, how busy memecoins are)
  does **not** predict our trades: every signal flips direction between our two history periods.
- **The real finding is about our own switch.** The bot's *own* recent results don't predict its next trades
  either. The shadow switch reads exactly that, and real money obeys it. Replayed on today's rule, the
  switch keeps or throws away most of the profit depending on how many trades it averages (10, 20 or 40):
  a coin flip, because the profit is a few unpredictable jackpots. A switch on the **graduation share**
  almost never trips on healthy history and still catches a broken run. That's the one to use before real
  money (#222).

## The strategies, and how predictable each is

| Strategy | How it makes money | Evidence | Still works? | For us |
|---|---|---|---|---|
| **Trend following / time-series momentum** (buy what has risen, e.g. a 10-50 day high, on BTC and majors) | Trends persist over days to weeks | Strong for time-series momentum, weak for cross-sectional after costs and daily noise ([Han, Kang & Ryu](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf)). Buying BTC 10-50 day highs held up out of sample in 2022-24 while buying lows failed, before costs ([Quantpedia](https://quantpedia.com/revisiting-trend-following-and-mean-reversion-strategies-in-bitcoin/)). A 2026 preprint reports a Sharpe of 2.4 out of sample on 150+ pairs in 2022-24, one paper's best design ([arXiv 2602.11708](https://arxiv.org/abs/2602.11708v1)) | Yes, the best-documented one; returns shrink as it gets crowded | Not a memecoin edge. Could be a separate, boring daily strategy on SOL/BTC someday |
| **Cross-sectional momentum and size** (long recent winners, short losers) | Winners keep winning for 1-4 weeks | Market, size and momentum explain crypto returns ([Liu, Tsyvinski & Wu, J. Finance](https://www.nber.org/papers/w25882.pdf)); but on 3,600+ coins, low-return days are followed by better days (reversal) except in the few largest, most liquid coins ([Zaremba et al., "Up or down?"](https://earsiv.medeniyet.edu.tr/items/23a96c9f-3952-4bdf-aec5-abafb3aaab70)), and weekly reversal is a small-coin effect too ([FFA WP 2023](https://wp.ffu.vse.cz/artkey/wps-202301-0003_impact-of-size-and-volume-on-cryptocurrency-momentum-and-reversal.php)) | Partly, mostly in large coins, eaten by costs in small ones | No: needs shorting and many liquid coins |
| **Funding-rate carry** (hold spot, short the perpetual, collect funding) | Leveraged longs pay shorts | 5-20% a year, squeezed by crowding; occasional 20-100% on mid-caps ([CCXT](https://docs.ccxt.com/blog/crypto-arbitrage-strategies), [Sharpe](https://sharpe.ai/blog/basis-trading-crypto)) | Yes, but compressed | Very predictable, low return; needs an exchange account and capital; exchange risk |
| **Token unlocks** (short before team/investor tokens unlock) | New supply gets sold | 90% of unlocks push prices down, most of it in the month *before*, concentrated in thin-float, early tokens; none for established ones ([Keyrock](https://keyrock.com/from-locked-to-liquidity-what-16000-token-unlocks-teach-us/), [Tokenomist](https://tokenomist.ai/research/do-token-unlocks-crash-prices)) | Yes, as a drift | Needs shorting; not memecoins |
| **Exchange listings** (buy before or at a big listing) | New buyers arrive | +22.7% (Binance) / +32.8% (Coinbase) on announcement day ([AFT 2025](https://drops.dagstuhl.de/storage/00lipics/lipics-vol354-aft2025/html/LIPIcs.AFT.2025.11/LIPIcs.AFT.2025.11.html)); "repriced since 2023" ([The TIE](https://www.thetie.io/insights/exchange-listings)) | Mostly priced in; insiders move first | No |
| **Sniping launches** | Same-block buys, often insider-funded | See PROFITABLE_BOTS.md: 87% of insider snipes profitable | Yes, for insiders and the fastest bots | No: speed and insider schemes (#220) |
| **Copy trading / KOL calls** | Follow skilled wallets or callers | Skill doesn't last; copiers pay an "imitation penalty"; bait wallets (PROFITABLE_BOTS.md, our own copy test) | Weakly | Tested: no |
| **Predicting which new coins graduate** | Buy future graduates early | 655,770 tokens: only 0.63% graduate; the strongest early sign is reaching a SOL level in *fewer trades*, but "all conditional graduation-probability curves remain below the economic breakeven" ([Marino et al.](https://arxiv.org/html/2602.14860v1)). A Telegram link lifts graduation ~9x (1.5% vs 0.17%) on 832,941 launches ([arXiv 2607.02823](https://arxiv.org/html/2607.02823v3)) (CORRECTED Nov 6, research/ANOMALY_LITERATURE_NOV06.md: the preprint was revised into a negative finding; its data saw only ~6 min after each launch, and v4 reports the model fails on a later holdout, AUROC 0.86 in sample, 0.46 out: the ~9x lift is unreliable) | Predictable, not profitable early on the curve | We trade the end of the curve (85%), where ~90% graduate and the BOOST pays. Their "fewer, bigger trades" sign is our small-buy skip (#203), found independently |
| **Time of day / weekday** | Activity cycles | No reliable effect on BTC ([Quantpedia](https://quantpedia.com/revisiting-trend-following-and-mean-reversion-strategies-in-bitcoin/)) or on our trades (#197) | No | No |

Memecoins as a group amplify the market's moves; large coins usually lead them, though memecoin spillovers
can come before market-wide corrections ([arXiv 2512.00377](https://arxiv.org/pdf/2512.00377)). That's about memecoin *prices* over days,
not about a 5-minute BOOST trade.

## Does market momentum predict our trades? (research/market_momentum_study.py)

Today's rule, 377 history trades (H1 Jul-Aug 195, H2 Aug-Sep 182; the 3-day forward test is too short for a
market signal to vary), each signal measured before the buy. Average a trade **without each third's best
trade**, highest third vs lowest third:

| Signal | H1: low → high | H2: low → high | Same way in both? |
|---|---|---|---|
| SOL, last 24 h | -1.8% → +10.5% | +9.3% → -3.1% | no |
| SOL, last 7 days | +15.2% → -3.1% | -1.2% → +13.7% | no |
| SOL, last 30 days | +0.8% → -3.6% (middle +12.2%) | +17.5% → +2.6% (middle -11.1%) | on paper, but not in order: noise |
| memecoin heat (graduations in the last 24 h vs the week's daily average) | +16.7% → +1.0% | -15.5% → +21.0% | no |

Graduation after the buy was 85-97% in every third: market momentum doesn't move it. **Nothing to build.**

## The bot's own momentum: the shadow switch

Real money only buys while the shadow trades that closed in the last 24 h (20+) average above +5%: a
momentum filter on the strategy itself. Replayed on today's rule (history: "the last N closed trades
above +5%"), average a trade, with the average without the 3 best in brackets:

| | H1 all: +7.2% (+2.2%) | H2 all: +15.1% (+1.9%) |
|---|---|---|
| last 10: switch on / off | +12.7% (+5.6%) / +1.7% (-6.7%) | +24.3% (+3.2%) / +5.8% (-6.9%) |
| last 20: on / off | **-3.4%** (-8.7%) / **+18.7%** (+8.6%) | +9.5% (-2.7%) / +25.0% (-0.7%) |
| last 40: on / off | -3.6% (-8.4%) / +15.8% (+7.0%) | +4.3% (-10.9%) / +24.0% (+5.5%) |
| points kept, last 20 | -327 of +1,433 | +1,156 of +2,859 |

The answer flips with the window: the average is set by a few jackpots that no recent record foresees.
The typical day does persist a little (consecutive days' median trades rank-correlate +0.3 in both
periods), but that's not where the money is. (The history has ~5 trades a day, the live bot ~25, so
"last 20" there spans days, not 24 h; the flip is the point, not the exact numbers.)

A switch on **graduation** instead ("the last 20 or 40 closed trades graduated at least 85%") never
tripped in H1 and switched off 7-18 H2 trades that did worse than the rest (-38.6% / -10.6% without their
best 3). It is a "something broke" alarm, the same idea as the scorecard verdict (#212), and it doesn't
sit out the jackpots.

## What this means for us

1. **No market-momentum filter.** SOL trends and memecoin heat don't predict our trades.
2. **Before real money, fix the switch (#222).** Paper ignores it (`paper_ignores_switch`), so nothing
   changes today. Before going live, replace the average-return bar with a graduation-share bar (off below
   ~75-80% over the last 40 trades), or at least don't trust it to time the jackpots.
3. **The predictable strategies outside memecoins are slow and capital-hungry.** If we ever want a second,
   steadier strategy, daily trend following on SOL/BTC is the best-documented one. It's a different
   project, with its own risks, and it needs real backtesting with costs.
4. **Our edge is mechanical, not a pattern.** The BOOST buyback is guaranteed buying after graduation.
   That's why it can work where chart patterns on memecoins don't, and why the things that would break it
   are pump.fun changing the BOOST or too many bots farming it (#214), not the market's mood.

## Trend following on SOL, tested (Oct 5, Ideas #240; research/sol_trend_study.py)

Four textbook rules, settings fixed before looking, on Coinbase daily closes from mid-2021 to Oct 5 2026. Each
holds the coin or cash, decides on yesterday's close and pays 0.3% a switch:

| SOL, from early 2022 | hold | 50-day average | 200-day average | 30-day return > 0 | 20-day high / 10-day low |
|---|---|---|---|---|---|
| whole period | -30% | +122% | +130% | +415% | +456% |
| worst drawdown | 94% | 68% | 58% | 55% | 59% |
| 1st half (to May 2024) | +9% | +284% | +272% | +542% | +524% |
| 2nd half (May 2024 - Oct 2026) | -36% | -42% | -38% | -20% | -11% |
| Sharpe (yearly), switches a year | 0.39, 0 | 0.68, 21 | 0.64, 9 | 0.98, 24 | 1.01, 14 |

Across SOL, BTC and ETH (two halves each, four rules: 24 comparisons with holding):

- **Drawdowns: always smaller** (24 of 24). The rules sat out most of 2022 (SOL -94% held).
- **Returns: better in 15 of 24.** They beat holding on SOL and ETH. On BTC they mostly didn't, because BTC
  rose steadily and the rules sat out part of it.
- **SOL's recent 2.5 years: every rule lost money** (-11% to -42%), two of them less than holding. The
  whole-period win is mostly 2022 (out) and 2023 (in).
- A few hundred switches in five years isn't enough to separate the four rules. What holds up across all
  of them is the drawdown protection.

What it means for us: it's a way to hold SOL with smaller crashes, not a second money-maker. On our 0.8 SOL
bankroll the stakes are small (a good year of trend following on half the bankroll is ~0.1 SOL). Its real
use would be the bankroll's idle SOL, held as SOL or as USDC. That's the user's call, and the existing profit
sweep (#21) already moves profits to a stablecoin. No shadow book is needed; this replay answers what one
would have taken months to show.
