# Kalshi CPI markets vs the Cleveland Fed nowcast: plan (written before any market price was read)

Written Dec 1, 2026 ~02:55 UTC. Before writing it I looked only at: Kalshi's series list, fee-change log and API
spec; the study's Kalshi markets **with every price and quote field dropped on receipt** (titles, rules, strikes,
open/close times, volume; outcomes written to a sealed file, unread); the Cleveland Fed nowcast page, FAQ and its
monthly chart file (daily nowcasts and first-release actuals, 2013-2026); the Chicago Fed labor-indicator pages; one
BLS API v1 call. I computed one summary of the fit-period nowcast errors (2013-2024: headline CPI sd 0.152 points,
core 0.159; "no change" forecast sd 0.296 and 0.153). **No Kalshi price, quote, trade or candle has been read.**
Later changes go in the Amendments table (section 11).

## 1. The question

Kalshi lists "Will CPI rise more than t% in <month>?" markets (headline CPI and core CPI, month over month, settled
on the single-decimal figure the BLS publishes). The Cleveland Fed publishes a free daily nowcast of both numbers.
If we turn the nowcast into a probability for each market (using how wrong the nowcast has been in the past) and buy
a side only when that probability beats the price by more than X points after fees, does it make money on releases
that were not used to choose anything?

## 2. Data (public, keyless, gentle; User-Agent "research-script")

| Source | URL | Used for |
|---|---|---|
| Kalshi markets | `https://api.elections.kalshi.com/trade-api/v2/historical/markets?series_ticker=` and `/markets?series_ticker=` | series KXCPI (holds the old CPI-yyMON events too), KXCPICORE (and CPICORE-), strikes, close times, results |
| Kalshi hourly candles | `/historical/markets/{t}/candlesticks` (settled before Oct 1, 2026) and `/series/{s}/markets/{t}/candlesticks`, period 60 | the recorded best YES bid and ask at each decision time |
| Kalshi trades | `/historical/trades?ticker=` and `/markets/trades?ticker=` (`taker_outcome_side`, price, count) | trade confirmation, the price paid, capacity |
| Kalshi fees | https://kalshi.com/docs/kalshi-fee-schedule.pdf ; https://help.kalshi.com/trading/fees ; fee-change log `/series/fee_changes` (no entry for these series: multiplier 1) | section 6 |
| Cleveland Fed nowcast | https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting ; chart file `/-/media/files/webcharts/inflationnowcasting/nowcast_month.json` (robots.txt allows it; one download) | daily nowcasts of headline and core CPI (seasonally adjusted, month over month), and the first-release actual of each month (the FAQ: "we display the first available data release") |
| BLS | `https://api.bls.gov/publicAPI/v1/timeseries/data/` (POST, keyless), CUSR0000SA0, CUSR0000SA0L1E | cross-check of the actuals (latest vintage) |
| T-bills, SPY, BTC, SOL | Treasury daily bill rates CSV; Yahoo chart API (SPY, one call); data.binance.vision daily closes | the comparison table only |

Kalshi's historical endpoints cost 50 of a 600-a-minute budget: one call every 6 s (other studies share the
network); other Kalshi calls every 2 s. Raw downloads live in the scratch folder (one new folder a source), are never
committed and are deleted at the end.

**Blinding:** nothing about pump.fun, memecoins or the owner's bot is touched. The listing script drops any market
whose title or ticker mentions a coin, token or crypto word, or AI models (none expected in these series).

## 3. Releases, the split, exclusions

- **A release** = one month's CPI report, for one series (headline or core). Kalshi event `KXCPI-yyMON` /
  `CPI-yyMON` (headline, first one June 2021) and `KXCPICORE-yyMON` / `CPICORE-yyMON` (core, first June 2022), all
  markets of every event of that series and month.
- **Scheduled release day R:** the date (New York time) of the event's market close; if the markets closed after
  12:00 New York time (2021 events closed the evening before), R is the next day. R matches the Cleveland Fed's
  release marker for every month except Sep 2025, which the BLS published late (Oct 24) after Kalshi's scheduled
  day (Oct 15): R = Oct 15 (when trading stopped); its payout is the late release.
- **Excluded (decided now):** Oct 2025 (never published) and Nov 2025 (no October index, so no ordinary one-month
  change; Kalshi's settlement rule and the nowcast's target may differ). Any market whose close time is before a
  decision time is not tradable at it (this drops the duplicate core event for Dec 2025 that closed on Dec 29).
- **Split:** fit = releases with R before **2025-01-01**; test = R from 2025-01-01 to 2026-11-30. Headline: 42 fit
  releases (Jul 2021 - Dec 2024; the first ten have 1-4 markets each) and **21 test releases** (Jan 2025 - Nov 2026).
  Core: 30 fit (Jul 2022 - Dec 2024), **21 test**. 2025-01-01 is ~2/3 of the way through Kalshi's CPI history. **21 test releases is
  few**: a real but small edge cannot be told from luck in so few, and the report says so.

## 4. Definitions

- **Decision times:** DB (day before) = 15:00 New York time on R - 1 day; MO (morning of) = 08:00 New York time on R
  (the markets close at 08:25-08:29; the BLS publishes at 08:30). 2021 events closed the evening before R: they have
  no MO decision.
- **The nowcast known at decision time T:** the Cleveland Fed's latest daily value whose date is before T's date,
  or equal to it when T is 11:00 New York time or later (the nowcast updates around 10:00 each business day). For
  the error fit, the nowcast is the one dated the last day before the BLS release.
- **The error distribution:** e = A - N, with A = the first-release actual (the chart's "Actual", unrounded, %) and
  N = the nowcast on the last day before the BLS release, for every month with a BLS release before 2025-01-01
  (2013-08 to 2024-11: 136 months), separately for headline and core. Nothing from the test period enters it.
- **Market probabilities:** a market "above t" pays YES when the published single-decimal change is above t, i.e.
  when the unrounded change A >= t + 0.05. The model: P(YES) = mean over fit errors e_i of
  Phi((N + e_i - t - 0.05) / h), a normal-kernel smoothing of the fit errors with Silverman's bandwidth
  h = 1.06 x sd(e) x n^(-1/5). P(NO) = 1 - P(YES). (Strike from `floor_strike`, else from the "Above t%" title.)
- **Sides:** each market has two sides, YES ("above t") and NO ("t or below"); each is a "bracket" the rule may buy.
- **Price at decision time T (trade-confirmed):**
  1. The quote: Kalshi's recorded best ask for the side at T: the last hourly candle ending at or before T (within
     6 hours): YES ask = the candle's closing `yes_ask`; NO ask = 1 - closing `yes_bid`. No quote, a YES ask of $1
     or more, or a YES bid of $0 -> the side is not tradable.
  2. Confirmation: Kalshi's public trade record shows at least one trade in that market in [T - 60 min, T] in which
     the taker took that side (`taker_outcome_side`). No such trade -> not tradable. (Never a midpoint, never an
     unconfirmed quote.)
  3. **Price paid p = max(the quote, the price of the last such trade).**
  4. Eligible only if 0.05 <= p <= 0.95 and the YES spread at T (ask - bid) is at most 10 cents.
- **Fee** f(p): section 6. **Edge** = P(side) - p - f(p).
- **The rule:** at T, buy every eligible side whose edge > X (at most one side a market can qualify, since the two
  asks add to at least $1). **Stake:** $1 of cost per bet (1 / (p + f) contracts). Held to settlement.
- **Payout:** $1 a contract if the side wins by Kalshi's result; a void or any other result refunds the cost.
  pnl = payout x contracts - 1.
- **Return per dollar staked** R = sum(pnl) / number of bets (= per dollar, since each bet costs $1).
- **Capacity:** for each bet, the contracts takers actually bought on that side at a price <= p in [T - 60 min, T],
  in dollars at p.

## 5. The variants (k = 4, frozen now)

| Variant | Series | Decision | X |
|---|---|---|---|
| V1 (headline) | headline CPI | DB 15:00 the day before | 5 points |
| V2 | core CPI | DB | 5 points |
| V3 | headline CPI | MO 08:00 release morning | 5 points |
| V4 | headline CPI | DB | fitted: the X in {0, 1, ..., 20} points with the best fit-period R among those with >= 20 fit bets (ties: the smaller X; none: 5) |

**Unemployment rate: dropped.** The only keyless model forecast found is the Chicago Fed's Real-Time Unemployment
Rate Forecast, which started in Sep 2025 (~13 releases since, one skipped by the shutdown) and whose pages offer no
downloadable archive of past forecasts; consensus figures (Bloomberg, Reuters, Briefing) are not keyless. Too few
releases to fit an error distribution and test it. Fed-rate decisions: CME FedWatch and futures history need an
account or a paid feed, so they are out too. Payrolls: same as unemployment (no keyless forecast archive).

## 6. Costs (fixed now)

- **Kalshi taker fee:** round up to the cent of 0.07 x C x P x (1 - P) per order, C contracts at price P (fee
  schedule above; multiplier 1: no entry for KXCPI/KXCPICORE in the fee-change log), applied to a 100-contract
  order (at most 1 cent a 100 contracts of rounding); no settlement fee. The same formula is used for 2021-2022 (the
  earliest schedule may have differed; stated as a limit).
- **Spread rule:** we always pay the ask (never the midpoint), never less than the last trade on that side in the
  hour, and skip markets whose spread is wider than 10 cents.
- **Not counted:** deposits, withdrawals, taxes; Kalshi's interest on balances.

## 7. The bar and the nulls

- **P:** 10,000 bootstrap resamples of the **test releases** (with replacement; seed 20261201); R* recomputed
  pooled; P = share with R* <= 0. A 90% interval is shown.
- **Random-bracket null (path-dependent, uncentred):** for each test release where the variant bets n sides at T,
  draw n eligible sides at random (distinct markets) from all eligible sides at the same T, at their own prices,
  $1 each; pooled R over releases; 10,000 draws. Its position = the share of random draws with R >= the variant's R.
- **The bar (each variant):** on the test releases, R > 0 with P < 0.05 / 4 = **0.0125**, AND the random-bracket
  position < 0.0125, AND at least 10 test bets over at least 5 releases.
- **No-change placebo (reported, not part of the bar):** the same rule with N replaced by last month's first-release
  actual (known before the release), its own fit-period error distribution, same X. If the placebo does as well,
  the nowcast is not the source of any edge.
- Also shown: "buy every eligible side" (what an average taker earns on these markets).

## 8. Order of work

1. Commit this plan. 2. Download candles and trades for the **fit releases only**. 3. Score the fit period (V1-V4,
the placebo, calibration), choose V4's X, commit those choices and the fit results. 4. Only then download the test
releases' candles and trades and score the test period once. 5. Sensitivities (reported, not judged): Gaussian
errors instead of the kernel; errors from 2021-2024 only; price = the quote alone (no max with the last trade).

## 9. What gets reported

The answer for a beginner; calibration of Kalshi's trade-confirmed prices vs outcomes and vs the nowcast's
probabilities (by price bin, Brier scores, fit and test); each test release's bets and result; V1-V4 (bets, R, 90%
interval, P, random-bracket position, pass/fail) on fit and test; the placebo; capacity at real volumes; a $2,000 and
a $700 account run through the test releases (each bet at most 10% of the account and at most its capacity) against
T-bills, holding SPY/BTC/SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade); what it takes in
practice (accounts, who may use Kalshi, in general terms); a forward paper test only if a variant passes.

## 10. Honesty notes fixed in advance

The Cleveland Fed's archived daily values are taken as what was published that day (its FAQ and its 2023 Economic
Commentary describe them as real-time); I cannot check that they were never recomputed. Hourly candles cannot show
the book between hours; the trade confirmation and the "never below the last trade" rule are the guards. Kalshi's
historical depth is unknown: capacity is what takers really bought in the hour before. 21 test releases a series.

## 11. Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| - | None. The plan was run as written. | - | - |

Notes (not changes to the method): (1) the first download stored the candles' prices divided by 100 (the historical
endpoint's `close` is already in dollars); spotted on the first 7 markets, the files were deleted and downloaded
again before anything was scored (Dec 1 ~03:05). (2) After the test was scored, the bet labels in the per-release
table were fixed (negative strikes showed without their sign) and both periods were re-run: every number came out
identical.
