# Buying crypto's biggest recent losers (short-term reversal across the top 100 Binance coins): results

## The answer

1. **No. None of the 5 "buy the coins that fell most" rules worked.** They were tested on 28 months they weren't
   tuned on (Aug 2024 - Nov 2026), and 0 of 5 passed the bar (P < 0.01). The four buy-only rules each ended with
   less money than holding the same 100 coins, than BTC, and than coins picked at random. The long-short rule
   lost to T-bills.
2. **In crypto, the biggest losers keep losing.** The 10 coins that fell most in the last week did about **1.8%
   worse than the average coin the next week** (scored months). Over 1 day there was no bounce either: the day's
   10 worst coins lagged the average coin by about 0.15% the next day in 6 of the 7 years since 2020. Stocks tend
   to bounce back after a bad week; these coins mostly kept sliding.
3. **Swapping coins every day burns the money.** The daily rule traded about 1.7 times the account every day.
   Fees and slippage came to about **2.25 times the money a year**. $2,000 became **less than $1**. Even random
   coins swapped daily ended at about $2.
4. **The weekly rule: $2,000 became $12** (-89% a year). Over the same months, the 100 coins held as one basket
   became $213 (altcoins crashed in 2025-26). BTC became $1,842, T-bills $2,202, and SPY $2,731.
5. **Betting on the bounce with futures lost too.** Buying the week's losers while shorting its winners
   (perpetual futures, no leverage) turned **$2,000 into $951**. That is worse than 99.7% of random long-short
   pairs. Shorting the winners did collect about 4% a year in funding, but the winners kept winning.

**What it means for the owner:** "buy the coins that crashed hardest" catches falling knives in crypto. It is
the opposite of the stock-market bounce, and the daily version loses about 1% of the account every day. That is
faster than the memecoin rule (about -5% a trade). The 2020-2024 history said the same thing before the test was
run. The only thing that held up in these months was not trading: T-bills (+4% a year) or SPY (+14%).

**Next action for you: none.**

## How it was done

- **Question:** among the ~100 most-traded Binance USDT coins of each day (delisted coins kept; no stablecoins,
  wrapped or leveraged tokens, tokenized stocks or pump.fun tokens), does buying the coins that fell most over the
  last 1, 3 or 7 days (and in one test, shorting the ones that rose most) end with more money than the equal-weight
  basket of the same coins, and than holding BTC, after fees, slippage and funding, on months not used to choose
  anything?
- **Plan first:** `PLAN.md` was committed (c4cf7c6, 14:27 UTC) before any price was downloaded: universe, signals,
  portfolios, costs, the 5 tests, nulls, time split and bar. Changes after that are in its Amendments table.
- **Data:** daily candles for all 581 kept Binance USDT spot pairs ever listed (386 still trading, 194 delisted,
  1 archive-only), from Binance's public market-data API; a random month of 20 pairs matched data.binance.vision's
  archive candle for candle (597 candles, 0 differences). USD-M perpetual futures daily candles and every funding
  payment from data.binance.vision's archive for test 3. T-bills from the US Treasury's daily bill-rate CSVs. SPY
  from Nasdaq's public quote API plus stockanalysis.com's dividend list (Yahoo refused). No account, key or login.
- **Universe each day:** coins with 35+ days of history and a 30-day median volume of $1M+ a day, ranked by that
  volume; the top 100 (top 30 for test 5). 2020: 27-100 coins (median 46); from 2021 on: 96-100.
- **Signal:** each coin's return over the last 1, 3 or 7 days at the 00:00 UTC daily close; the bottom tenth
  (10 of 100 coins) are "the losers", the top tenth "the winners". Test 4 divides each move by the coin's own
  usual daily swing (30-day volatility), so a calm coin's 8% drop counts more than a wild coin's.
- **Portfolios:** equal weight, held as long as the look-back (1, 3 or 7 days), with overlapping batches: for a
  7-day hold, 1/7 of the money is re-bought each day (no "which weekday" luck).
- **Costs per trade side:** 0.10% spot fee (0.05% on perps) plus slippage by the coin's volume (0.05% at $100M+ a
  day, 0.10% at $20-100M, 0.25% at $5-20M, 0.50% below; double when forced out of a halted coin); perps also pay or
  receive funding every 8 hours (4 hours for some). Cash earns nothing.
- **Time split:** choices made on Jan 2020 - Jul 2024 (1,674 days); scored once on Aug 1, 2024 - Nov 30, 2026
  (852 days).
- **The bar (k = 5, P < 0.01):** a long-only test passes only if it beats the equal-weight basket AND BTC (block
  bootstrap of daily returns, 28-day blocks, 10,000 draws) AND beats 1,000 random portfolios of the same size and
  turnover from the same coins (fewer than 1% of them ending with as much money). The long-short test: beat T-bills
  and its random long-short portfolios.

## Fit years (Jan 2020 - Jul 2024): is it reversal or momentum, and does it flip?

Each decile's average next-period return minus the average coin's (decile 1 = the 10% that fell most). The
"spread" is the losers minus the winners: positive means the losers bounced (reversal), negative means momentum.
Full tables by decile in `TABLES.md`.

| Look-back = hold | Losers (D1) vs average | Winners (D10) vs average | Spread | 2020 | 2021 | 2022 | 2023 | 2024 (Jan-Jul) | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 day | -0.17% | -0.12% | -0.05% (P rev. 0.72) | +0.10% | -0.16% | +0.05% | -0.07% | -0.24% | no bounce; both extremes lag |
| 3 days | -0.33% | +0.39% | -0.73% (P mom. 0.009) | -0.96% | -1.77% | +0.05% | -0.57% | -0.14% | momentum |
| 7 days | -0.66% | +0.75% | -1.41% (P mom. 0.025) | -2.86% | -3.64% | -0.72% | +0.45% | +0.59% | momentum, mild reversal 2023-24 |
| 7 days, top 30 | -1.13% | +0.57% | -1.70% (P mom. 0.006) | -3.01% | -3.65% | -0.17% | -2.12% | +2.08% | momentum, one reversal half-year |
| 7 days, vol-scaled | -1.03% | +0.82% | -1.86% (P mom. 0.003) | -3.78% | -4.03% | -0.69% | +0.16% | -0.24% | momentum |

So in the fit years the top 100 coins showed **no 1-day bounce** (the papers' daily reversal lives in small,
illiquid coins, which a $1M-a-day floor and a top-100 cut remove), and **momentum at 3 and 7 days**, strongest in
the 2020-2021 bull market. It flipped to a mild reversal at 7 days in 2023 and early 2024, which is why the
weekly horizon was the least bad, and then flipped back (below). Every one of the 12 variants lost money in the fit
years, even before costs (`TABLES.md`). The fit years picked 7 days for T3, T4 and T5 (`frozen.json`).

## Scored months (Aug 1, 2024 - Nov 30, 2026; run once): the five tests

| Test | Rule | Yearly after costs | Before costs | $2,000 becomes | Worst drop | Traded a day | Costs a year | P vs basket | P vs BTC | Random portfolios as good | Passes? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | 10 biggest 1-day losers, daily | -97.6% | -77.3% | under $1 | -100% | 166% | 225% | 1.000 | 1.000 | 100% (median $2) | no |
| T2 | 10 biggest 7-day losers, 7 daily batches | -88.8% | -84.2% | $12 | -99% | 25% | 34% | 1.000 | 1.000 | 100% (median $122) | no |
| T3 | long 7-day losers, short 7-day winners (perps, 1x) | -28.1% | -19.0% | $951 | -63% | 24% | 16% (funding +4.0%) | 0.163* | 0.861* | 99.7% (median $1,394) | no (vs T-bills P 0.981) |
| T4 | 10 biggest 7-day losers, vol-scaled | -82.6% | -75.2% | $34 | -99% | 26% | 35% | 1.000 | 1.000 | 100% (median $116) | no |
| T5 | 3 biggest 7-day losers of the top 30 | -88.4% | -85.8% | $13 | -100% | 25% | 21% | 1.000 | 1.000 | 100% (median $285) | no |

\* T3 is market-neutral: its bar is T-bills and random long-short portfolios; the basket and BTC are context (it
did end ahead of the crashing basket, $951 against $295 over its months, but P 0.16 cannot rule out luck). T3
runs to Nov 1, 2026 (the perp archive's November candles are not published yet).

The uncentred positions agree with the centred P values everywhere: the share of resampled histories in which
the test was not ahead of its benchmark is 1.000 for T1, T2, T4 and T5 against both the basket and BTC, and 0.985
for T3 against T-bills. "Random portfolios as good" is the share of 1,000 random portfolios (same size, same
number of swaps, same coins to choose from, same costs) that ended with at least as much money.

| Benchmark (same months) | Yearly | $2,000 becomes | Worst drop |
|---|---|---|---|
| Equal-weight basket, top 100 (weekly) | -61.7% | $213 | -94% |
| Equal-weight basket, top 30 (weekly) | -48.6% | $424 | -89% |
| Hold BTC | -3.5% | $1,842 | -53% |
| T-bills (3-month) | +4.2% | $2,202 | 0% |
| SPY with dividends | +14.3% | $2,731 | - |
| Hold SOL / SOL staked (~5% a year) | -30.9% / ~-27.4% | $844 / ~$946 | -76% |
| Memecoin rule (project's earlier work) | about -5% a trade | - | - |

**All 12 variants in the scored months:** every long-only variant lost 83-98% a year (before costs too: -72% to
-86%, below the basket's -60%). The long-short versions lost 28-64% a year after costs; before costs the 1-day
long-short was about flat (+3.6% a year) and the 3- and 7-day ones lost (-15%, -19%): momentum again.

**The relation in the scored months:** 1 day: losers -0.14% a day vs the average, winners -0.19%, spread +0.05%
(P 0.38: nothing). 7 days: losers -1.81% a week vs the average, winners -0.66%, spread -1.15% (momentum, P 0.03);
by year -1.07% (Aug-Dec 2024), -2.17% (2025), -0.05% (2026). The 2023-24 reversal did not last.

**Calendar years** (scored months; 2024 is Aug-Dec, 2026 to Nov 30):

| | 2024 | 2025 | 2026 |
|---|---|---|---|
| T1 daily losers | -42% | -99% | -98% |
| T2 weekly losers | -27% | -95% | -82% |
| T3 long-short | -10% | -49% | +5% (to Oct 31) |
| T4 vol-scaled | -18% | -93% | -71% |
| T5 top-30 losers | -29% | -92% | -89% |
| Basket top 100 | +15% | -80% | -54% |
| BTC | +45% | -6% | -32% |

One continuous run since 2020 (context): the weekly losers rule made +21% (2020), +93% (2021) and +46% (2023)
while the basket made +149%, +537% and +98%; it never beat the basket in any calendar year. The daily rule lost
62-99% every single year.

**Context checks (no verdict):** trading one day later changes little (T2 -89%, T3 -30% a year), so this is not
a bid-ask bounce being missed; double costs make everything worse (T3 -39% a year). T2 run the beginner's way (one
portfolio swapped every Monday): -88% a year, $2,000 to $13.

## Compared with the other options (Aug 2024 - Nov 2026)

- **T-bills:** +4.2% a year, $2,000 to $2,202, no drops. Beat every test.
- **Holding BTC:** -3.5% a year ($1,842; worst drop -53%). Beat every long-only test by miles; beat T3 too.
- **Holding SOL:** -31% a year ($844); with ~5% staking about $946. Still far ahead of the losers rules.
- **SPY:** +14.3% a year with dividends ($2,731). The best of all here.
- **The memecoin rule (about -5% a trade):** loses money slowly; the daily losers rule lost about 1% of the account
  every day (about the memecoin rule's loss every 5 days), and the weekly rules about 4% a week.

## What it would take in practice ($700-$2,000)

- **T1 (daily):** 10 coins at $70-$200 each, ~20 orders every day at 00:00 UTC, forever. Binance's minimum order
  (~$5) is fine, but fees plus slippage were 2.25 times the account a year. Impossible to win after costs.
- **T2/T4 (weekly):** 10 coins, ~20 orders once a week (or 1/7 of the money daily). Costs ~34% a year.
- **T5 (top 30):** 3 coins a week; fewer orders (costs ~21% a year), more luck.
- **T3 (long-short):** a futures account (Binance futures is not open to residents of every country, e.g. the US),
  margin and liquidation risk on the short side, ~20 positions; funding paid or received every 8 hours.
- Every sale may be a taxable event where you live. Nothing here was opened or traded.

## Honesty

- **What I knew before planning:** round 6 (`research/quant/round6/altmom/`) had already scored "buy the 5/10/20
  biggest 1-day or 1-week losers" on Dec 2023 - Nov 2026 (all lost heavily, worse than random coins) and found
  1-week momentum, not reversal, before costs. My scored months (Aug 2024 - Nov 2026) sit inside that window, so
  T1 and T2 were not blind in spirit and were expected to fail (PLAN.md section 0 says so). T3 (perps with real
  funding), T4 (volatility-scaled), T5 (top 30), the 3-day horizon and the comparison with the coins' own basket
  were new.
- **Order of work (commits):** plan c4cf7c6 (14:27 UTC, before any price), fit results and picks 4cee456 (15:01),
  perp preparation bef1203 (16:12), then one scoring run (16:13-16:16). No choice was changed after the scored
  months were seen. Amendments (all logged in PLAN.md): SPY source (Yahoo refused), one perp per coin and month
  with multiplier perps put on a one-coin price, T3 ending Oct 31 (November perp candles not published).
- **Tests:** k = 5 frozen tests, 12 variants in all (3 horizons x 4 families), every one reported.
- **Bootstrap check (`selftest.json`):** on 400 made-up markets with no edge and overlapping 7-day holds, 1.75% gave
  P < 0.01 (4.75% gave P < 0.05): about right, a little generous in the far tail. Here no P came near 0.01.
- **Departures from the brief:** the history starts in 2020, not earlier (only 22 Binance USDT coins existed in
  January 2019, too few for tenths); spot candles came from Binance's public market-data API rather than
  data.binance.vision's zips (checked against the zips: 597 candles, 0 differences); data.binance.vision's static
  zips were fetched at about two a second (one a second elsewhere); 4-hour candles were not used; T5 holds the
  bottom tenth of 30 coins (3 coins).

## Limits

- **28 scored months, in an altcoin crash** (the basket of the top 100 lost 62% a year). In a strong alt market
  (2021) the weekly rule made +93%, but still trailed the basket (+537%). The test answers "did it work lately and
  in 2020-24", not "can it ever work".
- **"Largest" means most traded** (30-day median volume on Binance), not market cap; Binance has no keyless
  market-cap history. Only Binance USDT pairs.
- **Costs are a model** (fee plus volume-based slippage), not measured order books; trades are assumed at the
  exact 00:00 UTC close. The one-day-delay and double-cost checks did not change any verdict.
- **T3:** fit-year choice used spot prices without funding (perps not downloaded for 2020-24); scored months use
  the perps' own daily candles and every funding payment; liquidation is not modelled (1x gross, cross margin);
  one perp per coin and month.
- **Survivorship:** delisted coins are in (194 of 581 pairs); a held coin that stops trading is sold at its last
  price with double slippage. Pairs that vanished from both Binance sources could not be priced.
- **Exclusions:** stablecoins, wrapped, leveraged, tokenized stocks, 3 pump.fun tokens (ACT, PNUT, PUMP) and 4 coins
  dropped by the name filter (not named, as the brief requires).

## Sources

- Lehmann, B. (1990). Fads, Martingales, and Market Efficiency. Quarterly Journal of Economics 105(1), 1-28.
  https://doi.org/10.2307/2937816 (NBER WP 2533: https://www.nber.org/papers/w2533)
- Jegadeesh, N. (1990). Evidence of Predictable Behavior of Security Returns. Journal of Finance 45(3), 881-898.
  https://econpapers.repec.org/RePEc:bla:jfinan:v:45:y:1990:i:3:p:881-98
- Jegadeesh, N. & Titman, S. (1993). Returns to Buying Winners and Selling Losers. Journal of Finance 48(1), 65-91.
  https://doi.org/10.1111/j.1540-6261.1993.tb04702.x
- Liu, Y., Tsyvinski, A. & Wu, X. (2022). Common Risk Factors in Cryptocurrency. Journal of Finance 77(2),
  1133-1177. NBER WP 25882: https://www.nber.org/papers/w25882
- Zaremba, A., Bilgin, M. H., Long, H., Mercik, A. & Szczygielski, J. J. (2021). Up or down? Short-term reversal,
  momentum, and liquidity effects in cryptocurrency markets. International Review of Financial Analysis 78, 101908.
  https://ideas.repec.org/a/eee/finana/v78y2021ics1057521921002349.html
- Bianchi, D., Babiak, M. & Dickerson, A. (2022). Trading volume and liquidity provision in cryptocurrency markets.
  Journal of Banking & Finance 142, 106547. https://econpapers.repec.org/RePEc:eee:jbfina:v:142:y:2022:i:c:s0378426622001418
  (working paper: https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf)
- Dobrynskaya, V. (2023). Cryptocurrency Momentum and Reversal. Journal of Alternative Investments 26(1), 65-76.
  https://publications.hse.ru/en/articles/811744977
- Brauneis, A., Mestel, R., Riordan, R. & Theissen, E. (2021). How to measure the liquidity of cryptocurrency
  markets? Journal of Banking & Finance 124, 106041. https://madoc.bib.uni-mannheim.de/62108/
- Binance fees: https://www.binance.com/en/fee/schedule (spot), https://www.binance.com/en/fee/futureFee (USD-M).
- Data: https://data-api.binance.vision/api/v3/klines and exchangeInfo (spot candles, symbol status),
  https://data.binance.vision (spot cross-check, USD-M daily candles and funding-rate files),
  https://home.treasury.gov (daily bill rates), https://api.nasdaq.com (SPY closes),
  https://stockanalysis.com/api/symbol/e/spy/dividend (SPY dividends), https://api.coingecko.com (coin list with
  contract addresses, for the pump.fun check only).
- Earlier project studies: `research/quant/round6/altmom/` (crypto momentum and 1-day/1-week losers),
  `research/quant/round8/folklore/` (buy the dip on BTC/SOL/SPY), `research/quant/round8/anomalies/` (S&P 500
  reversal), `research/quant/round8/shortnew/` (pump.fun decisions reused).

## Files and rerun

In `research/quant/round9/cryptorev/`: `PLAN.md` (plan and amendments), `RESULTS.md` (this), `TABLES.md` (every
table), `frozen.json` (the picks, committed before scoring), `results_fit.json`, `results_scored.json`,
`results_context.json`, `checks.json` (data checks), `selftest.json`, `universe_counts.txt`, `blinding.json`
(pump.fun decisions), `perp_plan_counts.json`; scripts `common.py`, `namefilter.py`, `list_symbols.py`,
`universe.py`, `fetch.py`, `prepare.py`, `engine.py`, `selftest.py`, `study.py`, `report.py`.

Rerun (Python 3.11 with numpy, run with `-I`; set `R9CR_SCRATCH` to an empty scratch folder; ~35 minutes of spot
downloads at one request a second, ~70 minutes of perp files at two a second, a few minutes of computing):

```
python -I selftest.py
python -I list_symbols.py spot && python -I list_symbols.py perps && python -I list_symbols.py gecko
python -I universe.py pumpcheck && python -I universe.py counts
python -I fetch.py spot && python -I fetch.py crosscheck && python -I fetch.py tbills && python -I fetch.py spy2
python -I prepare.py panel && python -I prepare.py checks && python -I prepare.py universe
python -I prepare.py perplist && python -I fetch.py perps && python -I prepare.py perps
python -I study.py --period fit && python -I study.py --freeze
python -I study.py --period scored && python -I study.py --context
python -I report.py
```
