# Dead closed-end funds and rule 3: the plan, fixed before any download (Dec 1, 2026, ~03:30 UTC)

**This is a POST-HOC sensitivity.** round8/cef's rule 3 (each month, hold the 10 US closed-end funds with the widest
discount to NAV) was scored on Dec 1, 2026 on today's surviving funds only. It beat the equal-weight CEF basket by
+9.41% a year as traded (P 0.0029) and its own NAV by +4.60% (P 0.0032); without energy funds +5.54% (P 0.0037) and
+4.08% (P 0.0066) (research/quant/round8/leads_sens/RESULTS.md). round8/cefevents counted 219 listed CEFs alive at the
end of 2016 that died by Nov 2026, 23 of them energy / MLP / pipeline funds. This study asks whether keyless public
sources hold enough prices and NAVs of the dead funds to add them back, and if so how rule 3 changes. It changes no
frozen choice of round8/cef and no verdict; its result is reported next to the published one.

**Seen before this plan** (all from the committed write-ups, no data): round8/cef's, cefevents', cefjan's,
leads_sens' and review_leads' results in full, including that EMO, TYG, KF, SRV and NML gave about half of rule 3's
gain and that EMO and TYG made +90% and +82% in April 2020; cefevents' census of dead funds (names, CIKs, death
dates, keyword "way out"); my own background knowledge of fund tickers and of some of these funds' histories (no
numbers). No price or NAV of any dead fund has been looked at, and no source has been probed.

Changes after this commit go in the Amendments table at the end, with the time and "before any of its data was
read?".

## 1. Rules for this work

- Public, keyless sources only; generic User-Agent "research-script/1.0" (no name, email or contact); no accounts,
  keys, logins or payments. Never a changed User-Agent to get past a limit or a bot check.
- Pace: Nasdaq at least 2 s between requests; Yahoo at least 1.5 s, and 5 minutes' wait after any 429; SEC
  (data.sec.gov, efts.sec.gov) about 1 s; Internet Archive (web.archive.org, CDX and snapshots) at least 3 s.
- Raw downloads in `<scratchpad>/r8deadcef/<source>/` (one new folder per source), never committed, deleted at the
  end. Scripts and small result files (under ~1 MB each) in this folder. Nothing here touches memecoins or the
  owner's bot.

## 2. Which funds

- **Dead funds:** the 219 rows of `research/quant/round8/cefevents/census.csv` with a way out (column `mode` set):
  listed CEFs alive at the end of 2016 and gone by Nov 2026. Identity = the census CIK, its EDGAR name and former
  names, its delisting date (`nse_last`, the exchange's Form 25) and death date.
- **Energy:** a dead fund is "energy" if round8/cef's `robust.ENERGY` pattern (energy, mlp, midstream, natural
  resources, infrastructure) matches its census name or former names (27 funds; the narrower MLP / energy / midstream
  / pipeline group the review counted is 23 of them). Survivors keep leads_sens' classification.
- **Not covered (stated as limits):** funds launched in 2017-2026 that also died before Nov 2026 (not in the census);
  the 18 listed survivors without a Nasdaq NAV symbol (not in round8/cef's list).
- **Order of work:** the 27 energy funds first; then the other 192, non-muni funds before muni funds (rule 3 held
  65% equity, 26% "other" and 10% bond + muni funds; fund size is not known before data, so it cannot set the order).

## 3. Sources, in the order tried

For each dead fund, a ticker is needed first, then daily prices (with volume, distributions, splits), then daily
NAVs, then the end value.

1. **Tickers.** (a) The census ticker column; (b) the Internet Archive's copies of the SEC's ticker files
   (`www.sec.gov/files/company_tickers.json`, `www.sec.gov/include/ticker.txt`): one CDX listing each, then up to
   one snapshot a year 2016-2026 (these map CIK -> ticker, which settles ticker reuse); (c) for a fund still
   without one, candidates from my own knowledge, each marked "candidate" until a source confirms it (rule below).
2. **Nasdaq public API** (`api.nasdaq.com`): the ticker's price history (`assetclass=stocks`) and candidate NAV
   symbols ("X" + ticker + "X", and any 5-letter X...X symbol an archived Nasdaq mutual-fund symbol list gives for
   the fund name) as `assetclass=mutualfunds`.
3. **Yahoo chart API** (`query1/query2.finance.yahoo.com/v8/finance/chart/<symbol>?period1=0&...&events=div,split`):
   the ticker (prices, volume, distributions, splits, and the meta name) and the same candidate NAV symbols.
4. **Internet Archive** (`web.archive.org/cdx/search/cdx` then `web.archive.org/web/<timestamp>id_/<url>`): CDX
   listings, per dead ticker or NAV symbol, of archived (a) CEFConnect data responses
   (`cefconnect.com/api/v3/pricinghistory/<T>/*`, `.../api/v3/...` daily pricing) and fund pages; (b) Nasdaq API
   responses (`api.nasdaq.com/api/quote/<T or NAV symbol>/*`); (c) Yahoo chart responses
   (`query1/query2.finance.yahoo.com/v8/finance/chart/<T>*`); (d) Nasdaq Trader's mutual-fund symbol list
   (`nasdaqtrader.com/dynamic/symdir/mfundslist.txt`) for the dead funds' NAV symbols; (e) for the energy funds, the
   sponsors' fund pages and NAV-history pages (First Trust, Tortoise, Nuveen, ClearBridge / Legg Mason, Goldman
   Sachs, Cushing, Duff & Phelps / Virtus, Cohen & Steers, Guggenheim, Salient, Kayne Anderson, Brookfield / Center
   Coast). A snapshot is downloaded only when its listing shows it can add daily or month-end price or NAV data for
   a dead fund in Jan 2017 - Nov 2026 (the newest snapshot before the fund's death first, since a history response
   holds everything before it).
5. **SEC EDGAR** (data.sec.gov submissions JSON and efts.sec.gov full-text search; www.sec.gov refuses a generic
   client and is not used): filing lists, delisting (25-NSE) and deregistration (N-8F) dates, and the way out from
   filing metadata: the other entity named on the fund's 425 / N-14 / merger proxy filings (the acquirer: a listed
   CEF, an open-end fund or an ETF trust). No filing text can be read, so N-CSR NAVs, N-PORT monthly returns and
   merger exchange ratios are recorded as "not reachable".
6. Any other keyless source found on the way is added only by an amendment, before its data is read.

## 4. Matching rules (ticker reuse is common)

A price or NAV series is accepted for a dead fund only if both hold:
1. **Identity:** the archived SEC ticker file maps that ticker to the fund's CIK on a date while the fund was alive;
   or the source's own name for the symbol (Yahoo's meta name, Nasdaq's or CEFConnect's fund name) shares at least
   60% of its words with the fund's EDGAR name or a former name, after dropping round8/cef's generic words
   (`universe.words`, Jaccard >= 0.6).
2. **Dates:** the series' last trading day falls between 45 days before and 15 days after the fund's delisting date
   (`nse_last`; when missing, within 365 days before the census death date and not after it). Anything a source
   shows after the fund's last trading day (a later fund reusing the ticker) is cut off.
A NAV series is paired with a price series only through the same fund (CIK), never through the ticker alone. Every
accepted and rejected series is listed in `coverage.csv` with the reason.

## 5. End values (what a holder received)

Set from the way out found in section 3.5, valued with the data in hand, and applied the day after the last close:
- **Merger into another listed CEF** (B) at NAV: A-shares become NAV_A / NAV_B shares of B (both NAVs from the last
  NAV date both have, on or before A's last trading day), worth B's close; the position then follows B's price total
  return to the month end. Needs B's NAV and price (B is a survivor in the panel or another covered dead fund).
- **Conversion to an open-end fund or ETF, liquidation, or a full tender at NAV:** the last NAV, in cash; then
  T-bills to the month end.
- **Way out unknown, or the data needed above missing:** the last close, then T-bills (round8/cef's own rule for a
  price series that ends inside a month).
The run is also reported with every dead fund leaving at its last close (a check that the end values do not drive
the result).

## 6. Coverage: what counts as "good enough"

A **dead-fund month** is a test decision date (Dec 30, 2016 - Oct 30, 2026) on which the fund was alive (before its
last trading day). It is **covered** if the frozen code can score it: daily closes and volumes on at least 50 of the
63 trading days before d-1, a NAV dated no more than 3 trading days before d-1, distributions known (from Yahoo or
the NAV source), and daily closes to the next decision date or the last trading day.
- **Full re-run:** at least 60% of all dead-fund months covered AND at least 60% of the energy funds' months.
- **Energy-only re-run:** the energy funds' months at least 60% covered but all funds' under 60%: only the dead energy
  funds are added (the ex-energy result then cannot change and is reported as unchanged; labelled partial).
- **Too thin:** otherwise. No re-run. The report gives the list of dead funds with the months covered and which
  fields, and stops (plus the hand check below when its data exist).
- **March 2020 hand check** (whatever the tier, if the data exist): at the Mar 2020 decision date (Mar 31, 2020;
  signal Mar 30), the 10 widest discounts with the dead energy funds added, and their April 2020 returns, if at least
  70% of the dead energy funds alive then have a price and NAV for Mar 30, 2020 and a close for Apr 30, 2020 (or
  their last day). Month-end-only data (e.g. a snapshot) may be used here, labelled as such; nowhere else.
Funds with partial coverage in a re-run are added with what exists: a month without a discount makes them ineligible,
as for any fund in round8/cef.

## 7. The exact re-run

1. **Rebuild the published numbers first.** The 322 survivors re-downloaded as round8/cef did (Nasdaq NAV and price
   files, Yahoo for pre-Nov 2016 prices, distributions and splits, SPY; US Treasury bills), assembled with
   round8/cef's `prepare.py` unchanged, END = 2026-11-25 (leads_sens' `panel.py`), and rule 3 run with leads_sens'
   as-traded $2 screen (`sens_cef.py`'s `split_scale` and `eligibility`). It must reproduce +9.41% / +4.60% (all)
   and +5.54% / +4.08% (ex-energy) within 0.05 points a year before any dead fund is added; else the pipeline is
   fixed first.
2. **Add the dead funds.** Their accepted series are written into the same raw formats (a Nasdaq-style price file of
   Yahoo's split-adjusted closes and volumes, a Nasdaq-style NAV file, a Yahoo file for distributions and splits) in a
   derived folder, and appended to a copy of `universe.csv` (fund type from round8/cef's `universe.fund_type`; rule 3
   does not use it). The panel is rebuilt with the same unchanged `prepare.py`; only rows are added.
3. **End values** (section 5) are applied to the built panel's price total-return index of each dead fund at its
   last day, then round8/cef's monthly returns are recomputed by its own code (`core.Panel._monthly`).
4. **Rule 3 as traded**, all funds and ex-energy (dead energy funds removed too), with: the equal-weight basket rebuilt
   from all eligible funds (dead ones included while alive), own NAV, SPY, costs, the $2 as-traded screen, the
   centred block bootstrap (6-month blocks, 10,000 draws, seed 20261130) and the 2,000 random portfolios drawn from
   the enlarged pool (the uncentred position) - all exactly as frozen.
5. **Data fault check** (round8/cefjan): days where over 8% of funds with both show |P / NAV - 1| < 0.05% (the NAV
   symbol carrying the price) are listed by source, with the test signal days and month ends they touch. As in
   cefjan and leads_sens, nothing is changed when no signal day or month end is touched; if one is, the result is
   also reported with the fund-days on that day set to "no discount".

## 8. What gets reported

- The coverage table: each dead fund, its ticker, the source of each field (price, volume, distributions, NAV, end
  value), months alive in the test and months covered; totals for all and energy.
- If re-run: published vs with dead funds, all and ex-energy; against the basket, own NAV and SPY (a year, P, random
  share); $2,000 outcomes; also with every dead fund leaving at its last close; which dead funds the rule picked and
  what they gave; what changed in March - April 2020.
- Honesty (what was seen when; all post-hoc), limits, sources with URLs, files and rerun commands.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
