# Closed-end fund discounts: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** US closed-end funds (CEFs) trade on the stock exchange at a price that often differs from the value
of what they hold (their net asset value, NAV). Does buying the funds with the widest discounts (against their own
history, or in absolute terms), rebalanced monthly, beat (a) the same funds' own NAV returns, (b) an equal-weight
basket of all CEFs, and (c) SPY (and a bond benchmark for bond CEFs), after costs, on years not used to choose the
rule (Jan 2017 - Nov 2026)?

Background: Thompson (1978) found that buying the widest-discount CEFs beat the market; Lee, Shleifer & Thaler
(1991) tied discounts to small-investor sentiment; Pontiff (1995) found wide discounts predict higher fund returns
as the discount narrows. Activists (Bulldog, Karpus, City of London, Saba and others) buy discounted CEFs and push
for tender offers, liquidations or open-ending, which closes the gap.

Written before any price or NAV history was downloaded for the study. Probing which sources answer showed:
CEFConnect's public API answers with a bot-block page (not used); Stooq did not answer; Nasdaq Trader's mutual fund
symbol file is gone; Nasdaq's public API serves CEF NAV symbols (e.g. XADEX for ADX) back to Jan 2000 with a
distribution-adjusted close, but stock prices only for the last 10 years (from Nov 28, 2016; an older date range
returns nothing) and no dividend history for NYSE symbols. Seen on screen while probing (no return computed):
ADX's NAV rows for the first days of Jan 2000, ADX's price rows for late Nov - early Dec 2016, the XADEX quote for
Nov 30, 2026 (down 6.1% on the day: a year-end distribution), the span of the NAV history of XBFKX (May 2003 - Nov
2026), the names of Nasdaq's 432 five-letter "X...X" fund symbols, Yahoo's reply header for ADX (one request; then
Yahoo answered 429 "too many requests"), SEC search hits for one merged fund (Deutsche High Income Opportunities:
13D filings by Saba, Bulldog and SIT in 2015-2017) and the first three hits of a June 2025 "SCHEDULE 13D" search.
Yahoo price files for the candidate tickers may be downloaded before this plan is committed (to fit around other
studies' use of Yahoo); none is opened or used before the commit. Anything changed later goes in the Amendments
table at the end, with the time and whether it was decided before any of its data was read.

## 1. Rules for this work

Public, keyless sources only, about one request a second, User-Agent "research-script/1.0" (no name, email or
contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8cef/<source>/`), are never committed, and are deleted at the end. Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Span |
|---|---|---|
| Listed securities (the CEF tickers) | Nasdaq Trader symbol directory, `nasdaqlisted.txt` and `otherlisted.txt` (Nov 30, 2026): ETF = N, Test Issue = N | today's listings |
| NAV symbols and fund names | Nasdaq's public mutual-fund screener (`api.nasdaq.com/api/screener/mutualfunds`): the 5-letter symbols "X...X" of the Nasdaq Fund Network; for a listed fund-like name with no match, one Nasdaq symbol lookup (`api.nasdaq.com/api/autocomplete/slookup`) | today's list |
| NAV, daily | Nasdaq `api.nasdaq.com/api/quote/<NAV symbol>/historical?assetclass=mutualfunds`: close = NAV, adjustedClose = NAV with distributions reinvested | 2000 - Nov 27, 2026 |
| Price and volume, daily, from Nov 28, 2016 | Nasdaq `.../quote/<ticker>/historical?assetclass=stocks` | Nov 28, 2016 - Nov 27, 2026 |
| Price and volume, daily, before Nov 28, 2016 | Yahoo chart API (one request per fund, gently; also its dividend events, used as a cross-check) | 2000 - Nov 2016 |
| Distributions | Derived from Nasdaq's NAV adjustment factor (same ex-dates and amounts for the shares and the NAV): on an ex-date e, D_e = NAV_close(e-1) x (1 - f(e-1)/f(e)), where f = adjustedClose / close. Amounts below 0.02% of NAV are rounding and ignored | 2000 - 2026 |
| Activist filings | SEC full-text search (`efts.sec.gov`): each fund's CIK from its entity lookup (`?keysTyped=<ticker>`, exact ticker match); then every filing of form "SC 13D" (to early 2025) and "SCHEDULE 13D" (after) with that CIK, keeping initial filings (not /A) where the fund is the subject (the first display name). Each search is run twice and merged (the index gave different totals on repeat probes) | 2001 - Nov 2026 |
| SPY, AGG, MUB (benchmarks) | Yahoo adjusted close (dividends reinvested) | |
| T-bills | US Treasury daily bill rates CSV (13-week, `home.treasury.gov`), as a monthly return | |

## 3. Universe (decided before any return)

**Which funds.** A listed ticker T is a CEF if one Nasdaq NAV symbol S matches it: the fund names share at least
60% of their words after dropping generic words (fund, trust, inc, income, common shares, of beneficial interest,
the, and, ...) (Jaccard >= 0.6), or S = "X" + T + "X" and they share at least 30%. Each NAV symbol goes to its best
match only. Unlisted interval funds and extra share classes have no listing and drop out; BDCs have no daily NAV
symbol and drop out. The list, with the matched names, is written to `universe.csv` and checked by eye (names only)
before any history is read.

**Survivorship gap (unavoidable here).** The list is today's (Nov 30, 2026). CEFs that merged, liquidated, open-ended
or converted before today are missing: there is no free keyless list of dead CEFs with their price and NAV
histories. Industry counts put US CEFs at roughly 600+ in the late 2000s and roughly 400 today, so a third or more
of the funds alive in the early years are missing. The direction is unclear: dead funds were often the
wide-discount ones, and many died by tender offer, liquidation or merger at or near NAV (a gain the rules miss),
while others were small funds that did badly. The equal-weight basket has the same gap, so the comparison with it
is less biased than the absolute returns. Reported as a count by year.

**Fund type (from the NAV symbol's fund name; first rule that fires; lower case):**
1. muni: municipal, muni (prefix: MuniYield, MuniHoldings, ...), tax-free, tax free, tax-exempt, tax exempt, amt-free
2. bond: bond, credit, debt, high yield, high income, floating, loan, mortgage, government, treasury, fixed income,
   senior, duration, investment grade, multi-sector, multisector, strategic income, global income, clo
3. other (hybrid): convertible, preferred, balanced, allocation, multi-asset
4. equity: equity, stock, dividend, growth, value, covered call, option, buy-write, buywrite, overwrite, premium,
   infrastructure, utilit, real estate, realty, reit, propert, energy, mlp, midstream, health, technology, tech,
   science, all-star, all star, gold, precious metals, resources, commodit, real asset, small cap, small-cap,
   mid cap, large cap, s&p, dow 30, nasdaq, financial, bank, private equity, venture
5. bond: income (an "Income Fund" with none of the words above)
6. equity: anything else (general and country funds such as "Adams Diversified", "The Korea Fund")
Misfires are fixed by hand from the name and the fund's stated strategy only (no returns), listed with a reason in
`frozen.json` before any history is read. "Bond CEFs" (variant 2) = muni + bond. "Other" funds are only in the
all-CEF variants and baskets.

**Eligible on a decision date d** (all variants and baskets): price and NAV on the trading day before d (d-1), the
NAV dated no more than 3 trading days before d-1; price at least $2; at least 6 months since the first price (skips
the post-IPO slide); median daily dollar volume over the 63 trading days to d-1 of at least $100,000 and trades on
at least 50 of those days; discount between -60% and +150% (else treated as bad data); no unresolved price/NAV scale
jump in the 13 months to d (below).

**Data screens.** A one-day spike in P/NAV (the ratio moves more than 25% and moves back the next day) is a bad
print: that day's discount is treated as missing. A lasting jump in P/NAV by more than 25% (a split applied to one
series and not the other) makes the fund ineligible for 13 months from the jump. Yahoo and Nasdaq prices are
compared on their overlap (Nov 28, 2016 onward): if their ratio is a clean split factor, Yahoo's earlier prices are
rescaled by it; if it is neither 1 nor a clean factor (more than 2% off on the median day), the fund has no history
before Nov 28, 2016. All counts go to `checks.json`.

**NAV dating check.** NAV is struck at the close and published that evening. Equity CEFs' daily NAV changes are
correlated with SPY's at lags -1, 0 and +1; if the NAV series turns out dated a day early, it is shifted a day later
before anything else (and logged).

## 4. Definitions

- **Decision date d**: the last trading day of each month. Trades happen at d's closing price. Holding month: d to
  the next decision date d'. The data end is Nov 27, 2026 (treated as November's decision date).
- **Discount** known at d: delta_d = P(d-1) / NAV(d-1) - 1, both from the day before (NAVs are published after the
  close, so d-1's NAV is known before d's close; skipping a day also keeps out bid-ask bounce).
- **Discount z-score**: z_d = (delta_d - mean) / sd, mean and sd over the fund's previous L month-end discounts
  (same d-1 convention; at least 80% of the L months present; sd > 0).
- **Returns**: price total return = daily (P_t + D_t) / P_(t-1), distributions reinvested at the ex-date close;
  NAV total return = Nasdaq's adjusted NAV, adjNAV(d') / adjNAV(d). A fund whose price ends inside a month earns its
  last return, then T-bills to month end.
- **Costs (fixed now)**: each side, by the fund's median daily dollar volume over the 63 trading days to d-1:
  at least $5M: 0.10%; $1M-$5M: 0.20%; $250k-$1M: 0.35%; under $250k: 0.50%; plus 0.05% slippage on every trade.
  Charged on the traded amount |target weight - drifted weight| at every rebalance, the first purchase included.
  No commission, no tax. The equal-weight baskets and the random portfolios pay the same costs. Own-NAV returns are a
  measurement and pay none.
- **Turnover**: the traded share of the portfolio per year (one side).

## 5. The rules (k = 5, fixed now)

Each is long only, equal weight, rebalanced at every decision date.
1. **Equity, z-score**: equity CEFs at a discount (delta_d < 0); the 10 with the lowest z_d.
2. **Bond (muni + taxable), z-score**: the same among muni and bond CEFs.
3. **All CEFs, absolute discount**: the 10 with the most negative delta_d, any type.
4. **Activist targets**: every eligible fund with an initial 13D filed in the H months up to and including d-1
   (filing date <= d-1). Equal weight, no cap. In a month with none: the all-CEF equal-weight basket.
5. **The discount part alone**: all CEFs at a discount, the lowest decile of z_d (n = max(10, round(10% of those
   with a z-score))); scored on the narrowing return = the net price return minus the same funds' NAV return. This
   checks that any edge comes from the discount closing, not from what the funds hold.
If fewer funds than the target count are eligible, all eligible ones are held; if none, T-bills.

## 6. Benchmarks and nulls

- **Equal-weight basket** of all eligible CEFs (for rules 3, 4, 5) or of the same type (rule 1: equity; rule 2:
  muni + bond); same monthly rebalance and costs. The other basket is reported too.
- **Own NAV**: the equal-weight NAV total return of exactly the funds held, no costs.
- **Random CEFs of the same type**: 2,000 random portfolios drawn from the same eligible pool as the rule (with the
  delta < 0 condition for rules 1, 2, 5), the same number of funds each month, and the same number of funds
  replaced each month (positions to drop and new funds picked at random); same costs.
- **SPY** (all rules), **AGG** and **MUB** (rule 2), T-bills (Sharpe ratios, idle cash).

## 7. Time split and what is fitted

- **Fit**: holding months up to Dec 2016 (decision dates through Nov 30, 2016), from the first month every rule
  can be formed (NAVs start Jan 2000). Two things are chosen there, nothing else: the z-score window
  L in {6, 12, 36} months (one L for rules 1, 2 and 5: the best average of rules 1 and 2's mean monthly net excess
  over their same-type basket, over the months where all three L exist) and the activist holding time H in
  {6, 12} months (rule 4's best mean net excess over the all-CEF basket). Ties go to the longer window.
- **Test (scored once)**: holding months Jan 2017 - Nov 2026 (119 months; first decision Dec 30, 2016). Fit
  results, the chosen L and H and the eligible counts are committed (`frozen.json`, `train_results.json`) before
  any test-period return is computed.

## 8. The bar (per rule; alpha = 0.05 / 5 = 0.01)

On the 119 test months, with d_t = rule's monthly net return minus the benchmark's:
- **P_basket < 0.01**: mean d_t against the equal-weight basket (rules 1, 2: same type; 3, 4, 5: all CEFs) is
  positive with a one-sided P below 0.01 from a centred circular block bootstrap over months (block 6 months,
  10,000 draws, seed 20261130).
- **P_NAV < 0.01**: the same against the held funds' own NAV return.
- **Random < 0.01**: fewer than 1% of the 2,000 random same-type portfolios reach the rule's mean monthly net
  return (the uncentred check: centred bootstrap P's mislead for path-dependent gaps).
For rule 5 the scored series is the narrowing return: it must beat zero (P_NAV), the basket's own narrowing return
(P_basket), and the random portfolios' narrowing returns, each below 0.01.
A rule passes only if all three hold. SPY, AGG, MUB are reported with the same P (for information, not the bar).

## 9. What gets reported

- The average discount over time (equal-weight mean and median, all CEFs and by type), and the count of funds.
- How often wide discounts narrowed within 6 and 12 months: fund-months with delta <= -10%, with z <= -2, and the
  rules' picks, against the base rate of all fund-months (share narrower later; average change).
- Each rule's net results (a-year return, Sharpe, worst fall, turnover, cost drag), against every benchmark, by
  year; fit and test; $2,000 from Dec 30, 2016 to Nov 27, 2026.
- 2008 and 2020: the discount path (Sep 2008 - Mar 2009, Feb - Apr 2020) and the rules' falls.
- Comparison with SPY, BTC, SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade).
- If a rule passes: a forward paper-test sketch (proposal only).

## 10. Fallbacks (fixed now)

- **Yahoo unavailable.** If, after retries spread over at least 3 hours, Yahoo serves pre-Nov-2016 prices for fewer
  than 60% of the funds listed before 2014, there is no fit period: L = 12 and H = 12 (the usual practitioner
  choices) are frozen, the test runs Jan 2018 - Nov 2026 on Nasdaq prices only (Dec 2016 - Dec 2017 is the z-score
  warm-up), and 2008 is not reported.
- **NAV-derived distributions.** On the overlap with Yahoo's dividend events, a derived distribution "matches" if it
  falls on the same ex-date (+-1 trading day) and its amount is within 2% (or $0.002). If fewer than 90% match,
  Yahoo's dividends are used for both the price and the NAV total return (NAV TR = (NAV_t + D_t) / NAV_(t-1)).
- **Nasdaq NAV symbol has too little history**: a fund enters when its data starts; nothing is filled in.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 2026 ~22:05 | **Amendment 1 (fund matching).** (a) The "X" + ticker + "X" symbol convention takes priority over name matching whenever that ticker is listed and its listed name says "Fund", or shares a word with the NAV name and reads like a fund (trust, income, municipal, portfolio, investors, capital, beneficial): renamed funds share few words (Royce Value Trust -> "Royce Small-Cap Trust", Swiss Helvetia -> "Total Return Securities Fund", MFS -> Aberdeen), and the 30% bar missed them, while the name rule alone matched BlackRock's NY muni symbol to its California fund (MUC). (b) One manual match by name: GBAB -> XGBAX (its former name). (c) The 38 type fixes by hand are in `frozen.json`. Result: 322 funds (106 equity, 93 bond, 72 muni, 51 other). Listed CEFs with no Nasdaq NAV symbol (e.g. JOF, MXF, TWN, TSI) and BDCs stay out | Yes: only names and symbols were read; no price or NAV history had been downloaded |
| Nov 30, 2026 ~22:15 | **Amendment 2 (splits).** Nasdaq's and Yahoo's series may treat share splits differently, which section 3's screen would only half fix (the discounts before a split would stay on the wrong scale and could look like huge discounts). Now: (a) each daily series (price, NAV, adjusted NAV) that jumps by a clean split factor (within 2% of 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 20 or their inverses, a move over 40%) while its companion series moved under 15% or by the same factor is put back on one scale (all earlier values multiplied by the factor), before distributions are derived; (b) a lasting P/NAV jump over 25% that is still a clean factor after that makes the fund's earlier discounts invalid and the fund ineligible for 13 months from the jump; (c) a lasting P/NAV jump that is not a clean factor is a real move (e.g. a tender-offer announcement or a crash day) and is kept. Counts in `checks.json` | Yes: written before any price or NAV history was parsed |
| Nov 30, 2026 ~22:40 | **Amendment 3 (who counts as an activist).** SEC search found 346 initial 13Ds on 176 of the 322 funds, but 138 were filed by holders who are not discount activists: banks and insurers that bought the funds' preferred shares (Bank of America alone filed 64, mostly in the 2010-2011 auction-rate-preferred and VRDP wave), private buyers of preferreds or notes (Barings/Babson, Brigade, JMB, MetLife, Eagle Point), and each fund's own sponsor or insiders (Gabelli, Charles Royce, James Dondero, Spencer Davidson, Franklin). Rule 4 now uses only the other 208 filings (134 funds: Saba, Karpus, Bulldog, City of London, SIT, Western Investment and others); the excluded names are listed in `frozen.json` | Yes: decided from filer names and filing dates only; no price had been parsed and no return computed |
| Nov 30, 2026 ~23:35 | **Amendment 4 (data end; Yahoo use).** Nasdaq's price histories end on Nov 25, 2026 (the half day after Thanksgiving, Nov 27, is not in them), so the last decision date and the end of the last holding month is Nov 25, not Nov 27 (119 test months either way). Yahoo answered "429 too many requests" from 21:57 to 23:10 (shared with other studies); it is asked only for the 283 funds that traded before 2017 plus SPY, AGG and MUB, through a slow retry loop (`yahoo_loop.sh`) (in the end all 322 funds were fetched, the last 14 for their dividends under Amendment 5) | Yes: no return computed |
| Dec 1, 2026 ~00:25 | **Amendment 5 (data cleaning, after the data checks).** (a) The section-10 distribution fallback fired: only 55% of Yahoo's dividend events matched Nasdaq's NAV adjustment (Nasdaq's adjusted NAV holds almost no distributions before 2015 and misses many after), so Yahoo's dividends (all 322 funds have them) drive both the price and the NAV total return, each amount put on the split-fixed scale. (b) Yahoo's split adjustments are undone (Yahoo also books rights offerings as small "splits"), so Yahoo prices are as traded, like Nasdaq's NAVs. (c) The split fix of Amendment 2 misfired on crash days (Oct 13, 2008 and March 2020 moved some funds by 1.5x or 2x in a day) and on NAV glitches (ETV's NAV shown as $0.01 for days); now a series is put back on one scale only at a share split Yahoo lists (the jump within 5 trading days, within 10% of the split ratio). (d) Bad values are dropped: a day whose NAV/price is below 1/4 or above 4 while the ratio around it is normal, and one-day spikes (over 40% from both neighbours, which agree within 10%). (e) A fund's first price is its first day of regular trading (Nasdaq shows placeholder prices without volume before some listings). Counts in `checks.json` | Yes for returns: no strategy, basket or fund-level holding-month return had been computed; only data checks (spans, splits, daily extremes, distribution yields by year) had been looked at |
