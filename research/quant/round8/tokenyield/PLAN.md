# Crypto "holder yield": the plan, fixed before any price was downloaded (Dec 1, 2026)

**Question.** Each month, among tokens on Binance spot that have DefiLlama fee/revenue data, do the tokens whose
protocols paid the most to token holders (buybacks, burns, fee sharing), relative to their market value, or whose
supply grows least, beat (a) holding BTC, (b) an equal-weight basket of all eligible tokens and (c) random picks,
after costs, on years not used to set anything?

**What had been read when this was written** (Dec 1, 2026, ~02:10-03:00 UTC). DefiLlama's fee overviews (names,
categories, totals), its config (protocol -> CoinGecko id), its per-protocol daily fee and holders-revenue series,
its emissions files (modelled supply; the dollar field `unlockUsdChart` never opened), CoinGecko's coin list and
each mapped coin's categories (requested with market data off), and Binance's symbol lists and monthly file names
(dates). From these, the counts in section 3, and a list of the biggest holders-revenue payers of the last year
(dollar amounts paid, not prices). **No price, market value, volume or return of any token was
downloaded or read.** The fee and holders-revenue amounts are fundamentals, not outcomes. Anything changed later
goes in the Amendments table at the end, with the time and whether it was decided before any of its data was read.

Proposal only: no account, login, key, wallet, payment or trade. Public keyless endpoints only, about one request a
second, User-Agent "research-script". Nothing about pump.fun or the owner's bot is opened. GeckoTerminal is not used.

## 1. Why this might work, and what is known

In stocks, "shareholder yield" (dividends plus net buybacks, over market value) is a documented value factor
(Boudoukh, Michaely, Richardson & Roberts, "On the Importance of Measuring Payout Yield", Journal of Finance 62(2),
2007: payout yield predicts returns better than dividend yield; net issuance predicts low returns: Pontiff & Woodgate,
"Share Issuance and Cross-Sectional Returns", JF 63(2), 2008). In crypto, a growing number of protocols send revenue
to token holders (Hyperliquid's and Jupiter's buybacks, Raydium's, Aave's from 2025, Curve's veCRV fees, GMX's
staker fees, chain fee burns such as Ethereum's and Tron's), while most tokens pay nothing and keep issuing supply.
The closest earlier rounds here: round6/altmom (an equal mix of liquid coins lost 55% a year in 2023-26) and
round7/unlocks (coins with heavy vesting ahead lag). I know of no peer-reviewed test of a crypto payout-yield factor.

## 2. Sources (public, keyless; which answered on Dec 1, 2026)

| What | Endpoint | Answered? |
|---|---|---|
| Fee/revenue lists | `api.llama.fi/overview/fees?dataType=dailyFees` / `dailyRevenue` / `dailyHoldersRevenue` | yes (200) |
| Per-entity daily series | `api.llama.fi/summary/fees/<slug>?dataType=dailyHoldersRevenue` and `dailyFees` (parent slugs aggregate their products) | yes (200) |
| Protocol -> CoinGecko id | `api.llama.fi/config` (protocols, parent protocols, chains) | yes (200) |
| Modelled supply (unlocked tokens per day, max supply) | `defillama-datasets.llama.fi/emissionsProtocolsList`, `.../emissions/<slug>` (375 files) | yes (200) |
| Price-level check (3 dates per token) | `coins.llama.fi/batchHistorical` | yes (200 on a probe) |
| Market caps | DefiLlama: no keyless history (`coins.llama.fi/mcaps` GET 404; the site's `fe-cache.llama.fi/cgchart` 503; `api.llama.fi/protocol/<slug>` has today's `mcap` only). CoinGecko's public API refuses history older than 365 days (HTTP 401, error 10012) | no |
| CoinGecko id -> ticker, contract addresses; categories | `api.coingecko.com/api/v3/coins/list?include_platform=true`; `coins/<id>` with market data off | yes |
| Prices and volumes | Binance spot daily klines, `data-api.binance.vision/api/v3/klines` (serves delisted pairs); `data.binance.vision` monthly zips for pairs the API no longer knows | yes |

**Market value therefore = Binance daily close x DefiLlama's modelled unlocked supply** (the sum of the emissions
file's sections, burned sections left out: the same stand-in for circulating supply round7/unlocks used). Fully
diluted value = Binance close x the file's `supplyMetrics.maxSupply` (or `metadata.total` if missing; never below the
unlocked supply). Tokens without an emissions file have no market value history and are not eligible. This leaves
out the chains (ETH, BNB, SOL, TRX...), whose supply DefiLlama does not model: a limit, reported.

## 3. Universe and mapping (fixed before any return)

1. **Entities.** Every DefiLlama fee entry is assigned to the token it pays: its parent protocol's CoinGecko id if
   the parent has one, else its own; chains by DefiLlama's chain -> CoinGecko table. Holders revenue and fees of all
   entities with the same CoinGecko id are added up (e.g. Hyperliquid's perps and its L1).
2. **Ticker.** CoinGecko id -> CoinGecko symbol -> Binance pair `<SYMBOL>USDT` (trading or delisted).
3. **Price-level check (before any return).** Binance's close is compared with DefiLlama's CoinGecko-based price
   for that id at 3 dates (25%, 50%, 75% through the pair's history from 2020). Same coin if at least 2 of 3 agree
   within 10%; otherwise dropped (this catches reused tickers, e.g. Metronome's MET vs Meteora's MET). If two ids
   pass for one pair, the one with the smaller median gap is kept.
4. **Out:** stablecoins, fiat, pegged, wrapped/staked, leveraged and tokenized-stock bases (round6/altmom's lists);
   **memecoins by a fixed rule:** pump.fun's own token (PUMP), any token whose CoinGecko Solana address ends in
   "pump" (created on pump.fun), and any token in a CoinGecko category whose name contains "meme"; and
   **anything first traded on Binance on or after 2026-10-17** (blinding). Renamed tokens keep only their current
   ticker's history (MKR before SKY, MATIC before POL, FTM before S, RNDR before RENDER are not spliced in): a limit.
5. **Redenominations:** a close-to-close change beyond 20x either way splits a pair's history like a gap (round6).
   A gap of more than 7 days without candles also splits it; after a split the pair needs 90 new days.
6. **Eligible at rebalance T** (the pool; the same for all five tests and the nulls):
   - the pair has a close on day T-1 and at least 90 days of candles since its first (or since its last split);
   - median daily quote volume over the 30 days before T is at least **$1M** (missing days count as 0);
   - DefiLlama fee data for the token starts at least 92 days before T and has a value within the 30 days before T;
   - the emissions supply is positive on day T-91 and on day T-1.

Counts from the names, dates and DefiLlama files alone (before the volume rule and the price-level check, which
will cut these; full list in `coverage.txt`, per token in `tokens.json`):

- 1,080 DefiLlama fee entities have a CoinGecko id; 243 of them (234 ids) map by ticker to one of 229 Binance USDT
  pairs. Out: 5 memecoins by the CoinGecko-category rule (ALT, APE, BONK, DOGE, WIF), PUMP, and 2 pegged tokens
  (FRAX, XAUT). No mapped pair was first traded on or after 2026-10-17. **Kept: 226** (193 still trading, 33
  delisted); 216 with fee data, 89 with holders revenue > 0 at some point, 131 with a supply file, **63 with both**.
- Paying tokens left out for want of a supply file include HYPE (Hyperliquid: $692M of holders revenue in Dec 2025 -
  Nov 2026, the largest payer of all), ETH ($47M of burns), WLFI ($8.7M), RENDER, SSV, TREE, MET (one of two MET
  ids). Chains that have a supply file stay in (SOL, TRX, BNB, AVAX, NEAR, SUI, APT...).
- Upper bound on the pool (supply file, fee data >= 90 days, pair trading), and how many of those had ever paid:
  Jun 2021 16 (5); Dec 2021 20 (7); Dec 2022 34 (12); Dec 2023 50 (21); Dec 2024 70 (27); Dec 2025 105 (42);
  Sep 2026 112 (54). Most holders-revenue history is recent: half of the 63 paying tokens first paid in 2025-26.
- If several emissions files carry the same CoinGecko id, the one with the earliest data is used.

## 4. Definitions (everything known at the rebalance)

- **Rebalance** monthly at T = 00:00 UTC on the 1st, at the close of the previous day's Binance daily candle.
- **Reporting lag:** holders revenue is summed over the UTC days T-92 ... T-3 (90 days; the last one ended 48
  hours before the trade). DefiLlama publishes a day within about a day; the extra day is margin.
- **Holder yield (90-day)** = that sum x 365/90 / market value at T-1. **Over FDV**: the same over fully diluted
  value. **365-day** versions sum T-367 ... T-3 (or the covered days if fewer, at least 90, annualised).
- **Supply growth** g = unlocked supply on T-1 / unlocked supply on T-366 - 1 (if the file starts later: the
  growth since its first positive day, at least 90 days back, annualised).
- **Net supply growth** = g - 365-day holder yield (holders revenue treated as if all of it bought back tokens).
- Holders revenue is DefiLlama's `dailyHoldersRevenue` (buybacks, burns and fees paid to stakers or lockers);
  an entity with fee data but no holders-revenue series counts as paying 0.
- **Weights:** equal weight among held tokens, fully rebalanced each month. A token whose pair stops trading during
  the month is sold at its last close (with the < $1M slippage bucket) and the money sits in cash (USDT, 0%).
- **Returns are price returns only** (dividends paid to stakers or lockers are not added; buybacks show up in the
  price). Context only: a "generous" total return that adds each held token's trailing holder yield as cash.

## 5. The five tests (k = 5; all fixed now; nothing is chosen on the fitting years)

| # | Rule: each month hold, equal weight, | Ranked by |
|---|---|---|
| T1 | the top 5 | 90-day holder yield over market value (only tokens with yield > 0) |
| T2 | the top 10 | 90-day holder yield over market value (only yield > 0) |
| T3 | the top 5 | 90-day holder yield over fully diluted value (only yield > 0) |
| T4 | the 5 with the lowest | net supply growth (supply growth minus 365-day holder yield) |
| T5 | the top 5 | combined score: the average of the percentile rank of 90-day holder yield (high is good) and of supply growth (low is good) |

If fewer than N tokens have a positive yield (T1-T3), the rule holds those it has (cash if none). If the pool has
fewer than 2N tokens, every rule holds at most half the pool (at least 1). Months where either happens are counted.
**Context only (reported, never part of the bar):** the 30-day and 365-day yield windows for T1; top 10 for T3-T5;
the long-short factor spread; trading one day later; double costs; the generous total return.

## 6. Costs (per side, fixed now)

- Fee **0.10%** (Binance spot taker, no BNB discount).
- Slippage by the token's median daily USDT volume over the previous 30 days: >= $100M 0.05%; $20-100M 0.10%;
  $5-20M 0.25%; $1-5M 0.50%; under $1M (forced sales only) 1.0%.
- Monthly cost = sum over tokens of |target weight - drifted weight| x (fee + slippage). Holding BTC pays one buy and
  one sale. Taxes not modelled.

## 7. Nulls

1. **Holding BTC** (BTCUSDT, bought at the start, sold at the end). Holding SOL is reported for comparison.
2. **The equal-weight basket** of the whole pool, rebalanced monthly, same costs.
3. **Random picks, same size and turnover:** 1,000 simulated portfolios. Each month a simulated portfolio holds the
   same number of tokens as the rule, drops tokens that left the pool, swaps out as many more at random as the rule
   swapped that month, and fills from the same pool at random; same costs; cash when the rule is in cash.

## 8. Time split

- **Fitting years (reported only; nothing is tuned on them):** from the first month in which the pool holds at least
  10 tokens, at least 5 of them with a positive 90-day holder yield (decided from volumes and DefiLlama data, not
  returns), to the month starting Nov 1, 2024.
- **Scored once:** the 24 months starting Dec 1, 2024 to Nov 1, 2026 (last day Nov 30, 2026; the last candle used
  is Nov 30's). Holders-revenue history is short for most tokens (section 3), which is why the scored window is 2
  years.

## 9. The bar (fixed now)

k = 5, so each P must be below **0.05/5 = 0.01** (one-sided). A test **passes** only if, on the scored months:
1. its mean weekly log return beats **holding BTC**'s, P < 0.01, and its Sharpe ratio beats BTC's, P < 0.01;
2. the same two against the **equal-weight basket**;
3. it beats **random picks**: fewer than 1% of the 1,000 random portfolios end with as much money (the uncentred
   position) AND the bootstrap of its weekly gap to the random portfolios' average gives P < 0.01.

P values: the portfolio's daily values are marked every 7 days from Dec 1, 2024 (104 weeks; the last 2 days are in
the dollar figures but not the bootstrap). Circular block bootstrap of the weekly differences (blocks of 4 weeks,
10,000 resamples, seed 20261201), centred on zero: P = the share of resampled means at or above the observed one.
For Sharpe, the same resampled weeks for both series; P = the share of resampled Sharpe gaps, centred, at or above
the observed gap. A self-test on made-up prices with no signal (`selftest.py`) checks the bar's false-alarm rate.

## 10. Reported

Which tokens had real holder yield and how much (median and highest annualised yield; months in each rule); the
factor's spread over time (each month: the top 5 by yield minus the pool's zero-yield tokens, and the rank
correlation between yield and next month's return); for every test and the nulls, on both periods: yearly return
after costs, Sharpe, worst drawdown (daily), monthly turnover and yearly cost drag, tokens held, pool size, P values,
the uncentred random position, dollars on $2,000; calendar-year returns; the context variants. Comparison with
holding BTC and SOL, staking SOL (~5% a year) and the owner's memecoin rule (~-5% a trade; quoted, not reopened).
If a test passes: a sketch of a forward paper test (proposal only).

## 11. Files

`common.py` (HTTP, paths), `universe.py` (exclusion rules), `fetch_meta.py` (names, DefiLlama series, emissions,
categories, Binance file dates), `map.py` (entities -> ids -> pairs), `coverage.py` (`tokens.json`, `coverage.txt`),
`fetch_prices.py` (klines, price-level check), `prepare.py` (panel, checks, pool, signals), `selftest.py`,
`study.py` (rules, nulls, bootstrap; `--period fit` then `--period scored`), `report.py` (tables).
Raw downloads stay in the scratch folder (`r8tokenyield/`, one folder per source) and are deleted at the end.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-12-01 ~02:17 | The machine restarted while only small structure probes had been downloaded (nothing lost; no download was running). All downloads in this plan started after the restart. | n/a |
| 2026-12-01 ~02:58 | Prices are downloaded only for the 131 tokens with a supply file (the others can never be eligible); same result, fewer requests. | Yes |
| 2026-12-01 ~03:07 | **A1, supply-model check.** DefiLlama's modelled unlocked supply on Nov 30, 2026 must be within 2x (either way) of CoinGecko's circulating supply today (`coins/<id>` with market data on; only the three supply fields are kept); a token off by more than that is dropped from every month; a token CoinGecko gives no supply for is kept. Why: after the first fitting-months run I looked at the largest yields and found CAKE at 50-265% a year, because its emissions file models a market value of $19-100M (the real one was hundreds of millions). | **No**: decided after the first fitting-months results (all 5 tests and the basket lost; BTC gained) and the CAKE yields were seen; before any scored-month number was computed. The first fitting run's ends (on $1): T1 0.25, T2 0.34, T3 0.28, T4 0.79, T5 0.32, basket 0.54, BTC 1.57. The fitting months are rerun with A1 and A2 and both runs are reported. |
| 2026-12-01 ~03:07 | **A2, redenominations.** A pair whose close jumps more than 20x in a day (QUICK, SUN) is eligible only after its last such jump (round7/unlocks' rule): before it, Binance's price and the supply file may be in different units. Section 3.5 had treated the jump like a gap, which would have let the earlier part back in after 90 days. | Same as A1 |
