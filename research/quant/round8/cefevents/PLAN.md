# Closed-end fund events: the plan, fixed before any return was computed (Dec 1, 2026)

**Question.** Some events force a closed-end fund's (CEF's) discount to its net asset value (NAV) to close: tender
offers (the fund buys back shares at 95-99% of NAV), liquidations and open-ending or conversions (holders get NAV),
mergers into another fund (NAV for NAV), and activist settlements (usually a tender or a liquidation in exchange for
a standstill). Rights offerings usually widen the discount. This study asks:

- (a) the list of these events for US CEFs since 2005, with announcement dates from SEC filings, and the average
  discount path from 60 trading days before to 120 after, by type;
- (b) whether buying a CEF at the close after a discount-closing announcement (or after an activist's first 13D)
  and holding to completion or about 90 days (63 trading days) beats the all-CEF basket and the same funds on
  random non-event days, after costs, on events not used to choose the rule;
- (c) how many of round8/cef's rule-3 picks (the 10 widest discounts each month) had such an event, and what share of
  rule 3's edge came from those fund-months;
- (d) how many CEFs disappeared in 2017-2026 and how (merged, liquidated, converted, other), from filings: which way
  the survivorship gap of round8/cef pushes.

Background: round8/cef (committed Dec 1, 2026) found that rule 3 beat the all-CEF basket by about 10% a year in
2017-2026 (P 0.002) but its fund list holds only today's survivors (274 funds at end-2016 against ~530 by industry
counts). Its RESULTS.md, PLAN.md and TABLES.md were read in full before this plan, including which funds drove
rule 3 (energy and pipeline funds bought in 2020, the Korea Fund in 2025-26). Literature: Brauer (1984) and
Brickley & Schallheim (1985) on open-ending announcements; Bradley, Brav, Goldstein & Jiang (2010) on activist
open-ending attempts.

## 1. Rules for this work

Public, keyless sources only, about one request a second per source, User-Agent "research-script/1.0" (no name,
email or contact). SEC's document archive (www.sec.gov) refuses a generic User-Agent and is not used, so no filing
text is read: events come from SEC full-text search (efts.sec.gov: which documents of which forms contain a phrase,
with dates and companies) and data.sec.gov (each company's filing list). Raw downloads stay in the scratch folder
(`.../scratchpad/r8cefevents/<source>/`), are never committed and are deleted at the end. Scripts run with
`python -I -B` (no bytecode written into round8/cef, whose code is reused read-only). Nothing here touches the
memecoin bot, its data or memecoins.

## 2. Data

| What | Source |
|---|---|
| Funds with prices | round8/cef's 322 listed CEFs (`../cef/universe.csv`) and their CIKs (`../cef/ciks.csv`) |
| NAV, prices, distributions, T-bills, SPY | Re-downloaded exactly as round8/cef did (its fetch scripts, Nasdaq NAV symbols and prices, Yahoo before Nov 28, 2016 and for distributions and splits, Treasury bill rates); the daily panel is built with round8/cef's `prepare.py` unchanged (its checks go to `panel_checks.json` here) |
| Tender offers | efts: every document of forms SC TO-I, SC TO-I/A, SC TO-C with the fund's CIK; and the subset that matches the preferred-share query (section 3) |
| Activist settlements | efts: documents of forms SC 13D, SC 13D/A, SCHEDULE 13D, SCHEDULE 13D/A, DEFA14A, DFAN14A, 8-K, SC TO-C, 425 with the fund's CIK that contain "standstill" |
| Activist campaign starts | round8/cef's `filings_13d.csv` (initial 13Ds) with its list of non-activist filers (`../cef/frozen.json`) |
| Rights offerings | Yahoo's "split" events with a ratio between 0.80 and 1.25 (Yahoo books a rights offering's price adjustment as a small split); the announcement from efts (section 3) |
| Dead funds (census) | efts metadata (N-CSR, N-CSRS, DEF 14A filers) and data.sec.gov submissions (filing lists, current listing); efts text queries for the way each fund ended |

Dead funds have no free price or NAV history (probed before this plan: Nasdaq answers "Symbol not exists" for dead
tickers and NAV symbols; Yahoo answers "No data found, symbol may be delisted"). So (b) can only use events of funds
still listed today, and dead funds' events are listed with their dates and announced terms (merger at NAV,
liquidation at NAV), clearly labelled, without returns.

## 3. Event definitions (fixed now, from filing types and text only)

Dates are EDGAR filing dates. Filings accepted after the close can carry that day's date, so the first close at
which an event is surely known is the close of the next trading day.

- **T, tender offer (common shares).** A fund's SC TO-I / SC TO-I/A / SC TO-C documents, sorted by date, form
  clusters: a new cluster starts when a document comes more than 60 days after the previous one. A cluster is a
  tender for preferred shares (listed, not used) if more than half of its documents match
  Q_PREF = "auction rate" OR "auction preferred" OR "auction market preferred" OR "AMPS" OR "ARPS" OR "VRDP" OR
  "VMTP" OR "MuniFund Preferred" OR "variable rate demand preferred" OR "remarketed preferred" OR
  "money market cumulative preferred". Announcement = the cluster's first date. Completion = the cluster's last date
  (the final amendment, which reports the result); a cluster with no SC TO-I document has no known completion.
- **S, activist settlement or standstill.** The fund's documents that contain "standstill" (forms above), in
  clusters with a 365-day gap; announcement = the cluster's first date; no known completion.
- **A, activist campaign start.** An initial 13D by an activist filer (round8/cef's list and exclusions) on a fund
  that had no activist initial 13D in the previous 365 days. A discount-forcing signal, not a closing event; kept
  separate in (c).
- **R, rights offering (widening).** Each Yahoo split event on a fund with ratio 0.80 - 1.25, not 1, is an ex-rights
  date. Announcement = the earliest efts document of the fund in the 120 days before it, of forms 497, N-2, N-2/A,
  N-2ASR, N-2MEF, POS 8C, 424B1-424B5, 8-K or DEFA14A, matching "rights offering" OR "subscription rights" OR
  "over-subscription privilege"; if none, the announcement is unknown and the path is shown around the ex-date only.
  Fallback (only if Yahoo lists no such events): clusters (120-day gap) of documents of forms 497 and 424B1-424B5
  matching "over-subscription privilege".
- **M / L / C / O, how a dead fund ended** (census, section 7): merged into another fund, liquidated, converted
  (open-end, ETF or interval fund), other or unknown. Announcement = the earliest matching document.
- Pending mergers, liquidations and conversions of funds still listed are not searched: text search cannot tell
  which side of a merger a fund is on, and a shareholder proposal to open-end contains the same words as a board's
  decision.

## 4. The rules (k = 4, fixed now)

All long only. Entry at the close of the first trading day after the announcement's filing date; exit at a close.
One open position per fund per rule (an event that comes while the rule already holds that fund is skipped).

1. **R1, tender offers (T)**: exit at the close of the last trading day before the cluster's final filing date (a
   proxy for the expiry date, which the offer document states in advance), if that is after entry; otherwise, or with
   no known completion, after 63 trading days; never later than 63 trading days.
2. **R2, settlements (S)**: hold 63 trading days.
3. **R3, activist campaign starts (A)**: hold 63 trading days.
4. **R4, all three pooled**: each event with its own exit; one open position per fund.

**Eligible at entry** (round8/cef's screens, on the entry day): price at least $2; NAV at most 3 trading days old;
at least 126 trading days since regular trading began; median daily dollar volume over the previous 63 trading days
at least $100,000 with trades on at least 50 of them; discount (entry-day price / NAV - 1) between -60% and +150%;
no unresolved price/NAV scale jump in the previous 273 trading days; and the fitted entry-discount filter X.

**Returns.** Price total return with distributions reinvested (round8/cef's index), entry close to exit close; a
fund whose prices stop earns T-bills after its last price. **Costs** per side by the median daily dollar volume of
the 63 trading days before entry: at least $5M 0.10%; $1M-$5M 0.20%; $250k-$1M 0.35%; under $250k 0.50%; plus
0.05% slippage; net = (1 - c)(1 + r)(1 - c) - 1. No tax, no tendering (shares are sold in the market, which
understates a tender's value when the price stays below the tender price).

## 5. Nulls and the bar

- **Null 1, the CEF basket**: equal-weight buy-and-hold of every eligible CEF on the entry day, over the same
  window, no costs. Event excess e = net - basket.
- **Null 2, the same fund on random non-event days**: every entry day t' of the same fund in the same period (fit or
  test) where it passes the same screens (including X), not within 60 trading days before to 126 after any of its
  events (T of either kind, S, A, R), with the same holding length and costs. d = e - (the mean of e(t') over those
  days). Events with no valid t' are left out of null 2 (counted).
- **Statistics**: events grouped by entry month; circular block bootstrap over all calendar months of the period
  (block 6, 10,000 draws, seed 20261201); statistic = mean per event; one-sided centred P. **Uncentred position**:
  2,000 random draws, each replacing every event by its fund at one random valid t'; the share of draws whose mean e
  is at least the events' mean e.
- **Bar (each rule, alpha = 0.05 / 4 = 0.0125)**: at least 20 test events; mean e > 0 with P < 0.0125; mean d > 0
  with P < 0.0125; and the uncentred share < 0.0125. All must hold.
- SPY over the same windows and the share of events with e > 0 are reported for information.

## 6. Time split and the one fitted setting

- **Fit**: events with entry from 2005-01-01 to 2016-12-31, exits cut at 2016-12-30 (no 2017 price is used).
  One setting is chosen there, for all four rules: the entry-discount filter X in {none, discount at entry <= -3%,
  <= -6%}, by the highest mean e of R4's fit events; a value within 0.25 points of the best loses to a looser one
  (none, then -3%). X and the fit results are committed (`frozen.json`, `fit_results.json`) before any test event's
  return is computed.
- **Test (scored once)**: events with entry from 2017-01-01 to 2026-11-25 (the data end; exits cut there).

## 7. The dead-fund census (d)

- **Population**: CIKs with an N-CSR or N-CSRS document filed in 2016 and a DEF 14A document filed from
  2015-07-01 to 2017-06-30 (listed CEFs hold yearly meetings; open-end funds seldom do), plus round8/cef's 322
  CIKs. Each is classified from its data.sec.gov filing list (most recent 1,000 filings): BDC if it ever filed
  10-K, 10-Q or N-54A; open-end if it filed 485BPOS, 485APOS, 485BXT, N-1A, 497K or 24F-2NT before 2017; interval
  fund if it filed N-23C3A/B/C before 2017; otherwise a CEF. A CEF is listed if it is in round8/cef's list, its
  filing list has a 25-NSE or 8-A12B, or it has a current exchange; else unlisted (reported apart).
- **Status on Nov 30, 2026**: alive if it has a current exchange or is in round8/cef's list; converted in place if
  it filed 485BPOS, 485APOS or N-1A after 2016; else dead. Death date: the last 25-NSE after 2016-01-01, else the
  N-8F date, else the last periodic filing (N-CSR, N-CSRS, NPORT-P, N-Q, N-PX, N-CEN, N-30B-2).
- **How it ended** (deaths after 2016), from efts documents with the fund's CIK dated 30 months before to 6 months
  after its death: C if converted in place or any match for Q_CONV ("convert to an open-end", "conversion to an
  open-end", "converted to an open-end", "convert into an open-end", "conversion into an open-end", "convert the
  fund to an open-end", "conversion of the fund to an open-end", "convert into an exchange-traded fund",
  "conversion into an exchange-traded fund", "convert to an exchange-traded fund", "conversion to an exchange-traded
  fund", "converted into an exchange-traded fund", "convert to an interval fund", "conversion to an interval fund",
  "open-ending"); else M for Q_MERGE ("plan of reorganization", "agreement and plan of merger", "reorganization
  agreement"); else L for Q_LIQ ("plan of liquidation", "liquidation and dissolution", "liquidating distribution");
  else O. M, L and C pay NAV (less costs) by construction; O is unknown. The census is a text-search
  classification and is reported as approximate.
- **Direction of the gap**: counts by year and way out; with the survivors' measured event jumps (T, S) and rule 3's
  median discount at purchase, a stated range for what the dead funds could have added to or taken from rule 3.

## 8. What gets reported

- Event counts by type and year (survivors with prices; dead funds without), tender offers on preferred shares apart.
- The average and median discount path by type (days -60 to +120 around the announcement; rights also around the
  ex-date), and the change from day -1 to days +1, +5, +20, +63, +120, raw and minus the basket's median discount
  change. Fit-period paths may be looked at during the fit; test-period paths only after the one-time score.
- Each rule's fit and test results (events, mean e, mean d, P's, uncentred share, share of e > 0, SPY), pass or fail;
  dollars on $2,000 (a 10-slot account: each new test event takes a free $200 slot, idle slots earn T-bills; against
  the same money in the CEF basket and SPY).
- (c): rule 3 rebuilt from the fresh data with round8/cef's code (and how close it comes to its published numbers);
  how many of its fund-months and funds were touched by an event window (announcement to exit; T and S, and A
  apart); the share of its gross excess over the basket from those fund-months; rule 3 with those fund-months
  swapped for the next-widest fund.
- (d): the census and the likely direction of the survivorship gap.
- Comparison with SPY, staking SOL (~5% a year) and the memecoin rule (~-5% a trade); practice with $700-$2,000.
- If a rule passes: a forward paper-test sketch (proposal only).

## 9. Seen before this plan (source probes only; no return computed)

SEC full-text search reply format (ADX's 3 SC TO-I documents: dates and file names only), totals of a few test
queries (forms SC TO-I with preferred-share words: 1,414 documents, top filers PIMCO funds; N-CSR, DEF 14A, N-2,
25-NSE and N-8F documents in Q2 2016: 517, 2,539, 75, 160 and 30), data.sec.gov's filing list for ADX (form counts),
Nasdaq's and Yahoo's answers for three dead funds (TTP, DHG, JEQ: no data; XJEQX, the NAV symbol of a fund still
alive under another listing, has NAVs to Nov 27, 2026: only its dates were read). Nasdaq NAV and price downloads for
the 322 funds were started before this plan was committed; none was opened.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 2026 ~01:05 | **Amendment 1 (whose filing it is; census details).** SEC search's CIK filter matches any company on a filing, and some funds in the list are activists themselves (Saba's funds and others file 13Ds and tender documents on other funds). Each event document is now kept only if its subject (the first company named) is the fund, as round8/cef already did for its 13D list. Census: a candidate with 1,000 or more filings, all since 2017, is a fund family's trust (open-end), not one CEF; "converted in place" uses only 485BPOS, 485APOS and N-1A after 2016, as planned | Yes: no event list or census result had been read; only a dry run of the scripts on made-up prices (round8/cef's dryrun.py) and a partial event count (metadata) had been run |
| Dec 1, 2026 ~01:50 | **Amendment 2 (census death date).** A merged fund often files its final report months after its delisting, which pushed the death date to the later N-8F (e.g. a fund delisted in Feb 2026 dated Nov 2026). The delisting (25-NSE) is now also the death date when an N-8F follows it | After the test score; census: after a first look at the classification of half the filing lists (names, statuses, dates), before any way-out query was run. The census has no prices or returns |
| Dec 1, 2026 ~02:00 | **Amendment 3 (census: who existed in 2016).** The count "listed and alive at the end of 2016" wrongly included round8/cef's funds launched after 2016 (all 322 are candidates). A fund now counts only if it filed a periodic report (N-CSR, N-CSRS, N-Q, N-PX...) by the end of 2016 (or has 1,000+ filings since 2017, too many to see further back) | After the test score; census: after seeing the class counts (CEF, open-end, alive, dead by year), before any way-out query result was read |
| Dec 1, 2026 ~02:20 | **Note (machine restart, no change).** The machine restarted at about 02:17 UTC while the census's way-out queries were running (660 of 840 saved). Every saved file was checked to parse, the fetch was resumed (saved files skipped) and finished at ~02:22. The fit, the frozen filter and the one-time test score (committed 01:35 and 01:36) were done before and are untouched | Yes: nothing was redone or changed |
