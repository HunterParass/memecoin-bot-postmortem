# Dead closed-end funds and rule 3: results (Dec 1, 2026). POST-HOC sensitivity; not run: too little data

## The answer

1. **The check can't be done with free data.** 219 listed closed-end funds died in 2017-2026. For not one of them
   could I find both a price and a NAV for even one month. You need both to know a fund's discount.
2. **The energy funds are the worst case.** 27 energy and pipeline funds died. Only one (TPZ, now an ETF) still has
   its old prices online, and none has its NAV. So I can't tell what the "10 cheapest funds" really were at the
   end of March 2020, the picks behind the rule's best month (April 2020).
3. **The data disappears fast.** Nasdaq and Yahoo drop a fund's price history within weeks of its delisting.
   NAVs survive a little longer: 27 funds that died in 2026 still have them, but not their prices. The Internet
   Archive, the best hope, could not be reached from this machine.
4. **So the published numbers stand, with the doubt still open:** about **+9.4% a year** over the basket, or about
   **+5.5%** without energy funds. The missing funds are big: about **28% of all fund-months** in the test (at the
   start of 2017, **219 of 521** funds, 42%). They could push the result either way.
5. **The only clean fix is going forward:** record every fund's price and NAV each month, including funds that later
   die. That is the paper test the review already proposed.

**What it means for the owner.** Nothing changes. The "10 cheapest closed-end funds" rule stays a maybe: about
+5.5% a year over the basket without energy funds, with an unknown survivor effect on top, and it did not beat SPY.
Checking the dead funds for free is not possible today. If you ever want the full answer, it needs either a paid
data source or a paper test that keeps the dead funds.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` (sources in order, matching rules, end values, what counts as enough data, the exact
  re-run) was committed at 03:25:42 UTC on Dec 1, before any download. Changes are in its Amendments table (1-5).
- **The dead funds.** The 219 funds of round8/cefevents' census that were listed and alive at the end of 2016 and
  gone by Nov 2026 (its `census.csv`, the rows with a way out). "Energy" = round8/cef's own pattern (energy, MLP,
  midstream, natural resources, infrastructure) in the name or a former name: 27 funds (23 of them MLP / energy /
  midstream / pipeline, the group the review counted).
- **Tickers.** The SEC's full-text search shows the ticker it had for each company (CIK) when a filing was indexed;
  that gave 60 of the 219. The other 159 got tickers from my own knowledge of these funds, accepted only if a data
  source's own name for the symbol matched the fund's SEC name. Ticker reuse is common: GEQ, GGM, PCI, HYB, BNJ,
  EVO and NIQ now belong to other securities, and "BNY" was briefly matched to another company before a name check
  caught it (Amendment 5).
- **Sources tried, in order, for every fund (220 tickers, 210 NAV symbols, 430 symbols in all):**
  1. Nasdaq's public API: price history (`assetclass=stocks`) and the NAV symbol "X" + ticker + "X"
     (`assetclass=mutualfunds`), at least 2.2 s apart.
  2. Yahoo's chart API, the same symbols, at least 1.6 s apart (one 429 on an early probe; the full pass started
     10+ minutes later and got none).
  3. The Internet Archive: web.archive.org cut every connection during the handshake (10 tries, 03:26-04:04 UTC;
     Common Crawl's index the same). Its availability API on archive.org did answer, so I could at least see which
     archived copies of CEFConnect's fund page exist for the 27 energy funds (timestamps only).
  4. SEC: filing lists and full-text search metadata (dates, forms, who filed). www.sec.gov answered 403 ("undeclared
     automated tool") to the generic client, so no filing text (annual-report NAVs, N-PORT returns, merger ratios)
     could be read. The XBRL facts API has nothing for these funds (404 for TTP).
  5. A keyless search of public code repositories for a CEF price/NAV dataset: 8 hits, all scraper code, no data.
- **Matching rules.** A price series counts only if its ticker is the SEC's for that CIK or its name matches, and its
  last day is near the delisting date. A fund that became an ETF and kept its ticker (TPZ) is cut at the delisting.
  NAV symbols are cut at the fund's last trading day.
- **The bar for a re-run** (fixed in the plan): at least 60% of the dead funds' test months scorable by the frozen
  code (daily prices and volume, a NAV at most 3 trading days old, distributions), and at least 60% of the energy
  funds' months. A March 2020 hand check needed price and NAV for at least 70% of the dead energy funds alive then.

## The coverage table

A "test month" is one of rule 3's 119 decision dates (Dec 30, 2016 - Oct 30, 2026) on which the fund was still
listed. "Scorable" = the frozen code could use it (price, volume and a recent NAV). Full list, one row per fund with
every symbol tried and why it was accepted or rejected: `coverage.csv`; totals: `coverage.json`.

| Dead funds | funds | test months alive | months with a price | months with a NAV | scorable months | share |
|---|---|---|---|---|---|---|
| All | 219 | 13,649 | 97 (1 fund) | 3,014 (27 funds) | **0** | **0%** |
| Energy (27) | 27 | 1,809 | 97 (TPZ) | 0 | **0** | **0%** |
| MLP / pipeline (23 of the 27) | 23 | 1,625 | 97 (TPZ) | 0 | 0 | 0% |
| Not energy | 192 | 11,840 | 0 | 3,014 | 0 | 0% |
| Needed for a re-run | | | | | 60% | |

By year of death (funds, test months alive, months with a NAV): 2017: 12, 86, 0; 2018: 32, 652, 0; 2019: 19, 558,
0; 2020: 14, 613, 0; 2021: 41, 2,191, 0; 2022: 9, 574, 0; 2023: 14, 1,093, 0; 2024: 24, 2,095, 0 (TPZ's prices:
97 months); 2025: 17, 1,736, 0; 2026: 37, 4,051, 3,014.

**The 27 energy funds** (way out from cefevents' keyword census: M merger words, C conversion words, which often also
matched merger words, L liquidation, O other; "delisted" is the exchange's Form 25 date):

| Ticker | Fund | delisted | way out | test months | with price | with NAV | scorable |
|---|---|---|---|---|---|---|---|
| KYE | Kayne Anderson Energy Total Return | 2018-08-06 | M | 20 | 0 | 0 | 0 |
| CBA | ClearBridge American Energy MLP | 2018-11-19 | M | 23 | 0 | 0 | 0 |
| INF | Brookfield Global Listed Infrastructure Income | 2020-03-09 | L | 39 | 0 | 0 | 0 |
| JMF | Nuveen Energy MLP Total Return | 2020-05-05 | M | 41 | 0 | 0 | 0 |
| JMLP | Nuveen All Cap Energy MLP Opportunities | 2020-05-05 | C | 41 | 0 | 0 | 0 |
| SRF | Cushing Energy Income | 2020-06-02 | M | 42 | 0 | 0 | 0 |
| GMZ | Goldman Sachs MLP Income Opportunities | 2020-09-30 | M | 45 | 0 | 0 | 0 |
| DSE | Duff & Phelps Select MLP & Midstream Energy | 2021-06-28 | L | 54 | 0 | 0 | 0 |
| MIE | Cohen & Steers MLP Income & Energy Opportunity | 2021-08-03 | C | 56 | 0 | 0 | 0 |
| IRR | Voya Natural Resources Equity Income | 2021-06-14 | O | 54 | 0 | 0 | 0 |
| FMO | Fiduciary/Claymore Energy Infrastructure | 2022-03-07 | C | 63 | 0 | 0 | 0 |
| SMM | Salient Midstream & MLP | 2022-09-12 | C | 69 | 0 | 0 | 0 |
| MGU | Macquarie Global Infrastructure Total Return | 2023-03-13 | M | 75 | 0 | 0 | 0 |
| GER | Goldman Sachs MLP & Energy Renaissance | 2023-07-10 | M | 79 | 0 | 0 | 0 |
| CEN | Center Coast Brookfield MLP & Energy Infrastructure | 2023-10-10 | C | 82 | 0 | 0 | 0 |
| KMF | Kayne Anderson NextGen Energy & Infrastructure | 2023-11-13 | C | 83 | 0 | 0 | 0 |
| FEN | First Trust Energy Income & Growth | 2024-05-06 | C | 89 | 0 | 0 | 0 |
| FIF | First Trust Energy Infrastructure | 2024-05-06 | M | 89 | 0 | 0 | 0 |
| FEI | First Trust MLP & Energy Income | 2024-05-06 | M | 89 | 0 | 0 | 0 |
| FPL | First Trust New Opportunities MLP & Energy | 2024-05-06 | M | 89 | 0 | 0 | 0 |
| CEM | ClearBridge MLP & Midstream | 2024-09-09 | C | 93 | 0 | 0 | 0 |
| CTR | ClearBridge MLP & Midstream Total Return | 2024-09-09 | C | 93 | 0 | 0 | 0 |
| TPZ | Tortoise Power & Energy Infrastructure (now an ETF) | 2024-12-23 | C | 97 | 97 | 0 | 0 |
| NTG | Tortoise Midstream Energy | 2024-12-23 | C | 96 | 0 | 0 | 0 |
| TTP | Tortoise Pipeline & Energy | 2024-12-23 | C | 96 | 0 | 0 | 0 |
| NDP | Tortoise Energy Independence | 2024-12-23 | C | 96 | 0 | 0 | 0 |
| ETF | Aberdeen Emerging Markets Smaller Company Opp. | 2018-04-30 | C | 16 | 0 | 0 | 0 |

23 of these were still listed at the end of March 2020 (all but KYE, CBA, INF and ETF). round8/cef's list held 17
energy and infrastructure funds then, so the real March 2020 pool had more than twice as many.

**NAV without a price (27 funds, all died in 2026, 3,014 test months):** FCO, CIF, MCR, JEQ, IAE, IHD, MHN, MUE, BNY,
BFZ, BFK, BLE, BYM, MVF, MYD, MQT, BKN, MVT, NOM, CMU, CXE, CXH, VFL, NXN, NXC, NQP, NXJ (21 of them muni funds).
Nasdaq still serves their NAV symbols' full histories (some from 2000), but their price histories are gone from
Nasdaq, and Yahoo keeps only an empty stub for each.

**What a reachable Internet Archive could add** (`archive_check.json`, timestamps only): archived copies of
CEFConnect's page exist for 26 of the 27 energy funds, but they are scattered single days. Only one (CEN, Mar 28,
2020) is within a week of the end of March 2020; the others are months or years away. One page shows one day's price
and NAV, so even with access this would not give month-by-month data.

## Results

**Not run.** The plan's bar for a re-run was 60% of the dead funds' months; the data gives 0%. The March 2020 hand
check needed 70% of the dead energy funds; the data gives 0 of 23. So there is no "with dead funds" result, all funds
or ex-energy, and the survivors' panel was not rebuilt (it was needed only for a re-run).

For reference, the published numbers, unchanged (round8/leads_sens, as traded, Jan 2017 - Nov 25, 2026, after costs):

| Version | a year | $2,000 became | vs basket a year | P | vs own NAV a year | P | vs SPY a year | P | random portfolios as good |
|---|---|---|---|---|---|---|---|---|---|
| Rule 3, all funds (survivors only) | +15.8% | $8,538 | +9.41% | 0.0029 | +4.60% | 0.0032 | +1.9% | 0.29 | 0.0005 (none of 2,000) |
| Rule 3, no energy funds (survivors only) | +11.7% | $6,007 | +5.54% | 0.0037 | +4.08% | 0.0066 | -2.2% | 0.80 | not run |
| With the dead funds added | not possible: 0% of their months have data | | | | | | | | |
| SPY | +14.2% | about $7,460 | | | | | | | |

**$2,000 outcomes:** unchanged from the published ones above; nothing new could be computed.

**Data fault check** (round8/cefjan's "NAV equals price" days): not applicable. No dead fund has a price and a NAV on
the same day, so there is nothing to compare. The 27 NAV-only series were not used.

## Honesty

- **All post-hoc.** round8/cef's rule 3 was scored before this study and reviewed; this study changes no frozen
  choice and no verdict.
- **What was seen when (UTC, Dec 1).** Before the plan (03:25): only the committed write-ups (round8/cef,
  cefevents, cefjan, leads_sens, review_leads), including which funds drove rule 3. After it: one SEC display-name
  probe (TTP) and source probes (TTP and JMF on Yahoo and Nasdaq: "not found"), then the full passes (SEC 03:29-03:47,
  Nasdaq 03:42-04:00, Yahoo 03:46-03:58), then the coverage table (first pass ~03:59, fixed version 04:03).
- **What was read of the data:** only identity and spans (names, first and last dates, number of rows) and month
  counts. No price level, NAV level, discount or return of any dead fund was looked at or computed.
- **Changes after the plan:** Amendments 1-5 in `PLAN.md` (SEC display names for tickers because the archive was
  unreachable; archive.org's availability API for timestamps; the repository search; a fund that runs on as an ETF;
  two fixes to the coverage script, one of which removed 110 wrongly matched months). None could have turned "too
  thin" into a re-run.
- **Departures from the brief:** "the rest by size" became "non-muni before muni" because fund size is not known
  before data (stated in the plan); the survivors' rebuild was skipped because there was nothing to add to it.

## Limits

- **Today, from this machine.** The Internet Archive and Common Crawl could not be reached; the SEC's document archive
  refuses a generic client. With either reachable, scattered single-day snapshots and twice-yearly NAVs might be
  found, but not the daily prices and NAVs the frozen rule needs.
- **Memory tickers.** 159 tickers came from my own knowledge; a wrong one simply finds nothing (or another security,
  which the name check rejects), so it cannot add false data, but it could miss a source that used a different
  symbol.
- **The census.** Funds launched after 2016 that also died before Nov 2026 are not in it, nor are the 18 listed
  survivors with no Nasdaq NAV symbol. The census' "way out" comes from keyword search, not from reading filings.
- **Which way the missing funds push is still unknown.** cefevents' rough guess (that they most likely helped the
  rule) was not supported by prices (the review, C2), and this study could not add any.

## Sources

- SEC full-text search (metadata only): https://efts.sec.gov/LATEST/search-index?ciks=0001526329&dateRange=custom&startdt=2015-01-01&enddt=2026-11-30
- SEC document archive (refused, 403): https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001526329&type=N-CSR ;
  XBRL facts (404): https://data.sec.gov/api/xbrl/companyfacts/CIK0001526329.json
- Nasdaq public API: https://api.nasdaq.com/api/quote/TTP/historical?assetclass=stocks&fromdate=2000-01-01&todate=2026-11-27&limit=9999
  and https://api.nasdaq.com/api/quote/XMCRX/historical?assetclass=mutualfunds&fromdate=2000-01-01&todate=2026-11-27&limit=9999
- Yahoo chart API: https://query1.finance.yahoo.com/v8/finance/chart/TPZ?period1=0&period2=1796083200&interval=1d&events=div,split
- Internet Archive: https://web.archive.org/cdx/search/cdx?url=www.cefconnect.com/fund/TTP (unreachable from here) and
  https://archive.org/wayback/available?url=www.cefconnect.com/fund/TTP&timestamp=20200331 (answered)
- Common Crawl index: https://index.commoncrawl.org/collinfo.json (unreachable from here)
- Public repository search (keyless): https://api.github.com/search/repositories?q=cefconnect
- The dead-fund census: research/quant/round8/cefevents/census.csv. The published rule 3 numbers:
  research/quant/round8/leads_sens/RESULTS.md and leads_sens/cef/cef_sens.json.
- All requests keyless with the generic User-Agent "research-script/1.0", about one a second or slower.

## Files and rerun

In research/quant/round8/deadcef/: `PLAN.md` (plan and Amendments 1-5), `RESULTS.md` (this), `coverage.csv` (one row
per dead fund: tickers tried, every source's answer and why it was accepted or rejected, months alive, with a price,
with a NAV, scorable), `coverage.json` (totals, by year of death, the tier), `archive_check.json` (archived-copy
timestamps for the energy funds), `candidates.csv` (the memory tickers); scripts `common.py`, `net.py` (round8/cef's,
copied unchanged), `fetch_ids.py`, `fetch_dead.py`, `coverage.py`, `ia_available.py`, `repo_search.py`.

```
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I -B"; S=<scratchpad>/r8deadcef   # raw downloads, not committed
$P fetch_ids.py $S tickers        # SEC display names -> tickers (about 4 minutes)
$P fetch_dead.py $S tickers       # the ticker and NAV-symbol list
$P fetch_dead.py $S nasdaq        # about 18 minutes
$P fetch_dead.py $S yahoo         # about 12 minutes; waits 5 minutes after a 429
$P coverage.py $S                 # coverage.csv, coverage.json
$P ia_available.py $S             # archive_check.json (about 3 minutes)
$P repo_search.py $S              # the repository search
```
