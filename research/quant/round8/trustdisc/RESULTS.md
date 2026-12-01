# Crypto trust discounts: results (Dec 1, 2026)

## The answer

1. **No.** None of the 5 frozen tests passed, with or without the conversion months. The main rule (each month, hold
   the 3 crypto trusts furthest below the value of their coins) turned **$2,000 into $1,221** from Jan 2024 to Nov
   2026. Holding all the trusts equally made **$2,649**. T-bills made **$2,257**.
2. **Most of the loss came from 2 months when cheap trusts sat still and expensive ones jumped.** In March 2024 the
   small altcoin trusts' premiums jumped (BCHG from +47% to +227% over its coins; the basket made +106% that month). In October 2025 Zcash rose about
   400%. Without those 2 months, the rule was level with the basket (+0.3% a month). Without conversion months it was
   ahead (+1.1% a month, $4,585 against $3,253), but that is luck-sized (P = 0.17; the bar was 0.01).
3. **The discount predicts the next month only weakly.** Trusts 20-25% or more below their coins beat holding the
   coins by **0.6-1.3% a month**, and by about **0** once conversion months are left out. Not provable (P = 0.13 to
   0.56). The clearer pattern runs the other way: trusts at a 50%+ premium lagged their coins by **5-6% a month**. You
   cannot use that: OTC trusts can't be shorted cheaply.
4. **The big discounts closed by one event, not by themselves.** GBTC went from **-49% (Dec 2022) to -7%** before
   it became an ETF, and tripled (+329%) while bitcoin rose 141%. That was a court case and an SEC approval: you only
   know it in hindsight. Meanwhile ETCG has sat **30-60% below its coins since 2021** without ever closing.
5. **Costs and access are bad for a small account.** The small trusts cost about **1-2% a side** to trade (measured
   from their daily prices), many brokers can't buy US over-the-counter shares at all, and the altcoin trusts fell
   with their coins: the "any trust 25%+ below its coins" rule turned $2,000 into **$508**.

**What it means for the owner.** "Buy what trades below the value of what it holds" did not carry over to crypto
trusts. These trusts have no way to force the gap shut (no buybacks, no activists, no redemptions), so a cheap trust
can stay cheap for years, and the one time the gaps closed was a one-off legal event. This weakens, but does not
undo, the closed-end fund lead (round8/cef): it shows the cheapness alone is not enough; the fund world's levers
(activists, tender offers, liquidations) may be what makes it work there. It has nothing to do with the memecoin bot
(which loses about 5% a trade). Over the same months, holding BTC, SPY or T-bills beat the main version of every rule.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` (question, data, definitions, costs, 5 tests, nulls, split, bar) was committed at 03:44
  UTC on Dec 1, before any price was read. Changes are in its Amendments table (4 of them; the 4th came after the
  score, see Honesty).
- **The trusts.** Every US single-coin crypto trust with its coin holdings in SEC filings and an over-the-counter
  price history before any exchange listing: GBTC and OBTC (bitcoin), ETHE (ether), ETCG (Ethereum Classic), BCHG
  (Bitcoin Cash), LTCN (Litecoin), HZEN (Horizen), ZCSL (Zcash), GXLM (Stellar), GLNK (Chainlink), GSOL (Solana),
  GTAO (Bittensor). Out: trusts that file no holdings with the SEC (Decentraland, Basic Attention Token, Livepeer,
  Filecoin, Near, Stacks), multi-coin funds (GDLC, BITW), trusts with no OTC price before listing (GAVA, GSUI, GXRP)
  and memecoin trusts.
- **Coin per share.** Coins held divided by shares outstanding, from each quarterly and yearly filing (SEC XBRL),
  joined between filings at the steady rate the fee implies (checked: over the periods used, the filings match the
  stated 2-3% fee to within 0.7 points a year, except HZEN in 2021-22 at 2.6 points). Filings after a trust's listing are not used.
- **The discount.** Trust price at yesterday's close divided by (coin per share x the coin's Binance price at
  4 pm New York), minus 1. Trades at today's close; hold one month.
- **Eligible.** At least $50,000 traded a day (median of 3 months), traded on 40 of 63 days, 3 months since the first
  price, not yet listed on an exchange. 2 trusts eligible in 2018-19, 5-9 from 2021. A trust is sold the day before
  it files to list on an exchange.
- **Costs** (fixed in the plan): each side, the larger of a floor by trading volume (0.10%-0.50%) and half the spread
  estimated from daily highs, lows and closes (Abdi and Ranaldo 2017), plus 0.10% slippage. In practice: GBTC and
  ETHE about 0.2-0.3% a side, BCHG, LTCN and OBTC about 0.6%, ETCG about 1.1%, the small trusts (HZEN, ZCSL, GXLM,
  GLNK, GTAO) 1.7-2.1%. Binance: 0.15% a side on spot coins, 0.10% on perps, funding as paid.
- **The 5 tests** (k = 5, so each needs P < 0.01):
  - T1: does the discount predict the trust's next-month return minus its coin's? (slope below 0)
  - T2: the N trusts with the widest discount against the equal-weight basket of all trusts (N fitted: 3).
  - T3: every trust at least X below its coins, against holding those coins (X fitted: 25%).
  - T4: the same with X fixed at 20%.
  - T5: T2 hedged: half the money in the trusts, half as margin for a short of their coins' Binance perps, against
    T-bills.
- **Split.** Fit: decisions Aug 2018 - Dec 2023 (65 months). Test: decisions Jan 2024 - Oct 2026 (34 months), scored
  once at 04:00 UTC after the choices were committed (03:59).
- **Conversions.** "Without conversions" drops each trust from the 6 months before its exchange listing (or from its
  first filing to convert, if earlier: GBTC from Jul 2023, ETHE from Jan 2024, and from mid-to-late 2025 BCHG, LTCN,
  GXLM, ZCSL, OBTC, GLNK, GSOL, GTAO) and drops the months of the big rulings (Jun 15 and Aug 29, 2023; Jan 10 and
  May 23, 2024; Sep 17, 2025).
- **The bar**, on the test months both with and without conversions: P < 0.01 from a block bootstrap over months, AND
  fewer than 1% of 2,000 random picks (same pool, same count, same costs) as good (the uncentred check), AND the
  right sign.
- **Power.** The monthly gap against the basket swung by about 19% (6% without conversions). With 34 months only an
  edge of several percent a month could pass. Smaller real edges would fail.

## Results

### The verdict (test: Jan 31, 2024 - Nov 30, 2026, after costs; corrected data, Amendment 4)

| Test | Version | Months | Rule a year | Comparison a year | Mean monthly gap | P | Random share | $2,000 became | Comparison | Pass? |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 discount -> next month vs coin | with conversions | 34 | | | slope -0.020 | 0.12 | 0.063 | | | no |
| | without | 32 | | | slope -0.025 | 0.085 | 0.14 | | | no |
| T2 3 widest vs basket | with | 34 | -16.0% | +10.4% | -3.87% | 0.88 | 0.80 | $1,221 | $2,649 | no |
| | without | 24 | +51.4% | +27.5% | +1.12% | 0.17 | 0.23 | $4,585 | $3,253 | no |
| T3 25%+ below vs coins | with | 34 | -38.3% | -38.6% | +0.65% | 0.27 | 0.29 | $508 | $502 | no |
| | without | 32 | -46.9% | -43.2% | -0.08% | 0.56 | 0.30 | $369 | $442 | no |
| T4 20%+ below vs coins | with | 34 | -38.2% | -42.8% | +1.27% | 0.13 | 0.23 | $512 | $412 | no |
| | without | 32 | -46.2% | -44.1% | +0.13% | 0.46 | 0.29 | $382 | $425 | no |
| T5 hedged vs T-bills | with | 34 | -2.5% | +4.4% | -0.52% | 0.84 | 0.52 | $1,860 | $2,257 | no |
| | without | 24 | +8.6% | +4.5% | +1.19% | 0.29 | 0.25 | $2,360 | $2,183 | no |

The slope reads: a trust 10 points cheaper did about 0.2-0.3% better than its coin the next month. "Without" versions
cover fewer months (24-32): months with fewer than 2 unaffected trusts and the ruling months are left out.

As first scored (before the price correction, TABLES.md section 3b): the same picture, no test passed; T2 -3.94% a
month (P 0.89), T4 +0.98% (P 0.18), T1 slope -0.020 (P 0.12).

**Where T2's loss came from** (checked after the score, `inspect_fix.json`): two months. Decision Feb 29, 2024: the
basket made +106% in a month (BCHG +317%, LTCN +154%, GXLM +131%, ZCSL +115%: the small trusts' premiums went from
+50-380% to +190-560% while their coins rose 8-86%); the rule (ETCG, OBTC, ETHE) made +16%. Decision Sep 30, 2025:
Zcash rose about 400% in October; ZCSL was in the basket, not the rule. Without these 2 months the rule was +0.34% a
month ahead of the basket. ETCG, the widest every single month, cost the rule money: its discount never closed and
Ethereum Classic fell.

### The fit period (Aug 2018 - Dec 2023, 65 months; corrected data)

| Discount at the decision | Trust-months | Next month vs the coin (mean) | Median |
|---|---|---|---|
| 30% or more below | 87 | +2.4% | +0.9% |
| 20-30% below | 34 | -0.2% | -0.7% |
| 10-20% below | 35 | +1.2% | +1.6% |
| 0-10% below | 28 | -1.3% | 0.0% |
| 0-10% above | 14 | -4.1% | +1.3% |
| 10-50% above | 46 | +4.9% | -0.1% |
| 50% or more above | 54 | -6.5% | -9.3% |

Pooled slope -0.033 (correlation -0.25), but the average month's ranking correlation only -0.09. Most of the
relation is premiums collapsing (LTCN, BCHG and ETHE traded at 2x-20x their coins in 2019-21), not discounts closing.
Without conversion months the 30%-or-more bucket drops to +0.6% a month.

Fit choices: N = 3 (T2 was +1.3% a month over the basket with 3 trusts, 0.0% with 2, -0.2% with 1) and X = 25%
(+0.36% a month over the coins). The fit's T2 lead came largely from avoiding the 2020-21 premium crashes.

**GBTC/ETHE only, before conversion (fit period, information only):** holding whichever of the two was cheaper made
+49% a year against +57% for holding both (Sep 2019 - Dec 2023). Holding GBTC or ETHE only when 20%+ below its coin
beat the coin by +1.6% and +2.1% in the months held. All of this sits in the fit years, and in 2023 it was the
conversion bet itself; both trusts left by July 2024, so there is no unseen test of it.

### Each trust's discount (daily, while over the counter)

| Trust | Years | Median | Range (widest to highest premium) | Days at a discount |
|---|---|---|---|---|
| GBTC | 2017-2024 | +11% | -49% (Dec 2022) to +132% (Aug 2017) | 45% |
| ETHE | 2019-2024 | -10% | -60% (Dec 2022) to +1040% (Jun 2019, first days) | 67% |
| ETCG | 2018-2026 | -34% | -77% (Jan 2023) to +456% (Jun 2019) | 67% |
| BCHG | 2020-2026 | -7% | -60% to +1850% | 61% |
| LTCN | 2020-2026 | -5% | -67% to +1830% | 60% |
| HZEN | 2021-2026 | +31% | -52% to +765% | 28% |
| ZCSL | 2021-2026 | -5% | -55% to +239% | 60% |
| GXLM | 2021-2026 | +30% | -35% to +461% | 21% |
| OBTC | 2021-2025 | -12% | -45% to +238% | 90% |
| GLNK | 2024-2025 | +159% | +6% to +740% | 0% |
| GSOL | 2024-2025 | +91% | -1% to +876% | 0% |
| GTAO | 2025-2026 | +50% | +12% to +270% | 0% |

Year by year (TABLES.md section 1): almost every trust traded at a premium in 2019-21, at deep discounts in the 2022
crash (most were 50-77% below their coins in Dec 2022 - Jan 2023), at huge premiums again in early 2024 (HZEN
+450%, GSOL +558% median for the year), and near or below their coins in 2025-26.

**Did wide discounts narrow?** (month-ends; the same trust 6 and 12 months later, still over the counter)

| Month-ends | Price up against its coins 12 months later | Closer to the coins' value | Median change |
|---|---|---|---|
| All | 35% | 54% | -12 points (premiums shrink) |
| 15% or more below | 65% | 46% | +11 points |
| 30% or more below | 77% | 61% | +15 points |

So wide discounts did tend to shrink over a year (+11 to +15 points), much like closed-end funds (+5.5 points), but
a 2.5% a year fee, 1-2% trading costs and coins that fell about 40% a year in the test swallowed it, and a month is too
short to catch it reliably.

## Against our other options (test months, $2,000 from Jan 31, 2024 to Nov 30, 2026)

| Option | $2,000 became | a year | Worst fall (month ends) |
|---|---|---|---|
| T2: 3 cheapest trusts | $1,221 | -16% | -67% |
| All trusts, equal weight | $2,649 | +10% | -60% |
| T4: trusts 20%+ below their coins | $512 | -38% | -85% |
| T5: hedged trusts (half in trusts, half short perps) | $1,860 | -2.5% | -15% |
| T-bills | $2,257 | +4.4% | 0% |
| BTC | $2,740 | +11.8% | -50% |
| ETH | $1,424 | -11.3% | -64% |
| SOL | $1,442 | -10.9% | -71% |
| Staking SOL (~5% a year on top) | about $1,656 | about -6.5% | as SOL |
| SPY | $3,135 | +17.2% | -8% |
| round8/cef rule 3 (10 cheapest closed-end funds), calendar 2024 - Nov 2026, from its RESULTS.md | about $3,170 | about +17% | |
| The memecoin rule | about -5% a trade | | |

## What it would take in practice ($700 - $2,000, no country assumed)

- **Access.** The trusts trade over the counter (OTCQX). Many brokers, and most outside the US, don't offer US OTC
  shares; those that do often charge an extra OTC fee per trade ($5-$10 is common), which is 2-7% of a $230 position.
- **Spreads.** Measured from daily prices: about 1% each way for ETCG and 1.7-2.1% for the small trusts. A swap costs
  2-4% round trip before any broker fee. The model charged this (about 5% a year for T2).
- **The hedge** needs a second account on a crypto futures exchange (Binance's perps are not open to everyone, US
  residents included), margin on both sides, and moving money between the two each month. Shorts were wiped out once
  (with conversions) to five times (without) in 34 months when a coin nearly doubled inside a month.
- **Time:** once a month, about 30 minutes: look up each trust's coins per share (the sponsor's site or the filings),
  multiply by the coin price at 4 pm New York, compare with the trust's price, trade.
- **Taxes (plain words):** monthly swaps realise gains and losses, which many countries tax as short-term income.
  These trusts pay no dividends (no tax withheld at source) until they convert and start paying out staking rewards.
  Perpetual futures and their funding payments are taxed differently from shares in many places. Some countries tax
  foreign funds under special rules. Check your own.

## Honesty

- **Tried:** 5 tests fixed before any data (k = 5, P < 0.01 each). In the fit period: N in {1, 2, 3} and X in
  {10, 15, 20, 25, 30, 40}%. Nothing else was chosen.
- **When:** plan committed 03:44 UTC; data checks and amendments 1-3 before any price was read for them (holdings,
  missing-file lists); fit committed 03:59 (N = 3, X = 25%); test scored once at 04:00:18 and committed (a5a1eb3)
  before anything else was changed.
- **Changed after the score (Amendment 4):** describing GBTC's conversion showed its discount on Jan 3, 2024 as -16%,
  not the -7% to -8% it was. Yahoo (and Nasdaq) scale GBTC's and ETHE's prices before their July 2024 spin-offs down
  by about 10%, so both trusts looked 10 points cheaper than they were for their whole histories. The fix (divide by
  0.902, GBTC's measured price/NAV while it was an ETF trading at NAV; pay ETHE's spun-off value on its ex-date) puts
  GBTC's record discount at -48.8% and ETHE's at -60.2%, matching reports at the time. The fit was re-run (same N and
  X) and the test re-scored. Both are reported (TABLES.md section 3); the verdict did not change.
- **Looked at after the score:** where T2's loss came from, other N and X on the test months (no other choice would
  have passed: T2 with 1 or 2 trusts lost -7.0% and -2.8% a month against the basket with conversions, -10.9% and
  -1.0% without; T3 at any X was between -0.1% and +1.3% a month), the narrowing
  rates and the benchmarks (`inspect_test.py`, `describe.py`).
- **Bad-data rule that bit:** LTCN traded at more than 20x its coins (a +1,900% premium) on 56 days in Nov 2020 - Feb
  2021. The plan's 0.1-20x bounds (meant to catch scale errors) treated those days as bad data, so LTCN was not
  eligible then (fit period only).
- **Seen before the plan:** only metadata: trust names and SEC filing lists, XBRL tag names and dates, the spans and
  split dates of the Yahoo files, which Binance files exist.

## Limits

- Few trusts (2-9 a month) and 34 test months. The test years were dominated by conversions and by a premium mania in
  small trusts (early 2024), so "without conversions" leaves 24-32 months.
- Trusts whose holdings are not in SEC filings are out, and some of them (Decentraland, Filecoin, Livepeer) had the
  wildest premiums and discounts. Multi-coin funds (GDLC) are out.
- Holdings between quarterly filings are interpolated with the fee (exact at quarter ends; up to about 1% off inside
  a year for HZEN in 2021-22).
- OTC closing prices can be stale in thin names; the volume screen limits but does not remove this. Coin prices are
  Binance USDT prices turned into dollars with USDC (USDT counted as $1 before Dec 2018 and in Oct 2022 - Feb 2023).
- Selling the day before a trust files to list leaves out the last days of each conversion (GBTC: -7% to about 0%).
- Perp funding files start in 2020; November 2026's funding used October's average, and its Nov 30 perp price the
  spot move (Amendments 2-3).
- OBTC's 2024 tender offer (shares bought back near NAV) is not counted; it would have helped OBTC holders slightly.

## Sources

- SEC entity search: https://efts.sec.gov/LATEST/search-index?keysTyped=Grayscale ; filing lists, e.g.
  https://data.sec.gov/submissions/CIK0001588489.json ; XBRL company facts (coins held, shares outstanding, expense
  ratios), e.g. https://data.sec.gov/api/xbrl/companyfacts/CIK0001588489.json ; full-text search for distribution
  notices https://efts.sec.gov/LATEST/search-index?q=%22record%20date%22&ciks=0001725210
- Yahoo chart API (trust prices, splits, payouts; SPY): https://query1.finance.yahoo.com/v8/finance/chart/ETCG?interval=1d&events=split%7Cdiv
- Nasdaq public API (GBTC span check only; it does not serve OTC symbols):
  https://api.nasdaq.com/api/quote/GBTC/historical?assetclass=etf
- Binance public data: https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/ ,
  https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1h/ ,
  https://data.binance.vision/data/futures/um/monthly/fundingRate/BTCUSDT/
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_bill_rates&field_tdr_date_value=2024&page&_format=csv
- Abdi, F. and Ranaldo, A. (2017), "A simple estimation of bid-ask spreads from daily close, high, and low prices",
  Review of Financial Studies 30(12).
- round8/cef (rule 3 by year), round8/leads_sens, round8/review_leads in this repository.

## Files and rerun

In research/quant/round8/trustdisc/: PLAN.md (plan, amendments), RESULTS.md, TABLES.md (all tables), anchors.json
(coin per share from the filings and the fee check), checks.json / checks_fix.json (data checks), fit_results.json,
frozen.json (as scored) and their `_fix` versions, results.json (as scored) and results_fix.json, describe_fix.json,
inspect_fix.json and inspect.json; scripts below. Raw downloads were in the scratch folder and are deleted.

```
P="<repo>/.venv/bin/python -I -B"; R=<scratch>/r8trustdisc     # raw downloads, not committed
$P probe_entities.py $R/probe_sec; $P probe_filings.py $R/sec            # SEC: CIKs, filing lists, XBRL facts
$P fetch_yahoo.py $R/yahoo GBTC ETHE ETCG BCHG LTCN HZEN ZCSH GXLM OBTC GLNK GSOL GTAO
$P fetch_yahoo.py $R/yahoo_spy SPY
$P fetch_binance.py $R spot; $P fetch_binance.py $R perp; $P fetch_binance.py $R funding
$P fetch_tbill.py $R
$P anchors.py $R                       # coin per share + fee check -> anchors.json
$P selftest.py                         # engine checks on made-up numbers
$P prepare.py $R [--fix]               # daily panel + checks(_fix).json
$P fit.py $R [--fix]                   # N, X -> frozen(_fix).json, fit_results(_fix).json
$P test.py $R [--fix]                  # the score -> results(_fix).json
$P describe.py $R --fix; $P inspect_test.py $R [--fix]; $P report.py
```
