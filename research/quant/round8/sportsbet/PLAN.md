# Sports "value betting" against Pinnacle: the plan, fixed before any return was computed (Nov 30, 2026)

**This is gambling, not investing.** Bookmakers limit or close accounts that win; betting is illegal or restricted
in many places; it can be addictive. This study places no bets and opens no accounts: it only reads public
historical odds.

**Question.** Using football-data.co.uk's public match files (22 European leagues, odds from many bookmakers
including Pinnacle, plus the market's best and average odds), would a rule "bet when the best available odds beat
Pinnacle's fair odds (its margin removed) by more than X%" have made money on seasons not used to choose X? How do
the Kaunitz rule, top-5 leagues only, Kelly staking and backing short favourites compare? And how fast would
bookmakers' limits stop it?

Written 21:15-21:35 UTC, Nov 30, 2026. Before writing it, the 308 match files were downloaded and only their header
rows, the share of rows with a usable value in each odds column (`coverage.py`, output `coverage.json`), the dates
on which Pinnacle's odds stop in 2025/26, and a row-count check of the file parser were read: no result column (FTR)
was opened and no return of any kind was computed. Anything changed later goes in the Amendments table at the end,
with the time and whether it was decided before any of its data was read.

## 1. Data (public, keyless, about one request a second, User-Agent "research-script/1.0")

- **football-data.co.uk**, `https://www.football-data.co.uk/mmz4281/<season>/<league>.csv`, seasons 2012/13 to
  2025/26 (folders 1213 ... 2526), 22 leagues: England E0-E3 and the National League (EC), Scotland SC0-SC3,
  Germany D1-D2, Italy I1-I2, Spain SP1-SP2, France F1-F2, Netherlands N1, Belgium B1, Portugal P1, Turkey T1,
  Greece G1. The current season (2026/27) is not used: the scored period ends with 2025/26. Column meanings: the
  site's notes page (`https://www.football-data.co.uk/notes.txt`, read Nov 30, 2026).
- **Two odds snapshots** (notes page: "Betting odds for weekend games are collected Friday afternoons, and on Tuesday
  afternoons for midweek games"; closing odds carry an extra "C"):

| Snapshot | Pinnacle | Best odds in the market | Average odds | Seasons it exists (from `coverage.json`) |
|---|---|---|---|---|
| **Pre-closing** (Friday / Tuesday afternoon) | PSH/PSD/PSA | BbMxH/D/A (BetBrain maximum) to 2018/19; MaxH/D/A ("market maximum") from 2019/20 | BbAvH... to 2018/19; AvgH... from 2019/20 | Pinnacle on 97-100% of rows to 2024/25; best and average on 99.6-100% of rows, all seasons |
| **Closing** (the last odds before kick-off) | PSCH/PSCD/PSCA | MaxCH/MaxCD/MaxCA | AvgCH/AvgCD/AvgCA | Pinnacle on 95% of rows 2012/13-2015/16, 99.6-100% 2016/17-2024/25; best and average on 99.6-100% of rows from 2019/20, none before |

  Rows a season: 7,690-7,876 (2019/20: 6,904, cut short by COVID). The "market maximum" is the best price across
  the bookmakers the site's sources (BetBrain to 2018/19, then Oddsportal) list; which bookmaker offered it is not in
  the file. **Pinnacle's odds stop during 2025/26**: only 38.8% of that season's rows have them (they end on
  Oct 18 - Nov 25, 2025 in the lower and smaller leagues and Dec 22, 2025 - Jan 14, 2026 in the top divisions). So
  tests 2-5 (which need Pinnacle) score 2025/26 only up to those dates; test 1 (which needs only the best and average
  odds) scores the whole season. The Betfair Exchange's closing odds (BFECH...) are in the files from 2024/25 (100%
  and 94% of rows); named books' closing odds (Bet365, Bet&Win, Interwetten, William Hill, VC Bet, and in 2024/25 -
  2025/26 1XBet, Betfair's sportsbook, Betfred, BetMGM, Betvictor, Coral, Ladbrokes) are used only for the exchange
  check (section 6).
- **Benchmarks** (comparison only): SPY daily total return (Yahoo chart API, adjusted close, one request), BTC and
  SOL daily closes (Binance public data, data.binance.vision, BTCUSDT and SOLUSDT, USDT taken as $1), over the
  scored window (the first to the last scored match date).

## 2. What is known when, and what the files cannot show

- **A bet is placed at the moment of its snapshot, at that snapshot's best odds.** The main tests (section 3) use the
  closing snapshot: the bet is placed just before kick-off, at the best closing odds (MaxC), when that price beats
  Pinnacle's closing fair odds (or, for Kaunitz, the closing average). Both numbers are known at the same moment, so
  nothing from the future is used. A rule that compared a Friday price with Pinnacle's *closing* odds would use the
  future and is not run.
- **The files can't show whether the best price was really there for a small account.** It is the best of ~30-50
  books at one moment; some of those books are not open to every country, some quotes are stale for seconds, some
  books cut the stake to a few dollars or void "palpable errors". Kaunitz et al. found ~30% of the odds their screen
  showed had already changed at the bookmaker. This is the study's biggest limit and is stated next to every result.
- **Price-error cap (frozen).** A best price more than 25% above Pinnacle's fair odds at the same moment is treated
  as a likely error or stale quote (bookmakers void such bets) and is not bet, in every test that uses the best
  price. The result without the cap is reported (no verdict).
- **Data hygiene (frozen).** A match is used by a test only if every odds triple that test needs is present and
  above 1.0, its Pinnacle triple's overround (sum of 1/odds) is between 1.00 and 1.10, its result (FTR) is H, D or
  A, and its date parses. Exact duplicate rows (league, date, teams) are dropped.

## 3. The rules: k = 5 frozen tests (all scored on the closing snapshot, 2020/21 - 2025/26)

Definitions. Pinnacle's fair probability of outcome i: p_i = (1/o_i) / (1/o_H + 1/o_D + 1/o_A) (proportional margin
removal, the usual default). Fair odds = 1/p_i. Edge = best odds x p_i - 1. More than one outcome of a match can be
bet if each qualifies.

| # | Test | Bet when | Price | Staking | Chosen on the fit seasons? |
|---|---|---|---|---|---|
| 1 | **Kaunitz rule** (the paper's Eq. 7) | best closing odds > 1 / (1/average closing odds - 0.05) | best closing (MaxC) | flat 1 unit | no: alpha = 0.05 is the paper's own value (chosen on its 2005-2015 data) |
| 2 | **Best odds vs Pinnacle, all 22 leagues** | edge against Pinnacle's closing fair odds > X | best closing (MaxC) | flat 1 unit | X (section 4) |
| 3 | **The same, top-5 leagues only** (E0, D1, I1, SP1, F1) | as test 2, the same X | best closing | flat 1 unit | the same X, not refit |
| 4 | **Kelly staking** of test 2's bets | as test 2 | best closing | quarter Kelly: stake = 0.25 x (p x odds - 1)/(odds - 1) of the bankroll, at most 5%, p = Pinnacle's closing fair probability | the fraction 1/4 is a fixed pick, not fit |
| 5 | **Favourite-longshot bias** (back short favourites) | Pinnacle's closing odds (with margin) <= T | Pinnacle closing (PSC) | flat 1 unit | T (section 4) |

Test 5 uses Pinnacle's own price on purpose: it checks the known bias (short favourites are said to lose less than
longshots) in the sharpest prices, not the best-price effect of tests 1-4. The same bets at the best and average
closing odds are reported (no verdict).

## 4. Fitting X and T (fit seasons 2012/13 - 2019/20 only; frozen and committed before scoring)

- **X (tests 2-4)**: the best closing odds exist in only one fit season (2019/20), so X is chosen on the one
  same-moment pair that exists in all 8 fit seasons: the pre-closing best odds against Pinnacle's pre-closing fair
  odds (same edge definition, same 25% cap). Grid: X = 0, 0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10%. The pick is the X with
  the highest week-clustered t-statistic of the flat-stake return on stake over the 8 fit seasons (ties: the lower
  X). The 2019/20 closing-pair curve is shown for information only; it does not change the pick.
- **T (test 5)**: grid T = 1.10, 1.15, 1.20, 1.25, 1.30, 1.40, 1.50, 1.60, 1.80, 2.00, on Pinnacle's closing odds
  (which exist in all 8 fit seasons), at Pinnacle's closing price; the same t-statistic pick.
- The pick is made even if every grid value lost money in the fit seasons (the test then scores the least bad one).
- `train.py` computes returns on fit seasons only (it drops test seasons before anything else) and writes
  `frozen.json`, which is committed before `score.py` is run once.

## 5. Nulls and the bar

- **Bar (each test, on 2020/21 - 2025/26, computed once):** return on stake > 0 with one-sided P < 0.05 / 5 = 0.01,
  AND beats the random null with P < 0.05.
  - P: bootstrap over calendar weeks (ISO weeks by match date, all leagues pooled; 10,000 resamples of the weeks with
    replacement, seed 1); P = (1 + number of resamples with (resampled return - observed) >= observed) / 10,001.
  - **Random null:** the same matches and stakes, each bet replaced by a uniformly random outcome (H, D or A) of the
    same match at the same price column; 2,000 draws (seed 2). P_null = (1 + draws with return >= the rule's) /
    2,001. It asks whether choosing *which* outcome to back adds anything beyond the price.
- **Average-odds null** (reported, not part of the bar): the same bets at the average closing odds, roughly what a
  bettor with one typical bookmaker would have got.
- **Expected return by Pinnacle** (reported): the mean of p_i x odds - 1 over the bets, i.e. what Pinnacle's closing
  prices said the bets were worth; compared with what they actually made.

## 6. What gets reported

For each test, scored seasons (and the fit seasons for context): bets, bets a season and a week, return on stake with
a 90% interval, P, the random null's mean and P_null, hit rate, mean odds, Pinnacle-expected return, the same bets at
average odds, each season's return, the worst losing run (most losses in a row, in kick-off order), the worst
drawdown in stakes, and dollars:
- **Flat stake = 1% of the starting bankroll**: $7 a bet on $700, $20 a bet on $2,000 (profit = units x stake).
- **Kelly (test 4)**: the bankroll compounding from $700 and $2,000, each calendar week's stakes sized from the
  bankroll at the week's start; final value and the worst fall.
- **Limits**: how many bets before a typical bookmaker limits a winning account, from Kaunitz et al. (2017) and public
  reports (cited in RESULTS.md), turned into weeks at each rule's pace; and the money made before that point.
- **Descriptive extras (no verdicts):** the pre-closing (Friday/Tuesday) versions of tests 1-3 on the scored seasons
  with their closing-line value (the mean of Pinnacle's *closing* fair probability x the pre-closing price - 1, which
  is the textbook measure of a bet's value and is far less noisy than results); tests 1-4 without the 25% cap; test
  5 at the best and the average closing odds; each league's return; the exchange check (bets whose best price equals
  the Betfair Exchange's closing price and beats every named book in the file, rescored after a 5% commission on net
  winnings, in the seasons where the exchange column exists).
- **Comparison:** holding SPY, BTC and SOL over the same window, staking SOL (about 5% a year on top of SOL's price),
  and the memecoin rule (about -5% a trade), on $2,000.
- **Costs:** none beyond the odds. Withdrawal and deposit fees, currency conversion and taxes on winnings (which some
  countries charge and others don't) are noted in general terms; no country is assumed.
- If a test passes: a forward paper-test sketch (what to record, how long, the bar), with the gambling warning
  repeated. Proposed only; nothing is built.

## 7. Honesty rules

- k = 5. Everything else is descriptive and cannot pass. The fit-season numbers are shown but carry no verdict.
- `score.py` is run on the scored seasons once, after `frozen.json` is committed. A bug fix after that is logged
  below with what changed and both results.
- Nothing about any other project data is opened.

## 8. Files and order of work

`fetch.sh` (downloads to a scratch folder, never the repo), `coverage.py` (column coverage, no results),
`common.py` (loading, rules, statistics), `selftest.py` (checks on made-up matches), `train.py` (fit seasons only ->
`frozen.json`, `train_results.json`), `score.py` (scored seasons, once -> `results.json`), `bench.py` (SPY/BTC/SOL ->
`bench.json`), `report.py` (-> `TABLES.md`). Commits: this plan and the scripts; then `frozen.json`; then the results.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 21:27, Nov 30 | Reporting only: "bets a week" divides by the weeks in which a test could bet (Pinnacle's odds stop during 2025/26), not all weeks; the Kelly bankroll path also reports its worst peak-to-trough fall. Made after `frozen.json` was committed, before `score.py` was first run. | yes |
| 21:31, Nov 30 | SPY's daily dividend-adjusted closes come from stockanalysis.com instead of Yahoo (Yahoo answered 429). | yes (no SPY price had been read) |
| 21:30, Nov 30 | After scoring: `extra.py` adds checks chosen after seeing the results (labelled as such in RESULTS.md, no verdicts): where test 4's return comes from (odds and edge bands, the largest stakes, Kelly without the bets whose "edge" is most likely a price error), dollars before limits, and the Kelly weighting on the fit seasons and on Friday prices. | no (post hoc, descriptive only) |
