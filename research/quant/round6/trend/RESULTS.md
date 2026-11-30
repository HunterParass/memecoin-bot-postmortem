# Trend and risk rules on SPY, QQQ, BTC, ETH and SOL: results (Nov 30, 2026)

## The answer

1. **No rule earned more for the risk it took than plain holding.** I scored 18 published or popular rules after
   costs, on years they were not tuned on. None beat holding on return for the risk (the best P was 0.14; the bar was
   0.0014).
2. **The trend rules do cut the big crashes, but you pay in growth.** Faber's monthly rule on SPY since 2007 turned
   $2,000 into **$10,300 instead of $14,750** (8.6% a year against 10.6%). Its worst fall was **-21% instead of -55%**
   (-$420 instead of -$1,100 on $2,000). It sidestepped 2008, but one crash is too little to prove skill: the test
   against random timing just missed the bar (P 0.002).
3. **One rule passed, as "safer for less": volatility targeting on QQQ (the Nasdaq-100 fund).** Each month it holds
   less QQQ after a jumpy month. From 2017 to 2026 it made **12.9% a year against 19.6%**, and its worst fall was
   **-14% against -35%**. On $2,000 that is **$6,640 instead of $11,720**, with a worst drop of **-$280 instead of
   -$700**. A fixed 60% QQQ / 40% T-bills ended with the same money but fell -22%. The same rule on SPY did not pass.
4. **Crypto: nothing passed over the last 3 years.** BTC above its 50-day average made +30% a year against +17% for
   holding, with a worst fall of -32% against -53%. But that is within luck (P 0.14), and it switched 22 times a year.
   The slow crossover chosen on 2017-2023 lost money on all three coins: SOL **-14% a year against +13.5%** for holding
   staked SOL.
5. **The famous rules faded once published.** Before publication, every trend rule beat holding on risk-adjusted
   return in US data back to 1927 (Faber: Sharpe 0.56 against 0.43). Afterwards the edge shrank to almost nothing
   (0.56 against 0.55). Antonacci's 12-month rule on SPY since 2014: **8.3% a year against 13.1%, with the same -34%
   worst fall** (2020's crash was too fast for a monthly rule). Dual momentum (GEM) since 2015: **4.4% a year
   against 13.0%** ($3,340 against $8,610 on $2,000).

**What it means for the owner.** Holding an index fund (or staked SOL) still wins on growth. The rules here buy a
smaller worst fall by giving up growth, and most of that comes from simply sitting in cash part of the time. A fixed
split (say 70% fund, 30% T-bill fund) does much the same with no decisions and no taxable sales. The one rule with
evidence that its timing helped (volatility targeting on QQQ) keeps about two-thirds of the yearly growth. It needs
a small trade most months and a spreadsheet to work out the volatility. For idle SOL, no rule beat simply holding it
staked by more than luck, and every rule gives up the staking yield (~6.7% a year) while it is out.

**Next action for you: none.** If you ever hold a Nasdaq-100 fund and the swings bother you, section 4 shows the one
rule that passed. It is optional and has nothing to do with the bot.

## 1. How it was done

- **Plan first.** PLAN.md (commit 1db385f, 15:03 UTC) fixed the question, data, costs, the 69-variant grid, the time
  split, the nulls and the bar before any price was downloaded. Data checks (4f1f939, 15:21), then the tuning run and
  the frozen choices (0f60c17, 15:22), then **one** scoring run (15:23-15:27). Nothing was changed after any scored
  number was seen. The amendments table in PLAN.md has four entries (three small changes, all made before the data they
  touch were read, and one exposure note).
- **Rules (as published, then our one-day delay):** every rule reads its signal at a close and trades at the **next**
  day's close (a beginner checks after the close and acts the next day).
  - **Faber** (2007): at each month end, in if the fund's total-return level is above its N-month average, else in
    T-bills. Tested N = 6, 8, 10, 12.
  - **Daily moving average** (Brock, Lakonishok and LeBaron 1992; the "200-day line"): in if above the N-day
    average. N = 50, 100, 150, 200.
  - **Absolute momentum** (Antonacci 2013): in if the last L months beat T-bills. L = 6, 9, 12.
  - **Dual momentum GEM** (Antonacci 2014): if US stocks beat T-bills over L months, hold the stronger of US and
    international stocks; else US bonds. L = 6, 9, 12. Scored on SPY, VEU (all-world ex-US) and AGG (US bonds).
  - **Volatility targeting** (Moreira and Muir 2017; Harvey et al. 2018): each month hold min(1, target / last W
    days' volatility) of the fund, the rest in T-bills. No borrowing. W = 21 or 63 trading days; target 10% or 15%
    a year (crypto: W = 30 or 90 days, target 40% or 60%).
  - **Crypto lines:** price above its 20/50/100/200-day average, and crossovers 20/50, 50/100, 50/200 ("golden
    cross"), 100/200.
- **Tuning (choosing the length), on early data only.** Stocks: the Ken French US market from 1927 to the year
  before each rule came out (Faber to 2005, moving average to 1989, absolute momentum to 2012, GEM 1991-2013 with
  French developed-ex-US and Vanguard's bond index fund, volatility to 2015). The length chosen there was used
  unchanged on SPY and QQQ. Crypto: one choice for all three coins, on data before Dec 2023. Rule: the best Sharpe
  ratio, keeping the published length if it was within 0.02. **Chosen:** Faber 12 months, moving average 100 days,
  absolute momentum 12 months, GEM 6 months, volatility 21 days at 10%; crypto: 50-day line, 100/200 crossover,
  30-day volatility at 40%.
- **Scored once:** stocks on the years after publication (Faber 2007-, moving average 1993-, absolute momentum
  2014-, GEM 2015-, volatility 2017-; all to Nov 27, 2026) and on the latest 3 years (Dec 2023 - Nov 2026). Crypto
  on Dec 2023 - Nov 29, 2026.
- **Costs:** funds 2 bps a side on the fund and on the T-bill fund (4 bps a switch); crypto 0.10% fee + 0.05%
  slippage a side; SOL another 0.05% a side to swap staked SOL. **Cash:** T-bills for stocks (French RF, then the US
  Treasury 13-week bill); 0 for crypto (5% as a sensitivity). **Staked SOL** earns 6.7% a year while held, so "hold
  SOL" means holding staked SOL; the unstaked case is a sensitivity.
- **The bar (fixed in advance):** 18 frozen rules x 2 tests = 36, so **P < 0.05/36 = 0.0014**. Test 1: Sharpe
  above holding's. Test 2: worst drawdown smaller than holding's. Each P is the larger of (a) a paired block
  bootstrap against holding (3-month blocks, 10,000 resamples) and (b) **random timing**: 10,000 reshuffles of the
  rule's own in and out periods, with the same time in the market and the same number of switches. So a smaller
  drawdown from just being in cash more often does not count. Passing test 1 = "better", test 2 only = "safer for
  less". For stocks, the last 3 years must point the same way.

## 2. Results: the 18 scored rules

After costs. CAGR = growth a year. Worst DD = deepest fall from a high. Time in = average share invested. Full tables,
every variant and year-by-year returns: TABLES.md.

| Rule (frozen length) | Asset | Years | CAGR rule / hold | Worst DD rule / hold | Sharpe rule / hold | Time in | Sales a year | P Sharpe | P DD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Faber (12 months) | SPY | 2007-2026 | 8.6% / 10.6% | -21% / -55% | 0.58 / 0.53 | 79% | 0.7 | 0.35 | 0.0020 | no evidence |
| Moving average (100 days) | SPY | 1993-2026 | 7.0% / 10.7% | -48% / -55% | 0.43 / 0.51 | 74% | 5.5 | 0.69 | 0.49 | no evidence |
| Absolute momentum (12 m) | SPY | 2014-2026 | 8.3% / 13.1% | -34% / -34% | 0.47 / 0.69 | 87% | 0.4 | 0.97 | 0.97 | no evidence |
| Volatility target (21 d, 10%) | SPY | 2017-2026 | 10.3% / 14.4% | -18% / -34% | 0.69 / 0.69 | 75% | 4.7 | 0.45 | 0.020 | no evidence |
| Faber (12 months) | QQQ | 2007-2026 | 11.0% / 15.5% | -29% / -53% | 0.60 / 0.69 | 80% | 0.8 | 0.68 | 0.019 | no evidence |
| Moving average (100 days) | QQQ | 1999-2026 | 9.0% / 10.1% | -47% / -83% | 0.48 / 0.42 | 70% | 6.0 | 0.30 | 0.011 | no evidence |
| Absolute momentum (12 m) | QQQ | 2014-2026 | 15.4% / 17.7% | -29% / -35% | 0.72 / 0.77 | 88% | 0.4 | 0.72 | 0.079 | no evidence |
| **Volatility target (21 d, 10%)** | **QQQ** | 2017-2026 | **12.9% / 19.6%** | **-14% / -35%** | 0.86 / 0.78 | 60% | 5.8 | 0.24 | **0.0004** | **safer for less** |
| GEM (6 months) | SPY/VEU/AGG | 2015-2026 | 4.4% / 13.0% | -36% / -34% | 0.22 / 0.66 | 78% in stocks | 1.1 | 1.00 | 0.98 | no evidence |
| Price above 50-day line | BTC | Dec 2023-Nov 2026 | 29.6% / 16.7% | -32% / -53% | 0.95 / 0.56 | 56% | 11.3 | 0.14 | 0.096 | no evidence |
| 100/200-day crossover | BTC | same | -1.4% / 16.7% | -51% / -53% | 0.15 / 0.56 | 59% | 1.0 | 0.85 | 0.74 | no evidence |
| Volatility target (30 d, 40%) | BTC | same | 11.2% / 16.7% | -54% / -53% | 0.46 / 0.56 | 87% | 4.7 | 0.89 | 0.96 | no evidence |
| Price above 50-day line | ETH | same | 21.2% / -6.9% | -50% / -68% | 0.65 / 0.22 | 49% | 7.3 | 0.15 | 0.25 | no evidence |
| 100/200-day crossover | ETH | same | -31.1% / -6.9% | -82% / -68% | -0.54 / 0.22 | 51% | 1.0 | 0.95 | 1.00 | no evidence |
| Volatility target (30 d, 40%) | ETH | same | -6.4% / -6.9% | -60% / -68% | 0.08 / 0.22 | 66% | 5.3 | 0.84 | 0.90 | no evidence |
| Price above 50-day line | SOL (staked) | same | 10.9% / 13.5% | -62% / -74% | 0.46 / 0.55 | 51% | 10.7 | 0.56 | 0.38 | no evidence |
| 100/200-day crossover | SOL (staked) | same | -13.8% / 13.5% | -82% / -74% | 0.10 / 0.55 | 56% | 1.0 | 0.96 | 0.95 | no evidence |
| Volatility target (30 d, 40%) | SOL (staked) | same | 14.9% / 13.5% | -56% / -74% | 0.54 / 0.55 | 56% | 4.3 | 0.54 | 0.76 | no evidence |

**Why so many drawdown cuts still "fail":** most rules beat holding on drawdown clearly (bootstrap P 0.0001-0.0005
for Faber, the moving average on QQQ and volatility on SPY), but not random timing with the same time in market
(P 0.002-0.02). In plain words: being out of the market 20-30% of the time cuts the worst fall by itself, and with one
or two big crashes per period, avoiding them cannot be told apart from luck at this bar. Only volatility targeting on
QQQ beat both (P 0.0004 and 0.0001).

**Worst year and years beating holding (after publication).** The rules shine in one bad year and lag in many
ordinary ones. Faber on SPY: worst year -11% (2022) against -37% (2008) for holding; it beat holding in 3 of 20
calendar years, lost in 10 and tied in 7 (fully invested). The 100-day line on SPY: won 8, lost 25 of 34. Volatility
on QQQ: worst year -11% against -33% (both 2022); won 2, lost 8 of 10. GEM: won 0, lost 11 of 12.

**The latest 3 years (Dec 2023 - Nov 2026), stocks:** no rule grew faster than holding except the 100-day line on
SPY (19.1% a year against 18.3%; worst fall -8% against -19%; P 0.06). Volatility targeting on QQQ again fell less
(-11% against -23%) for less growth (13.2% against 19.5%), so its pass is not reversed lately. Absolute momentum never
left the market in these years (identical to holding).

## 3. Compared with holding, staking and the memecoin rule (on $2,000)

| Choice | Years | End value | Growth a year | Worst fall on $2,000 | Sales a year (each usually taxable) |
|---|---|---|---|---|---|
| Hold SPY | 2007-2026 | $14,750 | $211 (10.6%) | -$1,100 (2008-09) | 0 |
| Faber 12-month rule on SPY | 2007-2026 | $10,310 | $172 (8.6%) | -$420 | 0.7 |
| Fixed 79% SPY / 21% T-bills | 2007-2026 | $10,870 | $178 (8.9%) | -$930 | 0 (rebalancing only) |
| Hold QQQ | 2017-2026 | $11,720 | $391 (19.6%) | -$700 | 0 |
| **Volatility rule on QQQ (passed)** | 2017-2026 | **$6,640** | $258 (12.9%) | **-$280** | 5.8 small partial sales |
| Fixed 60% QQQ / 40% T-bills | 2017-2026 | $6,660 | $258 (12.9%) | -$440 | 0 (rebalancing only) |
| Hold BTC | Dec 2023-Nov 2026 | $3,180 | $335 (16.7%) | -$1,060 | 0 |
| BTC 50-day line | same | $4,360 | $593 (29.6%) | -$640 | 11.3 |
| Hold staked SOL | same | $2,930 | $270 (13.5%) | -$1,480 | 0 |
| Staking yield alone (JitoSOL, round 4) | 2 years | about +6.7% a year in SOL | | no SOL-price risk removed | 0 |
| The memecoin bot's rule | - | about -5% **a trade** | | | many |

The pass in plain numbers: the volatility rule on QQQ ended with **the same money as a fixed 60/40 split**, but its
worst fall was **-14% instead of -22%** (-$280 instead of -$440). That extra safety is what its timing added; the lower
growth against holding (-$5,080 over ten years on $2,000) is the price of holding about 60% on average.

**Whipsaws.** Most exits were bought back higher: Faber on SPY 11 of 13 exits; the 100-day line on SPY 139 of 185
(126 within 20 days); BTC's 50-day line 25 of 34. Each one is a small loss. The rule earns it back only in the rare
long crash.

**Pre-publication check (US market, same index before and after).** Sharpe, rule against holding:

| Rule | Before publication | After publication |
|---|---|---|
| Faber 12 months | 0.56 / 0.43 (1927-2005) | 0.56 / 0.55 (2007-Sep 2026) |
| Moving average 100 days | 0.75 / 0.43 (1927-1989) | 0.54 / 0.52 (1993-) |
| Absolute momentum 12 months | 0.54 / 0.41 (1927-2012) | 0.40 / 0.69 (2014-) |
| Volatility target 21 days, 10% | 0.53 / 0.43 (1926-2015) | 0.71 / 0.71 (2017-) |

The risk-adjusted edge was large before publication and is gone after it. The cut in the worst fall remains (e.g.
Faber: -48% against -84% before; -23% against -55% after).

## 4. What it would take in practice with $700-$2,000

- **Stocks:** any broker with zero commission and fractional shares. An S&P 500 or Nasdaq-100 fund, plus a short
  T-bill fund for the "out" money. Where US-listed funds are not sold to small investors, local funds track the same
  indexes. Costs at 2 bps a side are a few cents a year on $2,000; currency conversion fees, if any, matter more.
- **Faber's rule:** 5-10 minutes at each month end: compare the fund's price with its 10- or 12-month average (many
  free chart sites draw it). About one sale a year.
- **Volatility rule (the one that passed, on QQQ):** at each month end, download the last month's daily closes,
  compute the volatility (a spreadsheet: square the daily changes, average them, times 252, square root), then hold
  10% divided by that number of your money in the fund (all of it if the answer is above 1), the rest in the T-bill
  fund. 15 minutes a month. About 12 small trades a year.
- **Crypto:** an exchange with ~0.1% fees; for SOL, unstake (swap JitoSOL to SOL) and sell each time the rule
  exits, then buy and stake again. With the daily lines that is 10-20 sales a year.
- **Taxes, in plain words:** in most countries each sale is a taxable event. Holding means paying tax once at the
  end. A rule that sells 1-20 times a year pays tax on gains each year, which drags on growth. This study does not
  model tax.

## 5. Honesty

- **Variants:** 69 in the grid (15 per stock fund, 3 GEM, 12 per coin), all reported in TABLES.md; 18 frozen ones
  tested; k = 36. Expected false passes at this bar: about 0.05 in total.
- **What was seen when:** the plan was written before any price; the tuning used only pre-publication / pre-Dec-2023
  data, and its choices were committed (0f60c17) before the scored years were computed. One scoring run. A smoke run
  with 20 resamples checked the code paths before it; its output went to the scratch folder unread and was deleted.
- **Exposure notes (PLAN.md amendments):** looking at the layout of the cross-check file showed SPY's daily change for
  5 days in Nov 2026. The crypto cross-check showed a handful of BTC prices from Nov 11-15, 2026: Coinbase's Nov 13
  candle is bad (its close equals its low, 6.5% under its own next open), and Binance's is consistent.
- **What the tuning did:** it picked non-default lengths for six of eight families (Faber 12 rather than 10, 100 days
  rather than 200, GEM 6 rather than 12, crypto 50-day rather than 200, 100/200 rather than 50/200, a 40% rather than
  60% crypto target). Tuning on old data helped nothing: the published or popular defaults would have done better
  after publication in most of these (the 200-day line, GEM's 12 months, the 50/200 crossover, the 60% target), and
  worse in a few (the 10-month line on SPY, the 200-day line on BTC and ETH). None of the defaults would have beaten
  holding on Sharpe. Of all 102 variant-and-period tests in the grid, two cleared the bar: the frozen volatility rule
  on QQQ, and one default that was **not** frozen: the classic **200-day line on SPY** (1993-2026), worst fall -23%
  against -55% for 8.8% a year against 10.6% (P 0.0001 against both holding and random timing). Because it was not the
  frozen choice, picking it now would be hindsight. It is a candidate to pre-register for a forward test, not a
  finding.
- **The single pass is thin:** volatility targeting passed on QQQ (P 0.0004) but not on SPY (0.020). The nearby
  variant (15% target) sat right at the bar (0.0014), and the 63-day ones did not pass (0.05-0.09).
- **Every result here is after realistic costs**; the one-day trading delay changes little (TABLES.md section 8).

## 6. Limits

- Each scored period holds only one or two big crashes (2008, 2020, 2022). Drawdown tests on so few events are weak,
  and the random-timing null can only rank a few orderings when a rule switches rarely (the 3-year stock periods).
- The French index is not investable, and its 1920s-80s costs were far above 4 bps. It is used only to choose lengths.
- GEM proxies: VEU stands in for ACWI ex-US (the plan's choice), and the tuning years used developed markets only.
- SOL staking is a constant 6.7% a year (the actual rate fell from about 8% to 5%). Binance's USDT prices stand in
  for dollars. Cash after Sep 30, 2026 is the Treasury 13-week rate. FRED refused this network.
- The source papers: Antonacci's and Harvey et al.'s full texts were read. Moreira-Muir and Brock et al. were read
  through their abstracts. Faber's wording came through quotations (SSRN refused this reader), and GEM's rules
  through a published summary (the book was not available).
- Daily data only; no intraday stops, no taxes, no leverage, no shorting.

## 7. Sources

- Faber, M., "A Quantitative Approach to Tactical Asset Allocation", Journal of Wealth Management (2007);
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=962461 (rule wording via
  https://www.cxoadvisory.com/technical-trading/long-term-outperformance-from-trends-defined-by-moving-averages).
- Brock, W., Lakonishok, J., LeBaron, B., "Simple Technical Trading Rules and the Stochastic Properties of Stock
  Returns", J. Finance 47(5) (1992); https://ideas.repec.org/a/bla/jfinan/v47y1992i5p1731-64.html; working paper
  https://ideas.repec.org/p/att/wimass/90-22.html
- Antonacci, G., "Absolute Momentum: A Simple Rule-Based Strategy and Universal Trend-Following Overlay" (2013/2014);
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2244633
- Antonacci, G., *Dual Momentum Investing* (McGraw-Hill, 2014); GEM rules as summarized at
  https://indexswingtrader.blogspot.com/2016/10/prospecting-dual-momentum-with-gem.html
- Moreira, A., Muir, T., "Volatility-Managed Portfolios", J. Finance 72(4) (2017); https://www.nber.org/papers/w22208
- Harvey, C. et al., "The Impact of Volatility Targeting", J. Portfolio Management 45(1) (2018);
  https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf
- Data: Yahoo Finance chart API (https://query2.finance.yahoo.com/v8/finance/chart/SPY); Ken French data library
  (https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html); US Treasury daily bill rates
  (https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates);
  Binance public data (https://data.binance.vision); cross-checks: stockanalysis.com and Coinbase Exchange public
  candles (https://api.exchange.coinbase.com).
- Staking rate: research/quant/round4/beyond/RESULTS.md. Earlier studies: research/quant/round5/*/RESULTS.md.

## 8. Files and how to rerun

In research/quant/round6/trend/: PLAN.md (the plan and amendments), fetch.sh (downloads), common.py (loading,
signals, backtest, tests), rules.py (assets and grid), checks.py -> checks.json, selftest.py, train.py ->
train_results.json + frozen.json, score.py -> results.json, report.py -> TABLES.md, RESULTS.md.

```
S=/path/to/an/empty/scratch/folder                                     # raw files stay outside the repo
bash research/quant/round6/trend/fetch.sh $S                           # 10-40 min (Yahoo rate-limits)
export R6TREND_RAW=$S
cd research/quant/round6/trend
python -I checks.py && python -I selftest.py && python -I train.py     # seconds
python -I score.py && python -I report.py                              # about 5 minutes, one core
```

The data end is fixed in common.py (stocks Nov 27, crypto Nov 29, 2026), so a later rerun scores the same window.
