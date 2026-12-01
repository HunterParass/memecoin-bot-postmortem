# Copying Polymarket's most profitable wallets: results (Dec 1, 2026)

## The answer

1. **No.** Copying the 20 most profitable Polymarket wallets **lost about 6 cents per dollar bet** on the year held
   back for the test (Dec 2025 - Nov 2026), after the spread and fees: **-6.3% a bet** at a 1-minute delay (464
   bets; 90% range -14% to +1%) and -5.3% at 1 hour. All five versions lost money. None came near the bar (best P
   0.77; the bar was 0.01).
2. **Their picks were no better than a coin flip that year.** Betting the *other* side of the same markets at the
   same moments did slightly better (-1.0% a bet). The whales' own new bets, held to the end, lost 2.6% before
   any costs.
3. **Being top doesn't last.** Of each month's top 20 by profit, about **2 in 3 placed no bets at all in the next
   3 months** (they had made their money and gone quiet, many after the 2024 US election). Profit so far barely
   predicted the next 3 months (rank correlation +0.11 to +0.17).
4. **Speed wasn't the problem.** Prices barely move after a whale buys (59.0 cents before, 59.2 a minute later), so
   there was little edge to lose. The costs (half the spread plus Polymarket's sports fee) took about 3.5 cents
   per dollar on top of the whales' own losses.
5. **On $2,000** ($40 a bet, about 39 bets a month): **-$1,168 over the test year**, against +$74 from T-bills and
   +$126 from SPY. That is about the same loss per bet as the memecoin rule (~-5% a trade). Polymarket is betting,
   and whether you may use it at all depends on where you live.

**What it means for the owner:** watching famous winning wallets and copying them is not an edge. Their past
profit came from bets that are over (mostly the 2024 election); in the test year the remaining big winners were
betting on sports, and copying them lost money once costs were paid. There's nothing worth building here.

**Next action for you: none.**

## How it was done

- **Question and plan** fixed before any wallet's later performance was read (PLAN.md, committed first; three
  amendments, all logged with times). Proposal only: no account, login, key, wallet, bet or trade.
- **Who counts as a whale (the pool):** every fill of $5,000 or more on Polymarket's public trade API, for the
  11,788 events with lifetime volume of $1 million or more that ended from Dec 2023 on or were still open
  (1.70 million fills, $26.8 billion, Dec 2023 - Nov 2026). On each 1st of the month (D), the pool = the 1,000
  wallets with the most dollars in those fills **before D**. (The plan first used the API's all-market feed; it
  turned out to keep only two months, so the event lists replaced it before anything was scored.)
- **The two picking rules (data before D only):** A = top 20 by realised profit to date (Polymarket's own daily
  profit series per wallet, the point two days before D); B = top 20 by realised profit per dollar traded, among
  pool wallets with at least 50 markets and $250,000 traded. Re-picked every month, Apr 2024 - Nov 2026: 100
  different wallets made list A at some point, 128 list B.
- **What gets copied:** each picked wallet's *new positions*: its first buy of $5,000 or more in an outcome, from
  the wallet's own full history (204 wallets, 240,000 fills). At most the first 10 a wallet a month. The large-bet
  version copies the moment a wallet's buys of one outcome first reach $25,000.
- **The price paid:** Polymarket's 1-minute price history (midpoints), the first point at least 1 minute (or 1 hour)
  after the whale's fill, plus half the spread (from a live snapshot of the books) and today's taker fee (sports
  5% x p x (1 - p) a share, politics 1%, and so on). Held to the end; the few markets not yet settled were valued
  at today's price less the cost of selling. Copies were void when the price was already above 98 or below 2 cents
  or the market had closed.
- **The split:** fit = picks Apr 2024 - Nov 2025 (20 months), test = picks Dec 2025 - Nov 2026 (12 months), scored
  once after the fit results and the one fit choice (T5's category: non-sports) were committed.
- **The bar (each of 5 tests, k = 5):** at least 100 copies, average net return > 0 with a week-block bootstrap
  P < 0.01, **and** better than betting a random side of the same markets at the same moments (the share of 10,000
  random-side runs at least as good, flipping whole markets together, < 0.01).

## Results: the test year (Dec 2025 - Nov 2026), scored once

| Test | Bets | Net a bet (90% range) | P | Random side, same moments | Random runs as good | Won | Before costs | No fee | Passes |
|---|---|---|---|---|---|---|---|---|---|
| T1 top 20 by profit, 1 minute | 464 | **-6.3%** (-14.0 to +1.1) | 0.91 | -1.0% | 83% | 60% | -2.8% | -4.6% | no |
| T2 same, 1 hour | 349 | -5.3% (-16.6 to +6.3) | 0.77 | -5.6% | 48% | 56% | -0.8% | -3.4% | no |
| T3 top 20 by profit per dollar, 1 minute | 606 | -5.2% (-12.8 to +2.2) | 0.87 | -5.3% | 49% | 55% | -0.9% | -3.2% | no |
| T4 their $25,000+ bets only, 1 minute | 424 | -4.4% (-10.4 to +1.4) | 0.88 | +0.3% | 71% | 64% | -1.2% | -2.8% | no |
| T5 non-sports only (fit's choice), 1 minute | 21 | -5.9% (-29.0 to +35.4) | 0.63 | -19.5% | 25% | 71% | -3.6% | -5.2% | no (under 100 bets) |
| shown: top 20 by profit, sports only | 443 | -6.3% (-14.2 to +0.9) | 0.91 | -0.1% | 86% | 60% | -2.8% | -4.6% | - |

- In the test year the top wallets bet almost only on sports (443 of 464 copies), held for hours: the median bet
  settled **0.2 days** after the copy. Same markets, a random side at a random time: -5.6% a bet.
- Void copies: 91 of 1,585 at 1 minute (price already above 98 cents), 391 at 1 hour (most games had ended).
- Full tables (every version at both delays, by price, by wallet, the account runs): TABLES_test.md.

## Results: the fit period (Apr 2024 - Nov 2025)

| Test | Bets | Net a bet (90% range) | P | Random side | Random runs as good | Before costs |
|---|---|---|---|---|---|---|
| T1 | 483 | +2.2% (-4.5 to +9.0) | 0.27 | -11.0% | 1.2% | +5.5% |
| T2 | 462 | +2.2% (-5.2 to +9.3) | 0.30 | -14.0% | 0.07% | +5.6% |
| T3 | 884 | +1.3% (-3.5 to +6.8) | 0.34 | -12.0% | 0.08% | +3.7% |
| T4 | 269 | -5.1% (-13.2 to +3.4) | 0.85 | -18.4% | 1.9% | -2.6% |
| T5 (non-sports) | 381 | +3.3% (-5.5 to +11.9) | 0.26 | -12.5% | 0.9% | +6.5% |

In the fit years (mostly 2024 election and politics bets) the whales did pick the better side: their side beat a
randomly chosen side of the same markets by about 13 points a bet, which random runs rarely matched (0.07-1.9%). But even then copying them made only
+1% to +3% a bet, within luck of zero. In the test year that side-picking skill was gone. Details: TABLES_fit.md.

## Does a top wallet stay top?

| Picks dated | Rank correlation, profit to date vs next 3 months | Top 20 still top 20 (chance) | Top 20 with no bets next 3 months | Active top-20 slots with a profit next |
|---|---|---|---|---|
| Fit, Apr 2024 - Sep 2025 (18 dates) | -0.02 to +0.17 | 0-30% (2-6%) | 55% | 50% (of 152) |
| Test, Dec 2025 - Aug 2026 (9 dates) | +0.11 to +0.17 | 5-15% (2%) | 68% | 64% (of 55) |

Some top wallets do stay near the top (5-15% of the top 20 are still top 20 three months later, against 2% by
chance), but most simply stop. Rule B's picks (profit per dollar) made a profit in the next 3 months 10% to 55% of
the time in the test year. (The "no bets" columns were added after the test run, as a description only.)

## How much of the edge is gone after 1 minute and 1 hour?

Average return before any costs on the same copies, held to the end:

| Period, wallets | At the whale's own price | 1 minute later | 1 hour later | Price: whale paid / 1 min / 1 hour |
|---|---|---|---|---|
| Fit, top 20 by profit (458) | +6.2% | +6.1% | +5.6% | 68.4 / 68.3 / 68.7 cents |
| Fit, top 20 per dollar (803) | +3.2% | +2.8% | +0.4% | 71.3 / 71.5 / 72.0 |
| Test, top 20 by profit (348) | -2.6% | -3.9% | -0.9% | 58.5 / 59.2 / 58.1 |
| Test, top 20 per dollar (535) | -2.4% | -2.4% | -6.6% | 54.0 / 54.1 / 54.5 |

The delay costs little: prices hardly move after these fills. What decides the result is whether the whale's
side wins, and then the copier's costs (about 3.5 cents per dollar in the test year: ~1.8 spread, ~1.7 fee).

## Compared with the alternatives (test year, Dec 1, 2025 - Nov 25, 2026)

| Choice | Result | On $2,000 |
|---|---|---|
| Copy the top 20 by profit, 1 minute (T1), $40 a bet | -6.3% a bet, 464 bets | **-$1,168** |
| Same at a 1-hour delay (T2) | -5.3% a bet | -$740 |
| Large bets only (T4) | -4.4% a bet | -$743 |
| Top 20 per dollar (T3) | -5.2% a bet | -$1,643 |
| T-bills (13-week, average 3.7% a year) | +3.7% | +$74 |
| Hold SPY (with dividends) | +6.3% | +$126 |
| Hold BTC | -33.2% | -$664 |
| Hold SOL | -47.3% | -$946 |
| Stake SOL (~5% a year in SOL; the price fell 47%) | about -45% in dollars | about -$890 |
| The memecoin rule | about -5% a trade | - |

The "a year on locked money" figures in the tables (e.g. -1,280% for T1) look absurd because sports bets settle
within hours: the money is turned over hundreds of times a year, so a small loss per bet compounds into losing it
all. The account runs are the honest way to read it: a $2,000 account betting $40 a copy lost 58% of its money
in the test year (T1).

## What it would take in practice, with $700-$2,000

- A program that watches 20 wallets on Polymarket's public data and buys within a minute: possible (the data is
  public within seconds), but it needs a Polymarket account funded with USDC on Polygon. Polymarket is a betting
  venue: it is legal in some places, restricted or blocked in others, and treated as gambling in many. Anyone would
  have to check the rules where they live first.
- About 30-50 copies a month; with $40 a bet the money is back within hours for sports, so a $700 account ($14 a
  bet) works the same way (-$409 on T1 in the test year). Capacity is not the issue (the whales' own fills were
  $5,000+, so a $40 copy is tiny); the bets lose.

## Honesty: what was tried and seen when

- Nov 30 ~23:30 UTC: PLAN.md committed before any wallet's later profit, copy price or outcome was read. Exposures
  before it (logged in the plan): today's top-5 leaderboard profits and one wallet's profit series, by accident
  while checking data shapes.
- Nov 30 ~23:55: the all-market trade feed turned out to keep only two months; the pool switched to per-event fill
  lists and the signals to each wallet's own history (amendment, before anything was scored).
- Dec 1 ~02:17: the machine restarted; downloads resumed from saved state (amendment; nothing changed).
- Dec 1 ~03:47: fit scored and committed with the fit choice (T5 = non-sports). Dec 1 ~04:40: test scored once.
- 5 tests, all fixed in advance; no other versions were tried. One description (how many top wallets went quiet)
  was added after the test run and is labelled as such.

## Limits

- **Only fills of $5,000 or more are seen.** A whale's smaller buys are invisible; a "new position" is its first
  large buy.
- **The pool counts only events of $1 million or more.** In Oct-Nov 2026 they held 76% of all $5,000+ fill
  dollars, and 86% of the 1,000 biggest large-fill wallets were the same either way. Early 2024 had few such events,
  so the early pools were small (317-985 wallets) and rule B had few eligible wallets (1-26) until 2025.
- **Prices are 1-minute midpoints plus today's half-spread**, not real fills; today's books are probably tighter
  than 2024's (flatters the fit years). Today's fees were applied to every year (most of these markets were fee-free
  in 2024-25); the no-fee column shows the difference.
- **Copies are held to the end.** The whales may sell early, hedge, earn maker rebates or rewards; their realised
  profit includes all of that, and a copier who only follows buys does not get it. This is partly why profitable
  wallets' new buys can lose.
- Polymarket's profit series combines all wallets of one account; two wallets of one person can both be picked.
- A few wallets' histories had to be read a month or a day at a time because the API refused the big requests.
- Markets about pump.fun or memecoins were dropped before anything was read (blinding); nothing about the owner's
  bot was opened.

## Sources

| Source | URL | Used for |
|---|---|---|
| Polymarket Data API v2, trades (event and wallet shapes; the all-market feed for two months) | https://data-api.polymarket.com/v2/trades | every $5,000+ fill |
| Polymarket Data API v2, profit series | https://data-api.polymarket.com/v2/user-pnl | realised profit and volume by day, per wallet |
| Polymarket Gamma API, events and markets | https://gamma-api.polymarket.com/events/keyset, https://gamma-api.polymarket.com/markets | the event list; tags, results, close times |
| Polymarket order-book price history | https://clob.polymarket.com/prices-history | 1-minute midpoints around each copy |
| Polymarket docs (API, rate limits, fees) | https://docs.polymarket.com/api-reference/data-api/overview.md, https://docs.polymarket.com/trading/fees.md | fees, data windows |
| Half-spreads | research/quant/round5/predmarkets/TABLES.md (live books, Nov 30, 2026) | the spread cost |
| US Treasury daily bill rates | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv | T-bills |
| Yahoo Finance chart (SPY), Coinbase candles (BTC, SOL) | https://query1.finance.yahoo.com/v8/finance/chart/SPY, https://api.exchange.coinbase.com/products/BTC-USD/candles | comparisons |

All keyless, about one request a second, User-Agent "research-script". Wallets are named by short address only.

## Files and how to rerun

`PLAN.md` (plan and amendments), `RESULTS.md`, `TABLES_fit.md`, `TABLES_test.md`, `results_fit.json`,
`results_test.json`, `fit_choice.json`, `selections_short.json` (each month's picks, short addresses). Scripts:
`net.py`, `common.py`, `list_events.py`, `fetch_fills.py`, `fetch_feed.py`, `coverage.py`, `build_pool.py`,
`fetch_pnl.py`, `select_wallets.py`, `signals.py`, `fetch_markets.py`, `fetch_prices.py`, `fetch_bench.py`,
`score.py`, `selftest.py`; `probe_*.py` are the data checks done while writing the plan.

```
P=/home/user/ClaudeBot/.venv/bin/python; S=<an empty scratch folder>   # each download in its own new folder
$P -I list_events.py --out $S/events
$P -I fetch_fills.py --events $S/events/events.jsonl --out $S/evfills          # resumable
$P -I build_pool.py --feed $S/evfills --out $S/work
$P -I fetch_pnl.py --wallets $S/work/pool_wallets.txt --out $S/pnl
$P -I select_wallets.py --work $S/work --pnl $S/pnl
$P -I fetch_fills.py --wallets $S/work/selected_wallets.txt --out $S/wfills    # list = every wallet in selections.json
$P -I build_pool.py --feed $S/wfills --out $S/wbuild --no-pool
$P -I signals.py --work $S/work --fills $S/wbuild
$P -I fetch_markets.py --signals $S/work/signals.csv --out $S/markets
$P -I fetch_prices.py --signals $S/work/signals.csv --out $S/prices --period fit   # then --period test, then --null
$P -I fetch_bench.py --out $S/bench
$P -I score.py --work $S/work --markets $S/markets/markets.jsonl --prices $S/prices/prices.jsonl \
   --pnl $S/pnl/pnl.jsonl --tbill $S/bench/DTB3.csv --period fit
$P -I score.py ... --period test --null-prices $S/prices/null_prices.jsonl
$P -I selftest.py
```
