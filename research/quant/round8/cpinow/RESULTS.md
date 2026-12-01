# Kalshi CPI markets vs the free Cleveland Fed nowcast: results

## The answer

1. **The free forecast is not smarter than Kalshi's prices.** Kalshi's prices were the better guess in every check
   (headline CPI, the day before: error score 0.085 for Kalshi vs 0.106 for the forecast; lower is better). Mixing
   the two did not help either.
2. **Betting where the forecast disagrees did not make money.** On 21 releases it had never seen (Jan 2025 - Nov
   2026), the main rule (buy when the forecast is 5+ points above the price after fees) made **+3.6% per $1** on 32
   bets. All of that came from **one lucky 9-cent bet**; without it, -27%.
3. **The other versions did worse or were luck.** Core CPI: +30% on only 12 bets, but the "same as last month" guess
   did even better (+43%), so the forecast added nothing. Betting on the release morning: **-61%**. The "best" edge
   picked from the past (12 points): **-69%**.
4. **Nothing passed the test.** The bar was a chance of luck under 1.25% (P < 0.0125) and beating random picks. The
   best P was 0.28.
5. **In dollars (23 months, $2,000):** the main rule ends at **$2,141** ($1,982 without the lucky bet). T-bills:
   **$2,156**. Holding SPY: $2,357. BTC: $1,235. SOL: $774. The memecoin rule: about -5% a trade. Each bet could only
   be about **$24** (median) at prices that really traded.

**What it means for the owner.** Kalshi's inflation markets already know what the free Fed forecast knows, and more.
When the two disagree, Kalshi is usually right. This is not a way to grow $700-$2,000.

**Next action for you: none.**

---

## How it was done

- **Plan first.** PLAN.md was committed (Dec 1, 02:59 UTC) before any Kalshi price was read. The fit-period results
  and the one fitted choice (V4's X) were committed (05:31) before any test-period price was downloaded. No
  amendments.
- **Markets.** Every Kalshi market "Will CPI rise more than t% in <month>?" (headline, series KXCPI including the old
  CPI-yyMON events, from June 2021) and the core-CPI version (KXCPICORE, from June 2022): 989 markets on 114
  releases. Kalshi settles on the single-decimal month-over-month change the BLS publishes. Oct 2025 (never
  published) and Nov 2025 (no ordinary one-month change after the shutdown) were excluded in the plan.
- **The forecast.** The Cleveland Fed's daily nowcast of headline and core CPI (seasonally adjusted, month over
  month), from its public chart file. At each decision time: the latest value already published (it updates ~10:00
  New York time).
- **From forecast to probability.** How wrong the nowcast was the day before each BLS release in 2013-2024 (136
  months; headline error sd 0.15 points, core 0.16), smoothed with a normal kernel. A market "above t" pays YES when
  the unrounded change is at least t + 0.05.
- **Prices (trade-confirmed).** Kalshi's recorded best ask at the decision hour (hourly candles), counted only if a
  real trade on that same side happened in the hour before; we pay the higher of the ask and that trade's price.
  Only prices of 5-95 cents and spreads of 10 cents or less. Kalshi's taker fee (0.07 x P x (1-P) a contract,
  rounded up) on every bet. $1 per bet, held to settlement.
- **Decision times.** The day before (15:00 New York time) and the release morning (08:00; the market closes at
  08:25-08:29 and the BLS publishes at 08:30).
- **Split.** Fit: releases before 2025 (42 headline, 30 core), used only to choose V4's X. Test: 21 headline and 21
  core releases from Jan 15, 2025 to Nov 10, 2026, scored once.
- **Variants (k = 4):** V1 headline, day before, X = 5 points; V2 core, day before, X = 5; V3 headline, morning
  of, X = 5; V4 headline, day before, X fitted (12 points, the best fit-period return with at least 20 bets).
- **Unemployment: dropped (as the plan said).** The only keyless model forecast is the Chicago Fed's Real-Time
  Unemployment Rate Forecast, started Sep 2025 (~13 releases) with no downloadable archive of past values; consensus
  numbers are not keyless. Fed-rate odds (CME FedWatch, futures history) need an account or a paid feed.
- **The bar:** on the test releases, net return per $1 > 0 with P < 0.05/4 = 0.0125 (10,000 bootstrap resamples of
  releases), AND the share of random-bracket picks (same releases, same number of bets, same time and prices) doing
  at least as well < 0.0125, AND at least 10 bets in 5 releases.
- **Nulls:** random brackets (above); a "no-change" placebo (last month's number as the forecast, with its own error
  spread); buying every eligible side.

## Results

All tables: TABLES.md.

### The four rules, test period (the verdict)

| Rule | Bets (releases) | Won | Net return per $1 | 90% range | P | Random picks: mean, share >= rule | Passes |
|---|---|---|---|---|---|---|---|
| V1 headline, day before, X=5 | 32 (17 of 21) | 12 | **+3.6%** | -45% to +71% | 0.49 | -8.8%, 0.33 | no |
| V2 core, day before, X=5 | 12 (9 of 21) | 5 | +29.6% | -48% to +114% | 0.28 | +8.3%, 0.29 | no |
| V3 headline, morning of, X=5 | 24 (12 of 21) | 6 | -60.9% | -83% to -37% | 0.9998 | -24.9%, 0.95 | no |
| V4 headline, day before, X=12 (fitted) | 16 (10 of 21) | 3 | -68.9% | -91% to -46% | 0.9997 | -18.2%, 0.95 | no |

- V1 without its single best bet (a 9-cent "above 0.3%" YES on Nov 10, 2026 that paid 10x): **-27%**. V2 without
  its best: -12%.
- The forecast's bets looked like big edges (its probability averaged 48-55% on sides priced 28-33 cents) but won
  only 19-42% of the time. Most bets (69-83%) were on the "lower inflation" side.
- Fit period (2021-2024): V1 -24% (41 bets), V2 -18% (23), V4 -18% (32). V3 had no fit bets: Kalshi had no trading
  before 08:00 New York time on release mornings in 2022-2024.

### Placebo and sensitivities, test period (reported, not judged)

| Rule | Main | No-change placebo | Gaussian errors | Errors 2021-24 only | Price = quote only |
|---|---|---|---|---|---|
| V1 | +3.6% | -44.7% | -8.4% | -2.8% | +3.8% |
| V2 | +29.6% | **+42.6%** | +18.4% | +45.7% | +33.2% |
| V3 | -60.9% | -58.6% | -65.3% | -39.1% | -58.9% |
| V4 | -68.9% | -41.5% | -24.6% | -33.6% | -68.7% |

For core CPI the naive "same as last month" guess did better than the nowcast: whatever V2 earned did not come from
the nowcast. Buying every eligible side lost 3-22% per $1 (headline day before -8.1%, release morning -21.6%; core
-2.6% and -15.1%): the average taker loses to fees and the spread.

### Calibration: Kalshi vs the forecast (Brier score, lower is better; markets with a trade in the hour before)

| Period | Series, decision | Markets | Kalshi | Nowcast | No-change | Half-half blend |
|---|---|---|---|---|---|---|
| Fit | headline, day before | 100 | **0.132** | 0.207 | 0.370 | 0.156 |
| Fit | core, day before | 48 | **0.136** | 0.196 | 0.179 | 0.149 |
| Test | headline, day before | 85 | **0.085** | 0.106 | 0.269 | 0.090 |
| Test | headline, morning of | 63 | **0.068** | 0.116 | 0.284 | 0.084 |
| Test | core, day before | 36 | **0.148** | 0.168 | 0.160 | 0.150 |
| Test | core, morning of | 44 | **0.116** | 0.139 | 0.181 | 0.117 |

Kalshi's prices were roughly calibrated (by price bin, the share that paid YES tracked the price; TABLES.md). The
nowcast itself did fine in the test period (headline error sd 0.12 points, mean miss 0.08; it hit the exact
single-decimal figure 9 times in 21, core 8 in 21), but the market already had that information and more.
Between the day before and the release morning, prices moved about 1 point closer to the outcome on average.

### Each test release

TABLES.md lists every bet of every rule by release (strike, side, price, the forecast's probability, won/lost).
V1 lost money in 10 of the 17 releases where it bet, and lost every bet in the four releases before the lucky one.

### Capacity at real volumes, and accounts

| Rule | Median $ a bet that really traded at that price in the hour | $2,000 becomes (23 months) | $700 becomes |
|---|---|---|---|
| V1 | $24 | $2,141 ($1,982 without the lucky bet) | $679 |
| V2 | $90 | $2,202 ($1,940 without its best bet) | $1,060 |
| V3 | $45 | $1,441 | $352 |
| V4 | $15 | $1,683 | $491 |

Each bet stakes at most 10% of the account and at most what takers really bought on that side, at or below our
price, in the hour before. Headline CPI events trade a lot over their life (median ~820,000 contracts in the test
period; core ~88,000), but the hour before a decision is thin: only 85 of 185 headline markets had any trade in it.
The accounts count betting profit only; idle cash could also earn interest.

## Compared with the alternatives (Jan 14, 2025 - Nov 30, 2026, $2,000)

| Option | $2,000 becomes | Effort |
|---|---|---|
| The main rule (V1) | $2,141 (one lucky bet; $1,982 without it) | an account, a check each release, 1-4 small bets a month |
| 3-month T-bills (4.00% average) | $2,156 | none |
| Holding SPY (dividends in) | $2,357 | none |
| Holding BTC | $1,235 | none |
| Holding SOL | $774 | none |
| Staking SOL (~5% a year on top) | ~$848 | little |
| The memecoin rule | about -5% a trade | the bot |

## What it would take in practice ($700 - $2,000)

- **This is betting on event outcomes.** Kalshi is a US exchange regulated by the CFTC; it verifies identity and is
  open only to people in some places, and state and national rules on event contracts are changing. Check what is
  allowed where you live first.
- A funded account, the nowcast page and the Kalshi page each release day (about once a month for each series),
  and buying at the ask. Bets would be small: tens of dollars at prices that really traded.
- Fees of up to 1.75 cents a contract near 50 cents, more as a share of cheap contracts.
- None of that is worth doing: the rule did not beat the market.

## Honesty

- **Order of work:** listing with prices dropped (02:50 UTC) -> nowcast file and plan (committed 02:59) -> fit
  candles and trades (03:02-05:31) -> fit scored, V4's X chosen, committed (05:31) -> test candles and trades
  (05:33-06:45) -> test scored once (06:46) -> extras (one-bet check, account without the best bet, BLS
  cross-check).
- **Variants:** 4 (k = 4) plus the reported sensitivities and placebo. Nothing from the test period changed any
  rule. No amendments.
- **What was seen when:** before the plan, the nowcast history (including 2013-2024 actuals, used for the error
  spread) and one summary of fit-period errors; no Kalshi price. A first download stored candle prices divided by
  100; it was caught on 7 markets and redone before anything was scored. After scoring, a label fix re-ran both
  periods with identical numbers.
- **Checks:** Kalshi's result agreed with the Cleveland Fed's first-release figure (rounded) on all 989 markets.
  Today's BLS figures differ from the first release in many months (seasonal revisions), so the study uses first
  releases.
- **Blinding:** nothing about pump.fun, memecoins or the owner's bot was opened; the listing filter dropped no
  market. No exposure to log.

## Limits

- 21 test releases a series: a small real edge could not be told from luck, and one bet can swing a result.
- Hourly candles: the book between hours is unseen; trade confirmation within the hour drops more than half the
  markets. Kalshi's historical depth is unknown; capacity is what takers really bought in the hour.
- The nowcast archive is taken as what was published each day (the Cleveland Fed describes it as real-time); I
  could not check that it was never recomputed.
- Today's fee formula was applied to 2021-2022 too. Kalshi's interest on balances was ignored.
- The error spread came from 2013-2024; 2021-2024 errors were larger (sd 0.22) and the test period's smaller (0.12).
  Both alternatives are in the sensitivity table; neither changes the verdict.
- The BLS API v1 allowed one call (2013-2022) before its daily limit for keyless use was reached on this shared
  network; the first-release figures come from the Cleveland Fed file and agree with every Kalshi result.

## A forward paper test?

Not proposed: nothing passed.

## Sources

| Data | Where (public, no key) | Used for |
|---|---|---|
| Kalshi series, markets, candles, trades, fee log | https://api.elections.kalshi.com/trade-api/v2 (`/series`, `/historical/markets`, `/markets`, `/historical/markets/{t}/candlesticks`, `/series/{s}/markets/{t}/candlesticks`, `/historical/trades`, `/markets/trades`, `/series/fee_changes`); spec https://docs.kalshi.com/openapi.yaml | markets, rules, results, hourly bid/ask, trades |
| Kalshi fees | https://kalshi.com/docs/kalshi-fee-schedule.pdf ; https://help.kalshi.com/trading/fees | 0.07 x C x P x (1-P), rounded up |
| Cleveland Fed nowcast | https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting ; https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json | daily nowcasts 2013-2026, first-release actuals, release dates |
| BLS | https://api.bls.gov/publicAPI/v1/timeseries/data/ (CUSR0000SA0, CUSR0000SA0L1E) | cross-check |
| Chicago Fed | https://www.chicagofed.org/research/data/chicago-fed-labor-market-indicators/latest-release | why unemployment was dropped |
| T-bills | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_bill_rates (and 2026) | comparison |
| SPY | https://query1.finance.yahoo.com/v8/finance/chart/SPY | comparison |
| BTC, SOL | https://data-api.binance.vision/api/v3/klines | comparison |

## Files and rerun commands

Folder `research/quant/round8/cpinow/`: PLAN.md, RESULTS.md, TABLES.md, releases.csv and nowcast_daily.csv (parsed
nowcast file), results_fit.json, results_test.json, fit_choice.json, extra.json, compare.json, bls_check.json;
scripts common.py, list_kalshi.py, parse_nowcast.py, fetch.py, score.py, report.py, extra.py, compare.py,
bls_check.py.

    R=research/quant/round8/cpinow; S=<empty scratch folder>; P=".venv/bin/python -I -B"
    curl -s -A research-script -o $S/clev/nowcast_month.json \
      "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en"
    $P $R/parse_nowcast.py --json $S/clev/nowcast_month.json --out $R/releases.csv --daily $R/nowcast_daily.csv
    $P $R/list_kalshi.py --out $S/klist                    # ~1 min; prices dropped, results sealed
    $P $R/fetch.py jobs --klist $S/klist --out $S/jobs/jobs.jsonl
    $P $R/fetch.py get --jobs $S/jobs/jobs.jsonl --period fit --out $S/kfit --max-seconds 6900    # ~2.5 h, rerun to resume
    $P $R/score.py --period fit --jobs $S/jobs/jobs.jsonl --data $S/kfit --klist $S/klist --out $R/results_fit.json
    $P $R/fetch.py get --jobs $S/jobs/jobs.jsonl --period test --out $S/ktest --max-seconds 6900  # ~1.2 h
    $P $R/score.py --period test --x4 0.12 --jobs $S/jobs/jobs.jsonl --data $S/ktest --klist $S/klist \
        --out $R/results_test.json --rows-out $S/rows_test.jsonl
    $P $R/extra.py --rows $S/rows_test.jsonl --jobs $S/jobs/jobs.jsonl --out $R/extra.json
    # comparison data: Treasury bill CSVs 2025-2026, Yahoo SPY chart, Binance BTCUSDT/SOLUSDT klines into $S/compare
    $P $R/compare.py --data $S/compare --out $R/compare.json
    $P $R/report.py --fit $R/results_fit.json --test $R/results_test.json --compare $R/compare.json --out $R/TABLES.md

Raw downloads were kept in a scratch folder and deleted at the end. A rerun reads the same settled history; only
the comparison prices and Kalshi's archive cutoff can change.
