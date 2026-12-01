# Month-end rebalancing flows: step out of SPY when stocks have beaten bonds? Results

Scored once on Dec 1, 2026 (03:15 UTC), after the plan (PLAN.md) and the frozen rules (frozen.json) were committed.
Nothing about memecoins, pump.fun or the bot was read or used.

## The answer

1. **No. None of the 5 rules beat just holding SPY in the 10 test years (Dec 2016 - Nov 2026).** 0 of 5 passed.
   The bar was P < 0.01. The best "step out" rule had P = 0.47, a coin flip.
2. **Stepping out of SPY at month-end cost money.** $2,000 held in SPY became **$7,794**. Moving to T-bills for the
   last week of the 41 months when stocks had beaten bonds by 2.8 points or more ended at **$6,878**: about $900
   less. Switching into a bond fund instead: $7,138. Quarter-ends only: $6,918. The version fitted on 1997-2016:
   $7,838, just $44 more than holding.
3. **The pension-selling pattern is there, but too small to step around.** After a month when stocks beat bonds,
   SPY's last 5 trading days averaged **-0.2%**, against **+0.45%** in a normal month. But that dip is small next to
   SPY's normal swings (about 2% a week): SPY still rose in 56% of those weeks, and only 34% of the tested step-outs
   paid off.
4. **The reverse case looked best, and still failed.** After a month when bonds beat stocks (funds must buy stocks),
   SPY rose **+0.95%** in that last week on average (+0.43% normally). Holding SPY only in those 31 weeks, T-bills
   the rest of the time, turned $2,000 into **$3,327**, against $2,560 in T-bills. P = 0.020: not under 0.01. It was
   weaker after the paper's data ended (+0.44% a week), and it makes far less than just holding SPY.
5. **Against your other options:** holding SPY $7,794, a 60/40 stock/bond mix $4,852, T-bills $2,560, BTC $160,561
   (with an 84% drop on the way). These rules trade 3 to 16 times a year, so they lose far less than the memecoin
   rule (about -5% a trade). None of them is worth the effort.

**What it means for the owner.** Big pension funds really do sell stocks near month-end after a good month for
stocks, and you can see it in the averages. But the dip is small, and SPY usually still rises a little. Getting out
to dodge it gave up more gains than it saved. For someone holding an index fund, the best move was to do nothing.
That is the owner's call, not financial advice.

**Next action for you: none.**

---

## How it was done

- **The paper.** Harvey, Mazzoleni & Melone (NBER WP 33554, March 2025; revised Jan 2026) simulate a 60/40 fund
  (S&P 500 and 10-year Treasury futures) rebalanced on each month's last trading day. Their "Calendar signal" is how
  far its stock weight has drifted from 60%, about 0.24 x (stock return minus bond return so far this month). In
  1997-2023 it predicted lower stock returns the next day, but only in the last week of the month (one standard
  deviation: about -17 bps the next day), more so at quarter-ends, reversing within about two weeks. Before 1997 it
  did not work (their Table 4).
- **The signal here (D):** SPY's total return minus IEF's (the 7-10 year Treasury fund) since the last month-end
  close, read at the close where the switch is made. In the fit years: the Ken French US market minus a 10-year par
  Treasury note rebuilt from the Fed's yield curve (the paper's own long-history method).
- **The window (fixed from the paper):** decide at the close of the month's 5th-to-last trading day (T-4); be out for
  the last 4 trading days and the first day of the next month; back into SPY at that close. Five trading days.
- **The 5 tests (k = 5), all frozen on 1997-2016 data before the test years were touched:**

  | # | Rule | When | Out in |
  |---|---|---|---|
  | V1 | Month-end, top third | D > +2.81% at T-4 (top third of 1997-2016 months) | T-bills |
  | V2 | Month-end, fitted | the best of 30 window/threshold pairs in 1997-2016: the last 3 days (decide at T-3), D > +3.70% | T-bills |
  | V3 | Quarter-end only | quarter-to-date D > +6.59% at T-4 of Mar/Jun/Sep/Dec | T-bills |
  | V4 | Switch into bonds | as V1 | IEF (equals the long-IEF, short-SPY trade, so that is not tested twice) |
  | V5 | Reverse case | D < -1.20% (bonds beat stocks; bottom third): hold SPY in the window, T-bills otherwise | (in SPY only then) |

- **Periods.** Fit: Sept 1997 - Nov 2016 (231 months, the paper's start to the month before the ETFs' history).
  Scored once: Dec 2016 - Nov 2026 (120 months) on SPY, IEF, TLT and the Treasury's 4-week bill rate. 76 of those
  120 months were inside the paper's own sample (to Mar 2023); 44 came after it, and 21 after the paper first
  appeared (Mar 2025 on).
- **Costs (fixed before any data):** 1 bp a side on every ETF trade (SPY's 1-cent tick is about 0.2 bp of its
  price; IEF's is about 1 bp), commission $0 (Schwab and most US online brokers since Oct 2019). Stress: 5 bp a side
  (about a $1 commission on a $2,000 order). Cash earns the T-bill rate.
- **The bar (both needed):** (1) more net growth than holding SPY (V5: than T-bills), one-sided block bootstrap of
  the monthly return gap (12-month blocks, 10,000 draws), P < 0.05/5 = 0.01; (2) beat random days: the same number
  of 5-day blocks in random months on random days, 10,000 paths; the share at least as good as the rule
  (uncentred) under 0.01. Also reported: random months with the same window, and the same window every month.
- **Power (measured on synthetic data, selftest.py):** a real effect of 1% a window would pass this bar 39% of the
  time; 0.5% a window, 7%. No-effect worlds passed 1.5% of the time.

## Results: the 5 tests (scored once, Dec 2016 - Nov 2026)

| Rule | Times a year | Gain a window (before costs) | Windows that gained | $2,000 ends at | Benchmark ends at | Difference | P (bootstrap) | Random days at least as good | Random months at least as good | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 Month-end, top third, T-bills | 4.1 | -0.30% | 34% | $6,878 | SPY $7,794 | **-$915** | 0.94 | 56% | 38% | fail |
| V2 Month-end, fitted (last 3 days) | 3.1 | +0.03% | 52% | $7,838 | SPY $7,794 | **+$44** | 0.47 | 29% | 28% | fail |
| V3 Quarter-end only | 1.4 | -0.85% | 21% | $6,918 | SPY $7,794 | **-$876** | 0.99 | 91% | 82% | fail |
| V4 Switch into IEF | 4.1 | -0.19% | 41% | $7,138 | SPY $7,794 | **-$656** | 0.79 | 41% | 49% | fail |
| V5 Reverse: SPY only after bonds beat stocks | 3.1 | +0.90% | 65% | $3,327 | T-bills $2,560 | **+$767** | 0.020 | 5.6% | 4.4% | fail |

- Holding SPY made +14.6% a year (worst drop -34%). V1-V4 had the same worst drop (they hold SPY 92-97% of the
  time). V5 made +5.2% a year with a worst drop of -6% (Sharpe 0.50; holding SPY 0.81).
- **Stepping out in every month** (no signal) was worse still: $4,944 for the T-bills version, $5,953 for bonds.
  SPY's last week plus the first day of the month rose +0.43% on average, far above T-bills: the turn-of-the-month
  lift that round 5 measured.
- **Sensitivities did not change any verdict** (TABLES.md): at 5 bp a side V1 -$1,137, V5 +$685 (P 0.029); signal
  one day earlier V1 -$402, V5 +$740 (P 0.022); cash at 0% V5 +$642 (P 0.016); TLT instead of IEF in V4 -$176;
  bootstrap blocks of 3 and 24 months: V5 P 0.051 and 0.005, the others 0.46-0.99.

## SPY around month-end, by how stocks did against bonds this month

Average SPY return over the window (fit years: the Ken French market), with T-bills over the same days, by thirds of
D. Thirds use the 1997-2016 cutoffs throughout.

| Window | Third of D | Fit 1997-2016: SPY (T-bills), months | Scored 2016-2026: SPY (T-bills), months | 1971-1997 (context) |
|---|---|---|---|---|
| Last 5 days (T-4..T) | stocks beat bonds (top) | -0.01% (0.03%), 76 | **-0.18%** (0.04%), 41 | +0.22% |
| | middle | -0.19%, 79 | +0.35%, 47 | +0.45% |
| | bonds beat stocks (bottom) | **+1.19%** (t 2.6), 76 | **+1.40%** (t 3.0), 32 | +0.43% |
| | all months | +0.32%, 231 | +0.45%, 120 | +0.40% |
| The paper's week (T-3..T+1) | top | +0.37%, 76 | +0.35%, 41 | +0.17% |
| | bottom | +1.22% (t 2.9), 76 | +0.95% (t 2.0), 31 | +0.70% |
| | all months | +0.58%, 231 | +0.43%, 120 | +0.48% |
| First 5 days of next month (T+1..T+5) | top | +0.67%, 76 | +0.25%, 44 | +0.61% |
| | bottom | -0.23%, 76 | +0.34%, 26 | +0.46% |
| | all months | +0.26%, 230 | +0.50%, 119 | +0.40% |

The direction matches the paper: after stocks beat bonds, SPY's last 5 days were 0.3-0.6 points below a normal
month's; after bonds beat stocks, about 0.9-1.0 points above. Before 1997 there was little of it, as the paper found.
But in the top third SPY's last 5 days were only slightly negative: stepping out for exactly those days (not a
frozen rule) would have saved about 0.2% a time in the test years (about $18 a year on $2,000) and nothing in
1997-2016, and over the paper's week (which adds the next month's first day) SPY was up +0.35%. The strong side is the
reverse one, and a stock holder can't use it: they are already in. **This table was planned as description, not a
test:** the "last 5 days, bottom third" cell (+1.40%, t 3.0) was not one of the frozen rules, and picking it out
now would be choosing the winner after seeing the data.

## Inside and after the paper's sample (context, no verdict)

| Rule | Dec 2016 - Mar 2023 (in the paper's data) | Apr 2023 - Nov 2026 (after it) | Mar 2025 - Nov 2026 (after it was public) |
|---|---|---|---|
| V1 gain a window, events | -0.24%, 28 | -0.44%, 13 | -0.35%, 5 |
| V5 gain a window, events | +1.13%, 20 (P 0.027) | +0.44%, 11 (P 0.19) | +0.50%, 8 (P 0.14) |

V5's edge was larger inside the paper's own years and about halved after them; 8-13 events can't say more.

## Against your other options ($2,000, Dec 2016 - Nov 2026)

| Option | A year | $2,000 ends at | Worst drop |
|---|---|---|---|
| Hold SPY | +14.6% | $7,794 | -34% |
| Best rule here that holds SPY (V2) | +14.7% | $7,838 | -34% |
| A 60/40 mix (SPY/IEF, rebalanced monthly) | +9.3% | $4,852 | -21% |
| V5 (SPY only in "bonds beat stocks" weeks, T-bills otherwise) | +5.2% | $3,327 | -6% |
| T-bills only | +2.5% | $2,560 | 0% |
| Hold IEF (bonds) | +1.0% | $2,210 | -24% |
| BTC | +55% | $160,561 | -84% |
| Staking SOL | ~5% a year, paid in SOL (from the brief; the dollar result rides on SOL's price) | | |
| The memecoin rule | about -5% a trade (from the brief, not recomputed): ~$1,550 after 5 trades, ~$1,200 after 10 | | |

## What it would take in practice ($700-$2,000, no country assumed)

- **Trades:** V1 = 8 orders a year (sell SPY at the close of the month's 5th-to-last trading day, buy it back at the
  close of the next month's first day); V4 = 16 (two funds each way); V3 = 3; V2 and V5 = 6. Spread costs are tiny: about
  $0.40 a round trip on $2,000. Fees matter more if the broker charges per order ($1 an order = 5 bp each way).
- **Order type:** market-on-close orders (placed by about 3:50 pm New York time). Fractional shares or a cheaper
  S&P 500 fund for $700.
- **Cash:** T-bill returns need a money-market fund or T-bill ETF; many brokers' default cash pays far less.
  Since May 2024 US trades settle the next business day; buying with unsettled sale money and selling again before
  it settles can break cash-account rules.
- **Taxes:** each step-out sells SPY. In most countries that is a taxable sale, often at short-term rates; some
  countries block a loss when the same fund is bought back within 30 days (the US "wash sale" rule), which these
  rules would trigger every time. Holding SPY needs no sale at all.
- **Currency:** SPY and IEF trade in US dollars; converting money often costs 0.5-2% each way, far more than any
  edge here. Outside the US, local S&P 500 funds trade on other exchanges and closes.

None of this is recommended: nothing here beat holding SPY.

## Honesty

- **Tried:** 5 frozen tests, all reported. Also reported without a verdict, as planned: the window tables, the
  random-months and every-month comparisons, stress costs, cash at 0%, the one-day-earlier signal, TLT, other
  bootstrap blocks, and the before/after-paper splits. V2's 30-pair grid is in TABLES.md.
- **What was seen when:** PLAN.md was committed (02:59 UTC) before any download. Data checks read prices only. The
  fit (fit.py) ran on 1997-2016 data with the test years cut away first; score.py was debugged on the fit years
  only (results_debug_fit.json matches fit.py exactly); the rules and code hash were committed (06b90d1, 03:15);
  then the test years were scored once (983c9c1, 03:17). Nothing was changed after scoring.
- **Amendments (PLAN.md):** SPY dividends from one Yahoo request (Nasdaq lists none; stockanalysis only 5 years;
  they agree on the 20 shared dates); context years start 1971 (the Fed's 10-year yield starts then); **the
  random-days null was changed after the synthetic selftest showed it biased** (random blocks inside the rule's own
  months land on the strong days that made the signal; 3 of 4 no-effect worlds "passed"); the first amendment times
  were estimates and were corrected.
- **In the fit years, V5 already looked strong** (+$3,807 over T-bills on $2,000, P 0.002); it was frozen as
  planned and then fell short on new years. V1 already lost in the fit years (-$1,691).
- **Not unknown to me:** I know the broad market history to mid-2026 (stocks rose strongly from 2023). No rule was
  fitted to the test years. Two stray facts were seen by accident (a late-Nov 2026 T-bill rate and an S&P 500 level
  in a news headline); neither is a rule outcome.
- **Exposure:** none. Nothing here touches the bot, its journal, its coins or any memecoin result.

## Limits

- **Low power.** About 41 step-out weeks in 10 years. A true gain of 1% a window would pass this bar only 39% of
  the time. So this does not prove the effect is gone; it shows a small investor could not have banked it.
- **Proxies in the fit years.** The thresholds were set on the Ken French market and a rebuilt 10-year note, not on
  SPY and IEF (correlations 0.995 and 0.96 on the overlap). The paper's futures (and their CTD notes) differ again.
- **One decision a month.** The paper's strategy re-reads the signal daily and holds a long-short futures position;
  this study tests what a plain investor can do: be out or in, with two orders.
- **Close prices.** Trades are at the close; a real order is sent ~10 minutes earlier (the signal barely moves).
- **Not counted:** taxes, currency conversion, account fees, money-market fees.

## Sources

- Harvey, C. R., Mazzoleni, M. G. and Melone, A., "The Unintended Consequences of Rebalancing", NBER Working Paper
  33554 (March 2025, revised Jan 2026), https://www.nber.org/papers/w33554 ; SSRN 5122748; read here: the Jan 14,
  2026 Fisher College working-paper version, https://www.edhec.edu/sites/default/files/2026-03/Scientific%20paper.%20ssrn-5122748.pdf
  (Sections 1.2, 2.1, 3.1, 3.3, 4; Tables 1-4 and 6; Figures 3, 4 and D.4; Appendices A-B).
- Gurkaynak, R., Sack, B. and Wright, J. (2007), "The U.S. Treasury yield curve: 1961 to the present", *Journal of
  Monetary Economics* 54(8); data: https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv
- SPY, IEF, TLT closes (Nov 30, 2016 - Nov 30, 2026) and IEF/TLT dividends: Nasdaq,
  https://api.nasdaq.com/api/quote/SPY/historical?assetclass=etf&fromdate=2000-01-01&limit=9999&todate=2026-12-01
  (and IEF, TLT; `/dividends?assetclass=etf`).
- SPY dividends: Yahoo, https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=1477958400&period2=1796083200&interval=1mo&events=div
  (one request); checked against stockanalysis.com, https://stockanalysis.com/api/symbol/e/spy/dividend
- T-bills: US Treasury daily bill rates, https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_bill_rates&field_tdr_date_value=2026&page&_format=csv
  (one file a year, 2016-2026; 4-week coupon-equivalent rate).
- US market and T-bills before 2016: Ken French data library,
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip
- BTC: Coin Metrics community API, https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=PriceUSD&frequency=1d
- $0 commissions: Schwab press release, Oct 1, 2019,
  https://pressroom.aboutschwab.com/press-releases/press-release/2019/In-Conjunction-With-Chuck-Schwabs-New-Book-Invested-Schwab-Removes-the-Final-Pricing-Barrier-to-Investing-Online-by-Eliminating-U.S.-Stock-ETF-and-Options-Commissions/default.aspx
  and NPR, https://www.npr.org/2019/10/01/766110889/schwab-cuts-commissions-to-zero-as-free-trading-edges-toward-the-norm
- Method background: research/quant/round5/calendar/RESULTS.md (turn of the month), research/quant/round8/months/
  RESULTS.md, research/MECHANICAL_FLOWS_NOV06.md.

## Files and rerun

In `research/quant/round8/rebalance/`: PLAN.md (plan and amendments), RESULTS.md (this), TABLES.md (every table),
checks.json, selftest.json, fit_results.json, frozen.json, results_debug_fit.json, results.json, bench.json; code:
fetch.py, checks.py, common.py (loaders, proxies, engine, nulls), selftest.py, fit.py, freeze.py, score.py, bench.py,
report.py. Raw downloads are not kept (about 18 MB; the scratch folder is `common.SCRATCH`, or set R8REB_SCRATCH).

```
S=<an empty scratch folder>; export R8REB_SCRATCH=$S; PY=/home/user/ClaudeBot/.venv/bin/python
$PY -I fetch.py $S                        # ~1 minute, 22 requests, 2.5 s apart
$PY -I checks.py                          # data checks -> checks.json
nice -n 10 $PY -I selftest.py 200 100     # ~3.5 minutes, synthetic only
nice -n 10 $PY -I fit.py                  # fit years only -> fit_results.json
$PY -I freeze.py                          # -> frozen.json (re-running changes its timestamp)
nice -n 10 $PY -I score.py --debug-fit    # the scoring code on the fit years
nice -n 10 $PY -I score.py                # the test years, once -> results.json
$PY -I bench.py; $PY -I report.py > TABLES.md
```

A rerun downloads data up to its own day, so the numbers will move a little and the test years won't be fresh.
