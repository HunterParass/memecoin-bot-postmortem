# Classic stock-picking anomalies inside the S&P 500 (52-week high, momentum, low volatility, reversal): results

## The answer

1. **No. None of the 5 stock-picking rules beat simply holding SPY after costs** (Jan 2017 - Nov 2026, years not
   used to tune them). 0 of 5 passed (the bar was P < 0.01). $2,000 in SPY became **$6,558** (price only; **$7,634**
   with dividends). The best rule, **12-1 momentum** (the 10 biggest winners of the last year, swapped monthly), made
   **$6,538**: a tie, with a rougher ride (worst fall -51% against SPY's -34%). The others: reversal **$3,795**, the
   blend **$3,443**, low volatility **$3,282**, 52-week high **$3,176**.
2. **Three of them did worse than picking stocks at random.** Random baskets with the same number of stocks and the
   same amount of trading beat the 52-week-high rule 98% of the time, low volatility 92%, the blend 88%. Momentum beat
   94% of random baskets, yet only tied SPY: small random baskets of S&P 500 stocks trailed SPY by 3-4% a year,
   because a few giant stocks drove the index.
3. **The bounce after a bad week is real, but trading costs eat it.** Buying the 20 biggest losers and holding 2
   weeks beat 99.5% of random baskets that traded as much, and was **+2.8% a year ahead of SPY before costs**. But it
   swaps almost every stock 26 times a year: about **8% a year in costs**, so it ended **5.5% a year behind SPY**.
   Swapping every week, as in the papers, cost about 19% a year (2005-2016).
4. **The effects faded or flipped after they were published.** In 100 years of US data, the reversal earned 11% a
   year before its 1990 papers and 1.6% after (about 0 since 2005). Momentum here swung from **-8.9% a year against
   SPY (2017-2021) to +9.0% (2022-2026)**. Low volatility was +1.4% a year ahead before its 2011 paper and about **7%
   a year behind** since 2017.
5. **The data were tilted in the rules' favour, and they still lost.** Only companies that still trade have prices
   (66% of members in 2005-2016, 91% in 2017-2026); that usually flatters stock picking. Dividends are left out on
   both sides; calm stocks pay more, but even with 1.5% a year added, low volatility stays 5.5% a year behind SPY.

**What it means for the owner.** For US stocks the plain answer stands: one S&P 500 index fund beat every one of
these famous "smart" picking rules, with one purchase and no work. Every rule here lost far less than the memecoin
rule (about -5% a trade), but none earned its effort. This joins the factor-fund study: the published edges are
mostly gone for a small long-only investor.

**Next action for you: none.**

## How it was done

- **Question.** Inside the S&P 500 as it was on each date, does holding the top N stocks by a classic signal (N = 10,
  15 or 20, small enough for $2,000 with fractional shares) beat SPY on growth AND on Sharpe ratio after costs, and
  beat random portfolios of the same size and turnover, on Jan 2017 - Nov 2026?
- **The 5 rules (k = 5).** V1 52-week high (George & Hwang 2004): the stocks whose close is nearest their highest
  close of the last 252 trading days. V2 12-1 momentum (Jegadeesh & Titman 1993): the biggest gains from 12 months
  ago to 1 month ago. V3 low volatility (Ang et al. 2006; Baker, Bradley & Wurgler 2011): the lowest standard
  deviation of daily returns over the last year. V4 reversal (Lehmann 1990; Jegadeesh 1990): the biggest losers of
  the last 5 trading days. V5 blend: the average of each stock's ranks on V1-V3, top N.
- **Trading.** Signals use closes up to the signal day (the last trading day of the month, quarter, week or every
  other week); the trade is at the next day's close. Equal weights; kept stocks are topped up to equal weight.
- **Costs per side:** 0.05-0.20% by the stock's daily dollar volume (0.05% above $500 million a day), plus 0.05%
  slippage, doubled on a day the stock moved more than 4%. Holding SPY is free. Stress check: everything doubled.
- **Members:** the PEAD study's point-in-time list (`round8/pead/members.csv.gz`, from fja05680's list and
  Wikipedia), one company per SEC filer, reused tickers dropped by that study's hand review. Eligible: a member on the
  signal day, with at least 240 real closes in the last 252 days (about 450 stocks a month in 2017-2026).
- **Prices:** Nasdaq's public chart data (split-adjusted daily closes and volumes, Jan 2003 - Nov 30, 2026), price
  only for the stocks, the random baskets and SPY alike. T-bills: the US Treasury's 13-week rate.
- **Tuning (2005-2016 only):** for each rule, N in {10, 15, 20} and the schedule (monthly or quarterly; for reversal,
  weekly or every 2 weeks): the pair with the best growth over SPY after costs was frozen and committed before the
  scored years were run.
- **The bar (each rule, P < 0.05/5 = 0.01):** (a) growth (mean monthly log return) above SPY's, block bootstrap of
  months (3-month blocks, 10,000 draws); (b) Sharpe ratio above SPY's, same bootstrap; (c) fewer than 1% of 1,000
  random baskets with the same N, schedule and number of stocks swapped at each rebalance (same members, same costs)
  as good on growth and on Sharpe (an uncentred count: the share of random paths at least as good).
- **Self-test before any real price:** on made-up prices the code found a planted signal (P 0.0002, better than every
  random basket) and did not pass on a panel with no signal; across 60 no-signal runs the rules' positions among the
  random baskets averaged 0.45 (0.5 expected; no look-ahead).

## Results

All tables are in `TABLES.md`. Gap = growth a year above SPY (mean monthly log return difference x 12). Price
returns throughout.

### The 5 rules on the scored years (Jan 2017 - Nov 2026), scored once

| Rule (frozen N, schedule) | A year | $2,000 became | Gap to SPY a year (P) | Sharpe (SPY 0.69) (P) | Random baskets as good (growth / Sharpe) | Worst fall | Passes? |
|---|---|---|---|---|---|---|---|
| V1 52-week high (20, quarterly) | 4.8% | $3,176 | -7.3% (0.98) | 0.22 (0.98) | 97.5% / 97.0% | -41% | no |
| V2 12-1 momentum (10, monthly) | 12.7% | $6,538 | -0.0% (0.41) | 0.46 (0.78) | 5.8% / 31.8% | -51% | no |
| V3 low volatility (10, quarterly) | 5.1% | $3,282 | -7.0% (0.96) | 0.26 (0.94) | 92.4% / 89.0% | -35% | no |
| V4 reversal (20, every 2 weeks) | 6.7% | $3,795 | -5.5% (0.86) | 0.29 (0.97) | 0.5% / 0.9% | -56% | no |
| V5 blend (20, monthly) | 5.6% | $3,443 | -6.5% (0.98) | 0.29 (0.97) | 87.6% / 80.8% | -34% | no |
| SPY | 12.7% | $6,558 | | 0.69 | | -34% | |

Reversal met the random-basket part of the bar (c) but failed against SPY (a, b). Momentum came closest to SPY.

### Before and after costs (scored years)

| Rule | Gap a year before costs | After costs | Costs x2 | Costs a year | Stocks swapped per rebalance | Rebalances a year |
|---|---|---|---|---|---|---|
| V1 52-week high | -6.1% | -7.3% | -8.5% | 1.2% | 18.6 of 20 | 4 |
| V2 momentum | +1.3% | -0.0% | -1.4% | 1.3% | 3.3 of 10 | 12 |
| V3 low volatility | -6.6% | -7.0% | -7.4% | 0.4% | 3.2 of 10 | 4 |
| V4 reversal | +2.8% | -5.5% | -13.9% | 8.3% | 18.5 of 20 | 26 |
| V5 blend | -4.8% | -6.5% | -8.2% | 1.7% | 8.8 of 20 | 12 |

The random baskets' own costs came out within 0.1-0.9 points a year of each rule's, so the turnover match worked.

### By era, after costs (gap to SPY a year)

| Rule | 2005-2010 | 2011-2016 | 2017-2021 | 2022 - Nov 2026 |
|---|---|---|---|---|
| V1 52-week high | -5.1% | -4.7% | -9.5% | -5.1% |
| V2 momentum | -0.4% | +1.5% | -8.9% | +9.0% |
| V3 low volatility | +1.4% | -0.4% | -6.9% | -7.0% |
| V4 reversal | +3.1% | -7.8% | -1.1% | -10.1% |
| V5 blend | -3.6% | -2.2% | -5.8% | -7.2% |
| Random baskets (median, e.g. V2's) | +2.2% | -0.4% | -3.7% | -4.4% |

Every era is after the momentum (1993), reversal (1990) and 52-week-high (2004) papers; for low volatility,
2005-2010 is before Baker, Bradley & Wurgler (2011). Random baskets of survivors beat SPY in 2005-2010 (missing
dead companies flatter them most then) and trailed it since 2017.

**Before vs after publication, long history (context).** Ken French's data (all US stocks, monthly, before costs):
the reversal factor earned **+11.1% a year in 1926-1989 (t 7.5)** and **+1.6% in 1990-2026 (t 0.8)**; -0.7% since
2005. The long-only version among big stocks (last month's biggest-stock losers minus the market): +2.2% a year
before 1990, -1.1% after. The factor study (`round8/factors`) found momentum's long-short premium fell from +8.8% a
year before 1993 to +4.7% after, and low volatility kept only a "same return, less risk" edge. No public long
history exists for the 52-week high; George & Hwang's 1963-2001 sample (all US stocks) found it beat plain
momentum, and its exact number could not be checked here.

### Fitting years (2005-2016), for the record

All 30 tuning runs are in `TABLES.md` section 4. The chosen ones made: 52-week high -4.9% a year against SPY
(worse than all 1,000 random baskets; it missed the 2009 rebound: the monthly 20-stock version made -2% that year
against +42% for all members), momentum +0.5%, low volatility +0.5%, reversal -2.3% (the weekly versions -12% to
-14% after about 19% a year in costs), blend -2.9%.

## Compared with the owner's other options (Jan 2017 - Nov 2026, $2,000)

| Option | $2,000 became | Worst fall | Notes |
|---|---|---|---|
| SPY, price only / with dividends | $6,558 / $7,634 | -34% | one purchase |
| Best rule here: momentum, 10 stocks | $6,538 (price only) | -51% | ~80-200 orders a year |
| Worst rule here: 52-week high | $3,176 (price only) | -41% | |
| BTC (Jan 3, 2017 - Nov 27, 2026) | $114,704 | -83% | from the PEAD study's context file |
| SOL (from Apr 10, 2020 only) | $150,528; staked ~$208,030 | -96% | staking adds about 5% a year |
| The memecoin rule | about -5% a trade | | |

BTC and SOL made far more over these years, with falls of 83-96% on the way; that is hindsight on two winners, not
a rule.

## What it would take in practice ($700 - $2,000)

- **Momentum (the closest):** 10 stocks, $70-200 each. 7 of the last 10 picks (Nov 2, 2026: INTC, WDC, MU, ILMN,
  STX, DELL, LITE, MRNA, MRVL, SNDK) cost more than $200 a share, so you need a broker with fractional shares (many
  have $1-5 minimum orders). About 3 of 10 stocks change each month: roughly 80 buys and sells a year, up to 200 if
  you also top up the others. Modelled costs: 1.3% a year (about $26 on $2,000). Every sale can be a taxable event
  in many countries; an index fund mostly defers tax.
- **Reversal:** 20 stocks at $35-100 each, about 960 orders a year, about 8% a year in costs ($166 on $2,000).
- **Low volatility:** the cheapest to run (10 stocks, 3 changes a quarter, 0.4% a year) but the furthest behind
  among the cheap ones: in Oct 2026 it held utilities and property companies (FRT, L, LNT, O, ATO, WEC, REG, FE,
  DUK, EVRG).
- None of this needs leverage, shorting or an account beyond a normal stock broker; it just didn't pay.

## Honesty

- **Variants:** 5 rules, each tuned over 6 grid points (30 runs) on 2005-2016 only; the 5 choices were committed
  (88e3504, Dec 1 02:22 UTC) before the scored years were run, once. Context lines (no verdict): costs x2, before
  costs, equal weight of all members, reversal traded at the signal-day close, a 1.5% dividend allowance for low
  volatility, Ken French's reversal history.
- **Timeline (UTC, Dec 1):** 01:37 plan committed (edf9c6a) before any data; 01:39-01:40 Treasury, Yahoo (SPY only)
  and French files downloaded; 01:46 French reversal context printed early (logged in the plan's Amendments: it
  includes 2017-2026 for monthly reversal in all US stocks; no choice depends on it); 01:48 code and synthetic
  self-test committed (4b22e30) before any stock price was opened; 02:17 the machine restarted mid-download (607 of
  626 files; resumed at 02:18, nothing partial kept); 02:20 data checks (no new fix needed); 02:21 tuning run (the
  52-week-high result looked extreme, so I checked on 2005-2016 only that it was real: the 2009 rebound; nothing
  changed); 02:22 frozen choices committed; 02:22-02:23 scored run, once.
- **After scoring:** nothing was re-run or changed. Added afterwards: a check of the reversal losers' next-day return
  (they kept falling one more day in 2011-2021 and bounced in 2005-2010 and 2022-2026: shifting the trade by one day
  moves the before-cost result by several points a year, so that edge is fragile); SPY's worst fall; line-length
  fixes in `report.py` (its output is identical).
- **Self-test detail:** in the no-signal check, momentum's average position on 12 synthetic runs was 0.31 (0.5
  expected); 30 more runs gave 0.48 (not saved), so it was chance.
- **Departures from the brief:** (1) price returns only, because Nasdaq's chart data have no dividends (both sides
  alike; SPY's dividends from one Yahoo request, for context); (2) the blend ranks stocks on the average of the three
  signals and holds N stocks, instead of holding three portfolios (30-60 stocks on $2,000); (3) the reversal's
  schedule was tuned between weekly and every 2 weeks, and every 2 weeks won (weekly lost to costs); (4) the random
  null matches the number of stocks swapped at each rebalance (its costs came out the same as the rules'); (5) the
  52-week-high paper's own number is not quoted (it could not be checked).

## Limits

- **Survivorship:** Nasdaq has no prices for most companies that were taken over or went bankrupt. Coverage of member
  days: 53% in 2005, 66% over 2005-2016, 82% in 2017, 91% over 2017-2026, 99% in 2026. Also missing: Berkshire
  Hathaway (BRK.B) and Brown-Forman (BF.B) (Nasdaq serves neither), Fannie Mae and Freddie Mac (to 2008), Dillard's
  and Ansys. Likely direction: it flatters every equal-weight basket against SPY, and reversal most (big losers on
  their way to bankruptcy are exactly the missing ones); 52-week high and low volatility are roughly neutral;
  momentum may be slightly understated (missing take-over jumps). The random baskets share the bias, so that
  comparison is the fairer one. With the missing companies, the rules would most likely look the same or worse.
- **Price only:** every level is about 1.5-2% a year below its total return (SPY: 12.7% vs 14.5% a year). Calm
  stocks pay more dividends than SPY (understating low volatility by roughly 1-1.5 points a year: not enough to
  change its result); momentum and 52-week-high stocks pay about SPY's yield or less.
- **Costs are assumed**, not measured (0.10-0.25% a side, more on a >4% day); at $100-200 orders, market impact is
  nil, but spreads on fast-moving losers can be wider.
- **One definition each:** the 52-week high uses closes (at a typical month-end in 2017-2026, 18 stocks sat exactly
  at their high, and more than 20 at 47% of month-ends, so the 20 picks among them were partly a random draw), low
  volatility uses total volatility over one year, reversal uses 5 trading days.
- **Ten years dominated by a few giant tech stocks** made any equal-weight basket trail SPY (all ~450 members equally
  weighted: 10.1% a year against 12.7%). A different decade could favour equal weighting; the random-basket test is
  there for that reason, and three of the rules lost to it too.
- Only S&P 500 stocks. The anomalies are usually stronger in small stocks, which cost more to trade.

## Sources

- Nasdaq public chart data: `https://api.nasdaq.com/api/quote/<TICKER>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30`
  (SPY with `assetclass=etf`)
- US Treasury daily T-bill rates: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<YEAR>&page&_format=csv`
- Yahoo Finance chart API (SPY total return only): `https://query1.finance.yahoo.com/v8/finance/chart/SPY`
- Ken French data library: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
  (`F-F_ST_Reversal_Factor`, `25_Portfolios_ME_Prior_1_0`, `F-F_Research_Data_Factors`)
- S&P 500 membership (via the PEAD study's committed files): https://github.com/fja05680/sp500 and
  https://en.wikipedia.org/wiki/List_of_S%26P_500_companies
- George, T. J. and Hwang, C.-Y. (2004), "The 52-Week High and Momentum Investing", Journal of Finance 59(5),
  https://doi.org/10.1111/j.1540-6261.2004.00695.x
- Jegadeesh, N. and Titman, S. (1993), "Returns to Buying Winners and Selling Losers", Journal of Finance 48(1),
  https://doi.org/10.1111/j.1540-6261.1993.tb04702.x
- Lehmann, B. N. (1990), "Fads, Martingales, and Market Efficiency", Quarterly Journal of Economics 105(1),
  https://doi.org/10.2307/2937816
- Jegadeesh, N. (1990), "Evidence of Predictable Behavior of Security Returns", Journal of Finance 45(3),
  https://doi.org/10.1111/j.1540-6261.1990.tb05110.x
- Ang, A., Hodrick, R., Xing, Y. and Zhang, X. (2006), "The Cross-Section of Volatility and Expected Returns",
  Journal of Finance 61(1), https://doi.org/10.1111/j.1540-6261.2006.00836.x
- Baker, M., Bradley, B. and Wurgler, J. (2011), "Benchmarks as Limits to Arbitrage: Understanding the Low-Volatility
  Anomaly", Financial Analysts Journal 67(1), https://doi.org/10.2469/faj.v67.n1.4
- McLean, R. D. and Pontiff, J. (2016), "Does Academic Research Destroy Stock Return Predictability?", Journal of
  Finance 71(1), https://doi.org/10.1111/jofi.12365

## Files and rerun

| File | What |
|---|---|
| `PLAN.md` | the plan, committed before any data, and its Amendments table |
| `common.py`, `fetch.py` | paths, the gentle curl downloader (User-Agent "research-script"), the downloads |
| `prepare.py` | the price panel and data checks -> `checks.json` |
| `core.py` | signals, the portfolio engine, the random null, the statistics |
| `selftest.py` -> `selftest.json` | the synthetic self-test |
| `fit.py` -> `train_results.json`, `frozen.json` | the 2005-2016 tuning and the frozen choices |
| `score.py` -> `results.json` | the scored years and context lines |
| `context.py` -> `context.json` | Ken French's reversal history |
| `report.py` -> `TABLES.md` | all tables |

```
cd research/quant/round8/anomalies
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
$P fetch.py                 # ~35 min: ~626 Nasdaq requests, 23 Treasury files, 1 Yahoo, 3 French files
$P selftest.py; $P prepare.py; $P fit.py; $P score.py; $P context.py; $P report.py   # ~4 min
```

A rerun on a later day downloads newer prices; the Nasdaq request ends at 2026-11-30, but Nasdaq's split adjustment
can change past closes after a new split (the results would move slightly, not the verdict). Raw downloads go to the
scratch folder named in `common.py` and are not committed.
