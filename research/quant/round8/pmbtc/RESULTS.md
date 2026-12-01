# Polymarket BTC price markets vs Deribit options: results (Dec 1, 2026)

> Prediction markets are a form of betting. Who may use Polymarket, Kalshi or Deribit depends on where you live;
> some places ban or restrict them. Nothing was bet and no account was opened: this is a study of old prices.

## The answer

1. **No. None of the 5 rules passed.** Betting toward the options' probability did not make money reliably on the
   5 months it wasn't tuned on (Jul - Nov 2026). The bar was P < 0.01; the closest came to P = 0.07, and that was the
   *reverse* rule (betting against the options), which had made nothing on the earlier 18 months.
2. **The two prices mostly agree.** On a daily market the options' probability and Polymarket's traded price were a
   median **1.8 points** apart (say 52% vs 54%). A gap above 5 points showed up in about **1 market in 12**. Big gaps
   were gone within an hour: a 6.5-point gap was down to about **1 point an hour later**.
3. **Neither side was the "right" one.** Against what actually happened, Polymarket was a hair better calibrated
   than the options (daily score 0.1616 vs 0.1621; lower is better), well within luck. Both were honest: of the
   things priced at about 50%, about half happened.
4. **Small money, and it flips with the details.** The rule picked in advance (bet when the gap is 7+ points) bet
   **11 times in 5 months**; $2,000 became **$2,089**. The plain "5 points" rule bet 39 times (under 2 a week);
   $2,000 became **$2,664**, but that could be luck (P 0.14), and with prices read only from *before* the decision it
   *lost* 3.5% a bet. Real trades at the bet's price were only about **$200** a bet.
5. **Compared (same 5 months, $2,000):** T-bills **$2,033**; holding BTC **$2,047**; holding SOL **$1,938**;
   staking SOL **$1,979**; the memecoin rule about **-5% a trade**.

**What it means for the owner.** Polymarket's BTC price markets track the options market closely. The disagreements
are small, close within the hour, and betting on them was a coin flip after costs in the years tested. It is not a
way to grow $700-$2,000, and it is betting, with the risk of losing each stake.

**Next action for you: none.**

---

## How it was done

- **Plan first.** PLAN.md was committed (Dec 1, 00:27 UTC) before any market price was read; later changes are in its
  Amendments table with the time and whether their data had been read.
- **Markets (5,630).** Every Polymarket "Bitcoin above $X on <date>?" market (weekly Fridays from Jan 2025, daily from
  Sep 2025, ~11 thresholds each, 5,007 markets) and every "Bitcoin Up or Down on <date>?" daily market (623) resolving
  Jan 2025 - Nov 2026. They resolve on the Binance BTC/USDT price at noon New York time. Titles were parsed by script
  and 30 were checked by hand (30 correct). Memecoin and pump.fun markets were filtered by script before any title
  was shown (0 dropped). Kalshi: its 5pm ET daily "Bitcoin above $X" markets, Jul - Nov 2026, 5 thresholds
  a day picked from the options side only.
- **Decision times.** Daily: 23 hours before the end. Weekly horizon: 6 days before the end (the "above" markets
  open 7 days ahead).
- **The market's price, trade-confirmed only.** For each side, the size-weighted median price that other traders
  actually paid as takers in the 15 minutes either side of the decision time (a direct buy of that side, or a sale of
  the other side, which offers this side at 1 minus that price). No trade, no price, no bet. No midpoint or quote was
  used (round8/xvenue's lesson). Kalshi: its real best ask at the hour, counted only if trades happened at or through
  it that hour or the next.
- **The options' probability (risk-neutral).** From Deribit BTC option trades within 30 minutes of the decision
  time (60 if an expiry had fewer than 5 trades): per expiry, a smile (implied vol against moneyness, a weighted
  quadratic fit to the trades' own implied vols, each trade's moneyness at its own index price), the forward from the
  trades' own prices, total variance interpolated in time between the expiries either side of the market's end
  (Deribit expires at 08:00 UTC, the market at noon New York time), then the digital probability (Breeden-Litzenberger:
  N(d2) plus the smile's skew term). Polymarket's threshold was converted from Binance USDT into Deribit's index
  dollars at the decision minute. Sparse trades: the window widens to 60 minutes, then that expiry is skipped. This is
  a *risk-neutral* probability, what option prices imply, not a forecast; it includes the insurance premium option
  buyers pay.
- **Costs.** Polymarket's taker fee from each market's own schedule (markets listed from March 2026; 0.01 x p x (1-p)
  a share since April); the spread is paid by using takers' prices. Kalshi: 0.07 x p x (1-p), rounded up. The cost of
  money: T-bills on the money locked to payout.
- **The rule.** Bet the side whose options probability is above its price plus fee by more than X points; $1 a bet,
  held to payout. Only market-times with an options probability of 2-98%.
- **Variants (k = 5)** on Polymarket: V1 daily, X fitted (headline); V2 weekly horizon, X fitted; V3 near the money
  (options probability 25-75%), X fitted; V4 daily, X fixed at 5 points; V5 the reverse (bet the other side). X was
  fitted on markets ending before Jul 1, 2026 (3,826 markets, Jan 2025 - Jun 2026) from {1, 2, 3, 4, 5, 7, 10, 15, 20}
  and frozen (frozen.json) before any test-period price or outcome was read; the test (1,804 markets, Jul - Nov 2026)
  was scored once.
- **The bar.** On the test: at least 30 bets, mean return per dollar after fees and minus T-bills > 0 with P < 0.01
  (10,000 resamples of whole weeks), AND better than betting a random side of the same markets at the same time and
  prices in 99% of 10,000 draws (P_null, the uncentred position: the share of random-side runs at least as good).

## Results

All tables (every grid, every bin, the sensitivities): TABLES.md.

### The five rules, test period (Jul - Nov 2026, 22 weeks): the verdict

| Rule | X | Bets | A week | Won | Mean net a bet (90% range) | P | Random side | P_null | Real trades at the price (median) | $2,000 becomes | $700 becomes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 daily (headline) | 7 | 11 | 0.5 | 64% | +17.5% (-26% to +65%) | 0.26 | -2.2% | 0.27 | $199 | $2,089 | $742 |
| V2 weekly horizon | 1 | 77 | 3.5 | 49% | +178% (-31% to +413%) | 0.12 | +87% | 0.11 | $12 | $1,690 | $487 |
| V3 near the money | 7 | 10 | 0.5 | 60% | +17.6% (-33% to +66%) | 0.29 | +1.8% | 0.35 | $163 | $2,071 | $736 |
| V4 fixed 5 points | 5 | 39 | 1.8 | 62% | +16.7% (-9% to +46%) | 0.14 | -4.1% | 0.11 | $200 | $2,664 | $928 |
| V5 the reverse | 3 | 123 | 5.6 | 44% | +26.0% (-2% to +56%) | 0.07 | +8.5% | 0.07 | $96 | $3,638 | $1,364 |

"Mean net a bet" is after fees and minus T-bills (T-bills add only ~0.01% on a one-day bet). The accounts stake 5%
of the account a bet, capped at the real trades seen at that price. **No rule passed.** V1 and V3 have too few bets
to judge (11 and 10; the bar needs 30). V2's average is a few penny long shots that came in (its random-side null
made +87% too); its median bet had $12 of real trades behind it, and 1 cent worse on each price turns it into -35% a
bet. V5's test win came after a flat fit period (-0.1% a bet on 316 bets).

On the fit period (Jan 2025 - Jun 2026, the same rules): V1 +35% a bet (50 bets, P 0.006), V3 +42% (43 bets, P
0.004), V4 +16% (130 bets, P 0.06), V2 +89% (216 bets, P 0.06), V5 -0.1%. Picking X on the fit period chose the best
of a jumpy curve (V1: +4%, +14%, -1.5%, +6%, +16%, +35%, -28% a bet at X = 1, 2, 3, 4, 5, 7, 10), and it did not
carry over: on the test V1's curve read +8%, -1%, -6%, -8%, +17%, +18%, -100% (descriptive only).

### Checks shown beside the verdict (test period, not judged)

| Rule | Main (above) | Prices from before the decision only | Every price 1 cent worse | As first built (old forward, its own X's) |
|---|---|---|---|---|
| V1 daily | +17.5% (11 bets), P 0.26 | -0.3% (28), P 0.49 | -9.8% (8), P 0.62 | -7.2% (222), P 0.83 |
| V2 weekly | +178% (77), P 0.12 | +14% (52), P 0.35 | -35% (40), P 0.98 | +188% (76), P 0.12 |
| V3 near the money | +17.6% (10), P 0.29 | +4.7% (24), P 0.39 | -9.8% (8), P 0.62 | -2.9% (91), P 0.58 |
| V4 fixed 5 points | +16.7% (39), P 0.14 | -3.5% (67), P 0.61 | +17.9% (22), P 0.14 | -16.1% (61), P 0.90 |
| V5 the reverse | +26.0% (123), P 0.07 | +14.7% (143), P 0.11 | +22.5% (73), P 0.15 | +31.1% (20), P 0.06 |

Nothing passes in any version. The "5 points" rule's gain disappears when both prices are read only from before the
decision time, so it partly rode on price moves in the 15 minutes after it.

### Kalshi (extra check, test period only; not one of the five tests)

300 of the 765 sampled Kalshi market-times had a trade-confirmed ask. V1's rule (7 points) bet 7 times (-29% a bet);
at 5 points, 15 times (+21%, P 0.29). Too few to say anything. Calibration: Kalshi's price and the options were equal
(score 0.197 both); median gap 2.4 points.

### Calibration: market price vs options, against outcomes (daily, Polymarket)

| Probability bin | Fit: market said / happened | Fit: options said / happened | Test: market said / happened | Test: options said / happened |
|---|---|---|---|---|
| 0-5% | 3.3% / 3.6% (83) | 3.3% / 4.0% (125) | 3.4% / 6.7% (30) | 3.2% / 4.4% (45) |
| 5-15% | 8.9% / 6.0% (200) | 8.7% / 8.0% (174) | 9.7% / 11.5% (78) | 9.0% / 15.2% (66) |
| 15-25% | 19.9% / 16.7% (90) | 19.8% / 15.7% (83) | 19.8% / 9.5% (21) | 19.3% / 15.8% (19) |
| 25-35% | 30.2% / 31.2% (93) | 30.2% / 30.1% (93) | 29.6% / 33.3% (27) | 29.4% / 28.6% (28) |
| 35-45% | 40.7% / 33.7% (163) | 40.7% / 40.0% (150) | 40.9% / 38.8% (49) | 41.2% / 38.6% (44) |
| 45-55% | 50.0% / 49.8% (291) | 50.0% / 46.6% (277) | 49.7% / 58.1% (105) | 49.9% / 54.3% (94) |
| 55-65% | 59.1% / 62.2% (177) | 59.4% / 59.4% (170) | 59.4% / 56.9% (58) | 59.0% / 61.9% (63) |
| 65-75% | 70.0% / 64.5% (76) | 69.6% / 66.7% (90) | 70.0% / 55.6% (27) | 70.0% / 48.3% (29) |
| 75-85% | 80.1% / 75.8% (95) | 80.5% / 78.3% (92) | 80.4% / 80.0% (30) | 80.0% / 82.1% (28) |
| 85-95% | 90.5% / 90.0% (180) | 91.1% / 88.1% (194) | 91.3% / 91.0% (67) | 91.1% / 88.3% (60) |
| 95-100% | 97.1% / 98.1% (156) | 96.7% / 97.4% (156) | 96.8% / 96.6% (59) | 96.7% / 96.0% (75) |

(Market-times in brackets.) Brier scores (lower is better), daily: fit market 0.1569 vs options 0.1575; test 0.1616
vs 0.1621 (the options were better in 22% and 36% of week resamples: no real difference). Weekly horizon: fit
0.1392 vs 0.1388; test 0.1270 vs 0.1290 (options better in 7% of resamples). The market price is the midpoint of the
two sides' trade-confirmed prices.

### The gap and how long it lasts

- Typical gap |options - market|, daily: median **1.8 points** (fit and test), 90th percentile 4.6-4.7; above 5
  points in **8-9%** of market-times, above 10 points in 0.4%. Weekly horizon: median 1.4 points, above 5 in 2-3%.
- Gaps above 5 points (toward the options) at the decision time: median 6.5-6.6 points; **1 hour later 1.1-1.6
  points**, 4 hours later 0.1-0.5 points. Only 21 of 129 (fit) and 5 of 38 (test) were still above 5 points an hour
  later.

## Compared with the alternatives (test period, Jul 1 - Nov 30, 2026, $2,000)

| Option | $2,000 becomes | Effort |
|---|---|---|
| V1, the rule picked in advance | $2,089 (11 bets) | a script comparing Deribit and Polymarket daily, plus a Polymarket account |
| V4, the plain 5-point rule | $2,664 (39 bets; could be luck, P 0.14; a loss with prices from before the decision) | same |
| 3-month T-bills (4.0%) | $2,033 | none |
| Holding BTC ($58,625 -> $60,013) | $2,047 | none |
| Holding SOL ($73.67 -> $71.39) | $1,938 | none |
| Staking SOL (~5% a year on top) | ~$1,979 | little |
| The memecoin rule | about -5% a trade | the bot |

## What it would take in practice ($700 - $2,000)

- **This is betting.** Prediction markets are bets on events; in many places they are restricted, need identity
  checks, or are closed to residents. Polymarket's international site blocks or limits some countries and needs a
  crypto wallet with USDC; Kalshi is a regulated exchange open only in some places. Deribit is not open everywhere
  either (here it is only the yardstick: no option is bought). Check what is allowed where you live first.
- **A script** that reads Deribit's option trades or quotes, builds the probability for each threshold, and compares
  it with Polymarket's live order book every day at the same time. A 5+ point gap came up under twice a week.
- **Size:** about $200 traded at the bet's price in the half hour around it; bigger orders move the price.
- **Money locked:** a daily bet ties money up for about a day; a weekly-horizon bet for six days.

## Honesty

- **Order of work:** plan committed (00:27 UTC) -> listings (outcomes sealed in a separate file) -> Deribit,
  Binance, Treasury, Polymarket trades, Kalshi candles downloaded -> fit period scored -> **a code error found and
  fixed** -> fit rescored, X's frozen and committed (04:46) -> the full build checked to reproduce the fit exactly ->
  test scored once (05:38) -> sensitivities.
- **The code error (PLAN.md Amendments, Dec 1 ~04:35).** The first build's forward for each expiry was taken from
  the first trades of the hour and compared with the index at the decision time. When BTC moved within the hour this
  put it up to ~1% off and moved the options probability by up to ~15 points. It showed up because the reverse rule
  looked good on the fit period (P 0.011): it was winning exactly when the options value was stale. After the fix
  calls and puts agree on the forward to 0.003% (was 0.08%). The fix was made after the fit period was read and before
  any test price or outcome was read; X's were refitted. The test as first built is shown above: no pass either.
- **Variants:** 5 frozen rules (k = 5), each scored once on the test; beside them three checks (prices from before
  the decision, 1 cent worse, as first built), the test at every X, and Kalshi (two rules): none judged.
- **What was seen when:** the fit period's prices and outcomes were read before the fix and the refit. A smoke run
  (counts only) and a Deribit-only check came before the fit. After a machine restart (~02:17) the last ~80 characters
  of the trade and Kalshi files were printed while checking them: two fit-period trades and one Kalshi test-period
  candle's trade prices, with no ticker, time, options value or outcome (logged in the Amendments).
- **Blinding:** memecoin and pump.fun markets filtered by script before any title was shown; nothing about the bot
  was opened. No exposure to log in research/EXPOSURE_LOG.md (no BOOST-rule data was touched).

## Limits

- The options side is risk-neutral; the market side is what other takers paid within ±15 minutes, not a guaranteed
  fill. "Real trades at the price" is a lower bound on what was there.
- Deribit's 08:00 UTC expiries are bridged to noon New York time by interpolation, assuming the variance spreads
  evenly over time. The USDT basis is taken at the decision minute; Up/Down's Chainlink start price (Nov 2026) is
  proxied by Binance.
- The test is 5 months (22 weeks). With 11-123 bets a rule, only a big, steady edge could have passed; a small one
  (a few % a bet) would need years of these markets.
- Polymarket fee schedules are each market's listed one. Kalshi: test period only, 5 thresholds a day (picked with
  the first build's forward, from the options side only), hourly candles, capacity not measured.
- Polymarket's range markets ("Bitcoin price on <date>?") and hourly markets were left out.

## Sources

| Data | Where (public, no key) | Used for |
|---|---|---|
| Polymarket events and markets | https://gamma-api.polymarket.com/events?series_id=45 (and 10147, 41) | titles, rules, dates, token ids, fee schedules, final outcomes |
| Polymarket trades | https://data-api.polymarket.com/v2/trades?condition= (docs: https://docs.polymarket.com/api-reference/data-api/overview) | trade-confirmed prices and sizes (no user fields kept) |
| Polymarket fees | https://docs.polymarket.com/trading/fees | fee = C x feeRate x p x (1 - p); crypto 0.01 |
| Kalshi | https://api.elections.kalshi.com/trade-api/v2 (`/historical/markets`, `/historical/markets/{t}/candlesticks`, `/markets`, `/series/KXBTCD/events/{e}/candlesticks`) | 5pm ET daily BTC markets: strikes, hourly bid/ask and trades, results |
| Kalshi fees | https://kalshi.com/docs/kalshi-fee-schedule.pdf | 0.07 x C x P x (1 - P), rounded up |
| Deribit option trades | https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time | implied vols, strikes, expiries, index price, prices (forward) |
| Binance candles | https://data.binance.vision (spot klines: BTCUSDT 1m; BTCUSDT, SOLUSDT 1d) | the resolution source's price, the USDT basis, comparisons |
| T-bills | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates | 13-week rate by day |

## Files and rerun commands

Folder `research/quant/round8/pmbtc/`: PLAN.md (plan and Amendments), RESULTS.md, TABLES.md, frozen.json (the X's),
frozen_v0.json and results_fit_v0.json (the first build, before the fix), results_fit.json, results_test.json,
results_test_backward.json, results_test_cent.json, results_test_v0.json, comparisons.json, hand_check.csv (30
parsed titles checked by hand), frame_slim.csv (the 5,630 markets: id, type, threshold, end, source, fees, volume);
scripts common.py, explore.py, list_poly.py, frame.py, fetch_poly_trades.py, fetch_deribit.py, fetch_misc.sh,
kalshi.py, options.py, build.py, score.py, report.py.

    R=research/quant/round8/pmbtc; S=<empty scratch folder>; P=".venv/bin/python -I"
    $P $R/list_poly.py --out $S/poly_list                              # ~1 min, outcomes sealed apart
    mkdir -p $S/frame && $P $R/frame.py --poly $S/poly_list --out $S/frame/frame.csv --hand 30
    $P $R/fetch_deribit.py --frame $S/frame/frame.csv --out $S/deribit    # ~1 h, ~2,600 requests
    bash $R/fetch_misc.sh $S                                           # Binance candles, Treasury bill rates
    $P $R/fetch_poly_trades.py --frame $S/frame/frame.csv --out $S/poly_trades --max-seconds 7000   # repeat: ~5 h
    $P $R/kalshi.py list --out $S/kalshi
    $P $R/build.py kalshi-jobs --data $S --out $S/kalshi/jobs.json --legacy   # the thresholds as picked
    $P $R/kalshi.py candles --jobs $S/kalshi/jobs.json --out $S/kalshi
    $P $R/build.py poly --data $S --out $S/obs/obs.csv                 # also --backward, --legacy
    $P $R/build.py kalshi --data $S --out $S/obs/obs_kalshi.csv        # also --backward, --legacy
    $P $R/score.py fit --data $S --obs $S/obs/obs.csv --out $R/results_fit.json        # writes frozen.json
    $P $R/score.py test --data $S --obs $S/obs/obs.csv --kalshi $S/obs/obs_kalshi.csv --out $R/results_test.json
    $P $R/score.py test ... --add-cent --label "plus 1 cent"; ... --obs obs_backward.csv; ... --obs obs_legacy.csv --frozen $R/frozen_v0.json
    $P $R/report.py --data $S --fit $R/results_fit.json --test $R/results_test.json \
        --sens $R/results_test_backward.json $R/results_test_cent.json $R/results_test_v0.json --out $R/TABLES.md

Raw downloads were kept in a scratch folder and deleted at the end; a rerun today will differ a little (Deribit and
Polymarket keep serving the same history, but new markets keep settling).
