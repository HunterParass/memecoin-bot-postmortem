# Copying famous managers' 13F holdings: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Big investment managers must publish their US stock holdings each quarter (SEC Form 13F), up to 45
days after the quarter ends. If you buy their top holdings (or their "best ideas") on the day the filing becomes
public, and hold until the next one, do you beat simply holding SPY after costs, on return and on risk, in years not
used to choose the rule? And did the real-money 13F-copy fund GURU?

Written at about 20:25-20:45 UTC on Nov 30, 2026, before any price was downloaded and before any return of any kind
was computed. Seen so far (metadata and holdings only): EDGAR filing lists (form, period, filing date, acceptance
time) for the 37 candidate CIKs in `managers.csv`; the Wikipedia revision named below; on 13f.info, Berkshire's
holdings list for Q4 2013 (names, values, weights) and the filing tables of Berkshire and Baupost (holding counts,
total 13F value, top tickers per quarter: Berkshire's 13F value went from about $332B in Q1 2024 to $304B in Q3 2026,
which mixes price moves with Berkshire's own buying and selling). General knowledge of how markets did in 2014-2026
(US mega caps led) can't be unseen; that is why nothing below is left to tune. Later changes go in the Amendments
table at the end, with the time and whether they were decided before any of their data was read.

Long only, as a beginner would do it with $700-$2,000. Nothing is built or traded.

## 1. Data (public, keyless, about one request a second, User-Agent "research-script", no name or contact)

| What | Source | Span |
|---|---|---|
| 13F filing lists: form (13F-HR, 13F-HR/A, 13F-NT), period, acceptance time (UTC) | SEC `data.sec.gov/submissions/CIK##########.json` (answers the generic User-Agent) | 1999 - Nov 2026 |
| Holdings of each 13F-HR (issuer, class, CUSIP, value, shares, put/call) and a ticker | **13f.info** `https://13f.info/data/13f/<accession>`: a free public site that republishes each filing's information table; its robots.txt allows these pages | filings for Q4 2013 (filed Feb 2014) onward |
| Daily prices: split-adjusted close, adjusted close (dividends in), split events | Yahoo chart API `query1.finance.yahoo.com/v8/finance/chart/<T>?interval=1d&events=div,split` | 2012 - Nov 27, 2026 |
| S&P 500 members on each day; former members' tickers checked against reuse | round 8 earnings-drift test: `research/quant/round8/pead/members.csv.gz` (fja05680/sp500 plus Wikipedia, to 2026-10-30, carried to Nov 27) and its reviewed ticker list (`mapping.usable()`) | 2012 - 2026 |
| S&P 500 weight of a stock (for "best ideas") | Vanguard Group's own 13F (CIK 102909, a near-total-market index holder) via 13f.info: its value in that stock divided by its value in all S&P 500 members that quarter | Q4 2013 on |
| T-bills | Yahoo `^IRX` (13-week yield) | |
| Context only | Yahoo: RSP (equal-weight S&P 500), BRK-B, GVIP (Goldman hedge fund "VIP" 13F ETF, Nov 2016), BTC-USD, SOL-USD | |

**Departure from the brief, and why.** SEC's `www.sec.gov`, where the 13F information tables live, refused the
generic User-Agent (HTTP 403 "Your Request Originates from an Undeclared Automated Tool", tested Nov 30 ~20:05 UTC on
the Archives, the full-index and the company browse pages); `data.sec.gov` and `efts.sec.gov` answered. No contact
details were tried. The holdings come instead from 13f.info, a public mirror of the same filings, cross-checked row
by row against market prices (the price check in section 3). 13f.info starts with Q4 2013 filings, so the
first portfolio is formed in Feb 2014: **2008 is not covered** and the "fit" years are Feb 2014 - Dec 2015.

**Manager list: also a departure.** The brief's example (the managers a 13F-tracking site follows) would be today's
list, which adds managers after they became famous for recent results (hindsight). Dataroma's list sits behind a
"humans only" cookie check (not bypassed) and the Wayback Machine is unreachable from this network, so a dated
public list is used instead: **Wikipedia, "Value investing", revision 696855064 of Dec 26, 2015, section "Well-known
value investors"** (https://en.wikipedia.org/w/index.php?title=Value_investing&oldid=696855064). It was written before
the scored years. Every investor or firm it names is mapped to the 13F-HR filer of their firm (`managers.csv`): 19
filers are candidates; Loews (a holding company whose 13F shows companies it controls), and the names with no filer
(Graham, Dodd, Greenwald, Sonkin, Cundill) are out.

**The concentration rule (fixed now, applied before any price is read).** A candidate is in the list if its top 10
positions are **at least 50% of its 13F value** (positions as defined in section 3) in its 13F-HR for the quarter
ended Sep 30, 2015 (the last one public before 2016), or, for a filer with none (Li Lu's Himalaya), in its first
13F-HR. The resulting list goes in `frozen.json` before prices are fetched. A manager counts on a formation day only
while its latest 13F-HR is for the quarter just ended or the one before (so closed managers drop out when they stop
filing; nothing is removed with hindsight).

## 2. The five tests (k = 5), fixed now

All baskets are **equal weight**, rebuilt in full on each formation day, held until the next one.

| # | Name | What is bought | Formed |
|---|---|---|---|
| 1 | **BRK10** | Berkshire Hathaway's 10 largest positions by 13F value | the first close at least 30 minutes after Berkshire's 13F-HR acceptance time |
| 2 | **TOP5** | the 5 largest positions of each listed manager, pooled (a stock held by several counts once) | the formation day F (below) |
| 3 | **BEST** | each listed manager's single "best idea": its largest overweight = its 13F weight minus the stock's S&P 500 weight (0 for non-members), pooled (Cohen, Polk and Silli 2010) | F |
| 4 | **CONSENSUS** | the 10 stocks held (any size) by the most listed managers; ties broken by the sum of their weights at those managers | F |
| 5 | **GURU** | the Global X Guru Index ETF, bought once and held (its 0.75% fee is inside its price) | its first full month (Jul 2012) |

**Formation day F** (tests 2-4): the first NYSE trading day after the 13F deadline (45 days after the quarter end,
moved to the next weekday that is not a market holiday), at that day's close, using each listed manager's latest
original 13F-HR accepted before 15:30 New York time on F. (Most managers file on or just before the deadline; a
common day keeps it to 4 rebuilds a year, as GURU does.) Amendments (13F-HR/A, including Berkshire's later
"new holdings" amendments for positions first kept confidential) are ignored: the copier uses what the original
filing showed.

## 3. Definitions

- **Position.** A 13F row without put/call, not debt (class contains NOTE, DBCV, SDCV, BOND or PRN shares) and not a
  warrant or right (class contains WT, *W, WARRANT, RIGHT). Rows are summed by issuer (the first 6 CUSIP characters),
  so share classes of one company count once; the class with the most value is the one bought. **Weight** = value /
  the sum of all positions' value in that filing.
- **Ticker and price check.** 13f.info's ticker for the CUSIP, "." -> "-" for Yahoo. A position is priced only if
  Yahoo has a close on the formation day AND the filing's implied price (value / shares) is within 20% of Yahoo's
  actual close on the quarter's last trading day (split-adjusted close times later split factors). This catches
  reused and wrong tickers. A position that fails, or has no ticker, is held as SPY for that quarter (counted and
  reported as "unmapped").
- **Survivorship.** If a held stock's prices stop before the next rebuild (taken over, delisted), it is sold at its
  last close and the money sits in SPY until the rebuild (counted). Missing closes are carried up to 5 trading days;
  a longer gap ends the series. A daily move above +200% or below -80% is listed in `checks.json` and kept unless
  shown to be a data error (that would be an amendment).
- **Costs (fixed now).** 0.05% a side (fee) plus a slippage rule: 0.05% a side for S&P 500 members on the formation
  day, 0.20% a side for anything else. Charged on the amount traded at each rebuild (one-way turnover =
  half the sum of |new weight - drifted weight|) and on the first purchase. SPY and GURU pay one purchase (0.10%).
  Taxes are not modelled (no country assumed).
- **Returns.** Daily from Yahoo's adjusted close (dividends reinvested); monthly = calendar month, last close to last
  close; November 2026 ends Nov 27. **CAGR** = (product of 1 + monthly)^(12/months) - 1. **Sharpe** = mean / sd of
  monthly returns over T-bills (^IRX / 100 / 12, previous month end) x sqrt(12). **Worst drawdown** from daily
  values. **End value** of $2,000.
- **Windows.** Scored: **Jan 2016 - Nov 2026** for tests 1-4 (the portfolio held on Dec 31, 2015 is carried in);
  **Jul 2012 - Nov 2026** for GURU. Shown only ("fit" years; nothing is tuned on them, since every choice is fixed
  above): Feb 2014 - Dec 2015 for tests 1-4.

## 4. Nulls and the bar (fixed now)

- **SPY**, bought once, total return.
- **Random portfolios.** For each test, 2,000 random paths: on the test's own formation days, as many stocks as the
  test holds that day (GURU: 60, rebuilt on the days F from Aug 2012), drawn at random from that day's S&P 500 members
  with a usable Yahoo close, equal weight, the same costs and survivorship rules. P_rand = (1 + number of random paths
  whose CAGR >= the test's) / 2,001, over the scored window.

**A test passes only if all three hold, each one-sided at P < 0.05 / 5 = 0.01:**
1. its CAGR beats SPY's (P_boot < 0.01);
2. its Sharpe beats SPY's (P_boot < 0.01);
3. its CAGR beats the random portfolios (P_rand < 0.01).

**P_boot:** a paired circular block bootstrap over months (blocks of 6 months, 10,000 resamples, test, SPY and T-bills
resampled together, seed 20261130), centred on the observed difference d: P = (1 + #{d* - d >= d}) / 10,001.

**Shown, no verdict (sensitivities):** 13F-value weights instead of equal weights (tests 1-4); TOP5 bought at the
quarter-end close instead of F (what the 45-day delay costs; not something anyone could trade); blocks of 3 and 12
months; the last 5 years (Dec 2021 - Nov 2026); RSP, BRK-B and GVIP side by side.

## 5. What gets reported

$2,000 end values; CAGR, volatility, Sharpe; worst drawdown overall, in 2020 and in 2022 (2008 is not covered);
calendar-year returns; number of stocks and one-way turnover each quarter; share of copied positions that the
manager no longer held at the next quarter end (an upper bound on "already sold before the 13F came out": 13F
shows only quarter ends), and share cut by more than half; unmapped and survivorship counts; share prices at
formation (how many positions cost more than an equal slot of $2,000 or $700, i.e. need fractional shares). The
comparison with holding SPY, BTC and SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade, a figure
from the brief; no memecoin or bot data is opened). If a test passes: a sketch of a forward paper test (proposal
only).

Files: `managers.csv` (the list and mapping), `fetch_*.py` (downloads to the scratch folder), `build.py` (holdings,
baskets, checks), `score.py` (returns, nulls, bootstrap), `report.py`; `frozen.json` (the list and baskets, written
before prices), `results.json`, `checks.json`, `RESULTS.md`.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30 ~20:30 | **1. Clock.** The plan was written about 20:05-20:23 UTC (commit d97335e at 20:23), not "20:25-20:45" as typed above. | n/a (wording only) |
| Nov 30 ~20:30 | **2. S&P 500 weight for BEST.** 13f.info gives today's tickers (e.g. Meta, not FB) while the member list has the tickers of the time, so a ticker match would set renamed members' weights to 0. Instead: the stock's weight = Vanguard's value in it / Vanguard's value in all ticker-matched S&P 500 members (any stock, member or not, gets its Vanguard weight; non-members' weights are tiny, about 0). Only the denominator uses the ticker match; its match rate is recorded in `frozen.json`. | Yes: no price read; decided from 13f.info's ticker style (seen in the concentration step). |
| Nov 30 ~20:30 | **3. Yahoo data rules (round 8 earnings-drift test's amendment 2, reused).** A day where Yahoo's adjusted return and its close-plus-dividend return differ by more than 3 points (a broken spin-off or dividend adjustment) gets a 0 return; listed in `adjust_flags.csv`. S&P 500 membership (for the slippage rate and the random draws) uses that test's rule: the ticker is in that day's list, or it is a current member and the day is on or after Wikipedia's "date added"; one ticker per company (CIK). | Yes: no price downloaded yet. |
| Nov 30 ~20:30 | **4. Stooq** returns an empty file without a key now, so there is no second price source (e.g. for delisted stocks); Yahoo only. | Yes. |
| Nov 30 ~20:40 | **5. Vanguard's 13F for the S&P 500 weights.** Its original Q3 2015 filing was partial (2,196 positions; restated in full the same day with 4,117): that restatement is used. From Q1 2026 Vanguard files only 13F-NT (no holdings), so for 2026 its latest earlier filing (Q4 2025) is used. | Yes: holdings only, no price opened. |
| Nov 30 ~20:40 | **6. Other tickers for a CUSIP.** 13f.info's ticker for a CUSIP sometimes differs between filings (Devon Energy is "DV", DeVry's old ticker, in one filing and "DVN" in the others). If a row's ticker fails the price check, the other tickers 13f.info gives that CUSIP in any downloaded filing are tried, most frequent first; the first that passes the same 20% price check is used. | Yes: holdings only, no price opened. |
| Nov 30 ~21:07 | **7. Renamed companies.** Yahoo had no file for 29 basket tickers. 11 of them are companies that only changed name or ticker and whose history Yahoo keeps under the new one (from general knowledge): Valeant VRX -> BHC, Fiat Chrysler FCAU -> STLA, United Technologies UTX -> RTX, Chesapeake CHK -> EXE, New York Community NYCB -> FLG, Howard Hughes HHC -> HHH, Discovery DISCK -> WBD, Platform Specialty PAH -> ESI, Theravance THRX -> INVA, CONSOL CEIX -> CNR, Colony CLNS -> DBRG. They are tried after 13f.info's tickers, under the same 20% price check. All known renames are added, whichever way they move the result (Valeant's 2015-16 collapse, for one, hurts the copier). The other 18 (taken over, gone private, bankrupt, warrants and SPAC units) stay "held as SPY". | Yes: only Yahoo's "not found" statuses were seen; no price opened. |
| Nov 30 ~21:10 | **8. Junk rows cut.** Yahoo's PARA (Paramount Global, which stopped trading on Aug 7, 2025 in the Skydance merger) has rows in Oct-Nov 2026 with moves of +590%, -88% and +10,757%: everything from Aug 7, 2025 is dropped. It was a member only before that, so it can only matter to the random portfolios. (The other listed moves are ^IRX, a yield, not a price.) Then the machinery checks were run (`checks.json`): an SPY-only basket and an Apple-only basket reproduce their buy-and-hold to the cent after the 0.1% purchase cost; random portfolios of all eligible S&P 500 members made +12.5% a year in 2016-2026 against RSP's +11.9% (the eligible set misses some companies that left the index, see Limits); Berkshire's Apple holding on 13f.info matches the known 915,560,382 shares and $171.21 close. | Yes: only the move list (from `prepare.py`) and the checks were seen; no test's return had been computed. |
| Nov 30 ~20:40 | **Note.** Amendments to the original filings of the listed managers accepted before the formation day (11 in 13 years) were compared with the originals: top 5 the same or nearly so, except Ruane Q2 2019 (a smaller restated filing). The rule (originals only) is unchanged. Yahoo files for the S&P 500 and the benchmarks were being downloaded while the baskets were built; none was opened before the baskets were committed. | Yes. |
