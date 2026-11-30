# Exchange trading bots vs just holding (BTC, ETH, SOL), and lump sum vs spreading it out

Round 6, Nov 30, 2026. Plan: PLAN.md (committed before any price was downloaded). Full tables: TABLES.md.

## The answer

1. **No. None of the bots beat both holding and a plain 50/50 coin/cash mix.** Six bots (grid two ways, infinity
   grid, the "safety order" DCA bot, weekly recurring buy, buy the dip), each on BTC, ETH and SOL: 0 of 18 passed on
   the two years they weren't tuned on (Dec 2024 - Nov 2026). The bar was P < 0.0028; the best P was 0.08.
2. **A bot mostly just owns less coin.** In the mostly rising years (2020 - 2024) every bot made less than holding:
   a $1,000 BTC grid made **+$43** a quarter on average, against **+$218** for holding. In the falling years since
   Dec 2024 the bots lost a bit less than holding (BTC grid -$26 vs holding -$40 a quarter on average), but no less
   than simply keeping half the money in cash.
3. **The DCA "safety order" bot is a bag holder.** In every test run it ended up with all 6 safety orders filled. On
   $1,000 its worst open loss was **$400 (BTC) to $650 (SOL)**, it sat fully loaded 57-76% of the time, and 50-70%
   of runs ended the quarter stuck in a bag down more than $100.
4. **All at once vs spreading over a year:** all at once ended with more money **55-60% of the time** (BTC, ETH, SOL
   since 2018/2020), less often than the ~2 in 3 found for stocks. It depends on the market: in the 2020-24 rise all
   at once won 65-75% of the time; since Dec 2024, spreading out won (all at once won only 11-40%). Spreading
   reliably softens a bad start: in the worst 1 in 10 starts, $1,000 in BTC became $544 all at once vs $686 spread.
5. **Fees aren't the problem; the shape is.** Grids paid only ~$4-8 in fees per $1,000 a quarter, and even with zero
   fees they did no better than the 50/50 mix (-4.9 to +0.5 points). A grid sells everything as the price rises
   and buys everything as it falls, so it misses rallies and rides drops down.

What it means for the owner: exchange bots don't make money out of thin air. A grid or DCA bot is, roughly, a
complicated way to hold part coin and part cash; it wins when coins fall and loses when they rise, just like keeping
half in cash would, but with hundreds of trades, bags and resets. They're far better than the memecoin rule (about
-5% a trade; these lost at most ~10% a quarter on average in the bad years), but not better than holding, and none
of them is as simple as staking SOL (~5% a year, paid in SOL). On the classic question: putting money in all at
once wins a bit more often than not, but spreading it over 3-12 months is a reasonable choice if a bad start would
hurt: in the median case it cost about $0-20 (3 months) to $90-120 (a year) on $1,000, and it cut the worst outcomes.

Next action for you: none.

## How it was done

- **Data:** Binance spot 1-minute bars (BTCUSDT and ETHUSDT from Dec 2019, SOLUSDT from Aug 11, 2020) to Nov 29,
  2026, plus BTC/ETH daily bars from Aug 2017, from data.binance.vision (keyless; every file's sha256 checked). No
  duplicate minutes; 0.04-0.06% of minutes missing (exchange maintenance, the longest 6 hours); no bad bars.
- **Bots, as the exchanges document them** (PLAN.md section 1): Binance spot grid (arithmetic and geometric, the
  range from Binance's own published "AI parameters" formula on 7, 30 or 180 days of history, grid steps of 0.5%, 1%
  or 2%); Pionex's infinity grid (keeps the coin's value constant, 0.5-2% a line, lowest price -10% or -50%); a
  3Commas / Binance Spot DCA bot (base order, 6 safety orders every 1-3%, size x1.5 or x2 each, take profit 1.5% or
  3% from the average price, a new round 60 s later, no stop loss); weekly recurring buy; buy the dip (after a -5% or
  -10% day, hold 7 or 30 days).
- **Fills:** market orders at the minute's open; a resting limit order fills only if the price trades through it by
  one tick (not a touch); inside a minute the path is open-low-high-close (up bars) or open-high-low-close. Fees:
  Binance's regular rate, 0.1% maker and taker (Binance's own grid page uses 0.1%); also shown at 0.075%, 0.05%
  (Pionex) and 0. The simulators were checked against made-up prices (selftest.py) and against a slow, independent
  Python version on real runs (verify.py: identical to 1e-14).
- **Starts and horizon:** a $1,000 bot started every Monday, run 13 weeks (also 4 and 52 weeks). Settings were chosen
  on starts Jan 2020 - Nov 2024 (SOL from Feb 2021; nothing valued after Dec 2, 2024), frozen and committed, then
  scored once on 104 starts a coin, Dec 2, 2024 - Nov 23, 2026 (runs past the data end valued at the last price).
- **Benchmarks:** holding the coin, holding cash, and a 50/50 coin/USDT mix rebalanced every day (with fees).
- **The bar:** beat holding AND the 50/50 on the mean across starts, each with a one-sided block-bootstrap P <
  0.05/18 (blocks of 13 weekly starts).

## Results

### The test: starts Dec 2024 - Nov 2026, 13 weeks, $1,000, 0.1% fees

Typical = median start, bad = 10th percentile, good = 90th. Gaps are percentage points of the $1,000.

| Bot (frozen setting) | Coin | Mean | Typical | Bad | Good | Lost money | vs hold (P) | vs 50/50 (P) |
|---|---|---|---|---|---|---|---|---|
| Grid, arithmetic (AI 180-day range, 2% step) | BTC | -2.9% | $976 | $821 | $1,113 | 57% | +1.1 (0.24) | -0.9 (0.93) |
| | ETH | -6.9% | $943 | $704 | $1,117 | 59% | -6.7 (0.71) | -6.0 (0.98) |
| | SOL | -4.6% | $976 | $720 | $1,138 | 55% | +3.1 (0.16) | -0.9 (0.84) |
| Grid, geometric (same) | BTC | -2.6% | $986 | $839 | $1,093 | 56% | +1.4 (0.22) | -0.6 (0.74) |
| | ETH | -6.2% | $962 | $746 | $1,095 | 57% | -6.0 (0.66) | -5.3 (0.93) |
| | SOL | -3.8% | $994 | $780 | $1,112 | 54% | +3.9 (0.15) | -0.1 (0.45) |
| Infinity grid (2% a line, floor -10%) | BTC | -4.1% | $925 | $750 | $1,231 | 62% | -0.0 (0.42) | -2.0 (0.88) |
| | ETH | -3.3% | $843 | $614 | $1,529 | 61% | -3.1 (0.83) | -2.4 (0.84) |
| | SOL | -7.0% | $879 | $594 | $1,334 | 60% | +0.7 (0.15) | -3.3 (0.90) |
| DCA bot (1% apart, x2, take profit 3%) | BTC | -3.8% | $1,009 | $775 | $1,130 | 49% | +0.2 (0.18) | -1.8 (0.62) |
| | ETH | -6.5% | $894 | $637 | $1,289 | 62% | -6.3 (0.79) | -5.6 (1.00) |
| | SOL | -7.7% | $901 | $608 | $1,294 | 61% | -0.1 (0.45) | -4.0 (0.98) |
| Recurring buy (13 weekly buys) | BTC | -2.1% | $962 | $826 | $1,173 | 62% | +2.0 (0.15) | -0.0 (0.46) |
| | ETH | +0.0% | $948 | $715 | $1,346 | 60% | +0.2 (0.38) | +1.0 (0.33) |
| | SOL | -3.8% | $957 | $713 | $1,241 | 64% | +3.9 (0.11) | -0.0 (0.52) |
| Buy the dip (after -5%, hold 30 days) | BTC | -5.3% | $956 | $788 | $1,058 | 57% | -1.3 (0.49) | -3.2 (0.92) |
| | ETH | -9.7% | $881 | $691 | $1,252 | 66% | -9.5 (0.80) | -8.7 (0.99) |
| | SOL | -3.9% | $965 | $686 | $1,256 | 54% | +3.8 (0.08) | -0.1 (0.61) |
| Hold the coin | BTC | -4.0% | $910 | $742 | $1,271 | 62% | | -2.0 |
| | ETH | -0.2% | $828 | $608 | $1,712 | 62% | | +0.7 |
| | SOL | -7.7% | $869 | $586 | $1,370 | 64% | | -3.9 |
| 50/50 rebalanced daily | BTC | -2.1% | $960 | $865 | $1,131 | 62% | +2.0 | |
| | ETH | -0.9% | $918 | $785 | $1,326 | 61% | -0.7 | |
| | SOL | -3.7% | $943 | $779 | $1,187 | 62% | +3.9 | |

This was a falling market: holding for a year from a test start lost 22% (BTC), 23% (ETH) and 34% (SOL) on
average. Every bot holds less coin than "hold", so most lost less than holding, but none clearly beat the 50/50 mix.
Complete 13-week runs only (92 a coin) tell the same story (TABLES.md).

### The training years: starts Jan 2020 - Nov 2024, same settings

| Bot | BTC: mean / vs hold / vs 50-50 | ETH | SOL |
|---|---|---|---|
| Grid, arithmetic | +4.3% / -17.6 / -5.5 | +11.2% / -15.9 / -1.5 | +11.3% / -43.5 / -9.6 |
| Grid, geometric | +3.5% / -18.3 / -6.2 | +9.4% / -17.7 / -3.4 | +9.3% / -45.5 / -11.6 |
| Infinity grid | +15.2% / -6.6 / +5.5 | +20.2% / -6.9 / +7.5 | +29.2% / -25.6 / +8.3 |
| DCA bot | +8.5% / -13.4 / -1.3 | +12.0% / -15.1 / -0.8 | +19.2% / -35.6 / -1.7 |
| Recurring buy | +11.1% / -10.8 / +1.3 | +14.0% / -13.1 / +1.3 | +25.0% / -29.8 / +4.1 |
| Buy the dip | +3.3% / -18.5 / -6.5 | +9.9% / -17.2 / -2.9 | +29.6% / -25.2 / +8.7 |
| Hold the coin | +21.8% | +27.1% | +54.8% (median +10.5%) |
| 50/50 rebalanced daily | +9.8% | +12.7% | +20.9% |

Every bot trailed holding in these mostly rising years, by about 7 to 46 points a quarter. The grids trailed even
the 50/50.

### The DCA bot's bag (13 weeks, $1,000)

| | Test BTC | Test ETH | Test SOL | Training BTC | Training ETH | Training SOL |
|---|---|---|---|---|---|---|
| Rounds closed at take profit | 10 | 18 | 20 | 26 | 35 | 54 |
| Runs that filled all 6 safety orders | 100% | 100% | 100% | 100% | 100% | 100% |
| Time with all $1,000 in, waiting | 57% | 71% | 76% | 58% | 65% | 79% |
| Worst open loss in any run | -$396 | -$573 | -$648 | -$608 | -$737 | -$799 |
| The typical run's worst open loss | -$197 | -$329 | -$350 | -$186 | -$282 | -$389 |
| Runs ending the quarter in a bag down > $100 | 50% | 62% | 70% | 35% | 48% | 71% |
| Longest round, mean (days) | 44 | 50 | 54 | | | |

The take profit (+3% on the average price) is small; the bag is the whole $1,000 when the price keeps falling
(with safety orders 1% apart, a 6% drop fills them all). That is the martingale risk: many small wins, then a long
wait in a big loss.

### Grids: time out of range, trades and fees (test, 13 weeks)

The frozen grids used Binance's 180-day AI range (wide: in the training years the median top line was 2.7x the
bottom line) with 2% steps (about 46-50 lines). Out of range (price above the top line, holding only cash, or
below the bottom, holding only coin): 5% (BTC), 14% (ETH), 7% (SOL) of the time; 16-31% in the training years. The
7-day range (Binance's short-term AI) was out of range 65% of the time in training. Trades: 100-330 a quarter per
$1,000 (210-530 in training); fees $3.50-7.70 (training $5-16). With zero fees the grids still trailed the 50/50
on BTC (-0.3 points) and ETH (-4.9); SOL +0.5 (TABLES.md, fee tiers).

### Lump sum vs spreading it out (weekly), complete periods only

| Spread over 52 weeks | All at once ended higher | Median gap (all at once - spread) on $1,000 | Bad start (10th pct): all at once / spread |
|---|---|---|---|
| BTC, all starts 2018 - Nov 2025 (414) | 60% | +$121 | $544 / $686 |
| ETH, same (414) | 57% | +$95 | $441 / $650 |
| SOL, Aug 2020 - Nov 2025 (277) | 55% | +$94 | $247 / $534 |
| BTC / ETH starts in 2018-19 | 37% / 39% | -$184 / -$258 | |
| BTC / ETH / SOL starts 2020 - Nov 2024 | 75% / 67% / 65% | +$392 / +$228 / +$423 | |
| BTC / ETH / SOL starts Dec 2024 - Nov 2025 | 32% / 40% / 11% | -$114 / -$153 / -$192 | |

Spread over 13 weeks instead, all at once won 52% (BTC), 53% (ETH) and 49% (SOL) of the time. Vanguard (2012)
found ~2 in 3 for stock/bond portfolios; in crypto it is closer to a coin flip with a lean to all at once, and the
answer flips with the market's direction.

### After scoring (context, not a test)

Every candidate setting was also run on the test starts after the score was in: 14 of 123 setting x coin cells beat
both holding and the 50/50 on the mean (no P): buy the dip after a -10% day (6 cells; it mostly sat in cash: +4.8
vs hold and +2.8 vs 50/50 on BTC), DCA bots with safety orders 2-3% apart (7 cells, e.g. +11.2 / +7.3 on SOL with
3% gaps, x2, take profit 1.5%) and the scored recurring buy on ETH (+0.2 / +1.0, P 0.38 / 0.33). In the training
years those same settings trailed holding by about 13-53 points a quarter. The training choice favoured settings
that hold more coin, which was right in 2020-24 and wrong since; no setting wins in both.

## Compared with holding, staking SOL and the memecoin rule

- **Holding:** the bots made about 7-46 points less a quarter in the rising years and 0-10 points more or less in the
  falling ones. Over both, holding was the better bet in this data, and the 50/50 mix gave the same "lose less in a
  fall" effect as the bots with one trade a day (or less; daily rebalancing here cost ~$1 a quarter).
- **Staking SOL (~5% a year, round4/beyond):** about +1.2% more SOL a quarter, every quarter, no selling. In coin
  terms the bots gained SOL in the falling years (+2% to +11% a quarter, because they held cash while SOL fell) and
  mostly lost coins in the rising ones (about -2% to -8% a quarter across the three coins). Staking never loses
  coins; the bots are a bet on direction.
- **The memecoin rule (about -5% a trade):** these bots made 0% to -10% a quarter on average in the bad years
  and +3% to +30% in the good ones. Not a money printer, but not a reliable money burner either.

## What it would take in practice with $700-$2,000

- An account at a centralized exchange (Binance, Bybit, Pionex), with ID checks where required; the money sits on
  the exchange while the bot runs (exchange risk: FTX's 2022 collapse is the reminder).
- Minimums: Binance's minimum order is about $5, so $700 allows up to ~140 grid lines; the tested settings used
  ~46-50 ($15-45 an order). The DCA bot's base order would be ~$11-16 on $700-1,000.
- Costs: fees of ~$4-8 (grids) or ~$6-12 (DCA bot) per $1,000 a quarter at 0.1%. Many countries tax each sale; a
  grid makes 100-500 trades a quarter, which means records to keep (check local rules).
- Attention: grids go out of range and stop earning (5-30% of the time with the 180-day range, 65% with the 7-day
  one); DCA bots sit in bags for weeks. Recurring buy (Binance Convert Recurring says no fee, priced at its quote)
  needs nothing but a funded account.
- The simple equivalents: hold; or keep a fixed share in cash and rebalance now and then; or stake SOL.

## Honesty: what was tried and seen when

- Plan committed 15:03 UTC (309ca13) before any download. Code, self-test and data checks (mechanism only)
  committed 15:18 (3b4a16f). One amendment row: clarifications only (population SD in Binance's band; the data end).
- 41 candidate settings run on the training starts at 15:20 (9 + 9 grids, 6 infinity, 12 DCA bot, 1 recurring, 4
  dip) and looked at (training data only); verify.py run on training runs; the rule picked one per bot; frozen and
  committed 15:21 (0530dc4). The test was scored once at 15:22: 6 bots x 3 coins = 18 tests (k = 18). Everything
  after that (every candidate on the test, other horizons on training, lump sum) is context, labelled as such.
- No test result changed any setting. Every scored variant is reported above.

## Limits

- The test is two years and mostly a falling market; 104 overlapping weekly starts a coin are worth ~8 independent
  quarters. A bot that only shines in long sideways markets would need more of them to show it.
- 1-minute bars miss wiggles inside a minute (this understates very dense grids; the chosen 2% steps are barely
  affected); "low before high on up minutes" is an assumption.
- Binance's AI range is rebuilt from its published formula; its grid count isn't published, and Pionex's or Bybit's
  AI may pick other ranges. Grid orders use one quantity per order (Binance); Pionex may split by dollars.
- No exchange failure, taxes or BNB discount; idle USDT earns 0% (a USDT yield of a few % a year would help the bots
  and the 50/50 mix a little against holding). Recurring buy is charged 0.1% at the day's open.
- The P values treat each coin separately although the three move together.

## Sources

- Binance: spot grid FAQ https://www.binance.com/en/support/faq/d5f441e8ab544a5b98241e00efb3a4ab ; grid parameters
  https://www.binance.com/en/support/faq/detail/688ff6ff08734848915de76a07b953dd ; AI parameters
  https://www.binance.com/au/support/faq/76bd4effa3c4456c971a1c6835762742 ; trailing up
  https://www.binance.com/en/support/faq/3d987afd7906495cb4d997eccb8515bf ; Spot DCA parameters
  https://www.binance.com/en/support/faq/797f6e465186474fac2add2f7ce0474a and how it works
  https://www.binance.com/en/support/faq/what-is-spot-dca-and-how-does-it-work-27713d3ddb3c406da52f36b9aaaa1360 ;
  Convert Recurring https://www.binance.com/en/support/faq/5026705ac87942069b1bdcf5a99ffc48
- Bybit: https://www.bybit.com/en/help-center/article/How-to-Get-Started-with-Spot-Grid-Bot ,
  https://www.bybit.com/en/help-center/article/How-Trailing-Up-Works-in-Spot-Grid-Bot (read through search
  summaries; the FAQ page returned 503)
- Pionex: grid https://intercom.help/pionex/en/articles/14616349-grid-trading-bot ; infinity grid
  https://intercom.help/pionexus/en/articles/14319690-infinity-grid
- 3Commas DCA bot settings: https://help.3commas.io/en/articles/3108940-main-settings-of-dca-bot
- Vanguard, "Dollar-cost averaging just means taking risk later" (Shtekhman, Tasopoulos, Wimmer, July 2012), copy at
  https://militarymoneymanual.com/wp-content/uploads/2021/08/Dollar-Cost-Averaging-Just-Means-Taking-Risk-Later-Vanguard.pdf ;
  Vanguard 2023 update https://corporate.vanguard.com/content/dam/corp/research/pdf/cost_averaging_invest_now_or_temporarily_hold_your_cash.pdf
- Prices: Binance public data https://data.binance.vision (spot klines, 1m and 1d)

## Files and rerun

Folder research/quant/round6/bots/: PLAN.md, RESULTS.md, TABLES.md (all tables), results.json (summaries),
fetch.py, sim.c (C simulators, built automatically with gcc), common.py, study.py, report.py, selftest.py,
verify.py, checkdata.py, data_check.json, frozen_choices.json, results_*.csv.gz (one row per bot run).
Raw downloads were deleted; to rerun (about 15 minutes to download, 3 minutes to run), from this folder:

```
S=<scratch folder>   # also set R6BOTS_ARRAYS=$S/arrays if not the default in common.py
/home/user/ClaudeBot/.venv/bin/python -I fetch.py $S/zips $S/arrays
/home/user/ClaudeBot/.venv/bin/python -I selftest.py
/home/user/ClaudeBot/.venv/bin/python -I checkdata.py
/home/user/ClaudeBot/.venv/bin/python -I study.py train     # rewrites frozen_choices.json
/home/user/ClaudeBot/.venv/bin/python -I verify.py
/home/user/ClaudeBot/.venv/bin/python -I study.py test
/home/user/ClaudeBot/.venv/bin/python -I study.py posthoc
/home/user/ClaudeBot/.venv/bin/python -I study.py lumpsum
/home/user/ClaudeBot/.venv/bin/python -I report.py
```
