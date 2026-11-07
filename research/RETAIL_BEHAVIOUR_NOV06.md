# How retail trades memecoins, and whether it can tell us which coins jackpot (Nov 6)

## In plain English

1. **Retail chases attention and strength, and mostly loses.** In crypto the same people who buy dips in stocks buy
   what has just gone up (eToro, 200,000 traders). Robinhood's crowd buys what is on its "top movers" list and loses
   3-5% in the following week to month. On pump.fun and other Solana launchpads about three buyers in four end with
   less SOL (Bitquery, 2.9 million "ordinary" buyers, Nov 2025 - Aug 2026, median loss $13), and the best 1% of buyers
   take 56% of all gains. CoinGecko's "73% of pump.fun traders in profit" (April 2026) counts only realized trades and
   ignores coins still held; on the same month Bitquery's method finds 27%.
2. **Attention fades in minutes, not days.** A Telegram pump peaks ~15 minutes after it starts and its call messages
   come ~4 minutes BEFORE the peak (the organisers are early, the followers late); buyers at the peak lose ~15%.
   Influencer tweets: up on the day, down 6.5% after 30 days and 19% after 90. Twitter attention on listed coins: most
   of the effect is the same day, a sixth of it the next. Solana memecoin holders sell after ~100 seconds (median).
   For us that is good news and bad news: the 5-minute buyback window is inside the attention window, but anything we
   could read off X or Telegram has mostly been priced before a bot like ours could act on it.
3. **Paid promotion and organised groups are the sellers, not a signal.** Most sources agree: KOLs, Telegram
   groups and paid listings are how insiders find exit liquidity, and their followers buy the top. Manufactured
   activity does work for whoever paid for it (wash-traded coins graduate twice as often; coins with comment and bump
   bots reach higher peaks), which is why it is bought, not a reason for us to buy. On F the coins with a Telegram link
   (29 buys) or a livestream (13) produced no jackpot at all (mean -27% and -23% a buy), against 7.8% of all buys; too
   few to prove anything, and in the direction the literature predicts.
4. **Rugs and pump-and-dumps are most launches, but not our coins.** The headline "98.6% of pump.fun tokens are
   rug pulls" (Solidus Labs) really means 98.6% fell under $1,000 of liquidity, and it leaves graduated coins out.
   Chainalysis' stricter test flags 3.59% of all 2024 tokens (other chains, not pump.fun). Detection works for
   launches (first 5 minutes of trading predict a rug at AUC-PR ~0.8) and somewhat for graduates (MemeTrans: 84% of
   graduates fell below 30% of the migration price within 20 minutes; AUC-PR ~0.58). Our population, coins already
   at 85% of graduation, has been screened for these signals many times (Ideas #307, T, M): little there.
5. **One lead for our coins: the jackpots come from coins with a broad, organic crowd at the buy.** The literature's
   mechanism says a coin pays a jackpot only if new retail buyers keep arriving after graduation, and the audience that
   matters is the one already on the curve when we buy. On F, the coins with many distinct late buyers, a small share
   of BOOST farmers and a broad curve tape jackpotted far more often: 15.0% of buys (3 of 3 signs) against 2.5% (none),
   rising step by step in BOTH halves of F, and it is not the graduation share (79-91% graduated in every group): a
   graduate's average was +50% in the top group and +8% in the bottom. But F has been read and screened before, the
   three signs were picked after looking, similar crowd measures have flipped sign between summer and October
   before (#180, #203), and the crowd numbers come from pump.fun's trade feed, which has answered 403 from home since
   Oct 30. It is a lead for a pre-registered forward test (section 4.4), not a rule.

**What it changes now: nothing in the bot.** It gives the registered tests T and M (thin crowd, read with 1,200 buys)
a second reason to exist (the jackpot side, not only the never-graduates), and it proposes one new test, C, whose
design and power are below. The owner decides whether to register it.

## How this was done

A literature and industry review (academic papers, Chainalysis, Solidus Labs, CoinGecko/Dune, Bitquery, Galaxy,
Nansen), plus one exploratory screen on F (research/shadow_oct16.csv, triggers Oct 2-16, already read;
research/retail_crowd_screen.py). Nothing on or after 2026-10-17 was opened; no journal or export was read; no rule
result for a coin on or after Oct 17 was computed; nothing to log in EXPOSURE_LOG.md. Each source is marked
**VERIFIED** (I read the primary source: the paper, the report page or the dataset write-up itself) or **REPORTED**
(secondary coverage, or only a search summary of it).

## 1. Attention and social signals

### What was measured

| Source | Data | Finding | Status |
|---|---|---|---|
| Maître, Pugachyov, Weigert, "Twitter-Based Attention and the Cross-Section of Cryptocurrency Returns", CFR Working Paper 25-02 (Univ. of Neuchâtel), Nov 2024 | Twitter's academic API, listed coins 2018-2022 | One SD more abnormal tweets (today vs the 30-day average): +0.70% excess return the same day, +0.11% the next; driven by users' ticker tweets, not the coins' official accounts; popular users' tweets amplify it; no reversal found (short-selling is hard) | VERIFIED |
| Merkley, Pacelli, Piorkowski, Williams, "Crypto-influencers", Review of Accounting Studies 29(3), 2024 | ~36,000 tweets, 180 influencers, 1,600+ assets, to Dec 2022 | Initially positive returns, then significant negative longer-horizon returns; worst for self-styled experts, small caps, big followings, buy calls. Coverage of the working paper: +1.83% day 1, -2.24% at 10 days, -6.53% at 30, -18.90% at 90 | Abstract VERIFIED; numbers REPORTED |
| Liu, Tsyvinski, "Risks and Returns of Cryptocurrency", Review of Financial Studies 34(6), 2021 | BTC/ETH/XRP; Google searches, Twitter counts | Investor-attention proxies forecast returns at 1-week horizons, alongside momentum | REPORTED |
| Ante, "How Elon Musk's Twitter activity moves cryptocurrency markets", Technological Forecasting and Social Change, 2023 (BRL working paper 2021) | 47 tweets | Dogecoin tweets: significant abnormal returns, peaking within about an hour (the 2021 "One word: Doge" event +17% at 1 h); Bitcoin tweets no net effect | REPORTED |
| Barber, Huang, Odean, Schwarz, "Attention-Induced Trading and Returns: Evidence from Robinhood Users", Journal of Finance 77(6), 2022 | Robinhood holdings, 2018-2020 | Herding into the day's most-bought stocks predicts -3% (more extreme herding -6%) 5-day abnormal returns (working paper); -4.7% over 20 days (published); herding follows the app's "top movers" list and lagged absolute returns | WP VERIFIED; JF figure REPORTED |
| Da, Engelberg, Gao, "In Search of Attention", Journal of Finance 66(5), 2011 | Google search volume, Russell 3000 | Search spikes (retail attention) predict higher prices for ~2 weeks and a reversal within the year | REPORTED |
| Moura, Paoletti, Ferreira, Almeida, "Don't You Know, Pump it Up! Investigating Cryptocurrency Manipulation in Telegram-Driven Activity", arXiv 2609.01176, 2026 | 20M messages, 14,499 channels, Jul 2021 - Jul 2022, 1-minute prices | Pump-and-dump messages arrive a median 4.3 min BEFORE the peak (genuine market reactions 14.5 min after it); pumps last 14.6 min, dumps 32.1; peak buyers lose 14.8% (an upper bound); the wording doesn't separate the two | VERIFIED |
| Szwajcok, Tsuchiya, Liu, Soska, Payer, Christin, "Meme Coin Factories: Uncovering Large-Scale Manipulations on pump.fun", arXiv 2609.10246, 2026 | All 15.2M pump.fun coins Jan 2024 - Jan 2026, 87M sampled trades | 3.57M coins (23.5%) were created shortly (from 4 minutes) after 1.45M X/Truth Social posts; only 0.86% of those posts produced any extractable value and 31 posts made 83% of it. 38.6% of coins have comments; six tightly linked commenter clusters. Wash-traded coins graduate MORE (2.0% vs 0.9%; 9.6% with 500+ wash trades): manufactured attention works on the curve | VERIFIED |
| Luo et al., "Resisting Manipulative Bots in Meme Coin Copy Trading", arXiv 2601.08641 (WWW 2026) | First 1,000 pump.fun migrations after TRUMP (Jan 2025), to 12 h after | Projects with comment bots and bump bots show higher maximum returns and longer dump durations; sniper bots make no difference | VERIFIED |
| CoinWire, influencer study, Nov 2024 | 377 X accounts (10k+ followers), 1,567 promoted memecoins, 3 months | 76% of the influencers (or of the coins: coverage disagrees) promoted coins that later lost 90%+; accounts over 200k followers saw their coins lose 39% in a week; ~$399 a promotional tweet | REPORTED |
| Galaxy Research (Will Owens), "The State of Memecoins", Oct 1, 2025 | Solana on-chain, launchpads | Median Solana memecoin hold ~100 s (was ~300 s a year earlier); "expected value is deeply negative for most everyone" except deployers, insiders and KOLs; 12 of ~12.9M pump.fun tokens hold 56% of the platform's value; streamers' creator fees can beat Twitch | VERIFIED |
| Kamat, "Pump.fun Graduation Regime Windows", arXiv 2607.02823, v4 Sep 2026 | 832,941 launches | The "Telegram link = 8.9x graduation" model failed its own pre-registered temporal validation (AUROC 0.46 [0.41, 0.52]); "these associations are not predictors of pump.fun graduation" | VERIFIED |
| pump.fun livestreams | - | No study of livestreamed coins' outcomes found (only fee-payout coverage, e.g. $2M to creators the first day of the Sep 2025 fee model) | none found |

### How fast it decays

Telegram pumps: peak at ~15 minutes, gone in ~45. A celebrity tweet: peak within an hour. Influencer tweets: up on
day 1, down from day 10. Twitter attention on listed coins: ~85% of the effect the same day. Robinhood herding:
reverses over 5-20 days. Search attention: a reversal within the year. Solana memecoin holders: ~100 seconds. The
faster and smaller the market, the faster the cycle; on pump.fun it is minutes.

### What it means for us

- Our sale is 300 s after graduation, inside the attention window. A coin whose attention is still rising at the
  graduation is what we want; a coin whose call has already gone out has, on the literature's numbers, peaked.
- Anything we could read off X or Telegram arrives after the organisers' buys (4 minutes before the peak). That and
  the owner's earlier "no" to an X/Telegram listener (Ideas #7-9, trashed) say: don't build one.
- What we can see, the crowd on the curve, is the attention itself rather than an announcement of it.

## 2. Herding, FOMO, the disposition effect, and how much retail loses

| Source | Data | Finding | Status |
|---|---|---|---|
| Kogan, Makarov, Niessner, Schoar, "Are Cryptocurrencies Different? Evidence from Retail Trading", Journal of Financial Economics 159, 2024 (NBER w31317) | 200,000+ eToro accounts, 2015-2019 | Retail is contrarian in stocks and gold but trades momentum in crypto, the same people in both; not explained by inattention, fees or lottery taste. Their reading: a price rise is taken as news that adoption will spread | VERIFIED (abstract) |
| Schatzmann, Haslhofer, "Exploring investor behavior in Bitcoin: a study of the disposition effect", Digital Finance, 2023 (arXiv 2010.12415) | Bitcoin transfers to exchanges as sales | The disposition effect (sell winners, hold losers) is present but not consistently; clearest from the 2017 boom-bust on | VERIFIED (abstract) |
| Dhawan, Putniņš, "A New Wolf in Town? Pump-and-Dump Manipulation in Cryptocurrency Markets", Review of Finance 27(3), 2023 | 355 announced pumps (Binance, Yobit) | Price distortions of 65% on average; participation in a negative-sum game is explained by overconfidence and gambling preferences | REPORTED |
| Grobys, Junttila, "Speculation and lottery-like demand in cryptocurrency markets", J. Int. Financial Markets 71, 2021 | 20 coins | Lottery-like demand drives crypto pricing (disputed by later work) | REPORTED |
| Bitquery (Gaurav Agarwal), "Solana Memecoin Traders: 74% Lose Money, $269M in 10 Weeks", verified Oct 15, 2026 | One launch week a month, Nov 2025 - Aug 2026; 2.9M "ordinary" buyers (own fees, < 100 swaps a day, >= 0.1 SOL; devs, snipers, bundles, bots out); unsold coins count as zero | 74% lose (70-79% every month), median loss $13, $269M lost in total. Best 1% of winners take 56% of gains, the top 10% take 95%. For each buyer who won 10+ SOL, 2.9 lost that much. Coins bought in the first minute were sold at a profit 34% of the time, after a day 28%. Buying more coins doesn't help (71% lose with 1 coin, 78-79% with 6+). Dev bundles made $579M+, snipers $31.5M | VERIFIED |
| CoinGecko (Loke Choon Khei), "Pump.fun Traders Are Making a Comeback", May 7, 2026 | Dune, Apr 2024 - Apr 2026, realized P&L netted per wallet; no bot filter | The profitable share of active wallets: 30.1% at worst (Jun 2025), under 50% every month Apr 2024 - Dec 2025 except May 2024, then 50% (Jan 2026) to 73.3% (Apr 2026), possibly because losers left. April 2026: 65% of wallets within $1-500 profit, 5.4% above $1,000 | VERIFIED |
| Dune (adam_tehc) via crypto.news / CoinMarketCap coverage, 2024-2025 | pump.fun wallets | ~60-62.5% of traders lost money; only ~311 wallets ever realized $1M+; 99.6% never realized $10k+ | REPORTED |
| Gafarov, "Early-Buyer Groups and Fast-Wallet Teams on a Bonding-Curve Launchpad", arXiv 2610.39458, Oct 2026 | 200,443 launches, 15.9M curve trades, 88 h | Group members buy ~4.3 s before other early buyers and net ~0.17 SOL more a token than matched placebos; late buyers' net cash flow is negative; a follower entering at the earliest signal loses out of sample in all 32 configurations | VERIFIED |
| Chainalysis (for the NYT), Nansen, CNBC on TRUMP, 2025-2026 | TRUMP holders | 813,294 wallets lost ~$2B in the first 19 days; 58 wallets made $10M+ each (May 2025); Nansen: 988,905 wallets with $3.81B of realized or paper losses by June 2026 | REPORTED |
| Aguilar v. Baton Corp. (pump.fun), S.D.N.Y. 1:25-cv-00880, amended Jul 2025 | class action | Alleges an "illegal gambling enterprise"; $5.5B taken from users (allegation, not a finding) | REPORTED |

What the behaviour looks like, put together: retail buys late and into strength (momentum, attention lists, calls),
holds for about a minute and a half, spreads small bets across many coins, and loses a little each time while a thin
layer (deployers, bundles, groups that buy seconds earlier, sandwich bots) takes the money. The losses come from the
same habit that makes the right tail exist: crowds pile into what is already moving.

## 3. Pump-and-dumps and rug pulls: how common, how they are detected

| Source | Definition | Share | Status |
|---|---|---|---|
| Solidus Labs, "The 2025 Rug Pull Report: Rug Pulls and Pump-and-Dumps on Solana", May 2025 | pump.fun: a token with 5+ trades whose liquidity fell under $1,000 (graduated tokens excluded); Raydium: a 90%+ LP burn | 98.6% of ~7M pump.fun tokens (Jan 2024 - Mar 2025); 93% of ~361-388k Raydium pools, median $2.8k each. Measures collapse, not intent | VERIFIED |
| Chainalysis, "Market Manipulation: Suspected Wash Trading ... Pump and Dump", Jan 29, 2025 (updated Feb 13) | an address added liquidity and removed 65%+ ($1,000+), the pool went inactive, 100+ transactions | 74,037 of 2,063,519 tokens launched in 2024 (3.59%), mostly Ethereum/BNB/Base (pump.fun not discussed); 94% drained by the pool's creator; lifespan median 0 days, mean 6.2 | VERIFIED |
| Chainalysis, 2024 Crypto Crime Report | the earlier, looser rule (70% removed, < $300 left, 5+ buys) | 54% of 2023's DEX-listed ERC-20 tokens, but 1.3% of DEX volume | REPORTED |
| Cernera, La Morgia, Mei, Sassi, "Token Spammers, Rug Pulls, and Sniper Bots", USENIX Security 2023 | BSC and Ethereum to Mar 2022 | ~60% of tokens live under a day; "1-day rug pulls" made ~$240M; 1% of addresses create 20-25% of tokens | REPORTED |
| Xu, Livshits, "The Anatomy of a Cryptocurrency Pump-and-Dump Scheme", USENIX Security 2019 | 412 Telegram-announced pumps | Organisers buy before the announcement; a model predicts which coin is pumped | REPORTED |
| Hu, Tekin, Xu, Liu, "MemeTrans: A Dataset for Detecting High-Risk Memecoin Launches on Solana", arXiv 2602.13480, 2026 | 41,470 pump.fun graduates (Dec 2024 - Mar 2025): high risk = under 30% of the migration price within 20 min, or a manipulation score >= 0.7 | 84% high risk; only 5.2% never dipped under the migration price in 20 min. Best model AUPRC 0.58 (random 0.26); market activity and bundle holdings matter most; social links collected but not tested | VERIFIED |
| Li, Kuznetsov, Yanovich et al., "Catching the Rug: Early Prediction of Fraudulent Memecoins on Solana", arXiv 2608.20271, 2026 | 6.4M Solana memecoins; a ~99% TVL collapse or inactivity within 1 h | 80%+ of memecoins; the first 5 minutes predict it at AUC-PR ~0.76-0.80; a model trained on one launchpad fails on another | VERIFIED |
| Bitquery, "Pump.fun: 1 in 58 Coins Graduate, 79% Die After Day One", verified Oct 10, 2026 | every Solana DEX swap, Nov 2025 - Oct 2026 | 79% of pump.fun coins never trade after launch day, half are done within ~3 minutes; 43% of graduates still trade in week 5 (1% of the rest); graduations bought in 3 trades or fewer went from 2% (Nov 2025) to 33% (Sep 2026) | VERIFIED |
| Szwajcok et al. (above) | five classes | Wash trades are at least 17% of transactions; the top 1% of creator clusters launch ~58.6% of coins; copycats are 10-12% of coins (originals graduate 9.2%, copycats 0.86%) | VERIFIED |

For us: the launch-level fraud is already behind a coin at 85% of the curve. What is left is the post-graduation
dump (MemeTrans' 84%), which the buyback holds off until ~6 minutes, and which our 300 s sale beats on almost every
coin (BEYOND_BOOST.md). The detection literature's features (activity, bundles, top holders, early buyers) are the
ones the bot already records and has screened for never-graduates (Ideas #307, ngrad_ceiling_study.py, T, M).

## 4. Could any of this predict a jackpot among coins near graduation?

### 4.1 The mechanism

A jackpot (+100% or more at the 300 s sale) is a coin worth 2x+ its graduation price five minutes after graduating.
The buyback's 17.6 SOL alone doesn't do that; someone else has to buy. The retail literature says who: people who see
the coin move (terminals' close-to-migration and just-migrated lists, DexScreener, a call) and buy into strength
within a minute or two, before the attention fades. So the best predictor should be how much organic attention is
already on the coin at our buy. Two kinds of crowd look alike on a chart and differ in who they are:
- an organised or farmed crowd (a few big wallets, BOOST farmers who buy late on every coin, promoters with a
  Telegram, a stream) that is there to sell into the graduation; and
- a broad retail crowd (many distinct small buyers arriving late), who are the audience that keeps buying.

### 4.2 Each candidate from the literature, for our coins

| Candidate | Can we see it at the buy? | Already tested? | Verdict |
|---|---|---|---|
| X/Telegram mention velocity, KOL calls | only with an outside feed | owner trashed it (#7-9); calls lose 10-16% a trade (DEEP_RESEARCH #2) | No |
| Paid promotion (DexScreener profile/boost) | yes | #250: no signal before our buy; after it, the promoters sell | No |
| Socials set at launch | yes (recorded) | #113; F below: an X link on 94% of buys, so little variance | No (direction: fewer socials, more jackpots) |
| Telegram link, livestream | yes (recorded) | F below: 0 jackpots in 29 and 13 buys | Too few; keep recording |
| Comments (replies) | no: the board gives 0 for every coin | - | Can't measure |
| Copycat / first of its name | yes (symbol) | F below: nothing (p 0.59) | No |
| Time of day, market pace, SOL's move | yes | #197, #365, TAILS: flat | No |
| Website vs bot buying share | yes (#314) | NO on S and W | No |
| Breadth of the crowd on the curve | yes (tape, climb, crowd recorder) | for never-graduates (T, M); not for jackpots until now | **The lead (4.3)** |

### 4.3 The exploratory screen on F (research/retail_crowd_screen.py)

F's daytime rule buys on its whole days (Oct 2-14), audited costs, the fixed 300 s sale: 957 buys, 75 jackpots
(7.8%), +4.6% a buy, the same population as TAILS_OCT26.md. Each proxy split at its median (flags at 0.5), jackpot
rate above vs below, in each half of F; permutation p over the whole; BH q over the 19 features tried.

| Proxy (above its median) | Jackpots Oct 2-8, above vs below | Oct 9-14 | Gap | p | q |
|---|---|---|---|---|---|
| crowd_buyers > 52 (distinct buyers in the 180 s before the buy) | 12.5% vs 7.7% | 11.2% vs 3.2% | +7.0 | 0.006 | 0.078 |
| farm_share > 3.67% (their volume from BOOST farmers) | 8.5% vs 11.6% | 3.0% vs 11.8% | -6.8 | 0.010 | 0.078 |
| climb_avg_buy > 0.399 SOL (75% -> 85%) | 7.3% vs 11.7% | 3.5% vs 10.5% | -6.1 | 0.012 | 0.078 |
| tape_buyers > 140 (distinct buyers on the curve before the trigger) | 9.6% vs 8.5% | 10.6% vs 2.9% | +4.4 | 0.018 | 0.084 |
| tape_buy_count_share_5m > 0.655 | 9.2% vs 9.0% | 10.2% vs 3.3% | +3.7 | 0.046 | 0.18 |
| website set | 8.6% vs 9.9% | 4.9% vs 10.9% | -3.5 | 0.080 | 0.20 |
| X link set (61 buys without one) | 8.9% vs 9.7% | 5.9% vs 16.7% | -5.6 | 0.13 | 0.25 |
| Telegram link (29 buys) | 0% vs 9.2% | 0% vs 6.8% | -8.1 | 0.16 | 0.28 |
| livestream (13 buys) | 0% vs 9.1% | 0% vs 6.7% | -7.9 | 0.42 | 0.61 |
| symbol seen in the last 24 h (copycat) | 11.5% vs 8.6% | 6.9% vs 6.5% | +1.6 | 0.59 | 0.67 |
| tape's average buy, 5-min volume, flipper share; age; below the high; the climb's speed; holder reward | | | | 0.22-0.68 | 0.35-0.68 |

One score, chosen after the screen: how many of tape_buyers > 140, crowd_buyers > 52, farm_share <= 3.67 hold (486
buys have all three):

| Score | Buys | Jackpots | Oct 2-8 | Oct 9-14 | Mean a buy | Graduated | Jackpots among graduates | A graduate's mean |
|---|---|---|---|---|---|---|---|---|
| 0 of 3 | 119 | 2.5% | 5.9% (34) | 1.2% (85) | -5.4% | 84.0% | 3.0% | +8.4% |
| 1 of 3 | 137 | 5.8% | 8.5% (59) | 3.8% (78) | -10.3% | 78.8% | 7.4% | +8.9% |
| 2 of 3 | 97 | 9.3% | 9.3% (43) | 9.3% (54) | +20.6% | 90.7% | 10.2% | +31.4% |
| 3 of 3 | 133 | 15.0% | 15.6% (64) | 14.5% (69) | +32.1% | 87.2% | 17.2% | +50.4% |

3 of 3 minus 0 of 3: +12.5 points of jackpot rate [90% +7.2, +18.5]. The top two groups hold 29 of the 40 jackpots
in 230 of the 486 buys: TAILS' bar for skipping the worse half is ~89%, so this is not a half-skip. Skipping only "0 of
3" would have made +10.0% a buy instead of +8.7% (37 of 40 jackpots kept): about +1.3 points, in sample.

Why it is believable: it fits the mechanism in 4.1; it rises step by step in both halves; and it works through
jackpots among graduates, not through the graduation share (which T and M target). One older study agrees: coins
whose climb buyers had the best records (the buyback farmers) did worse in all three summer periods (#205).

Why it might not hold:
- The older notes are mixed. On the summer history farmer crowding showed no signal once the busiest winners were
  included (#180), and small-buy climbs predicted NEVER graduating (#203) before October's coins turned that around
  (the small-buy skip has been off since Oct 13). Crowd relationships have flipped before.
- F has been read many times and screened for never-graduates on 48 features (T and M were chosen on it); the three
  signs were picked from 19 AFTER looking, and cut at F's own medians. The q of 0.08 counts only this screen.
- The crowd recorder answered on only ~half the buys (7 of 28 on Oct 2, 40-70% a day later). The jackpot rate where it
  is missing is 7.4%, so the missing half doesn't look different, but it isn't known to be random.
- The crowd and tape numbers are mostly one dimension (Spearman |r| 0.30-0.82), yet the tape's average buy, which
  correlates -0.82 with tape_buyers, shows nothing on its own: the story is not perfectly consistent.
- Two weeks, 40 jackpots in the scored group: a few busy days could make it.

### 4.4 How to test it without peeking: test C (a proposal for the owner)

**Registered Nov 7 (the owner's yes): research/crowd_test.py.** As below, with the two open points settled:
the data comes from the chain since Nov 6 (memebot/data/chain_tape.py), and C's window starts the first UTC
midnight after the newest trigger T and M are read on, so no buy is in both tests. Its docstring is the
frozen text.

**C: an organic crowd at the buy predicts jackpots.** Freeze in one commit, before any of its data is read:
- **Population:** rule buys the bot's own look could make (certify.eligible, as the certification counts), daytime
  and night alike, closed, with all three crowd numbers recorded at or before the buy (their *_obs_at); the fixed 300 s
  sale at the audited costs (as TAILS); a jackpot is +100% or more.
- **Score:** the count of tape_buyers > 140, crowd_buyers > 52, farm_share <= 3.67 (F's medians, frozen).
- **Window:** triggers from the first UTC midnight after the freeze; read ONCE at 1,200 scored buys (or 60 calendar
  days, whichever first; under 400 reads INSUFFICIENT and changes nothing).
- **Primary (both must hold):** a one-sided Cochran-Armitage trend test of jackpots on the score, p < 0.05, AND the
  3-of-3 minus 0-of-3 jackpot rate's 90% bootstrap interval above 0.
- **Reported only:** the mean a buy by score, the graduation share by score, a 0-of-3 skip's value, a stake tilt's.
- **Verdicts:** CROWD PREDICTS (both hold: build a shadow sizing line, then decide; no trading change from C alone),
  NOT SHOWN (anything else: nothing changes).
- **Power** (research/retail_crowd_screen.py --power, simulated from F's group shares and rates): with no effect it
  passes 3.2-3.6% of the time; at half of F's effect 47% / 72% / 87% / 94% at 400 / 800 / 1,200 / 1,600 scored buys;
  at F's full effect 96% at 400. At ~40-45 eligible buys a day and the recorder answering on half, 1,200 scored buys is
  ~8-9 weeks.

Two things to settle before freezing it, both checkable without reading any outcome:
1. **The data source.** The tape and the crowd come from pump.fun's swap-api trade feed (memebot/strategy/boost.py,
   tapes_once and crowd_at_buy; "tapes and 1-second paths still need swap-api", cli.py), which answers 403 from home
   since Oct 30. Count how many triggers since then have tape_n_trades and crowd_buyers recorded (mechanism data
   only). If they are mostly missing, C (and T and M, which read the same tape) can't fill until the tape comes from
   the chain (getSignaturesForAddress on the bonding curve, as E already reads holders on-chain): a code change, not
   in this round.
2. **Its overlap with T and M.** T1 (tape_buyers <= 123) and M read the same features on the window from Oct 16 22:18
   UTC to the export they are read on. C's window must start after that export's newest trigger, or C's jackpot
   lines must be added to T/M's single read as reported-only lines by an amendment made before T/M are read. Either is
   the owner's call; the first is cleaner.

What it would be worth if real: +1 jackpot per 100 buys is +1.83 points a buy (TAILS). Half of F's effect, used only
to skip the 0-of-3 coins, is about +0.6 points a buy; as a stake tilt more, but a tilt changes the certification's
fingerprint and its sizing rules. Either way it is a later decision, after C reads.

## 5. Corrections to our own notes

- **arXiv 2607.02795 (sniper cohorts): all numerical results withdrawn** by its author (Oct 2026: the buyer records
  included sells and missed buys). RESEARCH.md ("+16% first-30-min buyers after matching") and CROWD_RESEARCH.md
  section 2B still quote its numbers.
- **arXiv 2607.02823 (the Telegram 8.9x graduation lift): failed its own pre-registered temporal validation** (v4,
  Sep 2026: AUROC 0.46, "not predictors"). BEYOND_BOOST.md already says ignore it; RESEARCH.md's table still lists it as
  a finding.
- "73% of pump.fun traders profitable" (CoinGecko, April 2026) is realized P&L netted per wallet with no bot filter;
  on the same month Bitquery's method (unsold coins at zero, bots out) finds 27-28% ahead. Quote both or neither.
- A useful warning for the Oct 30 source change (ideas.md section 2): Kamat (arXiv 2609.18975, Sep 2026) found two
  on-chain pump.fun collectors saw almost disjoint sets of tokens (5 shared of 623 and 1,742): which coins a study, or
  a bot, sees depends on the collector. That fits the suspicion that on-chain discovery changed our trigger population.

## 6. Sources

Academic (VERIFIED = the paper or its abstract page read for this document):
- Maître, A. T., Pugachyov, N., Weigert, F. (2024). Twitter-Based Attention and the Cross-Section of Cryptocurrency
  Returns. CFR Working Paper 25-02. https://www.cfr-cologne.de/download/workingpaper/cfr-25-02.pdf (VERIFIED)
- Merkley, K. J., Pacelli, J., Piorkowski, M., Williams, B. (2024). Crypto-influencers. Review of Accounting Studies
  29(3), 2254-2297. https://ideas.repec.org/a/spr/reaccs/v29y2024i3d10.1007_s11142-024-09838-4.html (abstract VERIFIED)
- Kogan, S., Makarov, I., Niessner, M., Schoar, A. (2024). Are Cryptocurrencies Different? Evidence from Retail
  Trading. Journal of Financial Economics 159. https://www.nber.org/papers/w31317 (abstract VERIFIED)
- Barber, B. M., Huang, X., Odean, T., Schwarz, C. (2022). Attention-Induced Trading and Returns: Evidence from
  Robinhood Users. Journal of Finance 77(6). Working paper: https://www.smallake.kr/wp-content/uploads/2020/12/SSRN-id3715077.pdf
  (working paper VERIFIED; the published 20-day figure REPORTED)
- Schatzmann, J. E., Haslhofer, B. (2023). Exploring investor behavior in Bitcoin: a study of the disposition effect.
  Digital Finance. https://arxiv.org/abs/2010.12415 (abstract VERIFIED)
- Moura, F., Paoletti, G., Ferreira, C. H. G., Almeida, J. M. (2026). Don't You Know, Pump it Up! Investigating
  Cryptocurrency Manipulation in Telegram-Driven Activity. arXiv 2609.01176. https://arxiv.org/html/2609.01176v1 (VERIFIED)
- Szwajcok, N., Tsuchiya, T., Liu, E., Soska, K., Payer, M., Christin, N. (2026). Meme Coin Factories: Uncovering
  Large-Scale Manipulations on pump.fun. arXiv 2609.10246. https://arxiv.org/abs/2609.10246 (VERIFIED)
- Luo et al. (2026). Resisting Manipulative Bots in Meme Coin Copy Trading: A Multi-Agent Approach with
  Chain-of-Thought Reasoning (WWW 2026). arXiv 2601.08641. https://arxiv.org/html/2601.08641v1 (VERIFIED)
- Gafarov, F. (2026). Early-Buyer Groups and Fast-Wallet Teams on a Bonding-Curve Launchpad: A Prospective
  Measurement Study of pump.fun on Solana. arXiv 2610.39458. https://arxiv.org/html/2610.39458 (VERIFIED)
- Kamat, A. U. (2026). Pump.fun Graduation Regime Windows: Survival Analysis of 832,941 Token Launches and the
  Social-Presence Effect, v4. arXiv 2607.02823. https://arxiv.org/html/2607.02823v4 (VERIFIED)
- Kamat, A. U. (2026). Coordinated Sniper Cohorts on Pump.fun (correction notice: results withdrawn). arXiv
  2607.02795. https://arxiv.org/abs/2607.02795 (VERIFIED: the withdrawal)
- Kamat, A. U. (2026). Do Two On-Chain Observation Pipelines See the Same Tokens? arXiv 2609.18975.
  https://arxiv.org/abs/2609.18975 (abstract VERIFIED)
- Marino, G., Naviglio, M., Tarantelli, F., Lillo, F. (2026). Predicting the success of new crypto-tokens: the
  Pump.fun case. arXiv 2602.14860. https://arxiv.org/html/2602.14860v1 (VERIFIED; already tested as #314)
- Hu, S., Tekin, S. F., Xu, Y., Liu, L. (2026). MemeTrans: A Dataset for Detecting High-Risk Memecoin Launches on
  Solana. arXiv 2602.13480. https://arxiv.org/html/2602.13480v1 (VERIFIED)
- Li, J., Kuznetsov, P., Yanovich, Y., Nott-Whaley, K., Vodolazov, I. (2026). Catching the Rug: Early Prediction of
  Fraudulent Memecoins on Solana via Machine Learning. arXiv 2608.20271. https://arxiv.org/html/2608.20271v1 (VERIFIED)
- Xiang, Y., et al. (2025). Measuring Memecoin Fragility. arXiv 2512.00377. https://arxiv.org/html/2512.00377v1
  (VERIFIED; seven large memecoins, no social-signal test: not used above)
- Liu, Y., Tsyvinski, A. (2021). Risks and Returns of Cryptocurrency. Review of Financial Studies 34(6), 2689-2727.
  https://www.nber.org/papers/w24877 (REPORTED)
- Da, Z., Engelberg, J., Gao, P. (2011). In Search of Attention. Journal of Finance 66(5), 1461-1499.
  https://rady.ucsd.edu/faculty/directory/engelberg/pub/portfolios/GOOGLE.pdf (REPORTED)
- Ante, L. (2023). How Elon Musk's Twitter activity moves cryptocurrency markets. Technological Forecasting and Social
  Change. Summary: https://www.blockchainresearchlab.org/2022/01/13/the-musk-effect-new-research-on-the-impact-of-elon-musks-twitter-activity-on-cryptocurrency-markets/
  (REPORTED)
- Dhawan, A., Putniņš, T. J. (2023). A New Wolf in Town? Pump-and-Dump Manipulation in Cryptocurrency Markets.
  Review of Finance 27(3), 935-975. https://ideas.repec.org/a/oup/revfin/v27y2023i3p935-975..html (REPORTED)
- Grobys, K., Junttila, J. (2021). Speculation and lottery-like demand in cryptocurrency markets. Journal of
  International Financial Markets, Institutions and Money 71. https://osuva.uwasa.fi/handle/11111/1871 (REPORTED)
- Cernera, F., La Morgia, M., Mei, A., Sassi, F. (2023). Token Spammers, Rug Pulls, and Sniper Bots. USENIX Security
  2023. https://www.usenix.org/conference/usenixsecurity23/presentation/cernera (REPORTED)
- Xu, J., Livshits, B. (2019). The Anatomy of a Cryptocurrency Pump-and-Dump Scheme. USENIX Security 2019.
  https://www.usenix.org/conference/usenixsecurity19/presentation/xu-jiahua (REPORTED)

Industry and data:
- Chainalysis Team (Jan 29, 2025; updated Feb 13). Market Manipulation: Suspected Wash Trading on Select Blockchains
  May Account for Up To $2.57 Billion in Trading Volume.
  https://www.chainalysis.com/blog/crypto-market-manipulation-wash-trading-pump-and-dump-2025/ (VERIFIED)
- Solidus Labs (May 2025). The 2025 Rug Pull Report: Rug Pulls and Pump-and-Dumps on Solana.
  https://www.soliduslabs.com/reports/solana-rug-pulls-pump-dumps-crypto-compliance (VERIFIED)
- Owens, W., Galaxy Research (Oct 1, 2025). The State of Memecoins.
  https://www.galaxy.com/insights/research/memecoins-pump-fun-solana-kols (VERIFIED)
- Loke Choon Khei, CoinGecko (May 7, 2026). Pump.fun Traders Are Making a Comeback.
  https://www.coingecko.com/research/publications/pump-fun-traders-are-making-a-comeback (VERIFIED)
- Agarwal, G., Bitquery (2026, verified Oct 15). Solana Memecoin Traders: 74% Lose Money, $269M in 10 Weeks.
  https://bitquery.io/investigations/solana-memecoin-traders-lose-money (VERIFIED)
- Bitquery (2026, verified Oct 10). Pump.fun: 1 in 58 Coins Graduate, 79% Die After Day One.
  https://bitquery.io/investigations/solana-launchpad-year (VERIFIED)
- CoinWire influencer study (Nov 2024), via Benzinga:
  https://www.benzinga.com/markets/cryptocurrency/24/11/42169183/dont-get-fooled-by-the-success-of-dogecoin-shiba-inu-76-of-x-twitter-influencers-promote-dead-meme-coins-study-reveals
  (REPORTED)
- Dune (adam_tehc) pump.fun trader P&L, via crypto.news (2024):
  https://crypto.news/over-60-pump-fun-traders-saw-losses-less-than-0-01-made-over-1m/ (REPORTED)
- TRUMP holders: NBC/CNBC citing Chainalysis (May 2025)
  https://www.nbcnews.com/tech/crypto/58-crypto-wallets-made-millions-trumps-meme-coin-764000-lost-money-dat-rcna205237 ;
  Nansen via KuCoin (Jun 2026) https://www.kucoin.com/news/flash/trump-memecoin-investors-report-3-81-billion-in-losses-by-june-2026
  (REPORTED)
- Aguilar v. Baton Corp., consolidated amended complaint (Jul 2025), via The Block:
  https://www.theblock.co/post/363996/burwick-law-names-solana-and-jito-executives-in-expanded-rico-case-against-pump
  (REPORTED)
- pump.fun's Sep 2025 creator-fee model, via CryptoNews:
  https://cryptonews.com/news/pump-funs-new-fee-model-generates-2-1m-for-content-creators-in-24-hours/ (REPORTED)

Searched and not found: a study of pump.fun livestreamed coins' outcomes; a study of Telegram or KOL calls on
pump.fun coins near graduation; Kaiko or a16z research on retail P&L in launchpad coins (Kaiko's memecoin notes are
about CEX liquidity and TRUMP's volume).
