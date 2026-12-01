# Closed-end funds at the turn of the year: the plan, fixed before any return was computed (Dec 1, 2026)

**Question.** Closed-end fund (CEF) discounts are said to widen in December, when individual holders sell losers
to book tax losses, and to narrow in January, when the selling stops (Brauer & Chang 1990; Starks, Yong & Zheng
2006 for municipal CEFs). Does buying the CEFs whose discount widened the most from mid-November to late December
(or simply the widest discounts around Dec 20), and selling at the end of January, beat (a) the all-CEF basket and
(b) the same funds' own NAV over the same weeks, after costs, on year-ends not used to set the rule? And how much of
round8/cef's rule 3 (each month, the 10 widest discounts; +10.0% a year over the basket in 2017-2026) came in
December and January?

Background read in full before this plan: round8/cef's and round8/cefevents' PLAN.md, RESULTS.md and TABLES.md.
Seen there (so not "unseen" data): rule 3's results by year, and the monthly median discount of all CEFs in three
crash windows, among them Dec 2008 -14% then Jan 2009 -6%, and Nov 2022 -7% then Dec 2022 -10%. Nothing about
December or January as a whole was shown there. Before this plan was committed, only source probes were made (one
Yahoo and one Nasdaq request, HTTP status codes only), and the Nasdaq, Yahoo and Treasury downloads were started
(from ~02:31 UTC) into the scratch folder; none is opened before this commit. Later changes go in the Amendments
table at the end, with the time and whether they were decided before any of their data was read.

## 1. Rules for this work

Public, keyless sources only, about one request a second, User-Agent "research-script/1.0" (no name, email or
contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8cefjan/<source>/`), are never committed and are deleted at the end. round8/cef's scripts are
reused read-only (run with `python -I -B`, so nothing is written into its folder). Nothing here touches the memecoin
bot, its data or memecoins.

## 2. Data (exactly as round8/cef)

| What | Source |
|---|---|
| Funds | round8/cef's 322 listed CEFs with a Nasdaq NAV symbol (`../cef/universe.csv`), typed equity 106, bond 93, muni 72, other 51 |
| NAV, daily, 2000 - Nov 2026 | Nasdaq public API, NAV symbols "X...X" (`api.nasdaq.com/api/quote/<sym>/historical?assetclass=mutualfunds`) |
| Price and volume from Nov 28, 2016 | Nasdaq public API (`assetclass=stocks`) |
| Price and volume before Nov 28, 2016; distributions; splits; SPY, AGG, MUB | Yahoo chart API, one request per symbol (325 in all), ~1.5 s apart, stopping after 5 failures in a row |
| T-bills | US Treasury daily bill rates (13-week) |

The daily panel is built by round8/cef's `prepare.py`, unchanged (its data checks are written to
`panel_checks.json` here and compared with round8/cef's `checks.json`: they should match). Its rules apply: Yahoo's
dividends drive both the price and the NAV total return (round8/cef Amendment 5), split fixes, glitch screens,
Yahoo prices before Nov 28, 2016 and Nasdaq's after.

**Survivorship gap.** The list is today's survivors. round8/cefevents' census (from SEC filings) counted 521 listed
CEFs alive at the end of 2016, of which 284 are in this list; 219 (42%) left in 2017 - Nov 2026, almost all by
merger, conversion or liquidation at or near NAV. Funds that died before 2016 are missing from the fit years and
from the census. For each test year-end the report gives the count of eligible funds here against the census count
of listed CEFs alive then. Dead funds' year-end behaviour is unknown: funds that did badly (the likeliest tax-loss
targets) may have merged more often, so the gap could push either way; the basket shares it.

## 3. Definitions (only information known at entry)

- **Year-end Y** (Y = 2002 ... 2025): reference day r = the last trading day on or before Nov 15 of Y; entry day
  e = the trading day of December Y nearest Dec 20 (a tie goes to the earlier day), or for variant 5 the last
  trading day of December Y; exit day x = the last trading day of January Y+1. Trades at the closing price of e
  and x.
- **Discount known at entry**: delta(e) = P(e-1) / NAV(e-1) - 1, price and NAV of the trading day before e (NAV at
  most 3 trading days old), as round8/cef (`core.Panel.discount_at(e-1)`). Reference discount: delta(r) =
  P(r) / NAV(r) - 1 (same function on day r).
- **Widening**: w = delta(e) - delta(r), in points (more negative = widened more).
- **Eligible at e** (round8/cef's screens, on day e-1): price at least $2; at least 126 trading days since regular
  trading began; NAV at most 3 trading days old; median daily dollar volume over the 63 trading days to e-1 at
  least $100,000, traded on at least 50 of them; discount between -60% and +150% and not a flagged bad print; no
  unresolved price/NAV scale jump in the previous 273 trading days.
- **Returns, e to x**: price total return with distributions reinvested on the ex-date (round8/cef's index, the
  same Yahoo distributions as the NAV return); a fund whose prices stop earns its last return, then T-bills to x.
  Own NAV: the distribution-adjusted NAV, ANAV(x) / ANAV(e) - 1 (NAV of e's close to x's close).
- **Costs (fixed now, as round8/cef)**: each side, by the fund's median daily dollar volume over the 63 trading
  days to e-1: at least $5M 0.10%; $1M - $5M 0.20%; $250k - $1M 0.35%; under $250k 0.50%; plus 0.05% slippage.
  Net = (1 - c)(1 + r)(1 - c) - 1. No commission, no tax. Equal weight across the picks.

## 4. The rules (k = 5, fixed now)

Each buys equal weights at e and sells at x. If fewer funds than 10 qualify, all are held.
1. **V1, widening, all CEFs**: among eligible funds at a discount at entry (delta(e) < 0) with a valid delta(r),
   the 10 with the most negative w. Entry near Dec 20.
2. **V2, widest, all CEFs**: among eligible funds, the 10 with the most negative delta(e). Entry near Dec 20.
3. **V3, widening, equity CEFs only**: V1 within equity CEFs.
4. **V4, widening, muni CEFs only**: V1 within muni CEFs.
5. **V5, widening, entry on the last trading day of December**: V1 with e = the last trading day of December
   (the widening runs from Nov 15 to the day before it).

The brief's later variants (equity, muni, last-day entry) are applied to the widening signal because widening is
the tax-loss mechanism; the widest-discount signal is V2 only.

## 5. Benchmarks and nulls

- **Basket**: equal weight of every eligible CEF at e (V3: eligible equity CEFs; V4: eligible muni CEFs), held e
  to x, **no costs** (the buy-and-hold alternative; stricter for the rule). The all-CEF basket is reported for V3
  and V4 too.
- **Own NAV**: the equal-weight NAV total return of exactly the funds picked, no costs.
- **Random picks**: 2,000 random portfolios; each picks, every year-end, as many funds as the rule at random from
  the rule's own pool (V1, V3, V4, V5: eligible, discount below zero, same type; V2: all eligible), same dates and
  costs. Statistic: the mean net return over the year-ends.
- **Placebo months**: the V1 and V2 rules moved to every other month m (entry nearest the 20th of m, widening from
  the last trading day on or before the 15th of m-1, exit the last trading day of m+1), same screens, basket and
  costs. Reported by month (information, not the bar): if December-January is not above the other months, the
  seasonal adds nothing beyond the all-year discount effect of round8/cef.
- **SPY** and **T-bills** over the same weeks (information).

## 6. Time split (nothing is fitted)

All dates, signals and counts come from the brief and the literature, so no choice is fitted. Year-ends with
January in 2003 - 2016 (Y = 2002 ... 2015, 14 year-ends) are scored first as in-sample evidence, and their
results committed (`fit_results.json`) before any test year-end return is computed. **Test (scored once)**:
year-ends Dec 2016 - Jan 2017 through Dec 2025 - Jan 2026 (Y = 2016 ... 2025, **10 year-ends**).

**How little data this is.** Ten year-ends are ten numbers. A real edge of 1.5% per year-end with a year-to-year
spread of 3% would give a t-statistic around 1.6 on average, far from the ~2.8 needed for P < 0.01: such an edge
would pass less than one time in five. Only a large edge that shows up nearly every year can pass; a fail does not
prove there is no effect.

## 7. The bar (each rule; alpha = 0.05 / 5 = 0.01)

On the 10 test year-ends, with per-year gaps d = the rule's net return minus the benchmark's:
- **Basket**: mean d > 0 with a one-sided P < 0.01 from a centred bootstrap over years (i.i.d. resampling of the 10
  year-ends, 10,000 draws, seed 20261201).
- **Own NAV**: the same against the picks' own NAV return.
- **Sign-flip check (stricter than the brief)**: for both gaps, the exact sign-flip P (all 1,024 sign patterns of
  the 10 gaps; the share with a mean at least the observed) < 0.01. A bootstrap over only 10 numbers is too
  optimistic, so both must hold.
- **Random picks (uncentred)**: the share of the 2,000 random portfolios whose mean net return over the 10
  year-ends is at least the rule's, (1 + count) / 2,001, < 0.01.
A rule passes only if all hold.

## 8. What gets reported

- The discount path from Nov to Feb by year (median and mean over the funds eligible at e, at Nov 1, Nov 15, Dec 1,
  the day before e, the last day of December, Jan 15, the last day of January and of February; all funds, equity,
  muni, bond), and its average over fit and test years. Test-year paths are computed only after the one-time score.
- Each rule's result for every year-end (picks, their discounts and widening, net, basket, own NAV, SPY, T-bills),
  fit and test, and the bar.
- The share of round8/cef rule 3's gain over the basket that came in December and January holding months (rule 3
  rebuilt with round8/cef's own code on this panel and checked against its published numbers), fit and test years,
  against the 2/12 expected if spread evenly; the overlap of this study's picks with rule 3's end-of-December picks.
- Dollars on $2,000 (per year-end trade, and a 10-year account that sits in T-bills outside the trade), against
  the basket, SPY over the same weeks, holding SPY all year, staking SOL (~5% a year) and the memecoin rule
  (~-5% a trade).
- The tax point in general terms (no country assumed).
- If a rule passes: a forward paper-test sketch (proposal only).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 2026 ~02:58 | **Note (timing, no change).** Downloads finished at ~02:57; the panel's data checks came out identical to round8/cef's `checks.json`. In-sample year-ends scored and committed with `frozen.json` at 02:58:54; nothing was chosen from them | Yes |
| Dec 1, 2026 ~03:01 | **Note (data fault found after the score; the scored test is unchanged).** Reading the discount paths after the one-time test score (02:59) showed Nasdaq's NAV series carrying the market price for up to 71% of funds from Oct 8, 2013 to Jun 19, 2014 (the discount reads 0; normally 0.3% of funds a day), and for 12% of funds on Dec 6, 2021. No test-year rule date is touched. All dates of the in-sample year-end 2013/14 are, so the in-sample results are also reported without it (`checks.py`, labelled after the score). round8/cef used the same data, so its 2013-14 fit months carry the fault too | No: found after the test score; nothing scored was changed |
