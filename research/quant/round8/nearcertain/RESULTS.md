# Near-certain contracts (buying 95-99 cent favourites just before the end): results

## The answer

1. **"Near-certain" is not quite certain.** On Polymarket in the test year (Dec 2025 - Nov 2026), a contract that
   first traded at 95-97 cents won **94.1%** of the time, not 95.6% as its price said. At 97-99 cents it won
   **96.6%**, not 97.9%. Every price band from 90 to 99.9 cents won less often than its price said (by 0.8 to 2.2
   points).
2. **So each bet loses money.** After fees, the four rules lost **1.2% to 1.6% a bet** (1,400-2,800 bets each in our
   sample). A win at 98 cents makes 2 cents; one upset loses 98 cents and wipes out about **45 wins**. The upsets
   were mostly numbers that landed in a narrow range (a day's temperature, a tweet count, a crypto price), then
   games that turned around.
3. **It is far worse than T-bills.** T-bills paid **3.75%** a year. Money kept in these bets would have been lost
   within months (-183% to -322% a year on the money locked). No rule passed: P was 0.98-1.00, the bar was 0.01.
   The two years before (2024-25) said the same: -1.2% to -2.0% a bet.
4. **In dollars:** $2,000 betting 10% of the account on each chance through the test year ended at **$183** with
   the rule picked in advance (all five rules: $183 to $901). In T-bills it would be **$2,075**. Buying 15 minutes
   later, or paying half a cent more, was worse still.
5. **Compared:** SPY made +8.4% ($2,168), BTC -34% ($1,328), SOL -47% ($1,070), staking SOL ~5% a year, the
   memecoin rule about -5% a trade. This loses less a bet than the memecoin rule, but bets come every few hours, so
   it loses money faster than holding anything.

**What it means for the owner.** Buying "sure things" at 95-99 cents is not like owning a bond. It is like selling
insurance a little too cheaply: you collect a few cents again and again, then pay out a dollar. On Polymarket the
price you can actually buy at is slightly too high, and the rare upsets cost more than all the small wins. Only
sports favourites at 95-97 cents came out about even (no profit). This is not a way to grow $700-$2,000.

**Next action for you: none.**

---

## How it was done

- **Plan first.** PLAN.md was committed at 02:27 UTC (Dec 1) before any price was read. Later changes are in its
  Amendments table with the time and whether any of their data had been read.
- **Markets.** Polymarket's public list of closed two-outcome markets with lifetime volume of $10,000 or more,
  scheduled to end Jan 1, 2024 - Nov 25, 2026: **500,599** after the filters (pump.fun, memecoins, small-cap crypto
  and AI-model markets were dropped by script before any title was shown: 4,670). Left out: the 5-minute to
  4-hour crypto "up or down" series (their sure moments last seconds and are a race between bots; 186,000 of them),
  and markets that closed more than a week before their scheduled end (no trade can fall in any window).
- **Fit and test.** Fit = resolved Jan 2024 - Nov 2025 (23 months, about 2/3 of the history); test = resolved Dec
  2025 - Nov 2026. Samples: 50 markets a month in each of sports, politics and other in fit (**3,227**), 100 in test
  (**3,600**), random, at most 2 a Gamma event.
- **Prices: trades only.** For every sampled market, every taker buy of $10 or more from 7 days before the scheduled
  end until it closed (Polymarket's public trade feed: 7,287 requests). An entry price is the price a real buyer
  paid at that second. No midpoint or price-history point is used for any price (round 8's cross-venue study
  "passed" on midpoints of empty books).
- **The rule.** "Within N days of the scheduled end, buy the outcome at the first trade in the price band; hold to
  the end." Bands 95-97 and 97-99 cents; N = 1 or 7 days. One entry a market. The scheduled end is the one known in
  advance (for a game, its start time, so in-play prices count).
- **One fix made on the fit period (before any test data):** a trade counts as the market's price only if the
  market's previous trade (in an earlier second) already put that outcome at 90 cents or more. Reading 2024 showed
  lone fills at 99 cents into empty books at kick-off ("Will Romania win?" bought at 99 cents one minute into a game
  it was priced at 13 cents for). The plan as first written is shown beside the verdict and is worse.
- **Costs.** The trade price already includes the spread (it was the best ask then). Polymarket's taker fee by each
  market's schedule from its category's rollout (sports Feb 18, 2026, crypto Mar 6, the rest Mar 30; none before):
  under 0.1 cent a share at these prices. Money is locked from the buy to the market's close (median 0.4-0.7 days;
  mean 1.7-2.6 days).
- **Variants (k = 5):** V1 95-97c / 1 day, V2 97-99c / 1 day, V3 95-97c / 7 days, V4 97-99c / 7 days, V5 = the fit
  period's best rule in its best category. The fit period picked **V3** (least bad) and **politics** for V5.
- **The bar:** on the test period, return per locked dollar-year above T-bills with P < 0.05/5 = 0.01 by resampling
  whole weeks, and the same at portfolio level (weekly profit over weekly money locked, 4-week blocks), every upset
  counted in full. Uncentred check: the share of "fair price" worlds (each bet wins with the probability its price
  says) at least as good as what happened.

## Results

All tables (both periods, every variant, every upset, all calibration tables, Kalshi): **TABLES.md**.

### Are 95-cent contracts really 95% likely? (first trade in each band within 7 days of the end)

| Price band | Test: markets | Mean price | Won (95% CI) | Won minus price, points | Sports | Politics | Other | Fit: won minus price |
|---|---|---|---|---|---|---|---|---|
| 90-95c | 1,961 | 92.3c | 90.1% (88.7-91.3) | **-2.2** | -1.0 | -3.2 | -2.3 | -1.4 |
| 95-96c | 1,585 | 95.2c | 93.8% (92.5-94.8) | **-1.4** | +0.1 | -1.9 | -2.1 | -1.2 |
| 96-97c | 1,686 | 96.3c | 95.0% (93.8-95.9) | **-1.3** | +0.8 | -2.5 | -1.6 | -0.8 |
| 97-98c | 1,903 | 97.3c | 95.9% (94.9-96.7) | **-1.4** | -0.7 | -1.4 | -1.7 | -0.9 |
| 98-99c | 2,297 | 98.3c | 97.1% (96.4-97.7) | **-1.2** | -0.4 | -1.2 | -1.7 | -1.2 |
| 99-99.9c | 3,048 | 99.3c | 98.5% (98.0-98.9) | **-0.8** | +0.0 | -0.8 | -1.3 | -0.6 |

The first time a contract trades in a band, it is slightly overpriced, in every band and in both periods. Sports
prices are about right; politics and "other" (weather, counts, crypto prices, culture) are too high by 1-3 points.
The 1-day table says the same (TABLES.md). A "snapshot" (the price at a fixed moment, added after the fit period was
read; small samples) is closer to fair: 7 days out, 102 of 103 contracts at 95-99 cents won; 1 day out, 260 of 275
(94.5%) did.

### The five rules on the test year (the verdict)

| Rule | Bets | Won | Upsets | Mean price | Net a bet | A year on locked money | T-bills | Excess (90%) | P trade | P portfolio | Fair-price worlds as good |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | 1,444 | 94.1% | 85 | 95.6c | **-1.63%** | -322% | 3.8% | -325% (-566% to -119%) | 0.997 | 0.982 | 0.996 |
| V2 97-99c, 1 day | 2,106 | 96.6% | 71 | 97.9c | **-1.28%** | -280% | 3.8% | -284% (-424% to -152%) | 1.000 | 0.995 | 1.000 |
| V3 95-97c, 7 days (headline) | 1,993 | 94.1% | 118 | 95.6c | **-1.64%** | -229% | 3.8% | -233% (-378% to -107%) | 0.999 | 0.993 | 1.000 |
| V4 97-99c, 7 days | 2,773 | 96.6% | 93 | 97.9c | **-1.23%** | -183% | 3.8% | -187% (-274% to -101%) | 1.000 | 0.999 | 1.000 |
| V5 = V3, politics only | 630 | 93.5% | 41 | 95.7c | **-2.27%** | -142% | 3.8% | -145% (-255% to -49%) | 0.994 | 0.993 | 0.993 |

**No rule passed (bar: P < 0.01 on both tests).** Every P is above 0.98: these rules are reliably worse than
T-bills. The yearly figures are large because the money is locked for hours, not because much money moved: a
dollar kept in these bets around the clock would be gone within months. The fit period (2024-25) looked the same:
V1-V4 lost 1.2% to 2.0% a bet (P 0.98-1.00). As first registered (no check against lone fills), the test was
worse: -1.5% to -2.4% a bet.

By category (test, net a bet): sports +0.2% (V1), -0.7% (V2), +0.0% (V3), -0.6% (V4); politics -3.7%, -2.1%,
-2.3%, -1.7%; other -1.8%, -1.2%, -2.4%, -1.4%. Sports favourites at 95-97 cents broke even; nothing made money.

### The upsets

The rule picked in advance (V3) had **118 upsets in 1,993 bets** in the test year; V4 had 93 in 2,773. Sorted by
kind (a keyword script, spot-read by hand):

| Kind | V3 | V4 | Examples |
|---|---|---|---|
| A number landed in (or out of) a narrow range | 69 | 56 | a city's high temperature in a 1-degree band, Elon Musk's or Trump's weekly post count, "Bitcoin above $X on date", seat counts, turnout |
| A game turned around | 25 | 23 | esports maps, tennis, football in the last minutes, over/under totals |
| Something happened (or didn't) by a deadline | 16 | 9 | "Will Trump talk to MBS in February?", "Ceasefire extended by April 22?" |
| An election or vote | 3 | 2 | Seoul mayoral race, a Michigan primary county |
| Other | 5 | 3 | "Will one person dissent the April Fed decision?" |

4 upsets in each were disputed resolutions; one (V4) paid 50-50. A quarter to a third came after the scheduled
end (the market was still open, waiting for the result). In the fit years the upsets included the 2024 Indian
election (BJP majority at 98 cents), Germany's 92nd-minute draw at Euro 2024 (96 cents), and the Olympic 100 m
photo finish (99 cents).

### Capacity and money

- **What was there to buy:** the dollars other buyers took at or below the entry price within 30 minutes: median
  **$127-145** a chance in the test year (mean ~$1,400, from a few big markets). A $2,000 account could place about
  $130 on a typical chance.
- **$2,000 and $700 through the test year** (10% of the account a bet, at most what the market had at that price;
  every chance in our sample; money back when each market closed):

| Rule | $2,000 becomes | $700 becomes | Worst week ($2,000) | T-bills ($2,000) |
|---|---|---|---|---|
| V1 | $277 | $86 | -$521 | $2,075 |
| V2 | $214 | $105 | -$440 | $2,075 |
| V3 (headline) | **$183** | $44 | -$274 | $2,075 |
| V4 | $251 | $98 | -$361 | $2,075 |
| V5 | $901 | $325 | -$333 | $2,075 |

  The sample holds only a slice of all markets; a real trader would see many more chances, and lose at the same
  rate on each.

### Checks beside the verdict

- **Pay half a cent more** (a second buyer): -1.7% to -2.2% a bet. **A slow trader** (buy at the first trade in the
  band 15 or more minutes later): 40-50% of the chances are gone, and the rest lose -1.4% to -2.1% a bet.
  **Locked a day longer** (time to claim): still far below T-bills. **No fees:** -1.2% to -1.6% a bet: fees are not
  the problem.
- **The other side** (the underdog, bought at the nearest trade within 30 minutes): lost 32-53% a bet (V1-V4).
  Long shots are overpriced too; the losses sit with whoever crosses the spread.
- **Weighted to the whole market** (each stratum by its size, so sports dominates): also negative.
- **Kalshi cross-check (descriptive, 522 markets from 150 random series, real trades and Kalshi's fee):** test
  year V1 +0.3%, V2 -0.6%, V3 -0.3%, V4 -1.0% a bet on 145-245 bets each, none close to beating T-bills (P 0.41-0.83).
  Kalshi's 95-98 cent contracts won about as often as priced; at 98-99.9 cents they won 1.5-2 points less. Too few
  bets to say more.

## Compared with the alternatives (test year, $2,000)

| Option | $2,000 becomes | Effort |
|---|---|---|
| Near-certain rule picked in advance (V3) | $183 | an account, watching hundreds of markets, a bet every few hours |
| Best of the five (V5) | $901 | same |
| 4-week T-bills (3.75% average) | $2,075 | none |
| SPY (with dividends, Nov 28, 2025 - Nov 30, 2026) | $2,168 (+8.4%) | none |
| Holding BTC | $1,328 (-33.6%) | none |
| Holding SOL | $1,070 (-46.5%) | none |
| Staking SOL (~5% a year on top) | ~$1,123 | little |
| The memecoin rule | about -5% a trade | the bot |

## What it would take in practice ($700 - $2,000)

- **It is betting.** Prediction markets are regulated as exchanges in some places, treated as gambling or banned in
  others, and each venue blocks or limits some countries and regions. Check the venue's rules and local law first.
  Polymarket's main site runs on a crypto wallet with dollar stablecoins; Kalshi verifies identity and takes bank
  money. Getting around a block breaks the venue's terms and can get funds frozen. Winnings are usually taxable.
- **Constant watching.** The chances come and go within minutes (40-50% are gone 15 minutes later), across
  hundreds of markets. Only software could follow the rule, and the result would still be a steady loss.
- **Reading every rule.** Many upsets were about exactly how a market settles (which weather station, which posts
  count, a disputed result).
- None of this was done here, and nothing is proposed: the rule lost money in both periods.

## Honesty

- **Order of work (Dec 1, UTC):** plan committed 02:27 -> listing (no prices kept; outcomes sealed) -> fit trades
  2024 downloaded and read in debug runs -> the lone-fill check and the snapshot table added and committed (03:10)
  -> fit trades 2025 -> fit scored and the choice committed (03:58: V3, politics) -> test sample drawn and
  downloaded -> test scored once (05:33).
- **Variants:** 5 tested (k = 5), plus two descriptive (the full 95-99 band at 1 and 7 days), each also run "as
  registered" (without the check). Sensitivities: half a cent more, a slow trader, a day longer, no fees, the other
  side, frame weights. All are in TABLES.md; only the five were judged.
- **What changed after data was read:** the lone-fill check (after the 2024 fit markets; it makes the rules look
  better, not worse, and they still fail), the snapshot table (descriptive), a guard in the portfolio bootstrap for
  resamples with no money locked (changes no fit number). Nothing from the test period changed anything.
- **Blinding:** memecoin and pump.fun markets (and AI-model markets) were removed by script before any title was
  read; nothing about the owner's bot was opened. No exposure to log.

## Limits

- **The entry is someone else's fill.** A trade at 97 cents proves that buyer got 97 cents; a second buyer may pay
  more (the half-cent check says it only gets worse). Only buys of $10 or more were read.
- **"First trade in the band" picks markets that move.** A contract that sits quietly at 99.5 cents never trades in
  the band and is never bought; one falling from 99.5 cents to 0 passes through it. That is the rule as asked. A
  different rule, buying only contracts that have sat at 95-99 cents for days, was not tested; the small snapshot
  table (102 of 103 won at 7 days out, 260 of 275 at 1 day) does not settle it.
- **Sample:** 6,827 of about 300,000 eligible markets, equal by month and category (politics counts more than its
  share; the whole-market weighting is also negative). Gamma lists few $10,000+ markets scheduled to end Mar 5-25,
  2026 (about 100 a day instead of 1,500), so March 2026 comes mostly from its other days.
- **Dates:** the scheduled end is Gamma's `endDate`, which is sometimes edited; payout time is the market's close
  (claiming can add a little).
- **Fees:** each market's current schedule from its category's start date.
- **Upset kinds** were sorted by keywords, not read one by one.
- **Kalshi:** 522 markets (only 108 in the fit period); its scheduled end can move when a market closes early.

## Sources

| Data | Where (public, no key) | Used for |
|---|---|---|
| Polymarket markets | https://gamma-api.polymarket.com/markets (closed, one scheduled-end day at a time, volume >= $10,000) | the frame: titles, tags, dates, volume, token ids, fee schedules, final outcomes |
| Polymarket trades | https://data-api.polymarket.com/v2/trades (`condition`, `side=BUY`, `filter_type=CASH`, `filter_amount=10`); docs https://docs.polymarket.com/api-reference/feeds/list-trades.md | every taker buy of $10 or more near the end: entry prices, the other side, capacity |
| Polymarket resolutions | https://data-api.polymarket.com/v2/resolutions ; docs https://docs.polymarket.com/api-reference/markets/get-resolution-state.md | disputes, on-chain payouts (3,212 + 3,078 checked against Gamma: all agree) |
| Polymarket fees, limits | https://docs.polymarket.com/trading/fees , each market's `feeSchedule`; https://docs.polymarket.com/api-reference/rate-limits.md | taker fee; pacing (about one request a second) |
| Kalshi series, markets, trades | https://api.elections.kalshi.com/trade-api/v2 (`/series`, `/historical/markets`, `/markets`, `/historical/trades`, `/markets/trades`, `/historical/cutoff`); docs https://docs.kalshi.com | the cross-check |
| T-bills | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates (yearly CSVs) | 4-week bill, coupon-equivalent yield, by day |
| SPY | https://query1.finance.yahoo.com/v8/finance/chart/SPY (3 requests) | total return over the test year |
| BTC, SOL | round 8 cross-venue study (research/quant/round8/xvenue/RESULTS.md, from https://data.binance.vision) | the test year's returns |
| Earlier work | research/quant/round5/predmarkets/RESULTS.md (midpoints, favourites >= 95 cents a week out: +0.7% fit, -0.4% test) | context |

## Files and rerun commands

Folder `research/quant/round8/nearcertain/`: PLAN.md (plan and Amendments), RESULTS.md, TABLES.md,
fit_choice.json, results_fit.json, results_test.json (the verdict), results_fit_registered.json,
results_test_registered.json (as first written), results_kalshi.json; scripts common.py (filters, categories, fees,
client), list_poly.py, sample.py, fetch_trades.py, fetch_resolutions.py, kalshi.py, score.py, score_kalshi.py,
report.py, selftest.py (fake fair markets: nothing passes).

    R=research/quant/round8/nearcertain; S=<empty scratch folder>; P=.venv/bin/python
    $P -I $R/list_poly.py --out $S/poly_list --start 2024-01-01 --end 2026-11-25           # ~2 h
    # Treasury bill-rate CSVs 2024-2026 into $S/treasury/bills_<year>.csv
    $P -I $R/sample.py --list $S/poly_list --out $S/sample_fit.jsonl --period fit
    $P -I $R/fetch_trades.py --sample $S/sample_fit.jsonl --out $S/trades_fit --max-requests 5000   # ~1.3 h
    $P -I $R/fetch_resolutions.py --sample $S/sample_fit.jsonl --out $S/res
    $P -I $R/score.py --period fit --data $S --out $R/results_fit.json --choice-out $R/fit_choice.json
    $P -I $R/sample.py --list $S/poly_list --out $S/sample_test.jsonl --period test
    $P -I $R/fetch_trades.py --sample $S/sample_test.jsonl --out $S/trades_test --max-requests 6000  # ~1.5 h
    $P -I $R/fetch_resolutions.py --sample $S/sample_test.jsonl --out $S/res
    $P -I $R/score.py --period test --data $S --out $R/results_test.json --choice $R/fit_choice.json
    #   add --as-registered for the *_registered.json files
    curl -s -o $S/kalshi_meta/series_vol.json "https://api.elections.kalshi.com/trade-api/v2/series?include_volume=true"
    curl -s -o $S/kalshi_meta/cutoff.json "https://api.elections.kalshi.com/trade-api/v2/historical/cutoff"
    $P -I $R/kalshi.py series --meta $S/kalshi_meta --out $S/kalshi
    $P -I $R/kalshi.py markets --out $S/kalshi                                                    # ~40 min
    $P -I $R/kalshi.py trades --meta $S/kalshi_meta --out $S/kalshi                               # ~1 h
    $P -I $R/score_kalshi.py --data $S --out $R/results_kalshi.json --choice $R/fit_choice.json
    $P -I $R/report.py --fit $R/results_fit.json --test $R/results_test.json --kalshi $R/results_kalshi.json \
        --out $R/TABLES.md

Raw downloads were kept in a scratch folder and deleted at the end. A rerun lists a slightly different set (markets
get edited and added), so its numbers will move a little.
