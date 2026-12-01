# Classic chart patterns (head-and-shoulders, double tops, triangles...) on US stocks after publication: results

## The answer

1. **No. None of the 5 chart-pattern tests beat simply holding after costs** (Jan 2019 - Nov 2026, years not used to
   choose anything). 0 of 5 passed. The best, head-and-shoulders, turned $2,000 into **$2,422**. Holding the same
   stocks turned it into **$5,059**; SPY into **$5,859** ($6,566 with dividends). Even T-bills made more ($2,490).
2. **The patterns are not pure noise, but the signal is tiny.** After a head-and-shoulders top, the stock trailed
   the market by **0.28%** over the next 10 days. That is about a quarter of a percent. And the "bullish" inverse
   head-and-shoulders trailed too (-0.20%). In 2004-2018 both were followed by small gains (+0.15%).
3. **Half the trades are shorts, and shorting lost in a rising market.** The short side lost 11-16% a year. The long
   side made 5-10% a year: still less than holding (12.5%).
4. **Trading costs eat the rest.** The full strategy makes about 730 trades a year and pays about 4% a year in costs.
   Even with zero costs, the best test made 6.7% a year: about half of holding.
5. **The paper's own test still "finds something", but it isn't direction.** After a pattern, the next day's move is
   8-18% smaller than usual (9 of 10 patterns), and its average is about zero. Patterns mark quiet stretches. You
   can't make money on "quieter" by buying or shorting.

**What it means for the owner.** Chart patterns like head-and-shoulders, double tops and triangles do not beat an
index fund on US stocks. The computer found them about as often as the 2000 paper did, but trading them the textbook
way made between -5% and +2.5% a year while holding made 12-15%. They lost far less per trade than the memecoin rule
(here -0.3% to +0.1% a trade after costs, against about -5%), but they still lost to doing nothing. This matches the
round 8 stock studies: the famous edges are gone for a small investor.

**Next action for you: none.**

---

## How it was done

- **Question.** Do the ten chart patterns of Lo, Mamaysky & Wang (2000) still predict the next 1-10 days of S&P 500
  stocks? Does trading them the textbook way beat holding and random entries after costs, on 2019 - Nov 2026?
- **Plan first.** [PLAN.md](PLAN.md) was committed at 14:16 UTC on Dec 1 (7e3bbbb), before any price was downloaded.
  The code and a synthetic self-test followed at 14:26 (61849fc), before any stock price was opened. The frozen
  holding periods were committed at 15:10 (5123240), before the scored years were run (once, at 15:11).
- **Finding the patterns (the paper's rules).** For every stock, every window of 38 trading days is smoothed with a
  kernel regression. The turning points are found, and each is mapped to the actual highest or lowest close beside
  it. Then the paper's ten shapes are checked on the last turning points (the last one three days before the window
  ends):
  - head-and-shoulders (HS) and inverse (IHS);
  - broadening top and bottom (BTOP, BBOT);
  - triangle top and bottom (TTOP, TBOT);
  - rectangle top and bottom (RTOP, RBOT);
  - double top and bottom (DTOP, DBOT).

  The paper's tolerances apply: 1.5% for shoulders and double tops, 0.75% for rectangles, and double tops at least 22
  days apart.
- **One departure: the smoothing.** The paper uses 0.3 x a cross-validated bandwidth. Done literally on daily
  prices, that smooths nothing and finds 2-16 times more patterns than the paper's own count in simulated prices. So
  the bandwidth was fixed at 1.75 trading days, the value that reproduces the paper's simulated counts. This was
  chosen on simulated prices only, before any real price was read (`calibrate.py`). Check: on real S&P 500 data it
  finds patterns about as often as the paper did on NYSE/AMEX stocks (e.g. 4.2 head-and-shoulders per 1,000 windows
  against the paper's 3.8).
- **Trading (textbook direction).**
  - HS, double top and broadening top: short.
  - IHS, double bottom and broadening bottom: buy.
  - Triangles and rectangles: wait up to 10 days for a close above the last peak (buy) or below the last trough
    (short).
  - Every entry is at the close of the day after the signal (the paper's own one-day gap).
  - Hold H days, chosen per test on 2004-2018 from 1, 3, 5 or 10. It came out 10 days for the stock tests and 1 day
    for the ETFs.
  - One position per stock per test at a time.
- **Costs per side.** Commission $0. Stocks pay half the spread plus 0.02% slippage: 0.05% for stocks trading over
  $500 million a day, 0.07% for $100-500 million, 0.12% below that, doubled on a day the stock moved more than 4%.
  ETFs pay 0.02%. Shorts pay 0.5% a year to borrow.
- **Portfolio.** Each test is one account. Every open trade gets an equal share each day; with nothing open, the
  money earns T-bills. "Holding" is the equal-weight index of the same priced S&P 500 members (for the ETF test,
  equal parts SPY, QQQ and IWM).
- **The bar (k = 5 tests, each at P < 0.05/5 = 0.01).** A test passes only if both hold:
  - (a) its daily return beats holding: fewer than 1% of 10,000 block-bootstrap resamples (20-day blocks) are at or
    below zero;
  - (b) it beats random entries: fewer than 1% of 1,000 random-entry accounts do as well. These use the same stocks,
    the same long/short and the same holding, on random days of the same year. This is an uncentred count.
- **Self-test first.** On made-up random prices the code found no edge (positions among the random accounts averaged
  about 0.5; 0 passes in 60 tries). It found a planted edge (P 0.000) in the stock tests. It could not find one in
  the ETF test (too few trades).

## Results

All numbers are for the scored years: entries Jan 2, 2019 - Nov 30, 2026 (7.9 years), price only, after costs. The
full tables are in [TABLES.md](TABLES.md).

### The 5 frozen tests, scored once

| Test | Hold | Trades a year | $2,000 became | Growth a year | Holding (same stocks) | P beats holding | Random accounts as good | Pass |
|---|---|---|---|---|---|---|---|---|
| T1 Head-and-shoulders family | 10 days | 733 | $2,422 | +2.5% | $5,059 (+12.5%) | 0.85 | 0.1% | no |
| T2 Double tops and bottoms | 10 days | 733 | $1,571 | -3.0% | $5,059 (+12.5%) | 0.96 | 1.2% | no |
| T3 Triangle and rectangle breakouts | 10 days | 561 | $1,305 | -5.3% | $5,059 (+12.5%) | 0.92 | 94.8% | no |
| T4 All ten pooled | 10 days | 1,893 | $1,498 | -3.6% | $5,059 (+12.5%) | 0.98 | 3.7% | no |
| T5 All ten on SPY, QQQ, IWM | 1 day | 20 | $2,002 | +0.0% | $6,009 (+15.0%) | 0.96 | 74.7% | no |

- **Against holding:** every test lost by 9-17% a year (log). None came close to (a).
- **Against random entries:** the head-and-shoulders family beat 99.9% of random-timing copies, and was ahead of
  their median in 7 of 8 years. It still lost to holding and to T-bills. Its timing edge also wasn't there in
  2004-2018 (position 0.42 with 10-day holds). Double tops beat 98.8% (just short of 99%), the pooled test 96.3%,
  and breakouts were worse than random. A second, context-only null (same day, random stock) put T1 at 18% (no stock
  picking edge) and T2 at 0.1%.
- **Before and after costs:** see the next table. Costs ran about 4% a year for the stock tests.

| Test | Zero cost | Planned costs | Costs x2 | Long side only | Short side only |
|---|---|---|---|---|---|
| T1 | +6.7% ($3,331) | +2.5% ($2,422) | -1.6% ($1,761) | +4.8% ($2,898) | -11.4% ($769) |
| T2 | +0.9% ($2,147) | -3.0% ($1,571) | -6.8% ($1,150) | +9.8% ($4,183) | -14.0% ($608) |
| T3 | -1.3% ($1,811) | -5.3% ($1,305) | -9.1% ($940) | +6.2% ($3,218) | -14.4% ($589) |
| T4 | +0.3% ($2,050) | -3.6% ($1,498) | -7.4% ($1,094) | +5.7% ($3,096) | -15.6% ($523) |
| T5 | +0.7% ($2,111) | +0.0% ($2,002) | -0.7% ($1,899) | +2.6% ($2,447) | +0.2% ($2,037) |

Per trade after costs: T1 +0.06%, T2 -0.07%, T3 -0.27%, T4 -0.17%, T5 -0.11%. Hit rates were 45-50%.

### How often the patterns appear (S&P 500 members)

| Pattern | Per 1,000 windows, 2004-2018 | 2019-2026 | Per stock a year (2019-2026) | Paper 1962-96, NYSE/AMEX | Paper, Nasdaq |
|---|---|---|---|---|---|
| Head-and-shoulders | 4.61 | 3.57 | 0.90 | 3.80 | 2.24 |
| Inverse head-and-shoulders | 4.28 | 3.51 | 0.89 | 3.91 | 1.99 |
| Broadening top / bottom | 2.09 / 1.81 | 2.16 / 1.76 | 0.54 / 0.44 | 1.71 / 1.77 | 1.01 / 1.24 |
| Triangle top / bottom | 1.92 / 2.18 | 1.81 / 2.06 | 0.46 / 0.52 | 3.06 / 2.82 | 2.07 / 1.92 |
| Rectangle top / bottom | 2.44 / 2.05 | 1.46 / 1.29 | 0.37 / 0.33 | 3.50 / 3.82 | 2.76 / 3.21 |
| Double top / bottom | 4.66 / 3.67 | 3.65 / 3.11 | 0.92 / 0.78 | 4.90 / 4.90 | 2.94 / 2.79 |

About 6 patterns per stock a year in all (22,600 in 2019-2026 across ~470 stocks). The three ETFs had 634 in
2004-2026.

### The average path after each pattern vs random days (2019-2026)

This is the return from the entry close, minus the equal-weight index over the same days. The 95% range comes from a
bootstrap over months. Random days average about 0.00% by construction.

| Pattern (textbook direction) | n | 1 day | 5 days | 10 days | 10 days, 2004-2018 |
|---|---|---|---|---|---|
| HS (down) | 3,296 | -0.03% | -0.13% | **-0.28%** (-0.53% to -0.04%) | +0.15% (+0.02% to +0.27%) |
| IHS (up) | 3,255 | -0.02% | -0.11% | -0.20% (-0.44% to +0.04%) | +0.14% (+0.02% to +0.27%) |
| BTOP (down) | 1,988 | -0.01% | -0.01% | -0.24% (-0.54% to +0.06%) | -0.05% |
| BBOT (up) | 1,615 | +0.06% | +0.14% | +0.11% (-0.27% to +0.45%) | -0.04% |
| TTOP | 1,672 | +0.01% | +0.09% | +0.07% | +0.12% |
| TBOT | 1,902 | -0.00% | +0.02% | -0.12% | +0.14% |
| RTOP | 1,351 | -0.04% | -0.13% | -0.14% | +0.09% |
| RBOT | 1,198 | -0.03% | -0.07% | -0.15% | +0.01% |
| DTOP (down) | 3,379 | -0.02% | -0.10% | -0.22% (-0.44% to +0.01%) | +0.01% |
| DBOT (up) | 2,852 | -0.07% | -0.02% | +0.07% (-0.18% to +0.33%) | +0.08% |

The moves are a few tenths of a percent and flip sign between the two eras. A round trip costs 0.10-0.24%.

### The paper's own test (Kolmogorov-Smirnov), conditional vs unconditional

The test compares the normalized return from D+1 to D+2 after each pattern with all normalized daily returns of the
same stocks. With 10 patterns, the Bonferroni line is P < 0.005.

| Pattern | n (2019-26) | Mean (sd units) | Spread (1 = normal) | KS P, 2019-2026 | KS P, 2004-2018 | Paper NYSE/AMEX P | Paper Nasdaq P |
|---|---|---|---|---|---|---|---|
| HS | 3,308 | -0.03 | 0.90 | 0.062 | 0.168 | 0.002 | 0.000 |
| IHS | 3,260 | -0.01 | 0.90 | 0.038 | **0.000** | 0.104 | 0.000 |
| BTOP | 2,000 | +0.04 | 0.92 | 0.194 | 0.492 | 0.139 | 0.012 |
| BBOT | 1,630 | +0.04 | 1.09 | 0.256 | 0.134 | 0.004 | 0.002 |
| TTOP | 1,679 | +0.04 | 0.91 | 0.103 | **0.002** | 0.393 | 0.000 |
| TBOT | 1,913 | -0.01 | 0.92 | 0.275 | 0.492 | 0.185 | 0.000 |
| RTOP | 1,354 | -0.02 | 0.82 | 0.007 | **0.001** | 0.002 | 0.000 |
| RBOT | 1,200 | +0.00 | 0.82 | 0.034 | **0.000** | 0.000 | 0.001 |
| DTOP | 3,383 | +0.01 | 0.84 | **0.003** | 0.014 | 0.021 | 0.000 |
| DBOT | 2,882 | -0.04 | 0.84 | 0.027 | 0.436 | 0.215 | 0.000 |
| ETFs pooled | 190 | +0.05 | 0.98 | 0.254 | 0.204 | | |

- At the 5% level, 5 of 10 patterns differ in 2019-2026: about the paper's NYSE/AMEX rate (5 of 10), well below its
  Nasdaq rate (10 of 10).
- The differences are in the **spread**, not the direction. The average next-day move after a pattern is within
  about 0.04 standard deviations of zero. Its size is 8-18% smaller than usual (all but BBOT). Patterns (rectangles
  most of all) form in quiet stretches, and quiet days follow quiet days. The paper's test counts that as
  "information"; a trader can't use it by buying or shorting.

## Compared with the owner's other options ($2,000 from Jan 2, 2019 to Nov 30, 2026)

| Option | $2,000 became | Growth a year | Worst fall | Effort |
|---|---|---|---|---|
| Best pattern test (head-and-shoulders, full version) | $2,422 | +2.5% | -18% | ~1,470 orders a year, shorting needed |
| Same, a real $2,000 account (10 slots of $200) | $2,136 (5-95%: $1,662-$2,844) | | | ~470 orders a year |
| T-bills | $2,490 | +2.8% | 0% | none |
| Equal-weight S&P 500 members (price only) | $5,059 | +12.5% | -40% | rebalancing |
| SPY, price only / with dividends | $5,859 / $6,566 | +14.6% / +16.3% | -34% | one purchase |
| BTC held | $30,195 | +41.1% | -77% | one purchase |
| Staking SOL (yield alone, ~5% a year) | $2,939 on the yield | +5.0% | SOL's own swings not included | |
| The memecoin rule | about -5% a trade | | | |

The pattern tests made -0.3% to +0.1% a trade after costs: much better than the memecoin rule's -5%, but worse
than doing nothing. BTC's gain is hindsight on one winner with a 77% fall on the way, not a rule.

## What it would take in practice ($700 - $2,000)

- **Too many signals for a small account.** The full head-and-shoulders strategy holds about 29 stocks at once and
  makes 733 trades a year (the pooled test: 75 stocks, 1,893 trades). With $2,000 in 10 slots of $200, you'd catch
  about 237 trades a year (about 470 orders) and end, in the middle case, with **$2,136**. With $700 in 7 slots of
  $100: **$740** (head-and-shoulders), $356 (pooled).
- **Fractional shares needed.** 23% of the entries cost more than $200 a share and 53% more than $100.
- **Shorting.** Half the trades are shorts. That needs a margin account (in the US, at least $2,000 of equity), and
  many beginner apps don't allow it. Long only, the best was double bottoms at +9.8% a year: still behind holding the
  same stocks (+12.5%) and SPY (+14.6%).
- **Software.** Spotting these shapes by eye on 500 charts every day isn't realistic; you'd need a scanner. Every
  sale is a taxable short-term gain in many countries.
- **ETFs only (SPY, QQQ, IWM):** about 20 one-day trades a year; the money sat in cash 93% of the time and made
  +0.0% a year against +15.0% for holding the three.

## Honesty

- **Timeline (UTC, Dec 1):**
  - 13:55-14:16 read the paper (public NBER working paper) and simulated random prices to fix the bandwidth;
  - 14:16 plan committed (7e3bbbb);
  - 14:22 reach check (dates only);
  - 14:24-15:08 downloads;
  - 14:26 code and self-test committed (61849fc);
  - ~14:28 a dry run on the first 69 companies (2004-2018 only) to catch bugs;
  - 15:09 data checks (no new fix needed);
  - 15:10 fitting run and frozen choices committed (5123240);
  - 15:11 scored run, once.
- **After scoring:** nothing was re-run or changed. Added afterwards, as context only: the year-by-year comparison
  with the random entries (`extra.py`), the tables, and line-length fixes in `fit.py`, `prepare.py`, `score.py`
  and `report.py` (code layout only; the tables came out identical).
- **Departures from the paper and the brief:**
  1. A fixed bandwidth (1.75 days, calibrated on simulated prices to the paper's own simulated counts) instead of
     0.3 x cross-validation. The literal rule finds 2-16 times too many patterns (see TABLES.md).
  2. Double tops start at the window's first turning point. This is my reading of the paper's "initial local
     extremum".
  3. Triangles and rectangles trade on a close beyond the pattern's last peak or trough within 10 days. The paper
     tested no trades, so this rule is mine; it was fixed in the plan.
  4. Prices only (Nasdaq's data carry no dividends); both sides alike.
  5. Yahoo was not used for the two names Nasdaq lacks (BRK.B, BF.B).
  6. The paper's volume conditioning was not tested.
  7. The bar's random entries keep each trade's stock, direction and year. A same-day, random-stock null is reported
     as context.
- **Multiple tests:** 5 frozen tests, each with 4 holding periods tried on 2004-2018 (20 runs, all in TABLES.md). The
  KS table has 20 more P values, with no verdict.

## Limits

- **Survivorship.** Only companies Nasdaq still serves have prices: 52% of member-days in 2004, 67% over 2004-2018,
  87% in 2019, 93% over 2019-2026, 99% in 2026. Six usable companies have no Nasdaq history (BRK.B, BF.B, Dillard's,
  Fannie Mae, Freddie Mac, Ansys), and former members with no SEC match are dropped.
  - The missing are mostly take-overs (which jump; they would have helped the longs) and failures (which slide; they
    would have helped the shorts). For 10-day holds both effects are small.
  - The random accounts and the equal-weight index share the bias.
  - The scored years are 93% covered, so the verdict is unlikely to change.
- **Price only.** Every level is about 1.5-2% a year below total return (SPY: +14.6% vs +16.3% a year). It doesn't
  matter for the short side or the random-entry comparison.
- **Costs are assumed.** They come from published effective spreads for S&P 500 members (6 basis points on average,
  2003-2017), not measured fills. Costs x2 and zero cost are shown; even at zero cost no test beat holding.
- **One definition.** One bandwidth, one window (38 days), the paper's tolerances. Other settings would find other
  shapes. The paper's strongest results were on small Nasdaq stocks, which cost more to trade and aren't tested here.
- **The ETF test has little power** (154 trades). It couldn't find a planted edge in the self-test either.
- The calendar-time account re-balances among open trades daily without charging for it, and with only one ETF
  trade open it is all-in on that trade.

## Sources

- Lo, A. W., Mamaysky, H. and Wang, J. (2000), "Foundations of Technical Analysis: Computational Algorithms,
  Statistical Inference, and Empirical Implementation", Journal of Finance 55(4), 1705-1765,
  https://doi.org/10.1111/0022-1082.00265 (working paper: NBER w7613, https://www.nber.org/papers/w7613)
- Edwards, R. D. and Magee, J. (1966), "Technical Analysis of Stock Trends", 5th ed. (the paper's source for the
  patterns and their usual direction)
- Nasdaq public chart data: `https://api.nasdaq.com/api/quote/<TICKER>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30`
  (SPY, QQQ, IWM with `assetclass=etf`). The chart endpoint reaches SPY's first day (1993-01-29).
- US Treasury daily T-bill rates: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<YEAR>&page&_format=csv`
- Yahoo Finance chart API (context only: SPY with dividends, BTC): `https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>`
- S&P 500 membership (via the PEAD study's committed files): https://github.com/fja05680/sp500 and
  https://en.wikipedia.org/wiki/List_of_S%26P_500_companies
- Jahan-Parvar, M. R. and Zikes, F. (2019), "When do low-frequency measures really measure transaction costs?",
  Federal Reserve FEDS 2019-051, https://doi.org/10.17016/FEDS.2019.051 (effective spreads 2003-2017: Dow 30 4.3
  bps, S&P 500 6.1 bps, S&P 400 9.1 bps, S&P 600 20 bps)
- D'Avolio, G. (2002), "The market for borrowing stock", Journal of Financial Economics 66(2-3),
  https://doi.org/10.1016/S0304-405X(02)00206-4 (most stocks lend cheaply; the short borrow fee)
- McLean, R. D. and Pontiff, J. (2016), "Does Academic Research Destroy Stock Return Predictability?", Journal of
  Finance 71(1), https://doi.org/10.1111/jofi.12365

## Files and rerun

| File | What |
|---|---|
| `PLAN.md` | the plan, committed before any data, and its Amendments table |
| `patterns.py` | the pattern detector (the paper's ten definitions) |
| `calibrate.py` -> `calibration.json` | the bandwidth, fixed on simulated prices |
| `common.py`, `fetch.py` | paths, the gentle curl downloader (User-Agent "research-script"), the label filter |
| `prepare.py` -> `checks.json` | the price panel, data checks and the pattern scan |
| `core.py` | trades, the account, the random-entry nulls, the bootstrap, the paper's test, the paths |
| `selftest.py` -> `selftest.json` | the synthetic self-test |
| `fit.py` -> `train_results.json`, `frozen.json` | 2004-2018: holding-period choice, frozen |
| `score.py` -> `results.json` | the scored years, once |
| `extra.py` -> `extra.json` | year by year against the random entries (added after scoring; context) |
| `report.py` -> `TABLES.md` | all tables |

```
cd research/quant/round9/chartstocks
export R9CS_SCRATCH=<an empty scratch folder for raw downloads>  OMP_NUM_THREADS=1
P="nice -n 10 ../../../../.venv/bin/python -I"
$P calibrate.py; $P selftest.py           # ~1 min, no downloads
$P fetch.py                               # ~45 min: ~628 Nasdaq requests 2 s apart, 24 Treasury files, 2 Yahoo
$P prepare.py; $P fit.py; $P score.py; $P extra.py; $P report.py   # ~5 min
```

A rerun on a later day downloads newer prices. Nasdaq's split adjustment can change past closes after a new split,
so the results would move slightly, though not the verdict. Raw downloads go to `$R9CS_SCRATCH` and are not
committed.
