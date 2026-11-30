# The kimchi premium: results (Nov 30, 2026)

## The answer

1. **The gap is real, big at times, and slow to close.** Since 2018, BTC on Upbit (Korea, in won) cost on average
   **1.7% more** than on Binance, and more on 75% of days. Peaks: **+55% on Jan 8, 2018** (one hour hit +67%),
   **+20% on Apr 18, 2021**, +11% on Mar 19, 2024. A gap takes about **18 days to shrink by half**. In 2026 it
   almost vanished (+0.2% on average; back to about +1-1.5% in Oct-Nov).
2. **It is a price of the won, not of the coins.** BTC, ETH, XRP and SOL carry the same premium (correlation
   0.98-1.00), and so does USDT, a dollar token (+1.7% in 2025, like BTC). The gap is the cost of getting money out
   of Korea.
3. **Only someone inside Korea's banking system could collect it.** For them, a $2,000 round trip (buy XRP on
   Binance, send it to Upbit, sell for won, wire dollars back) costs about **2.5%**. The premium beat that on
   **22% of days in Dec 2022 - Nov 2026** (2% in 2026), and averaged **+1.8% a trip** after costs. That is about
   **$1,100 a year on $2,000** at one trip every 3 days, before tax and legal limits. Outsiders can't open the
   Korean account, and Korea caps and checks money sent abroad. That is why the gap survives.
4. **As a signal for someone outside Korea, it is useless.** The rule chosen on 2018-2022 ("sell BTC on Binance
   while Korea's premium is above 3%") turned **$2,000 into $6,299 against $7,046 for just holding** (Dec 2022 -
   Nov 2026). Same risk-adjusted return, a smaller worst fall (-46% vs -53%), about 8 round trips a year. Random
   timing did as well (P 0.34). On SOL it lost badly: **$5,842 against $10,145** for holding.
5. **No forecast either.** In 2022-2026 the premium said nothing about BTC's next week (correlation +0.02). Holding
   the alt Korea was hottest on looked good (+44% a year vs +36% for all three), but random picks did as well
   (P 0.15). The alts' premia differ from BTC's by less than 0.01 points on average. **Nothing passed the bar**
   (0 of 3 tests; the bar was P < 0.01).

**What it means for the owner.** The kimchi premium is not a missed trick. Everyone sees it. It exists because
won can't flow freely out of Korea, and only people with Korean bank accounts, inside legal limits, can close it.
From outside Korea there is nothing to collect. Using it as a buy/sell signal on Binance did no better than coin
flips with the same timing. Staked SOL (~$12,300 from $2,000) beat every rule tested, and holding BTC ($7,046)
beat both premium rules; the one pick that beat it (the hottest alt, $8,613) did no better than random picks.
All of these beat the memecoin rule (about -5% a trade).

**Next action for you: none.**

## 1. How it was done

- **Plan first.** PLAN.md (commit 2f7b8cd, 19:22 UTC) fixed the question, data, definitions, costs, 5 variants
  (k = 5), the time split and the bar before any data was downloaded. Data checks (74729a9, 20:03), the fit-period
  choices frozen (d1eabd4, 20:04:30), then **one** scored run (20:04:41-54). No choice changed after any scored
  number was seen. Six amendment rows, all in PLAN.md (the FX source, coverage, reporting details, data gaps,
  display fixes after scoring, one descriptive extra after scoring).
- **The premium.** Each UTC hour: `Upbit KRW close / (Binance USDT close x USDT-to-USD x USD/KRW) - 1`, at the same
  instant. USDT-to-USD = the day's median of Coinbase BTC-USD / Binance BTCUSDT (it matches Coinbase's own USDT-USD
  to a median 0.01%). USD/KRW = the ECB's daily fixing at 13:15 UTC (why: section 6). The daily premium is the mean of
  the day's hours.
- **Rules (variant 2).** Eight candidates on BTC: sell to USDT while the premium is above 3%, 5% or 10%, or more
  than 2 or 4 points above its 90-day median; or buy only for the 7 days after a discount (premium below 0% or
  -1%, or 2 points below its median). The signal is the day's premium (known at 00:00 UTC). The trade is at 01:00
  UTC on Binance, 0.1% a side. The best fit Sharpe on 2018-01-01 to 2022-11-30 was frozen: **sell above 3%**.
- **SOL (variant 3):** the same rule on SOL with SOL's own premium (Upbit has SOL only since Oct 15, 2021, too
  short to fit on). **Alts (variant 4):** each Thursday, hold the one of ETH, XRP, SOL with the highest (or lowest)
  premium over BTC's in the past 7 days. The direction was chosen on the fit weeks: **highest**. Benchmark: all
  three, equally weighted.
- **Scored once** on 208 whole weeks, Dec 1, 2022 - Nov 26, 2026. **The bar:** beat the benchmark on yearly growth
  AND Sharpe (paired block bootstrap over weeks, 4-week blocks, P < 0.05/5 = 0.01 each), AND beat random timing
  on both (the rule's own in/out spells shuffled 10,000 times, or 10,000 random alt picks).

## 2. The premium over time (BTC; full tables in TABLES.md)

| Year | Mean | Median | Highest day | Lowest day | Days above 0 | Half-life |
|---|---|---|---|---|---|---|
| 2018 | +4.1% | +2.0% | +55.4% (Jan 8) | -5.0% (Feb 3) | 89% | 19 days |
| 2019 | +0.2% | -0.0% | +7.6% (Jun 28) | -3.0% (Aug 5) | 50% | 6 days |
| 2020 | -0.5% | -0.5% | +7.7% (Mar 13) | -4.4% (Jan 30) | 31% | 6 days |
| 2021 | +3.8% | +3.1% | +19.7% (Apr 18) | -5.3% (Feb 5) | 90% | 18 days |
| 2022 | +1.5% | +1.5% | +6.2% (May 11) | -2.0% (Mar 28) | 89% | 5 days |
| 2023 | +1.6% | +1.4% | +6.0% (Dec 14) | -0.8% (Apr 19) | 93% | 10 days |
| 2024 | +2.5% | +2.2% | +10.7% (Mar 19) | -2.0% (Dec 7) | 89% | 21 days |
| 2025 | +1.7% | +1.4% | +8.2% (Feb 2) | -2.3% (Jul 17) | 85% | 14 days |
| 2026 (to Nov 29) | +0.2% | +0.2% | +3.2% (Nov 15) | -3.2% (Jun 2) | 59% | 11 days |

- **Hours.** The highest hour was +67% (Jan 8, 2018, 14:00 UTC). The lowest was **-11.5% on Dec 3, 2024 at
  13:00 UTC**, the night martial law was declared in Korea (USDT: -14%).
- **Spikes.** 16 times since 2018 the daily premium went above 5%. It took 4-92 days to fall back below 2% (median
  about 3 weeks). The longest: Mar-Jun 2021 (92 days) and Feb-May 2024 (88 days).
- **Short blips** (an hour's gap against that month's level) fade by half in about **1-1.5 days** (19-39 hours by
  coin and period). So a coin sent in 1-2 hours almost always arrives before the gap is gone (93-96% of the time,
  section 4).
- **All coins move together.** Correlation of the daily premia: BTC-ETH 1.00, BTC-XRP 1.00, BTC-SOL 0.98. USDT's own
  premium (from June 2024) had the same yearly means as BTC's (2025: +1.7%; 2026: +0.2%).

## 3. The rules on Binance (scored, Dec 2022 - Nov 2026, $2,000 at the start)

| | Yearly growth | Sharpe | Worst fall (on $2,000) | $2,000 became | Time in | Round trips a year | P_boot (return, Sharpe) | P_rand (return, Sharpe) | Passes? |
|---|---|---|---|---|---|---|---|---|---|
| **BTC: sell while the premium > 3%** | +33.2% | 0.92 | -46% (-$929) | $6,299 | 83% | 7.9 | 0.62, 0.50 | 0.34, 0.31 | no |
| Hold BTC | +37.0% | 0.92 | -53% (-$1,062) | $7,046 | 100% | - | | | |
| **SOL: the same, with SOL's premium** | +30.7% | 0.71 | -70% (-$1,406) | $5,842 | 82% | 8.9 | 0.71, 0.72 | 0.63, 0.63 | no |
| Hold SOL | +50.1% | 0.88 | -76% (-$1,519) | $10,145 | 100% | - | | | |
| Staked SOL (hold + ~5% a year) | | | | ~$12,330 | | | | | |
| **Alts: hold the one Korea is hottest on** | +44.1% | 0.84 | -67% (weekly) | $8,613 | 100% | 130 switches (~33 a year) | 0.37, 0.42 | 0.15, 0.12 | no |
| ETH + XRP + SOL, equal weight | +35.6% | 0.79 | -68% (weekly) | $6,760 | 100% | | | | |

- **Why the BTC rule lost.** A high Korean premium comes with Korean buying in rising markets. The rule sat out
  76 days from Feb 17, 2024, while BTC rallied. On the fit years it looked brilliant: **$10,073 against $2,232**
  for holding (2018-2022): it stepped aside in the high-premium months of early 2018 and spring 2021, both
  followed by crashes. Out of sample, that was gone.
- **The other seven BTC candidates** (shown, no verdict) ended between $2,278 and $7,149: the best (sell when the
  premium is 4 points above its 90-day median) roughly equalled holding; the "buy the discount" rules were in BTC
  only 13-29% of the time and ended at $2,278-$3,782.
- **Next-week returns (descriptive).** 2018-2022: a higher premium went with a slightly weaker next week
  (correlation -0.19, 95% interval -0.28 to -0.07). 2022-2026: nothing (+0.02, interval -0.09 to +0.14). After the
  top 5% of premium days BTC gained +2.2% the next week against +0.8% on all days (difference interval -1.0% to
  +3.8%: no evidence). After discount days: +0.5%.
- **The alt pick is luck.** It held SOL 73 weeks, ETH 69 and XRP 66. The alts' premia over BTC averaged 0.00-0.01
  points, so the "hottest" alt is mostly noise. The other direction ("coolest") ended at $1,741.
- Prices for scale (Binance, 01:00 UTC): BTC $17,162 on Dec 1, 2022 and $60,520 on Nov 26, 2026; SOL $13.95 and
  $70.83.

## 4. The round trip for someone with Korean bank access (context only)

Costs fixed in the plan: Binance 0.1%, Upbit 0.05%, the bank's won-to-dollar spread 1%, dollars back to USDT 0.1%,
about $25 of wire fees a trip, plus the network withdrawal fee (XRP 0.25 XRP, BTC 0.0003 BTC). Transfer time 1 hour
(XRP, SOL, ETH) or 2 hours (BTC). "Capture" = buy on Binance, sell on Upbit when the coins arrive, minus costs (the
coin's own move during the transfer included).

| XRP (the cheapest, fastest coin to move) | 2018-2022 | Dec 2022 - Nov 2026 | 2026 alone |
|---|---|---|---|
| Cost of a $2,000 trip | 2.5% | 2.5% | 2.5% |
| Days the premium beat it | 26% | 22% | 2% |
| Still there when the coins arrived | 93% | 96% | |
| Average take a trip, after costs | +3.8% | +1.8% | +0.4% |
| Dollars a year on $2,000 (one trip per 3 days) | ~$2,500 | ~$1,100 | ~$140 |
| Cost of a $700 trip / days it was beaten | 4.8% / 8% (all of 2018-2026) | 4.8% / 6% | 4.8% / 0% |
| Large trip (cost ~1.25%) / days it was beaten | 44% | 51% | 20% |

By year, at $2,000: 2018 ~$6,300; 2019 ~$340; 2020 ~$90; 2021 ~$5,000; 2022 ~$480; 2023 ~$560; 2024 ~$2,300;
2025 ~$1,300; 2026 ~$140. Going the other way (buying in Korea at a discount) beat the cost on 0.3% of days since
Dec 2022. BTC as the transfer coin is worse: its withdrawal fee (~$18 at $60,000) pushes the cost to about 3.5%.

**The barrier, in general terms.** Korean won exchanges only open accounts for people verified with a real-name
account at a Korean partner bank; non-residents generally can't. Coins can only arrive from exchanges and wallets
those exchanges have verified (the "travel rule"). To finish the round trip, won must leave Korea. Korea's
foreign-exchange rules cap how much a person can send abroad each year without paperwork, require a stated reason
above that, and banks report unusual transfers. Korean authorities have investigated and prosecuted people who
moved large sums abroad for this trade under false pretexts. So the only people who could close the gap are
limited in how much they can move. The study does not describe, and no one should try, any way around these rules.

## 5. Comparison

| On $2,000, Dec 1, 2022 - Nov 26, 2026 | End value |
|---|---|
| Hold BTC | $7,046 |
| BTC premium rule | $6,299 |
| Hold SOL | $10,145 |
| Staked SOL (~5% a year on top) | ~$12,330 |
| SOL premium rule | $5,842 |
| Hottest-alt pick (luck, P 0.15) | $8,613 |
| The memecoin rule | about -5% a trade (round 3-7 studies) |

These four years were a strong rise for BTC and SOL. In a falling market, every number here would look worse, and
the "sell above 3%" rule's smaller worst fall would matter more. That is a risk trade-off, not an edge: random
timing with the same time in the market did as well.

**What it would take with $700-$2,000 (no country assumed).** From outside Korea: nothing usable. There is no
account to collect the premium with, and the premium signal did not beat holding on Binance. With Korean bank
access, $700 is too small: the fixed wire fee alone is 3.6%, so a trip paid off on 6% of days since Dec 2022 and
on none in 2026. $2,000 paid off on about a fifth of days, but only inside the legal limits above, with tax on top,
1-3 days of exchange-rate risk per trip, and the chance that the exchange pauses deposits of the coin you sent.

## 6. Honesty

- **Variants:** 5 (k = 5). Three could pass (BTC rule, SOL rule, alt pick); none did. On the fit period, 8 BTC
  candidates and 2 alt directions were compared, and one of each was frozen. On the scored period, the 7 other
  BTC candidates and the other alt direction are shown without a verdict (decided before scoring). Nothing else was
  tried.
- **What was seen when:** the plan was committed before any download; then prices only (data checks); then the
  fit-period choices (committed); then one scored run. After it, only display fixes and one descriptive extra
  ($700 trips). Before the plan I knew from general knowledge that the premium was big in early 2018 and spring
  2021, and about the Dec 2024 martial-law discount.
- **Data rule tripped once:** Yahoo's and the ECB's USD/KRW differed by more than 1% on 4.5% of days. Yahoo's daily
  bar labelled d turned out to hold the previous evening's quote (checked against Yahoo's own hourly quotes). The ECB
  fixing agrees with Yahoo's hourly quote at the same time to a median 0.09%, so the ECB became the source (decided
  before any premium was computed).
- The rule that looked best on 2018-2022 (+39% a year against +2%) failed out of sample. In-sample winners from two
  big episodes are not evidence.

## 7. Limits

- The won rate is one daily fixing (13:15 UTC). Moves within the day add about 0.1-0.3% of noise to hourly
  premia; the daily averages are not affected much.
- Withdrawal fees and transfer times are fixed approximations of recent levels; they changed over the years.
  Korean exchanges sometimes pause deposits of a coin, often during spikes; that is not modelled and would lower the
  round-trip numbers. Taxes are not modelled (no country assumed).
- The fit period is dominated by two episodes (early 2018 and 2021). The scored period is 4 years (208 weeks), a
  strong rise for crypto.
- XRP before May 2018 is priced through XRPBTC x BTCUSDT. Binance had outage hours in 2018; a missing 01:00 price
  uses the last close within 6 hours; one fit week was dropped.
- Upbit answered this machine (no 403). Bithumb was used only as a cross-check (it agreed with Upbit to a median
  0.06-0.10%). FRED refused this network; the Bank of Korea's API needs a key.

## 8. Sources

- Makarov, I. and Schoar, A. (2020), "Trading and arbitrage in cryptocurrency markets", Journal of Financial
  Economics 135(2), 293-319. https://doi.org/10.1016/j.jfineco.2019.07.001
- Upbit hourly candles (KRW-BTC, ETH, XRP, SOL, USDT): https://api.upbit.com/v1/candles/minutes/60
- Bithumb daily candles (check): https://api.bithumb.com/v1/candles/days
- Binance 1h klines (BTCUSDT, ETHUSDT, XRPUSDT, SOLUSDT, XRPBTC): https://data.binance.vision/
- Coinbase Exchange candles (BTC-USD hourly, USDT-USD daily): https://api.exchange.coinbase.com/products/BTC-USD/candles
- ECB reference rates (KRW and USD per EUR): https://data-api.ecb.europa.eu/service/data/EXR/D.KRW.EUR.SP00.A and
  https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A
- Yahoo USD/KRW (check): https://query2.finance.yahoo.com/v8/finance/chart/KRW=X

## 9. Files and rerun

In `research/quant/round8/kimchi/`: PLAN.md (the plan and amendments), RESULTS.md, TABLES.md (every table),
fetch.py, common.py, checks.py + checks.json, selftest.py, train.py + train_results.json + frozen.json, score.py +
results.json, report.py, extra.py + extra.json.

```
R=<scratch folder>/r8kimchi      # raw downloads (~130 MB), never committed
python -I fetch.py $R upbit bithumb binance coinbase fx fx_hourly   # ~40 min at ~1 request a second
python -I checks.py $R && python -I selftest.py
python -I train.py $R        # fit period only; writes frozen.json
python -I score.py $R        # the single scored run; writes results.json
python -I report.py && python -I extra.py $R
```
