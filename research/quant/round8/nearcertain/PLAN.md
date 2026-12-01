# Near-certain contracts (buying 95-99 cent favourites near resolution): plan, written before any price was read

Written Dec 1, 2026 ~02:25 UTC (committed 02:27). Before writing it I read only API documentation (Polymarket Data API v2, Gamma,
Kalshi), and listed two days of Polymarket markets (2025-03-15 and 2026-05-10) to see field names, tags, fee
schedules and how the dates relate (endDate, closedTime, gameStartTime). The listing drops every price field on
receipt and seals the final outcomes in a separate file that nothing has read. No price, trade, order book or
outcome of any market has been read. (The machine restarted at ~02:17 UTC before any of this work began; nothing
was lost.) Later changes go in the Amendments table (section 12).

## 1. The question

Some traders buy prediction-market contracts at 95-99 cents shortly before they resolve, like a short bond: a small
gain most of the time, a total loss on the rare upset. On Polymarket (Kalshi as a descriptive cross-check), buying
the leading outcome at a **trade-confirmed** price of 95-99 cents within N days of the scheduled resolution and
holding to resolution: what is the realised win rate by price and category, the net return per dollar after fees,
and the annualised return on the money locked, against T-bills over the same days, on markets not used to choose N
or the band?

## 2. Data (public, keyless, about one request a second, User-Agent "research-script")

| Source | URL | Used for |
|---|---|---|
| Polymarket markets | `https://gamma-api.polymarket.com/markets` (closed, one scheduled-end day at a time) | the frame: titles, tags, dates, volume, token ids, fee schedule, final outcome (sealed) |
| Polymarket trades | `https://data-api.polymarket.com/v2/trades?condition=&side=BUY&filter_type=CASH&filter_amount=10` | every taker BUY of $10 or more, newest first, read back to 7 days before the scheduled end |
| Polymarket resolutions | `https://data-api.polymarket.com/v2/resolutions?condition=` (20 a request) | on-chain payouts, disputes |
| Polymarket fees | https://docs.polymarket.com/trading/fees and each market's `feeSchedule` | section 6 |
| Kalshi series, markets, trades | `https://api.elections.kalshi.com/trade-api/v2` (`/series`, `/historical/markets`, `/markets`, `/historical/trades`, `/markets/trades`) | cross-check (section 9); historical endpoints at one request every 5 s |
| T-bills | US Treasury daily bill rates CSV (`home.treasury.gov`, `daily_treasury_bill_rates`), 2024-2026 | 4-week bill, coupon-equivalent yield, by day (FRED refuses this network) |

Raw downloads go to the scratch folder (one new empty folder per source), are never committed, and are deleted at
the end. Scripts and small result files (each under ~1 MB) live in this folder.

**Filters, applied by script before any title is shown or saved** (common.py): drop every market whose question,
event title, rules text, tags, slug or group title mention pump.fun or memecoins (the round-8 cross-venue list),
crypto markets that don't name Bitcoin, Ethereum, Solana or XRP, and anything naming an AI model or its maker (that
list is stored ROT13-encoded, so no file carries the names). Nothing about the owner's bot is opened.

**Why trades:** round 8's cross-venue study "passed" on midpoints of empty books (P 0.0007) and failed on
trade-confirmed prices. Here every entry price is the execution price of a real taker BUY: someone actually bought
that outcome at that price, at that second. No midpoint, candle or price-history point is used for any price.

## 3. The frame and the sample

- **Markets:** Polymarket, closed, two outcomes, lifetime volume >= $10,000, scheduled end (Gamma `endDate`)
  2024-01-01 to 2026-11-25, after the filters. The Data API serves a market's trades for three years, which covers
  the frame.
- **Left out:** the intraday recurring price series (tags `Up or Down`, `5M`, `15M`, `1H`, `4H`): their outcome is
  a price print at a fixed second, so a 95-99 cent moment lasts seconds and is a race between bots, and in 2026
  they are about a third of all markets. Counted and reported, not scored.
- **Categories:** sports (tag Sports or Esports), politics (tags Politics, Elections, Geopolitics and the related
  tags in common.py), other (everything else: economics, crypto daily/weekly prices, weather, culture, mentions,
  science...).
- **Periods:** fit = resolved (Gamma `closedTime`) before 2025-12-01 00:00 UTC (23 months, about 2/3 of the
  history); test = resolved 2025-12-01 to 2026-11-30. The test period is scored once, after the fit choice
  (section 7) is committed.
- **Sample (fixed before any trade is read):** strata = scheduled-end month x category. Within a stratum, markets in
  random order (seed 20261201), at most 2 per Gamma event. Quotas: 50 a stratum in fit months, 100 in test months
  (a stratum with fewer takes all). Downloads go through the strata round-robin, fit months first, so stopping
  early still leaves a balanced sample. Budget: about 5,000 trade requests for the fit sample and 6,000 for the
  test sample (each ~2 hours at one a second); a market counts only once its trades are read completely back to
  its window (or to its first trade). Markets whose walk hits the cap of 20 pages before reaching the window's
  start are left out of that window and counted.

## 4. Definitions

- **Scheduled end S:** Gamma `endDate`, known in advance (for sports games it equals the game's start time; the
  result comes a few hours later). Never the actual close, which would use hindsight.
- **Window N (1 or 7 days):** trades at or after S - N days, until the market stops trading. A trade after S counts
  (the market may resolve later than scheduled; a trader could still buy).
- **A confirmation:** a taker BUY of $10 or more of one outcome token at execution price p. It proves that someone
  could buy that outcome at p at that second.
- **Entry for band B and window N:** the first confirmation in the window with p in B, for either token; that token
  is "the leader". Bands: low [0.95, 0.97), high [0.97, 0.99], and full [0.95, 0.99] (descriptive only). One entry
  per market per rule.
- **Cost a share:** c = p + Polymarket taker fee at that time (section 6). **Payout a share:** the token's final
  payout (1, 0, or 0.5 when the market is settled 50-50 or voided); from Gamma's final `outcomePrices`, checked
  against `/v2/resolutions` payouts. A market with no final payout is left out and listed. Disputed markets keep
  their final payout, and their lock runs to the final settlement.
- **Return:** r = payout / c - 1 on $1 staked. **Upset:** payout < c.
- **Days locked:** d = (Gamma `closedTime` - entry time) / 86,400, at least 1 hour. Sensitivity: + 1 day (claiming).
- **T-bill on the same money:** y = the 4-week bill's coupon-equivalent yield on the entry day (last value on or
  before it); it would earn y x d / 365 on $1.

## 5. What is measured

- **Calibration table (the descriptive core):** for each sampled market and each price bucket (90-95, 95-96, 96-97,
  97-98, 98-99, 99-99.9 cents), the first confirmation in that bucket within 7 days of S (at most one per market a
  bucket): count, mean price, share that won, Wilson 95% interval; by period and category. Also the 1-day window.
- **Upsets:** every losing entry of the five rules, with its title, category, price, date, payout, and whether it
  was disputed or 50-50; sorted by hand into kinds (comeback in play, late news, resolution or rules, other).
- **The rule's results** for each variant and period: entries, win rate, upsets, mean r, R (return per locked
  dollar-year), T, E = R - T, P, the fair-price null, capacity, the account runs, the worst week.

## 6. Costs (fixed now)

- **Price paid:** the confirmation's execution price. It was the best ask at that second, so the spread is already
  in it.
- **Polymarket taker fee:** rate x (p x (1 - p))^exponent per share, with the market's listed `feeSchedule` when
  `feesEnabled`, from its category's rollout (sports 2026-02-18, crypto 2026-03-06, everything else 2026-03-30;
  geopolitics never; nothing before). At 97 cents in sports (rate 0.03) this is about 0.09 cents a share.
- **Not counted:** deposits, withdrawals, gas, taxes; holding rewards and liquidity rewards.
- **Sensitivities (reported beside, not part of the bar):** (a) slippage: pay 0.5 cent more (at most 99.5);
  (b) a slow trader: enter at the first confirmation in the band at least 15 minutes after the rule's entry (no
  entry if none: the price left the band); (c) days locked + 1.

## 7. Variants (k = 5), the fit choice, the bar

| Variant | Band | Window |
|---|---|---|
| V1 | 95-97 cents | 1 day |
| V2 | 97-99 cents | 1 day |
| V3 | 95-97 cents | 7 days |
| V4 | 97-99 cents | 7 days |
| V5 | the fit period's best of V1-V4 | the same, in the fit period's best category only |

- **Fit choice:** the headline is the variant among V1-V4 with the highest fit-period E among those with >= 100 fit
  entries; V5 restricts it to the category (sports, politics, other) with the highest fit-period E for that
  variant among those with >= 100 fit entries. `fit_choice.json` is committed before the test period is scored.
- **R and T:** with $1 on each entry, R = sum(r_i) / sum(d_i / 365), T = sum(y_i x d_i / 365) / sum(d_i / 365),
  E = R - T. Every upset counts at its real payout.
- **P (trade level):** one-sided, the share of 10,000 resamples of whole ISO weeks (by entry time; seed 20261201)
  in which E <= 0.
- **P (portfolio level, because positions overlap in time):** with $1 on each entry, each week's profit (booked
  when paid) divided by that week's average dollars locked, minus that week's T-bill return on them; the mean over
  weeks with money locked; P = share of 10,000 moving-block bootstrap resamples (4-week blocks) with mean <= 0.
- **The bar:** a variant passes only if, on the test period, E > 0 with trade-level P < 0.05 / 5 = 0.01 **and** the
  portfolio-level mean > 0 with P < 0.01. Passing also needs at least 100 test entries.
- **Uncentred position (fair-price null):** each entry's outcome redrawn as a win with probability equal to the
  price paid (the market's own odds), 10,000 draws; the share of draws with E at least the observed E. It says how
  often fair prices alone would look this good.
- **Null 2, T-bills:** T above.
- **Sanity check, the other side:** at each entry, buy the other outcome at the confirmation closest in time within
  30 minutes (after it if there is one, else before); its win rate and mean return (expected: a large loss).

## 8. Capacity and money

- **Capacity of an entry:** dollars bought by takers on that token at or below the entry price within 30 minutes
  from the entry (including it): what was actually there to buy at that price.
- **Accounts ($700 and $2,000), test period:** entries in time order; each takes min(10% of current equity, the
  entry's capacity, free cash); the money comes back with the payout at `closedTime`; idle cash earns nothing.
  Final value against the same money in T-bills, utilisation, and the worst week. The sample holds only a slice
  of all markets, so a real trader would see more chances; the scaled-up ceiling (each entry's capacity x r x the
  inverse of its stratum's sampling share) is reported as a ceiling, not a forecast.

## 9. Kalshi cross-check (descriptive, no bar)

Kalshi series with lifetime volume >= 1,000,000 contracts (one `/series` request), not hourly or 15-minute: a
random 150 (seed 20261201), 50 each from sports, politics/elections, and the rest. Their settled binary markets
with volume >= 10,000 contracts and close time 2024-01-01 to 2026-11-25, at most 4 a series (random). S = the
market's `expected_expiration_time` (else `close_time`). Trades from S - 7 days to close (`/historical/trades` or
`/markets/trades` with `ticker`, `min_ts`). A confirmation is a trade whose taker bought that side (`taker_side`)
at that side's price; Kalshi's fee is 0.07 x P x (1 - P), rounded up to the cent on a 100-contract order. Payout
from `result`; lock to `settlement_ts` (else `close_time`). Reported: V1-V4 and the calibration table, fit and
test. Sample size decided by series count only; if Kalshi's limit makes it too slow, fewer series, decided before
any Kalshi price is read.

## 10. What gets reported

RESULTS.md: the answer in plain English; the calibration table by bucket and category; the upsets; the five
variants against the bar with the sensitivities, the nulls and the other side; capacity; the accounts; the worst
week; comparisons with T-bills, holding SPY/BTC/SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a
trade); what it takes in practice for $700-$2,000 (prediction markets are a form of betting; who may use each venue
in general terms only); honesty; limits; sources; rerun commands. If a variant passes, a sketch of a forward paper
test (proposed only).

## 11. Honesty notes fixed in advance

- A trade at p proves that p was available to that buyer; a second buyer may have paid more. The slippage and
  slow-trader sensitivities are the guards.
- The frame is markets with $10,000+ lifetime volume; the sample is stratified, not proportional (politics is
  over-weighted against its share of markets). Results are also shown weighted to the frame.
- Scheduled end dates are sometimes edited after the fact.
- Fees: each market's current listed schedule from its category's rollout date.

## 12. Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Dec 1 ~02:30 (committed 02:33) | Sample strata use the month of resolution (`closedTime`), the same clock as the fit/test split, instead of the scheduled-end month; markets that closed more than 7 days before their scheduled end are left out of the sample (counted): no trade of theirs can fall inside either window, so they would only use up requests. | Consistency with the period split; budget. | Yes: no trade, price or outcome had been read. |
| Dec 1 ~02:30 (committed 02:33) | Portfolio-level statistic: weekly profit booked in the week it is paid, minus the T-bill on the money locked that week, summed over weeks and divided by the money-years locked (a dollar-weighted mean of the weekly excess); moving blocks of 4 weeks as planned. | A plain mean of weekly ratios explodes in weeks with almost no money locked (one 1-hour position makes a week's ratio thousands of percent). | Yes: written and checked on synthetic markets only (selftest.py: fair prices give P 0.76-0.80; a 2-point edge gives P 0.000). |
| Dec 1 ~03:05 (committed 03:10) | **Consistency check on every entry and calibration point:** a confirmation in the band counts only if the market's previous confirmation, in an earlier second, already put that outcome at 90 cents or more (its own price, or 1 minus the other side's). The plan as first written is still run and shown ("as registered"); the bar is judged on the checked version. | Reading the 2024 fit markets showed lone fills at 99 cents into empty books, mostly at kick-off when market makers pull their quotes: "Will Romania win?" bought at 0.99 one minute into a game it was priced at 0.13 for (it lost), "Will Italy win?" at 0.99 against 0.28. Such a print is a market order sweeping an empty book, not the market's price; the rule "the leading outcome at 95-99 cents" means an outcome the market prices there. | No: after reading the 2024 part of the fit period (1,427 markets; the debug run as registered: V1-V4 mean net -1.3% to -3.1% a bet); before any test-period trade or outcome was downloaded. |
| Dec 1 ~03:05 (committed 03:10) | Added a descriptive "snapshot" calibration: at 1 and 7 days before the scheduled end, the leader's price at the last confirmation in the hour before, and how often it won (all prices from 50 cents). Not a test. | The "first trade in the band" table measures markets that move through the band (including on the way down); a snapshot shows how good a price is at a fixed moment, as round 5 did with midpoints. | No: after reading the 2024 fit markets; before any test-period data. |
| Dec 1 ~04:00 (committed 04:04) | No change to any rule. Fit choice committed 03:58 (V3 headline, V5 = V3 in politics). Noted: Gamma lists few $10,000+ markets scheduled to end Mar 5-25, 2026 (about 100 a day against about 1,500 on the days around them; not a download error), so the March 2026 strata are drawn mostly from the other days. The test sample was drawn in two parts (Dec 2025 - Jul 2026, then Aug - Nov 2026 once the listing ended); each stratum has its own seed, so this gives the same markets as one draw. The Kalshi cross-check (descriptive) was scored after the fit choice. A guard in the portfolio bootstrap leaves out resamples with no money locked (only possible in tiny samples; changes no fit number). | Record. | Yes for the test period: no test-period Polymarket trade or outcome had been read. |
