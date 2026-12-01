# Month-of-year folklore on BTC, ETH, SOL and SPY: the plan, fixed before any return was computed (Dec 1, 2026)

**Question.** Do the month-of-year sayings a beginner hears all the time ("sell in May and go away", "Uptober",
"avoid September", the Halloween indicator, the Santa Claus rally and the January effect) beat simply holding, on
return AND on risk, after costs, on years that were not used to choose anything? Hold the asset only in the "good"
months as the saying states them; otherwise sit in T-bills.

Written 01:50-02:15 UTC, Dec 1, 2026, before any price history was downloaded. Probing which sources answer showed
only HTTP status codes and the shape of Nasdaq's JSON (field names, the five newest dates, 2,513 rows on offer); no
price or return was read. Anything changed later goes in the Amendments table at the end, with the time and whether
it was decided before any of its data was read.

Long only, no leverage, 100% of the money in the asset or 100% in T-bills. Nothing is built or traded.

## 1. The rules, as the folklore states them (nothing is fitted)

Switches happen at a month's last close (crypto: the 00:00 UTC daily close that ends the month on Binance; SPY: the
close of the month's last trading day). "In" = hold the asset; "out" = T-bills (section 4).

| # | Test | Asset(s) | In | Out | Switches a year | Source of the rule |
|---|---|---|---|---|---|---|
| T1 | **Crypto "sell in May and go away"** | BTC, ETH, SOL | Nov 1 - Apr 30 (buy at the Oct 31 close) | May 1 - Oct 31 (sell at the Apr 30 close) | 2 | The adage's classic window (out May to October, "come back on Halloween"), as defined in Bouman & Jacobsen (2002); applied to bitcoin by CoinDesk (A. Dragosch, "'Sell in May and Go Away': The Seasonality of Crypto-asset Returns", May 1, 2024: the saying "seems to apply to Bitcoin's return profile as well") and debated by CoinDesk ("Bitcoin Immune to 'Sell in May' Adage if History Is Guide", May 2, 2022) |
| T2 | **Crypto "Uptober + Q4"** | BTC, ETH, SOL | Oct 1 - Dec 31 (buy at the Sep 30 close) | Jan 1 - Sep 30 (sell at the Dec 31 close) | 2 | Decrypt ("'Uptober' Is Nearly Upon Us", Sep 30, 2025: "Uptober stems from Bitcoin having a green October for nine out of the past 10 years"); ForkLog ("Analysts elucidate the pattern of seasonal rallies in Q4", Oct 1, 2025, quoting CryptoQuant: "Bitcoin shows pronounced seasonality in Q4", "a structural year-end rally"; October "a flashpoint for a broader bullish phase in the fourth quarter"); Kitco ("JPMorgan predicts bullish 'Uptober' as Bitcoin begins Q4 rally", Oct 7, 2024) |
| T3 | **Crypto "avoid September"** | BTC, ETH, SOL | the other 11 months | Sep 1 - Sep 30 (sell at the Aug 31 close, buy back at the Sep 30 close) | 2 | CryptoSlate ("Research: September is historically the worst month for BTC since 2013", Sep 3, 2022: "the worst-performing month on record for the crypto asset since 2013"; investors "usually exit their market positions in September"); Decrypt ("Bitcoin Usually Suffers in September", 2024; "Rektember") |
| T4 | **SPY Halloween ("sell in May")** | SPY | Nov 1 - Apr 30 | May 1 - Oct 31, in T-bills | 2 | Bouman, S. and Jacobsen, B. (2002), "The Halloween Indicator, 'Sell in May and Go Away': Another Puzzle", *American Economic Review* 92(5): 1618-1635 (their strategy: the market November-April, the risk-free rate May-October) |
| T5 | **SPY year-end window (Santa Claus rally + January effect)** | SPY | from the close of December's 6th-to-last trading day (so the last 5 trading days of December are held) to the close of January's last trading day | the rest of the year, in T-bills | 2 | Santa Claus rally: Yale Hirsch, *Stock Trader's Almanac* (1972): "the last five trading days of the year and the first two of the New Year". January effect: Rozeff, M. and Kinney, W. (1976), "Capital market seasonality: The case of stock returns", *Journal of Financial Economics* 3(4): 379-402 (earlier: Wachtel, 1942, *Journal of Business* 15(2)). The window joins the two: Hirsch's 7 days plus the rest of January |

**k = 5 tests.** A crypto test (T1-T3) passes only if it clears the bar (section 6) on **each** of BTC, ETH and SOL
separately (all three must pass; this is stricter than one test, so no extra correction is needed). T4 and T5 are
scored on SPY.

**Reported too, without a verdict (not among the 5 tests):**
- **F1, "best 6 months", fitted on early years.** Crypto: on Coin Metrics' BTC PriceUSD month-end prices, Aug 2010
  (the first full month) to Nov 2021, the 6 calendar months with the highest average log return; then held in those
  6 months (T-bills otherwise) on BTC, ETH and SOL in the scored years. Stocks: the same on Ken French's US market
  return (Mkt-RF + RF), Jul 1926 - Oct 2002 (before the Halloween paper); applied to SPY Nov 2002 - Oct 2026. The
  same statistics as the tests are shown; if it ever cleared the bar it would only earn a new registered test.
- **Single windows, to answer "is it real?":** SPY Santa window only (Hirsch's 7 trading days); SPY January only;
  crypto October only ("Uptober" alone). Each with the share of years it was up and its average, against an average
  window of the same length.
- **All 12 placements of each contiguous window** (T1 to T4 and F1's crypto window if contiguous): the same window
  shifted by 1 to 11 months, ranked by net return. Shown as context: 12 placements can't give a P below 1/12.
- **Is there any month pattern at all?** Per asset: the calendar-month averages of the early years against those of
  the scored years (correlation), and a test that all 12 calendar months have the same mean (Kruskal-Wallis).

## 2. Data (public, keyless, about one request a second, User-Agent "research-script/1.0")

| What | Source | Span |
|---|---|---|
| BTCUSDT, ETHUSDT, SOLUSDT daily candles (UTC days) | data.binance.vision, `data/spot/monthly/klines/<SYM>/1d/` to Oct 2026, plus the daily folder for Nov 1-30, 2026 | BTC, ETH from 2017-08-17; SOL from 2020-08-11; to 2026-11-30 |
| BTC, ETH (and SOL, a check only) before Binance: daily PriceUSD | Coin Metrics community API, `community-api.coinmetrics.io/v4/timeseries/asset-metrics?metrics=PriceUSD&frequency=1d` | BTC from 2010-07-18; ETH from 2015-08 |
| US stock market, long history | Ken French data library, `F-F_Research_Data_Factors_CSV.zip` (monthly) and `..._daily_CSV.zip` (daily): Mkt-RF + RF = the value-weighted US market's total return; RF = 1-month T-bill | 1926-07 to its last month (2026, probably Sep or Oct) |
| SPY daily close, open, and dividends (ex-date, amount) | Yahoo chart API, one request: `query1.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2=<now>&interval=1d&events=div,split` | 1993-01-29 to 2026-11-30 |
| SPY second source | Nasdaq public API, `api.nasdaq.com/api/quote/SPY/historical?assetclass=etf&fromdate=..&limit=..` (about 10 years) and `.../SPY/dividends?assetclass=etf` | ~2016-12 to 2026-11 |
| T-bills after Ken French's last month, and a check | US Treasury, daily bill rates CSV, `home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&...&_format=csv` (4-week coupon-equivalent rate) | 2016-2026 |

Raw files go to `/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8months/<source>/`
(each source its own new, empty folder), never the repo, and are deleted at the end. Yahoo is used once (one
request), as it is shared and rate-limited. FRED refuses this network and is not used.

**Series built (fixed now):**
- Crypto month-end close = the close of the month's last UTC day on Binance. Monthly return = close / previous
  month-end close - 1. Daily paths (for the worst fall) use the daily closes.
- SPY daily total return = (close + dividend on that ex-date) / previous close - 1 (Yahoo's close is split-adjusted;
  SPY never split). Monthly = the product over the month's trading days.
- Ken French market = Mkt-RF + RF (monthly and daily, % / 100).
- T-bill (cash) monthly return = Ken French's RF for that month; for months after its last month, the Treasury's
  4-week bill coupon-equivalent rate on the previous month's last business day / 12. Daily cash (for daily paths and
  the T5 window) = the month's cash return spread evenly over the month's days (UTC days for crypto, SPY trading
  days for SPY).

**Checks, on prices only, before scoring (`checks.json`); data rules fixed now:**
- Binance: missing days counted per coin. If more than 0.5% of days in the scored period are missing, stop and
  investigate. A month whose last day is missing uses the latest close before it (flagged).
- Binance vs Coin Metrics month-end prices (BTC, ETH, SOL): within 1% on at least 99% of common months (USDT vs USD),
  else stop, find out why and log the fix as an amendment.
- Yahoo vs Nasdaq SPY closes on common days: within 0.05% on at least 99% of days; dividends: the same ex-dates and
  amounts (within 0.5%) on at least 95% of common ex-dates. Same stop rule.
- Ken French RF vs the Treasury 4-week rate on overlapping months; Ken French market vs SPY monthly returns
  (correlation, average gap): reported, no stop rule (they are different things: all US stocks vs the S&P 500).

## 3. Periods (fixed now)

| Test | Scored once (the verdict) | Context, no verdict |
|---|---|---|
| T1-T3, F1 crypto | **Dec 1, 2021 - Nov 30, 2026** (60 months; 5 of each calendar month: 5 Octobers, 5 Septembers) on BTC, ETH and SOL | Binance BTC, ETH Sep 2017 - Nov 2021, SOL Sep 2020 - Nov 2021; Coin Metrics BTC Aug 2010 - Nov 2021 and ETH Sep 2015 - Nov 2021 |
| T4 Halloween, F1 stocks | **Nov 1, 2002 - Oct 31, 2026** on SPY (24 full Halloween years, all after the paper's Dec 2002 issue; its US sample ended in 1998) | SPY Feb 1993 - Oct 2002; Ken French market Jul 1926 - Oct 2002 (before publication) and Nov 2002 - its last month |
| T5 year-end window | **Feb 1, 1993 - Nov 30, 2026** on SPY (all after Hirsch 1972 and Rozeff & Kinney 1976; 33 windows, Dec 1993/Jan 1994 to Dec 2025/Jan 2026) | Ken French daily market Jul 1926 - Dec 1971 (before Hirsch) and Jan 1977 - Jan 1993 (after publication, before SPY) |

Crypto has very few years: in the scored period every calendar month appears 5 times; the whole Binance era has
10 Octobers for BTC and ETH (2017-2026) and 7 for SOL (2020-2026); Coin Metrics takes BTC back to 17 Octobers
(2010-2026) and ETH to 12. Every result is reported with how many years it rests on.

## 4. Costs and cash (fixed now)

- **Crypto: 0.10% exchange fee + 0.05% slippage = 0.15% a side.** **SPY: 0.02% + 0.01% slippage = 0.03% a side.**
  Charged at every switch (out = a sale, in = a purchase). Holding pays one purchase at the start; a rule pays a
  purchase at the start only if its first month is "in". Nothing is charged at the end (both are valued at the last
  close). The T1-T5 rules switch twice a year; F1 pays for however many switches its months need.
- **Cash = T-bills** (section 2) for every rule, crypto included (a T-bill fund or a stablecoin paying about the same).
  Sensitivity: crypto cash at 0% (stablecoins idle on an exchange).

## 5. Benchmarks and nulls

- **Holding** the same asset over the same period (SPY with dividends; BTC, ETH, SOL unstaked) is the bar's
  benchmark. Also shown, not tested: staked SOL (holding SOL plus ~5% a year), holding SPY, BTC and SOL side by side,
  and the memecoin rule (about -5% a trade, a number from the project's earlier work; nothing about it is read here).
- **Random months (the null, uncentred):** 10,000 random paths per test and asset. Each keeps the rule's own "in"
  stretches (the same number of stretches with the same lengths: months for T1-T4, trading days for T5) and puts
  them at random non-overlapping places in the scored period, in a random order, with the "out" time split among
  the gaps at random (uniformly over all splits). So time in the market is the same and the number of switches the
  same (a stretch cut by the period's edge may gain a switch when moved inside; every random path pays for its own
  switches). P_rand = (1 + #{random paths with a net total return >= the rule's}) / 10,001: the share of random
  placements at least as good.

## 6. The bar (fixed now)

Level: **P < 0.05 / 5 = 0.01.** A test passes on an asset only if all three hold on the scored period:
1. **More money than holding:** yearly growth (CAGR, net) above holding's. P_ret from a paired circular block
   bootstrap of the monthly net returns of rule and holding (blocks of 12 consecutive months, which holds each
   calendar month once per block; 10,000 resamples; one-sided, centred: P = (1 + #{d* - d >= d}) / 10,001).
2. **Better Sharpe than holding:** monthly mean over standard deviation of the return above T-bills, times sqrt(12);
   P_sharpe by the same bootstrap.
3. **Beats random months:** P_rand (section 5) < 0.01.

The test's P is the largest of the three (for T1-T3, the largest over the three coins). Verdicts: **"passes"** or
**"no evidence"**, stated in money. Seeds are fixed in the code.

Sensitivities (no verdict): zero costs; crypto cash at 0%; bootstrap blocks of 1 and 3 months, and whole years
aligned to the rule's own year (e.g. Nov-Oct for T1/T4); the context periods.

## 7. What gets reported (RESULTS.md, TABLES.md, results.json)

- **Average return by calendar month** for BTC, ETH, SOL, SPY and the Ken French market: mean, median, share of
  years up and **how many years each average rests on**, for the longest history, the early years and the scored
  years separately; plainly how few Octobers and Septembers crypto has had.
- Per test and asset: net CAGR and total return, **$2,000 at the start becomes ...** (rule, holding, random months'
  median), Sharpe, worst fall (from daily closes, % and dollars on $2,000), time in cash, switches and their cost,
  P_ret, P_sharpe, P_rand, the verdict; the rank among the 12 placements; the context periods.
- The comparison with holding SPY, BTC and SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade); what
  it takes in practice with $700-$2,000 (no country assumed).
- If something passes: a forward paper test is sketched (what to record, how long, the bar); nothing is built.

## 8. Order of work and commits

1. This plan (commit, before any data). 2. `fetch.py` downloads; `checks.py` writes `checks.json` (prices, and
the source-agreement checks of section 2). 3. `selftest.py`: the month logic, switches and costs, the T5 window
dates, the random placement (keeps the stretches and time in the market) and the bootstrap, on synthetic data.
4. `fit.py` cuts the data at Nov 30, 2021 (crypto) and Oct 31, 2002 (Ken French) before computing anything and picks
F1's months; `frozen.json` records every choice and the code's hash (commit before scoring). 5. `score.py` runs
once on the scored periods (and the context periods) and writes `results.json`; `report.py` writes `TABLES.md`;
RESULTS.md (commit).

**Known before starting.** From general knowledge: the big crypto falls (2018, 2022), BTC's new highs in 2021, 2024
and 2025; SPY's falls in 2000-02, 2008, 2020 and 2022; that earlier rounds here found nothing that beats holding
after costs (their "The answer" sections were read). While finding the sources above, search snippets showed some
scored-period facts: BTC rose in the Septembers of 2023, 2024 and 2025 ("breaks red September streak third year";
+7.3% in Sep 2024), had a red October in 2025 ("first red October in seven years") and a Q4 2025 fall of about 23%,
and was up about 8% partway through Sep 2026. None of this can change a rule here: every rule is the saying as
published, and the scored years are fixed above.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 01:59 | **Download method, not a plan change.** Nasdaq's API answered `curl` but refused Python's urllib (HTTP 403) with the same User-Agent; `fetch.py` now calls curl for Nasdaq (as the brief suggested). | Yes. |
| Dec 1, 02:00 | **Dividend check source.** Nasdaq's dividend endpoint lists no SPY dividends (0 rows), and its history covers only about the last 10 years. The dividend check is replaced by stockanalysis.com's public history API (`/api/symbol/e/spy/history?range=10Y&period=Daily`, one request; it returns Dec 2021 - Nov 2026 with an adjusted close): Yahoo's monthly total return (close + dividends) must agree with stockanalysis's adjusted-close monthly return within 0.05 points on at least 95% of common months, else stop. Nasdaq closes are still the price check. | Yes: only the files' structure (field names, row counts, first and last dates) had been looked at. |
| Dec 1, 02:06 | **Clarification.** "Whole years aligned to the rule's own year" (a sensitivity) = 12-month groups starting in the month the rule's "in" stretch starts: T1 and T4 November, T2 October, T3 October (the month after the one out), T5 December, F1 January. | Yes. |
| Dec 1, 02:06 | **F1 picked (`fit.py`, early years only).** Crypto (BTC, Coin Metrics, Aug 2010 - Nov 2021, 136 months): Feb, Apr, May, Oct, Nov, Dec. Stocks (Ken French, Jul 1926 - Oct 2002, 916 months): Jan, Jun, Jul, Aug, Nov, Dec. Ken French's files end in Sep 2026, so Oct and Nov 2026 cash comes from the Treasury's 4-week rate, as planned. | Yes for the scored years; the fit years were read to pick the months, as planned. |
| Dec 1, 02:09 | **Data rule triggered (Binance vs Coin Metrics), investigated, method unchanged.** Month-end prices agreed within 1% on 92.9% (BTC), 93.8% (ETH) and 93.4% (SOL) of months, under the 99% asked. Cause: the two prices are not the same thing. Coin Metrics' PriceUSD is a cross-exchange US-dollar reference rate; Binance's close is the last USDT trade at 00:00 UTC. They are aligned on the same instant (median gap 0.13%; shifting Coin Metrics a day either way gives 1.5%), with no bias (median signed gap -0.005% to +0.003%), but they differ by over 1% on volatile days (16-19% of the 10% most volatile days against 3-6% of calm days) and in 2017-2019, when USDT traded off $1 and markets were thinner (BTC: 31% of days in 2017, 23% in 2018, 10% in 2019, 0-0.3% since 2023). Monthly returns of the two sources: correlation 0.9994-0.9999, mean absolute difference 0.4-0.5 points, mean difference -0.01 to -0.09 points. Decision: as planned, the scored years use Binance only; Coin Metrics stays for the context years and F1's fit. Every other check passed (SPY: Yahoo vs Nasdaq closes within 0.05% on 99.96% of 2,513 days; total return vs stockanalysis within 0.05 points on 60 of 60 months; no Binance day missing). | Yes: prices and the two sources' monthly returns only; no rule's return computed. |
