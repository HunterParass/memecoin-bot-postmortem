# Beginner trading folklore on BTC, SOL and SPY: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Do the five most-repeated beginner rules (CME gaps, RSI 30/70, MACD crosses, Bollinger Bands, buy the
dip) make money after costs on BTC, SOL and SPY, on years nobody looked at while writing this plan? And how do their
famous "hit rates" (e.g. "CME gaps fill 90% of the time") compare with the money they make?

Written at 20:00-20:30 UTC, Nov 30, 2026, before any price history was downloaded. Probing which sources answer
showed only HTTP status codes (Yahoo chart API, Binance public data, Coinbase: 200; Stooq: a JavaScript browser
check, so it is not used). No price or return of any kind had been read. Anything changed later goes in the
Amendments table at the end, with the time and whether it was decided before any of its data was read.

Long only (except the CME gap rule, which trades toward the gap in both directions, see 1.1), no leverage, 100% of
the money in each trade, one position at a time. Nothing is built or traded.

## 1. The rules, one standard setting each (sources read Nov 30, 2026)

No setting is tuned: each family uses its textbook setting. Each family's common variants are reported without a
verdict (section 7).

| # | Family | Source of the setting | The frozen rule |
|---|---|---|---|
| 1 | **CME gap** (BTC only) | Cointelegraph, "What are Bitcoin CME gaps?" (gap = CME BTC futures Friday close vs the next open; "more than 98% of gaps eventually fill"); CoinMarketCap Academy, "What are Bitcoin CME gaps and how to trade them" (trade toward the gap, target = the CME close; "at least 65% of CME gaps are filled eventually"; no stop or size given) | At the CME reopen (Sunday 17:00 Chicago time), if BTC is below Friday's CME close (16:00 Chicago), buy; if above, sell short. Target: Friday's close level (exit there when the price reaches it). If not reached, exit at the next Friday 16:00 Chicago (the end of the CME week). Every weekend gap, any size. |
| 2 | **RSI(14) 30/70** | Wilder, *New Concepts in Technical Trading Systems* (1978): 14 periods, 70/30 levels; Fidelity Learning Center, "Relative Strength Index (RSI)": "overbought when above 70 and oversold when below 30"; the plain buy-below-30 / sell-above-70 strategy as in the *Python for Finance Cookbook* (Packt, 2020), "testing a long/short strategy" | Daily. Flat and RSI(14) closes below 30: buy at the next open. Long and RSI(14) closes above 70: sell at the next open. |
| 3 | **MACD(12,26,9)** | Appel (1979); Fidelity Learning Center, "MACD": 12- and 26-period EMAs, 9-period signal line ("the default"); "MACD line crosses from below to above the signal line ... bullish", "from above to below ... bearish" | Daily. MACD line crosses above its signal line at a close: buy at the next open. Crosses below: sell at the next open. |
| 4 | **Bollinger Bands(20,2)** | Bollinger, *Bollinger on Bollinger Bands* (2001); Fidelity Learning Center, "Bollinger Bands": "The default values are 20 for period, and 2 for standard deviations"; the popular "buy below the lower band, exit at the middle band" mean-reversion rule (TradingView public "Bollinger Bands Strategy" scripts; QuantsEdge, "Mean Reversion Strategy": "the middle-band exit is the most common approach") | Daily. Flat and the close is below the lower band (20-day average minus 2 standard deviations): buy at the next open. Long and the close is at or above the middle band (the 20-day average): sell at the next open. |
| 5 | **Buy the dip (10%)** | Fidelity, "Stock market correction": "a drop of at least 10% from recent market highs" (the textbook "correction"); the "recent high" read as the 52-week high | Daily. Flat and the close is at least 10% below the highest close of the last 52 weeks (365 days crypto, 252 trading days SPY; since the data begins if shorter): buy at the next open, with that 52-week high as the target. Long and the close is at or above the target: sell at the next open. No stop, no time limit ("it always comes back"). |

Source URLs: cointelegraph.com/explained/what-bitcoin-cme-gaps-are-and-how-they-influence-price-movements (read
via its TradingView news copy); coinmarketcap.com/academy/article/what-are-bitcoin-cme-gaps-and-how-to-trade-them;
tradingview.com/chart/BTC1!/PGH7UhIZ-90-of-CME-gaps-have-filled-in-the-past-Bitcoin-CME ("90% of CME gaps have filled
at least by a spike", Nov 2021); ledger.com/academy/topics/economics-and-regulation/cme-gap-funding-rates ("70-80%",
citing NewsBTC; 24/7 since May 29, 2026); finance.yahoo.com/markets/crypto/articles/bitcoin-first-cme-gap-free-174649486.html
("70% to more than 90%"); fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/
rsi, .../macd, .../bollinger-bands; fidelity.com/learning-center/smart-money/stock-market-correction;
en.wikipedia.org/wiki/Relative_strength_index (Wilder's 14 periods and 70/30);
quantsedge.gitbook.io/quantsedge-docs/trading-strategies/strategy-mean-reversion.

Exact formulas (all on daily closes, computed over the whole history so they are warm at each period's start):
RSI = 100 - 100 / (1 + avg gain / avg loss) with Wilder smoothing (1/14 weight), seeded by the simple average of the
first 14 changes. MACD = EMA12 - EMA26 (EMA weight 2/(n+1), seeded with the first close); signal = EMA9 of MACD; a
cross up at close t means MACD > signal at t and MACD <= signal at t-1. Bollinger: middle = 20-day simple average;
bands = middle +- 2 x the population standard deviation of the same 20 closes.

**CME gap, in detail.** CME's bitcoin futures stopped trading from Friday 16:00 to Sunday 17:00 Chicago time; BTC
keeps trading elsewhere, so the futures chart shows a "gap" between Friday's close and Sunday's open. CME moved its
crypto futures to 24/7 trading on May 29, 2026 (Ledger Academy, "CME gap" article, Aug 10, 2026; BeInCrypto via Yahoo
Finance, May 31, 2026), so the last weekend gap is the one of Friday May 22, 2026. Two measurements:
- **The claim (fill rate), on the CME futures chart:** Yahoo's front-month BTC=F daily bars. Gap = the open of the
  first bar after a weekend against the close of the last bar before it (pairs of consecutive bars that straddle a
  Saturday, Friday on or before 2026-05-22). An up-gap is filled when a later daily low (from the first bar after the
  weekend) is at or below the Friday close; a down-gap when a daily high is at or above it. Reported: share filled in
  the first session, by the end of the same CME week, within 4 weeks, and by the data's end; days to fill. Weekends
  after a contract's expiry (last Friday of the month) are flagged: the continuous chart rolls to the next contract
  there, so part of that "gap" is the roll; shown with and without them.
- **The trade (the money), on spot BTC (Binance BTCUSDT hourly):** a beginner can't trade a $90,000-a-lot CME
  contract with $2,000, and the CME chart's daily bars don't say when within a day a fill happened. The trade uses the
  spot price at the CME times: F = the close of the hourly candle ending Friday 16:00 Chicago, S = the open of the
  hourly candle starting Sunday 17:00 Chicago (America/Chicago time zone, so daylight saving is followed). S < F: buy
  at S; S > F: short at S; S = F: no trade. Exit at F in the first hourly candle (from the entry candle on) whose high
  (long) or low (short) reaches F; otherwise at the close of the hourly candle ending the next Friday 16:00 Chicago.
  Every weekend, holidays ignored (spot trades anyway). The spot gap's fill rate is reported too, next to the
  futures chart's, with how often the two agree on the gap's direction.

## 2. Execution and accounting (all rules)

- Signals are read at a daily close; the trade happens at the **next day's open** (crypto: Binance UTC days, the
  next open is the same instant as the close, a few minutes later in practice; SPY: the next session's open).
  Data rule fixed now: if Yahoo's SPY open is missing, or equal to the close, on more than 2% of a calendar year's days,
  that year's SPY trades execute at the next close instead (checked before any return; logged in `checks.json`).
- **Each period starts flat.** Signals use indicators computed with earlier data, so a rule can buy on the first day of
  a period if its entry condition holds. A position still open at a period's end is valued at the last close, with no
  exit cost, and listed as "open at the end".
- Value while in = the asset's total return (SPY: price plus dividends on the ex-date; crypto: the USDT price, USDT
  taken as $1); while out, cash (section 4). Daily equity is marked at each daily close (crypto: 00:00 UTC; the CME
  rule's hourly path is marked there too).
- A short (CME rule only) gains 1 - exit/entry on the money put in; its funding and borrow are ignored (on Binance
  perpetuals a short usually receives funding, so ignoring it is slightly conservative).

## 3. Data (public, keyless, about one request a second, User-Agent "research-script/1.0")

| What | Source | Span |
|---|---|---|
| BTCUSDT, SOLUSDT hourly candles (daily candles are built from them: UTC days) | data.binance.vision, `data/spot/monthly/klines/<SYM>/1h/` plus the daily folder for Nov 1-29, 2026 | BTC 2017-08-17, SOL 2020-08-11, to 2026-11-29 |
| SPY daily open/high/low/close (split-adjusted) and dividends | Yahoo chart API `query1/2.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2=<now>&interval=1d&events=div,split` | 1993-01-29 to 2026-11-27 |
| 13-week T-bill rate (cash for SPY) | Yahoo chart API, `^IRX` (discount rate, %) | 1960s on |
| CME bitcoin futures, front month, daily | Yahoo chart API, `BTC=F` | from 2017-12-18 |
| Second source, prices only | Coinbase Exchange public daily candles (BTC-USD, SOL-USD; one window in 2022 and one in 2026); stockanalysis.com history API (SPY, last 10 years) | samples |

Raw files go to the scratch folder (`.../scratchpad/r8folklore/<source>/`, each source in its own new empty folder),
never into the repo, and are deleted at the end. Binance timestamps switch from milliseconds to microseconds in 2025;
both are handled.

**Checks, on prices only, before any return (`checks.json`):** missing hours and days counted (a daily candle is
built only from a full 24 hours, otherwise flagged; at most 0.5% of days may be partial, else stop); Binance daily vs
Coinbase (close within 0.5% expected; USDT vs USD); Yahoo SPY vs stockanalysis on common days (within 0.05% expected);
SPY open quality (the 2% rule above); BTC=F against spot BTC at Friday 16:00 / Sunday 17:00 Chicago (the futures
premium should be small and steady); whether BTC=F shows weekend bars after May 2026. **Data rule fixed now:** if two
sources disagree by more than 0.5% on more than 1% of common days, I stop, find out why and log the fix as an
amendment before going on.

## 4. Periods, costs and cash (fixed now)

**Periods.** Nothing is tuned, so the early period is a first look ("report"), and the later one is scored once.
- BTC: report **2018-01-01 to 2022-11-30**; score **2022-12-01 to 2026-11-29** (the CME rule: weekends whose Friday is in
  the period; the last gap is May 22, 2026).
- SOL: report **2020-10-12** (two months after Binance listed it, for the indicators to settle) **to 2022-11-30**;
  score **2022-12-01 to 2026-11-29**.
- SPY: report **1993-05-03** (about three months after SPY's launch) **to 2016-12-30**; score **2017-01-03 to
  2026-11-27** (today's bar is unfinished).

**Costs (each side, every buy and every sell, including short entries and exits):**
- Crypto: 0.10% exchange fee + 0.05% slippage = **0.15% a side** (0.30% a round trip).
- SPY: 0.02% + 0.01% slippage = **0.03% a side**.
- Holding pays one entry cost at the start of each period.

**Cash while out:** SPY rules earn the 13-week T-bill rate (`^IRX` / 100 / 252 per trading day, last value carried
over missing days). Crypto rules earn 0 (stablecoins on an exchange); a sensitivity at 5% a year (USDC lending) is
shown.

## 5. Benchmarks and nulls

- **Holding** the same asset over the same period (SPY with dividends; BTC; SOL unstaked) is the benchmark of the bar.
  Also shown, not tested: staked SOL (holding SOL plus ~5% a year), and the memecoin rule (about -5% a trade, from the
  project's own earlier work; nothing about it is read here).
- **Random timing (the null):** 10,000 random placements of the rule's own trades on the scored period: the same
  number of trades with the same lengths (and, for the CME rule, the same long/short side), in a random order, at
  random non-overlapping times (the idle time between them is split uniformly at random); the same costs per trade.
  Daily rules on the daily grid; the CME rule on the hourly grid.

## 6. The bar (fixed now)

There are **k = 13 tests**: RSI, MACD, Bollinger and dip on BTC, SOL and SPY (12), and the CME gap rule on BTC (1).
Level: **P < 0.05 / 13 = 0.0038**. A rule passes on an asset only if all three hold on the scored period:
1. **More money than holding:** yearly growth (CAGR) above holding's. P_ret from a paired circular block bootstrap of
   the weekly net returns of rule and holding (weeks Monday-Sunday UTC for crypto, calendar weeks for SPY; blocks of 4
   weeks; 10,000 resamples; one-sided, centred: P = (1 + #{d* - d >= d}) / 10,001).
2. **Better Sharpe than holding:** weekly mean over standard deviation of the excess return (over cash: 0 for crypto,
   T-bills for SPY), times sqrt(52); P_sharpe by the same bootstrap.
3. **Beats random timing:** P_rand = (1 + # random placements with a total net return >= the rule's) / 10,001.

The rule's P is the largest of the three. Verdicts: **"passes"** (all three below 0.0038); **"no evidence"**
otherwise, stated in money. Every number is also reported on the report period, where no verdict is given.

## 7. What gets reported (RESULTS.md, TABLES.md, results.json)

Per rule, asset and period: trades and trades a year; **hit rate** (share of closed trades that made money, before
and after costs); average win and average loss (net, %); average trade (net); net total return and yearly growth;
time in market; worst drawdown (daily, peak to trough, % and dollars on $2,000); **$2,000 at the start becomes ...**
(rule, holding, random timing's median); Sharpe; trades still open at the end; a one-line verdict a beginner can
remember. For the CME gap: the fill rates (futures chart and spot), time to fill, the biggest unfilled gaps, and the
trade's long side and short side separately. For the dip: the share of dips that got back to the old high, and how
long it took. Next to each: the famous claim and its source.

**Variants, reported without a verdict (nothing else will be added):**
- RSI: buy when RSI crosses back above 30, sell when it crosses back below 70 (the "confirmation" version).
- MACD: only buy crosses that happen below the zero line.
- Bollinger: exit at the upper band instead of the middle (Fidelity's example target).
- Dip: 20% instead of 10% (the "bear market" definition); and 10% with a fixed one-year hold instead of waiting for the
  old high.
- CME: the long side only (buy weekend drops; a spot account can't short); no time limit (hold until filled, one
  position at a time); gaps of 1% or more only.
- Sensitivities for all frozen rules: trading at the signal's own close (a perfect, instant beginner); zero costs
  (the edge before costs); crypto cash at 5%; bootstrap blocks of 1 and 13 weeks.

If something passes: a forward paper test is sketched (what to record, how long, the bar); nothing is built.

## 8. Order of work and commits

1. This plan (commit, before any data). 2. `fetch.sh` downloads; `checks.py` writes `checks.json` (prices only).
3. `selftest.py`: the indicators against hand-computed values, the next-open timing, costs, the CME fill logic, the
random placement (keeps the number of trades, their lengths and time in market) and the bootstrap, on synthetic
data. 4. `report_period.py` computes the report periods only (it cuts the data at 2022-11-30 / 2016-12-30 before
computing anything) and writes `report_period.json`; then `frozen.json` records every frozen choice and the code's
hash (commit before scoring). 5. `score.py` runs once on the scored periods and writes `results.json`; `report.py`
makes `TABLES.md`; RESULTS.md (commit).

Known before starting, from general knowledge (not from this data): the big crypto falls (2018, 2022), BTC's new highs
in 2021, 2024 and 2025; SPY's falls in 2000-02, 2008, 2020 and 2022; and that earlier rounds here found nothing that
beats holding after costs (their "The answer" sections were read; their rule tables were not used to pick anything).
Round 6's trend study already covered moving-average trend rules; round 6's bots study tested a different "buy the
dip" (one day's fall, fixed hold).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 20:13 | **Data rule triggered (partial days), investigated, method unchanged.** Days with fewer than 24 hourly candles: BTC 27 of 1,795 days (1.5%) and SOL 9 of 780 (1.2%) in the report periods, over the 0.5% limit (scored periods: 1 day each, 0.07%). Cause: Binance downtime (no trading), e.g. the Feb 8-9, 2018 outage and the May 2019 halt. Binance's own daily candles, downloaded for the 22 + 8 months concerned, match the candles built from hourly data on 663 of 666 BTC days and all 242 SOL days (25 of 28 and 10 of 10 partial days); the 3 others are Feb 9-11, 2018, right after the outage (up to 2.2%), where Binance's daily file looks shifted. Decision: keep the candles built from hourly data, with no change to any rule. | Yes: prices only, no return computed. |
| Nov 30, 20:13 | **Loader fix (a bug, not a plan change):** Yahoo stamps BTC=F's daily bars at midnight New York time; turning them into dates with the fixed offset Yahoo reports moved every summer bar back one day (Fridays showed up as Thursdays). Dates now use the exchange's time zone with daylight saving. SPY and ^IRX are stamped mid-morning, so their dates were already right. | Yes. |
| Nov 30, 20:16 | **Bug fix in a variant (no verdict):** the CME "no time limit" variant held a short through a BTC rally and showed a -271% drawdown, which is impossible: a short now loses at most all its money ("wiped" when the price doubles, as an exchange would close it) and its daily value is floored at 0. The frozen CME rule holds at most 5 days and can't hit this. | No: seen in the report period's numbers (never the scored period's). |
| Nov 30, 20:13 | **Data notes, not changes.** (1) SPY opens fail the 2% rule in 1993, 1994 and 1995, so by section 2 those years trade at the next close (report period only). (2) Yahoo's BTC=F Monday open matches spot BTC at Sunday 17:00 Chicago (log-ratio spread 0.86%, against 1.26% at 18:00 and 3.5% at Monday 09:00): it is the CME reopen, as assumed. Its Friday close tracks spot at 15:00 Chicago a little better than at 16:00 (spread 1.18% against 1.34%), i.e. it is probably CME's daily settlement price (set around 15:00), which is what most charts show as the close; the futures-chart fill rates are measured from that close, as planned. (3) BTC=F shows no weekend bars at all, also after May 29, 2026; the May 22, 2026 cut-off stays. | Yes: prices only. |
