# Volume spikes: do stocks and coins with an unusually busy day or week beat similar ones? The plan (Dec 1, 2026)

Round 9, `research/quant/round9/volspike/`. Written and committed on Dec 1, 2026 (UTC) **before any price, return,
volume or T-bill rate was read**. Later changes go in the Amendments table at the end, with the time and whether
they were made before any of the affected data was read.

## 1. The question

Do S&P 500 stocks (and, separately, the ~50 largest Binance coins) with an unusually high-volume day or week (against
their own last 50 days) and a small price move beat similar stocks or coins with normal volume over the next 5-50
days, after costs, on years not used to choose anything? And the beginner's versions: "a big up move on high volume
is a buy signal" and "a big down move on high volume is capitulation: buy".

Background:
- Gervais, Kaniel & Mingelgrin (2001), "The High-Volume Return Premium", Journal of Finance 56(3), 877-919. NYSE
  stocks, Aug 1963 - Dec 1996, closes from CRSP. A stock is "high (low) volume" when its volume on the last day of a
  50-day interval is in the top (bottom) 10% of the interval's 50 daily volumes (weekly version: its last week's
  volume is the highest (lowest) of the interval's 10 weeks). High-volume stocks beat low-volume ones over the next
  20 trading days: for the largest third of NYSE stocks about +0.50% per dollar long (long high, short low), for the
  smallest third about +0.94%, and more when the formation-period return was "normal" (the middle 40% of the
  interval's own returns). The authors call it an attention (visibility) effect, and note that one-way costs of
  about 0.2% would wipe out most of it unless trades are made with limit orders.
- Campbell, Grossman & Wang (1993, Quarterly Journal of Economics) and Conrad, Hameed & Niden (1994, Journal of
  Finance): large price moves on high volume tend to partly reverse. That is the academic side of "capitulation".
- Kaniel, Ozoguz & Starks (2012, Journal of Financial Economics): the premium shows up in most of 41 countries.

Closest earlier work here (methods read, not redone): round 8's S&P 500 anomalies study (`round8/anomalies`: the
member list, Nasdaq prices and the cost tiers reused here), round 8's attention study (`round8/wikiattn`:
Wikipedia views and next-week crypto returns) and round 6's altcoin study (`round6/altmom`: the Binance universe
rules reused here). None of them used volume shocks. Round 9's sister studies are not in this branch yet.

## 2. Data (public, keyless, gentle)

Every request is made with `curl`, User-Agent `research-script` (no name or contact; never changed to get round a
limit), one at a time. Raw downloads go to the scratch folder named by the environment variable `R9VOLSPIKE_RAW`
(one new folder per source), are never committed and are deleted at the end.

| What | Source | Span |
|---|---|---|
| S&P 500 membership, point in time; ticker -> company | round 8 PEAD study's committed `members.csv.gz`, `universe_tickers.csv`, `ticker_cik.csv`, `ticker_overrides.csv`, used exactly as round 8's anomalies study used them (a company counts once; share classes once; reused tickers dropped) | 2004 - Nov 2026 |
| Stock prices and volumes | Nasdaq's public chart endpoint (`api.nasdaq.com/api/quote/<T>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30`; SPY with `assetclass=etf`): split-adjusted daily close and share volume (round 8 found the volumes split-adjusted), price only (no dividends). One request per ticker, at least 2 s apart | Jan 2003 - Nov 30, 2026 |
| Names Nasdaq lacks | Yahoo's chart API, one request per symbol, 3 s apart, waiting 5 minutes after any 429 (close and volume, split-adjusted, price only) | |
| Coins | Binance daily spot candles for every kept USDT pair, from `data-api.binance.vision/api/v3/klines` (Binance's public market-data host; serves delisted pairs). Cross-check: one random month of `data.binance.vision` monthly zip files for 20 random pairs must match candle for candle | Jul 2017 - Nov 29, 2026 |
| T-bills | US Treasury daily bill rates CSV (13-week coupon equivalent), one file a year | 2003 - 2026 |

### 2a. Stocks

- Trading days = SPY's Nasdaq days. A missing close is filled from the last close for at most 5 trading days
  (return 0, volume missing); a longer gap means the stock is not trading. A one-day move of more than 10x up or
  down ends the earlier part of the series (a bad stitch). Round 8's fixes to Nasdaq's closes are reused: unadjusted
  spin-offs get a return of 0 that day (JCI 2007-06-29, WY 2010-07-20, EXPE 2011-12-21, ABT 2013-01-02, HON
  2026-06-29); one bad print is replaced by the close before (GIS 2010-06-08).
- **Survivorship (measured, reported):** Nasdaq has no history for most companies that were taken over or went
  bust. Reported: the share of member-days priced, by year (round 8 found ~53% in 2005, ~82% in 2017, ~99% in 2026).
  Likely direction: the missing companies include take-over targets (high volume, a jump: mostly removed by the
  small-move filter, but their run-ups are missing) and failing firms (high volume on big falls, then further
  falls): **the "down on high volume" rule (T5) is flattered most**, since the worst capitulations that kept falling
  are the ones missing. The random null draws from the same survivors, so the comparison with it is fairer than the
  one with the index. The gap is larger in the fit years than in the scored years.
- **Data check before any return** (to `checks.json`): coverage by year; member-day moves beyond +-50% listed (price
  only) and any new unadjusted spin-off or bad print fixed by the two rules above and logged as an amendment;
  member-days with a close but zero or missing volume; whether volume is continuous across a few known splits.

### 2b. Coins

- **Which pairs count** (`universe.py`, fixed from the list of pair names before any price): Binance USDT spot pairs
  in exchangeInfo or the data.binance.vision archive (793). Left out by base asset, as in round 6: stablecoins,
  fiat and pegged tokens (29), wrapped and staked tokens (4), leveraged tokens (50), tokenized stocks (121).
  Added here: pump.fun's own token and tokens launched on pump.fun or as 2024-2026 Solana memecoins (PUMP, PNUT,
  ACT, BOME, PENGU; TRUMP stays: it launched through Meteora, not pump.fun, as in round 8's attention study; WIF and
  BONK stay: launched before pump.fun existed), and 5 names caught by the name filter (`common.py`). **579 pairs
  kept** (384 trading, 194 delisted, 1 archive only). A pair with no candle before Oct 17, 2026 is never fetched
  beyond that request (blinding; such a pair could never enter the universe anyway, which needs 57 days of history).
- Volume: base-asset volume (coins traded, the analogue of shares) for the shock; quote volume (USDT) for size and
  costs. Close = the daily candle's close (00:00 UTC). Last candle used: Nov 29, 2026.
- Each symbol is its own series (renamed coins start again and need 57 days of history). A gap of more than 7 days
  without candles, or a same-symbol day-over-day change above 20x or below 1/20 (a redenomination), splits the
  history; the later part needs 57 new days. A coin held when its candles stop is sold at its last close (0.50%
  slippage) and that money is cash (0) until its sub-account next trades.
- **Universe on a decision day:** a kept pair with a candle that day and on at least 54 of the 57 days ending it,
  whose median daily quote volume over the 50 baseline days (section 3) is at least $5M; the 50 such pairs with the
  highest median baseline quote volume (all of them if fewer). Its size is reported by year.

## 3. Definitions (only data known at the decision close)

Stocks count trading days; coins count calendar days (they trade every day). For a decision day t:
- **Windows:** "day" = day t alone; "week" = stocks the 5 trading days ending t, coins the 7 days ending t.
- **Reference (baseline):** the 50 days before the window. For the week window it is cut into 10 periods of 5
  trading days (stocks) or 7 periods of 7 days plus one extra day dropped (coins: 49 days, 7 weeks).
- **The paper's classes (used by T1-T3):** volume V of the window (sum over its days) against the same-length
  periods of the reference. **High volume** = V above at least 90% of the reference periods (day: at least 45 of the
  50 days; stock week: at least 9 of 10 weeks; coin week: at least 6 of 7 weeks, the closest to 90%). **Low** =
  below at least 90%. **Normal** = neither. **Normal return** (the paper's middle 40%) = the window's return is above
  at least 30% and at most 70% of the reference periods' returns (day: 15-35 of 50; stock week: 3-7 of 10; coin week:
  2-5 of 7). This is the "small price move".
- A period's volume is the average daily volume over its days with a real close (a filled day has no volume); a
  period with no such day does not count among the reference periods.
- **Shock (continuous, for the relation tables):** S = ln(average daily volume in the window / average daily volume
  over the 50 reference days).
- **The beginner's events (T4, T5), on any day e:** volume ratio = V(e) / average daily volume over the 50 days
  before e (the "50-day average volume" line on most charts); z = ln(close e / close e-1) / (standard deviation of
  daily log returns over the same 50 days). **Up on high volume:** z >= 2 and ratio >= 2. **Down on high volume:**
  z <= -2 and ratio >= 2.
- **Size (for the random null):** median daily dollar (quote) volume over the 50 reference days; quintiles among
  that day's eligible stocks (coins).
- **Eligible stock on day t:** an S&P 500 member that day (round 8's membership rule), a real close on t and on at
  least 52 of the 55 trading days ending t, positive volume on those days, and a real close on the trade day.

## 4. Trading

- **Stocks:** signals at the close of day t (weekly tests: t = the last trading day of each calendar week; event
  tests: every trading day); trade at the close of the **next** trading day (market-on-close), because the day's
  full volume is known only after its close. **Coins:** trade at the close of the signal candle (the next candle's
  open, 00:00 UTC, when the volume is known), as in rounds 6 and 8.
- **Holds and sub-accounts (Jegadeesh-Titman style, so holds can overlap):** with a hold of K decision steps the
  money is split into K sub-accounts; at each decision i, sub-account i mod K sells what it holds and buys cohort i
  in equal weights, then holds it unchanged (weights drift) until decision i + K. Weekly tests step a week; event
  tests step a day (a hold of H days = H sub-accounts; each day's events go to that day's sub-account).
- **An empty cohort** (no stock or coin qualifies; for T2, either leg empty): the sub-account holds the benchmark
  instead (section 5; for T2, cash at 0), so it adds nothing to the difference.
- **Costs per side, on the traded amount** (turnover = the change from the drifted weights to the new weights):
  - Stocks: $0 commission (US online brokers since Oct 2019). Half-spread and slippage by the stock's median daily
    dollar volume over the 63 trading days before the trade: >= $500M 0.05%, $100-500M 0.10%, below $100M 0.20%,
    plus 0.05% slippage on every trade; all doubled on a trade day the stock moved more than 4% close to close
    (round 8's tiers; quoted half-spreads of S&P 500 stocks are usually a few hundredths of a percent, so these are
    on the high side). A stock that stops trading is sold at its last close at 0.25%. Shorts (T2) also pay a borrow
    fee of 0.50% a year on the short leg (S&P 500 stocks are "general collateral", usually well under that; D'Avolio
    2002, Journal of Financial Economics).
  - Coins: Binance's regular spot fee 0.10% per side (no BNB discount; https://www.binance.com/en/fee/schedule) plus
    slippage by the coin's median baseline quote volume: >= $100M 0.05%, $20-100M 0.10%, $5-20M 0.25%; a forced
    exit 0.50% (rounds 6 and 8's levels).
- **Stress check (no verdict):** every cost doubled.

## 5. The five frozen tests (k = 5)

| # | Test | Picks (cohort at each decision) | Benchmark |
|---|---|---|---|
| T1 | **Stocks, the paper's long-only portfolio** | eligible stocks with high volume and a normal return | the equal-weight index of eligible S&P 500 members |
| T2 | **Stocks, long-short** | long T1's picks, short the low-volume normal-return stocks; each leg 100% of the sub-account (no net market bet) | zero (cash) |
| T3 | **Coins, long-only** | universe coins with high volume and a normal return (a decision with fewer than 10 normal-return coins is empty) | the equal-weight basket of the universe |
| T4 | **"Up on high volume = buy"**, two arms: stocks, coins | every eligible stock (universe coin) with an up-on-high-volume event that day | the equal-weight index (basket) |
| T5 | **"Down on high volume = capitulation, buy"**, two arms | every eligible stock (universe coin) with a down-on-high-volume event that day | the equal-weight index (basket) |

The direction is fixed in advance (buy high volume; buy the events), whatever the fit years show.

**Fit grid (each test chooses on its fit years only):** T1, T2: window {day, week} x hold {1, 2, 4, 10} weeks (5-50
trading days), 8 points each. T3: window {day, week} x hold {1, 2, 4, 7} weeks (7-49 days), 8 points. T4, T5, each
arm: hold {5, 10, 20, 50} days (trading days for stocks, calendar days for coins), 4 points. The choice is the point
with the highest fit-period mean weekly log return minus the benchmark's, after costs (T2: the mean weekly log
return of the long-short account). Every grid point is reported. The choices go to `frozen.json`, committed before
the scored years are run.

**Benchmarks in detail.** Stocks: the equal-weight average of all eligible members' daily returns (rebalanced
daily), less 0.20% a year (an equal-weight S&P 500 fund's fee); idle sub-accounts hold it, switching in and out of it
is free (like a fund). Coins: there is no such fund, so the basket is the universe in equal weights bought by the
same K sub-accounts at the same times and paying the same costs; idle sub-accounts hold that basket.

## 6. Nulls

1. **The benchmark** (above): the equal-weight index or basket. Also reported: holding SPY, BTC, SOL; T-bills.
2. **Random picks of similar size on the same days (1,000 paths per test or arm, seed 20261201):** the same
   sub-accounts, days, holds and cost rules, but each pick is replaced by a random eligible stock (coin) from the same
   size quintile that day, drawn without replacement within the cohort:
   - T1, T3: from the normal-return **normal-volume** stocks (coins): "similar stocks with normal volume";
   - T2: both legs drawn that way (a random long-short with the same leg sizes);
   - T4, T5: from all eligible stocks (coins) that day (any move, any volume).
   If a quintile runs out, the draw comes from the whole pool.

## 7. Time split

- **Stocks:** fit = decisions from Jan 1, 2004 to Dec 31, 2018 (15 years, 66%); scored = decisions from Jan 1, 2019
  to Nov 30, 2026 (7.9 years).
- **Coins:** fit = decisions from Jan 1, 2018 to Dec 31, 2023 (6 years, 67%); scored = Jan 1, 2024 to Nov 29, 2026
  (2.9 years).
- Each period is run separately and starts empty: only that period's cohorts are traded (sub-accounts not yet
  started hold the benchmark); cohorts still open at the end are valued at the last close. The scored period is run
  once, after `frozen.json` is committed.

## 8. The bar

On the scored weeks, for T1, T2, T3 (alpha = 0.05 / 5 = 0.01) and for each arm of T4 and T5 (alpha = 0.01 / 2 =
0.005, so each test's own false-alarm rate stays at 0.01):
1. **Beat the benchmark:** the mean weekly difference in log growth (rule minus benchmark, after costs; T2: the
   long-short account's weekly log return) is above zero, with a **centred** circular block bootstrap P below alpha
   (the series minus its mean, 4-week blocks, 10,000 resamples; P = the share of resampled means at or above the
   observed mean). Weeks: stocks Friday close to Friday close, coins Sunday close to Sunday close. The series is the
   whole portfolio's, so overlapping holds are handled at the portfolio level.
2. **Beat the random null:** the **uncentred position** - the share of the 1,000 random paths whose scored log
   growth (T1, T3-T5: minus the benchmark's; T2: the account's own) is at least the rule's, counted as (n + 1) /
   1,001 - is below alpha.

Both must hold. A rule that passes would still need a registered forward paper test (and the owner's yes) before
any money.

Also reported (no verdict): the percentile form of the bootstrap (share of raw resampled means at or below 0);
2-, 8- and 13-week blocks; costs doubled; stocks traded at the signal day's own close (the paper's timing); coins
traded one day later; each long-only rule against holding BTC (coins) or SPY (stocks); turnover. **Self-test:**
the false-alarm rate of the bootstrap on 200 pairs of random paths (each pair's weekly difference has a true mean
of zero), for T1 and T5's stock arm.

## 9. What gets reported

1. Data checks and survivorship (coverage by year), the crypto universe's size by year, the cross-check.
2. **The fit-period relation first** (before any choice): mean next-5/10/20/50-day returns (coins 7/14/28/49)
   against the equal-weight universe, by shock decile (stocks) or quintile (coins), for all eligible names and for
   normal-return names, day and week windows; the paper's High/Normal/Low classes among normal-return names; and
   for the beginner's events, a table of the day's move (z buckets) by volume ratio (below 1, 1-2, 2+).
3. The fit grid and the frozen choices.
4. Each frozen test on the scored period, once: yearly growth, worst fall, Sharpe (against T-bills), the bootstrap
   P, the random-null position, the verdict; positions held, weekly turnover and yearly cost; $2,000 at the start
   and at the end; and what a $2,000 account can actually hold (fractional shares; Binance's 5 USDT minimum order).
5. Context (no verdict): the same relation tables on the scored period; a practical small version of T1 (the 5
   picks with the biggest shock each week); for T4 and T5, the same moves on normal volume (ratio below 1.5), to see
   whether volume adds anything.
6. The owner's other options over the same scored periods: T-bills, holding SPY (price only; dividends add about
   1.3-1.8% a year), BTC, SOL, SOL staked (~5% a year added), and the memecoin rule (about -5% a trade).

## 10. Rules kept

No pump.fun token, nothing about the owner's bot, its journal or `research/shadow*`; no secrets; no accounts, keys,
payments or trades. Names: any ticker or name containing an AI model's or lab's name is dropped by script before
download (`common.py`, stored only as hashes) and never written. Heavy work runs with `nice -n 10`, one core.

## 11. Seen or known before this plan

- Seen: the brief; `ideas.md` sections 1 and 3; the method sections of round 8's anomalies, attention and PEAD
  studies and round 6's altcoin study (plans, file formats, the anomalies study's data check: coverage by year and
  that Nasdaq volumes are split-adjusted); Binance's exchangeInfo and the data.binance.vision file listing (pair
  names, statuses, the 5 USDT minimum order; no candle); status codes of each source; the field names of one Nasdaq
  chart response (no value printed; deleted); the 1998 working-paper text of Gervais, Kaniel & Mingelgrin (method and
  headline numbers quoted in section 1).
- Known: from round 8's attention study's plan, that an equal mix of liquid Binance coins lost about 55% a year from
  Dec 2023 to Nov 2026 while BTC made about +14% a year, and BTC is near $60,000 after a top above $110,000 in Oct
  2025; general knowledge of markets in 2019-2026 (US stocks rose strongly; the 2020 crash and rebound). The scored
  years are therefore not blind to the researcher; that is why every choice is mechanical and made on fit years.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 14:25 | Clarification: "the 50 baseline days" for the coin universe, the size quintiles and the coin slippage tier always means the 50 days before the **week** window (stocks: trading days t-54 to t-5; coins: days t-56 to t-7), for every test, so that each decision day has one universe and one size ranking whatever window or event is tested. | Yes: downloads had started; no price, volume or return file had been opened. |
| Dec 1, 14:35 | Coins: a same-symbol fall below 1/20 in a day splits the history only right after a trading halt (a gap of 2 or more days), as a redenomination would; without a halt it is a real crash and stays a loss for whoever holds it (splitting it would sell the coin at the pre-crash price). A rise above 20x and a gap of more than 7 days still split. Every move beyond 20x either way is listed in `checks.json` and looked at before any return is computed. Also: a decision's reference needs at least 80% of its periods with a volume (and a return) to classify a name (a data rule the eligibility filter already almost always meets). | Yes: no price file had been opened. |
| Dec 1, 15:24 | A name needs a size (median dollar volume over at least 40 of its 50 baseline days) to be picked or drawn by the random null, which matches by size; the stock fit run stopped on one short pick without one. Both fit grids were rerun from scratch with this rule before `frozen.json` was committed. Also: Yahoo answered 429 for BF.B, FNMA, ANSS and BRK.B (one request each, 5-minute waits); they stay unpriced. | Fit years read (the coin fit grid had run); scored years not run. |
| Dec 1, 15:27 | The first scored run stopped in the helper that prices the owner's other options (SOL has no Binance price in Jan 2019), before any scored result was printed or saved. Only that helper was fixed (SOL is left blank before its listing) and the same frozen run was started again, unchanged. | No scored result had been seen. |
