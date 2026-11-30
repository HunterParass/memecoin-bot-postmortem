# Trend and risk rules on what a beginner holds: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Can a simple, published trend or risk rule on an S&P 500 fund (SPY), a Nasdaq-100 fund (QQQ), BTC, ETH
or SOL keep most of the gain of holding while avoiding the big crashes, after costs, on years the rule was not tuned
on and since it was published? "Lower drawdown for somewhat lower return" counts as a useful answer if it is real;
it will be stated in dollars on $2,000.

Written before any price history was downloaded. Probing which sources answer showed only metadata (Yahoo's first
trade dates for VBMFX, EFA and AGG; the Ken French files' sizes and dates). No price or return of any kind had been
read. Anything changed later goes in the Amendments table at the end, with the time and whether it was decided
before any of its data was read.

Long only, no leverage, no shorting: each rule is either in the asset (fully, or a fraction for volatility
targeting) or in cash. Nothing is built or traded; daily data only.

## 1. The rules, as published (sources read Nov 30, 2026)

| Family | Source | Rule as published | First public | Its own sample |
|---|---|---|---|---|
| **FABER** | Faber, "A Quantitative Approach to Tactical Asset Allocation", Journal of Wealth Management, Spring 2007 (SSRN 962461; working paper 2006; updated 2009, 2013) | At each month's last close: in if the month-end total-return level is above its 10-month simple average, else in 90-day T-bills. "All entry and exit prices are on the day of the signal at the close." "All data series are total return series including dividends." Costs and taxes ignored. | 2006 | US stocks 1900-2005 |
| **MA** (daily 200-day average) | Brock, Lakonishok and LeBaron, "Simple Technical Trading Rules and the Stochastic Properties of Stock Returns", J. Finance 47(5), 1731-1764, Dec 1992 (working paper circulated 1990-91). Folklore among traders for decades before | Daily: in when the close is above its N-day average (they test 50, 150 and 200 days on the Dow) | 1990 (paper) | Dow Jones 1897-1986 |
| **ABS** (absolute momentum) | Antonacci, "Absolute Momentum: A Simple Rule-Based Strategy and Universal Trend-Following Overlay", SSRN 2244633 (2013; version read: Apr 10, 2014) | Monthly: in if the asset's excess return over T-bills over the look-back is positive, else 90-day T-bills. Look-back 12 months ("Best results cluster at 12 months"). 20 bps a switch in the paper. | 2013 | Jan 1973 - Dec 2012 |
| **GEM** (dual momentum) | Antonacci, *Dual Momentum Investing*, McGraw-Hill, late 2014 (Global Equities Momentum); rules as summarized by indexswingtrader (2016) | Monthly, 12-month total returns: if the S&P 500 beat T-bills (absolute momentum first), hold whichever of the S&P 500 and ACWI ex-US did better (relative momentum); else US aggregate bonds | 2014 | 1974-2013 |
| **VOL** (volatility targeting) | Moreira and Muir, "Volatility-Managed Portfolios", NBER WP 22208 (Apr 2016), J. Finance 72(4), 1611-1644 (2017); Harvey, Hoyle, Korgaonkar, Rattray, Sargaison and Van Hemert, "The Impact of Volatility Targeting", J. Portfolio Mgmt 45(1), 14-33 (2018) | Hold weight = target volatility / recent volatility. Moreira-Muir: last month's realized variance, monthly. Harvey et al.: volatility (not variance), exponentially weighted, 10% target, daily; they find a higher Sharpe for stocks and thinner left tails. Both papers allow leverage. | 2016 | US stocks 1926-2015 (MM) |
| **Crypto MAs** | No single source: the 20/50/100/200-day averages and the 50/200 "golden cross" are the popular rules | Daily: in when the close is above the N-day average, or when the fast average is above the slow one | - | - |

Departures from the published versions, fixed now: (1) every rule trades at the **next** trading day's close after
its signal (a beginner reads the signal after the close and acts the next day); the same-close version is shown as a
sensitivity; (2) volatility targeting is capped at 100% invested (no borrowing), uses volatility rather than variance
(Harvey et al.; Moreira-Muir's robustness check finds the two alike) and rebalances monthly; (3) GEM's "ACWI ex-US"
is the VEU fund in the scored years and the Ken French developed-ex-US market in the tuning years (emerging markets
are not in that series); its bonds are the AGG fund (scored) and Vanguard's Total Bond Market index fund VBMFX
(tuning).

## 2. Data (public, keyless, about one request every few seconds, generic User-Agent "research-script/1.0")

| What | Source | Span expected |
|---|---|---|
| SPY, QQQ, VEU, AGG, VBMFX daily close (split-adjusted) and dividends | Yahoo chart API `query2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | SPY 1993-01, QQQ 1999-03, VEU 2007-03, AGG 2003-09, VBMFX 1986-12 to 2026-11-27 |
| US market (CRSP value-weighted, all NYSE/AMEX/Nasdaq) daily Mkt-RF and RF | Ken French data library, `F-F_Research_Data_Factors_daily_CSV.zip` | 1926-07-01 to ~2026-09/10 |
| Developed ex-US market daily Mkt-RF (US dollars) | Ken French, `Developed_ex_US_3_Factors_Daily_CSV.zip` | 1990-07 to ~2026-09/10 |
| 3-month T-bill rate (cash after French's last day) | FRED `fredgraph.csv?id=DTB3` | 1954 on |
| BTCUSDT, ETHUSDT, SOLUSDT daily candles (UTC days) | Binance public data, `data.binance.vision/data/spot/monthly/klines/<SYM>/1d/` plus the daily folder for November 2026 | BTC, ETH 2017-08-17; SOL 2020-08-11; to 2026-11-29 |
| Second source, prices only | stockanalysis.com history API (SPY, QQQ closes) and Coinbase Exchange public daily candles (BTC-USD, ETH-USD, SOL-USD) | recent years |

Raw files go to the scratch folder, one new empty folder per source, never into the repo; deleted at the end.

**Checks, on prices only, before any return (written to `checks.json`):** rows with a missing close dropped and
counted; Binance missing days counted; Yahoo against stockanalysis on every common day (close agreement within 0.05%
expected; dividends-adjusted columns are not compared); Binance against Coinbase on a sample of days (close within
0.5% expected: USDT vs USD); French RF against FRED DTB3 (levels, overlap). **Data rule fixed now:** if two sources
disagree by more than 0.5% on more than 1% of common days, I stop, find out why, and log the fix as an amendment
before going on.

**Total-return series.** Stock funds: daily return = (close + dividend paid that day) / previous close - 1 (the
ex-date). Signals for stock rules use this total-return level (as Faber and Antonacci did). French: daily total
return = Mkt-RF + RF. Crypto: the USDT close (USDT taken as $1). Staked SOL earns the staking yield on top (section 4);
SOL signals use SOL's price alone.

## 3. Time split

**Tuning ("before") period: lengths are chosen only here, once, then frozen in `frozen.json` and committed before
any scored year is computed.**
- Stocks: the French US market from 1926-07 to the end of the year before the rule's first public version. The
  chosen length is then used unchanged on SPY and on QQQ. For MA the cut is 1989-12-31 (before the working paper).
- GEM: French US market, French developed ex-US, VBMFX bonds and French RF, from the first month with a full
  look-back (1991) to 2013-12-31.
- Crypto: each coin from its first day to 2023-11-30. One choice per family for all three coins (the variant with
  the best average Sharpe across BTC, ETH and SOL), not one per coin.

**Scored periods, computed once with the frozen choices:**
- (a) **After publication** (stocks only): from Jan 1 of the year after first public (the release year itself is in
  neither period) to 2026-11-27. FABER 2007-, MA 1993- (after the 1992 journal version: SPY's whole life; QQQ from its first full 200 days),
  ABS 2014-, GEM 2015-, VOL 2017-. **The bar is applied here for stocks.**
- (b) **Latest 3 years: 2023-12-01 to 2026-11-27 (stocks), 2023-12-01 to 2026-11-29 (crypto).** For crypto this is
  the only scored period and **the bar is applied here**. For stocks it is a confirmation: a stock rule that passes
  on (a) is reported as "not confirmed lately" if its advantage points the other way on (b).
- Also shown, not scored: each rule on the French index after publication (same index as the tuning, so before and
  after compare like with like), and SPY/QQQ in their own years before publication.

Signals may use prices from before a period starts (look-backs); returns are counted only inside the period. Each
rule enters a period in the state its signal says, with no entry cost; holding is treated the same way.

## 4. Variants (the whole grid; nothing else will be added)

**Stocks (each on SPY and QQQ; tuned on the French US market):**
- FABER: N-month average, N in {6, 8, 10, 12} (published 10).
- MA: N-day average, N in {50, 100, 150, 200} (published 200).
- ABS: L-month excess return over T-bills > 0, L in {6, 9, 12} (published 12).
- VOL: weight = min(1, target / sigma), sigma = sqrt(252 x mean of the squared daily returns over the last W trading
  days); W in {21, 63}, target in {10%, 15%} a year (default: 21 days, 10%). Set at each month-end close, traded at
  the next close, held through the month.
- GEM (SPY base only): look-back L in {6, 9, 12} months (published 12).

**Crypto (each on BTC, ETH, SOL; tuned on the three coins together, before Dec 2023):**
- CMA: close above its N-day average, N in {20, 50, 100, 200} (default 200).
- CX: fast average above slow, (fast, slow) in {(20, 50), (50, 100), (50, 200), (100, 200)} (default 50/200).
- CVOL: as VOL with W in {30, 90} days, target in {40%, 60%} a year, sqrt(365) (default 30 days, 60%).

That is 15 variants per stock fund (30), 3 for GEM and 12 per coin (36): 69 in all, every one reported on every
period. **Selection rule (tuning period only):** the highest Sharpe ratio net of costs; if the default/published
length is within 0.02 Sharpe of the best, the default is kept (less fitting). Daily averages need N days of history
before a rule trades; the tuning period starts when the longest length in the family can trade.

## 5. Costs, cash, staking (fixed now)

- **Stock funds:** 2 bps a side on every fund bought or sold (commission 0). Going from SPY to cash sells SPY and
  buys a T-bill fund: 4 bps a switch. Volatility targeting pays 4 bps x the change in weight. The French index pays
  the same (unrealistic for the 1920s; it only ranks lengths).
- **Crypto:** 0.10% taker fee + 0.05% slippage = **0.15% a side**. SOL also pays 0.05% a side to swap staked SOL
  (JitoSOL) and SOL: **0.20% a side**.
- **Cash for stock rules:** the T-bill rate: French daily RF to its last day, then FRED DTB3 / 100 / 252 per trading
  day. GEM's cash is never used (it holds bonds when out).
- **Cash for crypto rules: 0** (stablecoins on the exchange). Sensitivity: **5% a year** (USDC lending; round 4
  measured 5.2%).
- **Staking:** holding SOL means holding staked SOL at **6.7% a year** (JitoSOL's realized rate over the last two
  years, research/quant/round4/beyond/RESULTS.md), accrued daily while in; a rule that is out loses it. Sensitivity:
  unstaked SOL (0%) for both the rule and holding. BTC and ETH are held unstaked.
- **Taxes:** not modelled. Every sale is counted, because in most places each sale is a taxable event.

## 6. Benchmarks and nulls

- **Hold:** buy and hold the same thing (SPY; QQQ; BTC; ETH; staked SOL), no costs. GEM's benchmark is SPY.
- **Fixed mix with the same time in market** (shown, not tested): e.g. a rule that was in 70% of the time against
  a constant 70% fund / 30% cash, rebalanced monthly. This is the "just hold less" alternative.
- **Random timing (the null for the bar):** 10,000 shuffles of the rule's own timing on the scored period, keeping
  its time in market and its number of switches: for in/out rules, the in-spells are put in a random order and the
  out-spells in a random order, alternating as in the rule, from the same starting state (spell lengths, time in
  market and switches are kept exactly; costs are charged the same way); for VOL, the monthly weights are randomly
  permuted across the months; for GEM, its spells (asset and length) are put in a random order.

## 7. The bar (fixed now)

There are 18 scored rules: FABER, MA, ABS, VOL on SPY and QQQ (8), GEM (1), CMA, CX, CVOL on BTC, ETH, SOL (9), each
with its frozen length. Each is tested two ways, so **k = 36** and the level is **P < 0.05 / 36 = 0.0014**:

1. **Better risk-adjusted:** Sharpe ratio (daily, net, excess over the cash rate; crypto over 0; annualized with
   sqrt(252) or sqrt(365)) above holding's.
2. **Smaller worst drawdown:** the deepest peak-to-trough fall of the daily net value smaller than holding's.

For each, P = the larger of: **P_boot**, a paired circular block bootstrap of the daily returns of rule and holding
(blocks of 3 months: 63 trading days, 91 crypto days; 10,000 resamples; one-sided, centred on the observed
difference: P = (1 + #{d* - d >= d}) / 10,001); and **P_rand**, the share of the 10,000 random timings that did at
least as well as the rule ((1 + #) / 10,001). Both must be small: beating holding, and beating random timing with the
same time in market (so a smaller drawdown from simply being in cash part of the time does not count).

Verdicts: **"better"** = passes test 1; **"safer for less"** = passes test 2 only (the dollar trade-off is stated);
**"no evidence"** = neither. Stocks: on the after-publication period, with the latest-3-years direction as the
confirmation; crypto: on Dec 2023 - Nov 2026. Every variant is reported regardless, with its two P values; the
grid's non-frozen variants get no verdict.

## 8. What gets reported (per rule, asset and period; RESULTS.md)

Yearly growth (CAGR) and the end value of $2,000; the worst drawdown (% and in dollars on $2,000); the worst
calendar year (years with at least 6 months in the period); Sharpe; time in market (average weight); switches and
sales a year (each sale is usually taxable); calendar years it beat holding; whipsaws (an exit followed by a re-entry
at a higher price: count, share of exits, and how many came back within 20 trading days / 30 crypto days).
Sensitivities (shown, not tested): same-close trading, crypto cash at 5%, unstaked SOL, 1-month bootstrap blocks.
Then the comparison with holding, staking SOL (~5% a year) and the memecoin rule (about -5% a trade), and what it
takes in practice with $700-$2,000.

## 9. Order of work and commits

1. This plan (commit). 2. `fetch.sh` downloads; `checks.py` writes `checks.json` (prices only; commit).
3. `selftest.py`: costs, the one-day lag, the spell shuffle (keeps time in market and switches) and the bootstrap on
synthetic data. 4. `train.py` computes the tuning period only (it cuts the data at the cut-off dates before computing
anything) and writes `train_results.json` and `frozen.json` (commit before scoring). 5. `score.py` runs once on the
scored periods and writes `results.json`; `report.py` makes the tables (commit with RESULTS.md).

Known before starting, from general knowledge (not from this data): the big falls (1929-32, 1987, 2000-02, 2008,
2020, 2022; crypto 2018 and 2022). The round 5 calendar study used a 200-day filter on some of its rules; its
results for that filter were not read.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 15:08 | FRED (DTB3) refused every request through this session's network proxy (HTTP/2 errors). Cash after the Ken French file's last day uses the US Treasury's daily 13-week bill rate instead (bank discount, `home.treasury.gov` daily Treasury bill rates CSV, 2025-2026), / 100 / 252. The same 3-month bill in substance. | Yes: no rate from either source had been read. |
| Nov 30, ~15:09 | Exposure note, not a change: looking at the layout of stockanalysis.com's file (the cross-check source) showed its "ch" field, SPY's daily % change, for 5 days (Nov 19-27, 2026). No rule's return had been computed; nothing was changed because of it. | - |
| Nov 30, ~15:12 | The data end is fixed in code at the last complete days (stocks 2026-11-27, crypto 2026-11-29), as section 3 says: the downloads also hold today's unfinished bar. | Yes. |
| Nov 30, ~15:17 | Reported yearly figures use calendar years: CAGR over the calendar span, and Sharpe annualized with the sample's own trading days a year (about 252 for funds, 365 for crypto, but ~300 for the French data before 1952, which include Saturdays). The tests are unaffected (scaling cancels). | Yes: no return had been computed. |
