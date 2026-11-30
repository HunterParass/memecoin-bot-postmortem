# The volatility risk premium for a small account: results (Nov 30, 2026)

## The answer

1. **No. Selling options did not beat simply holding, on return or on risk.** 0 of the 6 tests fixed in advance
   passed (the bar was P < 0.0083; the closest came to P = 0.12). The premium is real: the VIX ("fear index") was above the
   S&P 500's actual swings over the next month in 85% of months. But the rare crash months take it back, and the
   capped upside cost more than the premium paid.
2. **Doing it yourself on the S&P 500 (Jan 2016 - Nov 2026): about half of SPY's growth, for a bit less risk.**
   Selling a monthly put (PUT) turned $2,000 into **$4,579** (+7.9% a year); the covered call (BXM) **$4,190**.
   Holding SPY: **$8,741** (+14.6%). Just holding 66% SPY and 34% T-bills (same ups and downs as PUT): **$6,009**.
   PUT still fell **-29%** in the 2020 crash (SPY -34%), and -37% in 2008 (SPY -55%).
3. **Many small gains, rare big losses.** PUT rose in 80% of months, by +1.8% on average. Its worst month (Feb-Mar
   2020) was **-28%**: 15 good months gone at once. Waiting for "high fear" before selling (the VIX rule) sat in cash
   most of the time: +4.4% a year, no evidence it beats PUT or SPY (P 0.12-0.27).
4. **The funds a small account can buy did the same.** JEPI (since May 2020): $2,000 became **$3,837** (+10.5% a
   year) against **$5,235** in SPY. It fell less in 2022 (-14% vs -24%), but a 65% SPY / 35% T-bill mix with the same risk did
   better ($4,085). XYLD and QYLD (since 2013) kept less than half the growth: $5,464 and $5,160 against $11,361 (SPY) and
   $16,378 (QQQ). They pay out 8-12% a year, which most tax systems tax every year.
5. **Crypto: same story, bigger numbers.** Selling a monthly BTC call 10% above the price (real Deribit prices,
   2019 - Nov 2026) turned $2,000 into **$17,901** against **$34,564** for holding BTC (worst fall -59% vs -73%); a
   67% BTC / 33% cash mix made $19,930. The call buyers actually won on average (BTC's big rallies). And the smallest
   Deribit BTC option is 0.1 BTC (~$6,160): more than the whole account.

**What it means for the owner.** Option selling is not a free lunch: it is pay for insuring other people against
crashes, and you pay out in the crashes. In 2016-2026 the stock market's own growth paid far better, and the
"smoother ride" was no better than simply holding less stock and some cash. With $700-$2,000 you can't sell options
on the S&P 500 at all (one contract needs ~$73,000); the only route is an income ETF like JEPI, which gave less growth
and taxable payouts. Holding a plain index fund (or BTC, or staked SOL) stays the simple winner, as in every earlier
test. Nothing to build or paper-trade.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed before any price was downloaded (commit 7ac8756); the one data-driven change
  (CBOE's public PUT file starts in 2007, so the VIX rule was fitted on 2007-2015) is in its Amendments table. The
  only fitted number (the VIX rule's threshold X) was chosen on 2007-2015 data and committed in `frozen.json`
  (commit f3537b6) before any 2016+ return was computed. `score.py` was committed (b4b5a85) and then ran once on the
  scored years.
- **What was scored.** (1) CBOE's S&P 500 option-strategy indexes, as if done yourself: PUT (sell a one-month
  at-the-money put each month, cash in T-bills), BXM (hold the S&P 500 and sell a one-month at-the-money call each
  month) and 11 cousins, on the option cycles from Jan 15, 2016 to Nov 20, 2026, after a do-it-yourself cost of 3 bp
  of the contract's value per monthly option (1.5 bp per weekly one) plus SPY's fee where the stock is held.
  (2) Six covered-call ETFs from their first full month to Nov 27, 2026, the real funds with dividends reinvested.
  (3) The premium itself: the VIX against the S&P 500's realized volatility over the next month, and a rule that sells
  the put only when the VIX is well above the last month's realized volatility. (4) Monthly BTC and ETH options on
  Deribit, priced from real trades (2019-2026), coin-margined as Deribit does it. (5) What each route needs in money.
- **The bar (fixed in advance).** Six hypotheses, each must reach P < 0.0083 (0.05 / 6): beat a fixed mix of the
  benchmark and T-bills with the same volatility on yearly growth, AND beat the benchmark's Sharpe ratio (return per
  unit of risk), by a paired block bootstrap over months (6-month blocks, 10,000 resamples). The VIX rule also had
  to beat 10,000 random timings with the same months in and out. All other variants are shown but cannot pass.

## Results

Every table, with all 28 variants, is in TABLES.md. The six tests:

| # | Hypothesis | Strategy | Benchmark | Same-risk mix | P (return vs mix) | P (Sharpe) | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | PUT (DIY) vs SPY, 2016 - Nov 2026 | +7.9%/yr, Sharpe 0.51 | +14.6%, 0.72 | +10.7% (66% SPY) | 0.92 | 0.98 | safer for less |
| 2 | BXM (DIY) vs SPY | +7.1%, 0.43 | +14.6%, 0.72 | +11.0% (68% SPY) | 0.97 | 0.999 | safer for less |
| 3a | VIX rule (X = 8) vs SPY | +4.4%, 0.92 | +14.6%, 0.72 | +3.9% (12% SPY) | 0.22 | 0.27 | safer for less (P_rand 0.12) |
| 3b | VIX rule improves PUT? | Sharpe 0.92 vs PUT 0.51 | | | | 0.12 | no evidence (P_rand 0.12) |
| 4 | JEPI vs SPY, Jun 2020 - Nov 2026 | +10.5%, 0.75 | +16.0%, 0.85 | +11.6% (65% SPY) | 0.70 | 0.68 | safer for less |
| 5 | BTC 10% OTM monthly covered call vs BTC, Jan 2019 - Nov 2026 | +32.3%, 0.82 | +43.8%, 0.83 | +34.1% (67% BTC) | 0.62 | 0.61 | safer for less |

"Safer for less": lower volatility and a smaller worst fall than the benchmark, but less growth, and no better
than the plain benchmark-plus-cash mix with the same volatility.

**The S&P 500 strategies, 2016 - Nov 2026 (cycles Jan 15, 2016 to Nov 20, 2026; after DIY costs):**

| | Yearly growth | $2,000 became | Volatility | Sharpe | Worst fall | 2020 | 2022 | 2008 (full history) |
|---|---|---|---|---|---|---|---|---|
| Hold SPY | +14.6% | $8,741 | 18.3% | 0.72 | -34% | -34% | -24% | -55% |
| PUT (sell a monthly at-the-money put) | +7.9% | $4,579 | 12.0% | 0.51 | -29% | -29% | -16% | -37% |
| BXM (covered call, at the money) | +7.1% | $4,190 | 12.5% | 0.43 | -30% | -30% | -18% | -40% |
| BXMD (covered call, 30-delta) | +9.8% | $5,532 | 14.7% | 0.56 | -32% | -32% | -22% | -47% |
| WPUT (weekly put) | +3.1% | $2,779 | 12.1% | 0.13 | -27% | -25% | -20% | -29% |
| CNDR (iron condor) | -0.6% | $1,868 | 6.7% | -0.41 | -24% | -12% | -11% | -11% |
| CLL (collar: also buys a put) | +10.1% | $5,694 | 10.9% | 0.73 | -18% | -15% | -18% | - |
| 66% SPY / 34% T-bills (PUT's risk) | +10.7% | $6,009 | 12.0% | 0.72 | -20% (monthly) | | | |

T-bills paid +2.3% a year. The two best-looking rows, CLL and PPUT (S&P 500 plus a bought put), are mostly *buying*
insurance, the opposite of collecting the premium; they only matched SPY's Sharpe (0.73 and 0.71 vs 0.72; P 0.40 and
0.48).

**The monthly payoff shape** (2016 - Nov 2026): PUT rose in 80% of months (SPY 71%), by +1.8% on average (SPY
+3.5%); its average down month was -3.7%, its worst -28%; skew -4.6 (SPY -1.2): a long run of small gains and a rare
big loss. BXM: 81% up, worst -29%. JEPI: 65% up, worst -6%, much milder (it holds low-volatility stocks and sells
calls out of the money).

**The premium itself.** At each monthly expiration the VIX averaged 18.4 against 14.9 for the S&P 500's realized
volatility over the next month (2016-2026): +3.5 points, implied above realized in 85% of months (1990-2015: +3.9
points, 86%). The worst month: Feb 21, 2020, VIX about 17 against 88 realized. BTC's DVOL averaged 59 against 50
realized (2021-2026; above in 72% of months); ETH 74 against 67 (66%). So option buyers do overpay on average, in both
markets.

**The VIX rule** (sell the put only when the VIX is at least X points above the last 21 days' realized volatility):
X = 8 was chosen on 2007-2015 (Sharpe 0.89 against 0.36 for plain PUT there). In 2016 - Nov 2026 it sold the put in
only 18 of 130 months and made +4.4% a year (2.3% volatility, worst fall -5%): $2,000 became $3,204. Its Sharpe was
higher than plain PUT's (0.92 vs 0.51), but within luck (P 0.12), and random months in and out did as well often
enough (P 0.12). Of the 4 values not chosen, X = 6 beat random timing
(P 0.0045) but not PUT or SPY; X = 0 (the simplest version) made +6.8%, worse than plain PUT.

**Covered-call ETFs, from inception to Nov 27, 2026 (real funds, dividends reinvested):**

| Fund (vs) | Since | Yearly growth (benchmark) | $2,000 became (benchmark) | Worst fall (benchmark) | 2022 (benchmark) | Paid out a year |
|---|---|---|---|---|---|---|
| JEPI (SPY) | Jun 2020 | +10.5% (+16.0%) | $3,837 ($5,235) | -14% (-24%) | -14% (-24%) | 8.4% |
| XYLD (SPY) | Jul 2013 | +7.8% (+13.8%) | $5,464 ($11,361) | -33% (-34%) | -19% (-24%) | 7.7% |
| QYLD (QQQ) | Jan 2014 | +7.6% (+17.7%) | $5,160 ($16,378) | -25% (-35%) | -24% (-35%) | 10.6% |
| SPYI (SPY) | Sep 2022 | +13.4% (+17.0%) | $3,413 ($3,899) | -16% (-19%) | - | 11.8% |
| JEPQ (QQQ) | Jun 2022 | +14.2% (+18.8%) | $3,634 ($4,340) | -20% (-23%) | - | 10.7% |
| RYLD (IWM) | May 2019 | +4.9% (+8.8%) | $2,870 ($3,798) | -42% (-41%) | -19% (-27%) | 11.8% |

None beat the same-risk fund/T-bill mix (P 0.59-0.99). XYLD fell as far as SPY in the 2020 crash (-33% vs -34%).
SPY paid out 1.7% a year, QQQ 0.7%.

**Crypto on Deribit (monthly options from real trades, 94 months, Jan 2019 - Nov 2026):**

| Strategy | Yearly growth | $2,000 became | Volatility | Worst fall (monthly) | Premium a month |
|---|---|---|---|---|---|
| Hold BTC | +43.8% | $34,564 | 63% | -73% | - |
| BTC covered call, 10% out of the money (frozen pick) | +32.3% | $17,901 | 43% | -59% | 3.3% |
| BTC covered call, at the money | +23.6% | $10,553 | 32% | -49% | 7.0% |
| BTC cash-secured put, at the money (dollars in T-bills) | +16.5% | $6,610 | 27% | -43% | 6.2% |
| Hold ETH (from Mar 2019) | +39.1% | $25,094 | 90% | -74% | - |
| ETH covered call, 10% out of the money | +23.6% | $10,146 | 57% | -67% | 4.8% |

The 10% OTM BTC call sold for 3.3% of BTC a month on average and paid back 3.8% on average (it was in the money in
32% of months, up to 30% of BTC in one month): the buyers won. Put sellers did keep money (6.2% in, 4.7% out a month),
but holding dollars instead of BTC cost far more. By calendar year the covered call lost less only in falling years
(2022 -34% vs -38%; 2025 -4% vs -21%) and fell behind in every big rally (2020 +127% vs +246%).

## Against holding, staking and the memecoin rule

| Option | What it did here | $2,000 became |
|---|---|---|
| Hold SPY, Jan 2016 - Nov 2026 | +14.6% a year | $8,741 |
| Sell S&P 500 puts yourself (PUT) | +7.9% a year | $4,579 |
| JEPI, Jun 2020 - Nov 2026 (SPY: $5,235) | +10.5% a year | $3,837 |
| Hold BTC, Jan 2019 - Nov 2026 | +43.8% a year | $34,564 |
| BTC covered call | +32.3% a year | $17,901 |
| Stake SOL (earlier rounds) | ~5-7% a year in SOL; SOL itself about +4% a year in Dec 2023 - Nov 2026 | - |
| The memecoin rule (earlier rounds) | about -5% a trade | - |

Almost every option-selling route here made money in the long run, unlike the memecoin rule (the iron condor lost
0.6% a year), but each made less than simply holding what it was written on. Against staking SOL (~5% a year, paid in SOL): covered-call funds paid 8-12% a
year in cash but gave back part of it in lost growth; the S&P 500 put-selling index made +5.6% a year above T-bills.

## What it would take in practice with $700-$2,000 (no country assumed)

| Route | Money for one unit (Nov 27, 2026) | Works with $2,000? |
|---|---|---|
| Sell an SPX option | $729,749 (100 x the index) | no |
| Sell an XSP (mini-SPX) option | $72,975 | no |
| Covered call or cash-secured put on SPY / QQQ / IWM | $72,832 / $65,099 / $27,379 (100 shares, or the strike in cash) | no |
| Deribit BTC option | 0.1 BTC = $6,160 | no |
| Deribit ETH option | 1 ETH = $1,730 | barely: one contract is the whole account |
| JEPI / SPYI / XYLD / QYLD share | $57 / $50 / $39 / $17 (fractional shares at some brokers) | yes |

- **A cash-secured put** needs the full strike in cash (strike x 100). Selling one with less cash needs a margin
  account and the broker's highest options level, which beginners usually don't get and shouldn't want (a 2020-style
  month can lose more than the account).
- **Covered calls on a cheap stock or ETF** (under ~$20 a share) are possible, but then it's a bet on one cheap stock,
  options on such stocks have wide spreads, and it's not the index premium measured here.
- **Crypto options:** Deribit and similar venues are not open to residents of every country, and any exchange holds
  your coins (exchange risk). Option "vaults" in DeFi add contract risk.
- **So the realistic route is an ETF.** One purchase; the fund's fee (0.35-0.68% a year) is already in the numbers
  above.

**How much of the premium a beginner keeps.** Costs are small: done yourself, PUT made +6.0% a year above T-bills
before costs and +5.6% after them (the costs assumed are generous: selling at the bid instead of the index's
30-minute average price cost only 0.06% a year in CBOE's own PWT index). The funds kept the index's return too
(XYLD +6.8% a year since 2018 against +6.6% for BXM before costs). **Taxes are the bigger leak.** These funds pay out
8-12% a year, and most tax systems tax payouts every year, while an index fund's growth is usually taxed only when
sold. As an illustration only, with a hypothetical 25% tax on payouts each year: JEPI's +10.5% a year becomes +8.2%,
SPY's +16.0% becomes +15.6%; QYLD's +7.6% becomes +4.8%, QQQ's +17.7% becomes +17.5%. Each sold option is usually a
taxable event too.

## Honesty: what was tried and seen, and when

- **28 variants were scored** (13 CBOE indexes, 6 ETFs, 5 values of X, 4 crypto), but only the 5 picks fixed in the
  plan (6 hypotheses) could pass. With all 28 counted the bar would be 0.0018; nothing comes near either way.
- **Seen before the plan:** the "The answer" sections of rounds 5-7, the CBOE methodology documents, and general
  knowledge that buy-write and put-write indexes lagged the S&P 500 in the long rise after 2009 (stated in PLAN.md).
- **Seen before freezing:** the fit period (to Jan 15, 2016) of every CBOE index and the VIX rule. In that period the
  strategies looked better relative to holding: PUT's Sharpe 0.36 against SPY's 0.34 (2007-2015, with 2008 in it);
  BXMD and BXY beat SPY's Sharpe in 1993-2015 (0.50 and 0.49 against 0.43). 2016-2026 was a strong rising market, the
  worst kind for option sellers.
- **Amendments** (PLAN.md): the PUT file starts in 2007, so X was fitted on 2007-2015 (decided before any return);
  the Deribit check's gaps are a timing effect (no change); `extra.py` (descriptive numbers) was added after the
  scored run. `score.py` was committed before it ran and ran once, without errors.
- **Not counted but worth saying:** X = 6 beat random timing at the bar (P 0.0045), one of 4 values not chosen, and it
  did not beat PUT or SPY.

## Limits

- The CBOE indexes are hypothetical (options deemed sold at a 30-minute average price, no costs); I added a DIY cost.
  Their public files start later than their documented histories (PUT 2007, BXM 2002), so 1987 and 2000-02 are
  missing for those two.
- 2016-2026 was one regime: a long rise with sharp, short crashes (2018, 2020) and one bear year (2022). A flat or
  falling decade would favour option selling more (as 2007-2015 did a little).
- ETF histories are short (JEPI 6.5 years, no 2020 crash; SPYI and JEPQ 4 years) and the funds change methods
  (XYLD tracked a different index before Dec 2017).
- Crypto: monthly points only (no daily drawdowns); option prices are the median trade over 08:00-12:00 UTC on the sale
  day (not the bid), compared with a settlement price averaged before 08:00; fractional contracts are allowed (Deribit's
  minimum is 0.1 BTC); 94 months dominated by BTC's rise from $3,564 to $61,600.
- Taxes are only illustrated (no country assumed), and the T-bill rate is the 13-week bill (a beginner's cash may earn
  less).

## Sources (all public, no key; read Nov 30, 2026)

- CBOE index daily values: `https://cdn.cboe.com/api/global/us_indices/daily_prices/<SYMBOL>_History.csv` for PUT,
  PWT, PUTY, WPUT, BXM, BXY, BXMD, BXMW, CLL, PPUT, CNDR, BXN, BXR, VIX, SPX.
- CBOE methodologies (definitions, launch dates, how the option price is set):
  https://cdn.cboe.com/resources/indices/governance/Cboe_SP_500_PutWrite_Indices_Methodology.pdf and
  `https://cdn.cboe.com/api/global/us_indices/governance/<SYMBOL>_Methodology.pdf` (BXM, BXMW, CLL, PPUT, CNDR,
  WPUT). Launch dates: BXM Mar 22, 2002; PUT Jun 20, 2007; CLL Sep 4, 2008; BXY Sep 18, 2009; BXMD, BXMW, PPUT, CNDR
  and WPUT Aug 3, 2015 (their current versions).
- Fund indexes: XYLD tracks BXM per Cboe's list of index-linked products
  (https://cboe.com/indices/index-linked-investable-products/); before Dec 15, 2017 it tracked a different
  covered-call index (per its TradingView profile, https://www.tradingview.com/symbols/XYLD/).
- Fund and index prices with dividends: Yahoo Finance chart API,
  `https://query2.finance.yahoo.com/v8/finance/chart/<TICKER>?period1=0&period2=<now>&interval=1d&events=div,split`
  (SPY, QQQ, IWM, JEPI, XYLD, QYLD, RYLD, JEPQ, SPYI, ^GSPC, ^VIX, ^IRX).
- T-bills: Yahoo ^IRX (13-week bill), checked against Ken French's monthly risk-free rate
  (https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip) and the US
  Treasury's daily bill rates (https://home.treasury.gov/resource-center/data-chart-center/interest-rates). FRED
  refused this network.
- Deribit (no account): option trades `https://history.deribit.com/api/v2/public/get_last_trades_by_instrument_and_time`,
  the instrument list `.../get_instruments?expired=true`, settlement prices
  `https://www.deribit.com/api/v2/public/get_delivery_prices`, DVOL `.../get_volatility_index_data`. Fees as stated
  by Deribit's support pages and third-party summaries (0.03% of the underlying, capped at 12.5% of the option's
  price; delivery 0.015%, capped the same way): https://support.deribit.com/hc/en-us/articles/25944746248989
- Background: Carr and Wu, "Variance Risk Premiums", Review of Financial Studies 22(3), 2009; Israelov and Nielsen,
  "Covered Calls Uncovered", Financial Analysts Journal 71(6), 2015; Whaley, "Return and Risk of CBOE Buy Write
  Monthly Index", Journal of Derivatives 10(2), 2002.

## Files and how to rerun

All in `research/quant/round8/vrp/`. Raw downloads went to a scratch folder and were deleted.

| File | What |
|---|---|
| PLAN.md | the plan, fixed before any data, with its Amendments |
| fetch.sh, fetch_deribit.py | the downloads (CBOE, Yahoo, French, Treasury; Deribit) |
| checks.py, checks.json | data checks before any return (coverage, gaps, source agreement) |
| common.py | loading, option-cycle grids, costs, metrics, the bootstrap and the random-timing test |
| selftest.py | checks of that machinery on made-up data |
| train.py, train_results.json, frozen.json | the fit period (to Jan 15, 2016) and the frozen VIX threshold |
| score.py, results.json | the scored periods, every variant, the tests and verdicts |
| report.py, TABLES.md | every table |
| extra.py, extra.json | descriptive numbers added after the scored run (fund vs index, payouts, tax illustration, crypto premium vs payout) |

```
R=/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8vrp   # or set R8VRP_RAW
bash fetch.sh $R                                        # ~5 min
PY=/home/user/ClaudeBot/.venv/bin/python
$PY -I fetch_deribit.py $R instruments delivery dvol    # ~3 min
$PY -I fetch_deribit.py $R trades                       # ~40 min, ~1,100 requests at ~1 a second
$PY -I checks.py && $PY -I selftest.py && $PY -I train.py && $PY -I score.py && $PY -I report.py && $PY -I extra.py
```
