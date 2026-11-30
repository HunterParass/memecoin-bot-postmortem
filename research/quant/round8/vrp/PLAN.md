# The volatility risk premium for a small account: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Can a small account ($700-$2,000) collect the volatility risk premium (option sellers are, on
average, paid more than the options turn out to be worth) in a way that beats simply holding SPY (or BTC), on
return and on risk, after costs, in the years since the strategy indexes were published?

Written before any price history was downloaded. Probing which sources answer showed only metadata: the CBOE index
files exist and were last modified Nov 27-28, 2026; Yahoo's first trade dates (XYLD 2013-06-24, QYLD 2013-12-12,
JEPI 2020-05-21; PUTW is delisted, no data); FRED refuses this network (as in round 6); Deribit's public API and its
history server answer without a key (field names only were read; the delivery-price list has 2,685 records; DVOL
starts 2021-03-24; the BTC option instrument list has expiries from 2016-07 to 2026-12). The CBOE methodology
documents were read for the definitions below. No price, index level or return of any kind had been read. Anything
changed later goes in the Amendments table at the end, with the time and whether it was decided before any of its
data was read.

Long only in the sense a beginner can do it: no leverage, every short option fully covered (by the stock index or
by cash). Nothing is built or traded.

## 1. The families and their variants

| # | Family | What is measured | Benchmark |
|---|---|---|---|
| 1 | CBOE S&P 500 option-strategy indexes, done yourself (DIY costs, section 4) | PUT (sell a one-month at-the-money SPX put each month, cash in 1- and 3-month T-bills; launched Jun 20, 2007, history from Jun 1988) and BXM (hold the S&P 500, sell a one-month at-the-money call each month; launched Mar 22, 2002, history from Jun 1986). Shown too: PWT (PUT sold at the time-weighted *bid*, 2007-), PUTY (2% out-of-the-money PutWrite), WPUT (one-week PutWrite, 2006-), BXY (2% OTM BuyWrite), BXMD (30-delta BuyWrite), BXMW (four staggered weekly-rolled BuyWrites, 2012-), CLL (S&P 500 + quarterly 5% OTM put + monthly 10% OTM call), PPUT (S&P 500 + monthly 5% OTM put), CNDR (monthly iron condor, 20/5 delta), BXN (Nasdaq-100 BuyWrite), BXR (Russell 2000 BuyWrite) | SPY total return (BXN: QQQ; BXR: IWM) |
| 2 | Covered-call ETFs a beginner can buy, the actual fund's history with dividends | JEPI (JPMorgan Equity Premium Income; among the largest such funds). Shown too: XYLD (tracks BXM), QYLD (tracks BXN), RYLD (tracks BXR), JEPQ, SPYI | SPY (JEPI, XYLD, SPYI), QQQ (QYLD, JEPQ), IWM (RYLD), each with dividends |
| 3 | The variance risk premium itself | (a) Described: the VIX against the S&P 500's realized volatility over the next 21 trading days, at each monthly roll. (b) A rule: at each PUT roll, sell the put only if the VIX is above the past 21 days' realized volatility by at least X vol points, else hold T-bills for the month; X in {0, 2, 4, 6, 8} | SPY; plain PUT (DIY); the same rule with random timing |
| 4 | Crypto covered calls / put selling from Deribit's public history | Monthly BTC covered call, 10% out of the money (section 5). Shown too: BTC at-the-money covered call, ETH 10% OTM covered call, BTC at-the-money cash-secured put (dollar collateral). Described: DVOL (Deribit's 30-day implied volatility index) against BTC's realized volatility over the next 30 days | Holding BTC (ETH) |
| 5 | The minimum account each needs | Contract sizes and cash needed (SPX, XSP, SPY, QQQ, IWM options; Deribit BTC/ETH minimum sizes), what margin rules require for a cash-secured put, the ETF route | - (a table, no test) |

**Frozen picks (5) and the hypotheses tested against the bar (k = 6):**
1. **PUT (DIY)** vs SPY. 2. **BXM (DIY)** vs SPY. 3. **The VIX-gap rule on PUT** with the X chosen on 1990-2015:
(3a) vs SPY, and (3b) vs plain PUT. 4. **JEPI** vs SPY. 5. **BTC 10% OTM monthly covered call** vs holding BTC.
Everything else (every other index, ETF, X and crypto variant: 23 more) is reported with the same numbers and P
values, but gets no verdict: it can't "pass". Variants computed on the scored period, all told: 13 CBOE indexes,
6 ETFs, 5 values of X, 4 crypto = **28**.

## 2. Data (public, keyless, about one request a second, generic User-Agent "research-script/1.0")

| What | Source | Expected span |
|---|---|---|
| CBOE index daily closes (PUT, PWT, PUTY, WPUT, BXM, BXY, BXMD, BXMW, CLL, PPUT, CNDR, BXN, BXR), VIX, SPX | `cdn.cboe.com/api/global/us_indices/daily_prices/<SYM>_History.csv` | from each base date to 2026-11-27 |
| SPY, QQQ, IWM, JEPI, XYLD, QYLD, RYLD, JEPQ, SPYI daily close (split-adjusted) and cash dividends; ^GSPC and ^VIX (checks); ^IRX (13-week T-bill yield, the cash rate) | Yahoo chart API `query2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` | from inception to 2026-11-27 |
| T-bill check | Ken French monthly RF (`F-F_Research_Data_Factors_CSV.zip`); US Treasury daily bill rates 2025-2026 | |
| BTC, ETH option trades (price in coin, IV, index price) on the sale days | `history.deribit.com/api/v2/public/get_last_trades_by_instrument_and_time` (instrument list from `.../get_instruments?expired=true`) | 2019 on |
| BTC, ETH daily delivery (settlement) prices; DVOL | `www.deribit.com/api/v2/public/get_delivery_prices`, `.../get_volatility_index_data` | delivery: ~2019 on; DVOL: 2021-03-24 on |

Raw files go to the scratch folder (`.../scratchpad/r8vrp/<source>/`, one new empty folder per source), never the
repo; deleted at the end.

**Checks before any return (written to `checks.json`):** row counts, date gaps and missing values per file; CBOE SPX
against Yahoo ^GSPC and CBOE VIX against Yahoo ^VIX on every common day (agreement within 0.05% expected); Yahoo's
own adjusted close against my close-plus-dividends total return (agreement within 0.1% a year expected); ^IRX
against French RF (monthly average levels) and the Treasury's 13-week rate (2025-26); Deribit delivery prices against
the index price stamped on option trades within 10 minutes of 08:00 UTC on the same days. **Data rule fixed now:** if
two sources disagree by more than 0.5% on more than 1% of common days, I stop, find out why, and log the fix as an
amendment before going on.

**Total return.** Funds: daily return = (close + dividend paid that day) / previous close - 1 (ex-date). CBOE
indexes are already total-return (BuyWrites reinvest dividends; PutWrites earn T-bills). Cash: ^IRX / 100 / 252 a
trading day (the PUT index's own collateral is 1- and 3-month bills: the same thing in substance).

## 3. Time split and the monthly grid

- **CBOE indexes and the VIX rule.** The month is the option cycle: from one SPX monthly expiration (the third
  Friday, or the trading day before it when that Friday is a holiday: the roll date) to the next, close to close.
  SPY's total return and the T-bill return are measured on the same dates. **Fit ("before") period: from each
  index's first full cycle to the last cycle starting in 2015** (every index here was launched by Aug 3, 2015). The
  VIX rule's X is chosen here only, on cycles from 1990 (the VIX starts Jan 2, 1990) to 2015, then frozen in
  `frozen.json` and committed before any scored cycle is computed. **Scored period, computed once: cycles starting
  on or after 2016-01-01 and ending by 2026-11-27** (Jan 15, 2016 to Nov 20, 2026: 130 cycles).
- **ETFs: from inception, once.** Calendar months, from the first full month after the first trade to 2026-11-27
  (the last, partial month ends Nov 27). JEPI: Jun 2020 - Nov 2026.
- **Crypto: once, on all usable history** (nothing is fitted): the cycle is Deribit's monthly expiry (the last
  Friday of the month, 08:00 UTC) to the next; from the first monthly expiry on or after 2019-01-01 that has a
  delivery price to the Nov 27, 2026 expiry.

## 4. Costs (fixed now)

**CBOE indexes, done yourself.** The indexes sell each option at the volume-weighted average of trades between
11:30 and 12:00 ET (PWT: at the time-weighted bid). A small account selling one XSP or SPY contract pays a
commission (about $0.65 + fees, ~0.1-0.2 bp of a ~$68,000 contract) and, with a limit order, gives up part of a
quoted spread that for a near-the-money monthly S&P 500 option is about 0.3-1% of the option's price (~1-2 bp of
the contract's value). Fixed, generously: **3 bp of the index value per monthly option leg traded, 1.5 bp per
weekly leg**, charged as a steady daily drag (legs a year x cost / 252) on every day the strategy is held:

| Index | Legs a year | Option cost a year | Plus fund fee (holding the index as an ETF) | Total a year |
|---|---|---|---|---|
| PUT, PUTY | 12 monthly | 0.36% | none (T-bills held directly) | 0.36% |
| PWT | already sold at the bid | 0 | none | 0 |
| WPUT | 52 weekly | 0.78% | none | 0.78% |
| BXM, BXY, BXMD | 12 monthly | 0.36% | SPY 0.0945% | 0.45% |
| BXMW | 52 weekly-rolled monthly calls of a quarter size each = 13 full legs | 0.39% | SPY 0.0945% | 0.48% |
| CLL | 12 monthly calls + 4 quarterly puts | 0.48% | SPY 0.0945% | 0.57% |
| PPUT | 12 monthly puts | 0.36% | SPY 0.0945% | 0.45% |
| CNDR | 4 legs x 12 | 1.44% | none | 1.44% |
| BXN / BXR | 12 monthly | 0.36% | QQQ 0.20% / IWM 0.19% | 0.56% / 0.55% |

Sensitivities (shown, not tested): 0 and 2x these costs; PWT (the bid) against PUT as the market's own measure of
selling at the bid. **ETFs:** none added (the expense ratio is already in the price; one purchase). **Crypto
(Deribit):** the option is sold at the median trade price of that instrument on the sale day minus **0.0005 BTC (ETH)
a contract** (about half a typical quoted spread), less the taker fee **0.03% of the underlying, capped at 12.5% of
the option's price**, and at expiry, if in the money, the delivery fee **0.015% capped at 12.5% of the option's
value**. Holding BTC itself costs nothing here. **Taxes:** not modelled (no country assumed); described in RESULTS.

## 5. The crypto covered call, exactly

- **Sale day:** each Deribit monthly expiry (last Friday of the month). **Option:** the call (put, for the
  cash-secured put) expiring on the next monthly expiry. **Price at sale (S0):** that day's delivery price (Deribit's
  08:00 UTC settlement). **Strike:** the listed strike nearest 1.10 x S0 (ATM variants: nearest S0; ties go to the
  higher strike for calls, the lower for puts) among that expiry's instruments with a trade in the window; if
  none is within 5% of the target, the month is not written (BTC is simply held) and counted.
- **Price:** the median trade price of that instrument from 08:00 to 12:00 UTC on the sale day; if fewer than 3
  trades, from 08:00 that day to 08:00 the next; else the next-nearest strike within 5%.
- **Payoff (coin-margined, as on Deribit):** holding n coins, sell n calls; at expiry (settlement S1) the holding
  becomes n x (1 + premium net of costs - max(S1 - K, 0) / S1 - delivery fee). The dollar value is coins x price.
  Holding BTC: S1 / S0 on the same dates. **Cash-secured put (dollars):** hold K dollars in T-bills, receive the
  premium (coin price x S0) less costs, pay max(K - S1, 0) at expiry.
- Fractional contracts are allowed in the simulation (Deribit's minimum is 0.1 BTC / 1 ETH; section 5's table).

## 6. Benchmarks and nulls

- **Holding:** SPY (QQQ, IWM; BTC, ETH) with dividends, no costs.
- **The same-risk mix:** a fixed weight w in SPY (BTC) and 1 - w in T-bills, rebalanced every month (cycle), with w
  set so that the mix's monthly volatility equals the strategy's over the same months. So "lower risk" is not just
  "less stock". (Note: at equal volatility, beating this mix on mean return is nearly the same as beating SPY's
  Sharpe ratio; the brief asks for both and both are required.)
- **Random timing (the VIX rule only):** 10,000 shuffles of the rule's own in/out spells over the scored cycles (the
  in-spells in a random order and the out-spells in a random order, alternating as in the rule, same starting
  state: time in PUT and the number of switches kept exactly).

## 7. The bar (fixed now)

k = 6 hypotheses, level **P < 0.05 / 6 = 0.0083**, each one-sided. Statistics on the monthly (cycle) net returns of
the scored period:

- **Return:** the strategy's yearly growth (CAGR) minus the same-risk mix's.
- **Sharpe:** the strategy's Sharpe ratio (monthly returns over T-bills, mean / standard deviation x sqrt(12))
  minus the benchmark's.

**P_boot:** a paired circular block bootstrap over months (blocks of 6 months, 10,000 resamples; w held fixed),
centred on the observed difference d: P = (1 + #{d* - d >= d}) / 10,001. **P_rand** (VIX rule): the share of the
10,000 random timings with a Sharpe at least the rule's, (1 + #) / 10,001.

| Hypothesis | Passes when |
|---|---|
| 1 PUT, 2 BXM, 4 JEPI (vs SPY) | Return beats the same-risk SPY/T-bill mix AND Sharpe beats SPY's, both P_boot < 0.0083 |
| 3a VIX rule vs SPY | as above, AND P_rand < 0.0083 |
| 3b VIX rule vs PUT ("does the rule improve PUT?") | Sharpe beats plain PUT's (P_boot < 0.0083) AND P_rand < 0.0083 |
| 5 BTC covered call | Return beats the same-risk BTC/T-bill mix AND Sharpe beats BTC's, both P_boot < 0.0083 |

Verdicts: **"better"** (passes), **"safer for less"** (lower volatility and worst drawdown than the benchmark but
fails the bar: the trade-off is stated in dollars), **"no evidence"**. If the frozen X for the rule means it is
never in PUT in the scored period, 3a and 3b fail.

**The VIX rule's X (fit period only, 1990-2015 cycles):** the X with the highest Sharpe net of costs; if X = 0 (the
simplest version) is within 0.02 of the best, X = 0 is kept. Recorded in `frozen.json` with every X's fit numbers.

## 8. What gets reported (RESULTS.md and TABLES.md)

For every variant, on the fit ("before") and scored periods: CAGR, end value of $2,000, volatility, Sharpe, worst
drawdown (daily values; % and dollars on $2,000), the drawdowns in **2008** (Oct 1, 2007 - Jun 30, 2009), **2020**
(Feb 1 - Jun 30) and **2022** (calendar year) where covered, and **the monthly payoff shape**: share of months up,
average up and down month, best and worst month, skewness, and how many average up months the worst month erases.
Sensitivities: costs 0 and 2x, PWT vs PUT, 3-month blocks. The VRP itself: VIX minus next-month realized volatility
(mean, median, share of months positive) before and after 2016; DVOL minus BTC's next-30-day realized volatility.
For ETFs, the yearly distribution yield (what most countries tax every year). How much of the premium a beginner
keeps after costs (and a plain statement on taxes). The comparison with holding SPY/BTC/SOL, staking SOL (~5% a
year) and the memecoin rule (about -5% a trade). A minimum-account table. If something passes, a forward paper test
is sketched (proposed only).

## 9. Order of work and commits

1. This plan (commit). 2. `fetch.sh` downloads; `checks.py` writes `checks.json` (prices only; commit).
3. `selftest.py`: costs, roll dates, the mix weight, the spell shuffle and the bootstrap on synthetic data.
4. `train.py` computes the fit period only (it cuts every series at 2015 before computing anything) and writes
`train_results.json` and `frozen.json` (commit before scoring). 5. `score.py` runs once on the scored periods (CBOE
2016-, ETFs from inception, crypto) and writes `results.json`; `report.py` makes `TABLES.md` (commit with RESULTS.md).

Known before starting, from general knowledge (not from this data): the big falls (1987, 2000-02, 2008, 2020, 2022;
crypto 2018 and 2022); that buy-write and put-write indexes lagged the S&P 500 in the long rise after 2009 and that
covered-call funds tend to lag in strong rising years and to fall less in falling ones (JEPI in 2022); that
academic work (e.g. Carr and Wu 2009; Israelov and Nielsen 2015) finds implied volatility above realized on
average. The "The answer" sections of rounds 5-7 were read (none of them about options).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 17:58 | CBOE's public files hold less history than the methodology's base dates: PUT has daily values only from 2007-01-03 (plus 7 scattered rows in 1991-2004, dropped), BXM from 2002-03-22, CLL from 2008-08, BXN from 2009-09, BXR from 2001 (the others from their base dates). So the fit ("before") periods start there, and **the VIX rule's X is chosen on PUT's cycles from 2007 to 2015** (not 1990-2015). The same fit on PUTY (2% OTM PutWrite, daily from 1986) for 1990-2015 is shown alongside as context only; if the two disagree, PUT's choice stands. | Yes: only row counts per year and the files' first lines (two PUT levels from 1991) had been seen; no return computed. |
| Nov 30, 18:22 | The Deribit check (delivery price vs the index price on trades in the first 10 minutes after 08:00) differs by more than 0.5% on 7.5% (BTC) and 12% (ETH) of days, which trips the data rule. Found why: the two are different moments (the delivery price is the 30-minute average *before* 08:00), and the gap grows with time after 08:00 (BTC median 0.10% in the first 2 minutes, 0.15% at 2-10 minutes, 0.19% at 10-60 minutes; ETH similar). A timing effect, not a data error: no change; noted as a limit (the option is priced on trades up to 4 hours after the settlement it is compared with). | Yes: prices only; no crypto return computed. |
| Nov 30, 18:35 | After the single scored run (18:20), `extra.py` adds descriptive numbers only, no test or verdict: XYLD against BXM from 2018 (XYLD tracked a different covered-call index before Dec 15, 2017), the plain funds' distribution yields, a tax illustration at a hypothetical 25% on distributions, and the crypto premium against what the sold options paid back. | No: added after the results were seen; descriptive only. |
