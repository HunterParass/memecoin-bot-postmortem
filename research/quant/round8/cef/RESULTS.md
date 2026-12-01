# Closed-end fund discounts: results (Dec 1, 2026)

## The answer

1. **One rule passed the strict bar: each month, buy the 10 closed-end funds with the widest discounts.** From
   Jan 2017 to Nov 2026, after costs, **$2,000 became $8,966 (+16.3% a year)**. The basket of all such funds made
   **$3,673** (+6.3%). The same 10 funds' holdings (their NAV) made **$6,026**. Both gaps passed (P = 0.002; the bar
   was 0.01), and not one of 2,000 random picks of 10 funds did as well.
2. **It did not beat plain SPY by more than luck.** SPY made **$7,465** (+14.2% a year). The rule was ahead by
   about 2.5% a year, but that gap is luck-sized (P = 0.24). Its worst fall was a bit deeper (-28% against -24%).
3. **The discount really does close, slowly.** A fund 15% or more below its NAV was closer to NAV a year later
   **84% of the time**, by 5.5 points on average (all funds: 50%, no change). The "discount part alone" check
   (rule 5) passed too: +3.2% a year. The other three rules failed: equity funds by z-score (+12.2% a year, not
   proven against their basket), bond and muni funds (+3.7%, the same as their basket) and activist targets (+9.8%,
   not proven).
4. **The extra gain came in bursts.** Pipeline (energy) funds bought 20-30% below NAV in the 2020 crash, the
   2021-22 energy boom and the Korea Fund in 2025-26: 5 funds gave half of it. 2018, 2019, 2023 and 2024 were about
   even with the basket. Leaving energy funds out still beat the basket by 5.6% a year (checked after scoring).
5. **Big warning: the fund list is today's survivors.** Industry counts put US closed-end funds at roughly 530 in
   2016; our data has 274 of them. Most of the rest merged or closed since. That could move the result either way.
   So this is a "maybe", not money yet.

**What it means for the owner.** For the first time in about 30 tests, a rule beat its fair comparison by a wide,
non-luck margin on years it was not tuned on. But in money terms it only roughly matched SPY, with more work (about
2-3 swaps a month), more paperwork (monthly payouts, short-term gains) and a list that may flatter it. It is worth a
paper test, not real money. It has nothing to do with the memecoin bot.

**Next action for you:** reply "yes" or "no" to a 3-year paper test of rule 3 (no money; sketch below).

## How it was done

- **The funds.** Every closed-end fund listed in the US on Nov 30, 2026 that has a daily NAV symbol on Nasdaq's fund
  network (e.g. ADX's NAV is XADEX): 322 funds, typed by name as equity (106), taxable bond (93), muni (72) or
  other (51: convertibles, preferreds, mixed). Business development companies have no daily NAV and are out.
- **The data.** Daily NAVs (Nasdaq, 2000 - Nov 25, 2026); daily prices and volumes (Nasdaq from Nov 28, 2016; Yahoo
  before); distributions from Yahoo (Nasdaq's own adjusted NAV missed most of them, so the plan's fallback applied),
  counted the same way for the price and the NAV; initial Schedule 13D filings from SEC full-text search (208 by
  activists on 134 funds, after leaving out banks and insurers that bought the funds' preferred shares and the
  sponsors' own filings); 13-week T-bill rates from the US Treasury.
- **The signal.** At each month end, discount = yesterday's price / yesterday's NAV - 1 (the NAV is published after
  the close, so it is known in time). The z-score compares it with the fund's own previous L month-end discounts.
  Trade at that day's close; hold one month.
- **Eligible funds.** Price at least $2, trading regularly for 6 months, median trading at least $100,000 a day, a
  NAV no older than 3 days. Costs by liquidity: 0.10% to 0.50% each way plus 0.05% slippage, on every trade
  (rule 3 paid about 2.0% a year).
- **The split.** L (6, 12 or 36 months) and the activist holding time H (6 or 12 months) were picked on
  2003 - 2016 (L = 36, H = 12) and committed before any 2017 - 2026 return was computed. Each rule was scored once.
- **The bar** (fixed before any data): beat the equal-weight basket of the same kind of funds AND the held funds'
  own NAV return, each with P < 0.01 (5 rules, 0.05 / 5) from a block bootstrap over months, and beat 99% of 2,000
  random portfolios of the same kind of funds with the same number of funds and swaps.

## Results (test: Jan 2017 - Nov 25, 2026, 119 months, after costs)

| Rule | a year | $2,000 became | vs basket | P | vs own NAV | P | random P | Pass? |
|---|---|---|---|---|---|---|---|---|
| 1. Equity CEFs, 10 widest by z-score | +12.2% | $6,241 | +2.6% | 0.085 | +3.8% | 0.0025 | 0.002 | no |
| 2. Bond + muni CEFs, 10 widest by z-score | +3.7% | $2,863 | +0.2% | 0.44 | +1.8% | 0.11 | 0.001 | no |
| **3. All CEFs, 10 widest discounts** | **+16.3%** | **$8,966** | **+10.0%** | **0.0019** | **+4.8%** | **0.0024** | **0.0005** | **yes** |
| 4. Activist (13D) targets, 12 months | +9.8% | $5,036 | +3.3% | 0.096 | +2.4% | 0.034 | 0.0045 | no |
| 5. Discount part alone (widest z decile) | +9.1% | $4,759 | +2.6%* | 0.0002 | +3.2%* | 0.0056 | 0.0005 | yes |

\* Rule 5 is scored on its narrowing return (price return minus NAV return, after costs) against the basket's
narrowing and against zero; its total return was +9.1% a year.

| Comparison (same months) | a year | $2,000 became | worst fall (month ends) |
|---|---|---|---|
| Rule 3 | +16.3% | $8,966 | -28% |
| Rule 3's funds, NAV only | +11.8% | $6,026 | -23% |
| All CEFs, equal weight | +6.3% | $3,673 | -25% |
| Equity CEFs / bond + muni CEFs, equal weight | +9.8% / +3.6% | $5,053 / $2,844 | -30% / -26% |
| SPY | +14.2% | $7,465 | -24% |
| AGG (bonds) / MUB (munis) | +1.7% / +2.1% | $2,375 / $2,468 | -17% / -12% |
| T-bills | +2.6% | $2,579 | 0% |

Rule 3 by year: 2017 +24%, 2018 -9%, 2019 +27%, 2020 +17%, 2021 +43%, 2022 +4% (SPY -18%), 2023 +12%, 2024 +13%,
2025 +35%, 2026 (to Nov 25) +4%. Turnover about 270% a year (2-3 of the 10 funds swapped a month); 78 different funds
over the 10 years; median discount when bought -17.5%; 65% equity funds, 26% "other", 10% bond and muni.

**Where rule 3's lead came from.** Of its ~10% a year over the basket, about 6 points came from what the cheap funds
held (their NAV beat the basket's NAV: +11.8% against +6.0%), and about 4-5 points from discounts closing, after
costs. The biggest months: EMO (+90%) and TYG (+82%) in April 2020, bought about 20% below NAV in the crash.

**Checks run after the score** (not part of the bar; full table in TABLES.md section 10): trading a day later
+9.4% a year over the basket (P 0.004); only funds trading $500,000+ a day +9.7% (P 0.002); 20 funds instead of 10
+7.8% (P < 0.001); no energy or infrastructure funds +5.6% (P 0.004); without its 5 best funds +5.7% (P 0.004);
double costs +8.1% over the basket (P 0.011) but only +2.7% over own NAV (P 0.049). The same rule on 2003 - 2016
(in-sample): +7.6% a year over the basket (P 0.002).

**The average discount over time** (median fund): about -5% in calm years; narrowest 2012 (-0.9%), 2010 (-1.8%) and
2021 (-2.9%); widest 2000 (-11%), 2023 (-10.2%), 2015 (-9.7%) and 2008 (-9.5%). Before 2017 equity funds were
usually wider than bond funds (by up to 10 points in 2012); since 2017 the two have been close.

**Did wide discounts narrow?** (share of fund-months whose discount was narrower later; average change)

| Fund-months | within 6 months | within 12 months |
|---|---|---|
| All | 51% (no change) | 50% (no change) |
| Discount -10% or wider | 66% (+1.8 points) | 71% (+3.0) |
| Discount -15% or wider | 77% (+3.3) | 84% (+5.5) |
| z-score -2 or lower (36 months) | 73% (+3.4) | 73% (+4.4) |
| Test years only, -15% or wider | 71% (+1.8) | 77% (+3.6) |

**Crashes.** Sep 2008 - Mar 2009: rule 3 -21% (worst -36%), SPY -37% (worst -42%), all-CEF basket -29%; the
median discount went to -17%. Jan - Jun 2020: rule 3 -3% (worst -28%), SPY -3% (worst -19%), basket -10%; the
median discount went from -4% to -9%. 2022: rule 3 +4%, SPY -18%, basket -20%. Discounts widen in crashes, so CEFs
fall more than their holdings; the widest-discount funds then recovered faster.

## Against our other options (Jan 2017 - Nov 2026, $2,000)

| Option | Result | Worst fall |
|---|---|---|
| Rule 3 (10 widest-discount CEFs) | $8,966 (+16.3% a year) | -28% |
| SPY | $7,465 (+14.2%) | -24% |
| BTC (from the round 8 earnings study) | about $114,700 (+50% a year) | -83% |
| SOL (from Apr 2020, same source) | about $150,500 | -96% |
| Staking SOL | about +5% a year on top of SOL's price | as SOL |
| The memecoin rule | about -5% a trade | |

Rule 3 is far better than the memecoin rule and about level with SPY; crypto made far more in these years with far
deeper falls.

## What it would take in practice ($700 - $2,000)

- A broker that sells US-listed shares (NYSE) with no or tiny commissions. 10 funds of $70 - $200 each; most CEF
  shares cost $5 - $30, so whole shares work. A $1 commission on a $70 position is 1.4% each way, which would eat
  most of the edge; at $200 positions it costs about 1-3% a year.
- Once a month (15 - 30 minutes): list each fund's discount from free NAV data (Nasdaq's "X...X" NAV symbols or the
  sponsors' sites), buy the 10 widest that trade at least $100,000 a day, sell the ones that dropped out. About
  25-30 swaps a year (50-60 trades).
- Taxes are not in these numbers. The funds pay out about 7-8% a year in cash. Outside the US, the US often withholds
  15-30% of that at source (about 1-2.5% a year), and monthly swaps create short-term gains. Check your own rules.
- Expect years like 2018 (-9%) and drops like March 2020 (-28% at the worst month end), and long flat stretches.

## A forward paper test (proposal only; nothing built)

- **Rule:** exactly rule 3 as frozen here (frozen.json), on all US-listed CEFs with a daily NAV, including funds that
  later merge or close (record them until they stop trading; this removes the survivorship doubt).
- **Record each month end:** the 10 picks, each one's discount, closing price, bid and ask at the close, NAV,
  distributions; the equal-weight all-CEF basket; the picks' NAV return; SPY; any fund deaths or tender offers.
- **How long:** 36 months, no early verdict (looks at 12 and 24 months for information only). Even if the edge is as
  big as in 2017-2026, 36 months gives roughly even odds of reaching P < 0.05, so a miss would not prove it wrong.
- **The bar:** beat the all-CEF basket and the picks' own NAV, each with P < 0.05 (same block bootstrap), using the
  recorded bid/ask instead of the modelled costs, and not trail SPY by more than 3% a year.
- A cheaper first step, before any paper test: find a free source of price and NAV histories for the dead funds
  (2017-2026 mergers and liquidations) and rerun rule 3 on the full list.

## Honesty

- **Tried:** 5 rules fixed before any data (k = 5, so P < 0.01 each). In the fit period, 3 z-score windows and 2
  activist holding times. Nothing else was chosen. Each rule was scored once on the test years (Dec 1, 2026, 00:31
  UTC), after the fit choices were committed (00:28 UTC).
- **Changed before scoring** (PLAN.md Amendments 1-5, each before any return was computed): fund matching rules and
  38 type fixes by name; split handling; who counts as an activist (banks holding preferred shares left out);
  data end Nov 25; Yahoo dividends instead of Nasdaq's adjusted NAV (the plan's own fallback, after only 55% of
  payouts matched); glitch and split clean-up after data checks (e.g. ETV's NAV shown as $0.01 for days, crash days
  mistaken for splits).
- **Looked at after scoring:** where rule 3's gain came from and seven robustness checks (inspect_rule3.py,
  robust.py). They do not change the verdict; they are reported as they came out.
- **Seen before the plan:** only source probes (ADX's first NAV rows in 2000, its price rows in late 2016, fund
  names and counts, SEC search formats).

## Limits

- **Survivorship (the big one).** 274 funds had a discount at the end of 2016 in our data; industry counts (ICI)
  were roughly 530 US CEFs then. Missing funds were merged, liquidated, opened up or converted. Many of those exits
  happened at or near NAV, which would have paid discount buyers; others followed losses. The direction is unknown.
- Pre-2017 prices come from Yahoo with its split adjustments undone; 8 funds (e.g. GAB, GUT, RVT) had price scales
  that did not line up and have no history before Nov 28, 2016.
- Trades are assumed at the closing price plus modelled costs; real fills in thin funds can be worse (double costs
  roughly halved the discount part of the edge).
- Distributions come from Yahoo (amounts rounded to 3 decimals); taxes are ignored.
- Fund types come from names (with 38 fixes by hand); rule 3 does not use types.
- One market, one decade of test data, monthly rebalancing only; the gain is concentrated in a few episodes.

## Sources

- Nasdaq Trader symbol directory: https://www.nasdaqtrader.com/dynamic/symdir/nasdaqlisted.txt and
  https://www.nasdaqtrader.com/dynamic/symdir/otherlisted.txt
- Nasdaq public API (keyless): fund screener https://api.nasdaq.com/api/screener/mutualfunds ; NAV and price history
  https://api.nasdaq.com/api/quote/XADEX/historical?assetclass=mutualfunds (NAV symbols) and
  https://api.nasdaq.com/api/quote/ADX/historical?assetclass=stocks (prices, last 10 years); symbol lookup
  https://api.nasdaq.com/api/autocomplete/slookup/10?search=X...
- Yahoo chart API: https://query1.finance.yahoo.com/v8/finance/chart/ADX?interval=1d&events=div,split
- SEC EDGAR full-text search: https://efts.sec.gov/LATEST/search-index?keysTyped=ADX and
  https://efts.sec.gov/LATEST/search-index?forms=SC%2013D,SCHEDULE%2013D&ciks=0000002230
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_bill_rates&field_tdr_date_value=2026&page&_format=csv
- Tried and not used: CEFConnect's API (bot block), Stooq (JavaScript bot check).
- Thompson (1978), "The information content of discounts and premiums on closed-end fund shares", Journal of
  Financial Economics 6. Lee, Shleifer & Thaler (1991), "Investor sentiment and the closed-end fund puzzle", Journal
  of Finance 46. Pontiff (1995), "Closed-end fund premia and returns", Journal of Financial Economics 37. Pontiff
  (1996), "Costly arbitrage: evidence from closed-end funds", Quarterly Journal of Economics 111. Bradley, Brav,
  Goldstein & Jiang (2010), "Activist arbitrage: a study of open-ending attempts of closed-end funds", Journal of
  Financial Economics 95. ICI Fact Book (fund counts).
- BTC and SOL figures: research/quant/round8/pead/RESULTS.md.

## Files and rerun

In research/quant/round8/cef/: PLAN.md (plan and amendments), RESULTS.md, TABLES.md (all tables), universe.csv
(322 funds), frozen.json (type fixes, non-activist filers, L and H), filings_13d.csv and ciks.csv, checks.json,
train_results.json, results.json, describe.json, inspect.json, robust.json; scripts below.

```
P="/home/user/ClaudeBot/.venv/bin/python -I"; R=<scratch>/r8cef   # raw downloads, not committed
$P fetch_lists.py $R                      # listed securities + Nasdaq fund screener pages
$P universe.py $R                         # universe.csv (+ frozen.json fixes)
$P fetch_nasdaq.py $R nav; $P fetch_nasdaq.py $R price
$P fetch_sec.py $R; $P fetch_tbill.py $R
./yahoo_loop.sh $R                        # or: $P fetch_yahoo.py $R/yahoo @<ticker list>
$P prepare.py $R                          # panel + checks.json
$P selftest.py $R; $P dryrun.py $R        # engine checks on made-up data
$P fit.py $R                              # fit period: L, H into frozen.json
$P test.py $R                             # the one-time score: results.json
$P describe.py $R; $P inspect_rule3.py $R; $P robust.py $R; $P report.py
```
