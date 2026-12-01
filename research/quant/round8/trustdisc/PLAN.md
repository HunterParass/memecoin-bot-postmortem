# Crypto trust discounts: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Grayscale-type crypto trusts (and Osprey's bitcoin trust) trade over the counter at a price that can sit
far above or below the value of the coins each share holds. Shareholders cannot redeem, so nothing forces the gap
shut, as with US closed-end funds (round8/cef). Does "each month, hold the trusts with the widest discount to their
coin holdings" make money after costs, against (a) an equal-weight basket of all the trusts, (b) holding the same
coins directly, (c) T-bills for a hedged version, on months not used to choose the rule? And does a trust's discount
predict its next-month return relative to its coins (the discount-narrowing part)?

This is an independent check of round8/cef rule 3's mechanism ("buy what trades furthest below the value of what it
holds; the gap tends to close") in a second asset class. Nothing here touches the memecoin bot, its data or
memecoins; memecoin trusts are excluded.

**Seen before this plan was written (no price was read).** SEC entity search results (trust names, tickers, CIKs);
each candidate trust's filing list on data.sec.gov (form types and dates); the XBRL tag names, the end dates of the
coin-holding facts and the expense ratios in the XBRL company facts; Yahoo's chart files for 15 trust symbols were
downloaded to scratch and only their row counts, first and last dates, split events and exchange codes were printed;
Nasdaq's API: only GBTC's span (it does not serve the OTC symbols); Binance public-data file listings (which months
exist). Anything changed later goes in the Amendments table, with the time and whether it was decided before any of
its data was read.

## 1. Rules for this work

Public keyless sources only, gently (SEC about 1 request a second, Nasdaq at least 2 s apart, Yahoo one request per
symbol with a 5-minute wait after any 429), User-Agent "research-script/1.0" (no name, email or contact). No
accounts, keys, payments, wallets or trades; nothing is built. Raw downloads stay in the scratch folder, are never
committed and are deleted at the end.

## 2. Data

| What | Source |
|---|---|
| Coin per share (holdings) | SEC XBRL company facts (data.sec.gov/api/xbrl/companyfacts): `InvestmentOwnedBalanceContracts` (coins held) and shares outstanding (`SharesOutstanding`, else `CommonStockSharesOutstanding`, else `CommonStockOtherSharesOutstanding`) at the same period end. Quarter-end and year-end anchors, from Dec 31, 2017 (GBTC, ETHE) or later |
| Fee schedule | The same filings' expense ratio (`InvestmentCompanyExpenseRatioIncludingIncentiveFee`), used to check the anchors |
| Listing and conversion dates | data.sec.gov submissions: each trust's 8-A12B (registration on an exchange) and its S-1 / S-3 registration statements for exchange-listed shares |
| Trust prices and volume, daily | Yahoo chart API (one request per symbol; close is split-adjusted; split and cash-distribution events) |
| Coin prices | Binance public data (data.binance.vision): spot 1-hour candles, `<COIN>USDT`; `USDCUSDT` to turn USDT into dollars |
| Perp prices and funding | Binance USD-M futures 1-hour candles and funding-rate files |
| T-bills | US Treasury daily bill rates CSV (13-week coupon equivalent) |
| SPY (comparison only) | Yahoo adjusted close |

## 3. Universe (fixed now)

**Trusts in the study** (single-coin trusts with SEC holdings data and an over-the-counter price history before any
exchange listing):

| Trust | Coin | OTC history on Yahoo (span) | Leaves the universe |
|---|---|---|---|
| GBTC (Grayscale Bitcoin Trust) | BTC | 2015-05 on | 8-A12B filed Jan 4, 2024 |
| ETHE (Grayscale Ethereum Trust) | ETH | 2019-06 on | 8-A12B filed Jul 19, 2024 |
| ETCG (Ethereum Classic) | ETC | 2018-05 on | still OTC |
| BCHG (Bitcoin Cash) | BCH | 2020-08 on | still OTC |
| LTCN (Litecoin) | LTC | 2020-08 on | still OTC |
| HZEN (Horizen) | ZEN | 2021-10 on | still OTC |
| ZCSL (Zcash; Yahoo symbol ZCSH) | ZEC | 2021-10 on | 8-A12B filed Aug 24, 2026 |
| GXLM (Stellar Lumens) | XLM | 2021-10 on | still OTC |
| OBTC (Osprey Bitcoin Trust) | BTC | 2021-02 on | 8-A12B filed Dec 17, 2025 |
| GLNK (Chainlink) | LINK | 2024-07 on | 8-A12B filed Dec 1, 2025 |
| GSOL (Solana) | SOL | 2024-01 on | 8-A12B filed Oct 28, 2025 |
| GTAO (Bittensor) | TAO | 2025-12 on | still OTC |

**Out, by rule:** trusts whose holdings are not in SEC filings (Grayscale's Decentraland, Basic Attention Token,
Livepeer, Filecoin, Near, Stacks trusts and the DeFi fund: they file only Form D and Form 144); multi-coin funds
(GDLC, BITW, DEFG: their holdings change at index rebalances and BITW has held a memecoin); trusts with no OTC price
before their exchange listing (GAVA, GSUI, GXRP); memecoin trusts (blinding).

**Eligible at a decision date d** (all rules and baskets): a trust price on d and on the trading day before (d-1);
at least 63 trading days since its first Yahoo price; median daily traded value (close x volume) over the 63
trading days to d-1 of at least **$50,000**, with a trade on at least 40 of those days; coin per share and the
coin's Binance price available at d-1; P/NAV between 0.1 and 20 (else treated as bad data); d before the trust's
8-A12B filing date.

**Exit before listing.** A trust held at d is sold at the close of the last trading day before its 8-A12B filing date
if that falls inside the holding month; the money earns T-bills to the month end (the rule's portfolio, the basket and
the coin comparison alike). This avoids the in-kind spin-offs some trusts made at listing (ETHE's mini trust) and
keeps the last days of the listing run-up out.

## 4. Definitions

- **Decision date d**: the last trading day of each month (NYSE days, from the trust price files). Trades at d's
  close. Holding month: d to the next decision date d'. Last decision Oct 30, 2026; last holding month ends Nov 30.
- **Coin per share h(t)**: anchors h = coins held / shares outstanding at each XBRL period end, all put on today's
  share basis (an anchor before a split is divided by the split ratio; a split is recognised when consecutive anchors
  differ by a Yahoo-listed split ratio within 2%). Between anchors h is interpolated log-linearly in calendar days
  (exact when the fee is a constant daily accrual). Before the first anchor it is extrapolated back at the stated
  fee (the expense ratio in the earliest filing: h(t) = h(a) / (1 - fee/365)^(days to a)); after the last anchor
  (Sep 30, 2026) forward at the last interval's rate. **Check (before any return):** each interval's implied annual
  decay is compared with the stated fee; any gap over 0.5 points a year is listed in `checks.json` and explained
  (forks, tenders, staking) before use.
- **Coin price at the trust's close**: the close of the Binance 1-hour spot candle that ends at 16:00 New York time,
  divided by USDCUSDT's close of the same hour (from Dec 2018; before that USDT = $1).
- **NAV per share**: NAV(t) = h(t) x coin price at 16:00 New York time on day t.
- **Discount known at d**: D_d = P(d-1) / NAV(d-1) - 1 (negative = discount). Using the day before keeps the
  bid-ask bounce of d's close out of the signal.
- **Trust return** over a holding month: P(d') / P(d) - 1 plus any Yahoo-listed cash distribution in between (taken
  as cash, not reinvested). A trust with no price on d' uses its last close before d'.
- **Coin return** over the same span: the coin's 16:00 New York price at the end over the start.
- **Relative return** (the narrowing part): trust return minus its coin's return over the same span, before costs.
- **Costs (fixed now).** Trusts, each side: the larger of a liquidity floor (median daily traded value over the 63
  days to d-1: at least $5M: 0.10%; $500k-$5M: 0.25%; $50k-$500k: 0.50%) and half the Abdi-Ranaldo (2017) spread
  estimate from daily close, high and low over the same 63 days (capped at 5%), plus 0.10% slippage. Coins on
  Binance spot: 0.10% fee + 0.05% slippage a side. Perps: 0.05% fee + 0.05% slippage a side. Charged on the traded
  amount |target weight - drifted weight| at every rebalance, the first purchase included. No commission, no tax.
- **T-bills**: the 13-week coupon-equivalent rate at d, compounded over the holding month's calendar days.

## 5. The tests (k = 5, fixed now)

**T1. Does the discount predict the next month's relative return?** Pooled over trust-months: the OLS slope of the
relative return (d to d') on D_d (with an intercept). The claim is slope < 0 (a wider discount, a higher return than
the coin). Before costs; it is a relation, not a trade.

**T2. Widest-N vs the basket.** Each month hold the N eligible trusts with the lowest D_d, equal weight (all of them
if fewer than N are eligible). Scored on the monthly net return minus the equal-weight basket of all eligible trusts
(same costs). N is fitted (section 7).

**T3. Any trust with a discount wider than X (fitted) vs its coins.** Each month hold every eligible trust with
D_d <= -X, equal weight; scored on the monthly net return minus holding the same coins in the same weights on
Binance (with spot costs). A month with no such trust holds nothing (0 for both).

**T4. The same with X fixed at 20%.**

**T5. Hedged widest-N.** The T2 rule (same N) among eligible trusts whose coin has a Binance USD-M perp at d. Each
dollar of capital: $0.50 in the trusts, $0.50 posted as margin for a $0.50 short of their coins' perps (1x on the
short), rebalanced monthly; funding received or paid at each funding time; costs on both legs. If a coin's hourly
high inside the month reaches 1.9 x the entry price, that short is treated as liquidated (its margin is lost) and the
trust leg is held to month end unhedged. Scored on the monthly net return minus T-bills.

If T3's fitted X is 20%, T3 and T4 are the same test; the bar stays at k = 5.

## 6. Benchmarks and nulls

- **Equal-weight basket** of all eligible trusts (T2), same monthly rebalance and costs.
- **The same coins on Binance** (T3, T4), same weights, spot costs.
- **T-bills** (T5).
- **Random trusts** (the uncentred check, all trading tests): 2,000 random paths. Each month a path holds the same
  number of trusts as the rule (T2, T5: N or all eligible if fewer; T3, T4: the rule's count that month), drawn at
  random from the same eligible pool (T5: the perp pool), with the same costs; scored the same way as the rule. The
  share of paths whose mean monthly score is at least the rule's.
- **T1's null**: 2,000 rotations: each trust's own series of D is shifted by a random circular offset within its
  eligible months (keeping its level and persistence, breaking its timing); the share of rotations with a slope at
  or below the observed one.
- Reported for information: holding BTC, ETH, SOL, SPY, staking SOL (~5% a year on top of SOL), round8/cef's rule 3,
  the memecoin rule (~-5% a trade).

## 7. Time split, conversions, what is fitted

- **Fit**: decision dates from the first month end with at least 2 eligible trusts (expected Aug or Sep 2018)
  through Dec 29, 2023 (about 64 months). **Test (scored once)**: decision dates Jan 31, 2024 - Oct 30, 2026 (34
  months). About two thirds of the history is used to fit.
- **Conversion-affected trust-months (fixed now, from SEC filing dates, not prices).** A holding month is named by
  the calendar month after its decision date (decision Jun 30 -> holding month July). A trust's holding months from
  the earlier of (a) the month of its first S-1 or S-3 filed for exchange-listed shares (from 2018 on) and (b) six
  months before its 8-A12B month, through its exit; for the trusts in section 3 this means GBTC from Jul 2023, ETHE
  from Jan 2024, GSOL from Apr 2025, OBTC from Jun 2025, GLNK from Jun 2025, BCHG and LTCN from Sep 2025, GXLM from
  Sep 2025, ZCSL from Nov 2025 and GTAO from Dec 2025 (its whole history). **Market-wide event months**: holding
  months containing Jun 15, 2023 (BlackRock's spot bitcoin ETF filing), Aug 29, 2023 (the court ruling in Grayscale
  v. SEC), Jan 10, 2024 (spot bitcoin ETFs approved), May 23, 2024 (spot ether ETF rule changes approved) or
  Sep 17, 2025 (generic listing standards for crypto ETFs approved).
- **"Without conversions"** = the same rule run with conversion-affected trust-months removed from the eligible
  pool (not held, not in the basket, not in the random pool) and the event months dropped from the scored series.
  Trading tests need at least 2 eligible trusts in a month to count it (T3, T4: at least 1).
- **Fitted on the fit period, without conversions, nothing else**: N in {1, 2, 3} for T2 and T5 (the best mean
  monthly net excess of T2 over the basket; ties to the larger N) and X in {10, 15, 20, 25, 30, 40}% for T3 (the best
  mean monthly net excess over the coins, among X with at least 12 trust-months held; ties to the larger X). The
  chosen N and X, the fit results and the eligible counts are committed (`frozen.json`, `fit_results.json`) before
  any test-period return is computed.

## 8. The bar (each test, alpha = 0.05 / 5 = 0.01)

A test passes only if all of these hold on the 34 test months, **both with and without conversions**:
- **P < 0.01**: one-sided, from a centred circular block bootstrap over months (blocks of 3 months, 10,000 draws,
  seed 20261201) of the monthly score (T1: the slope, resampling whole months of trust rows);
- **the uncentred check < 0.01**: fewer than 1% of the 2,000 random paths (T1: rotations) reach the rule's score;
- and the mean score has the claimed sign.

**Power (said now).** 34 test months is little. If a rule's monthly score has a spread of about 8% (likely: trust
discounts move several points a month), the bar needs a true mean of roughly 4% a month (about 60% a year) to pass
4 times in 5. Smaller real edges would usually fail. A fail here does not prove the mechanism wrong.

## 9. What gets reported

- Each trust's discount history: median, 10th and 90th percentiles, range, share of days at a discount, by year
  (all trusts, from Aug 2017 or their first price with coin data).
- The fit period: discount -> next-month relative return (pooled slope, monthly rank correlation, buckets of D).
- The GBTC/ETHE-only version before conversion (hold whichever has the wider discount; each one against its own
  coin when its discount is wider than X): fit period only, for information. Both trusts leave by Jul 2024, so it
  has almost no test months and is not one of the k tests.
- The frozen tests on the test months once, with and without conversions; a-year returns, worst falls, turnover,
  cost drag, by year; dollars on $2,000.
- What a buyer can actually trade (OTC access, spreads), taxes in plain words (no country assumed).
- Comparison with T-bills, BTC, ETH, SOL, SPY, staking SOL, round8/cef rule 3 and the memecoin rule.
- Whether this supports or weakens round8/cef's mechanism. If a test passes: a forward paper-test sketch (proposal
  only).

## 10. Fallbacks (fixed now)

- A trust whose XBRL anchors cannot be put on one share basis (an unexplained jump) is dropped for the span of the
  bad interval, logged in `checks.json`.
- Missing Binance hours: the nearest earlier hourly close within 3 hours; else the trust is not eligible that day.
- One-day P/NAV spikes (a move of more than 25% that reverses the next day, neighbours within 10% of each other) are
  bad prints: that day's discount is treated as missing.
- Yahoo files missing or cut short after retries spread over 3 hours: that trust is dropped and the drop is reported.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 2026 ~03:49 | **Amendment 1 (holdings after listing).** The fee check (`anchors.json`) shows that coin per share jumps after some listings: GBTC's and ETHE's mini-trust spin-offs (Jul 2024), staking by ETHE and GSOL after conversion. Anchors dated on or after a trust's 8-A12B filing date are therefore not used; days up to its exit use the last earlier anchor carried forward at that interval's rate. OBTC's filings state no expense ratio, so a back-extrapolation would use its first interval's rate (none is needed: every trust's first anchor except GBTC's and ETCG's predates its first OTC price). Other flags (ETHE 2018-19 and ETCG 2019 at 0.6-0.7 points a year off the stated fee; HZEN Oct 2021 - Sep 2022 at 2.6 points) are kept as they are: anchors are exact at period ends, and the interpolation error inside a year is at most about 1.3% of NAV | Yes: holdings data only; no price had been read |
| Dec 1, 2026 ~03:52 | **Amendment 2 (perp funding gaps).** Binance's funding-rate files start in Jan 2020 (BTC and ETH perps traded from Sep and Nov 2019), and November 2026's file is not published yet; Binance's live futures API refuses this network (HTTP 451). So: (a) a coin's perp counts for T5 only from the first month its funding file covers; (b) for the part of November 2026 after the last published funding time, each coin's October 2026 average funding per hour is used. This touches only T5's first fit months and its last test month | Yes: only the list of missing files was read; no funding rate or price had been read |
| Dec 1, 2026 ~03:57 | **Amendment 3 (last day's perp prices; USDC gap).** Binance has not yet published the perps' 1-hour file for Nov 30, 2026 (the last holding month's end), and its perp monthly candles start in Jan 2020. For Nov 30 the perp's end price is its Oct 30 price moved by the coin's spot move to Nov 30 16:00 New York (perp and spot differ by hundredths of a percent); the liquidation check uses the perp's hours up to Nov 29. USDCUSDT is missing for Oct 2022 - Feb 2023 (Binance's USDC conversion period): USDT = $1 there, as before Dec 2018 | Yes: only the lists of missing files were read; no price had been read |
| Dec 1, 2026 ~04:06 | **Amendment 4 (data correction found after the score).** While describing GBTC's conversion after the one-time score (04:00), its discount just before listing read -16%, against a known -7% to -8%. Cause: Yahoo (and Nasdaq) scale GBTC's and ETHE's prices before their July 2024 mini-trust spin-offs (each gave away 10% of its coins) down by about 0.90, so both trusts' discounts were about 10 points too wide over their whole histories (returns were unaffected, except ETHE's last month, where the spun-off shares' value was missing). Fix (`--fix`): prices before Jul 30, 2024 (GBTC) and Jul 23, 2024 (ETHE) are divided by f = 0.902, GBTC's measured P/NAV while it traded as an ETF at NAV (Feb - Jul 2024); ETHE's coin per share drops 10% on its ex-date (Jul 18, 2024) and the spun-off value is paid as a distribution that day. Corrected, GBTC's record discount reads -48.8% (Dec 2022) and ETHE's -60.2%, as reported at the time. The fit was re-run (same choices: N = 3, X = 25%) and the test re-scored on the corrected data. Both versions are reported; the verdict is the same (no test passes either way) | **No**: decided after the test was scored |
