# Currency carry and currency momentum (G10, monthly): the plan, fixed before any rate or price was read (Dec 1, 2026)

**Question.** For the G10 currencies, does a simple monthly rule (carry: hold high-interest currencies; momentum:
hold the currencies that rose most over the last year) beat holding US dollar T-bills, and beat a simple
equal-weight basket of the currencies, after realistic small-investor costs, on months not used to choose the rule?

Written before 03:47 UTC, Dec 1, 2026 (commit 5b6f1df). Before writing it I only checked which public sources
answer: HTTP status codes and byte counts (`probe.sh`), the ECB's list of currency series keys (no observations), the OECD's description of
its "Financial market" dataflow and its availability metadata (which countries and which rate codes exist, no
values), and the brokers' published cost pages and the currency ETFs' expense ratios cited in section 6. The probe
also downloaded the VIX file and one year of Treasury bill rates; both were deleted unread. **No exchange rate,
interest rate, VIX level or ETF price had been read.** Later changes go in the Amendments table at the end, with the
time and whether they were decided before any of their data was read.

Nothing is built or traded. Not repeated here: crypto cash-and-carry (round 8, research/quant/round8/carry/), trend
rules on stocks and crypto (round 6, research/quant/round6/trend/), recession signals (round 8, macro/).

**Known before starting (general knowledge, stated so nobody mistakes it for a finding):** currency carry earned well
in 2000-2007 and crashed in late 2008 (Brunnermeier, Nagel and Pedersen 2008; Lustig, Roussanov and Verdelhan 2011);
G10 carry was widely called weak in the 2010s; the Swiss franc jumped about 20% on Jan 15, 2015; the US dollar paid
one of the highest G10 rates in 2018-2019 and 2023-2025; the yen was the main funding currency in 2022-2024 and the
"yen carry unwind" hit in early August 2024; Menkhoff, Sarno, Schmeling and Schrimpf (2012) found currency momentum
weaker among developed currencies and after the early 2000s. I have not seen how any rule below did in 2017-2026.

## 1. Universe (fixed now)

- **Tested: the G10.** US dollar (USD, the home currency) plus 9 others: euro (EUR), Japanese yen (JPY), British
  pound (GBP), Swiss franc (CHF), Canadian dollar (CAD), Australian dollar (AUD), New Zealand dollar (NZD), Swedish
  krona (SEK), Norwegian krone (NOK). Rules rank all **10** currencies, USD included (its excess return is zero).
- **Emerging extension (shown, not tested):** Mexican peso (MXN), South African rand (ZAR), Polish zloty (PLN),
  Hungarian forint (HUF), Czech koruna (CZK): floating, among the most traded emerging currencies, offered by retail
  FX brokers, and both an ECB daily rate and an OECD 3-month rate exist. Each joins from the first month both series
  exist. Not included: KRW (offshore it trades as a non-deliverable forward, rarely offered to small investors), TRY
  (redenominated in 2005, ECB series restarts; 4% a year broker financing), pegged or managed currencies (HKD, DKK,
  BGN, CNY), and currencies the ECB dropped when they joined the euro.

## 2. Data (public, keyless; about one request every 2 seconds; User-Agent "research-script/1.0")

| What | Source | Used for |
|---|---|---|
| Daily euro reference rates (USD, JPY, GBP, CHF, CAD, AUD, NZD, SEK, NOK, MXN, ZAR, PLN, HUF, CZK per EUR), set at 14:15 CET each TARGET business day | ECB Data Portal SDMX API, `data-api.ecb.europa.eu/service/data/EXR/D.<CUR>.EUR.SP00.A?format=csvdata` | all exchange rates; crossed to US dollars: USD per unit of X = (USD per EUR) / (X per EUR) |
| Daily noon buying rates in New York | Federal Reserve Board H.10, Data Download Program, all-series package `federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip` | cross-check only |
| 3-month interbank rates (measure IR3TIB, monthly, % a year) for AUS, CAN, CHE, EA20 (euro), GBR, JPN, NOR, NZL, SWE, USA (+ MEX, ZAF, POL, HUN, CZE); immediate (call money) rates IRSTCI as the first fill | OECD SDMX API, dataflow `OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0` | the carry signal and the interest earned |
| Central bank policy rates (daily) | BIS data portal SDMX API, dataflow `WS_CBPOL` | cross-check and sensitivity S2 |
| US T-bills: 13-week bill, coupon-equivalent (investment) yield, daily | US Treasury daily bill rates CSV, `home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates...` (2002 on: the 1999 file is empty) and, for 1999-2001, the Fed's H.15 3-month bill (secondary market, discount basis, converted to bond-equivalent: 365 d / (360 - 91 d)), all-series package `rel=H15&filetype=zip` | cash and the benchmark |
| VIX daily close | Cboe, `cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` | the crash filter (V4) |
| Currency ETFs (Invesco CurrencyShares FXA, FXB, FXC, FXE, FXF, FXY; and any other CurrencyShares trust still listed): daily closes and cash distributions; expense ratios and live bid/ask | Nasdaq public API (`api.nasdaq.com/api/quote/<T>/historical`, `/dividends`, `/summary`, `/info`), at least 2 s between requests | which ETFs still trade; ETF reality check (S5); long-only cost check |
| SPY (closes and dividends), BTC-USD daily candles | Nasdaq public API; Coinbase Exchange public candles `api.exchange.coinbase.com/products/BTC-USD/candles` | comparison only (Jan 2017 - Nov 2026) |

FRED is not used (it refuses this network). Raw files go to the scratch folder, one new empty folder per source,
never into the repo, and are deleted at the end.

**Rates used, and when they are known (fixed now).** The OECD publishes month t's 3-month rate a few weeks after
month t ends. A decision made at the end of month m-1 therefore uses **month m-2's** OECD value as the carry signal
(certainly published by then). The interest **earned** during month m is month m-1's OECD value (the rate on a
deposit opened at the end of month m-1 is known when it is opened; the monthly average of m-1 is the nearest
available figure that uses nothing from month m). Rate fill order for a missing month: OECD IR3TIB, then OECD IRSTCI
for the same month, then the last value carried forward for at most 2 months (only expected for the latest months
not yet published); anything else stops the study for an amendment. T-bills: the average of month m-1's daily
13-week coupon-equivalent yields, earned in month m.

## 3. Returns (fixed now)

Month-end = the last ECB business day of the month with a USD rate (a currency missing that day takes its latest
rate within the previous 5 days). **Decision month m** runs from the month-end fixing of m-1 to that of m. S_X = US
dollars per unit of X; i_X = X's 3-month rate as above (decimal a year); rf = the T-bill yield; i_US = the OECD US
3-month rate. All monthly accruals are rate / 12.

- **Deposit return in dollars** (long-only, funded): R_X(m) = (1 + i_X(m-1)/12) x S_X(m)/S_X(m-1) - 1. USD's is
  rf(m-1)/12 (T-bills).
- **Excess return** (unfunded, as a forward priced by covered interest parity): rx_X(m) = S_X(m)/S_X(m-1) x
  (1 + i_X(m-1)/12) / (1 + i_US(m-1)/12) - 1. USD's is 0.
- **Long-short portfolios** hold their capital in T-bills plus an overlay: return = rf(m-1)/12 + sum_X w_X rx_X(m) -
  costs. Weights between month-ends drift with returns; costs use the drifted weights.
- **Signals:** carry rank = i_X(m-2) (USD: i_US(m-2)); momentum = the product of (1 + rx_X) over the 12 decision
  months m-12 .. m-1, minus 1 (USD: 0; needs all 12 months). Ties (expected never) break by ISO code A-Z.

## 4. The rules (k = 5 frozen tests)

| # | Rule | Each month (decided at the month-end fixing of m-1) |
|---|---|---|
| V1 | **Carry, long-only** | Hold the deposits of the 3 highest-rate currencies of the 10, 1/3 each; a USD slot is T-bills |
| V2 | **Carry, long-short** | Long the 3 highest-rate, short the 3 lowest-rate (1/3 each side; a USD slot holds no position), on T-bills |
| V3 | **Momentum, long-short** | Long the 3 with the highest 12-month momentum, short the 3 lowest, as in V2 |
| V4 | **Carry, long-short, with a crash filter** | V2, but no overlay (T-bills only) for month m if the VIX closed above T on the last trading day of m-1 |
| V5 | **Carry + momentum** | Half V2's weights plus half V3's weights (netted), on T-bills |

**Only one setting is chosen on the fit years:** V4's VIX level T from {20, 25, 30}; the default 25 is kept unless
another T has a Sharpe ratio more than 0.02 higher on the fit years. Everything else is fixed here. Momentum's
12-month window is the brief's (not tuned; Menkhoff et al. favoured 1 month, shown only as a description).

## 5. Time split (fixed now)

- **Fit (look and choose): decision months Feb 1999 - Dec 2016** (V3 and V5 from Feb 2000, after 12 months of
  momentum). It holds the 2008 carry crash. `fit.py` cuts every series at the end of decision month Dec 2016 before
  computing anything and writes `frozen.json`, committed before scoring.
- **Scored once: decision months Jan 2017 - Nov 2026** (119 months: 2018's emerging-market sell-off, the March 2020
  crash, 2022's dollar rally, the August 2024 yen unwind). Signals may look back into 2016; returns count only inside
  the period. Each rule starts the period holding its first month's positions (the entry is charged).

## 6. Costs (fixed now, cited)

**Long-only (V1, the equal-weight basket): currency ETFs.** Invesco CurrencyShares trusts hold the currency on
deposit and charge **0.40% a year** (FXA, FXC, FXE, FXF, FXY per Seeking Alpha/AAII listings, 2026; FXB to be checked
on Nasdaq; any other figure there goes in the Amendments before ETF prices are read). Charged on the foreign-currency
share of the money, every month. Trading: **0.05% of the amount traded per side** (buying or selling a currency ETF;
half-spreads of these ETFs are a few hundredths of a percent; checked against Nasdaq's live quotes later, reported
only); the T-bill slot 0.01% per side. Only 6 currencies have such an ETF; NOK, NZD and SEK get the same costs as if
one existed (S5 shows the ETF-only universe and the ETFs' real returns).

**Long-short (V2-V5): a retail FX broker (spot FX/CFD with overnight financing).**
- **Spread, per side, as a share of the amount traded:** EUR, JPY, GBP, CHF, CAD, AUD **0.01%**; NZD **0.025%**;
  SEK **0.05%**; NOK **0.10%**; emerging extension **0.10%**. These are about half of IG's published average spreads
  for each pair against USD over the 12 weeks to May 29, 2020 (a volatile period: EUR/USD 1.13 pips, USD/JPY 1.26,
  GBP/USD 2.38, AUD/USD 1.33, USD/CAD 2.46, USD/CHF 2.29, NZD/USD 2.70, USD/SEK 89, USD/NOK 177, USD/MXN 165, USD/ZAR
  207, USD/PLN 51 points), rounded up. A cross such as AUD/JPY is charged as its two legs against USD.
- **Financing:** **1.0% a year** on the open positions (OANDA's published admin fee on its tom-next funding rate:
  1.00% a year for most pairs, 2.00% for CZK, HUF and ZAR pairs; IG: 0.8% a year). Positions are assumed paired into
  crosses where possible, so the charge is 1.0% x max(long foreign notional, short foreign notional) a year (1.0% a
  year for a full long-short); emerging extension 1.5%. The interest differential itself is in rx.
- **Margin cash** is assumed to earn T-bills (a broker that pays nothing on margin costs the margin share of T-bills;
  stated in the results).
- **Sensitivity S3:** all costs x0 and x2.

The benchmarks: **T-bills, no cost**. The **equal-weight basket** pays the long-only costs.

## 7. Benchmarks and nulls (fixed now)

- **B0 T-bills:** rf(m-1)/12 each month.
- **B1 equal-weight basket:** the 9 foreign deposits, 1/9 each, back to 1/9 every month-end, long-only costs.
- **Random picks (the null):** 10,000 random histories per rule over the scored period. Each month picks currencies
  at random from the 10 with the rule's counts: V1 3 long; V2 and V3 3 long and 3 other short; V4 as V2 in randomly
  placed on-months (the same number of months off as the rule; the null therefore tests both the picks and the
  filter's timing); V5 half of two independent random long-shorts. Every random history is charged **exactly the
  rule's own costs each month**, so turnover gives the rule neither an edge nor a handicap.

## 8. The bar (fixed now)

Each of the 5 rules passes only if, on the scored months and net of all costs, all three hold:

1. Its mean monthly log return is above **T-bills'** with **P_boot < 0.01** (0.05 / k, k = 5);
2. its mean monthly log return is above the **equal-weight basket's** with **P_boot < 0.01**;
3. **P_rand < 0.01**: (1 + the number of random histories with a mean monthly log return at least the rule's) /
   10,001. This is the uncentred position.

**P_boot:** a paired circular block bootstrap of the monthly log-return differences (blocks of 6 months, 10,000
resamples, fixed seed), one-sided and centred on the observed mean difference d: P = (1 + #{d* - d >= d}) / 10,001.
The uncentred share of resamples with d* <= 0 is reported next to it. Verdict for each rule: **pass** or **no
evidence**. Expected false passes over the 5 rules: about 0.05.

## 9. Sensitivities (shown, never tested, never used to change a verdict)

S1 the carry signal from month m-1's rates; S2 the carry signal from BIS policy rates on the last day of m-1; S3
costs x0 and x2; S4 the emerging extension for V1-V3; S5 ETF reality: V1 on the 6 ETF currencies plus USD, computed
returns against the ETFs' actual total returns (price plus distributions), scored months; S6 2 and 4 currencies a
side for V2 and V3; S7 V4 with each T on the scored months; S8 the momentum relation at 1, 3, 6 months (fit years,
description only).

## 10. What gets reported (RESULTS.md, TABLES.md)

- **Fit years:** the relation behind each rule: the average next-month excess return by carry rank (1-10) and by
  momentum rank, with the top-3-minus-bottom-3 gap; all 5 rules and the V4 grid on the fit years.
- **Scored years, once:** each rule's yearly return, $2,000 at the end, volatility, Sharpe, worst fall, the 5 worst
  months (and the crash months by name: Oct 2008 in the fit years, Jan 2015, Mar 2020, Aug 2024), calendar years,
  P values with the uncentred positions, verdicts.
- **Trades a month in plain words**, **taxes in plain words**, what a $700-$2,000 account can actually access (no
  country assumed), the ETF check, comparisons with T-bills, holding SPY, holding BTC, staking SOL (~5% a year in SOL)
  and the memecoin rule (~-5% a trade, as given in the brief; nothing about it is opened).
- If anything passes: a sketch of a forward paper test (proposed only).

## 11. Data checks before any rule's return is computed (`checks.py` -> `checks.json`)

- ECB vs H.10 month-end exchange rates, G10: per currency, the correlation of monthly changes (expected >= 0.98; the
  fixings are about 4 hours apart) and the median absolute gap. **Stop rule:** a currency below 0.98 or with a median
  gap above 0.5 points is investigated and the fix logged before going on.
- OECD rates: coverage of each series Dec 1998 - Oct 2026, every fill used (logged), and the level correlation with
  the BIS policy rate (expected > 0.9). **Stop rule:** a G10 series missing more than 6 months in a row.
- T-bills: H.15 (converted) vs Treasury over 2002-2006, mean absolute gap (expected < 0.05 points).
- VIX: no missing month-ends 1998-2026.

## 12. Conduct

No accounts, logins, keys or payments; public keyless sources only, gently. Nothing about memecoins, pump.fun or the
owner's bot is opened. The fit and the scored run are separate scripts; the scored run is run once (a smoke run on
made-up data checks the code first). Commits: this plan before any data; the checks and `frozen.json` before
scoring; then the results.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 04:07 | Wording: the header said "written 03:45-04:30"; the plan was committed at 03:47 (5b6f1df). | yes |
| Dec 1, 04:07 | **ECB vs H.10 stop rule fired** for GBP (correlation of monthly changes 0.977), CHF (0.979), CAD (0.976) and SEK (0.9797); all four have median gaps of 0.30-0.39 points (under 0.5). Investigation (`checks.json`, `ecb_vs_h10_investigation`): on the same dates the two sources' levels differ by 0.01-0.02% on average (SD 0.33-0.44%), H.10's next-day change is uncorrelated with the ECB's (no date shift), and the largest monthly gaps sit in volatile months (2008-2011, Jul 2016). The gap is the fixings' different times of day, not bad data. The 0.98 threshold was too tight; **no data changed**, the ECB stays the source. | after reading exchange rates for the check; before any rule's return was computed |
| Dec 1, 04:07 | **Nasdaq** answers curl (as the brief says) but not Python's urllib; same User-Agent. Its price history returns only Nov 30, 2016 - Nov 30, 2026 (enough for the scored months), and its dividends endpoint returns no rows, even for SPY. **The ETFs' and SPY's cash distributions come from Yahoo's chart API** (7 requests, 3 s apart); Yahoo's closes match Nasdaq's within 0.1% on 99.96% of days. | after reading only row counts and the two sources' agreement; before any ETF return was computed |
| Dec 1, 04:07 | ETFs that still trade: FXA, FXB, FXC, FXE, FXF, FXY (FXS, FXSG, FXCH: no listing on Nasdaq). Nasdaq shows no expense ratio; FXB's 0.40% confirmed at stockanalysis.com and Weiss Ratings. No change to the costs. | yes (no price read) |
| Dec 1, 04:07 | Rate fills, all by the planned order (`checks.json`): the OECD's 3-month rate starts Apr 2002 for JPY and Jul 1999 for CHF, ends Feb 2026 for GBP, and misses Apr 2020 for USD and 28 scattered months for HUF; those months use the OECD call-money rate. Latest months not yet published are carried forward (1 month). No gaps. The JPY level correlation with the BIS policy rate is 0.84 (rates near zero for most of the period; mean gap 0.13 points); no stop rule applies. | after reading the rates; before any rule's return was computed |
| Dec 1, 04:16 | `common.run` got an `expense` switch for S5 (real ETF returns are already net of the fund's fee); the default is unchanged, so the fit results and frozen choices are unaffected. | yes (before scoring) |
| Dec 1, 04:19 | After the one scored run (04:17-04:18): V1 and V2 showed the same P_rand (0.1852). A code check with two other seeds gave 0.19-0.20 (V1) and 0.17-0.18 (V2): a coincidence. Nothing changed; the reported values are the first run's. | after scoring |
