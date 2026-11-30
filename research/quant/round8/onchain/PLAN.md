# On-chain valuation signals for BTC: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Do the on-chain valuation signals Bitcoin investors quote most (MVRV, the realized price, the Puell
multiple, the 4-year halving cycle), used as simple long-only rules (fully in, partly in, or in T-bills), beat
holding BTC and plain weekly dollar-cost averaging (DCA), on return AND on risk, on years not used to choose them?
The claim tested: "buy when BTC trades near or below its realized price, take profit when MVRV is extreme".

Written at 20:17 UTC, before any metric or price history was downloaded. Probing which sources answer showed only
metadata: Coin Metrics' community catalog for BTC (metric names and date ranges, listed below); a one-day request
for `CapRealUSD` was refused ("not available with supplied credentials"); FRED refused the connection (as in earlier
rounds); Yahoo's chart API answered on `query1` (429 on `query2`); the US Treasury's daily bill-rate CSV answered;
data.binance.vision answered. **No metric value, price or return had been read.** Anything changed later goes in the
Amendments table at the end, with the time and whether it was decided before any of its data was read.

Nothing is traded. No account, key or login is used. Memecoins and the owner's bot are left out entirely.

## 1. Data (public, keyless, about one request a second, User-Agent "research-script")

| What | Source and exact metric | Span |
|---|---|---|
| BTC daily price | Coin Metrics community API `PriceUSD` (`community-api.coinmetrics.io/v4/timeseries/asset-metrics`, `assets=btc`, `frequency=1d`) | 2010-07-18 to 2026-11-29 |
| Market cap, MVRV | `CapMrktCurUSD`, `CapMVRVCur` (MVRV = market cap / realized cap, as Coin Metrics computes it) | 2010-07-18 on |
| Supply | `SplyCur` | 2009 on |
| Daily issuance in dollars (Puell) | `IssTotUSD` (new coins issued that day, in USD; fees not included, as in Puell's definition) | 2010-07-18 on |
| When each day's data was complete | `AssetEODCompletionTime` (to check that "final the next day" holds) | 2009 on |
| SOL price (comparison only) | Coin Metrics `PriceUSD`, `assets=sol` (Binance SOLUSDT daily if it is not on the community tier) | 2020 on |
| BTC price cross-check | Binance spot BTCUSDT daily klines, `data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/` | 2017-08 on |
| T-bills | Yahoo `^IRX` (13-week T-bill discount rate, daily), primary; US Treasury "Daily Treasury Bill Rates" CSV (`home.treasury.gov`, 13-week bank discount), check and fallback | 2010 on |

**`CapRealUSD` (realized cap) is not on the keyless tier.** It is derived exactly from two community metrics:
realized cap = `CapMrktCurUSD / CapMVRVCur`, and **realized price = realized cap / `SplyCur`** (= `PriceUSD /
CapMVRVCur` when market cap = price x supply, checked below). Every variant can therefore be tested; none is dropped.

Derived signals (UTC day d; Coin Metrics' daily values describe day d):
- **MVRV(d)** = `CapMVRVCur(d)`.
- **Realized price RP(d)** = `CapMrktCurUSD(d) / CapMVRVCur(d) / SplyCur(d)`; price / RP = MVRV.
- **NUPL(d)** = 1 - 1/MVRV(d) (Glassnode's (market cap - realized cap) / market cap; a monotone transform of MVRV,
  so NUPL rules are MVRV rules: NUPL 0 = MVRV 1, NUPL 0.75 = MVRV 4). Descriptive only.
- **MVRV Z-score(d)** = (market cap - realized cap) / the standard deviation of market cap over all days up to d
  (expanding, so only past data). Descriptive only.
- **Puell(d)** = `IssTotUSD(d)` / the mean of `IssTotUSD` over the 365 days d-364..d (defined from 2011-07-17).
- **Halving dates** (blocks 210,000 / 420,000 / 630,000 / 840,000): 2012-11-28, 2016-07-09, 2020-05-11, 2024-04-20
  (UTC). The next one (block 1,050,000) is expected in 2028, after the data.

**Timing (no look-ahead).** On-chain metrics for day d are final the next day. A trade made at the close of day t
(Coin Metrics' price for day t; the alignment is checked against Binance) uses metrics up to day t-1 only. So a
lump rule's position over day t's return (close t-1 to close t) is set by metrics up to day t-2. The halving rule
enters at the close of the halving day. Values are today's vintage of Coin Metrics' history (later revisions of the
method cannot be undone; a stated limit).

**T-bills.** Cash earns the 13-week T-bill: the previous day's `^IRX` discount rate d (in %) turned into a
bond-equivalent yield y = 365 d / (36000 - 91 d), accrued over calendar days, (1 + y)^(days/365) - 1. The same
conversion as round 8's leverage study.

**Checks before any return (written to `checks.json`; prices and metrics only, no return):** row counts and gaps;
which Binance price (the day's open or close) Coin Metrics' `PriceUSD(d)` matches; `CapMrktCurUSD / (PriceUSD x
SplyCur)`; `AssetEODCompletionTime(d)` against the close of d+1 (the trade time that uses day d's metrics); `^IRX`
against the Treasury's 13-week rate. **Data rules fixed now:** (a) if `PriceUSD(d)` and the matching Binance price
differ by more than 1% on more than 1% of common days, stop and find out why (an amendment); (b) if a metric's day d
was completed after 00:00 UTC of d+2 on more than 5% of days, the lag becomes one day longer for every rule (metrics
up to day t-2 for a trade at the close of t); (c) if `^IRX` and the Treasury rate differ by more than 0.25 points on
more than 2% of common days, use the Treasury rate; (d) a missing day's price or metric is carried forward from the
last day (counted in `checks.json`).

## 2. Time split

- **Fit period: 2011-01-01 to 2020-11-30.** The commonly quoted levels are used as published (cited below), not
  re-fitted: they were themselves read off the 2011-2018 history by the people who published them in 2018-2019, so
  the whole scored period comes after publication. Only one choice is fitted, variant 3's "near the realized price"
  factor, by `train.py`, which cuts every series at 2020-12-01 before computing anything and writes `frozen.json`.
  `frozen.json` is committed before any scored number exists.
- **Scored period, computed once:** daily returns from the close of 2020-11-30 to the close of 2026-11-29 (2,190
  days; 72 calendar months, Dec 2020 - Nov 2026, the last one a day short). DCA buys every 7 days from
  2020-12-01 to 2026-11-24 (313 buys). This is about one and a half cycles: the 2020-2024 halving cycle from its
  first bull run on, and the 2024 cycle so far.
- **Each cycle separately (descriptive, no verdict):** C0 2010-07-18 to 2012-11-28 (MVRV only; Puell from
  2011-07-17), C1 2012-11-28 to 2016-07-09, C2 2016-07-09 to 2020-05-11, C3 2020-05-11 to 2024-04-20, C4 2024-04-20
  to 2026-11-29 (unfinished). Lump rules carry their state from the full history; each cycle's DCA starts afresh.
- **How little data this is:** four finished halving cycles in all, of which the scored period holds about one and a
  half. A rule that switches a few times in six years gives a handful of independent bets. Even a real edge could
  not be told from luck with this much data unless it were huge, and RESULTS.md must say so plainly.

## 3. The variants (k = 5; all can pass)

Positions are 1 (all in BTC) or 0 (all in T-bills) for the lump-sum rules on $2,000; the DCA rules put $100 in every
7 days. "State machine" means: the position changes only when a level is crossed and otherwise stays as it was; the
state is run over the whole history from 2010-07-18 (starting in T-bills), so the position on Dec 1, 2020 comes from
data before it.

1. **MVRV bands (lump sum).** In BTC from the first day MVRV < 1; in T-bills from the first day MVRV > 3.5; else
   unchanged. Levels as quoted by Glassnode's MVRV guide ("MVRV trading < 1 has historically signalled bear market
   bottoms"; "Extreme values (historically > 3.5) are bearish signals, indicative of potential cycle tops"; metric
   created by Murad Mahmudov and David Puell, Oct 2018). Others quote 3.7 for the top (CryptoQuant): shown alongside
   without a verdict.
2. **MVRV-scaled DCA ($100 a week).** Every 7 days $100 arrives in a T-bill cash pot; the rule buys BTC for
   m x $100, capped at the cash in the pot, with m from the last known MVRV: **3 below 1; 2 from 1 to 1.5; 1 from
   1.5 to 2.5; 0.5 from 2.5 to 3.5; 0 above 3.5** (round levels around the quoted 1 and 3.5, fixed now, not fitted).
   It never sells. The pot earns T-bills.
3. **Realized-price floor DCA ($100 a week).** Every 7 days $100 goes to the cash pot; if the last known price is
   below X x the realized price (MVRV < X), the whole pot buys BTC; otherwise it waits. Never sells. **X is chosen
   among {1.0, 1.1, 1.2}** on the fit period: for each 4-year window starting on the 1st of each month from
   Jan 2011 to Nov 2016 (71 windows, all ending by Nov 30, 2020), the end value of the floor DCA divided by plain
   DCA's (same buy days); the X with the highest median ratio wins; within 0.01 of the best, the lower X wins.
   Shown without a verdict: the $2,000 version (wait in T-bills until the first floor day, then buy and hold).
4. **Puell multiple bands (lump sum).** State machine: in BTC from the first day Puell < 0.5; in T-bills from the
   first day Puell > 4; else unchanged. Levels as quoted by Glassnode's Puell guide ("values greater than 4.0 have
   historically signalled macro market tops"; "macro bottoms have been established at Puell Multiples less than
   0.5"; coined by David Puell, Mar 2019).
5. **Halving cycle (lump sum).** In BTC from the close of each halving day until the close of the same calendar day
   18 months later (2021-11-11 and 2025-10-20 in the scored period); in T-bills otherwise. The commonly quoted
   "cycle tops come 12-18 months after the halving" (e.g. CoinGecko's study of BTC all-time highs). Shown alongside
   without a verdict: 12 and 24 months.

## 4. Costs (fixed now)

- **0.10% fee plus 0.05% slippage a side = 0.15% of every dollar traded** (each switch in or out; each DCA buy).
- Holding pays one buy at the start; final values are taken before any final sale, for every strategy alike.
- No tax, no withdrawal fee, no minimum order size (a stated simplification; a $33-$300 buy is allowed).

## 5. Benchmarks and nulls

- **Holding BTC:** $2,000 at the close of 2020-11-30 (lump rules). For the $100-a-week rules, "holding" means
  buying each $100 as it arrives, which is plain DCA.
- **Plain weekly DCA with the same total money:** lump rules: $2,000 sits in T-bills and $2,000/313 moves into BTC
  on each of the 313 buy days. DCA rules: $100 bought on each of the 313 buy days ($31,300 in all).
- **Random timing (10,000 draws):** lump rules: random positions with the same starting position, the same number of
  in-spells and out-spells (so the same number of switches) and the same total days in BTC: the in-days are split
  into the rule's number of in-spells by a uniformly random composition, the same for the out-days, alternating as in
  the rule. Variant 2: the rule's spells of equal multiplier in a random order, each multiplier's total weeks split
  by a random composition over its spells (adjacent equal spells may merge). Variant 3: as the lump rules, on the
  weekly grid (floor weeks and other weeks).
- Shown for comparison, not as a bar: holding SOL, staking SOL (about 5% a year), the memecoin rule (about -5% a
  trade, from the project's earlier results; no bot data is opened).

## 6. The bar (fixed now)

k = 5, level **P < 0.05 / 5 = 0.01**, each one-sided, on the scored period.

- **Return:** lump rules: CAGR from the daily values. DCA rules: the end value on the same $31,300 (the log ratio
  to plain DCA; the money-weighted yearly return is also shown).
- **Sharpe:** daily returns minus the T-bill return, mean / standard deviation x sqrt(365). For the DCA rules, the
  daily return of the pot plus coins, not counting new money (time-weighted).
- **P_boot:** a paired circular block bootstrap over months: blocks of 3 consecutive calendar months (24 blocks per
  resample, 10,000 resamples) with their daily BTC return, T-bill return and every strategy's position or multiplier
  for that day; DCA rules are re-run on each resampled path with a buy every 7 days. Centred on the observed
  difference d: `P = (1 + #{d* - d >= d}) / 10,001`.
- **P_rand:** the share of the 10,000 random timings whose return, and separately whose Sharpe, is at least the
  rule's: `(1 + #) / 10,001`.
- **A lump rule passes** when its CAGR AND Sharpe beat holding BTC with P_boot < 0.01, AND beat the same-money DCA
  with P_boot < 0.01, AND beat random timing with P_rand < 0.01. **A DCA rule passes** when its end value AND Sharpe
  beat plain DCA with P_boot < 0.01 AND beat random timing with P_rand < 0.01. A rule that never switches in the
  scored period equals its benchmark and fails.

## 7. What gets reported (RESULTS.md, TABLES.md)

For every strategy on the scored period: end value of $2,000 (DCA rules: of $100 a week, $31,300 in all), yearly
return, Sharpe, worst drawdown (% and dollars; DCA rules: the time-weighted drawdown and the worst paper loss on the
money put in), months mostly in T-bills, trades a year, P_boot and P_rand. Each cycle separately and the fit
period, in-sample. Each signal (MVRV, Z-score, NUPL, price / realized price, Puell) at each cycle's top and bottom,
found mechanically: the top = the highest close from the halving to 24 months after (C0: the highest close before
the first halving); the bottom = the lowest close from that top to the next halving (C4: so far). The highest and
lowest MVRV, Z-score and Puell in each cycle, and whether the quoted levels (MVRV 3.5 and 3.7, Z-score 7, NUPL 0.75,
Puell 4; MVRV 1, Puell 0.5) were reached. The comparison with holding BTC and SOL, staking SOL and the memecoin rule;
what it would take in practice with $700-$2,000. If something passes, a forward paper test is sketched (proposed
only, nothing built).

## 8. Order of work and commits

1. This plan (commit). 2. `fetch.py` downloads; `checks.py` writes `checks.json` (prices and metrics only; commit).
3. `selftest.py`: positions, timing, costs, DCA pots, the random compositions and the bootstrap on synthetic data.
4. `train.py` (fit period only) writes `train_results.json` and `frozen.json` (commit before scoring).
5. `score.py` runs once and writes `results.json`; `report.py` makes `TABLES.md` (commit with RESULTS.md).

**Known before starting, from general knowledge (not from this data):** BTC's rough path: tops near $1,100 (late
2013), $19,000 (Dec 2017), $64,000 and $69,000 (Apr and Nov 2021), lows near $3,200 (Dec 2018) and $15,500
(Nov 2022), new highs above $100,000 from Dec 2024. MVRV was below 1 for months in 2022 and its cycle peaks are
widely said to have fallen each cycle (the brief says so too). While searching for a citation of the "12-18 months
after the halving" claim (20:15 UTC), a search result said BTC peaked near $126,000 in October 2025, about 18 months
after the April 2024 halving, then fell more than 30%. The researcher's general knowledge of BTC's path is a real
limit: the scored years are not blind to it. That is why the levels are the published ones, fixed here, and the one
fitted choice is made mechanically on 2011-2020. Read before this plan: the "The answer" sections of round 6's
trend and altcoin-momentum studies and round 8's positioning, leverage, factors and kimchi studies (none used
on-chain valuation metrics), and round 8's kimchi plan (for the format).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 20:22 | While checking the raw files' formats, `unzip -p ... \| head -2` printed the first line of two Binance files: Aug 17, 2017 and **Nov 1, 2026 (BTC's open about $77,600, close about $78,400)**. A price level inside the scored period, seen before any return was computed. Lesson applied: no more data lines printed; only counts and shares. | Seen by accident; no rule or level depends on it (all were fixed in the plan above at 20:17). |
| Nov 30, 20:26 | **Data rule (a) tripped and explained.** Coin Metrics' `PriceUSD(d)` matches Binance's close of d (median gap 0.13%; against the open of d 1.48%), but differs by more than 1% on 5.3% of the 3,392 common days (2017-2026). By year: 31% (2017), 22% (2018), 10% (2019), then 0-1.6% from 2020 on (0.59% in the scored period). Cause: Binance prices are in USDT, which traded off its dollar peg in 2017-2019, and Binance's BTCUSDT market was thin in 2017. With Binance's prices turned into dollars by Coin Metrics' USDT `PriceUSD` (downloaded for this check only, `fetch.py usdt`), 2018 falls to 4.9% and 2019 to 2.2%. The days left after 2020 are crash days (e.g. Mar 12, 2020; May 19, 2021; Nov 9, 2022). **No change:** Coin Metrics' `PriceUSD` stays the only price used; Binance is a check. | Yes: only prices were compared with each other; no return or signal level had been computed. |
| Nov 30, 20:26 | Other checks passed: market cap = price x supply exactly; no missing day in any metric after its first value; Coin Metrics' day d was complete a median 3-5 hours after the day ended in 2022-2026 and later than the close of d+1 on only 0.39% of days since 2022, so data rule (b) did not trip (the 1-day lag stands); `^IRX` and the Treasury's 13-week rate differ by more than 0.25 points on 0.02% of days (rule (c) not tripped; `^IRX` used). SOL's Coin Metrics price exists from 2020-04-10. | Yes. |
| Nov 30, 20:29 | `train.py` (fit period only) chose **X = 1.1** for variant 3 (median end value against plain DCA over 71 four-year windows: 0.595 at 1.0, 0.627 at 1.1, 0.600 at 1.2). In-sample, the floor DCA ended below plain DCA in all 71 windows. Frozen in `frozen.json` with every other choice (commit 42437a0). | Yes: fit-period data only. |
| Nov 30, 20:32 | `score.py` was debugged with `--dry`: the same code on fit-period data only (data cut at 2020-11-30; a pretend scored window Dec 2014 - Nov 2020; 400 resamples; output kept in the scratch folder). It showed, in-sample, that the MVRV sell level matters enormously: 3.5 sold in June 2017 (at about $2,700), 3.7 in December 2017 (about $17,000). No frozen choice was changed. Details fixed before the scored run: (1) "trades" count the first buy; (2) variant 3's $2,000 version uses the lump rules' timing (MVRV up to day t-2 sets day t; MVRV known at the start counts); (3) the DCA bootstrap pads resampled paths of unequal length with empty days (no return, no buy, left out of the Sharpe); (4) C0's highest/lowest signal values and level counts start in 2011 (in 2010 the realized cap is tiny and MVRV starts near 146); (5) BTC's yearly return without its 5, 10 and 20 best days is shown as context. | Yes: fit-period data only; nothing from Dec 2020 on had been computed. |
| Nov 30, 20:33 (scored run 20:33:14-20:33:41) | The single scored run of `score.py` (commit 6d4dd1e's code, unchanged). 0 of 5 passed. | - |
| Nov 30, 20:34-20:38 | `extra.py` adds descriptive numbers only, no test or verdict: today's signal values, start and end prices (BTC, SOL), the floor DCA's buy weeks, MVRV's days at 3.5 and below 1-1.2 by year, the 2021 tops, calendar-year returns of the lump rules, and the years of data a gap like rules 1's and 5's would need. `report.py` builds `TABLES.md` (display fixes only: negative dollars, a missing Sharpe shown as "-"). | No: added after the results were seen; descriptive only. |
| Nov 30, 20:38 | **A method flaw noticed after the run:** for the two DCA rules with a cash pot, the month-block bootstrap re-runs the pot on months in a shuffled order, which breaks the "save while MVRV is high, spend when it is low later" order the rule's gain depends on; the resampled differences are then not centred on the observed one, so the end-value P is too small (rule 2: 0.0001). No verdict depends on it: rule 2 fails on Sharpe (P 0.92) and rule 3 on Sharpe and random timing. Said plainly in RESULTS.md and TABLES.md; the random-timing P is the fairer end-value test. | No: found after the results. |
