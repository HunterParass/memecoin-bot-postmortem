# Memecoin bots and terminals in Nov 2026: who they are, what their users do, and what it means for BOOST (Nov 6)

## In plain English

- **Most memecoin trading now goes through a handful of apps.** On Nov 5-6 the biggest were Axiom (~$55M a day),
  Fomo (a phone app, ~$42M), pump.fun's own app (~$34M), GMGN (~$24M) and Terminal (pump.fun's terminal, the old
  Padre, ~$11M). The Telegram bots that ruled 2024 have shrunk: Trojan does ~$1.4M a day, Photon ~$0.5M, and BullX
  stopped trading on June 1.
- **Their users pay a fee we don't.** The apps charge about 0.5-1.3% of every trade on top of pump.fun's own fees. A
  measured swap through the big third-party apps costs 3.5-4.3% all in. On our trade (buy on the curve, sell into
  the buyback) an app user pays about 1.7-2.6 extra points a round trip (more on small Fomo trades). That is most of
  the edge we plan on (+3% a buy), so retail app users can't do our trade profitably even if they copy it.
- **Bots are almost all of the trading.** On our own coins' climb to 85% (October, before the cutoff), only 4% of
  buys came from the pump.fun app. 77% came through other programs (apps and bots) and 19% from programs calling
  pump.fun directly. Market-wide, pump.fun's app is at most ~11% of the dollars traded on pump.fun.
- **Their users mostly lose.** Studies that count unsold coins find 70-80% of wallets lose money; two studies of
  realized results over three months (Fomo's users, Solana meme traders) find about 94% unprofitable. The median
  wallet loses $7-$120. The one cheerful number (CoinGecko: 73% "profitable") counts only coins people sold. One
  open-source fleet of automated sniper bots lost 10.8% a trade over 1,324 real trades.
- **Their default settings are predictable.** The common ones: take-profit ladders (sell some at 2x, more at 5x,
  keep a "moonbag"), "sell initials at 2x", a 40% stop or none, 15-30% trailing stops, snipe the pool the instant a
  coin graduates, and sell part of the bag the instant it graduates (GMGN suggests 30-50%). Translated to our coins:
  sell walls at about 1.4-2x the graduation price, a stop cluster near half of it, and a burst of buying and
  selling in the first seconds after graduation.
- **Is our trade crowded?** The idea is public: since July 22 articles describe "buy at the end of the curve and
  dump into the buyback". Several open-source projects trade or test the buyback window, but from the other side
  (buy right after graduation, sell inside the 5 minutes). Every published result of that side I could read lost
  money. One write-up describes a cousin of our trade (finish a stalled curve yourself, then sell into the buyback)
  and calls it "real, small, crowded". **No app or Telegram bot sells a preset for our exact trade** (hold through
  graduation, sell on the buyback at ~5 minutes). Our own counts say the crowd on the climb grew a little (9 to
  11-14 buyers, Ideas #214) and few wallets copy the sale (~2 a coin, #255).
- **The one flow worth watching:** other bots' timed exits land in the last minute of the buyback (240-300 s), the
  same seconds as our sale. A cheap, results-free counter of those sellers would warn us if that crowd grows.
  Nothing here changes the bot or the numbers today.

V = VERIFIED (read at the primary source: the app's own docs, a public dashboard read directly, a repository's own
code or docs, or our own data). R = REPORTED (secondary articles, vendor blogs, numbers I couldn't check). E = my
estimate from V numbers. Dashboard numbers are from openchainbench.com (built on tehcscreener's public API, backed by
Allium), read Nov 6 ~22-23 UTC, for the last complete UTC day; they count volume routed through each app's own
interface, on all chains and tokens, not only pump.fun.

## 1. The bots and terminals

| Name | What it is | Features (sniping, copy, auto-sell, MEV, fees/tips) | Fee a trade | Users / volume | Default and common strategies | Mark |
|---|---|---|---|---|---|---|
| **Axiom** | Web terminal (YC-backed), Solana-first, 4 chains | "Pulse" columns (new pairs, *Final Stretch* near graduation, migrated); Migration Buy = snipe the pool the instant a coin migrates with Axiom's own sniper and nodes; Migration Sell module; TP/SL, limit orders, wallet tracking, Hyperliquid perps | 0.75-0.95% by tier, up to 0.25% back (R); measured take rate 0.89-0.91% (V) | $54.8M a day, $2.23B / 30 days, 33% of tracked apps; 52.3K active Solana wallets a day, 24 swaps each, $42 average swap (V); cumulative revenue > $453M by Aug (R) | preset buy sizes (0.1 / 0.5 / 1 / 3 SOL) and sell 25/50/75/100% buttons; Final Stretch buying; migration snipes (R) | V/R |
| **Fomo** | Phone app, social trading (follow traders' posts), 7 chains, perps | Social feed of traders' calls; the co-founder said on Oct 17 that automatic copy-mirroring isn't built (R) | 0.5% above 190 USDC, $0.95 fixed for 47.5-190 USDC, 2% below (R); measured take 0.47-0.54%, but 1.79% a median swap (small trades) (V) | $42.0M a day, $1.89B / 30 days, 25% of tracked apps, 52.3K active Solana wallets a day (the same figure as Axiom's; possibly a page error) (V); claims 2.7M users and ~$200M a day across all products (R, Oct 17); passed Axiom on Aug 6 (R) | buy what followed traders post (R) | V/R |
| **pump.fun app** (web and mobile) | The launchpad's own front end | Plain swaps; Hyperliquid perps since Oct 17 (R) | App fee 0.45% (0.40% referred) since Oct 17 (R), on top of the 1.25% curve / ~1.2% PumpSwap fee; measured take 0.32-0.34% (V) | $34.0M a day, $1.05B / 30 days, 45.3K active Solana wallets a day, $29 average swap (V) | manual | V/R |
| **GMGN** | Web terminal + Telegram, "smart money" analytics, 9 chains | Snipe new coins and "Migrated Snipe" (buy as a coin leaves the curve); copy trading; TP/SL ladders; **Dev Sell** and **Migrated Sell** triggers; trailing stop; Anti-MEV "Boost Mode" (Off/Red/Sec) | 1% (R); measured 1.03-1.09% (V) | $23.9M a day, $949M / 30 days, 14% of tracked apps, 10.9K active Solana wallets a day (V) | its tutorial: copy-sell on, ladder e.g. 20% at +30%, single TP 300% / SL 10%, Dev Sell at a 30% dev sale -> sell 30-50%, **Migrated Sell 30-50% recommended**, trailing 15-30%, priority 0.0002-0.0006 SOL, tip 0.0001 SOL, Anti-MEV "Sec" (R); Anti-MEV needs >= 0.002 SOL priority (R) | V/R |
| **Terminal** (ex-Padre) | Multichain web terminal (Solana, BNB, Base, Ethereum, Robinhood Chain), bought by pump.fun Oct 24, 2025, renamed Nov 2025 (R) | Feature details not checked | measured take 1.17-1.29% (V), the highest in the cohort | $10.6M a day, $371M / 30 days, ~6%; 7.3K active Solana wallets a day, 29 swaps each, $51 average swap (V) | - | V/R |
| **Trojan** | Telegram bot (Solana) | Snipes pump.fun launches and migrations; copy trading; limit orders, DCA; auto-sell limit orders on every buy (several TPs + SL); private sending with a Jito "MEV tip" set separately for buys and sells (R) | 1% (0.9% referred) (R); measured 1.09-1.12% (V) | $1.44M a day, $57M / 30 days, 0.85% of tracked apps, 2.5K active wallets a day (V); lifetime ~$24-25B, ~2M users (R); ~$4.4M a day in May (R) | 2x/5x TPs and a -40% SL appear in third-party settings guides (R) | V/R |
| **Photon** | Web terminal (the 2024 leader) | Speed-focused sniping filters, limit orders, TP/SL (R) | ~1% (R); measured 1.03% (V) | $0.51M a day (V) | - | V/R |
| **BullX** | Web/Telegram terminal | - | - | **Trading suspended from June 1, 2026**; wallets and withdrawals stay (R: Phemex, Moby) | - | R |
| **BonkBot** | Telegram bot | Swaps, limit orders, "Auto-Strat" TP/SL sequences, trailing stop; no copy or auto-sniping per one review (R) | 1%; fees buy BONK, 10% burned (R) | ~40K monthly users (R); not covered by the dashboard (dropped Oct 7) | Auto-Strat TP/SL (R) | R |
| **Maestro** | Telegram bot, multi-chain | Sniping, copy, limit orders (R) | 1% (R) | lifetime $3B+ (R, Apr 2026) | - | R |
| **Banana Gun** | Telegram bot + "Pro" web app, multi-chain | pump.fun pre-migration and migration sniping (Pump AMM supported), auto-sell TP/SL/trailing, anti-MEV, wallet mirroring (R) | 0.5% manual / 1% snipe (R, sources conflict) | lifetime $5B+ (Apr) or $16B (Jul) (R, conflicting) | - | R |
| **Bloom** | Telegram bot + Chrome extension, 5 chains | Sniping, copy trading, limit orders (R) | 1% (R) | Trojan + BONKbot + Maestro + Bloom together ~$7.2M a day on May 29 (Blockworks via Moby, R) | - | R |
| **Nova** | Telegram bot + "Nova Click" extension | Migration and LP sniping, copy trading, limit orders, **auto-sell when bonded** with a set % (R) | 1% (R) | - | sell part of the bag at graduation (R) | R |
| **Moby** | Phone app, 4 chains | Copies ~18K labelled "smart money" wallets; TP/SL (vendor's own page) | 0.75%, $0.90 minimum (R) | "~440K traders" (vendor, R) | - | R |
| **Open-source bots** | e.g. chainstacklabs/pumpfun-bonkfun-bot (1,056 stars, updated Nov 6) | Snipes new coins; exits `time_based`, `tp_sl` or `manual`; a cookbook for "coins approaching graduation" and PumpSwap sells; **no BOOST timing** (V, README and code search) | none (your own RPC, priority fee, Jito) | - | time-based or TP/SL exits | V |
| **"Free MEV sniper" repos** | e.g. a 4,514-star "copy sniper MEV" repo, "0-block Jito ShredStream" snipers claiming 70-80% win rates | Same-block launch sniping (claims) | - | - | - | R (claims; titles only. research/SECURITY.md: fake pump.fun bot repos are a known malware route. Not opened, not run) |

The market as a whole (V, E): the seven tracked apps routed ~$167M on Nov 5 and ~$6.6B over 30 days (all chains). The
terminal market peaked at ~$35B a month (January 2025) and fell to $3.8B in March 2026 (Blockworks via SolanaFloor,
R). Axiom held ~44.6% of Solana terminal volume in June, Fomo ~46% of a late-August day (Blockworks via Solana
Compass, R); on Nov 5 Axiom 32%, Fomo 25%, pump.fun 20%, GMGN 14% (V). An Axiom employee was accused in February of
front-running users with internal tools (ZachXBT, The Block, R).

## 2. What their users pay that we don't

openchainbench samples 1,000 real swaps a day per app and prices each against the pool before it (V, rolling 24 h,
Nov 6):

| App | All-in cost a swap | of which app fee | network (priority, tips) | pool fee | failed swaps |
|---|---|---|---|---|---|
| pump.fun app | 2.63% | 0.44% | 0.01% | 0.74% | 5.2% |
| Fomo | 3.55% | 1.79% | 0.11% | 1.17% | 1.2% |
| GMGN | 3.68% | 0.99% | 0.18% | 0.87% | 2.4% |
| Axiom | 3.89% | 0.87% | 0.09% | 1.39% | 3.1% |
| Trojan | 4.11% | 0.98% | 0.58% | 0.83% | 4.0% |
| Terminal | 4.29% | 0.99% | 0.18% | 1.52% | 6.1% |

The rest of each all-in cost is price impact and slippage. Our bot pays no app fee (Jupiter's /build and the direct
curve trade are fee-free beyond pump.fun's own fees) and ~0.33 points of network fees a round trip
(research/LANDING_OCT26.md); its measured realistic round trip is ~4.5-4.7% (research/COSTS.md). The same round trip
through Axiom would add ~1.7 points of app fee (E: 2 x 0.87), through GMGN or Trojan ~2.0, Terminal ~2.0-2.6, Fomo
1-3.6 (its minimum fee bites on small trades), plus 0.2-1 point more network on GMGN and Trojan. Against our planned
+3% a buy, that leaves an app user about zero. **The fee wall keeps retail app users out of our trade; it doesn't
keep out programmers running their own bots.**

## 3. How much of pump.fun's trading comes from bots

- **On our own coins (V, pre-cutoff):** research/LEAD_T_OCT14.md classified 7,849 curve trades on the climb of our
  coins (Sept 25 - Oct 11): **ROUTED 77%** (pump.fun reached through another program: terminals, bot routers),
  **DIRECT 19%** (the contract called directly, or with a Jito tip: custom bots), **pump.fun app 4%**. By 85% the
  coins BOOST buys are a bots' market.
- **Market-wide (E):** pump.fun's curve traded $108.3M and PumpSwap $188.6M in the last 24 h (DefiLlama, read Nov 6),
  ~$297M. pump.fun's own app routed $34.0M (V), so at most ~11% of the dollars. The seven tracked apps together routed
  $167M across all their chains and venues, so at most ~56% of pump.fun's dollars and probably well under half. The
  rest, roughly half or more, is programs calling the contracts directly or through apps the dashboard doesn't cover:
  snipers, sandwich and arbitrage bots, volume bots, the Telegram bots, bots like ours.
- **Older reports (R):** bots made 60-80% of the volume on some pump.fun tokens (May 2025, Dune via BeInCrypto) and
  62% of Solana DEX volume (July 2025). Blockworks sells a "bonding-curve volume from Telegram bots and other
  platforms" chart behind a paywall; I couldn't read it.

## 4. How their users do

| Study | Whose wallets | Window | Result | Mark |
|---|---|---|---|---|
| Bitquery (verified Oct 15, 2026) | 2.9M "ordinary" buyers of new memecoins in SOL (devs, snipers, bundles, sandwich bots and 100+-swap-a-day wallets excluded); app fees and tips not counted | 10 launch weeks, Nov 2025 - Aug 2026 | **74% ended with less SOL** (70-79% each month); median -$13; -$269M in total; the top 1% took 56% of the gains; sandwich bots +$13M on the same coins | R |
| Alchemii (Oct 3, 2026; sells a token creator) | 11,070 wallets on 921 pump.fun coins launched in 21 minutes on Oct 1, unsold tokens at market | 46 h | 20.5% in profit; median -$6.83; the "bot-like" wallets (20+ coins) 22% in profit, the worst median (-$21.42) | R |
| DWF Ventures (via Yellow, Aug 28) | 292K Fomo wallets, realized gains | 3 months | **6.16% profitable**; 25 wallets cleared $10K | R |
| A Dune dashboard (Cryptopolitan, Aug 19) | 304,161 Solana meme traders | 90 days | 6.25% profitable; median -$120 | R |
| CoinGecko (May 2026) | 3.14M pump.fun wallets, realized only | April 2026 | 73.3% "profitable", 65% of them under $500; Bitquery's method on the same month: 27% ahead | R |
| three.ws agent-sniper fleet (its own review, Oct 1) | 11 automated wallets, about a dozen strategies | 1,324 real closes, Jul 3 - Oct 1 | **-10.8% a trade** [-13.0, -7.0], 16.5% wins; no strategy's interval above 0. Unclosed token accounts cost 4.8x the trading loss | V |
| delta_neutral_lp (open repo, Sep 25) | 228 pump.fun launches | Sep 2026 | ordinary buyers 23% profitable, -20% a position SOL-weighted after retail costs; first-slot snipers -29 to -51%; copying last window's top wallets -10 to -13% (the leaders themselves +20%) | V (their doc; small sample) |
| Vendor claim (RPCFast) | sniper bots | 2026 | "only ~10% deliver consistent profits" | R (weak) |

The pattern matches research/PROFITABLE_BOTS.md (Sept): the winners are the house (apps, pump.fun, creators), the
insiders and bundles, and the fastest bots. App users and copy-traders are the exit liquidity.

## 5. The common default strategies

- **Take-profit ladders** (MadeOnSol's guide, R): the "most popular" is 30% at 2x, 30% at 5x, let 40% ride; aggressive
  50% at 2x and trail the rest; conservative 100% at 2x. Another guide: 25% each at 1.5x, 2x, 4x, 6x.
- **"Sell initials at 2x" / moonbag:** sell enough at 2x to get the stake back, let the rest ride (three.ws's
  `initials_out_multiple`, Archr's moonbag mode, V/R). Axiom migration snipers' plan: "some at 2x, more at 5x, ride a
  moonbag" (CROWD_RESEARCH.md, R).
- **Stops:** -40% is the usual example; many memecoin traders use none (R). Trailing stops 15-30% (GMGN), 30-50% on
  curve coins (R). three.ws found its 20-25% trails shake out ~7 in 10 future 10x runners (V).
- **Migration buy:** snipe the PumpSwap pool the instant a coin graduates (Axiom, Trojan, GMGN "Migrated Snipe",
  Banana Gun, Nova; R/V).
- **Migration sell:** sell at graduation (Axiom's Migration Sell, Nova's "auto-sell when bonded", GMGN's "Migrated
  Sell", recommended 30-50% of the bag; R/V).
- **Dev-sell trigger:** sell 30-50% when the creator dumps 30%+ (GMGN, R). Copy-sell: sell when the copied wallet
  sells.
- **MEV protection:** private or Jito sending with a tip (Trojan, Banana Gun), GMGN's Anti-MEV at >= 0.002 SOL
  priority, Axiom's own nodes (R/V). Typical priority 0.0002-0.0006 SOL plus a 0.0001 SOL tip (GMGN, R); ours is
  0.0001 SOL.

## 6. The crowd around graduation and the BOOST buyback

The buyback (V, ours and three independent repos): at migration 17.5845 SOL goes to a boost vault; one authority
(`HTVZVEQ…iy2S5r`) buys and burns about every 55 slots (~12 s, p10-p90 53-58 slots), ~29-30 times, from ~2 s after
the pool opens to ~333-355 s, each buy a fixed share of what's left (0.4-0.8 SOL), at a 5% slippage cap and a
7,000-lamport fee (no race). research/BOOST_MONITOR_OCT26.md; graduatooor; solultimate; charlie-protocol (29 buys
over 341 s on one coin).

What the crowd's defaults do, in multiples of the graduation price (our buy at 85% of the graduation price means
the graduation price is 1.18x our buy):

| When | Who | What they do | Footprint on our coins | Mark |
|---|---|---|---|---|
| The climb, 75-100% | "Final Stretch" app users, BOOST farmers, us | Buy near graduation | 11-14 buyers on 75->85% lately, from 9 in July, smaller buys (#214); the farmers make ~+75 SOL a coin (#255) | V (ours) |
| 0-6 s after | Migration snipers (apps, three.ws graduation_ride); the "13 of 14" wallet ("eats boost alongside you"; whether it buys or sells isn't stated) | Buy the pool's first seconds | A buy burst at the open | R/V |
| 0-6 s after | Migration-sell presets (GMGN 30-50%, Axiom, Nova); stalled-curve completers | Sell part or all at graduation | A sell burst into the first agent buys, before our 30 s hybrid check | R/V |
| 2-340 s | The BOOST agent | ~0.6 SOL every ~12 s | +~1-2% at each buy (#263) | V |
| When price hits 1.4-2x | 85%-entry buyers' "initials at 2x" (2 x 0.85 = **1.7x** graduation; a 70% buyer's at 1.4x); snipers' 2x at **2.0x** | Sell walls | Would weigh on the coins the hybrid holds (>= 1.1x at 30 s); untested | E (from the defaults) |
| When price falls to ~0.5x | 85%-entry buyers' -40% stops (0.6 x 0.85 = **0.51x** graduation) | A stop cluster | Consistent with #267's wipe-outs: 0.8x -> 0.3x in a median 24 s, ~120 sells from ~117 wallets. The hybrid got 25 of 32 wipe-outs out early (#265) | E / V |
| 240-310 s | Timed exits: three.ws's example 240 s hold; 300 s exits in two open projects (memecoinscalper's "BW" study, Pythia's running P_pool0); our copycats (~2 a coin, median 274 s, #255); **us at 294-306 s** | Sell into the last agent buys | Competes with our sale; #255 measured it "tiny" on 42 coins | V |
| after ~340 s | nobody programmatic | No buyer left | The slide (median -45% at 10 min, #214) | V (ours, pre-cutoff) |

**Do their defaults create flows we could use?** Mostly they confirm what the bot already does. The burst of selling
and sniping at 0-6 s is absorbed before the hybrid's 30 s look. The stop cluster near half the graduation price
fits the wipe-out cascades the hybrid's 30 s sale already sidesteps. The two new things are the take-profit walls at
~1.7x and ~2x the graduation price (the spike exits, #281, are already measured in the report) and the timed-exit
crowd in the last minute.

## 7. Is our trade crowded? Public write-ups and open-source BOOST strategies

| Who | What | Which side | Since | Published result | Mark |
|---|---|---|---|---|---|
| KuCoin blog (Jul 22) | "Sophisticated actors may buy aggressively right at the end of the bonding curve phase ... to dump their tokens into the protocol's guaranteed buy wall during the BOOST phase" | **Exactly ours** (as a warning) | Jul 22 | none | V |
| The Block (Jul 29) | BOOST "gives traders a reason to bid bonding tokens more aggressively"; graduation rate 2.5% -> 4.7-6.7% | Ours | Jul 29 | - | V |
| Onchain Divers / Prediction Labs, "The 17.6 SOL Ghost" (Substack and Medium, Jul 24) | Find stalled curves with 50-70 real SOL, buy the rest yourself to force the migration, dump the bag into the boost. ~230 such completions on Jul 22 (usually 2-6); one sniper wallet on 13 of 14 traced completions, 0-6 s after the pool opened, "eating boost alongside you" | **A cousin**: buys the end of the curve, sells into the buyback | Jul 22 | +2.7 and +4.15 SOL examples; "real, small, crowded, and entirely at pump.fun's discretion"; code in a private repo | V |
| three.ws agent-sniper (open source, 269 stars) | `graduation_ride`: buy the pool at migration, a timed exit inside the window (e.g. 240 s) | After graduation | Jul 21 (the day BOOST launched) | 90 trades to Oct 1: **-3.0% a trade** [-8.7, +2.3], 63% wins; 94% of its attempts failed simulation | V |
| Lindsey, "Alpha Without Access" (Zenodo, Aug 26) | Buy with <= 1 SOL left on the curve (99.6% graduate), hold 5 min, sell on PumpSwap | Very close to ours, but at ~99% | Aug | Paper median +8.5-17.5% if every buy filled, but 69% of coins unreachable at the first second and 90% by 8 s; the zero-cost upper bound is **negative at every latency**; one ~2-day window, possibly before BOOST | R (abstract; details via delta_neutral_lp) |
| delta_neutral_lp (open repo) | Pre-registered H05 (buy at 70% or 85% of the curve's SOL, sell into the migration) and H16 (sell at migration, +60 s or +300 s) | H05 is our trade without BOOST | Sep 2026 | H05: every variant's interval below 0 on a pre-BOOST tape (Apr - Jul); H16 not reported | V |
| graduatooor (closed research archive, Sep 4) | Audit: BOOST "not capturable" for a buyer after the migration | After graduation | Sep | an entry at the migration -24.5% (Aug data) | V |
| Meme-snipe (open repo, Oct 4) | Dropped the "BOOST window" (buy after migration, sell during the crank): it lands ~9 s late, and "BOOST is taken by snipers within seconds" | After graduation | Oct | none | V |
| memecoinscalper (open repo, paper only) | Pre-registered "BW" on Oct 23: buy +2 s or +30 s after migration, sell at +300 s (or +120 s), on Oct 21-23 migrations | After graduation, sells at 300 s like us | Oct 23 | **not read** (post-cutoff data) | V |
| Pythia (open repo) | A running ("live") policy `P_pool0`: buy at pool open, exit at +30% / -20% / 300 s | After graduation, 300 s timeout | ~Oct 29 | **not read** (post-cutoff) | V |
| solultimate (open repo, Nov 1-2) | Measured the crank, tested riding and front-running it | After graduation | Nov 2 | **not used** (data most likely after Oct 17; see section 9) | V |
| Decoders and SDKs | sol-parser-sdk (v0.6.1 added boost fields), solana-dex-parser-go, pump-kit, pumpswap-decode, Bitquery's IDL library all decode `boost_buy_and_burn` | Infrastructure | Sep - Oct | - | V |
| Apps and Telegram bots | Migration buy, migration sell, "auto-sell when bonded", GMGN's Migrated Sell 30-50% | At 0 s, not timed to the window | - | - | R |

GitHub code search for the boost authority's address, `BoostBuyAndBurnEvent` and "boost window" turned up nothing
that holds a curve buy through graduation and sells on the agent's buys at ~300 s, as our rule does (the 85% look at
+15 s, the hybrid at 30 s, the sale on an agent buy from 294 s). Most of the public effort is on the other side
(buy at the open, sell inside the window), and every result of it I could read lost money, which itself discourages
copycats.

**Verdict: crowding is visible but mild.** The idea has been public since July 22. What is new since our October
checks is more open-source projects testing the window from the buy-after-graduation side (three since Oct 21),
two of them with 300 s exits like ours. The things that would crowd it most are a product preset ("hold through
graduation, sell at +N seconds") from Axiom, GMGN, Fomo or pump.fun's own Terminal, or a popular open-source bot
adding BOOST timing. Neither exists today. Every seller in the window shares the same 17.58 SOL, so more of them
would mean less for each: that is how crowding would show up, as a lower price at our sale.

## 8. What we could use or should avoid (ideas; none built)

1. **A crowding meter (mechanism only, allowed on any date).** For each boosted graduate the buyback monitor already
   reads, count the distinct non-agent wallets selling in g+240..g+320 s and the SOL they sell, and how many of the
   75-85% climb's buyers still hold at graduation. One weekly line; an alert if the 280-310 s sellers double against
   the pre-cutoff baseline. Counts and timings only, no prices.
2. **On F only (already read, pre-cutoff): the take-profit walls.** Do graduates that reach ~1.6-1.8x and ~2x the
   graduation price inside the window stall there more than at nearby levels? If so, the spike exit (#281) could sell
   just under ~1.65x. Exploratory; a rule only through a registered test on later data.
3. **Watch the products' changelogs** (Axiom, GMGN, Fomo, Terminal, Nova, Banana Gun) for a timed sell after
   migration or anything named BOOST. Add it to the pump.fun watch's checklist.
4. **Keep the fee advantage:** never route through a terminal; Jupiter /build and the direct curve trade stay
   fee-free beyond pump.fun's fees.
5. **Don't run, install or copy any of these bots or repos.** The "free sniper" repos are a known malware route.

## 9. Blinding notes

- Nothing here is our rule's result on any coin. The bot results quoted (three.ws, graduatooor, delta_neutral_lp,
  "The 17.6 SOL Ghost", Lindsey) all use data from before Oct 17.
- Two open repos test buyback-window trades on migrations after Oct 17 (memecoinscalper's `bw_test.py`, Pythia's
  P_pool0): only their designs were read, never their results.
- **Exposure, logged in research/EXPOSURE_LOG.md (Nov 6):** solultimate's docs/ROUND3.md section 5 printed a third
  party's buy-at-the-open and front-run-each-buy results on 174 graduations of an undated 4-hour period (most likely
  after Oct 17). Only its mechanism facts are used above (cadence, size, slippage cap); its results are not repeated
  here.
- Market-wide totals (DefiLlama's pump.fun and PumpSwap volumes, the apps' routed volumes and costs) were read for
  today; they carry no coin's price or rule result.

## Sources

Dashboards and data (V): [openchainbench trading-platform leaderboard](https://openchainbench.com/benchmarks/trading-platform-wars),
[Axiom vs Terminal](https://openchainbench.com/compare/axiom-vs-padre), [Axiom vs pump.fun](https://openchainbench.com/compare/axiom-vs-pump-fun),
[Axiom vs Fomo](https://openchainbench.com/compare/axiom-vs-fomo), [GMGN vs Trojan](https://openchainbench.com/compare/gmgn-vs-trojan);
DefiLlama [pump.fun](https://api.llama.fi/summary/dexs/pump.fun) and [PumpSwap](https://api.llama.fi/summary/dexs/pumpswap) volumes;
[Axiom docs: migration actions](https://docs.axiom.trade/axiom/swap/migration-actions);
[GMGN tutorial: copy trade settings](https://gmgn-app.gitbook.io/gmgn-app-tutorial/tutorial/copy-trade).

Market and apps (R): [Moby: Solana trading apps, Oct 31](https://moby.win/best/solana-trading-apps-2026/) and
[sniper bots, Jun 5](https://moby.win/best/solana-sniper-bots-2026/) (a competitor's pages);
[SolanaFloor: terminal volume slump](https://solanafloor.com/news/solana-trading-terminal-volume-slumps-lowest-point-since-september-2023);
[CryptoBriefing: GMGN passes Axiom in daily revenue, Aug 8](https://cryptobriefing.com/gmgn-overtakes-axiom-24-hour-revenue/);
[Solana Compass: Fomo overtakes Axiom](https://solanacompass.com/news/fomo-overtakes-axiom-as-solanas-top-daily-trading-terminal-by-volume);
[Coinotag: Fomo 2.7M users, Oct 17](https://en.coinotag.com/fomo-2-7-million-users-200-million-daily-volume);
[Phemex: BullX suspends trading](https://phemex.com/news/article/bullx-suspends-trading-functionality-to-focus-on-future-development-87410);
[Cointelegraph: pump.fun acquires Padre](https://cointelegraph.com/news/pumpfun-acquires-padre-trading-terminal-solana-memecoins);
[The Block: ZachXBT on Axiom](https://www.theblock.co/news/ecosystems/2026-02-26-zachxbt-investigation-into-alleged-employee-insider-trading-391423);
[MadeOnSol: snipers compared](https://madeonsol.com/compare-snipers), [auto-sell](https://madeonsol.com/learn/auto-sell),
[auto-sell strategies](https://madeonsol.com/blog/solana-auto-sell-strategies-pump-fun), [Nova review](https://madeonsol.com/blog/nova-bot-solana-review),
[BonkBot review](https://madeonsol.com/blog/bonkbot-review); [Datawallet: GMGN explained](https://www.datawallet.com/crypto/gmgn-explained);
[entry.fun: Nova](https://entryfun.pages.dev/bots/nova), [Trojan](https://entryfun.pages.dev/bots/trojan);
[Telegram Ads Analytics: TG bots 2026](https://telegramadsanalytics.com/blog/telegram-ads-telegram-trading-bots-2026);
[BeInCrypto: bots inflating pump.fun volume](https://beincrypto.com/trading-bots-pump-fun-solana-meme-coins).

Users' results (R unless noted): [Bitquery: 74% lose](https://bitquery.io/investigations/solana-memecoin-traders-lose-money);
[Alchemii](https://www.alchemii.io/blog/is-meme-coin-trading-profitable); [Yellow: Fomo 94% lose](https://yellow.com/news/fomo-copy-trading-94-percent-wallet-losses);
[Cryptopolitan: 6% profitable in 90 days](https://www.cryptopolitan.com/6-solana-meme-traders-profit-in-90-days/);
[CoinGecko: pump.fun traders](https://www.coingecko.com/research/publications/pump-fun-traders-are-making-a-comeback);
three.ws [sniper fleet review](https://github.com/nirholas/three.ws/blob/HEAD/docs/ops/sniper-fleet-review-2026-10-01.md) (V).

BOOST and crowding: [KuCoin: BOOST explained](https://www.kucoin.com/blog/pump-fun-boost-mode-explained) (V);
[The Block: graduation rate jumps](https://www.theblock.co/news/defi/2026-07-29-pump-fun-token-graduation-rate-jumps-boost-changes-launch-incentives-409815) (V);
[The 17.6 SOL Ghost](https://onchaindivers.substack.com/p/the-176-sol-ghost-reverse-engineering) (V);
[Lindsey, Alpha Without Access](https://doi.org/10.5281/zenodo.22110673) (R, abstract);
GitHub (V, read-only, nothing run): [three.ws graduation-ride.js](https://github.com/nirholas/three.ws/blob/HEAD/workers/agent-sniper/graduation-ride.js),
[delta_neutral_lp HYPOTHESES.md](https://github.com/DemidovVladimir/delta_neutral_lp/blob/HEAD/research/memecoins/HYPOTHESES.md),
[graduatooor audit](https://github.com/filipmajercik1/graduatooor/blob/HEAD/analysis/ecosystem-audit/PUMPFUN-OPPORTUNITY-SURFACE-AUDIT.md),
[Meme-snipe edge.md](https://github.com/macdarenz-droid/Meme-snipe/blob/HEAD/docs/research/edge.md),
[memecoinscalper bw_test.py](https://github.com/CodingNoodless/memecoinscalper/blob/HEAD/tradeslave/research/bw_test.py) (design only),
[Pythia research/lab](https://github.com/SenseiIssei/Pythia/blob/HEAD/research/lab/README.md) (design only),
[solultimate ROUND3.md](https://github.com/xin10ylop/solultimate/blob/HEAD/docs/ROUND3.md) (mechanism only),
[charlie-protocol BUILDLOG](https://github.com/needsmorergb/charlie-protocol-v1/blob/HEAD/BUILDLOG.md),
[chainstacklabs/pumpfun-bonkfun-bot](https://github.com/chainstacklabs/pumpfun-bonkfun-bot),
[sol-parser-sdk CHANGELOG](https://github.com/0xfnzero/sol-parser-sdk/blob/HEAD/CHANGELOG.md).

Our own (V): research/LEAD_T_OCT14.md (app/routed/direct shares), Ideas #180, #214, #255, #263, #267, #281, #297,
research/BOOST_MONITOR_OCT26.md, research/COSTS.md, research/LANDING_OCT26.md, research/PROFITABLE_BOTS.md,
CROWD_RESEARCH.md.
