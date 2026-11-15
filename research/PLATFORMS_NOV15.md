# Is trading on other platforms worth it? (Nov 15)

## The short answer

**Next action for you: none. Keep the bot on pump.fun. Nothing here needs a test.**

1. **Our edge needs a known buyer.** We buy late on the curve and sell into pump.fun's buyback agent. That agent buys
   17.58 SOL of every graduate, in ~29 buys over ~5 minutes. Without a buyer like that, the same trade lost ~6% a
   trade on pump.fun itself before BOOST began (research/DEEP_RESEARCH.md, #11).
2. **No other platform has that buyer.** I checked 20+ launchpads on 6 chains, in their code, their docs and
   on-chain. The buybacks that exist mostly buy the platform's own token, or they come at random times, are
   switched on by the creator, are tiny, or are passive bids that only catch sellers.
3. **The closest one on paper, four.meme (BNB Chain), is close to dead on-chain.** It says it buys back and burns a
   coin after graduation. In the ~17 hours of history the free BNB node still holds (Nov 14-15), it had ~1,280
   launches, **1 graduation, and no buy in that graduation**. Its two other buybacks in that time were ~1 BNB each,
   at random hours, into older coins.
4. **pump.fun is still most of the market.** It had 77% of all launchpad trading in the last 30 days and 87% on
   Solana (DefiLlama). Pons, which beat pump.fun in early September ($118M a day against $74M), is down 98% since.
   Elysium's new launchpads peaked on Nov 9-10 and have fallen ~95% since.
5. **Moving would cost months.** Another chain means rewriting ~40-50% of the bot: wallet, data, trading, costs,
   safety. It also means restarting the paper certification from zero, whatever the edge.

**What would change this:** pump.fun putting its launchpad, BOOST included, on another chain (today it only adds
trading of other chains' coins to its app), or a busy launchpad announcing a fixed buy of every new graduate.
Screen A1 still watches Solana's busiest pools for a second BOOST every Monday until Jan 4.

## The ranked table

"Curve volume" is trading on the launchpad's own curve: DefiLlama, mean a day in US$M, Aug -> Nov 8-14 (the full
series is in section 1). "Graduations" were counted on-chain on Nov 14-15 (V) or come from Nov 6 (research/
LAUNCHPADS_NOV06.md). V = verified here (code, docs or on-chain); R = reported by others.

| # | Platform (chain) | Curve volume a day | Graduations a day | A known buyer of each new coin? | Porting | Verdict |
|---|---|---|---|---|---|---|
| 1 | **pump.fun** (Solana) | 85.7 -> **96.0** (peak 169.6 Oct 1-16) | **~500** boosted (V: 14,430 agent buys a day / ~29) | **Yes: BOOST**: 17.58 SOL, ~29 buys, ~1-327 s (V) | what we run | **STAY** |
| 2 | four.meme (BNB) | 1.8 -> 0.86 | **1** in ~17 h (V) | On paper: X Mode buys and burns the coin after migration with snipe fees above 1% (R); OpenFour keeps snipe fees "for its migration buyback" (V, docs). On-chain: no buy in the one graduation; 0 OpenFour migrations in the same ~17 h (V) | EVM rewrite | NO |
| 3 | Raydium LaunchLab: bonk.fun, StonkFun, Sapling, ~5,000 others (Solana) | 0.5 -> 8.75 (peak 16.4 late Sep) | **~30** (V: the migration wallet) | No: fees buy BONK, RAY, STONK, SAPLING (V) | cheapest (same chain, Jupiter routes it) | NO |
| 4 | Meteora DBC: Bags, Believe, Moonshot, Jupiter Studio, StockLaunch (Solana) | 6.6 -> 4.9 (peak 17.3 Oct 1-16) | **~400-800** small ones, ~11 SOL raises (V: keeper 809 tx a day) | No: fees to creator/partner, Meteora buys MET (V, source) | cheap | NO |
| 5 | Ascend (Elysium, new) | 2.5 (Nov 1-7) -> 5.0, now 0.42 | ? | A **standing bid** that buys sells within ±2.5% of the recent average price, capped per 10 min (V: an integrator's docs): a floor, not a pump | EVM, contracts unverified | NO |
| 6 | Pons V2 (Robinhood Chain) | 13.4 -> 2.5 (**118.2 Sep 1-15**) | ? (>10,000 launches a day in Sep, R) | Opt-in creator buyback at the operator's fee sweeps; tokens vest 5 years (V, docs) | EVM rewrite | NO |
| 7 | Montra, Volta, Boxa (Elysium, new) | Montra 6.5 -> 10.6, now 1.4 | ? | Creator may route part of each swap's fee to buy back the coin: continuous, small (V: DefiLlama methodology) | EVM rewrite | NO |
| 8 | Flap.sh (BNB, X Layer, Monad, Robinhood) | 24.0 -> 7.3 | ? | No: tax coins **sell** their tax into the pool (V, docs) | EVM rewrite | NO |
| 9 | Clanker (Base; v5 on Elysium) | fees only: $10k -> $19k a day | ? | No: fees to creators, CLANKER buybacks; v5 burns a slice of each swap's tax (V: methodology) | EVM rewrite | NO |
| 10 | Zora, Base App (Base) | 0.018 -> 0.001 | ~0 | No: Zora's hook **sells** fees on every swap (V, docs) | EVM rewrite | NO |
| - | Heaven, Boop, Moonshot app, Believe, Jupiter Studio, Virtuals, SunPump, Hyperliquid and Monad launchpads | ~0 | ~0 | - | - | dead |

Not separate platforms: OTC and other "launchers" that create coins on pump.fun's own curve (DefiLlama: "Pump.fun
bonding curve and PumpSwap"). Their coins are pump.fun coins. They get BOOST like any other, and the bot's scanner
already covers them, subject to its usual skips (non-standard curves, creator fees over 1%).

## 1. Volumes and fees, Aug - Nov 2026 (V: DefiLlama's free API, read Nov 15 ~00:05 UTC)

Mean a day in US$M. Curve trading only (for pump.fun, PumpSwap is shown apart: that's after graduation).

| Platform | Aug | Sep 1-15 | Sep 16-30 | Oct 1-16 | Oct 17-31 | Nov 1-7 | Nov 8-14 |
|---|---|---|---|---|---|---|---|
| pump.fun (curve) | 85.7 | 74.2 | 128.6 | 169.6 | 134.4 | 113.5 | 96.0 |
| PumpSwap (pump.fun's pools) | 644.9 | 582.7 | 388.4 | 355.1 | 227.7 | 216.9 | 229.8 |
| Pons V2 | 13.4 | **118.2** | 36.5 | 11.0 | 5.5 | 3.9 | 2.5 |
| Flap.sh | 24.0 | 21.7 | 17.2 | 18.4 | 9.1 | 6.2 | 7.3 |
| Meteora DBC | 6.6 | 13.7 | 16.4 | 17.3 | 9.8 | 7.5 | 4.9 |
| Raydium LaunchLab | 0.5 | 8.3 | 16.4 | 7.0 | 4.8 | 9.2 | 8.75 |
| StonkFun | - | 25.0 | 36.2 | 9.8 | 4.2 | 1.8 | 0.6 |
| Montra (Elysium) | - | - | - | - | - | 6.5 | 10.6 |
| Ascend (Elysium) | - | - | - | - | - | 2.5 | 5.0 |
| four.meme | 1.8 | 2.4 | 1.1 | 1.1 | 0.49 | 0.50 | 0.86 |
| Frontier (Robinhood) | 0.01 | 0.03 | 0.05 | 0.01 | 0.30 | 0.65 | 0.31 |
| Moonshot (app) | 0.55 | 0.48 | 0.42 | 0.24 | 0.13 | 0.03 | 0.00 |
| Zora coins | 0.018 | 0.017 | 0.014 | 0.007 | 0.007 | 0.005 | 0.001 |
| Heaven, Boop | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Fees a day, same windows (US$k): pump.fun 1,548 / 1,271 / 1,823 / 2,218 / 1,762 / 1,457 / 1,247; Pons V2 783 /
**6,674** / 2,144 / 693 / 343 / 212 / 138; Flap.sh 1,639 / 1,664 / 1,114 / 1,168 / 707 / 504 / 467; LaunchLab 7 / 211
/ 499 / 149 / 98 / 153 / 158; bonk.fun 6 / 168 / 394 / 121 / 84 / 127 / 115; Meteora DBC 30 / 32 / 76 / 138 / 46 / 47
/ 33; Bags 57 / 13 / 15 / 6 / 6 / 28 / 18; Clanker 10 / 11 / 25 / 67 / 5 / 23 / 19; four.meme 19 / 26 / 12 / 11 / 5 /
5 / 9; Montra (Nov) 79 / 174.

What the numbers say:

- **pump.fun never lost the lead on Solana.** Its curve traded more in October than in August. Shares: 76.9% of all
  launchpad trading over the last 30 days and 87.4% of Solana's; 67.9% over the last 7 days, when Elysium's launch
  week diluted it (V, DefiLlama's launchpad category). A study by Sparsity (Nov 10) puts it at 92% of launch volume
  and 84% of launchpad trading over 30 days (R,
  [ChainCatcher](https://www.chaincatcher.com/en/article/2303575)).
- **Pons was a five-week boom.** It out-earned pump.fun every day from Aug 29 (R,
  [crypto.news](https://crypto.news/pons-vs-pumpfun-launchpad-war-robinhood-chain-2/)), with record fees of ~$5-6M
  a day in early September (R, [The Block](https://www.theblock.co/news/ecosystems/2026-09-08-pons-propels-robinhood-chain-fees-record-6-million-daily-fees-doubles-413852)).
  Then it slid with the end of Robinhood's gas subsidy on Sep 29 (R,
  [CryptoBriefing](https://cryptobriefing.com/robinhood-chain-launchpad-volume-drops/)). Its curve now trades ~$2.5M
  a day, 2% of its peak.
- **Elysium is the newest boom, and it's fading fast.** Kinetiq's Hyperliquid L2 opened on Nov 9 (R,
  [KuCoin](https://www.kucoin.com/news/flash/elysium-chain-launches-as-new-on-chain-trading-hub)). Montra went from
  $25.7M on Nov 10 to $1.4M on Nov 14; Ascend from $12.4M on Nov 9 to $0.42M (V). pump.fun "signed on" only by adding
  Elysium trading to its app, not by launching coins there (R,
  [KuCoin](https://www.kucoin.com/news/flash/pump-fun-to-launch-elysium-trading-on-november-9)).
- **LaunchLab (bonk.fun, StonkFun) had its moment in September** (tokenized-stock pairs) and is back to ~$9M a day.
  Meteora's curves are at ~$5M. four.meme is ~$0.5-0.9M, against $3.1B on one day in October 2025 (R).

## 2. Each platform: mechanics and any predictable flow

The yardstick is BOOST: a known buyer, a known amount, a known time, big next to the pool. On every new graduate:
17.584505 SOL, ~29 buys, the first ~1 s after graduation and the last ~317-338 s (V, research/LAUNCHPADS_NOV06.md).
It's ~21% of the 85 SOL raise. Today ~500 coins a day get it (V, Nov 14-15: the agent signed 965 buys in 1.6 h). That
is fewer than ~650-700 on Nov 6, but it's still the one flow of its kind.

### pump.fun (Solana): stay

- Curve 1.25% a side; graduation at 85 SOL into PumpSwap; BOOST on standard SOL-quoted coins (not Mayhem).
- Everything else is what the bot already does. Landing costs ~0.33 points a round trip (research/LANDING_OCT26.md),
  sandwiching ~0.1 (research/MEV_SNIPERS_NOV06.md).

### four.meme (BNB Chain): the only one that claims a post-graduation buyback of the coin. Checked: no

- **Mechanics.** The bonding curve raises ~16 BNB, then moves to PancakeSwap: the graduation read here raised 16.2
  BNB and seeded a PancakeSwap V2 pool with 15.88 BNB and 200M tokens (V). The migration fee is 1% of the raise (R,
  Binance FAQ). In X Mode (Binance Wallet's Meme Rush), fees start high in the first blocks and fall to 1%. "Fees
  above 1% are used for buyback and burn" after the coin moves to PancakeSwap (R:
  [Binance FAQ](https://www.binance.com/en/support/faq/2f6a28eaad2d4fa3b7088e1a7902f0cb), CryptoSlate; the FAQ's
  page now reads "This article does not exist").
- **OpenFour**, four.meme's newer launch engine (June 2026): the anti-sniper fee "is accumulated in
  `vault.antiSniperQuoteAccrued()` and may be used by migration modules for buyback/burn behavior" (V,
  [openfour-docs integration guide](https://github.com/four-meme-community/openfour-docs)). DefiLlama's adapter books
  it as "kept by the vault for the migration buyback". On paper, that is the closest thing to BOOST anywhere: a buy of
  the coin at graduation, sized by a number you can read before it happens.
- **On-chain, Nov 14-15 (V, public BNB RPC, mechanism only).**
  - Classic four.meme (TokenManager2). The window was ~17.3 h, blocks 133,500,003-133,638,458: all the logs the free
    node keeps. In it: 1,279 launches, 10,813 buys and 5,805 sells. **One graduation.** Its migration transaction
    created the pool, added liquidity and renounced ownership. It had no swap: nothing bought the coin. The old
    TokenManager V1 logged nothing.
  - Two other rare events in that window were signed by four.meme's operator, ~10 hours apart. Each collected an
    older coin's PancakeSwap V3 fees (~1.0 BNB plus tokens), took ~1.6%, bought the coin with the ~1.0 BNB, and
    burned everything. That is a fee-sweep buyback: ~1 BNB, at no fixed time, on coins that graduated earlier.
  - OpenFour (same ~17 h): ~300 trades and **0 migrations**.
  - One graduation in ~17 h fits the volume: ~$0.5-0.9M a day of curve trading can't fill many 16-BNB curves.
- **Verdict: no.** A buyback that may or may not run, sized by whatever snipers paid, on ~1 graduation a day, is
  nothing to trade, even before the cost of a new chain. BNB blocks are 0.45 s (V). Private builders and sandwich bots
  are a known problem, though BNB Chain claims a 95% drop since its Good Will Alliance (R,
  [BNB Chain](https://www.bnbchain.org/en/blog/how-the-goodwill-alliance-slashed-sandwich-attacks-by-95)).

### Raydium LaunchLab: bonk.fun (LetsBonk), StonkFun, Sapling and ~5,000 "platforms" (Solana)

- **Mechanics (V, Nov 6):** a constant-product curve. The SOL default raise is 85 SOL. Raydium takes 0.25% and each
  platform sets its own fee (bonk.fun 1.25%). Migration goes to a Raydium CPMM pool with the LP burned or locked.
  Since an August upgrade it is CPMM-only, with creator LP locked (R,
  [Solana Compass](https://solanacompass.com/news/raydium-launchlab-mandates-cpmm-only-graduation-and-locks-creator-lp-at-token-migration)).
- **Flows:** 25% of Raydium's fee buys RAY. ~50% of bonk.fun's fees buy BONK (R; DefiLlama: 50% buy and burn plus
  8% to rewards). StonkFun buys STONK and its top-10 coins "every few minutes" (R). Sapling (on LaunchLab since Oct
  28) buys SAPLING (V: DefiLlama methodology). **None buys a new graduate**, in the program's 25 instructions or
  on-chain (V, Nov 6: no shared payer on new pools).
- **Graduations:** the migration wallet signed 498 successful transactions in 393 h: **~30 a day at most** across
  every platform (V, Nov 15). It was ~33 on Nov 6.
- **Porting:** the cheapest of all. It's the same chain and wallet, Jupiter routes CPMM pools, and the IDL is public.
  It would need a curve decoder, discovery and a migration watch: ~15-25% of the bot, mostly research/'s probe plus
  memebot/data/ and the curve maths in memebot/strategy/boost.py. But there is no buyer to sell into, and our trade
  without one lost on pump.fun. **No.**

### Meteora Dynamic Bonding Curve: Bags, Believe, Moonshot, Jupiter Studio, StockLaunch (Solana)

- **Mechanics (V, program source d231832, Nov 5):** a configurable curve. One keeper migrates every pool that reaches
  its raise into a DAMM v2 pool opened at the curve's end price, with at least 10% of the LP locked and a fixed 0.2%
  migration fee. Fees go to the partner (launchpad) and the creator, and Meteora buys MET. **No buyback instruction.**
- **Graduations:** the keeper signed 776 successful transactions in 23 h (809 a day; V, Nov 15), at one or two per
  migration: ~400-800 a day. They are small: 18 of 20 sampled on Nov 6 needed only a 10-12 SOL raise (pump.fun: 85).
  No platform wallet trades the new pools (V, Nov 6).
- **The names on it:** Bags ($18-28k a day of fees in November), Believe (wound down; $61 of fees in 30 days on Nov
  6), Moonshot (DefiLlama shows ~$0 for its app since Nov 8), Jupiter Studio (~$0). StockLaunch pairs coins with
  Backpack's tokenized stocks (R, Solana Compass).
- **No.** No buyer, raises a seventh of pump.fun's, volume ~$5M a day.

### Heaven, Boop (Solana)

Heaven: its own AMM with no curve, and fees buy LIGHT. Boop: 5% of each graduate's supply goes to stakers, a SELL
flow. Both show $0 of volume on DefiLlama for November (V). **Dead.**

### Pons V2 (Robinhood Chain)

- **Mechanics (V, [Pons docs](https://docs.ponsfamily.com/v2)):**
  - The whole supply sits on the curve, and graduation runs inside the buy that sells it out.
  - The pool is Uniswap v4 behind Pons's hook, LP locked forever. The snipe tax starts at 99% and is gone in 5 s.
  - **No purchase of the token at graduation.**
  - A creator may switch on a buyback slice of fees. It runs only when Pons's operator sweeps fees, is skipped when
    liquidity is thin, and the tokens vest over 5 years.
- **Flow:** opt-in, small, at the operator's timing. Nothing to stand in front of.
- **Chain:** an Arbitrum Orbit L2 with ~100 ms blocks and one first-come-first-served sequencer, no public mempool
  (R, [Chainstack](https://chainstack.com/what-is-robinhood-chain/amp/),
  [CryptoBriefing](https://cryptobriefing.com/robinhood-chain-10m-daily-transactions/)). That makes it a latency
  race, which a home PC loses.
- **Trend:** $118M a day on its curve on Sep 1-15, $2.5M now (V). Uniswap's zero-fee "Trade Pools" took half of
  launches within days of opening on Aug 5 (R,
  [The Defiant](https://thedefiant.io/news/defi/uniswaps-new-launchpad-out-launched-pons-on-its-first-day-on-robinhood-chain)).
  **No.**

### Elysium's launchpads: Ascend, Montra, Volta, Boxa (Kinetiq's Hyperliquid L2, live Nov 9)

- **Ascend's "standing bid"** (V: [DefiLlama's adapter](https://github.com/DefiLlama/dimension-adapters/blob/master/dexs/ascend/index.ts)
  and an integrator's notes, [ascendkit](https://github.com/zynorr/ascendkit)).
  - Part of each swap's fee funds a bid that the launchpad's hook uses to take the other side of sellers.
  - It fills only exact-input sells, only within ±2.5% of an average of recent prices, and at most a set amount per
    10-minute window. 80% of what it buys goes to an inventory treasury, 20% to a cohort treasury.
  - It is a cushion under the price, not a buyer that lifts it. You could sell into it, but only near the price you
    could have bought at.
  - The contracts aren't verified on the explorer, and the app is private-access (R).
- **Montra, Volta, Boxa:** fees buy back MONTRA (70% since Nov 10) or VOLTA. Creators can choose to send part of
  their fee share to buy back their own coin on every swap (V: DefiLlama methodologies). That is continuous and
  proportional to trading, and the buying is funded by the traders' own fees.
- **Trend:** a launch-week frenzy. Montra $25.7M on Nov 10 to $1.4M on Nov 14; Ascend $12.4M to $0.42M (V).
  **No.**

### Flap.sh (BNB Chain and others): the biggest non-pump.fun launchpad by fees

The curve migrates to PancakeSwap. Tax coins collect their tax in the token and **sell** it into the main pool once
it passes a threshold, on the next trade (V, [Flap docs](https://docs.flap.sh)). Dividends go to holders. No buyback
of the coin was found (R: RootData lists none). A predictable seller, not a buyer. **No.**

### Base: Clanker, Zora, the Base App

- **Clanker** (Farcaster-owned since Oct 2025, R): Uniswap v4 pools with fees to creators, and 20% of them to Clanker,
  which buys CLANKER. On Elysium (v5), part of each swap's tax is burned in the launched coin: continuous and small
  (V: DefiLlama methodology). Fees ~$19k a day in November, from a ~$8M week in Feb 2026 (R).
- **Zora:** the hook sells fees into the backing coin on every swap (V, Nov 6). Volume ~$1k a day (V). Base ended
  Creator Rewards in Feb 2026 and Coinbase's CEO said content coins "didn't work" (R,
  [The Defiant](https://thedefiant.io/news/blockchains/coinbase-ceo-says-base-s-content-coins-didn-t-work)).
- **No.**

### The rest

Virtuals (~$3k a day of fees), SunPump (Tron, not even tracked now), the Hyperliquid launchpads (LiquidLaunch, Alt
Fun: ~$0), Monad's nad.fun (~$80k of volume a week), the Arc and X Layer launchpads (each under $0.2M a week): all
too small to matter (V, DefiLlama).

## 3. What porting would cost

The bot is ~36,000 lines of Python (memebot/).

- **Another Solana launchpad: ~15-25%.** New discovery, a curve decoder, a migration and buyback watch, and price
  data. The wallet, Jupiter routing, live guards, costs, risk, Telegram and certification all carry over.
- **Another chain (BNB, Base, Robinhood, Elysium): ~40-50%, rewritten and re-audited.** memebot/data/ (~3,800 lines)
  and memebot/execution/ (~3,500) are Solana-specific. So is most of memebot/strategy/boost.py (~3,600), which holds
  pump.fun's curve and BOOST. New: an EVM wallet and key handling, RPC, routers and hooks, MEV protection and a cost
  model. All of that is on the path that touches real money.
- **Either way the proof restarts.** The certification needs 1,000+ buys, 14+ active days and a settled 28 days on
  the new venue's own paper data. That is months, even if a buyer existed.

## 4. Is any test worth it? The cheapest one is done

The cheapest first test was a one-day count on four.meme. It is the one venue whose own documents promise a
fee-funded buy at graduation. The questions were how many graduations a day, how many carry the buy, how big, and
when. It ran here for $0 on the public RPC, over the ~17 h the free node keeps, and the answer is in section 2: 1
graduation and no buy. Nothing else earns even that much effort.

What would reopen the question. Any one of these is enough:

1. **pump.fun launches coins, BOOST included, on another chain.** Then the first test is the same 24-graduation
   census as research/boost_monitor_calibrate.py: buys per coin, amount, signer, first and last buy times.
2. **A launchpad with 100+ graduations and $10M+ of curve volume a day announces a fixed buy of every new graduate**
   of at least ~10% of its raise, at a known time or spread over a known window. Then the same census applies.
3. **four.meme's graduations come back above ~100 a day** and its migration transactions start carrying the X Mode
   buy.

Re-check these once a month with the DefiLlama endpoints below (~10 minutes). Screen A1 (research/a1_screen.py,
Mondays until Jan 4) already covers a hidden second BOOST in Solana's busiest pools.

## 5. Method, sources, blinding

- **Volumes and fees (V numbers, R definitions):** `https://api.llama.fi/overview/dexs`, `/overview/fees`,
  `/summary/dexs/<slug>?dataType=dailyVolume` and `/summary/fees/<slug>?dataType=dailyFees`, read Nov 15 ~00:05 UTC,
  no key. Each platform's methodology text comes from the same API. The Ascend and four.meme adapters were read from
  DefiLlama/dimension-adapters.
- **Solana counts (V):** `getSignaturesForAddress` (the last 1,000, successful only) on the public RPC for LaunchLab's
  migration wallet `RAYpQbFN...`, Meteora's keeper `9rpVEL...` and BOOST's agent `HTVZVEQ...`.
- **BNB counts (V):**
  - Logs came from bsc-rpc.publicnode.com, which serves `eth_getLogs` but keeps only the last ~17 h of logs;
    bsc-dataseed refuses `eth_getLogs`, and both refuse archive state without a token. Receipts came from
    bsc-dataseed. A longer count needs a paid node or an indexer.
  - Classic four.meme TokenManager2 `0x5c952063...` and TokenManager V1 `0xec4549ca...`: every event in 8,000-block
    chunks, tallied by type. The rare types' four transactions were read whole.
  - OpenFour core `0xebe7b6c1...`: MigrateExecuted and TradeExecuted counted over the same window. Topics were taken
    from the adapter's sample transaction.
  - Python's own client was refused (HTTP 403), so the logs were fetched with plain curl at one request every 3 s.
- **Docs and code (V):** Pons v2 docs, OpenFour integration guide, ascendkit's flywheel notes, Flap docs, and
  research/LAUNCHPADS_NOV06.md for the LaunchLab IDL and Meteora DBC source read on Nov 6.
- **News (R):** linked inline. Plus Ideas.txt #18, #37, #44 and #297, research/MECHANICAL_FLOWS_NOV06.md,
  research/AGENT_BUYBACKS_NOV08.md and research/LP_MARKET_MAKING_OCT26.md (LPing loses in every pool class, so it is
  no way into these venues either).
- **Blinding:** mechanism and market-level data only: platform volumes and fees, signature and event counts, event
  layouts, raise sizes, and the BNB spent by four.meme's fee sweeps. No price, return or outcome of any coin was
  computed or read, and no journal, export or BOOST-rule result was opened. The pump.fun figure is a count of the
  agent's buys. Nothing for research/EXPOSURE_LOG.md.
