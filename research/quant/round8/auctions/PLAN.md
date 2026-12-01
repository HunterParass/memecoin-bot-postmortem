# The Treasury auction cycle with plain bond ETFs: plan (Dec 1, 2026)

Written Dec 1, 2026, about 02:50-02:58 UTC and committed (c509d0c, 02:58) before any ETF price, dividend, yield or T-bill rate was
downloaded or read. Before writing it I read: the paper (below), one row of the auction API's field list (to get the
field names right) and the two fund pages' cost facts (spread, fee, duration). Later changes go in the Amendments
table at the end, with the time and whether they were decided before any of their data was read.

Long only, no leverage: each rule is 100% in one bond fund or 100% in T-bills. Nothing is built or traded.

Not repeated here: the Fed-meeting drift and CPI/jobs-day rules (round 5, research/quant/round5/calendar/) and
recession-signal timing (round 8, research/quant/round8/macro/).

## 1. Question

Can a small investor make money from the Treasury auction cycle with plain bond ETFs (IEF: 7-10 year Treasuries;
TLT: 20+ year Treasuries)? For example: hold the fund only for a few days after each auction and sit in T-bills the
rest of the time; or the reverse, step out of the fund in the days before each auction. Does such a rule beat holding
the same fund, and beat T-bills, after costs, on auctions that were not used to choose the rule?

## 2. What the paper says (read Dec 1, 2026, before this plan)

Lou, Yan and Zhang, "Anticipated and Repeated Shocks in Liquid Markets", Review of Financial Studies 26 (2013);
working paper FMG DP 684 (June 2011), https://www.fmg.ac.uk/sites/default/files/publications/DP684.pdf:

- Sample: US Treasury note auctions (2- to 10-year), January 1980 - June 2008: 332 two-year, 210 five-year and 132
  ten-year auctions; prices from CRSP's daily Treasury file (bid-ask midpoints).
- Timing: "significant price pressure in the secondary Treasury market during the 5 to 10 days leading up to these
  auctions", which "gradually dissipates in the subsequent 5 to 10 days". Yields peak on the auction day.
- Size: the on-the-run note's 5 days before the auction returned less than its 5 days after by 8.89 bp (2-year,
  t = 2.93), 22.54 bp (5-year, t = 3.67) and 23.84 bp (10-year, t = 1.78). The 10-year yield rose 1.57 bp in the 5
  days before and fell 2.00 bp in the 5 days after. Issuance cost: 9-18 bp of the auction size.
- Spillover: 5-year auctions move 10-year notes (about 3 bp); 2-year auctions barely do (about 1 bp).
- Bigger issues matter, weakly: a one-standard-deviation larger offering adds 1.79 bp to the cycle (t = 1.71). The
  stronger form is "offering size imbalance", all note auctions in the previous t days minus those in the next t days:
  t = 2.79 (5 days) and 3.83 (10 days) for daily 2-year note returns.
- A hedged long-short trade (short the 2-year note before, long after) had a Sharpe ratio of 1.08 (1.44 in 1998-2008,
  about 0.95 after bid-ask costs). Results hold in 1980-1990, 1991-2000 and 2001-2008, and with the auction day left
  out. Off-the-run notes show the same pattern.
- Cause: primary dealers must bid at every auction, hedge by short-selling beforehand, and end investors are slow.

What this predicts for a fund like IEF (duration about 7 years): roughly +10 to +15 bp in the 5 days after a 10-year
auction, and roughly -10 bp in the 5 days before, relative to normal days. That is small next to IEF's daily swings
(about 0.4%), so section 9 says what this test can and cannot see.

## 3. Data (all public and keyless; a generic "research-script" User-Agent, at least 2 s between requests)

- **Auctions:** US Treasury Fiscal Data API, "Treasury Securities Auctions Data"
  (https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query), only the
  non-outcome fields: auction date, announcement date, issue date, security type and term, original security term,
  reopening, TIPS and FRN flags, offering amount, closing time. No auction results (yields, bids, tails) are used.
  The API's newest record is an auction on 2026-10-22. Auctions after that, and the next weeks' scheduled auctions,
  come from TreasuryDirect's public securities API (https://www.treasurydirect.gov/TA_WS/securities/...), same
  fields. If neither has them, the scored period ends on the last day whose next 10 trading days of auctions are known.
- **Fund prices and dividends:** Nasdaq's public API through curl: `/api/quote/<T>/historical?assetclass=etf` (or its
  `/chart` endpoint if the historical one doesn't reach 2003) and `/api/quote/<T>/dividends?assetclass=etf`, for IEF,
  TLT and SPY (SPY is for the comparison table only).
- **T-bill rate and yields:** the Treasury's daily par yield curve CSV, one file a year 2002-2026
  (https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_yield_curve).
  The 3-month yield is the idle-money rate; the 10-, 20- and 30-year yields are for the descriptive yield path.
- **Cross-check (optional):** if Yahoo's chart API answers, one request per fund for its dividend-adjusted closes,
  to check the total returns. After a 429: wait 5 minutes, try once more, then skip.
- FRED is not used (it refuses this network).

## 4. Definitions

- **Trading days** are the days the fund has a close on Nasdaq (NYSE calendar). Day t's fund return runs from the
  close of day t-1 to the close of day t (4:00 pm New York).
- **Fund total return:** r_t = (P_t + D_t) / P_(t-1) - 1, where D_t is the cash dividend whose ex-date is day t.
  (Expense ratios are already inside the price.)
- **Auctions that count:** nominal Treasury notes and bonds with an original term of 2, 3, 5, 7, 10, 20 or 30 years,
  **including reopenings** (a reopening is an auction of more of an existing issue: the same supply to dealers). Not
  counted: bills, cash-management bills, TIPS, floating-rate notes. Terms come from `original_security_term`.
- **Auction day (day 0):** the trading day of the auction date. Coupon auctions close at 1:00 pm New York, three hours
  before the fund's close, so day 0's fund return includes the auction. If an auction date is not a trading day, it
  maps to the next trading day (each case logged). Day k is the k-th trading day after day 0 (k < 0: before).
- **"Enter at the auction-day close"** means the fund is bought at day 0's close and first earns day +1's return.
  **"Enter the day before"** means bought at day -1's close, so day 0 (the auction itself) is held too.
- **Position:** p_t = 1 (fund) or 0 (T-bills) for day t, decided from what is known at the close of day t-1. Auction
  dates are published months ahead in the Treasury's tentative schedule; offering amounts a few days ahead.
- **Idle money (T-bills):** earns the 3-month Treasury yield of day t-1 (par yield curve, in %), times the calendar
  days from t-1 to t / 365, less a 0.10%-a-year fee (a T-bill ETF charges 0.09-0.14%). If the curve has no value that
  day (bond-market holiday), the last value carries forward. "T-bills" as a benchmark means this, every day.
- **Holding the fund:** bought once at the start of the period and held (no costs).

### Costs (fixed now)

- **Main (decides the bar):** **2 bp of the money for each switch** between the fund and T-bills, either way. Why:
  IEF's and TLT's median bid/ask spread is 0.01% (iShares fund pages, 30-day median, Nov 27, 2026), so crossing half
  of it costs about 0.5 bp; a T-bill fund about the same; 2 bp rounds up for earlier years' wider spreads and small
  slippage. Commission $0, as at the large US brokers since Oct 2019 (Charles Schwab, Fidelity and others).
- **Stress (reported, not the bar):** 2 bp plus a $1 commission on each of the two trades of a switch, on $2,000
  (another 10 bp): **12 bp per switch**. ($1 is the minimum of Interactive Brokers' fixed US pricing:
  https://www.interactivebrokers.com/en/pricing/commissions-stocks.php.)
- The cost is charged on the day the new position starts: net R_t = p_t r_fund,t + (1 - p_t) r_bill,t
  - c |p_t - p_(t-1)|.
- Fund facts from https://www.ishares.com/us/products/239456/ (IEF) and .../239454/ (TLT), read Dec 1, 2026:
  expense ratio 0.15% each; effective duration 6.78 years (IEF) and 14.79 years (TLT).

## 5. The 5 frozen tests (k = 5)

Each test has a small grid. The grid point is chosen on the fit period only (section 6) and then frozen.

| Test | Fund | Auctions used | Rule | Grid fitted on 2003-2018 |
|---|---|---|---|---|
| A1 | IEF | 10-year notes | In IEF for N days after each auction (enter at the close of day e), T-bills otherwise | e in {-1, 0}, N in {1, 3, 5}: 6 |
| A2 | TLT | 20- and 30-year bonds | Same as A1, with TLT | e in {-1, 0}, N in {1, 3, 5}: 6 |
| A3 | IEF | all counted coupon auctions (2-30 years) | Same as A1; when windows overlap, their union | e in {-1, 0}, N in {1, 3, 5}: 6 |
| A4 | IEF | 10-year notes | The reverse: in IEF always, except T-bills from the close of day -M to the close of day 0 of each auction | M in {1, 3, 5}: 3 |
| A5 | IEF | all counted coupon auctions, by size | In IEF on day t if the dollars auctioned in the h trading days before t are at least the dollars to be auctioned on days t to t+h-1, else T-bills | h in {5, 10}: 2 |

- A1-A3: p_t = 1 on days e+1 to e+N of each auction (e = 0: days +1 to +N; e = -1: days 0 to N-1).
- A4: p_t = 0 on days -M+1 to 0 of each auction (M = 1: only the auction day), 1 otherwise.
- A5 is the paper's "offering size imbalance" turned into a rule (its size evidence). The paper leaves the day itself
  out of both sums; here day t's own auctions count as "to come", because the paper's yield path peaks on the auction
  day (the day-0 return is the last day of the dip). Amounts still to come: the announced offering amount if it was
  announced on or before day t-1, otherwise the last earlier auction of the same original term (the usual estimate).
  Ties (including 0 = 0) mean IEF.
- 23 grid points in all. The **paper default** for each test (A1-A3: e = 0, N = 5; A4: M = 5; A5: h = 5) is reported
  beside the fitted choice on the scored years as context only: it is not one of the 5 tests and cannot pass.

## 6. Time split and fitting

- **Fit:** Jan 2, 2003 - Dec 31, 2018 (16 years, about 2/3). **Scored once:** Jan 2, 2019 - Nov 30, 2026 (about 7.9
  years). Both funds started trading in July 2002; 2003 is the first full year. The 30-year bond was not auctioned from
  late 2001 to Feb 2006 and the 20-year from 1986 to May 2020, so A2's fit years are 2006-2018 with 30-year auctions
  only; its scored years include 20-year auctions (same rule).
- **Fit-period report first (before choosing):** the average fund return above T-bills by event day, -5 to +5,
  around (a) 10-year auctions with IEF, (b) 30-year (and 20-year) auctions with TLT, (c) each counted auction with
  IEF, and by term with IEF (2, 3, 5, 7, 10, 30); plus the yield change Y(k) - Y(0) for the 10-year and 30-year
  yields, like the paper's Table II. Each with its standard error. Descriptive only.
- **Choosing:** for each test, the grid point with the highest **net yearly growth (log, at the main cost)** on the
  fit years. If two are within 0.01% a year, the paper default wins, then the smaller N, M or h. Written to
  `frozen.json` and committed before the scored run exists.

## 7. Tests and the bar (scored years only, main cost)

For each frozen test, with daily net returns R_t:

1. **Beats holding the fund:** d_t = R_t - r_fund,t. One-sided P that mean(d) <= 0, by a circular block bootstrap of
   the daily series (21-trading-day blocks, about one auction cycle; 10,000 draws; resampled d centred on 0;
   P = share of draws whose mean is at least the observed mean). This is a portfolio-level test: overlapping windows
   are already merged into one daily position.
2. **Beats T-bills:** the same with d_t = R_t - r_bill,t.
3. **Beats random timing (uncentred position):** 10,000 random paths with the same calendar shape on non-auction
   dates (section 8). P = the share of random paths whose net total return is at least the rule's.

**Passes** only if all three P < 0.05 / 5 = **0.01** and both mean gaps are above 0. Anything less is "failed", with
the numbers. Also checked and reported, not part of the bar: the same tests at the stress cost; a monthly version of
test 1 (monthly sums of d, bootstrap with 3-month blocks); the result in each scored year.

## 8. Nulls

- **Random timing:** for each calendar month, the rule's in/out pattern over that month's trading days is rotated
  (circularly) by a random offset of 3 to L-3 days (L = trading days in the month). For A1-A4 the offset is drawn
  from those that put no window's start (A4: no exit) on an auction day of the rule's own set; if no offset does
  that, from all offsets 3 to L-3 (the share of such months is reported). This keeps the number of fund days, the
  window lengths and the months they fall in, and moves them off the auctions. Costs are charged on each random path's
  own switches. Same seed for every test (20261201).
- **Plain holding:** holding the fund (test 1) and T-bills (test 2), as above.
- **Comparison only (no test):** SPY total return (Nasdaq prices and dividends) over the same years; BTC, SOL and
  staking SOL (about 5% a year) and the memecoin rule (about -5% a trade) as figures given in the brief or earlier
  round-8 studies, cited where used.

## 9. What the test can see (power, worked out before any data)

A1 in the scored years has about 95 ten-year auctions. IEF's 5-day return swings about 1% (sd), so the average gain
over 5 days after an auction has a standard error of about 0.1%. To reach P < 0.01 against random days, the edge must
be about +0.23% an auction, roughly twice the paper's 10-year effect (about +0.10-0.15% after, -0.10% before). A3 and
A5 use more auctions and more days, so they can see effects about half that size. At the published size, the tests
will most likely fail even if the effect is still there. That is the honest limit of 8 scored years; the fit-period
path (16 years) and the scored path are both reported so a reader can see the size, not just the verdict.

## 10. Checks and self-test (before the scored run)

- `checks.py`: auctions per term per year against the known calendar (2- and 5-year monthly; 3-year from May 2003;
  7-year from Feb 2009; 20-year from May 2020; 30-year from Feb 2006; 10-year 8-12 a year); trading days without a
  close; dividends per year (about 12); the price drop on ex-dates against the dividend; the T-bill rate's gaps; if
  Yahoo answers, Nasdaq-built total returns against Yahoo's adjusted closes (yearly differences).
- `selftest.py` on synthetic prices (no real returns): (a) with a planted post-auction effect of the paper's size and
  of twice that, how often each test passes; (b) with no effect, the share of P < 0.01 for tests 1-3 over many
  synthetic histories (should be near 1% or below). Bugs found here get fixed before the real run.

## 11. What gets reported (RESULTS.md)

The answer in plain English first. Then: the fit-period event paths; the frozen choices; each test's scored numbers
(net yearly return, $2,000 at the end, P's, share of time in the fund, switches a year, worst drop, Sharpe); the
same for holding IEF/TLT, T-bills and SPY; the paper-default settings (context); the stress cost; yearly results;
the scored-period event paths (descriptive); taxes and trades a year in plain words; honesty; limits; sources; files
and rerun commands. If something passes, a sketch of a forward paper test (proposed only).

## 12. Known before starting

- The paper's results (section 2). I know the broad history of US bond prices to mid-2026 in general terms (the 2008
  and 2020 rallies, the 2013 "taper tantrum", the 2022 bond crash and the higher yields since). I don't know this
  effect's size in any year after 2008 or any auction-day returns of IEF or TLT.
- Dealers' pre-auction "concession" is widely discussed by bond traders, so the effect is not secret; the question is
  whether a fund holder can earn it after costs.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 03:02 | **1. Auction terms.** The API's `original_security_term` names the older security an auction reopened, not the auction's cycle: e.g. 2-year auctions in 2015-2017 that reopened old 5- and 7-year notes, a 5-year auction in 2013 that reopened a 7-year note, and 30-year bonds issued as "29-Year 9-Month" in 2007-2008. The term now comes from the auction's own `security_term`, rounded up to the standard term it is within a year of ("9-Year 10-Month" is 10, "1-Year 11-Month" is 2). With this, each term has the expected 12 auctions a year. The Oct 2008 crisis reopenings of older notes with 6-7 years left count as 7-year auctions (real supply). | Yes: no price, yield, rate or auction result had been downloaded. |
| Dec 1, 03:02 | **2. Tiny auctions dropped.** Two $25-million "auctions" (10-year, 2019-06-21; 20-year, 2021-12-02) are not market supply; offerings under $1 billion are not counted. | Yes: same. |
| Dec 1, 03:02 | **3. TreasuryDirect.** Its date-range search answered HTTP 500; its `auctioned` (Note, Bond; 75 days), `announced` (40 days) and `upcoming` lists were used instead. They add the 10 auctions of Oct 26 - Nov 25, 2026 (with amounts) and the scheduled Dec 7, 8 and 10 auctions (amounts not yet announced: A5 uses the last same-term amount, as planned). The auction date there is `competitiveAuctionCloseDate`. | Yes: same. |
| Dec 1, 03:06 | **4. Prices and dividends.** Nasdaq's historical endpoint only reaches back to Nov 2016, so prices come from its `chart` endpoint (as planned; the two agree to the cent on every common day). Nasdaq's dividend list misses most dividends before 2011 (IEF) and 2013 (TLT) and has none for SPY. The dividend list is now Nasdaq's amounts where Nasdaq has the ex-date, plus Yahoo's other ex-dates (one Yahoo request per fund, already planned as the cross-check). With it, the yearly total returns match Yahoo's adjusted closes within 0.03% a year in every year except IEF 2003 (Amendment 5). | Yes for every rule: only differences against Yahoo were looked at, no rule or event-day return. |
| Dec 1, 03:08 | **5. IEF 2003.** Three Yahoo-only IEF amounts (Jul 1 and Aug 1, 2003: 0.663 and 0.717 a share; Dec 16, 2003: 0.840) are 2.5-3 times the fund's other 2003 amounts (0.23-0.34) and disagree with the price: the ex-day drop beyond the yield move was 0.32%, 0.53% and 0.10%, not 0.75-0.99% (residual sd 0.13%). Nasdaq's Sep and Oct 2003 amounts (0.276, 0.274) likewise stand in place of Yahoo's 0.764 and 0.731. Jul 1 and Aug 1 take the median of the fund's amounts within 6 months (0.276); Dec 16 is dropped. A real large one is kept: Nov 2, 2009 (0.77; the price fell 0.89% beyond the yield move). Fit years only. | Yes: same. |
| Dec 1, 03:14 | **6. Random paths pay the rule's own costs.** Rotating each month's pattern breaks runs that cross a month's end, which adds switches unrelated to timing; each random path is now charged the rule's own cost drag. Found while running the self-test on synthetic returns. | Yes: no real rule return had been computed. |
| Dec 1, 03:17 | **7. The random-timing test of the bar uses every rotation (0 to L-1 days) of each month's pattern**: the full group of within-month rotations, which makes the test exact when timing doesn't matter. The version first written (rotations of 3 to L-3 days, avoiding auction days) gave P < 0.01 in 1.5-6.5% of 200 no-effect synthetic histories (A3 6%, A5 3.5%) instead of about 1%; with every rotation the rates were 0-1.5%. That version is still computed and reported ("random non-auction days"), as context only. Self-test power (`selftest.json`): at the paper's effect size no test passed the whole bar in 100 synthetic histories (the random-timing leg alone: 8-22%); at twice the paper's size 0-15% passed (the random-timing leg: 26-79%). | Yes: same. |

