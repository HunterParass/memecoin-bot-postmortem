# Dividend capture: results (Nov 30, 2026)

## The answer

1. **No. Buying a stock the day before it pays a dividend and selling the next day did not beat holding SPY, or
   even break even, after costs.** 0 of the 5 tests fixed in advance passed (the bar was P < 0.01). Doing it every
   day since 2017 (about 2 stocks a day, 300 trades a year) lost **0.04% a trade**: $2,000 became **$566**. Holding
   SPY made it **$7,470**.
2. **The "free money" is real but tiny.** On the ex-date the price fell by about **85% of the dividend**, not 100%
   (95% range 75-97%). On a $2,000 trade you collect about **$10.90** of dividend, lose about $8.70 of it in the price
   drop, keep **$2.23**, and pay **$3.05** in trading costs. You would need costs below 0.056% a side to break even.
3. **Taxes make it worse.** A dividend held for a day is usually taxed as ordinary income (or withheld at 15-30% for
   a foreigner). At a 15% tax each trade loses **0.12%**, at 30% **0.21%**; $2,000 becomes $177 or $55.
4. **Fancier versions didn't help.** Only big dividends (above 1%): -0.003% a trade, $2,108. Holding 5 days after:
   +0.05% a trade (not proven, P 0.33), $2,439. The rotation that always holds the next 5 stocks to pay ended about
   level with SPY (**$7,432 vs $7,470**), a little bumpier, but only before tax and only at the cheapest costs:
   $2,905 if costs are double, $4,588 after a 15% tax.
5. **Monthly-income funds lost even more.** Capturing each monthly payout of 6 high-yield funds (QYLD, KBWD, KBWY,
   PEY, SRET, PFF) turned $2,000 into **$1,855**. Just holding them made **$2,998**; SPY **$7,470**. In 5 of the 6
   the price fell by more than the payout on the ex-date (after allowing for the market's move).

**What it means for the owner:** dividend capture is not an income trick. The price drop takes almost all of the
dividend, and the spread plus taxes take the rest. Next to the memecoin rule (about -5% a trade) it loses far less
(-0.04% a trade), but it still loses, and plain SPY needed no trades at all.

**Next action for you: none.**

## How it was done

- **Question and bar fixed first** (PLAN.md, committed at 21:24 UTC before any data; amendments in its table).
  5 tests (k = 5), each needing P < 0.05 / 5 = 0.01 by a block bootstrap over months (blocks of 3 months, 10,000
  draws). Trade-level rules (V1-V3) had to show a net mean above 0 **and** beat the same stocks on random days
  without a dividend; portfolio rules (V4, V5) had to beat SPY (and V5 also holding the same funds) on both return
  and Sharpe.
- **Stocks:** every company in the S&P 500 at some point since Nov 28, 2016 (point-in-time list from
  `round8/pead/members.csv.gz`) whose dividend history Nasdaq's free API serves. Nasdaq serves only Nasdaq-listed
  symbols, so this is **115 companies** (118 served, 3 with no eligible event): Apple, Microsoft, Cisco, Intel,
  PepsiCo, Costco, Comcast, Amgen, Gilead, Texas Instruments, utilities (AEP, Xcel, Exelon, Alliant, Evergy), financials
  (Huntington, Zions, Northern Trust, T. Rowe Price, CME), and others. 2,977 ex-dates were tested (Jan 2017 - Nov 2026).
- **Only information known in advance:** a dividend counts only if it was declared before the buying day (median 24
  days before the ex-date). Ex-dates come from Nasdaq's dividend records, never from price drops.
- **Prices:** Nasdaq's daily closes are split-adjusted but not dividend-adjusted, so the dividend is added exactly
  once: trade return = (sell price + dividend) / buy price - 1. Nasdaq's dividend amounts are not split-adjusted;
  the split factor on each day was read from the prices themselves (real closing prices are whole cents; a price
  divided by a split ratio is not), checked against Yahoo for Apple and Microsoft (all 40 ex-dates and amounts of
  each match) and against known splits. Ex-dates within 20 trading days of a split, and four companies' years before a spin-off that Nasdaq
  adjusted (Comcast, Exelon, Honeywell, Western Digital), were left out (123 events). PLAN.md amendments 1-5.
- **Costs (fixed in advance):** 0.03% a side for stocks trading over $500 million a day, 0.05% for $100-500 million,
  0.10% below, plus 0.02% slippage a side; all doubled on a day the stock moved more than 4%. Average round trip
  0.15%. Stress tests: costs doubled, and zero.
- **Taxes:** not modeled by country. Shown as an illustration: 15% and 30% of each dividend, with no credit for
  the price drop; SPY's own dividends taxed the same way.
- **Time split:** Nasdaq's free history starts on Nov 28, 2016, and nothing needed fitting (every rule was fixed in
  advance); December 2016 had no eligible trade (the size rule needs 40 days of volume). So the whole of Jan 2017 -
  Nov 25, 2026 was scored, once.
- **Money:** $2,000 compounded from the close of Dec 30, 2016. V1/V2: each day all of it goes into that day's
  trades, split equally (T-bills on days with none). V3: 6 sleeves, one per day of the hold.

## Results

### The ex-day drop (the "gap")

| Group | Ex-dates | Mean dividend | Price drop / dividend, adjusted for the market [95% range] | At the open |
|---|---|---|---|---|
| All, 2017 - Nov 2026 | 2,977 | 0.54% | **0.85** [0.75, 0.97] (raw 0.80) | 0.88 [0.83, 0.95] |
| 2017-2019 | 767 | 0.60% | 0.91 [0.71, 1.07] | 0.90 |
| 2020-2022 | 869 | 0.54% | 0.86 [0.67, 1.10] | 0.93 |
| 2023 - Nov 2026 | 1,341 | 0.52% | 0.80 [0.65, 0.97] | 0.85 |
| Since T+1 settlement (May 28, 2024) | 876 | 0.50% | 0.80 [0.59, 1.06] | 0.84 |
| Dividend below 0.25% of the price | 674 | 0.15% | 0.63 [-0.13, 1.48] | 0.51 |
| 0.25-0.5% | 837 | 0.37% | 0.85 [0.64, 1.08] | 0.89 |
| 0.5-1% | 1,203 | 0.71% | 0.85 [0.71, 0.98] | 0.91 |
| 1-2% | 241 | 1.21% | 0.93 [0.70, 1.15] | 0.92 |
| 2% or more | 22 | 3.05% | 0.89 [0.63, 1.09] | 0.98 |

"Adjusted" removes SPY's move that day. The drop gap (drop minus dividend, as a share of the dividend) is about
**-15%**: the price falls by 85% of the dividend. That is close to the old studies (Elton & Gruber 1970 found about
0.78 on the NYSE in 1966-67; Kalay 1982 also found a ratio below 1 and argued that trading costs stop short-term
traders from taking the gap). It is noisy: a single stock moves about 1.5% on a normal day, three times the typical
dividend. Bigger dividends did not leave a bigger gap (0.85 to 0.93 for every size above 0.25%), so picking big
dividends doesn't help.

### The five tests (Jan 2017 - Nov 25, 2026)

| Rule | Trades (a year) | Mean dividend | Gross | Costs | **Net a trade** | P (net > 0) | Net minus random days (P) | Passes? |
|---|---|---|---|---|---|---|---|---|
| V1 every ex-date, sell at the ex-date close | 2,977 (300) | 0.55% | +0.112% | 0.153% | **-0.041%** | 0.88 | +0.067% (0.009) | no |
| V2 only dividends above 1% | 263 (27) | 1.36% | +0.172% | 0.175% | **-0.003%** | 0.51 | +0.140% (0.16) | no |
| V3 sell 5 days after the ex-date | 2,966 (299) | 0.54% | +0.200% | 0.153% | **+0.047%** | 0.33 | -0.053% (0.77) | no |

V1 did beat random days for the same stocks by 0.067% a trade (P = 0.009): that is the drop gap, and it is real.
But its net mean was below zero, so it fails. With a 15% dividend tax: V1 -0.12%, V2 -0.21%, V3 -0.04% a trade;
with 30%: -0.21%, -0.41%, -0.12%. Costs doubled: -0.19%, -0.18%, -0.11%. Zero costs: +0.11%, +0.17%, +0.20%.
Selling at the ex-date's open instead of the close (context): +0.090% gross, -0.060% net.

| Portfolio rule | $2,000 became | A year | Sharpe | Worst fall | Buys a year | Passes? |
|---|---|---|---|---|---|---|
| V4 rotation: always the next 5 stocks to go ex-dividend | **$7,432** | +14.2% | 0.67 | -35% | 310 | no (P 0.47 return, 0.72 Sharpe) |
| V4, costs doubled / after a 15% tax / with zero costs | $2,905 / $4,588 / $18,997 | | | | | |
| V5 capture the 6 income funds' monthly payouts | **$1,855** | -0.8% | -1.09 | -16% | 72 | no (P 0.93 to 1.00) |
| V5's funds simply held | $2,998 | +4.2% | 0.18 | -36% | | |
| **SPY held** | **$7,470** | +14.3% | 0.78 | -34% | | |
| T-bills | $2,565 | +2.5% | | | | |

V4's zero-cost $18,997 shows where the money went: about 310 buys a year, each a fifth of the account, costs about
11% a year. A beginner's real costs (spread, slippage) are likely above the cheap tier assumed here.

V5 per fund: the ex-date price drop as a share of the payout (adjusted): QYLD 1.00, KBWD 1.22, KBWY 1.32, PEY 1.35,
SRET 1.16, PFF 1.09. Captured vs held ($2,000): QYLD $2,162 vs $4,484; KBWD $1,626 vs $2,499; KBWY $1,587 vs
$1,889; PEY $1,767 vs $4,424; SRET $1,872 vs $2,046; PFF $2,135 vs $2,570. Every fund did better held than
captured, and even held they made far less than SPY (worst falls of 25-67%).

All tables, by year and by dividend size: TABLES.md.

### Context: NYSE stocks and other income funds (Yahoo sample, no verdict)

Yahoo answered 429 (rate limit) to most requests, so the NYSE check has 17 of the 30 planned longest-standing
members (ADM, BA, CAT, CL, CMS, COP, CVS, CVX, DE, ED, EIX, ETN, ETR, F, GD, GE, GIS; taken in the fixed order until
23:10 UTC). Yahoo gives no declaration dates, so every ex-date counts.

| NYSE sample | Ex-dates | Mean dividend | Price drop / dividend, adjusted [95% range] | At the open |
|---|---|---|---|---|
| 2001-2008 | 501 | 0.62% | 0.80 [0.63, 1.02] | 0.62 |
| 2009-2016 | 533 | 0.78% | 0.98 [0.86, 1.11] | 0.85 |
| 2017 - Nov 2026 | 650 | 0.75% | **1.03** [0.90, 1.15] | 0.95 |

For these old-line NYSE payers the gap has closed: since 2009 the price fell by about the whole dividend. V1 on them
(2017 - Nov 2026, 650 trades): +0.08% gross, **-0.06% net** a trade (P 0.83); V2 (dividends above 1%, 116 trades):
-0.05% net. So NYSE stocks are no better than the Nasdaq ones.

The funds the brief named, captured each month vs held ($2,000 from Jan 2017; JEPI from May 2020): SDIV $2,030 vs
$1,712 (the one case where capturing beat holding, because the fund itself lost money); SPHD $1,845 vs $4,034; XYLD
$1,876 vs $4,192; DIV $1,909 vs $2,962; JEPI $2,259 vs $3,934. Every capture lost money a trade (-0.08% to -0.26%
net), and SPY made $7,470. Yahoo's split record also confirms SRET's 1-for-3 reverse split on Dec 20, 2022
(amendment 5 placed it between the Dec 5 and Dec 29 payouts).

## Against the owner's other options

| Option | Result |
|---|---|
| Dividend capture, every ex-date (V1) | -0.04% a trade; $2,000 -> $566 since 2017 (-12% a year) |
| Dividend capture, rotation (V4) | $2,000 -> $7,432 since 2017 before tax, $4,588 after a 15% tax |
| Holding SPY | $2,000 -> $7,470 since 2017 (+14.3% a year; $7,136 if its dividends are taxed at 30%) |
| Holding BTC / SOL (round 8 folklore study, Dec 2022 - Nov 2026) | $2,000 -> $6,982 / $10,061 |
| Staking SOL (about +5% a year on top) | $2,000 -> $12,229 (same study and period) |
| The memecoin rule | about -5% a trade |
| T-bills | $2,000 -> $2,565 since 2017 |

## What it would take with $700-$2,000 (no country assumed)

- About 2 stocks go ex-dividend each trading day in this set, so the money is split into 2 positions of $350-$1,000,
  bought at the close (a market-on-close order) and sold at the next close. Fractional shares help with prices like
  Costco's.
- A typical dividend is 0.5% of the price: **$1.75-$5 a position**. The part left after the price drop is about
  0.08% of the price: **28 cents to 80 cents**. A spread of one or two cents a share on a $100 stock already costs
  0.01-0.02% each way; slippage at the close and any commission or currency fee go on top. Most of the 28-80 cents
  is gone before tax.
- The dividend arrives days to weeks later (the pay date), so the cash for the next day's trade is not there yet:
  in practice you need more money than you trade, or you trade less often.
- Taxes: in many places a dividend from a stock held a day or two is taxed as ordinary income, and the price-drop
  loss may or may not offset it. A foreign holder often has 15-30% withheld at source. Either is enough to put every
  trade-by-trade version in the red and the rotation far behind SPY.

## Honesty

- **Tests run:** exactly the 5 in the plan, once each, on Nov 30, 2026 at about 22:11 UTC (commit 67ab1ca).
  Context numbers (no verdict) are labelled as such. The code was first run on synthetic random-walk prices (no real
  return) to test it.
- **What was seen when:** before the plan, only formats and coverage (which symbols Nasdaq serves; a few prices next
  to AAPL, NVDA and WMT's split dates). Before scoring: prices, dividend amounts and dates, split factors, payout
  yields and single-day moves (the data checks), never a trade, a drop or a null. Six amendments were made in that
  phase (PLAN.md): split factors read from the close only (the open is sometimes sub-penny), made robust to
  half-cent closes and spin-off-adjusted histories, ETF factors from payout yields, the big-move days kept out of
  the random-day draws, and the Yahoo cross-check moved after the run (Yahoo answered 429 most of the time).
  After the run: subgroup ranges resampled within each subgroup's own months (extra.py; the first run's ranges drew
  months from the whole period, which gave "nan" for the T+1 row) and V1's $2,000 path recomputed a simpler way
  (same $566).
- **Departures from the brief:** (1) Nasdaq's dividend history covers Nasdaq-listed stocks only, so the main test
  is 115 Nasdaq-listed S&P 500 members, not all 500; Yahoo (rate-limited and shared) was used only for SPY's
  dividends and a small cross-check. (2) Nasdaq's free history starts in Nov 2016, so there are no fitting years
  before 2017; nothing needed fitting. (3) V5 uses Nasdaq-listed monthly payers (QYLD, KBWD, KBWY, PEY, SRET,
  PFF); SDIV, SPHD, XYLD, DIV and JEPI are not on Nasdaq and appear only in the Yahoo context. (4) The data end
  on Nov 25, 2026 (Nasdaq's history has no Nov 27).

## Limits

- **Tilted universe:** Nasdaq-listed members are mostly tech and health care with small dividends (mean 0.54% a
  payment); only 263 ex-dates had a dividend above 1%. The NYSE check (above) is a small sample (17 stocks), and it
  showed an even smaller gap.
- **Survivorship:** companies taken over or delisted since 2016 are missing (137 of 726 index tickers were left
  out: 130 with no SEC company today, most of them taken over, and 7 reused tickers).
- **Closing prices** are assumed tradeable at the official close (market-on-close orders); real fills for a small
  account would be a little worse.
- **Split factors** are inferred, not taken from a split list; ex-dates near splits and spin-offs were dropped.
- **Daily data only:** the ex-day drop is measured close to close (and close to open), not in the first minutes of
  trading, as high-frequency studies do.
- **Taxes and pay-date timing** are simplified as described above.

## Sources (public, keyless)

- Nasdaq dividend history (ex-date, amount, declaration, record and pay dates; Nasdaq-listed symbols only):
  `https://api.nasdaq.com/api/quote/<SYMBOL>/dividends?assetclass=stocks` (or `assetclass=etf`).
- Nasdaq daily prices (10 years, split-adjusted, not dividend-adjusted):
  `https://api.nasdaq.com/api/quote/<SYMBOL>/historical?assetclass=stocks&fromdate=2016-01-01&limit=9999&todate=2026-11-30`.
- Yahoo Finance chart API (SPY's dividends; the cross-check sample):
  `https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?period1=946684800&period2=1796083200&interval=1d&events=div%2Csplit&includeAdjustedClose=true`.
- US Treasury daily bill rates (13-week coupon equivalent):
  `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<YEAR>&page&_format=csv`.
- S&P 500 point-in-time membership and ticker-to-company mapping: `research/quant/round8/pead/` (members.csv.gz,
  ticker_cik.csv, ticker_overrides.csv, universe_tickers.csv; built from github.com/fja05680/sp500, Wikipedia and
  SEC EDGAR; see that folder's PLAN.md).
- BTC, SOL and staked-SOL figures: `research/quant/round8/folklore/RESULTS.md`.
- Papers: Elton, E. and Gruber, M. (1970), "Marginal Stockholder Tax Rates and the Clientele Effect", Review of
  Economics and Statistics 52(1), 68-74; Kalay, A. (1982), "The Ex-Dividend Day Behavior of Stock Prices: A
  Re-Examination of the Clientele Effect", Journal of Finance 37(4), 1059-1070.

## Files and rerun

All in `research/quant/round8/divcapture/`. Python: `/home/user/ClaudeBot/.venv/bin/python -I`.

| Step | Command | Writes |
|---|---|---|
| 1 | `fetch_nasdaq.py` (about 30 min at one request a second) | scratch nasdaq_div/, nasdaq_px/ |
| 2 | `fetch_other.py treasury`, then `fetch_other.py yahoo` (slow: Yahoo rate-limits; `fetch_other.py some SYM ...` for named symbols) | scratch treasury/, yahoo/; yahoo_sample.json |
| 3 | `prepare.py` | scratch panel.npz; events.csv.gz, prep_stats.json |
| 4 | `checks.py list`, then `checks.py final` | checks.json; scratch bad_days.json |
| 5 | `selftest.py`; `DIVCAP_DRYRUN=1 score.py` (synthetic prices); `score.py` (the single run) | results.json |
| 6 | `extra.py`, `context.py` (after the Yahoo downloads) | extra.json, context.json |
| 7 | `report.py` | TABLES.md |

`frozen.json` holds the hashes of the scoring code and data taken before the run. `common.py` holds the paths, the
downloader (curl, User-Agent "research-script", one request at a time) and the universe rules. Raw downloads were
deleted at the end.
