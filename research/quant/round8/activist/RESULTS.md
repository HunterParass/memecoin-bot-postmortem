# Buying after an activist's Schedule 13D: results (Dec 1, 2026)

## The answer

1. **No. None of the 5 rules beat SPY on the filings kept aside (2017 - Nov 2026).** Buying the stock at the first
   close after a known activist's 13D and holding a year made **+10.3% a trade** after costs. SPY made **+15.2%** over
   the same days, and random stocks of similar size **+15.9%**. The bar was P < 0.01; the rules scored P 0.78 - 0.86
   (that is, they did worse than SPY, not better).
2. **The jump is real, but it happens before you can buy.** Activist targets rose about **6% more than SPY** in the two
   weeks up to the first close a reader of EDGAR can buy at (the filing-day move alone: +4.5% on average, +2.5% for a
   typical one). After that close there was nothing extra: over the next 12 months they trailed SPY by **5%**
   (2017-2026) and by **0.6%** (2005-2016).
3. **Any filer (founders, parent companies, buyout firms, activists): no better.** 1,142 trades, +9.2% a trade
   against SPY's +12.7%; about the same as random similar stocks (+8.5%). Waiting 5 days, small targets only, or
   6-month holds were all worse than SPY too.
4. **In money:** $2,000 from Jan 2017 in SPY became **$6,508** (price only; **$7,573** with dividends). The activist
   rule with 10 slots became **$3,570**; the any-filer rule **$2,461**; T-bills **$2,582**.
5. **One big caveat, and it does not flip the answer:** most activist targets were later **taken over** and no longer
   have public prices, so they are missing (77% of the missing ones were bought out). Even if every missing takeover in
   2017-2025 had added +25% over SPY, the activist rule would still trail SPY by about 1.5% a trade.

**What it means for the owner:** the famous "activist pop" is paid to people who own the stock before the news.
Someone reading the filing and buying at the next close gets in after the pop, and since 2017 those stocks then did
worse than an S&P 500 fund. An index fund, bought once, beat every rule here with no work.

**Next action for you: none.**

---

## How it was done

1. **The plan came first.** `PLAN.md` (question, the two universes, the activist list, event rules, costs, 5 rules,
   nulls, the bar, the time split) was committed at 03:55 UTC Dec 1, before any price was downloaded. Later changes
   are in its Amendments table (8 entries).
2. **Filings.** EDGAR's full-text search gave every Schedule 13D filed Jan 2004 - Nov 2026 (forms "SC 13D" and, since
   Dec 2024, "SCHEDULE 13D"): 38,496 initial filings, 35,992 of them from 2005 (amendments dropped). Each hit names
   the company (the "subject"), the filer, and the company's ticker if it still trades.
3. **Two universes.**
   - **ALL:** every initial 13D by anyone, except filings on funds, trusts and SPACs (3,365 dropped).
   - **ACT:** filings by a fixed list of 34 activist investors: the 14 US names in Wikipedia's "Shareholder activism"
     article as it stood in Dec 2016 (Icahn, Peltz/Trian, Ackman/Pershing Square, Loeb/Third Point, Relational, Steel
     Partners, Bulldog, ...) and 20 well-known activist hedge funds named before any price (Elliott, Starboard, JANA,
     ValueAct, Corvex, Sachem Head, Engaged, Land & Buildings, Barington, Legion, Ancora, ...).
   - One event per company per year in each universe (a second fund joining is not a new event): 22,140 ALL events
     and 804 ACT events from 2005.
4. **Timing.** The filing's acceptance time from EDGAR (UTC, converted to New York time). Buy at that day's close if
   filed before 3:30 pm on a trading day, else at the next close.
5. **Prices.** Nasdaq's public daily history (2004 - Nov 2026) for 5,869 listed stocks; Yahoo for 518 targets Nasdaq
   lacks (over-the-counter). Prices without dividends for every stock, the random stocks and SPY alike; a stricter
   second check adds SPY's dividends.
6. **Liquidity floor and costs.** Only stocks that traded at least $1 million a day (median of the 63 days before).
   Costs 0.10-0.65% a side by trading volume (half the bid-ask spread plus 0.05% slippage), doubled on days the stock
   moved more than 4% (13D days often do). No commission.
7. **Compared with** SPY over the same days, and 20 random stocks of similar trading volume (from ~6,400 stocks)
   bought and sold on the same days with the same costs.
8. **The test.** Each rule is a portfolio: every signal puts in the same dollar and holds it. Its monthly returns
   are compared with SPY's and the random stocks' (block bootstrap over months, 12-month blocks for 12-month holds).
   A rule passes only if it beats SPY (with and without SPY's dividends) and the random stocks, each with P < 0.01
   (0.05 / 5 rules), and fewer than 1% of 1,000 random look-alike portfolios do as well (the "uncentred position").
9. **Time split.** Fitting events: 2005-2016 (two thirds of the filings); scored events: Jan 2017 on, run once (07:17
   UTC), after the fitting results were committed (07:16 UTC). Nothing was tuned.

## Results

### Events a year and coverage

Initial 13Ds fell from about 2,500-2,800 a year (2005-2008) to about 1,100-1,300 (2019-2026). After one event per
company per year: 617-1,691 ALL events a year and 7-72 activist events a year (14-43 a year in 2017-2025, fewer than
before). Events with prices and at least $1 million of daily trading: ALL
36-199 a year (rising over time, because only survivors have prices), activists 2-20 a year. Per year in `TABLES.md`.

### The 5 rules on the scored events (entries Jan 2017 - Nov 2025; 6-month rule to Apr 2026), after costs

| Rule | Trades | a year | Mean net / trade | SPY same days | Random same days | Beat SPY | Month vs SPY (P) | Month vs random (P) | Random portfolios as good | Passes |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 Activists, 12 months | 114 | 12.7 | +10.3% | +15.2% | +15.9% | 37% | -0.37% (0.86) | -0.15% (0.80) | 68% | no |
| V2 Activists, 6 months | 115 | 11.5 | +5.7% | +7.6% | +5.9% | 41% | -0.57% (0.85) | -0.11% (0.57) | 74% | no |
| V3 Any filer, 12 months | 1,142 | 126.9 | +9.2% | +12.7% | +8.5% | 32% | -0.35% (0.78) | +0.11% (0.43) | 40% | no |
| V4 Activists, small targets (< $10M a day), 12 months | 21 | 2.3 | +7.9% | +17.8% | +23.8% | 38% | -1.00% (0.79) | -1.28% (0.90) | 87% | no |
| V5 Activists, buy 5 days later, 12 months | 114 | 12.7 | +9.8% | +14.9% | +15.0% | 37% | -0.38% (0.86) | -0.18% (0.81) | 60% | no |

"Month vs SPY" is the portfolio's average monthly return minus SPY's (the bar's statistic); with SPY's dividends
added every rule is a further ~0.13 points a month behind (P 0.82-0.92). With every cost doubled, all are worse.
**Passed: none.** The 90% range of V1's monthly gap against SPY is -1.06 to +0.24 points: a small hidden edge (up to
~3% a year) cannot be ruled out, but the best estimate is a loss.

Context cuts on the scored events (not verdicts): activists, large targets only: +10.9% a trade vs SPY +14.7%;
group A (the Wikipedia list) only: 22 trades, +12.2% vs +17.2%; activists, 3 months: +3.4% vs +3.9%; any filer,
6 months: +1.5% vs +6.9%.

### The same rules on the fitting events (entries 2005-2016)

| Rule | Trades | Mean net / trade | SPY same days | Random same days | Month vs SPY (P) | Month vs random (P) |
|---|---|---|---|---|---|---|
| V1 Activists, 12 months | 125 | +3.5% | +4.1% | +4.4% | +0.01% (0.37) | -0.18% (0.50) |
| V2 Activists, 6 months | 125 | +1.4% | +1.0% | -0.3% | +0.80% (0.053) | +0.65% (0.065) |
| V3 Any filer, 12 months | 703 | +4.7% | +5.8% | +7.5% | +0.06% (0.40) | -0.14% (0.77) |
| V4 Activists, small targets, 12 months | 38 | -6.6% | +3.2% | +1.1% | -0.23% (0.52) | -0.20% (0.49) |
| V5 Activists, buy 5 days later, 12 months | 125 | +4.4% | +4.8% | +4.2% | +0.06% (0.36) | -0.07% (0.46) |

Even on the years seen first, nothing came close to the bar (the best was V2 at P 0.053, which then trailed SPY on
2017-2026).

### The jump and the drift (moves above SPY)

| Events | Trades | Filing-day move (mean / typical) | Day -10 | Day -5 | Day -1 | Entry close | +5 days | +1 month (net) | +3 months | +6 months | +12 months | +12 months vs random |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Activists 2005-2016 | 125 | +3.5% / +1.9% | -0.7% | +0.8% | +2.5% | +6.1% | +6.0% | -1.2% | -0.9% | +0.7% | -0.6% | -0.9% |
| Activists 2017-2026 | 114 | +4.5% / +2.5% | -0.6% | +0.4% | +2.0% | +6.3% | +6.3% | +1.0% | -0.2% | -1.4% | -4.9% | -5.5% |
| Any filer 2005-2016 | 703 | +1.2% / +0.5% | -0.3% | +1.5% | +2.2% | +3.3% | +3.5% | +0.1% | -0.0% | -0.1% | -1.0% | -2.7% |
| Any filer 2017-2026 | 1,142 | +1.5% / +0.5% | +0.2% | +0.9% | +1.1% | +2.6% | +3.3% | -0.9% | -0.6% | -4.1% | -3.5% | +0.7% |

Days -10 to +5: the gross move above SPY counted from the close 11 trading days before the entry close. The run-up in
the days before the filing is the activist buying (the law gave it 10 days after crossing 5%, now 5 business days);
the filing-day move is from the last close before the filing to the first close a reader can buy at. Brav et al.
(2008) found about +7% in a wider window (-20 to +20 days) for 2001-2006; the size here is similar. After the entry
close there is no further gain: about level with SPY for six months, then behind it in 2017-2026.

By era (12-month holds, per trade, after costs, vs SPY): activists 12.2% behind in 2005-2008, 18.5% ahead in
2009-2012 (the rebound after the crash), 8.5% behind in 2013-2016, 3.7% ahead in 2017-2020, 13.9% behind in
2021-2025 (all in `TABLES.md`). Swings this size, in both directions, are what a small group of volatile stocks does.

### The missing targets (survivorship)

Prices exist only for companies that still trade. Of the 804 activist events, 243 could be priced and traded; 512
could not (no ticker today, or no price series). EDGAR shows what happened to those 472 companies:

| Group | Companies | Taken over | Bankrupt | Other delisting | Still filing | Unknown |
|---|---|---|---|---|---|---|
| Activist targets without prices | 472 | 363 (77%) | 39 | 55 | 5 | 10 |
| Any-filer targets without prices (300 drawn at random) | 300 | 98 | 13 | 46 | 16 | 127 |

So the priced activist sample is mostly targets that stayed independent; Greenwood & Schor (2009) found the gains
were concentrated in targets that were later taken over. **How much could this matter?** (A what-if added after
scoring, not a result.) In 2017-2025, 77 activist events had no prices: 23 got a merger proxy or tender offer within
12 months, 36 later, 5 went bankrupt, 13 other. If each of the 23 had made +25% more than SPY, the 5 bankruptcies
-60%, and the rest the same as SPY, the activist rule would trail SPY by about 1.5% a trade instead of 4.9%. It would
take about +37% over SPY per missing takeover just to break even: about a whole typical takeover premium (30-40%
over the pre-deal price), part of which the filing-day jump has already paid. The random-stock comparison is fairer: both sides come from stocks that
still trade.

## Comparison with our other options (Jan 3, 2017 - Nov 30, 2026, $2,000)

| Holding | End value | a year | Worst fall |
|---|---|---|---|
| SPY, bought once (price only / with dividends) | $6,508 / $7,573 | +12.7% / +14.4% | -34% |
| V1 activists, 12 months, 10 slots (idle cash in T-bills) | $3,570 | +6.0% | -54% |
| V2 activists, 6 months, 10 slots | $3,991 | +7.2% | -38% |
| V3 any filer, 12 months, 10 slots | $2,461 | +2.1% | -56% |
| V4 activists, small targets, 10 slots | $2,732 | +3.2% | -26% |
| V5 activists, 5 days later, 10 slots | $3,379 | +5.5% | -54% |
| T-bills | $2,582 | +2.6% | 0% |
| BTC, bought once | $116,667 | +51% | -84% (2018) |
| SOL, bought once (Coinbase prices from Jun 17, 2021) | $3,693 | +12% | -96% (2022) |
| SOL staked at ~5% a year (assumed) | $4,819 | | |
| The memecoin rule | loses about 5% a trade | | |

- **SPY** beat every rule with one purchase and no work.
- **BTC and SOL**: far bigger swings; context only, not comparable in risk.
- **The memecoin rule (about -5% a trade):** every rule here made money per trade (+5.7% to +10.3% a trade), so they
  are far better than that, but all are worse than an index fund.

## What it would take in practice with $700-$2,000 (no country assumed)

- **Signals:** about 12 activist filings a year that pass the $1 million-a-day floor (about 127 a year for any filer).
  With 10 slots of $70-$200, about 12 positions are open at once for the activist rule; the any-filer rule would need
  100+ positions, so a small account can only take a slice (the 10-slot account skipped 1,052 of 1,142 signals).
- **Work:** watch EDGAR's 13D feed every day, check the filer, place a market-on-close order before 4 pm. Many
  activist targets are mid-size companies; some trade only a few million dollars a day.
- **Costs:** about 0.2-1.3% a round trip as modeled (double on big-move days). A broker that charges a fixed fee per
  order (say $1-5) would cost 1-5% on a $100 order, more than any edge seen here. Fractional shares help.
- **Taxes:** in most countries every sale is a taxable event, and some tax gains on holdings of under a year at a
  higher rate; ~12-25 sales a year means yearly paperwork, while an index fund held for years defers tax. Rules vary
  by country.
- **Result to expect:** worse than SPY, with more work and taxes. Not worth doing.

## Honesty: what was tried and seen when

- **5 rules, fixed in the plan; nothing fitted.** The fitting period only described the data; its results were
  committed (07:16 UTC) before the one scored run (07:17 UTC).
- **What was seen before the plan:** formats and counts only (listed in PLAN.md), including the filer names each
  activist pattern matched, which led to three pattern fixes before the plan was committed.
- **Amendments (PLAN.md):** 1. Nasdaq asked only for symbols in its own screener (it returns nothing for
  over-the-counter names), four requests in flight with starts 2 s apart. 2. The self-test's fake market was fixed
  (its first version had a built-in drift). 3. One debug run of the fitting analysis on a partial panel (fitting
  events only). 4. Yahoo series must be equities (a few tickers now belong to ETFs). 5. SPY's dividends from yearly
  yields (Nasdaq has none for SPY; Yahoo refused). 6. Yahoo coverage partial (it refused nearly every request from
  ~05:45). 7. The end states (`fates.json`) were finished after the scored run; they feed no rule. 8. The
  survivorship what-if above was made after scoring.
- **Context cuts** (large targets, group A only, 3- and 6-month holds) are reported, not judged; none was close.
- **The self-test** (`selftest.json`) found a planted +12% drift (P = 0) and gave 0-2% false alarms in 100 drift-free
  fake markets.
- **Hand check** (`hand_check_sample.csv`): of 20 random activist events, 10 match well-known campaigns by date and
  names (e.g. Pershing Square at Target, Jul 2007; JANA at McGraw-Hill, Aug 2011; Elliott at Commvault, 2018), 9 are
  plausible, 1 is too recent to check; none is clearly wrong.
- Nothing about the memecoin bot, its data or memecoins was opened or used.

## Limits

- **Survivorship (the big one).** Only companies that still trade have prices: 30% of activist events (243 of 804)
  and 9% of any-filer events (2,048 of 22,140) could be traded, fewer in the early years. Most missing activist
  targets were taken over. See the what-if above; it does not change the answer, but the measured numbers describe
  "targets that stayed listed".
- **Small activist sample.** 114 scored trades; the monthly test cannot rule out an edge below about 3% a year.
- **The activist list.** Group A comes from a dated Wikipedia list; group B (20 funds) is a judgement list named
  before any price. A 2016 Wikipedia check (`wiki_check.csv`) found activist wording for only some of them (others
  had no article then, or Wikipedia refused the script). Only the main filer of each filing is matched, so a fund
  filing under an unusual entity name is missed.
- **Yahoo refused** most requests late in the run, so about 1,600 over-the-counter target tickers have no prices
  (most would fall below the $1 million floor: of the 518 such series fetched, only 33 trades passed it).
- **Price-only returns** for stocks; SPY's dividends are added from approximate yearly yields (1.1-2.2%) in the
  stricter check. The data rule that drops a series' history before any 10x one-day move cut 378 of 6,387 series.
- **Text not read.** www.sec.gov refuses a generic script, so each filing's purpose (Item 4) is not read; "activist"
  means "filed by a fund on the list", which includes some friendly or passive stakes.

## Sources

- EDGAR full-text search: `https://efts.sec.gov/LATEST/search-index?forms=SC%2013D,SCHEDULE%2013D&dateRange=custom&startdt=...&enddt=...`
  (the API behind https://www.sec.gov/edgar/search/).
- EDGAR submissions (acceptance times, SIC, tickers, later filings): `https://data.sec.gov/submissions/CIK##########.json`.
- Nasdaq daily prices: `https://api.nasdaq.com/api/quote/<SYMBOL>/chart?assetclass=stocks&fromdate=2004-01-01&todate=2026-11-30`;
  stock screener `https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true`.
- Yahoo Finance chart API: `https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>`.
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates
- Coinbase Exchange public candles (BTC, SOL): `https://api.exchange.coinbase.com/products/<PAIR>/candles?granularity=86400`.
- Wikipedia, "Shareholder activism", revision 756090840 (Dec 21, 2016):
  https://en.wikipedia.org/w/index.php?title=Shareholder_activism&oldid=756090840
- The random-stock pool: the IPO study's committed Nasdaq screener file `../ipos/pool.csv` (Nov 30, 2026), plus the
  priced targets.
- Papers: Brav, Jiang, Partnoy & Thomas (2008), "Hedge Fund Activism, Corporate Governance, and Firm Performance",
  Journal of Finance 63(4); Bebchuk, Brav & Jiang (2015), "The Long-Term Effects of Hedge Fund Activism", Columbia Law
  Review 115; Greenwood & Schor (2009), "Investor activism and takeovers", Journal of Financial Economics 92;
  Corwin & Schultz (2012), "A Simple Way to Estimate Bid-Ask Spreads from Daily High and Low Prices", Journal of
  Finance 67(2); Novy-Marx & Velikov (2016), "A Taxonomy of Anomalies and Their Trading Costs", Review of Financial
  Studies 29(1).

## Files and rerun commands

All in `research/quant/round8/activist/`. Python: `/home/user/ClaudeBot/.venv/bin/python -I <script>`. Raw downloads
go to the scratch folder `.../scratchpad/r8activist/` (deleted at the end, so a rerun downloads again: about 4 hours,
mostly Nasdaq at one request start every 2 s).

| Step | Command | Writes |
|---|---|---|
| Filings | `fetch_fts.py fetch`, `fetch_fts.py parse` | scratch, `fts_counts.json` |
| Activist list check | `events.py matches`, `fetch_wiki.py` | `act_matches.csv`, `wiki_check.csv` |
| Filing times, SIC, tickers | `fetch_sec.py timing` | `subjects.csv.gz`, `acceptance.csv.gz` |
| Events | `events.py` | `events.csv.gz`, `event_stats.json` |
| Prices | `fetch_nasdaq.py <symbols>`, `fetch_yahoo.py <symbols>`, `fetch_misc.py` (T-bills, BTC, SOL) | scratch |
| Panel and checks | `panel.py`, `checks.py`, `checks.py fatelist` | `prep_stats.json`, `checks.json`, `hand_check_sample.csv` |
| End states | `fetch_sec.py fates <list>`, `fates.py` | `fates.csv.gz`, `fates.json` |
| Self-test | `selftest.py` | `selftest.json` |
| Fitting events, then scored events | `analysis.py fit`, `analysis.py score` | `fit_results.json`, `results.json`, `trades_V1..V5.csv.gz` |
| Money and tables | `money.py`, `report.py` | `money.json`, `TABLES.md` |

Shared code: `common.py` (paths, gentle downloads), `core.py` (trades, costs, nulls, portfolio, bootstrap).
`activists.csv` holds the activist list and its name patterns; `frozen.json` the time split.
