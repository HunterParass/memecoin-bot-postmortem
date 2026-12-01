# Machine-learning "quant" forecasts for BTC and the top 20 Binance perps: results (Dec 1, 2026)

## The answer

1. **No.** None of the 5 frozen tests beat just holding BTC on the 28 months it was scored on (Aug 2024 to Nov 2026).
   $2,000 held in BTC became **$1,845**. The best model rule (BTC in-or-out, linear model) became **$912** at the
   bar's doubled costs and $1,255 at normal costs.
2. **For BTC's direction, the models were coin flips.** Saying "up or down tomorrow" for BTC was right 48% of the
   time (LightGBM) and 50% (linear) on the scored months. In and out of BTC 136-141 times a year, fees alone cost
   about 14% a year.
3. **The ranking model did see something, but it could not be traded.** Ranking the 20 coins for tomorrow was a
   little better than chance every year (rank correlation about 0.10 a day, 0.09-0.12 by year). Before fees the
   long/short version made +24% a year. Daily reshuffling cost about 48% a year in fees (96% at doubled costs) plus
   25% a year in funding, so $2,000 became $1,081 (normal costs) or $350 (doubled).
4. **A plain 30-day momentum rule beat every model on the scored months** (its long/short made +42% a year at
   normal costs; the model's -23%). The 4-hour version was the worst: its fees ate the whole account (it traded
   about 1,600 times the account a year).
5. **Safe money won:** T-bills +4.1% a year ($2,198), the S&P 500 fund SPY +14% a year ($2,731). Holding SOL went
   to $845 (staked, about $947). The memecoin rule loses about 5% a trade.

**What it means for the owner.** Feeding 54 price, volume and positioning numbers into a machine-learning model
does not create an edge you can trade with $700-$2,000 after fees. The only real signal (which coins beat which
tomorrow) is far too small for its trading costs. This is the same story as the ~90 earlier tests, now with "AI".

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed (472f12f, Dec 1 ~14:20 UTC) before any price, volume, funding, open-interest
  or ratio value was downloaded. Later changes are in its Amendments table with the time and whether their data
  had been read; none was made after reading a return of the scored months.
- **Data.** Binance's public archive (data.binance.vision): 4-hour candles, funding settlements and the 5-minute
  "metrics" files (open interest, top-trader and all-account long/short ratios, taker long/short ratio) for every
  coin that was ever a member, Jan 2020 to Nov 30, 2026 (38,883 metrics files, 2,779 candle files, 1,913 funding
  files). Delisted coins stay in. BTC, ETH and SOL spot closes from Binance's public spot market-data host.
- **Universe.** Each month, the 20 USDT perpetuals with the highest median daily dollar volume in the previous month
  (BTC always in): 150 different coins over 80 months. Stablecoins, gold/oil/index contracts, tokenized stocks,
  pump.fun tokens and anything listed from Oct 2026 were removed by name before any price was read.
- **Features (54).** Past returns (4 hours to 30 days), volatility, ranges, volume ratios, taker buy share, funding
  (last, 1 day, 7 days), open-interest changes, long/short ratios and their changes, the taker ratio, BTC's own
  numbers, market breadth, cross-sectional ranks, day of week and hour. Each uses only data stamped before the
  decision (metrics rows at least 5 minutes old; checked: their stamps are UTC snapshot times).
- **Models.** LightGBM with fixed settings (no tuning), and a penalised linear rival (logistic regression for
  up/down, ridge for the cross-sectional rank) whose penalty was the only thing tuned, inside each training window.
- **Walk-forward.** Refit on the 1st of every month on all earlier data, dropping rows whose outcome was not known a
  day before the refit (purge + 1-day embargo). Development months 2021-01 to 2024-07 (looked at, nothing changed);
  scored months 2024-08 to 2026-11 (28 of 83 months), run once after the settings were frozen (frozen.json,
  f3e67f8).
- **Rules.** BTC long/flat: long the perp when the model says "up" is more likely than not, else cash.
  Cross-section long/short: long the top fifth and short the bottom fifth of the members, half the account each
  side, daily or every 4 hours. Real funding paid or received. Costs: 0.05% fee plus 0.05-0.20% slippage a side by
  the coin's volume, **doubled for the bar**.
- **The bar (k = 5, P < 0.01).** Beat holding BTC (20-day block bootstrap of daily returns, centred), beat random
  signals with the same turnover, beat the same model trained on shuffled outcomes, and beat a 30-day momentum rule.
  All four must hold.

## Results

### The five frozen tests, scored months (Aug 1, 2024 to Nov 30, 2026), $2,000 at the start

| Test | Before fees (funding in) | Normal costs | Doubled costs (the bar) | Worst drop (doubled) | Traded a year | Verdict |
|---|---|---|---|---|---|---|
| T1 BTC in/out, daily, LightGBM | -6.4%/yr, $1,715 | -18.7%/yr, $1,232 | -29.5%/yr, $885 | -65% | 142x | **no evidence** |
| T2 top-20 long/short, daily, LightGBM | +24.4%/yr, $3,327 | -23.2%/yr, $1,081 | -52.6%/yr, $350 | -91% | 308x | **no evidence** |
| T3 top-20 long/short, 4-hourly, LightGBM | +36.2%/yr, $4,112 | -89.5%/yr, $10 | -99.2%/yr, $0 | -100% | 1,616x | **no evidence** |
| T4 top-20 long/short, daily, ridge | -5.3%/yr, $1,763 | -41.0%/yr, $584 | -63.3%/yr, $193 | -95% | 292x | **no evidence** |
| T5 BTC in/out, daily, logistic | -6.1%/yr, $1,726 | -18.1%/yr, $1,255 | -28.6%/yr, $912 | -59% | 136x | **no evidence** |
| Holding BTC (spot, no costs) | | -3.4%/yr, $1,845 | | -53% | | benchmark |
| 30-day momentum, BTC in/out | +0.6%/yr | -3.0%/yr, $1,861 | -6.6%/yr, $1,707 | -40% | 37x | baseline |
| 30-day momentum, top-20 long/short | +78.6%/yr | +42.3%/yr, $4,558 | +13.3%/yr, $2,679 | -55% | 139x | baseline |

"Traded a year" = the traded amount as a multiple of the account. The bar's P values and nulls are in the table
below; full tables (every cost level, each year, the development months) are in TABLES.md.

### The bar (scored months, doubled costs; k = 5, so each P must be under 0.01)

| Test | 1. Beats holding BTC? P (uncentred: share of resamples at or below 0) | 2. Beats random picks with the same turnover? P | 3. Beats the model trained on shuffled outcomes? P (runs) | 4. Beats 30-day momentum? | Verdict |
|---|---|---|---|---|---|
| T1 | no: 0.913 (0.913) | no: 0.594 | no: 0.575 (39) | no | **no evidence** |
| T2 | no: 0.896 (0.896) | no: 0.157 | yes: 0.025 (39) | no | **no evidence** |
| T3 | no: 1.000 (1.000) | no: 0.056 | yes, just: 0.050 (19) | no | **no evidence** |
| T4 | no: 0.946 (0.957) | no: 0.482 | no: 0.075 (39) | no | **no evidence** |
| T5 | no: 0.923 (0.922) | no: 0.582 | no: 0.850 (39) | no | **no evidence** |

Read this way: every test lost to just holding BTC (P near 1 means "worse than holding", not "close to passing").
The two LightGBM ranking tests did beat copies of themselves trained on scrambled outcomes (those lost -81% and
-100% a year at doubled costs), which says the ranking skill is real, but they did not beat random coin picks with
the same trading, and they lost to momentum and to holding.

### Forecast quality out of sample (development 2021-01 to 2024-07 | scored 2024-08 to 2026-11)

| Model | Measure | Development | Scored |
|---|---|---|---|
| T1 LightGBM up/down (all 20 coins) | AUC (0.5 = chance) | 0.530 | 0.503 |
| T1 LightGBM up/down, BTC only | AUC / share right | 0.526 / 51.6% | 0.486 / 48.2% |
| T5 logistic up/down (all 20 coins) | AUC | 0.544 | 0.527 |
| T5 logistic up/down, BTC only | AUC / share right | 0.526 / 51.6% | 0.513 / 50.1% |
| 4-hour LightGBM up/down, BTC only (extra) | AUC / share right | 0.556 / 53.6% | 0.531 / 52.1% |
| T2 LightGBM ranking, daily | mean daily rank correlation (IC), t | 0.129, t 15.3 | 0.104, t 9.0 |
| T3 LightGBM ranking, 4-hourly | IC, t | 0.084, t 24.2 | 0.069, t 15.4 |
| T4 ridge ranking, daily | IC, t | 0.123, t 14.3 | 0.082, t 6.8 |

By year (scored): T2's IC was 0.117 (Aug-Dec 2024), 0.112 (2025), 0.089 (2026); T1's AUC 0.508, 0.505, 0.498.
The ranking skill is real and stable, but it shrank from 2021 (0.14) to 2026 (0.09).

**Why a real ranking skill still lost money:** the long/short book was reshuffled almost completely every day
(308x the account a year: about 48% a year in fees at normal costs, 96% doubled), it paid about 25% a year in
funding, and it swung hard (worst drop -72% even before fees). The rank correlation counts every coin equally;
the dollars are dominated by a few huge moves. In the development years the same model made +127% a year before
fees but still lost at doubled costs (-23% a year), so this was visible before scoring and the plan's bar is what
decided it.

### What the models leaned on

LightGBM gain, averaged over the monthly refits (stable: consecutive refits correlate 0.95-0.98).

- **BTC in/out (T1):** BTC's own numbers 58% (1-day open-interest change, top-trader position ratio, volatility,
  recent returns), market moves 21%, calendar 4%; funding, taker flow and volume about 1% each.
- **Daily ranking (T2):** cross-sectional ranks 28% (above all the 30-day volatility rank), past returns 17% (last
  4 and 12 hours: short-term reversal), volatility 14%, BTC context 10%, long/short ratios 7%, open interest 6%,
  funding 4%.
- **4-hour ranking (T3):** the same, with the 1-day return rank and the last 4-hour return on top.
- The positioning data (open interest, long/short ratios, taker ratios, funding) carried about 15-20% of the
  ranking models' gain; BTC's own open-interest change and top-trader ratio were the BTC model's top inputs, and its
  forecasts were still coin flips on the scored months. They add a little; they do not make an edge.

### Extras (no verdict; scored months, normal costs)

- BTC long/short on the forecast's sign: -35%/yr (LightGBM), -34%/yr (logistic).
- ETH and SOL in/out: -37% and -14%/yr (LightGBM); -6% and -4%/yr (logistic) vs holding ETH -25%/yr and SOL -31%/yr.
- Ranking model long-only (top fifth): -13.5%/yr ($1,427) vs the equal-weight 20 coins -22.8%/yr ($1,092).
- 4-hour BTC in/out: -46.8%/yr ($458).

## Comparison (scored months, Aug 1, 2024 to Nov 30, 2026; $2,000 at the start)

| Option | A year | $2,000 becomes | Worst drop |
|---|---|---|---|
| US T-bills (13-week, average 4.13%) | +4.1% | $2,198 | none |
| SPY (S&P 500 fund, dividends in) | +14.3% | $2,731 | -19% |
| Holding BTC | -3.4% | $1,845 | -53% |
| Holding SOL / staked SOL (~5% a year) | -30.9% / about -27% | $845 / about $947 | -76% |
| Best model rule, normal costs (T5) | -18.1% | $1,255 | -47% |
| Best model rule, the bar's doubled costs (T5) | -28.6% | $912 | -59% |
| Memecoin rule | about -5% a trade | - | - |

## What it would take in practice with $700-$2,000

- **An account that can trade USD-M perpetual futures.** Binance futures are not open to everyone (for example US
  residents, and UK retail customers for derivatives). This study opened no account and placed no trade.
- **A bot running every day at 00:00 UTC** (six times a day for the 4-hour version), refitting a model every month.
- **About 8 positions** for the long/short rule: $250 each at $2,000, $87 at $700. Binance's minimum order is about
  $5 for most perps but $100 for BTCUSDT and a few majors.
- **Costs decide everything here:** even at normal costs the daily long/short trades about 300 times the account a
  year. A version that trades far less (holding positions for a week, or only changing names when the forecast moves
  a lot) is the only shape that could work; it was not tested here (see "Leads").
- Shorts pay or receive funding every 8 hours (sometimes 1-4) and can be squeezed; at 0.5x per side the account is
  not leveraged, but one short can still lose more than it put up. Taxes (every rebalance is a sale) are not
  modelled.

## Leads (ideas, not results)

- The daily ranking still ranked the next day's returns in the development years (IC 0.09 for the day after
  tomorrow), so a slow, low-turnover version (weekly rebalance, or a turnover penalty) is the natural follow-up. It
  must be a new pre-registered test on new months; nothing here supports it yet. In the scored months the simple
  30-day momentum long/short (+42%/yr at normal costs, P 0.17 vs holding BTC) did better than the model; it was a
  baseline here, not a test.

## Honesty

- The plan was committed before any market number was downloaded; every later change is in its Amendments table.
- The universe pre-filter was widened twice (50, then 100, then 150 candidates) because its own recall check
  flagged; decided from file sizes and volume ranks only, before any return.
- A two-month smoke run checked that the code ran end to end; its output stayed in the scratch folder.
- The development results were read before the scored run. Two look-ahead checks were made on development data
  only (metrics timestamps; the ranking skill persists beyond the first 4 hours). Nothing was changed; the code's
  hash in frozen.json matched at the scored run.
- The scored months were run once. Results files of earlier one-signal studies were not opened.

## Limits

- One exchange (Binance), one model family per role, one set of features, two horizons. Weekly horizons, other
  targets and other models (neural nets, ensembles) are untested.
- Open interest exists from Dec 2021 for most coins (Sep 2020 for BTC); the long/short ratios are mostly empty in
  2022; early training windows learn without them.
- The universe is the 20 most traded coins each month; the small, illiquid coins where papers find the most
  predictability are left out on purpose (a $2,000 account would pay large spreads there).
- Costs are modelled, not measured; doubled costs are the bar. Funding is real. ICP has no funding files for its
  three 2021 member months (counted as 0). Eight member-months in April 2022 were dropped (archive gaps).
- 28 scored months is short and mostly a falling market (BTC -3.4%/yr, ETH -25%/yr, SOL -31%/yr).
- The shuffled-target null uses 39 runs (19 for the 4-hour test) because each run refits the whole walk-forward.

## Sources

- Binance public data archive (USD-M perpetual 4-hour candles, funding rates, daily metrics files, file listings):
  https://data.binance.vision/ (listing via https://s3-ap-northeast-1.amazonaws.com/data.binance.vision); file
  layout: https://github.com/binance/binance-public-data
- Binance spot daily candles (public market-data host): https://data-api.binance.vision/api/v3/klines
- Binance USD-M fee schedule (VIP 0: maker 0.02%, taker 0.05%): https://www.binance.com/en/fee/futureFee
- US Treasury daily bill rates (13-week, coupon equivalent):
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates
- SPY adjusted daily closes: https://stockanalysis.com/etf/spy/history/ (its public history API)
- Method: Gu, Kelly and Xiu (2020), "Empirical Asset Pricing via Machine Learning", Review of Financial Studies
  33(5); Lopez de Prado (2018), "Advances in Financial Machine Learning", Wiley, ch. 7 (purging and embargo); Liu,
  Tsyvinski and Wu (2022), "Common Risk Factors in Cryptocurrency", Journal of Finance 77(2); Jaquart, Dann and
  Weinhardt (2021), "Short-term bitcoin market prediction via machine learning", Journal of Finance and Data Science
  7. Cited from general knowledge for the method; not re-read here.

## Files and rerun

Folder: research/quant/round9/mlquant/. Set `R9ML_SCRATCH` to an empty scratch folder first; run every script with
the project's `.venv/bin/python -I` (from the repository root) under `nice -n 10`.

| File | What |
|---|---|
| PLAN.md | the plan and its Amendments |
| common.py, list_symbols.py, fetch.py, universe.py | downloads (archive listing, pre-filter, ranking, members, spot, T-bills, SPY) and the monthly universe |
| prepare.py, features.py | raw files to arrays on a 4-hour grid; the 54 features, targets and trading inputs |
| model.py, backtest.py | models and walk-forward; rules, costs, simulator, random nulls, bootstrap |
| run.py, nulls.py, freeze.py, report.py | development and scored runs, shuffled-target nulls, the frozen settings, TABLES.md |
| checks.py, selftest.py, check_names.py | data checks, self-tests on synthetic data, the ticker-name filter (banned_hashes.txt) |
| universe.csv, checks.json, selftest.json, dev_results.json, frozen.json, scored_core.json, results.json, comparison.json | small results |
| TABLES.md | every table |

Rerun: `python -I list_symbols.py`; `python -I fetch.py aggsizes`; `python -I universe.py prefilter`;
`python -I fetch.py rank`; `python -I universe.py members`; `python -I fetch.py members`; `python -I fetch.py spot`;
`python -I fetch.py other`; `python -I prepare.py`; `python -I checks.py`; `python -I selftest.py`;
`python -I run.py dev`; `python -I freeze.py`; `python -I run.py scored`; `python -I nulls.py T1 0 39` (and T2 0 39,
T3 0 19, T4 0 39, T5 0 39); `python -I run.py finalize`; `python -I report.py`. The downloads take about 4 hours at
four requests a second; the runs about 3 hours on one thread.
