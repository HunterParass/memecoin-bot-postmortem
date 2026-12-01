# Volume spikes: do busy days predict winners? Results (Dec 1, 2026)

## The answer

1. **No.** None of the 5 tests passed. Buying S&P 500 stocks or big Binance coins after an unusually busy day or
   week never beat plain holding of the index or the coin basket by a margin that luck can't explain.
2. **Stocks, the textbook version** (busy week, small price move, 2019 - Nov 2026): **$2,000 became $4,749**,
   against **$4,875** in an equal-weight S&P 500 fund. Before costs the picks were about 1.3% a year ahead;
   trading costs (about 1.7% a year) ate all of it. In 2004-2018 the same picks were behind even before costs.
3. **"Big green day on big volume = buy"** lost to the index by 2.8% a year on stocks ($4,088 against $5,082) and
   had no reliable edge on coins. **"Big red day on big volume = capitulation, buy"** lost 1.5% a year on stocks
   and 0.8% a year on coins. The same big moves on *normal* volume did no worse, so the volume told you nothing.
4. **Coins** (2024 - Nov 2026): every rule lost 30-41% a year, about like the basket of the 50 biggest coins (-40%
   a year). Holding BTC made +11% a year over the same days. The best-looking coin rule (+14.5% a year better than
   the basket) held about 2 coins, was not significant (P 0.09, needed below 0.01) and lost 10% a year against the
   basket in 2018-2023.
5. **"Volume confirms price" is not an edge here.** Holding SPY ($2,000 -> $5,762 in 2019-2026, before
   dividends) beat every stock rule; holding BTC, and even T-bills, beat every coin rule.

**What it means for the owner:** add volume spikes to the list of chart signals that don't pay after costs. A
busy-day signal is not a reason to buy a stock or a coin. Nothing here needs a paper test.

**Next action for you: none.**

## How it was done

- **The idea tested.** Gervais, Kaniel & Mingelgrin (2001) found that NYSE stocks whose trading volume on a day
  (or in a week) was unusually high against their own previous 50 days, with an ordinary price move, beat stocks
  with unusually low volume over the next 20 trading days: about +0.5% per 20 days for big stocks (long high,
  short low), before costs, 1963-1996. Here the same classes were rebuilt for S&P 500 stocks (2004 - Nov 2026) and
  for the ~50 most traded Binance coins (2018 - Nov 2026), after costs, plus the two beginner rules.
- **Classes (the paper's own rule).** A name is "high volume" when its volume on the day (or its average daily
  volume in the week) beats at least 90% of the same-length periods in the 50 days before; "low volume" when it is
  below at least 90%; "normal return" (the small price move) when the day's or week's return sits in the middle 40%
  of its own returns over those periods.
- **Beginner rules.** "Up on high volume": a daily rise of at least 2 of the stock's (coin's) own usual daily moves
  (standard deviations over the last 50 days) on at least twice its 50-day average volume. "Down on high volume":
  the same fall.
- **Trading.** Stocks trade at the next day's close after the signal (the full volume is known only after the
  close); coins at the signal candle's close (00:00 UTC). Holds overlap: with a hold of K weeks (or H days) the
  money is split into K (H) sub-accounts, each buying the newest picks in equal weights and holding them unchanged.
  When there are no picks, that slice sits in the benchmark.
- **Costs per side.** Stocks: $0 commission, half-spread plus slippage 0.10-0.25% by liquidity (doubled on a day
  the stock moved more than 4%), a 0.5% a year borrow fee on shorts; the equal-weight index fund pays 0.20% a year.
  Coins: Binance's 0.10% fee plus 0.05-0.25% slippage by liquidity; the coin basket pays the same costs.
- **Time split.** Every choice (day or week window, hold length) was made on the fit years (stocks 2004-2018,
  coins 2018-2023) and frozen in `frozen.json` (commit 39f4b10) before the scored years (stocks 2019 - Nov 2026,
  coins 2024 - Nov 2026) were run once.
- **The bar (k = 5 tests).** A test passes only if, on the scored years, (1) it beats its benchmark with a centred
  block-bootstrap P below 0.01 (0.005 for each market arm of T4 and T5), and (2) fewer than 1% (0.5%) of 1,000
  random portfolios of similar-size names, bought on the same days with the same holds and costs, did at least as
  well (the uncentred position). The plan, with its amendments, is in `PLAN.md`.

## Results

### The fit-period relation (before any choice; next 20 trading days for stocks, 28 days for coins, % against the equal-weight universe)

| | stocks 2004-2018 | coins 2018-2023 |
|---|---|---|
| High volume, normal return (day window) | -0.20 | -3.9 |
| Normal volume, normal return (day window) | -0.04 | -0.2 |
| Low volume, normal return (day window) | -0.11 | -0.9 |
| High volume, normal return (week window) | 0.00 | -2.0 |
| Normal volume, normal return (week window) | +0.07 | -1.4 |
| Up on high volume (events) | -0.00 (8,995) | -0.7 (1,043) |
| Down on high volume (events) | +0.05 (11,222) | -5.1 (645) |

In the fit years there was no high-volume premium in S&P 500 stocks (high volume did slightly worse), and in coins
busy names did clearly worse; coins that fell hard on big volume kept lagging by about 5% over the next 4 weeks.
Full tables by shock decile (quintile for coins), window and horizon are in `TABLES.md`.

### The five frozen tests on the scored years (run once)

| Test | Frozen choice | Rule growth/yr | Benchmark/yr | Difference (log/yr) | P (centred) | Random-null position | Verdict |
|---|---|---|---|---|---|---|---|
| T1 Stocks, high volume + small move, long-only | week window, 10-week hold | +11.6% | +11.9% (EW index) | -0.3% | 0.59 | 0.002 | fail |
| T2 Stocks, long high / short low volume | day window, 10-week hold | +0.1% | 0 (cash) | +0.1% | 0.47 | 0.021 | fail |
| T3 Coins, high volume + small move, long-only | day window, 4-week hold | -30.1% | -39.5% (basket) | +14.5% | 0.09 | 0.002 | fail |
| T4 Up on high volume, stocks | 50-day hold | +9.5% | +12.5% | -2.8% | 0.98 | 0.93 | fail |
| T4 Up on high volume, coins | 20-day hold | -41.3% | -44.0% | +4.7% | 0.29 | 0.084 | fail |
| T5 Down on high volume, stocks | 50-day hold | +10.9% | +12.5% | -1.5% | 0.87 | 0.55 | fail |
| T5 Down on high volume, coins | 50-day hold | -40.9% | -40.5% | -0.8% | 0.64 | 0.41 | fail |

Needed: P below 0.01 (T4, T5 arms: 0.005) **and** a random-null position below the same. T1 and T3 beat almost all
random portfolios of similar normal-volume names (position 0.002) but not their benchmark; T3 came closest to its
benchmark bar and still missed it ninefold. Worst falls: long-only stock rules -36% to -37%, coin rules -84% to
-88%. Block lengths of 2, 8 and 13 weeks give the same picture (`TABLES.md`).

### Dollars, positions and trading (scored years, $2,000 at the start)

| Test | $2,000 became | Benchmark | Names held at a time | New picks per signal | Traded a year (buys + sells, x account) | Cost a year |
|---|---|---|---|---|---|---|
| T1 | $4,749 | $4,875 | ~270 | ~28 a week | 10x | 1.7% |
| T2 | $2,015 | $2,000 | ~700 long + short | ~71 (long + short) a week | 17x | 2.8% |
| T3 | $710 | $467 | ~2 | ~2, in 24% of weeks | 14x | 3.2% |
| T4 stocks | $4,088 | $5,082 | ~135 | ~4, on 71% of days | 7x | 1.2% |
| T4 coins | $424 | $370 | ~12 | ~2, on 27% of days | 21x | 4.7% |
| T5 stocks | $4,521 | $5,082 | ~195 | ~5, on 76% of days | 7.5x | 1.2% |
| T5 coins | $432 | $442 | ~20 | ~4, on 11% of days | 6x | 1.5% |

### Why the textbook version failed on stocks (`diagnostics.json`, no verdict)

| T1, log growth a year minus the index fund | 2004-2018 | 2019-2026 |
|---|---|---|
| T1 picks, before costs | -0.8% | +1.3% |
| T1 picks, after costs | -2.8% | -0.3% |
| All normal-volume, normal-return names, before costs | +0.2% | -0.8% |
| All names held the same way (the structure's own cost), before costs | -0.1% | -0.2% |

The paper's premium showed up in 2019-2026 (busy-but-calm stocks about 2% a year ahead of calm normal-volume ones,
before costs: in line with the paper's ~0.25-0.5% per 20 days for big stocks) but had the opposite sign in
2004-2018, and even in the good years it was smaller than the cost of trading it. The small "practical" version
(only the 5 biggest volume jumps each week, ~48 names at a time) made +12.0% a year against the index's +11.9%
(P 0.48): the index's return for about 500 trades a year.

### Does volume add anything to a big move? (scored years, no verdict; normal volume = below 1.5x the 50-day average)

| | Up on high volume | Up on normal volume | Down on high volume | Down on normal volume |
|---|---|---|---|---|
| Stocks, log/yr against the index | -2.8% | -1.2% | -1.5% | -0.8% |
| Coins, log/yr against the basket | +4.7% | +9.3% | -0.8% | +0.2% |

On both markets the same move on normal volume did no worse (and on stocks slightly better) than on high volume.

## The owner's other options over the same dates ($2,000 at the start)

| | Stocks period: Jan 7, 2019 - Nov 30, 2026 | Coins period: Jan 7, 2024 - Nov 29, 2026 |
|---|---|---|
| T-bills (13-week) | $2,495 | $2,264 |
| Holding SPY (price only; dividends add ~1.3-1.8% a year) | $5,762 | $3,069 |
| Equal-weight S&P 500 fund (price only) | $4,875-$5,082 | |
| Holding BTC | $30,192 | $2,732 |
| Holding SOL (listed Aug 2020) | | $1,596 |
| SOL staked (~5% a year added) | | $1,838 |
| Best rule here | T1: $4,749 | T3: $710 |
| The memecoin rule (about -5% a trade) | 10 trades: ~$1,197; 20 trades: ~$717 | same |

## What it would take in practice ($700-$2,000)

- **T1 on stocks:** about 28 new S&P 500 names every Monday and 28 sales, ~270 positions held. On $2,000 that is
  about $7 a position, so it needs fractional shares (Schwab Stock Slices: S&P 500 stocks only, $5 minimum;
  Fidelity: $1). On $700 it is about $2.60 a position, below Schwab's minimum. Commissions are $0 at these brokers,
  but the spread still costs about 1.7% a year, and in a taxable account every sale is a taxable event (not
  modeled; it favours simply holding a fund).
- **The small version** (5 picks a week): ~10 trades a week, ~48 positions of ~$40 ($15 on $700). It matched the
  index; buying an equal-weight S&P 500 fund (0.20% a year) gets the same with no work.
- **Coins:** Binance's minimum order is 5 USDT, so even $700 can hold every rule's 2-20 coins; where Binance is
  not available to the owner, other exchanges' fees and spreads would differ. Every coin rule lost 30-41% a year.

## Honesty and limits

- **Survivorship (measured).** Nasdaq has prices for 67% of S&P 500 member-days in 2004-2018 and 93% in
  2019-2026; firms taken over or failed are mostly missing, and 4 companies (BRK.B, BF.B, FNMA, ANSS) could not be
  priced (Nasdaq lacks them; Yahoo answered 429 to the one request each). The missing failures flatter "down on high
  volume" most; it failed anyway. Coins: delisted pairs are included (201 of 591 coin histories).
- **Price only.** Stock returns (rules, index, SPY) carry no dividends, on both sides of each comparison.
- **Costs are on the high side** for big US stocks (round 8's tiers). Halving them would not rescue T1: its
  before-cost lead over the index was +1.3% a year in the good period and -0.8% in the other.
- **The scored years were not blind to the researcher** (general market knowledge); every choice was mechanical
  and made on the fit years. The coin fit choice for T4 (20 days: +23% a year in 2018-2023, against -13% for 10
  days) shows how noisy these fits are; it scored +4.7% (P 0.29).
- **Small coin samples.** The coin universe had only ~9-11 USDT pairs with $5M a day in 2018-2019; T3 and T4-coins
  held about 2 coins at a time. The coin basket's own result depends on how often it is rebalanced (in 2018-2023:
  -15% a year rebalanced weekly against 0% held 50 days), which is why each coin rule is compared with a basket
  rebalanced on its own schedule.
- **Bootstrap self-test:** on 200 pairs of random portfolios with no true difference, P fell below 0.01 in 0.5% of
  cases (T1 and T5 stocks) and below 0.05 in 4% (T1) and 7.5% (T5 stocks): about right, slightly loose at 5%.
- **Amendments** (all in `PLAN.md`): one baseline window for size and the coin universe; a coin crash is never
  split from its history unless a trading halt came first (LUNA's May 2022 crash stays a loss); a name needs a
  size to be picked (both fit grids rerun before freezing); the first scored run stopped in a reporting helper
  before any result was seen and was rerun unchanged.
- Departures from the paper: S&P 500 only (the paper's "large" group), 2004-2026, price-only returns, a one-day
  delay for stocks, overlapping weekly portfolios instead of non-overlapping 50-day intervals, and costs.

## Sources

- Gervais, S., Kaniel, R. & Mingelgrin, D. (2001), "The High-Volume Return Premium", Journal of Finance 56(3),
  877-919, https://doi.org/10.1111/0022-1082.00349 (working paper:
  https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2014/04/9901.pdf).
- Campbell, J., Grossman, S. & Wang, J. (1993), "Trading Volume and Serial Correlation in Stock Returns",
  Quarterly Journal of Economics 108(4); Conrad, J., Hameed, A. & Niden, C. (1994), "Volume and Autocovariances in
  Short-Horizon Individual Security Returns", Journal of Finance 49(4); Kaniel, R., Ozoguz, A. & Starks, L. (2012),
  "The High Volume Return Premium: Cross-Country Evidence", Journal of Financial Economics 103(2); D'Avolio, G.
  (2002), "The Market for Borrowing Stock", Journal of Financial Economics 66(2-3).
- Stock prices and volumes: Nasdaq's public chart endpoint, https://api.nasdaq.com/api/quote/AAPL/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30
  (one request per ticker); Yahoo's chart API, https://query1.finance.yahoo.com/v8/finance/chart/DDS (2 names).
- S&P 500 membership: round 8's PEAD study (`research/quant/round8/pead/`: members.csv.gz and the ticker map).
- Coins: https://data-api.binance.vision/api/v3/klines (daily candles), https://data.binance.vision (archive
  cross-check: 20 random pair-months, all candles identical), Binance's fee schedule
  https://www.binance.com/en/fee/schedule.
- T-bills: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_bill_rates&field_tdr_date_value=2024&page&_format=csv
  (one file a year).
- Fractional shares: https://www.businesswire.com/news/home/20200505005240/en/Introducing-Schwab-Stock-Slices;
  equal-weight fund fee: https://www.invesco.com/us/en/etf/sp-500-equal-weight-rsp.html.

## Files and rerun

| File | What |
|---|---|
| `PLAN.md` | the plan (committed before any price) and its amendments |
| `common.py`, `universe.py` | paths, the gentle getter, the name filter (hashes only), which Binance pairs count |
| `fetch.py`, `prepare.py` | downloads; panels and data checks (`checks.json`) |
| `core.py`, `study.py` | signals, the sub-account engine, costs, random null, bootstrap; relation, fit, score, diagnose |
| `report.py` -> `TABLES.md` | every table |
| `relation_fit.json`, `results_fit.json`, `frozen.json` | fit years and the frozen choices |
| `results_scored.json`, `relation_scored.json`, `diagnostics.json` | the scored run, context, T1 cost diagnostic |

Rerun (about 1.5 hours, mostly downloads; raw files go to a scratch folder named by `R9VOLSPIKE_RAW`):

```
export R9VOLSPIKE_RAW=<an empty scratch folder>
P="nice -n 10 <repository root>/.venv/bin/python -I"   # run from this folder
$P fetch.py meta && $P fetch.py klines crosscheck treasury nasdaq
$P prepare.py stocks && $P fetch.py yahoo && $P prepare.py stocks coins tbill
$P study.py relation fit && $P study.py fit && $P study.py score
$P study.py relation scored && $P study.py diagnose && $P report.py
```
