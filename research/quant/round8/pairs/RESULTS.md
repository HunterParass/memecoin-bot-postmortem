# Pairs trading (Gatev, Goetzmann & Rouwenhorst) on S&P 500 stocks and top crypto coins: results (Dec 1, 2026)

## The answer

1. **No. Pairs trading lost money after costs on the years it was scored, in stocks and in crypto.** 0 of the 5
   versions fixed in advance passed (the bar was P < 0.01; every version's average was below zero, so no P came
   close).
2. **Stocks, 2015 - Nov 2026: about 1% a year worse than T-bills.** The paper's rule on the 20 closest S&P 500 pairs
   made only +0.5% a year before costs. Costs (trading plus the fee to borrow the shorted stock, about 1.5% a year)
   turned that into -1.0% a year. $2,000 became **$2,283** (with T-bill interest on the cash). T-bills alone made
   **$2,569**. Holding SPY made **$8,601**.
3. **It used to work a little, then faded.** After costs: +4.2% a year in 2000-02, slightly below 0% in 2003-14,
   -1% a year since 2015. The same-industry and cointegration versions told the same story.
4. **The beginner version (buy only the laggard, no shorting) trailed SPY by 2.4% a year.** $2,000 became **$3,813**
   against SPY's $8,601. It even passed the bar on 2000-2014 (thanks to the 2000-02 tech crash), then failed on the
   unseen years. That is exactly why we test on unseen years.
5. **Crypto (top 30 Binance coins, spot long / perpetual short), Jan 2023 - Oct 2026: -4.1% a year.** 55 trades lost
   their whole stake when the shorted coin doubled. The 2020-22 "profit" was only the funding that short sellers were
   paid. $2,000 became **$2,021** (with T-bill interest). BTC made $9,380, SOL $19,165.

**What it means for the owner:** pairs trading is not the winner we're looking for. One 20-pair book means about
220 orders a year and a margin account to short, and it still ends slightly below T-bills. It barely moves with SPY
(correlation 0.11), but a strategy that loses a little on average diversifies nothing worth having. Holding an index
fund beat every version by a wide margin. It loses far less than the memecoin rule (about -5% a trade), but it still
loses.

**Next action for you: none.**

## How it was done

- **The rule (Gatev, Goetzmann & Rouwenhorst 2006).** Every month: take 12 months of total-return prices, each set to
  1 at the start; match every stock with the stock whose path is closest (smallest sum of squared differences); keep
  the 20 closest pairs (crypto: 10). Trade them for the next 6 months: when the two prices drift apart by more than 2
  standard deviations (of their gap during the 12 months), buy the lower one and short the higher one; close when they
  cross. Every trade is done at the close of the day after the signal (the paper's "one-day wait"). Six overlapping
  portfolios run at once, each with a sixth of the money, as in the paper. Returns are on committed capital ($1 per
  pair slot, idle or not).
- **Versions (k = 5, all fixed in PLAN.md before any price was downloaded):** V1 stocks, top 20; V2 stocks, pairs from
  the same Fama-French industry; V3 top 30 Binance coins (spot long, perpetual short, actual funding), top 10 pairs; V4
  stocks, cointegration (Engle-Granger, the 20 closest pairs that pass at 5%, as in Rad, Low & Faff 2016); V5 stocks,
  the long-only half of V1 (buy the laggard, sell when the pair closes).
- **Costs:** stocks 0.05% a side + 0.05% slippage (doubled on days the stock moved over 4%) + 0.5% a year to borrow
  the shorted stock; crypto 0.10% a side spot, 0.05% a side perpetual, each + 0.05% slippage (doubled on 10% days),
  plus actual funding.
- **Universe:** S&P 500 members on each formation date (point in time, the PEAD study's membership file; share classes
  merged); Yahoo daily prices. Crypto: the 30 coins with the most spot volume that had a USD-M perpetual, from
  Binance's public archive; memecoins (a fixed list), stablecoins, wrapped and leveraged tokens and pump.fun's token
  left out.
- **The bar:** on the scored years (stocks Jan 2015 - Nov 2026; crypto Jan 2023 - Oct 2026), the mean monthly net
  return must be above 0 with P < 0.01 by a block bootstrap over months (blocks of 6), AND beat 99% of 1,000
  portfolios of random pairs from the same universe traded by the same rule. For V5 the first test is against SPY on
  the same days, not T-bills (a stock-only rule beats T-bills just by owning stocks).
- **Order of work:** plan committed first; fitting years (stocks 2000-2014, crypto 2020-2022) computed and looked at;
  scripts frozen (`frozen.json`, committed); scored years run once.

## Results

### The bar (scored years)

| Version | Mean a month | A year | P (time) | P (random pairs) | Passes |
|---|---|---|---|---|---|
| V1 Stocks, top 20 pairs | -0.080% | -1.0% | 0.93 | 0.94 | no |
| V2 Stocks, same industry | -0.078% | -1.0% | 0.90 | 0.93 | no |
| V3 Crypto, top 10 pairs | -0.227% | -4.1% | 0.77 | 0.91 | no |
| V4 Stocks, cointegration | -0.071% | -0.9% | 0.87 | 0.43 | no |
| V5 Stocks, long-only half, vs SPY | -0.185% | -2.4% | 0.93 | 1.00 | no |

Fitting years, for comparison: V1 +0.046% a month (P 0.37), V2 +0.044% (0.31), V3 +0.72% (0.17), V4 +0.16% (P 0.09,
random pairs 0.006), V5 +0.43% vs SPY (P 0.003, random pairs 0.001: it would have "passed" there).

### Before and after costs (mean a month, scored years)

| Version | Before costs | After costs | Costs doubled, borrow 2% | No one-day wait |
|---|---|---|---|---|
| V1 | +0.045% | -0.080% | -0.257% | -0.071% |
| V2 | +0.039% | -0.078% | -0.244% | -0.073% |
| V3 | -0.102% | -0.227% | -0.353% | +0.052% |
| V4 | +0.084% | -0.071% | -0.287% | -0.077% |
| V5 (vs SPY) | -0.134% | -0.185% | -0.235% | -0.185% |

The borrow fee cost V1 about 0.3% a year (-0.055% a month without it). In crypto, funding paid to the short side added
+0.25% a month in 2023-26 (without it: -0.48%) and all of the 2020-22 profit (without it: -0.04% a month instead of
+0.72%). Returns on "employed capital" (only pairs that traded) are almost the same, because 94% of chosen pairs
traded at least once.

### By era (stocks, after costs)

| Era | V1 | V2 | V4 | V5 (vs SPY) |
|---|---|---|---|---|
| 2000-02 (inside the paper's 1962-2002 sample) | +4.2% a year | +3.1% | +7.2% | +21.1% |
| 2003-06 (after its sample, before the 2006 publication) | -0.2% | +0.1% | +1.3% | +1.9% |
| 2007-14 (after publication) | -0.6% | -0.3% | +0.1% | +1.0% |
| 2015-26 (scored) | -1.0% | -1.0% | -0.9% | -2.4% |

Best years were crashes: 2008 +2.6% (SPY -37%), 2020 +4.5%, 2022 +1.9% (SPY -18%), as Do & Faff (2010) found. Year by
year: `TABLES.md` section 3.

### Trades (scored years, all 6 overlapping portfolios together)

| Version | Trades a year | Days held | Never converged | Return a trade | Trades that made money |
|---|---|---|---|---|---|
| V1 | 335 | 51 | 56% | -0.33% | 57% |
| V2 | 314 | 51 | 59% | -0.33% | 56% |
| V3 | 156 | 62 | 54% | -2.42% | 64% |
| V4 | 410 | 50 | 49% | -0.26% | 60% |
| V5 | 335 | 51 | 56% | -0.75% vs SPY | 49% |

In V1, a pair that came back together made +5.2% on average; one that didn't lost -4.6%, and more than half didn't.
The pairs are mostly utilities and REITs (CMS/DTE, AEP/XEL, XEL/WEC, UDR with another apartment REIT), plus
S&P Global/Moody's. Crypto's most-traded: DOT/FIL, ADA/DOT, AVAX/DOT, LTC/XRP, BTC/ETH.

### Risk and the link with SPY / BTC (scored years)

| Version | Months up | Worst month | Worst fall | Correlation | Beta | Alpha a month (t) |
|---|---|---|---|---|---|---|
| V1 | 39% | -1.6% | -11.5% | 0.11 with SPY | 0.02 | -0.10% (-1.7) |
| V2 | 39% | -2.0% | -11.3% | 0.10 | 0.01 | -0.09% (-1.7) |
| V3 | 48% | -18.4% (May 2026) | -31.4% | -0.22 with BTC | -0.07 | +0.07% (0.1) |
| V4 | 45% | -2.1% | -12.2% | 0.18 | 0.03 | -0.10% (-1.5) |
| V5 (vs SPY) | 45% | -4.9% | -33.1% | -0.44 | -0.19 | -0.00% (-0.0) |

So it adds nothing to holding SPY or BTC: no alpha (the estimates are at or below zero), and the stock versions are
almost independent of SPY only because they earn almost nothing at all.

## Compared with the alternatives ($2,000 at the start of the scored years)

| | Stocks, Jan 2015 - Nov 2026 | Crypto, Jan 2023 - Oct 2026 |
|---|---|---|
| Pairs, cash earning T-bill interest (V1 / V3) | $2,283 | $2,021 |
| Pairs, cash earning nothing (a retail account) | $1,777 | $1,702 |
| Same-industry (V2) / cointegration (V4), with interest | $2,290 / $2,310 | |
| Long-only half (V5), idle cash earning nothing | $3,813 | |
| T-bills | $2,569 | $2,373 |
| Hold SPY | $8,601 | |
| Hold BTC | | $9,380 |
| Hold SOL / stake SOL (about 5% a year) | | $19,165 / about $23,100 |
| The memecoin rule (about -5% a trade, from the brief) | loses far faster than any of these | |

## What it would take in practice with $700 - $2,000

- **Shorting stocks needs a margin account.** Many brokers require about $2,000 of equity to open one (in the US,
  FINRA Rule 4210), and a short needs collateral of about 150% of its value (Reg T style). With $700 you can't short
  at most brokers: only the long-only half is possible, and it trailed SPY.
- **Whole shares.** Most brokers won't short fractional shares. The median share price traded was $79; in 53% of
  pairs the dearer stock cost over $100 a share. With $2,000 (about $4,000 of positions at 50% margin), that is about
  4 pairs at $500 a side, not the paper's 20 pairs in 6 overlapping books (120 slots).
- **Work:** one 20-pair book means about 56 round trips a year (about 220 orders), each placed at a close and checked
  daily. Hard-to-borrow fees, recalls of borrowed shares and taxes on short-term gains (not modeled) would make it
  worse.
- **Crypto:** needs a futures account (not offered to retail in some countries). $2,000 runs 10 pairs at about $100
  a side (spot cash plus perpetual margin). Binance's minimum orders are a few dollars for most coins. The real risk
  is the short side: 55 scored-year trades lost the whole slot when the shorted coin doubled.

## Honesty

- **Variants:** 5, all written in PLAN.md (committed Nov 30, 20:20 UTC) before any price was downloaded. Nothing was
  tuned; the paper's settings were used as published.
- **What was seen when:** probes before the plan showed only counts and whether sources answered. A timing test on two
  2005 formations (partial data) printed pair names and trade counts only. The crypto fitting years were run first
  (Nov 30 ~23:07), then the stock fitting years (Dec 1 01:22-01:28). The scripts were frozen at 01:28
  (`frozen.json`, commit 9c90c17), and the scored years were run once at 01:29-01:35 (commit fdaecf8).
- **Amendments (PLAN.md table):** (1) a coin whose symbol was reused after a redenomination becomes two assets, so old
  LUNA's crash stays in; (2) Binance's archive misses Feb 26-28, 2022 for most perpetuals, so a perpetual counts if it
  traded within 5 days of the formation's end; (3) **after seeing the crypto fitting years**, a slot can no longer
  lose more than it holds (shorting BNB in early 2021 had lost 9.9 times the slot, giving months below -100%); a
  margin call or liquidation would have closed it. Amendment 3 applies to every version and to the random pairs; it
  was decided before any scored year was computed, and it can only shrink losses.
- **A fitting-years "pass" that failed later:** V5 beat SPY by 0.43% a month in 2000-2014 (P 0.003), almost all of
  it in the 2000-02 tech crash (+21% a year), when steady "old economy" pairs beat a tech-heavy SPY. On the unseen
  years it lost 2.4% a year to SPY. V4 also looked better in 2000-14 (random-pairs P 0.006) and lost after 2015.
- **Stock tickers:** the PEAD study's hand-checked map was reused; 20 more tickers were checked by name only, before
  any stock return (`ticker_review.csv`: 5 kept, 15 dropped).

## Limits

- **Survivorship (the big one).** Yahoo has no history for most companies that were taken over or went bankrupt. Of
  the S&P 500 member tickers, the share with prices is 44% in 1999, 73% in 2015 and 99% in 2026 (`TABLES.md` section
  9). The missing ones include the pairs that never converge (a takeover target that jumps, a firm that collapses),
  so the real results were probably worse than shown. Even with this bias in its favour, pairs trading lost.
- Yahoo rate-limited this machine for hours (several studies shared it); every ticker was still fetched. Stooq answers
  with a bot check and Nasdaq's history goes back only 10 years, so there was no second source.
- Costs are fixed assumptions: 0.5% a year to borrow (hard-to-borrow stocks cost far more, not modeled); daily closes
  only; no taxes. The cost stress (costs doubled, borrow 2%) makes every version clearly negative.
- Crypto: Binance's perpetual archive starts in Jan 2020 (so the first crypto portfolios had 10-28 coins), the scored
  window ends Oct 31, 2026 (the archive's monthly files end there), and renamed coins (e.g. MATIC to POL) restart as
  new assets. Memecoins were left out by a fixed list (blinding).
- The 2000-02 era is short and unusual; one crash is not proof the rule works in crashes.

## Sources

- Gatev, Goetzmann & Rouwenhorst (2006), "Pairs Trading: Performance of a Relative-Value Arbitrage Rule", Review of
  Financial Studies 19(3): https://econpapers.repec.org/RePEc:oup:rfinst:v:19:y:2006:i:3:p:797-827 (working paper:
  https://nber.org/papers/w7032)
- Do & Faff (2010), "Does Simple Pairs Trading Still Work?", Financial Analysts Journal 66(4):
  https://econpapers.repec.org/RePEc:taf:ufajxx:v:66:y:2010:i:4:p:83-95
- Do & Faff (2012), "Are pairs trading profits robust to trading costs?": https://strathprints.strath.ac.uk/id/eprint/41722
- Rad, Low & Faff (2016), "The profitability of pairs trading strategies: distance, cointegration and copula methods",
  Quantitative Finance 16(10): https://econpapers.repec.org/RePEc:taf:quantf:v:16:y:2016:i:10:p:1541-1558
- MacKinnon (2010), "Critical Values for Cointegration Tests", QED Working Paper 1227:
  https://ideas.repec.org/p/qed/wpaper/1227.html
- S&P 500 membership: https://github.com/fja05680/sp500 and Wikipedia's "List of S&P 500 companies" and "Historical
  components of the S&P 500" (via `../pead/`)
- Prices: Yahoo Finance chart API (https://query2.finance.yahoo.com/v8/finance/chart/), Binance public data
  (https://data.binance.vision, https://data-api.binance.vision)
- Industries: Ken French's SIC to Fama-French 12 file:
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
- Margin rules: FINRA Rule 4210: https://www.finra.org/rules-guidance/rulebooks/finra-rules/4210

## Files and rerun

All in `research/quant/round8/pairs/`. Run from the repository root with `/home/user/ClaudeBot/.venv/bin/python -I`
(heavy steps under `nice -n 10`). Raw downloads go to the scratch folder (`common.py`, `SCRATCH`) and are not
committed.

| Step | Command (script) | Output |
|---|---|---|
| Lists, prices | `fetch_stocks.py lists`, `fetch_stocks.py yahoo` | scratch `wiki/`, `french/`, `yahoo/` |
| Crypto files | `fetch_crypto.py list`, `fetch_crypto.py spot`, `prepare_crypto.py spot`, `fetch_crypto.py perp` | scratch `binance_*` |
| Checks | `review_list.py` (names), `check_zips.py`, `crypto_checks.py`, `yahoo_status.py`, `list_summary.py` | `review_candidates.csv`, `crypto_checks.json` |
| Panels | `prepare_stocks.py`, `prepare_crypto.py full` | `stock_prep_stats.json`, `crypto_prep_stats.json`, `adjust_flags.csv`, `big_moves.csv` |
| Self-test | `selftest.py` | `selftest.json` (hand-checked trade, planted pairs found, random walks give nothing) |
| Fit, freeze, score | `run.py fit`, `freeze.py`, `run.py score` | `results_*.json`, `trades_*.csv.gz`, `pairs_*.csv.gz`, `frozen.json` |
| Tables | `report.py`, `extras.py` | `TABLES.md`, `summary.json`, `extras.json` |

Code: `engine.py` (pair choice, the trading rule, slot accounting, bootstrap), `study.py` (formations, markets,
random pairs), `crypto_rules.py` (exclusion lists), `common.py` (gentle downloads), `ticker_review.csv` (name
review), `PLAN.md` (the plan and its amendments).
