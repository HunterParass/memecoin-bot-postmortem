# Crypto trading anomalies: what survived out of sample, and how fast mechanical edges decay (Nov 6)

## In plain English

An "anomaly" is a pattern in prices that seems to make money: coins that went up keep going up, small coins beat big
ones, prices dip on Mondays, and so on. Academics have published dozens of these for crypto. The question for us is
not whether a pattern showed up in someone's backtest. It is whether it kept working on later data, after the real
costs of trading, at the size of account the owner has (1-10 SOL, about US$100-1,000), using only what a Canadian
retail trader can do on Solana: buy and sell tokens on Jupiter, with no short selling and no futures.

The short answer is that almost nothing survives that filter.

- **Most crypto anomalies live in tiny, illiquid coins.** That is where they look biggest and where they can't be
  traded. Small-coin premiums shrink by about a third once dead coins are counted, and the rest sits in coins too
  small to buy in size. Short-term bounces in small coins are real, but they are the pay a patient market maker
  earns for absorbing other people's urgent trades. A bot that crosses the spread on an AMM is the one paying it,
  not earning it.
- **The patterns that do survive in big coins need shorting or speed.** Ranking coins and betting on recent winners
  makes most of its money from the losers it shorts. Listing pops, exchange lead-lag and pump-and-dump front-running
  are races won in seconds by a handful of professional bots. Post-airdrop and pre-unlock price drops are real, but
  only a short sale captures them.
- **Trend following on BTC/ETH/SOL is the most robust one.** What reliably survives is the smaller crashes. The extra
  return over just holding has been weak lately, in the literature and in our own test
  (research/BEYOND_MEMECOINS_OCT26.md).
- **Calendar effects (weekends, Mondays) and funding-rate extremes came and went.** They didn't hold up.
- **New-token studies on pump.fun all reach the same conclusion we did.** Predicting which coins graduate works in
  the sample and fails on later weeks. Following early-buyer wallets loses money, no better than random entry.
  Adding fees, slippage and just one second of delay turns a +5% backtest into -10%.

About our own edge (BOOST, pump.fun's guaranteed buyback after graduation): it isn't a statistical anomaly. It is a
**predictable programmatic buyer**, the same family as stocks being added to the S&P 500 (index funds must buy) or
oil ETFs rolling futures on known dates. The literature on those is clear. When everyone knows a big buyer is
coming, more and more traders line up to sell to it, and the price jump it causes shrinks. The S&P 500 inclusion
jump fell from about +7.6% in the 1990s to +0.8% in the 2010s, even though index funds got much bigger. Crypto edges
decay much faster than stock ones: months to two or three years, not decades. Such edges survive only where they pay
for a risk others won't take; for us, that risk is the coins that never graduate and crash.

So the advice is to keep the two forward tests already registered (F1, F2), add nothing new from the anomaly
literature, and register one thing: a weekly **BOOST crowding watch**. It would track counts, amounts and timings
only (no prices, so the blinding holds) and would warn if the crowd around each buyback is growing.

## Short version

- **Survived out of sample after costs, and usable by us: none new.** F2, the Solana stablecoin watcher, has
  literature support for its mechanism ([44]). F1, the Coinbase premium, has practitioner support only. Both are
  already registered. Neither needs changing.
- **Survived, but not usable by us:**
  - cross-sectional momentum in larger coins: shorting needed, mostly from the short leg, fading ([1], [3]);
  - perpetual funding/basis carry: a short perp needed; real, but the price gap it harvests shrinks ~22 points a
    year ([45], [46]);
  - CEX-DEX arbitrage: owned by 3-11 searchers ([38], [39]);
  - post-airdrop and pre-unlock declines: short-only ([20]-[22]).
- **Survived only as risk control:** trend timing on BTC/ETH/SOL. Smaller drawdowns everywhere. The excess return
  over holding is not significant in recent data ([2], [8], [12]; our trend study).
- **Did not survive, or exists only in untradeable coins:**
  - size and illiquidity ([3], [4]);
  - short-term reversal as a taker ([5], [6]);
  - lottery/MAX (the studies disagree on the sign: [10], [11]);
  - weekend and day-of-week effects ([47]-[49]; our seasonality study);
  - funding extremes as a signal (our study);
  - DEX/CEX lead-lag on SOL (our study; [40]);
  - listing pops for anyone not first ([18]);
  - every pump.fun early-entry or prediction rule tested out of sample ([25]-[28]).
- **Decay, in numbers:**
  - Published stock anomalies: 26% lower out of sample, 58% lower after publication ([50]). Out of sample, about
    half the in-sample Sharpe; each later publication year decays ~5 points more ([51]).
  - Crypto examples:
    - cross-exchange arbitrage: "greatly decreased" from April 2018 ([43]);
    - perp-spot deviations: about -22 points a year, about 80% smaller after 2022 ([46]);
    - listing effect: narrower in each yearly cohort 2023-2026 ([18]);
    - GBTC's premium: from ~40% to under 5% within a month once a substitute appeared ([63]).
  - Predictable flows:
    - S&P 500 inclusion: 7.6% in the 1990s to 0.8% in the 2010s ([55]);
    - oil ETF rolls: the predictable trader pays only ~25 bp, because liquidity providers crowd in ([56]);
    - the exception is Treasury auctions, which persist because dealers' risk capacity is scarce ([57]).
- **What to watch for BOOST** (mechanism only):
  - more buyers and SOL on the climb from 85% to graduation;
  - more holders lined up at graduation;
  - holders selling earlier in the buyback window;
  - higher priority fees and tips around graduation;
  - more "manufactured" graduations;
  - and, above all, the buyback's own mechanics, already watched by research/BOOST_MONITOR_OCT26.md.

  A losing week is not a decay signal: jackpots carry the edge. The price verdict stays with the registered tests and
  the certification's "last 14 days' mean > 0" rule.

## The table

"Survived?" means survived out of sample after realistic costs. "Size" is after costs, as the evidence allows. The
numbers in brackets point to the sources at the end. Our own held-out results (research/BEYOND_MEMECOINS_OCT26.md,
LP_MARKET_MAKING_OCT26.md, STATUS.md) are marked "ours".

| # | Anomaly | The claim | Survived? | Size | Decay | Usable by us? |
|---|---|---|---|---|---|---|
| 1 | Time-series momentum / trend (BTC, ETH, SOL; days to weeks) | A coin's last 1-4 weeks predict its next 1-4 weeks. BTC 2011-18: a top-quintile week was followed by +11.2%/wk, a bottom-quintile week by +2.6% [2] | **Partly.** The drawdown cut survives everywhere. The return edge over holding is mixed: no significant payoff on 143 coins 2014-18 [8]; ours +19.5%/yr beyond exposure [-11, +50] on 2024-26; SOL rules lost 2024-26 | ~0 to +20%/yr beyond exposure, interval spans 0; trading costs negligible on Jupiter | Smaller after 2013 [2]; weak since 2024 (ours) | Technically yes. Already tested: a way to hold SOL with smaller crashes, not an edge. No new test |
| 2 | Cross-sectional momentum (long recent winners, short losers) | 1-4 week momentum ~3%/wk long-short, all of it in larger coins (above-median size 4.2%/wk, below 0.6% and insignificant) [1] | **In larger coins, smaller:** alphas -26% to -53% after costs, mostly from the short leg, concentrated in bull markets, fading [3]. No 1-week momentum once delisted coins are kept [4]. Momentum to ~2 weeks, reversal from ~4 [9] | Long-only leg small | Fading over time [3] | **No:** needs shorting and many liquid coins |
| 3 | Short-term reversal (yesterday's losers bounce) | Daily reversal across 3,600+ coins, in illiquid coins; the largest coins show daily momentum instead [5] | **Only for a maker in small coins:** reversal = pay for liquidity provision; +1.68% a day equal-weighted after 30/40 bp, assuming fills at the close; value-weighted, nothing significant after costs [6]. Ours (#342): +2.1%/trade on CEX majors held out, -0.04% on Solana tokens | ~0 or negative for a taker | Persists only where trading is costly (that's the pay) | **No:** on an AMM we are the taker; passive liquidity loses to arbitrage (LP study) |
| 4 | Size and illiquidity (small coins beat big) | Small-minus-large >3%/wk, 2014-18, coins over US$1M [1] | **No, as a tradable edge:** inflated ~50% in survivor samples; the equal-weighted survivorship bias is 62%/yr [4]; it comes from micro-caps "of negligible economic importance" [3]; ML alphas need the extremes of small illiquid coins [7] | Negative at our costs (~4.5-8% a round trip on pump.fun coins, research/COSTS.md) | An artefact of data and costs | **No** |
| 5 | Lottery / MAX (last week's biggest jump) | Opposite signs: high-MAX coins do better later [10], or lottery demand overprices them [11] | **Not established** | - | - | **No** |
| 6 | Exchange listings | +5.7% on the day, +9.2% over days -3 to +3, 327 listings [16]; positive, larger on Coinbase [17] | **Not for a late buyer:** most of the move is before listing day; flat or negative once trading starts; mean-reverts in 1-2 weeks (1,844 listings, 2023-26) [18] | Negative after the announcement | Narrower and faster-fading each yearly cohort [18] | **No** |
| 7 | ICOs and new-token launches | ICOs were heavily underpriced on day 1 [19] | **No for launchpads:** graduation odds below buy-and-hold breakeven [25]; AUROC 0.86 in sample, 0.46 on the holdout [26]; following early-buyer groups loses in 32 of 32 configurations, the same as random entry [28] | -4% to -11% a trade in [28]'s tests; +5.4% gross becomes -9.9% after fees, slippage and 1 s latency [28] | ICO pops shrank [19]; launch profits go to insiders: 1-day rug pulls made $240M [23]; coordinated accounts hold 36.5% of supply [29] | **No.** Only the mechanical BOOST window, which none of these papers studies |
| 8 | Airdrops | Recipients and farmers dump: up to 66% sold at once [20]; only 8 of 62 airdrops of 2024 up at 90 days, most of the drop within 15 days [21] | Consistent, but only shorting captures it | Short-only | - | **No** |
| 9 | Token unlocks | 90% of 16,000+ unlocks (40 tokens) push the price down, starting ~30 days before [22] | No tradability backtest published | Short-only | - | **No** |
| 10 | Pump-and-dump | Telegram pump targets are predictable: up to +60% in 2.5 months on a test sample [32] | **Not today:** on exchanges since closed (Cryptopia, Yobit), 0.37 BTC positions, and buying ahead of a manipulation. Detection in 25 s is an avoidance tool [33]. Insiders take the gains [34], [35] | Tiny capacity; legally and ethically out | That era moved on | **No** as a trade |
| 11 | DEX vs CEX lead-lag / CEX-DEX arbitrage | CEXs usually lead [41]; DEX prices deviate for small trades [37] | **Yes, but owned:** >25% of the top-5 Ethereum DEXs' volume, 11 searchers >80% [38]; 3 searchers take three quarters, tied to block builders [39]; on Solana, PropAMMs reprice continuously [40]. Ours: Jupiter within ~1 bp of Binance; the one pass failed replication | ~0 for a retail bot | Centralising | **No** |
| 12 | Funding / basis carry (long spot, short futures) | Carry above 10%/yr on average, up to 60%, driven by small investors' leverage and scarce arbitrage capital; high carry predicts crashes [45] | **Carry yes:** BTC perp arbitrage Sharpe 3.35 at a retail fee tier, 2020-24 [46]. **Funding extremes as a signal no:** ours -0.80% [-3.05, +1.46] after 2023 | The zero-cost BTC version made +49.6% in 2020 and +21.4% in 2024 (to March, annualised) [46] | Deviations -22 points a year, ~80% smaller after 2022 [46] | Needs a short perp: Kraken offers none to Canadians; on-chain perps are a legal/counterparty question. Compare with 5.6% USDC lending |
| 13 | Weekend / day-of-week | BTC Monday effect, 2013-17 [47] | **No:** their own trading simulation is no better than random [47]; no consistent seasonality in returns [48]; time-varying, not exploitable [49]; ours: 134 windows, NO | 0 | Comes and goes | **No** |
| 14 | Cross-exchange (cross-country) arbitrage | Gaps lasting weeks (the Korean premium) [42] | Real, but behind capital controls; "greatly decreased" from April 2018 [43] | ~0 for us | Fast: within ~a year of the 2017 boom | **No** |
| 15 | Stablecoin dislocations | Issuers keep arbitrage concentrated (Tether: ~6 redeeming arbitrageurs a month), so secondary prices wander [44] | **Ours:** USDC/USDT +1.42 bps a trade held out (A); thin Solana stablecoins ~+8 bps 5 min late (B) | ~US$1-9 a month at US$1,000 | Unknown | **Yes: F2 is registered** |
| 16 | Coinbase premium (slow US flow) | A practitioner indicator; no peer-reviewed out-of-sample test found | **Ours:** +0.44% a trade beyond holding, interval spans 0 | Small | - | **Yes: F1 is registered** (low prior) |
| 17 | Attention / social signals | Google searches predict 1-week BTC returns [2] | **Not for memecoins:** promotion is the promoters' exit; Twitter-following pump participants sell late and lose [36]; ours: socials NO | Negative | - | **No** |
| 18 | Passive liquidity provision (LP) | Fees beat arbitrage losses | **No** (research/LP_MARKET_MAKING_OCT26.md) | -0.15% to -0.42% a week | - | **No** |

## Each anomaly, with the evidence

**1. Time-series momentum.** The strongest early evidence is Liu and Tsyvinski [2] (VERIFIED, NBER version). On BTC
2011-2018, today's daily return predicts the next 1-6 days, and this week's return the next 1-4 weeks. A
top-quintile week was followed by +11.2% a week (Sharpe 0.45), a bottom-quintile week by +2.6%. The effect was
"somewhat smaller" from 2013, and held with cutoffs fixed on the first two years. Grobys and Sapkota [8] found no
significant momentum payoffs on 143 coins over 2014-2018. Han, Kang and Ryu [14] (REPORTED, via
research/EXTERNAL_STRATEGIES.md) find time-series momentum strong and cross-sectional momentum weak after costs.
Bitcoin's intraday momentum looks like pay for liquidity provision, not slow information [15] (REPORTED).
Practitioner work reports net Sharpe ratios above 1.5 for breakout trend models on the 20 most liquid coins,
2015-2025, from data free of survivorship bias [12]. That sample includes three bull runs, and the page states no
out-of-sample split. A 2026 preprint reports Sharpe 2.41 on 2022-24
for one elaborate design [13]: a single unreplicated paper. Our own held-out test on SOL/BTC/ETH (2024-26): +19.5% a
year beyond the rule's exposure [-11.0, +49.9], 95% of it from 5 weeks of crashes sat out. Every SOL rule lost money
May 2024 - Oct 2026. Reading: trend timing reliably cuts drawdowns, while its extra return is a bull-market story
that has weakened. It is not a reason for a new test.

**2. Cross-sectional momentum.** Liu, Tsyvinski and Wu [1] (VERIFIED) built the crypto three-factor model
(market, size, momentum) on 1,707 coins over 2014-2018, coins over US$1M only. Their momentum strategies earn
~2.7-3.3% a week long-short before costs. The effect is entirely in larger coins: 4.2% a week above median size,
0.6% and insignificant below. Fieberg, Liedtke and Zaremba [3] (REPORTED: abstract only, full text blocked) test
the anomalies against economic constraints. Momentum persists in larger coins. Trading costs cut its alphas by 26-53%,
and most of the alpha comes from the short leg. The abnormal returns cluster in bull markets and fade over time.
Their protocol for a tradable crypto anomaly: long positions, transaction costs, hard-to-trade coins included, and
weight on recent years. Ammann et al. [4] (VERIFIED abstract) rebuilt the sample with 3,904 coins including dead
ones (2014-21). They find no positive relation between returns and 1-week momentum. Dobrynskaya [9] (REPORTED) puts
the momentum peak at a 2-week horizon, with reversal from about 4 weeks.

**3. Short-term reversal.** Zaremba et al. [5] (VERIFIED abstract) use 3,600+ coins. Coins with low last-day returns
outperform those with high ones, and illiquidity drives it. The few largest coins show daily momentum instead.
Bianchi, Babiak and Dickerson [6] (VERIFIED, full working paper) read the reversal as the return to liquidity
provision, concentrated in low-volume, small, volatile pairs (2017-2022, USD pairs on several CEXs). Net of a
30/40 bp cost, the equal-weighted reversal keeps 1.68% a day (p = 0.001). That assumes limit orders always filled
at the closing price, which their own text says is not a trading recipe. Value-weighted, no strategy is significant
after costs, and the alphas "drastically decrease". On Solana a bot buying a dip on an AMM is the taker who pays this
premium. Our #342 (big coins bounce after a 12% drop) earned +2.1% a trade held out on exchange prices, and -0.04%
over 1,270 trades on the tokens the bot can swap.

**4. Size and illiquidity.** The size premium is the biggest number in crypto asset pricing: long the smallest
coins and short the largest made over 3% a week in 2014-18 [1]. It is also the least tradable. Survivorship bias
alone is 62% a year for equal-weighted crypto portfolios, and the size premium is about 50% too high in samples of
surviving coins [4]. Size and volume anomalies come from micro-caps of negligible economic importance [3]. Machine
learning alphas depend on the extreme returns of small, illiquid, volatile coins ([7], REPORTED), even though, unlike
[3], [7] reports that most survive costs and come from the long leg. Our bot does trade microcaps, but for a
mechanical reason (the buyback), not a size premium. A BOOST round trip costs ~4.5-8% (research/COSTS.md).

**5. Lottery / MAX.** In stocks, lottery-like stocks (a big recent one-day jump) underperform. In crypto the sign is
disputed. Li, Urquhart, Wang and Zhang [10] (VERIFIED abstract) find "MAX momentum": high-MAX coins do better
later. Grobys and Junttila [11] (REPORTED) find lottery-like demand. Nothing tradable.

**6. Exchange listings.** Ante [16] (REPORTED) studied 327 listings: +5.7% abnormal on the day, +9.2% over days
-3 to +3. Li, Luo, Wang and Wei [17] (VERIFIED, extended abstract) find positive short-term listing returns, larger
on the more regulated Coinbase. The best recent evidence is practitioner. The Tie [18] (VERIFIED, read in full)
looked at 1,844 listing events across major exchanges, Jan 2023 - Jun 2026, BTC-adjusted. Most of the move happens
before listing day. Once trading starts, prices typically go flat or negative and mean-revert within 1-2 weeks. Each
yearly cohort shows a smaller, faster-fading bump. The jump comes seconds after the exchange's post, and announcement
bots take it (research/BEYOND_MEMECOINS_OCT26.md).

**7. ICOs and new tokens.** ICOs were heavily underpriced on day 1 (2,390 ICOs) and the pop shrank over time ([19],
REPORTED). The modern equivalent is the launchpad, and the out-of-sample record there is uniformly negative:
- **Marino et al. [25]** (VERIFIED, full text): on pump.fun, "all conditional graduation-probability curves remain
  below the economic breakeven" of buy-and-hold.
- **Kamat [26]** (VERIFIED, abstracts of v1, v3 and v4): v1 (Jul 2026) reported a 0.198% graduation rate and a
  "8.9x Telegram lift" on 832,941 launches. By v3 an audit found the collector only saw ~6 minutes after each launch,
  so 0.198% is a lower bound. v4 (renamed) reports that a pre-registered model with in-sample AUROC 0.86 scores 0.46
  on the later holdout, no better than a coin flip.
- **Gafarov [28]** (VERIFIED, full text, Oct 29, 2026; 200,443 launches, 15.9M curve trades):
  - A follower entering at the first signal from an early-buyer group loses money out of sample in all 32
    configurations, -7.8% against -7.9% for random entry: "by the time a group is detectable its buying is already
    in the price."
  - A fixed momentum rule makes +5.4% a trade with no costs, +3.7% with a 2% fee floor, +0.6% with 1.5% slippage
    a side, and -9.9% with a 1-second delay. Every extra second costs about a point.
  - The paper also shows how the same data produce fake profits. Leaving the trader's own position out of the
    curve's reserves turned a loss (1 SOL down to 0.50) into a small profit. A label column sharing a name with a
    feature gave "+300% with a 100% win rate".
- **Who wins:** sniper bots and serial token creators. Cernera et al. [23] found 1-day rug pulls made $240M, and 60%
  of tokens live less than a day. On pump.fun in Q4 2024, under 2% of tokens reached a DEX at all [30]. MELT [29]
  finds 36.5% of a memecoin's supply held by coordinated accounts. Among memecoins that rose 100%+, 82.8% show
  artificial growth [24].

This matches our own #307, #256 and #313 verdicts. These papers study the curve and the early minutes, not a
buyback window, and nothing in them tests or contradicts BOOST.

**8-9. Airdrops and unlocks.** Messias, Yaish and Livshits [20] (VERIFIED abstract) studied nine major airdrops: up
to 66% of tokens sold quickly, often in the recipient's first transaction after claiming, mostly by "airdrop
farmers". Keyrock [21] (VERIFIED, practitioner) found only 8 of 62 airdrops of 2024 up at 90 days, most of the
move in the first two weeks. Keyrock [22] (VERIFIED, practitioner) found 90% of 16,000+ unlock events across 40
tokens push prices down, from ~30 days before. Team unlocks are the worst; ecosystem unlocks are the only positive
group. Neither has a costed, out-of-sample backtest, and both need shorting.

**10. Pump-and-dump.** Xu and Livshits [32] (VERIFIED, full text) predicted which coin a Telegram group would pump.
On their test sample they report up to +60% in 2.5 months. The positions were capped at ~0.37 BTC because the
markets were that thin, and the exchanges were Cryptopia and Yobit, both since closed. La Morgia et al. [33]
(VERIFIED abstract) detect a pump within 25 s at 94.5% F1, useful for staying out. Li, Shin and Wang [34] (VERIFIED
abstract, JFQA 2025) show price run-ups before the pump (insiders) and wealth moving from outsiders to insiders. In
two natural experiments, pumps reduced liquidity and lowered prices. Participation is explained by gambling
preferences and overconfidence. Ardia and Bluteau [36] (VERIFIED abstract): investors who follow Twitter promotion
sell late and lose the most. None of this is a strategy for us.

**11. DEX/CEX.** Centralized exchanges usually lead price discovery ([41], VERIFIED abstract). DEXs are worse for
small trades because of fixed fees, and their deviations persist ([37], VERIFIED abstract). The arbitrage itself is
an industrial business:
- non-atomic CEX-DEX arbitrage is over a quarter of the five largest Ethereum DEXs' volume, $132B, and 11 searchers
  do over 80% of it ([38], VERIFIED abstract);
- three searchers capture three quarters of CEX-DEX value, and profitability depends on integration with block
  builders ([39], VERIFIED abstract);
- on Solana, PropAMMs (market makers' own quoting programs) were over half of SOL/USDC volume by 2026 and reprice
  without waiting for a trade ([40], VERIFIED abstract).

Our recorder found Jupiter's SOL quote within ~1 bp of Binance, and the one lead-lag pass failed its registered
replication (-1.10 bps).

**12. Funding and basis.** Schmeling, Schrimpf and Todorov [45] (VERIFIED, BIS summary page) report BTC/ETH futures
carry averaging above 10% a year and reaching 60%. It is driven by small investors chasing leveraged upside and by
scarce arbitrage capital, and high carry predicts crashes. He, Manela, Ross and von Wachter [46] (VERIFIED, full
text) find perpetual-spot deviations of 60-90% a year (mean absolute) that "decline on average about 22 percentage
points a year". After 2022 the average deviation is almost 80% smaller. Their arbitrage still has a Sharpe of 3.35
for BTC at retail fee tiers, but its zero-cost annualised excess return fell from +49.6% (2020) to +21.4% (2024,
data to March 11). Funding extremes as a directional signal failed our held-out test (+2.92% beyond holding on
2020-23, -0.80% after).

**13. Calendar.** Caporale and Plastun [47] (REPORTED) found a Monday effect only for BTC (2013-17), and their
trading simulation was no better than random. Baur et al. [48] (REPORTED) found no consistent seasonality in BTC
returns, only in volume. Khuntia and Pattanayak [49] (REPORTED) found calendar effects that come and go and can't
be traded. Ours: 134 hour and weekday windows, the pick +0.46% [-0.11, +1.03] on held-out data.

**14-16. Arbitrage, stablecoins, Coinbase premium.** Makarov and Schoar [42] (REPORTED) documented weeks-long
cross-country gaps, held open by capital controls. Crépellière, Pelster and Zeisberger [43] (REPORTED) find them
greatly decreased from April 2018, with informed trading correlated with the decline. For stablecoins, Ma, Zeng and
Zhang [44] (VERIFIED abstract, 2023 draft) show issuers deliberately authorize only a few arbitrageurs, trading
price stability for lower run risk. That is a published mechanism for why thin stablecoins wander from $1 and
come back slowly: the bet F2 makes. For the Coinbase premium (F1) we found no peer-reviewed out-of-sample study,
only practitioner commentary that ETF settlement through Coinbase confounds it. F1's prior should stay low.

## How fast do mechanical edges decay once discovered?

BOOST is a **predictable programmatic buyer**: a known size (17.58 SOL), at a known time (the first ~5-6 minutes
after graduation), on every eligible coin, publicly described since July 2026 ([31]: KuCoin already wrote that bots
"buy near the end of the bonding curve and sell into the guaranteed buying"). The closest literature is about
known flows, not about statistical anomalies:

| The edge (who is predictable) | Before | After | How long | What did it | Source |
|---|---|---|---|---|---|
| S&P 500 inclusion (index funds must buy) | +7.6% abnormal (1990s); deletions large and negative (-16.1% in the early 2000s for firms dropped out of the index family) | +0.8% (2010s); deletions -0.6% (2010-20) | ~2 decades | Desks lined up to sell to the indexers; inclusions anticipated earlier; S&P changed its own rules (migrations) to cut the impact. All this while index money kept growing | [55] VERIFIED |
| Oil ETF roll (USO trades on known dates) | - | The ETF pays only ~25 bp a round trip. Spreads are narrower, the book deeper, and more accounts provide liquidity on roll days; no predatory trading found | by 2008-09 | Competing liquidity providers ("sunshine trading") | [56] VERIFIED |
| Goldman roll (commodity-index futures rolls) | Large front-running profits, 2000s | Profits fall as arbitrage capital grows and rise with index size; a 2004-10 study finds no abnormal profit after costs | years | Arbitrage capital | [58] REPORTED |
| Treasury auctions (dealers must absorb supply) | Prices dip before auctions and recover after: 9-18 bp of issue | Persisted although every auction is announced | (counterexample) | Scarce risk-bearing capacity: a fully known flow can stay profitable when holding it is risky and capital is slow | [57] VERIFIED |
| 97 published US stock anomalies | In-sample | -26% out of sample, -58% after publication. Bigger in-sample edges and liquid, low-risk stocks decay more. Strategies become more correlated with other known ones after publication | years | Data mining plus traders reading the papers | [50] VERIFIED |
| 72 published strategies | In-sample Sharpe | Out of sample ~50% of in-sample; each later publication year decays ~5 points more | - | Overfitting first, arbitrage second | [51] VERIFIED abstract |
| Anomalies vs liquidity | - | Roughly halved after US decimalisation | years | Arbitrage capital and cheaper trading | [54] REPORTED |
| Crypto cross-exchange arbitrage | Weeks-long gaps, 2017-18 | Greatly smaller from April 2018 | ~1 year | Informed traders | [42], [43] REPORTED |
| Crypto perpetual-spot gap | 60-90%/yr mean absolute deviation | -22 points a year; ~80% smaller after 2022; zero-cost BTC arbitrage +49.6% (2020) to +21.4% (2024 to March, annualised) | 2-3 years | More arbitrage capital (and the big arbitrage funds, Alameda and 3AC, leaving it, then failing) | [46] VERIFIED |
| Crypto anomalies (momentum, size, volume) | - | Mostly in bull markets, fading over time | years | - | [3] REPORTED |
| Exchange-listing pop | Double digits in 2019-era studies | Narrower and faster-fading each cohort, 2023 to 2026; most of the move before listing day | about yearly steps | Anticipation; announcement bots | [18] VERIFIED |
| GBTC premium (buy at value, sell after a 6-month lock) | ~+40% premium (late 2020) | Under 5% within a month; a discount by March 2021 | weeks | A substitute (Canadian bitcoin ETFs); the lock-up made it a one-way bet | [63] REPORTED |
| Priority races (MEV, front-running) | - | Competing bots bid fees up, so profits pass to block producers. On Solana the largest sandwich program paid ~35% of its profit in Jito tips (Dec 2024 - Jan 2025) | months | Ordering competition | [61], [62] VERIFIED |
| Airdrop farming (a public reward rule) | - | Farmers optimise for the rule and sell at once (up to 66%) | each airdrop | Anyone can farm a public rule | [20] VERIFIED abstract |
| Theory: many traders with the same signal | One informed trader: price adjusts slowly (Kyle) | Several competing on the same signal reveal it almost at once | immediate | Competition | [60] REPORTED |

What it says about BOOST, in order of importance:

1. **The platform can end it at any time, and that is the likeliest end.** S&P cut its own index effect by changing
   its rules [55]. Exchanges changed their pump-and-dump policies [34]. Pump.fun has changed its mechanics before
   (Mayhem mode; the Oct 17 app fee). The buyback monitor (research/BOOST_MONITOR_OCT26.md) is the right first alarm:
   about an hour from a change to the message. A rule change ends an edge in a day; competition takes months.
2. **Competition shrinks the price jump, not the buyback.** The 17.58 SOL is fixed, so the money available to
   everyone who sells into it is bounded by how far it lifts the price. Each extra seller lined up at graduation, and
   each extra buyer on the climb, takes a share or raises the entry price. That is the index and oil-roll story
   ([55], [56]): the flow can grow while the jump disappears. Trading ahead of a known forced trader pays most in
   illiquid markets [59], and a pump.fun coin at graduation is about as illiquid as markets get. That is why BOOST
   paid at all, and also why every new bot that notices it is drawn in.
3. **More of the move happens before the event.** For index changes, more of the return came before announcement,
   and trading concentrated on the event day: the effective date's share of the volume in the month either side rose
   from 15% (1990s) to almost 30% (2010s) [55]. For BOOST, that would mean a busier, faster, pricier climb from 85%
   to graduation, and more trading packed into the buyback window.
4. **When ordering decides who wins, the profit leaks to validators.** Priority fees and Jito tips rise first
   ([61], [62]).
5. **What can keep a residual edge alive is risk others won't carry** ([57], [45]). For BOOST that is the roughly one
   rule buy in ten that never graduates (most crash 70-94%), the jackpot-driven variance (research/TAILS_OCT26.md), and
   the operational burden (Cloudflare blocks, RPC limits). Small capacity per coin keeps big funds out. It does not
   keep out the many small bots, which are the real competition (#180, #255: ~2 copycats a coin as of early Oct).
6. **Speed.** Crypto edges that were public decayed in months to ~3 years ([43], [46], [18], [63]). Equity anomalies
   took decades ([50], [55]). BOOST is about four months old and openly written up. Our weekly data showed no decay
   through early October and only mild crowding (#214: climb buyers 9 to 11-14, buys 0.9 to 0.6 SOL, July to Oct).
   Plan on the edge per buy shrinking in steps, and on a possible abrupt end.
7. **Plan on about half even with no competitors.** Out-of-sample shrinkage alone is a quarter to a half ([50],
   [51], [53]), and many published edges never replicate at all once the smallest assets are handled properly
   [52]. The project's "plan on ~+3% a buy, not F's +4.6%" already does this.

## Signs of decay to watch for BOOST (blinding-safe)

The blinding allows mechanism data (amounts, counts, timings, layouts), not prices or returns of coins triggered or
graduated on or after Oct 17. So every early warning below uses counts, amounts and timings only:

| # | Sign | What decay looks like | The literature's analogue | Where it would come from |
|---|---|---|---|---|
| D1 | Buyers on the climb from 85% to graduation, per coin (distinct wallets, and SOL bought) | Up | Pre-positioning before the event [55] | crowd_buyers/farm_share at the buy (#180); the graduate's own curve trades |
| D2 | Time from first touching 85% to graduation | Down (the climb fills faster) | More of the move before the event [55] | Curve trades (timings) |
| D3 | Holders at graduation, and the share that are known BOOST farmers | Up | More sellers lined up for the predictable buyer [56] | Token accounts at the migration slot; farm_share |
| D4 | When the holders at graduation first sell (seconds after graduation), and how many distinct sellers act in 0-300 s | Earlier and more | Front-running the end of the buyer's window (a war of attrition) | Pool trades (timings and counts only) |
| D5 | Priority fees and Jito tips on buys at 85-100% and on sells in the first seconds after graduation | Up | Priority races pass the profit to validators [61], [62] | Transaction meta (fees are amounts) |
| D6 | Eligible graduations a day; the share from repeat creators or bundled launches | Up | Farmers manufacture the subsidised event [20] | The graduates table (counts), creator ids |
| D7 | The buyback itself: vault 17.584505 SOL, the agent's cadence (8-60 s), end ~340 s, boost_enabled, 5000 bps | Any change | The platform changes the rule [55] | Already monitored (BOOST_MONITOR_OCT26.md) |
| D8 | Our own slippage at the same size (the cost audit, #341) | Up | Competition for the same fills | research/cost_audit.py once frozen |

What not to do:
- Don't call decay from a run of losing paper days. The edge rides on ~1 buy in 13, and droughts of ~3 days are
  normal at F's own level (research/TAILS_OCT26.md). The Nov 6 losing run also coincides with a different trigger
  population (the on-chain scan; ideas.md section 2). The price verdict stays with the registered tests and the
  certification, whose "last 14 days' mean > 0" rule is already a decay guard.
- Don't compute anything price-like from post-Oct-17 graduates (price at 300 s against the graduation price, the
  share of 2x coins, the SOL sold divided by the buyback's SOL) until the tests read.
  - It is tempting, because it is the most direct decay measure. But it is an outcome under the blinding.
  - The same numbers on pre-Oct-17 data (F and the summer history) are allowed and are the baseline.

## Worth a pre-registered forward test?

**From the anomaly literature: nothing new.** Every candidate fails at least one of the filters:
- shorting needed: cross-sectional momentum, unlocks, airdrops, post-listing drift, carry;
- untradeable coins: size, illiquidity, reversal;
- races owned by professionals: lead-lag, listings, pump-and-dump;
- decayed or never real: calendar effects, funding extremes, lottery;
- already tested by us: trend, seasonality, funding, lead-lag, LP, the 12% bounce.

**Keep F1 and F2 unchanged** (research/BEYOND_MEMECOINS_OCT26.md). F2 has a published mechanism (concentrated
stablecoin arbitrage [44]). F1 has only practitioner support. Its registered power (~a quarter for an effect as big
as TEST's) and its 2027 futility look already reflect that.

**Register one monitor, not an anomaly test: D, the BOOST crowding watch.** D1-D6 and D8 above, computed weekly from
mechanism data. The baseline is Oct 2-16 (F's window, already read) and the summer history. Alarm thresholds fixed
before the first read, for example:
- D1 or D3 weekly median at or above 1.5x the baseline;
- D4's median first-sell time 60 s or more earlier than the baseline;
- D5's median fee plus tip at or above 3x the baseline;

each two weeks running. An alarm is a written note to the owner, nothing more: no setting changes, no trading. A
decision needs the price data the registered tests read. Effort: a research script reading the chain for the
graduates the buyback monitor already samples (S-M; RPC load to check against research/RPC_BUDGET_OCT26.md). It is
the owner's call (propose, then build on a yes). Log the thresholds in EXPOSURE_LOG's Amendments table when frozen.

**Not a forward test, and only if the owner ever has a legal way to hold a short perpetual:** a one-off historical
check of delta-neutral funding carry (long JitoSOL, short SOL-PERP) against 5.6% USDC lending. The literature says
the premium is real, but the perp-spot gap it harvests shrinks ~22 points a year [46], and it carries crash and
counterparty risk ([45]; Alameda and 3AC). It would be an idle-money question, not a bot edge.

## Corrections to our earlier docs (found while reading)

- research/EXTERNAL_STRATEGIES.md cites arXiv 2607.02823 for "a Telegram link lifts graduation ~9x (1.5% vs 0.17%)
  on 832,941 launches". The author has since revised it. v3 found the data collector only saw ~6 minutes after
  each launch, so the 0.198% rate is a lower bound and the lift a "fast-regime" figure. v4 is retitled ("Auditing
  Collector-Generated Graduation Labels ... Temporal Non-Generalization") and reports that its model does not
  generalise to a later holdout (AUROC 0.46) [26]. The ~9x claim should be read as unreliable.
- arXiv 2607.02795 (the same author's "1,012 persistent wallet rings"), covered in the news, has withdrawn all its
  numerical results (Oct 2026: its buyer records included sells and missed many buys) [27].

## Sources

VERIFIED = I read the primary source's text (full text, or its abstract where marked). REPORTED = from a search
index, a summary, news or a citing paper; the primary text was not read (often paywalled or blocked to this
session). Links as found on Nov 6, 2026; not every REPORTED link was opened.

Crypto asset pricing
1. Liu, Tsyvinski, Wu. "Common Risk Factors in Cryptocurrency." Journal of Finance 77(2), 2022 (NBER WP 25882, 2019).
   https://www.nber.org/papers/w25882. VERIFIED (NBER working paper, full text).
2. Liu, Tsyvinski. "Risks and Returns of Cryptocurrency." Review of Financial Studies 34(6), 2021 (NBER WP 24877).
   https://www.nber.org/papers/w24877. VERIFIED (working paper, full text).
3. Fieberg, Liedtke, Zaremba. "Cryptocurrency anomalies and economic constraints." International Review of Financial
   Analysis 94, 2024, 103218. https://open.icm.edu.pl/handle/123456789/25544. REPORTED (abstract via search index).
4. Ammann, Burdorf, Liebi, Stöckl. "Survivorship and Delisting Bias in Cryptocurrency Markets." Working paper, 2022.
   https://diffform.netlify.app/publication/2022_liebi_survivorship. VERIFIED (abstract).
5. Zaremba, Bilgin, Long, Mercik, Szczygielski. "Up or down? Short-term reversal, momentum, and liquidity effects in
   cryptocurrency markets." IRFA 78, 2021. https://ideas.repec.org/a/eee/finana/v78y2021ics1057521921002349.html.
   VERIFIED (abstract).
6. Bianchi, Babiak, Dickerson. "Trading volume and liquidity provision in cryptocurrency markets." Journal of Banking
   and Finance 142, 2022 (Sveriges Riksbank WP 413). https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf.
   VERIFIED (working paper, full text).
7. Cakici, Shahzad, Będowska-Sójka, Zaremba. "Machine learning and the cross-section of cryptocurrency returns."
   IRFA 94, 2024. https://open.icm.edu.pl/handle/123456789/25543. REPORTED.
8. Grobys, Sapkota. "Cryptocurrencies and momentum." Economics Letters 180, 2019.
   https://osuva.uwasa.fi/handle/11111/2278. REPORTED.
9. Dobrynskaya. "Cryptocurrency Momentum and Reversal." Journal of Alternative Investments 26, 2023.
   https://econbiz.de/Record/cryptocurrency-momentum-and-reversal-dobrynskaya-victoria/10014265388. REPORTED.
10. Li, Urquhart, Wang, Zhang. "MAX momentum in cryptocurrency markets." IRFA 77, 2021.
    https://research.birmingham.ac.uk/en/publications/max-momentum-in-cryptocurrency-markets/. VERIFIED (abstract).
11. Grobys, Junttila. "Speculation and lottery-like demand in cryptocurrency markets." Journal of International
    Financial Markets, Institutions and Money, 2021. https://osuva.uwasa.fi/handle/11111/1871. REPORTED.
12. Zarattini, Pagani, Barbon. "Catching Crypto Trends: A Tactical Approach for Bitcoin and Altcoins." Swiss Finance
    Institute RP 25-80, 2025. https://abarbon.com/papers/catching-crypto-trends. VERIFIED (abstract).
13. Bui, Nguyen. "Systematic Trend-Following with Adaptive Portfolio Construction." arXiv 2602.11708, 2026.
    https://arxiv.org/abs/2602.11708. VERIFIED (abstract).
14. Han, Kang, Ryu. "Time-Series and Cross-Sectional Momentum in the Cryptocurrency Market." Working paper.
    https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf.
    REPORTED (refused this session; summarised in research/EXTERNAL_STRATEGIES.md).
15. Shen, Urquhart, Wang. "Bitcoin intraday time series momentum." Financial Review, 2022.
    https://centaur.reading.ac.uk/100181. REPORTED.

Listings, launches, airdrops, unlocks
16. Ante. "Market Reaction to Exchange Listings of Cryptocurrencies." Blockchain Research Lab WP, 2019.
    https://www.blockchainresearchlab.org/portfolio/market-reaction-to-exchange-listings-of-cryptocurrencies/. REPORTED.
17. Li, Luo, Wang, Wei. "Cryptocurrency Exchange Listings." AFT 2025 (LIPIcs vol. 354).
    https://drops.dagstuhl.de/storage/00lipics/lipics-vol354-aft2025/html/LIPIcs.AFT.2025.11/LIPIcs.AFT.2025.11.html.
    VERIFIED (extended abstract).
18. Moss (The Tie). "What Does an Exchange Listing Actually Deliver in 2026?" Jul 13, 2026.
    https://www.thetie.io/insights/what-does-an-exchange-listing-actually-deliver-in-2026. VERIFIED (practitioner).
19. Benedetti, Kostovetsky. "Digital Tulips? Returns to investors in initial coin offerings." Journal of Corporate
    Finance 66, 2021. https://papers.ssrn.com/abstract=3182169. REPORTED.
20. Messias, Yaish, Livshits. "Airdrops: Giving Money Away Is Harder Than It Seems." arXiv 2312.02752, 2023.
    https://arxiv.org/abs/2312.02752. VERIFIED (abstract).
21. Keyrock. "Airdrops in the Barren Desert: Surveying the traits behind 2024's 11% success rate." 2024.
    https://keyrock.com/airdrops-in-the-barren-desert/. VERIFIED (practitioner).
22. Keyrock. "From Locked to Liquidity: What 16,000+ Token Unlocks Teach Us." ~Dec 2024.
    https://keyrock.com/from-locked-to-liquidity-what-16000-token-unlocks-teach-us/. VERIFIED (practitioner).
23. Cernera, La Morgia, Mei, Sassi. "Token Spammers, Rug Pulls, and Sniper Bots: An Analysis of the Ecosystem of
    Tokens in Ethereum and in the Binance Smart Chain (BNB)." USENIX Security 2023. https://arxiv.org/abs/2206.08202.
    VERIFIED (abstract).
24. Mongardini, Mei. "A Midsummer Meme's Dream: Investigating Market Manipulations in the Meme Coin Ecosystem."
    arXiv 2507.01963, 2025. https://arxiv.org/abs/2507.01963. VERIFIED (abstract).
25. Marino, Naviglio, Tarantelli, Lillo. "Predicting the success of new crypto-tokens: the Pump.fun case." arXiv
    2602.14860, 2026. https://arxiv.org/abs/2602.14860. VERIFIED (full text).
26. Kamat. "Auditing Collector-Generated Graduation Labels on Pump.fun: Measurement Error and Temporal
    Non-Generalization." arXiv 2607.02823 v4, 2026 (v1-v3: "Pump.fun Graduation Regime Windows: Survival Analysis of
    832,941 Token Launches and the Social-Presence Effect"). https://arxiv.org/abs/2607.02823. VERIFIED (abstracts of
    v1, v3, v4).
27. Kamat. "Coordinated Sniper Cohorts on Pump.fun ..." arXiv 2607.02795 v4 (numerical results withdrawn, Oct 2026).
    https://arxiv.org/abs/2607.02795. VERIFIED (abstract).
28. Gafarov. "Early-Buyer Groups and Fast-Wallet Teams on a Bonding-Curve Launchpad: A Prospective Measurement Study
    of pump.fun on Solana." arXiv 2610.39458, Oct 29, 2026. https://arxiv.org/abs/2610.39458. VERIFIED (full text).
29. Hu, Tekin, Xu, Liu. "MELT: A Behavioral Trace Dataset for High-Risk Memecoin Launch Detection." arXiv
    2602.13480, 2026. https://arxiv.org/abs/2602.13480. VERIFIED (abstract).
30. Mancino. "The Memecoin Phenomenon: An In-Depth Study of Solana's Blockchain Trends." arXiv 2512.11850, 2025.
    https://arxiv.org/abs/2512.11850. VERIFIED (abstract). (Background: under 2% of Q4 2024 pump.fun tokens reached a
    DEX.)
31. KuCoin. "Pump.fun BOOST Mode Explained." Jul 22, 2026. https://www.kucoin.com/blog/pump-fun-boost-mode-explained.
    VERIFIED (practitioner).

Pump-and-dump
32. Xu, Livshits. "The Anatomy of a Cryptocurrency Pump-and-Dump Scheme." USENIX Security 2019.
    https://arxiv.org/abs/1811.10109. VERIFIED (full text).
33. La Morgia, Mei, Sassi, Stefa. "The Doge of Wall Street: Analysis and Detection of Pump and Dump Cryptocurrency
    Manipulations." arXiv 2105.00733 (ACM TOIT, 2023). https://arxiv.org/abs/2105.00733. VERIFIED (abstract).
34. Li, Shin, Wang. "Cryptocurrency Pump-and-Dump Schemes." Journal of Financial and Quantitative Analysis 60(8),
    2025. https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/cryptocurrency-pumpanddump-schemes/97149DCD519BAF838F269F98DC76D682.
    VERIFIED (abstract).
35. Dhawan, Putniņš. "A New Wolf in Town? Pump-and-Dump Manipulation in Cryptocurrency Markets." Review of Finance
    27(3), 2023. https://econpapers.repec.org/RePEc:oup:revfin:v:27:y:2023:i:3:p:935-975. REPORTED.
36. Ardia, Bluteau. "The Role of Twitter in Cryptocurrency Pump-and-Dumps." arXiv 2306.02148, 2023.
    https://arxiv.org/abs/2306.02148. VERIFIED (abstract).

Market structure, arbitrage, carry, calendar
37. Barbon, Ranaldo. "On The Quality Of Cryptocurrency Markets: Centralized Versus Decentralized Exchanges." arXiv
    2112.07386. https://arxiv.org/abs/2112.07386. VERIFIED (abstract).
38. Heimbach, Pahari, Schertenleib. "Non-Atomic Arbitrage in Decentralized Finance." arXiv 2401.01622 (IEEE S&P
    2024). https://arxiv.org/abs/2401.01622. VERIFIED (abstract).
39. Wu, Sui, Thiery, Pai. "Measuring CEX-DEX Extracted Value and Searcher Profitability: The Darkest of the MEV Dark
    Forest." arXiv 2507.13023, 2025. https://arxiv.org/abs/2507.13023. VERIFIED (abstract).
40. Solmaz, Heimbach, Milionis. "Active Liquidity On Chain: Evidence from PropAMMs Across Chains." arXiv 2609.38056,
    2026. https://arxiv.org/abs/2609.38056. VERIFIED (abstract).
41. Plazuelo Pascual, Tardon Rubio, Toro Cebada, Hernando Veciana. "Price Discovery in Cryptocurrency Markets." arXiv
    2506.08718, 2025. https://arxiv.org/abs/2506.08718. VERIFIED (abstract).
42. Makarov, Schoar. "Trading and arbitrage in cryptocurrency markets." Journal of Financial Economics 135(2), 2020.
    https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:2:p:293-319. REPORTED.
43. Crépellière, Pelster, Zeisberger. "Arbitrage in the Market for Cryptocurrencies." Journal of Financial Markets 64,
    2023. https://ris.uni-paderborn.de/record/34449. REPORTED.
44. Ma, Zeng, Zhang. "Stablecoin Runs and the Centralization of Arbitrage." NBER WP 33882, 2025 (2023 draft read).
    https://www.nber.org/papers/w33882. VERIFIED (abstract of the 2023 draft; the "6 redeeming agents" figure is
    REPORTED).
45. Schmeling, Schrimpf, Todorov. "Crypto carry." BIS Working Paper 1087, 2023. https://www.bis.org/publ/work1087.htm.
    VERIFIED (abstract and summary page).
46. He, Manela, Ross, von Wachter. "Fundamentals of Perpetual Futures." arXiv 2212.06888 (v7).
    https://arxiv.org/abs/2212.06888. VERIFIED (full text).
47. Caporale, Plastun. "The day of the week effect in the cryptocurrency market." Finance Research Letters, 2019
    (CESifo WP 6716). https://cesifo.org/en/publications/2017/working-paper/day-week-effect-crypto-currency-market.
    REPORTED.
48. Baur, Cahill, Godfrey, Liu. "Bitcoin time-of-day, day-of-week and month-of-year effects in returns and trading
    volume." Finance Research Letters, 2019. REPORTED (via a citing summary).
49. Khuntia, Pattanayak. "Adaptive calendar effects and volume of extra returns in the cryptocurrency market."
    International Journal of Emerging Markets, 2021. https://emerald.com/insight/content/doi/10.1108/IJOEM-06-2020-0682.
    REPORTED.

Decay, replication and predictable flows
50. McLean, Pontiff. "Does Academic Research Destroy Stock Return Predictability?" Journal of Finance 71(1), 2016.
    https://Www.Gwern.net/doc/economics/2016-mclean.pdf. VERIFIED (full text).
51. Falck, Rej, Thesmar. "When do systematic strategies decay?" Quantitative Finance 22(11), 2022 (arXiv 2105.01380,
    "Why and how systematic strategies decay"). https://arxiv.org/abs/2105.01380. VERIFIED (abstract).
52. Hou, Xue, Zhang. "Replicating Anomalies." Review of Financial Studies 33(5), 2020.
    https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2019-2133..html. REPORTED (65% of 452 anomalies fail |t| > 1.96
    once microcaps are controlled).
53. Jensen, Kelly, Pedersen. "Is There a Replication Crisis in Finance?" Journal of Finance 78(5), 2023.
    https://research-api.cbs.dk/ws/portalfiles/portal/95651880/theis_ingerslev_jensen_et_al_is_there_a_replication_crisis_in_finance_publishersversion.pdf.
    VERIFIED (full text). (A counterweight: most factors replicate. Post-publication attenuation is largely the
    shrinkage a Bayesian expects, a little stronger in the data.)
54. Chordia, Subrahmanyam, Tong. "Have capital market anomalies attenuated in the recent era of high liquidity and
    trading activity?" Journal of Accounting and Economics 58(1), 2014.
    https://econpapers.repec.org/RePEc:eee:jaecon:v:58:y:2014:i:1:p:41-58. REPORTED.
55. Greenwood, Sammon. "The Disappearing Index Effect." Journal of Finance 80(2), 2025 (NBER WP 30748).
    https://www.nber.org/papers/w30748. VERIFIED (working paper, full text).
56. Bessembinder, Carrion, Tuttle, Venkataraman. "Liquidity, resiliency and market quality around predictable trades:
    Theory and evidence." Journal of Financial Economics 121(1), 2016 (CFTC working paper "Predatory or Sunshine
    Trading?"). https://www.cftc.gov/idc/groups/public/@economicanalysis/documents/file/oce_predatorysunshine0314.pdf.
    VERIFIED (working paper abstract).
57. Lou, Yan, Zhang. "Anticipated and Repeated Shocks in Liquid Markets." Review of Financial Studies 26, 2013 (FMG
    DP 684). https://www.fmg.ac.uk/sites/default/files/publications/DP684.pdf. VERIFIED (working paper abstract).
58. Mou. "Limits to Arbitrage and Commodity Index Investment: Front-Running the Goldman Roll." Working paper, 2010.
    https://papers.ssrn.com/abstract=1716841. REPORTED (also the Dubois-Maréchal counter-finding, via a summary).
59. Brunnermeier, Pedersen. "Predatory Trading." Journal of Finance 60(4), 2005.
    https://econpapers.repec.org/RePEc:bla:jfinan:v:60:y:2005:i:4:p:1825-1863. REPORTED. (Background: predation pays
    when markets are illiquid; it applies to forced sellers, the mirror image of a forced buyer.)
60. Holden, Subrahmanyam. "Long-Lived Private Information and Imperfect Competition." Journal of Finance 47(1), 1992.
    https://econpapers.repec.org/RePEc:bla:jfinan:v:47:y:1992:i:1:p:247-70. REPORTED.
61. Daian, Goldfeder, Kell, Li, Zhao, Bentov, Breidenbach, Juels. "Flash Boys 2.0: Frontrunning, Transaction
    Reordering, and Consensus Instability in Decentralized Exchanges." IEEE S&P 2020.
    https://arxiv.org/abs/1904.05234. VERIFIED (abstract).
62. Helius. "Solana MEV Report: Trends, Insights, and Challenges." Early 2025 (data to Jan 5, 2025).
    https://www.helius.dev/blog/solana-mev-report. VERIFIED (practitioner; tips 22,760 SOL against 65,880 SOL of
    profit for the largest sandwich program; 16 of the top 20 sandwiched tokens were pump.fun tokens).
63. GBTC premium: The Block, "GBTC's premium has fallen below 5% from about 40% a month ago" (early 2021),
    https://www.theblockcrypto.com/post/92074/theblockcrypto.com, and a ChainCatcher retrospective,
    https://www.chaincatcher.com/en/article/2075836. REPORTED (news).

Our own held-out studies used above (VERIFIED in earlier rounds): research/BEYOND_MEMECOINS_OCT26.md (trend,
seasonality, funding, lead-lag, stablecoins, Coinbase premium), research/LP_MARKET_MAKING_OCT26.md,
research/STATUS.md (#342, the 12% bounce), research/EXTERNAL_STRATEGIES.md (SOL trend rules), Ideas.txt #180, #214,
#255 (BOOST crowding), research/TAILS_OCT26.md.

## Method and blinding

A literature review only. No code changed, nothing run against the journal, no export or journal opened: the
only project data referred to is what earlier docs already report, from F (research/shadow_oct16.csv, already read)
and earlier history. No outcome data on coins triggered or graduated on or after 2026-10-17 was seen, so there is
nothing for EXPOSURE_LOG. The papers were fetched from arXiv, NBER, BIS, CFTC, FMG, CBS and the authors' or
publishers' pages. SSRN, ScienceDirect and several university repositories refused this session, which is why
some entries are REPORTED.
