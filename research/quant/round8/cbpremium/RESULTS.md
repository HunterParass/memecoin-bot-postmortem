# The Coinbase premium: results (Dec 1, 2026)

## The answer

1. **The gap is tiny.** Once USDT's own price is taken out, BTC cost on average **at most 0.025% more on
   Coinbase** than on Binance in any year (2026: 0.002% less). That is $15 or less on a whole bitcoin. Since Dec
   2023, 9 hours in 10 sat between -0.024% and +0.029%. Much of the popular chart is USDT itself drifting from $1:
   in 2026 the chart showed a -0.07% "discount", and almost all of it was USDT trading at $0.9993.
2. **It leans the right way, a little.** A higher premium came before slightly better hours and weeks, in all three
   eras (BTC: correlation +0.02 to +0.04 with the next hour). But the best fifth of hours beat the worst fifth by only
   **0.04%** over the next hour. One trade costs 0.1%.
3. **The best rule looked good but could be luck.** "Hold BTC while the last 7 days' premium is above zero, else
   cash" (picked on 2020-2023) turned **$2,000 into $5,003** from Dec 2023 to Nov 2026. Holding BTC made
   **$3,208**. Its worst fall was -35% against -53%. Most of the gain came from sitting out part of 2026's fall.
   The bar needed less than a 1-in-100 chance of luck. This was about **1 in 6** against holding and 1 in 17
   against random timing.
4. **Nothing passed (0 of 5 frozen rules).** The hourly perp version made +35% a year against +17%, but it paid ~20% a
   year in fees and could be luck (1 in 3). The ETH and SOL versions were also ahead, also within luck. The
   "get out when the premium turns negative" rule sat in cash all 3 years ($2,000 stayed $2,000).
5. **No arbitrage for a small account.** Since Dec 2023 the hourly gap passed 0.25% in just 2 hours, and both were
   bad data. Big gaps came only in crashes and exchange outages (+6% in the COVID crash of March 2020; one minute at
   +4.7% on Oct 10, 2025) and closed within minutes. A small Coinbase account pays about 0.6-1.2% a trade. Since
   2022 that was more than the gap in 99.99% of hours.

**What it means for the owner.** The "Coinbase premium" is real but very small, and big traders close it within a
minute. It points slightly the right way, which is why people like the chart. But over three fresh years the edge
could not be told apart from luck, and most of it came from one falling year (2026). On $2,000 from Dec 2023:
holding BTC made $3,208, staking SOL about $2,770, the best premium rule $5,003 (could be luck). All of these beat
the memecoin rule (about -5% a trade). Holding BTC (or staked SOL) is still the simple choice.

**Next action for you: none.**

## 1. How it was done

- **Plan first.** PLAN.md (commit e961681, 00:03 UTC Dec 1) fixed the question, data, the premium's definition,
  costs, 5 variants (k = 5), the time split and the bar before any data was downloaded. Then downloads; data checks on
  prices and USDT rates only (baf903c, 00:26); the fit-period choices frozen (f51e302, 00:26:47); **one** scored run
  (00:27:03-00:29:02). Every later change is in PLAN.md's Amendments table.
- **The premium.** Each UTC hour: `Coinbase close (USD) / (Binance close (USDT) x USDT-in-dollars) - 1`, at the same
  instant (candle closes). **USDT in dollars** = Coinbase's own USDT-USD hourly close (the rate a Coinbase user
  really gets). Before Coinbase listed USDT-USD (May 4, 2021): 1 / Binance's USDC-USDT price (Coinbase swaps USDC and
  dollars 1:1). The two agree to a median 0.01% where both exist. USDT's small deviations are **kept**, hour by
  hour: they are real. The "raw" premium (USDT = $1, like the popular chart) is shown next to it. A missing candle on
  either venue means no premium that hour (never filled).
- **Rules.** Hourly rules read the premium at an hour's close and trade at the next hour's first Binance price.
  Daily rules read a whole UTC day and trade at 00:00 UTC. Spot rules: in the coin, else USDT (0.1% a side). Perp
  rules: long the Binance perpetual, else short (0.05% a side, real funding; November 2026 funding rebuilt from the
  premium index, checked on Sep-Oct). Candidates per variant (36, 24, 48 per coin, 18) were compared on Jan 2020 -
  Nov 2023 only; the best fit Sharpe was frozen.
- **Scored once** on 156 whole weeks, Dec 1, 2023 - Nov 27, 2026 (the US spot-ETF era). **The bar:** beat holding on
  yearly growth AND Sharpe (paired block bootstrap over weeks, 4-week blocks, P < 0.05/5 = 0.01; 0.005 per coin for
  ETH and SOL), AND beat 10,000 random timings with the same time in the market and the same number of switches
  (P < 0.01, the uncentred share of random paths at least as good).

## 2. The premium over time (BTC; full tables in TABLES.md)

| Year | Mean | Middle 90% of hours | Hours above 0 | Biggest hour | Raw mean (USDT = $1) | USDT in dollars, mean (2020: via USDC) |
|---|---|---|---|---|---|---|
| 2020 | +0.021% | -0.038% to +0.074% | 72% | +6.12% (Mar 13, COVID crash) | +0.045% | $1.0002 |
| 2021 | +0.011% | -0.036% to +0.062% | 65% | +2.27% / -1.84% (May 19 crash) | +0.055% | $1.0004 |
| 2022 | +0.004% | -0.026% to +0.035% | 63% | -0.37% (May 11, Terra) | -0.013% | $0.9998 |
| 2023 | +0.005% | -0.015% to +0.026% | 66% | -1.72% (Mar 24: Binance halted) | +0.026% | $1.0002 |
| 2024 | +0.007% | -0.013% to +0.029% | 72% | -0.21% (Jan 18) | -0.004% | $0.9999 |
| 2025 | +0.001% | -0.022% to +0.021% | 54% | +0.14% (Apr 25) / -0.13% (Oct 10 crash) | +0.003% | $1.0000 |
| 2026 (to Nov 29) | -0.002% | -0.024% to +0.022% | 45% | -1.28% (Apr 16: a bad candle) | -0.069% | $0.9993 |

- **The gap shrank every era.** Its average size (ignoring the sign) fell from 0.035% (2020) to about 0.011%
  (2024-2026). On a $60,000 bitcoin that is about $6.
- **Around big events** (hourly closes): the US spot-ETF launch (Jan 11, 2024) moved it between -0.17% and +0.07%,
  and the first three months of 2024 averaged only +0.005% to +0.012%. The Oct 10, 2025 crash: -0.13% at its worst
  hour (one minute reached +4.7% during the chaos). The COVID crash (Mar 12-13, 2020): +6.1% for an hour, +22% for
  a minute, when the two exchanges' prices came apart in the panic. FTX (Nov 2022) and the USDC wobble (Mar 2023):
  below 0.25%.
- **Bad data among the biggest gaps.** Of the 10 largest hourly gaps, 5 were not real trading gaps: Binance was
  halted (Mar 24, 2023) or had no trades in the last minutes of the hour (Dec 21, 2020; Feb 11, 2021), or Coinbase's
  hourly candle closed at a price its own minute candles never showed (Apr 6 and Apr 16, 2026). Filtering such hours
  moves the rule results a little and changes no verdict (extra.json).
- ETH and SOL have nearly the same premium as BTC (TABLES.md section 2).

## 3. Does it predict the next hours or days? (descriptive)

Spearman correlation of the premium with the next return on Binance (95% intervals by block bootstrap).

| BTC | 2020-2021 | Jan 2022 - Nov 2023 | Dec 2023 - Nov 2026 |
|---|---|---|---|
| Hour's premium -> next 1 hour | +0.036 (+0.022 to +0.051) | +0.021 (+0.003 to +0.038) | +0.024 (+0.011 to +0.036) |
| Hour's premium -> next 24 hours | +0.032 (+0.006 to +0.060) | +0.020 (-0.008 to +0.047) | +0.041 (+0.011 to +0.076) |
| Day's premium -> next day | +0.017 (-0.058 to +0.101) | -0.011 (-0.092 to +0.063) | +0.023 (-0.040 to +0.083) |
| Day's premium -> next 7 days | +0.036 (-0.102 to +0.158) | +0.024 (-0.088 to +0.126) | +0.131 (-0.004 to +0.248) |

- The sign is mostly positive (22 of 24 cells for BTC; ETH and SOL are similar, ETH weaker in 2022-2023). It is
  small: in Dec 2023 - Nov 2026 the next hour averaged -0.014% after the lowest fifth of premium hours and +0.030%
  after the highest fifth. A round trip costs 0.2% on spot. The next 24 hours: -0.11% against +0.23%.

## 4. The rules (scored, Dec 1, 2023 - Nov 27, 2026, $2,000 at the start)

| | Yearly growth | Sharpe | Worst fall | $2,000 became | Time in (or short) | Switches a year | P vs holding (return, Sharpe) | P vs random timing | Passes? |
|---|---|---|---|---|---|---|---|---|---|
| **1. BTC hourly: perp long while the 24-hour premium > 0, else short** | +34.9% | 0.83 | -59% | $4,908 | short 37% | 195 | 0.34, 0.37 | 0.015, 0.020 | no |
| **2. BTC daily: hold while the 7-day premium > 0, else cash** | +35.7% | 1.01 | -35% | $5,003 | in 68% | 19 | 0.17, 0.13 | 0.060, 0.058 | no |
| Hold BTC | +17.1% | 0.57 | -53% | $3,208 | 100% | - | | | |
| **3. ETH daily: the same with ETH's premium** | +14.7% | 0.52 | -66% | $3,018 | in 71% | 19 | 0.14, 0.15 | 0.15, 0.16 | no |
| Hold ETH | -6.3% | 0.22 | -68% | $1,645 | 100% | - | | | |
| **3. SOL daily: perp long while yesterday's premium > 0, else short** | +13.7% | 0.54 | -69% | $2,941 | short 33% | 105 | 0.43, 0.45 | 0.16, 0.16 | no |
| Hold SOL | +6.2% | 0.45 | -76% | $2,393 | 100% | - | | | |
| **4. BTC: out when the 7-day premium < 0, back when > +0.05%** | 0% | - | 0% | $2,000 | in 0% | 0 | 0.69, 0.82 | 1.0, 1.0 | no |

- **Rule 2 by year:** 2024 +110% (holding +121%), 2025 -1% (holding -6%), 2026 +8% (holding -31%). The premium
  averaged slightly below zero in 2026, so the rule sat out much of that fall. One falling year carries the result.
- **Rule 1** beat 98.5% of random timings, because random timings with 195 switches a year bleed fees. Against
  simply holding, it was a coin flip (P 0.34). Fees were about 20% a year, funding 3% a year.
- **Rule 4** won the fit by luck: in 2020-2023 it switched only twice. The COVID-crash spike in the premium put it
  into BTC on Mar 13, 2020 (near the bottom), and it got out on May 13, 2021 (near a top) and never came back. It
  was still out when scoring began, and the 7-day premium never got back above +0.05% (the premium was smaller after
  2023).
- **Every candidate** is in TABLES.md section 8 (no verdict). The "7-day premium above zero" family did well across
  coins (BTC spot $5,003, BTC perp +43% a year, SOL with BTC's premium +32% a year against +6%), while most hourly
  candidates lost heavily to fees (the median hourly BTC candidate made -7% a year). The same frozen rules on the raw
  premium (USDT = $1): BTC daily +25% a year, BTC hourly +32%, ETH +48%, SOL -22% (no verdict).
- **Bad-candle filter** (extra.json, after the results): rule 2 became +39% a year (P vs holding 0.14 and 0.10),
  rule 1 +32%. No change to any verdict.

## 5. Is the gap big enough to arbitrage? (descriptive, no verdict)

One "crossing" = buy on the cheaper venue, sell on the dearer one.

| Share of hours with the gap beyond | 0.10% | 0.25% | 0.5% | 1.0% |
|---|---|---|---|---|
| 2020-2021 | 1.97% | 0.34% | 0.17% | 0.09% (15 hours) |
| Jan 2022 - Nov 2023 | 0.40% | 0.04% | 0.01% | 0.01% (2 hours) |
| Dec 2023 - Nov 2026 | 0.19% | 0.01% | 0.01% | 0.01% (2 hours, both bad data) |

| Who | Cost of a crossing | What was left (all hours 2020-2026 when the gap beat the cost) |
|---|---|---|
| Professional: VIP fees, coins and dollars already on both venues | about 0.10% | 462 hours in 7 years; acting an hour later left +0.01% on average, negative every year since 2021 |
| Small account on Coinbase Advanced (+ Binance 0.1%), moving the coins (about 1 hour, 0.0002 BTC + $5 a trip) | about 1.0% | 19 hours in 7 years (11 in 2020); about **$34 a year** on $2,000, nearly all from March 2020 |
| The Coinbase app (spread ~0.5% + fee ~1.5%) | about 2.1% | 6 hours in 7 years; about $9 a year |

- **Minute by minute** (83 random days, one a month): the gap passed 0.25% in 0.12% of minutes and 1% in 0.02%.
  The minutes above 1% all came from two random days that happened to fall on Binance's halt (Mar 24, 2023) and a
  flash crash (Aug 17, 2023). On the 2025-2026 random days it never passed 0.25%.
- In crashes the gap does open for minutes: COVID (Mar 13, 2020) 22% of minutes above 1%; May 19, 2021 6%;
  Oct 10, 2025 14 minutes above 1% (Binance traded 4.7% below Coinbase for one minute). But during those minutes
  exchanges lag, withdrawals slow down and prices jump. The professional who already holds coins on both venues takes
  it within the minute; on the random days, even acting one minute later left the professional about nothing outside
  the Binance halt.

## 6. Comparison

| On $2,000, Dec 1, 2023 - Nov 27, 2026 | End value |
|---|---|
| Hold BTC | $3,208 |
| Best premium rule (BTC daily; could be luck, P 0.17) | $5,003 |
| Hold SOL | $2,393 |
| Staked SOL (~5% a year on top) | ~$2,770 |
| SOL premium rule | $2,941 |
| Hold ETH / ETH premium rule | $1,645 / $3,018 |
| The memecoin rule | about -5% a trade (round 3-7 studies) |

Prices for scale (Binance, 00:00 UTC): BTC $37,724 on Dec 1, 2023 and $60,577 on Nov 27, 2026; SOL $59.30 and $71.03;
ETH $2,052 and $1,690.

**What it would take in practice with $700-$2,000 (no country assumed).** Nothing passed, so nothing is suggested.
For the record, rule 2 needs the hourly prices of BTC on Coinbase and Binance and USDT's price on Coinbase, a daily
check at 00:00 UTC, and about 19 trades a year (about 1.9% a year in fees at 0.1% a side; the same share on $700 as
on $2,000). Arbitrage is out of reach at this size: the entry-level Coinbase fee alone (0.6-1.2%) is bigger than the
gap almost every hour, and Binance's Bitcoin withdrawal fee (about 0.0002 BTC, ~$12) is 0.6% of $2,000 and 1.7% of
$700. Which exchanges and products are open to a person depends on their country.

## 7. Honesty

- **Variants:** 5 (k = 5); four could pass (ETH and SOL each at P < 0.005 inside variant 3); none did. 174 candidates
  were compared on the fit years only; one per test was frozen; all 174 are shown on the scored years without a
  verdict (decided in the plan). Nothing else was tried.
- **What was seen when:** the plan was committed before any download (metadata probes only). During the download a
  progress check printed two BTC hourly candles from July 2025 (prices only). The data checks used prices and USDT
  rates only. After the fit froze its choices, a check on fit-period data confirmed the two venues' hours line up.
  Then one scored run. After it: `minute.py` (its first run stopped on a code bug before printing any number),
  `report.py` (display), and `extra.py` (the bad-candle filter, added after seeing the results; descriptive only).
  Small throwaway scripts in the scratch folder (not committed) also looked, after the results, at minute candles
  around the largest gaps and at the dates rule 4 switched in the fit years; they changed no number.
- **Known beforehand:** this project's round 8 studies showed holding BTC at about +17% a year for Dec 2023 - Nov 2026
  and that crowding signals, clock patterns and the Korean premium failed. General knowledge: the premium is read as
  US demand; USDT's wobbles in May 2022 and March 2023.
- The plan's spot cost has no extra slippage (0.1% a side), as the brief fixed; round 8's positioning study used
  0.15%. With 19 switches a year, an extra 0.05% a side would cost rule 2 about 1% a year: no change.

## 8. Limits

- Hourly closes are single trades. Some are wrong or stale (exchange halts, outages, a few bad Coinbase hourly
  candles). They are rare (0-19 flagged hours a year for BTC; 2 in the scored years) and change no verdict.
- Before May 4, 2021, USDT's dollar value comes from Binance's USDC-USDT price (USDC taken as exactly $1).
- The minute view is a sample: 83 random days, 9 event windows and the days of the 10 largest hourly gaps.
- Fees are approximate. Coinbase's fee pages refused automated reading; the tiers are taken from search results and
  news (sources below) and differ by year and country. Withdrawal fees and transfer times are approximations.
- The scored years were one strong year (2024), one flat (2025) and one falling (2026). Rule 2's lead rests mostly on
  2026. Three years is short for a timing rule.
- November 2026 funding is rebuilt from the premium index (checked on Sep-Oct 2026: correlation 0.995-0.998).
  Taxes are not modelled.

## 9. Sources

- Coinbase Exchange public candles (BTC-USD, ETH-USD, SOL-USD, USDT-USD; hourly and minute):
  https://api.exchange.coinbase.com/products/BTC-USD/candles (docs:
  https://docs.cdp.coinbase.com/exchange/reference/exchangerestapi_getproductcandles)
- Binance public data (spot and USD-M perpetual klines, funding, premium index):
  https://data.binance.vision/
- Binance funding formula: https://www.binance.com/en/support/faq/360033525031
- Coinbase fees: Coinbase Advanced fees https://help.coinbase.com/en/coinbase/trading-and-funding/advanced-trade/advanced-trade-fees ;
  Coinbase Exchange fees and stable pairs https://help.coinbase.com/en/exchange/trading-and-funding/exchange-fees ;
  retail pricing and spread https://help.coinbase.com/en/coinbase/getting-started/getting-started-with-coinbase/pricing-and-fees ;
  the Sep 16, 2026 fee change (Crypto Daily) https://cryptodaily.co.uk/2026/09/coinbase-advanced-fees-usdc-vip-tiers ;
  third-party summaries https://coincodecap.com/coinbase-fees and https://www.coinbase.com/advanced-vip
- Binance spot fees (0.1% base): https://www.binance.com/en/fee/schedule

## 10. Files and rerun

In `research/quant/round8/cbpremium/`: PLAN.md (plan and amendments), RESULTS.md, TABLES.md (every table),
common.py, fetch.py, checks.py + checks.json, engine.py, selftest.py, fit.py + fit_results.json + frozen.json,
score.py + results.json, minute.py + minute.json, extra.py + extra.json, report.py.

```
export R8CBP_ROOT=<scratch folder>/r8cbpremium      # raw downloads (~300 MB), never committed
python -I fetch.py cb_hourly cb_minute               # Coinbase, ~35 min at ~1 request a second
python -I fetch.py bn_spot bn_perp bn_funding bn_premidx bn_minute   # Binance archive, ~25 min
python -I checks.py && python -I selftest.py
python -I fit.py                                     # fit years only; writes frozen.json
python -I score.py                                   # the single scored run; writes results.json
python -I fetch.py cb_minute_extra <the 10 top-gap days from results.json>   # and bn_minute_extra
python -I minute.py && python -I extra.py && python -I report.py
```
