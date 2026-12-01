# FINRA daily short volume as a stock signal (S&P 500): results (Dec 1, 2026)

## The answer

1. **No. None of the 5 short-volume rules passed** (Jan 2021 - Nov 2026, years not used to pick them). 0 of 5 met
   the bar (P < 0.01). The smallest P was 0.21.
2. **The signal is real, but tiny.** Before costs, the most-shorted fifth of the S&P 500 did a bit worse than the
   least-shorted fifth: about **0.08% a week** in 2009-2020, as the papers say. But the rules that act on it cost
   **3-6% a year** to trade, which is more than that gap.
3. **Betting on it the way the papers do (long the least shorted, short the most shorted) lost money.** $2,000
   became **$1,729** (by the ratio) or **$1,404** (by its jump). T-bills turned $2,000 into **$2,439**. Simply
   skipping the most-shorted fifth was a tie: **$3,450** against **$3,494** for all members equally weighted.
4. **The best rule, the 10 least-shorted stocks swapped each month, made $4,070.** That beat the equal-weight index
   ($3,494) and was about level with SPY ($3,975, both without dividends). But 1 in 20 random 10-stock baskets did
   as well, the P was 0.21, and most of the lead came from two years (2022 and 2025). It also swaps about 9 of its
   10 stocks every month. That is luck-sized, not proof.
5. **FINRA's "short volume ratio" is not a count of bets against a stock.** It only covers trades done off the
   exchanges (a fifth to a third of all trading), and a market maker who sells to a buyer without owning the shares
   counts as a short seller. So a typical S&P 500 stock shows **39-52% "short" every day**. A 50% ratio on a retail
   site is normal, not a warning.

**What it means for the owner.** Don't pick stocks by the free FINRA short-volume ratio. It leans the right way
on average, but by less than it costs to follow. The rules here lost far less than the memecoin rule (about -5% a
trade), but none earned its work. One S&P 500 index fund, bought once, stays the simple winner.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` was committed (e93b8ae, Dec 1 03:14 UTC) before any short-volume file or price was
  read. Before it, only 37 header-only requests checked which FINRA dates exist (no content). Every later change
  is in its Amendments table, with the time and whether it came before its data was read. The code and a synthetic
  self-test (163a7c0, 52ea6fc), the data checks (d600498) and the frozen choices (70e3f2f, 06:13) were each
  committed before the next step. `score.py` ran once on the scored years (06:13).
- **Data.** FINRA's Reg SHO daily short-sale volume files, every trading day from Aug 3, 2009 (the CDN's first day)
  to Nov 30, 2026: the consolidated file from Aug 1, 2018 (its first day) and, before that, the same sum built from
  the per-facility files (on 24 check days the two matched exactly). No day was missing. Prices: Nasdaq's public
  chart data (split-adjusted closes), price only. Members: the PEAD study's point-in-time S&P 500 list (604
  companies with prices). T-bills: the Treasury's 13-week rate.
- **Matching FINRA's rows to companies** took most of the work (Amendments 1-3). The member list often shows
  today's ticker for years when the company traded under another one (Meta was FB, Alphabet's class A was GOOG
  until 2014, S&P Global was MHP, then MHFI), and some tickers belonged to another security in other years (BNY
  was a municipal fund before 2026; JEF was the old Jefferies, now it is Leucadia's). Each company's FINRA rows
  were matched by volume: the FINRA symbol whose daily volume moves with the company's Nasdaq volume (25 old
  tickers linked, 142 of 150 gaps filled by search), and every company-year was checked the same way (none fails
  the final check). This used volumes only, before any return was computed.
- **The signal.** The short ratio = short volume / total volume, summed over the last 5, 10 or 20 trading days,
  using files up to the signal day (posted by 6 pm ET that day). The "jump" = that ratio minus the stock's own
  ratio over the 60 days before. Signal at the last close of each week or month; trade at the next day's close.
- **The 5 tests (k = 5), each tuned on 2009-2020 only:** T1 hold all members except the most-shorted fifth; T2
  long the least-shorted fifth, short the most-shorted fifth; T3 the same by the jump; T4 the 10 or 20 stocks whose
  ratio dropped most ("shorts leaving"); T5 the 10 or 20 least-shorted stocks. The grid: 5/10/20 days, weekly or
  monthly, and the direction (the papers' "high ratio is bad" or the reverse), plus N for T4/T5: 84 runs. Each test
  froze its best run after costs. All 5 picked monthly trading and the papers' direction.
- **Costs (fixed in the plan):** 0.10-0.25% per side by the stock's daily dollar volume (0.05% spread above $500M
  a day, plus 0.05% slippage), doubled on a day the stock moved more than 4%; $0 commission. Shorts: 1% a year to
  borrow, no interest on the short sale's cash. Stress check: costs x2, borrow 3%.
- **Benchmarks:** long-only tests against the equal-weight index of all eligible members (rebalanced monthly, same
  costs); long-short tests against T-bills (a retail long-short account earns nothing on its cash).
- **The bar (each test, P < 0.05/5 = 0.01):** (a) growth above the benchmark after costs (mean monthly log return
  difference), block bootstrap of months (3-month blocks, 10,000 draws, centred on zero; the uncentred share is
  shown too); and (b) fewer than 1% of 1,000 random portfolios of the same size and turnover did as well (an
  uncentred count). Each rule holds one portfolio at a time, so the test is on its own monthly series.
- **Self-test before real data:** on made-up data the code found a planted signal (P 0.0005 or less, better than
  all random portfolios) and, over 40 no-signal runs, never passed; the rules' positions among random portfolios
  averaged 0.57 and 0.51 (0.5 expected).

## Results

All tables are in `TABLES.md`. Price returns throughout. "Gap" = growth a year over the benchmark.

### First, the fitting years (Dec 2009 - Dec 2020): next-period return by short-ratio fifth, before costs

Each fifth's average return minus the average of all eligible members (about 60-100 stocks per fifth).

| Signal | Least shorted (fifth 1) | 2 | 3 | 4 | Most shorted (fifth 5) | 5 minus 1, t |
|---|---|---|---|---|---|---|
| 20-day ratio, next week | +0.047% | +0.000% | +0.000% | -0.014% | -0.035% | -2.62 |
| 5-day ratio, next week | +0.041% | -0.001% | -0.005% | -0.003% | -0.033% | -2.26 |
| 20-day ratio, next month | +0.123% | -0.086% | +0.045% | -0.062% | -0.022% | -1.23 |
| 20-day jump, next week | +0.031% | +0.019% | -0.008% | -0.003% | -0.040% | -3.03 |
| 5-day jump, next month | +0.041% | -0.012% | +0.127% | -0.082% | -0.074% | -1.26 |

The papers' direction holds weekly (about 4% a year between the two ends, before any cost) and fades at a month.
In the scored years the level signal kept the same sign but weaker (t -1.3 to -1.6) and the jump signal vanished
(t -1.0 to +0.5).

### The 5 frozen rules on the scored years (Jan 4, 2021 - Nov 30, 2026, 71 months), scored once

| Rule (frozen) | A year | $2,000 became | Benchmark | Gap a year | P (centred / uncentred) | Random as good | Worst fall | Passes? |
|---|---|---|---|---|---|---|---|---|
| T1 skip the most-shorted fifth (10 days, monthly) | 9.7% | $3,450 | index $3,494 | -0.2% | 0.81 / 0.64 | 14.6% | -21% | no |
| T2 long-short by level (10 days, monthly) | -2.4% | $1,729 | T-bills $2,439 | -5.8% | 0.99 / 0.98 | 4.2% | -16% | no |
| T3 long-short by jump (10 days, monthly) | -5.8% | $1,404 | T-bills $2,439 | -9.3% | 1.00 / 1.00 | 26.3% | -34% | no |
| T4 shorts leaving, 20 stocks (5 days, monthly) | 4.8% | $2,638 | index $3,494 | -4.8% | 0.98 / 0.98 | 66.1% | -25% | no |
| T5 least shorted, 10 stocks (10 days, monthly) | 12.8% | $4,070 | index $3,494 | +2.6% | 0.21 / 0.28 | 5.0% | -16% | no |
| Equal-weight index (benchmark) | 9.9% | $3,494 | | | | | -23% | |
| SPY, price only | 12.3% | $3,975 | | | | | -25% | |

"Random as good" is the share of 1,000 random portfolios with the same size and turnover that grew at least as
much (the bar needs under 1%).

### Before and after costs (scored years)

| Rule | Gap before costs | After | Stress (costs x2, borrow 3%) | Costs a year | Names changed a month |
|---|---|---|---|---|---|
| T1 | +0.4% | -0.2% | -0.9% | 0.7% | 50 of ~400 |
| T2 | -0.5% (spread +2.9% minus T-bills 3.4%) | -5.8% | -12.2% | 4.3% | 52 long, 49 short, of 99 each |
| T3 | -2.3% | -9.3% | -17.4% | 6.0% | 73 long, 71 short, of 99 each |
| T4 | -1.0% | -4.8% | -8.6% | 3.8% | 19 of 20 |
| T5 | +5.9% | +2.6% | -0.7% | 3.3% | 9 of 10 |

T5 by calendar year (rule / index): 2021 +26% / +30%, 2022 -3% / -13%, 2023 +19% / +13%, 2024 +8% / +11%, 2025
+24% / +9%, 2026 (to Nov 30) +5% / +13%. On the fitting years it was +0.6% a year ahead of the index (P 0.37).

## Compared with the owner's other options (Jan 4, 2021 - Nov 30, 2026, $2,000)

| Option | $2,000 became | Worst fall | Notes |
|---|---|---|---|
| T-bills | $2,439 | 0% | 3.4% a year |
| SPY, price only / with dividends | $3,975 / $4,291 | -25% | one purchase |
| Equal-weight S&P 500 (this study's index) | $3,494 | -23% | price only |
| Best rule here: 10 least-shorted stocks | $4,070 | -16% | ~18 orders a month; not proven |
| Long-short by the ratio (the papers' bet) | $1,729 | -16% | needs margin and shorting |
| BTC (Coinbase) | $3,719 | -77% | |
| SOL / SOL staked (~5% a year) | $57,417 / ~$76,570 | -96% | hindsight on one winner |
| The memecoin rule | about -5% a trade | | |

## What it would take in practice ($700 - $2,000)

- **T5 (the closest):** 10 stocks at $70-200 each. On the last signal (Oct 30, 2026) it picked HWM, BAC, KLAC,
  COO, PTC, FLEX, NRG, CSGP, BKNG and IBKR; at Nasdaq's Nov 30 closes one cost more than $200 a share (HWM, $221),
  so fractional shares help (many brokers allow $1-5 orders). It replaces about 9 of 10 stocks every month: about 9
  sells and 9 buys a month (about 210 orders a year), about 3.3% a year in modelled costs ($66 on $2,000), and
  every sale can be a taxable event in many countries. You would also need the FINRA file each month and a script to rank ~500 stocks.
- **T4:** 20 stocks at $35-100 each; nearly all 20 change every month (about 38 orders a month).
- **T1:** about 400 stocks: not possible with $2,000 in a sensible way (about $5 a stock, ~100 orders a month).
  An equal-weight S&P 500 fund does the "everything" part in one purchase.
- **T2/T3 (the papers' bet):** a margin account (at least $2,000 of equity in the US) that can short about 100
  stocks at once at about $20 each, plus 100 long; most brokers can't short fractional shares, and borrow fees and
  no interest on the cash come on top. Not practical at this size, and it lost money anyway.

## Honesty

- **Variants:** 5 tests, 84 runs on 2009-2020 only; the 5 choices were committed (70e3f2f, 06:13 UTC) before the
  scored years were run, once. Context lines (no verdict): before costs, costs x2 with 3% borrow, the gap to SPY,
  the by-year split, the scored-years relation by fifth, BTC/SOL/SPY with dividends.
- **Timeline (UTC, Dec 1):** 03:05-03:13 the brief, `ideas.md` sections 1 and 3, the anomalies and PEAD methods,
  FINRA's description page, 37 header-only requests; 03:14 plan committed; 03:15-03:22 SPY's dates, the 24 seam
  days, the synthetic self-test (it found a flaw in the random null, fixed before any real data: logged); 03:16-03:57
  Nasdaq prices (the job hit its 30-minute limit at 542 of 611 tickers and was resumed); 03:22-06:09 FINRA files
  (one file at a time, 1.1 s apart; the job hit its 2-hour limit near the end and was resumed); 03:50-05:35 trial
  runs of `prepare.py` on partial data showed the ticker problems (volumes only) and led to Amendments 1-3; 06:12
  final data checks; 06:13 fitting run and frozen choices; 06:13 scored run, once; afterwards context, tables and
  this file.
- **What was seen before scoring:** FINRA and Nasdaq volumes, the ratio's level by year, single-day price moves
  beyond 50% (the planned look; all known real events). No return of any stock, rule or fifth on 2021-2026 was
  computed before the scored run. The fitting run saw only data up to Dec 31, 2020 (the panel is cut there).
- **After scoring:** nothing was changed or re-run.
- **Departures from the brief:** (1) price returns only (Nasdaq's data have no dividends; both sides alike; SPY
  with dividends shown for context); (2) weekly vs monthly was part of each test's tuning instead of a separate test
  (k stays 5), and the direction was chosen on the fitting years instead of assumed; (3) "shorts leaving" is a drop
  in the short ratio against its own 60-day average (raw short volume mostly moves with total volume); (4) the
  long-short tests are measured against T-bills, since a retail account earns nothing on short-sale cash; (5) SOL
  and SPY-with-dividends came from one Yahoo request each, BTC from Coinbase's public candles.

## Limits

- **FINRA's files are not short interest.** They count short sales reported to FINRA's facilities (off-exchange:
  wholesalers filling retail orders, dark pools) during market hours. That was 20-25% of a stock's total volume in
  2009-2021 and 31-36% in 2024-2026. Exchange trades are missing, and market makers' hedging shorts are in. The
  ratio's typical level rose from 39% (2009) to 52% (2025) for everyone; ranking within each week removes that drift.
- **Survivorship:** Nasdaq has no prices for most companies that were taken over or went bankrupt. Priced members
  covered 64% of member days in 2009, 91% in 2021 and 99% in 2026. The missing companies sat in every fifth (in
  2021-2026: 6% of the least-shorted fifth, 4-5% of the others; in 2009-2014: 29-31% of the two ends, 25% of the
  middle), so the bias hits both sides about alike, slightly more the least-shorted end.
- **Price only:** levels are 1.5-2% a year below total return, for the rules and the index alike.
- **Costs and borrow are assumed,** not measured. At $100-200 orders market impact is nil; spreads on fast days can
  be wider.
- **Ticker matching by volume:** a few company-blocks stayed unmatched (S&P Global 2013, Johnson Controls 2012,
  Welltower parts of 2009 and 2018, Graham Holdings 2009, Eversource early 2015); those stocks were simply not
  eligible then. FINRA may correct a file on a later day; the CDN serves the latest version (rare).
- **Only S&P 500 stocks.** The papers found stronger effects in smaller stocks, which cost more to trade and short.

## Sources

- FINRA, Daily Short Sale Volume Files (fields, timing, coverage):
  https://www.finra.org/finra-data/browse-catalog/short-sale-volume-data/daily-short-sale-volume-files
- FINRA daily files: `https://cdn.finra.org/equity/regsho/daily/CNMSshvol<YYYYMMDD>.txt` (consolidated, from Aug 1,
  2018); `FNSQshvol`, `FNYXshvol`, `FNRAshvol`, `FNQCshvol` (per facility, from Aug 3, 2009)
- Nasdaq public chart data: `https://api.nasdaq.com/api/quote/<TICKER>/chart?assetclass=stocks&fromdate=2009-01-01&todate=2026-11-30`
  (SPY with `assetclass=etf`)
- US Treasury daily bill rates: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<YEAR>&page&_format=csv`
- Coinbase public candles (BTC): `https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400`
- Yahoo Finance chart API (SPY with dividends, SOL; one request each): `https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>`
- S&P 500 membership (via the PEAD study's committed files): https://github.com/fja05680/sp500 and
  https://en.wikipedia.org/wiki/List_of_S%26P_500_companies
- Diether, K. B., Lee, K.-H. and Werner, I. M. (2009), "Short-Sale Strategies and Return Predictability", Review of
  Financial Studies 22(2), https://doi.org/10.1093/rfs/hhn047
- Boehmer, E., Jones, C. M. and Zhang, X. (2008), "Which Shorts Are Informed?", Journal of Finance 63(2),
  https://doi.org/10.1111/j.1540-6261.2008.01324.x
- D'Avolio, G. (2002), "The market for borrowing stock", Journal of Financial Economics 66(2-3),
  https://doi.org/10.1016/S0304-405X(02)00206-4

## Files and rerun

| File | What |
|---|---|
| `PLAN.md` | the plan, committed before any data, and its Amendments table |
| `common.py`, `fetch_finra.py`, `fetch_prices.py` | paths, the gentle curl downloader (User-Agent "research-script"), the downloads |
| `finra.py`, `seam.py` -> `seam.json` | reading FINRA's files; the consolidated vs per-facility check |
| `prepare.py` -> `checks.json` | the panel, the ticker matching by volume, all data checks |
| `volcheck.py` | the exploration behind Amendment 2 (volumes only) |
| `core.py` | signals, the portfolio engine, the random null, the statistics |
| `selftest.py` -> `selftest.json`; `smoke.py` | the synthetic self-test; an end-to-end run on made-up data |
| `fit.py` -> `train_results.json`, `frozen.json` | the 2009-2020 relation, grid and frozen choices |
| `score.py` -> `results.json` | the scored years |
| `context.py` -> `context.json` | SPY with dividends, BTC, SOL over the scored span |
| `report.py` -> `TABLES.md` | all tables |

```
cd research/quant/round8/shvolume
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
$P fetch_prices.py spy                         # SPY's dates (the trading calendar)
$P fetch_finra.py seam; $P seam.py             # 24 check days + monthly ADF sample (~5 min)
$P fetch_finra.py cnms fac fnra                # ~8,900 FINRA files, 1.1 s apart (~2 h 50 min)
$P fetch_prices.py nasdaq treasury context     # ~612 Nasdaq requests, 2 s apart (~25 min)
$P selftest.py; $P prepare.py; $P fit.py; $P score.py; $P context.py; $P report.py   # ~6 min
```

Raw downloads go to the scratch folder named in `common.py`; they are not committed and were deleted after this
run. A rerun on a later day gets newer prices; Nasdaq's split adjustment can change past closes after a new split
(small changes, not the verdict).
