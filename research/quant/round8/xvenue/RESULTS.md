# Cross-venue arbitrage, Polymarket vs Kalshi: results

## The answer

1. **Real gaps exist, but they are crumbs.** The same event is sometimes priced differently on the two sites. A gap
   of 1 cent or more after both fees, at a price someone actually traded, showed up in **about 1 hour in 120** in
   the test year (Dec 2025 - Nov 2026; daily weather aside). In sports markets it was about **1 hour in 1,400**. A
   typical gap was 2-3 cents, and most were gone within the hour.
2. **They are tiny.** Each chance was worth a median **$32** of shares at the gap price. In a live check of 111
   matched markets on Nov 30, 16 showed a gap. Only 2 clean ones beat T-bills once the money is locked up, and they
   were worth **$1.13 together**.
3. **The big gaps are traps.** "The same" markets ended differently in **6% of pairs** in the test year. For daily
   temperature it was **36%**, because the two sites read different weather stations. A miss can lose the whole
   stake. The three biggest live gaps were rule differences too (e.g. "above 80" on one site, "at least 80" on the
   other).
4. **Nothing passed the test.** None of the 5 rules beat T-bills reliably: the best P was 0.23 and the bar was
   0.01. $2,000 run through the base rule ended the year at **$1,975**; the rule picked in advance ended at
   **$1,511**. T-bills would have made **$2,075**. On raw midpoint prices it looked like +200% a year, but that was
   fake: empty order books show a price nobody can trade at.
5. **Compared:** T-bills +3.7% (+$75 on $2,000); staking SOL about +5%; holding BTC -34% and SOL -47% this year;
   the memecoin rule about -5% a trade. At best this arbitrage matches T-bills, and it needs two accounts, constant
   watching and the risk of a total loss on each mismatch.

**What it means for the owner.** Two-site arbitrage is real, but bots already take almost all of it. What is left
is small (tens of dollars a chance), short (an hour), or a trap (two markets that look the same but follow
different rules). It is not a way to grow $700-$2,000.

**Next action for you: none.**

---

## How it was done

- **Plan first.** PLAN.md was committed before any price was read; later changes are in its Amendments table with
  the time and whether any of their data had been read.
- **Markets.** Kalshi: the 800 most-traded series (lifetime volume >= ~2.15 million contracts; not hourly or
  15-minute), markets with >= 10,000 contracts, closing Jan 2024 - Nov 2026. Polymarket: every market with >= $10,000
  volume ending in that time (503,000 after the blinding filter). Anything about pump.fun or memecoins was dropped
  by script before any title was shown, and crypto markets other than BTC, ETH, SOL and XRP.
- **Matching (titles, rules and dates only, before any price).** Sports winners by a written rule (league, game
  date, both teams' codes and names): **22,925** matched games out of 32,790 Kalshi games. Everything else by text
  similarity, then an automatic shortlist (mutual best match, close dates, same numbers): **1,134** candidate
  pairs. Price sample: 20 games per league per period (700) and 854 non-sports pairs drawn at random by group, **all
  854 read by hand** (687 accepted: same event, same outcome, same deadline; each oriented and flagged for different
  sources, deadlines or rules). A random 140 sports pairs were also read: 0 wrong. Final sample **1,357 pairs**
  (pairs.csv). Every sports pair carries a `rule` flag: a cancelled game settles at a "fair price" on Kalshi and at
  50-50 (soccer: "No") on Polymarket.
- **Prices.** Kalshi: the real best YES bid and ask at the end of each hour. Polymarket: the hourly midpoint plus a
  modelled half-spread (today's median by price and volume, 0.1-1.5 cents). An hour counts only with both venues
  quoted within 10 minutes of each other, from the market's opening (plus 6 hours) to 1 hour before the scheduled
  end (sports: 1 hour before the start, so no in-game hours), at most 30 days.
- **Costs.** Kalshi taker fee 0.07 x P x (1-P) a contract (x the series multiplier), rounded up; Polymarket taker
  fee by each market's fee schedule from its rollout date (crypto Jan/Mar 2026, sports Feb 18, 2026, the rest
  Mar 30, 2026; none before); the money locked until both legs pay, against the 13-week T-bill rate that day.
- **A gap** = $1 minus (YES ask on one site + NO ask on the other + both fees). **The trade:** enter once per pair at
  the first hour a variant qualifies, hold to payout, count every payout as it really came (a pair that ends
  differently pays $0 or $2).
- **Two fixes made on the fit period, before the test was read** (Amendments): (1) data-quality rules (no opening
  hours, no Polymarket price before its first move, no Kalshi spread wider than 10 cents); (2) **trade
  confirmation**: a modelled Polymarket ask counts only if the public trade record shows someone actually bought
  that token at or below it within 30 minutes. The fit run as first planned made +12.6% a pair on average, almost
  all from Polymarket's 0.50 placeholder on new markets, Kalshi's first-hour quotes and midpoints of empty books
  (e.g. 0.485 for a golfer Kalshi priced at 0.10, with no Polymarket trade for 2 hours). The verdict uses the
  trade-confirmed version; the other two are shown beside it.
- **Variants (k = 5)**, all needing a gap >= 1 cent and a paper return 5 points above T-bills: V1 base; V2 gap >= 3
  cents; V3 <= 30 days to the scheduled end; V4 pairs with no flag; V5 gap also there the hour before. Headline by
  the plan's rule (best fit excess with >= 30 trades): V5.
- **The bar:** on the test period, excess return per locked dollar-year over T-bills > 0 with P < 0.01 (block
  bootstrap over weeks, 10,000 draws).
- **Null 1:** each Polymarket market against other pairs' Kalshi markets of the same category (5 each, on
  midpoints). **Null 2:** T-bills.
- **Live snapshot (real books on both sides, Nov 30 ~20:25 UTC):** 119 matched open pairs, both full order books,
  read again an hour later for the pairs that showed a gap. **Minute check:** 100 random fit episodes at 1-minute
  resolution.

## Results

All tables: TABLES.md. The main numbers:

### How often a gap appears (share of pair-hours)

| Period | Pair-hours | Gap > 0 (paper) | >= 1 cent (paper) | >= 1 cent, trade-confirmed | Sports, confirmed | Weather, confirmed |
|---|---|---|---|---|---|---|
| Fit (resolved before Dec 2025) | 124,562 | 14.9% | 7.4% | 0.89% | 0.10% | 8.6% |
| Test (Dec 2025 - Nov 2026) | 144,754 | 17.3% | 8.0% | 1.26% | 0.07% | 44.2% |

- Without daily weather, a trade-confirmed gap of 1 cent or more was there in 0.84% of test hours (about 1 in 120).
- Gap size: median about 1 cent over all positive hours; 3.2 cents on the test trades taken (2.3 cents with weather
  left out). Only 5 of the 208 test trades were sports games.
- How long: runs of gap hours last a median **1 hour**; 69% (test) were seen at one hour only, 4% lasted 6 hours or
  more. Minute check (fit): the gap was there at the same minute in 93 of 100 episodes and lasted a median **39
  minutes** from the hour.
- Live, real books: 16 of 111 pairs had a net gap after fees (median gap of all pairs -0.86 cents); all 16 were still
  there an hour later. Most are long-dated (Stanley Cup 2026-27, ~7 months away) and earn 0.3-1.9% a year once the
  money is locked: less than T-bills. Of the 5 that beat T-bills on paper, 3 are rule traps ($139 of profit) and 2 are
  clean ($1.13).

### How often "the same" markets ended differently

| Period | Pairs | Ended differently | Weather (different stations) | Culture | Economics | Mentions | Politics | Sports |
|---|---|---|---|---|---|---|---|---|
| Fit | 642 | 11 (1.7%) | 9 of 24 | 0 of 34 | 0 of 21 | 1 of 29 | 0 of 43 | 1 of 491 |
| Test | 715 | 46 (6.4%) | 36 of 100 | 6 of 73 | 1 of 17 | 2 of 38 | 0 of 39 | 1 of 444 |

When a pair ends differently, one side of the trade pays $0 and the other $0 or $1: the trade loses everything or
doubles. In the test year the trades that hit one lost a net $9 a $1 pair (V1, 41 such trades).

### The five rules, test period (trade-confirmed: the verdict)

| Rule | Trades | Mean net a pair | Days locked (median) | Return a locked dollar-year | T-bills | Excess (90% range) | P | $2,000 becomes | $700 becomes |
|---|---|---|---|---|---|---|---|---|---|
| V1 base | 208 | +3.1% | 3.2 | 77% | 3.7% | +74% (-144% to +294%) | 0.27 | $1,975 | $744 |
| V2 gap >= 3 cents | 159 | +2.7% | 1.7 | 38% | 3.7% | +34% (-332% to +393%) | 0.42 | $1,496 | $471 |
| V3 <= 30 days | 200 | +3.7% | 2.7 | 109% | 3.7% | +105% (-129% to +373%) | 0.23 | $1,915 | $767 |
| V4 clean rules | 41 | +3.7% | 21.1 | -6% | 3.7% | -10% (-198% to +158%) | 0.50 | $1,957 | $659 |
| V5 lasted an hour (headline) | 129 | -1.1% | 1.6 | -58% | 3.7% | -61% (-367% to +241%) | 0.62 | $1,511 | $600 |

The "return a locked dollar-year" is large because the money is locked for days, not because much money was made:
each chance holds tens of dollars, and one mismatch wipes out dozens of wins. The account columns say what it means
in dollars. **No rule passed (bar: P < 0.01).** The fit period (mostly 2025) looked better (V1 excess +76%, P 0.04;
V4 and V5 P < 0.001; $2,000 became $2,531), largely from thin early-2025 markets such as Senate confirmation votes;
it did not hold up in the test year.

Shown beside the verdict (test period, V1): midpoints with the quality rules only, excess +177%, P 0.008; as first
registered, +201%, P 0.011. These "pass" only because they trade at prices nobody could trade at. Doubling
Polymarket's modelled half-spread: V1 excess -17% (P 0.53); adding 1 cent: +33% (P 0.40). Null 1 (random
re-pairing): gaps "appear" in 74% of hours and the rules lose about 4% a pair; the matched pairs are far closer than
random, as they should be.

A cut not planned in advance (descriptive only): leaving weather out, V1 in the test year made +4.4% a pair on 112
trades (P 0.24) and $2,000 became $2,114 (+$114 against +$75 for T-bills), with a median of $32 at stake each time.

## Compared with the alternatives (test year, Dec 1, 2025 - Nov 30, 2026, $2,000)

| Option | $2,000 becomes | Effort |
|---|---|---|
| Cross-venue arbitrage, base rule V1 | $1,975 | two accounts, a bot watching hundreds of markets, reading every rule |
| Same, without weather (not planned in advance) | $2,114 | same |
| 3-month T-bills (3.73% average) | $2,075 | none |
| Holding BTC | $1,328 (-33.6%) | none |
| Holding SOL | $1,070 (-46.5%) | none |
| Staking SOL (~5% a year on top) | ~$1,123 | little |
| The memecoin rule | about -5% a trade | the bot |

## What it would take in practice ($700 - $2,000)

- Accounts on both sites. Kalshi is a regulated exchange that verifies identity and is open only in some places;
  Polymarket's international site blocks or limits some countries and needs a crypto wallet with USDC. Check what
  is allowed where you live before anything else.
- Money split between the two (a bank transfer for one, crypto for the other), moved back and forth as trades
  settle.
- Software watching every matched market on both sites around the clock: a gap lasts about an hour, and bots that
  already do this are faster.
- Reading the full rules of every pair before trading. The biggest gaps are almost always a rule difference, and a
  rule difference can cost the whole stake.
- Fees on both sides (Kalshi up to 1.75 cents a contract near 50 cents; Polymarket taker fees since 2026), and money
  locked until both markets pay.
- Kalshi pays interest on balances (about 3.5-4% a year for eligible users), which offsets the T-bill cost on that
  leg only. It does not change the verdict.

## Honesty

- **Order of work:** plan committed (Nov 30 17:20 UTC) -> listings (no prices kept, outcomes sealed) -> matching and
  hand check -> pairs frozen and committed (20:24) -> live pairs frozen, then their books read -> hourly prices
  downloaded -> fit period read -> two fixes and the headline choice committed (Dec 1 ~00:00) -> test-period trades
  downloaded and the test scored once -> sensitivities and the weather cut.
- **Variants:** 5 rules (k = 5), each scored three ways (trade-confirmed = the verdict; quality-only; as registered),
  plus two spread sensitivities and one post-hoc cut (weather left out). Only the trade-confirmed version was judged.
- **What was seen when:** the fixes were designed after reading the fit period and before reading any test-period
  price or outcome. A debug run on ~50 fit pairs came before the spread sensitivities were added. Nothing from the
  test period changed any rule.
- **The headline rule (V5) was chosen on the fit period and did worst in the test.** The best test rule (V3) also
  failed the bar.
- **Blinding:** memecoin and pump.fun markets were removed by script before any title was read; nothing about the
  bot was opened. No exposure to log.

## Limits

- Polymarket's historical asks are modelled (midpoint + typical half-spread) and confirmed by trades within 30
  minutes; that trade may have been a little before or after the Kalshi quote, and someone else took those shares.
  Kalshi's quotes are real, but its depth in the past is unknown.
- Hourly data: shorter gaps are invisible; the minute check covers 100 episodes only.
- Sample: 20 games per league per period and 657 non-sports pairs, from the 800 most-traded Kalshi series; the
  automatic shortlist misses pairs worded very differently.
- Fee history: Polymarket's rates are each market's listed schedule from its category's rollout date; Kalshi's
  multipliers before Oct 2025 are assumed standard.
- The live snapshot is one evening; the test year is one year.
- The account runs move money between the two sites for free and cap each trade at the shares actually traded at
  that price.

## Sources

| Data | Where (public, no key) | Used for |
|---|---|---|
| Kalshi series, markets, candles, books, fee-change log | https://api.elections.kalshi.com/trade-api/v2 (`/series?include_volume=true`, `/historical/markets`, `/markets`, `.../candlesticks`, `/markets/{t}/orderbook`, `/series/fee_changes`) | frame, metadata, hourly and 1-minute bid/ask, live books, fee multipliers |
| Polymarket markets | https://gamma-api.polymarket.com/markets | titles, rules, dates, volume, tags, fee schedules, final prices, live best bid/ask |
| Polymarket price history and books | https://clob.polymarket.com/prices-history , https://clob.polymarket.com/book | hourly and 1-minute midpoints, live books |
| Polymarket trades | https://data-api.polymarket.com/v2/trades (docs: https://docs.polymarket.com/api-reference/data-api/overview) | trade confirmation and size |
| Polymarket fees | https://docs.polymarket.com/trading/fees ; https://docs.polymarket.com/market-data/market-details.md ; https://pineanalytics.substack.com/p/polymarket-fee-rollout | formula, per-market rates, rollout dates |
| Kalshi fees | https://kalshi.com/docs/kalshi-fee-schedule.pdf ; https://help.kalshi.com/trading/fees ; https://docs.allium.so/historical-data/predictions/kalshi/series-fee-changes | 0.07 x C x P x (1-P), rounded up; multipliers |
| Kalshi interest | https://help.kalshi.com/faq/interest-apy-on-kalshi ; https://news.kalshi.com/p/interest-cash-open-positions | interest on balances (sensitivity note) |
| T-bills | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates | 13-week rate by day (FRED refused this network) |
| BTC, SOL | https://data.binance.vision | daily closes Nov 30, 2025 and Nov 29, 2026 |

## Files and rerun commands

Folder `research/quant/round8/xvenue/`: PLAN.md (plan and Amendments), RESULTS.md, TABLES.md, pairs.csv (the 1,357
frozen pairs), pairs_live.csv (119 live pairs), decisions_text.csv, hand_decisions.json, hand_decisions_live.json,
sports_check.csv, fit_choice.json, results_fit*.json, results_test*.json, live_snapshot.json,
minute_check.json; scripts common.py, list_kalshi.py, list_poly.py, match.py, review.py, hand.py, freeze.py,
fetch_prices.py, fetch_trades.py, snapshot.py, live_report.py, score.py, minute_check.py, report.py.

    R=research/quant/round8/xvenue; S=<empty scratch folder>; P=.venv/bin/python
    curl -s -o $S/explore/series_vol.json "https://api.elections.kalshi.com/trade-api/v2/series?include_volume=true"
    curl -s -o $S/explore/fee_changes.json "https://api.elections.kalshi.com/trade-api/v2/series/fee_changes?show_historical=true"
    $P -I $R/list_kalshi.py --series $S/explore --out $S/kalshi_list --max-seconds 6300   # repeat until done (~3 h)
    $P -I $R/list_poly.py --out $S/poly_list --start 2024-01-01 --end 2026-11-25          # ~2 h
    $P -I $R/match.py sports --kalshi $S/kalshi_list --poly $S/poly_list --out $S/match
    $P -I $R/match.py text --kalshi $S/kalshi_list --poly $S/poly_list --out $S/match
    $P -I $R/match.py shortlist --kalshi x --poly x --out $S/match
    $P -I $R/freeze.py sample --match $S/match            # merges hand_decisions.json
    $P -I $R/freeze.py pairs --kalshi $S/kalshi_list --poly $S/poly_list --match $S/match
    $P -I $R/freeze.py jobs --out $S/jobs.jsonl
    $P -I $R/fetch_prices.py --jobs $S/jobs.jsonl --venue kalshi --out $S/prices --max-seconds 6600   # ~3 h
    $P -I $R/fetch_prices.py --jobs $S/jobs.jsonl --venue poly --out $S/prices
    # live: list_kalshi.py --open-bulk, list_poly.py --open, match.py --kind open, freeze.py live,
    #       snapshot.py books, snapshot.py spreads, live_report.py (writes $S/snap/capacity.json)
    # T-bills: Treasury daily bill-rate CSVs 2024-2026 into $S/treasury/bills_<year>.csv
    $P -I $R/score.py --period fit --data $S --out /dev/null --need-trades $S/need_fit.json
    $P -I $R/fetch_trades.py --need $S/need_fit.json --poly $S/poly_list --out $S/trades
    $P -I $R/score.py --period fit --data $S --out $S/results_fit.json      # also --no-confirm, --as-registered
    $P -I $R/score.py --period test --data $S --out /dev/null --need-trades $S/need_test.json
    $P -I $R/fetch_trades.py --need $S/need_test.json --poly $S/poly_list --out $S/trades
    $P -I $R/score.py --period test --data $S --out $S/results_test.json    # also --hs-mult 2, --hs-add 0.01
    $P -I $R/minute_check.py jobs --results $S/results_fit.json --out $S/minute_jobs.jsonl
    $P -I $R/fetch_prices.py --jobs $S/minute_jobs.jsonl --venue kalshi --out $S/minute --minute   # and --venue poly
    $P -I $R/minute_check.py read --data $S --results $S/results_fit.json --out $R/minute_check.json
    $P -I $R/report.py --fit $R/results_fit.json --test $R/results_test.json --live $R/live_snapshot.json \
        --sens $R/results_test_quality.json $R/results_test_registered.json $R/results_test_hs2.json \
        $R/results_test_hs1c.json --minute $R/minute_check.json --out $R/TABLES.md

Raw downloads were kept in a scratch folder and deleted at the end; rerunning today will give slightly different
numbers (markets keep settling, books change).
