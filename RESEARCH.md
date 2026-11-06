# Memecoin Market Research: September 2026

This is the research behind the bot's design: what the market looks like right now, where the money is
made and lost, what infrastructure exists, and which choices follow from that. It is written for someone
new to trading. Sources are listed at the bottom.

> **Status, Oct 13.** Written Sept 23, before the BOOST strategy existed (research/POSTMORTEM.md, Sept 30), for a
> bot that scored brand-new launches. Sections 1-3 and 5 are still background. What the bot does now: it buys
> pump.fun coins at 85-97% of the graduation market cap and sells into pump.fun's buyback after graduation, with
> no stop-loss (Ideas #291) and no take-profit ladder, so section 6's exits describe the original design, not
> today's. Each finding in the table below now says what our own data showed. Current numbers:
> research/LIVE_READINESS.md (go/no-go), research/COSTS.md (costs), Ideas.txt (every idea and its status).

> **Read this first.** Memecoins are among the riskiest things you can trade. Most tokens go to zero,
> often within an hour. A bot does not remove that risk. It lets you apply rules consistently, faster
> than a person can, and without emotion. It does not guarantee profit. The bot starts in **paper
> trading** mode (fake money, real data), and you should keep it there until the journal shows a
> positive result over hundreds of trades.

---

## 1. The market right now (Sept 2026)

| Metric | Value | Why it matters |
|---|---|---|
| Total meme category market cap | ~$35B, ~$3B daily volume | Big enough to trade; attention is concentrated in a few names |
| Solana memecoin market cap | ~$4B+, up to ~$1B daily volume on active days | Solana is still the main place new memecoins launch on-chain |
| SOL price | ~$117 (Sept 21 high since Jan), BTC > $86k | Memecoins move with SOL and risk appetite; a falling SOL means a bad meme market |
| pump.fun launches | **30k–52k tokens per day** (Aug–Sep 2026) | Almost all of them are noise; filtering is the whole game |
| pump.fun graduation rate | **~0.2%** (May–Jun 2026, 832k launches); was 0.63% in late 2025 | 99.8% of launches never reach a real DEX pool |
| Pump.fun profitable wallets | 73% in Apr 2026 (up from 30% in Jun 2025) | But 65% of winners made $1–$500/month; only 5.4% made >$1k. Losing traders also left the platform |
| Launchpad competition | pump.fun (~40–60% of Solana share), LetsBonk (took 49.8% briefly in Jul 2026), StonkFun (Aug 2026, stock-paired pairs on Raydium LaunchLab), Pons (Robinhood Chain, ~$625M/day in early Sep) | Attention moves between venues quickly. The bot should be built so new venues can be plugged in |

**Current narratives:** AI-agent tokens (PIPPIN, FARTCOIN-style), PolitiFi (TRUMP), NFT-linked community
coins (PENGU, BONK), and "ecosystem" coins. Narratives rotate every few weeks. A token that matches the
current narrative gets more attention, but no narrative filter keeps working for long.

**Regime observation:** meme volume rose again in late Aug and Sep 2026 while SOL rallied. Memecoin
returns depend heavily on the market regime, so the bot includes a regime module that shrinks position
sizes when conditions are cold.

---

## 2. How a Solana memecoin lives and dies

```
 create (pump.fun / bonk.fun / LaunchLab / Meteora DBC)
   │  bonding curve: price is a formula, buys push price up; no LP can be pulled
   │  ~99.8% die here (timeout / abandoned)
   ▼
 graduation ("migration")  ~ curve is full (pump.fun: all 793.1M curve tokens sold)
   │  liquidity moves to PumpSwap (pump.fun) or Raydium (LaunchLab, 85 SOL threshold)
   │  LP tokens are burned (pump.fun), so a classic "pull the liquidity" rug is impossible
   ▼
 post-migration AMM trading
   │  "graduation pump" often followed by a "post-graduation dump" as curve buyers exit
   │  starting pool is thin (~$10–15k per side), so price impact is huge
   │  if there's no activity 15–30 min after graduation, the token is usually dead
   ▼
 a very small number become "runners" ($1M → $100M+ market cap) that trend for days or weeks
```

### pump.fun bonding curve (exact, from the official program docs)
- Program: `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`; PumpSwap AMM: `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA`
- Supply: 1,000,000,000 tokens (6 decimals). Initial **virtual** reserves: 30 SOL / 1,073,000,000 tokens.
  Real tokens sold on the curve: 793,100,000.
- Constant product: `price = virtual_sol / virtual_tokens`; market cap = `virtual_sol * supply / virtual_tokens`.
- Curve completes when real token reserves hit 0, which takes roughly 85 SOL of real deposits. Starting market
  cap is ~28 SOL; at completion it's ~410+ SOL.
- **Fees (dynamic since Sept 2025, "Project Ascend")**: about 1.25% total per trade on the curve (0.95%
  protocol plus 0.30% creator). Canonical PumpSwap pools start at ~1.25% for new graduates and step down as
  market cap rises (~0.30% above $20M). The bot's cost model uses these numbers. Checked on-chain Oct 13 (the fee
  program's own config, and real trades on a mainnet fork, Ideas #311): unchanged. Half of the 0.95% protocol fee
  now funds the BOOST buyback; the buyer pays the same 1.25%.
- New in 2026: USDC-paired coins (`buy_v2`/`sell_v2`), "holder rewards" coins where the creator fee goes to
  holders, and "Mayhem mode", where an AI agent trades the coin for its first 24h using an extra 1B minted
  tokens. Mayhem coins behave differently, so the bot flags them.

---

## 3. Where the money actually goes (who wins, who loses)

1. **Insiders and bundlers win first.** Devs buy their own launch from dozens of fresh wallets in the same
   block (a "bundle"), which makes the holder list look spread out. They sell into the first real buyers.
2. **Snipers are organized.** A June 2026 study found **1,012 persistent wallet rings** (2,965 addresses; CORRECTED Nov 6, research/ANOMALY_LITERATURE_NOV06.md: the preprint has withdrawn all its numbers)
   that buy early together across 166k launches. Their apparent "lift" on a token is mostly
   *selection*: they pick better launches, but they don't create the organic follow-through. For us this
   means **sniper-ring presence is a quality signal and a dump risk at the same time**.
3. **Fake activity is everywhere.** Wash trading, bump bots, and comment bots inflate volume and holder
   counts. Jupiter's **Organic Score** (0–100) exists to filter this out, and the bot uses it.
4. **Token-2022 traps.** Tokens with **Permanent Delegate** can take or burn your tokens after you buy.
   Others use **transfer hooks** (a sell can be made to fail), **non-transferable** mints, **pausable**
   mints, or **default-frozen** accounts. Losses to Permanent Delegate abuse were estimated at $50M+ in
   Q1 2026 alone. **The bot rejects these outright.**
5. **Classic authority rugs.** Mint authority still enabled (they can print more) or freeze authority still
   enabled (they can freeze your account, a honeypot). The bot rejects these outright.
6. **MEV and sandwich bots.** About 11% of Solana blocks contained at least one sandwich attack in one
   3-month sample. Memecoin traders set high slippage, which makes them easy targets. Activity peaks from
   12:00 to 20:00 UTC and on Fridays and Saturdays. Defenses: tight slippage, Jito bundles or protected
   senders, and smaller order size relative to pool depth.
7. **Latency games at block 0 are not winnable for a Python bot on a home connection.** Pro sniping needs
   co-located, staked infrastructure. **Our edge has to come from better filtering, discipline, and risk
   control, not from speed.**

### What the research says predicts outcomes
| Finding | Source | How the bot uses it (status Oct 13) |
|---|---|---|
| Rugs can be predicted from the **first 5 minutes** of trading (XGBoost, AUC-PR ~0.76–0.80) using 23 features: tx counts, unique buyers/sellers, SOL volumes, buy/sell ratios, price change, volatility, timing | "Catching the Rug" (arXiv 2608.20271, 6.4M tokens) | `analysis/flow.py` computes the same families of features. **Tested on BOOST coins, no signal:** the pool's first seconds after graduation add nothing to the price (Ideas #275, pre-registered); the climb's trades before our buy don't tell the coins that won't graduate (#183, #307) |
| Tokens that advertise a **Telegram** channel graduate at **1.49% vs 0.17%** (8.9× lift). Each extra social channel adds a little more | Graduation survival analysis (arXiv 2607.02823, 832k launches) (CORRECTED Nov 6, research/ANOMALY_LITERATURE_NOV06.md: the preprint was revised into a negative finding; its data saw only ~6 min after each launch, and v4 reports the model fails on a later holdout, AUROC 0.86 in sample, 0.46 out: the ~9x lift is unreliable) | Recorded on every coin (Ideas #113). **Checked, doesn't apply to BOOST** (it's about coins at launch; we buy at 85% of the curve, where 85-90% graduate anyway): 221 of our rule's 226 coins list a social, and on ~27k graduates coins with no socials did best after graduation (research/REAL_DATA_RESULTS.md B); the preprint's model fails on new data (research/BEYOND_BOOST.md) |
| Sniper cohorts target better launches (+16% first-30-min buyers after matching) | arXiv 2607.02795 (CORRECTED Nov 6, research/ANOMALY_LITERATURE_NOV06.md: the preprint has withdrawn all its numbers) | **Tested, no signal for BOOST:** coins pumped by a group or by repeat "graduation farmers" did no worse at 85% (#83, #180, #205: chance level; #256). Holder groups by funding wallet are recorded (#61) |
| Copy-trading **KOL wallets** loses to manipulation (bundle bots, comment bots). A filtered multi-agent system reached only **~3% average return per coin** after frictions | ACM Web Conf 2026 (arXiv 2601.08641) | **Tested on our own walk-forward, failed** (#70): skill doesn't last and copiers pay an imitation penalty (research/PROFITABLE_BOTS.md). Off |
| Graduation probability depends on SOL already in the curve plus behavioral variables | Marino et al. (arXiv 2602.14860) | BOOST buys at 85-97% of the curve, where 85-90% graduate. A graduation model on our own shadow trades is built but only measured (#153: AUC 0.59, not passed); it gates nothing |
| Only ~0.2% of launches graduate; fewer than half of new tokens still trade after a day | Multiple | A coin still on the curve is sold by the 120-minute time stop. Selling earlier (5-60 min, or at +1%) lost on every set (#306) |

---

## 4. The cost problem (the biggest thing new traders miss)

Every round trip (buy + sell) pays:

| Cost | Typical size |
|---|---|
| pump.fun curve fee | ~1.25% each way (~2.5% round trip) |
| PumpSwap new-graduate fee | ~1.25% each way, lower for bigger caps |
| Jupiter platform fee (Meta-Aggregator `/order`) | **0.5% for tokens < 24h old**, 0.1% otherwise; the Router path (`/build`) is 0% |
| Aggregator/API fee (e.g. PumpPortal trade API) | ~0.5% |
| Priority fee + Jito tip | 0.001–0.01 SOL per tx (a fixed cost; see below) |
| Slippage + price impact | 1–10%+ on thin pools |

**Fixed costs dominate small trades.** A 0.005 SOL tip on a 0.1 SOL buy is **5% before the price even
moves**. On a 1 SOL buy it's 0.5%. The bot's `CostModel` estimates total round-trip cost and **refuses
trades whose expected move doesn't clear costs by a safety multiple**. On brand-new tokens a realistic
round trip is **5–12%**, so a trade has to gain that much just to break even.

Since Oct 5 the bot swaps through Jupiter's fee-free `/build` (no aggregator fee) with 0.0001 SOL priority fees
and no Jito tip, and closes each token account to get its rent back: a BOOST round trip at ~0.05 SOL measures
~4.6% (research/COSTS.md; on a mainnet fork, Oct 13, ~2.9% for the venue fees, impact and transaction fees alone).

---

## 5. Infrastructure available (what we build on)

| Need | Choice | Notes |
|---|---|---|
| New pump.fun tokens + migrations (real time) | **PumpPortal WebSocket** `wss://pumpportal.fun/api/data` | `subscribeNewToken` and `subscribeMigration` are free. Token/account trade streams are metered (0.01 SOL per 10k events) |
| Broad market scan (all DEXs) | **DexScreener API** | Free; 60 req/min on profile/boost endpoints, 300 req/min on pairs. Up to 30 tokens per call |
| Token safety + organic metrics | **Jupiter Tokens API v2** | `audit.mintAuthorityDisabled`, `freezeAuthorityDisabled`, `topHoldersPercentage`, `isSus`, `organicScore`, per-window buyer stats |
| Rug risk report | **RugCheck API** `/v1/tokens/{mint}/report(/summary)` | Score, risk list, LP lock %, insider networks |
| Swaps (live) | **Jupiter Swap API v2** `api.jup.ag/swap/v2/order` + `/execute` | Needs a free API key (Free tier = 1 req/s!). `/execute` lands the tx for you with RTSE slippage + MEV protection |
| Bonding-curve swaps | PumpPortal `trade-local` (unsigned tx you sign yourself) or Jupiter | Non-custodial: your key never leaves your machine |
| Chain reads | Solana RPC (**Helius** free: 1M credits/mo, 10 req/s) | `getAccountInfo` (jsonParsed) for mint extensions; `getTokenLargestAccounts` for holders |
| Tx landing | Jito bundles / Helius Sender | Tip floor at `bundles.jito.wtf/api/v1/bundles/tip_floor`; 95%+ of stake runs Jito |
| Candles for backtests | GeckoTerminal API (free, ~10–30 req/min) | OHLCV by pool |
| Historical launch data | **RED-PUMP-2026** (Zenodo, CC-BY-4.0): 860k launches with outcomes | Good for calibrating the curve strategy |
| Social data | X API is pay-per-use ($0.005/read); third-party resellers are 90–99% cheaper | Optional, see Ideas.txt |

**Rate limits drive the architecture.** Jupiter Free is 1 req/s *per organisation*, so the bot uses a
shared token-bucket limiter per API and batches lookups (Jupiter tokens: 100 mints per call,
DexScreener: 30).

---

## 6. Strategy conclusions (why the bot is built the way it is)

1. **Safety filters come before any scoring.** One rug can wipe out ten winners. Hard rejects cover
   mint/freeze authority, dangerous Token-2022 extensions, `isSus`, extreme holder concentration,
   RugCheck danger, and failed sellability checks. No score can override them.
2. **Trade survivors, not lottery tickets, by default.** The default strategies trade **post-migration**
   and **established trending** tokens, where rug risk is lower and liquidity is real. The bonding-curve
   strategy is included but **off by default** because it is the highest-risk mode.
3. **Size positions small and cap the downside.** Default risk is 1–2% of bankroll per trade, at most 5
   open positions, a daily loss limit that halts trading, and a max-drawdown kill switch.
4. **Exits matter more than entries.** Every position gets a hard stop loss, a take-profit ladder (take
   the initial stake out at 2×), a trailing stop once in profit, a time stop, and emergency exits on
   liquidity collapse or dev/insider selling.
5. **Account for costs.** Every entry needs expected edge > round-trip cost × a safety multiple.
6. **Log everything.** Every candidate, rejection reason, score, fill, and exit goes to SQLite. After a few
   weeks of paper trading this becomes the labeled dataset for training an ML model on *our* data (the
   same approach as the Catching-the-Rug paper).
7. **Treat the market regime as an input.** Hot markets get full size and cold markets get small size.
   A daily loss streak triggers a cooldown.

---

## 7. Honest expectations

- In the April 2026 peak, 65% of *profitable* pump.fun wallets made **under $500/month**. Large gains
  are rare and usually come from a handful of runners.
- Expect a **low win rate (25–40%)** with a few big winners paying for many small losses. The exit logic
  is designed around that shape.
- Execution in live trading is always worse than in paper trading. The paper engine adds slippage,
  fees, latency, and failed transactions on purpose, but reality will still differ.
- **Never trade money you can't afford to lose. Use a fresh wallet holding only your trading bankroll.**

---

## Sources

- [Crypto.com Market Pulse, 2026-09-07 (launchpad volume, Pons vs pump.fun)](https://crypto.com/us/market-updates/crypto-market-pulse-weekly-2026-09-07)
- [CoinDesk: Pons fees on Robinhood Chain (2026-09-03)](https://www.coindesk.com/tech/2026/09/03/a-memecoin-making-app-becomes-crypto-s-top-fee-generators-as-robinhood-chain-activity-explodes)
- [CoinGecko: Memecoin Launchpad Wars (pump.fun, StonkFun, Pons)](https://www.coingecko.com/learn/memecoin-launchpad-wars-pumpfun-stonkfun-ponsfamily)
- [The Block: launchpad war flips as LetsBonk collapses](https://www.theblock.co/post/367266/solana-memecoin-launchpad-war-flips-again-as-pump-takes-top-spot-amid-letsbonk-collapse)
- [blocmates: What is StonkFun](https://www.blocmates.com/articles/what-is-stonkfun-heres-how-it-works)
- [DEXTools: pump.fun graduation collapse 2026](https://www.dextools.io/news/pump-fun-graduation-collapse-solana-fees-2026)
- [Solana Compass: 42,000 launches in 24h](https://solanacompass.com/news/pumpfun-launched-42000-tokens-in-one-day-fewer-than-2-will-ever-reach-a-dex)
- [arXiv 2607.02823: Pump.fun Graduation Regime Windows / social-presence effect](https://arxiv.org/abs/2607.02823)
- [Zenodo: RED-PUMP-2026-v1 dataset](https://zenodo.org/records/21923106)
- [arXiv 2607.02795: Coordinated Sniper Cohorts on Pump.fun](https://arxiv.org/abs/2607.02795)
- [arXiv 2608.20271: Catching the Rug](https://arxiv.org/abs/2608.20271)
- [arXiv 2601.08641: Resisting Manipulative Bots in Meme Coin Copy Trading](https://arxiv.org/html/2601.08641v1)
- [arXiv 2602.14860: Predicting the success of new crypto-tokens: the Pump.fun case](https://arxiv.org/abs/2602.14860)
- [CoinGecko research: Pump.fun traders are making a comeback](https://www.coingecko.com/research/publications/pump-fun-traders-are-making-a-comeback)
- [pump-fun/pump-public-docs (official program docs)](https://github.com/pump-fun/pump-public-docs)
- [pump.fun docs: fees](https://pump.fun/docs/fees) · [Project Ascend fee summary](https://smithii.io/en/project-ascend-update/)
- [Jupiter developer docs (Swap V2, Tokens V2, Price V3, rate limits)](https://github.com/jup-ag/docs)
- [PumpPortal API README](https://github.com/thetateman/Pump-Fun-API) · [PumpPortal data API](https://pumpportal.fun/data-api/real-time/)
- [DexScreener API limits](https://uwuu.ai/blog/dexscreener-api)
- [RugCheck](https://rugcheck.xyz/) · [RugCheck Python wrapper](https://github.com/ccan23/rugcheck)
- [Helius pricing / plans](https://www.helius.dev/docs/billing/plans) · [LaserStream WebSockets](https://www.helius.dev/blog/laserstream-websockets)
- [Chainstack: Jito bundles & tips 2026](https://chainstack.com/jito-explained-bundles-tips-mev-solana/) · [Jito low-latency send](https://docs.jito.wtf/lowlatencytxnsend/)
- [Helius: Solana MEV report](https://www.helius.dev/blog/solana-mev-report)
- [DEV: Permanent Delegate burn scam (Token-2022)](https://dev.to/ohmygod/solanas-permanent-delegate-burn-scam-how-token-2022-extensions-power-2026s-largest-automated-rug-4579)
- [DEV: Token-2022 traps that drain AI trading agents](https://dev.to/mrwizardlyloaf/token-2022-traps-that-drain-ai-trading-agents-and-how-to-screen-them-33bo)
- [DEXTools: On-chain risk checklist 2026](https://www.dextools.io/tutorials/how-to-trade-solana-meme-coins-safely-using-on-chain-tools)
- [Coin Bureau: Axiom review 2026](https://coinbureau.com/review/axiom-trade-review) · [GMGN: best meme trading platforms 2026](https://gmgn.ai/blog/best-meme-coin-trading-platforms-2026/)
- [CryptoRank: SOL September 2026](https://cryptorank.io/news/feed/7ea7a-solana-price-prediction-september-2026-network-growth-puts-150-in-focus)
- [X API pricing 2026](https://postproxy.dev/blog/x-api-pricing-2026/)
- [Pump.fun Mayhem mode](https://pump.fun/docs/mayhem-mode) · [LaunchLab / 85 SOL graduation](https://crypto.news/solanas-raydium-rolls-out-launchlab-after-split-with-pump-fun/)
