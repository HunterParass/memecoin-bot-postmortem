# Buying crypto's biggest recent losers (short-term reversal across the top 100 Binance coins): results

## The answer

ANSWER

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

RESULTS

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
