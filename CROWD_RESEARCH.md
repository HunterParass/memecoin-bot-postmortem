# Who is on the other side of our trades? (research round 3, Sept 2026)

Every memecoin trade has someone on the other side. Most of them follow a playbook: a bot
preset, a popular filter, a copy-trade feed, or a protocol rule. A playbook is predictable, and
a predictable flow can be planned around. This document maps the main playbooks in the
Solana memecoin market as of September 2026, and how the bot uses each one: to avoid being
someone's exit liquidity, to time entries around mechanical buyers, and to sell before the
crowd does.

The line we keep: we only read **public market data** and choose **when and at what price we
trade**. Sandwiching other users, spoofing, wash trading, bundling our own launches, and fake
social activity stay on the "never" list (Ideas.txt, section F).

> **Status, Oct 13.** This round found pump.fun's BOOST (section 2A), which became the bot's only strategy: buy at
> 85% of the curve, sell into the buyback after graduation (research/POSTMORTEM.md). The other plays here fed
> strategies that are now off (they lost on real data). Section 4's open questions, answered on BOOST coins:
> 1. **After the buyback:** it runs ~5-6.5 min (Ideas #287); one graduate in ten is already near zero at the 300 s
>    sale and the median coin is ~0.96x its graduation price then (#264, #267); holding on loses (#308).
> 2. **Early buyers still loaded:** a big top-1 holder at our buy is recorded on every coin (#172); no rule passed
>    on our own data yet (#307).
> 3. **Take-profits below walls:** tops don't cluster under round market caps (8,023 calls): off.
> 4. **Flush reversal:** -6.7% a trade vs -6.0% for random entries (670 trades): not used.
> BOOST's numbers as checked on-chain Oct 13: 17.58 SOL a coin, an agent buy every ~12 s, 50% of fees.

Evidence strength: **Strong** = protocol rule, peer-reviewed paper, or large dataset.
**Medium** = large practitioner dataset or a consistent pattern across sources.
**Weak** = logic plus anecdote; test on our own data before trusting it.

---

## 1. The crowd map

| Who | What they do | When | Footprint we can see |
|---|---|---|---|
| **pump.fun BOOST** (the protocol itself) | Every coin graduating after July 21, 2026 has ~20% of its migration money (**17.6 SOL** for SOL pairs) spent on **buy-and-burn orders spread evenly (TWAP) over the first 5 minutes** after migration. | Minutes 0–5 after graduation | Steady buys right after migration; the support stops at minute 5 |
| **Curve flippers** (Axiom "migration sell") | Buy on the bonding curve and let a preset sell **the instant the token graduates**. | Graduation moment | A sell wave at migration |
| **Migration snipers** (Axiom migration sniper, ≤1 block) | Buy the instant the pool opens; typical plan "some at 2x, more at 5x, ride a moonbag". | Graduation moment; TP at 2x/5x of the graduation price | A buy spike at migration, then a sell wall near 2x the graduation market cap |
| **Snipers & sniper cohorts** | Wallet rings (median 2 wallets) that are always among the first ~4 buyers of launches; 1,012 persistent rings found (CORRECTED Nov 6, research/ANOMALY_LITERATURE_NOV06.md: the preprint has withdrawn all its numbers). | First seconds; they sell into the first pump | Early buyers' supply being sold off |
| **Bundlers / insiders / dev** | Buy a large share across many wallets at launch (often in one transaction), sell in a coordinated dump. | Any time the price gives them an exit | Coordinated sells, supply spread across linked wallets |
| **KOLs and their copy-traders** | KOL buys; copy bots buy seconds later; the KOL "buys small across many tokens, sells big in the ones that work", often **into the copiers**. At ~800 ms latency a copier "copies into their exit". | Seconds after a tracked buy; the KOL exits minutes later | A burst of buys from many wallets right after one larger buy |
| **Filter-following retail** (GMGN / Axiom Pulse) | Buy only tokens that pass popular default filters: GMGN defaults top-10 & dev ≤ 30%, insiders & phishing ≤ 5%, bundlers/fresh/sniper/rugged ≤ 10%; Axiom users typically bundlers ≤ 10%, snipers ≤ 10%, dev ≤ 5–10%, top-10 ≤ 20–30%. | Whenever a token first passes | Launches **engineered to land just under those numbers** |
| **Take-profit ladders** | "Sell initials at 2x"; ladders at 2x/3x/5x/10x of *their* entry, 25% each. | When price reaches multiples of the crowd's entry | Sell walls at multiples of the graduation price and at round market caps |
| **Volume / bump bots** | 60–80% of pump.fun volume by some estimates. Many small trades from fresh wallets to reach "trending"; wallets that buy and sell within 10 s. | Early, to trend | Repeated tiny trades, buy+sell pairs from the same wallet |
| **MEV sandwichers** | Sandwich swaps that allow high slippage. 1.55M attacks took ~$13.4M in 2025 from 49k victims; **65% happen 12:00–20:00 UTC**. | High-slippage swaps, US hours | Us, if our slippage is loose |

## 2. What we do about each one

### A. Time graduation trades around BOOST (Strong mechanism, size of effect unknown)
The first 5 minutes after graduation have a guaranteed buyer (17.6 SOL of TWAP buys) that absorbs
the curve flippers' migration sells and props up the price. At minute 5 it stops, and migration
snipers start taking profit. Our migration strategy used to be allowed to buy from **minute 4**,
right before the support ends.
- **Changed:** migration entries now start at minute **7** (after BOOST and the first sniper profit-taking).
- **Built:** `exits.sell_into_boost`: if we hold a token on its bonding curve when it graduates, sell
  the chosen share **during** the BOOST window (into a buyer we know is there) instead of after it.
- **Built:** ML feature "minutes since migration" so the models can learn the real shape of the post-BOOST move.

### B. Don't buy what snipers and early buyers still hold (Medium)
Coordinated early buyers add only a small amount of real follow-on demand (+16% more buyers in the
first 30 minutes, +6% SOL inflow, after adjusting for selection), but their supply still has to be sold
somewhere. If they haven't sold yet, we'd be buying before their exit.
- **Built:** a free trade feed for graduated tokens (GeckoTerminal's last 300 trades per pool), so
  migrated and momentum tokens get wallet-level flow like bonding-curve tokens do.
- **Built:** "early-buyer exit progress": how much of what the first buyers bought has already been sold.
  Tokens whose early buyers are still fully loaded get a score penalty; it's also an ML feature.

### C. Don't be the copy-trade wave (Medium)
A burst of many different wallets buying within seconds right after one larger buy is the signature of a
copy-trade or alert wave. The wave pays the top and the leader sells into it.
- **Built:** follower-wave detector on the trade feed (warning plus ML feature).
- **Built:** copytrade strategy gets a `mode: fade`: tracked wallets buying is treated as a reason NOT to
  enter for a while, instead of a reason to buy (with home-PC latency, copying = buying their exit).

### D. Spot tokens engineered to pass popular filters (Weak until tested)
If most retail buys only when top-10 ≤ 30% and dev ≤ 30%, a launch team wants numbers like 29%. Values
sitting just under common thresholds are a hint the distribution was arranged.
- **Built:** "just under a popular threshold" ML features. No rule yet; the models decide from our own data.

### E. Sell before the crowd's take-profit wall (Medium in FX, untested in memes)
In currency markets, take-profit orders cluster at round numbers and trends reverse there more often
(59.3% vs 54.8% reversal rate; stop-loss orders cluster just *beyond* round numbers, which is why moves
speed up after breaking a level). In memes the crowd's walls should sit at **2x/3x/5x of the
graduation market cap** (where migration snipers and flippers bought) and at **round market caps**
($100k, $250k, $500k, $1M ...).
- **Built:** `exits.front_run_walls` (opt-in): when a take-profit target lands just above a wall, it's
  moved to just below it, so we sell before the crowd's orders fill. Backtestable.
- **Real-data check (research/REAL_DATA_RESULTS.md):** in 8,023 real 2026 calls, tops were NOT clustered
  just under round market caps (1,193 just below vs 1,074 just above, ratio 1.11 ≈ no effect).
  Leave it off unless your own backtests say otherwise.

### F. Buy the forced-selling flush (Weak for memes)
Auto stop-losses (every terminal has them) can cascade: price drops fast on a volume spike, the selling
runs out, and price snaps back. On leveraged markets volume surged 22x baseline minutes before the
trough of the Oct 2025 cascade. Whether memecoin stop cascades reverse the same way is untested.
- **Built as a backtest rule only** (`memebot backtest --rule flush`). No live strategy until it beats
  random entries on real data.

### G. Mind the clock (Medium)
US/EU overlap has ~2.3x the volume per token; 2–6 AM Eastern has ~40% wider spreads and graduations
take twice as long. Sandwich attacks concentrate in 12:00–20:00 UTC.
- The ML models already see the hour of day. We added `risk.quiet_hours_edge_multiple` (off by
  default): demand a bigger edge from trades placed in thin overnight hours.
- **Real-data check (research/REAL_DATA_RESULTS.md): this was backwards.** Graduations at 06:00–14:00 UTC
  did best (median −52% vs −70% for 18:00–06:00), and 2026 calls at 06:00–10:00 UTC reached 2x most often.
  Fewer bots and snipers online seems to matter more than thin liquidity. Keep the setting off.
- **Candle replay (462 graduations, 2026): no clock effect either way.** The migration rule did best at
  18:00–24:00 UTC and worst at 06:00–14:00, the reverse of the dataset study, with differences inside the
  noise. Hour of day isn't something to trade on.

### H. Don't be sandwich bait (Strong)
Loose slippage invites sandwiches. The bot used to widen slippage after each failed sell, up to 99%.
- **Changed:** normal (non-emergency) exits never widen past `execution.max_normal_slippage_bps`
  (default 12%). Only emergencies can go wider. Jupiter's execution path already includes MEV protection.

### I. Fake volume (Strong that it's common)
- **Built:** from the trade feed: share of volume from wallets that buy and sell within 10 seconds, and
  repeated same-size trades (bump bots). Feeds the existing wash-trading penalty and the ML features.

## 3. What the data says about following the crowd
- KOL wallets: median win rate **57.1%** (average 63.3%) across tracked wallets. That's barely better than
  a coin flip once losses are bigger than wins. The strongest single pre-buy filter in the same dataset
  was **the deployer's track record** (we already have the dev reputation database).
- A research copy-trading system that tries to filter out manipulated KOLs earned **~3% per coin** after
  realistic costs, with 70–73% precision. Copying is not a free lunch even when done carefully.
- Manipulation that shifts positions around (bundles, snipers) tends to **redistribute** returns
  rather than destroy them. Manipulation of *attention* (bump/comment bots) inflates how good things look.

## 4. Open questions only our own data can answer
1. How big is the post-BOOST drop at minutes 5–10, on average? (the migration outcome logs will show it)
2. Do tokens with early buyers "still loaded" underperform those whose early buyers already sold?
3. Do take-profits moved below walls fill more often without losing upside?
4. Does the flush-reversal rule beat random entries in `memebot backtest --compare`?

## Sources
- [The Block: Pump.fun graduation rate jumps after BOOST](https://www.theblock.co/post/409815/pump-fun-token-graduation-rate-jumps-boost-changes-launch-incentives) ·
  [KuCoin: BOOST mode explained](https://www.kucoin.com/blog/pump-fun-boost-mode-explained) ·
  [SolanaFloor: BOOST for every new token](https://solanafloor.com/news/pump-fun-tackles-liquidity-criticism-with-boost-mode)
- [Axiom docs: migration actions](https://docs.axiom.trade/axiom/swap/migration-actions) ·
  [Axiom auto-sell (migration sell)](https://axiompro.app/auto-sell/) ·
  [How to snipe migrations on Axiom (2026)](https://axiomsolana.com/blog/how-to-snipe-migrations-on-axiom-trade-like-a-pro-the-complete-2026-guide/)
- [Axiom Pulse filters explained](https://axiompedia.com/guides/trading/axiom-pulse-explained) ·
  [GMGN: what to check on a trending memecoin](https://gmgn.ai/blog/what-to-check-after-finding-a-trending-memecoin/)
- [arXiv 2607.02795: Coordinated Sniper Cohorts on Pump.fun](https://arxiv.org/abs/2607.02795) ·
  [RED-COHORT-2026 dataset (Zenodo)](https://zenodo.org/records/21765387)
- [arXiv 2609.10246: Meme Coin Factories](https://arxiv.org/abs/2609.10246) ·
  [arXiv 2507.01963: A Midsummer Meme's Dream](https://arxiv.org/abs/2507.01963)
- [arXiv 2601.08641: Resisting Manipulative Bots in Meme Coin Copy Trading (WWW 2026)](https://arxiv.org/abs/2601.08641)
- [CoinStats: KOL wallet tracking on Solana, what the data shows](https://coinstats.app/news/07f38ebd47e8d820af3eb96b00c42a84b9b856c602626e3e4a71afbbd79014d6_KOL-Wallet-Tracking-on-Solana-What-the-Data-Actually-Shows-After-16-Million-Trades/)
- [RPC Fast: building a Solana copy-trading bot (latency vs slippage)](https://rpcfast.com/blog/how-to-build-a-solana-copy-trading-bot)
- [Helius: Solana MEV report](https://www.helius.dev/blog/solana-mev-report) ·
  [PANews: Solana MEV ecosystem analysis](https://www.panewslab.com/en/articles/x30b8v979c8c)
- [BeInCrypto: bots inflating volume on pump.fun](https://beincrypto.com/trading-bots-pump-fun-solana-meme-coins/)
- [Osler (2003), Currency Orders and Exchange Rate Dynamics, Journal of Finance](https://onlinelibrary.wiley.com/doi/abs/10.1111/1540-6261.00588) ·
  [Osler, Stop-loss orders and price cascades (NY Fed)](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf)
- [SSRN: Anatomy of a Crypto Cascade, Oct 2025](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6579278)
- [Solana memecoin trading hours (DegenSpaced)](https://degenspaced.vercel.app/blog/best-time-to-trade-memecoins-solana) ·
  [Best time to launch on pump.fun (SolBundler)](https://solbundler.app/blog/best-time-launch-pump-fun)
- [Market share of memecoin terminals 2026 (crypto-reporter)](https://www.crypto-reporter.com/press-releases/the-state-of-memecoin-trading-bots-in-2026-volume-fee-capture-and-market-share-across-the-top-8-126770/)
- [GeckoTerminal API: pool trades (last 300 trades, 24h)](https://docs.coingecko.com/reference/pool-trades-contract-address)
