# Crypto hour-of-day, sessions and intraday momentum: results (Nov 30, 2026)

## The answer

1. **No. None of the 5 tests passed.** Holding BTC only during its "best" hours (08:00-24:00 UTC, picked on
   2018-2022) turned $2,000 into **$227** from Dec 2022 to Nov 2026. Just holding BTC turned it into **$6,976**. ETH
   and SOL were the same story: **$66** and **$180**, against **$2,553** and **$10,059** for holding.
2. **Fees decide everything.** Going in and out every day costs about 0.24% a day on spot. That is about 58% of the
   money a year. Before fees, BTC's best hours made +39% a year, about the same as holding (+37%). Their edge was
   0.005% a trade. Binance charges 0.1% each way.
3. **The "good hours" don't stay good.** The hour-by-hour pattern of 2018-2022 had no link to 2023-2026 (BTC:
   correlation -0.03; ETH -0.15; SOL -0.57). Half of BTC's 24 hours flipped from up to down or back. 03:00 UTC was the
   worst hour for all three coins in 2018-2022, then a slightly positive hour for all three.
4. **"Crypto falls in US hours" was true lately, but not usable.** In 2023-2026 BTC lost about 21% a year during US
   stock hours (ETH and SOL about 55%) and made all its gains outside them. For BTC in 2019-2020 it was the other way
   round. Selling at every US open and buying back at the close turned $2,000 into **$1,045** after fees (holding:
   $6,976). With no fees at all it would have made $12,729, but a fee of just 0.03% a side wipes the edge out. It
   also missed the luck test: 1.4-1.6% of random-hours versions did as well (the bar was under 1%).
5. **The first half-hour does not predict the last half-hour.** On the BTC, ETH and SOL perpetuals, the first 30
   minutes after midnight UTC pointed the right way for the last 30 minutes on **51%** of days (a coin flip is 50%).
   The trade made +0.004% before fees and **-0.14%** after, each time: $2,000 became **$275**.

**What it means for the owner:** the clock patterns people talk about in crypto are mostly noise that changes from
year to year. Even the one that held lately (US hours being bad) is smaller than the fee to dodge it. Per trade these
rules lose far less than the memecoin rule (-0.04% to -0.19% against about -5%), but they trade every day, so a year
of them loses 15-57% of the money. Holding BTC (or staking SOL) and not trading by the clock stays the better choice.

**Next action for you: none.**

## How it was done

- **Plan first.** [PLAN.md](PLAN.md) was committed at 23:30 UTC on Nov 30, 2026, before any price was downloaded:
  sessions, rules, costs, nulls, periods and the bar (k = 5 tests, P < 0.05/5 = 0.01). Only archive listings had been
  probed. The fit-year choices were committed at 23:50 ([frozen.json](frozen.json)); the scored years were read
  once at 23:51.
- **Data:** Binance's public archive (data.binance.vision), 30-minute candles for BTC, ETH and SOL against USDT, spot
  (BTC, ETH from Aug 2017; SOL from Aug 2020) and USD-M perpetual (Jan 2020; SOL Sep 2020) to Nov 29, 2026, plus the
  perpetuals' funding history. Hourly prices are the 30-minute closes on the hour.
- **Sessions:** Asia 00-08 UTC, Europe 08-16 UTC, US 16-24 UTC, every day; and exact US stock hours (Mon-Fri
  09:30-16:00 New York time, daylight saving handled: 13:30-20:00 UTC in summer, 14:30-21:00 UTC in winter).
- **Fit years** (to choose): 2018 - Nov 2022 (SOL from Aug 2020, perps from 2020). **Scored years:** Dec 1, 2022 -
  Nov 29, 2026.
- **The five tests:**
  1. **V1:** BTC, hold only the best of six blocks (each 8-hour session and each pair of sessions) on the fit years:
     08:00-24:00 UTC.
  2. **V2:** the same for ETH (chose 08:00-24:00) and SOL (chose 00:00-16:00); passes only if both pass.
  3. **V3:** intraday momentum on the perpetuals, a third of the money each in BTC, ETH, SOL: if 00:00-00:30 UTC went
     up, go long 23:30-24:00 UTC, else short (the UTC day beat the US-stock-day version on the fit years).
  4. **V4:** the folklore as stated, no fitting: hold BTC except during US stock hours.
  5. **V5:** a placebo: BTC held 19:00-11:00 UTC, the hour drawn by a fixed random seed in the plan.
- **Costs a side:** spot 0.10% fee + 0.02% slippage = 0.12%; perpetual 0.05% + 0.02% = 0.07%. Also shown at zero
  cost, a "low" level (maker or BNB-discount fees: 0.085% / 0.03%) and a stress level (0.15% / 0.10%).
- **The bar (each test, P < 0.01):** beat holding the same coin on yearly return and on Sharpe ratio (paired block
  bootstrap over weeks, blocks of 4 weeks, 20,000 resamples), and beat 20,000 random-hours versions of the rule (same
  hours a day, same number of trades, same costs). Two random-hours nulls had to be beaten (Amendment 1, below). For
  V3: a net mean above 0 (same bootstrap) and better than 20,000 random-direction versions.

## Results (scored years, Dec 2022 - Nov 2026, after base costs)

| Test | A year | Before costs | Holding the coin | Round trips a year | Net a trade | $2,000 became | Holding | P vs holding (return / Sharpe) | Random-hours paths as good (planned / circular) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 BTC 08-24 UTC | -42.0% | +39.4% | +36.7% | 365 | -0.13% | $227 | $6,976 | 1.00 / 1.00 | 3.7% / 12.5% | fail |
| V2 ETH 08-24 UTC | -57.4% | +2.4% | +6.3% | 365 | -0.19% | $66 | $2,553 | 1.00 / 1.00 | 46% / 55% | fail |
| V2 SOL 00-16 UTC | -45.2% | +31.6% | +49.8% | 365 | -0.11% | $180 | $10,059 | 1.00 / 1.00 | 2.0% / 49.5% | fail |
| V4 BTC, avoid US hours | -15.0% | +58.8% | +36.7% | 260 | -0.04% | $1,045 | $6,976 | 0.9995 / 0.9999 | 1.6% / 1.4% | fail |
| V5 BTC placebo 19-11 UTC | -46.0% | +29.6% | +36.7% | 365 | -0.16% | $170 | $6,976 | 1.00 / 1.00 | 26% / 33% | fail |

| V3 momentum (perps) | Gross | Low costs | Base costs | Stress |
|---|---|---|---|---|
| Mean a trade | +0.004% | -0.056% | -0.136% | -0.196% |
| A year | +1.5% | -18.5% | -39.1% | -51.1% |
| $2,000 became | $2,119 | $884 | $275 | $115 |

V3: 364 trades a coin a year; bootstrap P (mean > 0) 1.00; 22% of random-direction versions did as well. Hit rate
51.2% (BTC), 50.5% (ETH), 52.3% (SOL). Over 2020-2026 the correlation between the first and the last half-hour was
-0.04 to +0.03 on the UTC day and -0.05 to -0.08 on the US stock day (a slight reversal, not momentum).

**What costs do** (annual return; $2,000 at the end):

| Test | No costs | Low | Base | Stress |
|---|---|---|---|---|
| V1 BTC 08-24 | +39.4% ($7,554) | -25.1% ($631) | -42.0% ($227) | -53.4% ($94) |
| V2 ETH 08-24 | +2.4% ($2,201) | -44.9% ($184) | -57.4% ($66) | -65.8% ($27) |
| V2 SOL 00-16 | +31.6% ($6,003) | -29.2% ($501) | -45.2% ($180) | -56.0% ($75) |
| V4 BTC, avoid US hours | +58.8% ($12,729) | +2.0% ($2,167) | -15.0% ($1,045) | -27.3% ($559) |
| V5 placebo | +29.6% ($5,644) | -30.3% ($472) | -46.0% ($170) | -56.6% ($71) |

Break-even fee a side (after the results, not a test): V1 0.003%, V4 0.029%; ETH, SOL and the placebo lost to
holding even with no fees.

**Year by year, net (rule / holding):**

| Test | Dec 2022 | 2023 | 2024 | 2025 | 2026 to Nov 29 |
|---|---|---|---|---|---|
| V1 BTC 08-24 | -10% / -4% | 0% / +156% | -26% / +121% | -57% / -6% | -60% / -32% |
| V2 ETH 08-24 | -11% / -8% | -34% / +91% | -58% / +46% | -63% / -11% | -63% / -44% |
| V2 SOL 00-16 | -35% / -30% | +79% / +920% | -34% / +86% | -60% / -34% | -71% / -43% |
| V4 BTC, avoid US hours | -4% / -4% | +36% / +156% | +30% / +121% | -26% / -6% | -58% / -32% |
| V3 momentum | -5% | -40% | -36% | -35% | -42% |

**Does the pattern flip?** Sessions, gross log return a year (what holding only that session made):

| BTC | Asia 00-08 | Europe 08-16 | US 16-24 | US stock hours | Outside US stock hours |
|---|---|---|---|---|---|
| Fit years 2018-Nov 2022 | -23.7% | +8.3% | +20.0% | +6.1% | +0.2% |
| Scored Dec 2022-Nov 2026 | -1.9% | +13.1% | +20.1% | -20.8% | +46.2% |

| ETH / SOL, US stock hours vs the rest | ETH US hours | ETH the rest | SOL US hours | SOL the rest |
|---|---|---|---|---|
| Fit years | -7.4% | +16.8% | +19.2% | +49.5% |
| Scored years | -54.5% | +45.0% | -57.4% | +81.4% |

BTC during US stock hours by year (gross log %): 2018 -25, 2019 +34, 2020 +71, 2021 -16, 2022 -47, 2023 +1,
2024 -10, 2025 -39, 2026 -8. Asia hours by year: -84, -8, +8, -7, -26, +6, +22, -9, -26. No BTC session had the
same sign every year. Hours with |t| > 2 out of 24: BTC 3 (fit) and 3 (scored), ETH 6 and 3, SOL 1 and 2, about what
chance and fat tails give. Full tables: [TABLES.md](TABLES.md) (hour by hour and year by year for each coin).

## Against the other options (Dec 2022 - Nov 2026, $2,000)

| Option | $2,000 became |
|---|---|
| Hold BTC | $6,976 |
| Hold SOL | $10,059 (staked at ~5% a year: about $12,200) |
| Hold ETH | $2,553 |
| Best rule here, V4 (avoid US hours) | $1,045 |
| V1 BTC best session | $227 |
| The memecoin rule | about -5% a trade |

## What it would take in practice ($700-$2,000, no country assumed)

- A daily in-and-out on $2,000 costs about $4.80 (0.24%); on $700, $1.70. Every day, that is about $1,750 a year on
  $2,000 at first: nearly the whole account.
- To break even the fee would have to be under 0.003% a side (V1) or 0.03% (V4). Binance's spot fee is 0.1% (0.075%
  with the BNB discount); lower tiers need millions of dollars of trading a month.
- It needs a bot or an alarm at fixed UTC times every day; US hours move by one hour twice a year with daylight saving.
- Where each sale is taxable, 260-365 sales a year is a lot of paperwork.

## Honesty

- **Variants:** 5 frozen tests (k = 5). Inside them, 6 candidate blocks a coin and 2 momentum anchors were compared on
  the fit years only; all are reported ([fit_results.json](fit_results.json), TABLES.md section 1). Descriptive
  extras, not tests: every block on every coin in the scored years (none beat holding after costs; the best, SOL's
  16:00-08:00 block, made -25% a year), and V4 as a long/short perpetual (long outside US hours, short inside:
  $2,000 -> $755, including -3.5% a year of funding).
- **Already weak in the fit years:** even on the years used to choose them, the chosen blocks did not beat random
  hours (in-sample P 0.05-0.69), and both momentum anchors lost after costs.
- **Amendment 1 (23:49 UTC, after the fit-year results, before any scored data):** the planned random-hours null
  always kept a 16-hour block's middle 8 hours, so it could not see a planted 16-hour effect in the self-test (P 0.22).
  A second, "circular" null (any start hour) was added and the bar required both. This only made the bar stricter;
  no test was near passing either way. Both P values are shown.
- **Fixes before any output:** a timestamp bug stopped fit.py before it wrote anything; the report's data-check table
  had a filter bug. score.py was dry-run on synthetic prices (writing elsewhere) before the one real run.
- **Self-test** ([selftest.py](selftest.py)): planted session and momentum effects in synthetic prices are found
  (P <= 0.0005), a no-effect series is not, and the daylight-saving times are right.
- **After the results, not tests:** the break-even fees, the hour counts, and the 2018-2026 momentum correlations.
- The industry reports in the plan (Arcane, NYDIG, Velo) were read only as secondary summaries; the full text of
  Shen, Urquhart and Wang (2022) was not reachable (they define the day by trading volume; this study used the UTC
  day and the US stock day, so it is not an exact replication).
- Nothing about memecoins, pump.fun or the owner's bot was opened. No keys, accounts or secrets were used.

## Limits

- Binance USDT pairs only; trades at the 30-minute closing price, with slippage assumed, not measured from the order
  book. US market holidays were not removed from "US hours" (about 9 days a year).
- Sessions are fixed UTC blocks; other splits (for example 07-15 UTC) were not tested, because more splits mean more
  chances of a fluke.
- Idle USDT earns 0 here; a savings product paying 3-5% would add 1-2% a year to the session rules: nothing changes.
- Four scored years: a small pattern could hide in the noise, but to matter it would have to beat 0.24% a day of fees.

## Sources

- Binance public data: https://data.binance.vision/ (spot and USD-M futures klines, funding rates)
- Shen, Urquhart and Wang (2022), "Bitcoin intraday time series momentum", Financial Review 57(2): 319-344:
  https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/
- Gao, Han, Li and Zhou (2018), "Market intraday momentum", Journal of Financial Economics 129(2): 394-414:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414
- Baur, Cahill, Godfrey and Liu (2019), "Bitcoin time-of-day, day-of-week and month-of-year effects in returns and
  trading volume", Finance Research Letters 31: 78-92: https://ideas.repec.org/a/eee/finlet/v31y2019icp78-92.html
- NYDIG (2021), "A look at geographic drivers of returns": https://nydig.com/research/a-look-at-geographic-drivers-of-returns
- Arcane Research via NewsBTC (2021): https://www.newsbtc.com/news/asian-traders-bitcoin-recent-gains-report ;
  AMBCrypto: https://ambcrypto.com/bitcoins-price-and-how-u-s-asian-trading-sessions-affect-it/
- Velo data note: https://www.digitaltoday.co.kr/en/view/53560/asia-drives-bitcoin-rebound-which-hours-and-days-deliver-best-returns
- Exchange hours: NYSE https://www.nyse.com/markets/hours-calendars ; JPX
  https://www.jpx.co.jp/english/equities/trading/domestic/01.html ; London Stock Exchange
  https://www.londonstockexchange.com/discover/news-and-insights/london-stock-exchange-launch-lse-24

## Files and rerun

| File | What |
|---|---|
| PLAN.md | the plan and the Amendments table |
| common.py, lib.py, desc.py | constants and the downloader helpers; the engine (rules, costs, nulls, bootstrap); descriptive tables |
| fetch.py | downloads (about 1,000 requests at one a second, about 17 minutes, about 70 MB of scratch) |
| checks.py, checks.json | data checks on prices and timestamps only |
| selftest.py | the engine on synthetic prices with planted effects |
| fit.py, fit_results.json, frozen.json | the fit years and the frozen choices |
| score.py, results.json | the scored years (run once; seeds fixed, so a rerun gives the same numbers) |
| report.py, TABLES.md | all tables |

```
cd research/quant/round8/sessions
PY=/home/user/ClaudeBot/.venv/bin/python   # raw files go to $R8SESSIONS_SCRATCH (default: the session scratch folder)
$PY -I fetch.py bars && $PY -I fetch.py funding
$PY -I checks.py && $PY -I selftest.py && $PY -I fit.py && $PY -I score.py --rerun && $PY -I report.py
```
