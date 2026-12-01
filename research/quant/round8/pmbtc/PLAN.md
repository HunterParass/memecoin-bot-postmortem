# Polymarket (and Kalshi) BTC thresholds vs Deribit options: plan (written before any market price was read)

Written Dec 1, 2026, committed ~00:27 UTC. Before writing it I looked only at API field lists and metadata: Polymarket's series
and event lists (titles, rules text, dates, volumes, fee schedules), Kalshi's series list and the fields of one
event's markets, the trade-record fields and page sizes of Polymarket's and Deribit's trade APIs (timestamps and
field names only), and Polymarket's fee page. No price, quote, order book or outcome of any Polymarket or Kalshi
market was read, and no Deribit option price or implied vol was looked at. Later changes go in the Amendments table
(section 12) with the time and whether any of their data had been read.

## 1. The question

Polymarket lists "Will the price of Bitcoin be above $X on <date>?" (noon New York time) and "Bitcoin Up or Down on
<date>?" markets; Kalshi lists "Bitcoin price above $X at 5pm ET". Deribit's BTC options imply a probability for the
same event (a digital option). Do the two disagree by more than costs, and does betting toward the options-implied
probability make money, after fees and the spread, on markets not used to choose the threshold X? Also: which of the
two was better calibrated against what actually happened?

The options-implied probability is **risk-neutral**: it is what option prices imply, not a real-world forecast. Option
buyers pay for insurance (round8/vrp found implied vol above realised vol most months), so the risk-neutral
distribution has fatter tails than reality; a gap can be that premium rather than a mistake on either side.

## 2. Data (public, keyless, about one request a second, User-Agent "research-script")

| Source | URL | Used for |
|---|---|---|
| Polymarket events and markets | `https://gamma-api.polymarket.com/events?series_id=` (45, 10147, 41) | titles, rules text, dates, token ids, fee schedule; final `outcomePrices` (sealed, section 9) |
| Polymarket trades | `https://data-api.polymarket.com/v2/trades?condition=` (cursor pages of 1,000) | the trade-confirmed prices (section 5) and capacity; only timestamp, token, side, price and size are kept (no user fields) |
| Kalshi markets and candles | `https://api.elections.kalshi.com/trade-api/v2`: `/historical/markets?event_ticker=`, `/historical/markets/{t}/candlesticks` (settled before Oct 1, 2026: one request every ~5 s), `/markets?event_ticker=`, `/series/KXBTCD/events/{e}/candlesticks` (after) | the KXBTCD 5pm ET daily markets: strikes, hourly best bid/ask (real quotes) and trade prices/volume, result (sealed) |
| Deribit option trades | `https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time` (currency BTC, kind option) | trade-implied vols, strikes, expiries, the index price, each trade's price (for the forward) |
| Binance BTC/USDT 1-minute candles | `https://data.binance.vision` (monthly and daily zips) | the Polymarket resolution source: the USDT/USD basis at decision time and the Up/Down starting price |
| T-bills | US Treasury daily bill rates CSV (13-week), `home.treasury.gov` (FRED refuses this network, as in round 8) | the cost of locked money |
| BTC, SOL daily closes | `https://data.binance.vision` | the comparison table |

Raw downloads go to the scratch folder (one new empty folder per source), are never committed, and are deleted at the
end. Scripts and small result files live in this folder.

**Blinding:** every listed market passes a script filter that drops anything mentioning pump.fun or memecoins before
any title is shown (all markets here are BTC; 0 were dropped), and a filter that drops any row naming an AI model.
Nothing about the owner's bot is opened.

## 3. The frame (fixed from titles, rules text and dates; hand-checked)

- **Polymarket "above":** every market of series 45 ("Bitcoin above ___ on <date>?": weekly Fridays from Jan 2025,
  daily from Sep 2025; each event opens 7 days before and holds ~11 thresholds) and series 10147 (one monthly event,
  Jul 31, 2025), resolving Jan 1, 2025 - Nov 30, 2026. YES pays if the Binance BTC/USDT 1-minute close at noon New
  York time on the date is above X.
- **Polymarket "Up or Down" daily:** every market of series 41 (Mar 2025 - Nov 2026; opens 48 hours before). "Up"
  (treated as YES) pays if the noon close (Binance BTC/USDT; from Nov 2026 a Chainlink BTC/USD 60-second TWAP) is above
  the previous day's noon close. Its threshold is that previous noon close, known 24 hours before the end.
- **Not in the frame:** hourly and 4-hour markets (shorter than Deribit's shortest expiry), "what price will Bitcoin
  hit" and "hit X or Y first" (path-dependent touch markets, not fixed-expiry), the range-bucket "Bitcoin price on
  <date>?" markets (left out to keep one clean question and the download small), two Up/Down markets whose rules use
  12:01 instead of noon.
- **Parsing (frame.py):** threshold from the question ("above $106,000", "$106K", "$112000"), resolution time T = noon
  New York time on the question's date (16:00 or 17:00 UTC), YES/Up token, fee schedule. **Hand check:** 30 random
  parsed rows read by hand against their titles and rules: 30 correct. Frame: **5,630 markets** (5,007 "above" incl.
  9 monthly; 623 Up/Down; 2 dropped).
- **Kalshi (an extra check, section 8):** the KXBTCD daily 5pm ET event (opens 25 hours before; ~80 thresholds,
  "above $X" by the 60-second average of CF Benchmarks' BRTI), test period only, 5 thresholds a day chosen from the
  options side only (the strikes whose options-implied probability at decision time is nearest 0.20, 0.35, 0.50,
  0.65, 0.80).
- **Probability band:** a (market, decision time) is used only if its options-implied probability is between 0.02
  and 0.98 (outside that the market is decided and a fraction of a cent of error dominates).

## 4. Decision times

- **Daily:** t0 = T - 23 hours (Polymarket: 17:00 or 18:00 UTC the day before; for Up/Down, one hour after its
  starting price is fixed). Kalshi: T - 23 hours of its 5pm ET end.
- **Weekly horizon:** t0 = T - 6 days (the "above" events, one day after they open).
- **Persistence (descriptive):** the daily gap again at t0 + 1 h and t0 + 4 h.

## 5. Definitions

- **Trade-confirmed price of a side at t0 (Polymarket).** From the public trade record, every taker trade that bought
  that side within [t0 - 15 min, t0 + 15 min]: a taker BUY of that token at p, or a taker SELL of the other token at q
  (= that side offered at 1 - q, Polymarket's order books being mirrors). The price is the size-weighted median of
  those prices. With no such trade, that side has no price at t0 and cannot be bet. No midpoint, last-trade field or
  modelled ask is ever used (round8/xvenue's lesson).
- **Kalshi price at t0.** The real best YES ask (and NO ask = 1 - best YES bid) at the close of the hourly candle
  ending at t0, counted only if trades happened in that hour or the next at or below that ask (YES: the hour's lowest
  trade price <= the ask; NO: the highest trade >= the bid). Otherwise no price.
- **Options-implied probability P_opt (risk-neutral) at t0.** From Deribit BTC option trades within [t0 - 30 min,
  t0 + 30 min] (an expiry with fewer than 5 trades or 2 strikes there is refit on ±60 min; still too few: that expiry
  is not used):
  1. Spot S = the median index price of the option trades within ±5 min of t0 (±30 min if none).
  2. Each expiry's forward F: solved from each near-the-money trade's own price and implied vol (Black-76 on Deribit's
     coin-margined convention, checked on calls against puts), the median per expiry; if that fails, S.
  3. Each expiry's smile: per strike, the median trade IV; weighted least squares (weight = sqrt of the strike's trade
     count) of IV = a + b k + c k^2 in k = ln(K/F), over strikes within 4 standard deviations; c < 0 or under 3
     strikes: linear; 1 strike: flat. Beyond the traded strikes the IV is held flat.
  4. Time: total variance w = IV^2 x tau interpolated linearly in time at fixed k between the expiries just before and
     just after T (Deribit's expiries are 08:00 UTC; if no usable expiry is before T, w = 0 at t0 is the lower end; if
     none is after T, no P_opt). The forward is interpolated linearly in time.
  5. The digital (Breeden-Litzenberger, first derivative): P_opt = N(d2) - n(d2) x (dw/dk) / (2 sqrt(w)), d2 = -k/
     sqrt(w) - sqrt(w)/2, which is N(d2) plus the smile's skew term. Values outside [-0.02, 1.02]: no P_opt; inside,
     clipped to [0, 1].
  6. **Threshold in Deribit's terms:** Polymarket's thresholds are in Binance USDT: K_idx = K x S / B, with B the
     Binance BTC/USDT close of the minute ending at t0 (the USDT/USD basis then). Up/Down: K = the Binance close of the
     starting minute (Chainlink-resolved days: the same, as the USD proxy), then the same basis. Kalshi (BRTI, a USD
     index): K_idx = K.
- **Gap of a side:** gap = P_side - (price + fee), in probability points; P_YES = P_opt, P_NO = 1 - P_opt.
- **Bet:** $1 staked at price + fee per share; it returns payout / (price + fee) - 1, payout 1 if that side wins,
  0 if not (Polymarket's final `outcomePrices`; a 50-50 resolution pays 0.5; Kalshi's `result`).
- **Money locked:** from t0 to payout (Polymarket `closedTime`, else T + 1 hour; Kalshi `settlement_ts`, else
  T + 5 minutes). **T-bill return** on it: the 13-week rate on the decision day x days / 365. **Excess return** of a bet
  = its return minus that.
- **Periods:** fit = markets with T before **2026-07-01 00:00 UTC**; test = T from 2026-07-01 to Nov 30, 2026. The
  date is the plan's rule (the first of the month by which 2/3 of the frame's markets had resolved: 3,826 fit, 1,804
  test markets), computed from the listing before any price was read.

## 6. Costs (fixed now)

- **Polymarket taker fee** per share: rate x (p(1 - p))^exponent, the market's own listed schedule where fees are
  enabled (markets listed from March 2026: rate 0.25 exponent 2 in March, then rate 0.01 exponent 1; the docs:
  fee = C x feeRate x p x (1 - p)); markets listed before then, none. The spread is paid through the taker price.
  Gas, deposits and withdrawals are not counted.
- **Kalshi taker fee:** round up to the cent of 0.07 x C x P x (1 - P) on a 100-contract order (the KXBTCD series'
  quadratic fee, multiplier 1). The spread is paid through the real ask.
- **The cost of money:** T-bills on the money locked (section 5).

## 7. The rule, the variants (k = 5) and the fit

**The rule (toward the options):** at t0, bet the side whose gap is above X (one bet per market and decision time;
if both are, the larger). Each variant fits its own X on the fit period from the grid {1, 2, 3, 4, 5, 7, 10, 15, 20}
points: the X with the highest fit-period mean excess return per dollar among those with at least 30 fit bets (ties:
the smaller X; none with 30 bets: X = 5). The chosen X's are committed in `frozen.json` before any test-period price
or outcome is looked at. Both periods' trades are downloaded together into scratch, so the scoring script refuses to
score the test period until `frozen.json` exists, and nothing from the test period is printed before then.

| Variant | Markets and time | Side bet | X |
|---|---|---|---|
| V1 daily (headline) | all Polymarket markets, t0 = T - 23 h | toward the options | fitted |
| V2 weekly horizon | "above" markets, t0 = T - 6 days | toward the options | fitted |
| V3 near the money | V1's, only 0.25 <= P_opt <= 0.75 | toward the options | fitted |
| V4 fixed 5 points | V1's | toward the options | 5 (not fitted) |
| V5 the reverse | V1's | the other side (trusting the prediction market) | fitted (on its own returns) |

## 8. The bar, the nulls and the extra checks

- **The bar (each variant, test period):** at least 30 bets; mean excess return per dollar staked > 0 with P < 0.05 /
  5 = **0.01** (one-sided; 10,000 resamples of whole ISO weeks of t0, seed 20261201; P = share of resamples with mean
  <= 0); AND it beats the random null with P < 0.01.
- **Random null (same time and price):** each bet is replaced by a bet on a random side (50/50, among the sides with
  a trade-confirmed price at that t0; one priced side: that side) of the same market at the same time and price;
  10,000 draws. P_null = the share of draws whose mean return is at least the rule's (the uncentred position).
- **T-bills:** the excess return already subtracts them; the T-bill line is also shown on its own.
- **Kalshi (not one of the k = 5; cannot pass on its own):** V1's frozen X and X = 5 applied to the Kalshi sample
  (section 3), test period, the same bar shown for information. If it would pass, it is named only as a lead for a
  forward paper test.
- **Sensitivities (shown, not judged):** prices from trades in [t0 - 30 min, t0] only (both venues and Deribit
  backward-looking); every Polymarket price 1 cent worse.

## 9. Sealed outcomes and the order of work

The listing writes final outcomes to a separate file that nothing reads before scoring. Order: this plan committed
-> Deribit, Binance, Polymarket trades and Kalshi candles downloaded (prices land in scratch; I don't look at them)
-> P_opt and prices computed by script -> the fit period scored, X's chosen, `frozen.json` committed -> the test
period scored once -> calibration, persistence, capacity, sensitivities. A method check of the Deribit forward
(calls vs puts) is done on Deribit data only, before any Polymarket price is computed.

## 10. What gets reported

- **Calibration:** both sources against outcomes, by probability bin (market price = the midpoint of the two sides'
  trade-confirmed prices where both exist, else the one side's), daily and weekly, fit and test; Brier scores and
  log loss, and which side was better (bootstrap over weeks of the Brier difference; descriptive).
- **The gap:** its typical size (median absolute gap, share above 2, 5, 10 points) and how long it lasts (the same
  markets at t0 + 1 h and t0 + 4 h).
- **The rule:** for each variant and period: bets, bets a week, win rate, mean net return, mean excess, a 90%
  interval, P, P_null; the random null's mean; capacity (dollars other takers bought at or below the bet's price in
  the ±15 min window: a lower bound on what was there); a $700 and a $2,000 account run through the test period (each
  bet stakes 5% of the account at t0, capped by that capacity, money back at payout) against T-bills, holding BTC/SOL,
  staking SOL (~5% a year) and the memecoin rule (~-5% a trade).
- Kalshi's extra check and the sensitivities.
- If something passes: a sketch of a forward paper test (both venues' live books recorded at decision time; how long;
  the bar). Proposal only.

## 11. Honesty notes fixed in advance

The options side is risk-neutral; a gap may be the insurance premium in option prices rather than an error. Deribit's
08:00 UTC expiries do not match noon New York time: the 8-9 hours are bridged by interpolation, assuming variance
spreads evenly over time. The USDT basis is taken at t0 and assumed to hold to T. The Up/Down starting price for
Chainlink-resolved days is proxied by Binance. Trade-confirmed prices are what other takers paid within ±15 minutes,
not a guaranteed fill for the next person. Polymarket fee schedules are each market's listed one; past changes inside
a market's life are not known.

## 12. Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Dec 1 ~00:45 | Smoke run of build.py on the first ~300 markets: only counts printed (how many market-times had an options value and a trade-confirmed price), no price or outcome. Deribit-only sanity check of the implied probabilities (monotone in the threshold, ~0.5 at the money); forward check: calls and puts give the same forward to a median 0.08%, both coin conventions alike; the trade's index price convention kept. | Testing the code before the full run. | Yes: no Polymarket or Kalshi price was looked at. |
| Dec 1 ~02:20 | No change to any rule. The machine restarted at ~02:17 and killed the Polymarket trade and Kalshi candle downloads (2,173 of 5,630 markets and 715 of 765 Kalshi markets saved, every saved line intact); both were restarted and skip what is saved. While checking the files' last lines, the last ~80 characters of each were printed: two trades of a fit-period market (Feb 2026) at 0.001 and 0.999, and the trade prices of one Kalshi test-period hourly candle (no ticker, time, options value or outcome visible). | Logged for honesty. | The Deribit, Binance, Treasury and listing downloads had finished; nothing had been scored. |
| Dec 1 ~04:35 | **Forward fix (a code error).** Each expiry's forward is now the median basis (forward / index - 1) solved from near-the-money trades, each against its own trade's index price, and each trade's moneyness is taken at its own index price. The first build took the median of the first 60 trades' solved forwards and compared it with the index at t0: when BTC moved within the hour this put the forward up to ~1% off (e.g. +0.7% for a 1-day expiry on Oct 10, 2025: BTC fell ~1.3% inside the window), which moved the implied probability by up to ~15 points. After the fix calls and puts give the same basis to a median 0.003% (was 0.08%). X refitted on the fit period (frozen.json). The first fit and its X's are kept (results_fit_v0.json, frozen_v0.json); the test is also scored as first built, shown beside the verdict and not judged. Kalshi's 5 thresholds a day were picked with the first build (options side only; they stay). | Found while checking why the reverse rule (V5) looked good on the fit period (P 0.011): most of its wins were hours when BTC moved and the options value was stale. | No: after the fit period's prices and outcomes were read; before any test-period price or outcome was read. |
| Dec 1 ~04:50 | The test period is also scored at every X of the grid, shown beside the frozen X (descriptive, never judged). | The fit grid is jumpy (V1: +3.6%, +14%, -1.5%, +6%, +16%, +35% a bet at X = 1, 2, 3, 4, 5, 7), so the fitted X may be luck; the reader should see the whole test curve. | Yes for the test period. |
