# Prediction markets: can a simple rule beat the price? The plan, fixed before any return was computed (Nov 30, 2026)

The owner asked what else could work after months found no edge in the memecoin rule, and is interested in "political
info". Prediction markets are where political knowledge is traded directly. The question: **are prediction-market
prices biased in a way a simple rule can profit from after fees, spreads and the time money is locked up?**

Written on Nov 30, 2026 (~00:00 UTC), before any calibration table or return was computed. What had been looked at:
endpoint shapes, request limits, how many markets exist per day at a few volume lines, which years have price
history, the fee page, and today's live order books' existence. No market's outcome was compared with its price.
Nothing below changes after scoring starts; anything added later is marked as added, with the reason.

Proposal only: no account, login, key, wallet, payment or trade. Public endpoints only, one request at a time,
a second or slower apart (two seconds for Kalshi).

## 1. Data

### Polymarket (the main venue)

- **Markets:** the public Gamma API, `https://gamma-api.polymarket.com/markets` (no key). Listed one UTC day at a
  time by scheduled end date, `closed=true`, lifetime volume `volume_num_min=10000`, opened at least a day before
  that day (`start_date_max`), with tags (`include_tag=true`). Script: `list_markets.py`.
- **Prices:** the public order-book API's price history, `https://clob.polymarket.com/prices-history`
  (`market=<token id>`, `startTs`, `endTs`, `fidelity=60`): one point an hour. It accepts at most 15 days a request,
  and returns nothing for markets from before the order book existed (late 2022), so the study starts with markets
  scheduled to end on or after **2023-01-01**. Two requests a market at most: [E-15 d, E] always, and
  [E-31 d, E-29 d] only if the market opened more than 30 days before E. Script: `fetch_history.py`.
- **Spreads:** a snapshot of today's live order books (best bid and best ask on Gamma's open markets, volume over
  $10,000, ending within 2-60 days), taken once. Script: `snapshot_spreads.py`.

### Kalshi (the cross-check)

Kalshi is a regulated venue whose public market data needs no key; its hourly candles carry the **real best bid and
ask**, so it checks both the calibration and the cost estimate. Its settled markets are too many to list by date
(over 30,000 a day), so whole series are sampled:

- `https://api.elections.kalshi.com/trade-api/v2/series` (all series), then for each sampled series its settled
  markets from `/historical/markets?series_ticker=` (settled before Kalshi's cutoff, Sep 30, 2026) and
  `/markets?series_ticker=&status=settled` (after it), and for each sampled market its hourly candles
  (`/historical/markets/{ticker}/candlesticks` or `/series/{s}/markets/{ticker}/candlesticks`).
- Series sample: drop series that run hourly, every 15 minutes or daily (their markets are never open a week
  ahead); group the rest as politics (Kalshi categories Politics, Elections, World), sports (Sports), crypto (Crypto)
  and other (the rest); draw 150 series a group at random (seed 20261130).
- Markets kept: binary, not a combination ("MVE") market, result yes or no, volume >= 10,000 contracts, open at
  least 2 days before the anchor, anchor between 2023-01-01 and 2026-11-25. At most 3 a Kalshi event and 6 a series,
  at random (same seed). Script: `fetch_kalshi.py`.
- Kalshi's anchor is the market's `close_time`. Kalshi moves that to the real close when a market closes early, so
  the Kalshi tables carry some hindsight for markets that can close early; this is a limit of the cross-check, and
  the main study uses Polymarket's scheduled end (below).

Manifold's public API is reachable too, but it is play money: not used.

## 2. Which markets

- **Line:** lifetime volume **>= $10,000** (Polymarket; Kalshi: 10,000 contracts). Below that, prices go stale and a
  trade would move them.
- Binary markets only (two outcomes), with order-book token ids, that resolved cleanly: one outcome's final price
  >= 0.99 and the other's <= 0.01. Others (cancelled, 50-50) are counted and left out.
- "YES" is the first outcome listed (Yes in a Yes/No market; the first team in "A vs B").
- **E** is the market's **scheduled end date** (`endDate`), which a trader knows in advance. A market counts at a
  moment t only if it was still trading then: t at or after its first price, and t before its actual close
  (`closedTime`) minus 1 hour. Measuring time back from the actual close instead would pick moments with hindsight
  (a "by date" market that hit early would be scored a week before the hit, which nobody could know).
- **Price at t:** the last hourly point at or before t, if within 3 hours of t; otherwise missing. The point is
  treated as the mid price.
- **Category** (first match): sports (tag Sports, or old field `category` Sports); politics (tags Politics,
  Elections, Geopolitics, World, or old categories US-current-affairs, Politics, Global Politics, Ukraine & Russia);
  crypto (tag Crypto, or old category Crypto / NFTs); other.
- **Sample** (seed 20261130): from each event at most 10 markets at random; then at random at most **120 markets a
  scheduled-end month** in the fit period and **400 a month** in the test period.

## 3. The time split

- **Fit:** markets scheduled to end 2023-01-01 to 2025-11-30.
- **Test (held out):** markets scheduled to end 2025-12-01 to 2026-11-25 (the last ~12 months).
- The scoring script runs on the fit period first. Its tables and the variant chosen for each rule
  (`fit_choice.json`) are committed before the test period is scored. The test period is then scored **once**.
  Calibration tables for the test period are made in that same single run.

## 4. The calibration measure

At three moments before the scheduled end, t = E - 30 days, E - 7 days, E - 1 day: every market trading then,
grouped by its YES price (0-5, 5-10, 10-20, 20-30, ..., 80-90, 90-95, 95-100 cents). For each group: markets, the
average price, the share that resolved YES, the gap (share minus price, in points) with a 90% interval (resampling
whole weeks of E), and the Brier score overall. By period and by category (category tables at 7 days).

## 5. The rules (5 families, 18 variants in all; k = 18)

Every rule buys one side of a market at a fixed moment and holds it to resolution (except rule 4), $100 a bet.

1. **Favourite** (4 variants): at t = E - 7 d or E - 1 d, if the higher-priced side costs >= 0.90 or >= 0.95, buy it.
2. **Bet against YES long shots** (2 variants): at t = E - 30 d or E - 7 d, if YES <= 0.05, buy NO.
3. **Follow the drift** (4 variants): at t = E - 7 d or E - 2 d, the YES move over the 7 days before t; if it rose
   >= 10 or >= 20 points, buy YES; if it fell that much, buy NO. Only if the side bought costs 0.10-0.90 at t.
4. **Fade a jump** (4 variants): scanning each hour from E - 14 d + 6 h to E - 1 d, the first hour t at which YES
   is >= 20 or >= 30 points above its low of the past 6 hours (or that far below its high), with YES between 0.10
   and 0.90 at t. Buy the other side an hour later (t + 1 h), sell it 6 or 24 hours after that; if the market
   resolves first, it settles at the payout. One bet a market.
5. **Favourite by category** (4 variants): rule 1's first variant (>= 0.90 at E - 7 d) within politics, sports,
   crypto, other.

Choosing in the fit period: for each family, the variant with the smallest fit-period P (at least 30 fit bets; a
tie goes to the higher return a year). Only those 5 are scored as the verdict on the test period; all 18 are shown.

## 6. Costs

- **Spread:** buying pays half the spread above the mid (selling, half below). Half-spread = the median from the
  live snapshot, by how close the price is to certain (min(p, 1-p): 0-2, 2-5, 5-10, 10-20, 20-35, 35-50 cents) and
  by lifetime volume ($10k-100k, $100k-1M, over $1M); a cell with under 20 markets uses its price group alone.
  Today's books are probably tighter than 2023-24's, so this flatters early years.
- **Fee:** Polymarket's taker fee today, `fee = shares x rate x p x (1 - p)` (docs.polymarket.com/trading/fees), on
  every buy and every sale before resolution; none at resolution. Rate by tags, first match: Sports 0.05; Elections
  0.05; Geopolitics 0; Politics 0.01; Crypto 0.01; Finance, Tech 0.05; Economy, Culture, Weather, Mentions 0.01;
  anything else 0.05. Applied to all years (most of these markets were fee-free when they traded; a no-fee line is
  shown as a sensitivity, not tested). Kalshi: its taker fee 0.07 x p x (1 - p) a contract, on real bid and ask.
- **Locked money:** a bet's money is locked from entry to the market's actual close (`closedTime`; rule 4: to the
  sale, or the close if earlier). It earns nothing meanwhile. Deposits, withdrawals and gas are left out (small).
- Net return of a bet = payout / (price paid + fee) - 1 (rule 4: sale proceeds less fee, over cost, minus 1).

## 7. What gets reported, per variant and period

Bets; mean net return a bet with a 90% interval; median; win rate; **return a year** = 365 x (sum of net returns)
/ (sum of days locked), i.e. what each dollar earns a year if it is always in a bet; the worst losing streak (bets
in entry order); the largest single loss and how many average wins it erases; by category and by calendar year;
the gross return (no costs) and the no-fee return beside it; and how many such bets a month the full listing holds
(the sample's count scaled up), to show how much money the rule could use.

## 8. The null and the bar

- **Null (the same entry at random times)** (amended, section 11): in every market of the period, 20 random hours
  between E - 14 d and E - 1 d when it was trading; at each, the rule's own entry decided only from what is known
  then (families 1, 2, 5: the same price filter; families 3, 4, whose trigger is the point: a coin-flip side priced
  0.10-0.90), held the same way. Reported: the null's mean and return a year, and the rule minus the null with a
  90% interval (weeks resampled jointly). It says whether the rule's moment or trigger adds anything.
- **P:** one-sided, the share of 10,000 resamples of whole weeks (by E) in which the mean net return is <= 0.
- **The bar:** a rule holds only if, **on the test period**, its fit-chosen variant has a mean net return above 0
  with **P < 0.05 / 18 = 0.0028**, on at least 30 bets. Anything else is "no edge shown". A rule that holds is
  still compared with staking SOL (~5% a year) and with the bot's memecoin rule (about -5% a trade).

## 9. Kalshi cross-check

The same calibration tables (fit and test periods) and the 5 fit-chosen variants, with Kalshi's real bid and ask
and fee, on both periods. Reported beside Polymarket; not part of the bar.

## 10. Honesty and limits fixed now

- k = 18 counts every variant. The fit period also shows all 18, so a reader can see what was chosen from.
- The sample is random but markets within an event, a night (an election) or a theme move together; resampling whole
  weeks is meant to cover that.
- Prices are hourly points of unknown construction (mid or last trade); hourly data can't see moves inside the
  hour; the fill is assumed at the mid plus today's half-spread at a $100 size.
- Nothing about the memecoin bot, its journal or its results is touched. No BOOST-rule outcome is read.

## 11. Amendments

| When (UTC) | What | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30 ~00:15 | The null (section 8): it no longer buys the side the rule chose at random hours; it applies the rule's own entry at random hours in all the period's markets, deciding the side only from what is known then (families 3-4: a coin-flip side). | The planned null bought the rule's side mostly at hours *before* the rule's moment, which is hindsight (a side that later rose looks cheap earlier). On synthetic data with fair prices it put the drift rule's null at +31% a bet. | Yes: found on synthetic data; no real price had been read. |
| Nov 30 ~00:15 | The sample is drawn only from markets trading at one of the study's moments (30 days before E, or in the last 14 days before E). | A market closed before every moment can't be scored; dropping it before the monthly caps keeps the caps for markets that count. Uses close times only, no outcome. | Yes. |
| Nov 30 ~00:15 | Added, descriptive only: each variant's result by entry price (under 0.10, 0.10-0.50, 0.50-0.90, 0.90-0.95, 0.95-0.98, 0.98 and up). | To show where in the price range a result comes from. Not a variant, not tested. | Yes. |
| Nov 30 ~00:15 | Header time corrected (~00:30 to ~00:00 UTC). | Typo. | Yes. |
| Nov 30 ~00:40 | The listing splits a crowded day into volume bands; the live-book snapshot lists one end-day at a time. The sampler draws each event's and each month's random picks from its own seeded generator. | Mechanics: the API refuses offsets past 2,000 (Dec 31, 2025 alone had over 2,100 markets), which stopped the listing. Per-key seeds let a month's draw not depend on the rest of the listing: the fit period's histories began downloading before the listing finished; 84 of its 3,198 picks changed when the last months arrived, and the final sample is the one used. | Yes. |
| Nov 30 ~02:10 | After the fit run, before the test run, two descriptive checks were added; neither is part of the bar and the fit choice is unchanged (checked): (1) all 18 variants re-scored with mids of exactly 0.500 treated as missing; (2) for bets held to resolution, the share of bets lost, with an exact 95% upper bound, beside the share at which the bet breaks even. A return a year below -100% is shown as "below -100". | (1) The fit data showed 271 of 2,547 markets at a mid of exactly 0.500 one day out (17 of 1,701 at seven days), and 267 of the 776 big-jump triggers had a 0.500 mid in their window: the midpoint of an empty book, not a price, so some "jumps" aren't news. (2) Favourite bets lose rarely; where a sample had no loss, the week bootstrap gave P < 0.0001, which overstates the evidence. | Fit data read; no test-period price read. |
| Nov 30 ~01:45 | Kalshi details, fixed before any Kalshi outcome was read: a quote is the last hourly candle within 24 hours; a mid exists when the ask is above the bid by at most 10 cents (a missing bid counts as 0); no null or by-year split on Kalshi. | The plan left them open. Candles came about hourly (median gap 1 h, 90th percentile 2 h). | Yes. |
| Nov 30 ~03:55 | Kalshi: no trade when nobody is selling (a YES ask of 1.00, or a bid of 0 for a NO). | Found after the first Kalshi run: it had "bought" at 100 cents, booking 0% bets that couldn't happen (half the favourite bets; 38-52% shown as won). First run's test-period favourite rule: 162 bets, +0.4% a bet, P 0.255; after the fix: 80 bets, +0.8%, P 0.262. Kalshi is the cross-check, not the bar. | No: after the first Kalshi run (the Polymarket test had already been scored once). |
