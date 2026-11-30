# Price drift around Binance funding times (BTC, ETH, SOL): results

## The answer

1. **No.** None of the 5 frozen tests passed on the 3 test years (Dec 2023 - Nov 2026). The rules chosen on
   2020-2023 only trade when funding is extreme, and that almost stopped: the BTC rule traded **0 times** in 3 years,
   the ETH+SOL rule **27 times** (net **-0.12%** a trade). "Buy the bounce after funding" on BTC turned $2,000 into
   **$1,937**.
2. **The pattern is real but tiny.** When funding was high (0.03% or more per 8 hours), the price jumped
   **0.05-0.09%** in the first minute after the funding time in the test years (a bit more in 2020-2023), on all 3
   coins. Trading nearly doubled in that minute. On $2,000 that jump is worth about **$1-2**. A round trip costs
   **$2.80** on the perpetual and **$4.80** on spot.
3. **The jump just pays back the funding fee.** To catch it on the perpetual you must hold it at the funding time,
   and then you pay the fee: about 0.04% against a 0.06% jump (BTC, test years). Even at the cheapest maker fees that
   lost about **0.02% a trade** on BTC and ETH (a check done after the results, not a test).
4. **High funding has disappeared.** BTC funding was at 0.03% or more at **330** funding times in 2021, **74** in 2024
   and **zero** in 2025-2026 (ETH and SOL: the same pattern). So even a cheaper version would have had nothing to
   trade in 2025-2026.
5. **Holding still won:** $2,000 in BTC became **$3,174** over the 3 test years, SOL **$2,402** (more if staked, ~5%
   a year). The best rule here ended at **$2,029** (the "stock-market open" placebo: 16 trades, P 0.24, luck).

**What it means for the owner:** funding time is a real scheduled event. Traders do close before it and reopen after
it. But the price move it causes is a few hundredths of a percent, and the market keeps it about equal to the fee you
would pay to catch it. With normal fees nobody small can profit from it. This is one more test with nothing that beats
holding BTC (or staked SOL) after costs.

**Next action for you: none.**

---

## How it was done

- **Question:** is there a predictable drift in the 60 minutes before and after each Binance USD-M funding settlement
  (00:00, 08:00, 16:00 UTC) on BTC, ETH and SOL, spot and perpetual, depending on the funding rate known before the
  trade, and is it big enough to trade after costs on years not used to choose the rule?
- **Plan first:** PLAN.md was committed at 21:47 UTC on Nov 30, 2026 (e7ee4f8), before any price, premium or funding
  value was downloaded. The fit-period choices were frozen in frozen.json and committed at 22:11 (2e8a9f0) before any
  scored event was computed. Changes are in PLAN.md's Amendments table.
- **Data (public, keyless, data.binance.vision):** 1-minute spot and perpetual candles and the perpetuals' 1-minute
  premium index (Jan 2020 - Nov 29, 2026; SOL from Sep 2020), and every funding settlement from Binance's files. No
  minute was missing on the BTC or ETH perpetual; under 1.4% of premium minutes were missing in any year. BTC and ETH
  always settled every 8 hours; SOL settled every 2-4 hours during the FTX crash (Nov 9-18, 2022).
- **The funding signal known before the trade:** the plan was to rebuild Binance's "predicted" rate from the premium
  index up to the entry minute. That rebuild passed its check for ETH but failed for BTC and SOL (it ignores the
  funding cap, and the few capped settlements in 2020-2022 broke the correlation), so, as planned, BTC and SOL used
  the last settled rate (8 hours old). Both versions are reported for all coins as sensitivities; neither changes the
  answer.
- **Costs fixed in advance:** perpetual 0.05% a side + 0.02% slippage (0.14% a round trip); spot 0.10% a side + 0.02%
  (0.24%). Maker version (sensitivity only): perpetual 0.02%, spot 0.075%, no slippage, every order filled.
- **The five frozen tests (k = 5, so the bar is P < 0.01):**
  - T1: BTC perpetual, short before the settlement when funding is high, long when it is negative; out just before the
    timestamp (no funding paid). Chosen on 2020-Nov 2023 from 64 versions: enter 15 minutes before, short at >= 0.10%,
    long at <= -0.03%.
  - T2: BTC spot, buy 1 minute after a high-funding settlement (the "rebound"). Chosen from 12: settled >= 0.05%,
    hold 60 minutes.
  - T3, T4: the same two rules on ETH and SOL together (chosen on their own fit data: T3 enter 60 minutes before,
    short >= 0.10%, long <= -0.03%; T4 settled >= 0.10%, hold 60 minutes).
  - T5 (placebo, "any scheduled hour"): T1/T3's rules at 01:30 UTC (Hong Kong/Shanghai open) and at the New York stock
    open, weekdays.
- **The bar (all needed):** net mean per trade > 0; P < 0.01 by a block bootstrap over weeks; beat the random-minute
  null at P < 0.01 (each trade redrawn 2,000 times at a random minute of the same day, at least 90 minutes from any
  settlement, under the same funding condition; the P is the uncentred share of random draws at least as good); and
  at least 30 scored trades.

## Results

### The five tests (Dec 2023 - Nov 2026, taker costs)

| Test | Trades | A day | Gross mean | Net mean | P boot (centred) | Share of resamples <= 0 | P null (uncentred) | $2,000 became | Passes |
|---|---|---|---|---|---|---|---|---|---|
| T1 BTC perp, before | 0 | 0 | - | - | - | - | - | $2,000 (never traded) | no |
| T2 BTC spot, rebound | 26 | 0.02 | +0.12% | -0.12% | 0.89 | 0.81 | 0.26 | $1,937 | no |
| T3 ETH+SOL perp, before | 27 | 0.03 | +0.02% | -0.12% | 0.70 | 0.69 | 0.55 | $1,967 | no |
| T4 ETH+SOL spot, rebound | 3 | 0.003 | -1.81% | -2.05% | 1.00 | 1.00 | 0.86 | $1,939 | no |
| T5 placebo (stock opens) | 16 | 0.01 | +0.32% | +0.18% | 0.24 | 0.29 | 0.47 | $2,029 | no |

- T1 never traded because BTC's funding never reached 0.10% (or fell to -0.03%) after Nov 2023. In the fit years the
  same rule made +0.15% a trade before costs and +0.006% after (117 trades, mostly 2020-2021).
- Maker fees (sensitivity) improve T2 to -0.03% and T3 to -0.02% a trade; still below zero. With the rebuilt predicted
  rate for every coin, T3 has 30 trades and -0.06% a trade (P 0.66). Full tables: TABLES.md sections 1-4.
- Across all 128 pre-settlement versions tried in the fit years, nearly all were positive **before** costs (121 of
  124 with enough trades) but only 3 were positive **after** costs. The "rebound" versions were near zero before costs
  (12 of 21 positive) and all lost after costs.

### The average path around the funding time (perpetual, all years; bp = 0.01%)

When funding was high (>= 0.03%), the price drifted down slightly into the timestamp and jumped in the first minute
after it. The jump is clear in both periods; the drift before is within noise.

| Coin | Period | High-funding settlements | Last 30 min before | First minute after | Next 30 min |
|---|---|---|---|---|---|
| BTC | fit (2020-Nov 2023) | 526 | -4.9 ± 2.9 bp | **+5.8 ± 0.9 bp** | +1.9 ± 3.9 bp |
| BTC | test (Dec 2023-Nov 2026) | 89 | -3.8 ± 5.9 bp | **+5.6 ± 1.1 bp** | +0.3 ± 6.1 bp |
| ETH | fit | 659 | -3.1 ± 3.2 bp | **+10.5 ± 1.1 bp** | +8.1 ± 4.0 bp |
| ETH | test | 111 | -2.8 ± 5.0 bp | **+6.3 ± 0.9 bp** | +4.6 ± 6.4 bp |
| SOL | fit | 358 | -5.4 ± 6.6 bp | **+15.7 ± 1.9 bp** | +4.8 ± 7.2 bp |
| SOL | test | 140 | -5.4 ± 6.8 bp | **+9.2 ± 1.9 bp** | -1.9 ± 8.2 bp |

For comparison, the first minute after all settlements averaged about +1 bp (BTC +0.9, ETH +1.3, SOL +1.1), after
random minutes +0.1 to +0.3 bp, and after other round hours (04/12/20 UTC) +0.1 to +0.5 bp. When funding was
negative the first-minute move was negative on SOL (-7 bp fit, -1.9 bp test): shorts reopening. Trading volume in the
minute after a settlement was 2.0x a typical minute for BTC (1.7x ETH and SOL), against 1.3-1.5x after other round
hours and 0.9x at random minutes; it dipped in the last 2 minutes before (0.8-0.9x), as it does before other round
hours. TABLES.md sections 5-7.

### Catching the jump (exploratory, after the results; not a test): explore.json

Buy just before a high-funding settlement, sell 1 minute after (test years, per trade):

| Coin | Spot jump | Spot, maker fees | Perp jump | Funding paid | Perp, maker fees |
|---|---|---|---|---|---|
| BTC | +4.7 bp | -10.3 bp | +5.6 bp | 4.1 bp | -2.5 ± 1.0 bp |
| ETH | +5.6 bp | -9.4 bp | +6.3 bp | 4.4 bp | -2.0 ± 0.9 bp |
| SOL | +8.3 bp | -6.7 bp | +9.2 bp | 4.5 bp | +0.7 ± 1.9 bp |

The jump is about the funding fee plus the cheapest fees: the market prices it away. With taker fees every version
loses 9-19 bp a trade.

### How it changed over time

High-funding settlements (>= 0.03% per 8 hours) per year: BTC 194 (2020), 330 (2021), 0 (2022), 17 (2023), 74
(2024), 0 (2025), 0 (2026); ETH 284, 369, 0, 26, 91, 0, 0; SOL 17, 329, 0, 37, 115, 0, 0. Funding at 0.10% or more
happened only in 2020-2021 (and 3 times in 2024). The first-minute jump shrank from the fit years to the test years
on ETH and SOL (10.5 to 6.3 bp, 15.7 to 9.2 bp) and stayed about 5.7 bp on BTC. TABLES.md section 6.

## Compared with the alternatives (Dec 2023 - Nov 2026, $2,000)

| Choice | $2,000 became | Note |
|---|---|---|
| Hold BTC (spot) | $3,174 | 0.12% cost each way |
| Hold SOL (spot) | $2,402 | staking adds ~5% a year (round 4) |
| Hold ETH (spot) | $1,610 | |
| Best test rule (T5 placebo) | $2,029 | 16 trades in 3 years, luck |
| T2 / T3 / T4 | $1,937 / $1,967 / $1,939 | |
| The memecoin rule | about -5% a trade | these rules lose about -0.1% a trade, but trade about once a month |

## What it would take in practice ($700-$2,000; no country assumed)

- An exchange account with futures access (Binance futures are not offered everywhere; check where you live) and a
  script or alarm at 00:00, 08:00 and 16:00 UTC.
- Order sizes are fine: Binance's minimum order is 100 USDT on the BTC perpetual and 20 USDT on ETH (since Nov 2023),
  and 5 USDT on BTC, ETH and SOL spot (checked on Binance's public API on Nov 30, 2026).
- Fees are the problem: a regular account pays 0.02% maker / 0.05% taker on the perpetual and 0.1% on spot (0.075%
  with BNB). The cheaper VIP tiers need millions of dollars of trading a month. The first-minute jump (0.05-0.09%) is
  smaller than a spot round trip at any retail tier, and on the perpetual it is used up by the funding fee.
- Trades: under the frozen rules, about one a month in 2024 and almost none in 2025-2026.

## Honesty: what was tried and seen when

- 5 frozen tests (k = 5). In the fit years: 64 + 12 + 64 + 12 = 152 grid versions. Sensitivities: maker fees, the
  last-settled signal for every coin, the rebuilt signal for every coin.
- 21:47 UTC: plan committed (no data). ~21:50-22:10: funding files and 1-minute data downloaded; funding values read
  only for the planned checks (BTC and SOL failed the rebuild check, so they used the last settled rate, as planned).
  22:11:30: fit grid computed and frozen (commit 2e8a9f0). 22:11:37: scored once. Afterwards: the descriptive paths (planned) and the
  exploratory additions listed in the Amendments (fit-vs-test table by funding level, first-minute move, counts per
  year, volume at other round hours, and the "catch the jump" computation).
- Nothing about memecoins, pump.fun or the owner's bot was opened.

## Limits

- 1-minute candles, not tick data: the "price at the timestamp" is the last trade before it, so part of the
  first-minute jump may be bid-ask bounce; a real order would also face wider spreads around settlement (the AFA
  paper below).
- Few high-funding settlements in the test years (T1 had none), so the tests had little power; but the costs are 2-4
  times the measured move, so more trades would not change the answer.
- One exchange (Binance). Slippage is a flat 0.02% a side. The stock-open placebo ignores holidays. BTC's and SOL's
  November 2026 settlements were dropped (their rebuild check failed). Binance's funding transfer may happen up to 15
  seconds after the timestamp, which the 1-minute data cannot see.

## Sources

- Binance public data archive: https://data.binance.vision (`data/spot/monthly/klines/<S>/1m/`,
  `data/futures/um/monthly/klines/<S>/1m/`, `data/futures/um/monthly/premiumIndexKlines/<S>/1m/`,
  `data/futures/um/monthly/fundingRate/<S>/`, and the `daily/` folders for Nov 2026).
- Binance spot exchange info (minimum order): https://data-api.binance.vision/api/v3/exchangeInfo
- Binance FAQ, funding rates: https://www.binance.com/en/support/faq/introduction-to-binance-futures-funding-rates-360033525031
- Binance, funding formula change (Sep 2025): https://www.binance.com/en/support/announcement/detail/c00588a7e8504b3eb28d02a2da00530b
- Binance, settlement frequency rule (May 2025): https://www.binance.com/en/support/announcement/3243c81a35bd4f0c86a37315c3dc96cc
- Binance, minimum notional BTCUSDT/ETHUSDT (Nov 2023): https://www.binance.com/en/support/announcement/updates-on-minimum-notional-value-for-btcusdt-and-ethusdt-perpetual-contracts-2023-11-02-e4384cba297a4bd2a154be644d5d76f9
- Binance futures fee FAQ: https://www.binance.com/support/faq/360033544231
- "Perpetual Futures Contracts and Cryptocurrency Market Quality" (AFA programme; summary):
  https://business.cornell.edu/centers/2025/02/18/perpetual-futures-contracts-and-cryptocurrency/
- Kim and Hansen, "The Quarter-Hour Effect", arXiv 2607.09426: https://arxiv.org/abs/2607.09426
- He, Manela, Ross and von Wachter, "Fundamentals of Perpetual Futures", arXiv 2212.06888: https://arxiv.org/abs/2212.06888

## Files and rerun

Folder: `research/quant/round8/fundtime/`. PLAN.md (plan and Amendments), RESULTS.md (this), TABLES.md (all tables),
checks.json, fit_results.json, frozen.json, results.json, paths.json, explore.json; scripts common.py, fetch.py,
prepare.py, checks.py, engine.py, fit.py, score.py, paths.py, explore.py, report.py, selftest.py.

```
PY="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
$PY fetch.py funding && $PY fetch.py minutes   # ~30 min, ~1.2 GB downloaded, ~0.5 GB of arrays kept in scratch
$PY prepare.py && $PY checks.py && $PY selftest.py
$PY fit.py        # writes fit_results.json and frozen.json (already frozen: do not rerun before score.py)
$PY score.py && $PY paths.py && $PY explore.py && $PY report.py
```

Raw data go to the scratch folder set in common.py (`R8FUNDTIME_SCRATCH` overrides it); they were deleted after the
run.
