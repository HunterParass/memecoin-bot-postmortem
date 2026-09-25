# Who makes money trading memecoins, and how our bot compares (Sept 2026)

We can't make money per trade on fresh pump.fun graduations: on 2,408 real, unbiased graduations
every entry rule averages **−1% a trade before costs** and about **−7% after** them
([REAL_DATA_RESULTS.md](REAL_DATA_RESULTS.md)). So who *does* make money, and what do they have
that we don't?

## Short version

The money in memecoins goes to four kinds of players, and three of them win by being on the other
side of people like us:

1. **Insiders and "coin factories"** launch the tokens, pre-fund their own sniper wallets, buy in the
   same block as the launch and dump within a minute. 87% of those snipes are profitable.
2. **The fastest bots**: same-block snipers with validator-level data feeds, and sandwich (MEV) bots
   that front-run slow buyers. One sandwich bot took about $30M in two months.
3. **The house**: pump.fun (~$25–32M in fees a month), token creators (0.95% of every trade on a
   small PumpSwap coin), and the trading apps (Axiom ~$27M in fees in 30 days).
4. **A small number of skilled wallets.** Copying them loses part of their edge to delay, and
   manipulators build fake "smart money" wallets to bait copiers.

Our bot is a slow (2–5 s), public-data, $100, home-PC bot. It has none of the first three edges,
and it pays the fees that the third group collects: about **6% a round trip** at 0.07 SOL on a
fresh graduate. On price and volume alone it is, structurally, the exit liquidity.

## Who profits, and how

| Who | Their edge | Evidence | Can we copy it? |
|---|---|---|---|
| Deployer-funded snipers (insiders) | The launcher funds sniper wallets before launch; they buy in the launch block and sell into the first buyers | 15,000+ SOL realized in a month across 15,000+ launches; 87% of snipes profitable; 55%+ fully exited in under a minute ([Pine Analytics](https://pineanalytics.substack.com/p/exit-liquidity-machines)) | No. It *is* the scheme that dumps on everyone else |
| "Meme coin factories" | Launch at scale, hide ownership across wallets, wash-trade to fake demand, clone other coins, coordinated dumps | Top 1% of creator clusters launch 58.6% of all coins; wash trades ~17% of transactions; copycats >10% of coins and graduate 0.86% of the time vs 9.2% for originals ([arXiv 2609.10246](https://arxiv.org/html/2609.10246v1)) | No (manipulation). But their fingerprints are detectable (below) |
| Sandwich / MEV bots | See a buy before it lands, buy first, sell right after | "arsc" ~$30M in two months, ~$300k a day; $370–500M over 16 months ([Cointelegraph](https://cointelegraph.com/news/solana-mev-sandwich-bot-profits-30-million-from-users)) | No. Predatory and needs validator-level infrastructure. Our tight slippage limits are the defence |
| The house | Fees on every trade, win or lose | pump.fun $31.8M (Jan 2026) and $25M (Feb 2026) in fees ([Crowdfund Insider](https://www.crowdfundinsider.com/2026/05/277755-solana-based-meme-coins-trading-platform-pump-fun-makes-recovery-research/)); creators get 0.95% of each trade under $300k market cap ([Bitget](https://www.bitget.com/news/detail/12560604946709)); Axiom ~$27.2M in fees in 30 days ([Axiompedia](https://axiompedia.com/compare)) | Not a trading strategy. These fees are *our* costs |
| Fast independent snipers | Yellowstone gRPC feeds ~400 ms ahead of confirmation, co-located RPC, pre-signed transactions; "slot 0 vs slot 2 is 20–60% of the upside" ([RPC Fast](https://rpcfast.com/blog/top-solana-sniper-bot)) | Speed is the product; profits "never guaranteed" and they are the first exit liquidity for the insiders above | No. A home PC is 2–5 s behind, ~10x too slow |
| Skilled / KOL wallets | Picking and timing | Selected KOL wallets made ~$500k across 1,000 migrated coins; wallet picker 70% precision ([Luo et al. 2026](https://arxiv.org/html/2601.08641v1)) | Partly. Copiers buy later on the curve (the "imitation penalty"), wallet skill doesn't last, and bots fake good wallets to bait copiers. We have copy-trade (follow and fade), off until a wallet list is validated |

**About "73% of pump.fun traders are profitable" (April 2026):** that counts *realized* profit only,
so everyone still holding a coin that went to zero is left out; bots and wash traders are not
filtered; and 65% of the "profitable" wallets made under $500
([CoinGecko](https://www.coingecko.com/research/publications/pump-fun-traders-are-making-a-comeback)).
It says little about whether a new buyer makes money.

## Our bot vs. the winners

| | The winners | Our bot |
|---|---|---|
| Information | Insiders know the launch and the supply split; MEV bots see pending trades | Public APIs, seconds behind |
| Speed | Same block (under 0.4 s) | 2–5 s to sell, a few seconds to buy |
| Costs | They *collect* the fees | Pay ~6% a round trip: creator fee 0.95% x2, pool and protocol ~0.25% x2, Jupiter 0.5% x2 (coins under a day old), network fees ~1.5% at 0.07 SOL, slippage ~1% |
| Scale | Thousands of launches, many wallets | $100, one wallet, 0.07 SOL trades |
| Safety | They build the traps | Detects many traps: mint and freeze authority, holder concentration, wallets funded by one source (#61), creator history, RugCheck, organic score, ML |

## What this means for us

1. **Better chart rules won't close the gap.** Before costs, post-graduation entries average about
   −1% a trade; the fees then take ~6% more. No timing, filter or exit tested so far changes that.
2. **Our only possible edge on fresh coins is dodging traps better than the average buyer.** That is
   the safety stack, which the candle replay can't test. The paper-trading run measures it.
3. **Cheaper markets were the realistic opening, and they didn't pan out either.** On large,
   established memecoins pool fees are ~0.3% and speed doesn't matter, but simple daily rules were no
   better than random entries over a year (below).
4. **Things we won't build:** launching tokens to dump, funding our own snipers, wash trading,
   sandwiching other traders. They are the manipulation that makes everyone else lose, and in many
   places they're illegal.

## First look: established memecoins

`python research/established_memecoins_study.py --out data/established` downloads hourly candles
for 18 well-known Solana memecoins (winners and fallen ones) and tests simple daily rules against
buy-and-hold and random entries on the same coins, split by calendar date, with a 1.2% round-trip cost.
About 166 days (Apr – Sept 2026):

| rule (daily closes) | before Jul 2 (falling market) | after Jul 2 (rising market) |
|---|---|---|
| buy and hold, per coin | −13.1% | +57.5% |
| trend: buy when the close crosses above the 20-day average, sell when it drops below | −0.4% a trade (46) | **+12.2%** (74) |
| dip: buy 30% under the 7-day high, sell at +20%, −25% or after 7 days | **+2.6%** (22) | +11.2% (8) |
| breakout: new 20-day high, sell on a 10-day low | −2.7% (24) | +8.7% (35) |
| random entries, held 5 days | −3.0% (65) | +1.2% (77) |

Trend and dip beat random entries in both periods, and costs are small enough not to matter much.
But this was 18 coins picked today, over one bear-then-bull stretch. The wider checks undid it:

**48 coins, including ones that faded (GeckoTerminal daily, ~6 months, `--daily`):** the dip rule
turned negative in the falling half (−4.6% a trade, worse than random): dips in coins that later died
kept falling. Trend beat random only slightly (−1.6% vs −2.5% falling, +5.1% vs +0.9% rising).
Adding a market filter (trade only while an equal-weight index of the coins is above its 20-day
average) made it break-even falling and +7.9% rising.

**47 coins, a full year (CoinGecko daily prices, Sept 2025 – Sept 2026, `--coingecko`):**

| rule | falling half (coins −71% median) | rising half | whole year | whole year, top/bottom 2% trimmed |
|---|---|---|---|---|
| trend, only while the market is up | −0.9% a trade | +1.0% | +0.5% | −1.3% |
| random entries | +1.9% | +1.9% | −1.1% | −1.1% |
| dip | +14.7% | +34.4% | +18.2% | +6.6%, but from price spikes like +1,358% in a week that look like data errors; median −2.1% |

**Verdict: no simple daily rule on established memecoins holds up either.** The market-filtered trend
rule limited losses in a year when these coins lost most of their value, but once a few outliers are
removed it is no better than random entries, and at the 0.8 SOL bankroll's trade size the network
fees (~2% a round trip at 0.05 SOL) would make it negative. The swing strategy is in the bot
(`strategies.swing`, research/established_memecoins_study.py) but stays **off**: it's there to test
better daily rules on, not to trade.

## How the famous traders actually trade

| Trader | Record | Style | Could our bot do it? |
|---|---|---|---|
| Cupsey | ~$5.1M in 3 months, 67.7% win rate, ~$25.9M over a year; average hold ~4 minutes, 13,246 coins at 0–2x vs 14 at 5x+ | ~910 trades a day; ~3 SOL buys within seconds of launch; sells within tens of seconds for $10–200 profits; voice calls with other traders and automated tools | No: the edge is speed (and a following that buys after him) |
| Cented | ~$1.82M in 3 months | Same launch-second style, holds for seconds; analysts suspect a group of wallets trading with each other | No, and not worth copying |
| Gake | ~$2.48M, 42% win rate | ~23 trades a day, only coins already above $100k market cap; takes some principal back fast, lets the rest run | Only the style. Slow "smart" wallets didn't keep their edge in our test (below) |

Sources: [PANews](https://panews.io/articles/44e636fc-7462-4d75-aa94-85d1b537d089),
[memecoin.wiki](https://memecoin.wiki/wiki/cupsey), [wallet analysis on X](https://x.com/hate_ofx/status/1961545258334068802).
Streamed win rates are real, but they come from being first (seconds after launch) with size, tools and
an audience, not from a rule a slower bot can copy.

## Copy trading, tested (Sept 26 2026)

`research/copy_trading_study.py` downloaded every trade in the first hour of 432 called pump.fun tokens
(graduated or not, so losing buys count too): 60,373 wallets. Wallets were scored on the earlier 259
tokens (profitable, won half or more, positive median, and not launch snipers that buy within 5 seconds);
the 200 best were then copied on the later 173 tokens, selling when they sold, with pump.fun's fees,
slippage and network fees:

| | trades | avg | median | win rate |
|---|---|---|---|---|
| the picked wallets' own results, later tokens | 1,813 | **+19.7%** | +6.9% | 64% |
| copy them at the same moment | 1,785 | +26.0% | +8.6% | 60% |
| copy them 1 s behind | 1,785 | +2.6% (−0.2% trimmed) | −6.9% | 41% |
| copy them 2 s behind | 1,785 | −0.2% | −8.0% | 38% |
| copy them 5 s behind | 1,785 | **−7.6%** | −13.6% | 34% |
| copy them 30 s behind | 1,785 | −30.5% | −41.7% | 19% |
| copy *random* active wallets, 5 s behind | 513 | −7.8% | −13.7% | 34% |

- **Skill is real and it persists:** the picked wallets kept winning on tokens they weren't picked on.
- **It lives in the first second.** 5 seconds late, copying the best wallets is exactly as bad as
  copying random ones; 30 seconds late loses about a third.
- **Slow wallets aren't skilled.** "Smart" wallets that usually hold for 1+ minutes made +6.2% on the
  later tokens (median −1.7%); those holding 5+ minutes lost 13%. Copying either lost 12–30%.

**Verdict:** copy trading doesn't work from a home PC (2–5 s behind), and even a co-located setup
would barely break even. The `copytrade` strategy stays off. The one lesson that transfers: buying
within about 30 seconds *after* a fast trader buys is one of the worst entries there is (they sell into
it), which is what the copytrade `fade` mode is for.

## What profitable wallets actually do, measured (Sept 25 2026)

`research/wallet_behavior_study.py`: every trade of 515 coins from launch (1.2 million trades, 134,709
wallets with a cost basis), each wallet's result per coin (SOL out + unsold tokens at the last price −
SOL in, before fees). Groups are wallets that traded 5+ of the coins:

| | top 5% | middle | bottom 5% | one-time "tourists" (1–2 coins) |
|---|---|---|---|---|
| wallets | 459 | 8,275 | 459 | 113,030 |
| return on money in | **+24%** | +3% | −18% | −1% |
| coins that made money | 64% | 43% | 29% | 0% (median) |
| first buy after launch (median) | **61 s** | 170 s | 132 s | 452 s |
| price paid vs the graduation price | **29%** | 40% | 54% | 55% |
| holding time (median) | **58 s** | 108 s | 138 s | 254 s |
| buy size (median) | 1.0 SOL | 0.2 SOL | 0.5 SOL | 0.15 SOL |
| buys per coin | 1.8 | 1.6 | **3.4** (averaging down) | 1.0 |
| first buy on the bonding curve | 97% | 80% | 72% | 100% |

Across every position, **how soon after launch a wallet bought decides almost everything**:

| first buy after launch | positions | return on money in | positions in profit |
|---|---|---|---|
| 0–5 s | 677 | +62.7% | 64% |
| 5–30 s | 14,093 | +26.3% | 57% |
| 30–120 s | 79,017 | +8.9% | 46% |
| 2–10 min | 88,518 | −5.1% | 39% |
| 10–30 min | 60,395 | −4.9% | 38% |

Short holds did best too: under 10 s +12.7%, over 30 minutes −9.2%.

**The difference between them and us:** they are in during the first minute, pay a third of the
graduation price, and are gone a minute later. Their exit liquidity is the late tourists and the
bottom wallets that average down. Our migration strategy bought minutes to hours after graduation:
the worst place on this table.

**Caveat, and the test that settles it:** these coins were picked by a call channel because they
pumped early, so their early buyers were bound to look good. `research/early_entry_study.py` repeated
the test on 600 random new coins (every launch, Sept 25; 474 with 5+ trades in their first 3 minutes).
It simulated the bot buying X seconds after launch at the going price and selling Y seconds later, with
curve costs (~8.9% a round trip: fee, router fee, launch slippage, network fees):

| bot buys after launch | sell 15 s later | 30 s | 60 s | 120 s |
|---|---|---|---|---|
| 2 s | −12.9% | −17.0% | −17.8% | −20.0% |
| 5 s | −10.9% | −16.2% | −15.3% | −16.8% |
| 10 s | −13.1% | −15.4% | −15.2% | −17.7% |
| 20 s | −12.4% | −10.2% | −14.2% | −14.1% |

(average a trade; medians −9% to −14%.) **First-minute scalping loses on unselected coins at every
delay and holding time.** The profitable early wallets are insiders and same-block bots. The creator's
own launch buy is in the 0–5 s bucket, and those wallets exit into whoever arrives a few seconds
later. Our PumpPortal feed would put us among the people arriving a few seconds later.

## Using the crowd against itself

| What the crowd does | Evidence | Can we trade against it? |
|---|---|---|
| Buys when a coin trends on X/Telegram | Calls lose 10–16% a trade (DEEP_RESEARCH #2); "social is a lagging indicator in 2026" ([Route 2 FI](https://theblackswans.substack.com/p/memecoin-season-is-back-how-to-trench)) | Only by *not* doing it; nothing to short on the curve |
| Sells half at 2x ("take initials, moonbag the rest") | The standard flipper rule ([Route 2 FI](https://theblackswans.substack.com/p/memecoin-season-is-back-how-to-trench)); sell walls at 2x/3x/5x the graduation market cap | Yes, as an exit: sell just before the wall (`exits.front_run_walls`, built, off). Moot for BOOST (it sells into the buyback) |
| Copies KOL wallets | KOLs buy early, followers pump it, KOLs sell into them ([arXiv 2601.08641](https://arxiv.org/html/2601.08641v1)) | `copytrade.mode: fade` (never buy right after tracked wallets) is built; copying lost at home latency |
| Panic-sells in dumps | After the crowd's heaviest net selling, the next 15 minutes were "less bad" (median −16% to −19%) than after mild buying (−32% to −36%) | No: still negative, far below the ~6% round-trip cost |
| Averages down on losers | The bottom 5% bought 3.4 times per coin on average | Only as a rule for ourselves: never add to a loser (the bot doesn't) |
| Buys late on the curve for the BOOST | Graduations went from ~0.8% to 4.7–6.7% of launches after BOOST ([The Block](https://www.theblock.co/post/409815/pump-fun-token-graduation-rate-jumps-boost-changes-launch-incentives)) | That's our trade too; the shadow switch stops it when the crowd makes it stop paying |

## "73% of pump.fun traders are profitable"?

[CoinGecko](https://www.coingecko.com/research/publications/pump-fun-traders-are-making-a-comeback)
counted 70–73% of wallets as profitable in March–April 2026, up from 30% in mid-2025. It counts
*realized* profit only, so anyone holding a coin that went to zero isn't a loser. Bots and wash
trading weren't filtered out, and 65% of the "profitable" wallets made $1–$500 in the month. Route 2 FI
counts 0.25% of traders above $500 profit over 60 days. Both fit what we measured: a small, fast group
wins steadily, and the losses land on everyone who comes later.
