# Merger arbitrage and SPAC trust arbitrage for a small account: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Could a retail investor with $700-$2,000 earn more than T-bills (and how does it compare with SPY) by
(A) buying the targets of announced cash takeovers of US-listed companies and holding to completion, (B) buying SPAC
shares below the cash in their trust and redeeming at the vote, or (C) simply buying a merger-arbitrage fund, after
costs, on years not used to choose the rules?

Written at 19:05 UTC, before any price history was downloaded. What was probed (metadata only, no price level or
return of any kind was read):
- **SEC's document archive refuses the generic User-Agent** this study must use ("research-script/1.0": HTTP 403,
  "Undeclared Automated Tool", for www.sec.gov/Archives and www.sec.gov/cgi-bin). So no filing text (offer prices,
  proxy price tables, trust amounts in prospectuses) can be read. SEC's **full-text search** (efts.sec.gov: which
  filings contain a phrase, with form, date, CIK, company name, SIC) and its **JSON APIs** (data.sec.gov: each
  company's filing list with 8-K item numbers; XBRL financial facts) do answer it, and are used.
- **No keyless price source keeps delisted US stocks.** Yahoo's chart API answers "No data found, symbol may be
  delisted" for completed cash takeovers (TIF, TWTR, ATVI, CTXS, NUAN, CERN, SPLK, SGEN, UQM, LNKD, HZNP); Stooq
  now demands a JavaScript check; Nasdaq's API ("Symbol not exists") and MarketWatch (blocked) neither. A web search
  found only keyed or paid sources. Yahoo does keep the funds (MNA from 2009-11-17, MRGR 2012-12-13, ARB 2020-05-11,
  MERFX 1989-01-31, ARBFX 2000-09-18, GABCX 1993-05-14) and keeps a SPAC's pre-merger history under the merged
  company's ticker while that company still trades (LCID from 2020-09-18, DKNG 2019-07-25, JOBY 2020-11-09); SPACs
  that liquidated (e.g. PSTH) are gone.
- efts: 115 DEFM14A filings in 2019 contain "in cash, without interest" (63 without "exchange ratio"); 657 424B4
  prospectuses in 2021 contain "trust account" (almost all SIC 6770, blank checks). A SPAC's data.sec.gov record
  carries 8-K items (5.07 vote results, 5.06 end of shell status) and XBRL tags such as AssetsHeldInTrustNoncurrent,
  TemporaryEquitySharesOutstanding, TemporaryEquityCarryingAmountAttributableToParent and (sometimes)
  TemporaryEquityRedemptionPricePerShare (tag names and counts only were looked at).

**What this means for the design (decided now).** (A) cannot be backtested deal by deal from free data: every
completed target's prices are gone and its offer price sits in filing text SEC won't serve to this client. A is
therefore measured two ways: (1) through the funds that do exactly A for a living (C), and (2) from what the filings
show without text: how many US cash takeovers there were, how long they took, how many broke, and (where the
broken target still trades) how much its price fell when the deal broke. (B) can be backtested on the SPACs whose
price history survives on Yahoo, using the trust per share from XBRL; the coverage and its bias are reported.

Long only, no leverage, no borrowing. Nothing is built or traded.

## 1. The frozen variants and the bar (k = 5)

| # | Variant | Period scored (once) | Benchmark |
|---|---|---|---|
| C1 | **MNA** (IQ Merger Arbitrage ETF), bought and held, dividends reinvested | first full month after the first trade (Dec 2009) to Nov 27, 2026 | T-bills; SPY shown |
| C2 | **MRGR** (ProShares Merger ETF) | Jan 2013 - Nov 2026 | T-bills; SPY shown |
| C3 | **ARB** (AltShares Merger Arbitrage ETF) | Jun 2020 - Nov 2026 | T-bills; SPY shown |
| C4 | **MERFX** (The Merger Fund, investor class: the longest live record; a mutual fund) | Feb 1989 - Nov 2026 | T-bills; SPY shown |
| B1 | **SPAC trust arbitrage**: buy a SPAC's shares the first day the close is at least Y% below its known trust value per share, redeem at the business-combination vote (section 4); Y chosen on 2018-2020 entries | entries Jan 1, 2021 - Nov 27, 2026 (months Jan 2021 - Nov 2026) | T-bills; SPY shown; random entries (section 6) |

Nothing is fitted for C1-C4, so each is scored once on its whole history; 2019 - Nov 2026 (the brief's scoring
window) is shown alongside. Reported with the same numbers but no verdict: ARBFX (The Arbitrage Fund) and GABCX
(Gabelli ABC Fund), the B sensitivities (section 4), and the A facts (section 5).

**The bar (fixed now).** Each variant passes only if its **mean monthly net return minus the T-bill return is above
zero with P < 0.05 / 5 = 0.01** (one-sided), where P comes from a **circular block bootstrap over months** (blocks of
6 months, 10,000 resamples, seed 20261130), centred on the observed mean d: P = (1 + #{d* - d >= d}) / 10,001. For B1
also **P_rand < 0.01** against random entries (section 6). Every variant's report shows its **worst-case losses in
dollars** (worst month and worst drawdown on $2,000; for A the broken-deal losses on a $400 position; for B the
worst trades). Beating SPY is reported, not required. A pass is labelled "beats T-bills"; if it also lags SPY, the
size of the gap is stated in dollars.

## 2. Data (public, keyless, about one request a second, User-Agent "research-script/1.0", nothing about the owner)

| What | Source |
|---|---|
| Daily close, dividends, splits: MNA, MRGR, ARB, MERFX, ARBFX, GABCX, SPY, BIL (T-bill ETF, check), BTC-USD, SOL-USD; ^IRX (13-week T-bill yield, the cash rate); each SPAC's current ticker; each broken takeover target's current ticker | Yahoo chart API `query1/2.finance.yahoo.com/v8/finance/chart/<T>?period1=0&period2=<now>&interval=1d&events=div,split` |
| SPAC universe: 424B4 prospectuses containing "trust account" filed by SIC 6770 companies, 2016-01-01 to 2026-06-30 | efts `efts.sec.gov/LATEST/search-index` |
| Cash-takeover universe: DEFM14A and DEFM14C containing "in cash, without interest" and not "exchange ratio"; SC 14D9 containing "net to the seller in cash" and "Agreement and Plan of Merger" and not "exchange ratio"; filed 2009-01-01 to 2026-11-27 (original filings only, not amendments) | efts |
| Each SPAC's and target's filing list (form, date, 8-K items), current tickers, former names | `data.sec.gov/submissions/CIK##########.json` (plus its older-filings pages) |
| Each SPAC's trust per share | `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` |

Raw files go to the scratch folder (`.../scratchpad/r8mergerarb/<source>/`, one new empty folder per source), never
the repo; deleted at the end. The FRED T-bill series is tried once; if it refuses this network (as in rounds 6 and 8)
^IRX is used, checked against BIL's total return (monthly agreement within 1% a year expected).

**Total return.** Funds: daily return = (close + dividend paid that day) / previous close - 1, with Yahoo's close
taken as split-adjusted; checked against Yahoo's adjusted close (agreement within 0.2% a year expected). Cash:
^IRX / 100 / 252 a trading day. Months are calendar months, close to close; the last month ends Nov 27, 2026.

## 3. Costs (fixed now)

- **Funds (C):** none beyond what the price already carries (the expense ratio: MNA 0.77%, MRGR 0.75%, ARB ~0.76%,
  MERFX ~1.3-1.6% a year); one purchase. A one-time 0.1% on the way in and out is taken off the end dollar values
  only.
- **SPACs (B):** each purchase pays **0.25% half-spread plus a $1 commission on a $400 position (0.25%) = 0.50%**.
  Redeeming costs **$0** (most large brokers charge nothing for a redemption); a sale (sensitivity) pays 0.50% too.
  Sensitivities: a $25 redemption fee (some brokers charge one) and a 1% half-spread.
- **Taxes:** not modelled (no country assumed); described in RESULTS.

## 4. B: SPAC trust arbitrage, exactly

**Universe (from filings only, before any price is read):** every CIK with SIC 6770 that filed a 424B4 containing
"trust account" from 2016-01-01 to 2026-06-30. IPO date = that 424B4's filing date. From data.sec.gov: the
**completion date D** = the first 8-K with item 5.06 (change in shell company status) after the IPO; the **vote
date V** = the last 8-K with item 5.07 filed in the 45 days up to D (if none, V = D - 3 trading days). SPACs with no
item 5.06 that still file as SIC 6770 and still have a ticker are "pending" (positions valued at the last close on
Nov 27, 2026). SPACs that liquidated, or whose merged company no longer trades or has no ticker on data.sec.gov,
have no price history on Yahoo and are **counted but cannot enter** (the coverage table shows how many, by year).

**Prices:** Yahoo's daily close for the CIK's current ticker (the one without a W/U/R/WS warrant, unit or right
suffix), turned back into the actual traded price with Yahoo's split events (a later 1-for-10 reverse split makes
Yahoo show a $10 SPAC as $100; actual = shown x the ratio of every later split). A SPAC is usable if Yahoo has at
least 20 closes between the IPO and its decision day T, and its actual pre-T prices lie between $5 and $50.

**Trust value per share (TPS) from XBRL**, per quarter end, using only facts from 10-Q/10-K filings, in this order:
(1) TemporaryEquityRedemptionPricePerShare; (2) TemporaryEquityCarryingAmountAttributableToParent /
TemporaryEquitySharesOutstanding at the same date; (3) assets held in trust (AssetsHeldInTrustNoncurrent,
AssetsHeldInTrust, AssetsHeldInTrustCurrent, or a company tag whose name contains "HeldInTrust" or "TrustAccount",
in USD) / TemporaryEquitySharesOutstanding. A value is kept only if it lies between $9.50 and $11.50. **Known at day
t** = the latest kept value whose filing was filed before t, grown from its quarter end to t at 0.79 x the T-bill
rate (trust interest less the 21% US corporate tax SPACs withdraw to pay); before any filing, $10.00 (the standard
trust funding; 2021-22 trusts were often funded above that, so this errs towards fewer signals).

**Rule B1(Y):** on the first trading day t (from the first Yahoo close after the IPO to the day before T) when
close(t) <= TPS_known(t) x (1 - Y), buy at close(t) plus costs; one entry per SPAC. **Decision day T** = V minus 6
trading days (shares must be tendered about 2 business days before the meeting, and the 8-K is filed up to 4
business days after it). **Exit (primary):** redeem: the value is TPS at V (the latest kept value with a quarter end
before V, grown to V as above), paid on D (no interest between T and D); but if close(T) < 0.98 x that value (the
market disagrees with the estimate by more than 2%), the exit is close(T) less sale costs instead. Between t and T
the position is marked at Yahoo's closes. **Y is chosen** from {0%, 0.5%, 1%, 2%, 3%} on entries in 2018-2020 (the
fit period; positions are followed to their exit even after 2020): the Y with the highest t-statistic of the pooled
portfolio's mean monthly excess return over T-bills (Jan 2018 - the last exit of a fit entry), among Y with at
least 20 fit trades; if a smaller Y is within 10% of the best t, the smaller Y is kept. Written to `frozen.json` and
committed before any 2021+ entry is computed.

**Portfolios.** (1) *Pooled (the test):* every B1 trade, equal weight among the positions open each day; days with
no open position earn T-bills. (2) *A $2,000 account (dollars):* at most 5 positions of $400 at once (signals taken
in date order, ties by CIK; idle cash in T-bills; proceeds reused from D on). Sensitivities (no verdict): exit
always at close(T) (selling); exit at max(close(T), TPS(V)) (the holder's best choice, which includes deal "pops"
and is biased upward because only SPACs whose merged company survives have prices); the cost sensitivities; Y=0.
Reported: SPACs in the universe and with prices (by IPO year), trades, average discount at entry, the average
annualised return on the money tied up, days held, share of trades losing, the worst trades and the worst month,
how many SPACs were below trust by Y on an average day (capacity), dollars on $2,000. Warrants and rights (the
"extra"): not priced (their histories are mostly gone); described from the literature only.

## 5. A: what the filings show about US cash takeovers (descriptive; no verdict possible)

**Deals:** one per target CIK from the efts universe in section 2 (the target is the company that filed the
DEFM14A/DEFM14C or the SC 14D9; a second definitive filing by the same CIK more than 365 days later is a new deal).
From data.sec.gov for each target: **announcement** = the earliest 8-K with item 1.01, DEFA14A, PREM14A, PREM14C,
SC14D9C or SC TO-C in the 200 days up to the definitive filing (else the definitive filing date); **completion** =
the first Form 25/25-NSE or 15-12B/15-12G/15-15D on or after the definitive filing; **break** = an 8-K with item
1.02 after the definitive filing that does not also carry item 2.01, 3.01, 5.01 or 5.06 (those mark a completion,
when the target's loans are repaid) and is not followed by a completion within 60 days. Outcomes: completed;
broken; broken, then bought by someone else (a completion 60-730 days after the break); unresolved (no event yet).
Fit/score split for the numbers shown: announced through 2018 vs 2019 - Nov 2026.

**Broken-deal losses (prices):** for broken targets that still have a ticker on data.sec.gov and Yahoo history,
the change from the close 5 trading days before the break 8-K to 5 and 20 trading days after it, in % and in dollars
on a $400 position. Shown with the warning that targets which later went bust or were sold are missing.

Reported: deals a year, the share completed and broken, median and 90th-percentile days from announcement to
completion, how many deals were pending at once on an average day (capacity), the broken-deal losses. Not
measurable from free data, stated plainly: deal spreads, returns per deal, and the variants "only spreads above X%"
and "only deals without a hard regulatory approval".

## 6. Nulls and comparisons

- **T-bills** (the bar) and **SPY** with dividends (shown for every variant: CAGR, $2,000 end value, worst fall).
- **B1 random entries:** 10,000 draws of the same number of trades from the usable SPACs in the scored period,
  each on a random trading day in its window (from its first close to T - 1), regardless of price; same exits,
  costs and pooling. P_rand = (1 + #{random mean monthly excess >= B1's}) / 10,001.
- For C: SPY with the same ups and downs (a fixed mix of SPY and T-bills with the fund's monthly volatility) is
  shown, to say whether the fund beats simply holding less SPY.
- Also shown: holding BTC and SOL, staking SOL (~5% a year), and the memecoin rule (~-5% a trade), as context only.

## 7. What gets reported (RESULTS.md, TABLES.md)

For each variant: months, CAGR, the yearly excess over T-bills, end value of $2,000, volatility, Sharpe, beta to
SPY, worst month and worst drawdown (% and dollars on $2,000), the 2008 (Oct 2007 - Jun 2009, MERFX only), 2020
(Feb-Mar) and 2022 falls where covered, P and the verdict. 2019 - Nov 2026 alongside. The A facts table and the
broken-deal losses. The B coverage table, trades and portfolio numbers, and its sensitivities. What it takes in
practice with $700-$2,000. If something passes, a forward paper test is sketched (proposed only, nothing built).

## 8. Order of work and commits

1. This plan (commit). 2. `fetch_*.py` downloads into the scratch folder; `checks.py` writes `checks.json` (prices
only: row counts, gaps, Yahoo close+dividends vs adjusted close, ^IRX vs BIL). 3. `selftest.py`: bootstrap, split
un-adjustment, TPS rules and the B exit on synthetic data. 4. `fit_b.py` computes B on 2018-2020 entries only and
writes `frozen.json` (commit before scoring). 5. `score.py` runs once (C1-C4 on their histories, B1 on 2021+
entries) and writes `results.json`; `facts_a.py` writes `facts_a.json`; `report.py` makes `TABLES.md` (commit with
RESULTS.md).

Known before starting, from general knowledge (not from this data): merger-arbitrage returns in the academic work
(e.g. Mitchell and Pulvino 2001) were a few percent a year above T-bills before fees, with losses concentrated in
market crashes (1987, 1998, 2008, 2020); merger-arb funds are commonly described as "T-bills plus a little"; SPAC
shares often traded slightly below trust in 2018-19 and 2022-23 and far above it in late 2020 - early 2021, and
SPAC IPO investors who redeemed earned their excess mostly from warrants and rights (Klausner, Ohlrogge and Ruan
2022); most SPACs that listed in 2021 liquidated in 2022-24. The "The answer" sections of rounds 5-8 were read
(none about merger or SPAC arbitrage).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 19:08 | **SPAC universe by the prospectus's words, not today's SIC.** efts reports a company's *current* SIC, so a SPAC that merged (Churchill Capital IV, now Lucid, SIC 3711) drops out of "SIC 6770" although only such SPACs have price histories. The universe becomes every 424B4 (2016-01-01 to 2026-06-30) containing "blank check company", "trust account" and "initial business combination", whatever the SIC. | Yes: only hit counts by SIC had been seen; no price, trust value or filing list read. |
| Nov 30, 19:08 | FRED refused this network (no answer), so the cash rate is ^IRX as planned; checks.json: ^IRX cash minus BIL's total return is within 0.6% every year 2007-2026 (BIL also pays a 0.14% fee). | Yes (data check only). |
| Nov 30, 19:20 | Implementation details fixed while writing the code: (a) TPS uses instant (balance-sheet) facts only, and a company trust tag is skipped when its name marks a flow (Withdraw, Deposit, Proceeds, Interest, Income, Payment, Extension, Transfer, Redeem/Redemption, Dividend, Gain, Loss, Change, Increase, Decrease); (b) A: a deal with no break counts as completed only if the delisting comes within 730 days of the definitive filing (else unresolved); the SC 14D9 target is the filing's first (subject) CIK; (c) the pooled B portfolios start at the last close before the period (Dec 29, 2017 / Dec 31, 2020) so the first month counts; (d) the random-entry null draws the SPACs without replacement. | Yes: no price read; only counts of SPAC filing-list status (8-K 5.06 present, ticker present) had been tallied. |
| Nov 30, 19:50 | **Trust value per share, more filings.** 328 of the 572 SPACs with a ticker got no TPS from rules (1)-(3), mostly because they tag the redeemable share count with a company tag instead of TemporaryEquitySharesOutstanding. Added, used only where (1)-(3) give nothing, same $9.50-$11.50 range: (4) a company per-share tag about redemption (USD/shares); (5) TemporaryEquityCarryingAmountAttributableToParent / a company tag counting the redeemable shares (names with Redempt/Redeem/Conversion/SubjectTo, instant, not flows, founder, warrant or non-redeemable counts); (6) trust / that tag. These 328 SPACs' facts are fetched again (xbrl2) keeping such tags. | Yes: no SPAC price had been read (Yahoo files were downloading, unopened); only XBRL tag names and TPS counts were looked at. |
| Nov 30, 20:05 | A: a break 8-K must come within 730 days of the definitive filing (one labelled a 2010 deal broken by a 2018 8-K). Noted as a limit, not fixable without the 8-K text: 'broken, then sold' also catches deals where the target ended some other agreement (e.g. a credit line) before a completion more than 60 days later (Beckman Coulter 2011 looks like one); the clean 'deal failed' count is 'broken'. | No: decided after looking at a dozen labelled deals (names, dates; no prices). |
| Nov 30, 20:35 | Amendment of 19:50 had no effect: SEC's companyfacts API carries only standard-taxonomy tags, so no company tag exists to divide by (the 328 SPACs' extra fetch found only unrelated us-gaap conversion/redemption tags). Those SPACs keep the plan's fallback: a known value of $10.00 for the entry signal (so they rarely signal once interest has built up) and, with no TPS at the vote, the exit is a sale at close(T). The code for methods (4)-(6) stays (it finds nothing). | Yes: no SPAC price read. |
| Nov 30, 20:46 | **B valuation made consistent with "redeem at the vote" (Amendment 5).** The first fit run (20:45) showed two flaws: (1) SPACs with no XBRL trust value (half the fit trades) fell back to *selling* at close(T), which handed them the deal "pops" (+279%, +96%, +56%...) that only survivors show; (2) positions were marked at the market until T and then dropped to the trust value, so a pop and its reversal swung the pooled months by tens of percent while netting to nothing. Also (3) rule (3) (trust / temporary-equity shares) gave values like $11.41 before late 2021, when SPACs put only part of their shares in temporary equity. Changes: (1) no TPS at the vote -> $10.00, the same fallback as the entry signal (the guard still sells if close(T) < $9.80); (2) primary marks are min(close, TPS known that day), so pops never enter the primary result (they stay in the sale and best sensitivities); (3) rule (3) only for quarter ends from 2021-09-30. Y is chosen again by the same rule; the first run's choice (Y = 3%, t 1.24) is void. | No: decided after seeing the fit-period trades (2018-2020 entries). No scored-period (2021+) entry had been computed. |
| Nov 30, 20:51 | After the single scored run (20:48; one code fix before it: MERFX starts before SPY, so SPY figures use the common months from Feb 1993), `extra.py` adds descriptive numbers only, no test or verdict: holding SPY/BTC/SOL over the scored windows, each fund's excess over T-bills by era, a repair for year-end distributions Yahoo misses (a December one-day drop over 2% with no dividend recorded: MERFX Dec 1990-93, ARB Dec 2021), and B1's redeemed vs sold trades. The A broken-deal price changes were computed after the scored run too (as planned, descriptive). | No: added after the results were seen; descriptive only. |
