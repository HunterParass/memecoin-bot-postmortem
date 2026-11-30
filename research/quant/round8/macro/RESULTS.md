# Recession signals for timing stocks (yield curve, Sahm rule, growth-trend): results (Nov 30, 2026)

## The answer

1. **No. None of the 5 recession-signal rules beat just holding US stocks by more than luck.** 0 of 5 passed (the
   bar was P < 0.005). Scored once on Jan 2000 - Nov 2026, after costs and each data release's delay, with
   settings chosen on 1949-1999 only. Holding turned **$2,000 into $17,195** (+8.3% a year).
2. **The famous one did worst: the inverted yield curve.** Selling stocks for T-bills while the 10-year yield was
   below the 3-month one (and for 12 months after) ended with **$10,105**. Until 2021 it roughly matched holding.
   Then the record 2022-2024 inversion kept it out of stocks for **42 of the last 59 months**, with no recession.
   $2,000 put in at the start of 2022 became **$1,931 instead of $3,206**.
3. **Growth-trend came closest, but not close enough.** Leave stocks only when unemployment is rising *and* prices
   are below their 10-month average. It made **$25,575** (+9.9% a year), and its worst fall was **-34% instead of
   -55%**. But almost all of that came from two bear markets (2000-03 and 2008-09). Random timing with the same time out
   did as well 1.4% of the time, and the bootstrap gave P = 0.11. Since it was published (2016), it trailed holding:
   **$6,334 against $8,698**.
4. **The Sahm rule rings late.** It switched on up to 6 months *after* most recessions began, usually after stocks
   had already fallen. It still dodged most of 2008 (-9% against -55%). But it ended with less money (**$15,201**), and
   gave a false alarm in 2024.
5. **None of them saw the fast crashes coming:** 1987, 2018, 2020 (except the curve, by luck of a 2019 inversion) and
   2022 (the 10y-2y curve caught part of it, late). "Any two of three" made the same money as holding
   (**$16,920**) with a -34% worst fall: within luck.

**What it means for the owner.** These signals do track the economy. The 10y-3m curve inverted 4 to 15 months
before each of the last 8 recessions. But stocks are not the economy. Stocks kept rising for 7 to 15 months after
the curve inverted in 1989, 2006 and 2019, and they bottom before unemployment peaks. Where a rule did cut the
crashes, it came from two well-timed exits (2000-03 and 2008-09): too few to tell skill from luck. Since these rules
became famous, all of them trailed holding. A plain index fund held through everything did as well or better, with
no decisions and no taxable sales.

**Next action for you: none.**

---

## How it was done

- **Plan first.** `PLAN.md` was committed (9d78d7d) before any data was downloaded. The settings were chosen on the
  fit years only and frozen in `frozen.json` (f545fa9) before the scored years were computed. Changes are in
  PLAN.md's Amendments table.
- **Market:** Ken French's US stock market (all NYSE/AMEX/Nasdaq stocks, value-weighted, with dividends). It runs
  daily to Sep 30, 2026, then SPY's total return to Nov 30, 2026. **Cash:** 1-month T-bills (French), then the
  Treasury's 13-week bill. **SPY** alone is a cross-check.
- **Monthly decisions, as a beginner could make them.** The switch is made at the close of each month's first
  trading day. It uses only what was public then:
  - **Yields:** last month's average (the Fed's H.15). Yields are never revised.
  - **Unemployment:** the rate up to two months back, as first published. This uses the Philadelphia Fed's
    real-time archive, and the 2025 shutdown's delayed September report and missing October are coded.
  - **Price:** last month's close.
- **Costs:** 0.05% of the money on every switch.
- **The rules (5 frozen tests):**

| Rule | Out of stocks (in T-bills) when | Setting chosen on 1949-1999 |
|---|---|---|
| Yield curve 10y-3m | the 10-year yield was below the 3-month bill (monthly average), and for H months after | H = 12 months (default 0 was beaten by more than 0.02 Sharpe) |
| Yield curve 10y-2y | the 10-year yield was below the 2-year | the plain rule (H = 0) |
| Sahm rule | 3-month average unemployment rose theta points above its low of the previous 12 months | theta = 0.3 (best of 0.3/0.4/0.5; all three trailed holding in 1949-1999) |
| Growth-trend (Livermore 2016) | unemployment above its 12-month average AND the market below its 10-month average | the published 10 and 12 months |
| Any two of three | at least two of: curve 10y-3m, Sahm, growth-trend say out | - |

- **The bar:** beat holding on Sharpe while keeping at least 85% of its yearly growth, or beat it on growth
  outright. Either way, it needed P < 0.005 twice:
  - against a block bootstrap of the months (12-month blocks);
  - against 10,000 random timings with the same time out of the market, the same out-spells and the same number of
    switches. This is the uncentred position: the share of random paths at least as good.

## Results (scored once: Jan 3, 2000 - Nov 30, 2026)

| Rule | Yearly growth | $2,000 became | Sharpe | Worst fall | Months in T-bills | Switches | P (Sharpe): bootstrap / random timing | Verdict |
|---|---|---|---|---|---|---|---|---|
| **Hold the market** | +8.3% | **$17,195** | 0.44 | -55% (-$1,091) | 0 | 0 | - | - |
| Yield curve 10y-3m | +6.2% | $10,105 | 0.37 | -47% | 104 of 323 (32%) | 8 | 0.75 / 0.41 | no evidence |
| Yield curve 10y-2y | +7.4% | $13,611 | 0.40 | -55% | 50 (15%) | 10 | 0.74 / 0.42 | no evidence |
| Sahm rule (0.3) | +7.8% | $15,201 | 0.50 | -34% | 86 (27%) | 14 | 0.36 / 0.14 | no evidence |
| Growth-trend | **+9.9%** | **$25,575** | **0.62** | -34% | 42 (13%) | 18 | 0.11 / 0.014 | no evidence |
| Any two of three | +8.3% | $16,920 | 0.52 | -34% | 68 (21%) | 16 | 0.30 / 0.11 | no evidence |
| *Trend alone (10-month average; round 6's rule, shown)* | +7.7% | $14,777 | 0.58 | -25% | 84 (26%) | 42 | - | not tested |

Growth P values for the same rules (bootstrap / random): 0.85/0.43, 0.82/0.40, 0.57/0.19, 0.21/0.032, 0.49/0.17.
Worst falls are daily, peak to trough. Every table, the fit-period grid, the sensitivities and the yearly returns
are in `TABLES.md`.

**Before and after the long inversion ($2,000):**

| | 2000-2021: rule (hold $10,728) | 2022 - Nov 2026: rule (hold $3,206) | Months in T-bills since 2022 |
|---|---|---|---|
| Yield curve 10y-3m | $10,464 | $1,931 | 42 of 59 |
| Yield curve 10y-2y | $10,925 | $2,492 | 26 of 59 |
| Sahm rule | $10,376 | $2,930 | 16 of 59 |
| Growth-trend | $20,027 | $2,554 | 4 of 59 |
| Any two of three | $14,452 | $2,342 | 20 of 59 |

**The 2022-2024 inversion.** It was the longest since 1953 in this data: 10y-3m negative for 25 months in a row
(Nov 2022 - Nov 2024, monthly averages; the record before was 18 months in 1978-80), and again in Mar-Apr 2025.
No recession followed (none declared by NBER as of Nov 2026). With the 12-month wait chosen on 1953-1999, the 10y-3m
rule sat in T-bills from Dec 2022 to May 2026. Over those months stocks nearly
doubled (+96%), while T-bills paid 18%. That single episode turned a rule that matched holding until 2021 into the
worst of the five. The 10y-2y version was out Aug 2022 - Sep 2024 (26 months, also a record). It caught part of
the 2022 fall (-15% against -26%), then missed most of 2023-2024.

**Before and after the rules became famous ($2,000; computed after the verdict, descriptive):**

| Years | Hold | Curve 10y-3m | Curve 10y-2y | Sahm | Growth-trend | Any two |
|---|---|---|---|---|---|---|
| 2000-2015 | $3,954 | $5,534 | $4,027 | $6,013 | $8,075 | $8,056 |
| 2016-2026 (after growth-trend's 2016 article) | $8,698 | $3,652 | $6,761 | $5,056 | $6,334 | $4,200 |

**The track record of each signal since 1950** (months from the switch-on to the recession's start; minus = after):

| Recession | Curve 10y-3m | Curve 10y-2y | Sahm (0.5) | Growth-trend |
|---|---|---|---|---|
| 1953-54 | n/a (no data yet) | n/a | -6 | missed |
| 1957-58 | missed | n/a | -5 | 6 |
| 1960-61 | missed | n/a | 3 (also on from 1958) | -1 (also on from 1957-58) |
| 1969-70 | 11 | n/a | 0 | 5 |
| 1973-75 | 4 | n/a | -6 (also on from 1970) | 24 |
| 1980 | 13 | 15 | -5 | -3 |
| 1981-82 | 8 (also on from 1978) | 9 (also on from 1978) | 13 (from the 1980 recession) | 15 |
| 1990-91 | 12 | 17 | -6 | 5 |
| 2001 | 7 | 12 | -5 | 0 |
| 2007-09 | 15 | 21 | -6 | -1 |
| 2020 | 7 | missed | switched on only after it ended | switched on only after it ended |

False alarms since 1950 (switched on with no recession or bear market near):
- **Curve 10y-3m:** 1, the 2022-2025 inversion.
- **Curve 10y-2y:** 0 by the definition, but its 2022-2024 inversion counted only because it began during the 2022
  fall; no recession followed.
- **Sahm at 0.5:** 1, in Sep-Nov 2024 (plus 2 that came after recessions had ended).
- **Growth-trend:** 3 one- or two-month blips (2023, 2025, 2026), plus 1 that came after the 2020 recession had
  ended.

**In the 14 bear markets since 1950 (falls of 20%+):**
- The signals helped in the slow, recession-led ones:
  - 1973-74: market -48%; the rules -10% to -19%.
  - 2000-02: market -49%; Sahm -18%, growth-trend -25%.
  - 2007-09: market -55%; Sahm -9%, growth-trend -5%.
- None did much in 1962, 1987, 1998 or 2018. 2020 and 2022 were caught only partly, or by chance.

**Cross-checks (shown, not tested).**
- **SPY instead of the whole market:** the same picture. Holding SPY gave $16,137; growth-trend on SPY $27,151; the
  10y-3m curve $10,028.
- **Switching at the month's last close** instead of the next day: within 0.2 points a year for the five rules.
- **Revised unemployment data** instead of first-published: growth-trend +9.2% instead of +9.9%, Sahm +8.1% instead
  of +7.8% (4 and 11 months decided differently).
- **6-month bootstrap blocks:** P values within about 0.01 of the 12-month ones.
- **A fixed mix with the same time in stocks**, e.g. 87% stocks / 13% T-bills for growth-trend: +7.7% a year, but
  a -47% worst month-end fall. Growth-trend's smaller falls came from its timing in 2008, not just from holding less.
  But two well-timed exits are not enough to call it skill.

## Compared with holding SPY, BTC, SOL, staking SOL and the memecoin rule

| What | Period | $2,000 became | Worst fall |
|---|---|---|---|
| Hold the US market (this study) | Jan 2000 - Nov 2026 | $17,195 | -55% |
| Hold SPY (this study) | Jan 2000 - Nov 2026 | $16,137 | -53% (month-end) |
| Best rule here, growth-trend (failed the bar) | Jan 2000 - Nov 2026 | $25,575 | -34% |
| Hold BTC (round 8 merger-arbitrage study) | Jan 2019 - Nov 2026 | $31,991 | -77% in 2021-22 (round 8 on-chain study) |
| Hold SOL / staked SOL at ~5% a year (same study) | Jan 2021 - Nov 2026 | $94,752 / about $126,000 | -96% |
| The memecoin rule | per trade | loses about 5% a trade | - |

BTC's and SOL's numbers come from short, lucky windows with crashes of 77-96%. They are not a guide to the future.
Every rule here made money; the memecoin rule loses about 5% a trade. No timing rule tested so far has beaten plain
holding (an index fund, BTC, or staked SOL) by more than luck.

## What it would take in practice ($700 - $2,000, no country assumed)

Nothing passed, so this is only what it *would* take:
- **Accounts:** a broker with a total-market or S&P 500 index fund, plus a T-bill fund or money-market fund for the
  out months.
- **Monthly check (about 10 minutes, first trading day):**
  - last month's 10-year and 3-month (or 2-year) Treasury yields;
  - the latest unemployment rate (the jobs report, first Friday of the month);
  - the fund's price against its 10-month average.
- **Trades:** about one switch every 1-2 years (8-18 switches in 27 years). At 0.05% a switch that is under $1 a
  switch on $2,000. Each sale can be taxable in many countries, and 4-9 sales in 27 years is mild.
- **The real cost is regret.** From Dec 2022 to May 2026 the curve rule would have kept you in T-bills while stocks
  nearly doubled. Few people would stick with that.

## Honesty

- **Variants:** 25 settings were tried on the fit years (8 + 8 + 3 + 6, all in `TABLES.md` section 6). 5 frozen
  rules were scored, once.
- **Reruns:** `score.py` was re-run twice after the verdict, to add output only (holding's yearly returns, a clearer
  track-record table). Every test number was identical to the first run.
- **After the verdict:** the before/after-publication split was computed later, from the yearly returns. It is
  descriptive only.
- **Known before starting** (general knowledge, listed in PLAN.md):
  - the 2022-2024 inversion had no recession;
  - the Sahm rule tripped in 2024;
  - growth-trend's author reported it beat trend alone;
  - round 6 found Faber's trend rule alone did not beat holding after 2007.
  The plan's grid (wait H months after an inversion) was chosen without seeing this study's data. The fit chose
  H = 12, which made 2022-2026 worse, not better.
- **Publication timing.** Growth-trend (2016) and the Sahm rule (2019) were published inside the scored years. Their
  authors could see how they did in 2001 and 2008. So most of their good scored years are not truly out of sample.
  After publication, both trailed holding.
- **Not touched:** no secrets, no bot data, no pump.fun or memecoin data, no accounts, logins or keys.

## Limits

- **Few events.** The scored years hold 3 recessions and 5 bear markets. Rules that switch about 8-18 times in 27
  years cannot show skill with P < 0.005 unless they are right nearly every time. That is the honest limit of
  27 years of US data.
- **Unemployment vintages:**
  - The Philadelphia Fed keeps only one snapshot a quarter. Months between snapshots take their value from the next
    one; that differs from the first-published value only when a January revision falls in between (a few tenths
    at most).
  - Decisions before Nov 1965 use the data as revised by 1965.
  - The rule waits about one month longer than a person acting on the jobs report's release day would.
- **The fast version was not tested.** Monthly decisions only; a daily version (act on the release day) is untested.
- **Not modelled:** taxes and fund fees (an index fund charges about 0.03-0.1% a year).
- **NBER's recession dates** are set years after the fact. The track record uses them only as a yardstick, never in
  a rule.

## Sources (all public and keyless; read Nov 30, 2026)

- **Treasury yields, 1953-2026:** Federal Reserve Board, H.15 Selected Interest Rates, Data Download Program, the
  all-series package: https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip
  - Series RIFLGFCY10_N.M (10-year), RIFLGFCY02_N.M (2-year), RIFSGFSM03_N.M (3-month bill, discount basis;
    converted to bond-equivalent as the New York Fed does).
- **Cross-check, 1990-2026:** US Treasury daily par yield curve and daily bill rates:
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_yield_curve
- **Unemployment rate, real-time vintages 1965:Q4-2026:Q4:** Philadelphia Fed, Real-Time Data Set for
  Macroeconomists, RUC: https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/ruc (file
  rucQvMd.xlsx and its documentation).
- **Unemployment cross-check:** BLS public API v1, series LNS14000000:
  https://api.bls.gov/publicAPI/v1/timeseries/data/
- **Stock market and T-bill returns:** Ken French data library, F-F_Research_Data_Factors_daily_CSV.zip:
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
- **SPY:** Yahoo Finance chart API, one request:
  https://query2.finance.yahoo.com/v8/finance/chart/SPY
- **Recession dates:** NBER: https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions
- **Not used:**
  - FRED and ALFRED: no reply through this network.
  - BLS flat files: HTTP 403 to automated readers.
- **The rules:**
  - Estrella and Mishkin, "Predicting U.S. Recessions: Financial Variables as Leading Indicators", Review of
    Economics and Statistics 80(1), 1998.
  - Estrella and Hardouvelis, Journal of Finance 46(2), 1991.
  - Sahm, "Direct Stimulus Payments to Individuals", in *Recession Ready*, Hamilton Project/Brookings, May 2019.
  - Livermore (pseudonym), "Growth and Trend: A Simple, Powerful Technique for Timing the Stock Market",
    philosophicaleconomics.com, May 2016.

## Files and rerun

Folder: `research/quant/round8/macro/`.

- **Plan:** `PLAN.md`, with its Amendments table.
- **Scripts:**
  - `fetch.sh`: downloads (about 2 minutes, ~10 MB, to a scratch folder).
  - `common.py`: loaders, signals, the engine.
  - `checks.py` → `checks.json`: data checks.
  - `selftest.py`: synthetic tests.
  - `train.py` → `train_results.json` and `frozen.json`: fit years only.
  - `score.py` → `results.json` and `signals.csv`: the scored run, and every month's signals since 1948.
  - `report.py` → `TABLES.md`.
- **Rerun (each step a few seconds; raw files are not kept in the repo):**

```
S=<a new scratch folder>
bash research/quant/round8/macro/fetch.sh $S
cd research/quant/round8/macro
PY="/home/user/ClaudeBot/.venv/bin/python -I"
$PY checks.py $S && $PY selftest.py && $PY train.py $S && $PY score.py $S && $PY report.py
```

Later downloads will include newer data: French's file grows, and vintages are added. The scored months stay fixed
in the code (Jan 2000 - Nov 2026), but revised inputs can move the numbers slightly.
