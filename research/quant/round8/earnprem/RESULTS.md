# The earnings announcement premium in S&P 500 stocks: results (Dec 1, 2026)

## The answer

1. **No. Holding S&P 500 stocks only around their expected earnings dates did not beat SPY in 2017 - Nov 2026.**
   0 of the 4 rules fixed in advance passed (the bar was P < 0.0125; against SPY every P was 0.998 or worse). The
   rule picked on the earlier years (hold each stock from 10 trading days before its expected date to 2 days after,
   equal weights) made **+2.7% a year** after costs. SPY made **+12.7%** (both without dividends; with dividends SPY
   made +14.4%).
2. **The premium is real but small, and weaker since 2016.** Stocks near their earnings date beat the other S&P 500
   stocks by about 5-7% a year before costs in 2005-2016, about 0.7% in 2017-2021 and 5.7% in 2022-2026 (not
   reliable: t = 1.4). Per 13-day window that is only **+0.3% to +0.4%** over SPY before 2017 and **-0.1% to +0.2%**
   since. About 1-1.5 points a year of that gap is an artifact of price-only data (see point 4 under Honesty).
3. **Costs eat it.** The rule swaps about a seventh of its stocks every day: it trades the whole account about 60
   times a year, which cost about **10% a year**. Before costs it made +14.0% a year, a bit above SPY's +12.7%.
4. **Guessing the date is the easy part.** Last year's date (52 weeks later) hit the exact day 47% of the time,
   within 1 day 63%, within a week 92%. Even knowing the true dates in hindsight, a window lost money after costs
   in 2017-2026 (-0.37% and -0.20% a trade against SPY).
5. **In money:** $2,000 put in on Jan 3, 2017 became **$2,606** on the rule, **$6,517** in SPY (price only;
   $7,586 with dividends). Worst fall: -49% against -34%. It needed 94 stocks on average and up to 360 at once:
   $5-$20 positions on $2,000, about 3,600 buys and sells a year.

**What it means for the owner:** the "earnings announcement premium" from the papers did show up here before 2017,
but it is a fraction of a percent per trade, and trading in and out of hundreds of stocks costs more than that. One
S&P 500 index fund, bought once, did about 10% a year better. It is still far better than the memecoin rule (about
-5% a trade), but it is not a winner. Nothing to build.

**Next action for you: none.**

---

## How it was done

The plan (`PLAN.md`) was committed at 21:45 UTC on Nov 30, before any price was downloaded. Five amendments
followed, all before any strategy or window return was computed (table at its end).

- **Universe:** S&P 500 members on each day (the PEAD study's point-in-time list, 2004 - Nov 2026), matched to SEC
  filer numbers by the PEAD study's hand-checked ticker map: 621 companies, 615 with prices.
- **Earnings dates:** every SEC 8-K with Item 2.02 ("Results of Operations") and its EDGAR acceptance time (the PEAD
  study's file, 54,156 filings). Filed at or after 4 pm New York time -> the next trading day is "day 0". Filings
  within 5 trading days count as one announcement: 52,004 announcements.
- **The guess (known a year ahead):** each announcement predicts one exactly 52 weeks later (same weekday); nothing
  from the current quarter is used. A window is skipped if the company already reported in the 25 trading days
  before the buy day (that quarter's news is out).
- **The trade:** buy at the close before the window, sell at its last close. Two windows were tried on 2005-2016:
  [-5,+1] (7 trading days) and [-10,+2] (13). Each day every stock in its window is held, equal weights (or weights by
  trading value, a stand-in for market value), at most 5% of the account per stock; the rest sits in SPY (or
  T-bills). The portfolio is rebalanced at each close.
- **Costs per side:** 0.05% / 0.10% / 0.20% by daily dollar volume (over $500M / $100-500M / under $100M), plus
  0.05% slippage, doubled on a day the stock moved more than 4%; SPY 0.02% a side; holding SPY as the benchmark free.
- **Prices:** Nasdaq's public chart data (split-adjusted closes and volumes, Jan 2003 - Nov 27, 2026). **Price
  returns only, for the stocks and for SPY alike:** Yahoo, the usual keyless source of dividend-adjusted prices,
  refused almost every request (its limit is shared with other agents). T-bills: the US Treasury's 13-week bill rate.
- **Nulls:** SPY; and 1,000 "placebo" portfolios per rule: every stock the rule held is swapped for a random S&P 500
  member that was *not* near its own expected earnings date, held over exactly the same days, with the same weights,
  cap, idle money and costs.
- **The bar (k = 4 rules, P < 0.05/4 = 0.0125 each), on Jan 3, 2017 - Nov 27, 2026, scored once:** mean monthly
  return above SPY's AND Sharpe ratio above SPY's (block bootstrap of months, 3-month blocks, 10,000 resamples) AND
  above the placebo (fewer than 1.25% of the 1,000 placebo portfolios as good: an uncentred count).
- **Fitting years 2005-2016** chose the window: [-10,+2] (mean monthly return minus SPY -0.26% against -0.32% for
  [-5,+1]). A synthetic self-test passed before scoring: a planted premium of 0.10% a day was found (placebo P 0.005,
  monthly gain +1.41% against +1.39% expected) and none in three shuffled portfolios (P 0.35, 0.82, 0.22).

## Results

All tables: `TABLES.md`. "Per month vs SPY" = mean monthly return minus SPY's. All numbers are price returns.

### The rules on the scored years (Jan 2017 - Nov 2026), scored once

| Rule | A year | $2,000 became | Worst fall | Per month vs SPY (P) | Sharpe (SPY 0.69) (P) | Placebo P | Passes? |
|---|---|---|---|---|---|---|---|
| **T1: equal weight, idle in SPY (headline)** | +2.7% | $2,606 | -49% | -0.73% (0.9999) | 0.10 (1.00) | 0.10 | no |
| T2: trading-value weight, idle in SPY | +3.3% | $2,762 | -44% | -0.67% (0.999) | 0.14 (1.00) | 0.04 | no |
| T3: high expected volume only, idle in SPY | +2.0% | $2,437 | -46% | -0.79% (0.9999) | 0.07 (1.00) | 0.85 | no |
| T4: equal weight, idle in T-bills | +1.9% | $2,411 | -50% | -0.81% (0.9998) | 0.05 (1.00) | 0.08 | no |
| SPY, bought once (price only) | +12.7% | $6,517 | -34% | | 0.69 | | |
| SPY with dividends (Yahoo, context) | +14.4% | $7,586 | -34% | | | | |
| T-bills | +2.5% | $2,562 | 0% | | | | |

Uncentred positions: 15% of T1's placebo portfolios ended at or above T1's $2,606 (T2: 6%, T3: 90%, T4: 12%); none
of the 4,000 placebo portfolios ended above SPY. Doubling the costs turned every rule into a loss (T1: -7.4% a year).
The spin-off check (55 sharp drops in the scored years set to 0) changed T1 to +3.0% a year (placebo P 0.11).

### The same rules on the fitting years (2005-2016)

| Rule | A year | Before costs | Per month vs SPY (P) | Sharpe (SPY 0.35) | Placebo P | Costs a year |
|---|---|---|---|---|---|---|
| T1 [-5,+1] (not chosen) | +0.7% | | -0.32% (0.92) | 0.06 | 0.001 | 13.2% |
| **T1 [-10,+2] (chosen)** | +1.4% | +13.3% | -0.26% (0.92) | 0.10 | 0.001 | 11.1% |
| T2 | +1.6% | +12.3% | -0.25% (0.92) | 0.11 | 0.001 | 10.0% |
| T3 | +5.7% | +14.0% | +0.11% (0.38) | 0.31 | 0.001 | 7.6% |
| T4 | +0.3% | +12.0% | -0.35% (0.96) | 0.04 | 0.001 | 11.0% |
| SPY (price only) | +5.3% | | | 0.35 | | |

On the fitting years every rule beat all 1,000 placebos: the premium against other stocks was clear then. Even so,
after costs none beat SPY.

### The average excess return in the window, by era (window [-10,+2], 13 trading days)

| Era | Windows | Stock minus SPY, before costs | After a round trip (cost) | Minus random non-announcing stocks, after costs | Hindsight (true dates), before costs |
|---|---|---|---|---|---|
| 2005-2008 | 4,227 | +0.26% | -0.15% (0.41%) | +0.40% | +0.28% |
| 2009-2016 | 10,989 | +0.44% | +0.04% (0.39%) | +0.34% | +0.36% |
| 2017-2021 | 8,544 | -0.06% | -0.41% (0.35%) | -0.14% | -0.01% |
| 2022-2026 | 9,495 | +0.17% | -0.15% (0.32%) | +0.14% | +0.11% |

Fewer than half the windows beat SPY after costs in every era (47-49%). Frazzini & Lamont's paper came out in 2006-07,
Barber et al. in 2013, Savor & Wilson in 2016: the premium was visible after the first two and has been weak since
the third.

### The premium as a long-short (context: in-window stocks minus all other members, equal weights, before costs)

| Era | A year | t |
|---|---|---|
| 2005-2008 | +5.4% | 1.1 |
| 2009-2016 | +7.0% | 2.6 |
| 2017-2021 | +0.7% | 0.2 |
| 2022-2026 | +5.7% | 1.4 |

Short-side costs and borrow fees are not counted; the long side alone already pays about 10% a year in costs. Price
data overstate this gap by roughly 1-1.5 points a year (ex-dividend days fall outside the windows more often).

### How good is last year's date?

| | Share |
|---|---|
| The actual announcement fell inside the 13-day window | 77% |
| Same day as the guess | 47% (53% in 2022-2026) |
| Within 1 / 2 / 5 trading days | 63% / 71% / 92% |
| Later than the window (the company moved its date later) | 23% |
| No announcement within 20 trading days | 1% |

(Traded windows, all years. Earlier-than-window cases are removed by the skip rule.)

### Turnover, costs and positions (scored years, T1)

- Turnover: the whole account bought and sold about **41 times a year** for entries and exits, plus **22 times** of
  rebalancing. Costs: **10.4% a year** (6.7% from entries and exits, the rest from rebalancing and the SPY sleeve).
  Average round trip per window: 0.32-0.35% of the position.
- Stocks held: **94 on average, median 37, up to 360**; at least 20 on 72% of days; on average 7% of the money idle
  in SPY.
- Year by year T1 trailed SPY in 9 of 10 years (2026 to date was the exception: +13.7% against +6.8%).

## Against holding and the other options (scored years where possible)

| | Result |
|---|---|
| SPY | $2,000 -> $7,586 with dividends (+14.4% a year, worst fall -34%); $6,517 on price alone |
| Earnings-window rule (T1) | $2,000 -> $2,606 (+2.7% a year, worst fall -49%), price only |
| BTC (Jan 3, 2017 on, from the PEAD study's data) | $2,000 -> $114,704 (+50.5% a year, worst fall -83%) |
| SOL (from Apr 2020, its first Yahoo day) | $2,000 -> $150,528 (+92% a year, worst fall -96%) |
| Staking SOL | about +5% a year in SOL |
| The memecoin rule | about -5% a trade |
| Earnings-window rule per trade | about -0.15% to -0.41% a trade against SPY after costs since 2017 |

## What it would take in practice ($700 - $2,000)

- **Work:** every trading day, find which S&P 500 companies are 10 trading days from last year's earnings date, buy
  them at the close, sell the ones 2 days past it, and rebalance the rest: about 14 buys and sells a day (3,600 a
  year) plus rebalancing. Not something to do by hand; it would need a broker's automated orders.
- **Account size:** 94 stocks on average and up to 360 at once. On $2,000 that is about $21 a stock on average and
  $5-6 at the peak; on $700, $7 and $2. It needs fractional shares and zero commissions; any fixed fee per trade
  (even $0.50) would be 2-25% of a position.
- **Taxes:** every gain is short-term in most tax systems; an index fund held for years defers them.

## Honesty

- **Tests:** 4 rules (k = 4) against the bar, all reported, plus the window choice from 2 candidates on 2005-2016
  only. Context without a verdict: the long-short, hindsight windows, costs doubled, the spin-off check.
- **What was seen when (UTC):** Nov 30 21:45 plan committed (only formats seen; the PEAD study's results show
  announcement-day returns by surprise decile but not the premium). 22:09 amendments 1-3 committed (Yahoo refused;
  Nasdaq chart found; placebo fix found on made-up data). 22:13 amendment 4 (price returns from Nasdaq for all).
  22:40 downloads finished. 22:43 data checks and amendment 5 (5 unadjusted spin-offs and 1 bad print, from single-day
  moves only). 22:44-22:50 self-test (fitting years only). 22:50-23:26 fitting years run; window [-10,+2] frozen
  and committed at 23:26.
  23:26-00:00 scored years run once (committed 00:01, Dec 1). Nothing was re-run or changed after the scored results
  were read, except the write-up, the formatting of `TABLES.md`, line-length fixes in 4 scripts (no change in
  logic) and the time of amendment 5 in `PLAN.md` (written as ~22:50, committed at 22:43).
- **Departures from the brief:** (1) Nasdaq's data were used for every return, as the brief preferred, but they are
  **price returns without dividends**, for the stocks and SPY alike, because Yahoo refused almost every request and
  Nasdaq gives dividends only for Nasdaq-listed stocks. (2) "Value weight" uses trading value (63-day median dollar
  volume) as a stand-in for market value, which is not available back to 2005 from a keyless source. (3) T-bills from
  the US Treasury (FRED could not be reached). (4) The placebo could not always hold as many stocks as the rule: in
  peak earnings weeks there are not enough S&P 500 stocks outside their own windows, so it held 59 stocks a day on
  average against the rule's 94 (clashes merged, as amendment 2 allows). That makes the placebo more concentrated and
  slightly cheaper to trade, which favours the placebo a little; the window-level comparison (20 random stocks per
  window, no such limit) tells the same story.
- **The dividend gap flatters the rule.** Among Nasdaq-listed payers, only 0.29% of the rule's held stock-days were
  ex-dividend days, against 1.51% for the placebo: companies usually declare dividends with their results and go
  ex-dividend weeks later, outside the window. In price data the placebo and SPY lose those dividends while the rule
  mostly doesn't, so with dividends the rule would look worse, not better: by roughly 1-1.5 points a year against
  SPY and the placebo.

## Limits

- **Price returns only** (above). Every level is about 1.5-2% a year below its total return.
- **Survivorship:** prices exist for 615 of the 621 matched companies, but the matched universe misses most firms that
  were taken over or went bankrupt: the data cover 53% of members in 2005, 81% in 2017 and 98% in 2026 (91% over the
  scored years, 66% over the fitting years).
- **Spin-offs:** Nasdaq adjusts most (GE, 3M, RTX, AT&T, Danaher, IBM look normal); 5 that it did not were fixed by
  hand (Amendment 5); smaller ones may remain (e.g. DowDuPont/Corteva, -17% on 2019-06-03). The spin-off check
  changed little.
- **Missing:** Berkshire Hathaway (BRK.B), Brown-Forman (BF.B), Fannie Mae and Freddie Mac (until 2008), Ansys and
  Dillard's have no Nasdaq history here; about 2.9% of company-years have no Item 2.02 filings (e.g. Exxon), so those
  companies get no window.
- **Costs are assumed, not measured,** and the size proxy is trading value. Nasdaq's volume history may not be
  split-adjusted everywhere (it matched Yahoo's for SPY and Agilent).
- Only S&P 500 stocks; the premium may be larger in small stocks, which cost more to trade.

## Sources

- Nasdaq public chart data: `https://api.nasdaq.com/api/quote/<TICKER>/chart?assetclass=stocks&fromdate=2003-01-01&todate=2026-11-30`;
  dividend history: `https://api.nasdaq.com/api/quote/<TICKER>/dividends?assetclass=stocks`
- US Treasury daily T-bill rates: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates&field_tdr_date_value=<YEAR>&page&_format=csv`
- Yahoo Finance chart API (SPY total return and cross-checks only): `https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>`
- SEC EDGAR 8-K filings, S&P 500 membership and the ticker map: the PEAD study (`research/quant/round8/pead/`), built
  from `https://data.sec.gov/submissions/`, `https://github.com/fja05680/sp500` and Wikipedia's S&P 500 lists.
- Beaver (1968), "The information content of annual earnings announcements", Journal of Accounting Research 6.
- Chari, Jagannathan & Ofer (1988), "Seasonalities in security returns: the case of earnings announcements", Journal
  of Financial Economics 21. Ball & Kothari (1991), "Security returns around earnings announcements", The Accounting
  Review 66.
- Frazzini & Lamont (2007), "The Earnings Announcement Premium and Trading Volume", NBER working paper 13090:
  https://www.nber.org/papers/w13090
- Barber, De George, Lehavy & Trueman (2013), "The earnings announcement premium around the globe", Journal of
  Financial Economics 108(1).
- Savor & Wilson (2016), "Earnings Announcements and Systematic Risk", Journal of Finance 71(1).

## Files and rerun

Folder `research/quant/round8/earnprem/`: `PLAN.md` (plan and 5 amendments), `RESULTS.md` (this), `TABLES.md` (every
table), `results.json` (scored years), `train_results.json` and `frozen.json` (fitting years and the window choice),
`checks.json` and `prep_stats.json` (data checks), `selftest.json`; scripts below plus `common.py` and `core.py`. It
reuses the PEAD study's committed membership, ticker map and 8-K files.

```
P="/home/user/ClaudeBot/.venv/bin/python -I"; cd research/quant/round8/earnprem
$P fetch_nasdaq.py; $P fetch_nasdaq_div.py; $P fetch_treasury.py   # ~40 min, about 1 request a second
$P fetch_yahoo.py                       # optional: SPY total return and cross-checks (Yahoo limit permitting)
$P prepare.py; $P checks.py             # panel, announcements, data checks
$P selftest.py                          # synthetic check (~7 min)
$P analysis.py fit; $P analysis.py score   # ~40 min each with 1,000 placebos per rule
$P report.py                            # TABLES.md
```

Raw downloads lived in the session's scratch folder and were deleted at the end. Nothing here touched the memecoin
bot, its data or memecoins.
