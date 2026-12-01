# Shorting new Binance listings on the perpetual: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** New Binance spot listings, bought about an hour in and held a week, lost a median 24% in Dec 2023 -
Oct 2026 (round 6, `research/quant/round6/altmom/`). Can that slow bleed be captured by **shorting the coin's
Binance USD-M perpetual** at a fixed time after its spot listing, at 1x, held 7 or 30 days, after fees, slippage,
funding and squeezes? Does it beat (a) zero, (b) T-bills, and (c) shorting random established coins on the same
days with the same rule, on listings not used to choose the rule?

Written Nov 30, 2026, ~23:15 UTC, before any price, volume or funding rate was downloaded. What had been looked at:
data.binance.vision's file names (which USD-M perpetuals exist and the months of their funding files), round 6's
listing list (symbol and first day only), round 7's DefiLlama-to-Binance name map (`round7/unlocks/universe.csv`),
the RESULTS.md files of round 6 (altmom) and round 7 (unlocks, listings) and the "answer" sections of round 8. So
the **direction** of new listings' spot returns in both periods is already known to me (round 6: day-2 close, held
7 days, mean -8.7% in the scored years; fit years also negative against BTC), and so is round 7's finding that
coins with heavy vesting lag. What is not known: perp prices, funding, squeezes, and how random shorts did. This
is a limit of the "held-out" years and is said again in RESULTS.md.

Proposal only: no account, login, key, wallet, payment or trade. Public keyless sources, about one request a
second, User-Agent "research-script". Nothing about pump.fun tokens or the owner's bot is opened.

## 1. Data

| What | Source |
|---|---|
| Listings | Round 6's list of new Binance spot listings: the coin's first Binance day D is its USDT pair's first day; renames, swaps and redenominations already removed (`round6/altmom/renames.json`). 2019-2026-10-16. Only the symbol and day columns of its `listing_trades_*.csv` are used. It is complete for USDT spot listings up to Oct 16, 2026, so no extension from Binance's announcements is needed. |
| Perpetual prices | data.binance.vision USD-M monthly zips: `futures/um/monthly/klines/<SYM>/1d/` (daily open, high, low, close, quote volume). Perp symbol = the base + USDT, or with a 1000 / 1000000 / 1M / 10000 prefix (price multiplier). |
| Funding | data.binance.vision `futures/um/monthly/fundingRate/<SYM>/` (every settlement, any interval). There are no daily funding files and November 2026's monthly file does not exist yet, so **funding ends Oct 31, 2026**. (fapi.binance.com answers 451 here.) |
| Spot prices | data-api.binance.vision `api/v3/klines` daily (listings, BTC, SOL), Binance's public market-data host. |
| T-bills | US Treasury daily bill rates CSV (home.treasury.gov, `daily_treasury_bill_rates`), 13-week coupon equivalent, last published value. |
| Unlocks and float (variant 3) | DefiLlama's public emissions files (`defillama-datasets.llama.fi/emissions/<slug>`), mapped to Binance symbols by round 7's `universe.csv`. Only the documented unlock schedules are read (never its dollar chart). |
| Blinding check | CoinGecko's public coin list with contract addresses (`/api/v3/coins/list?include_platform=true`). |

Raw downloads live in the scratchpad (`r8shortnew/`, one folder per source) and are deleted at the end.

## 2. Universe and blinding

- **Blinding (must keep):** any listing with D on or after **2026-10-17** is out (round 6's list already stops at
  Oct 16). Any **pump.fun token** is out, as a listing and as a null coin: PUMP itself, and any coin whose
  CoinGecko entry has a Solana mint ending in "pump" (or is known to have started on pump.fun). Candidates are
  found by symbol in CoinGecko's list and decided by name before any of their prices is downloaded; a coin judged
  pump.fun is never downloaded. Counts excluded by each rule are reported.
- **Fit listings:** D from 2020-01-01 to 2023-11-30. **Scored listings:** D from 2023-12-01 to 2026-10-16.
  (2019 listings: no new-coin perps yet; left out.)
- A listing is **tradable** if its perp has a daily close at the entry time E (below), E is within 30 days of D, and
  the perp's close at E is within 10% of the spot close times the multiplier (catches a reused ticker; known at E).
  Reported: how many listings have a perp, and whether it opened before, on, or after the spot listing day.

## 3. Definitions

- **Days** are UTC; "close of day d" = the daily candle's close at 00:00 UTC of d+1.
- **Entry E** = the close of day max(D+1, P+1), where D = the spot listing day and P = the perp's first day. So:
  the spot day-2 close when the perp already traded (P <= D); otherwise the close of the perp's first full day,
  only if that is within 30 days of D. Information used: dates and prices up to E only.
- **Exit X** = the close of day E_day + H (H = 7 or 30), or earlier at a stop, a liquidation, or the perp's last
  close if it is delisted (forced exit). A trade is used only if its scheduled exit is on or before 2026-10-31
  (the last day with funding).
- **Short P&L at leverage L (isolated margin, USDT):** notional 1 at entry price p0, margin 1/L. With x = price/p0:
  - price part: 1 - x_exit; funding: at every settlement t with E < t <= X the short receives rate_t x x_t
    (pays when the rate is negative), x_t from the last daily close before t;
  - costs: entry (fee + slippage) x 1, exit (fee + slippage) x x_exit;
  - **liquidation**: on any day whose **intraday high** reaches x_liq = (1 + 1/L + F_cum - c_entry) / (1 + MMR),
    with F_cum the funding received so far and MMR = 5% (a conservative maintenance margin for new, small perps;
    at 1x x_liq ~ 1.9, at 2x ~ 1.43), the trade loses **100% of its margin**. Highs are last-trade highs, which
    wick higher than Binance's mark price: a conservative choice.
  - return on margin = L x (1 - x_exit + F - costs), or -100% when liquidated. Losses can never exceed the margin
    (isolated), and every liquidation is counted at -100%.
- **Stop (variant 4):** a stop-market buy at x = 1.5. If a day opens at or above 1.5 it fills at the open, else at
  1.5 if the day's high reaches it; forced-exit slippage. A stop is a loss and is counted as such. (At 1x the stop
  always comes before liquidation unless a day opens above x_liq.)
- **Delisting** during a trade: closed at the last close with forced-exit slippage.

## 4. Costs (fixed now)

- **Fee:** 0.05% a side (USD-M taker).
- **Slippage a side** by the perp's median daily quote volume over the (up to 30) days before the trade side:
  >= $100M: 0.02%; $20-100M: 0.05%; $5-20M: 0.10%; below $5M: 0.25%. **Wider in the first days:** within the
  perp's first 7 days, twice the bucket with a floor of 0.10%. **Forced exits** (stop, delisting): twice the bucket,
  floor 0.25%.
- Funding: the actual rates, every settlement. Liquidation: the whole margin. Taxes not modelled. Idle margin earns
  nothing (the T-bill comparison covers what it could have earned).

## 5. The five frozen tests (k = 5), all at 1x

| # | Test | Rule | Chosen on the fit years |
|---|---|---|---|
| 1 | **Short 7 days** | short at E, cover at the close 7 days later | nothing (fixed) |
| 2 | **Short 30 days** | as 1, held 30 days | nothing (fixed) |
| 3 | **Heavy unlocks or low float only** | as 1/2, only when DefiLlama's schedule (known at E) shows **unlocks in the next 365 days >= 50% of the supply unlocked at E**, or **unlocked supply at E <= 20% of the total**. Tokens DefiLlama doesn't cover: no trade. | the hold, 7 or 30 days |
| 4 | **With a +50% stop** | as 1/2, with the stop above | the hold, 7 or 30 days |
| 5 | **Basket** | each Monday 00:00 UTC, short an equal-weight basket of every listing coin whose entry E is in the last H days (E <= Monday < E + H), at 1x of the whole account in total; rebalanced weekly (costs on the traded amounts); liquidation per position on the week's high against that Monday's price; cash (earning 0) when there is no member | H, 7 or 30 days |

"Chosen on the fit years" = the option with the higher mean net return per trade minus T-bills (basket: the
higher mean weekly log growth), on fit listings only. Written to `frozen.json` and committed before any scored
listing is computed. Context only, never scored: 2x versions, no-funding versions, double costs, the entries where
the perp already traded at the spot day-2 close vs. those that waited for a later perp.

## 6. Nulls

1. **Random shorts, same days, same rule.** For each calendar month with an entry, 10 coins are drawn at random
   (seed 20261130 + month number) from the **established perps** of that month: funding files for at least the 12
   months before, not a stablecoin, gold, index or wrapped coin, not a pump.fun token, not a listing coin within
   365 days of its listing. Every trade entering in that month is matched by the same short (same E and X, same
   leverage, stop and cost model with the coin's own volume, its own funding and liquidations) on each of the 10
   coins; the null value of the trade is their average (coins with no data in the window are dropped and counted).
   For the basket: each week a random null basket of the same size from the drawn coins with data that week.
2. **T-bills** over the same days (sum of the daily rate / 365).
3. Context (not part of the bar): holding BTC, holding SOL (+ ~5% a year staking), the memecoin rule (~-5% a trade).

## 7. The bar (fixed now)

k = 5, so **P < 0.05/5 = 0.01**, one-sided. A test **passes** only if, on the scored listings, all of:
1. **Mean net return per trade minus T-bills over the same days > 0** with P < 0.01 (this covers "makes money net of
   fees, funding and slippage" and "beats T-bills");
2. **Mean (trade - random-null trade) > 0** with P < 0.01, **and** the uncentred position: the share of random
   paths (one null coin drawn per trade, 10,000 paths) whose mean is at least the observed mean, < 0.01;
3. every liquidation counted at -100% of the margin (isolated margin: no trade can lose more), and at least 30
   scored trades (fewer: "too few to judge", not a pass).

For the basket (test 5) the unit is the week: mean weekly return minus T-bills over all scored weeks (cash weeks
count), and the mean weekly difference against the random null basket; its uncentred position is the share of
10,000 random null baskets whose compounded growth is at least the basket's.

**P values:** block bootstrap over listing months (resample the months with entries, with replacement, all trades of
a month together; for the basket: calendar months of weeks), 10,000 draws, seed 20261130, centred at zero; P = the
share of resampled means at or above the observed mean. Every variant's numbers are reported, passed or not.

## 8. Time split

- **Fit:** listings with D 2020-01-01 to 2023-11-30 (basket weeks starting 2020-01-06 to 2023-11-27). Run first;
  the three choices in section 5 are frozen in `frozen.json` and committed.
- **Scored once:** listings with D 2023-12-01 to 2026-10-16, trades ending by 2026-10-31 (basket weeks starting
  2023-12-04 to 2026-10-19). Run once for all variants after the freeze.

## 9. Reported

The average path of new listings over 60 days after D (spot and perp, mean and median, from the day-2 close), how
many listings have a perp and when it opened; for every variant and both periods: trades, trades a month, mean and
median net return per trade, win rate, mean funding per trade (and the share of trades that paid funding),
liquidations and stops, the null, T-bills, P values and the uncentred position; the worst squeezes (biggest
intraday rise against the short, with names and dates); dollars on $2,000 (one short at a time, taking the next
listing only when no short is open; and the basket), against holding BTC, SOL (and staking SOL), T-bills and the
memecoin rule. If a test passes: a sketch of a forward paper test and a plain risk warning (proposal only).

## 10. Files

`common.py` (paths, costs, HTTP), `fetch.py` (downloads), `universe.py` (listings and perp names from file
names), `prepare.py` (panels, blinding, checks), `study.py` (rules, nulls, bootstrap), `report.py` (tables),
`selftest.py` (the short engine on made-up prices). Results: `listings.csv`, `frozen.json`, `results_fit.json`,
`results_scored.json`, `trades_*.csv`, `RESULTS.md`.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-11-30 ~23:20 | Blinding decisions written to `blinding.json`: listings ACT and PNUT are out (pump.fun tokens, named in Binance's announcements); 21 perp bases are never null coins (pump.fun, or uncertain which coin a ticker is), plus index and pegged perps. Ambiguous tickers among listings (GENIUS, ROBO, CHIP, TST, ...) were resolved from Binance's announcement titles in round 7's `events.csv`. | Yes: names and addresses only |
| 2026-11-30 ~23:23 | Variant 3 detail: when DefiLlama's schedule shows nothing unlocked yet at E (its schedule starts after the listing), the token counts as "no usable schedule" (no trade), not as "float 0%". The perp's first day P is the first day of its last run of daily candles (gaps over 7 days split runs) that starts by D+30, so an old perp under a reused ticker is not taken as the new coin's. | Yes: DefiLlama and perp files not yet downloaded or opened |
| 2026-12-01 ~00:00 | Mechanics: the first month listing skipped five perps (C, F, W and two Chinese-named coins) because of a too-strict symbol-name filter in `fetch.py`; the filter was widened and they were fetched in a second pass. FIL (Oct 2020) fails the 10% price check at entry (perp/spot 0.82), so it is out as the plan says. | Yes: no return computed |
| 2026-12-01 ~00:05 | Null pool: data.binance.vision's funding files only begin in Jan 2020, so no perp has 12 months of them before Jan 2021. For entries in 2020 "established" means funding files from Jan 2020 (perps that existed when the files begin; 11+ coins); from 2021 on, 12 months as planned. | Yes: no null coin's prices downloaded yet |
| 2026-12-01 ~00:50 | Bug fix found in the first fit run: a basket week whose only member was liquidated showed a loss a little beyond -100% (rebalancing costs on top); account equity is now floored at zero (isolated margins). Basket leavers are bought back at their last normal cost rate (the plain and the vectorised basket code now agree; `selftest.py` checks it). The fit run was repeated; the freeze uses the repeated run. | No for the fit years (seen); yes for the scored years (not computed) |
| 2026-12-01 ~01:00 | Frozen from the fit years (`frozen.json`): test 3 holds 30 days, test 4 holds 30 days, test 5 uses H = 7 days. In the fit years both baskets were wiped out by a liquidation in a week with a single member (1-2 members on average), so the H choice was between two total losses. | n/a (the freeze) |
| 2026-12-01 ~01:05 | Added after the scored run, context only (never part of the bar): `context.py` (test 1 by year, without its best trades, entered a day later, with a 10% maintenance margin, and $2,000 with each short sized at a share of the account). | No: written after the scored results were seen |
