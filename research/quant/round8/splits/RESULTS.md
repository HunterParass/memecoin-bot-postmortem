# Stock splits and buyback authorisations in S&P 500 stocks: results (Dec 1, 2026)

## The answer

1. **No. None of the 5 rules beat both SPY and random similar stocks in 2015 - Nov 2026.** The bar was P < 0.01 on
   both; the best P was 0.19. Every rule trailed SPY per trade.
2. **Splits used to work, then flipped.** In 2004-2014, a stock that announced a split beat SPY by **+8.6%** over the
   next year (after costs). In 2015-2026 it trailed SPY by **-8.0%** (71 trades). Bought for 3 months: -2.4%.
3. **Buybacks: no edge left.** After a new buyback plan (about 83 found a year), 3 months made +2.8% a trade; SPY
   made +3.6% on the same days. Big plans (at least 0.5% of the company's value) held a year made +12.5%; SPY made
   +13.4%.
4. **The news moves the price before you can buy.** The announcement day itself gave about +0.6% to +2% over SPY.
   After that, nothing reliable was left.
5. **In money:** $2,000 in SPY from Jan 2015 became **$8,606**. The split rules turned it into **$2,410-$2,620**
   (10 slots); the big-buyback rule into **$9,619**, but 1 in 17 random stock swaps on the same days did as well,
   and per trade it still lost to SPY.

**What it means for the owner:** two famous "buy after the news" patterns from the 1990s papers were still there
until about 2014, and are gone since. The jump happens on the announcement day; holding afterwards gave less than
SPY. An S&P 500 index fund, bought once, beat every rule here with no work. Nothing to build or paper-trade.

**Next action for you: none.**

---

## How it was done

1. **The plan came first.** `PLAN.md` (question, data, event rules, costs, 5 rules, nulls, the bar, the time split)
   was committed at 00:55 UTC Dec 1 before any price was downloaded. Changes are in its Amendments table, all made
   before any return was computed.
2. **Events from SEC filings.** EDGAR's full-text search looked through every 8-K (2003 - Nov 2026) of 621 past and
   present S&P 500 companies (the PEAD study's list) for split words and buyback-authorisation words. The text
   itself can't be read here (www.sec.gov refuses a generic script), only each filing's date, items and exhibit.
   - **Splits:** start from the forward splits Yahoo lists (whole-number ratios, 5-for-4 or more; spin-off
     adjustments that Yahoo also calls "splits" are dropped). The announcement is the earliest 8-K in the 200 days
     before the split whose text has split words **and** the ratio ("2 for 1", "two-for-one" ...).
   - **Buybacks:** an 8-K with a word starting "repurchas" and one of 33 phrases such as "authorized a new share
     repurchase", "authorized an additional", "authorized the repurchase of up to". Later matches within 120 days
     (quarterly releases repeating the news) are not new events.
   - **Buyback size** as a share of the company's market value: from the company's own XBRL tags in its later
     10-Q/10-K (authorised dollars or shares), divided by shares outstanding x price. Only from about 2010.
3. **Timing.** The filing's acceptance time, to the minute. Buy at that day's close if filed before 3:30 pm New York
   time on a trading day, else at the next day's close. Only while the company was in the S&P 500.
4. **Holds:** 63 trading days (3 months) or 252 (12 months). **Costs:** 0.10-0.25% a side by trading volume
   (including 0.05% slippage), doubled on days the stock moved more than 4%. About 0.36-0.39% a round trip.
5. **Compared with** (a) SPY over the same days (no cost) and (b) 20 random S&P 500 stocks of the same industry and
   size third, bought and sold on the same days with the same costs. Also the "uncentred position": how often
   random same-day portfolios did at least as well.
6. **Time split.** The only fitted number, the buyback size threshold X, was chosen on 2004-2014 events
   (X = 0.5% of market value) and committed in `frozen.json` before anything from 2015 on was computed. The
   2015 - Nov 2026 events were scored once.
7. **The bar.** A rule passes only if, on 2015-2026, its mean net excess over SPY and over the random stocks are both
   above 0, each with P < 0.01 (0.05 / 5 rules), by a block bootstrap over months of entry (blocks of 3 months for
   3-month holds, 12 for 12-month holds).

## Results

### The 5 rules on the scored years (entries 2015 - Nov 2026), after costs

| Rule | Trades | a year | Mean net | Beat SPY | vs SPY (P) | vs random stocks (P) | Random at least as good |
|---|---|---|---|---|---|---|---|
| V1 Splits, 3 months | 77 | 6.6 | +0.23% | 47% | -2.44% (0.92) | -1.14% (0.73) | 79% |
| V2 Splits, 12 months | 71 | 6.5 | +4.50% | 42% | -7.98% (0.998) | -4.96% (0.86) | 94% |
| V3 Buybacks >= 0.5% of value, 12 months | 230 | 21.1 | +12.47% | 52% | -0.97% (0.59) | +0.64% (0.19) | 38% |
| V4 All buybacks, 3 months | 972 | 83.3 | +2.82% | 45% | -0.75% (0.96) | +0.31% (0.22) | 24% |
| V5 Splits + buybacks >= 0.5%, 12 months | 301 | 27.6 | +10.59% | 50% | -2.62% (0.86) | -0.62% (0.48) | 67% |

SPY made +2.7% (V1 days), +12.5% (V2), +13.4% (V3), +3.6% (V4) and +13.2% (V5) on the same days. With every cost
doubled, all are worse (see `TABLES.md`). Passed: **none**.

### The same rules on the fitting years (entries 2004-2014)

| Rule | Trades | Mean net | vs SPY (P) | vs random stocks (P) |
|---|---|---|---|---|
| V1 Splits, 3 months | 99 | +4.36% | +1.89% (0.058) | +2.08% (0.046) |
| V2 Splits, 12 months | 99 | +17.52% | +8.56% (0.0002) | +4.44% (0.009) |
| V3 Buybacks >= 0.5%, 12 months | 80 | +20.16% | +5.77% (0.060) | +4.16% (0.091) |
| V4 All buybacks, 3 months | 675 | +2.85% | +0.85% (0.021) | +0.71% (0.025) |
| V5 Both, 12 months | 178 | +18.45% | +7.08% (0.0004) | +4.06% (0.005) |

Before 2015 the papers' drift was there (splits strongest). The early years flatter the event stocks against SPY a
bit (survivorship, see Limits), less so against the random stocks, which come from the same surviving companies.

### The average path after each event type, by era (before costs; moves above SPY)

| Event, era | Events | Announcement move | +21 days | +63 days | +252 days | +252 vs random |
|---|---|---|---|---|---|---|
| Splits 2004-2008 | 67 | +1.1% | +3.5% | +3.6% | +10.3% | +4.9% |
| Splits 2009-2015 | 43 | +1.4% | +1.7% | +1.7% | +3.5% | +1.8% |
| Splits 2016-2020 | 21 | +2.1% | -1.3% | -5.4% | -10.9% | -13.3% |
| Splits 2021-2026 | 46 | +1.6% | +0.3% | -2.9% | -6.5% | -0.6% |
| Buybacks 2004-2008 | 300 | +0.6% | +0.7% | +1.4% | +0.8% | -0.5% |
| Buybacks 2009-2015 | 463 | +0.6% | +0.5% | +1.0% | +4.4% | +2.2% |
| Buybacks 2016-2020 | 372 | +1.1% | +0.2% | -0.3% | -1.4% | -0.1% |
| Buybacks 2021-2026 | 543 | +0.9% | +0.2% | -0.4% | -2.1% | +1.5% |

"Announcement move" = from the last close before the filing to the entry close (it can't be captured by a rule that
waits for the filing). All data come after Ikenberry et al. (1995, 1996), whose samples ended in 1990-1991: they
found about +7% (splits, 1 year) and +12% (buybacks, 4 years). The drift here was still near the papers' size in
2004-2008 for splits and has been gone since about 2016, the year Fu & Huang published (they say the buyback drift
ended after 2003; here buybacks still drifted a little in 2009-2015, then stopped).

### Money: $2,000 from Jan 2, 2015 to Nov 27, 2026

| Holding | End value | a year | Worst fall |
|---|---|---|---|
| SPY, bought once | $8,606 | +13.0% | -34% |
| V1 splits, 3 months, 10 slots | $2,410 | +1.6% | -12% |
| V2 splits, 12 months, 10 slots | $2,620 | +2.3% | -34% |
| V3 big buybacks, 12 months, 10 slots | $9,619 | +14.1% | -28% |
| V4 all buybacks, 3 months, 10 slots | $5,449 | +8.8% | -40% |
| V5 both, 12 months, 10 slots | $7,348 | +11.6% | -39% |
| T-bills | $2,566 | +2.1% | 0% |
| BTC, bought once | $422,093 | +57% | -83% |
| SOL (from Apr 2020) | $148,169 | +91% | -96% |
| SOL staked at ~5% a year (assumed) | $204,797 | +101% | -96% |
| The memecoin rule | loses about 5% a trade | | |

The split rules sit mostly in cash (fewer than 2 positions on average). **The V3 account ending above SPY is not a
result:** per trade it trailed SPY (-0.97%, P 0.59); swapping each of its stocks for a random same-industry,
same-size stock on the same days ended at least as high in 6% of 500 tries (median random end: $6,029), and in 21%
for the version that holds every signal (`portfolio_check.json`; this check was added after the scored run, so it
is context only). It also skipped 137 of 242 signals because the 10 slots were full, so which trades it took was
partly luck.

### How complete the event list is, by year

| Year | Member splits found / all | Buybacks found (members) | with a size | XBRL buyback changes with an event | S&P 500 member-days covered |
|---|---|---|---|---|---|
| 2004 | 15/21 | 33 | 0 | | 54% |
| 2006 | 16/20 | 75 | 0 | | 57% |
| 2008 | 4/5 | 53 | 0 | | 61% |
| 2010 | 0/2 | 49 | 3 | | 66% |
| 2012 | 9/9 | 56 | 17 | 13/34 | 70% |
| 2014 | 6/7 | 70 | 20 | 17/50 | 73% |
| 2016 | 6/6 | 79 | 11 | 12/53 | 77% |
| 2018 | 4/5 | 100 | 28 | 16/73 | 82% |
| 2020 | 6/6 | 51 | 10 | 5/41 | 88% |
| 2022 | 8/9 | 78 | 15 | 14/70 | 92% |
| 2024 | 15/16 | 95 | 24 | 20/61 | 96% |
| 2026 (to Nov) | 7/7 | 106 | 11 | 11/49 | 99% |

Every year is in `TABLES.md` and `checks.json`. In plain words:
- **Splits: nearly complete** for the companies searched: 179 of the 207 forward splits by S&P 500 members (86%)
  have an announcement filing; the misses are mostly 2004-2011 announcements made by press release only.
- **Buybacks: about a quarter.** Of the authorisation changes the companies themselves tagged in XBRL
  (2011-2026), only about a quarter (12-38% by year) have an event here within 100 days before. Many companies announce buybacks without an
  8-K (Microsoft's September programmes, for example) or in words the 33 phrases miss. The found ones are a sample,
  not the whole population; there is no reason to think the missed ones drift more.
- **Sizes** exist for 327 of the 1,693 eligible buybacks, all from 2010 on, so X was fitted on 81 events (2010-2014).
- **Companies covered:** the searched companies hold 54% of S&P 500 member-days in 2004, 74% in 2015 and 99% in 2026
  (the rest were taken over or went bust long ago and couldn't be mapped to an SEC company number).

**Hand check** (`hand_check_sample.csv`, 20 random events of each type, by date, items and exhibit against public
knowledge of the announcements): splits 18 right, 1 dated at the shareholder vote rather than the first word
(DexCom 2022), 1 doubtful (Cummins, a July 2007 filing 175 days before a January 2008 split). Buybacks 8 right
(e.g. Apple +$50 billion Apr 30, 2020; GM $10 billion Nov 29, 2023; Capital One $16 billion Oct 21, 2025), 9
plausible, 3 unclear, none clearly wrong. Well-known splits are all dated right: Apple 2014 and 2020, Nvidia 2021
and 2024, Amazon and Alphabet 2022, Walmart and Chipotle 2024, Netflix 2015 and 2025. **Price checks:** Yahoo's daily
moves agree with Nasdaq's within half a point on 99.6% of 368,934 stock-days (150 random event stocks, 2016-2026); no split day shows a
wrong-ratio jump in either source.

## Comparison with our other options

- **SPY:** beat every rule here, with one purchase and no work ($8,606 from $2,000 since 2015).
- **BTC and SOL:** far higher returns since 2015 / 2020 (BTC $422,093, SOL $148,169 from $2,000), with 83-96% falls
  along the way. Not comparable in risk; context only.
- **Staking SOL (~5% a year):** on top of SOL's own price swings; context only.
- **The memecoin rule (about -5% a trade):** every rule here is far better than that (the worst made +0.2% a trade
  after costs), but none beats an index fund.

## What it would take in practice with $700-$2,000

- **Events:** splits about 6-7 a year among S&P 500 stocks; buyback announcements found here about 80-100 a year
  (the real number is 3-4 times that). With 10 slots, $70-$200 a position. Splitting stocks often cost $300-$1,000+
  a share before the split, so fractional shares are needed.
- **Work:** watching EDGAR's 8-K feed every day, reading each release, placing an order before the close. About
  15-170 orders a year.
- **Costs:** about 0.36-0.39% a round trip as modeled. On $2,000 that is small in dollars, but per trade it is half
  of what the buyback rules earned before costs, and short holds turn gains into yearly taxable sales (rules vary by
  country), while an index fund defers them.
- **Result to expect:** about the same as SPY at best, with more work and tax paperwork. Not worth doing.

## Honesty: what was tried and seen when

- 5 rules, fixed in the plan; one fitted number (X, 7 values tried, on 2004-2014 only). The scored years were run
  once (at 03:16 UTC Dec 1, after the frozen X was committed). The first fitting run stopped on a code error before
  printing anything; it was fixed and rerun on the same fitting events.
- Amendments, all before any return: the XBRL size tags under a second namespace (1); the split rule tightened after
  seeing filing metadata, so spin-off adjustments are not splits and the announcement must state the ratio (2, 2b);
  sizes above 50% of market value treated as tagging errors (3). A machine restart at 02:17 interrupted the price
  download; it resumed with no change.
- Context results seen after scoring and not part of the bar: announcements outside earnings releases only (5
  cuts); the money-path check (`portfolio_check.py`). One of those cuts looked better than the rest: big buybacks
  announced in a standalone release (not inside earnings), held a year: 90 trades, +2.4% vs SPY (P 0.21), +3.6% vs
  random stocks (P 0.027). With 5 rules and 5 cuts tried, P 0.027 is what luck often gives. It is a clue at most.
- The synthetic self-test (`selftest.py`) passed before scoring: it found a planted drift and none in 4 drift-free
  fakes.
- Nothing about the memecoin bot, its data or memecoins was opened or used.

## Limits

- **Event text unreadable.** Without the filings' text, buyback events come from phrase matches; precision looks
  good in the hand check but recall is only about a quarter, and sizes come from a rough rule on later XBRL tags
  (a raise and a new programme can't always be told apart).
- **Survivorship.** Companies that left the index long ago and couldn't be mapped are missing (46% of member-days in
  2004, 26% in 2015, 1% in 2026). Takeover targets and bankruptcies are under-represented in the early years. Both
  the event stocks and the random null come from the same set, so the comparison with random stocks is fairer than
  the one with SPY.
- **Earnings mix.** 54% of the buyback events and 29% of the split events were announced inside an earnings release,
  so their moves mix in the earnings news (the PEAD study found no drift after earnings either).
- **Small samples for splits** (about 70-80 scored trades); a real +3% a year edge would be hard to see. But the
  measured gap is -8% against SPY, so a hidden edge is unlikely.
- **SPY is cap-weighted.** Since 2015 the biggest stocks led, so most single S&P 500 stocks trailed SPY; the random
  null shows this (random same-size stocks also trailed SPY).

## Sources

- EDGAR full-text search: `https://efts.sec.gov/LATEST/search-index?q=...&forms=8-K&ciks=...` (the API behind
  https://www.sec.gov/edgar/search/).
- EDGAR submissions (acceptance times): `https://data.sec.gov/submissions/CIK##########.json`.
- EDGAR XBRL company facts (buyback sizes, shares outstanding): `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`.
- Yahoo Finance chart API (prices, dividends, splits): `https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>`.
- Nasdaq historical chart API (cross-check): `https://api.nasdaq.com/api/quote/<TICKER>/chart`.
- Fama-French 12 industries: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes12.zip
- S&P 500 membership and ticker-to-SEC mapping: the PEAD study's committed files (`../pead/members.csv.gz`,
  `universe_tickers.csv`, `ticker_cik.csv`, `ticker_overrides.csv`, `companies.csv`), built from
  https://github.com/fja05680/sp500 and Wikipedia's S&P 500 lists.
- Papers: Ikenberry, Rankine & Stice (1996), "What do stock splits really signal?", Journal of Financial and
  Quantitative Analysis 31(3); Ikenberry, Lakonishok & Vermaelen (1995), "Market underreaction to open market share
  repurchases", Journal of Financial Economics 39; Fu & Huang (2016), "The persistence of long-run abnormal returns
  following stock repurchases and offerings", Management Science 62(4); Boehme & Danielsen (2007), "Stock-split
  post-announcement returns: underreaction or market friction?", Financial Review 42.

## Files and rerun commands

All in `research/quant/round8/splits/`. Python: `/home/user/ClaudeBot/.venv/bin/python -I <script>`. Raw downloads go
to the scratch folder `.../scratchpad/r8splits/` (deleted at the end, so a rerun downloads again: about 1-3 hours,
mostly waiting on Yahoo's rate limit).

| Step | Command | Writes |
|---|---|---|
| Buyback phrase search | `fetch_fts_buyback.py` | `buyback_hits.csv.gz` |
| Prices | `fetch_yahoo.py` | scratch only |
| Split phrase search, then matching | `fetch_fts_split.py search`, `fetch_fts_split.py match` | `split_hits.csv.gz`, `split_candidates.csv` |
| Filing times, XBRL facts | `fetch_sec_meta.py facts`, `fetch_sec_meta.py submissions` | `xbrl_facts.csv.gz`, `acceptance.csv.gz` |
| Industries | `fetch_french.py` | scratch only |
| Data rules, price panel | `scan_adjust.py`, `prepare.py` | `adjust_flags.csv`, `prep_stats.json` |
| Event list | `events.py` | `events.csv` |
| Checks | `checks.py`, `hand_check.py`, `nasdaq_check.py fetch`, `nasdaq_check.py compare` | `checks.json`, `hand_check_sample.csv`, `nasdaq_check.json` |
| Self-test | `selftest.py` | prints PASS |
| Fit X (2004-2014) | `analysis.py fit` | `train_results.json`, `frozen.json` |
| Score (2015-2026) | `analysis.py score` | `results.json`, `trades_V1..V5.csv.gz` |
| Context, tables, money check | `context.py`, `report.py`, `portfolio_check.py` | `context.json`, `TABLES.md`, `portfolio_check.json` |

Shared code: `common.py` (paths, gentle downloads, the filing filter), `core.py` (trades, costs, nulls, bootstrap,
portfolios). `probe_fts.py` was used while choosing the phrase lists (metadata only).
