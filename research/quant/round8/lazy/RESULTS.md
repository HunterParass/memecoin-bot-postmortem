# Lazy portfolios and small crypto sleeves, rebalanced: results (Nov 30, 2026)

## The answer

1. **No. None of the 5 mixes beat simply holding SPY on return for the risk by more than luck.** 0 of 5 passed
   (the bar was P < 0.01 against SPY and against the same mix never rebalanced; the best P against SPY was 0.19).
2. **The classic lazy portfolios were "safer for less".** From 2007 to Nov 2026, $2,000 in SPY became **$14,749**
   (worst fall -55%). 60/40 stocks/bonds, rebalanced once a year, became **$9,078** (worst fall -34%). The
   permanent portfolio (a quarter each in stocks, long bonds, gold, T-bills) became **$7,815** (worst fall -18%; it
   *gained* 1% in 2008 while SPY lost 37%). Both did beat a plain SPY + T-bills mix with the same swings
   ($8,329 and $6,677). But 2022 hit them too: 60/40 -16%, permanent portfolio -13%, SPY -18%.
3. **With stocks and bonds, rebalancing cost money.** Stocks kept beating bonds, so the 60/40 left alone drifted to
   86% stocks and ended **$1,196 richer** ($10,274). Since 1987, with Vanguard's index funds: **$84,798** never
   rebalanced against **$60,975** rebalanced yearly. Rebalancing keeps your risk where you set it; it is not free money.
4. **A small crypto sleeve did earn a "rebalancing bonus" in Dec 2021 - Nov 2026, but it only matched SPY.** 90% SPY
   / 10% BTC, rebalanced every quarter: **$3,506**; the same mix left alone: $3,287; SPY alone: **$3,418**. Same
   return for the risk as SPY (Sharpe 0.51 vs 0.52), a deeper worst fall (-28% vs -24%). With 10% SOL: **$4,139**, the
   best-looking, but within luck (P 0.22). The bonus came from the order of the moves (crash in 2022, rally after):
   reshuffling the same months gives an average bonus of about zero, and one this big about 1 time in 10.
5. **When crypto just goes up, rebalancing costs a lot.** In 2015 - Nov 2021 (BTC up 180-fold), the same 90/10 mix
   rebalanced quarterly made **$11,017**; left alone it made **$40,192**, with a -69% fall instead of -34%. Costs
   were tiny either way: about $2 over 5 years for the quarterly BTC trades.

**What it means for the owner.** A fixed mix rebalanced on a calendar is a good way to *control* risk, and it costs
almost nothing to run, but it did not beat plain SPY on return for the risk, here or in 20+ earlier tests. If you want
some crypto, a small fixed slice (5-10%) put back to target once a quarter or once a year keeps one bad coin from
sinking the account: SOL alone fell 96% from its high and turned $2,000 into $686 over these 5 years, while 90/10
SPY/SOL fell 33% at worst and made $4,139. That is a risk choice, not an edge.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md (question, data, costs, the 5 tests, the bar) was committed at 21:00 UTC on Nov 30, before
  any download. Amendments (logged in PLAN.md): the BTC data rule fired (sources differ at some month-ends; source
  sensitivities added, before any portfolio was computed); the calendar was widened for the 1987 context; descriptive
  extras after scoring.
- **Data (public, keyless).** Yahoo Finance daily closes and dividends (SPY, AGG, BND, TLT, IEF, GLD, DBC, BIL,
  VFINX, VBMFX, ^IRX), Binance daily candles (BTCUSDT from Aug 17, 2017; SOLUSDT from Aug 11, 2020), Coin Metrics'
  community PriceUSD (BTC before Aug 17, 2017; cross-checks). All end Nov 27, 2026.
- **Simulation.** Start with $2,000 at the target weights at the window's first close. Total returns with dividends
  reinvested. Rebalance at the month's last US close on the schedule (both legs the same day). Costs on every trade:
  ETFs 0.02% a side, BTC 0.15% a side (0.10% fee + 0.05% slippage), SOL 0.20% a side. The T-bill part earns ^IRX less
  0.10% a year.
- **The 5 tests (k = 5, each at P < 0.01).** T1 60/40 SPY/AGG, once a year; T2 permanent portfolio, Browne's band
  (back to 25% each when any part leaves 15-35%), both scored Jan 2007 - Nov 2026 with no tuning. T3 90/10 SPY/BTC,
  T4 95/5 SPY/BTC, T5 90/10 SPY/SOL, scored Dec 2021 - Nov 2026, with the schedule chosen on Jan 2015 - Nov 2021 from
  monthly, quarterly or a 5-point band (BTC outside 5-15%): **quarterly** won (fit Sharpe 1.39 vs 1.34 band, 1.31
  monthly; the same choice with Coin Metrics or Yahoo BTC prices).
- **The bar.** Pass only if Sharpe beats 100% SPY's AND beats the same mix never rebalanced, each P < 0.01 by a
  circular block bootstrap over months (6-month blocks, 10,000 resamples, every strategy re-run on each resampled
  path).

## Results

### The five tests

| Test | Years | $2,000 became (rebalanced) | Never rebalanced | 100% SPY | Sharpe: mix / never / SPY | Worst fall: mix / SPY | P vs SPY | P vs never | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| T1 60/40, yearly | 2007 - Nov 2026 | **$9,078** (7.9% a yr) | $10,274 | $14,749 (10.6%) | 0.67 / 0.69 / 0.63 | -34% / -55% | 0.19 | 0.94 | safer for less |
| T2 Permanent portfolio, Browne band | 2007 - Nov 2026 | **$7,815** (7.1%) | $7,859 | $14,749 | 0.73 / 0.64 / 0.63 | -18% / -55% | 0.27 | 0.0095 | safer for less |
| T3 90/10 SPY/BTC, quarterly | Dec 2021 - Nov 2026 | **$3,506** (11.9%) | $3,287 | $3,418 (11.3%) | 0.51 / 0.45 / 0.52 | -28% / -24% | 0.45 | 0.056 | no evidence |
| T4 95/5 SPY/BTC, quarterly | Dec 2021 - Nov 2026 | **$3,469** (11.6%) | $3,353 | $3,418 | 0.52 / 0.49 / 0.52 | -26% / -24% | 0.41 | 0.044 | no evidence |
| T5 90/10 SPY/SOL, quarterly | Dec 2021 - Nov 2026 | **$4,139** (15.7%) | $3,145 | $3,418 | 0.58 / 0.39 / 0.52 | -33% / -24% | 0.22 | 0.068 | no evidence |

Volatility (a year): 60/40 9.7%, permanent portfolio 7.7%, SPY 15.3% (2007-2026); 90/10 BTC 17.4%, 95/5 BTC 16.3%,
90/10 SOL 23.2%, SPY 15.6% (2021-2026). How big a gap the test could see: the bootstrap spread of the Sharpe gap
against SPY was 0.05 (60/40), 0.24 (permanent portfolio), 0.12 (10% BTC), 0.07 (5% BTC), 0.21 (10% SOL); passing
needed a gap of roughly 2.3 times that. The largest observed was +0.10.

### The rebalancing bonus (rebalanced minus never rebalanced)

| Mix | Bonus a year | In dollars on $2,000 | Never-rebalanced weights at the end | Where it sits among 10,000 reshuffled histories |
|---|---|---|---|---|
| 60/40 (2007-2026) | **-0.67%** | -$1,196 | 86% SPY / 14% AGG | average -0.93%; at least this good 45% of the time |
| Permanent portfolio | -0.03% | -$44 | 47% SPY, 11% TLT, 34% GLD, 9% T-bills | average -1.08%; 16% |
| 90/10 SPY/BTC (2021-2026) | **+1.44%** | +$219 | 94% SPY / 6% BTC | average +0.07%; 8% |
| 95/5 SPY/BTC | +0.76% | +$117 | 97% SPY / 3% BTC | average +0.02%; 8% |
| 90/10 SPY/SOL | **+6.18%** | +$994 | 98% SPY / 2% SOL | average +0.13%; 11% |
| 90/10 SPY/BTC, fit years 2015 - Nov 2021 | **-26.3%** | -$29,175 | 11% SPY / 89% BTC | (not tested) |

### The bad years (lazy portfolios, calendar-year return and worst fall inside the year)

| Year | 60/40 | Permanent portfolio | All-weather (reported) | SPY | Bonds (AGG / TLT) | Gold (GLD) |
|---|---|---|---|---|---|---|
| 2008 | -18.9% (fall -29%) | **+1.4%** (fall -15%) | +3.2% (fall -14%) | -36.8% (fall -48%) | +7.9% / +33.9% | +4.9% |
| 2020 | +14.0% (fall -21%) | +16.0% (fall -11%) | +15.6% (fall -14%) | +18.4% (fall -34%) | +7.5% / +18.2% | +24.8% |
| 2022 | -16.1% (fall -21%) | -13.0% (fall -18%) | -18.8% (fall -23%) | -18.2% (fall -24%) | -13.0% / -31.2% | -0.8% |

In 2022 bonds fell with stocks, so the 60/40 lost almost as much as SPY. The permanent portfolio's worst fall in 20
years came then (-18%, Dec 2021 - Oct 2022), not in 2008.

### Reported, no verdict

| Mix | Years | $2,000 became | Never rebalanced | Sharpe | Worst fall |
|---|---|---|---|---|---|
| All-weather style (30 SPY / 40 TLT / 15 IEF / 7.5 GLD / 7.5 DBC), yearly | 2007 - Nov 2026 | $6,967 (6.5%) | $7,369 | 0.61 (SPY 0.63) | -23% |
| 60/40 with BND instead of AGG, yearly | May 2007 - Nov 2026 | $8,749 | $9,823 | 0.67 (SPY 0.63) | -34% |
| 60/40 VFINX/VBMFX (Vanguard index funds), yearly, no costs | 1987 - Nov 2026 | $60,975 | $84,798 | 0.63 (VFINX 0.57) | -34% (VFINX -55%, $132,264) |
| 60/40, on Dec 2021 - Nov 2026 | | $2,780 | $2,844 | 0.30 (SPY 0.52) | -21% |
| Permanent portfolio, on Dec 2021 - Nov 2026 | | $2,802 | $2,790 | 0.38 (SPY 0.52) | -17% |
| 90/10 SPY/BTC quarterly, Jan 2015 - Nov 2026 | | $19,232 | $45,269 | 1.03 (SPY 0.76) | -34% (never: -71%) |

The 1987-2026 60/40 came closest to "better than stocks for the risk" (Sharpe +0.06, P 0.04: not below 0.01, and
context only).

**Other schedules (same run, no verdict).** For 60/40 and the permanent portfolio every schedule (monthly,
quarterly, yearly, 5-point band) gave $6,990-$9,220 and Sharpe 0.65-0.73: the less often, the better, by a little.
For the crypto mixes: 10% BTC $3,428 (monthly) to $3,531 (yearly); 10% SOL $3,389 (band checked daily) to **$5,036
(yearly: P 0.046 vs SPY, 0.007 vs never)**. That yearly SOL figure is the best number in this study, but it was not
the frozen choice and still misses the bar against SPY; it bought SOL near its Dec 2022 bottom and then let it run
through 2023's ten-fold rise before selling.

**Robustness (no verdict changes).** Blocks of 3 or 12 months: P vs SPY 0.13-0.48. Crypto costs of 0.6% a side
(a retail exchange) or zero: within $15 of the main result. BTC prices from Coin Metrics or Yahoo instead of
Binance: within $5, P values within 0.003.

## Against the owner's other options (Dec 2021 - Nov 2026, $2,000 in)

| Holding | $2,000 became | Yearly | Worst fall |
|---|---|---|---|
| SPY | $3,418 | +11.3% | -24% |
| 90/10 SPY/BTC, quarterly | $3,506 | +11.9% | -28% |
| 90/10 SPY/SOL, quarterly | $4,139 | +15.7% | -33% |
| BTC alone | $2,101 | +1.0% | -72% |
| SOL alone | $686 | -19.3% | -96% |
| SOL staked (~5% a year added, approximate) | $875 | -15.2% | -96% |
| T-bills | $2,414 | +3.8% | 0% |
| Gold (GLD) | $4,040 | +15.1% | -35% |
| The memecoin rule (from the brief) | about -5% a trade | | |

## What a beginner would actually do with $700-$2,000 (no country assumed)

- **Funds.** One broad S&P 500 or total-market index ETF (SPY, VOO, IVV or a cheaper-per-share twin) is the core.
  For 60/40 add a total-bond ETF (AGG or BND). For a crypto slice: either buy BTC/SOL on an exchange, or, where
  your broker offers them, a spot BTC ETF (in the US since Jan 2024, fees about 0.1-0.25% a year), which keeps both
  parts in one account and turns a rebalance into two ordinary trades.
- **How often.** Once a year, or once a quarter, on a fixed date (put it in the calendar), or only when the crypto
  slice leaves 5-15%. More often (monthly) did slightly worse everywhere. It takes 10 minutes a time.
- **Amounts.** SPY closed at $728 on Nov 27; most brokers now sell fractional shares, otherwise pick a fund with a
  lower share price. With 10% BTC on $2,000, the median quarterly trade was **$45** (smallest $2); on $700 that is
  about **$16**, and with 5% BTC about $8: near some exchanges' minimums ($1-$10). At those sizes once a year is
  enough. Transfers between a broker and an exchange take days and sometimes cost a fee; the test assumed none.
- **Costs.** Tiny: the quarterly BTC trades cost about **$2 over 5 years** (0.01% a year); even at 0.6% a side only
  $8 more.
- **Taxes (general terms).** Each rebalance sells part of the winner, which in many countries is a taxable sale, and
  swapping crypto for cash usually is too. Ways people avoid that: rebalance inside a tax-advantaged account, or
  rebalance with new money (buy only the part that is under target). Keep a record of every trade.

## Honesty

- **Variants.** 5 frozen tests. Scored in the same single run, with no verdict: every other schedule (4-5 per mix),
  blocks of 3 and 12 months, two crypto cost levels, two other BTC price sources, the all-weather mix, 60/40 with BND
  and with mutual funds since 1987, the lazy mixes on 2021-2026 and the BTC mixes on 2015-2026. The fit-year run
  (train.py) computed only Jan 2015 - Nov 2021. The scoring run (score.py) ran once; an earlier smoke run (200
  resamples) wrote to the scratch folder and was deleted unread.
- **What was seen when.** Before the plan: the "The answer" sections of rounds 5-8 (they quote BTC, SOL and SPY
  returns over overlapping years) and general knowledge of the 2022 crash and the 2023-2025 rallies, so a crypto
  sleeve bought low in 2022 could be expected. The variants came from the brief; the schedules from convention.
- **The bootstrap P for the bonus is misleading.** The plan's P (centred on the observed value) gave the crypto
  bonuses P 0.0001-0.0004. But reshuffled histories of the same months average a bonus of about zero; the observed
  one is reached 8-11% of the time (extra.py, added after scoring, descriptive). The same issue makes the plan's
  "vs never" P too generous: the permanent portfolio's 0.0095 is 14% that way. No verdict depends on it: nothing
  passed the "beat SPY" half, where both views agree (P 0.19-0.45). Lesson for later tests: for a path-dependent
  gap (rebalanced vs left alone), report the uncentred position too.
- **Data rule.** BTC sources disagreed by more than 1% at 6-9% of month-ends (USDT off $1 in 2018-2019, venue premia
  in the 2017 boom, end-of-day timing on fast days). Logged before any portfolio was computed; the source changed no
  number by more than $5.

## Limits

- Five years for the crypto tests is one boom and bust, and the coins are the survivors: picking SOL in 2020 is
  hindsight. A sleeve rebalanced into a coin that keeps falling buys more of it all the way down.
- Rebalancing was checked only at month-ends; broker-exchange transfers were assumed instant and free; taxes, spreads
  on small ETF orders and fund switching were not modelled; dividends were reinvested at no cost.
- Gold's +64% in 2025 helped the permanent portfolio; long bonds' -31% in 2022 hurt it and the all-weather mix.
- Prices end Nov 27, 2026 (Nov 30 had not closed when the data was downloaded).

## Sources

- Yahoo Finance chart API: `https://query1.finance.yahoo.com/v8/finance/chart/<ticker>?period1=0&period2=<now>&interval=1d&events=div,split`
- Binance public data: `https://data.binance.vision/data/spot/monthly/klines/<BTCUSDT|SOLUSDT>/1d/` (and `daily/`)
- Coin Metrics community API: `https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=PriceUSD&frequency=1d`
- Background (general knowledge, not re-read for this study): Harry Browne, *Fail-Safe Investing* (1999), the
  permanent portfolio and its 15/35 band; Booth and Fama (1992), "Diversification returns and asset contributions",
  Financial Analysts Journal 48(3); Willenbrock (2011), "Diversification return, portfolio rebalancing, and the
  commodity return puzzle", Financial Analysts Journal 67(4); Jaconetti, Kinniry and Zilbering (2010), "Best
  practices for portfolio rebalancing", Vanguard research.

## Files and rerun

All in `research/quant/round8/lazy/`: PLAN.md (the plan and amendments), RESULTS.md (this), TABLES.md (every table),
fetch.py, checks.py (checks.json), common.py (loaders, simulator, metrics), selftest.py, train.py (train_results.json,
frozen.json), score.py (results.json), report.py (TABLES.md), extra.py (extra.json).

```
P=/home/user/ClaudeBot/.venv/bin/python
S=<scratch>/r8lazy                  # the path in common.py RAW; each source in its own new folder
$P -I fetch.py $S                    # about 5 minutes, ~3 MB
$P -I checks.py && $P -I selftest.py
$P -I train.py                       # the fit years only; writes frozen.json
$P -I score.py && $P -I report.py    # about 20 seconds
$P -I extra.py
```
