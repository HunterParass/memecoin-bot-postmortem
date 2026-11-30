# Crypto cash-and-carry on Binance (hold the coin, short its perpetual): does it beat T-bills?

Round 8, Nov 30, 2026. Plan: PLAN.md (committed before any data was downloaded; changes in its Amendments table).
All tables: TABLES.md.

## The answer

1. **No.** Over the 4 test years (Dec 2022 - Nov 2026) the simplest version (BTC, always on) made **4.6% a year**
   after costs. T-bills made **4.7%**, lending USDC made **4.5%**. $2,000 became **$2,387**; T-bills made it
   **$2,403**. None of the 5 versions passed. The best had about a 1-in-2 chance of being luck (the bar was 1 in 100).
2. **The pay shrank.** Longs paid BTC shorts **31% a year in 2021**, 12% in 2024, 5% in 2025 and **3% in 2026**.
   The trade made 23% in 2021, 8% in 2024, then **3.3% in 2025 and 1.6% so far in 2026, below T-bills both years**.
   A third of the money sits idle as margin, so you only collect funding on two thirds.
3. **The risks were real but did not bite at 2x.** Funding was negative on 1 day in 10 (1 in 5 in 2026). No
   liquidation at 2x, but BTC's jump on Oct 23, 2023 came within **9%** of wiping out the short's margin. At 5x it
   would have been wiped out. The big risk is the exchange: all the money sits on it (FTX froze its customers' money
   in Nov 2022).
4. **Fancier versions did worse.** Chasing the coin with the highest funding each week **lost 4.8% a year**
   ($2,000 to $1,642): trading costs ate 10% a year. Switching off when funding turns negative earned 4.65%, the
   same as always on. The same trade on a second exchange (Deribit) earned **3.3%**.
5. **The ready-made version (Ethena's sUSDe) is the same story:** 17.5% a year in 2024, **4.3% in 2026** (about
   T-bills). Its dollar token briefly fell to $0.65 on Binance in the Oct 2025 crash.

**What it means for the owner:** the carry is a real payment, but in 2023-2026 it paid about the same as T-bills,
with an exchange's failure risk on top and daily babysitting. Idle dollars: T-bills or a big USDC lender are simpler
for the same money. Idle SOL: staking (~5% a year, round 4). This is the 18th test in a row with nothing that beats
the simple choice after costs.

**Next action for you: none.**

## How it was done

- **The trade.** Buy a coin on Binance spot and short the same number of coins on Binance's USDT-margined perpetual.
  Price moves cancel out. What is left is **funding**: every 8 hours, when the perpetual trades above the coin's
  price, traders who are long the perpetual pay those who are short.
- **Money split.** Each coin's sleeve puts 2/3 into the coin and 1/3 into USDT margin for the short (2x leverage on
  the short). Margin earns nothing (it doesn't in Binance's futures wallet). If the short's leverage leaves 1.5x-3x
  (after a ~12% rise or ~10% fall), the sleeve is reset to 2x, with costs.
- **Liquidation check.** Every day the short is checked against that day's highest perpetual price, using the
  margin left at the previous close; if margin would drop to 2% of the position, all margin is lost. When the
  last-price high flagged a liquidation, Binance's mark-price candle (what Binance liquidates on) decided. The
  "closest call" is how much further the price would have had to rise that day to liquidate.
- **Costs.** Spot 0.10% a side, perpetual 0.05% a side, plus slippage 0.05% (BTC, ETH) or 0.10% (other coins), on
  every buy, sell and reset. Opening and closing a BTC sleeve costs about 0.33% in total.
- **Five versions, fixed in advance (k = 5).** V1 BTC only, always on. V2 BTC + ETH, always on. V3 the top coin
  (of 15 big coins, memecoins excluded by a rule written before any data) by its last 30 days' funding, re-picked
  every Sunday. V4 BTC + ETH, each on only while its last 30 days' funding is above 0% a year, else T-bills. V5 = V2
  on Deribit. V3 and V4 were tuned on Feb 2020 - Nov 2022 only (6 and 8 grid points); all five were then scored
  once on **Dec 1, 2022 - Nov 29, 2026** (1,460 days).
- **The bar.** Beat T-bills over the 4 scored years with P < 0.01 (block bootstrap over weeks; 0.05 split across 5
  versions), and no simulated liquidation. Also tested against USDC lending, and V4 against random on/off timing.
- **Data.** Binance's public archive (daily candles and every funding payment since 2020; November 2026 rebuilt
  from the premium index and checked against Sep-Oct 2026), Deribit's public API (hourly funding and candles), the
  US Treasury's daily bill rates, DefiLlama's USDC lending and sUSDe history. No accounts, no keys.

## Results: the 4 scored years (Dec 1, 2022 - Nov 29, 2026), net of all costs

| Version | Yearly | $2,000 becomes | vs T-bills (4.69%) | P vs T-bills | vs USDC lending (4.48%) | P vs lending | Worst drop | Closest call (2x) | Liquidations | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 BTC, always on | **+4.57%** | $2,387 | -0.1 pts | 0.56 | +0.1 pts | 0.41 | -0.4% | 9% (BTC, Oct 23, 2023) | 0 | no evidence |
| V2 BTC + ETH, always on | +4.50% | $2,381 | -0.2 pts | 0.61 | 0.0 pts | 0.47 | -0.5% | 9% (BTC, Oct 23, 2023) | 0 | no evidence |
| V3 top coin by 30-day funding, weekly | **-4.76%** | $1,642 | -9.5 pts | 1.00 | -9.2 pts | 1.00 | -17.8% | 10% (ETC, Jan 10, 2024) | 0 | no evidence |
| V4 BTC + ETH, on while 30-day funding > 0 | +4.65% | $2,399 | -0.0 pts | 0.51 | +0.2 pts | 0.34 | -0.3% | 9% (BTC, Oct 23, 2023) | 0 | no evidence |
| V5 = V2 on Deribit | +3.30% | $2,273 | -1.4 pts | 0.99 | -1.2 pts | 0.99 | -0.7% | 10% (BTC, Oct 23, 2023) | 0 | no evidence |

- **Where the money came from (V1, a year):** funding +5.3% of the capital, costs -0.4%, so about 4.6%. T-bills paid
  4.7% on all of it. 126 of 209 weeks trailed T-bills.
- **V4's on/off switch:** on 92% of weeks. Against 10,000 random on/off schedules with the same number of weeks on,
  it ranked better than 98.5% (P = 0.015, above the 0.01 bar). The switch avoided some negative-funding weeks, but
  the gain over always-on (V2) was 0.15 points a year.
- **V3:** it changed coins about 22 times a year; each swap of an altcoin sleeve costs about 0.5%, so ~10% a year in
  costs against ~5.4% of funding. Picking 3 or 5 coins instead (other grid points) also lost to T-bills (TABLES.md
  section 5).
- **Worst week:** for V1, V2 and V4 the worst 7 days were the final week with its exit cost (-0.1%); V5's worst was
  the USDC-depeg week of Mar 2023 (-0.5%, its spot leg is Deribit's USD index).

### Calendar years (one continuous run from Feb 2020; 2020-2022 are the tuning years for V3 and V4)

| Year | V1 BTC | V2 BTC+ETH | V3 top coin | V4 switched | V5 Deribit | T-bills | USDC lending | BTC funding (annualised, on the position) | Days BTC funding < 0 |
|---|---|---|---|---|---|---|---|---|---|
| 2020 (from Feb) | +10.3% | +13.9% | +17.1% | +13.9% | +2.7% | +0.2% | - | +17.2% | 15% |
| 2021 | +22.7% | +25.5% | +14.4% | +25.3% | +11.3% | +0.0% | - | +30.6% | 7% |
| 2022 | +2.4% | +1.0% | -5.8% | +1.2% | -3.3% | +2.1% | - | +4.2% | 18% |
| 2023 | +5.1% | +5.3% | -3.6% | +5.3% | +4.8% | +5.3% | +3.5% | +7.9% | 6% |
| 2024 | +8.0% | +8.3% | -3.0% | +8.2% | +6.1% | +5.3% | +7.1% | +11.9% | 7% |
| 2025 | +3.3% | +3.0% | -6.9% | +3.0% | +1.9% | +4.3% | +4.1% | +5.1% | 8% |
| 2026 (to Nov 29) | +1.6% | +1.2% | -4.2% | +2.0% | +0.6% | +3.6% | +3.1% | +3.4% | 22% |

**How the yield shrank:** the carry beat T-bills by 10-25 points a year in 2020-2021, when T-bills paid nothing and
funding was 17-31%. Since 2023 it has been within a few points of T-bills: about even in 2023, ahead in 2024 (+2.7
points), behind in 2025 (-1.0) and 2026 (-2.0). This matches Borri, Liu, Tsyvinski and Wu (2026): the carry's Sharpe fell after 2024 and turned
negative in 2025. Over the scored years BTC funding averaged 7.1% a year on the position (ETH 7.2%), consistent
with round 8's positioning study (longs paid ~7.3% in Dec 2023 - Nov 2026). Across all 15 coins, funding was a
fraction of its 2021 level in 2025-2026, and negative on average in 2025 or 2026 for BNB, ATOM, TRX, DOT and SOL
(TABLES.md section 3).

### The risks, measured

| Risk | What happened (scored years unless said) |
|---|---|
| **Funding turning negative** | BTC funding was negative on 10% of days (22% of days in 2026), and in 3 of 48 months; the worst month cost the short 0.18% of the position (Apr 2026), the worst 7 days 0.11% (Feb 2026). On Deribit, 20% (BTC) and 27% (ETH) of days. Small per day, but it is the whole income disappearing. |
| **Liquidation in a spike** | None at 2x. Closest: BTC's jump on Oct 23, 2023 (9% more would have wiped the short's margin). At 3x the buffer was 3% (BTC, Oct 23, 2023; ETH, May 8, 2025); **at 5x the short was liquidated** (BTC Oct 23, 2023; ETH three times). In 2020-2021 the closest 2x call was ETH on Jan 3, 2021 (7%). Picking hot altcoins is worse: the frozen V3 rule was liquidated twice on MATIC in Mar 2021 (tuning years) and at 3x would have been liquidated twice in the scored years (ETC, LINK). |
| **A fake spike** | On Jul 26, 2021 Binance's BTC perpetual traded about 36% above the previous close for a moment. A short with thin margin checked against that price would have been liquidated; Binance liquidates on its smoother mark price, which stayed far lower. |
| **The exchange failing** | Not in the numbers: Binance and Deribit did not fail in 2020-2026. All the money (coin and margin) sits on the exchange. Of 40 early bitcoin exchanges, 18 closed, often wiping out balances (Moore and Christin 2013); FTX, then a top-3 exchange, froze its customers' money in Nov 2022. In the scored years the carry earned 0.1 points a year **less** than T-bills, so any failure chance is pure downside. Even the best case below (margin earning T-bills, +1.5 points a year) would need about 65 years to earn back one total loss: it only pays if the exchange's yearly failure chance is under ~1.5%. |
| **The stablecoin** | Profits are in USDT, taken here as $1. A USDT depeg would hit the margin and the profits. |

**Exploratory, not a test (looked at after the results):** if the 1/3 margin also earned T-bills (some exchanges
offer interest-bearing margin assets), V1 would have made 6.2% a year (P = 0.012 vs T-bills: still just above the
bar), with 2026 still behind T-bills (2.8% against 3.6%). Even zero trading costs would only add ~0.4 points a year.

## The comparison (Dec 1, 2022 - Nov 29, 2026)

| Option | Yearly | $2,000 becomes | Worst drop | Main risk |
|---|---|---|---|---|
| Carry, BTC, 2x on Binance (V1) | +4.6% | $2,387 | -0.4% | the exchange failing; a spike at higher leverage; daily upkeep |
| **US T-bills (13-week)** | **+4.7%** | **$2,403** | 0% | almost none (in US dollars) |
| USDC lending (Aave v3 / Compound v2 on Ethereum, interest only) | +4.5% | $2,383 | ~0% | the lending contract; USDC's peg |
| USDC lending on Kamino (round 4, Nov 2024 - Nov 2026) | +5.2% | - | ~0% | the contract; bad debt |
| Ethena sUSDe (context only, DefiLlama's yield) | 2024 17.5%, 2025 6.5%, 2026 4.3% | - | the token fell to $0.65 on Binance on Oct 10-11, 2025 | the same trade inside a protocol, plus its custody and peg |
| Hold BTC (Binance spot) | +36.7% | $6,993 | -53% | price |
| Hold SOL | +49.8% | $10,083 | -76% | price |
| Staked SOL (SOL + ~5% a year, round 4) | ~+57% | ~$12,300 | -76% | price; the staking pool |
| The memecoin bot's rule | ~-5% a trade | - | - | - |

Holding BTC or SOL was far better in these 4 years, but with drops of half or three quarters on the way: a different
bet altogether. The carry is a dollar position: compare it with T-bills and USDC lending, where it tied.

## What it would take in practice with $700-$2,000 (no country assumed)

- **Access.** An exchange account with both spot and perpetual futures, identity checks, and futures enabled.
  Perpetual futures are banned or restricted for ordinary investors in some countries: check first.
- **Doing it.** Buy the coin on spot with 2/3 of the money; move 1/3 (USDT) to the futures wallet; short the same
  number of coins on the perpetual with isolated margin. Then check every day, and reset both legs when the short's
  leverage leaves 1.5x-3x. Price alerts are needed for big jumps. Setup about an hour; a few minutes a day after.
- **Minimum sizes.** Binance spot: $5 minimum order, BTC in steps of 0.00001, ETH 0.0001 (Binance's public spot
  rules, read today). Binance perpetuals: **$100 minimum order on BTC, $20 on ETH** (Binance announcement, Nov 2,
  2023); the BTC perpetual trades in steps of 0.001 BTC (general knowledge, not checked here: Binance's futures API
  refuses this machine). At $700 in BTC only, the short is ~$467: about 8 steps of 0.001 BTC (~$60 each at BTC's
  Nov 29 close of ~$60,000), so the hedge can be off by up to ~6%.
- **The money.** On $2,000 the carry made $387 over the 4 years (about $97 a year), against $403 from T-bills. In
  2026 so far: about $33 against $71.

## Honesty

- **Known before (in the plan):** round 8's positioning study had reported ~7.3% a year of funding paid by BTC and
  ETH perp longs (Dec 2023 - Nov 2026), and round 4 a fading SOL carry; I expected 2021 and 2024 to look good and
  2023, 2025 and 2026 weak. That is what happened.
- **Everything tried:** 5 frozen versions (all reported with verdicts) and 14 tuning grid points (6 for V3, 8 for
  V4; all reported in TABLES.md, no verdicts), plus the planned sensitivities (leverage 1.5x, 3x, 5x; margin earning
  T-bills; costs doubled; maintenance margin 0.5%; last-price highs). The tuning picked V3 = top 1 coin and V4 =
  threshold 0%. In the scored years V4's default (10%) would have done better (5.5% a year, P = 0.07) but would also
  have failed the bar. V3's frozen pick had been liquidated twice in the tuning years; the selection rule did not
  exclude that.
- **One look after the results:** the margin-earning-T-bills P value above, labelled exploratory.
- **What was seen when:** plan committed 19:56 UTC before any download; V3's coin list fixed from names and ranks
  at 19:59; data checks committed 21:02 before any return; tuning and the frozen picks committed 21:05; the scored
  period was computed once, after that. Plan changes (all logged): CoinMarketCap's listing API used for ranks and
  tags (the page shows only 20 rows); Deribit's candles rebuilt from hourly ones (its daily candles run 08:00-08:00
  UTC); mark-price candles downloaded for 13 flagged coin-months in the tuning years (BTC's July 2021 from daily
  files, as the monthly file misses Jul 26); BNB's and ATOM's November 2026 funding set to zero because their rebuild
  failed its check (as planned).
- **Blinding:** nothing about pump.fun, memecoin trading results or the owner's bot was opened. The Nov 2022
  market-cap list included DOGE and SHIB by name and rank (excluded by the rule); no memecoin perpetual, price or
  funding was downloaded.

## Limits

- Daily data: positions are reset only at daily closes, and the liquidation check uses the day's high against the
  previous close's margin. Real risk within a day (several spikes, an exchange outage) can be worse.
- Liquidation in the scored years and in all sensitivities used last-price highs (no mark candles were needed), which
  is stricter than Binance's rule.
- Funding is paid on the day's closing price times the day's summed rate (a close approximation).
- USDT is taken as $1; taxes are not modelled (every reset is a sale in many countries).
- V5 uses Binance-style mechanics (2x USD margin) with Deribit's funding, candles and USD index; a real Deribit carry
  would use the coin itself as collateral on an inverse contract (no idle margin, but all of it on Deribit).
- Not tested: using the coin itself as collateral (portfolio margin), which would collect funding on all of the
  money instead of two thirds (BTC funding averaged ~7.1% a year here, before costs), at the price of having every
  dollar exposed to the exchange.
- V3's 15-coin list was fixed from Nov 2022 market caps, so the tuning years have look-ahead; the scored years don't.
- 209 weeks is a short sample for a P value; the verdict does not hinge on it (the gap to T-bills was ~0).

## Sources

- Binance public data: https://data.binance.vision (spot and USD-M klines, fundingRate, premiumIndexKlines,
  markPriceKlines); spot candles and rules: https://data-api.binance.vision/api/v3/klines and /api/v3/exchangeInfo.
- Binance funding formula: https://www.binance.com/en/support/faq/360033525031 ; minimum order sizes:
  https://www.binance.com/en/support/announcement/updates-on-minimum-notional-value-for-btcusdt-and-ethusdt-perpetual-contracts-2023-11-02-e4384cba297a4bd2a154be644d5d76f9
- Deribit public API: https://www.deribit.com/api/v2/public/get_funding_rate_history and
  /get_tradingview_chart_data (BTC-PERPETUAL, ETH-PERPETUAL).
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_bill_rates&field_tdr_date_value=2024&page&_format=csv (one file a year).
- DefiLlama yields: https://yields.llama.fi/chart/aa70268e-4b52-42bf-a116-608b370f9501 (Aave v3 USDC),
  /cefa9bb8-c230-459a-a855-3b94e96acd8c (Compound v2 USDC), /66985a81-9c51-46ca-9977-42b4fe7bc6df (sUSDe).
- CoinMarketCap snapshot, Nov 27, 2022: https://coinmarketcap.com/historical/20221127/ (ranks and tags from its
  listing API, URL in universe.json).
- Christin, Routledge, Soska and Zetlin-Jones, "The Crypto Carry Trade" (2022):
  https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf ; Schmeling, Schrimpf and Todorov, BIS WP 1087:
  https://www.bis.org/publ/work1087.htm ; Borri, Liu, Tsyvinski and Wu (2026): https://arxiv.org/abs/2510.14435 ;
  He, Manela, Ross and von Wachter: https://arxiv.org/abs/2212.06888
- Exchange risk: Moore and Christin, "Beware the Middleman" (Financial Cryptography 2013):
  https://www.andrew.cmu.edu/user/nicolasc/publications/MC-FC13.pdf
- USDe on Binance, Oct 2025: https://cryptobriefing.com/ethena-usde-drops-binance-recovery/ and
  https://cointelegraph.com/news/usde-depeg-oracle-issues-ethena-founder
- Earlier rounds: research/quant/round4/beyond/RESULTS.md (Kamino, staking, SOL carry),
  research/quant/round8/positioning/RESULTS.md (funding paid by perp longs).

## Files and rerun

Folder: research/quant/round8/carry/. Raw downloads go to the scratch folder (`R8CARRY_SCRATCH` to change it); they
are not in the repository. Run with `/home/user/ClaudeBot/.venv/bin/python -I`:

1. `fetch.py universe` (V3's list; already in universe.json), `fetch.py rates`, `fetch.py deribit`,
   `fetch.py binance` (~3,400 requests, ~1 hour at one a second).
2. `prepare.py` (daily panels), `checks.py` (checks.json).
3. `selftest.py` (engine checks on made-up data).
4. `fit.py` (tuning years only; writes fit_results.json, frozen.json; stops and names any coin-month that needs
   `fetch.py mark SYMBOL YYYY-MM` first).
5. `score.py` (scored period; results.json), `report.py` (TABLES.md).

Files: PLAN.md (plan and amendments), universe.json, checks.json, fit_results.json, frozen.json, results.json,
TABLES.md, and the scripts (common.py, fetch.py, prepare.py, checks.py, load.py, engine.py, runs.py, selftest.py,
fit.py, score.py, report.py).
