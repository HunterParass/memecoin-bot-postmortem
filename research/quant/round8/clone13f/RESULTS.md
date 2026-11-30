# Copying famous managers' 13F holdings: results (Nov 30, 2026)

## The answer

1. **No. None of the 5 copy rules beat simply holding SPY** after costs, in Jan 2016 - Nov 2026. 0 of 5 passed (the
   bar was P < 0.01; against SPY the closest was P = 0.61). $2,000 in SPY became **$8,488**. Copying Berkshire's top 10
   holdings: **$5,593**. The top 5 of 12 famous value managers (about 39 stocks): **$5,858**. Their "best ideas":
   **$5,639**. The 10 stocks most of them owned: **$7,841** (closest, still behind).
2. **The real fund that does this lost too.** GURU (an ETF that copies hedge funds' 13F top picks) turned $2,000
   into **$9,287** from mid-2012; SPY made **$13,665** (+11.2% a year against +14.3%). It also fell more (-39% against
   -34%).
3. **The 45-day delay was not the problem; the picks were.** Buying the same stocks on the quarter's last day (45
   days early, impossible in real life) gave the same result (+10.4% a year against +10.3%). The managers rarely sold
   fast: only 2% of copied positions were gone by the next quarter end. The copied stocks simply did a bit worse than
   random S&P 500 stocks (+11.6% a year), with falls as deep or deeper (-34% to -43% in 2020; SPY -34%).
4. **Even with Buffett.** Berkshire's own share (BRK-B) made +14.5% a year, about SPY's +14.2%. Copying its top 10
   (equal amounts) made +9.9%; copying them in Berkshire's own proportions (heavy in Apple from 2017) +13.0%.
   Still behind SPY.
5. **Against our other options:** an S&P 500 index fund did better with one purchase and no work. BTC made +57% a
   year since 2016 (with an 83% fall); staking SOL adds about 5% a year; the memecoin rule loses about 5% a trade.
   Copying 13Fs sits well above the memecoin rule and below plain SPY.

**What it means for the owner.** "Copy the smart money" sounds good, and the studies were right for their years
(mostly before 2010), but over the last 10 years the famous value managers' favourite stocks lagged the index, and
copying them added work, trades and taxes for less money. An S&P 500 fund was the better deal.

**Next action for you: none.**

---

## How it was done

- **The idea.** Big managers must publish their US stock holdings up to 45 days after each quarter (SEC Form 13F).
  Studies say copying their top holdings, or each manager's "best ideas", beat the market even after the delay. This
  test copies them the way a person could: buy on the day the filings are public, hold until the next ones, pay costs.
- **Who is copied.** Not today's famous names (that would pick managers for their recent wins). The list comes from
  Wikipedia's "Value investing" article as it stood on **Dec 26, 2015** (section "Well-known value investors"): every
  investor or firm it names that files its own 13F (19 filers), keeping the concentrated ones (top 10 positions at
  least half of the 13F) in their filing for Sep 30, 2015. **12 managers:** Berkshire Hathaway (Buffett), Ruane
  Cunniff (Sequoia), Kahn Brothers, Baupost (Klarman), the Gates Foundation Trust (Larson), International Value
  Advisers (de Vaulx), Tweedy Browne, Southeastern (Hawkins), T2 Partners (Tilson), Dalal Street (Pabrai), Himalaya
  (Li Lu, from 2017) and Aquamarine (Spier). Out as too spread out: Brandes, GAMCO, Third Avenue, Gotham, First Eagle,
  Markel, Franklin Templeton. A manager drops out when it stops filing (T2 in 2016, IVA in 2021, Aquamarine in 2023),
  so 9-11 were copied at a time.
- **The five tests (fixed before any price was looked at):**
  1. **BRK10:** Berkshire's 10 largest holdings, bought at the first close at least 30 minutes after its filing.
  2. **TOP5:** each manager's 5 largest holdings, pooled (34-46 stocks, median 39).
  3. **BEST:** each manager's single "best idea": the holding most above its weight in the S&P 500 (7-10 stocks).
  4. **CONSENSUS:** the 10 stocks held by the most of these managers.
  5. **GURU:** the Global X Guru Index ETF, a real fund that copies hedge funds' 13F top holdings (since June 2012).
  Tests 2-4 are rebuilt 4 times a year, at the close of the first trading day after the 13F deadline, from each
  manager's latest original filing. All baskets are equal weight.
- **Costs:** 0.05% fee a side plus 0.05% slippage for S&P 500 stocks (0.20% for others) on every trade. They came to
  only 0.1-0.3% a year: costs are not why the rules lost.
- **The bar (k = 5 tests, so P < 0.01 each):** beat SPY on yearly return AND on Sharpe (paired block bootstrap over
  months, 6-month blocks, 10,000 resamples), AND beat 2,000 random portfolios of the same number of S&P 500 stocks
  bought on the same days with the same costs.
- **Scored once:** Jan 2016 - Nov 27, 2026 (tests 1-4); Jul 2012 - Nov 2026 (GURU). Feb 2014 - Dec 2015 is shown only:
  nothing was tuned on it, because every choice was fixed in advance.

## Results

### The five tests (scored once)

| Test | $2,000 became | a year | swings a year | Sharpe | worst fall | 2022 fall | vs SPY a year (P) | Sharpe vs SPY (P) | random stocks: median a year, P | passed |
|---|---|---|---|---|---|---|---|---|---|---|
| BRK10 (2016 - Nov 2026) | $5,593 | +9.9% | 17.4% | 0.50 | -43% (2020) | -20% | -4.3% (0.92) | -0.31 (0.97) | +11.6%, 0.72 | no |
| TOP5 | $5,858 | +10.3% | 15.8% | 0.56 | -37% (2020) | -23% | -3.8% (0.95) | -0.25 (0.97) | +11.8%, 0.85 | no |
| BEST | $5,639 | +10.0% | 17.8% | 0.50 | -35% (2020) | -33% | -4.2% (0.94) | -0.31 (0.99) | +11.5%, 0.69 | no |
| CONSENSUS | $7,841 | +13.3% | 18.6% | 0.65 | -39% (2020) | -35% | -0.8% (0.61) | -0.16 (0.91) | +11.6%, 0.25 | no |
| SPY (2016 - Nov 2026) | $8,488 | +14.2% | 15.0% | 0.81 | -34% (2020) | -24% | | | | |
| GURU (Jul 2012 - Nov 2026) | $9,287 | +11.2% | 16.5% | 0.63 | -39% (2020) | -34% | -3.0% (0.90) | -0.28 (0.98) | +12.8% (60 stocks), 0.96 | no |
| SPY (Jul 2012 - Nov 2026) | $13,665 | +14.3% | 13.9% | 0.91 | -34% (2020) | -24% | | | | |

P is the chance of a gap this good or better by luck if there were no real edge; the bar was below 0.01. Every test
was behind SPY, so its P is high. Block lengths of 3 and 12 months change nothing (TABLES.md).

### Year by year (tests 1-4 and SPY)

| Year | BRK10 | TOP5 | BEST | CONSENSUS | SPY |
|---|---|---|---|---|---|
| 2016 | +13.3% | +12.7% | +6.9% | +16.0% | +11.9% |
| 2017 | +18.4% | +26.3% | +28.0% | +34.3% | +21.7% |
| 2018 | -13.3% | -9.1% | -9.7% | -8.0% | -4.6% |
| 2019 | +33.0% | +24.5% | +26.3% | +23.2% | +31.2% |
| 2020 | -0.9% | +3.7% | +11.2% | +9.4% | +18.3% |
| 2021 | +20.7% | +25.2% | +25.6% | +24.1% | +28.7% |
| 2022 | -7.5% | -11.8% | -26.4% | -30.6% | -18.2% |
| 2023 | +13.6% | +12.8% | +19.3% | +36.2% | +26.2% |
| 2024 | +17.2% | +9.9% | +15.1% | +31.9% | +24.9% |
| 2025 | +6.5% | +16.0% | +19.5% | +13.2% | +17.7% |
| 2026 (to Nov 27) | +15.4% | +10.3% | +7.1% | +16.0% | +7.6% |

Copying beat SPY in some years (2017; 2022 for BRK10 and TOP5; 2023-24 for CONSENSUS; 2026) but lost in most, and
lost big in 2020.

### Shown only (no verdict)

| | a year | $2,000 became | vs SPY |
|---|---|---|---|
| Fit years Feb 2014 - Dec 2015: BRK10 / TOP5 / BEST / CONSENSUS | +0.9% / -0.2% / +0.9% / +8.7% | $2,036 / $1,992 / $2,036 / $2,349 | SPY +7.6% ($2,301) |
| In the managers' own 13F proportions (2016 - Nov 2026): BRK10 / TOP5 / BEST / CONSENSUS | +13.0% / +10.6% / +11.0% / +13.8% | $7,583 / $6,035 / $6,232 / $8,188 | all behind SPY's +14.2% |
| TOP5 bought on the quarter's last day (no delay; impossible in practice) | +10.4% | $5,916 | same as with the delay (+10.3%) |
| Last 5 years (Dec 2021 - Nov 2026): BRK10 / TOP5 / BEST / CONSENSUS / GURU | +10.1% / +8.1% / +6.1% / +11.2% / +6.7% | $3,229 / $2,952 / $2,690 / $3,396 / $2,769 | SPY +11.3% ($3,415) |
| Berkshire's own share BRK-B (2016 - Nov 2026) | +14.5% | $8,788 | +0.3% |
| RSP, equal-weight S&P 500 (2016 - Nov 2026) | +11.9% | $6,829 | -2.3% |
| GVIP, Goldman's hedge fund "VIP" 13F ETF (Dec 2016 - Nov 2026) | +14.1% | $7,479 | SPY +14.5% ($7,732) |

Why it lost, in two parts: equal-weighting any S&P 500 basket cost about 2.3 points a year against SPY in these years
(RSP; random baskets +11.5% to +11.8%), because the biggest companies led. On top of that, the copied stocks did
about 1.5 points a year worse than random S&P 500 stocks (CONSENSUS was the exception, +1.7 points: not
enough to beat SPY, and within luck, P 0.25).

### Practical numbers

| Test | stocks | new names each quarter | one-way turnover a quarter | costs a year | positions that need fractional shares with $2,000 / $700 |
|---|---|---|---|---|---|
| BRK10 | 10 | 0.7 | 10% | 0.09% | 1 / 5 of 10 |
| TOP5 | 39 (34-46) | 5.4 | 17% | 0.24% | 22 / 31 of 39 |
| BEST | 8 (7-10) | 1.5 | 23% | 0.30% | 1 / 4 of 8 |
| CONSENSUS | 10 | 1.2 | 17% | 0.18% | 3 / 6 of 10 |

"Need fractional shares" = one share costs more than an equal slot (for example $2,000 / 39 = $51 in TOP5), median
over the quarters.

**Had the manager already sold before the 13F came out?** 13F shows only quarter ends, so this can be bounded, not
measured: of 2,428 copied top-5 positions with a next filing, only **54 (2%) were gone by the next quarter end** and
49 (2%) were cut by more than half. These value managers hold for years, which is why the delay cost nothing.

## Against holding SPY, BTC, SOL, staking SOL and the memecoin rule

| Option | Period | $2,000 became | a year | worst fall |
|---|---|---|---|---|
| Best copy rule (CONSENSUS) | 2016 - Nov 2026 | $7,841 | +13.3% | -39% |
| SPY | 2016 - Nov 2026 | $8,488 | +14.2% | -34% |
| BTC | 2016 - Nov 2026 | $277,803 | +57.1% | -83% |
| SOL | May 2020 - Nov 2026 | $206,958 | +102% | -96% |
| SPY, same months as SOL | May 2020 - Nov 2026 | $5,477 | +16.5% | -24% |
| Staking SOL | | | about +5% a year on top of SOL's price | |
| The memecoin rule | | | about -5% a trade (figure from the brief) | |

Crypto's numbers are from a historic run with huge falls; they are context, not a forecast.

## What it would take with $700-$2,000 (no country assumed)

- A broker with fractional shares: most copied stocks cost more than one equal slot (TOP5: 22 of 39 with $2,000).
- Checking 13F filings 4 times a year (mid-Feb, mid-May, mid-Aug, mid-Nov) and placing about 2-12 orders each time
  (TOP5: about 5 sells and 5 buys).
- Tax on every sale in most countries; a fund (SPY or GURU) defers that. GURU itself charges 0.75% a year and still
  lagged SPY by 3 points a year.
- For less work, the same idea is available as a fund (GURU, GVIP); neither beat SPY.

## Honesty

- **Tests:** exactly the 5 in the plan (k = 5), each scored once, in one run (Nov 30 ~21:08 UTC, commit 1c87bbb). The
  sensitivities above were in the plan and carry no verdict.
- **What was seen when:** plan committed 20:23 UTC (d97335e), before any price; the manager list 20:24 (b6d62b3), from
  holdings only; the baskets of every test 20:39 (e45af6c), from holdings only; renamed tickers 21:06 (0fc75ac); data
  checks 21:07 (30f4259); then the scoring. Price files for the S&P 500 and the benchmarks were downloading while the
  baskets were built, but none was opened before the baskets were committed. Before writing the plan I had seen
  Berkshire's and Baupost's 13F lists on 13f.info (holding counts, totals and top tickers) and general knowledge of
  2014-2026 markets; every rule was fixed so that nothing was left to tune on that.
- **Amendments (8, all in PLAN.md before scoring):** the clock typo; S&P 500 weights from Vanguard's 13F with a ticker
  fix; round 8's Yahoo data rules; no Stooq; Vanguard's partial Q3 2015 filing and its 2026 13F-NT; other 13f.info
  tickers for a CUSIP; 11 renamed companies (including Valeant, whose 2015-16 collapse hurt the copier); junk
  Paramount rows cut.
- **Found after the scoring run, not changed:** General Motors warrants in Pabrai's 13F slipped past the warrant filter
  (their class is written "* W EXP", with a space; 16 of 2,053 TOP5 slots, held as SPY). Kahn Brothers reported
  Citigroup under its pre-2011 CUSIP, which has no ticker (held as SPY). Yahoo's Qorvo history now starts in Oct 2026
  (13 TOP5 slots held as SPY). These are small and point both ways; none could turn a 4-point yearly gap into a win.

## Limits

- **Departures from the brief.** (1) SEC's www.sec.gov, where the 13F holdings tables live, refused the generic
  User-Agent ("Undeclared Automated Tool"); data.sec.gov and efts.sec.gov answered. No contact details were tried.
  The holdings come from 13f.info, a free public site that republishes each filing; they were checked against market
  prices row by row (of the rows with a Yahoo price, all but 10 matched the filing's own price within 20%;
  Berkshire's Apple stake matches the known 915,560,382 shares).
  (2) The manager list is a dated Wikipedia list (Dec 2015), not a 13F-tracking site's: Dataroma asks for a "humans
  only" cookie (not bypassed) and the Wayback Machine is unreachable from here; a list made today would favour
  managers who did well lately. (3) 13f.info starts with Q4 2013 filings, so **2008 is not covered** and the "fit"
  years are only Feb 2014 - Dec 2015.
- **Holdings without prices were held as SPY:** 2.5% of slots (BRK10), 9.3% (TOP5), 9.5% (BEST), 6.9% (CONSENSUS):
  takeovers (DirecTV, Level 3, Activision, Precision Castparts), a bankruptcy (Horsehead, which went to about zero),
  restructured tracking stocks (Liberty SiriusXM, which fell), reused tickers (21st Century Fox). For a verdict to
  flip, these stocks would have had to beat SPY by about 40% a year (TOP5: a 3.8-point gap / 9.3% of slots).
- **Random portfolios** draw only from S&P 500 members that still have Yahoo prices (395-500 per quarter): some
  companies that left the index are missing. Random baskets of all members made +12.5% a year against RSP's +11.9%,
  so this bar is a little high; but the tests lost to SPY too, which has no such issue.
- 13F shows only US-listed long positions at quarter ends; managers' cash, shorts, foreign shares and confidential
  positions are not visible. Amendments were ignored (11 filed before a formation day; top 5 nearly unchanged).
- The managers are value investors named in 2015; a growth-manager list could differ. GURU (hedge funds) and GVIP
  (hedge-fund consensus) lagged SPY as well.
- Taxes are not modelled. Equal weights were fixed in advance; the managers' own weights did not change the answer.

## Sources

- SEC EDGAR filing lists (acceptance times): `https://data.sec.gov/submissions/CIK##########.json`; entity search
  `https://efts.sec.gov/LATEST/search-index?keysTyped=<name>`.
- 13F holdings: 13f.info, e.g. `https://13f.info/data/13f/000095012314002615` and
  https://13f.info/manager/0001067983-berkshire-hathaway-inc (robots.txt allows these pages).
- Manager list: Wikipedia, "Value investing", revision 696855064 (Dec 26, 2015),
  https://en.wikipedia.org/w/index.php?title=Value_investing&oldid=696855064
- Prices: Yahoo Finance chart API, `https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>`.
- S&P 500 membership: https://github.com/fja05680/sp500 plus Wikipedia, as prepared in
  `research/quant/round8/pead/` (members.csv.gz, reviewed ticker list).
- Studies: Cohen, Polk and Silli (2010), "Best Ideas" (working paper); Frank, Poterba, Shackelford and Shoven (2004),
  "Copycat Funds", Journal of Law and Economics 47(2); Brown and Schwarz on hedge funds' 13F disclosure (as cited in
  the brief; not re-read here).
- GURU: Global X Guru Index ETF (expense ratio 0.75%, general knowledge); GVIP: Goldman Sachs Hedge Industry VIP ETF.

## Files and rerun

In `research/quant/round8/clone13f/`: `PLAN.md` (plan and amendments), `managers.csv` (the Wikipedia names mapped to
13F filers), `frozen.json` (concentration test, the 12 managers, basket summary and checksum), `baskets.csv.gz` (every
stock of every test on every formation day), `results.json`, `TABLES.md`, `checks.json`, `prep_stats.json`,
`adjust_flags.csv`; scripts `net.py`, `common.py`, `fetch_sub.py`, `fetch_13f.py`, `select_managers.py`, `build.py`,
`fetch_yahoo.py`, `prepare.py`, `checks.py`, `score.py`, `report.py`.

```
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"; cd research/quant/round8/clone13f
$P fetch_sub.py 1067983 728014 1720792 1039565 1015079 807249 1061768 1166559 1099281 1510387 1456417 1325447 \
   732905 807985 1327388 1549575 1709323 1404599 1096343 38777          # EDGAR filing lists (~1 min)
$P fetch_13f.py q3_2015; $P select_managers.py                          # the concentration test
$P fetch_13f.py listed                                                  # ~580 filings, ~15 min
$P build.py        # baskets (holdings only); rebuilt Nov 30, the content checksum in frozen.json reproduced
$P fetch_yahoo.py                                                       # ~720 tickers, ~35 min
$P prepare.py; $P checks.py; $P score.py; $P report.py                  # ~1 min
```

Raw downloads lived in the scratch folder `r8clone13f/` (secsub, 13finfo, yahoo, work, wikipedia) and were deleted at
the end.
