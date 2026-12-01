# Binance's warning notices (delistings, Monitoring Tags): the results (Dec 1, 2026)

## The answer

1. **No money-making rule.** Shorting a coin after Binance says it will delist it: the typical short made **+22%**
   (median), but **12 of 75 shorts were wiped out** by squeezes (coins that jumped +126% to +2,298% after the notice,
   e.g. ALPACA in April 2025). So the average was only **+4.7% a trade** in Dec 2023 - Oct 2026, not reliable (P 0.25;
   the bar was 0.01). $2,000 per notice lost **$920** in total over 24 notices. Shorting after a Monitoring Tag lost
   **-2.9%** a trade (90 trades); buying after a tag was removed lost **-24%** (8 trades).
2. **For someone already holding the coin, one rule passed the strict test: sell within the hour.** Waiting until
   the delisting date lost a further **42% on average (median 52%)**, in **90% of 114 cases** (Dec 2023 - Oct 2026).
   It held in 2019 - 2023 too: **31%** (73 cases). The rare exception hurts: ALPACA went up 5x before its delisting.
3. **Not a one-second race (unlike listings).** One minute after the notice only about a tenth of the fall to the
   delisting date has happened; after one hour about 40%. The coin keeps sliding: a median **-65%** by the last hour
   of trading on Binance, and it stays down a month later.
4. **A Monitoring Tag is a real warning:** 80% of tagged coins fell over the next 30 days (median **-23%**, against
   **-7%** for the same coins on random days). But shorting them failed: squeezes (15 of 90 wiped out), funding paid
   by shorts (**-5.9%** a trade), and many futures were closed early.
5. **Against our other options** (Dec 2023 - Oct 2026, $2,000): BTC became **$4,011**, SOL **$3,198**, T-bills
   **$2,268**, a steady 5% a year (SOL staking) **$2,306**. The memecoin rule loses about **-5% a trade**.

**What it means for the owner.** Binance's delisting notice is bad news that sinks in slowly, over days, not
seconds. That sounds like easy money for a short seller, but in 2025 - 2026 these dying coins became targets for
squeezes: a few shorts lose everything, and that wipes out the many small wins. There is nothing here for the bot.
The useful part is a rule of thumb for your own coins: **if Binance announces it will delist a coin you hold, sell it
within the hour; don't wait for the date.** If Binance puts a Monitoring Tag on a coin you hold, expect it to keep
falling.

**Next action for you: none.** (The one rule that passed only protects coins you already hold; it doesn't make
money by itself. A forward paper test is sketched below, as a proposal only.)

## How it was done

- **Events** (events.csv, hand-checked from Binance's own announcements, fixed before any price was read): 187 coin
  delistings ("Binance Will Delist ...", 50 notices, 2019 - Oct 2026), 157 warning tags added (Monitoring Tag from
  Oct 2023; before it, moves of trading coins "into the Innovation Zone", 2020 and 2023), 8 Monitoring Tags removed,
  26 Seed Tags removed (reported only). T = Binance's own release time in ms (a public news feed received the same
  posts a median 3.3 s later, never earlier).
- **Prices:** Binance spot hourly and minute candles while Binance traded the coin, then Gate's trade files
  (chain-linked, same-token check); for shorts the coin's perpetual future on Binance, else Bybit, else Gate, with its
  real funding. No perpetual at the entry: "not tradeable".
- **Costs:** fees (spot 0.10%, futures 0.05% a side) plus slippage by the coin's daily volume (0.05% - 0.50% a side),
  doubled after a delisting notice; funding; a short with 1x margin is liquidated (-100%) if the price rises +90%.
- **Five rules fixed in advance (k = 5):** V1 short at +1 h, cover at the delisting time; V2 the same from the next
  day's close; V3 short at +1 h after a Monitoring Tag, hold 30 days; V4 buy at +1 h after a tag removal, hold 30
  days; V5 the holder: sell at +1 h instead of in the last hour before delisting.
- **The bar (holdout Dec 2023 - Oct 2026, scored once):** at least 20 trades; mean net > 0 with P < 0.01 (block
  bootstrap over months); better than the same coins on random days (P_null < 0.01, the share of random-day
  portfolios at least as good); better than T-bills; positive without the best trade; positive in the fit period
  (2019 - Nov 2023) where it had 10+ trades. Plus a depth check added after the fit look (stricter only).

## Results

### The five rules

| Rule | Period | Trades | Mean net | Median | Wins | Worst | P (boot) | Same coins, random days | P_null (uncentred) | Lift | Funding | Costs | Liquidated | Closed early (futures delisted) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 short after delisting notice, +1 h to delisting | fit | 7 | +20.6% | +19.9% | 100% | +9% | 0.000 | -0.4% | 0.000 | +20.9% | -1.7% | 1.9% | 0 | 1 |
| | holdout | 75 | **+4.7%** | +22.0% | 69% | -100% | **0.247** | +2.0% | 0.131 | +2.6% | -4.1% | 1.0% | **12** | 54 |
| V2 the same from the next day's close | fit | 6 | +11.6% | +12.0% | 100% | +3% | 0.000 | -0.4% | 0.003 | +12.0% | -0.9% | 1.8% | 0 | 1 |
| | holdout | 75 | **+5.1%** | +16.5% | 69% | -100% | **0.160** | +1.6% | 0.045 | +3.6% | -2.0% | 1.0% | **8** | 54 |
| V3 short after a Monitoring Tag, 30 days | fit | 12 | +18.7% | +23.0% | 92% | -24% | 0.152 | +0.6% | 0.015 | +17.7% | -0.5% | 0.5% | 0 | 0 |
| | holdout | 90 | **-2.9%** | +11.6% | 63% | -100% | 0.672 | +6.5% | 1.000 | -10.1% | -5.9% | 0.6% | **15** | 13 |
| V4 buy after a tag removal, 30 days | holdout | 8 | **-23.6%** | -19.5% | 12% | -58% | 0.969 | +5.0% | 0.996 | -28.6% | - | 0.8% | - | - |
| V5 holder: sell at +1 h vs in the last hour (loss avoided) | fit | 73 | +31.0% | +27.9% | 96% | -12% | 0.000 | +0.1% | 0.000 | +30.8% | - | - | - | - |
| | holdout | 114 | **+42.4%** | +52.3% | 90% | -402% | **0.000** | +2.8% | **0.000** | +39.6% | - | - | - | - |

"Same coins, random days" = the same trade on the same coin from 50 random days 10 - 180 days before the notice.
"Lift" = the rule minus that. A short's net can be better than its gross average because a 1x short can lose at most
its margin (-100%), while the price can rise 20x.

**Verdicts:** V1 **no** (P 0.25; vs random days P 0.13). V2 **no** (P 0.16). V3 **no** (loses; worse than random
days). V4 **no** (8 trades, loses). V5 **PASS** (every condition: 114 trades, P < 0.0001, beats random days with
P_null < 0.0001, beats T-bills, positive without the best trade, positive in the fit period; the depth check also
holds: 104 trades on coins trading $200,000+ a day, +43.3%).

**Depth check** (trades whose venue traded at least $200,000 a day the week before): V1 holdout 73 trades, +4.0%
(P 0.29); V2 73, +4.7% (P 0.18); V3 87, -2.8%; V4 8, -23.6%; V5 104, +43.3% (P 0.000). In the fit, most delisting
shorts were on thin Gate futures ($3,000 - $800,000 a day): only 3 of 7 pass the check.

**Stress (slippage doubled again):** V1 +3.9%, V2 +4.3%, V3 -3.3% (holdout). V5 has no cost difference.

**By year (mean net, trades):** V1: 2024 +7.8% (17), 2025 **-5.8%** (24), 2026 +10.5% (34). V3: 2024 +11.7% (15),
2025 -1.9% (26), 2026 -7.9% (49). V5: 2019 +23.7%, 2020 +17.1%, 2021 +24.6%, 2022 +34.6%, 2023 +42.8%, 2024 +39.6%,
2025 +31.1%, 2026 +53.0%: every year.

### The worst squeezes (highest rise against a short during the hold)

| Rule | Coin, notice date | Highest rise against the short | Result |
|---|---|---|---|
| V1 | ALPACA, 2025-04-24 (delisting) | **+2,298%** | -100% (liquidated) |
| V1 | HIFI, 2025-09-03 (delisting) | +988% | -100% |
| V1 | HFT, 2026-08-03 (delisting) | +481% | -100% |
| V1 | BAKE, 2025-09-03 (delisting) | +213% | -100% |
| V1 | A2Z, 2026-03-18 (delisting) | +126% | -100% |
| V3 | DEGO, 2026-03-06 (Monitoring Tag) | +440% | -100% |
| V3 | BSW, 2025-04-03 (Monitoring Tag) | +240% | -100% |
| V3 | EPIC, 2026-05-22 / COS, 2026-03-06 / AVA, 2026-09-04 | +219% / +157% / +92% | -100% each |

In the fit (2019 - 2023) the worst rise was +84% (BTS): squeezes on dying coins are a 2025 - 2026 thing.

### How many were tradeable (a perpetual trading at the entry, same token, traded a day before)

| | Fit (2019 - Nov 2023) | Holdout (Dec 2023 - Oct 2026) |
|---|---|---|
| Delisting shorts (V1) | 7 of 73 (Gate 6, Binance 1) | 75 of 114 (Binance 64, Bybit 8, Gate 3) |
| Of those closed early because the future itself was delisted first | 1 | 54 |
| Monitoring Tag shorts (V3) | 12 of 29 | 90 of 128 (Binance 80, Bybit 8, Gate 2) |
| Shorts with no funding record (Bybit; charged 0.3% a day), V1 / V3 | 0 / 1 | 7 / 3 |

### The average path (spot, from the last minute before the notice; mean / median; random-day null mean)

| Event, period | n | -7 d | +1 min | +5 min | +60 min | next day's close | last hour before delisting | +7 d | +30 d |
|---|---|---|---|---|---|---|---|---|---|
| Delisting, fit | 73 | -1.2% / -3.2% (null +3.8%) | -2.5% / -0.7% | -8.5% / -4.7% | -23.0% / -20.5% | -35.0% / -35.8% | -45.7% / -45.5% | -44.1% / -44.1% (null -0.5%) | -46.2% / -54.2% (null -2.8%) |
| Delisting, holdout | 114 | +9.5% / +4.7% (null +3.4%) | -7.1% / -5.2% | -13.1% / -13.3% | -19.5% / -19.2% | -22.9% / -26.8% | **-48.9% / -64.5%** | -24.9% / -41.3% (null -1.6%) | -49.7% / -63.5% (null -7.5%) |
| Monitoring Tag added, fit | 29 | +15.1% / +11.5% (null +3.0%) | -0.1% / 0.0% | -0.1% / 0.0% | -1.1% / -0.9% | -12.6% / -10.5% | | -10.6% / -8.9% (null +9.1%) | -16.8% / -22.6% (null +2.9%) |
| Monitoring Tag added, holdout | 128 | +6.7% / +2.2% (null +2.9%) | -3.6% / -3.0% | -5.5% / -4.6% | -9.3% / -8.1% | -13.6% / -13.9% | | -15.9% / -19.1% (null -1.6%) | **-18.2% / -22.7%** (null -6.6%) |
| Monitoring Tag removed | 8 | -6.7% / -10.2% | +8.5% / +8.9% | +7.6% / +4.2% | +12.8% / +6.9% | -1.4% / +4.8% | | +0.4% / -2.4% | -15.1% / -15.3% (null +10.6%) |
| Seed Tag removed (reported only) | 26 | +2.0% / -0.4% | +0.1% / 0.0% | 0.0% / 0.0% | +0.1% / 0.0% | -0.7% / 0.0% | | -1.3% / -2.8% | -3.8% / -11.9% (null +1.4%) |

The mean is pulled up by a few squeezed coins (2025: mean +7 d +1.4% while the median was -41%).

Delistings by year (mean / median): +60 min, last hour before delisting, +30 d:

| Year | n | +60 min | last hour | +30 d |
|---|---|---|---|---|
| 2019 | 6 | -11.7% / -12.3% | -36.7% / -43.0% | -22.1% / -22.1% |
| 2020 | 8 | -20.5% / -19.1% | -33.2% / -37.7% | -32.9% / -24.7% |
| 2021 | 19 | -28.1% / -24.4% | -44.1% / -45.7% | -28.0% / -57.6% |
| 2022 | 24 | -15.5% / -15.7% | -43.4% / -50.4% | -46.7% / -54.7% |
| 2023 | 16 | -33.5% / -28.4% | -60.7% / -59.6% | -63.0% / -59.5% |
| 2024 | 31 | -26.4% / -27.4% | -53.2% / -59.3% | -55.8% / -69.0% |
| 2025 | 36 | -16.7% / -17.6% | -29.8% / -54.5% | -24.3% / -58.6% |
| 2026 | 47 | -17.1% / -16.9% | -60.6% / -68.0% | -64.7% / -65.4% |

### A race? (share of the move to the last hour before delisting already done; ratio of means)

| | +1 min | +5 min | +15 min | +60 min | next day's close |
|---|---|---|---|---|---|
| Fit (73) | 6% | 19% | 32% | 50% | 77% |
| Holdout (114) | 14% | 27% | 29% | 40% | 47% |

So no: most of the fall comes over the following days. A follower is not too late; the problem is the squeezes.

### The holder's lesson: selling at different delays vs selling in the last hour (holdout, 114 coins)

| Sell at | Loss avoided, mean | median | Share of coins where selling then was better |
|---|---|---|---|
| +1 minute | +44.4% | +60.4% | 94% |
| +5 minutes | +41.8% | +57.8% | 92% |
| +1 hour (V5) | +42.4% | +52.3% | 90% |
| the next day's close | +41.2% | +48.0% | 89% |

On $2,000 held (split across a notice's coins), selling at +1 hour instead of waiting kept **$848 per notice** on
average (25 notices, Dec 2023 - Oct 2026).

### Reported only, never tested: other delays and exits for shorts (mean net; trades; liquidations)

| Event, delay, exit | Fit | Holdout |
|---|---|---|
| Delisting, 5 min, at delisting | +31.4% (7) | +11.6% (75, 8 liq.) |
| Delisting, 5 min, 7 days | +28.6% (7) | +14.7% (75, 5 liq.) |
| Delisting, 5 min, 30 days | +36.4% (7) | +10.1% (75, 10 liq.) |
| Delisting, 1 h, 7 days | +17.1% (7) | +7.9% (75, 9 liq.) |
| Delisting, 1 h, 30 days | +27.9% (7) | +2.9% (75, 14 liq.) |
| Delisting, next close, 7 days | +13.3% (6) | +4.4% (75, 7 liq.) |
| Delisting, next close, 30 days | +23.8% (6) | +3.6% (75, 10 liq.) |
| Tag, 5 min, 7 days | +9.2% (13) | +9.0% (90, 3 liq.) |
| Tag, 5 min, 30 days | +17.4% (13) | +0.0% (90, 12 liq.) |
| Tag, 1 h, 7 days | +8.8% (12) | +5.9% (90, 3 liq.) |
| Tag, next close, 7 days | -2.7% (11) | -1.2% (90, 5 liq.) |
| Tag, next close, 30 days | +17.7% (11) | -4.6% (90, 15 liq.) |

These cells were never tested against the bar; the best-looking ones (shorting 5 minutes after the notice) are picked
after the fact and would need their own fresh test. Their gross averages are negative (-26% to -31%: a few coins
rose 10-20x); only the 1x margin limit keeps the net positive, and 5 - 10 of 75 were still wiped out.

## Against holding BTC/SOL, staking, T-bills and the memecoin rule (Dec 1, 2023 - Oct 31, 2026, $2,000)

| Choice | End value |
|---|---|
| Hold BTC | $4,011 |
| Hold SOL | $3,198 |
| Steady 5% a year (SOL staking's rate, ignoring SOL's price) | $2,306 |
| 13-week T-bills | $2,268 |
| V1: short every delisting with $2,000 a notice (split over its coins), one notice at a time | -$920 in total over 24 notices |
| V3: short every Monitoring Tag, same way | +$863 in total over 23 notices (but -2.9% a trade, 15 wipe-outs) |
| The memecoin rule | about -5% a trade |

## What it would take in practice ($700 - $2,000, no country assumed)

- **Shorting** needs a futures account on an exchange that offers the coin's perpetual (many countries don't allow
  crypto futures for retail), margin, and watching for liquidation. With $2,000 split over 3 - 6 coins a notice, each
  short is $300 - $700; a 1x short is wiped out by a +90% squeeze, which happened to 12 of 75 delisting shorts. The
  futures exchange often delists the perpetual days before the spot delisting (54 of 75), closing the trade early.
  Funding cost shorts 4% a trade on average.
- **The holder rule** needs nothing: a notification of Binance's delisting announcements (about 25 notices and 114
  coins in 35 months) and the discipline to sell within the hour.

## A forward paper test (proposal only; nothing built)

For the holder rule (V5), the only pass:
- Record for every new Binance "Will Delist" notice: the release time, each coin, Binance's spot price 1 hour after,
  the price in the last hour before trading stops, and the price on another exchange 30 days later.
- Duration: until 20 new coins are recorded (about 6 months at the 2024 - 2026 pace).
- Bar: mean "loss avoided" > 0 with P < 0.05 (bootstrap over notices) and selling better in at least 70% of coins.
- It cannot make money on its own; it only tells a holder when to sell.

**Risk warning on shorting:** a short's loss has no ceiling. Dying coins with small floats get squeezed: ALPACA rose
+2,298% within days of its delisting notice. Funding can cost several percent a week, the exchange can close the
future at a price you don't choose, and thin books make the exit price worse than any model. None of the short rules
passed.

## Honesty

- **Tested:** exactly the 5 frozen rules (k = 5). One rule passed (V5, the holder's rule). Also reported, never
  tested: 15 delay x exit cells for shorts, the depth check, the stress line, Seed Tag removals.
- **What was seen when:** the plan (commit 998fa42) before any price; three mechanics amendments before any scoring
  (same-token check on futures, BTC-pair pricing, fall back to the coin's other pairs); the fit stage scored and read;
  then a depth check added (stricter only) before the holdout; the holdout scored once (commit a24297c). Nothing was
  changed after the holdout was read.
- **The fit misled:** 7 delisting shorts in 2019 - 2023, all winners (+20.6%). In 2024 - 2026, with 75 shorts, the
  squeezes appeared. A small fit sample looked like a sure thing.
- **Blinding:** 1 event excluded by the pump.fun rule (ACT, Monitoring Tag 2026-06-18); no event on or after
  2026-10-17 involves a pump.fun token; the 8 events of 2026-11-20 (after the holdout) were never priced. Nothing
  about the owner's bot was opened. No exposure to log.

## Exclusions (events_excluded.csv, 28 rows)

| Reason | Rows |
|---|---|
| Stablecoin, fiat or pegged token (VAI, IDRT, SUSD, RENBTC, AEUR, XAUT, USDP notice; ZAR pairs; EEA stablecoin pairs) | 10 |
| Before 2019 (the 2018 delisting) | 4 |
| Listings with a Seed Tag (not a change for a trading coin) | 3 |
| Updates of earlier delistings / futures notices | 5 |
| Token migrations (COVER-old 2020, MCO 2020) | 2 |
| Tag introduction and a policy page (no coin) | 2 |
| Four coins moved out of the Innovation Zone where they were placed at listing | 1 |
| **Blinding: pump.fun token (ACT)** | **1** |

Plus 8 events after the holdout (2026-11-20), never fetched.

## Limits

- Binance's announcement list no longer shows some 2019 - 2020 delistings; 5 were recovered from a public news feed.
  The fit period has few perpetuals (7 delisting shorts), so its check was weak.
- Fills at the next trade's price on 1-minute and 1-hour candles; slippage by volume tiers; a $2,000 order was not
  checked against order books. Thin Gate futures in the fit (depth check above).
- Liquidation modelled simply (1x margin, +90% rise on the hourly high = -100%); higher leverage would be worse.
  Binance's settlement price for a delisted future is approximated by its last hourly close.
- Funding: Binance's and Gate's archives (Gate's rate taken each 8 hours: a contract on faster funding is
  undercounted); Bybit has no keyless archive (0.3% a day charged: 7 V1, 7 V2 and 4 V3 trades); November 2026
  funding filled from the trade's own known funding.
- 2019 - 2021 coins traded against BTC on Binance: their minute moves are in BTC terms.
- Margin borrowing (another way to short) was not modelled.
- Delisting time from the notice (one later notice moved GFT's date earlier and was used).

## Sources (all public and keyless; generic User-Agent, about one request a second)

- Binance CMS article list and detail API: https://www.binance.com/bapi/composite/v1/public/cms/article/list/query
  (catalogs 161 "Delisting" and 49 "Latest Binance News") and .../cms/article/detail/query?articleCode=...
- Tree of Alpha news history: https://news.treeofalpha.com/api/history?source=Binance%20EN (arrival times only; its
  price fields were dropped by the download script before anything was written).
- Binance public data: https://data.binance.vision/ (spot 1h/1m/1d candles; USD-M perpetual 1h/1m candles and
  funding files) and its folder list https://s3-ap-northeast-1.amazonaws.com/data.binance.vision
- Gate public data: https://download.gatedata.org/ (spot deals, USDT-futures trades and funding monthly files) and
  https://api.gateio.ws/api/v4/futures/usdt/contracts/{contract} (contract size).
- Bybit public data: https://public.bybit.com/trading/ (USDT perpetual daily trade files).
- US Treasury daily bill rates (13 weeks):
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/

## Files and rerun

All in research/quant/round8/delist/ (raw downloads lived in a scratch folder and were deleted):

| File | What |
|---|---|
| PLAN.md | the plan, fixed before any price, with the Amendments table |
| fetch_announcements.py, get.py, bodies.py | the announcement lists, bodies and feed times |
| candidates.py -> candidates.csv | candidate warning posts (titles, times, feed lag) |
| events.py -> events.csv, events_excluded.csv | the hand-checked event table and every exclusion with its reason |
| universe.py -> universe.csv | which venues list each coin (file lists only) |
| fetch_prices.py -> fetch_log.csv | prices per event (spot home series, minute series, perpetuals, funding) |
| fetch_misc.py, bench.py -> bench.json | T-bills, BTC/SOL comparison |
| score.py -> results_fit.json, results.json, events_scored.csv, paths.csv | the scoring |
| report.py | the result tables (markdown) |

Rerun (S = a scratch folder; run Python with -I):

```
python -I fetch_announcements.py --out $S/cms_lists
python -I fetch_announcements.py --toa --out $S/toa
python -I candidates.py --lists $S/cms_lists --toa $S/toa --out candidates.csv
python -I fetch_announcements.py --out $S/cms_bodies --details <file of article codes from candidates.csv>
python -I events.py --bodies $S/cms_bodies
python -I universe.py
python -I fetch_prices.py --work $S/work --store $S/store
python -I fetch_misc.py --work $S/work_misc --store $S/store_misc
python -I score.py --stage fit --store $S/store --misc $S/store_misc
python -I score.py --stage all --store $S/store --misc $S/store_misc
python -I report.py results.json
python -I bench.py --misc $S/store_misc
```
