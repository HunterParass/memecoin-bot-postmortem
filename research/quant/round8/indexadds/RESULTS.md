# Buying stocks that are joining the S&P 500: the results (Nov 30, 2026)

## The answer

1. **No. Buying a new S&P 500 member right after the news did not beat simply holding SPY.** 0 of the 5 rules
   fixed in advance passed (the bar was P < 0.01; the closest came to P = 0.24). The main rule (buy at the first
   open after S&P's announcement, sell at the close when index funds buy) made **+0.31% a trade** after costs in
   2015 - Nov 2026 (189 trades, about 16 a year). SPY made **+0.27%** on the same days. On $2,000, one trade at a
   time: **$1,719** at the end, against **$8,898** for just holding SPY.
2. **The jump happens while you can't trade.** S&P announces in the evening (about 5-7 pm New York time). By the
   next morning's open the stock has already jumped: **+4.1% more than SPY on average in 2022-2026** (87% of them
   jumped), +0.3% in 2015-2019. What is left after that open is small and shaky: +1.4% more (before costs) in
   2022-2026, -0.6% in 2015-2019, with losers as bad as **-22% in a few days** (ON Semiconductor, June 2022).
3. **The old "falls back after joining" pattern has mostly gone.** Bought at the index-fund close and held 20
   trading days, added stocks trailed SPY by 5.3% (1996-1999), 7.9% (2000-2006) and 2.6% (2007-2014), but only
   about 1% since 2015 (not reliable). Deleted stocks bought at their index-fund close and held 20 days made
   **+1.48% a trade, the same as SPY (+1.47%)** (65 trades).
4. **Did the effect disappear once it was famous?** In the 2010s, yes: the climb into the index day fell from +9.7%
   above SPY (1996-1999) and +6.9% (2000-2006) to +2.7% (2007-2014) and about 0% (2015-2019), as Greenwood and Sammon
   found. But in 2022-2026 it came back, at the announcement, mostly for companies not already in S&P's midcap index
   (2015-2026: +3.6% overnight, against +0.3% for midcap stocks moving up). This was seen after the test, so it is a
   clue, not a result.
5. **Against our other options:** $2,000 held in SPY from Jan 2015 became **$8,606**; in BTC **$380,065**; in SOL
   (from Apr 2020) **$184,051**; a steady 5% a year (SOL staking's rate, ignoring SOL's price) about $3,574. The
   memecoin rule loses about -5% a trade. This rule makes about +0.3% a trade and sits in cash two thirds of the time.

**What it means for the owner.** Index funds really are forced to buy, and that still moves prices. But the move
happens overnight, right after S&P's evening press release, before a normal buy order can fill. What is left by
the morning open is about zero after costs, and some trades lose a fifth of the money in days. A small account
cannot get in front of it. It is the same answer as every earlier test: hold a plain index fund. Nothing to build or
paper-trade.

**Next action for you: none.**

## 1. How it was done

- **Plan first.** `PLAN.md` was committed at 19:26 UTC, before any price was downloaded. It fixed the five rules
  (k = 5), the costs, the two nulls, the time split, the bar and what gets reported. Every later change is in its
  Amendments table, with the time and whether it came before any of its data was read.
- **Events.** Wikipedia's "Historical components of the S&P 500" change table (414 rows, 1976 - Nov 2026; sparse
  before 2007) gives the effective date and, through its cited S&P press releases and news stories, the
  announcement date. The fja05680/sp500 daily membership file (1996 - Aug 2026) adds changes Wikipedia lacks
  (effective dates only). PR Newswire's copies of S&P Dow Jones Indices' releases (Jul 2012 - Nov 2026, with the
  New York time) say when a trader could first act: released before 9:30 am, that day's open; otherwise the next
  day. In 2012-2016 the copies went out at about 5:30-6:45 am; since 2017 at about 5:45-7:30 pm.
- **The index-fund trade day (D0).** Index funds trade at the close of the last trading day before the change takes
  effect. D0 is that day, repaired with volume where Wikipedia lists a neighbouring date (the biggest-volume day from
  3 trading days before to 2 after the listed date). An event with no volume spike there (at least 3 times a normal
  day; the median event had 20 times) is dropped: a reused ticker, a rename or a wrong date. Against 27 S&P releases
  read in full, D0 matched the release's date 25 times (the 2 misses are releases covering several changes).
- **Prices.** Yahoo's public chart API: daily open, close, adjusted close (dividends in), volume. stockanalysis.com
  agreed with Yahoo on every common day (up to 1,254, Nov 2021 - Nov 2026) for SPY and 20 event stocks (no close
  more than 0.5% apart).
- **Costs.** 0.05% to 0.20% a side by the stock's daily dollar volume, plus 0.10% for a trade at the open. Round trip
  0.10% to 0.50%.
- **Nulls.** (1) SPY on the same days, held for free. (2) A random stock of the same sector and size: the average of
  the 10 same-sector stocks nearest in daily dollar volume, on the same days, charged the same costs.
- **The bar.** On events from Jan 2015 to Nov 2026 (earlier years are the "before" years), a rule passes only if
  its average net return is above zero and beats both nulls with P < 0.01 (0.05 / 5), one-sided, by a block
  bootstrap over months (3-month blocks, 10,000 resamples).
- **One scoring run** at 22:02 UTC; it crashed after printing the five rules (a bug in the by-era loop), was fixed
  and re-run at 22:03 with identical numbers for the five rules (Amendments). Every number below comes from that run
  (`results.json`, `TABLES.md`), plus `extra.py` (descriptive, written after it).

## 2. The five rules, scored on 2015 - Nov 2026

| Rule | Trades | Mean a trade (net) | Median | Winners | SPY, same days | Random stock, same days (net) | Edge vs SPY (P) | Edge vs random (P) | Worst trade | Passes? |
|---|---|---|---|---|---|---|---|---|---|---|
| 1. Buy next open, sell at the index-fund close | 189 | +0.31% | -0.46% | 44% | +0.27% | +0.13% | +0.04% (0.46) | +0.18% (0.36) | -22.1% | no |
| 2. Buy next close, sell at the index-fund close | 188 | +0.37% | -0.21% | 46% | +0.16% | +0.06% | +0.22% (0.33) | +0.31% (0.26) | -20.7% | no |
| 3. Buy next open, sell 5 days after | 189 | +0.05% | -0.51% | 43% | +0.05% | -0.46% | -0.00% (0.49) | +0.48% (0.24) | -29.5% | no |
| 4. Buy next open, sell 20 days after | 188 | +0.84% | -0.17% | 49% | +1.36% | +0.59% | -0.52% (0.64) | +0.21% (0.42) | -40.6% | no |
| 5. Buy a deleted stock at its index-fund close, sell 20 days after | 65 | +1.48% | -0.05% | 49% | +1.47% | +0.98% | +0.01% (0.47) | +0.50% (0.40) | -31.3% | no |

The same with 1- and 6-month blocks, with costs doubled, with the 15 events that failed the volume check but whose
name matches, and on "press-release dates only" or "PR Newswire-timed only": every P stays above 0.17 (TABLES.md
sections 1 and 6-7). Rule 1's mean depends on one trade: without Tesla (Dec 2020, +50.7%) it is +0.04% a trade.
Rule 5's mean depends on PG&E (Jan 2019, +143% in 20 days, bought in its bankruptcy crash): without it, -0.73%.

**$2,000, one event at a time** (events sharing an entry day share the money; cash earns nothing between trades):

| Rule | Trades taken | $2,000 became | SPY held over the same span (Jan 2015 - Nov 2026) |
|---|---|---|---|
| 1 | 174 of 189 | $1,719 | $8,898 |
| 2 | 174 of 188 | $2,196 | $8,933 |
| 3 | 154 of 189 | $1,894 | $8,845 |
| 4 | 103 of 188 | $3,053 | $8,871 |
| 5 | 56 of 65 | $2,574 | $8,638 |

The worst single trade of rule 1 (ON Semiconductor, Jun 2022, -22.1%) would cost $442 of $2,000.

**The "before" years (events up to 2014, mostly 2007-2014):** rule 1 made -0.31% a trade (54 trades), -0.52% against
SPY; rules 2-4 also lost to SPY; rule 5 made +19.7% a trade on 21 deletions (median +7.0%, P 0.07-0.08), driven by a
few huge rebounds (Crown Cork & Seal +164% and Owens-Illinois +125% in Dec 2000, MBIA +62% in Dec 2009). In 2015-2026
it made +1.5%.

## 3. Where the move happens: the average path, by era

From the last close before the news to the first open one can trade ("overnight"), then to the index-fund close
(D0), then after it. All "minus SPY" (TABLES.md section 5; `extra.json`).

| Additions (before costs) | Events | Overnight jump | Open to D0 |
|---|---|---|---|
| 2007-2014 | 51 | +1.5% | 0.0% |
| 2015-2019 | 90 | +0.3% | -0.6% |
| 2020-2021 | 28 | +2.2% (median +0.6%) | +1.1% |
| 2022-2026 | 71 | **+4.1% (median +4.2%, 87% up)** | +1.4% (median +0.8%) |
| 2015-2026, moving up from the S&P 400 | 92 | +0.3% | -0.6% |
| 2015-2026, all others | 97 | +3.6% | +1.4% |

The reversal measured directly (buy at the index-fund close, hold 20 trading days, minus SPY), every addition with
prices: 1996-1999 -5.3% (16), 2000-2006 -7.9% (13), 2007-2014 -2.6% (66), 2015-2019 -0.2% (92), 2020-2026 -1.7% (98).

The climb into the index day (from 10 trading days before D0 to D0, minus SPY; this window holds the announcement in
most years): 1996-1999 +9.7% (16 events), 2000-2006 +6.9% (13), 2007-2014 +2.7% (66), 2015-2019 -0.1% (92), 2020-2026
+5.7% (99). Deletions over the same window: 2007-2014 -3.2% (17), 2015-2019 -7.6% (14), 2020-2026 -1.2% (51); 20
days later they had regained 6.3, 2.2 and -2.5 points.

**The published record for the decades before this data** (from the papers' abstracts): Shleifer (1986) and Harris
and Gurel (1986) found about +3% around the announcement (as quoted by Greenwood and Sammon). Greenwood and Sammon
(Journal of Finance, 2025) find the addition effect fell from 7.4% in the 1990s to under 1% in the decade to 2020,
and deletions averaged only 0.1% in 2010-2020; they point to more additions being S&P 400 stocks moving up, whose
index buying is offset by midcap funds selling. Chen, Noronha and Singal (2004) found a lasting gain for additions
but no lasting loss for deletions. This data agrees for 2007-2019 and adds that 2022-2026 looks different, but
only overnight.

## 4. Against holding SPY, BTC or SOL, staking SOL and the memecoin rule

| Option | $2,000 became (Jan 2015 - Nov 27, 2026 unless noted) |
|---|---|
| Rule 1, one trade at a time | $1,719 |
| Hold SPY | $8,606 |
| Hold BTC | $380,065 |
| Hold SOL (from Apr 13, 2020) | $184,051 |
| A steady 5% a year (SOL staking's rate from the brief, SOL's price ignored) | about $3,574 |
| Memecoin rule (about -5% a trade, from the brief) | loses money |

Rule 1 is close to zero a trade, holds stocks about a third of the time (a median of 4 trading days a trade) and
gave up the market's rise in between.

## 5. What it would take in practice with $700 - $2,000 (no country assumed)

- **Access:** a broker with US stocks and, ideally, fractional shares (several additions cost $300-$1,000+ a
  share). Each event: read S&P DJI's release (about 5-7 pm New York time), place a buy for the next open, then a
  market-on-close sell for the day before the change takes effect. About 16 events a year, each a few days long.
- **Costs that break it:** the rule's +0.3% a trade (before tax) is smaller than a typical non-US broker's fee plus
  currency conversion (often 0.25-1.5% a round trip). Short-term gains are taxed in most places.
- **Being faster:** many brokers allow after-hours trading (4-8 pm New York time), when the release comes out.
  Whether part of the overnight jump can be caught there is not tested here (it needs intraday after-hours prices);
  spreads after hours are wide, and as in round 7's listings test, a move that happens within minutes of a public
  post tends to go to the fastest automated traders.

## 6. Honesty: what was tried and seen, and when

- **Tested on the scored events:** the 5 rules above (k = 5). **Descriptive, no verdict:** 6 more holding windows
  (the reversal), 6 splits (S&P 400 movers or not, recent listings or not, press-dated, PR Newswire-timed), costs
  doubled, 1- and 6-month blocks, without the best trade, with the failed-volume events, 5 eras, 3 average paths,
  and `extra.py` (the overnight jump by year), written after the scoring run.
- **Timeline (UTC, Nov 30):** plan 19:26; event dates, volumes and data checks only until about 21:00 (the
  date-handling amendments, all before any return was read: PR Newswire timing, first-announcement dates, download
  order; the pipeline was smoke-tested on partial data with every output deleted unread); fit-period numbers first
  seen at about 21:03 on partly downloaded data (`train.py`), which led to the identity fixes (Amendments, 21:03);
  download stopped at 22:00; frozen and committed at 22:02; scored at 22:02-22:03.
- **Known beforehand from general knowledge:** the literature's shrinking effect; Tesla's big run-up between its
  Nov 2020 announcement and Dec 2020 inclusion. Wikipedia cited Tesla's follow-up release (Dec 11), not the Nov 16
  announcement; the fix (search for the earliest release) is generic and made before any price was read, and it
  moved 5 events. Tesla is rule 1's best trade (+50.7%); the rule fails with or without it.
- **The 2022-2026 overnight jump** was not a planned question; it is reported because it explains the result, and
  it would need new data to be trusted. Likewise the descriptive split "not moving up from the S&P 400" did best
  after the open (rule 1: +1.39% a trade, +1.00% over SPY, P = 0.09): found after the test, short of any bar.
- **Frozen files:** every script and data file matches its hash in `frozen.json` except `common.py`, which differs
  only by the logged crash fix.

## 7. Limits

- **Survivorship.** Yahoo has only stocks that still trade. Of 247 additions announced in 2015-2026, 189 were traded;
  22 have no Yahoo data (bought out or delisted later), 31 were spin-offs or new listings with no volume history, 5
  failed the identity checks. Of 158 non-takeover deletions in 2015-2026, only 65 could be traded; 80 (about half)
  are missing, very likely the worst ones, so rule 5's +1.48% is if anything too kind. Before 2007 only 32 of 131
  (1996-1999) and 23 of 183 (2000-2006) additions have prices.
- **Thin random-stock pool.** Yahoo throttled this network to under one ticker a minute, so the download stopped at
  22:00 with 496 of the 2,102 tickers asked (the event stocks came first). The pool was 458 stocks with a known
  sector, thin in utilities, communication services, energy and consumer staples. The matches were on average about
  1.2 times bigger or smaller than the event stock (by daily dollar volume). The SPY comparison does not depend on it.
- **Missing events.** Wikipedia's table is a selection before 2015 (115 rows for 2007-2014, where S&P made about 20-40
  changes a year); additions without a dated reference (26) were left out of the announcement rules.
- **Timing assumptions.** Additions without a PR Newswire match (mostly 2006-2011) assume an after-close
  announcement; if the news came out earlier, the "before" numbers understate the jump. Daily data only: no
  after-hours prices.
- **Other:** today's sectors are used for every year; Yahoo's adjustment of spin-offs and reverse splits can distort a
  few windows (one window has a daily move above 50%: PG&E's bankruptcy); taxes and currency costs are not modelled.

## 8. Sources

- Wikipedia, "Historical components of the S&P 500" (change table, raw wikitext read Nov 30, 2026):
  https://en.wikipedia.org/wiki/Historical_components_of_the_S%26P_500 ; current members and GICS sectors:
  https://en.wikipedia.org/wiki/List_of_S%26P_500_companies , https://en.wikipedia.org/wiki/List_of_S%26P_400_companies ,
  https://en.wikipedia.org/wiki/List_of_S%26P_600_companies
- fja05680/sp500, "S&P 500 Historical Components & Changes (Updated).csv": https://github.com/fja05680/sp500
- S&P Dow Jones Indices' releases on PR Newswire (listing and 30 releases):
  https://www.prnewswire.com/news/s%26p-dow-jones-indices/ (S&P's own sites and the Wayback Machine refused this network)
- Prices: Yahoo Finance chart API, https://query2.finance.yahoo.com/v8/finance/chart/SPY (and one per ticker);
  check: stockanalysis.com's public history API, https://stockanalysis.com/
- Greenwood, R. and Sammon, M. (2025), "The Disappearing Index Effect", Journal of Finance 80(2), 657-698:
  https://ideas.repec.org/a/bla/jfinan/v80y2025i2p657-698.html (working paper: https://www.nber.org/papers/w30748)
- Chen, H., Noronha, G. and Singal, V. (2004), "The Price Response to S&P 500 Index Additions and Deletions: Evidence
  of Asymmetry and a New Explanation", Journal of Finance 59(4), 1901-1930:
  https://www.econbiz.de/Record/the-price-response-to-s-p-500-index-additions-and-deletions-evidence-of-asymmetry-and-a-new-explanation/10005334684
- Shleifer, A. (1986), "Do Demand Curves for Stocks Slope Down?", Journal of Finance 41(3); Harris, L. and Gurel, E.
  (1986), "Price and Volume Effects Associated with Changes in the S&P 500 List", Journal of Finance 41(4) (cited as
  quoted by Greenwood and Sammon; not re-read).

## 9. Files and rerun commands

All in `research/quant/round8/indexadds/`. Python: `/home/user/ClaudeBot/.venv/bin/python -I`. Raw downloads go to
the scratch folder in `common.RAW` (override with `R8IDX_RAW`); they are not in the repo.

| File | What |
|---|---|
| `PLAN.md` | The plan and the Amendments table |
| `events.py` -> `events.csv`, `pool.csv`, `tickers.txt` | Event table from Wikipedia, fja05680 and PR Newswire (no prices) |
| `fetch_press.py` -> `prn_releases.csv`, `press_check.csv` | PR Newswire listing and the 30-release check |
| `priority.py` -> `tickers_priority.txt`; `fetch_prices.py` -> `fetch_log.csv` | Yahoo downloads in priority order |
| `fetch_second.py` | stockanalysis.com check prices |
| `common.py` | Panel, D0, costs, nulls, rules, bootstrap, account, paths |
| `checks.py` -> `checks.json`, `events_located.csv`; `identity_review.csv` | Data checks; reviewed name mismatches |
| `selftest.py` | Synthetic checks of the bootstrap, costs and account |
| `train.py` -> `train_results.json`, `train_trades.csv` | The "before" years |
| `freeze.py` -> `frozen.json` | Every choice and script hash, committed before scoring |
| `score.py` -> `results.json`, `score_trades.csv`, `paths.csv`; `report.py` -> `TABLES.md` | The scoring run and tables |
| `extra.py` -> `extra.json` | Descriptive add-on written after scoring |

Rerun: `python -I events.py; python -I fetch_press.py; python -I priority.py; python -I fetch_prices.py;
python -I fetch_second.py; python -I -c "import common; common.build_panel()"; python -I checks.py;
python -I selftest.py; python -I train.py; python -I freeze.py; python -I score.py; python -I report.py;
python -I extra.py` (from this folder). Yahoo may throttle; the fetcher resumes where it stopped.
