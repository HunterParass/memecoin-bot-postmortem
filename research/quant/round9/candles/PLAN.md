# Japanese candlestick patterns on crypto and SPY/QQQ: the plan, fixed before any price was read (Dec 1, 2026)

**Question.** Do the standard candlestick patterns (hammer, hanging man, engulfing, doji, morning/evening star,
three white soldiers, three black crows, piercing line, dark cloud cover, and the other textbook ones below) predict
the next 1-10 bars' returns? Does trading them in the textbook direction beat holding and random entries after costs,
on years that were not used to choose anything? And how do their famous hit rates compare with the money they make?

Written 14:15-15:00 UTC, Dec 1, 2026. Before writing it I probed the sources for their formats only: HTTP status
codes, JSON keys, row counts and first/last dates (Nasdaq's SPY/QQQ chart replies: 200, keys open/high/low/close/
volume, SPY from 1993-01-29, QQQ from 1999-03-10, to 2026-11-30; Nasdaq's dividend reply for SPY: empty;
stockanalysis.com dividends: only the last 20; CoinMarketCap's historical listing for 2017-12-31: 200, its rank and
symbol columns read; Treasury CSV headers; the Binance archive listing for BTCUSDT 4h: monthly files 2017-08 to
2026-10). No price, return or volume was read. I also read TA-Lib's C source for the pattern rules (section 2).
Changes after this commit go in the Amendments table with the time and "before any of its data was read?".

Long only (no shorting), no leverage. Nothing is built or traded.

Known before starting, from general knowledge (not from this data): crypto's big falls (2018, 2022) and BTC's new
highs (2021, 2024, 2025); SPY's falls in 2000-02, 2008, 2020 and 2022; Marshall, Young & Rose (2006) found no value
in candlesticks on the Dow stocks; earlier rounds here found nothing that beats holding after costs (their "The
answer" sections were read; round 8's folklore study, RSI/MACD/Bollinger/CME gaps/buy-the-dip, was read for its
method only; its tables were not used to choose anything).

## 1. Data (public, keyless; generic User-Agent "research-script"; gentle pace)

| What | Source | Span |
|---|---|---|
| Crypto 4-hour candles (open, high, low, close, volume) | data.binance.vision spot archive: `data/spot/monthly/klines/<BASE>USDT/4h/` (Nov 2026 from `data/spot/daily/klines/.../4h/`, the monthly file is not out yet) | Dec 2017 (warm-up) to Nov 30, 2026 |
| Which pairs exist and when | the archive's S3 listing (`s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=...`): file names only | |
| Crypto daily candles | built from the 4-hour candles: UTC days (open of the 00:00 candle, highest high, lowest low, close of the 20:00 candle) | |
| Coin ranking for the universe | CoinMarketCap's public historical listing (`api.coinmarketcap.com/data-api/v3/cryptocurrency/listings/historical?date=<D>&limit=60&start=1&convertId=2781`), ranks and symbols | 9 year-end snapshots |
| SPY, QQQ daily open/high/low/close (split-adjusted) | Nasdaq's public chart API through curl (`api.nasdaq.com/api/quote/<T>/chart?assetclass=etf&fromdate=1990-01-01&todate=2026-11-30`), 2+ s between requests | SPY 1993-01-29, QQQ 1999-03-10, to Nov 30, 2026 |
| SPY, QQQ dividends (ex-date, amount) | Yahoo chart API `events=div` (one request each; Nasdaq and stockanalysis.com have no full dividend history), 5 minutes' wait after any 429. If Yahoo will not serve them by the fitting run, returns are price-only for strategy and holding alike, and holding's missing dividends are stated next to the numbers | |
| Cross-check (prices only) | Yahoo chart API, SPY and QQQ daily (the same two requests); Binance's own 1d candles for BTCUSDT and ETHUSDT, three months (2018-02, 2022-05, 2026-10) | |
| Cash for SPY/QQQ | US Treasury daily bill rates CSV (13-week coupon equivalent), 2002 on; the Treasury's daily yield curve CSV ("3 Mo") for 1993-2001 (the bill rate files start in 2002). FRED is refused on this network | |

Raw files go to a scratch folder read from the environment variable `R9CANDLES_RAW` (outside the repository), each
source in its own new, empty sub-folder; they are never committed and are deleted at the end.

### 1.1 The crypto universe (fixed now, from names only)

For each calendar year Y = 2018 ... 2026: CoinMarketCap's top 60 by market cap on the last Sunday of December of
Y-1 (2017-12-31, 2018-12-30, 2019-12-29, 2020-12-27, 2021-12-26, 2022-12-25, 2023-12-31, 2024-12-29, 2025-12-28).
Walking down the ranking, a coin is taken if (a) it is not excluded (below), and (b) it has a Binance spot USDT pair
in the archive with its first 4-hour candle on or before June 30 of Y and its last on or after January 1 of Y. The
first **20** such coins are year Y's universe, plus **BTC, ETH and SOL** whenever they are not among them (SOL from
its Binance listing, Aug 2020). A coin listed on Binance during the first half of Y joins at its first candle.
Delisted pairs stay in until their last candle (the archive keeps them), so crashes like LUNA (May 2022) count.

- Excluded: stablecoins and fiat (USDT, USDC, BUSD, DAI, TUSD, PAX/USDP, UST/USTC, USDe, FDUSD, PYUSD, USDS, USD1,
  USDD, FRAX, GUSD, EUR, ...); gold and other pegged tokens (PAXG, XAUT); wrapped, bridged and liquid-staking tokens
  (WBTC, WETH, stETH, wstETH, weETH, WBETH, BETH, BTCB, cbBTC, ...); leveraged tokens (UP/DOWN/BULL/BEAR); tokenized
  stocks; pump.fun tokens and pump.fun's own token (PUMP, PNUT, ACT, GOAT, MOODENG, FARTCOIN, CHILLGUY, ZEREBRO,
  SWARMS, VINE, GRIFFAIN, ALCH, PIPPIN, USELESS and any other coin first launched on pump.fun); any coin whose first
  Binance day is on or after 2026-10-17 (the project's blinding date; none can be, given rule (b)); and any ticker
  that spells an AI firm or model name (a script filter with the words stored encoded, so no such name is written).
- Name mapping (CoinMarketCap symbol -> Binance base, decided from names only): BCH -> BCC (to Nov 2018), BCHABC,
  then BCH; BSV -> BCHSV, then BSV; MIOTA -> IOTA; VEN -> VEN, then VET; MATIC -> MATIC, then POL; EGLD -> ERD, then
  EGLD; RNDR/RENDER -> RNDR, then RENDER; FTM -> FTM, then S; BTT -> BTT (old), then BTTC; otherwise the same symbol.
  Symbol clashes are not mapped: CoinMarketCap's 2017 "BCC" is BitConnect, not Binance's BCC (Bitcoin Cash). A
  renamed pair is a new series (not stitched). A series is cut at any gap of more than 3 days in its candles (e.g.
  a delisting and a later relisting under the same symbol); the part after the gap is out for the rest of that year.
- Each coin's membership in year Y is a **slot** (from its first candle in Y, or Jan 1, to its last candle in Y, or
  Dec 31). Slots of the same coin in consecutive years join up (no trade at the year boundary when it stays in).

### 1.2 Checks on prices only, before any return (`checks.json`)

- Crypto: missing 4-hour candles counted per pair; a UTC day built from fewer than 6 candles is flagged (if more
  than 0.5% of a pair's days are partial, I look at why and log it before going on). Daily candles built from 4-hour
  ones must equal Binance's own 1d candles on the sample months (open, high, low, close within 0.01%).
- SPY/QQQ: Nasdaq vs Yahoo on common days: closes within 0.1% (after split adjustment) on at least 99% of days,
  else I stop, find out why and log it. Opens compared the same way (reported). Open quality per year: share of
  days with a missing or non-positive open, or open = high = low = close. **Data rule fixed now:** a calendar year
  with more than 2% such days is left out of SPY/QQQ pattern work (fit statistics included); bars whose open or
  close lies outside [low, high] get high/low widened to include them (counted).

## 2. The patterns: TA-Lib's rules (Nison's patterns as coded in the most common open-source TA library)

Source: TA-Lib's C source (`github.com/TA-Lib/ta-lib`, branch main, files `src/ta_func/ta_CDL*.c` and
`src/ta_common/ta_global.c`, read Dec 1, 2026; SHA-256 of each file in `frozen.json`), with its default candle
settings. Nison: *Japanese Candlestick Charting Techniques* (1991; 2nd ed. 2001). TA-Lib's own notes say the trend
must be checked by the user; I add the trend rule of 2.3.

### 2.1 Definitions (bar i; O, H, L, C = open, high, low, close)

Body B = |C - O|; white if C >= O, black otherwise; upper shadow US = H - max(O, C); lower shadow LS = min(O, C) - L;
range R = H - L. Averages always use the bars **before** the bar being judged (TA-Lib's convention), never the bar
itself:
- BodyLong(i): B(i) > mean B over i-10..i-1. BodyShort(i): B(i) < mean B over i-10..i-1 (<= where TA-Lib uses <=, noted).
- Doji(i): B(i) <= 0.1 x mean R over i-10..i-1.
- ShadowLong: shadow > B of the same candle. ShadowVeryShort(i): shadow < 0.1 x mean R over i-10..i-1.
- Near(j) = 0.2 x mean R over j-5..j-1; Far(j) = 0.6 x mean R over j-5..j-1.

### 2.2 The 16 directional signals (signal bar = the pattern's last candle, i)

| # | Pattern | Direction | Rule (TA-Lib) | Crypto change (24/7: an open equals the prior close) |
|---|---|---|---|---|
| 1 | Hammer | bullish | B(i) BodyShort; LS(i) > B(i); US(i) ShadowVeryShort; min(O,C)(i) <= L(i-1) + Near(i-1) | none |
| 2 | Hanging man | bearish | same shape; min(O,C)(i) >= H(i-1) - Near(i-1) | none |
| 3 | Inverted hammer | bullish | max(O,C)(i) < min(O,C)(i-1) (body gap down); B BodyShort; US > B; LS ShadowVeryShort | gap: <= |
| 4 | Shooting star | bearish | min(O,C)(i) > max(O,C)(i-1) (body gap up); B BodyShort; US > B; LS ShadowVeryShort | gap: >= |
| 5 | Bullish engulfing | bullish | i-1 black, i white; (C(i) >= O(i-1) and O(i) < C(i-1)) or (C(i) > O(i-1) and O(i) <= C(i-1)) | none |
| 6 | Bearish engulfing | bearish | i-1 white, i black; (O(i) >= C(i-1) and C(i) < O(i-1)) or (O(i) > C(i-1) and C(i) <= O(i-1)) | none |
| 7 | Piercing line | bullish | i-1 black, BodyLong(i-1); i white, BodyLong(i); O(i) < L(i-1); C(i) < O(i-1); C(i) > C(i-1) + 0.5 B(i-1) | O(i) <= C(i-1) |
| 8 | Dark cloud cover | bearish | i-1 white, BodyLong(i-1); i black; O(i) > H(i-1); C(i) > O(i-1); C(i) < C(i-1) - 0.5 B(i-1) | O(i) >= C(i-1) |
| 9 | Morning star | bullish | i-2 black, BodyLong(i-2); i-1 B <= BodyShort average; both O and C of i-1 below both O and C of i-2; i white, B(i) > BodyShort average; C(i) > C(i-2) + 0.3 B(i-2) | "below": <= |
| 10 | Evening star | bearish | mirror: i-2 white long; i-1 short, body above i-2's body; i black, B(i) > BodyShort average; C(i) < C(i-2) - 0.3 B(i-2) | "above": >= |
| 11 | Three white soldiers | bullish | i-2, i-1, i white; each US ShadowVeryShort; C rising; O(i-1) > O(i-2) and O(i-1) <= C(i-2) + Near(i-2); O(i) > O(i-1) and O(i) <= C(i-1) + Near(i-1); B(i-1) > B(i-2) - Far(i-2); B(i) > B(i-1) - Far(i-1); B(i) > BodyShort average | none |
| 12 | Three black crows | bearish | i-3 white; i-2, i-1, i black; O(i-1) inside (C(i-2), O(i-2)); O(i) inside (C(i-1), O(i-1)); H(i-3) > C(i-2); C falling; each LS ShadowVeryShort | "inside": the lower end inclusive (open at the prior close counts) |
| 13 | Bullish harami | bullish | i-1 black, BodyLong(i-1); B(i) <= BodyShort average; body of i within the body of i-1 (one end may touch) | none |
| 14 | Bearish harami | bearish | i-1 white, BodyLong(i-1); same | none |
| 15 | Doji after a fall | bullish | Doji(i) and a downtrend before it | none |
| 16 | Doji after a rise | bearish | Doji(i) and an uptrend before it ("doji at tops", Nison) | none |

SPY and QQQ use TA-Lib's rules exactly (they gap overnight). Crypto uses the change in the last column, because on a
24/7 exchange each candle opens at the previous close, so TA-Lib's gap conditions (rows 3, 4, 7-10, 12) can almost
never hold. How often the strict versions fire on crypto is reported (frequency only). Penetration settings are
TA-Lib's defaults (0.3 for stars; 0.5 for dark cloud cover). TA-Lib's weaker "80" outputs (one end equal) count as
signals.

### 2.3 Trend context (Nison: a reversal pattern needs a trend to reverse)

Marshall, Young & Rose (2006) follow Morris (1995, *Candlestick Charting Explained*) and use a **10-day
exponential moving average** to set the prior trend. Coded here: EMA10 of closes (weight 2/11, seeded with the
simple average of the first 10 closes), read at the bar j just before the pattern's first candle (j = i-1 for
one-candle patterns, i-2 for two, i-3 for three, i-4 for three black crows, whose first candle is TA-Lib's white
i-3). **Downtrend: C(j) < EMA10(j). Uptrend: C(j) > EMA10(j).** Bullish patterns need a downtrend, bearish ones an
uptrend. Bars are the market's own bars (4-hour patterns use a 10-bar EMA of 4-hour closes).

## 3. Trading rules (the textbook direction, long only)

A signal is known at the close of bar i; the trade happens at the **open of bar i+1** (crypto: the same moment as
the close; SPY/QQQ: the next morning). A hold of H bars runs from the open of bar i+1 to the open of bar i+1+H.
Value while in = the asset's price return (SPY/QQQ plus dividends on ex-dates); while out, cash (section 5).

- **"Buy" rule** (bullish patterns): long from the open after a bullish signal for H bars; a new bullish signal
  while long extends the exit to H bars after it.
- **"Sell" rule** (bearish patterns, for someone who holds the coin): hold, but sell at the open after a bearish
  signal and buy back H bars later; a new bearish signal while out extends it.
- **"Both" rule** (all patterns pooled; spot only): buy at the open after a bullish signal; sell at the open after a
  bearish signal or H bars after the last bullish signal, whichever comes first. A bar with both kinds of signal
  counts the net number (more bullish = bullish); a tie does nothing.

**Portfolio.** In each test every slot (coin-year, or SPY / QQQ) gets an equal share of the money and follows the
rule on its own; shares are re-equalized every bar at no cost (the same for the rule, holding and the random null).
A slot that ends (delisting, leaving the universe) sells at the end of its last bar (the next open, or the last close if the pair stops trading) with the exit cost.

## 4. Periods (about 2/3 to fit, the rest scored once)

| Market | Fit (choices made here) | Scored once |
|---|---|---|
| Crypto daily and 4-hour | 2018-01-01 to 2023-12-31 (6.0 years) | 2024-01-01 to 2026-11-30 (2.9 years) |
| SPY, QQQ daily | 1993-02-01 (SPY) / 1999-03-10 (QQQ) to 2015-12-31 (about 23 years) | 2016-01-04 to 2026-11-30 (10.9 years) |

Each period starts flat (the "sell" rule starts holding), with indicators warmed up on earlier data.

## 5. Costs and cash (each side, every buy and every sell)

- Crypto: **0.10% fee** (Binance spot, regular users, maker and taker 0.1000%: binance.com/en/fee/schedule) **+ 0.05%
  slippage = 0.15% a side** (0.30% a round trip), as in round 8's folklore study.
- SPY/QQQ: **0.02% + 0.01% slippage = 0.03% a side** (US brokers charge no commission; a 1-cent spread on SPY or QQQ
  is about 0.002%, so this is generous).
- Holding pays the entry cost once per slot. Cash while out: crypto 0% (USDT on an exchange; 5% a year shown as a
  sensitivity); SPY/QQQ the 13-week T-bill rate / 252 per trading day.

## 6. Tests (k = 5), each fitted on its fit period and then scored once

| Test | Market | Rule | Patterns |
|---|---|---|---|
| T1 | Crypto daily | Buy | bullish (1, 3, 5, 7, 9, 11, 13, 15) |
| T2 | Crypto daily | Sell | bearish (2, 4, 6, 8, 10, 12, 14, 16) |
| T3 | Crypto daily | Both | all 16 |
| T4 | Crypto 4-hour | Both | all 16 |
| T5 | SPY + QQQ daily | Both | all 16 |

**Fitting (the only choices; on the fit period; deterministic, seed 20261201):** for each hold H in {1, 2, 3, 5, 10}
bars:
1. Keep a pattern if it had at least 30 fit-period signals in the test's market and its signals beat its coins'
   own drift in the textbook direction: mean of d x (R_H - m_H) > 0, where R_H = log(open(i+1+H) / open(i+1)), m_H =
   the same slot's mean R_H over all its fit-period bars, d = +1 bullish, -1 bearish.
2. Run the test's rule with the kept patterns and H on the fit period; compute D_hold = mean daily net return of
   the rule's portfolio minus holding's, and D_rand = the rule's mean bar net return minus the mean over 200 random
   placements (section 7).
3. H is the one with the largest min(D_hold, D_rand) (ties: the shorter H). If no pattern is kept for any H, the
   test has no trades and gets "no evidence" on the scored period.
The kept patterns, H and the code's hash are written to `frozen.json` and committed before the scored period is run.

## 7. Nulls and the bar (fixed now)

- **Holding:** the same slots always in (equal shares, the entry cost once).
- **Random entries:** 10,000 random placements of the rule's own trades: in each slot, the same number of trades (or
  times out, for the "sell" rule) with the same lengths in bars, in a random order, at random non-overlapping times
  within the slot's scored bars (the idle time split uniformly at random), with the same costs. Statistic: the
  portfolio's mean bar net return (4-hour bars for T4).
- **The bar: level 0.05 / 5 = 0.01.** A test passes only if, on the scored period, all hold:
  1. the rule's mean daily net return is above holding's, with **P_hold < 0.01**: circular block bootstrap of the
     daily differences (blocks of 20 days, 10,000 resamples, centred: P = (1 + #{mean* - mean >= mean}) / 10,001);
     the **uncentred position** (share of resamples with a mean difference <= 0) is reported next to it;
  2. **P_rand < 0.01**: (1 + #{random placements with a mean bar net return >= the rule's}) / 10,001 (this is the
     uncentred position of the rule among random entries).
  Daily returns: 4-hour portfolio returns compounded within each UTC day. Overlapping holds are handled because
  every test is a daily portfolio series. Otherwise: "no evidence", stated in money.

## 8. What gets reported (RESULTS.md, TABLES.md, results.json)

- Per pattern, market and period (no verdicts): signals, signals per coin per year, and for H = 1, 2, 3, 5, 10 the
  **hit rate** (share of signals followed by a move in the textbook direction) next to the **base rate** (the same
  share for all bars), the hit rate after a round trip's costs, the mean move in the textbook direction, its excess
  over the coin's drift (with a standard error clustered by signal day), and the net money per trade. Strict
  TA-Lib (no crypto change) counts on crypto. The share of (pattern, H) cells that beat drift on the scored period.
- The five frozen tests on the scored period, once: CAGR, total return, time in market, trades a year, hit rate,
  worst drawdown, Sharpe, P_hold (centred and uncentred), P_rand, and **$2,000 at the start becomes ...** (rule,
  holding, random entries' median). The same numbers on the fit period (no verdict).
- Variants, no verdict: all 16 patterns with no selection at every H (both periods); crypto cash at 5%; bootstrap
  blocks of 5 and 60 days; the "buy" and "sell" rules on 4-hour and SPY/QQQ; trading at the signal bar's own close.
- Context: T-bills, holding BTC, SOL and SPY, staked SOL (~5% a year on top of SOL), the memecoin rule (about -5% a
  trade, from the project's earlier work; nothing about it is read here); what it takes with $700-$2,000.
- The popular claims next to the measured hit rates (quoted with sources when RESULTS.md is written).

## 9. Order of work and commits

1. This plan (commit, before any data). 2. `fetch.py` downloads; `checks.py` writes `checks.json` (prices only).
3. `selftest.py`: every pattern on hand-made candles (fires, and a near miss does not), the EMA, trend reading,
   positions for the three rules, costs, the random placement (keeps counts, lengths and time in market) and the
   bootstrap. 4. `fit.py` (it cuts the data at the fit period's end before computing anything) writes `fit.json`
   and `frozen.json` (commit). 5. `score.py` runs once on the scored periods and writes `results.json`; `report.py`
   writes `TABLES.md`; RESULTS.md (commit). Raw downloads are deleted at the end.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 14:30 | **Clarification of the fit score (section 6, step 3).** D_hold is a mean *daily* difference and D_rand a mean *bar* difference; for the 4-hour test they are in different units, so D_rand is converted to a per-day figure (times the number of bars per day) before taking min(D_hold, D_rand). Daily tests are unchanged. | Yes: no return of any kind had been computed. |
| Dec 1, 14:38 | **Data rules triggered, investigated, method unchanged** (`checks.json`). (1) Nasdaq's SPY and QQQ opens are 0 on every day until April 2000, so by section 1.2 the years 1993-2000 (SPY) and 1999-2000 (QQQ) are out: the SPY/QQQ fit period is in effect **2001-01-02 to 2015-12-31** (15 years; the scored period is unchanged). All 1,802 + 297 bars whose high/low had to be widened are in those years. (2) QQQ's closes agree with Yahoo's within 0.1% on 97.8% of days, under the 99% bar: 141 of the 152 disagreeing days are in 1999-2000 (already out); on 2001-2026 the agreement is 99.8%. SPY: 99.7%. Nasdaq stays the price source. (3) 13 crypto pairs have more than 0.5% partial days (most 1-2%; VEN 15%, 5 of its 33 days, around its token swap): Binance's 2018-2019 outages, listing and delisting days, and VEN's swap. Daily candles built from 4-hour ones equal Binance's own daily candles on all 180 sample days. All but one of these days (POL's listing day, Sep 2024) are in the fit period. Kept as they are, as in round 8's folklore study. (4) The 2018 universe has 16 coins: only 16 of CoinMarketCap's top 60 had a Binance USDT pair in the first half of 2018. | Yes: prices only, no return computed. |
| Dec 1, 14:40 | **Fit done, choices frozen (`frozen.json`).** Before freezing, `score.py` was run once on the fit period only (`--dry-fit`, a mechanics check; its output stays in the raw folder): it showed holding SPY/QQQ as "nan" in the context table because of the zero opens before 2001, so the context's SPY/QQQ holding is now computed close to close (dividends included) from 2001. No test, rule or choice changed (the frozen choices are identical before and after). | Yes for the scored period: nothing after 2023-12-31 (crypto) or 2015-12-31 (SPY/QQQ) had been computed. |
| Dec 1, 14:30 | **Implementation note (no rule change).** A slot's last bar runs to the next open. With `fit.py` cutting every series at the fit period's end, the last fit bar ends at its own close instead of the first scored bar's open (the same price on crypto). | Yes. |
