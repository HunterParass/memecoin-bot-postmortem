# Buying new stock listings (IPOs) at the first-day close: results (Dec 1, 2026)

## The answer

1. **No. Buying new IPOs after their first day lost money, and lost badly against SPY.** 833 US-listed IPOs from
   2018 to Nov 2025, each bought at its first close and held 12 months: **-17% on average after costs** (the typical
   one, the median, **-39%**). SPY over the same days: **+12%**. Older stocks of the same size and sector: **+8%**.
   Only **1 in 5** beat SPY. **0 of the 5 rules passed** (the bar was P < 0.01; no single check got below 0.25).
2. **The first-day jump goes to the people who got shares at the offer price, not to you.** The average IPO jumped
   **about 29%** on day one (2018-2025, Ritter's count of 974 IPOs). After that, **56% were below their offer price
   a year later, and 65% after 3 years.**
3. **The 2020-21 boom was the worst time.** 2021's IPOs lost **52% in their first year** on average (SPY -3% over the
   same days). Held 3 years, the 2020-21 IPOs lost **53%** while SPY made **+35%**. The biggest IPOs lost less (-4% in
   a year) and "hot" IPOs (up 10% or more on day one) lost 7%, but both still trailed SPY by 18-20 points.
4. **The lock-up expiry is real but not a trade for you.** IPO stocks slip about **4% against SPY in the 4 weeks
   before insiders may sell** (~6 months after the IPO). Buying right after it was worse than buying on random days
   (-9% over 6 months, 13 points behind SPY). The dip only matters if you already own the stock.
5. **The IPO ETF (ticker IPO) also lost to SPY.** $2,000 put in at its start in Oct 2013 became **$4,691**; in SPY,
   **$10,317**. It fell **64%** from its 2021 top. Since 2018: **$3,254 against $6,237**.

**What it means for the owner:** "Get in on the IPO" is hype aimed at the wrong person. The pop is paid to insiders
and big funds before a retail buyer can trade, and what is left has trailed the market for years, as Ritter's
"new issues puzzle" says. A $2,000 account that bought every IPO from 2018 ended with **$1,080**; SPY made **$6,237**.
Like the memecoin rule (about -5% a trade), the average IPO trade loses (-17% a year-long trade). Holding SPY wins.

**Next action for you: none.**

## How it was done

- **The plan came first.** PLAN.md (question, data, the IPO selection rule, costs, the 5 variants, the nulls, the time
  split and the bar) was committed before any IPO list or price was downloaded. Ten amendments followed, each logged
  with its time and whether it came before any of its data was read (nine did; the tenth came after scoring and
  cannot make anything pass).
- **The IPOs.** Nasdaq's IPO calendar, every priced deal Jan 2009 - Nov 2025 (4,958 rows with 2026). Kept: listed on
  NYSE, Nasdaq or NYSE American; offer price at least $5; not a SPAC (by name, by SEC industry code 6770, or a $10.00
  deal whose SEC filings show a SPAC merger: 1,548 SPACs removed in all), not a fund, REIT, bank, limited partnership
  or direct listing. Foreign companies (ADRs) stay: a retail buyer can buy them on day one. 2,472 deals kept, 2,417
  of them from 2010 on.
- **Prices.** Nasdaq's public chart data (split-adjusted closes back to 2007) and Nasdaq's dividend history. An IPO
  counts only if its price series starts within 7 days of its pricing date (so a reused ticker can't sneak in).
- **Entry and exit.** Buy at the first day's close (what a retail buyer can actually get), sell 21, 126, 252 or 756
  trading days later. Costs: 0.10-0.30% a side by size, plus 0.05% slippage, doubled on days the stock moved more than
  4% (most IPO first days).
- **Two yardsticks.** SPY over exactly the same days (with dividends, no cost); and the 10 older US stocks (listed 3+
  years, Nasdaq-listed) in the same sector with the closest market value, bought and sold on the same days with the
  same costs and their dividends.
- **The test.** The "hot" threshold was fitted on IPOs from 2010-2017 and frozen (10%) before the scored IPOs (2018 -
  Nov 2025) were computed, once. A rule passes only if it beats both yardsticks per trade **and** month by month, each
  with P below 0.01 (5 tests: 0.05 / 5). P is from a block bootstrap over months (12-month blocks for 12-month holds).
- **Survivorship.** IPOs that were later bought out or went bust have no free price history. Their fates come from
  SEC filings, and Ritter's survivorship-free averages (CRSP data) are set next to this sample's.

## Results

Full tables: TABLES.md. Scored IPOs = priced 2018 - Nov 2025 (36 months: to Nov 2023). All returns per trade, after
costs, with dividends.

**All IPOs bought at the first close**

| hold | trades | average | median | SPY same days | vs SPY | P | vs older look-alikes | P |
|---|---|---|---|---|---|---|---|---|
| 1 month | 833 | -0.7% | -3.8% | +1.4% | -2.1% | 0.90 | -1.3% | 0.82 |
| 6 months | 833 | -11.6% | -23.9% | +7.4% | -19.0% | 1.00 | -17.6% | 1.00 |
| 12 months | 833 | **-17.2%** | **-39.4%** | +12.3% | **-29.5%** | 1.00 | **-25.5%** | 1.00 |
| 36 months | 668 | -17.1% | -62.5% | +45.6% | -62.8% | 1.00 | -46.2% | 1.00 |

(P = the chance the true edge is zero or worse; near 1 means clearly worse. Fitting IPOs 2010-2017, 12 months:
+16.8% against SPY's +12.6% and the look-alikes' +18.9%; neither gap is beyond luck.)

**The five rules (scored IPOs)**

| rule | trades | average | vs SPY | P | vs look-alikes | P | month by month vs SPY | P | passes |
|---|---|---|---|---|---|---|---|---|---|
| V1 all IPOs, 12 months | 833 | -17.2% | -29.5% | 1.00 | -25.5% | 1.00 | -0.55% a month | 0.78 | no |
| V2 biggest 20% by money raised, 12 months | 209 | -4.2% | -18.4% | 0.91 | -8.9% | 0.70 | -0.04% | 0.60 | no |
| V3 "hot" (day-one pop 10%+), 12 months | 359 | -6.6% | -19.5% | 0.90 | -14.5% | 0.90 | +0.44% | 0.45 | no |
| V4 bought 2 days after the lock-up ends, 6 months | 833 | -8.9% | -13.4% | 0.99 | -11.3% | 1.00 | -0.50% | 0.70 | no |
| V5 the IPO ETF vs SPY, Oct 2013 - Nov 2026 | 157 months | | -0.31% a month | 0.74 | | | | | no |

V3 also had to pass with the 222 scored IPOs of unknown pop counted as hot (581 trades): -22.5% average, -35.3
points vs SPY.
Doubling every stock cost changes each gap by under 1 point.

**By IPO year (12 months)**

| IPOs from | trades | average | median | SPY same days | vs SPY | vs look-alikes |
|---|---|---|---|---|---|---|
| 2018-19 | 199 | +4.1% | -14.6% | +8.7% | -4.6% | -9.6% |
| 2020-21 boom | 373 | -29.0% | -50.2% | +9.9% | -38.9% | -33.9% |
| 2021 alone | 244 | -51.7% | -61.5% | -2.7% | -49.0% | -27.1% |
| 2022 - Nov 2025 | 261 | -16.7% | -39.6% | +18.5% | -35.2% | -25.5% |
| US companies | 524 | -16.1% | -35.6% | +11.6% | -27.7% | -23.3% |
| foreign companies | 309 | -19.1% | -43.7% | +13.5% | -32.6% | -29.1% |

**The pop you miss, and the offer price afterwards**

- Average first-day jump, offer price to first close: **+28.9%** (Ritter, 974 IPOs 2018-2025, delisted ones
  included); this sample (611 IPOs with a known pop): average +25%, median +17%, 75% rose. 2020: +50% on average.
- Below the offer price: **56% after 1 year, 65% after 3 years** (IPOs still trading). Counting the missing ones
  (bankrupt or delisted below, bought-out above): 46% and 49%; if every missing one were below: 74% and 81%.

**Around the lock-up expiry** (833 IPOs; dates from Nasdaq's deal pages)

| trading day (0 = expiry) | -20 | -10 | -5 | -1 | 0 | +5 | +10 | +20 |
|---|---|---|---|---|---|---|---|---|
| average vs SPY since day -20 | 0% | -2.1% | -3.0% | -4.3% | -4.1% | -5.2% | -5.8% | -7.3% |
| average vs look-alikes | 0% | -2.2% | -3.3% | -4.6% | -4.1% | -5.0% | -5.3% | -7.0% |

Staying out from day -10 to day +2 would have avoided a 2.2% slide against SPY (P 0.007; context, not one of the 5
tests), about 1-1.5% after a round trip's costs. IPO stocks drift down 7% against SPY in any 6 months (random days),
so part of the slide is just the usual drift.

## Against holding SPY, BTC, SOL and the memecoin rule ($2,000)

| Jan 2018 - Nov 2026 | $2,000 became | a year | worst fall |
|---|---|---|---|
| Every IPO, an equal slice each, held 12 months (buy and hold) | **$1,080** | -6.7% | -82% |
| Biggest IPOs only | $2,363 | +1.9% | -61% |
| "Hot" IPOs only | $3,141 | +5.2% | -72% |
| The IPO ETF (from Jan 2018) | $3,254 | | |
| SPY | **$6,237** | +13.7% | -34% |
| BTC (from Dec 29, 2017) | $8,219 | +17.2% | -81% |
| SOL (from Jun 17, 2021, first Coinbase day) | $3,648 | +11.7% | -96% |
| SOL staked (~5% a year on top) | ~$4,758 | | |
| Memecoin rule (about -5% a trade), 20 trades | ~$717 | | |

Per trade: $2,000 in the average IPO for 12 months became **$1,656** (median $1,212); in SPY over the same days
$2,247; in the older look-alikes $2,165. The plan's other account version (every open position reset to equal
weight daily) ends higher ($2,120 for all IPOs, $6,761 for "hot" ones) because it sells each one-day spike of a tiny
IPO at the close; 50 of the 833 positions had a day above +100%. A buyer who holds does not get that.

## What it would take in practice ($700-$2,000, no country assumed)

- **Getting the offer price** needs an allocation from the underwriting brokers. Some retail brokers offer IPO
  access, but hot deals are cut back to a few shares, and selling within ~30 days can cost future access. Without it
  you pay the first trade, after the pop.
- **Buying at the first close** is easy (a market-on-close order; fractional shares where offered). Spreads on small
  IPOs are wide and the first days swing 5-20% a day.
- **Covering the market** is not possible: about 55-385 IPOs a year here, so $2,000 means $5-35 a stock, or
  picking a few, which is a lottery (the median IPO lost 39% in a year).
- **The IPO ETF** is the simple way to own them all (0.60% a year fee). It trailed SPY by about 6.6% a year.
- Short-term gains are usually taxed more than long-term ones; not modelled.

## Honesty

- **Tests:** 5 frozen variants (k = 5), plus 1-, 6- and 36-month holds as context. None passed. Nothing was
  re-run to look for a better rule.
- **Seen before freezing X:** the fitting IPOs' results (a dry run with partial dividends, then the final run). All
  thresholds lost to the look-alikes there; X = 10% was the least bad. Also seen before scoring: the whole-period
  growth of SPY, IPO and IWM in a data cross-check (V5 has no parameter to choose).
- **The bar got stricter, not looser:** the self-test showed the per-trade bootstrap P gives false alarms ~8% of the
  time with overlapping 12-month holds, so a month-by-month (calendar-time) condition was added before any scored
  return (amendment 2). That monthly version uses daily equal weights, which flatter IPOs; it still failed.
- **After the first scoring run** (amendment 10): one matched "IPO" was a warrant (EDBLW); fixing it moved V1's gap
  by 0.1 point. The buy-and-hold account was added. Ritter's long-run file was read after scoring, as planned.
- Downloads: about 14,000 Nasdaq requests and 3,100 SEC requests at about one a second; Yahoo was used for 3 ETF
  dividend histories and split dates (it refused most split look-ups, see Limits).

## Limits

- **Survivorship.** Of the 1,247 kept IPOs from 2018 - Nov 2025, 833 (67%) have prices. The rest: 252 bought out,
  35 bankrupt, 94 delisted for other reasons, 33 still filing under another name or market (51 of these 414 do
  trade but their series starts too early or too late to be the IPO). Bought-out ones would lift the average,
  failures would lower it. Ritter's
  survivorship-free 1-year averages are close to this sample's: 2018 -6.8% (here -9.3%), 2019 +33.0% (+18.8%),
  2020 +9.9% (+14.0%), 2021 -49.1% (-51.7%), 2022 -27.7% (-26.7%), 2023 -11.6% (-19.0%), 2024 -17.4% (-11.3%).
  His 3-year averages from the first close trail the market by 25-88 points for every cohort 2019-2024. So the gap
  does not change the answer. Coverage is worse for 2010-2017 (35%), so the fitting years lean on survivors.
- The look-alike stocks are today's survivors (that pushes their returns up) and Nasdaq-listed only, because Nasdaq
  gives no dividend history for NYSE stocks. With NYSE stocks added (price only) the gap is the same (-25.4%).
  NYSE-listed IPOs (212 of 833) are price only; for Nasdaq-listed IPOs dividends added just 0.09% in 12 months.
- **Splits.** Nasdaq's prices are split-adjusted; the offer price is not. For 346 IPOs the day-one price looked
  split-shifted; Yahoo answered for 120 before refusing (rate limit shared with other agents), so 231 pops
  (222 of them in the scored years) are unknown. They are in V1, V2 and V4; V3 had to pass with them both left out
  and counted as hot. Small later
  splits (1:2, 1:3) can still mislabel a few pops.
- Sector is Nasdaq's sector today; size uses today's share count scaled by price (IPOs: shares at the IPO). Lock-up
  dates are Nasdaq's standard dates; early releases and staggered lock-ups are not seen. 10x one-day moves were kept
  in IPO series (mostly real collapses); two or three may be merger re-baselines.
- Costs are a fixed schedule, not real quotes; taxes and currency conversion are not modelled.

## Sources

- Nasdaq IPO calendar: `https://api.nasdaq.com/api/ipo/calendar?date=YYYY-MM`; deal pages:
  `https://api.nasdaq.com/api/ipo/overview/?dealId=...`
- Nasdaq prices: `https://api.nasdaq.com/api/quote/<SYM>/chart?assetclass=stocks&fromdate=2007-01-01`; dividends:
  `https://api.nasdaq.com/api/quote/<SYM>/dividends?assetclass=stocks`; screener:
  `https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true` (and `&exchange=nasdaq`)
- SEC EDGAR submissions: `https://data.sec.gov/submissions/CIK##########.json`; XBRL share counts (tried, not used):
  `https://data.sec.gov/api/xbrl/companyconcept/...`
- Jay Ritter, IPO data: `https://site.warrington.ufl.edu/ritter/ipo-data/` (IPO-age.xlsx, IPOALL.xlsx,
  Direct-Listings.pdf, IPOs-long-run-returns-on-IPOs.pdf)
- US Treasury average T-bill rates: `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/avg_interest_rates`
- Coinbase Exchange daily candles: `https://api.exchange.coinbase.com/products/<PAIR>/candles`
- Yahoo Finance chart API (ETF dividends, split dates): `https://query1.finance.yahoo.com/v8/finance/chart/<SYM>`
- Ritter (1991), "The long-run performance of initial public offerings", Journal of Finance; Loughran and Ritter
  (1995), "The new issues puzzle", Journal of Finance; Field and Hanka (2001), "The expiration of IPO share lockups",
  Journal of Finance; Brav and Gompers (2003), "The role of lockups in initial public offerings", Review of
  Financial Studies.

## Files and rerun commands

In `research/quant/round8/ipos/`:

- PLAN.md (plan and amendments), RESULTS.md, TABLES.md (all tables), results.json, fit_results.json, frozen.json,
  checks.json (list vs Ritter), prep_checks.json, null_checks.json, crosscheck.json, selftest.json,
  ritter_table19.json
- deals_all.csv (every calendar deal and stage-1 rule), deals.csv (kept deals with SEC fields and fates),
  matched.csv (price matches), pool.csv (the seasoned pool)
- Scripts: fetch_calendar.py, fetch_overview.py, fetch_edgar.py, fetch_charts.py, fetch_dividends.py, fetch_misc.py,
  fetch_xbrl.py, deals.py, pool.py, match.py, flag_splits.py, prepare.py, nulls.py, checks.py, crosscheck.py,
  selftest.py, core.py, study.py, fit.py, score.py, ritter_longrun.py, report.py, xlsx.py, common.py
- Rerun everything: `bash run_all.sh` from the folder (about 5 hours of downloads at one request a second; raw files
  go to the scratch folder and are not committed). With the raw files present: `python -I fit.py`,
  `python -I score.py`, `python -I report.py` (the project venv, `/home/user/ClaudeBot/.venv/bin/python`).
