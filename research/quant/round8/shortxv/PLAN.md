# Shorting brand-new perp listings on other exchanges: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** `round8/shortnew` rule 1 (short a brand-new Binance listing's USD-M perpetual at the close of its
day 2, 1x isolated margin, cover 7 days later) made +7.2% a trade on 168 scored shorts (P 0.0085; about +6% and
P 0.016 with the two left-out coins priced, `round8/leads_sens`). `round8/shortpop` found the same short on older
coins newly listed by Upbit or Coinbase made almost nothing. Does the **same frozen rule, unchanged**, make money
on **brand-new perpetual listings on other exchanges, for tokens Binance did not list** (no Binance spot or perp
listing from before the listing to 60 days after it)? Does it beat (a) T-bills and (b) shorting random
established coins of the same exchange on the same days? Nothing is fitted: every choice below copies shortnew or
is fixed now.

Written Dec 1, 2026, ~03:30 UTC, before any price, volume or funding rate of any coin was downloaded or opened for
this study. What I had seen before writing it (on record):
- shortnew's PLAN.md, RESULTS.md and code; shortpop's RESULTS.md; leads_sens's RESULTS.md; review_leads/REVIEW.md
  (so the result to be replicated, its by-year split, its wipe-outs and its average path are known to me);
  ideas.md sections 1 and 3 only.
- Venue metadata, names and dates only: OKX's list of live swap instruments (tickers, list times, categories),
  OKX's historical-data link service (it serves daily all-swap funding files from mid-2022 and monthly per-swap
  1-minute candle files), the format of OKX's position tiers (one coin), Hyperliquid's perp `meta` (235 tickers,
  max leverage, delisted flags). No price, volume or funding value of any coin has been opened.
- **Bybit is dropped**: its public API answers 403 "The Amazon CloudFront distribution is configured to block
  access from your country" on this network. As the brief says, no way around it is tried (no other Bybit host,
  proxy or VPN). So the venues are **OKX and Hyperliquid**.

Proposal only: no account, login, key, wallet, payment or trade. Public keyless sources, about one request a
second per host, User-Agent "research-script". Nothing about pump.fun tokens or the owner's bot is opened.

## 1. Data

| What | Source |
|---|---|
| OKX swap universe and funding | OKX's daily all-swap funding files (`static.okx.com/cdn/okex/traderecords/swaprates/daily/<YYYYMMDD>/allswap-fundingrates-<YYYY-MM-DD>.zip`, found through `GET /api/v5/public/market-data-history?module=3`), from the first day served (mid-2022) to 2026-11-30: every USDT swap's settlements, including swaps delisted since. Plus today's instrument list (`GET /api/v5/public/instruments?instType=SWAP`: list times, categories). |
| OKX daily candles | `GET /api/v5/market/history-candles?bar=1Dutc` (UTC days; open, high, low, close, quote volume) for swaps still listed; for swaps no longer listed, OKX's monthly 1-minute candle files (`module=2`) aggregated to UTC days. A few live swaps are fetched both ways to check they agree (mechanics only). |
| OKX maintenance margin (test 2) | `GET /api/v5/public/position-tiers?instType=SWAP&tdMode=isolated` (tier 1 `mmr`), today's values. |
| Hyperliquid | `POST api.hyperliquid.xyz/info`: `meta` (main perp dex only; builder-deployed dexes are left out), `candleSnapshot` (1d; UTC days), `fundingHistory` (hourly). |
| Binance listings (independence filter) | data.binance.vision's file lists (spot and USD-M monthly klines, USD-M funding file names) and first days from data-api.binance.vision spot klines / the first monthly USD-M zip; round 6's list of new Binance spot listings as used by shortnew (`listings.csv`). Binance closes on one day are read only for the identity check (section 2). |
| BTC, SOL (context) | data-api.binance.vision spot daily klines. |
| T-bills | US Treasury daily bill rates CSV (13-week coupon equivalent, last published value), as shortnew. |
| Blinding check | CoinGecko's public coin list with contract addresses (`/api/v3/coins/list?include_platform=true`). |

Raw downloads live in the scratchpad (`r8shortxv/`, one new folder per source) and are deleted at the end.

## 2. Events

In this order, each rule's removals counted and reported (names and dates only until step 6):

1. **Universe.** OKX: every USDT-margined perpetual swap seen in the all-swap funding files or in today's list.
   A **run** is a stretch of days with funding settlements (gaps over 7 days split runs); a swap's listing is the
   start of its first run, and it counts only if that run starts more than 7 days after the first file day (else
   it was already trading: old). A swap whose name has an earlier run (a relisting) is out. Hyperliquid: every
   asset in the main perp universe, live or delisted; its **launch set** (first daily candle within 7 days of the
   earliest candle of any Hyperliquid asset) is out (already-trading coins, not listings).
2. **Not a coin / name filter.** Stablecoins, fiat, gold and other commodities, stocks, stock indexes, pre-IPO
   company perps (OKX categories 3 and 4 and the same kinds by name for delisted swaps), index perps: out. Any
   ticker that contains the name of an AI model or lab is out: checked by script against a hashed word list, and
   such tickers are only counted, never written to any file.
3. **Blinding (must keep).** Any **pump.fun token** is out, as an event and as a null coin: shortnew's
   `blinding.json` bases, PUMP, and any ticker whose CoinGecko coins of the same symbol include a Solana mint ending
   in "pump", unless a hand check shows the venue's coin is another, named, non-pump.fun coin. Solana-only
   memecoins are decided by hand from CoinGecko's names and addresses: known pump.fun launches and **uncertain cases
   are out**. A ticker with no CoinGecko coin of that symbol is uncertain: out. All decisions are written to
   `blinding.json` before any price of these coins is downloaded; excluded coins are never downloaded. Any listing
   on or after **2026-10-17** is out, and its candles are never downloaded (OKX: list time or first funding day on
   or after that day; Hyperliquid: only the dates of its candles are read).
4. **Token key.** Base ticker, upper case, with Hyperliquid's "k" prefix (1,000 units) and Binance's 1000 /
   10000 / 1000000 / 1M prefixes stripped (price multiplier kept).
5. **First perp trading day P (per venue):** the first UTC day with a daily candle on that venue (OKX candles are
   searched from 6 months before the first funding day, so a pre-market start counts). Day 1 is P (usually a
   part day), day 2 is P + 1; **entry E = the close of day P + 1** (00:00 UTC of P + 2), shortnew's "day-2 close"
   when the perp opens with the listing.
6. **Identity and one event per token.** The same key on OKX and Hyperliquid is the same token if their closes on
   the first day both have one (per token, after multipliers) are within 10%; otherwise they are different tokens.
   If they never trade on the same day: the same token when their first days are within 60 days, else different.
   **One event per token, at its earliest venue** (smallest P; a tie goes to OKX). If the earliest venue has no
   close at E, the token is dropped (not moved to the later venue).
7. **Binance (independence).** For every Binance spot pair (any quote) or USD-M perp with the same key, its first
   Binance day B; the same identity check as step 6, with Binance's USDT spot close (or its perp close) on the first
   day at or after E that both have (a Binance market delisted before E with B < P - 60 is a different, older
   coin). For a same-token match:
   - B < P - 60: **old Binance coin**, not a brand-new token: out of every test (context only);
   - P - 60 <= B <= P + 60: **overlap** (could share trades with shortnew): out of tests 1-2, in test 3;
   - no same-token match, or B > P + 60: **independent**.
8. **Period by P.** Scored: **2023-01-01 to 2026-10-16**. Context: before 2023 (OKX from mid-2022 only; the
   all-swap files start then). A trade is used only if its scheduled exit is on or before 2026-11-30 (the last
   full day of funding files).

The event table (venue, key, P, E, set, reasons) is built from names, dates and closes on identity days only, and
committed before any return is computed.

## 3. The trade (shortnew's rule 1, unchanged)

shortnew's `engine.py` is copied **byte for byte**; its `slippage()` is copied unchanged into `common.py`. Per
venue only two numbers change: the fee (module variable `engine.PERP_FEE`, set before each trade) and, in test 2,
the maintenance margin (`engine.MMR`), the way shortnew's own `context.py` changed MMR.
- Short at the close of E, cover at the close of E + 7, or earlier on a liquidation, or at the perp's last close if
  it is delisted (forced exit). 1x, isolated margin in USDT (OKX) or USDC (Hyperliquid).
- Return on margin = 1 - x_exit + F - costs, x = price / entry price; funding F received or paid at every
  settlement after entry at the last daily close's x (OKX: the settled rate; Hyperliquid: every hourly rate).
- **Wipe-out:** on any day whose open or **intraday high** reaches x_liq = (1 + 1 + F - c_entry) / (1 + MMR), the
  trade loses **100% of its margin**, never more. Tests 1 and 3: MMR = 5% (shortnew's ~1.9x). Test 2: the venue's.
- **Costs a side:** the venue's published taker fee plus shortnew's slippage by the perp's median daily quote
  volume on that venue over the up-to-30 days before (>= $100M 0.02%, $20-100M 0.05%, $5-20M 0.10%, below 0.25%;
  doubled, floor 0.10%, in the perp's first 7 days; forced exits twice the bucket, floor 0.25%). Taxes not
  modelled; idle margin earns nothing.

| Venue | Taker fee (base tier, today) | Maintenance margin for test 2 | Quote volume |
|---|---|---|---|
| OKX | 0.05% (USDT-margined perpetuals, regular users Lv1; https://www.okx.com/fees) | the swap's tier-1 `mmr` (isolated) from position-tiers; swaps no longer listed: the median tier-1 `mmr` of today's OKX USDT swaps first listed 2023-2026 | the candle's quote-currency volume |
| Hyperliquid | 0.045% (perps, tier 0; https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees) | half the initial margin at the asset's max leverage, 1 / (2 x maxLeverage), from `meta` (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/liquidations) | base volume x (high + low + close) / 3 |

## 4. The frozen tests (k = 3), all 1x, 7 days

| # | Test | Set | Wipe-out point |
|---|---|---|---|
| 1 | **Pooled, independent, 7 days** | independent events, OKX + Hyperliquid | MMR 5% (shortnew's) |
| 2 | **Same, venue's own margin** | as 1 | each venue's maintenance margin (section 3) |
| 3 | **Pooled including Binance-listed tokens** | independent + overlap events | MMR 5% |

Test 3 shares coins (often the same days) with shortnew, so it is **not independent evidence**; it is scored under
the same bar but read as context for the question "does this support shortnew". k stays 3.

Context only (never part of a verdict; all reported): by venue, by year, held 30 days, 2x, no funding, double
costs, entry one day later, 10% MMR, OKX swaps whose first funding came 3+ days after P (pre-market starts), and the
"old Binance coin" set (older tokens newly listed on these venues).

## 5. Nulls

1. **Random shorts, same venue, same days, same rule** (shortnew's null). For each venue and calendar month with
   an entry on it, 10 coins are drawn (seed 20261130 + 12 x year + month, + 100,000 for Hyperliquid) from that
   venue's **established perps**: trading on that venue before the month starts, and either listed on that venue
   at least 365 days before the month starts, or (so Hyperliquid's first year has a pool) trading on that venue at
   least 30 days before and a Binance USD-M perp with funding files from at least 12 months before (shortnew's
   "established"). Never: a stablecoin, commodity, stock, index, pump.fun or name-filtered coin, or an event token
   within 365 days of its P. Each trade is matched by the same short (same E and exit, same costs model with the
   coin's own volume, funding and liquidations, the same venue's fee, and in test 2 the coin's own MMR) on each of
   the 10; the null value of a trade is their average (coins with no data in the window are dropped and counted).
2. **T-bills** over the same days (sum of the daily rate / 365).
3. Context: holding BTC, SOL (+ ~5% a year staking), shortnew's rule 1, the memecoin rule (~-5% a trade).

## 6. The bar (fixed now)

k = 3, so **P < 0.05/3 = 0.0167**, one-sided. A test **passes** only if, on the scored events, all of:
1. **at least 30 trades** (fewer: "too few to judge");
2. **mean (return - T-bills over the same days) > 0** with P < 0.0167;
3. **mean (return - null) > 0** with P < 0.0167, **and** the uncentred position (the share of 10,000 random
   paths, one available null coin drawn per trade, whose mean is at least the observed mean) < 0.0167;
4. **portfolio level** (holds overlap): the account that puts 10% of its equity into each short at entry (shortnew's
   sizing; shorts may overlap; idle cash earns 0) must have mean monthly return minus T-bills' > 0 with P < 0.0167
   (moving-block bootstrap over the calendar months Jan 2023 - the last exit month, 3-month blocks), and fewer than
   1.67% of 10,000 null accounts (each trade replaced by one random null coin's trade on the same days) may end at
   least as high (the uncentred position).

Every wipe-out counts as -100% of the margin. **P values** in 2 and 3: block bootstrap over event months (P's
month; resample months with replacement, all trades of a month together), 10,000 draws, seed 20261130, centred at
zero; P = the share of resampled means at or above the observed one (shortnew's `month_boot_p`). Every variant's
numbers are reported, passed or not.

## 7. Reported

Counts at every filter step by venue; every scored and context trade; **every wipe-out** (coin, venue, date, peak);
funding paid (mean, median, worst, share paying); the **average price path from the day-2 close** (entry + 1, 3, 7,
14, 30 days: mean, median, share below); results **by venue and by year**; **dollars on $2,000** at 10% a short
(shortnew's sizing) and all-in (one short at a time); comparison with T-bills, holding BTC, SOL, staked SOL (~5% a
year), shortnew's rule 1 and the memecoin rule (~-5% a trade); a plain statement of whether this supports or
weakens shortnew, and if it supports it, a sketch (proposal only) of a paper test pooling venues.

## 8. Files

`common.py` (paths, costs, HTTP, the name filter), `engine.py` (shortnew's, byte for byte), `fetch.py` (downloads),
`universe.py` (OKX runs, Hyperliquid assets, Binance listing days; names and dates), `blinding.py` (pump.fun
candidates), `events.py` (P, identity, sets: the event table), `prepare.py` (null pools and draws), `study.py`
(tests, nulls, bootstrap, portfolio check), `report.py` (tables), `selftest.py` (the engine on made-up prices).
Results: `events.csv`, `blinding.json`, `null_draws.json`, `results_scored.json`, `results_context.json`,
`trades_*.csv`, `paths.json`, `TABLES.md`, `RESULTS.md`.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-12-01 ~03:40 | OKX's daily all-swap funding files start on **2022-01-17** (not mid-2022): the context period is OKX listings from 2022-01-25 to 2022-12-31. Hyperliquid candles are requested from 2022-11-01, so its "launch set" is every asset with a first candle by 2022-11-08. | Yes: file names and dates only |
| 2026-12-01 ~03:45 | Blinding decisions for Hyperliquid written to `blinding.json`. Five tickers with no CoinGecko coin of that symbol are kept by hand because the project is known and not a pump.fun launch (HPOS and NEIROETH, Ethereum memecoins; IP, Story; FXS, Frax; RNDR, Render's old ticker); GRAM, LAUNCHCOIN and YZY are out as uncertain, JELLY as pump.fun. | Yes: names and addresses only |
| 2026-12-01 ~03:50 | Binance first days use only each coin's USDT, BUSD, BTC and BNB spot pairs and its USD-M perps (TRY, EUR, FDUSD, USDC, TUSD and ETH spot pairs are added after the main pair and are skipped to save requests). Identity is checked by price on USDT, USDC and BUSD markets; BTC/BNB pairs only date a listing, and only when no USD-priced market of that ticker proved to be another coin. | Yes: names only |
| 2026-12-01 ~04:30 | Identity against Binance: an old Binance USD-priced market (first day before P - 60) with no close on the comparison day counts as another, older coin (Binance's data API also serves pairs delisted long ago, so "still listed" cannot be read from it). Within P +- 60 days a missing close still counts as the same token (conservative for independence). | Yes: decided before the event table was built |
| 2026-12-01 ~04:30 | The name filter checks each word separately, so a ticker followed by "-USDT-SWAP" is not caught by a match across the hyphen (one OKX swap, OP, was wrongly withheld). The scratch folder is passed in the R8XV_SCRATCH variable, so no local path is written in the scripts. | Yes |
| 2026-12-01 ~04:45 | Mechanics found before scoring: 16 delisted OKX swaps have no candle files at OKX (dropped as "no candles"); 6 drawn OKX null coins have no data (left out of the null, counted); 134 of 1.47 million OKX funding rows read "None" (dropped). **Hyperliquid's funding history starts in mid-May 2023** (sparse at first): 39 Hyperliquid trades (4 in test 1) have no funding data in their window and are counted with zero funding, as shortnew did for ICP. OKX's API days and its 1-minute files agree exactly (113 days compared). The median tier-1 maintenance margin of today's OKX swaps listed 2023-2026 is 1.25% (used for delisted OKX swaps in test 2). Null windows were shortened to the month -30 / +32 days (one OKX request each). | Yes: counts and dates only, no return computed |
| 2026-12-01 ~04:58 | **Scored run, once.** Then the context (2022) run, which showed a bug: T-bill months with no rate yet (the first days of Jan 2022) made the account's monthly T-bill series NaN. Fixed (a missing rate counts as 0); the scored run was regenerated with the fixed code and its output is byte-identical (all its months have rates). No setting changed after scoring. | No for the context years (seen); the scored numbers did not change |
| 2026-12-01 ~05:10 | Found after scoring by a file scan: one name-filtered OKX swap was in the random-coin pool (its universe row is withheld, so the status lookup missed it) and was drawn in 3 months. It is dropped from those draws after drawing (every other draw keeps its seed); everything was rerun. Only the null moved (test 1: random-coin mean -1.52% -> -1.46%, P vs random 0.696 -> 0.699; test 3: +0.39% -> +0.44%, 0.746 -> 0.752); no verdict changed. | No: after scoring |
| 2026-12-01 ~03:50 | Cross-venue identity: when Hyperliquid listed a ticker after the end of the OKX candle window (P + 65 days), OKX closes are fetched for Hyperliquid's first days (live swaps) so the two can be compared, rather than calling them different tokens by the 60-day rule. | Yes |
