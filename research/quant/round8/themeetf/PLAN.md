# New "hot theme" ETFs against SPY: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Do newly launched US-listed specialized equity ETFs (one sector, or several industries tied by a
theme: AI, robotics, clean energy, cannabis, blockchain, cybersecurity, space...) do worse than SPY, and worse than
broad ETFs launched in the same months, over the 1, 3 and 5 years after launch, after their fees? Two uses:
(a) the "don't buy the hot theme fund" lesson in dollars; (b) a tradable rule: short new specialized ETFs / long SPY,
judged on launches not used to set it up.

**Background.** Ben-David, Franzoni, Kim and Moussawi, "Competition for Attention in the ETF Space" (Review of
Financial Studies 36(3), 2023; NBER w28369 read for the method): US equity ETFs 2000-2019 from CRSP (delisted funds
included). Specialized = sector + thematic; broad-based = broad index + smart beta. Calendar-time portfolios of ETFs
launched in the previous 5 years: specialized four-factor alpha about -6% a year (-0.50% a month); specialized minus
broad -0.31% a month in raw excess return; "over their first five years, specialized ETFs lose about 30% in
risk-adjusted terms". 30% of their specialized ETFs and 18% of broad ones were delisted by the end of 2019.
Specialized ETFs hold stocks with high pre-launch returns, and those with the highest pre-launch returns did worst.
Their sample ends in 2019, so launches from 2020 on are out of their sample; that is this study's scored period.

Written before any price, return or price-derived number of any ETF in the study was downloaded or looked at. What
was looked at while writing it: formats and counts only (Nasdaq Trader's symbol directory, 5,830 ETFs listed on
Nov 30, 2026; the field names of Nasdaq's ETF summary endpoint, which has "ExpenseRatio"; Nasdaq's ETF screener,
which now returns no rows; stockanalysis.com's monthly history endpoint, which has a raw close "c" and an adjusted
close "a" for the last 10 years, and whose a/c ratio changes in 39 of XLK's 120 months, i.e. it carries dividends;
stockanalysis's dividend endpoint, which shows only the last 20 payments; Yahoo's chart API answers 404 for a closed
ETF tried (POTX); the Internet Archive and etf.com refused this network). By accident, a probe page of
stockanalysis's newest launches showed one day's price change of two leveraged single-stock funds launched in Nov
2026 (outside the sample by every rule below). Changes after this commit go in the Amendments table.

## 1. Rules for this work

Public, keyless sources only, User-Agent "research-script" (no name, email or contact); Nasdaq at most one request
every 2 seconds, stockanalysis.com one every 2.5 seconds, Yahoo one every 5 seconds with a 5-minute wait after any
429. No accounts, logins, keys, payments or trades; nothing is built. Raw downloads go to the session's scratch
folder (`<scratch>/r8themeetf/<source>/`, passed to the scripts as R8THEME_RAW), are never committed, and are deleted
at the end. Nothing here touches the memecoin bot, its data or memecoins: crypto-themed
equity ETFs are studied; crypto asset funds are excluded as non-equity, and joke-coin products are dropped by script
before any list is saved. Fund names that contain an AI firm's or model's name are masked by script ("[x]") before
anything is saved (common.py).

## 2. Data

| What | Source | Span |
|---|---|---|
| ETFs listed today, names, ETF flag | Nasdaq Trader `nasdaqlisted.txt`, `otherlisted.txt` | Nov 30, 2026 |
| ETFs listed earlier (to find closed ones) | git history of the public dataset github.com/datasets/nasdaq-listings: all US listings Jan 10, 2015 (ETF flag); Nasdaq-listed Aug 22, 2018 (ETF flag); Nasdaq-listed monthly Oct 2024 - Nov 2026 (ETF = "ETF" in the name) | |
| Daily split-adjusted closes, volume | Nasdaq `api.nasdaq.com/api/quote/<SYM>/chart?assetclass=etf&fromdate=2007-01-01` | 2007 - Nov 27, 2026 |
| Dividends | stockanalysis.com `/api/symbol/e/<sym>/history?range=10Y&period=Monthly`: the month's dividend factor = (a/c this month) / (a/c last month) | Jan 2017 - Nov 2026 |
| Closed ETFs' prices (with dividends) | Yahoo chart API `query1.finance.yahoo.com/v8/finance/chart/<SYM>?interval=1d&events=div` (adjusted close), only for tickers Nasdaq does not serve | |
| Expense ratios (today's; descriptive only) | Nasdaq `api.nasdaq.com/api/quote/<SYM>/summary?assetclass=etf` | |
| T-bills | US Treasury daily bill rates CSV (13-week, coupon equivalent), `home.treasury.gov/.../daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates` | 2008 - 2026 |
| BTC, SOL (comparison only) | Coinbase Exchange public daily candles | 2020 - 2026 |

**Closed ETFs (survivorship).** A ticker in an older snapshot that is not an ETF listed today is "closed" unless its
name matches a listed ETF's name (then it is a ticker change and dropped as a duplicate). Each closed US-equity
candidate is tried on Nasdaq, then on Yahoo. A series counts only if its first day is on or before the snapshot
date where the ticker was seen and it ends before Nov 2026 (otherwise the ticker was reused). Closed funds launched
and closed between snapshots, and closed NYSE Arca/Cboe funds after 2015, are not in the list at all: the study is
mostly survivors. Reported: closed candidates found, with prices recovered, by group and launch year; the paper's
delisting rates; the direction of the bias (closed funds were usually small and falling, so survivors flatter new
specialized ETFs, which works against finding underperformance and against the short rule).

**Data checks before any return** (checks.json): launches per year by group; Nasdaq's month-end closes against
stockanalysis's raw monthly closes since Dec 2016 (share of fund-months differing by more than 1%); single-day moves
beyond +-40% listed and inspected by price only; funds without dividend data counted. Data rules fixed now: days with
zero volume before the first day with volume are dropped; a lone day that jumps 3x or more and reverses the next day
is dropped as a bad print; a dividend factor month above +10% is set to 0 (counted).

## 3. Definitions

- **Which ETFs (the fixed rule, `classify.py`, frozen in this commit with `lists.csv`).** Names only, case-folded,
  after neutralising sponsor names that contain rule words ("Global X", "U.S. Global", "First Trust"...). Dropped, in
  this order: industry exclusions ("ex-Energy", "fossil fuel free"); leveraged/inverse (2x, 3x, Ultra, Short, Bear,
  Bull, Daily, Leveraged...); option overlays, buffers, hedged funds; crypto asset funds (bitcoin, ether, solana...
  without an equity word such as miners, blockchain, industry, companies); commodity funds (gold, oil, agriculture...
  without an equity word such as miners, producers, exploration, agribusiness); volatility products; bonds, cash,
  currencies, preferreds, convertibles, multi-asset, managed futures, income/yield funds (except "equity income" and
  "dividend income"), target-year funds, ETNs; foreign/global (international, global, world, emerging, developed,
  ex-US, regions, ~60 country names, foreign index names). What is left are US-equity ETFs. **Specialized** if the
  name hits a theme word list (18 thematic groups, tried first: blockchain/crypto equity, cannabis, clean energy,
  EV/battery, AI/robotics, space/drones, cyber, cloud/data/quantum/5G, internet/e-commerce, fintech, gaming/metaverse/
  sports betting, genomics/medtech themes, innovation/disruptive/next-gen, consumer trends/gender, religious values,
  IPO/SPAC/spin-off, water/timber/agribusiness/uranium/rare earths, infrastructure/reshoring) or a sector word list
  (11 sector groups: semiconductors, technology, communications/media, healthcare/biotech, energy, financials, real
  estate, utilities, materials/mining, industrials/transport/defense, consumer). **Broad** otherwise (broad indexes,
  size, style, dividend, factor, equal-weight, broad ESG funds). Actively managed funds are kept (names rarely say
  so): a departure from the paper, which drops them. The paper's "thematic" and "sector" are both "specialized";
  thematic-only results are shown as context. The rule was adjusted on names only (samples of 40-80 names per class
  read, no prices) until this commit. Counts in this commit: 616 specialized and 1,244 broad listed today; 65 and
  129 among closed tickers.
- **Launch** = the first day with volume in the fund's Nasdaq (or Yahoo) series; a series starting before
  2008-01-01 is not a launch in the study (Nasdaq's data begin Jan 3, 2007). Launches 2008-01-01 to 2025-11-28 are
  studied. Entry at the first close (what a buyer can get); a fund with fewer than 20 trading days of prices is
  dropped (counted).
- **Holds**: 252, 756 and 1,260 trading days (1, 3, 5 years) after the first close; SPY's trading days. A hold whose
  end is after Nov 27, 2026 is unfinished and left out of that horizon.
- **Returns**: Nasdaq split-adjusted closes, times each month's dividend factor (section 2) for months from Jan 2017
  on, applied at that month's last trading day. Before 2017 no fund has dividends here, SPY included, so every
  comparison in a month uses the same definition; this flatters funds that yield less than SPY (specialized ones,
  typically), so it works against finding underperformance in the fit years. A fund without stockanalysis data is
  price-only (counted). Closed funds: Yahoo's adjusted closes; after the last price the money earns T-bills until the
  hold ends (a closing ETF pays out its NAV).
- **Excess return** (per launch) = fund's net return - SPY's return over exactly the same days. **Gap** = - excess
  (positive = the fund lost to SPY).
- **Costs**: the fund's fee is already inside its price. Trading: 0.25% a side for the new fund (thin new ETFs have
  wide spreads), 0.02% a side for SPY. Stress (shown, not a verdict): 0.50% a side.
- **Theme run-up** (for T3): for a specialized launch in month L, the mean over the other ETFs of the same group
  (classify.py) that have prices for the whole 12 months to the end of month L-1 of (their 12-month return - SPY's
  12-month return), same return definition. Fewer than 1 such ETF: unknown (left out of T3, counted).
- **Borrow cost for shorts (T4)**: 3% a year, charged monthly on the short side. Typical lending fees: most US
  stocks cost under 1% a year to borrow ("general collateral", about 0.2-0.3%), "specials" average several percent
  (D'Avolio 2002, "The market for borrowing stock", Journal of Financial Economics 66). Small, new ETFs are often
  hard to borrow or not available at all for a small account. Stress: 0.5% and 10% a year (shown, not a verdict).
  Short-side trading 0.25% a side on entry and exit; short rebates and margin interest ignored (a small account
  usually gets no rebate).

## 4. The tests (k = 4)

| # | What | Statistic |
|---|---|---|
| T1 | All specialized launches, 12-month hold | mean gap vs SPY |
| T2 | All specialized launches, 36-month hold | mean gap vs SPY |
| T3 | "Hottest theme" specialized launches: theme run-up at or above X, 12-month hold | mean gap vs SPY |
| T4 | Tradable rule: each month, short (equal weights) every specialized ETF in months 1-36 after its launch month, long SPY with the same money, 3% borrow | mean monthly return of the long-short |

X is the 67th percentile (top third) of the known theme run-ups of the fit-period specialized launches, written to
frozen.json and committed before any scored return is computed. That is the only thing fitted.

Context, no verdict (reported in full): 5-year holds; sector-only and thematic-only subsets; broad launches (the
control: their gap vs SPY at 1, 3, 5 years); the event-time path (months 1-60 after launch, mean of fund value /
SPY value) for specialized and broad, fit period first; cost and borrow stresses; median outcomes.

## 5. Nulls

1. **SPY** over exactly the same days (with dividends from 2017, none before, as above).
2. **Broad ETFs launched in the same months.** For each specialized launch in month L, one broad launch drawn at
   random from month L (if none: from the nearest month within 3 months on either side with one; if none: dropped
   from the null, counted), with its own hold and costs; the null mean is the mean gap of the drawn broad launches.
   10,000 draws (seed 20261201). **Uncentred position** = the share of draws whose mean gap is at least the
   specialized mean gap. For T4, the same portfolio built from the drawn broad launches (10,000 draws); position =
   share of draws whose mean monthly long-short return is at least T4's.

## 6. The bar and the time split

- **Fit launches**: 2008-01-01 to 2019-12-31 (about two thirds of the 2008-2025 launch span). Used only to set X;
  every number is reported on them first.
- **Scored launches**, scored once: 2020-01-01 to 2025-11-28 (12-month holds need a launch by about Nov 27, 2025;
  36-month holds by Nov 2023). T4's months: Feb 2020 - Nov 2026, holding only scored launches.
- **Per-launch P**: a moving-block bootstrap over calendar months of launch (months without launches included;
  blocks of 12 months; 10,000 resamples; seed 20261201); P = the share of resampled mean gaps at or below 0.
- **Calendar-time P** (overlapping holds need a portfolio-level test): each month, the equal-weight mean over open
  positions (months 1-H after the launch month; H = 12 or 36) of (SPY's month return - the fund's month return,
  dividends as above); P = the share of 10,000 circular block bootstrap means (6-month blocks) at or below 0.
- **T1-T3 pass** only if all hold: mean gap > 0 with per-launch P < 0.05/4 = 0.0125; calendar-time mean > 0 with
  P < 0.0125; uncentred position against the broad-launch null < 0.0125 (they lost to SPY by more than broad
  launches of the same months did, beyond luck).
- **T4 passes** only if its mean monthly return after borrow and costs is > 0 with calendar-time P < 0.0125 AND its
  uncentred position against the broad-launch null portfolios is < 0.0125.
- If none passes, the tradable answer is no. Use (a), the lesson, is reported in dollars either way.
- **Self-test before scoring** (selftest.py, synthetic data with the real launch calendar): the bar must reject far
  less than 1.25% of no-effect samples per test and find a planted -6%-a-year gap most of the time.

## 7. What gets reported

1. Launches a year by group (specialized: sector, thematic; broad), fit and scored; closed tickers found and
   recovered.
2. The average path after launch vs SPY (months 1-60), specialized vs broad, fit period first.
3. The four frozen tests on the scored launches, once; with the fit-period values beside them.
4. Dollars: $2,000 in a typical (median) and average new specialized ETF vs SPY after 1, 3, 5 years; T4's $2,000
   account; the comparison with T-bills, holding SPY, BTC, staked SOL (~5% a year) and the memecoin rule (about -5%
   a trade, from the brief).
5. Famous examples, fixed now: ARKK, ARKG, ARKW, ARKQ, ARKF, ARKX, BOTZ, ROBO, AIQ, MJ, MSOS, YOLO, BLOK, BITQ, METV,
   HERO, ESPO, BETZ, UFO, TAN, ICLN, PBW, QCLN, LIT, DRIV, IPO, HACK, CIBR, SKYY, CLOU, WCLD, FINX, IBUY, ONLN, SOCL,
   JETS, BUZZ, CHAT, BUG, URA: launch date, return after 1/3/5 years and to Nov 2026 vs SPY over the same days
   (whether or not the sample rule keeps them; those launched before 2008 shown from Jan 2008 only if at all).
6. Expense ratios (today's) by group: why fees cannot explain a large gap.
7. What it would take in practice with $700-$2,000; honesty (tests, what was seen when); limits; sources; files.
8. If something passes: a sketch of a forward paper test, proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Dec 1 ~04:20 | **1. Self-test result (no change to the bar).** selftest.py, synthetic data only: with no effect the full bar passed T1 in 0.7% and T2 in 0.7% of 300 samples, T4's calendar condition in 0.3% (the per-launch P alone gave false alarms in 8% and 20%: overlapping holds, as in the IPO study, which is why the calendar-time condition is in the bar). A planted -6% a year was found only 19-24% of the time (T4: 11%), a planted -12% a year 66-71% (T4: 49%). So the section 6 hope ("most of the time" at -6%) does not hold: the scored period (about 6 years of launches) can only reliably detect a gap of roughly 10% a year or more. A -12% scenario was added to selftest.py to show this. The broad-launch "null position" alone is not a calibrated test (it fails about 40% of no-effect samples); it is one of the AND conditions. | Yes: synthetic data only. |
| Dec 1 ~04:20 | **2. Expense ratios on a sample.** To keep Nasdaq's pace, today's expense ratios are fetched for every specialized launch 2008-2025 still listed, a random 250 broad launches (seed 20261201) and the famous examples, not for every sample ETF (fetch_er.py). Descriptive only. | Yes. |
| Dec 1 ~04:25 | **4. Reused tickers.** A price series with a gap of more than 60 calendar days without any price is cut, and only the part after the last such gap is used (the ticker was reused, or the fund relaunched); counted in checks.json. Decided after a smoke run of the code on the first 10% of downloads that printed only counts and field names. | Yes: no return was looked at. |
| Dec 1 ~05:20 | **5. Expense ratios from stockanalysis.com, not Nasdaq.** Nasdaq's ETF summary returns "N/A" for the expense ratio (and AUM) of every fund tried, so today's expense ratios come from stockanalysis.com's fund pages (`stockanalysis.com/etf/<sym>/`, field expenseRatio), same sample as amendment 2. Descriptive only. | Yes: only expense ratios (all "N/A") had been read. |
| Dec 1 ~05:40 | **6. Name-rule gaps found by the data checks.** The checks' list of one-day moves beyond 40% showed two crypto coin trusts counted as broad because Nasdaq Trader gives them generic names ("Common Shares of Beneficial Interest", "The Zcash ETF Shares"). A search of all "broad" names for non-fund or coin words found 11 more misfits. Rule additions (names only): "zcash", "beneficial interest", "common units", "interest rate", "Bitwise 10" -> excluded; "STKd" (stacked 2x funds) -> leveraged; "Int'l" -> foreign; "onchain" -> blockchain theme; "supply chain" -> infrastructure theme; "networking" -> tech sector. 13 funds changed class (BITW, ZCSH, CMBO, CTWO, APED, LAYS, SPCY, ZIPP, QXUS, BTGD excluded or re-labelled; NODE, SUPP, PXQ specialized). | Yes for returns: only dates of large one-day moves (checks.json) had been seen; no hold or portfolio return of any fund had been computed. |
| Dec 1 ~06:10 | **7. After the single scoring run (cannot make anything pass).** (a) A code slip: the calendar-time condition of T1-T3 charged the 0.25% entry/exit costs with the short seller's sign (they lowered the holder's gap instead of raising it). The holder's version moves the monthly gaps by +0.01 to +0.10 points (T1 +0.24% a month, P 0.30; T2 0.00%, P 0.50; T3 +0.72%, P 0.12; extra.json); no verdict changes, because every test also fails its per-launch P (0.03-0.15 against 0.0125). results.json keeps the scored run as it was. (b) extra.py added (descriptive): the calendar-time condition weights each month equally, so thin months (early 2020: 1-10 open funds) count as much as crowded ones (2022: 100+); for T2's launches the launch-weighted average monthly gap is +0.35% a month against -0.22% calendar-weighted. Also volatility, results by launch year, the 2021 thematic cohort. | No: after scoring. |
| Dec 1 ~04:20 | **3. Last price day.** The Nasdaq request runs to Nov 30, 2026 (a trading day), so holds and the comparisons end on the last day served, not Nov 27. | Yes. |
