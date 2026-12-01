# The two leads after the review's checks (Dec 1, 2026): POST-HOC sensitivities

Everything here was run **after** both studies were scored and reviewed. It does not change either frozen verdict
(round8/shortnew test 1 and round8/cef rule 3 keep theirs). It only says how much weight those verdicts can bear
before the owner decides on no-money paper tests. The checks are the ones the outside review asked for
(`round8/review_leads/REVIEW.md`).

## The answer

1. **Shorting new Binance listings: weaker, but not dead.** The two coins that were left out, priced: PNUT shot to
   4.2x the day after the short opened and wiped it out; ACT lost 3%. With them, 170 shorts made **+6.5% a trade**
   (10 wiped out) and the luck test reads **P = 0.016**, above the 0.01 bar on all 200 random seeds tried. So the
   "pass" needed those two left out. It still beat shorting random older coins clearly (P 0.005).
2. **The short's size is steady; its proof is not.** Under every harsher setting the review listed (enter a day
   later, an earlier wipe-out point, double costs, 2-month blocks), it made **+5.6% to +7.0% a trade**, but P sits
   between 0.01 and 0.05. Fair reading: "probably real, about +6% a trade, not proven".
3. **Closed-end funds (10 widest discounts): the price fix barely matters; the fair size is half the headline.**
   Screening on prices as actually traded changes one pick (EMO, March 2020): **+9.4% a year over the basket**
   instead of +10.0% (P 0.003). Without energy funds: **+5.5% over the basket, +4.1% over the funds' own NAV**
   (both P < 0.01), but **+11.7% a year in total against SPY's +14.2%**. With double costs that version fails
   (P 0.05 and 0.11).
4. **Paper tests as sketched would mostly be coin flips.** For an 80% chance of a clear result (P < 0.05): the short
   needs about **230 shorts (about 4 years at ~5 a month)**; 60 shorts gives 44%. The fund rule needs about
   **10 years** to beat both the basket and its own NAV; 36 months gives about **1 in 3**.
5. **Faster ways to learn more, before any paper test:** for the short, the same frozen rule on other exchanges'
   2023-2026 new perp listings (public data, no account: weeks, not years); for the funds, prices of the ~22 pipeline
   funds that died in 2018-2025 (several right after March 2020). Or start the paper tests anyway, agreeing in
   writing that a miss proves nothing.

## Lead 2: shorting new listings (round8/shortnew test 1)

**Rebuild.** shortnew's 168 scored shorts were re-downloaded (Binance USD-M daily candles and funding, only the
months around each entry) and re-run with its engine, copied unchanged: all 168 match its `trades_score.csv` to
within 0.0000005.

**Check 1: ACT and PNUT included.** Both listed on Binance spot on Nov 11, 2024, with their perp opening the same
day. Put through shortnew's own entry rule (short at the close of day 2, the 10% perp/spot check) and engine:

| Coin | Short at the close of | Perp / spot at entry | Highest / entry | Ended | Return | Funding |
|---|---|---|---|---|---|---|
| ACT | Nov 12, 2024 | 1.000 | 1.71x | after 7 days (Nov 19) | **-3.4%** | +0.89% |
| PNUT | Nov 12, 2024 | 1.002 | 4.21x | **wiped out the next day** (Nov 13) | **-100%** | +0.22% |

**Check 2: every setting the review listed, without and with ACT and PNUT.** P = shortnew's block bootstrap over
listing months of (return minus T-bills), one-sided; its bar was 0.01.

| Setting | ACT + PNUT | Shorts | Mean a trade | Wiped out | P (study seed) | P, seeds 1-10 | P, 200 seeds averaged | P, 2-month blocks |
|---|---|---|---|---|---|---|---|---|
| As scored | out | 168 | +7.2% | 9 | **0.0085** | 0.0074-0.0100 | 0.0088 (12% of seeds at 0.01+) | 0.0103 |
| As scored | **in** | 170 | +6.5% | 10 | **0.0164** | 0.0137-0.0180 | 0.0164 (all at 0.01+) | 0.0207 |
| Entry one day later | out | 168 | +6.4% | 10 | 0.0196 | 0.0186-0.0235 | 0.0223 | 0.0286 |
| Entry one day later | in | 170 | +6.5% | 10 | 0.0169 | 0.0158-0.0196 | 0.0187 | 0.0237 |
| 10% maintenance margin (wipe-out at ~1.82x) | out | 168 | +6.3% | 12 | 0.0214 | 0.0208-0.0254 | 0.0232 | 0.0310 |
| 10% maintenance margin | in | 170 | +5.6% | 13 | **0.0366** | 0.0348-0.0397 | 0.0382 | 0.0479 |
| Double costs | out | 168 | +7.0% | 9 | 0.0100 | 0.0092-0.0116 | 0.0105 | 0.0121 |
| Double costs | in | 170 | +6.3% | 10 | 0.0194 | 0.0173-0.0215 | 0.0194 | 0.0230 |

- Entered a day later, PNUT and ACT are shorted after their spike and make +16% and +19%: the result hangs on single
  days. Later entry plus the 10% margin gives exactly the later-entry row (no later-entry trade lands between the
  two wipe-out points).
- Against random older coins (the study's second bar line), with ACT and PNUT: +5.7% a trade better, P 0.005-0.006.
  Their random-coin twins were not priced (only these two coins were opened), so three stand-in values were tried
  (0, the overall average, the November 2024 average); P barely moves. The "random paths as good" check could not be
  redone without those twins; with the rule at +6.5% and random shorts near +0.8%, it stays near 0.

**Paper-test size** (chance of P < 0.05 against T-bills, the bar in shortnew's paper sketch; simulated by drawing
whole listing months from the observed ones, so the edge, the spread and the bunching of shorts within a month are
the observed ones):

| Edge assumed | Edge a trade | 60 shorts | 100 | 140 | 180 | 220 | 260 | 300 | 400 | 80% needs |
|---|---|---|---|---|---|---|---|---|---|---|
| As scored (168) | +7.1% | 49% | 62% | 74% | 81% | 88% | 92% | 93% | 98% | ~180 (~3 years) |
| With ACT + PNUT (170) | +6.4% | 44% | 56% | 64% | 73% | 80% | 85% | 89% | 95% | **~220-240 (~4 years)** |
| With ACT + PNUT, later entry + 10% margin | +6.4% | 44% | 53% | 59% | 67% | 74% | 79% | 84% | 90% | ~260-270 (~4.5 years) |

At ~4.8 new listings a month. The review's 140 assumed independent shorts; shorts in the same month move together
(a normal approximation with that bunching gives 191 / 238 / 272).

**Verdict: weaker, not dead.** About +6% a trade before tax, steady across settings, direction known in advance from
round 6; the proof is P ~0.015-0.04, not 0.0085, and a paper test long enough to settle it takes about 4 years.

## Lead 1: closed-end funds, rule 3 (round8/cef)

**Rebuild.** The 322 funds re-downloaded the way round8/cef (and cefevents) did and assembled with its own
`prepare.py`, unchanged: the data checks match round8/cef's `checks.json` exactly (apart from AGG and MUB, not
fetched) and rule 3 comes out at +9.99% a year over the basket (P 0.0019) and +4.76% over own NAV (P 0.0025;
published 0.0024).

**Check 3: an as-traded $2 screen.** Nasdaq's prices are adjusted back for later share splits (here all reverse
splits). The screen now uses the price as traded: panel price x the ratio of every later split, from **the price
data's split events (Yahoo's chart "splits", the same events round8/cef's prepare.py used)**. 18 of the 19 splits
since mid-2016 also show as a jump in the NAV as published (NXG's does not; it changed no eligibility). The review's
hand checks come out: EMO $1.19 and TYG $2.27 on Mar 30, 2020. Only the $2 screen changes; it applies to the rule,
the basket and the random portfolios alike. It changed eligibility in 34 fund-months (DHY and EMO) and **rule 3's
picks in one month**: at the end of March 2020 EMO ($1.19 as traded) is out and PEO comes in.

| Version (Jan 2017 - Nov 25, 2026, after costs) | a year | $2,000 became | vs basket a year | P | vs own NAV a year | P | vs SPY a year | P |
|---|---|---|---|---|---|---|---|---|
| As scored (split-adjusted screen) | +16.3% | $8,963 | +9.99% | 0.0019 | +4.76% | 0.0025 | +2.5% | 0.24 |
| **As traded** | +15.8% | $8,538 | **+9.41%** | 0.0029 | **+4.60%** | 0.0032 | +1.9% | 0.29 |
| As traded, no energy funds (the review's fairer figure) | +11.7% | $6,007 | **+5.54%** | 0.0037 | **+4.08%** | 0.0066 | **-2.2%** | 0.80 |
| As traded, without the 5 top contributors (TYG, EMO, KF, SRV, NML) | +12.1% | $6,232 | +5.75% | 0.0035 | +4.41% | 0.0053 | -1.8% | 0.75 |
| As traded, no energy and without its own top 5 (KF, CAF, GGZ, RGT, IIF) | +10.6% | $5,442 | +4.45% | 0.0072 | +4.14% | 0.0063 | -3.3% | 0.90 |
| As traded, double costs | +13.4% | $6,981 | +7.52% | 0.0148 | +2.55% | 0.062 | -0.2% | 0.50 |
| As traded, no energy, double costs | +9.3% | $4,850 | +3.53% | **0.0503** | +1.90% | **0.106** | -4.4% | 0.95 |
| As traded, trading a day later | +15.1% | $8,100 | +8.90% | 0.0061 | +3.98% | 0.0103 | +1.4% | 0.33 |
| As traded, no energy, trading a day later | +11.2% | $5,725 | +5.05% | 0.0109 | +3.21% | 0.0209 | -2.6% | 0.84 |

As traded, not one of 2,000 random portfolios of the same funds did as well (0.0005, the floor; random average +5.4%
a year). The 5 top contributors still give 48% of the gain over the basket. SPY made +14.2% a year.

**Check 4: paper-test length** (chance that a paper test reaches P < 0.05 at the observed edge; simulated from
6-month blocks of the observed monthly gaps and tested with the study's own block bootstrap):

| Edge assumed | Test | 12 months | 24 | 36 | 48 | 60 | 84 | 120 | 180 |
|---|---|---|---|---|---|---|---|---|---|
| No energy (+5.5% / +4.1% a year) | **beat basket and own NAV** | 22% | 24% | **32%** | 40% | 46% | 62% | **80%** | 94% |
| | beat the basket only | 45% | 46% | 52% | 59% | 66% | 76% | 89% | 96% |
| | beat own NAV only | 31% | 35% | 43% | 52% | 59% | 73% | 88% | 97% |
| All funds, as traded (+9.4% / +4.6%) | beat basket and own NAV | 25% | 29% | 36% | 47% | 54% | 72% | 88% | 97% |

With only 2-6 blocks the bootstrap is generous, so the short-test chances are if anything too high. A normal
approximation agrees on the length: about 90 months to beat the basket and 120-160 months to beat own NAV at the
ex-energy edge.

**Verdict: alive, smaller.** The as-traded fix costs about 0.6 points a year and leaves every P under 0.01. The
fair estimate is about +5.5% a year over the basket and +4% over the funds' own NAV; it does not beat SPY, it fails
at double costs, and a paper test long enough to confirm it would take about 10 years.

## Honesty notes (all POST-HOC)

- **Run after the scores and after the review saw them.** No frozen choice was changed; the review picked the
  checks; each was run once. The extra combinations (ex-energy with double costs, ex-energy trading a day later,
  later entry with the 10% margin) were added before any of them was run, as worst cases.
- **ACT and PNUT.** shortnew left them out by name before any price (a caution about the bot's blinding rule). The
  project lead decided on Dec 1 that they may be priced for this sensitivity (Nov 2024 Binance listings, long before
  the Oct 17, 2026 blind, and not outcomes of the bot's rule; ideas.md section 5, item 59). Only their USD-M perp
  candles, funding and spot candles for Nov 2024 were opened. Nothing else about pump.fun and nothing about the
  owner's bot was opened.
- **One CEF re-run.** The first CEF run used Nasdaq's data as served today, which now includes the half day of
  Nov 27, 2026 (round8/cef's data ended Nov 25: its Amendment 4). That moved the last month's end and the results by
  under 0.1 point. The panel was rebuilt to end on Nov 25 (`cef/panel.py`: prepare.py unchanged, its END constant
  set), which reproduces round8/cef; every number above is from that rebuild.
- **round8/cefjan's data fault** (Nasdaq's NAV equal to the price on some days, so the discount reads 0; reported to
  this agent by the lead): in this panel 12 days have it for 5% or more of the funds, 2013-10-22 to 2021-12-06. The
  only one in the test years is Dec 6, 2021, which is neither a signal day (the day before a month end) nor a month
  end, so none of the numbers above use it. round8/cef's 2013-14 fit months do carry it, but rule 3 fits nothing.
- **Power numbers are simulations from the observed data.** They assume the next years look like the tested ones;
  real edges usually shrink after discovery, which would make the needed lengths longer.
- **Costs and taxes.** The tables use each study's modelled costs; no tax. A non-US holder of the funds would also
  lose roughly 1.5-3% a year to tax withheld on their payouts (the review's estimate), most of which SPY, with its
  small payouts, avoids: that widens the gap to SPY.

## Files and rerun

In `research/quant/round8/leads_sens/`: `RESULTS.md` (this), `TABLES.md` (every table, from `report.py`),
`short/short_sens.json`, `cef/cef_sens.json`, `cef/checks.json` (the rebuilt panel's data checks). Copied unchanged
from the studies: `short/{common,engine,prepare,study,universe,fetch,selftest}.py` and `short/blinding.json` (from
round8/shortnew); `cef/{core,prepare,robust,net,fetch_nasdaq,fetch_yahoo,fetch_tbill}.py`, `cef/yahoo_loop.sh`,
`cef/universe.csv`, `cef/frozen.json` (from round8/cef). New: `short/sens_fetch.py`, `short/sens_short.py`,
`cef/panel.py`, `cef/sens_cef.py`, `report.py`.

```
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I -B"; S=<scratchpad>/r8leadsens   # raw data, not committed
# short: about 12 minutes of downloads at one request a second, 2 minutes of computing
export R8SN_SCRATCH=$S/short
$P short/sens_fetch.py tbills; $P short/sens_fetch.py actpnut; $P short/sens_fetch.py listings
$P short/selftest.py; $P short/sens_short.py                       # -> short/short_sens.json
# closed-end funds: about 30 minutes of downloads (longer when Yahoo is busy), 3 minutes of computing
$P cef/fetch_tbill.py $S/cef; $P cef/fetch_nasdaq.py $S/cef nav; $P cef/fetch_nasdaq.py $S/cef price
# $S/cef/lists/yahoo_list.txt = the 322 tickers of cef/universe.csv, then SPY
$P cef/fetch_yahoo.py $S/cef/yahoo @$S/cef/lists/yahoo_list.txt    # or: bash cef/yahoo_loop.sh $S/cef
$P cef/panel.py $S/cef; $P cef/sens_cef.py $S/cef                   # -> cef/checks.json, cef/cef_sens.json
$P report.py                                                       # -> TABLES.md
```

Sources: Binance USD-M and spot monthly files, https://data.binance.vision ; Nasdaq's public API,
https://api.nasdaq.com/api/quote/XADEX/historical?assetclass=mutualfunds (NAVs) and
https://api.nasdaq.com/api/quote/ADX/historical?assetclass=stocks (prices); Yahoo's chart API (pre-2016 prices,
payouts, splits), https://query1.finance.yahoo.com/v8/finance/chart/ADX?interval=1d&events=div,split ; US Treasury
daily bill rates, https://home.treasury.gov/resource-center/data-chart-center/interest-rates/ . All keyless, about one
request a second, generic User-Agent.
