# BDC discounts: the plan, fixed before any return was computed (Dec 1, 2026)

**Question.** Business development companies (BDCs) are listed funds that lend to private companies. They publish
their net asset value (NAV) per share once a quarter, in their 10-Q and 10-K filings, and their shares often trade
well below or above it. Each quarter, after the NAVs are out, does buying the BDCs with the widest price/NAV
discounts (absolute, or against their own history) and holding them until the next quarter beat (a) an equal-weight
basket of all listed BDCs, (b) the same BDCs' own NAV total return and (c) SPY, after costs?

**Why.** The best lead so far (research/quant/round8/cef/) found that each month buying the 10 closed-end funds with
the widest discounts beat the all-fund basket and the funds' own NAV on 2017 - 2026 (P 0.002), though not SPY by
more than luck, on a survivors-only list. BDCs are a different set of funds with the same kind of gap between price
and NAV. If "buy the widest discount" works here too, the CEF finding is less likely to be a fluke; if it fails, the
CEF finding stands more alone.

## 0. What the data allow, and the departures from the brief (found by probing, before this plan)

- **BDC NAVs in machine-readable form start in 2021.** BDCs did not have to file XBRL financial data until the
  SEC's 2020 closed-end fund offering reform took effect (their first XBRL 10-Qs are from Aug 2022 onward). SEC
  company facts therefore hold each BDC's quarterly NAV per share only from about Sep 30, 2021 (the prior-year
  figures in the first XBRL 10-Qs), plus fiscal-year-end NAVs further back (the 5-year financial highlights in the
  first XBRL 10-Ks). The filings themselves are on www.sec.gov, which refuses a generic User-Agent, so older
  quarterly NAVs cannot be read keylessly. Probed on ARCC, MAIN, PSEC, GLAD, HTGC and PNNT: each has quarterly NAVs
  from 2021-09-30 (HTGC from 2021-03-31) and year-end NAVs from 2012 - 2019.
- **So the scored test is quarterly from late 2021, not 2017.** It starts at the first scheduled decision date at
  which at least 80% of the listed BDCs had the NAV of their latest filed report in the data (section 7; from the
  dates alone this is **Mar 21, 2022**: 54 of 57 listed BDCs; Nov 2021 had 42 of 57), and runs to the end of the
  price data (about Nov 25, 2026): about 4.7 years, 18 traded quarterly decisions, about 56 months. Nothing is fitted: every setting is fixed in this plan (no fit period;
  the brief's "fit through 2016" has nothing to fit and no quarterly data to fit on).
- **The test is weak.** With about 56 months, a gap over the basket has to be very large to reach P < 0.01: with a
  typical tracking error of 8 - 12% a year, roughly 10 - 15% a year. A miss will not prove the idea wrong; a pass
  would be strong evidence.
- **A longer, coarser look (information only, not part of the bar):** once a year (April), using fiscal-year-end
  NAVs, 2019 - 2026 (section 9). It covers the 2020 crash, which the quarterly test cannot.
- **Survivorship:** listed BDCs that stopped filing before their first XBRL report (about mid-2022) have no NAV in
  the data and drop out; listed BDCs that died later are kept if a price history can be found. Counted and reported.

**Seen before this plan** (source probes only; no discount, NAV return or price return was computed): the structure
of SEC company facts and submissions for 6 BDCs and which period ends carry a NAV per share (dates; a few printed
values for ARCC in 2012 - 2026 while checking the format); SEC XBRL frames of NAV per share (231 filers for Dec 31,
2023, the first 3 rows); full-text search listings of forms N-54A (392 hits) and N-54C (214), and of 10-Ks with the
phrase "elected to be regulated as a business development company" in 2016 (62 hits, names only); Nasdaq's API:
MAIN's price rows for Nov 20 - 25, 2026, GECC's prices in Jan - Mar 2022 (to check that they are split-adjusted:
they are), "no dividend history for non-Nasdaq symbols", no data for PTMN and PFX; Yahoo: GECC's split events
(1025:1000 in 2020, 1:6 in 2022), its first two dividends, its name; PTMN not found. Then the BDC list and the dates
of every NAV in the data (no values) to fix D0 (sections 3, 7): the share of listed BDCs whose latest report's NAV is
in the data at each scheduled date 2017 - 2026 (under 65% before Mar 2022, 89 - 100% from Mar 2022), and the member
list (58 names and tickers, below). Anything changed later goes in the Amendments table
at the end, with the time and whether it was decided before any of its data was read.

## 1. Rules for this work

Public, keyless sources only, about one request a second, User-Agent "research-script/1.0" (no name, email or
contact). No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8bdc/<source>/`), are never committed, and are deleted at the end. Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source | Use |
|---|---|---|
| Candidate BDCs | SEC XBRL frames (`data.sec.gov/api/xbrl/frames/us-gaap/NetAssetValuePerShare/USD-per-shares/CY<y>Q<q>I.json`, every quarter-end 2018 Q1 - 2026 Q3) and SEC full-text search listings of forms N-54A and N-54C (`efts.sec.gov`) | the list |
| Filing history | SEC submissions API (`data.sec.gov/submissions/CIK<cik>.json` and its older pages): every filing's form, filing date, report date, file number | who is a BDC, when each NAV became public, listing signs |
| NAV per share | SEC company facts (`data.sec.gov/api/xbrl/companyfacts/CIK<cik>.json`), us-gaap `NetAssetValuePerShare`, from forms 10-Q / 10-K (and amendments) only | the signal, own-NAV return |
| Prices, volumes | Nasdaq's public API (`api.nasdaq.com/api/quote/<ticker>/historical?assetclass=stocks`, curl with the generic User-Agent; split-adjusted, last 10 years); Yahoo's chart API for tickers Nasdaq no longer has | returns, liquidity, costs |
| Dividends, splits | Yahoo's chart API (`events=div,split`; one request per ticker, ~2 s apart). Nasdaq has no dividend history for NYSE tickers | total returns, NAV share basis |
| SPY, BTC, SOL | Yahoo adjusted close | benchmark and context |
| T-bills | US Treasury daily bill rates (13-week), `home.treasury.gov` | idle cash, Sharpe |

## 3. Universe (fixed before any price is read)

**A BDC** is a company (from the candidate lists of section 2) that filed a 10-Q or 10-K under an Investment
Company Act file number beginning "814-" (the numbers given to BDCs); it is a BDC from its election (form N-54A) or
its first filing under an 814- number, whichever is earlier, until a withdrawal (form N-54C). **In the study** if, in
addition, (i) it filed a 10-Q or 10-K (under any file number: many listed BDCs file under their 001- number) on or
after Jul 1, 2021 and had not withdrawn before then, (ii) its common stock traded on NYSE or Nasdaq (a current ticker in the submissions data, or for one no longer
listed, its former ticker found by name and confirmed by the price source's company name and dates; tickers of
dead BDCs come from public knowledge, are listed in `frozen.json` with the reason, and are fixed before any price is
opened), and (iii) it has at least one NAV per share in company facts. Non-traded BDCs (no listing) are out: they
have no market price. Notes and preferred shares are out (common stock only).

**Membership in time**: from its first price, or from the day it became a BDC if later (e.g. a REIT that converted
in 2025), to its last price; it leaves at the filing date of a form N-54C (e.g. a BDC that became a bank) if one
comes first, and a company now traded over the counter leaves at its last Form 25 / 25-NSE (delisting). Listing
signs: a current ticker on NYSE or Nasdaq; or, with no ticker left, an exchange registration (8-A12B) or delisting
(25-NSE) on file. Companies without one are treated as non-traded.

**The list (from SEC metadata only, `universe.csv`)**: 58 members, among them 5 dead BDCs with their former tickers
from public knowledge (BKCC, FCRD, LRFC, MRCC, OBDE: merged 2023 - 2026), NEWT (a BDC until it became a bank in Jan
2023), SVVC (delisted to over-the-counter in Oct 2023), 6 renamed tickers (old tickers PTMN, SSSS, ORCC, AINV, MCC,
FSIC kept to fill early days) and new listings 2024 - 2026. Left out: SLR Senior Investment (SUNS; listed until Apr
2022, no XBRL NAV) and Terra Income Fund 6 (only its notes were listed). `frozen.json` holds the hand-made entries.

**Survivorship gap**: counted and reported, at the test start: listed BDCs (by SEC signs) filing reports then but
missing from the study (no NAV in company facts, or no price history found).

## 4. Definitions

- **Trading days**: days with an SPY price. **Data end**: the last day with Nasdaq prices (expected Nov 25, 2026).
- **Decision dates (fixed now)**: the first trading day on or after the 20th of March, May, August and November:
  after the 10-K season (accelerated filers are due 75 days after Dec 31, i.e. Mar 16) and after each 10-Q season
  (due 40 - 45 days after the quarter: May 15, Aug 14, Nov 14). A decision is traded only if it is at least 20
  trading days before the data end.
- **Published NAV**: for each period end E, the NAV per share as tagged in the latest 10-Q/10-K that reports it, put
  on today's share basis with the splits (Yahoo split events) after that filing's date; it is **public from** the
  filing date of the company's own 10-Q or 10-K for period E (from the submissions history; if none matches within
  3 days, the first XBRL filing that carries it, which is later and so conservative). NAVs that 8-K earnings
  releases give a few days earlier are not used.
- **Discount** at decision d: delta = P(d-1) / NAV - 1, with P the closing price of the trading day before d and
  NAV the published NAV of the **company's latest report filed by d-1** (if that report's NAV is not in the data,
  there is no discount that quarter; an older NAV is never used in its place). Its period end must be at most 200
  days before d. Trade at d's close.
- **NAV change** (rule 4): NAV(latest period end) / NAV(the period end before it) - 1, both published by d-1, the
  earlier one 70 - 120 days before the later one.
- **Discount z-score** (rule 3): z = (delta - mean) / sd over the company's discounts at the previous 8 decision
  dates (at least 4 present, sd > 0; the same definition of delta).
- **Price total return**: daily, (P_t + D_t) / P_(t-1), split-adjusted prices and dividends (D on the ex-date).
  A stock whose prices end (merger, delisting) earns its last price, then T-bills to the next decision.
- **NAV total return**: at the company's period ends E_1 < E_2 < ..., an index I(E_k) = I(E_(k-1)) x (NAV_k + D) /
  NAV_(k-1), with D the dividends whose ex-dates fall in (E_(k-1), E_k]; between period ends, the index is
  interpolated log-linearly in calendar days; after the last published NAV, NAV per share is held flat and
  dividends are added (I grows by D / NAV on each ex-date). It is a measurement (no trading, no costs).
- **Eligible at d** (all rules, baskets and random portfolios): a member on d with prices on d-1 and d; price on
  d-1 as traded (before later splits) at least $2; first price at least 126 trading days before d; median daily
  dollar volume over the 63 trading days to d-1 at least $100,000 and trades on at least 50 of them; a discount
  with -70% <= delta <= +100% (else bad data).
- **Costs (fixed now)**, each side, by the median daily dollar volume over the 63 trading days to d-1: at least
  $5M: 0.10%; $1M - $5M: 0.20%; $250k - $1M: 0.35%; under $250k: 0.50%; plus 0.05% slippage on every trade.
  Charged on the traded amount |target weight - drifted weight| at every decision, the first purchase included.
  No commission, no tax.
- **Holding**: equal weight at d's close, then left alone (weights drift) until the next decision.
- **Monthly series**: each portfolio's value at every month end and at the data end, from the first decision of the
  test (first value at its close). Monthly returns are what the statistics use.

## 5. The rules (k = 5, fixed now)

1. **5 widest**: the 5 eligible BDCs with the most negative delta.
2. **10 widest**: the 10 with the most negative delta.
3. **5 widest by z-score**: among eligible BDCs at a discount (delta < 0) with a z-score, the 5 with the lowest z.
4. **5 widest with NAV stable or rising**: among eligible BDCs whose NAV change over the last reported quarter is
   at least -1.0%, the 5 with the most negative delta (avoids "value traps" whose NAV is falling).
5. **The discount-narrowing part alone** (the mechanism check): rule 2's portfolio, scored on its narrowing return
   = net price return minus the same BDCs' NAV return (after costs).
If fewer BDCs than the target count qualify, all that qualify are held; if none, T-bills.

## 6. Benchmarks and nulls

- **Equal-weight basket** of all eligible BDCs at each decision, the same holding and costs.
- **Own NAV**: the NAV total return of exactly the BDCs held, with the same starting weights, no costs.
- **Random BDCs**: 2,000 random portfolios from the same pool as the rule (rule 3: eligible, delta < 0, with a
  z-score; rule 4: eligible and passing the NAV filter; rules 1, 2, 5: eligible), the same number of BDCs at each
  decision and the same number replaced at each decision; same costs.
- **SPY** (with its P, for information), T-bills (Sharpe ratios, idle cash).

## 7. Time window

- **Start (D0)**: the first decision date at which at least 80% of the BDCs with a listing sign that had filed a
  10-Q/10-K in the previous 200 days have the NAV of their latest filed report in the data. From the filing dates
  alone (no value read): **Mar 21, 2022** (the Mar 20 date), when 54 of 57 had it (Nov 2021: 42 of 57). Rules 3
  and 4 start at the first decision at which at least 80% of eligible BDCs have a z-score (rule 3) or a NAV change
  (rule 4); their basket comparisons use the same months.
- **End**: the data end. The last traded decision is the last one at least 20 trading days before it.
- **Own-NAV comparisons** stop at the last month end that is a quarter end with published NAVs (Sep 30, 2026):
  later months have no NAV to compare with.
- Nothing is fitted; every rule is scored once.

## 8. The bar (per rule; alpha = 0.05 / 5 = 0.01)

With d_t = the rule's monthly net return minus the benchmark's:
- **P_basket < 0.01**: mean d_t against the equal-weight basket is positive with a one-sided P below 0.01 from a
  centred circular block bootstrap over months (block 6 months, 10,000 draws, seed 20261201).
- **P_NAV < 0.01**: the same against the held BDCs' own NAV return.
- **Random < 0.01**: fewer than 1% of the 2,000 random portfolios reach the rule's mean monthly net return (the
  uncentred position: the share of random paths at least as good).
For rule 5 the scored series is the narrowing return: it must beat zero (P_NAV), the basket's own narrowing return
(P_basket) and the random portfolios' narrowing returns, each below 0.01.
A rule passes only if all three hold. SPY is reported with the same P (information, not the bar).

## 9. Information only (not part of the bar; no P from here counts)

- **Annual look, 2019 - 2026**: each year on the first trading day on or after Apr 1, from the first April when at
  least 80% of the members alive then whose fiscal year ends in September to January have a discount (the others'
  year-end NAVs are always too old in April): discount = P(d-1) / (the latest fiscal-year-end
  NAV published by d-1, period end at most 214 days before d) - 1; the 10 widest, held a year; against the
  equal-weight basket of the same pool, own NAV and SPY, with the same costs and P's. It covers the 2020 crash.
- **The 2020 crash** (prices only): the equal-weight BDC basket and SPY from Feb 19 to Mar 23, 2020 and the
  recovery to Dec 31, 2020; the annual look's 2019 - 2021 holdings.

## 10. What gets reported

- The average discount over time (median and mean of eligible BDCs at each decision) and the number of BDCs.
- How often wide discounts narrowed: BDC-decisions with delta <= -10% and <= -20%, against all BDC-decisions: the
  share narrower at the next decision and four decisions later, and the average change.
- Each rule's net results (a year, Sharpe, worst fall, turnover, cost drag), against every benchmark, by year;
  $2,000 at the start.
- **Value traps**: among wide discounts (delta <= -15%) and each rule's picks, how often the next reported NAV fell
  by more than 2%, how often the discount then widened, and the next-quarter price return of those against the
  rest.
- Comparison with SPY, BTC, SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade).
- Whether this supports or weakens the CEF result.
- If a rule passes: a forward paper-test sketch (proposal only).

## 11. Fallbacks (fixed now)

- **Yahoo unavailable**: retry gently over at least 3 hours. If dividends cannot be had for a BDC, it is left out
  and counted. If Yahoo's split events are missing for a BDC, splits are found from its NAV series (a jump by a
  clean factor, 1.5 - 20, between filings for the same period end).
- **Nasdaq and Yahoo disagree** (median daily close more than 1% apart on their overlap after split adjustment):
  Yahoo's close is used for that ticker and the case is listed.
- **A NAV tagged under another name**: if a member has no us-gaap NetAssetValuePerShare at all, it is left out and
  counted (no other tag is mined).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 2026 ~01:10 | **Amendment 1 (universe details, written in before the plan commit).** A BDC's 10-Qs and 10-Ks count under any file number (many listed BDCs file under their 001- number; a first version counted only 814- filings and missed e.g. TSLX); companies that withdrew their BDC election before Jul 2021 are out; membership starts when a company became a BDC if that was after its first price (AFCG, a REIT until Dec 2025) | Yes: SEC metadata only |
| Dec 1, 2026 ~01:25 | **Amendment 2 (data cleaning, after the data checks).** (a) A member's prices start on its first day of regular trading (trades on at least 50 of the next 63 days): Nasdaq showed MSIF prices without volume from Mar 2023, before its Jan 29, 2025 listing. (b) NAVs: the value as first published (later restatements ignored: ICMB Sep/Dec 2025, PNNT Jun 2024), put on today's share basis with the splits after the period end, unless the company had already restated it for a split made before that first filing (the latest filing decides; GLAD reported pre-split NAVs in a 10-Q filed after its Apr 2024 split). (c) MSIF's 1-for-2 reverse split before its listing is missing from Yahoo; it is added from the NAV filings (every pre-2025 NAV doubles between the filings of Nov 2024 and Mar 2025), as section 11 provides. (d) Five dead BDCs (BKCC, FCRD, LRFC, MRCC, OBDE) have no price history on Nasdaq or Yahoo and drop out: with SUNS, six listed BDCs alive at some point in the test are missing; all six were merged into other BDCs in 2022 - 2026. (e) Under section 11's fallback, AFCG's closes come from Yahoo (Nasdaq's differ by 4% on the median day: a 2024 spin-off adjustment) | Yes for returns: no strategy, basket or holding-period return had been computed. Seen in the data checks: source spans, split and dividend events (dividends are split-adjusted), and every discount at every decision 2018 - 2026 beyond -50% / +50% or moving more than 30 points (among them a sharp widening in March 2026, e.g. FSK -51% and PSEC -58%, checked against both price sources and the filed NAV) |
| Dec 1, 2026 01:27 | **Amendment 3 (a bug fix after the first scoring run at 01:26).** The monthly series also had a point at every decision day inside a month (75 uneven periods instead of 57 months), against section 4 (month ends only), so the "a year" excesses were scaled up by about 75/57 and the bootstrap ran on uneven periods. Fixed (month ends only, with a new dry-run check) and the score rerun once at 01:27. The first run gave the same verdicts (all five fail): against the basket, rule 1 -1.5% a year (P 0.72), rule 2 +1.9% (P 0.22), rule 3 -0.2% (P 0.54), rule 4 +0.3% (P 0.49); rule 5's narrowing +7.2% against the basket's (P 0.0009) and +5.1% against zero (P 0.14) | No: found after the first run's numbers were printed. The fix makes the code do what section 4 says and changes no choice |
