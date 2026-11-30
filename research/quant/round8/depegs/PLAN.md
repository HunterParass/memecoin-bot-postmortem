# Stablecoin depegs: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Across every notable dollar-stablecoin depeg since 2018, what would a simple rule have earned: buy when
the price falls below $0.98 (or $0.95), hold until it is back above $0.995 or a time limit, net of costs, with the
coins that never came back (UST and others) counted in full? Does it beat T-bills by more than luck?

Written by 20:32 UTC (committed then), before any price was read. What had been looked at: which public endpoints answer (status
codes only); DefiLlama's list of stablecoins (names, ids, peg type, peg mechanism, today's supply); the *dates and coin
keys* of DefiLlama's daily stablecoin price file (it runs from 2020-12-30 to 2026-11-30 and covers 416 coins; not one
price value was printed); which stablecoin markets Binance (data.binance.vision), Bitstamp, Coinbase and Kraken list.
CoinGecko's keyless history answers 401 (needs a key), so it is not used.

**Honesty about prior knowledge.** The famous outcomes are common knowledge and were known before this plan: USDC fell
to about $0.88 on Mar 11, 2023 and was back at $1 within about three days; UST collapsed in May 2022 and never came
back. The plan fixes every rule and number in advance so nothing can be tuned to the outcomes, but the scored years
are not "unseen" in the way a forward test is. That is one more reason for the strict bar and the minimum event count
below. Anything changed later goes in the Amendments table at the end, with the time and whether it was decided before
any of its data was read.

Nothing is traded. No account, key or login is used. Memecoins, pump.fun and the owner's bot are left out entirely.

## 1. The coins (the universe), decided from dates and market caps only

- **Candidates:** every coin on DefiLlama's stablecoin list (as downloaded Nov 30, 2026; 358 coins) with peg type
  "peggedUSD", minus bridged copies of another coin (a name containing "Peg", "Bridged" or "Wrapped", e.g. "Binance
  Peg BUSD"). Coins that died early and were never added to DefiLlama (e.g. ESD, BAC, IRON in 2020-21) have no keyless
  history and cannot be tested; they are named as a limit.
- **Notable on the day:** a coin can trigger the rule on day d only if its circulating supply on day d-1 was at least
  **100 million tokens** (DefiLlama `stablecoincharts/all?stablecoin=<id>`, field `totalCirculating.peggedUSD`: a
  token count, *not* valued at the market price, so no price enters the definition). If DefiLlama's supply series has
  no value for d-1, the last value in the 7 days before is used; otherwise the coin is not notable that day.
- **Mechanism:** DefiLlama's `pegMechanism` label as of Nov 30, 2026: fiat-backed, crypto-backed or algorithmic. (The
  labels are today's; e.g. USDD launched in 2022 as "algorithmic" and is labelled crypto-backed now. Both are shown in
  the report where they differ.)
- **Top 3 (variant 3):** the three largest USD stablecoins by the same supply count on day d-1, among all candidates
  that have a supply value that day.

## 2. The daily price (one number a day, at 00:00 UTC)

The rule checks once a day, at 00:00 UTC, like a person looking once a day. The price p(c,d) of coin c on day d is:

1. **From 2020-12-30:** DefiLlama's daily stablecoin price (`stablecoins.llama.fi/stablecoinprices`, stamped 00:00 UTC;
   sourced from CoinGecko or DefiLlama's own price feed). It is the only keyless history that covers every coin.
2. **2018-01-01 to 2020-12-29** (and for any coin source 1 lacks): the open of the 00:00 UTC 1-hour Binance kline of
   the coin against USDT (data.binance.vision), times USDT's dollar price at 00:00 UTC. USDT's dollar price = the last
   Kraken USDT/USD trade before 00:00 UTC (public trades API); if Kraken has no trade in the 24 hours before, Bitstamp's
   USDT/USD 1-hour open, else that day is missing. USDT itself uses that Kraken price.
3. A coin with no price from either source on a day is not tradable that day (no entry; an open position waits).

**Glitch rule (data errors only).** A day that would trigger an entry is treated as a bad print, and skipped, only if a
second public source (Binance, Coinbase, Kraken or Bitstamp hourly data, converted to dollars as above) has a price for
the same coin within one hour of 00:00 UTC that day and that price is at or above $0.99. Triggers with no second
source are kept and flagged "one source".

**Cross-checks (before scoring; in `checks.json`):** coverage per coin and year; DefiLlama against Binance and the US
exchanges on the 00:00 UTC price over all days both have (median gap, share of days more than 1% apart); and the two
big events, USDC on Mar 10-14, 2023 and UST on May 7-20, 2022, in at least two independent sources each (DefiLlama
daily, Binance hourly, and Coinbase, Kraken, Bitstamp or Curve hourly where they exist).

## 3. The rule (variant 1) and its costs

- **Armed:** a coin is armed once its price has been at or above **$0.995** on some day, and again after each exit only
  once it has been back at or above $0.995 on a later day. (So a coin that never comes back is bought once, not again
  and again.)
- **Entry:** the first day d on which the coin is armed, notable (section 1), and p(c,d) < **$0.98**: buy $2,000 at
  p x (1 + fee + slip(p)).
- **Exit:** the first later day d' within **90 days** with p(c,d') >= **$0.995**: sell at p x (1 - fee - slip(p)).
  If that never happens, sell on day d+90 at that day's price, whatever it is. If the coin has no price on d+90, the
  last price before it is used (the "zero" stress case in section 6 sets such positions to nothing).
- A trade still open on Nov 30, 2026 is valued at that day's price, after exit costs, and flagged "open".
- **Costs, fixed now:** fee **0.1% a side**; slippage per side `slip(p) = 0.05% + 10% x max(0, 1 - p)`, so it widens in
  a panic: 0.25% at $0.98, 0.55% at $0.95, 1.25% at $0.88, 5% at $0.50. A normal round trip costs 0.3%; buying at
  $0.88 and selling at $0.995 costs about 1.5% of the money.
- **Net return** r = sale proceeds / cost of purchase - 1. **Days locked** = d' - d (at least 1).
- **T-bills over the same days:** the sum over the held calendar days of the 13-week T-bill yield (Yahoo `^IRX`, the
  previous trading day's value) / 100 / 365. **Excess** e = r - that.
- **Redemption and withdrawal limits** (described in the report, not modelled): a $700-$2,000 buyer cannot redeem with
  the issuer (Tether: verified accounts, $100,000 minimum, 0.1% fee; Circle: business accounts only; Paxos and First
  Digital: institutional accounts) and must sell on a market. Exchanges can halt withdrawals or conversions in a panic
  (Coinbase paused USDC-USD conversion over the Mar 11-12, 2023 weekend). The rule only ever sells on the market.

## 4. Variants (k = 5, all fixed now)

| # | Coins | Entry | Exit |
|---|---|---|---|
| 1 | all notable coins | first daily price < $0.98 | >= $0.995 or 90 days |
| 2 | fiat-backed only (DefiLlama label; the brief's USDC, USDT, BUSD, TUSD, USDP, PYUSD, FDUSD and other fiat-backed ones) | < $0.98 | >= $0.995 or 90 days |
| 3 | the top 3 by supply on the day before | < $0.98 | >= $0.995 or 90 days |
| 4 | all notable coins | first daily price < $0.95 | >= $0.995 or 90 days |
| 5 | "buy every panic": all notable coins, the same $2,000 into every event | < $0.98 | sell exactly 30 days later, no take-profit |

Each event gets the same $2,000 (an equal split across events). Arming and re-arming (section 3) apply to every
variant; variant 4's arming is the same (a day at or above $0.995), only its entry level differs.

## 5. Time split and the bar

- **Fit years:** events triggered 2018-01-01 to 2021-12-31. **Nothing is fitted**: every number above comes from the
  brief or is fixed here. The fit-year events are reported first, as what someone in January 2022 would have seen.
- **Scored years:** events triggered 2022-01-01 to 2026-11-30, computed once.
- **Episodes:** events of a variant whose entry days are within 7 days of each other (chained) form one episode (for
  example all coins that fell together in March 2023). The bootstrap resamples episodes, not single coins, because
  coins that fall together are not independent.
- **Too few events = no verdict.** A variant gets a verdict only with at least **10 scored events in at least 8
  episodes**. Otherwise it is reported as descriptive, plainly.
- **Pass** (per variant, scored years) needs all of:
  (a) the event count above;
  (b) the mean excess per event over T-bills > 0 with a one-sided episode bootstrap P < **0.05/5 = 0.01**
  (100,000 resamples, seed 20261130; P = share of resamples with a mean at or below 0);
  (c) per locked dollar-year: (sum of net dollar gains - sum of T-bill dollars) / (sum of $2,000 x years locked) > 0,
  same bootstrap, P < 0.01. (With equal stakes its sign equals (b)'s, so its P is the same; it is reported for size.)
  Total losses are counted in full: a coin that dies loses what its price says.
- Anything that passes still needs a registered forward paper test and the owner's yes before any money.

## 6. Nulls, robustness and sensitivities (reported, no verdicts, k unchanged)

- **Null 1, T-bills:** in the bar.
- **Null 2, random calm days:** for each scored event, a random day for the same coin with p >= $0.995, supply >= 100
  million tokens, not inside any variant-1 trade, in the scored years; hold the same number of days as the event's
  trade, same costs. 10,000 draws of the whole set (seed 20261130); report the mean and the share of draws with a mean
  at or above the rule's.
- **Robustness:** the result without the best episode; without the worst; the median event.
- **Sensitivities:** time limit 30 and 365 days; costs doubled; positions whose coin stopped trading set to zero;
  "one source" triggers dropped; notability at 50 million and 500 million tokens; and an **hourly** version for the
  coins Binance lists (the same rule checked every hour on Binance's X/USDT closes times USDT's dollar price from
  Bitstamp hourly data, else Coinbase, else USDT = $1, flagged).

## 7. What gets reported

- Every event in a table: coin, mechanism, trigger date, supply at the trigger, the lowest daily price within 90 days
  (and the lowest hourly price where Binance or a US exchange lists it), days until back at $0.995 (or "never"), and
  each variant's net result.
- The average, median and worst outcome; what $2,000 into each event became in total; the result per locked
  dollar-year against T-bills.
- **Depth:** how much a $2,000 buyer could have bought near the bottom: the dollar volume traded on Binance (and on a
  US exchange where listed) in the hour of the lowest price and in the 24 hours around it, in $2,000 tickets;
  "unknown" where no keyless volume history exists (most on-chain-only coins).
- **What separated recovery from death:** recovery rate and days by mechanism (fiat, crypto, algorithmic) and by
  whether the issuer's redemption stayed open, from documented facts with sources.
- Comparisons: T-bills, lending USDC (Aave's USDC rate history from DefiLlama's keyless yields API, if it answers),
  holding BTC and SOL over the scored years, staking SOL (about 5% a year), the memecoin rule (about -5% a trade, from
  the brief only; nothing of the bot is opened).

## 8. Data (public, keyless, about one request a second, User-Agent "research-script")

| What | Source |
|---|---|
| Stablecoin list, mechanism labels | `stablecoins.llama.fi/stablecoins` |
| Supply history (token counts) | `stablecoins.llama.fi/stablecoincharts/all?stablecoin=<id>` |
| Daily prices from 2020-12-30 | `stablecoins.llama.fi/stablecoinprices` |
| Hourly klines (USDC, PAX/USDP, TUSD, BUSD, DAI, sUSD, FDUSD, UST, USDe, FRAX, USD1, RLUSD... against USDT/BUSD) | `data.binance.vision` monthly and daily zips |
| USDT/USD (2018-2020 daily price; conversions) | Kraken public trades `api.kraken.com/0/public/Trades`; Bitstamp `api/v2/ohlc/usdtusd` |
| US-exchange hourly cross-checks (UST-USD, USDT-USD, DAI-USD, ...; USDC-USD) | Coinbase `api.exchange.coinbase.com/products/<id>/candles`; Kraken trades; Bitstamp OHLC |
| Curve pool prices (cross-check, if it answers keyless) | `prices.curve.fi` |
| T-bills | Yahoo `^IRX` daily |
| Comparisons | Coinbase BTC-USD and SOL-USD daily; DefiLlama yields (Aave USDC) |

Raw files go to `.../scratchpad/r8depegs/<source>/` (one new, empty folder per source), never the repo, and are
deleted at the end.

**Order of work (each step its own commit):** this plan; the data checks and the frozen event list (entry days,
coins, supply, mechanism, episodes; no exit, low or return printed); then the single scored run and the report.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 20:35 | Header: "written at about 20:45" corrected to "by 20:32" (the commit time); nothing else. | - |
| Nov 30, 20:35 | **Bad prints, both directions.** (1) A daily price at or below 0 or above $1.50 is treated as missing (a data error, not a price). (2) An *exit* on a price at or above $0.995 that jumped from below $0.90 the day before is accepted only if a second source (as in the glitch rule) shows at least $0.99 within an hour of 00:00 that day, or the coin's price the next day is also at or above $0.98; otherwise that day is treated as missing for exits. (A single bad $1.00 print on a dead coin would otherwise book a huge fake gain.) | Yes: written while the downloads were still running; no price had been read. |
| Nov 30, 21:00 | **Data coverage found in the checks (part A).** (1) DefiLlama's USDT supply before April 2019 counts only the Ethereum tokens (25-60 million), not the Omni tokens that made up nearly all of USDT's $1.8-2.8 billion then, so by the rule USDT would not be "notable" in 2018. Fix: USDT counts as notable from 2018-01-01 until DefiLlama's count first reaches 100 million (Apr 12, 2019). This only touches the fit years (no verdict). (2) Bitstamp's PYUSD/USD daily candles have zero volume on most days (stale prices: they differ from DefiLlama by over 1% on 41% of days, against 0% for Coinbase's PYUSD-USD). Fix: an exchange candle with zero volume carries no price, in every exchange series (Binance, Coinbase, Bitstamp). (3) Binance's FRAXUSDT starts Jan 2026 at about $0.32: it is the renamed FXS governance token, not the FRAX stablecoin, and is not used. (4) Kraken's USDT/USD (2018-2020) has no overlapping second USD source (Bitstamp starts Jun 2021, Coinbase later), so it is not cross-checked. (5) 9 ever-notable coins have no keyless price at all (M, FLEXUSD, MUST, USDV, USDB, MOVEUSD, USDM, PUSD, a second "USDP"); they cannot be tested. | Yes: only coverage counts, supply counts and the agreement between price sources (aggregates over all days) had been computed; no event, low, recovery or return. |
| Nov 30, 21:05 | Two details of the glitch rule, as coded before any data was read: when several second sources exist, their **median** is compared with $0.99; Binance counts as a second source only on days it is not the primary. | Yes (written into `common.py` at 20:50, before any download had finished). |
| Nov 30, 21:05 | **Event list frozen** (`events_frozen.csv`: coin, entry day, supply, mechanism, source, one-source flag, episode; no exit, low or return was printed). Variant 1 has 58 scored events in 33 episodes (34 fit-year events); variant 2 has 7 in 6 and variant 3 has 2 in 2, so **variants 2 and 3 get no verdict (too few events)**; variant 4 has 20 in 17, variant 5 has 45 in 29. 53 of the 58 scored variant-1 events have only one price source (DefiLlama) on the entry day. 3 trigger days were skipped by the glitch rule (sUSD Sep 20-21, 2021; UST May 9, 2022). | - |
| Nov 30, 21:24 | Cross-checks (part B) done before the scored run. Kraken no longer serves UST trades ("invalid pair"), and Curve's price API has nothing for May 2022, so UST is checked in DefiLlama, Binance and Coinbase only. Curve's API quotes the reference token in the main token (it showed 1.21 at USDC's worst hour), so its prices are inverted in `checks.py`. Seen in the checks: on 2022-05-09 DefiLlama's UST price (0.754) equals its next day's while Binance and Coinbase show 0.995 at 00:00, so DefiLlama's daily stamp is not always a 00:00 snapshot; the glitch rule skipped that day as planned. | The big-event prices were read here, before the scored run; the rules and the event list were already frozen. |
| Nov 30, 21:25 | **The scored run.** A first start (21:24:38) stopped with a pandas error in the depth step (two Binance pairs joined without sorting), before anything was printed or saved; fixed with a sort and run once, 21:25:04-21:25:23. Then `report.py` was changed for display only (events sorted by date, labels). No number changed. | - |
| Nov 30, 21:27 | **Exploratory, after the scored run** (`extra.py`, `extra.json`; no verdicts, they cannot change the result): entries more than 10% below both neighbouring days (likely bad prints in DefiLlama's single source), only coins with 1 billion tokens or more, the brief's own fiat list, wins against losses, Binance volume on the entry day. | No: written after the results were seen. |
| Nov 30, 21:32 | Line-length and unused-import fixes in the scripts (no logic change). `score.py` was rerun once as a check: identical results (apart from the run time); the original `results.json` (21:25) was kept. | - |
