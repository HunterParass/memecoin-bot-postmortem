# Shorting after an Upbit or Coinbase listing: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** `round8/shortnew` found a thin pass: shorting a new Binance listing's USD-M perpetual at the close of
its 2nd day, 1x, for 7 days made +7.2% a trade in Dec 2023 - Oct 2026 (P 0.0085, bar 0.01). Does the same
"listing pop, then slide" short work on a **different set of events**: coins that **Upbit or Coinbase** announce
they will list, which already trade on a Binance USD-M perpetual? Short the perp at the close of the day after the
announcement, 1x, for 7 days (and 30), after fees, slippage, funding and liquidations. Does it beat (a) T-bills and
(b) shorting random established coins on the same days with the same rule (shortnew's null), on events not used to
choose anything? This is a replication: nothing is fitted, every choice below copies shortnew or is fixed now.

Written Dec 1, 2026, ~01:10 UTC, before any price, volume or funding rate was downloaded or opened for this study.
What I had seen before writing it (on record):
- shortnew's RESULTS.md, PLAN.md, TABLES.md and code (its scored and fit results, including the average path of new
  Binance listings: -16% median a week after the day-2 close in Dec 2023 - Oct 2026);
- round 7 `listings`' PLAN.md and RESULTS.md: the first hour after Upbit and Coinbase announcements (Upbit: about
  +24% in 5 minutes on average in Dec 2023 - Nov 2026; Coinbase: about +4%), and the event list `events.csv`
  (times, coins, titles) and `universe.csv` (Binance symbol names). Not its `events_scored.csv` (only its header).
- the counts below (names and dates only). Also the common trading lore that Upbit-listed coins "pump and dump".
Nothing about any coin's price beyond the first hour after an announcement, and nothing after the day of it, has
been seen. So the direction of the multi-day move after these events is not known to me from data; the direction
of the new-Binance-listing slide is (shortnew, round 6).

Proposal only: no account, login, key, wallet, payment or trade. Public keyless sources, about one request a
second, User-Agent "research-script". Nothing about pump.fun tokens or the owner's bot is opened.

## 1. Data

| What | Source |
|---|---|
| Events | round 7's committed `research/quant/round7/listings/events.csv`: Upbit listing notices (a coin added to the KRW, BTC or USDT market; time = when Tree of Alpha's public feed had the notice, a median 1.4 s after Upbit, plus 11 from a third-party table) and Coinbase announcements ("launching on Coinbase (Pro)", 2020-21; "Coinbase Roadmap: X Added", 2023-25; time = the feed's, unverified, and the feed's Coinbase source stops in June 2025). One event per (exchange, coin) per 7 days; a coin a second exchange announced within 60 minutes was already dropped by round 7. Only `exchange`, `coin`, `t_utc`, `markets`, `kind` and `title` are used. |
| Perp prices | data.binance.vision USD-M monthly zips `futures/um/monthly/klines/<SYM>/1d/` (daily open, high, low, close, quote volume): the intraday high of each day is used for liquidation. Perp symbol = prefix + coin + USDT with the prefix tried in shortnew's order: none, 1000, 1000000, 1M, 10000 (price multiplier). |
| Funding | data.binance.vision `futures/um/monthly/fundingRate/<SYM>/` (every settlement). November 2026's monthly file does not exist yet, so **funding ends Oct 31, 2026** (as in shortnew). |
| Spot prices | data-api.binance.vision `api/v3/klines` daily: the coin's Binance USDT spot pair if any (price check and the pop fallback), BTC and SOL (context). |
| T-bills | US Treasury daily bill rates CSV, 13-week coupon equivalent, last published value (as shortnew). |
| Blinding check | CoinGecko's public coin list with contract addresses (`/api/v3/coins/list?include_platform=true`). |
| Overlap with shortnew | shortnew's committed `listings.csv` (round 6's list of new Binance spot listings: symbol and first day only). |

Raw downloads live in the scratchpad (`r8shortpop/`, one new folder per source) and are deleted at the end.

## 2. Events and filters (from round 7's list, file names and shortnew's listing dates only)

Let **A** = the UTC day of the announcement time, **E** = A + 1. The trade enters at the **close of day E**
(00:00 UTC of A + 2): "day 1" is the announcement day, "day 2" the next one, as in shortnew's day-2 close.

In this order, each rule's removals counted and reported:
1. **Exchange:** Upbit (kind `listing`) or Coinbase (kinds `launching`, `roadmap`).
2. **Blinding (must keep):** an event on or after **2026-10-17** is out. A **pump.fun token** is out: PUMP, ACT,
   PNUT and the other bases in shortnew's `blinding.json`, and any event coin whose CoinGecko entry with the same
   ticker has a Solana mint ending in "pump" (or that is known to have started on pump.fun). Decided by name and
   address before any price of the coin is downloaded; uncertain cases are out and never downloaded.
3. **Period:** context A in 2020-01-01 .. 2023-11-30; **scored A in 2023-12-01 .. 2026-10-16**.
4. **A Binance USD-M perp trading at entry:** the perp has a daily close on E, and its first day P is on or before A
   (so E is a full day of trading). P = the first day of the perp's last run of daily candles (gaps over 7 days
   split runs) that starts by E, from candles downloaded from A - 31 on (an old perp under a reused ticker is not
   the coin's). **Price check** (as shortnew): if Binance has a spot USDT pair with a close on E, the perp's close
   must be within 10% of the spot close times the multiplier; otherwise the event is out (a reused ticker). No
   spot pair: kept ("no spot to check").
5. **Independent of shortnew:** the event is out of the tests if its coin (also with a 1000/1M prefix stripped) is
   in shortnew's list of new Binance spot listings with a first spot day D_b from E - 61 to E + 29, i.e. a shortnew
   30-day short of the same coin could overlap this one. Such events are the same trades as shortnew's, not new
   evidence. They are kept for a context run ("all events") and counted.
6. **One trade per coin at a time:** within each tested set, an event is dropped if the same coin had a kept event in
   that set whose announcement day is 1 to 30 days earlier (no two shorts of one coin overlap). Several coins in
   one notice are separate trades.
7. A trade is used only if its scheduled exit (E + 7 or E + 30) is on or before 2026-10-31 (the last funding day).

## 3. The trade (shortnew's engine and costs, unchanged)

shortnew's `engine.py` is copied byte for byte; its cost model (`common.py`) is copied with only paths and dates
changed.
- Short at the close of E, cover at the close of E + H (H = 7 or 30), or earlier on a liquidation, or at the perp's
  last close if it is delisted (forced exit).
- Isolated margin in USDT at 1x: return on margin = 1 - x_exit + F - costs, x = price / entry price; funding F
  received or paid at every settlement after entry, at the last daily close's x.
- **Liquidation:** on any day whose open or **intraday high** reaches x_liq = (1 + 1 + F - c_entry) / (1 + 5%)
  (about 1.9x at 1x; maintenance margin 5%), the trade loses **100% of its margin**. Never more (isolated).
- **Costs:** 0.05% fee a side; slippage a side by the perp's median daily quote volume over the up-to-30 days
  before: >= $100M 0.02%, $20-100M 0.05%, $5-20M 0.10%, below 0.25%; doubled (floor 0.10%) in the perp's first 7
  days; forced exits twice the bucket, floor 0.25%. Taxes not modelled; idle margin earns nothing.

## 4. The five frozen tests (k = 5), all 1x, entry at the close of E

| # | Set | Hold | Notes |
|---|---|---|---|
| 1 | **Upbit events** | 7 days | the direct replication |
| 2 | **Coinbase events** | 7 days | |
| 3 | **Upbit + Coinbase** | 7 days | one trade per coin at a time over both (rule 6 on the union; the first event wins) |
| 4 | **The pop subset of 3** | 7 days | only events whose perp rose **+20% or more** from its close on A - 1 (the last daily close before the announcement) to its close on E (the entry). If the perp has no close on A - 1, the Binance spot close (x multiplier) is used; with neither, the event is not in test 4 (counted). Threshold fixed now, no fitting. |
| 5 | **Upbit + Coinbase** | 30 days | as 3, held 30 days |

## 5. Nulls

1. **Random established-coin shorts, same days, same rule (shortnew's null, same draws).** For each calendar month
   with an entry, 10 coins are drawn at random (seed 20261130 + 12 x year + month) from the established perps of
   that month exactly as in shortnew's `prepare.py nullplan`: funding files for at least the 12 months before (from
   Jan 2020 for 2020 entries), a funding file in that month, not a stablecoin, gold, index or wrapped coin, not a
   pump.fun token (shortnew's `blinding.json`), not a new Binance listing within 365 days. For a month shortnew also
   drew, the 10 coins are the same (checked and reported). Every trade is matched by the same short (same E and
   exit, cost model with the coin's own volume, its own funding and liquidations) on each of the 10 coins; the
   trade's null value is their average. One change: **if the event's own coin is among the 10, it is left out of
   that trade's null** (counted). Coins without data in the window are dropped and counted.
2. **T-bills** over the same days.
3. Context (not part of the bar): holding BTC, holding SOL (+ ~5% a year staking), the memecoin rule (~-5% a trade).

## 6. The bar (fixed now; the same as shortnew's)

k = 5, so **P < 0.05/5 = 0.01**, one-sided. A test **passes** only if, on the scored events, all of:
1. **mean net return per trade minus T-bills over the same days > 0**, P < 0.01;
2. **mean (trade - its random-null value) > 0**, P < 0.01, **and** the uncentred position, the share of 10,000
   random paths (one available null coin drawn per trade) whose mean is at least the observed mean, < 0.01;
3. every liquidation counted at -100% of the margin, and **at least 30 scored trades** (fewer: "too few to judge").

**P values:** block bootstrap over announcement months (resample the months with events, with replacement, all
trades of a month together), 10,000 draws, seed 20261130, centred at zero; P = the share of resampled means at or
above the observed mean (shortnew's `month_boot_p`, unchanged). Every test's numbers are reported, passed or not.

## 7. Time split

Nothing is fitted, so there is no fit stage. **Scored once:** events with A from 2023-12-01 to 2026-10-16 (trades
ending by 2026-10-31), the same window as shortnew's scored listings. **Context:** A from 2020-01-01 to 2023-11-30
(the Upbit feed starts in July 2020), the same tests, shown, never part of the verdict. The code, the event table
(entry days, perp names, the pop flags) and the null draws are committed before the scored run.

## 8. Reported

- Events: counts removed by each rule in section 2 (blinding by rule), by exchange and period; how old the perp was
  at entry (under 30 days: a new token; older: an established coin); trades a month.
- **The average path** from the last close before the announcement (A - 1) to 60 days after, on the perp (mean,
  median, share below the start), with the entry day marked; scored and context; tested events and all events.
- The five tests (scored and context): trades, mean and median net, win rate, mean funding and the share of
  trades paying it, liquidations (every one with the coin, exchange, announcement and entry dates, peak/entry),
  the null, T-bills, P values, the uncentred position, pass or not.
- Context options (never part of the verdict): all events including shortnew's coins; by year; 2x; no funding;
  double costs; entry one day later; a 10% maintenance margin; without the best 5% of trades; by perp age; Upbit
  KRW-market vs other notices.
- $2,000: one short at a time with the whole account ("all-in"), and 10% of the account per short (shorts may
  overlap), both labelled; against holding BTC, SOL (and staking SOL), T-bills and the memecoin rule.
- Plainly whether this replication supports or weakens shortnew's result. If a test passes: a sketch of a forward
  paper test and a plain risk warning on shorting (proposal only).

## 9. Files

`common.py` (paths, costs, HTTP), `engine.py` (shortnew's, unchanged), `fetch.py` (downloads), `events.py` (the
event table from names and dates), `blinding.py`, `prepare.py` (perp first days, entry check, null draws),
`study.py` (tests, nulls, bootstrap), `report.py` (tables), `selftest.py`.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-12-01 ~01:17 | Identity and blinding decisions (`blinding.json`), from names, titles and file names only: two events whose ticker is a different coin on Binance's perp are out ("Popcat (SOL)" on Coinbase, Feb 2025, which round 7 parsed as SOL; Upbit's Gensyn "AI", Jun 2026, while Binance's AIUSDT was Sleepless AI). CAP (Upbit, Aug 2026) is out as uncertain for pump.fun (two CoinGecko "Cap" coins, one with a pump mint). shortnew's lists also remove MOODENG (3 events), PUMP and FARTCOIN. Details of rule 4: the perp symbol is the first prefix (shortnew's order) with a funding file in E's month (so a renamed or relaunched symbol is the live one); the coin's Binance spot pair is round 7's `universe.csv` symbol (folder names), and a pair the spot API no longer serves counts as "no spot to check". | Yes: no price downloaded |
| 2026-12-01 ~01:58 | Entry table (`events_entry.csv`: perp first day, the entry check, the price check, the pop flag, the tested sets) and the null draws (`null_draws.json`: identical to shortnew's in all 49 shared months) committed (e3ddafa). They use prices up to each entry close only. Two events fail the price check (RAD Nov 2024 perp/spot 1.41, RAY Jun 2025 0.12: other coins under the ticker); 14 scored events have no close before the announcement on the perp or spot, so test 4 can't classify them. Coinbase has only 19 independent scored events, so test 2 will read "too few to judge" (fewer than 30), as the bar says. | Yes: no trade return computed |
| 2026-12-01 ~01:58 | A dry run of the code on the context period (2020 - Nov 2023) while the null coins were still downloading, to catch bugs before the one scored run. It ran without error; nothing was changed. Its context results were seen (e.g. test 3 in 2020-23: -2.1% a trade, 5 wiped out, mostly 2021). | Yes for the scored period (not computed); no for the context period |
| 2026-12-01 ~02:17 | The machine restarted and killed the null-coin download at 1,133 of 3,214 files. All files on disk were checked (every zip valid; files are written to a temporary name and renamed when complete), and the download was resumed in the foreground, skipping existing files; it finished at ~02:53 (10 months missing on Binance's side: EOS Nov 2025 - Jan 2026, FRONT Dec 2025 - Apr 2026, SRM Jun - Jul 2024; those null trades are dropped and counted, as planned). No choice changed. | Yes: no trade return computed for the scored period |
| 2026-12-01 ~02:55 | The scored period was run once (`study.py --period score`), after the context period with the full nulls. Then, as planned context: the paths, benchmarks and `TABLES.md`. No setting changed after scoring. | n/a (the scored run) |
