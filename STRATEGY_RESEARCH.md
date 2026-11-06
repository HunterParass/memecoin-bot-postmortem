# Strategy Research: what actually works (and what doesn't) in memecoins, Sept 2026

This is round two of the research, focused on **strategies**: entries, exits, filters, sizing and market
regime. Round one (market structure and infrastructure) is in [RESEARCH.md](RESEARCH.md). Every
finding lists its source and how much to trust it. The last section lists what was changed in the
bot because of it.

> **Status, Oct 13.** Written before the BOOST strategy (Sept 30). The filters and exits in section 6 were built for
> the migration, momentum, curve, copy and swing strategies, which are all **off**: each lost to random entries or
> after fees on real data (research/REAL_DATA_RESULTS.md, research/POSTMORTEM.md). Only BOOST runs, and it uses none
> of section 6 except the cost check. Section 7's open questions, answered:
> 1. **Stops:** BOOST has none; a -50% stop lost on every set (Ideas #291).
> 2. **Migration strategy:** no edge, -7.2% a trade at real PumpSwap fees on 1,125 replayed graduations: off.
> 3. **Base-then-breakout:** -8.1% a trade, worse than random entries (-6.0%) on 507 unbiased trades: not used.
> 4. **Tweet-riding:** after graduation, tweet links did no worse than profile links (27k graduations); social links
>    don't apply at BOOST's 85% buy (RESEARCH.md, table).
> Section 2a's Telegram claim, 2e's timing and 5's regime were re-checked for BOOST: see RESEARCH.md's table, Ideas
> #285 (night hours, measuring) and #295 (exits by regime: no).

Evidence strength: **Strong** = peer-reviewed or large dataset with a proper time split.
**Medium** = large practitioner dataset or a single study. **Weak** = anecdotal or survivor-biased
backtest.

---

## 1. The uncomfortable headline

| Finding | Evidence |
|---|---|
| On 21,511 real pump.fun trade setups (Sept 2026, costs and exits modeled honestly), **the best filter combination still lost ~17% per trade.** Filters raised the average from ×0.03 to ×0.83 per trade. "The remaining gap is exits." | **Medium-Strong.** Poump Lab / solagents: 380k episodes from their own validator, time-split model with AUC 0.817 |
| An equal-weight portfolio of the top 10 memecoins returned **−78.7%** from Jan 2025 to Feb 2026 (BTC −30.7%, S&P +17.8%, gold +92.5%). Max drawdown 82.7%, annualised volatility 104%, correlation to BTC 0.78 | **Strong** (Krause, SSRN 6292920) |
| **82.9% of memecoins that returned >100% show evidence of artificial growth**: wash trading, or "LP-based price inflation" where 1–2 actors push a thin pool with small buys. Wash trading shows a median 1,772% volume jump vs the previous day | **Strong** (USENIX Security 2026, 34,988 tokens) |
| Survivor-biased candle backtests routinely show 80%+ win rates and +50%/trade. The same team's live paper trial then made **zero trades in its first day**, because the strict filters found nothing | **Weak** as evidence of edge; **strong** as a warning |

**What this means for us:** the default posture (paper first, strict filters, small size, exits
that assume the worst) is right. Early bonding-curve trading is the least profitable place to
compete (curve strategy stays **off** by default). Holding memecoins is worse than trading them.

---

## 2. Entry signals that carry information

### 2a. Social link *quality* beats social link *presence*
- A bare `x.com/<handle>` profile link: tokens graduate **9.5%** of the time. No link: 2.5%.
  **A link to someone else's tweet: 1.1%**, despite attracting the *most* volume.
  "Riding a tweet pumps the chart without building a coin." (Medium, Poump Lab, Sept 2026)
- Telegram channel present: 1.49% vs 0.17% graduation (8.9×), the largest hazard ratio in the
  832k-launch survival study. (arXiv 2607.02823;(CORRECTED Nov 6, research/ANOMALY_LITERATURE_NOV06.md: the preprint was revised into a negative finding; its data saw only ~6 min after each launch, and v4 reports the model fails on a later holdout, AUROC 0.86 in sample, 0.46 out: the ~9x lift is unreliable)
- → **Built:** the bot now classifies X links (profile / community / tweet) and scores a
  tweet-link as a *negative* signal.

### 2b. Holders vs traders (retention)
- On 15.1B rows of Solana trades, the **holder** signal was 64% stronger than the trader signal on a
  risk-adjusted basis (5.55× vs 3.39×). 5,000 traders with 200 holders = 96% flippers. 5,000 traders
  with 3,000 holders = 60% retention, i.e. real conviction. (Medium, practitioner production data)
- → **Built:** a `holder_retention` = holders / 24h traders signal in scoring and ML features.

### 2c. Creator history
- Serial deployers degrade results **monotonically**: 0 prior launches ×0.75 per trade, 3+ prior
  launches ×0.44. (Medium, Poump Lab)
- "X profile + ≥15 traders + buying + dev still holding + not a serial deployer": 44.1% win rate
  (vs 22.4% for everything) and 48.7% graduation (vs 6.3%). (Medium)
- → **Built:** reputation penalty that scales with the creator's lifetime launch count (on top of the
  existing 24h serial-launcher hard reject).

### 2d. Manipulation tells (to AVOID, not to chase)
- LP-based price inflation: 1.96 participants on average, and 66.7% of cases are a single actor.
  A big price move with very few buys is the tell. (Strong, USENIX 2026)
- Wash trading: huge volume spikes relative to the prior baseline with little organic activity.
- Entity-linked analysis: public top-10 holder numbers **understate** real concentration, because one
  entity runs many wallets. (Medium-Strong, Binance research, arXiv 2506.05359)
- Top-100 address concentration above 70% is common and is one of the clearest reasons memecoins
  break suddenly. (Strong, arXiv 2512.00377 "Measuring Memecoin Fragility")
- → **Built:** "thin-pool inflation" and "wash spike" risk flags from snapshot data; FDV/liquidity cap.

### 2e. Timing
- Median time from launch to graduation is ~4.4 minutes. The median coin trades for only
  **2 minutes / 8 trades**. p75 is 38 minutes. (Strong: arXiv 2602.14860; Medium: Poump Lab)
- Best launch window: Tue–Thu, 15:00–21:00 UTC (3–4× more active traders). (Weak–Medium, practitioner)
- The bot's ML features already include hour-of-day. Let the model learn the timing effect rather
  than hard-code it.

### 2f. Where to enter after graduation
- Common practitioner approach: let the post-graduation dump play out and enter on a higher low or a
  laddered dip (−20/−40/−60%). The first 30 minutes matter most. (Weak–Medium)
- A quantified "base then breakout" pattern from another team: 10-minute range ≤25%, at most one
  collapse candle, price ≥60% of the credible peak, 15-minute trend between 0.90× and 1.25×. In
  their sample it lifted win rate 68% → 81% on 1-minute candles. **Survivor-biased sample;
  treat as a hypothesis.** (Weak)
- → **Built:** as `memebot backtest --rule base`, so you can test it on *your own* unbiased
  `new_pools` history before any live use.

### 2g. Exchange listings (event trading)
- Average abnormal return is +5.7% on listing day and +9.2% over ±3 days, concentrated on a few
  exchanges (Binance +14.7% day-of in the older sample). Mostly priced in by the time a bot sees it.
  (Strong but older, Ante 2019)
- Not built. Listed as a future idea.

---

## 3. Exits: where the remaining edge (or loss) is

- The Poump Lab team found entry filters closed most of the gap, and "the remaining gap is exits".
  Their fill rule is worth copying and **is what our backtester already does**: exit price = the
  *worse* of trigger level and observed price. Booking the observed price on a take-profit once
  recorded a fictional +84% fill on a +30% target.
- Trailing distance should scale with volatility: roughly 2–5% for BTC/ETH, 8–12% for mid-caps,
  12–20% for volatile altcoins, with 15% "often the floor that survives normal chop". A fixed
  trail gets shaken out on high-volatility tokens and gives back too much on calm ones.
  (Medium, practitioner consensus)
- → **Built:** optional volatility-adaptive trailing stop (`exits.trailing_vol_mult`). The trail
  distance becomes k × the token's own recent volatility, clamped between floors and caps.
- Practitioner exit sets that came out of real (biased) backtests: stop 35–40%, bank 30% at 1.35×,
  trail 25–30%, time stop 4–8h. Wider stops than ours, because memecoin noise is large. Our
  defaults (momentum 15%, migration 22%) are **tighter** and will stop out more often on noise.
  **Don't change this blindly.** It's exactly what `memebot backtest` plus paper trading should
  settle. The nightly Claude review is set up to spot it ("stop loss" dominating exit reasons with
  tokens recovering afterwards).

---

## 4. Position sizing

- Kelly sizing assumes you know your edge. Under fat tails and noisy estimates, "the left half of the
  Kelly curve is forgiving and the right half is lethal". Pros use ¼–½ Kelly, and only after 200–500
  trades of data. Half-Kelly keeps ~75% of the growth with far smaller drawdowns. (Medium)
- Our fixed-fractional risk sizing (1.5% risk per trade) is the right starting point. Kelly
  (Ideas #28) should wait until the journal has 200+ trades per strategy.

---

## 5. Market regime (when to trade at all)

- Memecoins moved closely with BTC in 2025–26 (correlation 0.78), and a buy-and-hold memecoin basket lost
  ~79%. Regime matters more than token picking. (Strong)
- Leading indicators of a meme season: pump.fun daily volume and graduations per day, returning users,
  daily active addresses. (Medium)
- Structural shift in 2026: tokenized stocks overtook memecoins in Solana spot DEX volume on June 23
  (17% vs 12%). Memecoins bounced back to 29% by late summer. Launchpads now pair memes against
  tokenized stocks (StonkFun on Solana; Pons on Robinhood Chain, where ~25% of volume is
  stock-priced). (Medium-Strong)
- **Pons (Robinhood Chain)**: 124,016 launches and 1,362 graduations by Aug 31, 2026, a **~1.1%
  graduation rate, about 5× pump.fun's**. Newer, less crowded, EVM/Uniswap v4. The most interesting
  expansion target (Ideas #37).
- The bot's regime detector already uses SOL trend, graduations per hour and its own recent win rate.

---

## 6. What changed in the bot because of this research

| Change | Why (section) |
|---|---|
| X link classifier: profile / community / tweet, with tweet-riding scored as negative | 2a |
| Holder retention (holders / 24h traders) in scoring and ML features | 2b |
| Creator lifetime-launch penalty (scaled) from the reputation DB | 2c |
| Thin-pool inflation flag (large price move on very few buys) | 2d |
| Wash-spike flag (volume spike + low organic score) | 2d |
| Hard cap on FDV/liquidity (default 60×), a fragility filter | 2d |
| Round-trip quote at the **actual position size** before every buy (max 12% loss), replacing the fixed 0.1 SOL test sell | practitioner best practice (§3 of the second repo's design) |
| `memebot backtest --rule base`: the base-then-breakout entry, to test on your own data | 2f |
| Optional volatility-adaptive trailing stop | 3 |

## 7. Open questions only live paper data can answer
1. Are our stops too tight for memecoin noise? Compare stop-loss exits against what those tokens did
   next (the outcome tracker records it).
2. Does the migration strategy have any edge after costs? The synthetic sim says probably not.
   Real paper data decides.
3. Does the base-breakout rule beat random entries on unbiased `new_pools` history?
4. Does tweet-riding actually predict worse outcomes in *our* traded set, not just in graduation stats?

## Sources
- [Poump Lab / solagents: 380k-episode dataset, held-out model, "what the data says" (GitHub)](https://github.com/unretain/solagents)
- [AI-memes-strat: practitioner backtests, base-entry filter, round-trip checks (GitHub)](https://github.com/KrazySnipeOof/AI-memes-strat)
- [A Midsummer Meme's Dream: market manipulation in memecoins (USENIX Security 2026, arXiv 2507.01963)](https://arxiv.org/abs/2507.01963)
- [Krause: An Empirical Analysis of Meme Coin Performance 2025–2026 (SSRN)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6292920)
- [Measuring Memecoin Fragility (arXiv 2512.00377)](https://arxiv.org/abs/2512.00377)
- [Entity-linked address analysis for meme token liquidity risk (arXiv 2506.05359)](https://arxiv.org/abs/2506.05359)
- [The Memecoin Phenomenon: Solana/pump.fun study (arXiv 2512.11850)](https://arxiv.org/abs/2512.11850)
- [Pump.fun graduation survival analysis / social presence (arXiv 2607.02823)](https://arxiv.org/abs/2607.02823)
- [Predicting the success of new crypto-tokens: the Pump.fun case (arXiv 2602.14860)](https://arxiv.org/abs/2602.14860)
- [PoliFi tokens and the Trump effect (arXiv 2512.06036)](https://arxiv.org/abs/2512.06036)
- [Bridging Culture and Finance: multimodal memecoin analysis (arXiv 2412.04913)](https://arxiv.org/abs/2412.04913)
- [The Memecoin Trading Encyclopedia: 15.1B-row production data (Medium)](https://medium.com/@rakesh.therani/the-memecoin-trading-encyclopedia-35-concepts-backed-byproduction-data-6745ab79d1c9)
- [Intraday return predictability in crypto: momentum, reversal, or both (ScienceDirect)](https://www.sciencedirect.com/science/article/abs/pii/S1062940822000833)
- [Short-term reversal, momentum and liquidity effects in crypto (ScienceDirect)](https://www.sciencedirect.com/science/article/pii/S1057521921002349)
- [Market reaction to exchange listings of cryptocurrencies (Ante, SSRN)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3450301)
- [Position sizing under fat tails: when Kelly is too aggressive](https://hmaquant.substack.com/p/position-sizing-under-fat-tails-when)
- [Stop loss strategies for crypto: fixed vs trailing vs ATR (2026)](https://trendrider.net/blog/stop-loss-strategies-crypto-trading-2026)
- [Meme Launchpad 2.0: anti-sniper curves and professionalization (bex.co)](https://bex.co/blog/2026/04/22/meme-launchpad-2-pump-fun-letsbonk-anti-sniper-bonding-curve-professionalization)
- [Tokenized stocks flip memecoins in Solana spot volume (Solana Compass)](https://solanacompass.com/news/tokenized-assets-flip-memecoins-in-solana-spot-volume-as-daily-equity-trading-hits-644m-all-time-high)
- [Memecoins reclaim 29% of Solana spot DEX volume (Bitget News)](https://www.bitget.com/news/detail/12560605560645)
- [Pons launchpad API on Robinhood Chain (Bitquery)](https://docs.bitquery.io/docs/blockchain/robinhood/pons-api/)
- [Best time to launch on pump.fun](https://solbundler.app/blog/best-time-launch-pump-fun)
- [Pump.fun meme season indicators (CoinDesk)](https://www.coindesk.com/markets/2026/01/06/solana-memecoin-frenzy-sends-pumpswap-trading-volume-to-record-usd1-2-billion)
