# Wikipedia attention and next-week crypto returns: the results (Dec 1, 2026)

## The answer

1. **No. None of the 5 attention rules beat its benchmark** on the weeks they were not tuned on (Jan 2024 - Nov
   2026). 0 of 5 passed; the bar was P < 0.01. The best P was 0.67.
2. **Bitcoin timing did nothing.** In 2018-2023, weeks after Bitcoin's Wikipedia views jumped 25-100% were followed
   by good weeks (+3.5% on average), and the 6 weeks after views halved by bad ones (-5.1%). So the frozen rule was
   "sit in T-bills the week after views halve". In 2024-2026 views never halved: the rule simply held BTC, and
   $2,000 became **$2,834**, the same as holding. The looser version (out after a one-third drop) sat out 3 weeks
   and ended **$74 behind** ($2,760).
3. **Picking coins by attention lost money.** Holding the third of the 20 big coins whose views rose least ("quiet
   coins") turned $2,000 into **$636**. Holding all 20 equally made **$1,089**; holding BTC **$2,834**. The tuned
   "loud coins" version made **$937**. Both swapped about 6 coins every Monday, which cost about 8-11% a year.
4. **Long-short on futures went nowhere.** Long the coins whose views jumped, short those whose views fell (half
   the money each side, funding paid): $2,000 became **$1,998** (Jan 2024 - Oct 2026). T-bills made **$2,257**.
   Before trading costs it was ahead (+27% against +13%), but trading every week cost about 9% a year. Random coin
   picks did at least as well 19% of the time.
5. **Why:** Wikipedia views mostly follow prices; they don't lead them. Views rise after big price moves, more often
   after rises. Across coins, this week's jump in views said nothing about next week: the rank correlation was
   -0.01 in 2018-2023 (t = -0.5) and +0.007 in 2024-2026.

**What it means for the owner.** Free attention data (how many people look a coin up) is not a trading signal you
can use, at least not week to week and not after costs. The 2018-2023 Bitcoin pattern looked promising and then
vanished, which is what a fluke looks like. Holding BTC, or SPY ($2,000 became $3,165 over the same weeks), stayed
the simpler choice, as in about 60 earlier tests. Nothing here bears on the memecoin bot.

**Next action for you: none.**

---

## How it was done

- **Plan first.** `PLAN.md` (question, data, the article rule and the map, definitions, costs, the 5 tests, nulls,
  split, bar) was committed at 03:32 UTC on Dec 1, 2026 (commit 2b16be5), before any page view or price was read.
  Five amendments followed, each logged with its time (PLAN.md, Amendments).
- **Coins and articles.** 140 candidate coins (the larger coins of 2017-2026 with a Binance USDT pair; no pump.fun
  token, no stablecoin). A coin was kept only if it has its own English Wikipedia page about the coin or its
  blockchain, judged from page metadata and the page's first sentence before any view was read: **44 kept**. Big
  coins without their own page (VeChain, Internet Computer, Pepe, Arbitrum, Render...) or whose page is about
  something else (BNB's own titles land on the Binance exchange page, Uniswap is an exchange, Aave a lending app)
  are out. Many pages started late (Solana's in 2021, BNB Smart Chain's and NEAR's in Oct 2025, Sui's in Jul 2026).
  Renames are followed through each page's move history (67 moves since 2017), so a rename does not look like a
  jump in views.
- **The attention jump (J).** Each Monday 00:00 UTC: the page's views over the 7 days Sunday-Saturday that ended
  two days earlier, against the median of the 8 weeks before. J = ln(ratio); J = +0.69 means views doubled.
  Views: Wikimedia's daily per-article counts, English Wikipedia, "user" agent (known bots out).
- **Universe each week.** The 20 coins with the most Binance volume (28-day median, at least $5M a day) among
  those whose article had existed without a break for 13+ weeks with at least 10 views a day. Median 15 coins in
  2018-2023 (as few as 2 in early 2018), 20 in 2024-2026.
- **Prices and costs.** Binance daily closes, delisted coins included (spot from Binance's data API, checked candle
  for candle against the data.binance.vision archive: 483 of 483 identical). Perpetual futures and every funding
  payment from the archive. Spot: 0.10% fee plus 0.05-0.25% slippage per side by volume; perpetuals: 0.05% fee
  plus the same slippage plus funding; forced exits (delisting, halt, rename) 0.50%. Cash earns T-bills (13-week).
- **Split.** Fit weeks Jan 2018 - Dec 2023 (313 weeks) to see the relation and pick each test's sign and settings;
  scored weeks Jan 2024 - Nov 2026 (152 weeks; the long-short test to Oct 19, 2026, where Binance's funding archive
  ends today), computed once after `frozen.json` was committed.
- **The 5 tests (k = 5).** T1: hold BTC except the week after a 2x change in Bitcoin's views (T-bills then; the
  direction picked on the fit weeks). T2: the same with the size of the change picked too (1.25x, 1.5x, 2x or 3x).
  T3: each week hold the third of the universe with the lowest (or highest) J. T4: long one third, short the other
  third, on perpetual futures. T5: as T3 with the share held (a fifth, a third, a half) and the baseline (4, 8 or 13
  weeks) picked too.
- **The bar (P < 0.05/5 = 0.01).** Beat the test's benchmark (holding BTC for T1-T2; the equal-weight universe for
  T3 and T5; T-bills for T4) in a block bootstrap of the weekly gaps (4-week blocks, 10,000 resamples), AND beat
  99% of 10,000 random paths of the same shape (the same weeks out of BTC and switches, shuffled; or the same
  number of coins held and swapped each week, picked at random).

## Results

### First, the relation in the fit weeks (2018-2023, before any rule)

| Bitcoin's views vs the 8 weeks before | Weeks | BTC next week, average | Median | Weeks up |
|---|---|---|---|---|
| halved or less | 6 | -5.14% | -4.56% | 33% |
| down 20-50% | 51 | +0.89% | -0.31% | 47% |
| steady (within 25%) | 219 | +0.64% | +0.56% | 53% |
| up 25-100% | 35 | +3.51% | +2.58% | 66% |
| doubled or more | 2 | -8.02% | -8.02% | 0% |

Across coins (285 weeks with 6+ coins): the third with the lowest J did +0.03% a week against the universe average,
the highest third -0.18% (t = -0.7); quintiles zig-zag (lowest fifth -0.62%, highest +0.33%); the weekly rank
correlation of J with next week's return was -0.010 (t = -0.5). J is tied to the past week instead: rank
correlation +0.13 with the past week's return and +0.10 with its size. Even in these tuning years, only 1 of the
22 cross-coin variants beat its benchmark after costs (the "loudest half, 13-week baseline", frozen as T5: $2,738
against $1,951, in-sample); the fixed T3 and the long-short T4 lost to their benchmarks even in-sample and were
frozen as the less bad sign (`TABLES.md` section 2). BTC timing looked better than holding in-sample: out after a
2x slump $9,139, out after a 1.5x slump $10,228, holding $6,156.

### The frozen rules on the scored weeks (run once)

| Test (frozen on 2018-2023) | $2,000 became | Benchmark | Yearly: rule / benchmark | Worst fall | P (bootstrap) | Random paths at least as good | Trades | Pass |
|---|---|---|---|---|---|---|---|---|
| T1 BTC, out the week after views halve | $2,834 | hold BTC $2,834 | +12.7% / +12.7% | -52% | 1.00 | 100% | none in 3 years | no |
| T2 BTC, out the week after views fall by a third | $2,760 | hold BTC $2,834 | +11.7% / +12.7% | -52% | 0.70 | 75% | 4 switches in 3 years | no |
| T3 hold the "quietest" third (lowest J) | $636 | equal-weight 20 coins $1,089 | -32.5% / -18.8% | -81% | 0.98 | 81% | ~6 coins bought or sold every Monday | no |
| T4 perps: long rising-attention third, short falling third | $1,998 | T-bills $2,257 | -0.0% / +4.4% | -17% | 0.67 | 19% | ~8 positions opened or closed every Monday | no |
| T5 hold the "loudest" half (13-week baseline) | $937 | equal-weight 20 coins $1,089 | -22.9% / -18.8% | -73% | 0.73 | 47% | ~6 coins bought or sold every Monday | no |

The uncentred position (random paths at least as good) is in the second-to-last column; the bootstrap P recentred
on zero tells the same story (1.00, 0.72, 0.98, 0.64, 0.72). With 2- or 8-week blocks, doubled costs, or without
each rule's best 2 weeks, nothing comes close (`TABLES.md` section 3). Against holding BTC, T3 and T5 were far
behind (P 0.99 and 0.94).

### Did the fit-period pattern hold? (descriptive, computed after the scored run)

In 2024-2026, Bitcoin's views never halved (0 weeks); the "up 25-100%" weeks were followed by +0.2% on average
(25 weeks), not +3.5%; the correlation of J with next week's BTC return turned from +0.08 to -0.05. Across coins,
the highest-J third did slightly better than the lowest (+0.21% vs -0.15% a week against the universe, t under 1):
the opposite of what T3 bet on, and too small to matter after costs (`results_extra.json`).

Costs, measured afterwards by rerunning the frozen rules with zero costs (descriptive): T3 lost about 11% a year
to fees and slippage, T5 8%, T4 9%, the equal-weight basket 1.6%. Before costs T3 still trailed the basket (-57%
against about -43%), T5 was slightly ahead (-41%), and T4 made +27% (T-bills +13%).

## Against the owner's other options (Jan 1, 2024 - Nov 30, 2026, on $2,000)

| Option | $2,000 became | Yearly | Worst fall |
|---|---|---|---|
| T-bills | $2,266 | +4.4% | 0% |
| Holding BTC | $2,834 | +12.7% | -52% |
| Holding SOL | $1,402 | -11.5% | -74% |
| SOL staked (~5% a year added) | $1,616 | -7.1% | -72% |
| SPY (dividends in) | $3,165 | +17.1% | -19% |
| Equal mix of the 20 big coins with a page, weekly | $1,089 | -18.8% | -73% |
| Best attention rule (T1 = holding BTC) | $2,834 | +12.7% | -52% |
| The memecoin rule (about -5% a trade) | about $717 after 20 trades | | |

## What it would take in practice ($700 - $2,000, no country assumed)

- **BTC timing (T1/T2):** look up Bitcoin's weekly Wikipedia views once a week (free, e.g. the pageviews tool) and
  move between BTC and a T-bill-like fund a few times a year. Easy, but it earned nothing over holding.
- **Coin picking (T3/T5):** an exchange account, about 6 buys and sells every Monday (7-10 coins held, $70-$300
  each with $700-$2,000), roughly 8-11% a year lost to fees and spreads, and a taxable sale almost every week in
  many countries. It lost more than the plain basket.
- **Long-short (T4):** a futures account with margin; perpetual futures are not offered to retail customers
  everywhere. About 8 position changes a week, liquidation risk on sharp moves, funding paid or received every 8
  hours (net, the strategy received about 2% over the period). It earned less than T-bills.
- Nothing passed, so there is no forward paper test to propose.

## Honesty

- **Variants:** 5 frozen tests (k = 5), chosen from 32 fit-period variants (T1 2, T2 8, T3 2, T4 2, T5 18); every
  variant is reported in `TABLES.md`. T1 and T2 both ended with the "continuation" sign, T3 with "reversal", T4 and
  T5 with "continuation": the signs disagreeing is itself a sign of noise.
- **What was seen when (UTC, Dec 1, 2026):** 03:04 start; 03:06-03:30 metadata only (Binance file listings,
  Wikipedia page metadata and first sentences, one Wikidata list); 03:32 plan committed (2b16be5); 03:33-03:37 spot
  prices, T-bills, SPY and the archive check downloaded (agreement statistics only looked at); 03:38 amendment
  committed (ef9746d); 03:33-04:08 page-move metadata; 04:09 committed (c8e1c22); 03:45-04:19 perpetual files;
  04:10-04:53 page views; 04:53 panel and data checks (coverage only); 04:54 the fit run; 04:54:43 `frozen.json`
  committed (2f1b06b); 04:54:49-04:55:05 the single scored run; `extra.py`, the zero-cost rerun (cost drag) and
  this file afterwards (descriptive only).
- **Before the plan,** one reachability check downloaded a single day of the Bitcoin page's views (Jul 1, 2015,
  before the study window); only its status code was looked at. Two early status checks sent curl's output to the
  system's discard device; nothing was moved or overwritten.
- **Known before starting:** round 6's altcoin study (an equal mix of liquid Binance coins lost ~55% a year from
  Dec 2023 to Nov 2026, BTC made ~+14% a year) and round 8's sentiment study (BTC ~$60,000 now). So the scored
  years were not blind to the researcher; every choice was mechanical and made on the fit weeks.
- **Amendments** (all in PLAN.md): T4 ends where the funding archive ends (Nov 2026 files not yet published);
  the "no break" rule for articles that spent time in draft space, and title intervals built from each title's own
  moves (both before any view was read); perpetual files downloaded for all kept coins (no rule change); two crash
  fixes in `prepare.py` before any return was computed.
- **Self-test caveat:** the block bootstrap gave 7.7% false alarms at a nominal 5% on synthetic heavy-tailed data:
  slightly generous, which did not matter here (no P came near the bar).
- No bot data, no memecoin data and nothing about pump.fun were opened; no secrets were read.

## Limits

- **The universe is "big coins with their own English page", not "the biggest coins".** BNB (as a coin), XRP's
  early years, VeChain, Pepe and others are missing or enter late because Wikipedia lacked a page; many pages were
  deleted, drafted or merged for long spells (Cardano 2018-2020, IOTA 2019-2020), and those weeks are left out.
- **English Wikipedia only.** Much crypto attention is in other languages, on Google, X, Telegram or exchange apps.
  Google Trends (the measure in Da, Engelberg & Gao) was not used. Views of redirect titles other than former
  page names are not counted.
- **Bots:** the "user" class still holds some undetected automated traffic, and Wikimedia's bot detection changed
  over time (an "automated" class was split off in 2020). The 8-week ratio absorbs slow shifts, not sudden ones.
- **Timing:** a one-day lag for Wikimedia's daily counts is assumed (Saturday's views used on Monday 00:00).
  Faster (hourly) attention data might behave differently; weekly is what was tested.
- **Short scored period:** 152 weeks (147 for T4). T1 never triggered in it, so it could not show anything.
- **Costs** are modelled, not measured; cash earns T-bills (on an exchange, idle USDT earns about nothing); taxes
  and withdrawal fees are left out.

## Sources

- Da, Z., Engelberg, J. & Gao, P. (2011). In Search of Attention. Journal of Finance 66(5), 1461-1499.
  https://doi.org/10.1111/j.1540-6261.2011.01679.x
- Kristoufek, L. (2013). BitCoin meets Google Trends and Wikipedia: Quantifying the relationship between phenomena of
  the Internet era. Scientific Reports 3, 3415. https://www.nature.com/articles/srep03415
- Liu, Y. & Tsyvinski, A. (2021). Risks and Returns of Cryptocurrency. Review of Financial Studies 34(6), 2689-2727.
  NBER WP 24877: https://www.nber.org/papers/w24877
- Wikimedia pageviews API (per article, daily, agent "user"), e.g.
  https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Bitcoin/daily/20170601/20261128
- English Wikipedia action API (page metadata, first sentences, revision summaries): https://en.wikipedia.org/w/api.php
- Wikidata query service (one list of crypto article titles): https://query.wikidata.org/sparql
- Wikimedia's 2026 API rate limits (10 requests a minute without contact details; respected):
  https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits
- Binance spot candles: https://data-api.binance.vision/api/v3/klines ; archive (spot, USD-M perpetual candles and
  funding): https://data.binance.vision/?prefix=data/
- Binance fees: spot https://www.binance.com/en/fee/schedule ; USD-M futures https://www.binance.com/en/fee/futureFee
- US Treasury daily bill rates (13-week coupon equivalent):
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_bill_rates
- SPY (comparison only): https://query1.finance.yahoo.com/v8/finance/chart/SPY
- Earlier studies used for context: `research/quant/round6/altmom/RESULTS.md`,
  `research/quant/round8/sentiment/RESULTS.md`, `research/quant/round8/factors/RESULTS.md`.

## Files and how to rerun

All in `research/quant/round8/wikiattn/`: `PLAN.md` (plan, map, amendments), `RESULTS.md` (this), `TABLES.md`
(every table), `coins.py` (candidates), `common.py` (gentle getter, title filter), `articles.py` -> `resolve.json`,
`article_map.json`; `decisions.json` (the map with reasons), `fetch_views.py`, `fetch_prices.py`, `prepare.py` ->
`universe_counts.csv`, `jumps.json`, `perps_needed.json`; `checks.py` -> `checks.json`; `selftest.py`; `study.py`
-> `results_fit.json`, `frozen.json`, `results_scored.json`; `extra.py` -> `results_extra.json`; `report.py` ->
`TABLES.md`. Raw downloads were kept outside the repo and deleted at the end.

```
PY=<the repository's virtual environment>/bin/python    # numpy; run from this folder
export R8WIKI_RAW=<an empty scratch folder>
$PY -I selftest.py
$PY -I articles.py resolve && $PY -I articles.py moves     # Wikipedia metadata; ~45 min at Wikimedia's limit
$PY -I fetch_prices.py spot && $PY -I fetch_prices.py tbill && $PY -I fetch_prices.py check
$PY -I fetch_prices.py perps                               # ~35 min (archive files)
$PY -I fetch_views.py                                      # ~45 min (77 titles at <= 8 requests a minute)
$PY -I prepare.py views && $PY -I prepare.py panel && $PY -I prepare.py perps && $PY -I checks.py
$PY -I study.py fit        # rewrites frozen.json; score refuses to run unless frozen.json is committed
$PY -I study.py score && $PY -I extra.py && $PY -I report.py
```

A rerun later sees newer data (Wikipedia pages move, Binance publishes Nov 2026 funding), so small differences are
expected. `articles.py resolve` rewrites `resolve.json`; `decisions.json` (the map) is fixed by hand.
