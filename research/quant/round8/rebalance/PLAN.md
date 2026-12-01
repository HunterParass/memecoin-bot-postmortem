# Month-end rebalancing flows: step out of SPY when stocks have beaten bonds? (plan)

Written Dec 1, 2026, 03:00 UTC, before any price, yield or dividend was downloaded or read. Only the paper (below)
and the method sections of earlier studies (round5/calendar, round8/months, MECHANICAL_FLOWS_NOV06.md) were read.
Anything changed later goes in the Amendments table at the end, with the time and whether it was decided before any
of its data was read.

Long only, no leverage, no shorting. Nothing is built or traded. Nothing here touches the bot, its data or any
memecoin.

## 1. The question and the paper

Balanced funds and pensions hold fixed stock/bond weights (often 60/40). When stocks beat bonds during a month, they
must sell stocks near month-end to get back to target. Harvey, Mazzoleni & Melone, "The Unintended Consequences of
Rebalancing" (NBER WP 33554, first issued March 2025, revised Jan 2026; SSRN 5122748; read here: the Jan 14, 2026
version) report, on S&P 500 and 10-year Treasury note futures, Sept 10, 1997 - Mar 17, 2023:

- **Their Calendar signal** (Appendix B, eq. B.2): a simulated 60/40 portfolio rebalanced on the last business day of
  each month; the signal on day t is its stock weight minus 60%, after day t's returns. It is about
  0.24 x (stock return - bond return) since the last month-end (their footnote 13).
- **Where it works:** only in the last week of the month (their Figure 3: the t-statistic peaks when the signal is
  read on the last 4-5 trading days; "Calendar predictability peaks in the last four days of the month"). Table 1:
  coefficient on Calendar x week4 = -0.30 for the next day's S&P-minus-10y return (t about -3.7); Table 3: -0.27 for
  the S&P 500 alone (plus +0.04 for Calendar on all days). One standard deviation of the signal = about -17 bps on
  stocks the next day. It is stronger in the third month of a quarter (Table 2B), and it reverses: by about 6 days it
  is no longer significant and most of it is gone within two weeks (Figure 4b; Figure D.4b: day 1 -0.30, day 2
  -0.20, days 3-6 about 0 to +0.15).
- **Their trading rule** (Section 4): in the last week of a month, hold minus the sign of the Calendar signal in
  S&P-minus-10y futures (signal read on day t, return earned on day t+1, so the returns of the last 4 trading days
  and the first day of the next month); the second day of the next month, the reverse. Combined with their Threshold
  signal: 10.2% a year, Sharpe 1.11 (Table 6), before costs.
- **Before 1997** the effect was absent (Table 4: 1961-1997 coefficient -0.03, not significant).

Implied size for a stock holder (my reading, not their number): with the Table 3 coefficients (about -0.22 a day per
unit of signal in the last week), a month in which stocks beat bonds by 4% by the last week (signal about +1%) should
see SPY about 0.2% a day lower than usual, about 1% over 5 days. This study asks whether a plain investor could have
collected that by stepping aside.

## 2. Data (public, keyless; fetched gently, at least 2 s between requests, generic User-Agent "research-script/1.0")

Raw files go in `<scratch>/r8rebalance/<source>/` (a new empty folder per source); nothing raw is committed.

| Use | Source | Notes |
|---|---|---|
| SPY, IEF, TLT daily closes (the scored period) | Nasdaq: `https://api.nasdaq.com/api/quote/<T>/historical?assetclass=etf&fromdate=...&limit=...` via curl | Earlier studies found about 10 years of history; whatever is there sets the scored period's start |
| Their dividends (to make total returns) | 1st: Nasdaq `.../<T>/dividends?assetclass=etf`; 2nd: stockanalysis.com's public dividend/history API; 3rd (only if both fail, as an amendment): Yahoo chart API with `events=div`, one request a fund | Total return = price return + dividend / previous close on the ex-date |
| T-bills (scored period) | US Treasury daily bill rates CSV (home.treasury.gov), 4-week coupon-equivalent rate | Accrued per calendar day from the previous trading day |
| Stocks before the ETFs (the fit period) | Ken French data library, daily Fama/French factors (Mkt-RF + RF = the US market's total return) | The paper's own long-history choice (its Table 4) |
| Bonds before the ETFs (the fit period) | Federal Reserve Board, Gurkaynak-Sack-Wright yield curve (`feds200628.csv`): a constant-maturity 10-year par Treasury note, repriced each day from the fitted Svensson curve (coupons and principal discounted at the next day's curve) | The paper's Table 4 does the same |
| T-bills (fit period) | Ken French daily RF | |
| Context only | BTC: Coin Metrics community API (PriceUSD) or Binance public market data, one request | For the comparison table |

FRED is not used (refused on this network). Yahoo is used only as stated above, never as a main price source, and
after a 429 the script waits 5 minutes.

**Data checks (before any rule is computed; stop and amend if one fails):**
- Each ETF: no gap of more than 5 calendar days except known market closures; no daily price move beyond 20%
  (SPY, TLT) or 8% (IEF) that the dividend file doesn't explain; SPY, IEF and TLT share at least 99.5% of dates.
- Dividends: SPY about 4 a year, IEF and TLT about 12 a year (at least 90% of the expected count), else stop.
- Proxies against the ETFs on the overlap (scored years, daily returns only, no rule computed): Ken French market vs
  SPY correlation at least 0.97; the GSW 10-year note vs IEF at least 0.90. Monthly gaps reported.
- Treasury bill rates: no gap over 7 calendar days.
These checks read prices in the scored years; no rule or signal outcome is computed from them before the freeze.

## 3. Definitions

- **Month-end day T** = the month's last trading day. T-1, T-2 ... are trading days before it, T+1, T+2 ... the
  next month's trading days.
- **The signal D** = stock total return minus bond total return from the close of the previous month's last trading
  day to the decision close (scored years: SPY minus IEF; fit years: Ken French market minus the GSW 10-year note).
  Quarter version: from the previous quarter's last close. (The paper's weight signal is about 0.24 x D; ranking by
  D is almost the same.)
- **Decision close**: the close just before the first day out; the switch is done at that close (in practice a
  market-on-close order at 3:50 pm New York time, when D is all but known). A one-day-earlier signal is a reported
  sensitivity.
- **Windows** (the daily returns spent out of SPY):
  - **W_a, the paper's week** (fixed from the paper): decide at the close of T-4; out for the returns of T-3, T-2,
    T-1, T and T+1; back into SPY at the close of T+1 (5 trading days out).
  - W_b last 5 (decide at T-5; out T-4..T), W_c last 3 (decide at T-3; out T-2..T), W_d first 3 of the next month
    (decide at T; out T+1..T+3), W_e first 5 (decide at T; out T+1..T+5): only used in the V2 fit grid and the
    descriptive tables.
- **Out** means T-bills (V1-V3), or IEF (V4). In V5 it is the reverse: in T-bills normally, in SPY only in the window.
- **Monthly returns** are daily net returns compounded within calendar months (a window crossing month-end simply
  spreads over two months). A window still open at the last close in the data is closed at that close.
- **Costs (fixed now):** 1 bp a side on every ETF trade (SPY's tick is 1 cent on a ~$570-680 share, about 0.2 bp,
  so 1 bp covers the half-spread plus slippage on a market-on-close order; IEF's 1 cent on ~$95 is 1 bp, a full
  spread). Commission $0 (Schwab, Fidelity and most US online brokers have charged $0 on online ETF trades since
  Oct 2019). Stepping to T-bills = 1 sell + 1 buy of SPY (2 bp a round trip); switching to IEF and back = 4 bp a
  round trip. **Stress (reported, no verdict):** 5 bp a side (about a $1 commission on a $2,000 order plus spread).
  Cash earns the T-bill rate with no fee (a money-market fund or T-bill ETF would cost a little; cash at 0% is a
  reported sensitivity). Taxes and currency conversion are not modelled (described in words).

## 4. The 5 frozen tests (k = 5)

| # | Test | Signal and threshold | Window | Out in | Compared with |
|---|---|---|---|---|---|
| V1 | **Month-end, top third** | D at T-4 above the fit period's 67th percentile of D at T-4 (a fixed number, frozen) | W_a | T-bills | holding SPY |
| V2 | **Month-end, fitted** | threshold and window picked on the fit period: thresholds at the fit period's 50/60/67/75/80/90th percentiles of D at the window's decision close, windows W_a-W_e (30 pairs); the pair with the highest fit-period mean monthly log return above holding, among pairs with at least 20 events in the fit period | fitted | T-bills | holding SPY |
| V3 | **Quarter-end only, top third** | quarter-to-date D at T-4 of Mar/Jun/Sep/Dec, above the fit period's 67th percentile of quarter-end D | W_a | T-bills | holding SPY |
| V4 | **Month-end, switch into bonds** | as V1 | W_a | IEF | holding SPY |
| V5 | **Reverse case: bonds beat stocks, hold SPY only then** | D at T-4 below the fit period's 33rd percentile | W_a | (in T-bills the rest of the time; in SPY during the window) | T-bills only |

- **A long-short trade (long IEF, short SPY in the window)** earns exactly V4's return minus holding SPY (less one
  more set of costs), so V4's test is its test; it is not counted twice and would need a short sale anyway.
- **Not tested, reported only (no verdict):** TLT instead of IEF in V4; the one-day-earlier signal; the stress costs;
  cash at 0%; bootstrap blocks of 3 and 24 months.

## 5. Nulls and benchmarks

- **Buy-and-hold SPY** (V1-V4's bar) and **T-bills only** (V5's bar).
- **Random days, same calendar shape (the random-days null, part of the bar):** each event's block of out-days is
  moved to a random start day in the same month (same length; the month where the block's first out-day falls),
  10,000 random paths with the same costs. Position = share of random paths whose net growth is at least the
  rule's (uncentred). For V5, random blocks in SPY in the same months.
- **Random months, same window (reported):** the same number of events in months drawn at random from the scored
  months (quarter-end months for V3), same window. Shows whether the signal picks better months than chance.
- **The unconditional month-end rule (reported):** step out in W_a in every month (V3: every quarter-end).
- **A 60/40 mix (reported):** 60% SPY / 40% IEF, rebalanced at each month's last close, 1 bp a side on the traded
  amount.

## 6. Periods

- **Fit:** from Sept 1997 (the paper's start; the paper finds no effect before) to the month before the scored
  period starts, on the proxies. About 2/3 of 1997-2026.
- **Scored once:** the first full month whose previous month-end close is in Nasdaq's data, to Nov 30, 2026, on
  SPY, IEF and T-bills (expected: about Jan 2017 - Nov 2026, ~119 months, about 1/3).
- **Context, no verdict:** within the scored period, (a) inside the paper's sample (to Mar 2023), (b) after the
  paper's sample (Apr 2023 on), (c) after its first public version (Mar 2025 on, ~21 months). Most of the scored
  period was in the paper's own data; only (b) is new to the authors, and (c) is the only time anyone could have
  traded on the published result. Also reported: 1961-1997 on the proxies (before the paper's sample).

## 7. The bar (all on the scored period, main costs)

V1-V4 pass only if both:
1. **More net growth than holding SPY:** one-sided paired circular block bootstrap of the monthly net log-return
   difference (rule minus SPY), 12-month blocks, 10,000 resamples; P = share of resampled means of the centred
   differences at least the observed mean. **P < 0.05/5 = 0.01.**
2. **Beat the random-days null:** uncentred position (share of random paths at least as good) **< 0.01.**

V5: the same with T-bills only in place of holding SPY.

A pass also needs the rule to have made more money than its benchmark in dollars (implied by 1). A pass that does not
also beat the random-months null would be described as "month-end timing, not the rebalancing signal". Anything that
passes still needs a registered forward paper test before any money (proposed, not built).

**Power (estimated now, checked in selftest.py):** with ~40 events of 5 days and SPY's 5-day swings of about 2.3%,
the scored period can only detect roughly +0.8% or more a window. The paper's implied effect (about 0.5-1% a window
in top-third months) is at the edge of that: a fail is "not big enough to show in 10 years", a pass is a real signal.

## 8. What gets reported

1. The average SPY return (Ken French market in the fit period) in the last 5 and first 5 trading days of the
   month, and in W_a, by thirds of D (fit period first; the scored period after scoring), with T-bills on the same
   days and counts.
2. The frozen rules on the scored period, once: net growth a year, $2,000 end values, the difference from holding,
   P (bootstrap), the uncentred position (random days), random months, events, trades a year, Sharpe, worst drop;
   the fit-period figures beside them.
3. Context splits (section 6), stress costs, TLT, the lagged signal, cash at 0%.
4. The comparison: T-bills, holding SPY, 60/40, BTC (context), staking SOL (~5% a year, from the brief) and the
   memecoin rule (~-5% a trade, from the brief; not recomputed).
5. Dollars on $2,000, trades a year and taxes in plain words; what it would take with $700-$2,000 (no country
   assumed); limits; sources; files and rerun commands.

## 9. Order of work

PLAN.md committed -> fetch -> data checks -> selftest on synthetic data (a planted effect is found; a no-effect
world passes about 1% of the time) -> fit on the fit period only (the scored period is cut out of the data before the
fit code runs) -> frozen.json (cutoffs, V2's pair, code hash) committed -> score once -> results and RESULTS.md
committed.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 03:02 | **SPY dividends from Yahoo (fallback 3).** Nasdaq's dividend endpoint lists 0 SPY dividends (IEF and TLT: full lists), and stockanalysis.com's public API returns only the last 5 years (20 dividends, Dec 2021 - Sep 2026). One Yahoo request (`interval=1mo&events=div`) gave 40 SPY dividends, Dec 16, 2016 - Sep 18, 2026; on the 20 common ex-dates it agrees with stockanalysis (all 20 dates, amounts within 0.21%). Nasdaq's history starts at the Nov 30, 2016 close, so the scored period is **Dec 2016 - Nov 2026 (120 months)** and the fit period Sept 1997 - Nov 2016 (231 months, 66%). | Yes: only dividend dates, counts and the two sources' agreement were looked at; no return or signal computed. |
| Dec 1, 03:05 | **Context period starts Aug 1971, not 1961.** The GSW file's 10-year par yield begins Aug 16, 1971 (shorter maturities only before). The context rows (no verdict) use Sept 1971 - Aug 1997. | Yes. |
| Dec 1, 03:05 | **Data checks passed** (checks.json): every fund 2,513 closes Nov 30, 2016 - Nov 30, 2026, no gap over 5 days, all large moves explained; dividends 40/40 (SPY) and 120/120 (IEF, TLT) expected; Treasury 4-week rates without a gap over 7 days; GSW par-price error median 0.0000013; overlap Dec 2016 - Sep 2026 (French ends Sep 30, 2026): French market vs SPY daily correlation 0.995, GSW 10-year vs IEF 0.961 (monthly 0.995 and 0.991). | Prices only; no rule or signal outcome computed. |
| Dec 1, 03:09 | **Random-days null changed (selftest finding).** As planned (blocks in the rule's own months), it is biased: the signal picks months whose earlier days were strong, so random blocks in those months land on strong days and the rule looks good by construction (3 of 4 synthetic no-effect worlds gave P < 0.05). New definition: the same number of blocks of the same length, each in a different month drawn at random from the same candidate months as the random-months null (all scored months; quarter-end months for V3), starting on a random trading day of that month. On 200 synthetic no-effect worlds: random-days P < 0.05 in 5.5%, bootstrap P < 0.05 in 4.5%, both under 0.01 (the bar) in 1.5%. | Yes: synthetic data only; no real signal or rule computed yet. |
| Dec 1, 03:10 | **Power, measured (selftest.json):** a planted effect of 1% a window (top-third months, W_a) passes the bar in 39% of 100 synthetic worlds; 0.5% a window in 7%. So a fail here cannot rule out an effect of the size the paper implies. | Yes (synthetic). |
| Dec 1, 03:10 | **Seen by accident, not outcomes:** the first row of the Treasury's 2026 CSV (Nov 30, 2026 bill rates, about 4.2%) printed while checking its header; a news headline in stockanalysis's dividend reply named an S&P 500 level in late Nov 2026. Neither is a rule or signal outcome. | n/a |
| Dec 1, 03:15 | **Times corrected.** The first five rows above were committed (757e420, 03:11) with estimated times, some later than the commit itself; they now show when each was decided (from the command log). | n/a |
| Dec 1, 03:15 | **Frozen (frozen.json, code hash 2c378ba9b71fe998), from the fit years only (fit_results.json).** Cutoffs on D at T-4: top third D > +2.81% (stocks beat bonds by 2.8 points or more, month to date), bottom third D < -1.20%; quarter-end top third QTD D > +6.59%. V2's pick: window W_c (last 3 trading days: decide at the close of T-3, out T-2..T), threshold the 75th percentile, D > +3.70% (58 fit-year events; the best of 30 pairs, +5.5 bp a month in sample). score.py was debugged on the fit years only (results_debug_fit.json reproduces fit.py's numbers exactly). bench.py was written now and runs after scoring. | Yes for the scored years: no signal or rule had been computed on them. |
