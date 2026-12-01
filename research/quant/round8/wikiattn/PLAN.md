# Wikipedia attention and next-week crypto returns: the plan (written before any page view or price was read)

Round 8, `research/quant/round8/wikiattn/`. Plan committed on Dec 1, 2026 (UTC) before any page view, price,
funding rate or T-bill rate was read. Later changes go in the Amendments table at the end, with the time and whether
they were made before any of the affected data was read.

## 1. The question

Does a jump in a coin's English Wikipedia page views (this week's views against its own recent weeks) predict its
next-week return against other big coins or against BTC, after costs, on weeks not used to choose the rule?

Background: Da, Engelberg & Gao (2011, Journal of Finance, "In Search of Attention") found that a jump in Google
searches for a stock predicts higher prices over the next two weeks and a reversal within the year. Kristoufek
(2013, Scientific Reports, "BitCoin meets Google Trends and Wikipedia") found that Bitcoin's price and its Google
and Wikipedia interest move together, with interest amplifying moves in both directions. Liu & Tsyvinski (2021,
Review of Financial Studies) found that Google searches for "Bitcoin" predict its returns over the next weeks.
So the sign is open: a reversal (attention spikes mark short-term tops) or continuation. The sign is chosen on the
fit period only (section 6).

Not redone here: round 8's sentiment study (Fear & Greed, Hash Ribbons, stock-to-flow on BTC and SOL), round 8's
factor-fund study, and round 6's altcoin momentum, reversal and listing study (Binance coins by past returns).

## 2. Data (public, keyless, gentle)

- **Page views:** the Wikimedia REST API,
  `https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/<title>/daily/<start>/<end>`
  (English Wikipedia, all access methods, agent type "user", so known bots and spiders are out). Daily, from
  2017-06-01 to 2026-11-28. One request per title, one at a time.
- **Article metadata (no views):** English Wikipedia's action API (`en.wikipedia.org/w/api.php`): whether a title
  exists, where it redirects, whether it is a disambiguation page, its first sentence, and the page's own revision
  history (timestamps and edit summaries only) to find page moves (renames). This is a small addition to the brief,
  needed to apply the article rule and to follow renames.
- **User-Agent:** every request sends only `research-script` (no name, email, URL or contact). Wikimedia's 2026
  rate limits treat such a client as "unidentified": 10 requests a minute. So Wikimedia calls go one at a time, at
  least 7 seconds apart, and wait as long as any `Retry-After` says. If Wikimedia refuses the User-Agent (403), the
  study stops and says so; the User-Agent is never changed.
- **Spot prices and volumes:** Binance's public market data: daily USDT-pair candles (close, quote volume) from
  `data-api.binance.vision/api/v3/klines` (one request per 1,000 days per symbol), which serves delisted pairs too;
  a random sample of coin-months is checked candle for candle against the `data.binance.vision` monthly zip files.
  Coins are used as they were listed at each date (delisted pairs stay in).
- **Perpetual futures (USD-M):** `data.binance.vision/data/futures/um/monthly/klines/<SYM>/1d/` (daily candles) and
  `.../monthly/fundingRate/<SYM>/` (every 8-hour funding payment; files start in Jan 2020). Binance's futures API
  (fapi) refuses this network (451), so only the archive is used. Downloaded only for coins and months that can
  enter the long-short test.
- **T-bills:** the US Treasury's daily bill rates CSV, one file a year 2017-2026,
  `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates`,
  13-week coupon-equivalent yield.
- **Comparison only (no test):** SPY's daily adjusted close from Yahoo's chart API (one request), for the table of
  the owner's other options. If refused, SPY is quoted from round 8's factor study instead.
- Not used: GeckoTerminal, any account, key or login. Nothing about the owner's bot, its journal or research/shadow*.

## 3. The article map (fixed before any view or price)

**Candidates** (`coins.py`): 140 coins that were among the larger coins at some time in 2017-2026 (general
knowledge) and have a Binance USDT spot pair (checked against the file listing of data.binance.vision, names only).
Their titles to try were written from general knowledge, then widened once (still before any view or price) with
more spellings and with every English-Wikipedia sitelink of a Wikidata item that is an instance of
"cryptocurrency" or "blockchain" (one Wikidata query, 93 titles). Left out before any lookup: stablecoins, wrapped and gold-backed tokens, every token
launched on pump.fun (e.g. MOODENG, FARTCOIN, PUMP, GOAT, PNUT, ACT, CHILLGUY), and every other Solana memecoin
launched in 2024-2026 (pump.fun origin is hard to rule out from public lists), except $TRUMP (launched Jan 2025
through Meteora, not pump.fun). Older big memecoins not from pump.fun (DOGE, SHIB, PEPE, BONK, WIF, FLOKI) stay.

**The rule for a coin's article** (applied by `articles.py resolve` plus a reading of each first sentence):

1. Try the coin's titles in the listed order; follow redirects to the final page.
2. Keep the first final page that exists, is not a disambiguation page, and whose subject is the coin itself or the
   blockchain, ledger or decentralized network whose native token it is (the first sentence calls it a
   cryptocurrency, coin, token, blockchain, distributed ledger, or a decentralized network/platform/protocol for
   payments, smart contracts, storage, oracles or computing).
3. Drop the coin when the page's subject is something else: a company, exchange (centralized or decentralized),
   lending or prediction-market app, organization or DAO, foundation, project, person, animal, meme, video game,
   virtual world, NFT collection, app, browser, wallet or wireless system, or a page about another coin (e.g. a title
   that redirects to Ethereum), or when no title works. A generic word page (e.g. "Solana", "Polygon", "Shiba Inu" the dog, "Pepe the
   Frog") never counts; only the coin's own page.
4. One article, one coin: if two coins land on the same article (e.g. a token and its company), the article is
   dropped for both.
5. Renames: views are summed over the article's current title, from the day it took that title, and every former
   main-namespace title found in the page's own move history, for the days it was the title; after a move away, a
   former title's views still count only if it redirects to the article today. Other redirects are not counted
   (their traffic is a small, steady share; counting all of them would need thousands of requests at 10 a minute).
6. Any title containing an AI model's name is dropped by script (`common.blocked`, stored only as hashes) and never
   written or fetched.

The decisions per coin are in `decisions.json` (with the reason for each drop) and the table in section 3a, made from
`resolve.json` (page metadata and first sentences only). Each kept article's page moves since Jun 1, 2017 are read
from its revision history (timestamps and edit summaries only) by `articles.py moves` after this plan is committed
and before any view is downloaded; they go to `article_map.json` and change nothing in the rule.

### 3a. The map (44 coins kept of 140 candidates)

| Coin | English Wikipedia article | Why it counts |
|---|---|---|
| BTC | Bitcoin | cryptocurrency |
| ETH | Ethereum | blockchain |
| XRP | XRP Ledger | cryptocurrency platform (old title Ripple (payment protocol) redirects here) |
| LTC | Litecoin | cryptocurrency |
| BCH | Bitcoin Cash | cryptocurrency |
| BSV | Bitcoin Satoshi Vision | cryptocurrency (Bitcoin SV redirects here) |
| EOS | EOS.IO | blockchain protocol based on the cryptocurrency EOS |
| BNB | BNB Smart Chain (blockchain platform) | the blockchain whose native token is BNB (the coin's own titles redirect to the exchange, Binance, and are not used) |
| ADA | Cardano (blockchain platform) | blockchain platform |
| XLM | Stellar (payment network) | cryptocurrency protocol |
| TRX | Tron (blockchain) | blockchain |
| XMR | Monero | cryptocurrency |
| DASH | Dash (cryptocurrency) | cryptocurrency |
| ETC | Ethereum Classic | blockchain-based platform |
| NEO | NEO (blockchain) | blockchain-based cryptocurrency |
| IOTA | IOTA (technology) | distributed ledger and cryptocurrency |
| ZEC | Zcash | cryptocurrency |
| XTZ | Tezos | blockchain |
| DOGE | Dogecoin | cryptocurrency |
| LINK | Chainlink (blockchain oracle) | decentralized oracle network |
| DOT | Polkadot (blockchain platform) | blockchain |
| SOL | Solana (blockchain platform) | blockchain platform |
| AVAX | Avalanche (blockchain platform) | blockchain platform |
| POL (MATIC) | Polygon (blockchain) | blockchain platform |
| SHIB | Shiba Inu (cryptocurrency) | cryptocurrency (not the dog-breed page) |
| ALGO | Algorand | blockchain platform |
| ATOM | Cosmos (network) | blockchain ledger platform |
| FIL | Filecoin | cryptocurrency |
| LUNA (to May 2022), then LUNC | Terra (blockchain) | blockchain protocol |
| HBAR | Hedera (distributed ledger) | distributed ledger |
| NEAR | NEAR (blockchain platform) | blockchain platform |
| TON (then GRAM) | TON (blockchain) | blockchain |
| SUI | Sui (blockchain platform) | blockchain |
| XNO (NANO) | Nano (cryptocurrency) | cryptocurrency |
| GRT | The Graph | decentralized protocol |
| CHZ | Chiliz | blockchain platform |
| INJ | Injective (blockchain) | blockchain |
| STX | Stacks blockchain | blockchain |
| XVG | Verge (cryptocurrency) | cryptocurrency |
| BTG | Bitcoin Gold | cryptocurrency |
| FIRO (XZC) | Firo (cryptocurrency) | cryptocurrency (Zcoin redirects here) |
| TRUMP | $Trump | meme coin cryptocurrency (launched through Meteora, not pump.fun) |
| ASTR | Astar Network | blockchain |
| PYTH | Pyth Network | decentralized market-data (oracle) network |

Dropped examples (all 96 with reasons in `decisions.json`): Uniswap, PancakeSwap (exchanges); Aave (lending app);
Basic Attention Token (redirects to the Brave browser); Helium Network (a wireless system); World (a verification
project); Decentraland, Axie Infinity (virtual world, game); Aptos Labs (a company); Optimism (redirects to
Ethereum); dogwifhat, Floki (redirect to the generic "Meme coin" page); Kusama, Elrond, Lisk, Bancor, Enjin, Oasis,
Horizen, Arweave (titles that land on an artist, a fictional character, a surname, a historical currency, a band, a
radio station, the word horizon, a video platform); The Sandbox, Steem, Celo, Stratis (disambiguation pages); 70
coins with no page under any tried title (e.g. VeChain, Internet Computer, Pepe, Arbitrum, Render, Bittensor).
Several big coins (BNB's own page, VET, ICP, PEPE, ARB) are therefore absent or present only through their chain.

## 4. Definitions

- **Weeks:** Monday 00:00 UTC to the next Monday 00:00 UTC. A decision is made at Monday 00:00 (Sunday's daily
  close) and held for the week. The first decision is Mon Jan 1, 2018; the last is Mon Nov 23, 2026 (465 weeks).
- **Views known at the decision:** the 7 UTC days Sunday to Saturday that end two days before the decision Monday
  (Saturday's numbers were finished 24 hours before the trade; Sunday's are not used, as they may not be published
  yet). `W0` = the sum of those 7 days. Baseline `B` = the median of the 8 weekly sums before that (the 56 days
  before the window). Missing days after the page existed count as 0.
- **Attention jump:** `J = ln((W0 + 1) / (B + 1))`. J = 0.69 means the views doubled against the baseline.
  A **spike** is J >= ln(r) for a ratio r (fixed r = 2); a **slump** is J <= -ln(r).
- **Universe each week (big coins):** a mapped coin is eligible at a decision if (a) it has a Binance USDT spot
  close on the decision Sunday and at least 56 days of spot trading (across its renamed symbols); (b) its median
  daily quote volume over the 28 days to Sunday is at least $5M (missing days count as 0); (c) its article existed
  (current or former title) for at least 98 days before the window (so every baseline variant has its data) and its
  baseline B is at least 70 views a week; (d) its first Binance day is before Oct 17, 2026 (blinding; no candidate
  is expected to fail this). The **universe** is the 20 eligible coins with the highest 28-day median volume (all of
  them if fewer than 20).
- **Symbols:** a coin's USDT spot symbols are used in date order (e.g. VEN then VET, MATIC then POL, NANO then XNO,
  BCC then BCHABC then BCH, EOS then A, TON then GRAM). LUNAUSDT counts as Terra only until May 31, 2022 (afterwards
  the symbol is Terra 2.0, a different coin); LUNCUSDT continues it. Volume and history are counted across a coin's
  symbols (quote volume in USDT does not depend on a swap ratio); returns never cross a symbol change: a coin held
  when its symbol stops trading is sold at that symbol's last close (forced exit) and the rest of the week is cash.
  The same applies to delistings and trading halts. Any same-symbol day-over-day change above 20x or below 1/20 is
  checked; a redenomination (a halt then a 100x-1000x jump) splits the history there.
- **Returns:** a coin's weekly return is its close on the Sunday ending the week over its close on the Sunday before
  the decision, minus 1.

## 5. Costs (fixed now)

- **Spot:** 0.10% fee per side (Binance's regular-user spot fee, no BNB discount:
  https://www.binance.com/en/fee/schedule) plus slippage by the coin's 28-day median daily volume: 0.05% at $100M or
  more, 0.10% at $20M-$100M, 0.25% at $5M-$20M; 0.50% for a forced exit (delisting, halt, symbol change). These are
  round 6's altcoin study's levels. Cost = turnover x (fee + slippage), where turnover is the change from the
  drifted weights to the new target weights.
- **Perpetuals:** 0.05% taker fee per side (Binance USD-M regular tier: https://www.binance.com/en/fee/futureFee)
  plus the same slippage tiers (by spot volume). **Funding:** every 8-hour funding payment during the week from
  Binance's archive: a long position pays the rate times its notional when the rate is positive (receives when
  negative); a short receives it. Notional is the week's starting leg weight. Margin (USDT) earns nothing.
- **Cash:** T-bills, at the 13-week coupon-equivalent yield of the last Treasury day on or before the decision
  Sunday: (1 + y)^(7/365) - 1 a week. Moving between BTC and cash costs the BTC spot cost per side (0.15%).
- Every strategy and benchmark pays its first purchase from cash at the start of each period; nothing is charged for
  a final sale at the end (the same for all).

## 6. The tests (k = 5, frozen on the fit period)

Each rule has a sign s: **reversal** (s = +1: high attention is bad news next week) or **continuation** (s = -1:
high attention is good news). Where a rule has a sign or a setting to choose, the choice is the one with the best
fit-period mean weekly log return against that test's benchmark (ties: reversal, then the fixed values below).
The choices are written to `frozen.json` and committed before the scored weeks are computed.

1. **T1. BTC timing, fixed spike level.** Hold BTC; in the week after a spike (J >= ln 2 for the Bitcoin article)
   hold T-bills instead (reversal). Continuation version: hold T-bills in the week after a slump (J <= -ln 2).
   Sign chosen on the fit period. Benchmark: holding BTC.
2. **T2. BTC timing, fitted spike level.** As T1, with the sign s and the ratio r (1.25, 1.5, 2 or 3) both chosen on
   the fit period (8 combinations). Benchmark: holding BTC.
3. **T3. Cross-section, long-only, fixed.** Each week hold, in equal weights, the third of the universe (round(n/3)
   coins) with the lowest J (reversal) or the highest J (continuation); sign chosen on the fit period; baseline 8
   weeks. Benchmark: an equal-weight basket of the whole universe, rebalanced weekly, same costs.
4. **T4. Long-short on perpetuals.** Among universe coins with a USD-M perpetual (its own close on the decision
   Sunday and at least 28 days of trading), long the third with the best J for the chosen sign and short the third
   with the worst, each leg 50% of capital (no leverage overall), equal weights within a leg, weekly; funding paid
   and received. Fewer than 6 such coins: cash (earning nothing). Sign chosen on the fit period. Benchmark: T-bills.
5. **T5. Cross-section, long-only, fitted.** As T3 with the baseline length (4, 8 or 13 weeks), the share held (a
   fifth, a third or a half of the universe) and the sign chosen on the fit period (18 combinations). Benchmark: the
   equal-weight universe basket.

Ties in J are broken by coin id (alphabetical). If the universe has fewer than 6 coins, T3/T5 hold the whole basket
(no bet that week).

## 7. Nulls

- **Holding BTC** (T1, T2) and **the equal-weight universe basket** (T3, T5): the benchmarks.
- **T-bills** (T4).
- **Random paths with the same calendar shape** (10,000 each, fixed seed):
  - T1, T2: the rule's out-of-BTC spells (same number of spells, same lengths, same number of weeks out) placed in
    random order among the in-BTC spells (the spell lengths of both kinds shuffled), so the number of switches and
    the costs are the same.
  - T3, T5: each week the same number of coins held as the rule, chosen at random from the same universe, with the
    same number of coins swapped each week as the rule (random ones out, random ones in; coins that leave the
    universe are replaced and count as swaps).
  - T4: random long and short sets of the rule's sizes from the same perpetual universe, with the rule's number of
    swaps per leg each week.

## 8. Time split

- **Fit period:** decisions from Jan 1, 2018 to Dec 25, 2023 (313 weeks; for T4 from the first week with at least
  6 perpetual coins and funding data, about Jan 2020). Used for the relation report and every choice in section 6.
- **Scored period:** decisions from Jan 1, 2024 to Nov 23, 2026 (152 weeks, ending Nov 30, 2026). Computed once,
  after `frozen.json` is committed.

## 9. The bar (each test)

Both must hold on the scored weeks:

1. **Beat the benchmark:** the mean weekly difference in log growth (rule minus benchmark, after all costs) is above
   zero with one-sided P < 0.05 / 5 = 0.01 in a circular block bootstrap of the weekly differences (4-week blocks,
   10,000 resamples; P = share of resampled means at or below zero). The weekly series is the portfolio's, so
   overlapping positions are handled at the portfolio level.
2. **Beat the random null:** the share of the 10,000 random paths whose scored log growth is at least the rule's
   (the uncentred position) is below 0.01.

Also reported (no verdict): the bootstrap P recentred on zero (share of resamples of the demeaned differences at
least as large as the observed mean), 2- and 8-week blocks, costs doubled, each long-only rule against BTC, and
each rule without its best 2 weeks.

## 10. What gets reported

1. The fit-period relation first: next-week returns by attention-jump bucket (BTC: J buckets over time; the
   cross-section: terciles and quintiles of J each week against the universe's average; the mean weekly rank
   correlation), and how J relates to the past week's return (does attention just follow price?).
2. The frozen choices.
3. Each test on the scored weeks, once: yearly growth, worst fall, $2,000 at the end, Sharpe, the bootstrap P, the
   random-null position, the verdict; trades a week in plain words.
4. The owner's other options over the same weeks: T-bills, holding BTC, SOL, SOL staked (~5% a year added), SPY, and
   the memecoin rule (about -5% a trade).
5. If something passes: a sketch of a forward paper test (propose only, build nothing).

## 11. Blinding and privacy

No pump.fun token is a candidate (section 3); nothing about the owner's bot, its journal or research/shadow* is
opened. No secrets are read. No file contains an AI model's name. Raw downloads live in the scratch folder
(`r8wikiattn/`, one empty subfolder per source) and are deleted at the end.

## 12. Known or seen before this plan

- Seen: Binance's file listings (symbol names, which pairs have perpetuals, funding files from Jan 2020), Wikipedia
  page metadata and first sentences (`resolve.json`), one Wikidata list of crypto article titles, Wikimedia's
  rate-limit page, and status codes of the sources. One reachability check downloaded a single day of the Bitcoin
  article's views (Jul 1, 2015, before the study window); only its status code and size were looked at.
- Known: round 6's altcoin study found that an equal mix of liquid Binance coins lost about 55% a year from Dec 2023
  to Nov 2026 while BTC made about +14% a year; round 8's sentiment study that BTC is about $60,000 now after a top
  above $110,000 in Oct 2025; general knowledge of crypto's path to mid-2026. The scored years are therefore not
  blind to the researcher; that is why every choice is mechanical and made on the fit weeks only.
- The bootstrap's synthetic check (`selftest.py`) gave 7.7% false alarms at a nominal 5% on heavy-tailed noise
  (300 trials): slightly liberal, which is one more reason the bar also asks for the random null.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 03:38 | T4's scored weeks end with the last week that Binance's funding archive fully covers when the scored run starts. On Dec 1, 03:38 the Nov 2026 monthly files (klines and funding) were not yet published and the archive has no daily funding files, so unless they appear first, T4 is scored on decisions Jan 1, 2024 - Oct 19, 2026. A per-coin "funding covers the week" filter was rejected because it would look ahead (a coin delisted mid-week would be skipped). | Yes: no perpetual price or funding file had been downloaded. |
| Dec 1, 03:38 | The raw-download folder is passed in the `R8WIKI_RAW` environment variable (no default path in the code). | Yes (no effect on any number). |
| Dec 1, 04:09 | The page-move histories (`article_map.json`, 67 moves) showed that some articles spent months in draft space (Cardano Dec 2018 - Oct 2020, IOTA May 2019 - May 2020) and that drafts and sandboxes were merged into some histories. So (1) "the article existed for 98 days" now means without a break: each of the 13 weekly sums before the window must have at least 7 views; (2) a title counts from a move into it to the next move out of it (events of that title only), rather than by the order of all moves. 77 titles in all. | Yes: no page view had been downloaded (only move metadata). |
| Dec 1, 03:45 | Perpetual files were downloaded for every kept coin's perp symbols (45), a superset of those that enter the universe from 2020 (37 coins), to use the time while the slow Wikipedia downloads ran. Only universe coins are used. | Yes (no rule change). |
| Dec 1, 04:53 | `prepare.py`: two crash fixes while building the panel (view-file numbering for titles that appear twice in a move history; a date type). No definition changed. The fit run followed at 04:54 and `frozen.json` was committed before the scored run. | Views and prices were loaded; no return had been computed or seen. |
