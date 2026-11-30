# Shorting the VIX with a term-structure filter: results (Nov 30, 2026)

## The answer

1. **No. Betting against the VIX did not beat simply holding SPY, with or without the filter.** 0 of the 4 tests
   fixed in advance passed (the bar was P < 0.0125; the smallest single P was 0.12). From Jan 2017 to Nov 27, 2026,
   $2,000 in SPY became **$7,586** (+14.4% a year).
2. **Holding the short-VIX fund (SVXY) lost money: $2,000 became $1,147.** It fell **83% in one day** (Feb 6, 2018)
   and 91% that week. Its twin XIV was shut down. After that, SVXY halved its bet (-0.5x), but it still lost
   21% on Aug 5, 2024.
3. **The filter dodged some crashes, not all.** "Short only while VIX < VIX3M" made **$3,930** (+7.1% a year). It
   was out for Mar 2020. But it lost 41% in Feb 2018 (-32% on Feb 5, the day it sold) and 31% on Aug 2-5, 2024
   (the fund opened 21% down). It was caught in 9 of 11 blowups. The stricter version (VIX/VIX3M < 0.90, picked on
   2011-2016) dodged 6 of 11 but traded 26 times a year: **$2,273**.
4. **A 10% sleeve next to 90% SPY was a bit worse than SPY.** **$6,922** against $7,586, only slightly calmer
   (worst fall -31% against -34%). Random timing did about as well (P = 0.27).
5. **The premium is real; the crashes take it back.** The VIX was below the 3-month VIX on 92% of days, and the
   next VIX future sat about 6% above the front one (the "roll" a short collects each month). One bad week erases
   years of it. The mirror bet, long VIX as a hedge, was far worse: VIXY turned **$2,000 into $6**.

**What it means for the owner.** Shorting volatility is selling insurance against crashes. You get paid a little
most days and pay out a lot, fast, when markets panic, often overnight, when no rule can sell. The popular filter
helps in slow panics (Mar 2020) and fails in sudden ones (Feb 2018, Aug 2024). Over 2017 - 2026 it never came close
to plain SPY, on return or on risk. This is the same lesson as the option-selling study (round 8, vrp), with bigger
crashes. Holding a plain index fund (or BTC, or staked SOL) stays the simple winner. Nothing to build or paper-trade.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed (95280e4, 20:47 UTC) before any price was downloaded. Every later change is
  in its Amendments table with the time and whether it came before its data was read. The data checks (2d5be82),
  the fit and the frozen choices (d464f68) and the scoring script (9797f5a) were each committed before the next
  step. `score.py` ran once on the scored years (21:05 UTC).
- **The strategies.** All hold one fund or T-bills, long only, no margin. The signal is read at the close (CBOE's
  VIX and VIX3M); the trade happens at the **next** trading day's close (a beginner sees the number after the close).
  The fund is the **real SVXY** at its market price, so its fee (0.95%) and its leverage cut (-1x until Feb 27,
  2018, -0.5x since) are in the price.
  - H1: SVXY always. H2: SVXY when VIX < VIX3M, else T-bills. H3: SVXY when VIX/VIX3M < c, else T-bills.
    H4: 10% in the H3 rule + 90% SPY, rebalanced monthly.
  - Reported only: the long-VIX mirror (VIXY, UVXY, VXX), the front-future < second-future signal (CBOE
    futures settlements), SVIX (-1x, since 2022), a simulated constant -1x fund, trading at the signal's own close,
    costs 0x and 3x, every c.
- **Fit and score.** The only fitted choices were c for H3 (from 0.80, 0.85, 0.90, 0.95) and which rule the sleeve
  uses. They were picked on **Oct 2011 - Dec 2016** (real SVXY): c = 0.90 (fit Sharpe 1.15, the best), and the sleeve
  on H3. A simulated fund was meant to stretch the fit back to 2006, but it failed its check (it grew 12 points a
  year faster than the real SVXY), so as planned it was not used. Scored once: **Jan 3, 2017 - Nov 27, 2026**
  (2,490 trading days, 119 months), which holds Feb 2018, Mar 2020, Aug 2024 and Apr 2025.
- **Costs, fixed in advance.** 0.05% a side plus slippage: 0.15% a side for the VIX funds, 0.06% for SPY; T-bills
  free (Yahoo's ^IRX rate). Taxes not modelled.
- **The bar (k = 4).** Each test needed P < 0.05 / 4 = 0.0125 on both: yearly growth above SPY (or a same-risk
  SPY/T-bill mix for a calmer strategy), and Sharpe (return per unit of risk) above SPY's, by a paired block
  bootstrap over months (6-month blocks, 10,000 resamples). H2-H4 also had to beat 10,000 random timings with the
  same time in the fund and the same number of switches.

## Results

Every table is in TABLES.md. The four tests, 2017 - Nov 2026, $2,000 at the start:

| Strategy | $2,000 became | Yearly | Volatility | Sharpe | Worst fall | Worst day | Worst month | Switches a year |
|---|---|---|---|---|---|---|---|---|
| SPY (hold) | $7,586 | +14.4% | 15% | 0.79 | -34% | -11% (Mar 16, 2020) | -12% (Mar 2020) | - |
| H1 SVXY always | $1,147 | -5.5% | 44% | 0.26 | -95% | -83% (Feb 6, 2018) | -90% (Feb 2018) | - |
| H2 SVXY when VIX < VIX3M | $3,930 | +7.1% | 34% | 0.31 | -62% | -32% (Feb 5, 2018) | -40% (Feb 2018) | 11.6 (in 92% of days) |
| H3 SVXY when VIX/VIX3M < 0.90 | $2,273 | +1.3% | 25% | 0.08 | -54% | -18% (May 17, 2017) | -31% (Aug 2017) | 25.8 (in 60%) |
| H4 10% H3 rule + 90% SPY | $6,922 | +13.4% | 15% | 0.75 | -31% | -10% (Mar 16, 2020) | -11% (Mar 2020) | 25.8 (sleeve) |

| Test | Return vs benchmark | P | Sharpe vs SPY | P | P random timing | Verdict |
|---|---|---|---|---|---|---|
| H1 | -19.8 points a year (vs SPY) | 0.84 | -0.53 | 0.96 | - | worse |
| H2 | -7.3 points (vs SPY) | 0.77 | -0.48 | 0.94 | 0.12 | worse |
| H3 | -13.1 points (vs SPY) | 0.96 | -0.71 | 0.96 | 0.52 | worse |
| H4 | -0.6 points (vs 96% SPY + 4% T-bills, +14.0%) | 0.76 | -0.04 | 0.74 | 0.27 | safer for less |

**The blowups.** A blowup is a day SVXY closed 10% or more down; days less than 10 trading days apart count as one.
There were 11 in the scored years.

| | Feb 5, 2018 | Feb 6, 2018 | Feb 2018 | Mar 2020 (Feb 20 - Mar 31) | Aug 5, 2024 | Apr 1-10, 2025 | Blowups dodged / partly / caught |
|---|---|---|---|---|---|---|---|
| SPY | -4% | +2% | -4% | -23% | -3% | -6% | - |
| H1 SVXY always | -32% | -83% | -90% | -54% | -21% | -25% | 0 / 0 / 11 |
| H2 (VIX < VIX3M) | -32% | 0% (out) | -40% | -18% | -21% | -13% | 1 / 1 / 9 |
| H3 (< 0.90) | 0% (out) | 0% (out) | 0% | 0% | 0% (out) | 0% (out) | 6 / 0 / 5 |
| H4 (sleeve) | -4% | +2% | -3% | -21% | -3% | -6% | 6 / 0 / 5 |
| Front < second future (reported) | -32% | 0% (out) | -45% | -18% | -21% | 0% (out) | 3 / 1 / 7 |

- **Why the filter missed Feb 2018.** The VIX crossed above VIX3M at Friday Feb 2's close (1.016). The rule sells at
  the next close, Monday Feb 5, 4:00 pm, after a -32% day. It did dodge Feb 6's -83%. The stricter H3 was already out in
  late January (the ratio was 0.91-0.93 on Jan 29 - Feb 1).
- **Why it missed Aug 2024.** The ratio was 0.971 on Thursday Aug 1 and 1.002 on Friday Aug 2. SVXY then **opened
  21% down on Monday Aug 5**, before any close-based rule could act.
- **H3's misses were the quiet-looking days:** May 17, 2017 (-18%), Aug 2017 (-31% over two weeks), Jan and Nov 2021
  (-11%, -13%), Sep 3, 2024 (-10%). Each time the ratio was still below 0.90 the evening before: no warning.

**Overnight gap risk the filter can't avoid.** The rule trades only at closes. SVXY's worst openings: Feb 6, 2018
**-84%** (the VIX futures spiked after the 4:00 pm stock close on Feb 5, and the fund had to buy back its futures
at those prices that evening), Aug 5, 2024 -21%, Mar 9, 2020 -18%. H2 was in for 13 of the 18 blowup days: on 3
the signal had already turned the evening before (the one-day lag), on 10 there was no warning at all. H3's worst
opening while in was -7%; its worst day while in -18%. Gaps worse than -5% came on about 1 day in 100.

**Calendar years (H2):** +165% (2017), -59% (2018), +40%, -2%, +58%, -24%, +76%, -36% (2024), +12%, -15% (2026 to
Nov 27). SPY lost money in 2 of the 10 years; H2 in 5.

**Reported only (no verdict; TABLES.md section 6):**
- **After the leverage cut (Mar 2018 - Nov 2026):** SVXY always $4,266 (+9.0% a year, worst fall -62%) against SPY
  $6,124 (+13.7%, -34%). Since May 2020 alone SVXY always beat SPY on return (+19.1% against +16.6% a year), with
  twice the worst fall (-46% against -24%): which years you pick decides the story.
- **SVIX, today's -1x fund (Apr 2022 - Nov 2026):** $2,535 (+5.2% a year), worst day -39% (Aug 5, 2024), worst fall
  -79%; SPY $3,424 (+12.2%). With the H2 filter: $1,050.
- **Trading at the signal's own close** (needs the VIX/VIX3M number minutes before the 4:00 pm close; an upper bound,
  seen after the run): H2 would have made $10,471 (+18.2% a year), more than SPY, but with twice SPY's swings, a
  lower Sharpe (0.63 against 0.79) and a -44% worst fall. It would still have failed the bar. H3 the same way: $2,393.
- **Costs matter for the strict filter:** with zero costs H3 makes $3,338; with 3x costs $1,052. 26 switches a year at
  0.15% a side cost about 4 points a year.
- **The long-VIX mirror:** VIXY always $6 (-44% a year), UVXY $0, VXX (from Feb 2018) $23, long VIXY only in
  backwardation $477. As a hedge, 10% VIXY + 90% SPY made $4,743 (+9.1% a year) with a -20% worst fall: insurance
  that cost 5 points a year.
- **Front future < second future** (instead of VIX < VIX3M): $2,544 (+2.5% a year), worse than H2.
- **The other margins:** c = 0.80 $2,807 (in the fund 8% of days), 0.85 $2,189, 0.95 $1,636. None near SPY.

**The fit years looked great, then it broke.** On Oct 2011 - 2016 SVXY always made +50.9% a year (Sharpe 0.99) and
the chosen filter c = 0.90 +49.9% (Sharpe 1.15), against SPY's +16.4% (Sharpe 1.42). On the next ten years the
same filter made +1.3% a year (Sharpe 0.08). The calm 2012-2017 market that built short-VIX's reputation did not
last: from 2018 the spikes came more often and the fund took half the bet.

## Compared with the alternatives

| Holding | Since | $2,000 became | Yearly | Worst fall |
|---|---|---|---|---|
| SPY | Dec 30, 2016 | $7,586 | +14.4% | -34% |
| BTC | Dec 30, 2016 | $124,561 | +51.7% | -83% |
| SVXY + VIX/VIX3M filter (H2) | Dec 30, 2016 | $3,930 | +7.1% | -62% |
| SPY | Apr 30, 2020 | $5,485 | +16.6% | -24% |
| SOL | Apr 30, 2020 | $207,165 | +102.5% | -96% |
| SOL staked (~5% a year more) | Apr 30, 2020 | ~$285,500 | ~+113% | -96% |
| SVXY + filter (H2) | Apr 30, 2020 | $3,112 | +7.0% | -59% |
| The memecoin rule | - | about -5% a trade (the owner's figure) | | |

Holding SPY, BTC or SOL (staked or not) beat every short-VIX version by far. BTC and SOL had much deeper falls than
SPY. Against the memecoin rule (about -5% a trade): the filtered versions at least grew; SVXY always lost money too.

## What it would take with $700 - $2,000

- **Buying is easy, holding is the problem.** SVXY was about $52 a share (Nov 27, 2026), SVIX about $18; most brokers
  that offer US-listed funds sell them in small amounts. Many brokers outside the US don't sell US-listed funds
  like these to retail clients, and some ask you to pass a "complex product" check first. SVXY is a commodity pool;
  in the US it issues a partnership tax form (K-1), not the usual one.
- **The filter needs a check every trading day** at the close, and about 12 (H2) to 26 (H3) trades a year. In most
  tax systems each sale is a taxable event. The spread on these funds widens exactly when you need to sell.
- **No rule protects against the overnight gap.** $2,000 in SVXY at the Feb 5, 2018 close was worth about $330 at
  the next morning's open; in XIV, about $80 (it lost about 96%).

## Honesty

- **Variants:** 4 tests (H1-H4). Computed on the scored years and shown without a verdict: 4 values of c (one is
  H3), 2 same-close versions, the front < second signal, 3 simulated -1x rows, 4 post-leverage-cut rows, 6 SVIX-era
  rows, 5 long-VIX rows, 10 cost rows. On the fit years: SVXY always and 5 values of c.
- **What was seen when.** Before the plan: only which files exist and Yahoo's first trade dates. Before the fit:
  row counts, dates, cross-source level checks, and SHORTVOL's correlation with SVXY and VIXY on 2011-2016 (to find
  out what it is). The fit ran twice: the first run had a sign error in the simulation (it flipped an already-inverse
  index); both runs failed the simulation check and fitted on the real SVXY, so the frozen choices didn't depend on
  the bug (PLAN.md, amendment 21:02). No 2017+ return was computed before `score.py` ran once at 21:05.
- **After the run** (no test changed): the simulated -1x what-if was found to miss the Feb 5, 2018 spike (its index
  is valued at 3:45-4:00 pm, before the spike), so those rows are flagged as far too kind; the same-close upper bound
  was read and is reported as such.
- **Known before starting** (general knowledge, not this data): XIV's collapse and closure, SVXY's leverage cut, the
  Mar 2020, Aug 2024 and Apr 2025 spikes, and that the VIX curve is usually in contango.

## Limits

- Ten scored years hold only 11 blowups; a different decade could look different (the fit years looked great).
- Daily closes only: no intraday prices, so the gaps are measured from Yahoo's opening prints, and "sell at the
  close" assumes a market-on-close order fills at the closing price, even in a panic.
- The fit used only 5 years (Oct 2011 - 2016), as the simulation failed its check; c = 0.90 was picked on a calm,
  short period. The sleeve's 10% weight was fixed, not fitted.
- The VIX closes at 4:15 pm, SVXY at 4:00 pm; the one-day lag avoids look-ahead but costs return (see the same-close
  rows).
- Costs: 0.15% a side for the VIX funds is a calm-market guess; spreads are wider in a panic. T-bills cost nothing
  here; taxes are not modelled.
- SHORTVOL's interest treatment is not documented publicly; it was treated as excess return. It only affects
  reported rows.
- Yahoo's prices are split-adjusted market prices (not NAV); they were checked against CBOE for the VIX and VIX3M
  (99.9% of days within 0.5%) and for split-day errors (none).

## Sources

- CBOE daily index files (VIX, VIX3M, SHORTVOL, SPVXSP):
  https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv (and `VIX3M_`, `SHORTVOL_`,
  `SPVXSP_History.csv`).
- CBOE VIX futures settlements: https://www.cboe.com/us/futures/market_statistics/historical_data/product/list/VX/
  and https://cdn.cboe.com/data/us/futures/market_statistics/historical_data/VX/VX_2018-02-14.csv (one file per
  monthly contract, Jan 2013 - Aug 2027 expiries).
- Yahoo Finance chart API (SVXY, SVIX, VIXY, UVXY, VXX, SPY, ^IRX, ^VIX, ^VIX3M, BTC-USD, SOL-USD):
  https://query2.finance.yahoo.com/v8/finance/chart/SVXY?period1=0&period2=...&interval=1d&events=div,split
- SHORTVOL's description (SVIX's benchmark): https://www.cboe.com/us/equities/listings/listed_products/symbols/SVIX/
  and https://www.volatilityshares.com/SVIX/
- S&P VIX futures index methodology (context): https://spglobal.com/spdji/tc/documents/methodologies/methodology-sp-vix-futures-indices.pdf
- Simon, D. and Campasano, J. (2014), "The VIX Futures Basis: Evidence and Trading Strategies", Journal of
  Derivatives 21(3); Cheng, I-H. (2019), "The VIX Premium", Review of Financial Studies 32(1). Cited from the brief;
  not reread for this study.

## Files and rerun

All in `research/quant/round8/shortvol/`: PLAN.md (the plan and amendments), RESULTS.md, TABLES.md,
`fetch.sh` + `vx_paths.py` (downloads), `common.py` (shared code), `checks.py` -> `checks.json`, `selftest.py`,
`train.py` -> `train_results.json` + `frozen.json`, `score.py` -> `results.json`, `report.py` -> TABLES.md.

```
R=/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8shortvol
bash research/quant/round8/shortvol/fetch.sh $R          # about 5 minutes, gentle
cd research/quant/round8/shortvol
PY=/home/user/ClaudeBot/.venv/bin/python
$PY -I checks.py && $PY -I selftest.py && nice -n 10 $PY -I train.py
nice -n 10 $PY -I score.py && $PY -I report.py           # score.py: about a minute
```

A rerun later will see more days unless `common.END` stays Nov 27, 2026; the raw downloads were deleted after the
run (set `R8SV_RAW` to use another folder).
