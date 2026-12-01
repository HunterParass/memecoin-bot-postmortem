# New "hot theme" ETFs against SPY: results (Dec 1, 2026)

## The answer

1. **New theme funds usually lost to SPY, but 0 of the 4 tests passed.** The bar was P < 0.0125. 212 new sector
   and theme ETFs launched in 2020-2025 made **+11% in their first year; SPY made +15%** over the same days. After
   3 years: **+36% against +52%**. That gap is within luck, and new "plain" ETFs launched in the same months lagged
   SPY just as much (16-17 points over 3 years).
2. **The lesson in dollars.** $2,000 in a typical (median) new *theme* fund launched in 2020-2023 was **$2,219 three
   years later. In SPY it was $2,959.** 41% of them lost money and only 22% beat SPY. $2,000 split across all 28
   theme funds launched in the 2021 hype became **$1,589** after 3 years; in SPY it became **$2,669**.
3. **Famous names:** cannabis MSOS turned $2,000 into **$279** and YOLO into $221. Solar TAN made $297, and BITQ
   (crypto stocks) made $1,387, against $3,892 in SPY. ARKK fell 81% from its top and still trails SPY ($7,602
   against $8,468 since 2014). Only 9 of 40 famous theme funds beat SPY from launch to now.
4. **The "hottest" themes did worst, but not beyond luck.** These are funds launched after their theme's ETFs had
   beaten SPY by 6% or more in the year before. In their first year they made **+1% against SPY's +13%** (P 0.03:
   close, not under 0.0125). In 2008-2019 the same kind of fund slightly *beat* SPY.
5. **Shorting them is not a trade.** "Short every new theme fund, own SPY" turned **$2,000 into $1,501** (2020-2026,
   3% a year borrow fee). These funds swing about twice as hard as SPY (24% a year against 13%). Those swings eat a
   holder's money, but a short seller does not collect that loss. Small new ETFs are also often impossible to borrow.

**What it means for the owner.** "Buy the hot new theme fund" is the IPO lesson again. The typical one trailed
SPY, and many famous ones fell 50-95% from their peak. Funds tend to launch after a theme has already run up.
This study could not prove theme funds are worse than *other* new funds, and the shortfall is not a reliable
trade. That still leaves the answer: hold a cheap, broad index fund like SPY, and skip theme funds. Like the memecoin rule (about -5% a trade),
the typical hot theme fund loses money compared with the simple choice.

**Next action for you: none.**

## How it was done

- **The plan came first.** PLAN.md was committed with the ETF list (commit 08c0849) before any price was downloaded.
  It fixed the question, the data, the name rule, the costs, the 4 tests, the nulls, the time split and the bar.
  Seven amendments follow in PLAN.md, each with its time and whether it came before any of its data was read. Six
  did. The seventh came after scoring and cannot make anything pass.
- **Which funds.** The starting list was every ETF listed in the US on Nov 30, 2026: 5,830 ETFs from Nasdaq
  Trader's symbol directory. ETF tickers from older listings were added to find closed funds: all US listings in
  Jan 2015, and Nasdaq listings in Aug 2018 and monthly from Oct 2024 to Nov 2026 (git history of the public
  datasets/nasdaq-listings). A fixed name rule (classify.py) kept US-equity ETFs and split them as Ben-David,
  Franzoni, Kim and Moussawi (2023) do. **Specialized** means one sector (tech, energy, banks...) or several
  industries tied by a theme (AI, robotics, clean energy, cannabis, blockchain, cyber, space, gaming...). **Broad**
  means broad indexes and smart beta (size, value, growth, dividend, factor, broad ESG). Bonds, commodities, crypto
  coin funds, leveraged and inverse funds, option and buffer funds, and foreign or global funds were dropped.
  Actively managed funds were kept; the paper drops them, but names rarely say so. So ARK's funds are in.
- **Launch** = the fund's first trading day in Nasdaq's daily prices, which start in 2007. Launches from Jan 2008
  to Nov 2025 were studied: 379 specialized (219 theme, 160 sector) and 847 broad.
- **Prices and costs.** Nasdaq's daily closes (split-adjusted). Dividends come from stockanalysis.com's adjusted
  monthly closes from Jan 2017 on. Before 2017 no fund gets dividends, SPY included, which slightly flatters
  low-yield funds. ETF prices are already after the fund's yearly fee. Trading costs were 0.25% a side for the new
  fund (thin, wide spreads) and 0.02% for SPY. A closed fund pays out its last price; the money then earns T-bills.
- **The 4 tests (k = 4, bar P < 0.05/4 = 0.0125):**
  - T1: all specialized launches, held 12 months.
  - T2: the same, held 36 months.
  - T3: the "hottest themes", held 12 months. In the 12 months before launch, older ETFs of the same theme beat SPY
    by at least X. X = +6.0%, the top third of 2008-2019 launches, frozen before scoring (commit 5aecc2e).
  - T4: the tradable rule. Each month, short every specialized ETF in its first 36 months (equal weights) and own
    SPY, paying 3% a year to borrow (D'Avolio 2002: most stocks cost under 1% a year to borrow, hard-to-borrow ones
    several percent).
  - T1-T3 pass only if all three conditions hold. (1) The gap to SPY is above 0 with P < 0.0125 per launch, using a
    block bootstrap over launch months. (2) The same holds month by month, in a calendar-time portfolio. (3) They
    lost more than random broad ETFs launched in the same months (uncentred position < 0.0125).
  - T4 passes only if its average month is above 0 with P < 0.0125 and it beats the same short built from broad
    launches.
- **Time split.** Fit launches were 2008-2019; only X was set there. Scored launches were Jan 2020 - Nov 2025, the
  years after the paper's sample. They were scored once (score.py; results.json).
- **Self-test first** (synthetic data, selftest.json). With no real effect the full bar passed under 1% of the time,
  but it found a planted -6% a year only about 1 time in 5, and a planted -12% a year 2 times in 3. Six years of
  launches can only reliably detect a large gap.

## Results

Full tables are in TABLES.md. Gap = SPY's return minus the fund's over the same days; positive means the new fund
lost. Holds start at the first close. All figures include 0.25% a side trading costs.

**The four tests, scored launches (Jan 2020 - Nov 2025)**

| test | launches | fund | SPY | gap | P per launch | broad launches' gap | null position | month by month | P | passes |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 all specialized, 1 year | 212 | +11.0% | +14.8% | +3.7 pts | 0.13 | +3.6 pts | 0.41 | +0.14% a month | 0.38 | no |
| T2 all specialized, 3 years | 125 | +36.5% | +51.9% | +15.5 pts | 0.15 | +16.0 pts | 0.61 | -0.05% | 0.54 | no |
| T3 hottest themes, 1 year | 62 | +1.3% | +13.1% | **+11.8 pts** | 0.029 | +3.8 pts | 0.000 | +0.62% | 0.15 | no |
| T4 short new specialized / own SPY | ~78 open a month, 82 months | | | | | | 0.98 | **-0.30% a month** | 0.74 | no |

- The same four on the fit launches (2008-2019, seen before scoring): T1 gap +0.4 points, T2 +4.9, T3 -1.6 (the hot
  ones beat SPY). T4 made -0.04% a month. Nothing came close.
- T3 was the only near-miss. Its per-launch P is 0.029, and it beat the broad-launch null clearly (no random set of
  broad launches did as badly). But month by month P was 0.15, and in the fit years the same rule had no gap.
- **Month-by-month numbers disagree with per-launch numbers (amendment 7).** The calendar-time portfolio weights
  every month equally. Thin months (early 2020, with 1-10 open funds, in a rally) count as much as the crowded 2022
  bust (100+ funds). For T2's launches the launch-weighted average gap is +0.35% a month against -0.22% by calendar
  month. A cost-sign slip in that condition (found after scoring) changes it by under 0.1 point a month. No verdict
  depends on either.

**Holding a new fund (per launch; scored launches)**

| group | hold | launches | fund mean | fund median | SPY | beat SPY | lost money | $2,000 became (median) | in SPY |
|---|---|---|---|---|---|---|---|---|---|
| theme | 1 yr | 132 | +7.9% | +11.1% | +13.8% | 39% | 39% | $2,221 | $2,275 |
| theme | 3 yr | 80 | +16.2% | +11.0% | +48.0% | 22% | 41% | **$2,219** | **$2,959** |
| theme | 5 yr | 37 | +19.9% | +19.1% | +92.6% | 11% | 41% | $2,383 | $3,852 |
| sector | 3 yr | 45 | +72.5% | +31.5% | +59.0% | 33% | 11% | $2,630 | $3,180 |
| broad (control) | 1 yr | 580 | +14.4% | +13.2% | +18.4% | 31% | 18% | $2,265 | $2,368 |
| broad (control) | 3 yr | 290 | +40.9% | +38.4% | +57.9% | 21% | 7% | $2,768 | $3,158 |
| broad (control) | 5 yr | 116 | +66.8% | +73.0% | +97.2% | 15% | 6% | $3,461 | $3,943 |

**By launch year (theme funds, gap to SPY):**

| launched | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| after 1 year | -18 pts (beat SPY) | **+31 pts** | +14 | +13 | -11 | -9 |
| after 3 years | +31 | **+54** | +24 | +9 | | |

The 2021 wave was the disaster. Its theme funds had a median of -34% in year one while SPY lost 5%.

**The average path after launch** (fund value / SPY value - 1, mean over funds):

| months after launch | 6 | 12 | 24 | 36 | 60 |
|---|---|---|---|---|---|
| theme, launched 2020-2025 | -4% | -7% | -18% | -22% | -38% (37 funds) |
| all specialized, 2020-2025 | -3% | -4% | -11% | -13% | -30% |
| broad, 2020-2025 | -1% | -3% | -7% | -10% | -15% |
| all specialized, fit years 2008-2019 | -1% | -0% | +1% | -4% | -13% |
| broad, fit years 2008-2019 | -1% | -2% | -4% | -5% | -9% |

**Fees.** Today's median expense ratio is 0.55% a year for specialized funds (378 funds) and 0.49% for a sample of
248 broad launches; SPY charges about 0.09%. Fees explain about half a point a year, not 5-15 points.

**Famous examples** ($2,000 from each fund's first day in the data to Nov 30, 2026; no trading costs):

| fund (launch) | theme | $2,000 became | in SPY, same days | worst fall |
|---|---|---|---|---|
| ARKK (Oct 2014) | innovation | $7,602 | $8,468 | -81% |
| ARKG (Oct 2014) | genomics | $4,675 | $8,468 | -84% |
| ARKW (Sep 2014) | internet | $14,740 | $8,667 | -80% |
| BITQ (May 2021) | crypto stocks | $1,387 | $3,892 | -90% |
| METV (Jun 2021) | metaverse | $2,702 | $3,674 | -60% |
| MSOS (Sep 2020) | US cannabis | **$279** | $4,462 | -96% |
| YOLO (Apr 2019) | cannabis | **$221** | $5,643 | -95% |
| BETZ (Jun 2020) | sports betting | $2,071 | $5,149 | -61% |
| TAN (Apr 2008) | solar | **$297** | $12,816 | -96% |
| ICLN (Jun 2008; global, outside the sample) | clean energy | $653 | $12,955 | -88% |
| URA (Nov 2010) | uranium | $752 | $13,914 | -94% |
| LIT (Jul 2010) | lithium | $3,955 | $15,466 | -66% |
| JETS (Apr 2015) | airlines | $2,483 | $8,191 | -65% |
| IPO (Oct 2013) | new listings | $4,628 | $9,924 | -69% |
| CHAT (May 2023) | generative AI | $5,455 | $3,652 | -42% |
| SKYY (Jul 2011) | cloud | $15,036 | $12,746 | -53% |

9 of the 40 famous funds beat SPY from launch to now: AIQ, ARKQ, ARKW, BUG, CHAT, CIBR, ESPO, HACK and SKYY.
They are survivors picked with hindsight, so the real record is worse. The rest are in TABLES.md.

## Against T-bills, SPY, BTC, staked SOL and the memecoin rule ($2,000, Jan 2020 - Nov 2026)

| holding | $2,000 became | worst fall |
|---|---|---|
| SPY | **$5,012** | -34% |
| T-bills | $2,452 | 0% |
| BTC | $16,618 | -77% |
| SOL (from Jun 2021, first Coinbase day; SPY over the same span $3,739) | $3,693 | -96% |
| SOL staked (~5% a year on top, approximate) | ~$4,819 | |
| A typical new theme fund, held 3 years (median; SPY same days $2,959) | $2,219 | |
| The 2021 theme wave, split equally, 3 years (SPY $2,669) | $1,589 | |
| T4: short new specialized ETFs, own SPY (3% borrow) | $1,501 | -33% |
| Memecoin rule (about -5% a trade), 20 trades | ~$717 | |

## What it would take in practice ($700-$2,000, no country assumed)

- **Avoiding them (the useful part)** costs nothing. Buy a broad index fund instead: SPY, VOO, IVV, or a cheaper
  twin. Most brokers sell fractional shares, so $700 is enough.
- **Shorting new theme ETFs** needs a margin account (many brokers set a minimum such as $2,000) and shares to
  borrow. Small new ETFs often have none, or charge 5-20%+ a year to borrow. You also pay any dividends while short,
  and losses are open-ended: a theme can double (cannabis in late 2020, AI in 2023-2025). Some countries do not let
  retail investors short US-listed funds at all. With ~78 funds open at once, $2,000 is about $25 a fund. Even with
  all of that solved, the test lost money (-$499 at a 3% fee; -$1,073 at 10%).
- **"Underweight"** is the realistic version for a small account: don't own them. That is the same as holding SPY.
- Taxes are not modelled; short-term gains and losses are usually taxed differently from long-term ones.

## Honesty

- **Tests:** exactly the 4 frozen tests (k = 4), scored once; none passed. The context numbers (5-year holds, theme
  and sector subsets, the broad control, paths, cost and borrow stresses, famous funds) were fixed in the plan and
  computed in the same run. extra.py (by launch year, volatility, the 2021 cohort, the month-weighting explanation)
  was added after scoring and is descriptive.
- **Seen before the plan:** the paper's results (its specialized ETFs lost about 6% a year risk-adjusted in their
  first 5 years, 2000-2019). Also general knowledge of the 2020-2021 theme boom and its crash (ARKK, cannabis and
  SPAC funds). By accident, one day's price change of two leveraged single-stock funds launched in Nov 2026
  (outside every rule).
- **Seen before scoring:** the data checks (dates of large one-day moves: the Mar 2020 energy crash, the Dec 2025
  cannabis moves). These led to amendment 6, which fixed 13 misclassified funds by name. Also the fit-year results;
  only X was taken from them.
- **After scoring** (amendment 7): a cost-sign slip in the month-by-month condition. The holder's version changes no
  verdict (extra.json).
- Downloads: about 2,060 Nasdaq requests (one every ~2 s), 2,500 stockanalysis.com requests (one every 2.5 s) and
  184 Yahoo requests (one every 5 s; four 429 answers, each followed by a 5-minute wait). Generic
  User-Agent, no accounts or keys.

## Limits

- **Survivorship, the big one.** Every fund with prices is one that still trades. 179 closed US-equity ETF tickers
  (64 specialized, 115 broad) were found in older listings, but none had usable prices: Nasdaq drops delisted funds,
  and Yahoo kept only a few days for 15 of them. Many more closed funds were never in the snapshots: NYSE Arca and
  Cboe funds that launched and closed after Jan 2015, and Nasdaq ones between 2018 and 2024. The paper (CRSP data,
  dead funds included) found 30% of specialized ETFs and 18% of broad ones delisted by 2019. Closed funds were
  mostly small and falling, so the true record of new theme funds is **worse** than shown, and a short would have
  done somewhat better than shown (though a fund about to close is also the hardest to borrow).
- The classification uses names only (no holdings or official categories). It mislabels some funds, and
  global-holding theme funds with "Global" in their name (ICLN, ROBO) are left out as foreign.
- Before 2017 no fund has dividends here (SPY included), which flatters lower-yield funds in the fit years.
- Six scored launch years are one boom (2020-21), one bust (2022) and one AI rally (2023-26). The self-test shows
  the bar can only see gaps of about 10% a year or more. Raw returns only; no factor risk adjustment as in the
  paper. Equal weights, not by fund size.
- SPY itself was unusually hard to beat (mega-cap tech) in 2020-2026; that is why new broad funds lagged too.

## Sources

- Ben-David, I., Franzoni, F., Kim, B., Moussawi, R. (2023), "Competition for Attention in the ETF Space", Review
  of Financial Studies 36(3), 987-1042. Working paper read for the method:
  https://www.nber.org/system/files/working_papers/w28369/revisions/w28369.rev2.pdf
- D'Avolio, G. (2002), "The market for borrowing stock", Journal of Financial Economics 66(2-3), 271-306.
- Nasdaq Trader symbol directory: https://www.nasdaqtrader.com/dynamic/symdir/nasdaqlisted.txt and
  https://www.nasdaqtrader.com/dynamic/symdir/otherlisted.txt
- Older listings (git history): https://github.com/datasets/nasdaq-listings
- Nasdaq daily prices: `https://api.nasdaq.com/api/quote/<SYM>/chart?assetclass=etf&fromdate=2007-01-01&todate=2026-11-30`
  (its ETF summary endpoint returned "N/A" for expense ratios)
- Dividends (adjusted monthly closes): `https://stockanalysis.com/api/symbol/e/<sym>/history?range=10Y&period=Monthly`;
  expense ratios: `https://stockanalysis.com/etf/<sym>/`
- Closed funds: Yahoo chart API, `https://query1.finance.yahoo.com/v8/finance/chart/<SYM>`
- T-bills: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<year>&page&_format=csv`
- BTC, SOL: Coinbase Exchange daily candles, `https://api.exchange.coinbase.com/products/<PAIR>/candles`
- Tried and refused on this network: etf.com's closures list (bot check), the Internet Archive (connection reset),
  www.sec.gov (refuses a generic User-Agent).

## Files and rerun

In `research/quant/round8/themeetf/`: PLAN.md (plan and amendments), RESULTS.md, TABLES.md, lists.csv (every ETF
name and its class), checks.json, selftest.json, frozen.json, fit_results.json, results.json, extra.json, and the
scripts common.py, classify.py, fetch_lists.py, fetch_prices.py, fetch_misc.py, fetch_er.py, core.py, study.py,
checks.py, selftest.py, fit.py, score.py, report.py, extra.py.

```
P=<repository>/.venv/bin/python        # the project's venv
export R8THEME_RAW=<an empty scratch folder>      # raw downloads; never committed
git clone --filter=blob:none --no-checkout https://github.com/datasets/nasdaq-listings $R8THEME_RAW/gitlists/nl
$P -I fetch_lists.py                    # lists.csv (names only)
$P -I fetch_prices.py                   # ~90 minutes at the polite paces
$P -I fetch_misc.py && $P -I fetch_er.py
$P -I checks.py --rebuild && $P -I selftest.py
nice -n 10 $P -I fit.py                 # writes frozen.json
nice -n 10 $P -I score.py && $P -I report.py && $P -I extra.py
```

Rerunning later gives a different survivor list (today's listings), so numbers can move.
