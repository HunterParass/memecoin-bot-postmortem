# Prediction markets: can a simple rule beat the price? (Nov 30, 2026)

## The answer

1. **No simple rule beat these markets.** On the year they weren't tuned on (Dec 2025 - Nov 2026), all five
   rules lost money after costs, from **-0.4% to -3.0% a bet**. None came near the bar: every P was above 0.5,
   and the bar was 0.003.
2. **The famous bias was real but small, and it faded.** In 2023-25 long shots were overpriced (contracts at 7
   cents won 3% of the time), so buying the 95-cent-plus favourite a week out made **+0.7% a bet**. In the last
   year the same bet made **-0.4%**: it lost 1.5% of the time, and breaking even needed under 1.1%.
3. **Favourites win 99 times in 100 and still don't pay.** Each win makes about 1%; one surprise loses the whole
   stake and wipes out about 90 wins. Following a week's drift lost 3% a bet. Fading 30-point jumps made +13% a
   bet before costs, but spreads and fees took all of it.
4. **Compared:** staking SOL pays ~5% a year for no work. The best rule here came to about -15% a year if the
   money were always in it (90%: -76% to +28%). The memecoin rule is about -5% a trade. Kalshi, with its real bid
   and ask, says the same: nothing cleared the bar.
5. **In practice:** these markets are legal in some places and blocked, limited or treated as gambling in
   others, so check before anything else. Knowing more than the crowd about one election could still be an edge
   for a person; a simple rule on the prices is not. Nothing is proposed to build.

What it means for the owner: prediction markets are much fairer than memecoins (the prices mean roughly what
they say), and that is exactly why a simple rule can't beat them after costs. The money in a market like this goes
to people who know something specific, or who provide the quotes, not to rules anyone can read off a chart.

## The verdict and the key numbers

### The verdict: the 5 fit-chosen rules on the year they weren't tuned on

| Rule (the variant the fit period chose) | Fit 2023-01 to 2025-11: bets, net a bet, P | **Test 2025-12 to 2026-11: bets, net a bet (90%), P** | Holds? |
|---|---|---|---|
| 1. favourite >= 0.95 at E-7d | 677, +0.7%, 0.022 | **268, -0.4% (-1.8 to +0.7), 0.683** | no |
| 2. against YES <= 0.05 at E-7d | 595, +0.6%, 0.065 | **232, -0.8% (-2.3 to +0.4), 0.843** | no |
| 3. drift >= 20 pts at E-2d | 62, -8.4%, 0.821 | **195, -3.0% (-9.8 to +3.7), 0.767** | no |
| 4. fade jump >= 30 pts, sell after 24h | 776, -3.0%, 0.841 | **675, -0.7% (-7.2 to +6.0), 0.580** | no |
| 5. favourite >= 0.90 at E-7d, other | 326, +1.5%, 0.011 | **99, -1.5% (-5.8 to +0.9), 0.802** | no |

The bar: P < 0.05 / 18 = 0.0028 on the test period, with a mean above 0. "E-7d" means 7 days before the market's
scheduled end. Even in the fit period, where each rule had its best variant picked, nothing reached the bar.

### Risk and money, the same 5 on the test period

| Rule | Won | Lost the whole stake (95% upper) | Break-even loss rate | One worst loss erases | Days locked | Return a year (90%) | Before costs | Random-time null | Rule minus null (90%) |
|---|---|---|---|---|---|---|---|---|---|
| 1. favourite >= 0.95 at E-7d | 99% | 4 of 268 = 1.5% (3.4%) | 1.1% | 88 wins | 9.0 | -15% (-76% to +28%) | +0.1% | -0.8% | +0.4 (-0.8 to +1.7) |
| 2. against YES <= 0.05 at E-7d | 98% | 4 of 232 = 1.7% (3.9%) | 1.0% | 105 wins | 9.4 | -31% (-95% to +16%) | -0.4% | -0.9% | +0.1 (-1.2 to +1.5) |
| 3. drift >= 20 pts at E-2d | 76% | 47 of 195 = 24.1% (29.7%) | 20.5% | 4 wins | 3.7 | below -100% (below -100% to +359%) | -0.3% | -1.8% | -1.2 (-8.2 to +5.8) |
| 4. fade jump >= 30 pts, sell after 24h | 34% | - (sold after 24 h) | - | 1 win | 0.9 | below -100% (below -100% to +2455%) | +13.3% | -8.1% | +7.4 (+1.0 to +14.1) |
| 5. favourite >= 0.90 at E-7d, other | 97% | 3 of 99 = 3.0% (7.6%) | 1.6% | 63 wins | 9.0 | -61% (below -100% to +39%) | -0.9% | -2.7% | +1.2 (-2.8 to +3.8) |

How to read it:
- **Lost the whole stake / break-even loss rate.** A favourite bought at about 98.4 cents breaks even if it loses
  fewer than 1.1% of the time. It lost 1.5% of the time (4 of 268), so it lost money. Bets that almost always win
  need this check: a sample with no surprise in it looks perfect to most statistics.
- **Return a year** is simple, not compounded: what a dollar kept always in such bets would earn. "Below -100%"
  means the money would be gone well inside a year (short holds make the figure huge either way).
- **The worst losing streak** was 1 bet for the favourite rules (losses are rare and scattered), 3 for the drift
  rule and 16 for the jump fade.
- **Random-time null:** the same rule's entry at random hours. The jump fade beat it by 7 points a bet, so jumps
  do partly bounce back, but the round trip (two spreads and two fees on a cheap side) costs more than the bounce.
  In the fit period too: +7 to +10% a bet before costs, -3 to -5% after.

### Calibration 7 days before the scheduled end (how often YES won, against its price)

| YES price, cents | Fit: markets | Fit: avg price | Fit: won YES | Test: markets | Test: avg price | Test: won YES |
|---|---|---|---|---|---|---|
| 0-5 | 586 | 1.6 | 0.7% | 229 | 1.3 | 1.7% |
| 5-10 | 139 | 7.0 | 2.9% | 79 | 7.4 | 7.6% |
| 10-20 | 157 | 15.0 | 11.5% | 143 | 15.0 | 20.3% |
| 20-30 | 130 | 24.5 | 19.2% | 284 | 25.2 | 26.1% |
| 30-40 | 124 | 34.3 | 36.3% | 263 | 35.0 | 32.3% |
| 40-50 | 146 | 45.3 | 47.3% | 501 | 46.0 | 44.3% |
| 50-60 | 111 | 53.8 | 60.4% | 494 | 52.5 | 49.8% |
| 60-70 | 91 | 64.9 | 56.0% | 162 | 64.5 | 63.0% |
| 70-80 | 52 | 74.2 | 78.8% | 115 | 74.4 | 76.5% |
| 80-90 | 46 | 84.8 | 80.4% | 70 | 84.3 | 75.7% |
| 90-95 | 37 | 92.2 | 83.8% | 32 | 92.5 | 90.6% |
| 95-100 | 82 | 97.8 | 100.0% | 36 | 97.0 | 100.0% |
| Brier score (lower is better) | 1701 | | 0.107 | 2408 | | 0.194 |

- **Fit period (2023-25):** the favourite-longshot bias, small: YES at under 10 cents won about half as often as
  its price said (0-5 cents: priced 1.6, won 0.7%; 5-10 cents: priced 7.0, won 2.9%; both intervals exclude zero),
  and all 82 markets at 95 cents or more won. Elsewhere the gaps are within noise.
- **Test period (the last year):** the long-shot gap was gone (5-10 cents: priced 7.4, won 7.6%). The test sample
  is 59% sports games, many near 50-50, which is why its Brier score is higher; it doesn't mean worse prices.
- **One day out** (TABLES.md) the two periods disagree outright: in the fit period cheap YES won less than priced;
  in the test period cheap sides (5-50 cents) won about 4-6 points *more* often than priced and 60-95-cent
  favourites about 5-10 points less (favourites bought at 90-95 cents a day out won 86% of 243 bets and lost 9% a
  bet). Seen only in the test period, in a sports-heavy sample, it's a reason for caution, not a rule.
- **30 days out** the picture is the fit period's again: under 20 cents won a little less than priced, 95+ won
  every time (36 fit and 17 test markets), but the sample at 30 days is small (757 fit, 380 test).

### Kalshi cross-check: the same 5 rules on Kalshi's real bid and ask, with its fee

| Rule | Fit: bets, net a bet, P | Test: bets, net a bet (90%), P |
|---|---|---|
| 1. favourite >= 0.95 at E-7d | 16, +2.1%, <0.0001 | 80, +0.8% (-2.1 to +2.2), 0.262 |
| 2. against YES <= 0.05 at E-7d | 10, +1.8%, <0.0001 | 60, +0.3% (-3.7 to +2.2), 0.406 |
| 3. drift >= 20 pts at E-2d | 8, -8.6%, 0.569 | 23, +35.2% (+7.7 to +62.4), 0.018 |
| 4. fade jump >= 30 pts, sell after 24h | 7, -23.3%, 0.905 | 29, -9.2% (-33.4 to +20.5), 0.721 |
| 5. favourite >= 0.90 at E-7d, other | 10, +2.9%, <0.0001 | 25, -0.5% (-12.8 to +4.1), 0.536 |

Kalshi markets: 133 fit, 605 test.

- The fit-period Kalshi samples are tiny (8-16 bets; P < 0.0001 on 16 bets that all won says nothing). On the test
  period nothing clears 0.0028. Rules 1 and 2 are slightly positive on Kalshi (+0.8%, +0.3%) and rule 5 slightly
  negative, all within noise.
- The drift rule's +35% on Kalshi comes from 23 bets over 17 series and 16 weeks, 13 of them season-long sports
  markets (team wins, division winners). On Polymarket the same rule lost 3% a bet on 195 test bets (+24% on 18
  politics bets, -8% on 167 sports bets) after losing 8% in the fit period. Too few and too inconsistent to count.
- Kalshi's real half-spreads 7 days out (0.5 cents near 0 or 1, 1.0-1.5 cents elsewhere, test period) are close
  to the Polymarket estimate used here (0.05-0.95 cents near 0 or 1, 0.5-1.5 cents elsewhere), which supports the
  cost model.

### How it compares

| | What you'd expect | Work | What can go wrong |
|---|---|---|---|
| Staking SOL | ~5% a year (in SOL) | none | SOL's price |
| Best rule here (favourites >= 95 cents, a week out) | about -0.4% a bet, ~-15% a year with money always in it (90%: -76% to +28%) | a check every day, a new bet every few days | one surprise erases ~90 wins; rules disputes |
| The bot's memecoin rule | about -5% a trade | the bot | the market's mood, fees ~3 points |

## The only steady-looking slice (found after the fact; not tested)

Within rule 1, the bets placed at **98 cents or more** made +0.4% a bet in both periods: 1 loss in 440 fit bets,
0 in 181 test bets (about +16-17% a year if money were always in it). This is the classic "nothing will happen"
bet: buying the NO of "will X happen by the date?" a week before the date. It is not evidence of an edge:
- it was found by slicing after the results were in (not one of the 18 registered variants);
- it breaks even at a loss rate of 0.4-0.65%, and the data can't rule out a higher one (95% upper bounds 1.1% and
  1.6%). One surprise wipes out about 150-230 wins;
- telling it apart from zero would take some 1,000-2,000 bets, and the books at 98-99 cents are thin.
If the owner ever wanted to look further, the honest way would be to register exactly this slice first and paper
-record it forward for months. Nothing is proposed.

## How it was done

1. **Plan first.** PLAN.md was committed (f0b1ac5) before any price was compared with any outcome. Its
   amendments (section 11) say what changed, when and why. The main one was made on synthetic data before any real
   price was read: it fixed a hindsight leak in the random-time null.
2. **Markets.** Polymarket's public list of resolved markets, one scheduled-end day at a time, 2023-01-01 to
   2026-11-25: two outcomes, lifetime volume of $10,000 or more, ran at least a day, resolved cleanly to 0 or 1.
   288,879 markets qualified (57,305 in the fit period, 231,574 in the test period; 62% of the test period is
   sports). A seeded random sample: at most 10 markets an event, then 120 a month (fit) and 400 a month (test):
   3,198 + 4,800 markets, of which 3,188 + 4,798 had prices.
3. **Prices.** One price an hour from the order-book API, for the last 15 days before the scheduled end and 2
   days around 30 days before it. On 40 live markets the history's latest point equalled the order book's
   midpoint exactly in all 40 (the last trade in only 1), so a price here is a midpoint, and a buyer pays half the
   spread on top.
4. **Moments.** Everything is timed from the **scheduled** end date, which a trader knows in advance, and a market
   counts at a moment only if it was still trading then. Timing from the actual close would use hindsight (a
   "by the date" market that hit early would be scored a week before the hit).
5. **Costs.** Half the spread (the median of 2,509 live books on Nov 30, by price and volume: 0.05-0.95 cents
   within 5 cents of 0 or 1, 0.5-1.5 cents in the middle); Polymarket's taker fee today, rate x p x (1 - p) with
   rates of 0-5% by category, on every buy and sale; and the money locked from the bet to the market's actual
   close (a mean of 9 days for a bet placed 7 days out, since resolution comes a couple of days after the
   scheduled end). Most of these markets were fee-free when they traded; the no-fee result is in TABLES.md.
6. **Fit, then test once.** The fit period (scheduled to end 2023-01 to 2025-11) picked one variant per family
   (smallest P). The picks and the fit results were committed (7e2f43b) before the test period (2025-12 to
   2026-11) was scored, once, at 03:51 UTC on Nov 30. P is one-sided, from 10,000 resamples of whole weeks (so
   markets that resolve together, like an election night, count as one block).
7. **Kalshi.** 600 random Kalshi series (150 each: politics, sports, crypto, other), their settled markets with
   10,000+ contracts traded, at most 3 an event and 6 a series: 740 markets with real hourly best bid and ask.
   The 5 fit-chosen variants were run there with Kalshi's quotes and fee (0.07 x p x (1 - p) a contract).

All 18 variants, both periods, the 30-day and 1-day calibration tables, calibration by category, results by
category, by year and by entry price, the half-spread table, the empty-book sensitivity and the Kalshi
calibration tables are in **TABLES.md**.

## What it would take in practice

- **Where it's allowed.** Prediction markets are legal and regulated in some places, treated as gambling or banned
  in others, and the venues themselves block or limit many countries and some provinces and states (Polymarket
  lists dozens of places where you can only close positions and a few where you can't trade at all; Kalshi has its
  own rules on who may sign up). Check the venue's restricted list and local law first. Getting around a block with a VPN breaks the
  venue's terms and can get funds frozen.
- **Money and accounts.** Polymarket's main venue runs on USDC (a dollar stablecoin) from a crypto wallet; Kalshi
  takes bank money after identity checks. Either means an account, identity checks and a deposit. None of that was
  done here, and none is proposed.
- **Patience with tiny wins.** The favourite rules win about 99 bets in 100 and make about 1% on each; one
  surprise costs the whole stake. Making that steady would need many small bets across many unrelated markets, all
  the time, in books that are thin at 97-99 cents.
- **Rules risk.** A market pays on its written rules, read by a resolution process that can be disputed. Some
  "surprises" are things that happened; some are things that counted.
- **Dollars, not SOL.** These markets settle in dollars; the owner's money is in SOL. Moving between them costs a
  little and changes what "a good year" means.
- **Taxes.** Winnings are usually taxable; check locally.

## Honesty

- **Tried:** 5 rule families, 18 variants (k = 18), all shown for both periods (TABLES.md). The bar was fixed first:
  P < 0.05/18 on the test period. Two checks were added after the fit run and before the test run (PLAN.md 11):
  the 18 variants with empty-book midpoints removed, and the loss-rate check. Neither is tested; neither changes
  the answer. The "98 cents or more" slice above and the one-day reversal in the test period were noticed after
  scoring and are not evidence.
- **Changes after the plan** (PLAN.md 11, with times): the null's hindsight fix (on synthetic data, before any real
  price); listing and sampling mechanics (the API refuses offsets past 2,000); Kalshi's quote rules (before any
  Kalshi outcome); after the fit run, the two descriptive checks; after the first Kalshi run, a fix so Kalshi never
  "buys" at 100 cents when nobody is selling (it had booked half the favourite bets as 0% trades). None changes
  the verdict.
- **The fit period's best results were the most likely to be flukes**, and they were: rule 5 (favourites in
  "other" markets, +1.5% a bet, P 0.011 in the fit) went to -1.5% in the test.
- **Not every surprise is a surprise.** The fit period's four favourite-rule losses (price 95.5-98.5 cents) were a
  football group winner (Austria, Euro 2024), a Belgian election result, a polling-average bracket and a
  candidate's party bid. Each erased about 80 wins.
- **Synthetic check.** Before any real data was read, the scorer was run on fake markets whose prices are fair by
  construction: every rule came out near zero before costs and nothing passed the bar.

## Limits

- **Prices are hourly midpoints**, not trades. A buyer is assumed to pay the midpoint plus half of *today's*
  typical spread at a $100 size. Real books in 2023-24 were thinner (this flatters the fit period), and at the
  moment of a jump the book is often much wider than typical (this flatters the jump fade).
- **Empty books show 0.500.** At one day out, 271 of 2,547 fit markets sat at exactly 0.500 (an empty book's
  midpoint, not a price). Removing those hours changes the rules' results by under 4 points and no verdict
  (TABLES.md, sensitivity).
- **Fees** are today's schedule applied to every year. For the favourite rules the fee is tiny (about 0.1 cent a
  share); for trades on the cheap side it is a large share of the cost.
- **The sample** is 7,998 of 288,879 markets, weighted equally by month (so 2024 counts more in the fit period than
  its volume would give it). The test year is mostly sports; a politics-only test would have about 300 markets.
- **Scheduled end dates** are sometimes edited after the fact; if an edit moved a date to the actual outcome, a
  little hindsight could creep in. Resolution came a mean of about 2 days after the scheduled end, and the money
  stayed locked until then.
- **Kalshi** is 740 markets from 600 sampled series; it uses Kalshi's close time, which moves when a market closes
  early (some hindsight); its fit period is too small to say anything alone.
- **What isn't here:** order-book depth (a $100 bet fits; thousands may not at 98 cents), liquidity rewards and
  holding rewards some markets pay, deposit and withdrawal costs, and any market before 2023 (no price history).

## Exposure

None. No memecoin data, bot code, journal or BOOST-rule outcome was opened; nothing was logged in
research/EXPOSURE_LOG.md because there was nothing to log.

## Sources (all public, no key, no account)

| Source | URL | What it gave | Span used | Gaps |
|---|---|---|---|---|
| Polymarket market list (Gamma API) | https://gamma-api.polymarket.com/markets | every resolved market with $10,000+ volume that ran a day or more: outcome, scheduled end, actual close, volume, tags | scheduled ends 2023-01-01 to 2026-11-25 | markets scheduled past Nov 25 but closed early aren't listed (they couldn't be scored at any moment anyway) |
| Polymarket price history (order-book API) | https://clob.polymarket.com/prices-history | one midpoint an hour: the last 15 days before the scheduled end, plus 2 days around 30 days before | same | nothing before the order book (late 2022); at most 15 days a request; 10 sampled markets had no history |
| Polymarket live books (Gamma API, open markets) | https://gamma-api.polymarket.com/markets?closed=false | best bid and ask for the spread estimate, and the midpoint check | one snapshot, Nov 30, 2026 ~01:45 UTC | today's books, not past ones |
| Polymarket fees | https://docs.polymarket.com/trading/fees | the taker fee formula and its rates by category | today's table | earlier schedules not on the page |
| Polymarket geographic restrictions | https://docs.polymarket.com/developers/CLOB/geoblock | that blocked and close-only places exist (described generally above) | Nov 30, 2026 | |
| Kalshi series, markets, hourly candles | https://api.elections.kalshi.com/trade-api/v2 (`/series`, `/historical/markets`, `/markets`, `.../candlesticks`) | real hourly best bid and ask, outcomes | 600 random series; closes 2023-01-01 to 2026-11-25 | a sample of series, not of all markets; fit period small |
| Prior research | Bürgi, Deng and Whelan, "Makers and Takers: The Economics of the Kalshi Prediction Market", UCD working paper 2025/19, https://www.ucd.ie/economics/t4media/WP2025_19.pdf | a favourite-longshot bias on Kalshi: cheap contracts win far less often than their price, and takers lose on average | Kalshi 2021-2025 | |

Manifold's public API was reachable but is play money, so it wasn't used.

## Files

- `PLAN.md`: the plan, fixed before any return was computed, and its amendments (section 11).
- `list_markets.py` (the listing), `sample_markets.py` (the sample), `fetch_history.py` (hourly prices),
  `snapshot_spreads.py` (today's books and the midpoint check), `fetch_kalshi.py` (Kalshi), `common.py`
  (dates, categories, fee rates), `score.py` (calibration, the 18 variants, the null, the bar),
  `score_kalshi.py` (Kalshi), `report.py` (TABLES.md), `report_compact.py` (the tables above).
- `fit_choice.json`: the 5 variants the fit period chose (committed before the test run).
- `results_fit.json`, `results_test.json`: every number, by variant, category, year and entry price (aggregates
  only, no per-market rows); `results_fit_nohalf.json`, `results_test_nohalf.json`: the empty-book sensitivity;
  `results_kalshi.json`: the cross-check.
- `universe.json`: the listing's counts by month, period and category, and why markets were dropped.
- `sample_ids.csv`: the 7,998 sampled market ids with period, month and category (no prices, no outcomes).
- `TABLES.md`: all tables.

## Rerun (about 5 hours, almost all of it polite downloading)

    R=research/quant/round5/predmarkets; S=<scratch>; P=/home/user/ClaudeBot/.venv/bin/python
    mkdir $S/list $S/hist $S/snap $S/kseries $S/kalshi
    $P -I $R/list_markets.py --out $S/list --start 2023-01-01 --end 2026-11-25                 # ~1.5 h
    $P -I $R/sample_markets.py --list $S/list --out $S/sample.csv --counts $S/universe.json
    $P -I $R/fetch_history.py --sample $S/sample.csv --out $S/hist                              # ~3 h
    $P -I $R/snapshot_spreads.py --out $S/snap                                                  # ~3 min
    $P -I $R/snapshot_spreads.py --out $S/snap --check 40                                       # ~2 min
    curl -s -o $S/kseries/series_all.json https://api.elections.kalshi.com/trade-api/v2/series
    $P -I $R/fetch_kalshi.py --series $S/kseries --out $S/kalshi                                # ~1.5 h
    A="--sample $S/sample.csv --hist $S/hist/history.jsonl --spreads $S/snap/spreads.json --universe $S/universe.json"
    $P -I $R/score.py --period fit $A --out $R/results_fit.json                  # also writes fit_choice.json
    $P -I $R/score.py --period test $A --choice $R/fit_choice.json --out $R/results_test.json
    $P -I $R/score.py --period fit --drop-half $A --out $R/results_fit_nohalf.json
    $P -I $R/score.py --period test --drop-half $A --choice $R/fit_choice.json --out $R/results_test_nohalf.json
    $P -I $R/score_kalshi.py --candles $S/kalshi/candles.jsonl --choice $R/fit_choice.json --out $R/results_kalshi.json
    $P -I $R/report.py $R > $R/TABLES.md; $P -I $R/report_compact.py $R

A rerun on a later day lists a slightly different set (markets get added, edited and resolved) and takes a new
spread snapshot, so its numbers will move a little.
