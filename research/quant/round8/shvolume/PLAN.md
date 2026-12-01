# FINRA daily short-sale volume as a stock signal (S&P 500): the plan, fixed before any short-volume file or price was read (Dec 1, 2026)

**Question.** Does an S&P 500 stock's FINRA short-volume ratio (short volume / total volume, summed over the last 5,
10 or 20 trading days), either its level across stocks or its jump against the stock's own recent average, predict
its next-week or next-month return well enough to beat the benchmark after costs, on years not used to choose the
rule (Jan 2021 - Nov 2026)?

Background. Two well-known papers found that heavy short selling predicts lower returns over the next days and weeks:
Diether, Lee & Werner (2009, Review of Financial Studies, "Short-Sale Strategies and Return Predictability", 2005 tick
data for all US stocks) and Boehmer, Jones & Zhang (2008, Journal of Finance, "Which Shorts Are Informed?", NYSE order
data 2000-2004: heavily shorted stocks trailed lightly shorted ones by about 1.2% over the next 20 trading days).
Retail websites sell FINRA's free "short volume ratio" as such a signal. **The caveat to test:** FINRA's daily files
only cover trades reported to FINRA's facilities (off-exchange trades: wholesalers filling retail orders, dark pools),
not exchange trades, and they count a market maker's short sale made to fill a customer's buy order like any other
short sale. So the ratio sits near 50% and may mostly measure who was buying from market makers, not informed
shorting. If that is so, the sign could even be the reverse of the papers'. The direction is therefore chosen on the
fitting years (section 5), not assumed.

**What was seen before this plan was written (Dec 1, ~03:00-03:15 UTC):** the brief; `ideas.md` sections 1 and 3
only; the method sections of `round8/anomalies/RESULTS.md` and `round8/pead/RESULTS.md`, the anomalies study's code
(`common.py`, `fetch.py`, `prepare.py`, `core.py`), the head of the anomalies `PLAN.md`, a grep of the
earnings-premium `RESULTS.md` for its dividend handling, the first lines of `round8/shortvol/RESULTS.md` (an
unrelated VIX study), the formats (first rows) of the PEAD study's committed membership files and its `context.json`
(BTC and SOL holding results, 2017-2026). **FINRA:** the public description page of the Daily Short Sale Volume Files
(text only) and 37 header-only (HEAD) requests to `cdn.finra.org` to find which dates exist: status codes and sizes,
no file content. They showed: the consolidated file (`CNMSshvol`) exists from Aug 2018 (403 on 2018-07-23 and before,
200 on 2018-08-01); the per-facility files `FNSQshvol` (FINRA/Nasdaq TRF Carteret) and `FNYXshvol` (FINRA/NYSE TRF)
exist from Aug 3, 2009 (403 on Jul 31, 2009); `FNQCshvol` (Nasdaq TRF Chicago) is missing before 2018 (FINRA's page:
first date Sep 10, 2018); `FNRAshvol` (the ADF) was header-only (63-65 bytes) on the 2012 and 2018 dates tried.
FINRA's page says the files cover short sales "executed and reported to a TRF, the ADF, or the ORF during normal
market hours", that the consolidated file "combines the volume for trades in exchange-listed securities reported to
the TRFs and the ADF", and that files are posted "no later than 6:00:00pm ET of the same day". **No short-volume
figure, price or return of any stock, portfolio or signal had been seen.**

## 1. Rules for this work

Public, keyless sources only, with `curl` and the User-Agent "research-script" (no name, email or contact; never
changed to get round a limit). FINRA: one file at a time, at least 1 s apart. Nasdaq: at least 2 s apart. Yahoo: at
most one request (context), 5 minutes' wait after a 429. No accounts, logins, keys, payments or trades; nothing is
built. Raw downloads stay in the scratch folder (`.../scratchpad/r8shvolume/<source>/`, one new folder per source),
are never committed, and are deleted at the end. Nothing here touches the memecoin bot, its data or memecoins. Heavy
computing runs with `nice -n 10`, one core, under 1.5 GB of memory.

## 2. Data

| What | Source | Span |
|---|---|---|
| Short volume and total volume per stock per day | FINRA Reg SHO daily files on `cdn.finra.org/equity/regsho/daily/`: the consolidated `CNMSshvol<date>.txt` from Aug 1, 2018; before that, the sum of `FNSQshvol` + `FNYXshvol` (+ `FNRAshvol` if not empty, see below) for the same date, which is what the consolidated file combines | Aug 3, 2009 - Nov 30, 2026 |
| Index membership, point in time; ticker -> company | The PEAD study's committed `members.csv.gz`, `universe_tickers.csv`, `ticker_cik.csv`, `ticker_overrides.csv`, used as the anomalies study used them | 2009 - Nov 2026 |
| Prices (every return) and volumes (cost tiers) | Nasdaq's public chart endpoint (`api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2009-01-01&todate=2026-11-30`; SPY with `assetclass=etf`), split-adjusted daily closes, one request per ticker | Jan 2009 - Nov 30, 2026 |
| T-bills | US Treasury daily bill rates CSV (13-week rate), one file a year | 2009 - 2026 |
| Context only | Yahoo: SPY with dividends (one request); Coinbase's public candles: BTC-USD and SOL-USD daily closes | 2021 - 2026 |

**FINRA fields.** Each file has `Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market`. ShortVolume includes
short-exempt volume (FINRA's format guide), so the ratio is ShortVolume / TotalVolume. Both are **off-exchange
(FINRA-reported) volumes only**; the data check reports what share of each stock's total (Nasdaq) volume they are.

**The seam at Aug 2018 (data rule, fixed now).** On 24 check days after Aug 2018 (the first trading day of each
quarter from Q4 2018 to Q3 2024), the facility files (`FNSQ`, `FNYX`, `FNQC`, `FNRA`) are also downloaded and
summed per symbol. If, for the S&P 500 members, the summed short and total volumes match the consolidated file
(median absolute difference under 1% and 95% of members within 2%), the consolidated file is used from Aug 2018 and
the facility sum before. If not, the facility sum is used for every day (all facility files are then downloaded for
2018-2026 too), so the ratio means the same thing throughout. `FNRAshvol` (ADF): one file per month (first trading
day) is downloaded for 2009-2018; if all are empty, the ADF is ignored before Aug 2018, else every day's ADF file
is added. A missing file (403/404) leaves that day without data for every stock (counted, reported).

**Which companies.** As in the anomalies study: a company (one SEC CIK) is a member on a day if one of its usable
tickers is in the PEAD member list that day or, for a current member, on or after Wikipedia's "Date added". Prices
come from the ticker Nasdaq serves with the most member days. **FINRA symbol by day:** the company's ticker in the
member list on that day; outside its member days (look-back windows before it joined), the ticker in its nearest
member snapshot in time. Share classes (GOOGL/GOOG) count once, using the priced ticker's FINRA row.

**Survivorship (measured, not fixed).** Nasdaq has no prices for most companies that were taken over or went
bankrupt (anomalies study: 91% of member days covered in 2017-2026, less earlier). The FINRA files still list those
companies while they traded, so the data check reports, for each short-ratio fifth, the share of members that have
no price. If missing companies sit mostly in one fifth, the bias is not the same on both sides and RESULTS.md says
which way it leans. Membership itself is point in time (not only today's members).

**Price returns only, on both sides.** Nasdaq's closes carry no dividends; every return here (stocks, the
equal-weight benchmark, random portfolios, SPY) is a price return. For a long-short or a fifth-vs-index comparison
the dividend gap is small (differences in yield between fifths); RESULTS.md reports the yield gap as a limit.

**Data cleaning (from the anomalies and earnings-premium studies, reused):** their known bad prints and unadjusted
spin-off days; a one-day move beyond 10x or below 0.1x ends the earlier part of that series; closes carried forward
at most 5 trading days (a longer gap ends the position as cash at the last close). Member-day moves beyond +-50% are
listed in `checks.json`.

## 3. Definitions (each known at the decision time)

- **Days:** the trading days of SPY's Nasdaq history. FINRA file for day d = trades on d, posted by 6 pm ET on d.
- **Signal day s:** the last trading day of each week (weekly) or month (monthly). **Trade day:** the next trading
  day, at its close. The signal uses FINRA files for days up to and including s (posted the evening of s, before the
  next day's close) and nothing later. Positions are held until the next trade day's close.
- **Ratio over L days:** SR_L(i, s) = sum of ShortVolume / sum of TotalVolume over the last L trading days up to s,
  L in {5, 10, 20}. Needs FINRA data (TotalVolume > 0) on at least 80% of those L days.
- **Level signal:** SR_L. **Jump signal:** SR_L minus the same ratio over the 60 trading days just before that L-day
  window (needs data on at least 40 of the 60). A "drop" (shorts leaving) is a negative jump.
- **Eligible on signal day s:** a member that day; a real close on s and on the trade day; at least 200 real closes
  in the last 252 trading days; a 63-day median dollar volume (for costs); the signal defined. Fifths: eligible stocks
  sorted by the signal, ties in a seeded random order; a fifth = the floor of a fifth of the count.

## 4. Costs (fixed now)

- **Per side, on the traded amount of each stock** (as in the anomalies study): by the stock's median daily dollar
  volume over the 63 trading days before the trade day: at least $500M: 0.05%; $100-500M: 0.10%; below $100M:
  0.20%; plus 0.05% slippage on every trade (it also covers the SEC's and FINRA's tiny sale fees); the whole cost
  doubles on a day the stock moved more than 4% close to close. Commissions: $0 (US online brokers have charged no
  commission on stock trades since late 2019). These per-side costs are well above the quoted half-spreads of S&P 500
  stocks (a few hundredths of a percent for most), as a margin for $100-200 orders, fractional shares and wider
  spreads on fast days.
- **Shorts:** the same trading costs, plus a **borrow fee of 1% a year** on the short side's value (most large US
  stocks are "general collateral", lent for well under 1% a year; D'Avolio 2002, Journal of Financial Economics), and
  **no interest on the short sale's cash** (retail brokers keep it). A long-short position is $1 long and $1 short per
  $1 of equity (US Reg T allows this with 50% margin; a margin account needs at least $2,000 of equity, FINRA Rule
  4210). The equity itself earns nothing (it backs the positions). So a long-short rule must beat T-bills to beat
  holding cash.
- Every rebalance trades back to equal weights within each leg (kept stocks are topped up or trimmed).
- **Stress check (no verdict):** every trading cost doubled, borrow 3% a year.
- Taxes and currency conversion are not modelled (they favour holding an index fund; discussed in RESULTS.md).

## 5. The five tests (k = 5), the grid and the choice

| Test | What is held | Benchmark | Grid (fitting years only) |
|---|---|---|---|
| T1 Skip a fifth (long only) | equal weight of all eligible members except the fifth on the "bad" side of the level signal | equal-weight index (below) | L {5, 10, 20} x weekly/monthly x direction (2) = 12 |
| T2 Long-short by level | the "good" fifth long, the "bad" fifth short, equal weights, $1 + $1 per $1 of equity | T-bills | L x schedule x direction = 12 |
| T3 Long-short by jump | the same with the jump signal (own-history change) | T-bills | L x schedule x direction = 12 |
| T4 Shorts leaving, a holdable basket | the N stocks with the biggest drop (or, if the fitting years point the other way, the biggest rise) in the ratio against their own 60-day average, long only | equal-weight index | L x schedule x direction x N {10, 20} = 24 |
| T5 Least shorted, a holdable basket | the N stocks at the "good" end of the level signal, long only | equal-weight index | L x schedule x direction x N {10, 20} = 24 |

- **Direction:** "high ratio is bad" (the papers) or "high ratio is good" (the market-maker reading); chosen on the
  fitting years with everything else. T4's direction is the same choice for the jump signal (a big drop good, or a
  big rise good).
- **Equal-weight index (the long-only benchmark):** all eligible members (on the level signal with L = 20, which
  only needs 20 days of FINRA data, so it is nearly every priced member), equal weights, rebalanced monthly with the
  same costs. A buyer of an equal-weight S&P 500 fund gets about this (such funds charge about 0.2% a year;
  rebalancing monthly here costs about as much).
- **Fitting years: signal days from the first with enough FINRA history (about Nov 2009; 80 trading days are needed)
  to Dec 31, 2020** (about 11 years, 65% of the span). The data used for fitting is cut at Dec 31, 2020: no later
  price is visible. For each test, the grid point with the highest growth over its benchmark after costs (mean
  monthly log return difference) is chosen and frozen in `frozen.json`, committed before the scored years are run.
- **Scored years: trades from the first trading day of 2021 (Jan 4, the trade after the Dec 31, 2020 signal) to Nov
  30, 2026** (about 71 months), run once, only for the 5 frozen choices.

## 6. Nulls

1. **The benchmark** (the equal-weight index, or T-bills for the long-short tests). SPY (price only, no cost) is
   reported alongside for context.
2. **Random portfolios with the same turnover (1,000 paths per test, seed 20261201):** "random fifths of the same
   universe each period", made to trade as much as the rule. T1: a random fifth is skipped; T2/T3: a random fifth
   long and another random fifth short (disjoint); T4/T5: N random stocks. Each path starts with random eligible
   stocks on the first trade day; at every later trade day it drops holdings that are no longer eligible and, if the
   rule replaced m names in that leg, replaces m names in total (at random), so it changes as many names as the rule.
   Same members, days, schedule, weights and costs. The rule's **position** is the share of random paths whose
   growth over the benchmark is at least as high as the rule's (an uncentred count: no centring on the observed
   value).

## 7. The bar (each frozen test, P < 0.05 / 5 = 0.01)

A test passes only if **both**:
(a) its growth over the benchmark after costs (mean monthly log return difference, scored years) is above zero with
a one-sided block-bootstrap **P < 0.01** (months resampled in 3-month blocks, 10,000 draws, the difference series
centred on zero for the null; the uncentred share of resampled means at or below zero is reported too); and
(b) fewer than 1% of its 1,000 random portfolios did as well (position < 0.01).
Monthly series are built from the daily value of each portfolio at month-ends, for weekly and monthly rules alike
(overlapping holds are not an issue: each rule holds one portfolio at a time, so the test is on its own portfolio
series).

## 8. What gets reported

1. **The fitting-years relation first:** the mean next-week and next-month return of each fifth (before costs,
   minus the average of all eligible stocks), for the level (L = 5, 20) and jump (L = 5, 20) signals, with t-values
   (Newey-West); the month-by-month share of the top-minus-bottom spread above zero.
2. **The 5 frozen tests on the scored years, once:** growth a year against the benchmark before and after costs,
   the bootstrap P (centred) and the uncentred share, the random position, $2,000 at the end, Sharpe ratio, worst
   fall, months ahead.
3. **Turnover:** names changed per rebalance, one-way turnover a year, costs a year; the stress check.
4. **A $2,000 account:** what each rule needs (number of stocks, dollars per stock, fractional shares, margin and
   shorting for T2/T3), orders a month in plain words, dollar costs a year.
5. **Comparison** with T-bills, holding SPY, BTC, staking SOL (~5% a year) and the memecoin rule (~-5% a trade),
   over the scored years.
6. **Data checks:** FINRA coverage, the seam check, the ratio's level by year, FINRA's share of total volume,
   missing-price members by fifth, a synthetic self-test of the code before any real data is used (a planted signal
   must be found; no signal must not pass).
7. If a test passes: a sketch of a forward paper test (proposal only; nothing is built).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1 ~03:19 | **Note (no change): the self-test found a flaw in the random null and it was fixed.** A random path could re-add a name it had just dropped, so it changed fewer names than the rule (15.2 against 16.6 a week in the test) and paid less in costs; the rule's average position among random paths in no-signal runs was 0.67. New names are now drawn first from stocks the path did not hold; positions averaged 0.57 and 0.51 over 20 no-signal runs each. | Yes: synthetic data only; no real price or short-volume figure had been read. |
| Dec 1 ~03:21 | **Note (no change): the ADF had rows, and the seam check passed.** The monthly ADF (`FNRAshvol`) sample had rows in Aug 2009 - Feb 2010 and Mar 2014 - Jan 2015 (other months: header only, or no file), so, as planned, every day's ADF file before Aug 2018 is added. On the 24 check days the facility sum equalled the consolidated file exactly for all 501-503 matched members (short and total volume), so the consolidated file is used from Aug 1, 2018 (`seam.json`). | Yes for prices and returns: only FINRA volumes of the check days were compared; no ratio was ranked against any return. |
| Dec 1 ~04:10 | **Amendment 1: how a company's FINRA symbol is found (replaces "the ticker in the member list on that day").** A first run of `prepare.py` on the files downloaded so far showed that the member list often carries today's ticker for years when the company traded under another one, and that some old tickers have no SEC match (e.g. FB for Meta, ANTM for Elevance, MHP for S&P Global, GOOG for Alphabet's class A before 2014, IR for Trane before 2020), so FINRA rows were missing or, worse, belonged to another security that used the same ticker at another time (BNY before 2026 was a municipal fund; GEN, COR, ECHO, DOC, WTW and META in 2021 were other companies or funds). New rule, in order: (1) the company's own ticker on days it is in the member list; (2) member days that come only from Wikipedia's "Date added": a member ticker that belongs to no priced company, linked if its FINRA volume moves with the company's Nasdaq volume (Spearman correlation of daily changes in log volume at least 0.5 and 0.15 ahead of any rival on the same days; up to 3 links, for a company renamed twice); (3) days still without a row (member days and the 80 days before them, in blocks of 20+ days): every FINRA symbol is searched with the same volume test (30 candidates per block: the steadiest FINRA-to-Nasdaq volume ratio on 40 sample days); (4) outside membership, the nearest member day's symbol. The links and the searches are listed in `checks.json`. | Yes for returns: only FINRA and Nasdaq volumes were looked at; no return of any stock, portfolio or signal had been computed. |
| Dec 1 ~04:10 | **Amendment 2: a volume check on every company-year.** The FINRA rows used for a company must move with its Nasdaq volume: if the Spearman correlation of daily changes in log volume over a calendar year (at least 120 days) is below 0.3, that company-year gets no FINRA data (so it is not eligible). The correlation was 0.4 or more for all but a handful of the ~4,700 company-years seen so far (median 0.77), with a clear gap below 0.3; this removed Gardner Denver (IR) in 2019, whose rows were Trane's (Trane used the ticker IR until March 2020). Day-to-day changes are used because FINRA's volumes are not split-adjusted while Nasdaq's are. | Yes for returns (volumes only). |
| Dec 1 ~05:35 | **Amendment 3: order and blocks of the symbol search.** With all facility files in (the ADF files still downloading), the volume check removed whole years whose rows belonged to the company that used the ticker before a merger (e.g. JEF 2010-2012 was the old Jefferies, the current JEF is Leucadia, LUK; JCI before 2016 was the old Johnson Controls, the current JCI is Tyco's successor, TYC; CB before 2016 was the old Chubb, the current CB is ACE; PLD in 2010; ES 2010-2012 for Northeast Utilities, NU), and the search missed S&P Global (MHP until 2013, then MHFI). So now: the volume check runs first, the search then treats the removed years like missing days, search blocks are cut at each new year (a block can now hold one ticker), and the volume check runs again on the result. Result: 142 of 150 blocks filled (each with a Spearman correlation of 0.6-0.95 against 0.2-0.5 for the runner-up), no company-year fails the final check, and at most 252 member days stay missing for any company (S&P Global 2013, Johnson Controls 2012). | Yes for returns (volumes only). |
