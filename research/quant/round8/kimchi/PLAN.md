# The kimchi premium: the plan, fixed before any premium or return was computed (Nov 30, 2026)

**Question.** How big and how persistent is the premium of BTC, ETH, SOL and XRP on Upbit (in won) over Binance (in
USDT, converted to won), since 2018? Can anyone outside Korea capture it after fees, transfer time and the
won-to-dollar conversion? And does the premium predict anything a non-Korean holder can trade on Binance (for
example BTC's next-week return after a premium spike or a discount)?

Background: Makarov & Schoar (2020, "Trading and arbitrage in cryptocurrency markets", Journal of Financial
Economics) show the gap persists because of capital controls, not because nobody noticed it.

Written at 19:22 UTC, before any price history was downloaded. Probing which sources answer showed only metadata:
Upbit's public candle API answers this machine (status 200; field names; KRW-SOL's first daily candle is
2021-10-15; KRW-USDT exists today but had no candle in early 2018); Bithumb's v1 candle API answers (its `to`
parameter is read as Korean time; its daily candles start at 15:00 UTC); Yahoo's KRW=X chart answers
(London-time daily bars); the ECB's data API answers; FRED refused the connection (as in rounds 6 and 8);
Coinbase's USDT-USD product is online; data.binance.vision answers. **No price, premium or return of any kind had
been read.** Anything changed later goes in the Amendments table at the end, with the time and whether it was
decided before any of its data was read.

Nothing is traded. No account, key or login is used. Memecoins are left out entirely.

## 1. Definitions

- **Hourly premium** of coin c at UTC hour h:
  `p(c,h) = K(c,h) / (B(c,h) x U(d) x F(d)) - 1`, where
  - K = Upbit KRW-c close of the 1-hour candle starting at h (the last trade before h+1);
  - B = Binance c-USDT close of the 1-hour kline opening at h (the same instant). For XRP before Binance's XRPUSDT
    pair existed (it started in May 2018), B = XRPBTC close x BTCUSDT close at h;
  - U(d) = USDT-to-USD on UTC day d = the median over day d's hours of (Coinbase BTC-USD hourly close / Binance
    BTCUSDT hourly close). One consistent method for all years; checked against Coinbase's own USDT-USD market
    (from 2021) in `checks.json`;
  - F(d) = USD/KRW: Yahoo's KRW=X daily close for date d (London-time day, so it is known by the end of UTC day d);
    on weekends and holidays, the last close before d. Checked against the ECB (USD/KRW = EUR/KRW / EUR/USD at the
    14:15 CET fixing).
  - An hour with either price missing is dropped.
- **Daily premium** P(c,d) = the mean of p(c,h) over day d's hours (missing if fewer than 12 hours).
- **The kimchi premium** (the headline) = BTC's daily premium.
- **USDT's own premium** on Upbit (context only, from KRW-USDT's first candle): `K(USDT,h) / (U(d) x F(d)) - 1`.
  It shows whether the gap is about the coin or about the won.
- **Half-life.** Daily: AR(1) on P(c,d) minus its mean over the period, `half-life = ln 0.5 / ln(phi)` days. Hourly:
  AR(1) on p(c,h) minus that calendar month's mean (how fast an hourly blip fades), in hours. By period and by year.
- **Rule days.** A rule's day runs from 01:00 UTC to 01:00 UTC the next day. A signal uses the daily premium of
  UTC day d (all of it known at 00:00 of d+1) and is executed at Binance's price at 01:00 UTC on d+1 (the open of
  that hour's kline), one hour later. Out of the market = holding USDT, earning nothing.

## 2. Data (public, keyless, about one request a second, User-Agent "research-script")

| What | Source | Span |
|---|---|---|
| Upbit KRW-BTC, KRW-ETH, KRW-XRP, KRW-SOL, KRW-USDT hourly candles | `api.upbit.com/v1/candles/minutes/60` (200 a request) | 2017-10-01 (warm-up) or listing, to 2026-11-30 |
| Bithumb KRW daily candles (the Korean cross-check) | `api.bithumb.com/v1/candles/days` (days start 15:00 UTC) | 2018 on |
| Binance BTCUSDT, ETHUSDT, XRPUSDT, XRPBTC (Jan-May 2018 only), SOLUSDT 1h klines | `data.binance.vision` monthly zips; daily zips for Nov 2026 | 2017-10 to 2026-11-29 |
| Coinbase BTC-USD hourly (for U), USDT-USD daily (check) | `api.exchange.coinbase.com/products/<id>/candles` | 2017-10 on; USDT-USD from its listing |
| USD/KRW daily | Yahoo `query2.finance.yahoo.com/v8/finance/chart/KRW=X` (primary); ECB `data-api.ecb.europa.eu` EXR D.KRW.EUR and D.USD.EUR (check) | 2017-10 on |

FRED's DEXKOUS was the first choice for USD/KRW but FRED refuses this network; the Bank of Korea's ECOS API needs a
key. Raw files go to the scratch folder (`.../scratchpad/r8kimchi/<source>/`, one new empty folder per source), never
the repo, and are deleted at the end.

**Checks before any premium (written to `checks.json`; prices only, no premium or return):** row counts and missing
hours per series; Upbit vs Bithumb (the same coin, the same instant: Bithumb's daily close at 15:00 UTC against
Upbit's close of the 14:00 UTC hour); Yahoo vs ECB USD/KRW on every common day; the implied U against Coinbase's
USDT-USD daily close. **Data rules fixed now:** (a) if Yahoo and ECB differ by more than 1% on more than 1% of
common days, stop and find out why (logged as an amendment); a single day where they differ by more than 2% uses the
ECB rate. (b) If Upbit and Bithumb differ by more than 1% on more than 5% of days, stop and find out why before
going on. (c) If U and Coinbase's USDT-USD differ by more than 0.5% on more than 2% of common days, stop and find
out why.

## 3. Time split

- **Fit period:** UTC days 2018-01-01 to 2022-11-30 (rules need a 60-day history for the relative signals: Upbit's
  hourly data from its first candle in Oct 2017 serves as warm-up). Every fitted choice is made here only, by
  `train.py`, which cuts every series at 2022-12-01 00:00 UTC before computing anything, writes `frozen.json` and is
  committed before any scored number exists.
- **Scored period, computed once:** rule days from 2022-12-01 01:00 UTC to 2026-11-26 01:00 UTC = 1,456 days =
  exactly 208 weeks (Thursday 01:00 to Thursday 01:00). The last few days of November are left out so every week is
  whole.
- The descriptive numbers (variants 1 and 5) cover all of 2018-01-01 to 2026-11-29, shown for both periods and by
  year. They are computed by `score.py`, after the freeze.

## 4. The variants (k = 5; all five count, though only 2, 3 and 4 can pass)

1. **The premium's size and half-life** (descriptive): BTC, ETH, SOL, XRP and USDT; mean, median, 5th/95th
   percentile, max, min by year; the 2018 and 2021 peaks; daily and hourly half-lives; spike episodes (after the
   daily premium first goes above 5%, the number of days until it is back below 2%).
2. **A long-only BTC rule on Binance keyed to BTC's premium.** Candidates, all chosen among on the fit period only:
   - *Step aside when Korea is frothy* (in BTC except while the signal is above H): (a) the level P(d) > H, H in
     {3%, 5%, 10%}; (b) P(d) minus the median of the previous 90 days' P (at least 60 present) > H, H in
     {2, 4} points.
   - *Buy the Korean discount* (in USDT except for the 7 days after a signal day): (c) P(d) < L, L in {0%, -1%};
     (d) P(d) minus the previous 90 days' median < -2 points.
   - 8 candidates. **Choice:** the highest fit-period Sharpe ratio net of costs (daily returns, x sqrt(365)); a
     candidate within 0.01 of the best with fewer switches wins the tie. Frozen in `frozen.json` with every
     candidate's fit numbers, whether or not any beat holding on the fit period.
   - **Descriptive (no verdict):** BTC's next 7-day return (from 01:00 UTC on d+1) by the day's premium: its
     correlation with P(d) and with the 7-day change in P; the mean after days in the top 5% of P over the
     previous 365 days, after days with P < 0, and on all days; fit and scored periods separately, with block
     bootstrap intervals (blocks of 4 weeks).
3. **The same for SOL:** BTC's frozen rule (same type and parameter), applied to SOL on Binance with SOL's own
   premium (Upbit KRW-SOL exists only from 2021-10-15, too short to fit on). Benchmark: holding SOL. Shown without a
   verdict: the same rule on SOL keyed to BTC's premium.
4. **The premium across coins.** Each Thursday 01:00 UTC, among the alts ETH, XRP and SOL (SOL once it has 7 days of
   premium), each alt's excess premium = its mean daily premium over the previous 7 UTC days minus BTC's. Hold 100%
   of one alt for the week: the lowest excess premium ("Korea is cool on it") or the highest ("Korea is hot on it");
   **which of the two is chosen on the fit period** by Sharpe (weekly returns x sqrt(52)). Benchmark: an equal
   weight of the same alts, rebalanced each Thursday (costs on the turnover). Also shown: holding BTC.
5. **The round trip for someone with Korean bank access** (context; no country is assumed for the owner):
   costs below; how often the premium exceeded them; whether it was still there when the coins arrived; the
   capital-control barrier in general terms.

## 5. Costs (fixed now)

- **Trading:** Binance 0.10% a side; Upbit 0.05% a side. No extra slippage for these four coins (their quoted
  spread on Binance is about 0.01%). Rules pay 0.10% at every switch; holding pays one buy at the start (and the
  final value is taken before a sale).
- **Network withdrawal fees** (Binance, approximate recent levels, charged at each day's price): BTC 0.0003 BTC,
  ETH 0.002 ETH, SOL 0.01 SOL, XRP 0.25 XRP. These changed over the years; a stated approximation.
- **Transfer time** (Binance withdrawal processing plus the Korean exchange's confirmations and checks):
  XRP, SOL and ETH 1 hour; BTC 2 hours.
- **Won back to dollars:** the bank's FX spread 1.0% (a Korean bank's transfer rate is about 1% off the base rate),
  plus about $25 of wire fees a trip (sending, intermediary and receiving banks), plus 0.10% to turn dollars back
  into USDT. The bank leg takes 1-3 business days (the exchange-rate risk over those days is noted, not modelled).
- **Round-trip cost** of moving coins from Binance to Upbit, selling, and bringing the dollars back:
  `C = 0.10 + 0.05 + 1.00 + 0.10 = 1.25%` plus the withdrawal fee plus the wire fee. On **$2,000: C = 2.50% plus the
  withdrawal fee**; on a large trip (the wire fee negligible): **1.25% plus the withdrawal fee**.
- **The capture**, for a trip that starts at hour h: `(B(h+T)/B(h)) x (1 + p(h+T)) - 1 - C`: bought on Binance at h,
  sold on Upbit when the coins arrive at h+T (the coin's own move over T included). Shown: the share of days with
  P > C, the share of hours with p(h) > C and p(h+T) > C, and the mean capture on those hours, by coin and year.
  The reverse (buying in Korea when it is at a discount) is shown the same way.

## 6. Benchmarks and nulls

- **Holding** BTC (variant 2), SOL (variant 3) on Binance over the same rule days; the equal-weight alts
  (variant 4). Holding BTC is also shown for variant 4.
- **Random timing** (variants 2 and 3): 10,000 shuffles of the rule's own in-spells and out-spells over the scored
  days (the in-spells in a random order and the out-spells in a random order, alternating as in the rule, the same
  starting state): the same time in the market and the same number of switches. Variant 4: 10,000 strategies that
  hold a random alt each week (from those the rule could pick that week).
- Shown for comparison, not as a bar: staking SOL (about 5% a year) and the memecoin rule (about -5% a trade).

## 7. The bar (fixed now)

k = 5, level **P < 0.05 / 5 = 0.01**, each one-sided, on the 208 scored weeks.

- **Return:** the rule's yearly growth (CAGR from compounding its weekly returns) minus the benchmark's.
- **Sharpe:** the rule's weekly mean / standard deviation x sqrt(52) minus the benchmark's (no risk-free rate: the
  cash leg is USDT, earning nothing).
- **P_boot:** a paired circular block bootstrap over weeks (blocks of 4 weeks, 10,000 resamples), centred on the
  observed difference d: `P = (1 + #{d* - d >= d}) / 10,001`.
- **P_rand:** the share of the 10,000 random timings (variant 4: random picks) whose CAGR, and separately whose
  Sharpe, is at least the rule's: `(1 + #) / 10,001`.
- **A variant passes** when its return AND Sharpe both beat the benchmark with P_boot < 0.01, AND its CAGR and
  Sharpe both beat random timing with P_rand < 0.01. A rule that never switches in the scored period equals holding
  and fails. Variants 1 and 5 are descriptive and cannot pass.

## 8. What gets reported (RESULTS.md, TABLES.md)

The premium over time (yearly table, the 2018 and 2021 peaks, the recent level), the half-lives, how often it
exceeded the round-trip cost (and how often it was still there on arrival); for each rule on the fit and scored
periods: CAGR, Sharpe, end value of $2,000, worst drawdown (daily values; % and dollars on $2,000), time in the
market, switches and round trips a year; P_boot and P_rand; the next-week-return table; the comparison with holding
BTC/SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade); what it would take in practice with
$700-$2,000; the legal barrier in general terms (never advice on getting around it). If something passes, a
forward paper test is sketched (proposed only, nothing built).

## 9. Order of work and commits

1. This plan (commit). 2. `fetch.py` downloads; `checks.py` writes `checks.json` (prices only; commit).
3. `selftest.py`: the premium formula, rule positions and costs, the spell shuffle and the bootstrap on synthetic
data. 4. `train.py` (fit period only) writes `train_results.json` and `frozen.json` (commit before scoring).
5. `score.py` runs once and writes `results.json`; `report.py` makes `TABLES.md` (commit with RESULTS.md).

**Known before starting, from general knowledge (not from this data):** the premium was very large in late 2017 -
Jan 2018 (tens of percent) and again in spring 2021 (around 20%) and was small or negative at times in 2019-2020 and
2022 (Makarov & Schoar; news reports); Korean exchanges require a real-name Korean bank account, and Korea limits
and checks money sent abroad; a sharp, brief Korean discount on the night of martial law (Dec 3, 2024) was widely
reported. Read before this plan: the "The answer" sections of earlier rounds (round 2-8 results, round 7's listings
study, round 6's trend study) and round 8's volatility-premium plan (for the format); none of them measured the
kimchi premium.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, 20:03 | **USD/KRW source (data rule (a) tripped).** Yahoo's daily KRW=X differed from the ECB by more than 1% on 4.5% of days. Found why: Yahoo's daily bar labelled d holds the quote from the *evening of d-1* (against Yahoo's own hourly quotes, Feb 2024 - Nov 2026: a median gap of 0.06% to the 20:00-23:00 UTC quote of d-1, against 0.33-0.36% to day d's 13:00-22:00 quotes). The ECB fixing (13:15 UTC, the middle of the UTC day) agrees with Yahoo's hourly 13:00 UTC quote to a median 0.09%, and differs by more than 1% on 0.28% of days (within rule (a)). The remaining daily gaps fall on days with big dollar moves after 13:15 UTC (e.g. Nov 10, 2022; Apr 9, 2025): timing, not bad data. **Fix: F(d) = the ECB fixing of day d** (the last earlier fixing on weekends and TARGET holidays); Yahoo's bar labelled d+1 (the evening of d) is the check. The "use the ECB on days > 2% apart" step is dropped. Yahoo's hourly KRW=X (`range=730d`) was downloaded for this check only. | Yes: only exchange-rate series were compared with each other; no premium or return had been computed. |
| Nov 30, 20:03 | Coverage found in the checks: Upbit's KRW-USDT market starts 2024-06-07 (its first hourly candle), so USDT's own premium covers Jun 2024 - Nov 2026 only. Binance's XRPBTC starts 2017-11-02 and XRPUSDT 2018-05-04, so XRP's premium before Nov 2, 2017 (warm-up only) is missing. | Yes: coverage counts only. |
| Nov 30, 20:03 | Reporting details fixed before any premium was computed: (1) the seven other BTC candidates are also shown on the scored period, without verdict; (2) the "large trip" of variant 5 is $100,000 (fees spread over it); (3) "dollars a year" in variant 5 assumes one $2,000 trip at a time, at most one every 72 hours (the bank leg takes 1-3 days), entered at the first hour the premium exceeds the cost. | Yes. |
| Nov 30, 20:04 | Data gaps (amendment 4), found when the first fit run stopped on a week with no tradable alt: (1) a rule day's 01:00 price falls back to the last Binance hourly close within the 6 hours before 01:00 when the 01:00 kline is missing (Binance outages, mostly 2018); otherwise the day is missing; (2) XRP's *returns* before XRPUSDT existed (May 2018) use XRPBTC x BTCUSDT, as its premium already did; (3) a week with no tradable alt is left out of both the rule and the benchmark (one fit week, 2018-02-15). | Yes: the error said only that a week had no price; no return or premium had been looked at. The fit run was then repeated with these fixes. |
| Nov 30, 20:04 (scored run 20:04:41-20:04:54) | The single scored run; then `report.py` was fixed twice for display only (a skipped non-table entry; intervals shown as percentages). No number changed. | - |
| Nov 30, 20:06 | `extra.py` adds descriptive numbers only, no test or verdict: the round trip at $700 as well as $2,000 (XRP and BTC; the share of days the premium beat the cost), to cover the $700-$2,000 range in the brief. | No: added after the results were seen; descriptive only. |
