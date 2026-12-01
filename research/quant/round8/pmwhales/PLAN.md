# Copying Polymarket's most profitable wallets: the plan, fixed before any wallet's later performance was read (Nov 30, 2026)

**Question.** If you pick the top wallets by realised profit (or by profit per dollar traded, with a minimum number
of markets) using only their history up to a date, and then copy each of their new buys at the next available price
(1 minute or 1 hour later, paying the spread and fees), do the copied bets make money after costs on later markets,
beat buying the same markets on a random side, and beat T-bills on the money tied up?

Written Nov 30, 2026 (~23:30 UTC). Proposal only: no account, login, key, wallet, payment or trade. Public keyless
endpoints only, one request at a time, about one a second, User-Agent "research-script". Wallets are named by
shortened address only (`0x1234..abcd`); names, pseudonyms and profile fields in the API rows are dropped on download.

**What had been looked at before this was written** (all logged here for honesty): the API documentation (Data API
v2, rate limits, fees); the row shapes of the trade feed, activity feed, leaderboard and PnL series; how far back
1-minute price history goes (3 old tokens a year, point counts only); how much time a page of the large-trade feed
covers (6 pages, timestamps only); the first-activity dates of 30 current leaderboard wallets. Two small exposures:
the probe printed the **current all-time profit of today's top 5 leaderboard wallets** ($11M-$22M; today's figures,
not by date, not used for anything), and the first and last two points of **one** wallet's PnL series (0xf3a6..71bd,
a few tens of thousands of dollars of realised profit; that wallet started in June 2026). No copied bet, no whale's
later profit by period, and no market outcome was computed.

## 1. Data

All Polymarket, all keyless:

- **Large-trade feed** (who bought what, when): `https://data-api.polymarket.com/v2/trades` with no wallet or market
  (the global feed), `filter_type=CASH`, `filter_amount=5000`, `taker_only=false` (both the taker's and the makers'
  rows), `limit=1000`, walked backwards with its cursor from now until the rows are older than **2023-12-01** or the
  feed ends. Every fill of **$5,000 or more** on either side, with wallet, side, outcome token, price, size, time,
  market title. Script: `fetch_feed.py`. The period covered is whatever the walk reaches, reported plainly.
- **Wallet profit history**: `https://data-api.polymarket.com/v2/user-pnl?user=<wallet>&interval=all&fidelity=1d`:
  Polymarket's own daily cumulative series per wallet: `realized_pnl`, `unrealized_pnl`, `volume_usdc`,
  `trade_count`, recorded at each day from the chain (each point carries its source block). One request per pool
  wallet (section 3). Script: `fetch_pnl.py`.
- **Prices**: `https://clob.polymarket.com/prices-history?market=<token>&startTs&endTs&fidelity=1`: one point a
  minute, back to at least early 2024 (checked). The round 5 prediction-market study checked 40 live markets and found
  these points sit exactly at the order-book **midpoint** (research/quant/round5/predmarkets/RESULTS.md); they are
  treated as mids here. Script: `fetch_prices.py`.
- **Markets**: Gamma, `https://gamma-api.polymarket.com/markets?condition_ids=...&include_tag=true`: tags (category,
  fee rate), lifetime volume, outcome prices (the resolution), `closedTime`, start date. Script: `fetch_markets.py`.
- **T-bills**: FRED DTB3 (3-month T-bill, daily) CSV. **Comparisons**: SPY (Stooq daily CSV), BTC and SOL (Coinbase
  public daily candles), over the same test window.

**Blinding (kept):** any feed row whose market title, slug or event slug mentions pump.fun or a memecoin is dropped
as the page is parsed and never stored. Case-insensitive, whole words: `pump.fun`, `pumpfun`, `pump-fun`, `pump fun`,
`memecoin(s)`, `meme coin(s)`, `meme-coin(s)`, `fartcoin`, `pnut`, `goatseus`, `moodeng`, `chillguy`, `chill guy`,
`zerebro`, `griffain`, `fwog`, `michi`, `retardio`, `useless coin`, `pump token`, `$pump`, `bonk`, `dogwifhat`, `wif`,
`popcat`, `pengu`, `trumpcoin`, `trump coin`, `$trump`, `$melania`, `ai16z`, `spx6900`, `gigachad`. Nothing about
the owner's bot is opened.

## 2. Timeline and the time split (fixed)

- **Selection dates D:** the 1st of each month, 00:00 UTC, from **2024-04-01 to 2026-11-01** (32 dates). Wallets are
  re-selected every month. If the feed starts later than 2024-01-01, the first D moves to the first 1st of a month at
  least 3 months after the feed's start (logged as an amendment, before any copy is scored).
- **Copy window for D:** new positions whose signal time falls in [D, next D); the last window ends at
  **2026-11-25 00:00 UTC**.
- **Fit:** D from 2024-04-01 to 2025-11-01 (20 months). **Test (held out):** D from **2025-12-01 to 2026-11-01**
  (12 months), about the last third of the history. The scoring script runs on the fit period first; its tables and
  the one fit-period choice (T5's category, section 6) are committed before the test period is scored, once.
- Data cutoff: outcomes as Gamma shows them when the market file is fetched (about Dec 1, 2026).

## 3. The wallet pool and the selection rules (only data before D)

- **Pool at D:** the 1,000 wallets with the most dollars in $5,000+ fills (feed rows, either side) from the feed's
  start to D. Wallets with no PnL series point at or before D - 2 days are dropped (contracts, unknown users). The
  PnL series is fetched for the union of all dates' pools.
- **Realised profit at D:** `realized_pnl` at the last daily point stamped at or before **D - 2 days** (a two-day
  margin so no point can carry anything after D).
- **Rule A, top 20 by profit:** the 20 pool wallets with the highest realised profit at D.
- **Rule B, top 20 by profit per dollar:** realised profit at D / `volume_usdc` at D, among pool wallets with at
  least **50 distinct markets** in their $5,000+ fills dated before D - 30 days (most are resolved by D) and
  `volume_usdc` >= $250,000 at D; the 20 highest (profit > 0 required).

## 4. The copy rule

- **Signal (T1-T3, T5):** a selected wallet's **first $5,000+ buy fill of an outcome token** ever seen in the feed (a
  new position), at time t inside D's copy window. Later buys of the same token by that wallet are not copied.
- **Signal (T4, large bets):** the moment a selected wallet's $5,000+ buy fills of a token, summed since the feed's
  start, first reach **$25,000**, inside D's copy window.
- **Cap:** per wallet, per month, per rule, the **first 10 signals** in time (a small account can't follow hundreds).
  The same signal counts once per variant even if the wallet is selected by both rules.
- **Price paid:** the first 1-minute mid stamped at or after **t + 60 s** (delay 1 minute) or **t + 3,600 s**
  (1 hour), plus the half-spread (section 5). Using a point at or after the target time is the conservative choice
  (never an earlier price). **Void** (counted, not scored) if no point lies within 10 minutes after the target, if the
  market had closed by then (Gamma `closedTime`), or if the mid is below 0.02 or above 0.98 (nothing left to win, or
  already settled).
- **Hold to resolution.** Payout per share = the token's final outcome price (1, 0, or 0.5 for a split result).
  Markets not resolved at the cutoff are valued at Gamma's current outcome price less the half-spread and the fee
  (what selling then would fetch), and their money counts as locked until the cutoff.
- **Stake:** $100 a copy (an accounting unit, equal weights).

## 5. Costs (fixed now)

- **Half-spread:** the round 5 study's snapshot of live Polymarket books (taken Nov 30, 2026; median half-spread by
  distance of the price from 0 or 1 and by the market's lifetime volume; research/quant/round5/predmarkets/TABLES.md):

  | Distance from 0/1 | $10k-100k | $100k-1M | over $1M |
  |---|---|---|---|
  | 0.00-0.02 | 0.30c | 0.15c | 0.05c |
  | 0.02-0.05 | 0.95c | 0.55c | 0.20c |
  | 0.05-0.10 | 1.50c | 0.95c | 1.00c |
  | 0.10-0.20 | 1.45c | 0.55c | 1.00c |
  | 0.20-0.35 | 1.50c | 0.50c | 1.00c |
  | 0.35-0.50 | 1.50c | 0.50c | 1.50c |

  Markets under $10k volume use the first column. Today's books are likely tighter than 2024's, which flatters early
  years. A sensitivity line doubles it.
- **Fee:** Polymarket's taker fee today (docs.polymarket.com/trading/fees): `fee = shares x rate x p x (1 - p)`;
  rate by tags, first match: Sports 0.05; Elections 0.05; Geopolitics 0; Politics 0.01; Crypto 0.01 (BTC 5- and
  15-minute up/down: 0.05); Finance, Tech 0.05; Economy/Economics, Culture, Weather, Mentions 0.01; anything else
  0.05. Applied to all years (most of these markets were fee-free in 2024-25); a no-fee line is shown.
- Net return of a copy: `payout / (q x (1 + rate x (1 - q))) - 1`, with q = mid + half-spread. Gas, deposits and
  withdrawals are left out (small).
- **Locked money:** from t + delay to the market's `closedTime` (or the cutoff if unresolved).

## 6. The tests (k = 5, all on the test period)

| # | Wallets | Signals | Delay |
|---|---|---|---|
| T1 | Rule A, top 20 by profit | new positions, all markets | 1 minute |
| T2 | Rule A | the same signals as T1 | **1 hour** |
| T3 | Rule B, top 20 by profit per dollar | new positions, all markets | 1 minute |
| T4 | Rule A | **large bets only** (the $25,000 signal) | 1 minute |
| T5 | Rule A | T1's signals in **one category**, sports or non-sports (politics and everything else), whichever had the higher fit-period net return per dollar (a tie goes to sports) | 1 minute |

The other category of T5 is shown, not tested. Every table also shows each variant at the other delay, and at the
whale's own fill price (zero delay, no costs) to show how much of the edge is gone after 1 minute and 1 hour.

## 7. The nulls and the bar

- **Random side, same markets, same moments (the bar's null):** each draw flips, with probability 1/2, every copy in a
  market to the other outcome (flipping per market keeps copies of the same market together); the other outcome's
  price is 1 - mid plus its half-spread. 10,000 draws. The **uncentred position** = the share of draws whose net
  return per dollar is at least the observed one.
- **Random side and random time (shown, not in the bar; test period only):** for each test-period copy, the same
  market at a time drawn uniformly between the market's start (Gamma) and the earlier of its `closedTime` - 1 hour and
  the cutoff, side drawn at random; priced and costed the same way.
- **T-bills:** the copies' net profit per dollar-year of locked money, beside the average 3-month T-bill rate over
  the same days. Shown, not in the bar.
- **The bar (each test, test period):** at least 100 scored copies; net return per dollar staked > 0 with a
  **week-block bootstrap P < 0.01** (0.05/5; 10,000 resamples of signal weeks, centred under the null of zero mean);
  **and** the random-side uncentred position < 0.01. Both, or it fails.
- Seed 20261130 for every random draw.

## 8. What gets reported

- **Persistence:** at each D, among the pool, the rank correlation (Spearman) between profit to D and profit over the
  next 3 months; the share of each month's top 20 still in the next 3 months' top 20 and top 100, and with positive
  next-3-month profit, against what random pool wallets show. Fit and test separately.
- Per variant and period: copies (scored, void), net return a copy and per dollar with the 90% interval, P, the
  share won, the random-side null mean and the uncentred position, gross and no-fee returns, days locked, the
  annualised return on locked money vs T-bills, by year, sports vs non-sports, and by price group.
- Edge decay: the gross return at the whale's own price, at 1 minute and at 1 hour, pooled and for the wallets with
  the most copies.
- Capacity on $700-$2,000: copies a month, money locked at once, and a $2,000 account that puts $40 into each copy
  in time order while it has cash, over the test period (and $700 with $14).
- Comparisons: T-bills, holding SPY/BTC/SOL over the test window, staking SOL (~5% a year), the memecoin rule (about
  -5% a trade, from the project's earlier work).

## 9. Honesty and limits fixed now

- Only fills of $5,000 or more are seen; a whale's smaller buys are invisible, so "new position" means the first
  large buy. The pool is limited to the 1,000 biggest large-fill traders at each date.
- Prices are 1-minute mids; the half-spread is today's, not the past's; a $100 copy is assumed to fill at the mid
  plus that half-spread.
- The PnL series is Polymarket's own reconstruction; for an account that owns several wallets it describes the
  person. Wallets of the same person may both be in the pool.
- If something passes, a forward paper test is only proposed, not built.

## Amendments

| Time (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30 ~23:55 | **Data source for the pool and the signals.** (1) **Pool:** the $5,000+ fills (both sides) of every event with lifetime volume >= $1,000,000 that ended on or after 2023-12-01 or is still open (Gamma's event list, keyset pages), read 20 events a request from the trade API's event shape (`/v2/trades?event_id=`), which serves three years back. Pool at D = the 1,000 wallets with the most dollars in those fills before D. Events whose title or slug trips the blinding filter are skipped. The Oct-Nov 2026 global feed already downloaded is used only to report what share of all $5,000+ fill dollars these events hold. (2) **Signals:** every $5,000+ fill of each wallet ever selected, from the wallet-anchored trade API (`/v2/trades?user=&start=1`, full history); a new position = the wallet's first $5,000+ buy of that token in its whole history (no longer "first seen in the feed"); the large-bet signal sums the wallet's own $5,000+ buys of the token over its whole history. (3) Rule B's market count uses the event fills. Everything else unchanged. Limit: an event's lifetime volume is known only afterwards, so the event list carries a little hindsight; it decides only which fills count towards pool membership, never profits or signals. | The global feed stopped at 2026-10-01: the API serves the bare feed for the current and previous month only (its documentation says so), so it can't build 2024-26 pools or signals. Probes (no profits) showed the event and market shapes reach Dec 2023 and the wallet shape reaches each wallet's first trade. | Yes: no PnL series, copy price or market outcome had been read. |
| Dec 1 ~02:20 | No change to any choice. The machine restarted at ~02:17 UTC and killed the wallet-fills download at wallet 166 of 204; it resumed from its saved cursor (the file checked intact). Five wallets whose full-history walk the API kept refusing (5xx) are re-read one month at a time (`fetch_fills.py --windows`), same rows; event batches the API refused were re-read the same way earlier (single events). | Restart; API errors on very large histories. | Yes: PnL series had been read only to select wallets (data before each D); no copy price or market outcome had been read. |
| Dec 1 ~04:45 | Added after the single test run, descriptive only (not part of any test): the share of top-20 slots whose wallet had no volume and no realised-profit change in the next 3 months, and the share positive among the rest. | The persistence table's medians were 0: most top wallets went quiet, which needed saying plainly. | No: added after the test period was scored. |
