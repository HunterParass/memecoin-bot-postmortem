# Weather markets vs the free forecast: plan (written before any market price was read)

Written Nov 30, 2026 ~22:30 UTC. Seen before writing: Kalshi's series list and its market listing with every price
field dropped (tickers, strikes, open/close times, results, volumes, rules text); Polymarket's event listing with
price fields dropped; one day of NOAA's NBM text guidance for Central Park and one year of Central Park's daily
climate reports (to see the formats); the structure (keys, list lengths, value types; no values) of Kalshi's
candlestick replies. No bid, ask, last price or price history of any weather market has been read.

## 1. The question

Kalshi's daily "highest temperature in <city>" markets settle on the NWS Daily Climate Report (CLI) for one
station. NOAA publishes free model guidance (the National Blend of Models, NBM) for the same stations. Would this
rule have made money after fees, on dates not used to choose its threshold:

> At a fixed time before the close, turn the latest NBM forecast (published before that time) into a probability for
> each bracket; buy YES on the bracket whose forecast probability beats its ask (plus fee) by the most, if by more
> than X points.

## 2. Data (public, keyless, about one request a second per host, User-Agent "research-script")

- **Kalshi markets** (`https://api.elections.kalshi.com/trade-api/v2`): every settled market of the 24 US daily-high
  series that settle on an NWS climate station (`list_kalshi.py`): KXHIGHNY (Central Park, KNYC), KXHIGHCHI
  (Midway, KMDW), KXHIGHMIA (KMIA), KXHIGHAUS (KAUS), KXHIGHLAX (KLAX), KXHIGHDEN (KDEN), KXHIGHPHIL (KPHL),
  KXHIGHHOU and KXHIGHTHOU (Hobby, KHOU), KXHIGHTDAL (KDFW), KXHIGHTBOS (KBOS), KXHIGHTEWR (KEWR), KXHIGHTTTN
  (KTTN), KXHIGHTMIN (KMSP), KXHIGHTSAN (KSAN), KXHIGHTNOLA (KMSY), KXHIGHTLV (KLAS), KXHIGHTOKC (KOKC), KXHIGHTSDF
  (KSDF), KXHIGHTSFO (KSFO), KXHIGHTSATX (KSAT), KXHIGHTSEA (KSEA), KXHIGHTPHX (KPHX), KXHIGHTDC (KDCA), KXHIGHTATL
  (KATL). Station = the CLI code in the rules (CLINYC -> KNYC, CLIMDW -> KMDW, ...). 13,046 settled city-days,
  Aug 2021 to Nov 29, 2026. Markets with a "scalar" (void) result are dropped.
- **Kalshi quotes**: hourly candlesticks, which carry the real best YES bid and ask (close of each hour). Markets in
  Kalshi's archive (settled before Oct 1, 2026): `/historical/markets/{ticker}/candlesticks`, one request a market.
  Later ones: `/series/{s}/events/{e}/candlesticks`, one request an event. Window: from the market's open to 10:00
  local on the day. A candle appears when the quote or a trade changes, so the quote at a time is the close of the
  last candle ending at or before it.
- **Forecast (as issued)**: NBM text guidance (NBS bulletin) from the Iowa Environmental Mesonet's MOS archive
  (`https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py?model=NBS`), runs at 01, 07, 13 and 19 UTC. The
  forecast high for date D is the run's TXN value valid at D+1 00 UTC (the daytime maximum, 12-00 UTC). A run counts
  as published 3 hours after its run time (the bulletins normally post about an hour after; 3 hours is a margin).
  At a decision time the forecast is the latest run published by then that carries that TXN value. In practice:
  10:00 local on D uses the 07 UTC run of D; 18:00 local on D-1 uses the 19 UTC run of D-1. The NWS forecasters'
  own point forecast (NDFD) is not used: its as-issued point archive is not keyless at this scale; NBM is the
  objective guidance it starts from.
- **Observed highs**: the CLI reports through IEM (`https://mesonet.agron.iastate.edu/json/cli.py`), which also
  print the NWS 1991-2020 normal high for each date (used by the climatology placebo). Outcomes for scoring are
  Kalshi's own results.
- **Polymarket (variant T5)**: its "Highest temperature in <city>" events (Gamma API) for 10 US cities with a fixed
  station: NYC (LaGuardia KLGA), Chicago (O'Hare KORD), Miami (KMIA), Dallas (Love Field KDAL), Atlanta (KATL),
  Seattle (KSEA), Los Angeles (KLAX), Austin (KAUS), Houston (Hobby KHOU), San Francisco (KSFO). Denver (station
  changed from KBKF to KDEN), Toronto (not NWS) and Phoenix (2 events) are left out. These settle on Wunderground /
  METAR hourly reports, not the CLI, so their forecast errors are fit on the hourly METAR maximum of the local day
  (IEM ASOS archive, routine reports). Prices: CLOB `prices-history` (fidelity 60 minutes) per YES token; these are
  mid prices, so a half-spread is added (section 4). Outcome = the bracket Polymarket resolved YES.

## 3. Definitions

- **City-day / event**: one city's market set for one date D (6 brackets on Kalshi: two tails and four 2-degree
  brackets, older ones fewer or more). Bracket parse: "between" [floor, cap] inclusive; "greater" high > floor;
  "less" high < cap; old markets without strike fields from their subtitle ("35° to 36°", "58° or higher", "49° or
  lower"). Check before any price is read: each event has exactly one YES bracket and the CLI high falls in it.
- **Forecast probability**: for station s, lead L (day-of 07 UTC run, or evening-before 19 UTC run) and season
  (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov), the residuals r = CLI high - NBM TXN over the error-fit window
  (May 16, 2023 - May 15, 2026: dates before the split only). P(high = k) = average over residuals of a small kernel
  at f + r (weights 0.25, 0.5, 0.25 at -1, 0, +1 degree), mixed 98/2 with a normal of 3x the residuals' SD centred
  on f + mean(r) (so no bracket gets zero). Bracket probability = sum over its integers. A day with no NBM value or
  no CLI value is skipped.
- **Climatology placebo forecast**: the same, with f = the NWS normal high for that date and residuals = CLI high -
  normal, by station and month, same window. It knows nothing about the day's weather.
- **Decision times**: (a) 10:00 local time on D (the city's clock, with daylight time); (b) 18:00 local on D-1.
- **Tradable bracket**: it has a quote at the decision time with 0.05 <= ask <= 0.95.
- **Bet**: n = floor($20 / ask) contracts at the ask (a $20 order, 1% of a $2,000 account). Fee = Kalshi's taker fee
  rounded up to the cent: ceil(100 x 0.07 x n x ask x (1 - ask)) / 100 (Kalshi fee schedule; the API lists these
  series as fee_type "quadratic", multiplier 1). Cost = n x ask + fee. Payout = n if the bracket wins, else 0.
  Return = payout / cost - 1. Edge = p - ask - fee / n.
- **The rule**: at the decision time, among tradable brackets take the one with the largest edge; bet if its edge
  > X. At most one bet a city-day per rule.
- **Score**: net return per dollar staked = total profit / total cost (all bets the same $20 order).

## 4. Costs, fixed now

Kalshi: the fee above on every entry, none at settlement (Kalshi charges none); the real ask, so the spread is
paid. Fill assumed at the ask for a $20 order (checked against today's books in the capacity section). Money is
tied up under a day; no interest. Polymarket (T5): fill = the mid from `prices-history` + a half-spread, the median
half-spread of today's live books of the same US weather markets in 4 price groups (mid < 0.10, 0.10-0.30, 0.30-0.70,
> 0.70), measured once from Gamma's best bid/ask; fee = n x 0.01 x p x (1 - p) (Polymarket fee page, weather rate
0.01; applied to all dates, which is conservative where weather was fee-free).

## 5. Time split and samples

- **Split**: 2/3 of all 13,046 Kalshi city-days settle by May 16, 2026. Fit = dates up to May 15, 2026; test = May
  16 - Nov 29, 2026 (4,348 city-days), scored once.
- **Fit sample**: quotes for a random 1,000 fit city-days (seed 20261130, uniform over the fit period), to choose X
  and show fit calibration. (Every fit market would take ~14 hours of downloading at one request a second.)
- **Test**: every test city-day, downloaded in a seeded random order. If the download is not done 9 hours after it
  starts, the test is scored on the random subset done by then (stated in the results).
- **Polymarket (T5)**: a random 150 fit city-days (Dec 2025 - May 15, 2026; NYC from Feb 2025) and 250 test
  city-days (May 16 - Nov 29, 2026), seed 20261130.

## 6. The frozen tests (k = 5)

| # | Venue | Cities | Decision | X |
|---|---|---|---|---|
| T1 | Kalshi | all 24 | 10:00 local on D | fitted |
| T2 | Kalshi | all 24 | 18:00 local on D-1 | fitted |
| T3 | Kalshi | top 3 by fit-period volume: NYC, Los Angeles, Chicago | 10:00 local on D | fitted |
| T4 | Kalshi | all 24 | 10:00 local on D | fixed 0.05 |
| T5 | Polymarket | 10 US cities | 10:00 local on D | fitted |

**X fitted**: from {0, 0.02, 0.05, 0.10, 0.15, 0.20}, the X with the best fit-sample net return per dollar among
those with >= 100 fit bets (T3 and T5: >= 50); ties go to the smaller X; if none qualifies, 0.05. Chosen and
committed before any test quote is read.

Not tests (no bar): the **climatology placebo** (T1's rule with the climatology forecast, X fitted the same way: if
the market is any good it should lose; if it "wins", something is wrong with the method), and the **no-fee**
and **gross** lines.

## 7. Nulls and the bar

- **Bootstrap**: test bets grouped by week (Monday-Sunday of D); 10,000 resamples of weeks with replacement;
  P = share of resamples with total return <= 0.
- **Null 1, same event**: for every rule bet, a random tradable bracket of the same city-day at the same time,
  bought the same way. 2,000 such portfolios; the uncentred position = share with return >= the rule's.
- **Null 2, same price**: for every rule bet, a random tradable bracket from any test city-day at the same decision
  time with an ask within 2 cents of the rule's ask. 2,000 portfolios; share with return >= the rule's.
- **A test passes only if**: net return per dollar > 0, bootstrap P < 0.05 / 5 = 0.01, both null shares < 0.01,
  and at least 50 test bets. Anything that passes still needs a forward paper test before any money.

## 8. What gets reported

1. Calibration: on the test period (and the fit sample), all brackets at 10:00 on D: win rate by market mid-price
   bucket and by forecast-probability bucket; Brier score of the market mid, the NBM forecast and climatology.
2. Each test: bets, bets a week, win rate, average ask, net return per dollar (gross and no-fee beside), bootstrap
   P, both null shares, worst losing week, dollars on $2,000 at $20 a bet; the placebo the same way.
3. Capacity: Kalshi volume traded in the chosen bracket that day and in the decision hour (from candles); the size
   resting at the best ask in a snapshot of today's books (Kalshi `/markets/{ticker}/orderbook`, once).
4. The comparison with holding SPY, BTC and SOL over the test window, staking SOL (~5% a year) and the memecoin rule
   (~-5% a trade).
5. If something passes: a sketch of a forward paper test (propose only).

## 9. Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30 ~23:20 | 1. NBM run used: the NBS bulletin's cycles moved from 01/07/13/19 UTC to 00/06/12/18 UTC in early May 2026 (old-cycle rows end May 4). Day-of now uses the 07 UTC run of D, or the 06 UTC run after the move; the evening before, the 19 UTC run of D-1, or 18 UTC after. The fresher 12 UTC run is not used: it has almost no fit-period history to fit errors on. Error models pool the old and new run of each lead. | Found when the Jul-Dec 2026 downloads came back empty. Keeps the lead time the errors were fit on. | Yes: no market price read; only NBM row counts a month. |
| Dec 1 ~02:20 | 2. No change to any choice. The machine restarted at ~02:17 UTC and killed the quote download (2,672 of 5,348 city-days done, file intact); it was resumed from where it stopped, in self-ending chunks of 100 minutes. The 9-hour cap keeps its original end, Dec 1 07:32 UTC. | Logged for the record. | Yes: the test quotes are only scored once the download ends. |
