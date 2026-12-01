# Currency carry and currency momentum (G10, monthly): do they beat T-bills? Results (Dec 1, 2026)

Round 8. Plan: PLAN.md (committed 03:47 UTC before any rate or price was read; changes in its Amendments table). All
tables: TABLES.md.

## The answer

1. **No.** None of the 5 currency rules beat US T-bills by more than luck in the test years (Jan 2017 - Nov 2026).
   The best was carry long-short: own the 3 highest-interest currencies, owe the 3 lowest. It made **2.8% a year**;
   T-bills made **2.6%**. $2,000 became **$2,620** instead of **$2,572**: $48 more in ten years. About a 1-in-2
   chance that is luck (the bar was 1 in 100).
2. **Carry used to pay, then mostly stopped.** In 1999-2016 the high-interest currencies beat the low-interest ones
   by **4.5% a year** before costs. In 2017-2026 the gap was **1.4% a year**. A retail broker's financing fee (~1% a
   year) and spreads ate almost all of it.
3. **Holding high-interest currencies yourself (no borrowing, the ETF way) lost to T-bills:** **1.4% a year**
   ($2,303). Real currency ETFs did **0.7-1.7 points a year worse** than my sums (a 0.40% fee, and less interest
   passed on). Only 6 currencies have one, and the two this rule held most (NZD, NOK) do not.
4. **Momentum lost money:** buying the currencies that rose most last year made **-0.1% a year** ($1,989). Carry plus
   momentum made 1.6%. Carry with a VIX crash filter dodged March 2020 but made 2.5% a year: no better.
5. **The crash risk is real.** In 2008 the carry rule lost **24% in one year** (October 2008 alone: -10.5%). In the
   test years its worst fall was -8% and its worst month -3.7% (March 2020).

**What it means for the owner:** currencies paid about what T-bills paid, with more swings, a monthly chore and a
leveraged FX account. For idle dollars, T-bills (or a T-bill fund) did the same with no risk. Another test where
nothing beats the simple choice after costs. One side note, not a finding: adding emerging currencies (Mexican peso,
South African rand, Hungarian forint) to the carry rule made 7.4% a year in the test years. That was a planned side
table, not one of the 5 tests, so picking it now would be hindsight. It could become its own pre-registered study.

**Next action for you: none.**

---

## How it was done

- **Plan first.** PLAN.md fixed the question, data, costs, the 5 rules, the nulls, the split and the bar before any
  rate or price was read (commit 5b6f1df, 03:47 UTC). Data checks: 15325a6 (04:08). Fit years and frozen choices:
  88b2c8d (04:15). The test years were scored **once** (04:17-04:18).
- **Universe:** the G10: US dollar plus EUR, JPY, GBP, CHF, CAD, AUD, NZD, SEK, NOK. Rules rank all 10 (the dollar
  included). Emerging currencies (MXN, ZAR, PLN, HUF, CZK) only as a side table.
- **What a month of holding currency X earns:** the exchange-rate move plus X's interest rate (covered interest
  parity). Exchange rates: the ECB's daily reference rates at each month's last fixing, crossed to dollars. Interest:
  the OECD's 3-month interbank rate (call-money rate where the 3-month one is missing: JPY before Apr 2002, CHF before
  Jul 1999, GBP after Feb 2026, USD Apr 2020). Dollars: the 13-week T-bill (Treasury; the Fed's H.15 before 2002).
- **What was known when:** the decision at each month-end uses the OECD rate of **two months earlier** (certainly
  published by then). The interest earned in month m is the previous month's average rate. Momentum uses the last 12
  completed months. The VIX filter uses the last close of the previous month.
- **The 5 rules (k = 5):**
  - **V1 carry, long-only:** hold the 3 highest-rate currencies, 1/3 each. If the dollar is in the top 3, that third
    sits in T-bills.
  - **V2 carry, long-short:** long the top 3, short the bottom 3 (1/3 each side), with the money in T-bills.
  - **V3 momentum, long-short:** the same by last 12 months' return.
  - **V4 carry with a crash filter:** V2, but out (T-bills only) for the month after the VIX closes a month above 30.
    The level 30 was chosen on the fit years from {20, 25, 30} (Sharpe 0.50 against 0.34 at the default 25).
  - **V5 carry + momentum:** half V2, half V3.
- **Costs, fixed in advance:**
  - Long-only = currency ETFs: 0.40% a year fee, 0.05% per trade.
  - Long-short = a retail FX broker: spreads of 0.01% per trade for the majors, 0.025% NZD, 0.05% SEK, 0.10% NOK
    (about half of IG's published average spreads), and **1% a year financing** on the positions (OANDA's published
    fee; IG charges 0.8%).
  - T-bills: no cost.
- **Time split:** fit years Feb 1999 - Dec 2016 (they hold the 2008 crash); test years Jan 2017 - Nov 2026 (119
  months).
- **The bar:** each rule had to beat (1) T-bills and (2) an equal-weight basket of the 9 currencies, each with
  P < 0.01 (block bootstrap of monthly returns, 6-month blocks), and (3) 10,000 random-pick histories (same number of
  currencies each month, same costs) with P < 0.01. The random-pick P is the uncentred position: the share of random
  histories at least as good.

## Fit years (1999-2016): did the relation exist?

Next month's excess return (above dollar cash), by rank, % a year:

| Rank by | 1 (highest) | 2 | 3 | ... 8 | 9 | 10 (lowest) | Top 3 minus bottom 3 | t |
|---|---|---|---|---|---|---|---|---|
| Interest rate | +4.9 | +4.3 | +0.8 | -4.1 | +0.5 | +0.2 | **+4.5%** | 2.3 |
| 12-month momentum | +1.6 | +2.0 | +1.9 | +0.8 | +0.6 | +0.6 | +1.1% | 0.6 |

Carry worked in the fit years (V2: **5.0% a year against T-bills' 1.9%**, $2,000 to $4,829), but lost **24% in
2008**. Momentum barely did (1, 3 and 6 months: +0.7 to +1.6%, all t < 1). Full tables: TABLES.md section 5.

## Results: the test years (Jan 2017 - Nov 2026), once, after all costs

| Rule | Yearly | $2,000 became | Worst fall | Worst month | vs T-bills a year | P vs T-bills | P vs basket | P random picks | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| V1 carry, long-only | +1.4% | $2,303 | -17% | -5.2% (Nov 2021) | -1.1 pts | 0.73 | 0.08 | 0.19 | no evidence |
| V2 carry, long-short | **+2.8%** | **$2,620** | -8% | -3.7% (Mar 2020) | +0.2 pts | 0.45 | 0.19 | 0.19 | no evidence |
| V3 momentum, long-short | -0.1% | $1,989 | -20% | -4.4% (Nov 2021) | -2.6 pts | 0.91 | 0.57 | 0.79 | no evidence |
| V4 carry + VIX filter | +2.5% | $2,542 | -8% | -2.9% (Apr 2025) | -0.1 pts | 0.53 | 0.24 | 0.23 | no evidence |
| V5 carry + momentum | +1.6% | $2,351 | -8% | -3.3% (Nov 2021) | -0.9 pts | 0.76 | 0.34 | 0.47 | no evidence |
| Equal-weight basket (9 currencies) | +0.5% | $2,092 | -21% | -4.7% | -2.1 pts | | | | benchmark |
| **US T-bills** | **+2.6%** | **$2,572** | 0% | 0% | | | | | benchmark |

The uncentred shares (resamples where the rule did not beat T-bills) are 0.44-0.92, close to the P values. Typical
random-pick histories made 0.7-1.6% a year; the rules sat in the middle of them, not in the top 1%.

**Calendar years, carry long-short (V2):** 2017 -3.2%, 2018 +2.7%, 2019 +3.9%, 2020 -2.8%, 2021 +4.2%, 2022 -2.9%,
2023 +3.5%, 2024 +10.8%, 2025 +2.0%, 2026 (to Nov) +10.4%. In 2017-2023 it made **0.7% a year, less than T-bills
(1.8%)**. All of its lead came from 2024-2026, when it was mostly long GBP and NOK and short the yen and the Swiss
franc (the dollar itself was one of the top 3 in most of those months).

**Crashes.**
- **March 2020:** carry long-short -3.7%, long-only -5.1%, the basket -3.8%. The VIX filter was out that month (+0.1%):
  the VIX had closed February at 40.
- **The 2024 yen unwind:** carry long-short was short the yen (a third of its short side). It lost -2.4% in July
  and -0.5% in August 2024, as the yen rose 7% and then 3% against the dollar. The VIX filter did not trigger (the VIX
  was calm at the end of June and July).
- **The fit years' worst month:** **-14.3%** for long-only carry in October 2008.

**Robustness (shown, never tested; TABLES.md section 2).** Fresher rates as the signal: V2 3.4% (last month's rate)
or 3.9% (central bank policy rates). Two currencies a side: 5.1%; four: 3.6%. Costs doubled: 1.7%; no costs at all:
3.9%. None of these was tested, and picking the best one after the fact would be hindsight.

## The comparison (Jan 2017 - Nov 2026, the same month-ends)

| Option | Yearly | $2,000 became | Worst fall | Main risk |
|---|---|---|---|---|
| **US T-bills (13-week)** | **+2.6%** | **$2,572** | 0% | almost none (in dollars) |
| Carry long-short (V2, best rule) | +2.8% | $2,620 | -8% | carry crashes (-24% in 2008); a leveraged FX account |
| Carry long-only (V1) | +1.4% | $2,303 | -17% | currency swings |
| Equal-weight currency basket | +0.5% | $2,092 | -21% | a strong dollar |
| Hold SPY (S&P 500 fund) | +14.5% | $7,639 | -24% (month-ends) | stock crashes (-55% in 2008-09) |
| Hold BTC | +51.6% | $123,936 | -77% | price; most of the gain came in 2017 (+1,416%) |
| Staked SOL | SOL's price plus ~5% a year in SOL | - | -96% in 2021-22 (round 8 macro study) | price |
| The memecoin bot's rule | about -5% a trade | - | - | - |

The currency rules are dollar-like bets: compare them with T-bills, where they tied at best. SPY, BTC and SOL are a
different bet altogether, with falls of a quarter to almost all of the money.

## What it would take in practice with $700-$2,000 (no country assumed)

Nothing passed, so this is only what it *would* take.

- **Long-only (V1) with ETFs:** a stock broker that sells US-listed ETFs. The Invesco CurrencyShares funds still
  trading are FXA (AUD), FXB (GBP), FXC (CAD), FXE (EUR), FXF (CHF) and FXY (JPY); Nasdaq has no quote for the
  Swedish krona, Singapore dollar or Chinese yuan funds. There is **no NZD or NOK fund**, and those were the two
  currencies V1 held most (74% and 52% of months). With only the 6 funds, the rule made **1.4% a year on the real ETFs** against **2.6% for
  T-bills**. The funds pass on less interest than the market rate. Over 2017-2026 they trailed my computed returns by
  0.7 (FXF, FXY) to 1.7 (FXA) points a year; FXY paid nothing at all.
- **Long-short (V2-V5):** a retail FX or CFD broker with overnight financing. In the US, leverage is capped at 50:1
  for major pairs and 20:1 for others (CFTC, per OANDA's page), and CFDs are not sold to retail (general knowledge).
  Elsewhere caps are often 30:1 for majors (general knowledge), and some countries restrict retail FX and CFDs:
  check locally. With $2,000 the rule holds 5-6 positions of about $670 each.
  - Financing costs about 1% a year (OANDA: 1% on most pairs, 2% on CZK, HUF and ZAR pairs; IG: 0.8%).
  - Cash sitting at an FX broker often earns nothing. Then the rule keeps only its overlay: **+0.2% a year**
    for V2, worse than T-bills.
- **Trades a month, in plain words:**
  - V1: a switch in 23% of months (about 3 a year). Each switch sells one fund and buys another (or the T-bill fund).
  - V2: a switch in 29% of months (about 3-4 a year). Each switch closes one FX position and opens another.
  - V4: trades in 36% of months. When the filter acts, all 5-6 positions close or reopen at once.
  - V3 and V5: trades in 82-89% of months, 2-3 currencies changed each time.
  - Each month: look up 10 interest rates (or central bank rates), rank them, adjust: about 15 minutes.
- **Taxes, in plain words:** every switch is a sale. In many countries currency gains, the funds' interest payouts
  and a broker's financing payments are taxable, often as ordinary income rather than capital gains, and losses may
  not offset other gains. Holding T-bills means paying tax on the interest only. Not modelled here.

## Honesty

- **Everything tried:** 5 frozen rules (all reported with verdicts), 3 VIX levels on the fit years (all reported),
  and the planned side tables (fresher signals, policy rates, costs x0 and x2, emerging currencies, 2 or 4 a side,
  each VIX level on the test years, real ETFs): about 30 cases, none tested, none changed a verdict.
- **What was seen when:**
  - Before the plan (03:47): only HTTP status codes, the ECB's list of currency codes, the OECD's list of
    countries and rate codes, broker cost pages and the ETFs' expense ratios. A probe downloaded the VIX file and one
    Treasury file; both were deleted unread.
  - After the plan: the data checks read exchange rates and interest rates, and the first two USD/EUR values of
    January 1999 were printed while inspecting a file header.
  - The fit used data only to the end of December 2016 (the script cuts every series first).
  - The test years were computed once, after frozen.json was committed. A smoke run on made-up data checked the
    code first.
- **After the scored run:** V1 and V2 had the same random-pick P (0.1852). A code check with two other seeds gave
  0.19-0.20 and 0.17-0.18: a coincidence. Nothing was changed.
- **Plan changes** (PLAN.md Amendments, all before any rule's return was computed):
  - The ECB-vs-Fed cross-check fired its stop rule for GBP, CHF, CAD and SEK (correlation 0.976-0.980 against a
    0.98 bar). Investigation: the two fixings are hours apart, with no bias and no date shift. No data changed.
  - Nasdaq answered only via curl, gave 10 years of prices and no dividends. Fund payouts came from Yahoo (7
    requests).
  - One code switch for real-ETF returns.
- **Known before** (listed in PLAN.md): carry's 2008 crash, its weak 2010s, the 2024 yen unwind, the dollar's high
  rates in 2018-2019 and 2023-2025, momentum's weakness among developed currencies. The rules were fixed from the
  brief and the literature, not from this data.
- **The test could only catch a big edge.** With V2's swings (5% a year), ten years can only show an edge of about
  3.7 points a year above T-bills at this bar. Even the fit years' edge (about 3.2 points after costs) would have
  had only about a 1-in-3 chance of passing. But the measured edge was +0.2 points, nowhere near.
- **Blinding:** nothing about pump.fun, memecoins or the owner's bot was opened. No accounts, keys or logins.

## Limits

- **Interest rates:** the 3-month interbank rate stands in for the deposit rate. A small investor gets less: the
  ETFs show 0.7-1.7 points a year less. The OECD gives monthly averages, not the rate on the trade day.
- **Exchange rates:** the ECB's 14:15 CET fixing, not a price you can trade at. It differs from New York's noon rate
  by about 0.3 points a month, with no bias.
- **Costs:** spreads come from IG's 2020 averages and financing from OANDA's and IG's pages. Real costs vary by
  broker and over time.
- **Not modelled:** taxes, margin calls within the month, broker failure.
- **Sample:** 119 test months hold only a few stress episodes (2018, March 2020, 2022, August 2024). The big carry
  crash (2008) is in the fit years.
- **Emerging currencies:** side table only, computed the same way with 0.10% spreads and 1.5% financing. Real costs
  can be higher (OANDA charges 2% financing on ZAR and HUF pairs).
- **The papers** (Lustig, Roussanov and Verdelhan 2011; Brunnermeier, Nagel and Pedersen 2008; Menkhoff, Sarno,
  Schmeling and Schrimpf 2012) are cited from general knowledge; they were not opened here.

## Sources (public, keyless; read Dec 1, 2026)

- ECB reference rates (SDMX): https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata
  (one series per currency).
- Federal Reserve H.10 and H.15 packages: https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip
  and https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip
- OECD short-term rates (IR3TIB, IRSTCI):
  https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/AUS+CAN+CHE+EA20+GBR+JPN+NOR+NZL+SWE+USA.M.IR3TIB.PA.....
- BIS central bank policy rates: https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+XM+JP/all?format=csv
- US Treasury daily bill rates:
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_bill_rates&field_tdr_date_value=2024&page&_format=csv
  (one file a year, 2002-2026).
- Cboe VIX history: https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv
- Nasdaq (ETF and SPY prices): https://api.nasdaq.com/api/quote/FXE/historical?assetclass=etf&fromdate=2005-01-01&todate=2026-11-30&limit=9999
- Yahoo chart API (fund payouts): https://query2.finance.yahoo.com/v8/finance/chart/FXA?interval=1d&events=div
- Coinbase Exchange (BTC): https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400
- Spreads and financing: IG forex product details (averages for the 12 weeks to May 29, 2020; 0.8% a year funding
  charge): https://www.ig.com/en/help-and-support/articles/691321-what-are-ig-s-forex-cfd-product-details ; OANDA
  financing (1% admin fee; 2% for CZK, HUF, ZAR pairs): https://www.oanda.com/us-en/trading/financing-fees/ ; US
  leverage limits: https://www.oanda.com/us-en/trading/spreads-margin/
- ETF fees (0.40%): https://seekingalpha.com/symbol/FXE/expenses (also FXA, FXC, FXF, FXY),
  https://www.aaii.com/etfs/summary?ticker=FXE , https://stockanalysis.com/etf/fxb/
- Papers: Lustig, Roussanov, Verdelhan, "Common Risk Factors in Currency Markets", Review of Financial Studies 24(11),
  2011, https://doi.org/10.1093/rfs/hhr068 ; Brunnermeier, Nagel, Pedersen, "Carry Trades and Currency Crashes", NBER
  Macroeconomics Annual 23, 2008, https://www.nber.org/papers/w14473 ; Menkhoff, Sarno, Schmeling, Schrimpf,
  "Currency Momentum Strategies", Journal of Financial Economics 106(3), 2012,
  https://doi.org/10.1016/j.jfineco.2012.06.009
- Earlier rounds: research/quant/round8/carry/ (crypto cash-and-carry), round6/trend/, round8/macro/ (SOL's fall).

## Files and rerun

Folder: research/quant/round8/fxcarry/. Raw downloads go to a scratch folder (`R8FX_SCRATCH`), not the repository.
Run with `/home/user/ClaudeBot/.venv/bin/python -I`:

1. `fetch.py ecb oecd bis vix h10 h15 treasury nasdaq yahoo coinbase` (about 100 requests, 5 minutes; Nasdaq via
   curl).
2. `checks.py` -> checks.json; `selftest.py` (engine checks on made-up data).
3. `fit.py` -> fit_results.json, frozen.json (fit years only).
4. `score.py --smoke` (made-up data), then `score.py` -> results.json (about 40 seconds, one core).
5. `report.py` -> TABLES.md.

`probe.sh` is the status-code probe run before the plan. The test window is fixed in common.py (Jan 2017 - Nov 2026),
so a later rerun scores the same months.
