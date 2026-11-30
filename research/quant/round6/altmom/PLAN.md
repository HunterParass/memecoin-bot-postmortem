# Crypto momentum, rotation and new listings: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does rotating into the crypto coins that rose most recently (momentum), or buying coins when Binance
first lists them, beat simply holding BTC (and holding SOL) after costs, on years the rule wasn't tuned on?

Written Nov 30, 2026 (~15:00 UTC), before any price was downloaded. What had been looked at: the list of symbol
names and file months on data.binance.vision, the exchangeInfo symbol list (names, base/quote, status), whether the
public klines API serves delisted pairs (it does: dates only were printed), and the five papers below. No price,
return or volume was read. Nothing below changes after scoring starts; later changes go in the Amendments table.

Proposal only: no account, login, key, wallet, payment or trade. Public keyless endpoints only, one request a second,
User-Agent "research-script". Nothing about pump.fun or the owner's bot is opened.

## 1. Sources (each read)

| Rule | Source | What it reports |
|---|---|---|
| 1 Cross-sectional momentum | Liu, Tsyvinski & Wu (2022), "Common Risk Factors in Cryptocurrency", Journal of Finance 77(2) 1133-1177 (NBER WP 25882, May 2019) | 1,707 coins from CoinMarketCap, 2014-2018, market cap > $1M. Weekly quintile sorts, value-weighted, rebalanced weekly. Top-minus-bottom quintile: +2.7% a week (1-week momentum), +3.3% (2-week), +4.1% (3-week, t 2.7), +2.5% (4-week). Top quintile alone: +2.1% to +4.3% a week. Stronger among the larger coins (+4.2% a week above median size, +0.6% below). Costs not modelled. |
| 2 Time-series momentum | Liu & Tsyvinski (2021), "Risks and Returns of Cryptocurrency", Review of Financial Studies 34(6) 2689-2727 (NBER WP 24877, Aug 2018) | Bitcoin 2011-2018: this week's return predicts the next 1-4 weeks' (coefficients 0.19, 0.22, 0.21, 0.09). Weeks after a top-quintile week returned 11.2% vs 2.6% after a bottom-quintile week. Also daily momentum (1 day ahead). |
| 3 Short-term reversal | Zaremba, Bilgin, Long, Mercik & Szczygielski (2021), "Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets", International Review of Financial Analysis 78, 101908; Bianchi, Babiak & Dickerson (2022), "Trading volume and liquidity provision in cryptocurrency markets", Journal of Banking & Finance (Riksbank WP 413) | 3,600+ coins: coins that fell most yesterday beat those that rose most, at the **1-day** horizon; the effect lives in illiquid coins, and "the handful of largest and most tradeable coins" show daily momentum instead. Bianchi et al.: the daily reversal pays +2.2% a day equal-weighted, +0.6% value-weighted, before costs, concentrated in low-volume pairs. At 1 week the cross-sectional papers report momentum, not reversal (Liu et al. above). So the reversal is tested at 1 day (as reported) and, for completeness, at 1 week. |
| 4 Altcoin season | Blockchaincenter's Altcoin Season Index (https://www.blockchaincenter.net/en/altcoin-season-index/): "If 75% of the Top 50 coins performed better than Bitcoin over the last season (90 days) it is Altcoin Season"; 25 or below is Bitcoin season. A practitioner rule, no paper. | |
| 5 New listings | Li, Luo, Wang & Wei (2024), "Cryptocurrency Listings on Cryptocurrency Exchanges", SSRN 4715718 (extended abstract at AFT 2025) | 300 Binance listings 2017-2021: +22.7% mean (+10.1% median) on the **announcement** day, using prices from other exchanges before Binance trading starts; no reversal at 5-180 days. Note: a Binance spot buyer can only buy once Binance trading opens, after the announcement pop. |

## 2. Data

- **Daily klines, every Binance USDT spot pair ever listed.** The list of pairs is the union of the symbol folders
  in data.binance.vision's monthly spot klines (S3 listing: 776 USDT pairs) and the public exchangeInfo (789 USDT
  pairs: 532 trading, 257 halted/delisted, status BREAK): 790 pairs, 775 in both. After the exclusions below,
  **587 pairs are kept: 392 still trading, 195 delisted** (`universe_counts.txt`). Only one kept pair (NBTUSDT) is
  missing from exchangeInfo; 14 pairs are in exchangeInfo only (all tokenized stocks, excluded). Downloads:
  - pairs exchangeInfo knows (trading or delisted): the public klines API `data-api.binance.vision/api/v3/klines`
    (1d, 1,000 candles a request). It is Binance's own public market-data host; using it instead of one zip per
    month cuts ~25,000 requests to ~2,000. **Cross-check:** one random month of data.binance.vision zips for 20
    random pairs must match the API candle for candle (open time, OHLC, quote volume).
  - pairs only on data.binance.vision: its monthly 1d zips.
- **Hourly klines:** BTCUSDT from Dec 2017, and each new listing's first 48 hours (API, or the listing month's 1h zip).
- **First day of other quote pairs** (BTC, ETH, BNB, BUSD, FDUSD, ... pairs of the same coin): one 1-candle request
  each, date kept only, to know whether the USDT pair's first day was the coin's first Binance day.
- Last candle used: Nov 29, 2026 (the daily candle opening on Nov 30 is dropped).
- **Survivorship:** delisted pairs stay in both sources (checked: the API serves BREAK pairs; files remain on
  data.binance.vision). Reported: how many pairs ever listed were delisted by Nov 2026, how many pairs appear in only
  one source, and spot checks of famous delistings. A held coin that stops trading is sold at its last close (with
  the worst slippage bucket) and the money sits in cash. Pairs that vanished from both sources cannot be priced:
  a limit, reported as such.
- Raw downloads live in the scratchpad (`r6altmom/`, one folder per source) and are deleted at the end.

## 3. Universe rules

1. **Coins only.** Excluded by base asset: stablecoins, fiat and pegged tokens (USDC, BUSD, TUSD, FDUSD, DAI, USDP/
   PAX, UST/USTC, EUR, GBP, AUD, TRY, ..., PAXG); wrapped and staked tokens (WBTC, WBETH, BETH, BNSOL, ...);
   leveraged tokens (a base ending in UP/DOWN/BULL/BEAR whose stem is another listed base, plus BULL and BEAR);
   tokenized stocks, ETFs and RWA dollars (120 names ending in B, such as AAPLB and SPYB, listed from 2026 and
   grouped together in exchangeInfo; fixed by name, before any price, in `universe.py`). FRAX is left out with the
   stablecoins (the name has meant both Frax's stablecoin and its renamed governance token). The full list of
   excluded names is printed by `fetch_klines.py plan` and kept in `universe_counts.txt`.
2. **BLINDING.** Every pair whose first Binance day is on or after **2026-10-17** is excluded entirely and never
   downloaded (judged from file names: first monthly file, and for October 2026 the first daily file name). The
   listing shows that every USDT pair that started on or after Oct 17, 2026 is a tokenized stock (excluded anyway);
   no crypto pair started in that window.
3. **Eligible in week t** (or on day d, for the daily rules): at least 35 days since the pair's first candle; the
   median daily USDT volume over the 30 days before t (missing days count as 0) **>= $5M**; a price at t and at each
   lookback point. Relistings: a gap of more than 7 days without candles splits a pair's history; after the gap it
   needs 35 new days again.
4. The pool's size each week is reported. If fewer than 2N coins are eligible, "top N" holds the top half of the
   pool (at least 1 coin); the weeks where this happens are counted.

## 4. Definitions

- **Week:** Monday 00:00 UTC to the next Monday 00:00 UTC. **Price at t** = the close of the daily candle ending at
  t (Sunday's close; equals Monday's open), forward-filled over gaps of up to 7 days. Trades happen at that price
  (plus costs). Weekly return of a coin = P(t+7d)/P(t) - 1.
- **Past L-week return** at t = P(t)/P(t - 7L days) - 1, known at t.
- **Delisting during a week:** the coin is sold at its last close; the rest of the week is cash.
- **Cash** earns 0 (USDT; yields ignored).
- **Weights:** equal weight among held coins, fully rebalanced every week (every day for the daily rule).

## 5. Rules and variants (39 in all; the training years pick one per rule: k = 5 scored)

| # | Rule | Grid (training picks one) | Count |
|---|---|---|---|
| 1 | **Cross-sectional momentum, long only:** each week hold the N eligible coins with the highest past L-week return | N in {5, 10, 20} x L in {1, 2, 3, 4} weeks | 12 |
| 2 | **Time-series momentum:** (a) hold BTC only when BTC's past L-week return is > 0, else cash; (b) each eligible coin gets 1/pool of the money when its own past L-week return is > 0, the rest is cash | universe {BTC, every eligible coin} x L in {1, 2, 3, 4} | 8 |
| 3 | **Short-term reversal, long only:** hold the N eligible coins with the lowest past return | (a) past 1 day, held 1 day, rebalanced daily; (b) past 1 week, held 1 week; x N in {5, 10, 20} | 6 |
| 4 | **Altcoin season rotation** between BTC and an equal-weight basket of the 10 eligible alts (not BTC) with the highest 30-day median volume | (a) hold the basket when its past L-week return beats BTC's, L in {1, 2, 4, 13}; (b) the index rule: share of the top 50 eligible alts by volume (with 91+ days of history; all of them if fewer) whose 90-day return beats BTC's; >= 75% switch to the basket, <= 25% switch to BTC, in between keep the last holding (start in BTC) | 5 |
| 5 | **New listings:** buy a coin on its first Binance spot day in USDT, sell after h days | entry {about an hour after trading opens = the close of the first 1-hour candle; the first day's close; the second day's close} x h in {1, 7, 30} days | 9 |

3 weeks is added to the brief's 1, 2 and 4 because it is Liu, Tsyvinski & Wu's main measure (their largest spread).
The cross-sectional **long-short** (top quintile minus bottom quintile, equal weight, L in {1, 2, 3, 4}) is reported
as context only, before and after costs, with no borrowing fee (a beginner can't easily run it). The first trade
price of the first day (the daily open) is reported as context only: nobody can count on buying the first print.

**New listings in detail.** A listing counts when the coin's first Binance spot day D (earliest first candle over all
its quote pairs) is the USDT pair's first day, D is from 2018-01-01 to 2026-10-16, and the pair is not a rename,
token swap, redenomination or relisting of a coin already on Binance (MATIC to POL, FTM to S, RNDR to RENDER, LUNA's
relaunch, ...). Renames are flagged from names and dates (an older USDT pair stopping within 30 days of the new
pair's first day) and decided by hand from Binance's announcements as I know them, helped by one check that uses
only what a buyer knows at entry: whether the new pair's first price equals the old pair's last price times a power
of 10 (within 5%). Decided before any listing's return is read; the list goes in `renames.json`. A coin that
returns under the same symbol after a gap of more than 7 days (LUNA's relaunch) is a relisting and is left out.
Exit: the daily close of day D+h (first-hour and first-close entries) or D+1+h (second-close entry), or the last
close if the coin is delisted earlier. Each trade is compared with BTC bought and
sold at the same moments (BTC's hourly close for the first-hour entry), and with the average coin of that day's
eligible pool over the same days (bought at the previous daily close for the first-hour entry).

## 6. Costs (per side)

- **Fee:** 0.10% (Binance taker, no BNB discount).
- **Slippage by the coin's median daily USDT volume over the previous 30 days:** >= $100M: 0.05%; $20-100M: 0.10%;
  $5-20M: 0.25%; under $5M (forced exits, delisting sales): 0.50%.
- **New listings:** the first-hour entry pays 0.50%; the first-day-close entry the bucket of the first day's volume;
  the second-day-close entry the bucket of the median of days 1-2; the exit the bucket of the days available.
- Weekly cost = sum over coins of |target weight - drifted weight| x (fee + slippage). Holding BTC or SOL pays one
  buy and one sale. Taxes not modelled.

## 7. Nulls

1. **Holding BTC** (and holding SOL; SOL from its listing in Aug 2020): bought once at the start, sold at the end.
2. **Random picks, same size and turnover:** 1,000 simulated portfolios. Each week a simulated portfolio holds the
   same number of coins as the rule, drops coins that left the pool, swaps out as many more at random as the rule
   swapped that week, and fills from the same eligible pool at random; same costs. For rules that hold BTC or not
   (2a) and BTC-or-basket (4), the null keeps the rule's number of invested (or basket) weeks but shuffles which
   weeks. The comparison series is the average over the 1,000 of each week's log return. For new listings: the
   average coin of that day's pool over the same days.
3. **Equal-weight basket** of all eligible coins, rebalanced weekly, with costs.
Staking SOL (~5% a year paid in SOL) and the memecoin rule (~-5% a trade) are quoted for comparison only.

## 8. Time split

- **Fit:** weeks starting 2018-01-01 to 2023-11-27 (309 weeks); listings with D from 2018-01-01 to 2023-11-30.
- **Scored once:** weeks starting 2023-12-04 to 2026-11-23 (156 weeks, last one ending Nov 30, 2026 00:00 UTC);
  listings with D from 2023-12-01 to 2026-10-16.
- For each rule the fit years pick the variant with the **highest mean weekly log return after costs** (the highest
  compounded growth); for new listings, the highest mean per-trade log return minus BTC's. The five picks go in
  `frozen.json`, committed before the scored years are computed. Then the scored years are computed once, for all
  39 variants.
- **After publication** (context, overlaps the fit years): each rule's frozen pick from the journal publication
  (Liu & Tsyvinski June 2021; Liu, Tsyvinski & Wu April 2022; Zaremba et al. 2021-11; Li et al. Feb 2024) and from
  the working paper (Aug 2018; May 2019) to Nov 2026.

## 9. The bar (fixed now)

k = 5 scored tests (one frozen pick per rule), so the bar is **P < 0.05/5 = 0.01**, one-sided. A rule **passes**
only if, on the scored years, both:
1. its mean weekly log return after costs beats **holding BTC**'s (so it ended with more money), P < 0.01; and
2. it beats the **random-pick null**, P < 0.01.

P values: circular block bootstrap of the weekly differences (blocks of 4 weeks, 10,000 resamples, seed 20261130),
centred at zero; P = share of resampled means at or above the observed mean. For new listings: the per-trade log
difference (coin net of costs minus BTC; minus the pool average), resampling whole listing months. Every variant's
numbers are reported whether it passes or not; only the five frozen picks can pass.

## 10. Reported

For every variant, fit and scored years: yearly return after costs, worst drawdown (weekly marks), mean weekly
turnover (buys plus sells as a share of the money) and the yearly cost drag, coins held a week and pool size
(min/median/max), the P values against BTC and the random null, the result without the best 1% of weeks (best 1% of
trades for listings), and dollars from $2,000.
Calendar-year returns for the frozen picks, BTC, SOL and the equal-weight basket. Robustness for the frozen picks
(context only, not part of the bar): trading one day later (Tuesday 00:00), and double costs. New listings: per-trade
mean and median, share beating BTC, trades a year, $100 a listing added up.

## 11. Files

`common.py` (HTTP, paths), `selftest.py` (the engine, null and bootstrap on made-up numbers), `universe.py` (rules
3.1-3.2), `list_symbols.py` (names and months), `fetch_klines.py` (downloads), `prepare.py` (panel, eligibility,
listings), `study.py` (rules, nulls, bootstrap; `--period fit` then `--period scored`), `report.py` (tables).
Results: `results_fit.json`, `frozen.json`, `results_scored.json`, `RESULTS.md`.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-11-30 15:34 | PUMP (pump.fun's own token) is left out of the universe: the brief says to open nothing about pump.fun. Its daily file was fetched by the bulk download and is deleted unread. | Yes |
| 2026-11-30 15:35 | Data check added: list every close-to-close change beyond 20x either way (across gaps of up to 7 days) to catch redenominations that keep the symbol. A confirmed one splits the pair's history like a long gap: sold at the last price before, eligible again 35 days after. | Partly: the check reads only those single-day changes, no rule's returns |
| 2026-11-30 16:05 | The turnover figure is buys plus sells as a share of the money (as section 10 says); the fit file's field name was changed to say so. A label only: no number changed. | n/a (no data involved) |
| 2026-11-30 16:47 | renames.json: the hand list (38 symbols) plus 4 found from the flags (STMX, SKY, MANTRA, GRAM). The 30-day 'ended near' flag is too wide to use alone (delisting waves) and the 5% price check matches by chance, so decisions are by name and date. | Yes (no listing's return read) |
