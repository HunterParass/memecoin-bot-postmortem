# Crypto "holder yield": results (Dec 1, 2026)

## The answer

1. **No. None of the 5 rules passed.** Each month I bought the Binance tokens whose protocols paid holders the most
   (buybacks, burns, fee sharing) for their size. On the 2 test years (Dec 2024 - Nov 2026), $2,000 in the top 5
   payers became **$344**. The top 10: **$314**. Holding BTC: **$1,233**. The bar was P < 0.01; the best P against
   BTC was 0.80.
2. **The whole group crashed.** An equal mix of all ~64 eligible tokens (DeFi tokens and some chains) became
   **$281** (-86%). Payers fell a little less than non-payers, about 2% a month, but that edge was too small to
   pass and nowhere near beating BTC. In the earlier years (Nov 2021 - Nov 2024) the payers did *worse* than the
   mix ($510 against $1,085; BTC $3,136).
3. **The closest miss: "least dilution".** Buying the 5 tokens whose supply grew least (after buybacks) made
   **$643**. It beat the mix (P 0.02) and 97% of random picks, but the bar was 0.01, it still lost 68%, and it lost
   to BTC.
4. **Real holder yield is rare and small.** Only 47 of 106 eligible tokens paid anything. The typical payer paid
   **0.7% a year** of its value. The biggest: THE ~15%, GMX ~12%, CVX ~10%, JUP ~5.5%, CRV ~3%, PENDLE ~3%, TRX
   ~1.5%. A 10% yield does not help when the price falls 70%.
5. **Gaps:** the largest payer, Hyperliquid (HYPE, ~$690M paid in the last year), and ETH could not be tested: no
   keyless history of their supply. DefiLlama's supply model also had to be checked (it had PancakeSwap's value
   6x too small).

**What it means for the owner.** Tokens that pay holders did not escape the altcoin crash, and no way of picking
them beat simply holding BTC. Nothing here to use with money.

**Next action for you: none.**

---

## How it was done

- **Question.** Each month (on the 1st, at the previous day's Binance close), rank the eligible tokens by what
  their protocols paid holders over the last 90 days (DefiLlama's "holders revenue", annualised) divided by market
  value; hold the top ones in equal amounts for a month; compare after costs with holding BTC, an equal mix of all
  eligible tokens, and 1,000 random portfolios of the same size and turnover.
- **Data (public, keyless).** DefiLlama's fee and holders-revenue series (`api.llama.fi/overview/fees`,
  `api.llama.fi/summary/fees/<slug>`: both answered, no key), its protocol -> CoinGecko table (`api.llama.fi/config`),
  its emissions files for supply (`defillama-datasets.llama.fi/emissions/<slug>`), Binance daily prices
  (`data-api.binance.vision`, which also serves delisted pairs). DefiLlama has **no keyless market-cap history**
  (`coins.llama.fi/mcaps` 404, `fe-cache.llama.fi/cgchart` 503) and CoinGecko's free API refuses anything older
  than 365 days (HTTP 401), so **market value = Binance close x DefiLlama's modelled unlocked supply**.
  GeckoTerminal was not used.
- **Universe.** 1,080 DefiLlama fee entities have a CoinGecko id; 234 ids map by ticker to a Binance USDT pair;
  out: 5 memecoins (CoinGecko meme categories: ALT, APE, BONK, DOGE, WIF), PUMP, 2 pegged tokens. 131 had a supply
  file; a price-level check (Binance against DefiLlama at 3 dates) dropped 6 (e.g. Litentry's LIT sitting where
  Lighter's would be); the supply check (Amendment A1) dropped 10 more (CAKE, STG, ENS, IMX...). **115 tokens**,
  of which 106 were ever eligible in the test years. Delisted pairs stay in (8 of the 115, e.g. BAL, PERP, RDNT,
  FTM; a held token that stops trading is sold at its last close). Survivorship gap: protocols DefiLlama no longer
  lists, and tokens without a supply file, cannot be tested. Eligible in a month: 90+ days on Binance, median volume
  >= $1M a day, 92+ days of DefiLlama data, a supply value. Pool size 44-76 in the test years (19-31 paying).
- **Signals** use only data known at the trade: holders revenue for the 90 days ending 2 days before (reporting
  lag), supply on the day before. Supply growth = 365-day growth of the modelled supply; net supply growth = that
  minus the 365-day yield.
- **The 5 tests (k = 5, all fixed before any price):** T1 top 5 by 90-day yield over market value; T2 top 10;
  T3 top 5 by yield over fully diluted value; T4 the 5 with the lowest net supply growth; T5 top 5 by a combined
  rank (high yield, low supply growth).
- **Costs:** 0.1% fee a side plus slippage by volume (0.05% to 0.5%; 1% for forced sales of delisted tokens).
- **Bar (fixed in advance):** beat BTC and the mix on return and on Sharpe, each with block-bootstrap P < 0.01
  (weekly marks, 4-week blocks, 10,000 resamples), and beat random picks (fewer than 1% of the 1,000 random
  portfolios as good, and P < 0.01). Monthly holds do not overlap, so the tests run on the portfolio's own series.
- **Time split:** fitting years Nov 2021 - Nov 2024 (start set by a pool-size rule; **nothing was tuned on them**,
  every setting was fixed in the plan); scored once on Dec 2024 - Nov 2026 (24 months). Holders-revenue history is
  short (half of the paying tokens first paid in 2025-26), hence only 2 test years.

## Results: the test years (Dec 2024 - Nov 2026, run once)

| Rule | $2,000 became | a year | Sharpe | worst fall | turnover a month | P vs BTC (return / Sharpe) | P vs mix (return / Sharpe) | random portfolios as good or better | P vs random | passes? |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 top 5 by yield / market value | $344 | -58.6% | -0.54 | -89% | 70% | 0.93 / 0.58 | 0.32 / 0.047 | 28.0% | 0.31 | no |
| T2 top 10 by yield / market value | $314 | -60.4% | -0.70 | -90% | 49% | 0.96 / 0.70 | 0.39 / 0.11 | 40.2% | 0.44 | no |
| T3 top 5 by yield / fully diluted value | $417 | -54.3% | -0.45 | -87% | 70% | 0.89 / 0.52 | 0.21 / 0.034 | 15.4% | 0.20 | no |
| T4 5 lowest net supply growth | $643 | -43.3% | -0.32 | -84% | 66% | 0.80 / 0.44 | 0.021 / 0.0066 | 2.7% | 0.015 | no |
| T5 top 5 by combined score | $509 | -49.5% | -0.52 | -86% | 54% | 0.90 / 0.58 | 0.058 / 0.060 | 7.2% | 0.049 | no |
| Equal mix of the pool | $281 | -62.5% | -1.01 | -89% | 33% | | | | | |
| Holding BTC | $1,233 | -21.5% | -0.40 | -53% | | | | | | |
| Holding SOL | $609 | -44.8% | -0.48 | -76% | | | | | | |

"Turnover" counts buys plus sells as a share of the money (70% = about a third of the portfolio swapped each
month). Costs took about 4-6% a year. The median random 5-token portfolio ended at $273.

**Robustness (context):** trading one day later changed little (T1 $339, T4 $724); double costs: T1 $307, T4
$581. Even the generous version that adds each token's trailing yield as cash on top of the price (as if every
dollar of holders revenue were paid to you) ends at T1 $418, T4 $711. Other windows and sizes (context): T1 with
a 30-day window $413, 365-day $312; T3/T4/T5 with 10 tokens $352 / $730 / $530.

**The fitting years (Nov 2021 - Nov 2024, reported only):** T1 $510, T2 $764, T3 $555, T4 $1,549, T5 $808; the mix
$1,085; BTC $3,136; SOL $2,340. All five lost to BTC and four of five lost to the mix. Over both periods together
(Nov 2021 - Nov 2026), $2,000 in T1 became **$88**; T4 $498; the mix $152; BTC $1,933.

Calendar years (test period, after costs): 2025: T1 -75%, T4 -62%, the mix -73%, BTC -6%, SOL -34%. 2026 to Nov 30:
T1 -29%, T4 -7%, the mix -39%, BTC -32%, SOL -42%. Full tables: `TABLES.md`.

## Which tokens really paid holders (test years)

90-day holders revenue x 365/90, over market value, in the months each token was eligible:

| Token | months eligible | months paying | typical yield when paying | highest |
|---|---|---|---|---|
| THE (Thena) | 15 | 15 | 15.5% | 27.2% |
| GMX | 11 | 11 | 11.5% | 21.9% |
| CVX (Convex) | 14 | 14 | 10.1% | 17.6% |
| JUP (Jupiter) | 24 | 21 | 5.5% | 11.3% |
| USUAL | 12 | 11 | 4.8% | 50.2% |
| RAY (Raydium) | 20 | 15 | 4.2% | 8.3% |
| DYDX | 20 | 20 | 3.6% | 8.6% |
| CRV (Curve) | 24 | 24 | 3.2% | 6.8% |
| PENDLE | 24 | 24 | 2.9% | 7.3% |
| TRX (Tron burns) | 24 | 24 | 1.5% | 2.8% |
| AAVE (buybacks from 2025) | 24 | 15 | 1.3% | 2.9% |
| UNI (fee switch from Dec 2025) | 24 | 11 | 1.3% | 1.9% |
| SOL, AVAX, NEAR, BNB (chain burns) | 24 | 17-24 | 0.0-0.1% | 0.0-1.0% |

41% of eligible token-months paid anything; the median payer paid 0.7% a year; 21 tokens ever reached 2%.
Every token's row is in `TABLES.md`; every month's numbers in `signals_scored.csv`.

## The factor's spread over time (context, not part of the bar)

Each month: the top 5 by yield against the eligible tokens that paid nothing (gross of costs).

- **Test years:** the payers did better by **+2.3% a month** on average, in 58% of months (bootstrap P 0.03); the
  rank correlation between yield and next month's return averaged +0.08 and was positive in 79% of months. Both
  groups fell hard: the payers' head start was not enough to make money (T1 vs the mix: P 0.32 after costs).
- **Fitting years:** no tilt at all: -0.5% a month (P 0.64), rank correlation +0.00.
- So a small "payers fall less" tilt appeared in 2025-26 only. It was not a planned test, it did not exist in
  2021-24, and it never turned into a rule that made money.

## Against the simple alternatives (test years, $2,000)

| Choice | $2,000 became |
|---|---|
| Holding BTC | $1,233 |
| Staking SOL (holding SOL plus ~5% a year in SOL) | about $670 |
| Holding SOL | $609 |
| Least-dilution rule (T4, best of the five) | $643 |
| Top 5 payers (T1) | $344 |
| Equal mix of the pool | $281 |
| The owner's memecoin rule (quoted, not reopened) | ~-5% a trade |

## What it would take in practice ($700 - $2,000)

- A Binance spot account, DefiLlama's free pages each month (holders revenue and supply), and 5-10 trades a month
  ($140-$400 a token). Costs about 5% a year at these sizes.
- On an exchange you only get buybacks and burns (through the price). Fee sharing (GMX, CRV/CVX, THE) is paid only
  to holders who stake or lock on-chain, with a wallet: the generous column above shows even that would not have
  saved the rule.
- Not worth doing: every version lost 43-60% a year in the test years.

## Honesty: what was tried and seen, when (UTC, Dec 1, 2026)

- 02:10-02:57: probes of which endpoints answer; DefiLlama lists, series and supply files, CoinGecko ids and
  categories, Binance file dates. No price. **PLAN.md committed at 02:57 (0d94016)** with the 5 tests, costs,
  nulls, split and bar.
- 02:17: the machine restarted; only small probes existed then; nothing lost.
- 02:58-03:05: Binance prices and the price-level check downloaded; first run of the fitting years.
- ~03:05: looking at the largest fitted yields, CAKE showed 50-265% a year: DefiLlama's supply model put its value
  at $19-100M. **Amendments A1 (a supply check against CoinGecko's circulating supply today, within 2x) and A2
  (redenominated pairs only after the last 20x jump) were logged and committed at 03:09 (5a41f98)**, marked as
  decided after the fitting results. The first fitting run is kept (`results_fit_run1_before_A1.json`); its
  results were close to the final fitting run (T1 $498 vs $510, T4 $1,583 vs $1,549, the mix $1,071 vs $1,085).
- 03:32: frozen.json committed (f60e666). Then the test years were computed once.
- Variants: 5 scored tests; 5 context variants; 3 robustness checks; the spread. Nothing was retried.
- Blinding: no memecoin, no pump.fun token (PUMP and pump-made tokens were excluded before any download), nothing
  first traded on or after 2026-10-17 (none of the mapped pairs was), nothing about the owner's bot. The
  supply-check call returned today's market data for 125 DeFi and chain tokens; only the supply fields were kept.
  No exposure to log.

## Limits

- **Market value is modelled.** DefiLlama's emissions files are schedules, checked here against CoinGecko only
  for today (10 of 125 were off by more than 2x and dropped). Past values could still be off.
- **Missing payers.** Tokens without a supply file were not eligible: HYPE (the largest payer), ETH, WLFI, RENDER,
  SSV. Lighter's LIT did not pass the price check (the Binance pair with that ticker is Litentry). Renamed tokens
  keep only their new ticker's history (MKR before SKY, MATIC before POL, FTM before S, RNDR before RENDER).
- **DefiLlama's history is backfilled.** Adapters written later fill in the past, and which protocols have one is
  today's choice. That favours the payers against BTC, not against the mix or random picks from the same pool.
- **Price returns only**; fee sharing to stakers is shown only in the generous column.
- **Two test years, one market:** altcoins fell 86% as a group. A different market could look different; the
  2021-24 years (a crash and a recovery) showed no payer edge either.
- Binance only; ticker mapping by symbol (checked at 3 dates).

## Sources

- DefiLlama fees/revenue: https://api.llama.fi/overview/fees?dataType=dailyHoldersRevenue ,
  https://api.llama.fi/summary/fees/hyperliquid?dataType=dailyHoldersRevenue (one per entity), https://api.llama.fi/config
- DefiLlama emissions: https://defillama-datasets.llama.fi/emissionsProtocolsList ,
  https://defillama-datasets.llama.fi/emissions/jupiter (one per token)
- DefiLlama prices (check only): https://coins.llama.fi/batchHistorical
- CoinGecko: https://api.coingecko.com/api/v3/coins/list?include_platform=true ,
  https://api.coingecko.com/api/v3/coins/<id> (categories with market data off; supply fields for A1)
- Binance: https://data-api.binance.vision/api/v3/klines , https://data-api.binance.vision/api/v3/exchangeInfo ,
  https://data.binance.vision/ (S3 listing of monthly files)
- Payout yield in stocks: Boudoukh, Michaely, Richardson & Roberts (2007), "On the Importance of Measuring Payout
  Yield", Journal of Finance 62(2); Pontiff & Woodgate (2008), "Share Issuance and Cross-Sectional Returns",
  Journal of Finance 63(2).

## Files and rerun

| File | What |
|---|---|
| `PLAN.md` | the plan and Amendments |
| `common.py`, `universe.py` | HTTP and paths; exclusion and memecoin rules |
| `fetch_meta.py`, `map.py`, `coverage.py` | DefiLlama/CoinGecko/Binance downloads without prices; entity -> token -> pair; `tokens.json`, `coverage.txt` |
| `fetch_prices.py`, `prepare.py` | Binance klines, the price-level check, the panel; `checks.json` |
| `engine.py`, `study.py`, `freeze.py`, `report.py` | portfolios, nulls, bootstrap; `results_*.json`, `picks_*.csv`, `signals_*.csv`, `frozen.json`, `TABLES.md` |
| `selftest.py`, `selftest.json` | the bar on made-up prices with no signal: 0-1% false alarms at P < 0.01 |
| `inspect_overview.py` | the list of the biggest payers (no prices) |

```
cd research/quant/round8/tokenyield; PY="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
for c in overview config cglist binance emissions; do $PY fetch_meta.py $c; done
$PY map.py entities; $PY map.py symbols
for c in summaries months categories; do $PY fetch_meta.py $c; done
$PY coverage.py; $PY fetch_prices.py klines; $PY fetch_prices.py check
$PY prepare.py; $PY fetch_meta.py supplynow; $PY prepare.py      # the second run applies A1
$PY study.py --period fit --nrand 200; $PY freeze.py; $PY study.py --period scored; $PY report.py
$PY selftest.py 200
```
Raw downloads went to the scratch folder `r8tokenyield/` (set `TOKENYIELD_SCRATCH` to move it) and were deleted.
