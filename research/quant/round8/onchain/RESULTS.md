# On-chain valuation signals for BTC (MVRV, realized price, Puell, halving cycle): results (Nov 30, 2026)

## The answer

1. **No. None of the 5 rules beat holding BTC and plain DCA on both return and risk.** 0 of 5 passed (the bar was
   P < 0.01). Tested on Dec 2020 - Nov 2026, after these levels were published. Holding BTC turned **$2,000 into
   $6,060** (+20% a year), with a worst fall of **-77%**. Even on 2011-2020, the years the famous levels were read
   from, no rule beat holding on return for the risk.
2. **"Sell when MVRV is above 3.5" worked once, early.** It sold on Jan 8, 2021 at **$39,216**. BTC then went to
   $63,000 and $67,500. It bought back at **$22,073** in June 2022. That one round trip made **$10,765 instead of
   $6,060**. Since then MVRV never got near 3.5 (its 2024 peak was 2.7), so the rule just held through the fall since
   Oct 2025. One trade can't prove anything (P 0.23).
3. **The famous levels are fading.** MVRV's cycle peaks: **7.7, 5.9, 4.7, 4.0, 2.7**. Puell's since 2012: 10.5, 6.6, 3.5, 1.6.
   Puell's "sell above 4" never fired after 2017, so that rule just equalled holding. At the bottom, MVRV fell to
   0.42, 0.56, 0.69, 0.75, then only **1.10** in June 2026: "buy below 1" has not fired this cycle.
4. **The halving calendar came closest, and still can't be told from luck.** "Hold for 18 months after each halving,
   else T-bills" left near both tops (Nov 12, 2021; Oct 21, 2025). It made **$12,718** (+36% a year) with a worst
   fall of -53%. But it switched only 4 times, random dates did as well 18% of the time, and 24 months instead of 18
   gave **$3,788** (less than holding). Proving a gap this size would take about **60 years** of data; there are 6.
5. **Smarter DCA moved little.** $100 a week ($31,300 in all) became **$43,866** plainly. Buying more when MVRV was
   low made **$45,950**: more money, but no better for the risk, and it lost in 3 of the 4 earlier cycles. "Buy only
   near the realized price" made **$53,941**, but **$21,336** of it is cash never invested since Feb 2023. It won
   only because BTC fell in 2025-26; it lost in all four earlier cycles, three of them badly.

**What it means for the owner.** These charts describe past cycles well, but as buy and sell rules they make one or
two decisions every four years. Six years is far too little to tell skill from luck. Each cycle's extremes are
smaller than the last, so a fixed level either stops firing or fires too early. Holding BTC (or staked SOL) stayed
the simple choice, as in about 20 earlier tests. Nothing here bears on the memecoin bot.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` was committed at 20:17 UTC, before any data was downloaded (commit 99f565a). Every level,
  cost, null and the bar were fixed there. Later changes are in its Amendments table.
- **Data.** Coin Metrics' free (community) API, daily, 2010-2026: `PriceUSD`, `CapMrktCurUSD`, `CapMVRVCur`,
  `SplyCur`, `IssTotUSD`, `AssetEODCompletionTime`. `CapRealUSD` (realized cap) is not on the free tier, so it was
  derived exactly: realized cap = market cap / MVRV, realized price = realized cap / supply. Puell = daily issuance in
  dollars / its 365-day average. T-bills: Yahoo's `^IRX` (checked against the US Treasury's own 13-week rate).
  Binance's BTCUSDT closes were a price check only.
- **No look-ahead.** On-chain numbers for a day are final the next day (Coin Metrics finished each day a median 3-5
  hours after it ended). A trade at a day's close used numbers up to the day before.
- **Costs.** 0.10% fee + 0.05% slippage = 0.15% of every dollar traded. Cash earned 13-week T-bills.
- **The 5 rules (k = 5).** (1) MVRV bands: into BTC when MVRV < 1, into T-bills when MVRV > 3.5 (Glassnode's levels).
  (2) MVRV-scaled DCA: each week buy 3x, 2x, 1x, 0.5x or 0x of $100 as MVRV is below 1, 1.5, 2.5, 3.5 or above;
  money not spent waits in T-bills; never sells. (3) Floor DCA: $100 a week waits in T-bills and all of it buys BTC in
  any week MVRV is below 1.1 (1.1 was the best of 1.0, 1.1, 1.2 on 2011-2020); never sells. (4) Puell bands: in below
  0.5, out above 4 (Glassnode's levels). (5) Halving cycle: in BTC from each halving for 18 months, else T-bills.
- **Time split.** The levels are the published ones (2018-2019), so nothing was fitted except rule 3's 1.1, chosen on
  2011 - Nov 2020 only. Scored once: Dec 1, 2020 - Nov 29, 2026 (2,190 days, 72 months; about 1.5 cycles).
- **The bar.** Each rule had to beat holding BTC AND the same money dripped in weekly (DCA), on yearly return AND
  Sharpe, with P < 0.01 in a paired block bootstrap over months (blocks of 3 months, 10,000 resamples), AND beat
  10,000 random timings with the same time in BTC and the same number of switches (P < 0.01). The DCA rules had to
  beat plain $100-a-week DCA on end value AND Sharpe, AND random timing.

## Results (scored period, Dec 2020 - Nov 2026)

**Lump sum: $2,000 on Nov 30, 2020** (full tables, switch dates and P values in `TABLES.md`)

| Strategy | End value | Yearly | Sharpe | Worst fall (on $2,000) | Months mostly in T-bills | Trades a year | Passed? |
|---|---|---|---|---|---|---|---|
| Hold BTC | $6,060 | +20.3% | 0.55 | -77% (-$1,533) | 0 of 72 | 0.2 | (benchmark) |
| Same $2,000 dripped in weekly (DCA) | $2,974 | +6.8% | 0.26 | -49% (-$985) | 35 | 52 | (benchmark) |
| T-bills only | $2,431 | +3.3% | - | 0% | 72 | 0 | - |
| 1. MVRV bands (in < 1, out > 3.5) | $10,765 | +32.4% | 0.80 | -53% (-$1,062) | 17 | 0.5 | no (P 0.23 / 0.18 vs hold) |
| 4. Puell bands (in < 0.5, out > 4) | $6,060 | +20.3% | 0.55 | -77% (-$1,533) | 0 | 0.2 | no (never switched) |
| 5. Halving cycle, 18 months | $12,718 | +36.1% | 0.90 | -53% (-$1,062) | 43 | 0.7 | no (P 0.25 / 0.18 vs hold) |
| Shown only: MVRV out > 3.7 | $11,194 | +33.2% | 0.81 | -53% | 17 | 0.5 | - |
| Shown only: halving, 12 months | $8,705 | +27.8% | 0.85 | -28% | 55 | 0.7 | - |
| Shown only: halving, 24 months | $3,788 | +11.2% | 0.39 | -62% | 31 | 0.7 | - |
| Shown only: wait for MVRV < 1.1, then hold | $5,415 | +18.1% | 0.53 | -53% | 18 | 0.2 | - |

Random timing (same time in BTC, same number of switches) did at least as well as rule 1 23% of the time and as rule
5 18% of the time. Against the weekly-drip DCA the rules looked better (P 0.05-0.28), but still short of 0.01.

**DCA: $100 every week, 313 weeks, $31,300 put in**

| Strategy | End value | Yearly (money-weighted) | Sharpe | Worst paper loss on money put in | Cash never invested | Passed? |
|---|---|---|---|---|---|---|
| Plain DCA | $43,866 | +11.2% | 0.56 | -$5,385 (-52%) | $0 | (benchmark) |
| 2. MVRV-scaled DCA | $45,950 | +12.8% | 0.55 | -$4,860 (-48%) | $0 | no (Sharpe lower) |
| 3. Floor DCA (MVRV < 1.1) | $53,941 | +18.2% | 0.54 | -$2,787 (-27%) | $21,336 | no (P 0.04; random 0.09) |
| Shown only: floor at 1.0 / 1.2 | $53,264 / $52,542 | +17.8% / +17.3% | 0.54 / 0.52 | about -27% | $21,929 / $0 | - |

Rule 2 ended with $2,084 more than plain DCA, and beat 99.9% of random orderings of its own weekly amounts (P 0.0014)
on money. But it did not improve return for the risk (Sharpe 0.554 against 0.563; P 0.92), so it fails the bar. Its
bootstrap P for money (0.0001) is not trustworthy: shuffling months breaks the "save at highs, spend at the lows that
come later" order its gain depends on, so the resamples are not centred where they should be. No verdict depends on
it. Rule 3 bought in 32 weeks (Jun 14, 2022 - Feb 14, 2023) and then waited; with BTC at $59,675 on Nov 29, 2026,
waiting paid this time.

**Each cycle separately** (descriptive; cycles 0-2 and most of 3 are in the fit years; full table in `TABLES.md`)

| Cycle (halving to halving) | Hold BTC, $2,000 became | 1. MVRV bands | 4. Puell | 5. Halving | Plain DCA vs 2. scaled vs 3. floor ($100 a week) |
|---|---|---|---|---|---|
| 2012-2016 | $105,576 | $15,028 | $21,073 | $93,827 | $101,988 / $94,804 / $34,548 |
| 2016-2020 | $26,318 | $16,831 | $61,449 | $45,887 | $71,091 / $69,304 / $40,681 |
| 2020-2024 | $15,087 | $26,800 | $15,087 | $16,433 | $53,903 / $56,058 / $50,297 |
| 2024 - now (unfinished) | $1,836 | $1,836 | $1,836 | $3,543 | $10,292 / $10,356 / $14,426 |

Each rule won some cycles and lost others. On all of 2011 - Nov 2020 (in-sample), holding made +206% a year
(Sharpe 1.62); the MVRV rule +82% (1.31), Puell +117% (1.56), halving +120% (1.60). In 2017 the MVRV rule sold at
$2,707 (MVRV 3.69, June 2017); with 3.7 as the level it would have sold at $17,032 in December. A tiny change in the
level changed the result about six-fold.

**How the signals looked at each cycle's top and bottom**

| Cycle | Top (date, price) | MVRV at the top | Puell at the top | Highest MVRV in the cycle | Bottom (date, price) | MVRV at the bottom | Realized price at the bottom |
|---|---|---|---|---|---|---|---|
| 2010-2012 | Jun 8, 2011, $29 | 7.39 | - | 7.74 | Nov 18, 2011, $2 | 0.42 | $5 |
| 2012-2016 | Dec 4, 2013, $1,135 | 4.72 | 8.22 | 5.88 | Jan 14, 2015, $176 | 0.56 | $312 |
| 2016-2020 | Dec 16, 2017, $19,641 | 4.43 | 6.35 | 4.72 | Dec 15, 2018, $3,185 | 0.69 | $4,613 |
| 2020-2024 | Nov 8, 2021, $67,542 | 2.85 | 1.47 | 3.96 (Feb 2021) | Nov 9, 2022, $15,758 | 0.75 | $20,901 |
| 2024 - now | Oct 6, 2025, $124,824 | 2.29 | 1.07 | 2.74 (Nov 2024) | Jun 30, 2026, $58,525 (so far) | 1.10 | $53,070 |

**Do the quoted levels still get reached?** Days at or above the "top" levels, per cycle (2011-2012, 2012-16,
2016-20, 2020-24, 2024-now): MVRV >= 3.5: 95, 57, 24, 25, 0. Puell >= 4: 0, 81, 23, 0, 0. MVRV Z-score >= 7: 2, 26,
14, 2, 0. NUPL >= 0.75: 77, 44, 10, 0, 0. "Bottom" levels: MVRV < 1: 152, 304, 140, 179, 0 days; Puell < 0.5: 56, 60,
56, 97, 0. In 2020-24 MVRV peaked in Feb 2021, about nine months before the price top. Today (Nov 29, 2026): BTC $59,675,
realized price $52,965, MVRV 1.13, Puell 0.72.

## Compared with the alternatives (Dec 2020 - Nov 2026, $2,000)

| What | $2,000 became | Yearly | Worst fall |
|---|---|---|---|
| Hold BTC | $6,060 | +20% | -77% |
| Best rule here (halving, 18 months; failed the bar) | $12,718 | +36% | -53% |
| Hold SOL | $71,888 | +82% | -96% |
| Hold SOL and stake it (~5% a year, approximate) | about $96,000 | about +91% | -96% |
| T-bills | $2,431 | +3.3% | 0% |
| The memecoin rule (about -5% a trade) | loses money on average | - | - |

SOL's number comes from a one-time start: SOL cost $1.97 on Nov 30, 2020, in its first year of trading ($70.91 now).
It is not a fair guide to the future. The point stands from earlier tests: holding (BTC, or staked SOL) beat every
timing rule tested.

## What it would take in practice with $700-$2,000

- **Costs are tiny.** These rules trade 0-1 times a year; at 0.15% a trade that is about $1-3 a year on $700-$2,000.
- **You need** an exchange account to buy BTC, somewhere for the cash part to earn the T-bill rate (a money-market or
  T-bill fund at a broker; dollar stablecoins on an exchange usually earn nothing), and a free MVRV or Puell chart
  checked about once a month. Selling usually triggers tax on gains (rules depend on the country).
- **The hard part is patience.** The halving rule sat in T-bills 43 of 72 months and is in T-bills now until the next
  halving (about 2028). The MVRV rule has not acted since June 2022. And missing a few days hurts: without its best 10
  days out of 2,190, BTC's +20% a year becomes -0.7% a year.
- **A forward paper test is not worth proposing:** nothing passed, and these rules make one decision every year or
  two, so a fair forward test would take decades.

## Honesty

- **Tested (k = 5):** MVRV bands, MVRV-scaled DCA, floor DCA, Puell bands, halving cycle. **Shown without a verdict,
  all fixed in the plan:** MVRV out at 3.7, halving 12 and 24 months, floor at 1.0 and 1.2, and the $2,000 "wait for
  the floor, then hold". One fitted choice (floor 1.1, on 2011-2020). In the fit years the floor DCA lost to plain DCA
  in all 71 four-year windows tried.
- **What was seen when.** Before the plan: general knowledge of BTC's path (tops in 2013, 2017, 2021; lows in 2018,
  2022; above $100,000 from Dec 2024), and a search snippet (while finding a citation) saying BTC peaked near $126,000
  in Oct 2025, about 18 months after the halving. So the scored years were never blind to the researcher; the levels
  were taken as published to limit that. After the plan, before any return: one accidental printout of BTC's Nov 1,
  2026 price (about $78,000; logged). The scorer was debugged on fit-period data only (Dec 2014 - Nov 2020); that run
  showed the 3.5-versus-3.7 sensitivity in 2017. The scored run ran once (20:33:14-20:33:41 UTC). After it:
  `extra.py` (descriptive only: calendar years, buy dates, today's values, years of data needed) and display fixes.
- **A method flaw found after the run:** the month-shuffling bootstrap does not suit the DCA rules with a cash pot
  (explained above). It made rule 2's money test look stronger than it is; no verdict changed.

## Limits

- **Very little data.** Four finished cycles since 2010; the scored period holds about one and a half. Rule 1 made
  one round trip, rule 5 two, rule 4 none. A gap the size of rule 1's or rule 5's would need about 80 or 60 years of
  daily data to clear the bar (`TABLES.md`, section 6).
- **The levels were read off the past.** Glassnode's 3.5 and Puell's 4 and 0.5 were drawn from the 2011-2018 cycles.
  The test is fair to them only because the scored years came after publication.
- Coin Metrics' history is today's version; earlier versions may have differed. The realized cap is derived from two
  free metrics (an exact identity). The MVRV Z-score here uses only past data (an expanding standard deviation), so
  its levels differ a little from popular charts, which use the whole history.
- No taxes, no withdrawal fees, no minimum order. Daily closes at 00:00 UTC. BTC only; the last cycle is unfinished.
- The Z-score's "7" and NUPL's "0.75" are commonly quoted chart levels; no primary source was checked for them.

## Sources

- Coin Metrics community API (keyless): `https://community-api.coinmetrics.io/v4/timeseries/asset-metrics`
  (`assets=btc`: PriceUSD, CapMrktCurUSD, CapMVRVCur, SplyCur, IssTotUSD, AssetEODCompletionTime; `assets=sol` and
  `assets=usdt`: PriceUSD); catalog: `https://community-api.coinmetrics.io/v4/catalog-v2/asset-metrics?assets=btc`.
- Binance public data: https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/ (and daily files for Nov 2026).
- T-bills: Yahoo `^IRX`, https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX ; US Treasury daily bill rates,
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_bill_rates
  (one file a year, 2010-2026). FRED refused this network.
- MVRV levels (> 3.5 tops, < 1 bottoms; Mahmudov and Puell, Oct 2018): Glassnode,
  https://docs.glassnode.com/guides-and-tutorials/metric-guides/mvrv/mvrv-ratio . The 3.7 level: CryptoQuant's MVRV
  guide, https://dataguide.cryptoquant.com/market-data-indicators/mvrv-ratio (seen through a search summary only).
- Puell multiple (> 4 tops, < 0.5 bottoms; Puell, Mar 2019): Glassnode,
  https://docs.glassnode.com/further-information/metric-guides/coin-issuance/puell-multiple
- MVRV Z-score (Awe & Wonder, 2018): https://docs.glassnode.com/further-information/metric-guides/mvrv/mvrv-z-score ;
  NUPL (Demeester, Blummer, Lescrauwaet, 2019):
  https://docs.glassnode.com/further-information/metric-guides/unrealized-profit-loss/nupl-net-unrealized-profit-loss
- "Tops come 12-18 months after the halving": CoinGecko,
  https://www.coingecko.com/research/publications/when-bitcoin-all-time-highs (seen through a search summary only).

## Files and how to rerun

All in `research/quant/round8/onchain/`: `PLAN.md` (plan and Amendments), `fetch.py` (downloads), `checks.py` ->
`checks.json` (data checks), `common.py` (signals, rules, engines), `selftest.py` (synthetic checks), `train.py` ->
`train_results.json`, `frozen.json` (fit and freeze), `score.py` -> `results.json` (the single scored run),
`extra.py` -> `extra.json` (descriptive), `report.py` -> `TABLES.md`. Raw downloads were kept outside the repo and
deleted at the end.

```
PY=/home/user/ClaudeBot/.venv/bin/python
export R8ONCHAIN_RAW=<an empty scratch folder>
$PY -I fetch.py "$R8ONCHAIN_RAW"      # about 160 requests at one a second
$PY -I checks.py && $PY -I selftest.py && $PY -I train.py
$PY -I score.py                      # about 30 seconds
$PY -I extra.py && $PY -I report.py
```

Coin Metrics may revise its history, so a later rerun can differ slightly.
